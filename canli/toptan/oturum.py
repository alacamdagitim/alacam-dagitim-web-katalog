"""İmzalı, durumsuz çerezler: oturum (30 gün) ve giriş (10 dk: PKCE doğrulayıcısı, state, nonce, dönüş yolu).

Anahtar sahipten yeni bir gizli değer istemez: HMAC-SHA256(SHOPIFY_CLIENT_SECRET, sabit etiket); her çerez türü bu
anahtardan ayrı bir alt anahtarla imzalanır (giriş çerezi oturum yerine geçemez). Yerel denemede (Shopify ayarı yok)
anahtar sunucu açılırken üretilir (deneme.etkinlestir). Anahtar yoksa giriş kapalıdır (hazir: false).

Biçim: base64url(sıkı JSON) "." base64url(HMAC-SHA256); karşılaştırma sabit zamanlı. Çerez okunabilir kişisel bilgi
taşır (e-posta, ad, firma): en az alan tutulur; fiyat, belirteç, Shopify erişim anahtarı asla girmez.
Oturum alanları: v sürüm, c müşteri no, e e-posta, a ad, d durum (toptan|bekliyor|tanimsiz), f firma, fi şirket no,
k şirket kişisi no, l konum no, ln konum adı, p para birimi, i verildiği an, s son Shopify denetimi, x bitiş (unix sn),
u 1 ise e-posta doğrulanmadı (yalnız e-postayla giriş: c boş olabilir, ad tutulmaz; yeniden denetim e-postayla yapılır).
"""
import base64
import hashlib
import hmac
import json
import os
import re
import time

OTURUM, GIRIS, ISARET = "alacam_toptan", "alacam_toptan_giris", "alacam_t"
OMUR = 30 * 86400
GIRIS_OMRU = 600
DENETIM_ARALIGI = 6 * 3600     # toptan oturumunun Shopify'da yeniden denetimi
BEKLEYEN_ARALIGI = 15 * 60     # bekliyor / tanimsiz: sahibin onayı (katalog ataması) çabuk görünsün
SURUM = 1
_ETIKET = b"alacam-katalog toptan-oturum v1"
_yerel_anahtar = None          # deneme.etkinlestir() koyar


def yerel_anahtar_koy(anahtar):
    global _yerel_anahtar
    _yerel_anahtar = anahtar


def _taban_anahtar():
    if _yerel_anahtar is not None:
        return _yerel_anahtar
    gizli = (os.environ.get("SHOPIFY_CLIENT_SECRET") or "").strip()
    if not gizli:
        return None
    return hmac.new(gizli.encode("utf-8"), _ETIKET, hashlib.sha256).digest()


def anahtar_var():
    return _taban_anahtar() is not None


def _alt_anahtar(tur):
    taban = _taban_anahtar()
    if taban is None:
        return None
    return hmac.new(taban, b"tur:" + tur.encode(), hashlib.sha256).digest()


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _b64_coz(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def imzala(veri, tur):
    k = _alt_anahtar(tur)
    if k is None:
        raise RuntimeError("imza anahtarı yok")
    govde = _b64(json.dumps(veri, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"))
    return govde + "." + _b64(hmac.new(k, govde.encode("ascii"), hashlib.sha256).digest())


def coz(deger, tur, simdi=None):
    """-> imzası doğru ve süresi geçmemiş veri; değilse None."""
    k = _alt_anahtar(tur)
    if k is None or not isinstance(deger, str) or len(deger) > 3000:
        return None
    m = re.fullmatch(r"([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]{43})", deger)
    if not m:
        return None
    beklenen = _b64(hmac.new(k, m.group(1).encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(beklenen, m.group(2)):
        return None
    try:
        veri = json.loads(_b64_coz(m.group(1)).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(veri, dict) or veri.get("v") != SURUM:
        return None
    simdi = time.time() if simdi is None else simdi
    x = veri.get("x")
    if not isinstance(x, (int, float)) or x <= simdi:
        return None
    return veri


# ------------------------------------------------------------------------------------------------
# Çerez başlıkları
# ------------------------------------------------------------------------------------------------
def cerezler(h):
    """Cookie başlığı -> {ad: değer} (bozuk parçalar atlanır; aynı ad iki kez gelirse ilki)."""
    out = {}
    for parca in (h.headers.get("Cookie") or "").split(";"):
        if "=" not in parca:
            continue
        ad, deger = parca.split("=", 1)
        ad, deger = ad.strip(), deger.strip().strip('"')
        if ad and ad not in out:
            out[ad] = deger
    return out


def cerez(ad, deger, omur, guvenli, http_only=True):
    parcalar = ["%s=%s" % (ad, deger), "Path=/", "Max-Age=%d" % omur, "SameSite=Lax"]
    if omur <= 0:
        parcalar.append("Expires=Thu, 01 Jan 1970 00:00:00 GMT")
    if http_only:
        parcalar.append("HttpOnly")
    if guvenli:
        parcalar.append("Secure")
    return "; ".join(parcalar)


def oturum_cerezleri(veri, guvenli):
    """Oturum + okunabilir işaret çerezi (alacam_t=1: içinde bilgi yok; ilk boyamada fiyat sütunlu düzen için).
    İşaret yalnız fiyatı açık oturumda (durum toptan) durur; bekliyor / tanimsiz oturumda silinir ki tarayıcı
    boşuna fiyat sütunlu düzeni istemesin."""
    kalan = max(1, int(veri["x"] - time.time()))
    isaret = (cerez(ISARET, "1", kalan, guvenli, http_only=False) if veri.get("d") == "toptan"
              else cerez(ISARET, "", 0, guvenli, http_only=False))
    return [cerez(OTURUM, imzala(veri, "oturum"), kalan, guvenli), isaret]


def cikis_cerezleri(guvenli):
    return [cerez(OTURUM, "", 0, guvenli), cerez(ISARET, "", 0, guvenli, http_only=False),
            cerez(GIRIS, "", 0, guvenli)]


def oturum_oku(h, simdi=None):
    return coz(cerezler(h).get(OTURUM), "oturum", simdi)


def yeni(musteri, bilgi, simdi=None, dogrulanmamis=False):
    """musteri: {id, eposta, ad}; bilgi: ortak.durum_coz() çıktısı. dogrulanmamis: yalnız e-postayla giriş (id None olabilir)."""
    simdi = int(time.time() if simdi is None else simdi)
    veri = {"v": SURUM, "c": musteri.get("id") or "", "e": musteri["eposta"], "a": musteri.get("ad") or "",
            "i": simdi, "s": simdi, "x": simdi + OMUR}
    if dogrulanmamis:
        veri["u"] = 1
        veri["a"] = ""
    return guncelle(veri, bilgi, simdi)


def guncelle(veri, bilgi, simdi=None):
    veri = {k: v for k, v in veri.items() if k not in ("d", "f", "fi", "k", "l", "ln", "p")}
    veri["d"] = bilgi["durum"]
    for alan, anahtar in (("f", "firma"), ("fi", "sirket_id"), ("k", "kisi_id"), ("l", "konum_id"),
                          ("ln", "konum"), ("p", "para")):
        if bilgi.get(anahtar):
            veri[alan] = bilgi[anahtar]
    veri["s"] = int(time.time() if simdi is None else simdi)
    return veri


def denetim_gerekli(veri, simdi=None):
    simdi = time.time() if simdi is None else simdi
    aralik = DENETIM_ARALIGI if veri.get("d") == "toptan" else BEKLEYEN_ARALIGI
    return simdi - (veri.get("s") or 0) >= aralik
