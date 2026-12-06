"""Shopify Customer Account API ile giriş (Shopify kendisi e-postaya tek kullanımlık kod gönderir).

Uygulamanın kendi istemci kimliği (SHOPIFY_CLIENT_ID) PKCE'li (S256) "public client" olarak kullanılır: belirteç isteğinde
istemci gizli değeri yok, yenileme belirteci istenmez/kullanılmaz. id_token imzası doğrulanmaz (standart kütüphanede RSA
yok): belirteç TLS ile doğrudan belirteç adresinden alınır, kimlik yalnız müşteri GraphQL yanıtından okunur. Shopify erişim
belirteci müşteri sorgusundan sonra atılır; hiçbir yere yazılmaz. Belge ve alan adları Shopify belgelerinden alınmıştır,
gerçek mağazada DENENMEDİ: ilk gerçek girişten sonra bu dosyadaki "DENENMEDİ" işaretli yerler doğrulanmalıdır.
"""
import base64
import hashlib
import json
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from canli.shopify import temizle

KAPSAM = "openid email customer-account-api:full"
KESIF_OMRU = 3600
KULLANICI = "alacam-katalog-toptan/1"

# --- Gerçek mağazada çalıştı (6 Aralık 2026): Customer Account API girişi ve müşteri sorgusu ---------------------------------------
MUSTERI_SORGUSU = """query ToptanMusteri {
  customer {
    id
    emailAddress { emailAddress }
    firstName
    lastName
    companyContacts(first: 10) {
      nodes { id company { id name } locations(first: 20) { nodes { id name } } }
    }
  }
}"""
# ----------------------------------------------------------------------------------------------------------------------


class KimlikHatasi(Exception):
    def __init__(self, kod, ayrinti=None):
        super().__init__(kod)
        self.kod = kod
        self.ayrinti = temizle(ayrinti) if ayrinti else None


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_acici = urllib.request.build_opener(_YonlendirmeYok)


def _istek(yontem, url, govde=None, basliklar=None, zaman_asimi=10):
    """-> (durum, gövde baytları). Testler bu işlevi değiştirir; ağ hatası KimlikHatasi('baglanti')."""
    req = urllib.request.Request(url, data=govde, headers=basliklar or {}, method=yontem)
    try:
        with _acici.open(req, timeout=zaman_asimi) as r:
            return r.status, r.read(200_000)
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read(20_000)
        except Exception:
            return e.code, b""
    except Exception:
        raise KimlikHatasi("baglanti") from None


def _json(durum, govde, kod):
    if durum != 200:
        raise KimlikHatasi(kod, "HTTP %s" % durum)     # gövde gizli bilgi içerebilir: yazılmaz
    try:
        d = json.loads(govde.decode("utf-8"))
    except Exception:
        raise KimlikHatasi(kod, "yanıt okunamadı") from None
    if not isinstance(d, dict):
        raise KimlikHatasi(kod, "yanıt okunamadı")
    return d


def _https(u):
    return isinstance(u, str) and re.match(r"^https://[A-Za-z0-9.-]+(:\d+)?/", u) is not None


_kesif = {}
_kesif_kilit = threading.Lock()


def kesif(shop, simdi=time.monotonic):
    """GET https://{shop}/.well-known/openid-configuration ve /.well-known/customer-account-api (süreç içi 1 saat)."""
    with _kesif_kilit:
        k = _kesif.get(shop)
        if k and simdi() - k[0] < KESIF_OMRU:
            return k[1]
    bas = {"Accept": "application/json", "User-Agent": KULLANICI}
    oid = _json(*_istek("GET", "https://%s/.well-known/openid-configuration" % shop, basliklar=bas), "kesif")
    capi = _json(*_istek("GET", "https://%s/.well-known/customer-account-api" % shop, basliklar=bas), "kesif")
    d = {"yetki": oid.get("authorization_endpoint"), "belirtec": oid.get("token_endpoint"),
         "cikis": oid.get("end_session_endpoint"), "graphql": capi.get("graphql_api")}
    if not all(_https(d[a]) for a in ("yetki", "belirtec", "graphql")):
        raise KimlikHatasi("kesif", "adresler eksik")
    with _kesif_kilit:
        _kesif[shop] = (simdi(), d)
    return d


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def pkce():
    """-> (doğrulayıcı, S256 meydan okuması). Doğrulayıcı 64 karakter (RFC 7636: 43–128)."""
    dogrulayici = secrets.token_urlsafe(48)
    return dogrulayici, _b64(hashlib.sha256(dogrulayici.encode("ascii")).digest())


def yetki_adresi(k, client_id, donus, state, meydan, nonce, eposta=None):
    p = {"client_id": client_id, "response_type": "code", "redirect_uri": donus, "scope": KAPSAM,
         "state": state, "nonce": nonce, "code_challenge": meydan, "code_challenge_method": "S256", "locale": "tr"}
    if eposta:
        p["login_hint"] = eposta        # zararsız ek: Shopify e-postayı doldurur (DENENMEDİ)
    return k["yetki"] + ("&" if "?" in k["yetki"] else "?") + urllib.parse.urlencode(p)


def kod_degistir(k, client_id, donus, kod, dogrulayici, koken):
    """authorization_code -> erişim belirteci (yalnız bellekte; çağıran müşteri sorgusundan sonra atar)."""
    govde = urllib.parse.urlencode({"grant_type": "authorization_code", "client_id": client_id,
                                    "redirect_uri": donus, "code": kod, "code_verifier": dogrulayici}).encode()
    # DENENMEDİ: public client belirteç isteğinde Origin başlığı isteyebilir (sitenin kökeni gönderilir).
    bas = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
           "User-Agent": KULLANICI, "Origin": koken}
    d = _json(*_istek("POST", k["belirtec"], govde, bas), "belirtec")
    tok = d.get("access_token")
    if not isinstance(tok, str) or not tok:
        raise KimlikHatasi("belirtec", "erişim belirteci yok")
    return tok


def _kisa(gid):
    s = str(gid or "").rsplit("/", 1)[-1]
    return s if re.fullmatch(r"[1-9]\d{0,19}", s) else None


def musteri_coz(data):
    """Customer Account API 'customer' yanıtı -> {id, eposta, ad, kisiler:[{id, sirket_id, sirket, konumlar:[{id, ad}]}]}."""
    c = (data or {}).get("customer") if isinstance(data, dict) else None
    if not isinstance(c, dict) or not _kisa(c.get("id")):
        raise KimlikHatasi("musteri", "müşteri okunamadı")
    eposta = ((c.get("emailAddress") or {}).get("emailAddress") or "").strip().lower()
    if not re.fullmatch(r"[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,}", eposta):
        raise KimlikHatasi("musteri", "e-posta yok")
    ad = " ".join(x.strip() for x in (c.get("firstName"), c.get("lastName")) if isinstance(x, str) and x.strip())
    kisiler = []
    for n in ((c.get("companyContacts") or {}).get("nodes") or [])[:10]:
        if not isinstance(n, dict) or not _kisa(n.get("id")):
            continue
        sirket = n.get("company") or {}
        konumlar = [{"id": _kisa(l.get("id")), "ad": str(l.get("name") or "")[:120]}
                    for l in ((n.get("locations") or {}).get("nodes") or []) if isinstance(l, dict) and _kisa(l.get("id"))]
        kisiler.append({"id": _kisa(n["id"]), "sirket_id": _kisa(sirket.get("id")),
                        "sirket": str(sirket.get("name") or "")[:160], "konumlar": konumlar[:20]})
    return {"id": _kisa(c["id"]), "eposta": eposta, "ad": ad[:120], "kisiler": kisiler}


def musteri(k, tok):
    """Müşteri GraphQL'i (Authorization: <belirteç>) -> musteri_coz() biçimi."""
    bas = {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": KULLANICI,
           "Authorization": tok}
    d = _json(*_istek("POST", k["graphql"], json.dumps({"query": MUSTERI_SORGUSU}).encode(), bas), "musteri")
    if d.get("errors"):
        raise KimlikHatasi("musteri", "GraphQL hatası")
    return musteri_coz(d.get("data"))
