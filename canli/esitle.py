"""Artımlı Shopify eşitlemesi (yalnızca standart kütüphane, yalnızca okuma).

Her ?p=veri yenilemesi bir "adım"dır ve bir önceki sağlam veriyi (taban) temel alır:

  1. Koleksiyon listesi   collections(first:250){id handle title updatedAt}                ~1 istek
  2. Kimlik taraması      products(first:250, sortKey:ID, query:"status:active"){id handle updatedAt status
                          onlineStoreUrl} (mağazada ~4 500 ürünün ~1 400'ü etkin)            ~6 istek
                          Arama dizini birkaç saniye gecikebilir: yeni etkinleşen ürün bir sonraki adımda gelir;
                          düğümdeki status / onlineStoreUrl / updatedAt her zaman günceldir.
  3. Fark                 tabanda olmayan / updatedAt'i değişen ürün -> getirilecek; taramada olmayan,
                          ACTIVE olmayan ya da çevrimiçi mağazada yayında olmayan ürün -> çıkarılır
  4. Koleksiyonlar        updatedAt'i değişen / yeni koleksiyonun (adımda en çok KOL_TEK) yalnız üye kimlikleri
                          okunur (~1 istek/koleksiyon); silinen koleksiyon ürünlerden düşer. Ayrıca her adımda
                          dönen bir dilim (KOL_SAYFA x KOL_DILIM etkin ürün, ~2 istek) ürünlerin bütün koleksiyon
                          kimliklerini yeniler: ~8 adımda bir tur, iz bırakmayan üyelik değişikliklerini yakalar
  5. Getirme              nodes(ids:[…]) tam alan kümesiyle, süre bütçesi içinde; bitmeyenler tabandaki
                          eski halleriyle kalır ve bir sonraki adımda getirilir (okuma kaldığı yerden sürer)

Taban yoksa (soğuk başlangıç) yedek dosya taban olur: ürünler handle ile eşlenir, hepsi "getirilecek"
işaretlenir; tam okuma böylece birkaç adıma bölünür ve bu sırada katalog hep dolu kalır. Çok sayıda ürün
getirilecekse toplu işlem (bulkOperationRunQuery) de başlatılır; sonraki adımda bitmişse sonucu kullanılır.

Durum veri sözlüğünün 'esitleme' alanında taşınır (yanıtla birlikte önbelleğe girer; gizli bilgi yoktur):
  {sema, zaman, urunler:{pid:[handle, updatedAt|None, [cid…]|None]}, koleksiyonlar:{cid:[handle,title,updatedAt]},
   kol_imlec, kol_tur_basi, kol_tarama (son tamamlanan tur), tam_okuma, bekleyen, yenileme_suruyor}
"""
import re
import time
from datetime import datetime, timezone

from canli import shopify, urunler as urun_mod

SEMA = 2
KOL_TEK = 5              # adım başına üyeliği okunan en çok değişmiş koleksiyon (kalanı sonraki adımda)
KOL_DILIM = 85           # koleksiyon dilimi sayfası (2 + 85 x 11 = 937 puan < 1 000)
KOL_SAYFA = 2            # adım başına en çok dilim sayfası (boyut maliyet kovasına göre; ~8-16 adımda bir tur)
TOPLU_ESIK = 300         # bu kadar çok ürün getirilecekse toplu işlem de başlatılır
TOPLU_TAZE = 900.0       # sn: bu kadar yeni biten toplu işlemin sonucu kullanılır
SAYFA_GETIR = 14         # nodes(ids) başına ilk ürün sayısı (gerçek maliyete göre ayarlanır)
TOPLU_RED_SURE = 21600.0  # sn: toplu işlem yetki hatası verdiyse bu süre yeniden denenmez
_toplu_red = {"an": None}
KOL_URUN = 8             # ürün başına okunan koleksiyon sayısı (fazlası ayrıca okunur)

TARAMA = """query KatalogTarama($after: String) {
  products(first: 250, after: $after, sortKey: ID, query: "status:active") {
    pageInfo { hasNextPage endCursor }
    nodes { id handle updatedAt status onlineStoreUrl }
  }
}"""
KOL_TARAMA = """query KatalogKoleksiyonDilimi($n: Int!, $q: String!) {
  products(first: $n, query: $q, sortKey: ID) {
    pageInfo { hasNextPage }
    nodes { id collections(first: %d) { pageInfo { hasNextPage } nodes { id } } }
  }
}""" % KOL_URUN
KOLEKSIYONLAR = """query KatalogKoleksiyonlar($after: String) {
  collections(first: 250, after: $after, sortKey: ID) {
    pageInfo { hasNextPage endCursor }
    nodes { id handle title updatedAt }
  }
}"""
KOL_UYELER = """query KatalogKoleksiyonUyeleri($id: ID!, $after: String) {
  collection(id: $id) { products(first: 250, after: $after) { pageInfo { hasNextPage endCursor } nodes { id } } }
}"""
URUN_GETIR = """query KatalogUrunGetir($ids: [ID!]!, $v: Int!) {
  nodes(ids: $ids) {
    ... on Product {
      %s updatedAt
      images(first: 10) { nodes { url } }
      variants(first: $v) { pageInfo { hasNextPage endCursor } nodes { %s } }
      collections(first: %d) { pageInfo { hasNextPage } nodes { id handle title } }
    }
  }
}""" % (shopify.URUN_ALANLARI, shopify.VARYANT_ALANLARI, KOL_URUN)
URUN_KOLLARI = """query KatalogUrunKoleksiyonlari($id: ID!, $after: String) {
  product(id: $id) { collections(first: 250, after: $after) { pageInfo { hasNextPage endCursor } nodes { id handle title } } }
}"""
# Toplu işlem: soğuk başlangıçta tam okumayı hızlandırır (bağlantılar edges/node, first yok, 3 iç bağlantı).
TOPLU_SORGU = """
{
  products {
    edges { node {
      %s updatedAt
      images { edges { node { url } } }
      variants { edges { node { %s } } }
      collections { edges { node { id handle title } } }
    } }
  }
}
""" % (shopify.URUN_ALANLARI, shopify.VARYANT_ALANLARI)
TOPLU_LISTE = """query KatalogTopluListe {
  bulkOperations(first: 5, query: "operation_type:query", sortKey: CREATED_AT, reverse: true) {
    nodes { id status errorCode query url createdAt completedAt }
  }
}"""


def _iso(t=None):
    return datetime.fromtimestamp(t if t is not None else time.time(), timezone.utc).replace(microsecond=0) \
        .isoformat().replace("+00:00", "Z")


def _yas(iso):
    try:
        t = datetime.strptime(str(iso).replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
        return (datetime.now(timezone.utc) - t).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def _kisa(gid):
    return str(gid or "").rsplit("/", 1)[-1]


def _gid(tur, kid):
    return "gid://shopify/%s/%s" % (tur, kid)


def gecerli_durum(e):
    """Tabanın eşitleme kaydı bu şemada mı? Değilse None (taban yine kullanılır, ama ürünler handle ile eşlenir)."""
    if not isinstance(e, dict) or e.get("sema") != SEMA:
        return None
    if not isinstance(e.get("urunler"), dict) or not isinstance(e.get("koleksiyonlar"), dict):
        return None
    return e


# ------------------------------------------------------------------------------------------------
# Okumalar
# ------------------------------------------------------------------------------------------------
def _sayfalar(ist, belge, yol, degisken=None, tahmini=260):
    """Bir bağlantıyı sonuna kadar sayfalar -> düğümler listesi."""
    out, after, seen = [], None, set()
    while True:
        dv = dict(degisken or {}, after=after)
        data = ist.sorgu(belge, dv, tahmini=tahmini)
        conn = data
        for k in yol:
            conn = (conn or {}).get(k)
        nodes, more, cur = shopify._sayfa(conn)
        out.extend(n for n in nodes if isinstance(n, dict))
        if not more or not cur or cur in seen:
            return out
        seen.add(cur)
        after = cur


def koleksiyonlari_oku(ist):
    return {_kisa(n.get("id")): [n.get("handle"), n.get("title"), n.get("updatedAt")]
            for n in _sayfalar(ist, KOLEKSIYONLAR, ("collections",)) if n.get("id") and n.get("handle")}


def tara(ist):
    """-> [{pid, handle, u, status, url}] (bütün ürünler, durumdan bağımsız)."""
    return [{"pid": _kisa(x.get("id")), "handle": x.get("handle"), "u": x.get("updatedAt"), "status": x.get("status"),
             "url": x.get("onlineStoreUrl")} for x in _sayfalar(ist, TARAMA, ("products",))]


def _kova(ist):
    """Maliyet kovasında şu an kullanılabilir tahmini puan (bilinmiyorsa 1 000)."""
    if not ist._butce:
        return 1000.0
    avail, rate, maks, at = ist._butce
    return min(maks, avail + (ist.simdi() - at) * rate)


def kol_dilimi(ist, imlec, n=None):
    """Kimliği imleçten büyük ilk n etkin ürünün koleksiyon kimlikleri -> ([{pid, cids, tasma}], tur_bitti)."""
    n = n or KOL_DILIM
    q = "status:active" + ((" id:>%s" % int(imlec)) if imlec else "")
    data = ist.sorgu(KOL_TARAMA, {"n": n, "q": q}, tahmini=2 + n * (3 + KOL_URUN))
    nodes, more, _ = shopify._sayfa((data or {}).get("products"))
    out = []
    for x in nodes:
        if not isinstance(x, dict) or not x.get("id"):
            continue
        c = x.get("collections") or {}
        out.append({"pid": _kisa(x.get("id")),
                    "cids": sorted({_kisa(y.get("id")) for y in (c.get("nodes") or []) if isinstance(y, dict) and y.get("id")}),
                    "tasma": bool((c.get("pageInfo") or {}).get("hasNextPage"))})
    return out, not more


def koleksiyon_uyeleri(ist, cid):
    return {_kisa(n.get("id")) for n in _sayfalar(ist, KOL_UYELER, ("collection", "products"),
                                                  {"id": _gid("Collection", cid)}, tahmini=255)}


def _ham_dugum(ist, node, son):
    """nodes(ids) ürün düğümü -> (ham ürün, updatedAt, cids). Taşan varyant / koleksiyonlar ayrıca okunur."""
    vnodes, vmore, vcur = shopify._sayfa(node.get("variants"))
    vs, vseen = list(vnodes), set()
    while vmore and vcur and vcur not in vseen and ist.kalan() > son:
        vseen.add(vcur)
        vd = ist.sorgu(shopify.VARYANT_SAYFASI, {"id": node.get("id"), "after": vcur}, tahmini=303)
        vnodes, vmore, vcur = shopify._sayfa(((vd or {}).get("product") or {}).get("variants"))
        vs.extend(vnodes)
    if vmore:
        raise shopify.ShopifyHatasi("timeout", "Varyantlar süreye sığmadı.")
    cconn = node.get("collections") or {}
    cols = [c for c in (cconn.get("nodes") or []) if isinstance(c, dict)]
    if (cconn.get("pageInfo") or {}).get("hasNextPage"):
        cols = _sayfalar(ist, URUN_KOLLARI, ("product", "collections"), {"id": node.get("id")}, tahmini=255)
    imgs = [(i or {}).get("url") for i in ((node.get("images") or {}).get("nodes") or [])]
    ham = shopify._ham(node, vs, imgs, cols)
    cids = sorted({_kisa(c.get("id")) for c in cols if c.get("id")})
    return ham, node.get("updatedAt"), cids, {_kisa(c.get("id")): (c.get("handle"), c.get("title")) for c in cols
                                               if c.get("id") and c.get("handle")}


def urunleri_getir(ist, pids, son, tani):
    """pids (sırayla) -> {pid: (ham|None, updatedAt, cids, kol_bilgisi)}; süre bütçesi (kalan > son) içinde.
    ham None: ürün artık yok (silinmiş)."""
    out, i, n = {}, 0, SAYFA_GETIR
    while i < len(pids) and ist.kalan() > son:
        grup = pids[i:i + n]
        try:
            data = ist.sorgu(URUN_GETIR, {"ids": [_gid("Product", p) for p in grup], "v": 10}, tahmini=2 + n * 70)
        except shopify.ShopifyHatasi as e:
            if e.kod == "max_cost_exceeded" and n > 1:
                n = max(1, n // 2)
                continue
            if e.kod in ("timeout", "rate_limited"):
                break
            raise
        tani["getirme_istegi"] = tani.get("getirme_istegi", 0) + 1
        if ist.son_maliyet and ist.son_maliyet > 0:
            n = max(1, min(50, int(len(grup) * (shopify.MAKS_MALIYET * 0.9) / ist.son_maliyet)))
        nodes = (data or {}).get("nodes")
        if not isinstance(nodes, list):
            raise shopify.ShopifyHatasi("query_failed", "nodes yanıtı doğrulanamadı.")
        for pid, node in zip(grup, nodes + [None] * (len(grup) - len(nodes))):
            if not isinstance(node, dict) or not node.get("id"):
                out[pid] = (None, None, None, {})
                continue
            try:
                out[pid] = _ham_dugum(ist, node, son)
            except shopify.ShopifyHatasi as e:
                if e.kod in ("timeout", "rate_limited"):
                    return out
                raise
        i += len(grup)
    return out


# ------------------------------------------------------------------------------------------------
# Toplu işlem (soğuk başlangıç hızlandırıcısı; başarısızsa yalnızca tanıya yazılır)
# ------------------------------------------------------------------------------------------------
def _norm_sorgu(q):
    return re.sub(r"\s+", "", q or "")


def toplu_durum(ist, tani, baslat):
    """Son toplu işlemi bulur; bitmiş ve tazeyse JSONL'yi indirip {pid: (ham, updatedAt, cids, kol)} döner.
    Yoksa ve baslat=True ise yenisini başlatır. Her sonuç tani['toplu'] altına yazılır."""
    t = tani.setdefault("toplu", {})
    son = None
    try:
        lst = (((ist.sorgu(TOPLU_LISTE, tahmini=10) or {}).get("bulkOperations") or {}).get("nodes")) or []
        son = next((o for o in lst if isinstance(o, dict) and _norm_sorgu(o.get("query")) == _norm_sorgu(TOPLU_SORGU)),
                   None)
    except shopify.ShopifyHatasi as e:
        t["liste"] = shopify.deneme_kaydi("bulkOperations", e)
        try:  # eski API: currentBulkOperation
            cur = (ist.sorgu(shopify.TOPLU_SIMDIKI) or {}).get("currentBulkOperation")
            if isinstance(cur, dict) and _norm_sorgu(cur.get("query")) == _norm_sorgu(TOPLU_SORGU):
                son = cur
        except shopify.ShopifyHatasi as e2:
            t["simdiki"] = shopify.deneme_kaydi("currentBulkOperation", e2)
    if son:
        t.update(durum=son.get("status"), hata=son.get("errorCode"), olusturma=son.get("createdAt"))
    if son and son.get("status") == "COMPLETED" and son.get("url") and _yas(son.get("completedAt")) < TOPLU_TAZE:
        try:
            return _toplu_indir(ist, son["url"])
        except shopify.ShopifyHatasi as e:
            t["indirme"] = shopify.deneme_kaydi("indirme", e)
            return None
    if son and son.get("status") in ("CREATED", "RUNNING"):
        return None
    if baslat:
        try:
            data = ist.sorgu(shopify.TOPLU_BASLAT, {"q": TOPLU_SORGU}, yazma=True)
            res = (data or {}).get("bulkOperationRunQuery") or {}
            ue = ["%s%s" % (("/".join(map(str, u.get("field") or [])) + ": ") if u.get("field") else "", u.get("message"))
                  for u in res.get("userErrors") or [] if isinstance(u, dict)]
            if ue or not (res.get("bulkOperation") or {}).get("id"):
                raise shopify.ShopifyHatasi("bulk_rejected", "", ue or "bulkOperation boş")
            t.update(durum="baslatildi", hata=None)
        except shopify.ShopifyHatasi as e:
            t["baslatma"] = shopify.deneme_kaydi("bulkOperationRunQuery", e)
            if e.kod == "access_denied":
                _toplu_red["an"] = time.monotonic()
    return None


def _toplu_indir(ist, url):
    import json
    import urllib.request
    if not url.startswith("https://"):
        raise shopify.ShopifyHatasi("bulk_failed")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "*/*"}),
                                    timeout=max(2.0, min(20.0, ist.kalan() - 5))) as r:
            raw = r.read()
    except Exception:  # noqa: BLE001 — adres imzalıdır, yazılmaz
        raise shopify.ShopifyHatasi("bulk_download_failed") from None
    urunler, varyant, gorsel, kol = {}, {}, {}, {}
    for line in raw.decode("utf-8", "replace").splitlines():
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if not isinstance(o, dict):
            continue
        gid, parent = str(o.get("id") or ""), o.get("__parentId")
        if "/Product/" in gid and not parent:
            urunler[gid] = o
        elif "/ProductVariant/" in gid:
            varyant.setdefault(parent, []).append(o)
        elif "/Collection/" in gid:
            kol.setdefault(parent, []).append(o)
        elif parent and o.get("url"):
            gorsel.setdefault(parent, []).append(o.get("url"))
    out = {}
    for g, o in urunler.items():
        cols = kol.get(g, [])
        out[_kisa(g)] = (shopify._ham(o, varyant.get(g, []), gorsel.get(g, []), cols), o.get("updatedAt"),
                         sorted({_kisa(c.get("id")) for c in cols if c.get("id")}),
                         {_kisa(c.get("id")): (c.get("handle"), c.get("title")) for c in cols if c.get("id")})
    return out


# ------------------------------------------------------------------------------------------------
# Adım
# ------------------------------------------------------------------------------------------------
def _dahil(tarama):
    """ACTIVE ve çevrimiçi mağazada yayında olanlar. Hiçbir etkin üründe onlineStoreUrl yoksa (yayın bilgisi
    okunamıyor) ürünleri gizlemek yerine bütün etkin ürünler alınır (eski davranış)."""
    etkin = [t for t in tarama if (t.get("status") or "ACTIVE") == "ACTIVE"]
    yayinda = [t for t in etkin if t.get("url")]
    return yayinda if (yayinda or not etkin) else etkin


def _kol_listesi(cids, kollar):
    out, seen = [], set()
    for c in cids or []:
        k = kollar.get(c)
        if k and k[0] and k[0] not in seen:
            seen.add(k[0])
            out.append({"handle": str(k[0]), "title": str(k[1] or k[0])})
    out.sort(key=lambda c: c["handle"])
    return out


def adim(taban, ist, pay=6.0, toplu_izin=True):
    """adim_'ı çalıştırır; hata olursa o ana dek yapılanları (aşama, istek, süre) hataya ekler."""
    tani = {}
    try:
        return _adim(taban, ist, pay, toplu_izin, tani)
    except shopify.ShopifyHatasi as e:
        e.tani = {k: tani.get(k) for k in ("asamalar", "bekleme_sn", "tarama_urun")}
        e.tani.update(istek=ist.istek_sayisi, butce=({"maks": ist._butce[2], "hiz": ist._butce[1]} if ist._butce else None))
        raise


def _adim(taban, ist, pay, toplu_izin, tani):
    """Bir eşitleme adımı.
    taban: {urunler:[normalleştirilmiş], esitleme?:{…}} (önceki sağlam veri ya da yedek dosya)
    ist: shopify.Istemci (son_tarih bütçeyi belirler); pay: getirmeyi bitirip yanıtı kurmak için bırakılan sn.
    -> {urunler, esitleme, tani}. Okuma hatası ShopifyHatasi olarak yükselir (taban değişmeden kalır)."""
    t0 = ist.simdi()
    tani.update(okuma_yolu="artimli", istek_basi=ist.istek_sayisi)
    st = gecerli_durum((taban or {}).get("esitleme"))
    base_urunler = [p for p in (taban or {}).get("urunler") or [] if isinstance(p, dict)]
    by_handle = {p.get("handle"): p for p in base_urunler}
    eski = dict(st["urunler"]) if st else {}
    eski_kol = dict(st["koleksiyonlar"]) if st else {}
    if not st:
        tani["okuma_yolu"] = "tam (taban şeması eski ya da yok)"
    tani["asamalar"] = {}

    def asama(ad, a0, i0):
        tani["asamalar"][ad] = [ist.istek_sayisi - i0, round(ist.simdi() - a0, 2)]
    tani["bekleme_sn"] = 0.0
    _bekle = ist.bekle

    def bekle(sn):
        tani["bekleme_sn"] = round(tani["bekleme_sn"] + sn, 2)
        _bekle(sn)
    ist.bekle = bekle

    # 1. koleksiyonlar
    a0, i0 = ist.simdi(), ist.istek_sayisi
    kollar = koleksiyonlari_oku(ist)
    degisen_kol = [c for c, v in kollar.items() if c not in eski_kol or eski_kol[c][2] != v[2]]
    silinen_kol = [c for c in eski_kol if c not in kollar]
    asama("koleksiyonlar", a0, i0)

    # 2. kimlik taraması (arama dizini kullanılmaz)
    a0, i0 = ist.simdi(), ist.istek_sayisi
    tarama = tara(ist)
    dahil = _dahil(tarama)
    tani.update(tarama_urun=len(tarama), dahil_urun=len(dahil))
    asama("tarama", a0, i0)

    yeni = {}               # pid -> [handle, updatedAt|None, cids|None]
    getir_yeni, getir_eski = [], []
    for t in dahil:
        pid, e = t["pid"], eski.get(t["pid"])
        if e is None:
            if not st and t["handle"] in by_handle:   # şemasız taban: handle ile eşle, yenilenene dek eskisi kalır
                e = [t["handle"], None, None]
                getir_eski.append(pid)
            else:
                getir_yeni.append(pid)
                e = None
        elif e[1] != t["u"] or e[0] != t["handle"] or e[1] is None:
            getir_eski.append(pid)
            e = [e[0], e[1], e[2]]
        else:
            e = list(e)
        if e is not None:
            yeni[pid] = e
    dahil_pid = {t["pid"] for t in dahil}
    cikan = [p for p in eski if p not in dahil_pid]
    tani.update(cikarilan=len(cikan), degisen_urun=len(getir_eski), yeni_urun=len(getir_yeni))

    # 3a. updatedAt'i değişen koleksiyonlar: yalnız üyeleri (adım başına en çok KOL_TEK; kalanı sonraki adımda)
    a0, i0 = ist.simdi(), ist.istek_sayisi
    kol_kalan = []
    if st:
        for k, cid in enumerate(degisen_kol):
            if k >= KOL_TEK or ist.kalan() <= pay + 2:
                kol_kalan.append(cid)
                continue
            uyeler = koleksiyon_uyeleri(ist, cid)
            for pid, e in yeni.items():
                if e[2] is None:
                    continue
                s_ = set(e[2])
                (s_.add if pid in uyeler else s_.discard)(cid)
                e[2] = sorted(s_)
        for cid in silinen_kol:
            for e in yeni.values():
                if e[2] and cid in e[2]:
                    e[2] = [c for c in e[2] if c != cid]
    tani["koleksiyon_degisen"] = len(degisen_kol) + len(silinen_kol)
    tani["koleksiyon_ertelenen"] = len(kol_kalan)

    # 3b. dönen koleksiyon dilimi: her adımda KOL_SAYFA x KOL_DILIM ürünün bütün koleksiyonları yenilenir;
    #     bir tur bütün etkin ürünleri dolaşır ve iz bırakmayan üyelik değişikliklerini yakalar
    imlec = (st or {}).get("kol_imlec")
    kol_tarama = (st or {}).get("kol_tarama")
    kol_tur_basi = (st or {}).get("kol_tur_basi")
    if st:
        dilim = 0
        try:
            for _ in range(KOL_SAYFA):
                # dilim, maliyet kovasında kalan puana göre boyutlanır: yenileme beklemeye girmez
                n = min(KOL_DILIM, int((_kova(ist) - 150) / 7))
                if ist.kalan() <= pay + 4 or n < 10:
                    break
                if imlec is None:
                    kol_tur_basi = _iso()
                parca, bitti = kol_dilimi(ist, imlec, n)
                dilim += len(parca)
                for t in parca:
                    e = yeni.get(t["pid"])
                    if e is None:
                        continue
                    if t["tasma"]:
                        if t["pid"] not in getir_eski:
                            getir_eski.append(t["pid"])
                    else:
                        e[2] = t["cids"]
                if bitti or not parca:
                    imlec, kol_tarama = None, kol_tur_basi or _iso()
                    break
                imlec = parca[-1]["pid"]
        except shopify.ShopifyHatasi as e:
            tani["kol_dilimi_hatasi"] = shopify.deneme_kaydi("kol_dilimi", e)
        tani["kol_dilimi"] = dilim
    asama("koleksiyon_uyelik", a0, i0)

    # 4. getirme (önce yeni ürünler: tabanda hiç yoklar)
    sira = getir_yeni + [p for p in getir_eski if p not in getir_yeni]
    getirilen = {}
    if _toplu_red["an"] is not None and time.monotonic() - _toplu_red["an"] < TOPLU_RED_SURE:
        toplu_izin = False
        tani["toplu"] = {"durum": "atlandi", "neden": "access_denied"}
    if sira and toplu_izin:
        if len(sira) >= TOPLU_ESIK or tani.get("okuma_yolu", "").startswith("tam"):
            try:
                tp = toplu_durum(ist, tani, baslat=len(sira) >= TOPLU_ESIK)
            except shopify.ShopifyHatasi as e:
                tp = None
                tani.setdefault("toplu", {})["hata_kaydi"] = shopify.deneme_kaydi("toplu", e)
            if tp:
                ust = {t["pid"]: t["u"] for t in dahil}
                for pid in sira:   # yalnızca toplu sonuçtan beri değişmemiş olanlar alınır
                    if pid in tp and tp[pid][1] == ust.get(pid):
                        getirilen[pid] = tp[pid]
                tani["toplu"]["kullanilan"] = len(getirilen)
    kalan_sira = [p for p in sira if p not in getirilen]
    a0, i0 = ist.simdi(), ist.istek_sayisi
    getirilen.update(urunleri_getir(ist, kalan_sira, pay, tani))
    asama("getirme", a0, i0)

    # 5. birleştir
    hamlar, ham_pid = [], []
    for pid, (ham, u, cids, kbilgi) in getirilen.items():
        if ham is None or (ham.get("status") or "ACTIVE") != "ACTIVE" or (not ham.get("onlineStoreUrl")
                                                                            and any(t.get("url") for t in dahil)):
            yeni.pop(pid, None)       # bu arada silinmiş / yayından kalkmış
            continue
        for c, (h, ti) in kbilgi.items():
            if c not in kollar:
                kollar[c] = [h, ti, None]
        hamlar.append(ham)
        ham_pid.append((pid, u, cids))
    taze = urun_mod.normallestir(hamlar, kaynak="shopify")
    taze_by_pid = {}
    for (pid, u, cids), p in zip(ham_pid, taze):
        taze_by_pid[pid] = p
        yeni[pid] = [p.get("handle"), u, cids]

    sonuc, bekleyen = [], 0
    for t in dahil:
        pid = t["pid"]
        e = yeni.get(pid)
        if e is None:
            if pid in getir_yeni:
                bekleyen += 1
            continue
        if pid in taze_by_pid:
            p = taze_by_pid[pid]
        else:
            eski_e = eski.get(pid)
            p = by_handle.get(eski_e[0] if eski_e else t["handle"])
            if p is None:
                yeni.pop(pid, None)
                bekleyen += 1
                continue
            if pid in getir_eski:
                bekleyen += 1
                e[1] = eski_e[1] if eski_e else None   # bir sonraki adımda yeniden denenir
            if e[2] is not None and all(c in kollar for c in e[2]):
                kl = _kol_listesi(e[2], kollar)
                if kl != p.get("collections"):
                    p = dict(p, collections=kl)
        sonuc.append(p)

    for cid in kol_kalan:   # okunamayan değişiklik bir sonraki adımda yeniden denenir
        if cid in eski_kol:
            kollar[cid] = [kollar[cid][0], kollar[cid][1], eski_kol[cid][2]]
        else:
            kollar.pop(cid, None)
    simdi = _iso()
    es = {"sema": SEMA, "zaman": simdi, "urunler": yeni, "koleksiyonlar": kollar,
          "kol_tarama": kol_tarama, "kol_imlec": imlec, "kol_tur_basi": kol_tur_basi,
          "tam_okuma": (st or {}).get("tam_okuma"), "bekleyen": bekleyen, "yenileme_suruyor": bekleyen > 0}
    if bekleyen == 0 and (not st or (st.get("bekleyen") or 0) > 0 or not st.get("tam_okuma")):
        es["tam_okuma"] = simdi
    if ist._butce:
        tani["butce"] = {"maks": ist._butce[2], "hiz": ist._butce[1]}
    tani.update(getirilen=len(taze_by_pid), bekleyen=bekleyen,
                istek_sayisi=ist.istek_sayisi - tani.pop("istek_basi"), sure_sn=round(ist.simdi() - t0, 2))
    return {"urunler": sonuc, "esitleme": es, "tani": tani}
