"""Shopify Admin API istemcisi (yalnızca standart kütüphane, yalnızca okuma).

Bağlantı eski alacam-katalog uygulamasıyla aynıdır (lib/shopify-admin.cjs):
  belirteç : POST https://{shop}/admin/oauth/access_token  (grant_type=client_credentials)
  sorgu    : POST https://{shop}/admin/api/2026-10/graphql.json  (X-Shopify-Access-Token)
Ortam: SHOPIFY_SHOP, SHOPIFY_CLIENT_ID, SHOPIFY_CLIENT_SECRET.

Ürünler önce toplu işlemle (bulkOperationRunQuery; oran sınırına takılmaz, ~1 300 ürün tek dosya) okunur;
toplu işlem kullanılamazsa sayfalı sorguya düşülür (maliyet bütçesine uyar, THROTTLED/429'da bekler,
sorgu maliyeti 1 000 puanı aşarsa sayfa küçültülür). Her hata ShopifyHatasi(kod) olarak döner; gizli değerler,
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

# Toplu işlem: bağlantılar edges/node ile yazılır, first gerekmez (iç içe en çok 2 düzey, 3 iç bağlantı).
TOPLU_SORGU = """
{
  products(query: "status:active") {
    edges { node {
      %s
      images { edges { node { id url } } }
      variants { edges { node { %s } } }
      collections { edges { node { id handle title } } }
    } }
  }
}
""" % (URUN_ALANLARI, VARYANT_ALANLARI)

# Sayfalı sorgu (yedek yol). Tahmini maliyet: ürün başına 1 + options 1 + images(10) 2+10 + variants(V) 2+3V
# + collections(25) 2+25 = 43 + 3V; V=10 için ~73 puan. Sayfa P ürün: 2 + 73P <= 1000  ->  P = 12.
SAYFA_URUN = 12
SAYFA_VARYANT = 10
URUN_SAYFASI = """query KatalogUrunleri($after: String, $n: Int!, $v: Int!) {
  products(first: $n, after: $after, query: "status:active", sortKey: ID) {
    pageInfo { hasNextPage endCursor }
    nodes {
      %s
      images(first: 10) { nodes { url } }
      variants(first: $v) { pageInfo { hasNextPage endCursor } nodes { %s } }
      collections(first: 25) { nodes { handle title } }
    }
  }
}""" % (URUN_ALANLARI, VARYANT_ALANLARI)
# Varyant sayfası: 1 + 2 + 100 x 3 = 303 puan.
VARYANT_SAYFASI = """query KatalogVaryantlari($id: ID!, $after: String) {
  product(id: $id) { variants(first: 100, after: $after) { pageInfo { hasNextPage endCursor } nodes { %s } } }
}""" % VARYANT_ALANLARI

TOPLU_BASLAT = """mutation KatalogToplu($q: String!) {
  bulkOperationRunQuery(query: $q) { bulkOperation { id status } userErrors { field message } }
}"""
TOPLU_DURUM = """query KatalogTopluDurum($id: ID!) {
  node(id: $id) { ... on BulkOperation { id status errorCode objectCount url partialDataUrl } }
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
# Okuma yolları
# ------------------------------------------------------------------------------------------------
TOPLU_TAZE = 300.0  # sn: bu kadar yeni biten toplu okuma yeniden başlatılmaz


def _yas_sn(iso):
    from datetime import datetime, timezone
    try:
        t = datetime.strptime(str(iso).replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
        return (datetime.now(timezone.utc) - t).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def _toplu_oku(ist):
    """bulkOperationRunQuery -> JSONL. Çalışan aynı sorgu varsa onu bekler; yeni bitmişse sonucunu kullanır."""
    op_id = None
    try:
        cur = (ist.sorgu(TOPLU_SIMDIKI) or {}).get("currentBulkOperation")
    except ShopifyHatasi as e:
        tum_urunleri_oku.son_denemeler.append(deneme_kaydi("toplu_simdiki", e))
        if e.kod in ("timeout", "authentication_failed", "shopify_unavailable"):
            raise
        cur = None
    ayni = isinstance(cur, dict) and re.sub(r"\s+", "", cur.get("query") or "") == re.sub(r"\s+", "", TOPLU_SORGU)
    if ayni and cur.get("status") in ("CREATED", "RUNNING"):
        op_id = cur.get("id")
    elif ayni and cur.get("status") == "COMPLETED" and cur.get("url") and _yas_sn(cur.get("completedAt")) < TOPLU_TAZE:
        # önceki istekte süreye sığmayan toplu okuma bu arada bitmiş: sonucunu kullan
        return _jsonl_indir(ist, cur["url"])
    if op_id is None:
        data = ist.sorgu(TOPLU_BASLAT, {"q": TOPLU_SORGU}, yazma=True)
        res = data.get("bulkOperationRunQuery") or {}
        if res.get("userErrors") or not (res.get("bulkOperation") or {}).get("id"):
            ue = ["%s%s" % (("/".join(map(str, u.get("field") or [])) + ": ") if u.get("field") else "", u.get("message"))
                  for u in res.get("userErrors") or [] if isinstance(u, dict)]
            raise ShopifyHatasi("bulk_rejected", "Toplu okuma başlatılamadı.", ue or "bulkOperation boş")
        op_id = res["bulkOperation"]["id"]
    aralik = 1.0
    while True:
        node = (ist.sorgu(TOPLU_DURUM, {"id": op_id}, tahmini=2) or {}).get("node") or {}
        st = node.get("status")
        if st == "COMPLETED":
            url = node.get("url")
            if not url:  # hiç nesne yok (mağazada etkin ürün yok)
                return []
            return _jsonl_indir(ist, url)
        if st in ("FAILED", "CANCELED", "CANCELING", "EXPIRED") or st is None:
            raise ShopifyHatasi("bulk_failed", "Toplu okuma tamamlanamadı.",
                                "status=%s errorCode=%s" % (st, node.get("errorCode")))
        ist._sure_kontrol(aralik + 3)
        ist.bekle(aralik)
        aralik = min(3.0, aralik * 1.5)


def _jsonl_indir(ist, url):
    if not url.startswith("https://"):
        raise ShopifyHatasi("bulk_failed")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "*/*"}),
                                    timeout=max(2.0, min(30.0, ist.kalan()))) as r:
            raw = r.read()
    except Exception:
        raise ShopifyHatasi("bulk_download_failed", "Toplu okuma dosyası indirilemedi.") from None
    urunler, sira, varyant, gorsel, koleksiyon = {}, [], {}, {}, {}
    for line in raw.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            o = json.loads(line)
        except ValueError:
            continue
        gid = str(o.get("id") or "")
        parent = o.get("__parentId")
        if "/Product/" in gid and not parent:
            urunler[gid] = o
            sira.append(gid)
        elif "/ProductVariant/" in gid:
            varyant.setdefault(parent, []).append(o)
        elif "/Collection/" in gid:
            koleksiyon.setdefault(parent, []).append(o)
        elif parent and o.get("url"):
            gorsel.setdefault(parent, []).append(o.get("url"))
    return [_ham(urunler[g], varyant.get(g, []), gorsel.get(g, []), koleksiyon.get(g, [])) for g in sira]


def _sayfali_oku(ist):
    out, after, n, seen = [], None, SAYFA_URUN, set()
    while True:
        try:
            data = ist.sorgu(URUN_SAYFASI, {"after": after, "n": n, "v": SAYFA_VARYANT}, tahmini=2 + n * 73)
        except ShopifyHatasi as e:
            if e.kod == "max_cost_exceeded" and n > 1:
                n = max(1, n // 2)
                continue
            raise
        if ist.son_maliyet and ist.son_maliyet > 0:  # gerçek maliyete göre sayfayı ayarla (1 000 sınırının altında)
            n = max(1, min(50, int(n * (MAKS_MALIYET * 0.9) / ist.son_maliyet)))
        nodes, more, cursor = _sayfa((data or {}).get("products"))
        for node in nodes:
            if not isinstance(node, dict):
                continue
            vnodes, vmore, vcur = _sayfa(node.get("variants"))
            vs = list(vnodes)
            vseen = set()
            while vmore and vcur and vcur not in vseen:  # çok varyantlı ürün (ör. 180 varyant)
                vseen.add(vcur)
                vd = ist.sorgu(VARYANT_SAYFASI, {"id": node.get("id"), "after": vcur}, tahmini=303)
                vnodes, vmore, vcur = _sayfa(((vd or {}).get("product") or {}).get("variants"))
                vs.extend(vnodes)
            imgs = [(i or {}).get("url") for i in ((node.get("images") or {}).get("nodes") or [])]
            cols = (node.get("collections") or {}).get("nodes") or []
            out.append(_ham(node, vs, imgs, cols))
        if not more or not cursor or cursor in seen:
            return out
        seen.add(cursor)
        after = cursor


def tum_urunleri_oku(ist=None, yol=None):
    """Etkin ve çevrimiçi mağazada yayında (onlineStoreUrl dolu) bütün ürünler -> ham ürün listesi.
    yol: None (önce toplu, olmazsa sayfalı), "toplu" ya da "sayfali"."""
    ist = ist or Istemci(ayarlar())
    hamlar, kullanilan = None, None
    tum_urunleri_oku.son_denemeler = denemeler = []
    if yol in (None, "toplu"):
        try:
            hamlar, kullanilan = _toplu_oku(ist), "toplu"
            denemeler.append({"yol": "toplu", "kod": "tamam"})
        except ShopifyHatasi as e:
            denemeler.append(deneme_kaydi("toplu", e))
            if yol == "toplu" or e.kod in ("timeout", "authentication_failed", "configuration_missing"):
                raise
    if hamlar is None:
        try:
            hamlar, kullanilan = _sayfali_oku(ist), "sayfali"
            denemeler.append({"yol": "sayfali", "kod": "tamam"})
        except ShopifyHatasi as e:
            denemeler.append(deneme_kaydi("sayfali", e))
            raise
    etkin = [h for h in hamlar if (h.get("status") or "ACTIVE") == "ACTIVE"]
    yayinda = [h for h in etkin if h.get("onlineStoreUrl")]
    if not yayinda and etkin:
        # onlineStoreUrl hiç dolmadıysa (yayın bilgisi okunamıyor) ürünleri gizlemek yerine hepsini al
        yayinda = etkin
    tum_urunleri_oku.son_yol = kullanilan
    return yayinda


tum_urunleri_oku.son_yol = None
tum_urunleri_oku.son_denemeler = []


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


def yetkiler(ist=None):
    """-> (mağaza adı, [yetkiler]); okunamazsa hata fırlatır."""
    ist = ist or Istemci(ayarlar())
    data = ist.sorgu(YETKI_SORGUSU, tahmini=3)
    scopes = sorted({(s or {}).get("handle") for s in
                     ((data.get("currentAppInstallation") or {}).get("accessScopes") or []) if (s or {}).get("handle")})
    return ((data.get("shop") or {}).get("name"), scopes)
