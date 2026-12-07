"""Kötüye kullanıma karşı: POST kontrolleri (aynı köken, JSON, 20 KB), alan doğrulama ve süreç içi istek sınırları.

Sınırlar SÜREÇ (Vercel örneği) başınadır: kalıcı bir depo yoktur, iki örnek birbirinin sayacını görmez ve soğuk başlangıç
sayaçları sıfırlar. Asıl güvence Shopify tarafındadır (taslak siparişi yalnız katalogu olan şirket kişisi oluşturabilir).
İstemci adresi Vercel'de yalnız platformun yazdığı x-vercel-forwarded-for'dan, yerelde soketten alınır (eski uygulama:
lib/request-guard.cjs); sayaç anahtarları süreç anahtarıyla özetlenir, adres ve e-posta bellekte açık tutulmaz.
"""
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import threading
import time
from collections import deque

GOVDE_SINIRI = 20_000
_TUZ = secrets.token_bytes(16)


class Hata(Exception):
    """İstemciye dönen hata: {"kod", "ileti", ...ek}. bekle varsa Retry-After ve gövdede "bekle"."""

    def __init__(self, durum, kod, ileti, ek=None, bekle=None):
        super().__init__(kod)
        self.durum, self.kod, self.ileti, self.ek, self.bekle = durum, kod, ileti, ek or {}, bekle

    def govde(self):
        d = {"kod": self.kod, "ileti": self.ileti}
        d.update(self.ek)
        if self.bekle is not None:
            d["bekle"] = int(self.bekle)
        return d


# ------------------------------------------------------------------------------------------------
# İstek başlıkları
# ------------------------------------------------------------------------------------------------
_HOST = re.compile(r"^[A-Za-z0-9.-]+(:\d{1,5})?$")


def vercelde():
    return bool(os.environ.get("VERCEL"))


def istemci_adresi(h):
    """Vercel'de yalnız x-vercel-forwarded-for (istemcinin X-Forwarded-For'u değil); yerelde soket. IPv6 /64 tek sayılır."""
    if vercelde():
        deger = h.headers.get("x-vercel-forwarded-for") or ""
    else:
        deger = (getattr(h, "client_address", None) or ("",))[0]
    deger = str(deger).split(",")[0].strip()
    try:
        ip = ipaddress.ip_address(deger)
    except ValueError:
        return "bilinmiyor"
    if ip.version == 6:
        if ip.ipv4_mapped:
            return str(ip.ipv4_mapped)
        return str(ipaddress.ip_network("%s/64" % ip, strict=False))
    return str(ip)


def sunucu(h):
    """İsteğin geldiği alan adı (Host; Vercel'de X-Forwarded-Host). Tanınmazsa None."""
    for ad in ("X-Forwarded-Host", "Host"):
        host = (h.headers.get(ad) or "").split(",")[0].strip().lower()
        if host and _HOST.match(host):
            return host
    return None


def yerel_host(host):
    ad = re.sub(r":\d{1,5}$", "", (host or "").lower())
    return ad in ("127.0.0.1", "localhost", "[::1]") or ad.endswith(".localhost")


def taban(h):
    host = sunucu(h)
    if not host:
        return "https://alacam-dagitim-web-katalog.vercel.app"
    return "%s://%s" % ("http" if (yerel_host(host) and not vercelde()) else "https", host)


def post_kontrol(h):
    """Aynı köken + JSON + 20 KB -> çözülmüş gövde (dict). Sözleşme: SOZLESME.md, POST istekleri."""
    if (h.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
        raise Hata(403, "yasak_koken", "Bu adresten istek gönderilemez.")
    origin = (h.headers.get("Origin") or "").strip()
    m = re.fullmatch(r"(https?)://([A-Za-z0-9.-]+(?::\d{1,5})?)", origin)
    adaylar = {(h.headers.get(ad) or "").split(",")[0].strip().lower() for ad in ("Host", "X-Forwarded-Host")} - {""}
    if not m or m.group(2).lower() not in adaylar:
        raise Hata(403, "yasak_koken", "Bu adresten istek gönderilemez.")
    if not re.match(r"^application/json\s*(;|$)", (h.headers.get("Content-Type") or "").strip(), flags=re.I):
        raise Hata(415, "icerik_turu", "İstek JSON olmalı.")
    try:
        uzunluk = int(h.headers.get("Content-Length") or "0")
    except ValueError:
        raise Hata(400, "gecersiz", "İstek okunamadı.") from None
    if uzunluk > GOVDE_SINIRI:
        raise Hata(413, "cok_buyuk", "İstek çok büyük.")
    if uzunluk <= 0:
        raise Hata(400, "gecersiz", "İstek boş.")
    ham = h.rfile.read(uzunluk)
    try:
        govde = json.loads(ham.decode("utf-8"))
    except Exception:
        raise Hata(400, "gecersiz", "İstek okunamadı.") from None
    if not isinstance(govde, dict):
        raise Hata(400, "gecersiz", "İstek okunamadı.")
    return govde


# ------------------------------------------------------------------------------------------------
# Alan doğrulama
# ------------------------------------------------------------------------------------------------
_DENETIM = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u2028\u2029\u202a-\u202e\u2066-\u2069]")
_DENETIM_TEK = re.compile(r"[\x00-\x1f\x7f\u2028\u2029\u202a-\u202e\u2066-\u2069]")
UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
VARYANT = re.compile(r"^[1-9]\d{0,19}$")
EPOSTA_KALIBI = r"[^\s@<>\"'\\]{1,64}@[^\s@<>\"'\\]{1,190}\.[^\s@<>\"'\\]{2,}"
ADET_UST = 2_147_483_647     # Shopify Int (32 bit); JS güvenli tam sayısının da altında


def metin(v, en_cok, zorunlu=False, cok_satir=False):
    """-> kırpılmış metin ya da None (boş). Geçersizse ValueError(ileti)."""
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise ValueError("metin olmalı")
    if (_DENETIM if cok_satir else _DENETIM_TEK).search(v):
        raise ValueError("geçersiz karakter içeriyor")
    v = v.strip()
    if cok_satir:
        v = re.sub(r"\r\n?", "\n", v)
        v = re.sub(r"\n{3,}", "\n\n", v)
    else:
        v = re.sub(r"\s+", " ", v)
    if len(v) > en_cok:
        raise ValueError("en çok %d karakter" % en_cok)
    if zorunlu and not v:
        raise ValueError("zorunlu")
    return v or None


def uuid4(v):
    if not isinstance(v, str) or not UUID4.match(v.strip().lower()):
        raise Hata(400, "gecersiz", "Talep kodu geçersiz.")
    return v.strip().lower()


def varyant(v):
    if not isinstance(v, str) or not VARYANT.match(v):
        raise Hata(400, "gecersiz", "Varyant kimliği geçersiz.")
    return v


def adet(v, ust=ADET_UST):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1 or v > ust:
        raise Hata(400, "gecersiz", "Miktar geçersiz.")
    return v


def kurus(v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 0 or v > 9_007_199_254_740_991:
        raise Hata(400, "gecersiz", "Fiyat geçersiz.")
    return v


def kalemler(liste, fiyatli=False, en_cok=50):
    """[{v, adet[, k]}] -> doğrulanmış liste (aynı varyant iki kez olamaz)."""
    if not isinstance(liste, list) or not 1 <= len(liste) <= en_cok:
        raise Hata(400, "gecersiz", "Listede 1–%d ürün olmalı." % en_cok)
    out, gorulen = [], set()
    for k in liste:
        if not isinstance(k, dict):
            raise Hata(400, "gecersiz", "Liste okunamadı.")
        v = varyant(k.get("v"))
        if v in gorulen:
            raise Hata(400, "gecersiz", "Aynı ürün listede iki kez var.")
        gorulen.add(v)
        d = {"v": v, "adet": adet(k.get("adet"))}
        if fiyatli:
            d["k"] = kurus(k.get("k"))
        out.append(d)
    return out


# ------------------------------------------------------------------------------------------------
# Süreç içi kayan pencere sınırları
# ------------------------------------------------------------------------------------------------
DAKIKA, SAAT, GUN = 60, 3600, 86400
KURALLAR = {
    # tür: [(kapsam, pencere sn, en çok)]; kapsam: "ip" | "oturum" | "genel"
    "ben": [("ip", DAKIKA, 120), ("genel", DAKIKA, 3000)],
    "giris": [("ip", 10 * DAKIKA, 20), ("genel", DAKIKA, 120)],
    "donus": [("ip", 10 * DAKIKA, 20), ("genel", DAKIKA, 120)],
    "fiyat": [("ip", DAKIKA, 90), ("oturum", DAKIKA, 60), ("genel", DAKIKA, 600)],
    "urun": [("ip", DAKIKA, 90), ("oturum", DAKIKA, 60), ("genel", DAKIKA, 600)],
    "ozet": [("ip", DAKIKA, 30), ("oturum", DAKIKA, 20), ("genel", DAKIKA, 200)],
    "gonderim": [("ip", DAKIKA, 60), ("oturum", DAKIKA, 30), ("genel", DAKIKA, 600)],   # sipariş/başvuru ön sınırı
    # sipariş ve başvuru: hak yalnız geçerli gövdede alınır (yazım hatası düzelten kullanıcı sınıra takılmaz)
    "siparis": [("ip", 10 * DAKIKA, 20), ("ip", GUN, 60), ("oturum", 10 * DAKIKA, 10), ("oturum", GUN, 40),
                ("genel", SAAT, 200)],
    "basvuru": [("ip", 10 * DAKIKA, 10), ("ip", GUN, 30), ("oturum", 10 * DAKIKA, 5), ("oturum", GUN, 10),
                ("genel", SAAT, 60)],
    # girişsiz sipariş talebi (oturum yok): Shopify'da kayıt oluşturur, sınırlar sıkıdır
    "talep": [("ip", 10 * DAKIKA, 5), ("ip", GUN, 20), ("genel", SAAT, 60)],
}
_ILETI = {"genel": "Sistem şu anda yoğun. Biraz sonra yeniden deneyin.",
          "ip": "Kısa sürede çok istek gönderildi. Biraz sonra yeniden deneyin.",
          "oturum": "Kısa sürede çok istek gönderildi. Biraz sonra yeniden deneyin."}


class Sinirlayici:
    def __init__(self, kurallar=None, simdi=time.monotonic, en_cok_anahtar=50_000):
        self.kurallar = kurallar or KURALLAR
        self.simdi = simdi
        self.en_cok_anahtar = en_cok_anahtar
        self._olaylar = {}
        self._kilit = threading.Lock()

    @staticmethod
    def _ozet(s):
        return hmac.new(_TUZ, str(s).encode("utf-8"), hashlib.sha256).hexdigest()[:24]

    def al(self, tur, ip=None, oturum=None):
        """Bir istek hakkı alır; sınır doluysa Hata(429) fırlatır. Hak yalnız bütün kurallar izin verirse yazılır."""
        kimlik = {"ip": self._ozet(ip or "bilinmiyor"), "oturum": self._ozet(oturum) if oturum else None, "genel": "*"}
        t = self.simdi()
        with self._kilit:
            if len(self._olaylar) > self.en_cok_anahtar:
                self._olaylar.clear()
            yazilacak = []
            for kapsam, pencere, en_cok in self.kurallar.get(tur, []):
                if kimlik[kapsam] is None:
                    continue
                anahtar = (tur, kapsam, pencere, kimlik[kapsam])
                q = self._olaylar.get(anahtar)
                if q is None:
                    q = self._olaylar[anahtar] = deque()
                while q and q[0] <= t - pencere:
                    q.popleft()
                if len(q) >= en_cok:
                    bekle = max(1, int(q[0] + pencere - t + 0.999))
                    raise Hata(429, "cok_istek", _ILETI[kapsam], bekle=bekle)
                yazilacak.append(q)
            for q in yazilacak:
                q.append(t)


sinir = Sinirlayici()
