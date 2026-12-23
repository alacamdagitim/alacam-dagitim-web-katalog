"""?i=basvuru: şirketi olmayan (tanimsiz) müşterinin toptan başvurusu Shopify'a düşer; sahibin onayı = katalog ataması.

write_companies (ya da write_customers) yetkisi varsa: şirket + konum oluşturulur (katalogsuz), giriş yapan müşteri kişi
olarak atanır; başvuran bekliyor olur, sahip Shopify yönetiminde kataloğu atayınca toptan olur. Yetki yoksa ya da şirket
kesin olarak oluşturulamazsa: tek özel satırlı (0 TL "Toptan başvurusu") taslak sipariş; etiketler "Dijital Katalog",
"Toptan Başvurusu", "basvuru-<uuid>", "basvuru-e-<e-posta özeti>". Tarayıcı iki durumda da aynı yanıtı görür.
E-posta başına tek başvuru: şirket kişisi varsa (durum bekliyor) ya da o e-postanın etiketli taslağı varsa yeniden
oluşturulmaz, yine "alindi" döner.
"""
import re
import threading
import time

from canli.toptan import koruma, ortak
from canli.toptan.koruma import Hata
from canli.toptan.magaza import gid
from canli.toptan.ortak import Belirsiz

# alan: (en çok, zorunlu, çok satır)
ALANLAR = {"firma": (160, True, False), "ad": (80, True, False), "soyad": (80, True, False),
           "telefon": (25, True, False), "vergi_dairesi": (80, False, False), "vergi_no": (11, True, False),
           "il": (60, True, False), "ilce": (60, False, False), "adres": (300, True, True),
           "posta_kodu": (5, False, False), "isletme_turu": (80, False, False), "not": (1000, False, True)}
_alindi = {}              # e-posta özeti -> ("alindi" | "suruyor", an)
ALINDI_OMRU = 600         # sn: çift tıklama ve arama dizini gecikmesi için; sonrasını Shopify'daki kayıt söyler (sahip kaydı
SURUYOR_OMRU = 60         #     sildiyse yeni başvuru yeniden kaydedilir). Suruyor: yarıda kesilen istek kilitli kalmasın
_simdi = time.monotonic
_kilit = threading.Lock()


def dogrula(govde):
    """-> temiz alanlar; hatalıysa Hata(400, gecersiz, alanlar={alan: ileti})."""
    d, hatalar = alanlari_coz(govde)
    if hatalar:
        raise Hata(400, "gecersiz", "Başvuru bilgilerini kontrol edin.", ek={"alanlar": hatalar})
    return d


def alanlari_coz(govde, tuzak_iletisi="Başvuru gönderilemedi. Sayfayı yenileyip yeniden deneyin."):
    """Firma bilgisi alanları (başvuru ve girişsiz sipariş talebi ortak) -> (temiz alanlar, {alan: ileti})."""
    if govde.get("web") not in (None, ""):                  # görünmeyen bot tuzağı
        raise Hata(400, "gecersiz", tuzak_iletisi)
    talep = koruma.uuid4(govde.get("talep"))
    d, hatalar = {"talep": talep}, {}
    for ad, (en_cok, zorunlu, cok) in ALANLAR.items():
        try:
            d[ad] = koruma.metin(govde.get(ad), en_cok + (4 if ad in ("vergi_no", "posta_kodu") else 0), zorunlu, cok)
        except ValueError as e:
            hatalar[ad] = "zorunlu alan" if str(e) == "zorunlu" else str(e)
    if d.get("vergi_no") is not None:
        vn = re.sub(r"\s", "", d["vergi_no"])
        if re.fullmatch(r"\d{10,11}", vn):
            d["vergi_no"] = vn
        else:
            hatalar["vergi_no"] = "10 ya da 11 rakam olmalı"
    if d.get("telefon") is not None:
        ulke = govde.get("telefon_ulke")
        ulke = "90" if ulke is None else (ulke.strip().lstrip("+") if isinstance(ulke, str) else "?")   # eski sayfa: Türkiye
        rakam = re.sub(r"\D", "", d["telefon"])
        if not re.fullmatch(r"\+?[\d\s().-]+", d["telefon"]) or not 6 <= len(rakam) <= 15:
            hatalar["telefon"] = "geçerli bir telefon numarası girin"
        elif ulke and not re.fullmatch(r"[1-9]\d{0,3}", ulke):
            hatalar["telefon"] = "ülke kodunu seçin"
        else:
            tam, hata = tel_coz(d["telefon"], ulke)
            if hata:
                hatalar["telefon"] = hata
            else:
                d["telefon"] = tam             # buradan sonra her yerde +<ülke kodu><numara> (Shopify'ın beklediği biçim)
    if d.get("posta_kodu") is not None:
        pk = re.sub(r"\s", "", d["posta_kodu"])
        if re.fullmatch(r"\d{5}", pk):
            d["posta_kodu"] = pk
        else:
            hatalar["posta_kodu"] = "5 rakam olmalı"
    liste = govde.get("liste")
    d["liste"] = []
    if liste not in (None, []):
        if not isinstance(liste, list) or len(liste) > 50:
            hatalar["liste"] = "en çok 50 satır"
        else:
            for x in liste:
                try:
                    if not isinstance(x, dict):
                        raise ValueError
                    d["liste"].append({"ad": koruma.metin(x.get("ad"), 200, True), "kod": koruma.metin(x.get("kod"), 60),
                                       "adet": koruma.adet(x.get("adet"), 1_000_000)})
                except (ValueError, Hata):
                    hatalar["liste"] = "liste okunamadı"
                    break
    return d, hatalar


def tel_coz(tel, ulke="90"):
    """Formdaki numara + ülke kodu -> ("+<ülke kodu><numara>", None) | (None, hata iletisi).
    Numara + ya da 00 ile başlıyorsa ülke kodu numaranın içindedir (seçim yok sayılır); yoksa baştaki 0'lar atılır ve seçilen
    kod eklenir. Türkiye (+90) numarası alan koduyla 10 hane olmalıdır (2, 3, 4: sabit hat; 5: cep; 8: 850 vb.)."""
    t = (tel or "").strip()
    r = re.sub(r"\D", "", t)
    if t.startswith("+"):
        tam = r
    elif r.startswith("00"):
        tam = r[2:]
    elif not ulke:
        return None, "ülke kodunu seçin ya da numarayı + ile başlayarak yazın"
    else:
        r = r.lstrip("0")
        if ulke == "90" and len(r) == 12 and r.startswith("90"):     # "90 532 …" (artısız yazılmış ülke kodu)
            r = r[2:]
        tam = ulke + r
    if tam.startswith("90"):
        if not re.fullmatch(r"90[2-58]\d{9}", tam):
            return None, "alan koduyla 10 haneli numara yazın (ör. 532 123 45 67)"
    elif not re.fullmatch(r"[1-9]\d{7,14}", tam):
        return None, "geçerli bir telefon numarası girin"
    return "+" + tam, None


def tel_e164(tel):
    """Doğrulanmış alan zaten +… biçimindedir (alanlari_coz); değilse Türkiye numarası sayılır."""
    return tel_coz(tel)[0] or "+" + re.sub(r"\D", "", tel or "")


DOGRULANMADI = "E-posta doğrulanmadı"      # Shopify etiketi: kayıt yalnız e-posta yazılarak açılan oturumdan geldi


def notu(d, ot):
    s = ["Toptan başvurusu (Dijital Katalog)", "",
         "Firma: %s" % d["firma"], "Yetkili: %s %s" % (d["ad"], d["soyad"]), "E-posta: %s (%s)" % (ot["e"], "DOĞRULANMADI: yalnız e-posta yazılarak girildi" if ot.get("u") else "doğrulanmış giriş"),
         "Telefon: %s" % d["telefon"]]
    for etiket, alan in (("İşletme türü", "isletme_turu"), ("Vergi dairesi", "vergi_dairesi"), ("Vergi no", "vergi_no")):
        if d.get(alan):
            s.append("%s: %s" % (etiket, d[alan]))
    s.append("Adres: %s" % d["adres"].replace("\n", ", "))
    s.append("İlçe / İl: %s" % " / ".join(x for x in (d.get("ilce"), d["il"]) if x))
    if d.get("posta_kodu"):
        s.append("Posta kodu: %s" % d["posta_kodu"])
    if d.get("not"):
        s += ["", "Not:", d["not"]]
    if d["liste"]:
        s += ["", "Sipariş listesi (%d kalem):" % len(d["liste"])]
        s += ["- %d × %s%s" % (x["adet"], x["ad"], (" (%s)" % x["kod"]) if x.get("kod") else "") for x in d["liste"]]
    s += ["", "Talep kodu: %s" % d["talep"], "Müşteri no: %s" % (ot.get("c") or "yok (Shopify'da bu e-postayla müşteri yok)"),
          "Onay: Shopify yönetiminde bu şirkete toptan kataloğu atayın."]
    return "\n".join(s)[:4000]


def kayit(d, ot):
    """Arka uca giden başvuru: şirket girdisi ve yedek taslak girdisi birlikte (arka uç yetkiye göre seçer)."""
    n = notu(d, ot)
    ozet = ortak.eposta_ozeti(ot["e"])
    adres = {"address1": d["adres"].replace("\n", ", ")[:255], "city": d["il"], "countryCode": "TR",
             "phone": tel_e164(d["telefon"]), "recipient": d["firma"], "firstName": d["ad"], "lastName": d["soyad"]}
    if d.get("ilce"):
        adres["address2"] = d["ilce"]
    if d.get("posta_kodu"):
        adres["zip"] = d["posta_kodu"]
    konum = {"name": "%s · %s" % (d["firma"], d["il"]), "phone": tel_e164(d["telefon"]), "shippingAddress": adres,
             "billingSameAsShipping": True, "taxRegistrationId": d["vergi_no"], "note": n}
    musteri = str(ot.get("c") or "")
    sirket = {"company": {"name": d["firma"], "note": n, "externalId": "basvuru-%s" % d["talep"]}, "companyLocation": konum}
    if not musteri:        # Shopify'da müşteri yok (doğrulamasız girişte yeni e-posta): şirket kişisiyle birlikte oluşturulur
        sirket["companyContact"] = {"email": ot["e"], "firstName": d["ad"], "lastName": d["soyad"], "phone": tel_e164(d["telefon"])}
    etiketler = ["Dijital Katalog", "Toptan Başvurusu", "basvuru-%s" % d["talep"], "basvuru-e-%s" % ozet]
    if ot.get("u"):
        etiketler.append(DOGRULANMADI)
    return {
        "talep": d["talep"], "musteri_id": musteri, "eposta": ot["e"], "not": n,
        "sirket_girdisi": sirket,
        "taslak_girdisi": {
            "lineItems": [{"title": "Toptan başvurusu", "quantity": 1, "requiresShipping": False, "taxable": False,
                           "originalUnitPriceWithCurrency": {"amount": "0.00", "currencyCode": "TRY"}}],
            "tags": etiketler, "note": n, "email": ot["e"],
            **({"purchasingEntity": {"customerId": gid("Customer", musteri)}} if musteri else {}),
            "customAttributes": [{"key": "talep_kodu", "value": d["talep"]}, {"key": "basvuru", "value": "toptan"},
                                 {"key": "musteri", "value": musteri or "yok"}]},
    }


def basvur(arka, ot, govde, sinir=lambda: None):
    """-> (http durumu, gövde, oturum bekliyor olmalı mı). sinir(): istek hakkı, gövde doğrulandıktan sonra alınır."""
    if ot.get("d") == "toptan":
        raise Hata(409, "zaten_toptan", "Hesabınızda toptan fiyatlar zaten açık.")
    d = dogrula(govde)
    sinir()
    if ot.get("d") == "bekliyor":
        return 201, {"durum": "alindi"}, True
    ozet = ortak.eposta_ozeti(ot["e"])
    with _kilit:
        o, an = _alindi.get(ozet) or (None, 0.0)
        if o and _simdi() - an > (SURUYOR_OMRU if o == "suruyor" else ALINDI_OMRU):
            o = None
        if o == "suruyor":
            raise Hata(429, "suruyor", "Başvuru gönderiliyor, lütfen bekleyin.", bekle=3)
        if o == "alindi":
            return 201, {"durum": "alindi"}, True
        _alindi[ozet] = ("suruyor", _simdi())
    try:
        try:
            var = arka.basvuru_var(ot["e"])
        except Exception:  # noqa: BLE001 — okunamazsa da başvuru alınır (tek kayıt kuralı süreç içinde korunur)
            var = False
        if not var:
            arka.basvuru_kaydet(kayit(d, ot))
    except Belirsiz:
        with _kilit:
            _alindi.pop(ozet, None)
        raise Hata(503, "sonuc_belirsiz", "Başvurunuz alınmış olabilir; birkaç dakika sonra sayfayı yenileyin. "
                   "Yeniden göndermeniz gerekirse aynı başvuru ikinci kez oluşturulmaz.", bekle=30) from None
    except BaseException:
        with _kilit:
            _alindi.pop(ozet, None)
        raise
    with _kilit:
        if len(_alindi) > 10_000:
            _alindi.clear()
        _alindi[ozet] = ("alindi", _simdi())
    return 201, {"durum": "alindi"}, True
