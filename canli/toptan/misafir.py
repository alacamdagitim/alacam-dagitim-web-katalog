"""?i=talep: firma girişi yapmamış ziyaretçinin sipariş listesi, firma bilgileriyle birlikte Shopify'a taslak sipariş düşer.

Sahibin isteği (7 Aralık 2026): "firma girişi yapmadan da taslak sipariş gönderebilmek ... firma bilgilerini vs her şeyi iste
sonra taslak sipariş olarak düşsün". Oturum gerekmez; yanıt fiyat ya da tutar TAŞIMAZ (herkese açık katalog fiyatsızdır).
Taslak Shopify'da ürünlerin varsayılan fiyatıyla açılır (şirket verilmez, toptan katalog uygulanmaz); sahip taslağı
düzenleyip müşteriye döner. Firma bilgileri başvuru formunun alanlarıdır (basvuru.ALANLAR) + e-posta; e-posta doğrulanmaz.
Varyant kimliği olmayan liste satırları (eski kayıtlar) 0 TL'lik özel satır olarak eklenir ve notta ayrıca sayılır.
Etiketler: "Dijital Katalog", "Sipariş Talebi", "Girişsiz talep", "talep-<uuid>", "E-posta doğrulanmadı".
Yineleme koruması siparis.py ile ortaktır (süreç içi kayıt + Shopify'da "talep-<uuid>" etiketli taslak araması); sahiplik
e-postanın özetiyle tutulur. Shopify taslağı adres ya da e-posta yüzünden reddederse (kesin ret: hiçbir şey oluşmadı) aynı
talep bu alanlar olmadan bir kez daha denenir; bilgilerin tamamı notta zaten vardır.
Kötüye kullanım: giriş olmadığı için sınırlar sıkıdır (koruma.KURALLAR["talep"]), görünmeyen "web" alanı bot tuzağıdır.
"""
import re
import threading
import time

from canli.shopify import ShopifyHatasi
from canli.toptan import basvuru, koruma, ortak, siparis
from canli.toptan.koruma import Hata
from canli.toptan.magaza import gid
from canli.toptan.ortak import Belirsiz

ETIKET = "Girişsiz talep"
_kilit = threading.Lock()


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


def notu(d, kalemler):
    s = ["Dijital Katalog sipariş talebi · firma girişi yapılmadan gönderildi", "",
         "Firma: %s" % d["firma"], "Yetkili: %s %s" % (d["ad"], d["soyad"]),
         "E-posta: %s (DOĞRULANMADI: forma yazıldı)" % d["eposta"], "Telefon: %s" % d["telefon"]]
    for etiket, alan in (("İşletme türü", "isletme_turu"), ("Vergi dairesi", "vergi_dairesi"), ("Vergi no", "vergi_no")):
        if d.get(alan):
            s.append("%s: %s" % (etiket, d[alan]))
    s.append("Adres: %s" % d["adres"].replace("\n", ", "))
    s.append("İlçe / İl: %s" % " / ".join(x for x in (d.get("ilce"), d["il"]) if x))
    if d.get("posta_kodu"):
        s.append("Posta kodu: %s" % d["posta_kodu"])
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


def girdi(d, kalemler, yalin=False):
    """DraftOrderInput. yalin: Shopify adresi / e-postayı kabul etmediyse yalnız satırlar, not, etiketler."""
    satirlar = [{"variantId": gid("ProductVariant", k["v"]), "quantity": k["adet"]} for k in kalemler]
    for x in d["liste"]:
        satirlar.append({"title": ("%s%s" % (x["ad"], (" (%s)" % x["kod"]) if x.get("kod") else ""))[:255],
                         "quantity": x["adet"], "requiresShipping": True, "taxable": True,
                         "originalUnitPriceWithCurrency": {"amount": "0.00", "currencyCode": "TRY"}})
    g = {"lineItems": satirlar, "note": notu(d, kalemler),
         "tags": ["Dijital Katalog", "Sipariş Talebi", ETIKET, "talep-%s" % d["talep"], basvuru.DOGRULANMADI],
         "customAttributes": [{"key": "talep_kodu", "value": d["talep"]}, {"key": "musteri", "value": sahip(d)},
                              {"key": "kaynak", "value": "Dijital Katalog"}, {"key": "firma", "value": d["firma"][:255]}]}
    if yalin:
        return g
    adres = {"address1": d["adres"].replace("\n", ", ")[:255], "city": d["il"], "countryCode": "TR",
             "company": d["firma"][:255], "firstName": d["ad"], "lastName": d["soyad"]}
    if d.get("ilce"):
        adres["address2"] = d["ilce"]
    if d.get("posta_kodu"):
        adres["zip"] = d["posta_kodu"]
    g.update(email=d["eposta"], shippingAddress=adres, billingAddress=dict(adres))
    return g


def _olustur(arka, d, kalemler, gunluk):
    try:
        return arka.taslak_olustur(girdi(d, kalemler))
    except ShopifyHatasi as e:
        if e.kod != "taslak_reddedildi":
            raise
        gunluk("talep_yalin", getattr(e, "shopify_iletisi", None))      # kesin ret: hiçbir şey oluşmadı, yalın girdi denenir
    return arka.taslak_olustur(girdi(d, kalemler, yalin=True))


def gonder(arka, govde, sinir=lambda: None, gunluk=lambda *a: None):
    """-> (http durumu, gövde). sinir(): istek hakkı, gövde doğrulandıktan sonra alınır."""
    d, kalemler = dogrula(govde)
    sinir()
    talep, kim = d["talep"], sahip(d)
    with siparis._kilit:
        r = dict(siparis._kayitlar.get(talep) or {})
    if r:
        if r.get("musteri") != kim:
            raise Hata(400, "gecersiz", "Bu talep kodu kullanılmış. Sayfayı yenileyip yeniden deneyin.")
        if r["durum"] == "olustu":
            return siparis._olustu(talep, r["ad"])
        if r["durum"] == "suruyor":
            raise Hata(429, "suruyor", "Sipariş gönderiliyor, lütfen bekleyin.", bekle=3)
        ad = siparis._yokla(arka, talep, kim)                # belirsiz: yalnız sorulur, asla yeniden oluşturulmaz
        if ad:
            siparis._kaydet(talep, durum="olustu", musteri=kim, ad=ad)
            return siparis._olustu(talep, ad)
        return 409, {"kod": "sonuc_belirsiz", "ileti": siparis.BELIRSIZ_ILETI, "talep": talep}
    ad = siparis._yokla(arka, talep, kim)                    # başka bir örnekte oluşturulmuş olabilir
    if ad:
        siparis._kaydet(talep, durum="olustu", musteri=kim, ad=ad)
        return siparis._olustu(talep, ad)
    with siparis._kilit:
        if talep in siparis._kayitlar:
            raise Hata(429, "suruyor", "Sipariş gönderiliyor, lütfen bekleyin.", bekle=3)
        siparis._kayitlar[talep] = {"durum": "suruyor", "musteri": kim, "zaman": time.time()}
    try:
        t = _olustur(arka, d, kalemler, gunluk)
    except Belirsiz:
        siparis._kaydet(talep, durum="belirsiz", musteri=kim)
        return 409, {"kod": "sonuc_belirsiz", "ileti": siparis.BELIRSIZ_ILETI, "talep": talep}
    except BaseException:
        with siparis._kilit:
            siparis._kayitlar.pop(talep, None)               # kesin olarak oluşmadı: aynı kodla yeniden gönderilebilir
        raise
    siparis._kaydet(talep, durum="olustu", musteri=kim, ad=t["ad"])
    return siparis._olustu(talep, t["ad"], 201)
