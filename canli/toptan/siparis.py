"""?i=ozet (Shopify'ın hesapladığı tutarlar, hiçbir şey oluşturmaz) ve ?i=siparis (şirket adına taslak sipariş).

Eski uygulamanın (lib/shopify-draft.cjs) davranışları: gönderimde seçili varyantların fiyatı ve miktar kuralı yeniden okunur,
kademe uygulanır, müşterinin gördüğü birim fiyatla (k) karşılaştırılır; etiketler "Dijital Katalog", "Sipariş Talebi",
"talep-<uuid>"; sonucu bilinmeyen değiştirme isteği asla yeniden denenmez, benzersiz etiketle sorulur. Kalıcı depo olmadığı
için yineleme koruması iki katmanlıdır: süreç içi kayıt + Shopify'da "talep-<uuid>" etiketli taslak araması.
Fiyat üzerine yazılmaz: purchasingCompany verildiğinde katalog fiyatını Shopify kendisi uygular (DENENMEDİ).
"""
import threading
import time

from canli.shopify import ShopifyHatasi
from canli.toptan import koruma, ortak
from canli.toptan.koruma import Hata
from canli.toptan.magaza import gid
from canli.toptan.ortak import Belirsiz

_kayitlar = {}            # talep -> {durum: suruyor|olustu|belirsiz, musteri, ad, zaman[, ikinci]}
_kilit = threading.Lock()
_simdi = time.time
SURUYOR_OMRU = 60         # sn (işlev 30 sn): bundan eski "suruyor" yarıda kesilmiş istektir, sonucu belirsiz sayılır
BELIRSIZ_ILETI = ("Siparişin Shopify'a ulaşıp ulaşmadığı doğrulanamadı. Yeniden göndermeyin; birkaç dakika sonra "
                  "aynı talep koduyla durumunu sorun ya da talep kodunu bize iletin.")


def girdi(ot, kalemler, talep=None, not_=None):
    """DraftOrderInput: şirket adına (şirket, kişi, konum), fiyatsız satırlar."""
    d = {"purchasingEntity": {"purchasingCompany": {
        "companyId": gid("Company", ot["fi"]), "companyContactId": gid("CompanyContact", ot["k"]),
        "companyLocationId": gid("CompanyLocation", ot["l"])}},
        "lineItems": [{"variantId": gid("ProductVariant", k["v"]), "quantity": k["adet"]} for k in kalemler]}
    if talep:
        satirlar = ["Dijital Katalog sipariş talebi", "Firma: %s" % (ot.get("f") or "-"),
                    "Konum: %s" % (ot.get("ln") or "-"), "Yetkili: %s" % (ot.get("a") or "-"),
                    "E-posta: %s%s" % (ot.get("e"), " (DOĞRULANMADI: yalnız e-posta yazılarak girildi)" if ot.get("u") else ""),
                    "Talep kodu: %s" % talep]
        if not_:
            satirlar.append("Müşteri notu: %s" % not_)
        d.update(tags=["Dijital Katalog", "Sipariş Talebi", "talep-%s" % talep] + (["E-posta doğrulanmadı"] if ot.get("u") else []),
                 note="\n".join(satirlar),
                 customAttributes=[{"key": "talep_kodu", "value": talep}, {"key": "musteri", "value": str(ot["c"])},
                                   {"key": "kaynak", "value": "Dijital Katalog"}])
    return d


# ------------------------------------------------------------------------------------------------
# ?i=ozet
# ------------------------------------------------------------------------------------------------
def ozet(arka, ot, konum, govde):
    kalemler = koruma.kalemler(govde.get("kalemler"))
    ham = ortak.fiyatlar(arka, konum, [k["v"] for k in kalemler])
    uyari, gecerli = [], []
    for k in kalemler:
        h = ham.get(k["v"])
        if not h:
            uyari.append("Bir ürün (%s) kataloğunuzda yok; toplamdan çıkarıldı." % k["v"])
            continue
        if not h.get("satista"):
            uyari.append("%s şu anda tükendi." % h["ad"])
        if not ortak.kural_uygun(h, k["adet"]):
            uyari.append("%s: miktar kuralı %s." % (h["ad"], ortak.kural_metni(h)))
        gecerli.append(k)
    if not gecerli:
        return {"kalemler": [], "ara": 0, "kdv": None, "toplam": 0, "uyari": uyari}
    hes = arka.hesapla(girdi(ot, gecerli))
    by = {x.get("v"): x for x in hes.get("kalemler") or []}
    out = []
    for k in gecerli:
        x = by.get(k["v"]) or {}
        out.append({"v": k["v"], "adet": k["adet"], "k": x.get("k"), "tutar": x.get("tutar")})
    return {"kalemler": out, "ara": hes.get("ara"), "kdv": hes.get("kdv"), "toplam": hes.get("toplam"),
            "uyari": uyari + list(hes.get("uyari") or [])}


# ------------------------------------------------------------------------------------------------
# ?i=siparis
# ------------------------------------------------------------------------------------------------
def _olustu(talep, ad, durum=200):
    return durum, {"durum": "olustu", "ad": ad, "talep": talep}


def _kaydet(talep, **alan):
    with _kilit:
        if len(_kayitlar) > 5000:
            for t in [t for t, r in _kayitlar.items() if r["durum"] != "suruyor"][:2500]:
                del _kayitlar[t]
        r = _kayitlar.setdefault(talep, {})
        r.update(alan, zaman=_simdi())


def _oku(talep):
    """Süreç içi kaydın kopyası ({}: yok)."""
    with _kilit:
        r = dict(_kayitlar.get(talep) or {})
    if r.get("durum") == "suruyor" and _simdi() - r["zaman"] > SURUYOR_OMRU:
        r["durum"] = "belirsiz"
    return r


def _sor(arka, talep, musteri):
    """Shopify'da bu talep kodlu taslak var mı? -> (okunabildi mi, ad | None). Başka müşterinin koduysa 400."""
    try:
        t = arka.taslak_bul("talep-%s" % talep, talep, musteri)
    except ShopifyHatasi:
        return False, None
    if t and not t.get("sahip"):
        raise Hata(400, "gecersiz", "Bu talep kodu kullanılmış. Sayfayı yenileyip yeniden deneyin.")
    return True, t["ad"] if t else None


def _once_sor(arka, talep, musteri):
    """Oluşturmadan önceki yineleme denetimi -> ad | None (yok). Okunamazsa HİÇBİR ŞEY gönderilmez (503): taslak başka bir
    örnekte oluşmuş olabilir, "yok" sayılamaz."""
    okundu, ad = _sor(arka, talep, musteri)
    if not okundu:
        raise Hata(503, "shopify_yok", "Shopify'a şu anda ulaşılamıyor; siparişiniz gönderilmedi. Biraz sonra yeniden deneyin.",
                   bekle=10)
    return ad


def _denetim(kalemler, ham):
    """Gönderimdeki yeniden okuma -> (kod, ileti) | None. Sıra: katalogda_yok, tukendi, miktar, fiyat_degisti."""
    for kod, sart, ileti in (
            ("katalogda_yok", lambda k, h: not h, "Bir ürün artık kataloğunuzda yok."),
            ("tukendi", lambda k, h: not h.get("satista"), "Bir ürün tükendi."),
            ("miktar", lambda k, h: not ortak.kural_uygun(h, k["adet"]), "Bir ürünün miktar kuralı uymuyor."),
            ("fiyat_degisti", lambda k, h: ortak.birim_fiyat(h, k["adet"]) != k["k"], "Fiyatlar değişti.")):
        if any(sart(k, ham.get(k["v"])) for k in kalemler):
            return kod, ileti + " Güncel değerleri kontrol edip yeniden gönderin."
    return None


def siparis(arka, ot, konum, govde, sinir=lambda: None):
    """-> (http durumu, gövde). ot oturumdur (çağıran şirket üyeliğini ve katalogu az önce Shopify'da denetledi).
    sinir(): istek hakkı, gövde doğrulandıktan sonra alınır."""
    talep = koruma.uuid4(govde.get("talep"))
    kalemler = koruma.kalemler(govde.get("kalemler"), fiyatli=True)
    try:
        not_ = koruma.metin(govde.get("not"), 500, cok_satir=True)
    except ValueError:
        raise Hata(400, "gecersiz", "Not en çok 500 karakter olabilir.") from None
    sinir()
    musteri = str(ot["c"])
    r = _oku(talep)
    if r:
        if r.get("musteri") != musteri:
            raise Hata(400, "gecersiz", "Bu talep kodu kullanılmış. Sayfayı yenileyip yeniden deneyin.")
        if r["durum"] == "olustu":
            return _olustu(talep, r["ad"])
        if r["durum"] == "suruyor":
            raise Hata(429, "suruyor", "Sipariş gönderiliyor, lütfen bekleyin.", bekle=3)
        ad = _sor(arka, talep, musteri)[1]                  # belirsiz: yalnız sorulur, asla yeniden oluşturulmaz
        if ad:
            _kaydet(talep, durum="olustu", musteri=musteri, ad=ad)
            return _olustu(talep, ad)
        return 409, {"kod": "sonuc_belirsiz", "ileti": BELIRSIZ_ILETI, "talep": talep}
    ad = _once_sor(arka, talep, musteri)                    # başka bir örnekte oluşturulmuş olabilir
    if ad:
        _kaydet(talep, durum="olustu", musteri=musteri, ad=ad)
        return _olustu(talep, ad)

    ham = ortak.fiyatlar(arka, konum, [k["v"] for k in kalemler], taze=True)
    sorun = _denetim(kalemler, ham)
    if sorun:
        guncel = []
        for k in kalemler:
            h = ham.get(k["v"])
            guncel.append({"v": k["v"], "k": ortak.birim_fiyat(h, k["adet"]) if h else None,
                           "min": h["min"] if h else None, "art": h["art"] if h else None, "mak": h["mak"] if h else None})
        return 409, {"kod": sorun[0], "ileti": sorun[1], "kalemler": guncel}

    with _kilit:
        if talep in _kayitlar:                              # aynı anda iki istek: ikincisi beklesin
            raise Hata(429, "suruyor", "Sipariş gönderiliyor, lütfen bekleyin.", bekle=3)
        _kayitlar[talep] = {"durum": "suruyor", "musteri": musteri, "zaman": _simdi()}
    try:
        t = arka.taslak_olustur(girdi(ot, kalemler, talep, not_))
    except Belirsiz:
        _kaydet(talep, durum="belirsiz", musteri=musteri)
        return 409, {"kod": "sonuc_belirsiz", "ileti": BELIRSIZ_ILETI, "talep": talep}
    except BaseException:
        with _kilit:
            _kayitlar.pop(talep, None)                      # kesin olarak oluşmadı: aynı kodla yeniden gönderilebilir
        raise
    _kaydet(talep, durum="olustu", musteri=musteri, ad=t["ad"])
    return _olustu(talep, t["ad"], 201)
