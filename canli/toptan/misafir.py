"""?i=talep: firma girişi yapmamış ziyaretçinin sipariş listesi, firma bilgileriyle birlikte Shopify'a taslak sipariş düşer.

Sahibin isteği (7 Aralık 2026): "firma girişi yapmadan da taslak sipariş gönderebilmek ... firma bilgilerini vs her şeyi iste
sonra taslak sipariş olarak düşsün". Oturum gerekmez; yanıt fiyat ya da tutar TAŞIMAZ (herkese açık katalog fiyatsızdır).
Taslak Shopify'da ürünlerin varsayılan fiyatıyla açılır (şirket verilmez, toptan katalog uygulanmaz); sahip taslağı
düzenleyip müşteriye döner. Firma bilgileri başvuru formunun alanlarıdır (basvuru.ALANLAR) + e-posta; e-posta doğrulanmaz.
Varyant kimliği olmayan liste satırları (eski kayıtlar) 0 TL'lik özel satır olarak eklenir ve notta ayrıca sayılır.
Etiketler: "Dijital Katalog", "Sipariş Talebi", "Girişsiz talep", "talep-<uuid>", "E-posta doğrulanmadı".
Müşteri kaydı (sahip, 7 Aralık 2026: "otomatik şekilde yeni müşteri olarak eklenebilirdi ... telefon telefona isim isime"):
e-posta Shopify'da kayıtlı değilse ve uygulamada write_customers varsa talepten yeni müşteri açılır (ad, soyad, e-posta,
telefon, firma adlı adres; vergi bilgisi müşteri notuna) ve taslak o müşteriye bağlanır; kayıtlıysa taslak var olan müşteriye
bağlanır, kartı değiştirilmez. Vergi no ayrıca taslağın TAX_CREDENTIAL_TR alanına yazılır. write_customers yoksa yeni
müşteri açılmaz (taslak müşterisiz düşer); kayıtlı e-posta yine bağlanır.
Yineleme koruması siparis.py ile ortaktır (süreç içi kayıt + Shopify'da "talep-<uuid>" etiketli taslak araması); sahiplik
e-postanın özetiyle tutulur. Shopify taslağı reddederse (kesin ret: hiçbir şey oluşmadı) aynı talep önce telefonsuz ve vergi
no alansız, sonra yalnız satır + not + etiketlerle yeniden denenir; o durumda bilgilerin tamamı nottadır.
Sonucu belirsiz yazmada (Shopify yanıt vermedi) aynı kodla yeniden gönderim önce sorar; BELIRSIZ_BEKLE sn geçtiyse ve BAŞARILI
bir arama taslağı bulamadıysa taslak bir kez daha, yalnız bir kez oluşturulur (firma girişli sipariş hiç yinelemez).
Kötüye kullanım: giriş olmadığı için sınırlar sıkıdır (koruma.KURALLAR["talep"]), görünmeyen "web" alanı bot tuzağıdır. Sınırlar
süreç başına olduğundan ortak fren Shopify'dadır: son bir saatte FREN_SAYISI kadar girişsiz taslak varsa kayıtlı olmayan
e-postaya müşteri açılmaz, taslak yalın düşer (e-posta alanı da boş: Shopify o alandan kendisi müşteri açıyor), sipariş yine
alınır ve bütün bilgiler nottadır.
"""
import re

from canli.shopify import ShopifyHatasi
from canli.toptan import basvuru, koruma, magaza, ortak, siparis
from canli.toptan.koruma import Hata
from canli.toptan.magaza import gid
from canli.toptan.ortak import Belirsiz

ETIKET = "Girişsiz talep"
BELIRSIZ_BEKLE = 75                   # sn: Shopify'ın arama dizini yeni taslağı bu sürede gösterir
FREN_SURE, FREN_SAYISI = 3600, 20     # son bir saatte bu kadar girişsiz taslak varsa yeni müşteri kaydı açılmaz
TASLAK_PAYI = 10.0                    # sn: müşteri adımı bu süreyi kullanamaz, asıl iş (taslak) için kalır


def dogrula(govde):
    """-> (alanlar, kalemler). Hatalıysa Hata(400, gecersiz[, alanlar])."""
    d, hatalar = basvuru.alanlari_coz(govde, "Sipariş gönderilemedi. Sayfayı yenileyip yeniden deneyin.")
    eposta = govde.get("eposta")
    eposta = eposta.strip().lower() if isinstance(eposta, str) else ""
    if not eposta:
        hatalar["eposta"] = "zorunlu alan"
    elif len(eposta) > 254 or not re.fullmatch(koruma.EPOSTA_KALIBI, eposta):
        hatalar["eposta"] = "geçerli bir e-posta adresi yazın"
    d["eposta"] = eposta
    if hatalar:
        raise Hata(400, "gecersiz", "Bilgileri kontrol edin.", ek={"alanlar": hatalar})
    ham = govde.get("kalemler")
    kalemler = koruma.kalemler(ham) if ham not in (None, []) else []
    if not kalemler and not d["liste"]:
        raise Hata(400, "gecersiz", "Sipariş listeniz boş.")
    return d, kalemler


def notu(d, kalemler, musteri=None, kip=2, fren=False):
    """Taslağın notu. Bilgiler yeni açılan müşteri kartına ve taslağın alanlarına yazıldıysa (kartta) ad, e-posta, telefon
    ve adres notta yinelenmez; alanı olmayanlar (firma, işletme türü, vergi dairesi, müşteri notu) hep notta kalır."""
    kartta = bool(musteri and musteri["yeni"] and musteri["kip"] == 0 and kip == 0)
    s = ["Dijital Katalog sipariş talebi · firma girişi yapılmadan gönderildi", "", "Firma: %s" % d["firma"]]
    if not kartta:
        s += ["Yetkili: %s %s" % (d["ad"], d["soyad"]),
              "E-posta: %s (DOĞRULANMADI: forma yazıldı)" % d["eposta"], "Telefon: %s" % d["telefon"]]
    for etiket, alan in (("İşletme türü", "isletme_turu"), ("Vergi dairesi", "vergi_dairesi"), ("Vergi no", "vergi_no")):
        if d.get(alan):
            s.append("%s: %s" % (etiket, d[alan]))
    if not kartta:
        s.append("Adres: %s" % d["adres"].replace("\n", ", "))
        s.append("İlçe / İl: %s" % " / ".join(x for x in (d.get("ilce"), d["il"]) if x))
        if d.get("posta_kodu"):
            s.append("Posta kodu: %s" % d["posta_kodu"])
    if musteri:
        s.append("Müşteri kaydı: %s" % (
            "bu e-postayla müşteri kaydı var; taslağa bağlanamadı." if kip == 2 else
            "yeni açıldı; ad, e-posta, telefon ve adres müşteri kartında (e-posta doğrulanmadı)." if kartta else
            "yeni açıldı; ad, e-posta ve adres kartta, TELEFON karta yazılamadı (Shopify numarayı kabul etmedi ya da "
            "numara başka bir müşteride kayıtlı)." if musteri["yeni"] and musteri["kip"] == 1 else
            "yeni açıldı (kartta yalnız ad ve e-posta var; telefon ve adres karta yazılamadı)." if musteri["yeni"] else
            "bu e-postayla kayıtlı müşteriye bağlandı; müşteri kartı DEĞİŞTİRİLMEDİ (e-posta doğrulanmadı)."))
    elif fren:
        s.append("Müşteri kaydı: AÇILMADI (son bir saatte çok sayıda girişsiz talep geldi); bütün bilgiler bu nottadır.")
    if d.get("not"):
        s += ["", "Müşteri notu:", d["not"]]
    s += ["", "Fiyatlar Shopify'daki varsayılan fiyatlardır; toptan katalog uygulanmadı. Müşteri fiyat görmedi."]
    if d["liste"]:
        s += ["", "Elle eşlenecek satırlar (%d; taslakta 0 TL'lik özel satır):" % len(d["liste"])]
        s += ["- %d × %s%s" % (x["adet"], x["ad"], (" (%s)" % x["kod"]) if x.get("kod") else "") for x in d["liste"]]
    s += ["", "Katalogdan seçilen ürün: %d kalem" % len(kalemler), "Talep kodu: %s" % d["talep"]]
    return "\n".join(s)[:4500]


def sahip(d):
    return "misafir-%s" % ortak.eposta_ozeti(d["eposta"])


def _adres(d, telefon=True):
    adres = {"address1": d["adres"].replace("\n", ", ")[:255], "city": d["il"], "countryCode": "TR",
             "company": d["firma"][:255], "firstName": d["ad"], "lastName": d["soyad"]}
    if d.get("ilce"):
        adres["address2"] = d["ilce"]
    if d.get("posta_kodu"):
        adres["zip"] = d["posta_kodu"]
    if telefon:
        adres["phone"] = basvuru.tel_e164(d["telefon"])
    return adres


def musteri_girdisi(d, kip=0):
    """CustomerInput: ad ada, soyad soyada, e-posta e-postaya, telefon telefona, adres (firma adıyla) adrese.
    kip 1: Shopify telefonu kabul etmediyse (geçersiz ya da başka müşteride kayıtlı) telefonsuz, adresli; kip 2: yalnız ad,
    soyad, e-posta. Pazarlama izni VERİLMEZ."""
    n = ["Dijital Katalog girişsiz sipariş talebiyle açıldı. E-posta doğrulanmadı (forma yazıldı).", "Firma: %s" % d["firma"]]
    for etiket, alan in (("İşletme türü", "isletme_turu"), ("Vergi dairesi", "vergi_dairesi"), ("Vergi no", "vergi_no")):
        if d.get(alan):
            n.append("%s: %s" % (etiket, d[alan]))
    g = {"firstName": d["ad"], "lastName": d["soyad"], "email": d["eposta"], "note": "\n".join(n)[:4500],
         "tags": ["Dijital Katalog", ETIKET, basvuru.DOGRULANMADI]}
    if kip == 0:
        g["phone"] = basvuru.tel_e164(d["telefon"])
    if kip < 2:
        g["addresses"] = [_adres(d, telefon=kip == 0)]
    return g


def _fren(arka, gunluk):
    """Son bir saatte olağan dışı sayıda girişsiz talep mi geldi? Sayılamazsa fren yok (olağan akış, süreç içi sınırlar sürer)."""
    say = getattr(arka, "son_taslaklar", None)
    if say is None:                   # yerel deneme arka ucu
        return False
    try:
        dolu = say(ETIKET, FREN_SURE, FREN_SAYISI) >= FREN_SAYISI
    except ShopifyHatasi as e:
        gunluk("talep_fren_" + str(e.kod))
        return False
    if dolu:
        gunluk("talep_fren")
    return dolu


def _musteri(arka, d, gunluk):
    """Talebin müşteri kaydı -> ({"id", "yeni", "kip"} | None, fren). Siparişi ASLA düşürmez: her hata "müşterisiz devam"
    demektir; süre azaldıysa adım atlanır (asıl iş taslaktır).
    E-posta Shopify'da kayıtlıysa o müşteri kullanılır ve kartı DEĞİŞTİRİLMEZ (e-postayı yazanın o kişi olduğu doğrulanmadı).
    Kayıtlı değilse ve uygulamada write_customers varsa yeni müşteri açılır; yetki yoksa müşterisiz devam edilir."""
    fren = False
    try:
        with magaza.pay_birak(TASLAK_PAYI):
            yetki = arka.yetkiler()
            var = arka.musteri_eposta(d["eposta"]) if "read_customers" in yetki else None
            if var:
                return {"id": var["id"], "yeni": False, "kip": 2}, False
            fren = _fren(arka, gunluk)
            if fren or "write_customers" not in yetki:
                return None, fren
            for kip in (0, 1, 2):
                try:
                    return {"id": arka.musteri_olustur(musteri_girdisi(d, kip)), "yeni": True, "kip": kip}, False
                except ShopifyHatasi as e:
                    gunluk("talep_musteri_" + str(e.kod), getattr(e, "shopify_iletisi", None))
                    if e.kod == "timeout":                                  # süre azaldı: müşterisiz devam
                        return None, False
                    if any("email" in a for a in getattr(e, "alanlar", [])):    # e-posta alınmış: arama dizini gecikmiş olabilir
                        no = arka.musteri_kimlik(d["eposta"])
                        return ({"id": no, "yeni": False, "kip": 2} if no else None), False
    except Exception as e:  # noqa: BLE001 — Belirsiz dahil: müşteri açılmış olabilir, e-posta tekil olduğu için ikincisi açılmaz
        gunluk("talep_musteri_" + str(getattr(e, "kod", type(e).__name__)))
    return None, fren


def girdi(d, kalemler, musteri=None, kip=0, fren=False):
    """DraftOrderInput. kip 0: bütün alanlar (müşteri, e-posta, telefon, adresler, vergi no); kip 1: Shopify reddettiyse
    telefonsuz ve vergi no alansız; kip 2 (yalın): yalnız satırlar, not, etiketler. Bilgilerin tamamı notta kalır."""
    satirlar = [{"variantId": gid("ProductVariant", k["v"]), "quantity": k["adet"]} for k in kalemler]
    for x in d["liste"]:
        satirlar.append({"title": ("%s%s" % (x["ad"], (" (%s)" % x["kod"]) if x.get("kod") else ""))[:255],
                         "quantity": x["adet"], "requiresShipping": True, "taxable": True,
                         "originalUnitPriceWithCurrency": {"amount": "0.00", "currencyCode": "TRY"}})
    g = {"lineItems": satirlar, "note": notu(d, kalemler, musteri, kip, fren),
         "tags": ["Dijital Katalog", "Sipariş Talebi", ETIKET, "talep-%s" % d["talep"], basvuru.DOGRULANMADI],
         "customAttributes": [{"key": "talep_kodu", "value": d["talep"]}, {"key": "musteri", "value": sahip(d)},
                              {"key": "kaynak", "value": "Dijital Katalog"}, {"key": "firma", "value": d["firma"][:255]}]}
    if kip == 2:
        return g
    adres = _adres(d, telefon=kip == 0)
    g.update(email=d["eposta"], shippingAddress=adres, billingAddress=dict(adres))
    if musteri:
        g["purchasingEntity"] = {"customerId": gid("Customer", musteri["id"])}     # şirket değil: toptan katalog uygulanmaz
    if kip == 0:
        g["phone"] = basvuru.tel_e164(d["telefon"])
        g["localizedFields"] = [{"key": "TAX_CREDENTIAL_TR", "value": d["vergi_no"]}]   # taslaktaki "Kimlik / vergi no" alanı
    return g


def _olustur(arka, d, kalemler, gunluk):
    musteri, fren = _musteri(arka, d, gunluk)
    if fren:
        return arka.taslak_olustur(girdi(d, kalemler, None, 2, fren=True))
    for kip in (0, 1):
        try:
            return arka.taslak_olustur(girdi(d, kalemler, musteri, kip))
        except ShopifyHatasi as e:
            if e.kod not in ("taslak_reddedildi", "query_failed"):      # ikisi de kesin ret: hiçbir şey oluşmadı
                raise
            gunluk("talep_kip%d_%s" % (kip, e.kod), getattr(e, "shopify_iletisi", None))
    return arka.taslak_olustur(girdi(d, kalemler, musteri, 2))


def _belirsiz(talep, r, bekle):
    """409 sonuc_belirsiz. bekle varsa o kadar saniye sonra aynı kodla yeniden gönderilir: sunucu sorar, bulamazsa bir kez
    oluşturur. bekle yoksa bu hak kullanılmıştır: yeniden gönderim yalnız sorar."""
    if r.get("ikinci"):
        return 409, {"kod": "sonuc_belirsiz", "talep": talep, "ileti": (
            "Siparişinizin bize ulaşıp ulaşmadığı doğrulanamadı. Lütfen talep kodunuzu bize iletin: %s" % talep)}
    bekle = int(bekle + 0.999)
    return 409, {"kod": "sonuc_belirsiz", "talep": talep, "bekle": bekle, "ileti": (
        "Siparişinizin bize ulaşıp ulaşmadığı henüz belli değil. %d saniye sonra yeniden gönderin; aynı sipariş ikinci kez "
        "oluşturulmaz. Talep kodu: %s" % (bekle, talep))}


def gonder(arka, govde, sinir=lambda: None, gunluk=lambda *a: None):
    """-> (http durumu, gövde). sinir(): istek hakkı, gövde doğrulandıktan sonra alınır."""
    d, kalemler = dogrula(govde)
    sinir()
    talep, kim = d["talep"], sahip(d)
    r = siparis._oku(talep)
    if r:
        if r.get("musteri") != kim:
            raise Hata(400, "gecersiz", "Bu talep kodu kullanılmış. Sayfayı yenileyip yeniden deneyin.")
        if r["durum"] == "olustu":
            return siparis._olustu(talep, r["ad"])
        if r["durum"] == "suruyor":
            raise Hata(429, "suruyor", "Sipariş gönderiliyor, lütfen bekleyin.", bekle=3)
        okundu, ad = siparis._sor(arka, talep, kim)          # belirsiz: önce sorulur
        kalan = BELIRSIZ_BEKLE - (siparis._simdi() - r["zaman"])
        if not ad and (not okundu or kalan > 0 or r.get("ikinci")):
            return _belirsiz(talep, r, max(kalan, 10))
    else:
        ad = siparis._once_sor(arka, talep, kim)             # başka bir örnekte oluşturulmuş olabilir; okunamazsa 503
    if ad:
        siparis._kaydet(talep, durum="olustu", musteri=kim, ad=ad)
        return siparis._olustu(talep, ad)
    with siparis._kilit:                                     # aynı anda iki istek: yalnız biri oluşturur
        simdiki = siparis._kayitlar.get(talep)
        if simdiki and (not r or simdiki["zaman"] != r["zaman"]):
            raise Hata(429, "suruyor", "Sipariş gönderiliyor, lütfen bekleyin.", bekle=3)
        siparis._kayitlar[talep] = {"durum": "suruyor", "musteri": kim, "zaman": siparis._simdi(), "ikinci": bool(r)}
    try:
        t = _olustur(arka, d, kalemler, gunluk)
    except Belirsiz:
        siparis._kaydet(talep, durum="belirsiz", musteri=kim)
        return _belirsiz(talep, {"ikinci": bool(r)}, BELIRSIZ_BEKLE)
    except BaseException:                                    # kesin olarak oluşmadı: aynı kodla yeniden gönderilebilir
        with siparis._kilit:
            if r:
                siparis._kayitlar[talep] = dict(r)           # ikinci hak harcanmadı
            else:
                siparis._kayitlar.pop(talep, None)
        raise
    siparis._kaydet(talep, durum="olustu", musteri=kim, ad=t["ad"])
    return siparis._olustu(talep, t["ad"], 201)
