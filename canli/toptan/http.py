"""/api/toptan?i=… yönlendirmesi (api/toptan.py ve scripts/yerel_sunucu.py aynı kodu çalıştırır). Sözleşme: SOZLESME.md.

  GET  ben | giris | donus (/toptan/donus) | urun      POST cikis | fiyat | ozet | siparis | basvuru
  yalnız yerel deneme: GET deneme-giris (örnek giriş sayfası), deneme-kutu (Shopify'a düşecek kayıtlar)
Her yanıt "Cache-Control: private, no-store" ve "X-Robots-Tag: noindex" taşır (fiyat hiçbir önbelleklenebilir yanıta
girmez). Hata gövdesi {"kod", "ileti"}; Shopify'ın ham hata metni, belirteç ya da gizli değer hiçbir yanıta yazılmaz.
"""
import hmac
import json
import re
import secrets
import sys
import time
import urllib.parse

from canli import shopify
from canli.shopify import ShopifyHatasi
from canli.toptan import basvuru, deneme, kimlik, koruma, magaza, misafir, ortak, oturum, siparis
from canli.toptan.koruma import Hata
from canli.toptan.magaza import ShopifyArka

JSON_T = "application/json; charset=utf-8"
HTML_T = "text/html; charset=utf-8"
DONUS_YOLU = "/toptan/donus"
FIYAT_SINIRI = 120
BASVURU_DENETIM = 60      # sn: başvuruda son denetimi bundan eski oturum Shopify'dan yeniden okunur

_arka = None


def arka():
    """Etkin arka uç: yerel deneme (açıldıysa ve Vercel değilse) > Shopify (ayarlar varsa) > None (giriş kapalı)."""
    global _arka
    d = deneme.etkin_arka()
    if d is not None:
        return d
    if not shopify.ayar_var():
        return None
    try:
        cfg = shopify.ayarlar()
    except ShopifyHatasi:
        return None
    if _arka is None or _arka.cfg != cfg:
        _arka = ShopifyArka(cfg)
    return _arka


# ------------------------------------------------------------------------------------------------
# Yanıt
# ------------------------------------------------------------------------------------------------
def _yaz(h, durum, govde, tur=JSON_T, cerezler=(), ek=None):
    if not isinstance(govde, (bytes, str)):
        govde = json.dumps(govde, ensure_ascii=False, separators=(",", ":"))
    if isinstance(govde, str):
        govde = govde.encode("utf-8")
    bas = {"Content-Type": tur, "Cache-Control": "private, no-store", "X-Robots-Tag": "noindex", "Vary": "Cookie, X-Alacam-Oturum",
           "X-Content-Type-Options": "nosniff", "Content-Length": str(len(govde))}
    if tur == HTML_T:
        bas.update({"Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; "
                                               "frame-ancestors 'none'; base-uri 'none'",
                    "Referrer-Policy": "no-referrer"})
    bas.update(ek or {})
    h.send_response(durum)
    for k, v in bas.items():
        h.send_header(k, v)
    for c in cerezler:
        h.send_header("Set-Cookie", c)
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(govde)


def _yonlendir(h, adres, cerezler=()):
    adres = urllib.parse.quote(adres, safe="/:?#[]@!$&'()*+,;=%-._~")     # başlık yalnız ASCII taşır (ör. /ş)
    _yaz(h, 302, b"", "text/plain; charset=utf-8", cerezler,
         {"Location": adres, "Referrer-Policy": "no-referrer"})


# Giriş kipi (sahibin kararı, 6 Aralık 2026: "Doğrulamasız olsun"): "eposta" = yalnız e-posta yazılır, Shopify'da o e-postanın
# şirketine toptan katalog atanmışsa fiyatlar açılır; e-postanın yazana ait olduğu DOĞRULANMAZ. "shopify" = Shopify'ın
# tek kullanımlık kodlu girişi (i=giris / i=donus; kod duruyor, "eposta" kipinde uçlar 404 verir). Değiştirmek için yalnız bu
# satır yeter.
GIRIS_KIPI = "eposta"
EPOSTA_KALIBI = koruma.EPOSTA_KALIBI


_KISISEL = ((re.compile(r"[^\s\"'<>()|,;:]*@[^\s\"'<>()|,;]*"), "[e-posta]"),          # yarım kalmış adres de
            (re.compile(r"\+?\d(?:[\s().\-/]{0,2}\d){6,}"), "[numara]"))                 # telefon, vergi no, müşteri no


def maskele(s):
    """Shopify'ın hata metninde yinelediği e-posta ve uzun numaralar günlüğe yazılmaz."""
    if isinstance(s, (list, tuple)):
        s = " | ".join(str(x) for x in s if x)
    s = str(s or "")
    for kalip, yerine in _KISISEL:
        s = kalip.sub(yerine, s)
    return s


def _gunluk(kod, ayrinti=None):
    """Yalnız hata kodu ve temizlenmiş kısa metin (gizli değer, belirteç, e-posta ve telefon yok)."""
    try:
        sys.stderr.write("toptan: %s%s\n" % (kod, (" (%s)" % shopify.temizle(maskele(ayrinti), 160)) if ayrinti else ""))
    except Exception:  # noqa: BLE001
        pass


def don_dogrula(don):
    """Dönüş adresi yalnız aynı sitede bir yol olabilir: tek '/' ile başlar, şema / '//' / ters bölü / boşluk yok."""
    if not isinstance(don, str) or not don or len(don) > 512:
        return "/"
    don = don.split("#", 1)[0]
    if not re.fullmatch(r"/(?![/\\])[^\\\s\x00-\x1f\x7f]*", don) or "//" in don.split("?", 1)[0]:
        return "/"
    return don


# ------------------------------------------------------------------------------------------------
# İstek bağlamı
# ------------------------------------------------------------------------------------------------
# Gömülü kip (katalog başka bir sitenin sayfasındaki çerçevede; ör. Shopify sayfası): tarayıcılar o çerçevede çerezi
# göndermez. Tarayıcı bu başlığı yollarsa oturum çerezle değil başlıkla taşınır: istekte imzalı oturum değeri (yoksa "0"),
# yanıtta yeni ya da yenilenmiş değer (çıkışta "0"). Değer çerezdekiyle aynı imzalı metindir; çerez yazılmaz, okunmaz.
OTURUM_BASLIGI = "X-Alacam-Oturum"


class Baglam:
    def __init__(self, h, a):
        self.h, self.arka = h, a
        self.cerezler = []
        host = koruma.sunucu(h)
        self.guvenli = not (koruma.yerel_host(host) and not koruma.vercelde())
        self.ip = koruma.istemci_adresi(h)
        bas = h.headers.get(OTURUM_BASLIGI)
        self.baslikli = bas is not None and len(bas) <= 4096
        self.belirtec = None           # başlıklı kipte yanıta yazılacak oturum değeri (değişmediyse None)
        if a is None:
            self.ot = None
        elif self.baslikli:
            self.ot = oturum.coz(bas.strip(), "oturum") if bas.strip() not in ("", "0") else None
        else:
            self.ot = oturum.oturum_oku(h)

    def oturum_yaz(self, veri):
        self.ot = veri
        if self.baslikli:
            self.belirtec = oturum.imzala(veri, "oturum")
            return
        self.cerezler = [c for c in self.cerezler if not c.startswith((oturum.OTURUM + "=", oturum.ISARET + "="))]
        self.cerezler += oturum.oturum_cerezleri(veri, self.guvenli)

    def oturum_sil(self):
        self.ot = None
        if self.baslikli:
            self.belirtec = "0"
        else:
            self.cerezler = oturum.cikis_cerezleri(self.guvenli)

    def baslik_eki(self, ek=None):
        """Yanıt başlıkları: başlıklı kipte değişen oturum değeri eklenir."""
        if self.baslikli and self.belirtec is not None:
            ek = dict(ek or {})
            ek[OTURUM_BASLIGI] = self.belirtec
        return ek

    def sinir(self, tur):
        koruma.sinir.al(tur, self.ip, (self.ot or {}).get("c"))

    def denetle(self, zorla=False, esik=None):
        """Şirket üyeliği ve katalog Shopify'da yeniden denetlenir (6 saatte bir; sipariş öncesinde her zaman; esik verilirse
        son denetim o kadar saniyeden eskiyse)."""
        ot = self.ot
        if not ot:
            return
        eski = esik is not None and time.time() - (ot.get("s") or 0) >= esik
        if not (zorla or eski or oturum.denetim_gerekli(ot)):
            return
        try:
            if ot.get("u"):            # doğrulamasız giriş: müşteri ve şirket her denetimde e-postadan yeniden bulunur
                m = self.arka.musteri_eposta(ot["e"])
                ot = dict(ot, c=(m or {}).get("id") or "")
                kisiler = (m or {}).get("kisiler") or []
            else:
                kisiler = self.arka.kisiler(ot["c"], ot.get("k"))
            if kisiler is None:        # bilinemiyor (yetki yok): oturumdaki konum yine de denetlenir
                kisiler = [{"id": ot["k"], "sirket_id": ot.get("fi"), "sirket": ot.get("f"),
                            "konumlar": [{"id": ot["l"], "ad": ot.get("ln")}]}] if ot.get("k") and ot.get("l") else []
            bilgi = ortak.durum_coz(self.arka, kisiler, ot["e"], taze=zorla)
        except Exception as e:  # noqa: BLE001
            _gunluk("denetim_" + getattr(e, "kod", type(e).__name__), getattr(e, "shopify_iletisi", None))
            if zorla:
                raise Hata(503, "shopify_yok", "Hesabınız şu anda doğrulanamadı. Biraz sonra yeniden deneyin.",
                           bekle=15) from None
            return                     # okunamadıysa oturum olduğu gibi kalır, sonraki istekte yeniden denenir
        self.oturum_yaz(oturum.guncelle(ot, bilgi))

    def toptan(self, zorla=False):
        """Fiyat ve sipariş uçları: oturum + durum toptan + katalogu olan konum -> konum."""
        if not self.ot:
            raise Hata(401, "giris_gerekli", "Fiyatları görmek için giriş yapın.")
        self.denetle(zorla)
        k = None
        if self.ot.get("d") == "toptan" and self.ot.get("l"):
            k = ortak.konum_al(self.arka, self.ot["l"])
            if not (k and k.get("katalog")) and not zorla:      # katalog kaldırılmış olabilir: hemen yeniden denetle
                self.denetle(True)
                k = ortak.konum_al(self.arka, self.ot["l"]) if self.ot.get("d") == "toptan" else None
        if self.ot.get("d") == "toptan" and k and k.get("katalog"):
            return k
        raise Hata(403, "toptan_degil", "Hesabınızda toptan fiyatlar açık değil.")


def _shopify_hatasi(e):
    _gunluk(e.kod, e.shopify_iletisi)
    if e.kod == "rate_limited":
        return Hata(429, "shopify_yogun", "Shopify şu anda yoğun. Biraz sonra yeniden deneyin.", bekle=5)
    if e.kod in ("taslak_reddedildi", "hesap_reddedildi"):
        return Hata(422, "reddedildi", "Shopify isteği kabul etmedi. Listeyi kontrol edip yeniden deneyin.")
    return Hata(503, "shopify_yok", "Shopify'a şu anda ulaşılamıyor. Biraz sonra yeniden deneyin.", bekle=10)


# ------------------------------------------------------------------------------------------------
# Uçlar
# ------------------------------------------------------------------------------------------------
def _ben(b, q):
    a = b.arka
    if a is None:
        return 200, {"hazir": False, "giris": False}
    b.sinir("ben")
    if not b.ot:
        return 200, {"hazir": _hazir(a), "giris": False, "kip": GIRIS_KIPI, "talep": _talep_acik(a)}
    b.denetle()
    ot = b.ot
    try:
        kdv = a.kdv_dahil()
    except Exception:  # noqa: BLE001
        kdv = None
    return 200, {"hazir": True, "giris": True, "kip": GIRIS_KIPI, "durum": ot["d"], "eposta": ot["e"],
                 "ad": "" if ot.get("u") else (ot.get("a") or ""), "dogrulanmamis": bool(ot.get("u")),
                 "firma": ot.get("f"), "konum": ot.get("ln"), "para": ot.get("p") or "TRY", "kdv_dahil": kdv,
                 "deneme": bool(a.deneme), "talep": _talep_acik(a)}


def _talep_acik(a):
    """Girişsiz sipariş talebi (i=talep) açık mı: taslak sipariş yazma yetkisi yeter (giriş kurulu olmasa da çalışır)."""
    try:
        return a is not None and "write_draft_orders" in a.yetkiler()
    except Exception:  # noqa: BLE001
        return False


def _hazir(a):
    if a is None or not oturum.anahtar_var():
        return False
    return bool(a.hazir_eposta() if GIRIS_KIPI == "eposta" else a.hazir())


def _eposta_giris(b, govde):
    """Doğrulamasız giriş: {"eposta"} -> oturum. E-posta gövdede gelir (adrese ve günlüğe yazılmaz). Müşteri yoksa ya da
    şirketi yoksa durum tanimsiz (başvuru formu), şirketi var katalogu yoksa bekliyor; fiyat yalnız toptan durumda açılır."""
    a = b.arka
    b.sinir("giris")
    if GIRIS_KIPI != "eposta" or not _hazir(a):
        raise Hata(503, "kapali", "E-postayla giriş şu anda kapalı.")
    eposta = govde.get("eposta")
    eposta = eposta.strip().lower() if isinstance(eposta, str) else ""
    if len(eposta) > 254 or not re.fullmatch(EPOSTA_KALIBI, eposta):
        raise Hata(400, "gecersiz", "Geçerli bir e-posta adresi yazın.",
                   ek={"alanlar": {"eposta": "Geçerli bir e-posta adresi yazın."}})
    musteri = a.musteri_eposta(eposta) or {"id": "", "eposta": eposta, "ad": "", "kisiler": []}
    bilgi = ortak.durum_coz(a, musteri["kisiler"], eposta)
    b.oturum_yaz(oturum.yeni(musteri, bilgi, dogrulanmamis=True))
    return 200, {"giris": True, "durum": bilgi["durum"]}


def _giris(b, q):
    don = don_dogrula(q.get("don"))
    a = b.arka
    try:
        b.sinir("giris")
    except Hata:
        return _yonlendir(b.h, don + "#toptan=hata")
    if a is None or not oturum.anahtar_var() or not a.hazir():
        return _yonlendir(b.h, don + "#toptan=hata")
    eposta = (q.get("eposta") or "").strip().lower()
    if not re.fullmatch(r"[^\s@<>\"']{1,64}@[^\s@<>\"']{1,190}\.[^\s@<>\"']{2,}", eposta):
        eposta = None
    dogrulayici, meydan = kimlik.pkce()
    state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(16)
    try:
        adres = a.giris_adresi(koruma.taban(b.h) + DONUS_YOLU, state, meydan, nonce, eposta)
    except Exception as e:  # noqa: BLE001
        _gunluk("giris_" + getattr(e, "kod", type(e).__name__), getattr(e, "ayrinti", None))
        return _yonlendir(b.h, don + "#toptan=hata")
    gc = oturum.imzala({"v": oturum.SURUM, "st": state, "vr": dogrulayici, "n": nonce, "d": don,
                        "x": int(time.time()) + oturum.GIRIS_OMRU}, "giris")
    return _yonlendir(b.h, adres, [oturum.cerez(oturum.GIRIS, gc, oturum.GIRIS_OMRU, b.guvenli)])


def _donus(b, q):
    a = b.arka
    gc = oturum.coz(oturum.cerezler(b.h).get(oturum.GIRIS), "giris")
    sil = [oturum.cerez(oturum.GIRIS, "", 0, b.guvenli)]
    don = don_dogrula(gc.get("d")) if gc else "/"
    try:
        b.sinir("donus")
    except Hata:
        return _yonlendir(b.h, don + "#toptan=hata", sil)
    st, kod = q.get("state") or "", q.get("code") or ""
    if (a is None or not gc or not isinstance(gc.get("st"), str) or not hmac.compare_digest(st, gc["st"])
            or q.get("error") or not kod or len(kod) > 2048):
        _gunluk("donus_reddedildi")
        return _yonlendir(b.h, don + "#toptan=hata", sil)
    try:
        musteri = a.musteri(kod, gc["vr"], koruma.taban(b.h) + DONUS_YOLU, koruma.taban(b.h))
        bilgi = ortak.durum_coz(a, musteri["kisiler"], musteri["eposta"])
    except Exception as e:  # noqa: BLE001
        _gunluk("donus_" + getattr(e, "kod", type(e).__name__), getattr(e, "ayrinti", None))
        return _yonlendir(b.h, don + "#toptan=hata", sil)
    b.oturum_yaz(oturum.yeni(musteri, bilgi))
    return _yonlendir(b.h, don + "#toptan=" + bilgi["durum"], sil + b.cerezler)


def _cikis(b, govde):
    b.oturum_sil()
    return 200, {"giris": False}


def _fiyat(b, govde):
    b.sinir("fiyat")
    kon = b.toptan()
    ids = govde.get("v")
    if not isinstance(ids, list) or len(ids) > FIYAT_SINIRI:
        raise Hata(400, "gecersiz", "En çok %d varyant sorulabilir." % FIYAT_SINIRI)
    ids = list(dict.fromkeys(koruma.varyant(v) for v in ids))
    ham = ortak.fiyatlar(b.arka, kon, ids) if ids else {}
    return 200, {"para": kon["katalog"].get("para") or "TRY", "kdv_dahil": b.arka.kdv_dahil(),
                 "f": {v: ortak.bicim(ham.get(v)) for v in ids}}


def _urun(b, q):
    b.sinir("urun")
    kon = b.toptan()
    v = koruma.varyant(q.get("v"))
    u = b.arka.urun(kon, v)
    sec = ortak.satir_secenekleri(u, v) if u else None
    if not sec:
        raise Hata(404, "bulunamadi", "Ürün bulunamadı.")
    for x in u["varyantlar"]:      # aynı fiyatlar ?i=fiyat önbelleğine de girer
        ortak.fiyat_onbellegi.koy((id(b.arka), kon["id"], x["v"]), x.get("fiyat"))
    return 200, {"v": v, "secenekler": sec}


def _ozet(b, govde):
    b.sinir("ozet")
    kon = b.toptan()
    return 200, siparis.ozet(b.arka, b.ot, kon, govde)


def _siparis(b, govde):
    b.sinir("gonderim")            # ön sınır; sipariş hakkı gövde doğrulandıktan sonra alınır
    kon = b.toptan(zorla=True)     # oluşturmadan önce üyelik ve katalog her zaman Shopify'da yeniden denetlenir
    return siparis.siparis(b.arka, b.ot, kon, govde, lambda: b.sinir("siparis"))


def _basvuru(b, govde):
    if not b.ot:
        raise Hata(401, "giris_gerekli", "Başvuru için önce giriş yapın.")
    b.sinir("gonderim")
    b.denetle(esik=BASVURU_DENETIM)     # bu arada şirketi açılmış (ya da silinmiş) olabilir: ikinci kayıt açılmasın, kayıp olmasın
    durum, yanit, bekliyor = basvuru.basvur(b.arka, b.ot, govde, lambda: b.sinir("basvuru"))
    if bekliyor and b.ot.get("d") != "bekliyor":
        b.oturum_yaz(oturum.guncelle(b.ot, {"durum": "bekliyor", "firma": b.ot.get("f")}))
    return durum, yanit


def _talep(b, govde):
    """Girişsiz sipariş talebi: oturum aranmaz, yanıtta fiyat yoktur (misafir.py)."""
    b.sinir("gonderim")
    if not _talep_acik(b.arka):
        raise Hata(503, "kapali", "Sipariş talebi şu anda gönderilemiyor. Listenizi WhatsApp ya da e-postayla iletebilirsiniz.")
    return misafir.gonder(b.arka, govde, lambda: b.sinir("talep"), _gunluk)


def _deneme_giris(b, q):
    st = q.get("state") or ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,64}", st):
        raise Hata(400, "gecersiz", "Giriş isteği geçersiz.")
    return _yaz(b.h, 200, deneme.giris_sayfasi(st, koruma.taban(b.h) + DONUS_YOLU, q.get("eposta")), HTML_T)


def _deneme_kutu(b, q):
    return _yaz(b.h, 200, deneme.kutu_sayfasi(b.arka), HTML_T)


GET = {"ben": _ben, "giris": _giris, "donus": _donus, "urun": _urun}
POST = {"eposta": _eposta_giris, "cikis": _cikis, "fiyat": _fiyat, "ozet": _ozet, "siparis": _siparis, "basvuru": _basvuru,
        "talep": _talep}
DENEME_GET = {"deneme-giris": _deneme_giris, "deneme-kutu": _deneme_kutu}


def isle(h):
    """Tek giriş noktası: GET, HEAD, POST."""
    parca = urllib.parse.urlsplit(h.path)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(parca.query).items() if v}
    i = q.get("i") or ("donus" if parca.path.rstrip("/").endswith(DONUS_YOLU) else "")
    b = None
    magaza.istek_basladi()         # bu istekteki bütün Shopify çağrıları tek süreyi paylaşır
    try:
        b = Baglam(h, arka())
        deneme_mi = b.arka is not None and b.arka.deneme
        get = dict(GET, **DENEME_GET) if deneme_mi else GET
        if GIRIS_KIPI == "eposta":     # Shopify girişinin uçları kullanılmıyor: kod durur, adresler kapalıdır
            get = {k: v for k, v in get.items() if k not in ("giris", "donus")}
        tablo = get if h.command in ("GET", "HEAD") else POST if h.command == "POST" else {}
        if i not in tablo:
            if i in get or i in POST:
                raise Hata(405, "yontem", "Bu istek yöntemi desteklenmiyor.")
            raise Hata(404, "bilinmeyen", "Bilinmeyen istek.")
        if h.command == "POST":
            govde = koruma.post_kontrol(h)
            if i != "cikis" and b.arka is None:
                raise Hata(503, "kapali", "Toptan giriş şu anda kapalı.")
            sonuc = tablo[i](b, govde)
        else:
            sonuc = tablo[i](b, q)
        if sonuc is not None:      # yönlendirme ve HTML yanıtları kendileri yazar
            _yaz(h, sonuc[0], sonuc[1], cerezler=b.cerezler, ek=b.baslik_eki())
    except Hata as e:
        ek = {"Retry-After": str(int(e.bekle))} if e.bekle is not None else None
        if e.durum == 405:
            ek = dict(ek or {}, Allow="POST" if i in POST else "GET, HEAD")
        _yaz(h, e.durum, e.govde(), cerezler=b.cerezler if b else (), ek=b.baslik_eki(ek) if b else ek)
    except ShopifyHatasi as e:
        x = _shopify_hatasi(e)
        ek = {"Retry-After": str(int(x.bekle))} if x.bekle is not None else None
        _yaz(h, x.durum, x.govde(), cerezler=b.cerezler if b else (), ek=b.baslik_eki(ek) if b else ek)
    except Exception as e:  # noqa: BLE001 — ayrıntı yanıta yazılmaz
        _gunluk("beklenmeyen_" + type(e).__name__)
        _yaz(h, 503, {"kod": "gecici", "ileti": "İstek şu anda tamamlanamadı. Biraz sonra yeniden deneyin.", "bekle": 10},
             cerezler=b.cerezler if b else (), ek=b.baslik_eki({"Retry-After": "10"}) if b else {"Retry-After": "10"})
    finally:
        magaza.istek_bitti()
