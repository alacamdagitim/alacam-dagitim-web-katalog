"""Shopify Admin API istemcisi (yalnızca standart kütüphane, yalnızca okuma).

Bağlantı eski alacam-katalog uygulamasıyla aynıdır (lib/shopify-admin.cjs):
  belirteç : POST https://{shop}/admin/oauth/access_token  (grant_type=client_credentials)
  sorgu    : POST https://{shop}/admin/api/2026-10/graphql.json  (X-Shopify-Access-Token)
Ortam: SHOPIFY_SHOP, SHOPIFY_CLIENT_ID, SHOPIFY_CLIENT_SECRET.

Ürün okuması canli/esitle.py'dedir (artımlı eşitleme). Bu modül taşıyıcıdır: belirteç, maliyet bütçesine uyan
GraphQL çağrısı (THROTTLED/429'da bekler), ham ürün biçimi, menü ve yetki sorguları. Her hata ShopifyHatasi(kod)
olarak döner; Shopify'ın hata metni temizlenerek (adres, belirteç, uzun anahtar olmadan) eklenir. Gizli değerler,
belirteç ve ham hata gövdeleri hiçbir iletiye, günlüğe ya da dönüş değerine yazılmaz.
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API_SURUM = "2026-10"
ENV = ("SHOPIFY_SHOP", "SHOPIFY_CLIENT_ID", "SHOPIFY_CLIENT_SECRET")
TOPLAM_SURE = 50.0       # bir okuma için toplam süre (Vercel işlevi 60 sn)
MAKS_MALIYET = 1000


class ShopifyHatasi(Exception):
    def __init__(self, kod, ileti="", shopify_iletisi=None):
        super().__init__(kod)
        self.kod = kod
        self.ileti = ileti or kod
        self.shopify_iletisi = temizle(shopify_iletisi) if shopify_iletisi else None   # /api/durum'da gösterilir

    def __str__(self):
        return self.kod


_GIZLI = (re.compile(r"https?://\S+"), re.compile(r"\bshp[a-z]{2}_[A-Za-z0-9]+"),
          re.compile(r"\b[A-Fa-f0-9]{32,}\b"), re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"))


def temizle(ileti, sinir=240):
    """Shopify'ın döndürdüğü hata metni -> gösterilebilir kısa metin (adres, belirteç, uzun anahtar yok)."""
    if isinstance(ileti, (list, tuple)):
        ileti = " | ".join(str(x) for x in ileti if x)
    s = str(ileti or "")
    # Belge bağlantıları (shopify.dev, sorgu dizesi olmadan) gizli değildir ve nedeni gösterir: korunur.
    korunan = []

    def koru(m):
        korunan.append(m.group(0))
        return "\x00%d\x00" % (len(korunan) - 1)
    s = re.sub(r"https://shopify\.dev/[A-Za-z0-9/_\-.#]+", koru, s)
    for r in _GIZLI:
        s = r.sub("[gizlendi]", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: korunan[int(m.group(1))], s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[:sinir] or None


def _hata_iletileri(errors):
    out = []
    for e in errors if isinstance(errors, list) else []:
        if isinstance(e, dict):
            m = e.get("message")
            c = ((e.get("extensions") or {}).get("code"))
            out.append(("%s: %s" % (c, m)) if c and m else (m or c or ""))
    return out


def ayarlar(env=None):
    env = os.environ if env is None else env
    if any(not (env.get(k) or "").strip() for k in ENV):
        raise ShopifyHatasi("configuration_missing", "Shopify bağlantı ayarları eksik.")
    shop = env["SHOPIFY_SHOP"].strip().lower()
    shop = re.sub(r"^https?://", "", shop).strip("/")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.myshopify\.com", shop):
        raise ShopifyHatasi("configuration_invalid", "Shopify mağaza adresi geçersiz.")
    return {"shop": shop, "client_id": env["SHOPIFY_CLIENT_ID"].strip(), "secret": env["SHOPIFY_CLIENT_SECRET"].strip()}


def ayar_var(env=None):
    env = os.environ if env is None else env
    return all((env.get(k) or "").strip() for k in ENV)


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # Shopify çağrıları yönlendirilmez (eski uygulama: redirect: 'error')
        return None


_acici = urllib.request.build_opener(_YonlendirmeYok)


class Istemci:
    def __init__(self, cfg, simdi=time.monotonic, bekle=time.sleep, son_tarih=None):
        self.cfg = cfg
        self.simdi = simdi
        self.bekle = bekle
        self.son_tarih = son_tarih if son_tarih is not None else simdi() + TOPLAM_SURE
        self._token = None
        self._butce = None
        self.son_maliyet = None
        self.istek_sayisi = 0

    # --- yardımcılar
    def kalan(self):
        return self.son_tarih - self.simdi()

    def _sure_kontrol(self, gerekli=0.0):
        if self.kalan() - gerekli <= 0:
            raise ShopifyHatasi("timeout", "Shopify okuma süresi doldu.")

    def _post(self, url, govde, basliklar, zaman_asimi):
        zaman_asimi = max(1.0, min(zaman_asimi, self.kalan()))
        req = urllib.request.Request(url, data=govde, headers=basliklar, method="POST")
        self.istek_sayisi += 1
        try:
            with _acici.open(req, timeout=zaman_asimi) as r:
                return r.status, dict(r.headers.items()), r.read()
        except urllib.error.HTTPError as e:
            try:
                body = e.read()
            except Exception:
                body = b""
            return e.code, dict(e.headers.items()) if e.headers else {}, body
        except Exception:
            raise ShopifyHatasi("shopify_unavailable", "Shopify bağlantısı kurulamadı.") from None

    # --- belirteç
    def token(self):
        if self._token and self.simdi() < self._token[1]:
            return self._token[0]
        self._sure_kontrol()
        govde = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": self.cfg["client_id"],
                                        "client_secret": self.cfg["secret"]}).encode()
        status, _, body = self._post("https://%s/admin/oauth/access_token" % self.cfg["shop"], govde,
                                     {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}, 10)
        if status != 200:  # gövde gizli bilgi içerebilir: okunmaz, döndürülmez
            raise ShopifyHatasi("authentication_failed", "Shopify uygulaması doğrulanamadı.")
        try:
            data = json.loads(body.decode("utf-8"))
            tok, exp = data["access_token"], float(data["expires_in"])
            if not isinstance(tok, str) or not tok or exp <= 0:
                raise ValueError
        except Exception:
            raise ShopifyHatasi("authentication_failed", "Shopify erişim yanıtı doğrulanamadı.") from None
        self._token = (tok, self.simdi() + max(0.0, exp - 60))
        return tok

    # --- maliyet bütçesi
    def _butce_bekle(self, tahmini):
        if not self._butce:
            return 0.0
        avail, rate, maks, at = self._butce
        gerekli = min(maks, (tahmini or 10) + 30)
        simdi_avail = min(maks, avail + (self.simdi() - at) * rate)
        return max(0.0, (gerekli - simdi_avail) / rate)

    def _butce_kaydet(self, body):
        try:
            cost = body["extensions"]["cost"]
            self.son_maliyet = cost.get("requestedQueryCost")
            ts = cost["throttleStatus"]
            if ts["restoreRate"] > 0 and ts["currentlyAvailable"] >= 0:
                self._butce = (float(ts["currentlyAvailable"]), float(ts["restoreRate"]),
                               float(ts["maximumAvailable"]), self.simdi())
        except Exception:
            pass

    def sorgu(self, belge, degiskenler=None, tahmini=None, yazma=False):
        """GraphQL çağrısı -> data. THROTTLED/429'da bekleyip yeniden dener (toplam süre sınırı içinde)."""
        if not yazma and not re.match(r"^\s*query\b", belge):
            raise ShopifyHatasi("query_invalid")
        throttles, yenilendi = 0, False
        while True:
            w = self._butce_bekle(tahmini)
            if w:
                self._sure_kontrol(w)
                self.bekle(w + 0.05)
            tok = self.token()
            self._sure_kontrol()
            status, headers, raw = self._post(
                "https://%s/admin/api/%s/graphql.json" % (self.cfg["shop"], API_SURUM),
                json.dumps({"query": belge, "variables": degiskenler or {}}).encode(),
                {"Content-Type": "application/json", "Accept": "application/json", "X-Shopify-Access-Token": tok}, 20)
            if status == 401 and not yenilendi:
                self._token = None
                yenilendi = True
                continue
            if status in (401, 403):
                raise ShopifyHatasi("access_denied", "Shopify erişim izni bulunamadı.")
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                body = None
            if isinstance(body, dict):
                self._butce_kaydet(body)
            errors = (body or {}).get("errors") if isinstance(body, dict) else None
            codes = []
            if isinstance(errors, list):
                codes = [((e or {}).get("extensions") or {}).get("code") for e in errors if isinstance(e, dict)]
            if status == 429 or "THROTTLED" in codes:
                ra = headers.get("Retry-After") or headers.get("retry-after") or ""
                retry = float(ra) if re.fullmatch(r"\d+(\.\d+)?", ra) else 0.0
                delay = max(0.5, retry, self._butce_bekle(tahmini), min(5.0, 0.75 * 2 ** throttles)) + 0.1
                throttles += 1
                if throttles > 8 or self.kalan() < delay + 1:
                    raise ShopifyHatasi("rate_limited", "Shopify şu anda yoğun.")
                self.bekle(delay)
                continue
            if "MAX_COST_EXCEEDED" in codes:
                raise ShopifyHatasi("max_cost_exceeded", "", _hata_iletileri(errors))
            if "ACCESS_DENIED" in codes:
                raise ShopifyHatasi("access_denied", "Shopify okuma izinleri eksik.", _hata_iletileri(errors))
            if status >= 500 or status == 0:
                raise ShopifyHatasi("shopify_unavailable", "Shopify verisi okunamadı.")
            if status != 200 or not isinstance(body, dict) or errors or not isinstance(body.get("data"), dict):
                raise ShopifyHatasi("query_failed", "Shopify sorgusu tamamlanamadı.",
                                    _hata_iletileri(errors) or ("HTTP %s" % status))
            return body["data"]


# ------------------------------------------------------------------------------------------------
# Sorgular
# ------------------------------------------------------------------------------------------------
URUN_ALANLARI = ("id handle title vendor productType tags descriptionHtml onlineStoreUrl status "
                 "options { name position }")
VARYANT_ALANLARI = "id sku barcode title selectedOptions { name value } image { url }"

VARYANT_SAYFASI = """query KatalogVaryantlari($id: ID!, $after: String) {
  product(id: $id) { variants(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes { %s } } }
}""" % VARYANT_ALANLARI
AKTIF_SAYIM = 'query KatalogAktifSayim { productsCount(query: "status:active") { count precision } }'
TOPLU_BASLAT = """mutation KatalogToplu($q: String!) {
  bulkOperationRunQuery(query: $q) { bulkOperation { id status } userErrors { field message } }
}"""
TOPLU_SIMDIKI = """query KatalogTopluSimdiki {
  currentBulkOperation(type: QUERY) { id status errorCode query url createdAt completedAt }
}"""
MENU_SORGUSU = """query KatalogMenu {
  menus(first: 25) { nodes { handle title
    items { title type url resourceId
      items { title type url resourceId
        items { title type url resourceId } } } } }
}"""
YETKI_SORGUSU = "query KatalogYetki { shop { name } currentAppInstallation { accessScopes { handle } } }"


def _kisa(gid):
    return str(gid or "").rsplit("/", 1)[-1]


def _ham(node, variants, images, collections):
    """GraphQL düğümü -> canli/urunler.py'nin 'ham ürün' biçimi."""
    opts = [{"name": o.get("name"), "position": o.get("position")} for o in node.get("options") or []
            if isinstance(o, dict)]
    names = [o["name"] for o in opts]
    vs = []
    for v in variants:
        sel = v.get("selectedOptions") or []
        by = {s.get("name"): s.get("value") for s in sel if isinstance(s, dict)}
        values = [by.get(n) for n in names] if names and all(n in by for n in names) else [s.get("value") for s in sel]
        vs.append({"id": _kisa(v.get("id")), "sku": v.get("sku"), "barcode": v.get("barcode"),
                   "title": v.get("title"), "options": values,
                   "image": (v.get("image") or {}).get("url") if isinstance(v.get("image"), dict) else None,
                   "grams": None})
    return {
        "id": _kisa(node.get("id")), "handle": node.get("handle"), "title": node.get("title"),
        "vendor": node.get("vendor"), "productType": node.get("productType"), "tags": node.get("tags") or [],
        "descriptionHtml": node.get("descriptionHtml"), "onlineStoreUrl": node.get("onlineStoreUrl"),
        "status": node.get("status"),
        "images": [u for u in images if isinstance(u, str)][:10],
        "options": opts, "variants": vs,
        "collections": [{"handle": c.get("handle"), "title": c.get("title")} for c in collections
                        if isinstance(c, dict) and c.get("handle")][:25],
    }


def _sayfa(conn):
    if not isinstance(conn, dict) or not isinstance(conn.get("nodes"), list):
        raise ShopifyHatasi("query_failed", "Sayfalama yanıtı doğrulanamadı.")
    pi = conn.get("pageInfo") or {}
    return conn["nodes"], bool(pi.get("hasNextPage")), pi.get("endCursor")


# ------------------------------------------------------------------------------------------------
# Okuma: ürünler canli/esitle.py'de (artımlı eşitleme) okunur
# ------------------------------------------------------------------------------------------------
def deneme_kaydi(yol, e):
    d = {"yol": yol, "kod": getattr(e, "kod", "beklenmeyen_hata")}
    if getattr(e, "shopify_iletisi", None):
        d["ileti"] = e.shopify_iletisi
    return d


def menu_oku(ist=None, handle="main-menu"):
    """Ana menü (3 düzey) -> [{title, url, type, items[...]}] ya da None (yetki yok / bulunamadı)."""
    try:
        ist = ist or Istemci(ayarlar())
        data = ist.sorgu(MENU_SORGUSU, tahmini=30)
    except ShopifyHatasi:
        return None
    menus = ((data or {}).get("menus") or {}).get("nodes") or []
    menu = next((m for m in menus if (m or {}).get("handle") == handle), None)
    if not menu:
        return None

    def items(lst, depth):
        out = []
        for it in lst or []:
            if not isinstance(it, dict):
                continue
            out.append({"title": it.get("title") or "", "url": it.get("url") or "", "type": it.get("type"),
                        "items": items(it.get("items"), depth + 1) if depth < 3 else []})
        return out
    return items(menu.get("items"), 1)


def aktif_sayisi(ist=None):
    """Shopify'da status'u ACTIVE olan ürün sayısı (katalogdaki ürün sayısıyla karşılaştırmak için)."""
    ist = ist or Istemci(ayarlar())
    c = (ist.sorgu(AKTIF_SAYIM, tahmini=2) or {}).get("productsCount") or {}
    return c.get("count"), c.get("precision")


def yetkiler(ist=None):
    """-> (mağaza adı, [yetkiler]); okunamazsa hata fırlatır."""
    ist = ist or Istemci(ayarlar())
    data = ist.sorgu(YETKI_SORGUSU, tahmini=3)
    scopes = sorted({(s or {}).get("handle") for s in
                     ((data.get("currentAppInstallation") or {}).get("accessScopes") or []) if (s or {}).get("handle")})
    return ((data.get("shop") or {}).get("name"), scopes)
