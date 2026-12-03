"""api/katalog.py ve api/durum.py'nin ortak HTTP mantığı (Vercel ve scripts/yerel_sunucu.py aynı kodu çalıştırır).

Yanıt biçimleri CANLI-MIMARI.md > "Yanıt biçimleri" bölümünde yazılıdır.
Katalog sayfası hiçbir koşulda 500 dönmez: hata olursa bu süreçteki son sağlam yanıt, o da yoksa yedek veriyle
kurulan yanıt, o da olmazsa en sade bir yanıt döner.
"""
import gzip
import json
import re
import time
import urllib.parse
import urllib.request
import zlib

from canli import derle, shopify

ONBELLEK = "public, s-maxage=60, stale-while-revalidate=604800"
JSON_T = "application/json; charset=utf-8"
HTML_T = "text/html; charset=utf-8"
CSS_T = "text/css; charset=utf-8"
SINIR = 4_000_000            # Vercel yanıt sınırı 4,5 MB; her yanıt 4 MB altında tutulur
PARCA = 3_000_000            # sıkıştırma kabul etmeyen istemci için kitap HTML parçası
TOPLAM = 55.0                # işlev süresi 60 sn

_son_saglam = {}             # p -> (gövde, tür, kaynak)


def _json(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def gonder(h, durum, govde, tur, kaynak=None, ek=None, onbellek=ONBELLEK):
    if isinstance(govde, str):
        govde = govde.encode("utf-8")
    basliklar = {"Content-Type": tur, "Cache-Control": onbellek, "Vary": "Accept-Encoding",
                 "X-Content-Type-Options": "nosniff", "Access-Control-Allow-Origin": "*"}
    if kaynak:
        basliklar["X-Katalog-Kaynak"] = kaynak
    basliklar.update(ek or {})
    if "gzip" in (h.headers.get("Accept-Encoding") or "").lower() and len(govde) > 1024:
        govde = gzip.compress(govde, compresslevel=6)
        basliklar["Content-Encoding"] = "gzip"
    basliklar["Content-Length"] = str(len(govde))
    h.send_response(durum)
    for k, v in basliklar.items():
        h.send_header(k, v)
    h.end_headers()
    if h.command != "HEAD":
        h.wfile.write(govde)


def _gzip_kabul(h):
    return "gzip" in (h.headers.get("Accept-Encoding") or "").lower()


def _sorgu(h):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query)
    return {k: v[0] for k, v in q.items() if v}


# ------------------------------------------------------------------------------------------------
# ?p=veri
# ------------------------------------------------------------------------------------------------
def veri_govdesi(veri):
    urunler = veri["urunler"]
    d = {"kaynak": veri.get("kaynak"), "zaman": veri.get("zaman"), "surum": veri.get("surum")}
    if veri.get("hata_kodu"):
        d["hata_kodu"] = veri["hata_kodu"]
    if veri.get("tani"):
        d["tani"] = veri["tani"]
    d.update(menu_metni=veri.get("menu_metni"), urun=len(urunler), satir=sum(len(p.get("rows") or []) for p in urunler),
             urunler=urunler)
    b = _json(d)
    # 4 MB sınırı: önce açıklamalar kısalır, sonra madde işaretleri azalır (ürün ve satır asla atılmaz)
    for adim, (dl, bl) in enumerate(((600, 12), (300, 6), (120, 3), (0, 0)), 1):
        if len(b) <= SINIR:
            break
        kis = []
        for p in urunler:
            q = dict(p)
            q["description"] = (p.get("description") or "")[:dl]
            q["bullets"] = (p.get("bullets") or [])[:bl]
            kis.append(q)
        d["urunler"] = kis
        d["kirpildi"] = adim
        b = _json(d)
    return b


# ------------------------------------------------------------------------------------------------
# Sayfa işlevleri veriyi önce kendi ?p=veri adresinden (CDN önbelleği) alır
# ------------------------------------------------------------------------------------------------
_HOST = re.compile(r"^[A-Za-z0-9.-]+(:\d{1,5})?$")


def kendi_verisi(h, zaman_asimi):
    host = (h.headers.get("X-Forwarded-Host") or h.headers.get("Host") or "").split(",")[0].strip()
    if not host or not _HOST.match(host) or zaman_asimi < 2:
        return None
    yerel = host.split(":")[0] in ("127.0.0.1", "localhost", "[::1]") or host.split(":")[0].endswith(".localhost")
    url = "%s://%s/api/katalog?p=veri" % ("http" if yerel else "https", host)
    req = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "gzip",
                                               "User-Agent": "alacam-katalog-ic/1"})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            if r.status != 200:
                return None
            raw = r.read()
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                raw = zlib.decompress(raw, 16 + zlib.MAX_WBITS)
        return derle.veri_dogrula(json.loads(raw.decode("utf-8")))
    except Exception:  # noqa: BLE001
        return None


def _veri(h, t0):
    v = kendi_verisi(h, min(20.0, TOPLAM - (time.monotonic() - t0) - 25))
    if v is not None:
        return v
    kalan = TOPLAM - (time.monotonic() - t0) - 10   # yapı ve sayfa üretimi için ~10 sn bırak
    if kalan < 8:
        return derle.veri_al(yedek_zorla=True)
    return derle.veri_al(son_tarih=time.monotonic() + kalan)


# ------------------------------------------------------------------------------------------------
# /api/katalog
# ------------------------------------------------------------------------------------------------
def _kitap_govdesi(k, h, parca):
    """Sıkıştırma kabul eden istemciye tek JSON; etmeyene ve gövde 4 MB'ı aşıyorsa HTML parçalara bölünür."""
    tam = dict(k, parca=1, parca_sayisi=1)
    b = _json(tam)
    if len(b) <= SINIR or _gzip_kabul(h):
        return b if parca in (None, "1") else _json({"meta": k.get("meta"), "parca": 1, "parca_sayisi": 1, "html": ""})
    parcalar, cur = [], []
    boy = 0
    for sec in re.split(r"(?<=</section>)", k.get("html") or ""):
        if cur and boy + len(sec) > PARCA:
            parcalar.append("".join(cur))
            cur, boy = [], 0
        cur.append(sec)
        boy += len(sec.encode("utf-8"))
    parcalar.append("".join(cur))
    try:
        i = max(1, min(len(parcalar), int(parca or 1)))
    except ValueError:
        i = 1
    if i == 1:
        return _json(dict(k, html=parcalar[0], parca=1, parca_sayisi=len(parcalar)))
    return _json({"meta": k.get("meta"), "parca": i, "parca_sayisi": len(parcalar), "html": parcalar[i - 1]})


def _katalog_uret(h, p, q, veri):
    """-> (durum, gövde, tür)"""
    if p == "kitap":
        return 200, _kitap_govdesi(derle.kitap(veri), h, q.get("parca")), JSON_T
    if p == "ana":
        return 200, derle.ana(veri), HTML_T
    if p == "arama":
        return 200, derle.arama(veri), JSON_T
    if p == "css":
        return 200, derle.liste_css(veri), CSS_T
    m = re.fullmatch(r"bolum-(\d{1,2})", p)
    if m:
        b = derle.bolum(veri, m.group(1))
        if b is None:
            return 404, _json({"hata": "bolum_yok", "p": p}), JSON_T
        return 200, b, HTML_T
    return 404, _json({"hata": "bilinmeyen_sayfa", "gecerli": ["veri", "kitap", "ana", "bolum-NN", "arama", "css"]}), JSON_T


def katalog_get(h):
    t0 = time.monotonic()
    q = _sorgu(h)
    p = (q.get("p") or "kitap").strip().lower()
    anahtar = p if p != "kitap" else "kitap:%s" % (q.get("parca") or "1")
    try:
        if p == "veri":
            veri = derle.veri_al(son_tarih=t0 + 50)
            durum, govde, tur = 200, veri_govdesi(veri), JSON_T
        else:
            veri = _veri(h, t0)
            durum, govde, tur = _katalog_uret(h, p, q, veri)
        ek = {"X-Katalog-Surum": str(veri.get("surum") or "")}
        if veri.get("hata_kodu"):
            ek["X-Katalog-Hata"] = str(veri["hata_kodu"])
        if durum == 200:
            _son_saglam[anahtar] = (govde, tur, veri.get("kaynak"), ek)
        return gonder(h, durum, govde, tur, veri.get("kaynak"), ek)
    except Exception:  # noqa: BLE001 — katalog sayfası 500 dönmez
        pass
    if anahtar in _son_saglam:
        govde, tur, kaynak, ek = _son_saglam[anahtar]
        return gonder(h, 200, govde, tur, kaynak, dict(ek, **{"X-Katalog-Durum": "son-saglam"}))
    try:
        veri = derle.veri_al(yedek_zorla=True)
        if p == "veri":
            durum, govde, tur = 200, veri_govdesi(veri), JSON_T
        else:
            durum, govde, tur = _katalog_uret(h, p, q, veri)
        return gonder(h, durum, govde, tur, "yedek", {"X-Katalog-Durum": "yedek-derleme"})
    except Exception:  # noqa: BLE001
        pass
    sade = {"hata": "gecici", "kaynak": "yedek"} if p in ("veri", "kitap", "arama") else None
    if sade is not None:
        return gonder(h, 200, _json(dict(sade, urunler=[]) if p == "veri" else sade), JSON_T, "yedek",
                      onbellek="public, s-maxage=10")
    return gonder(h, 200, "<p>Katalog birkaç saniye içinde yüklenecek.</p>", HTML_T, "yedek",
                  onbellek="public, s-maxage=10")


# ------------------------------------------------------------------------------------------------
# /api/durum
# ------------------------------------------------------------------------------------------------
def durum_get(h):
    t0 = time.monotonic()
    d = {"zaman": derle.simdi_iso()}
    sh = {"ayar_var": shopify.ayar_var(), "erisilebilir": False, "hata_kodu": None, "yetkiler": None}
    # Yalnızca değişken ADLARI ve var/yok bilgisi; değerler hiçbir zaman yazılmaz.
    try:
        import os as _os
        sh["degiskenler"] = {k: ("var" if (_os.environ.get(k) or "").strip() else "yok") for k in shopify.ENV}
        sh["benzer_adlar"] = sorted(k for k in _os.environ
                                    if "SHOPIFY" in k.upper() and k not in shopify.ENV)[:10]
        d["ortam"] = {"vercel_env": _os.environ.get("VERCEL_ENV"),
                      "surum_kaydi": (_os.environ.get("VERCEL_GIT_COMMIT_SHA") or "")[:7] or None,
                      "yayin_kimligi": (_os.environ.get("VERCEL_DEPLOYMENT_ID") or "")[-8:] or None}
    except Exception:  # noqa: BLE001
        pass
    if sh["ayar_var"]:
        try:
            ist = shopify.Istemci(shopify.ayarlar(), son_tarih=time.monotonic() + 12)
            ad, scopes = shopify.yetkiler(ist)
            sh.update(erisilebilir=True, magaza=ad, yetkiler=scopes,
                      eksik_yetki=[s for s in ("read_products", "read_publications") if s not in scopes
                                   and s.replace("read_", "write_") not in scopes],
                      menu_yetkisi=any(s.endswith("online_store_navigation") for s in scopes))
        except shopify.ShopifyHatasi as e:
            sh["hata_kodu"] = e.kod
        except Exception:  # noqa: BLE001
            sh["hata_kodu"] = "beklenmeyen_hata"
    else:
        sh["hata_kodu"] = "configuration_missing"
    try:
        veri = kendi_verisi(h, 15.0)
        veri_yolu = "kendi-onbellek"
        if veri is None:
            veri = derle.veri_al(son_tarih=time.monotonic() + max(5.0, TOPLAM - 10 - (time.monotonic() - t0)))
            veri_yolu = "surec-ici"
        y = derle.yapi(veri)
        ym = y.get("meta", {})
        aile = ym.get("aile")
        d.update(kaynak=veri.get("kaynak"), veri_yolu=veri_yolu, son_esitleme=veri.get("zaman"), surum=veri.get("surum"),
                 veri_hata_kodu=veri.get("hata_kodu"), shopify_okumasi=veri.get("tani"),
                 sayilar={"urun": len(veri["urunler"]), "satir": sum(len(p.get("rows") or []) for p in veri["urunler"]),
                          "bolum": ym.get("bolum"), "yaprak": ym.get("yaprak"), "aile": aile,
                          "sayfa_tahmini": ym.get("sayfa_tahmini")},
                 menu_kaynagi="shopify" if veri.get("menu_metni") else "dosya",
                 kontrol=ym.get("kontrol"), uyari_sayisi=len(ym.get("uyarilar") or []),
                 uyarilar=(ym.get("uyarilar") or [])[:20])
        k = derle._onbellek.get(("kitap", veri.get("surum")))
        if k:
            d["sayilar"]["kitap_sayfa"] = k.get("sayfa_sayisi")
    except Exception:  # noqa: BLE001
        d["veri_hatasi"] = True
    sh.update({k: v for k, v in derle.son_durum().items() if k not in sh or sh[k] is None})
    d["shopify"] = sh
    d["sure_sn"] = round(time.monotonic() - t0, 2)
    return gonder(h, 200, _json(d), JSON_T, d.get("kaynak"), onbellek="no-store")
