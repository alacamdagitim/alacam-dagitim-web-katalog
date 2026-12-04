"""Canlı katalog hattı: veri -> yapı -> sayfalar.

  veri_al()          Shopify (ortam değişkenleri varsa ve ulaşılabilirse) ya da veri/yedek/urunler.json
                     -> {urunler, kaynak: "shopify"|"yedek", zaman, surum, menu_metni, hata_kodu?}
  yapi(veri)         scripts/yapi_kur.yapi_kur — veri sürümü başına süreç içinde önbellekli
  kitap(veri)        scripts/katalog_uret.kitap_uret(yapi, urunler, gorsel="cdn")
  bolum(veri, no)    scripts/web_uret.site_uret(...)["bolum-NN"]
  ana(veri), arama(veri), liste_css(veri)

Üreticiler (iş B) henüz yoksa ya da hata verirse küçük bir yedek üretici devreye girer; hiçbir fonksiyon
istisna fırlatmaz. Gizli değerler hiçbir çıktıya yazılmaz.
"""
import hashlib
import html
import json
import sys
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from canli import shopify, urunler as urun_mod  # noqa: E402

YEDEK = ROOT / "veri" / "yedek" / "urunler.json"
VERI_TTL = 60.0          # aynı süreç içinde Shopify'ı en fazla dakikada bir oku
RENKLER = ["#C2334D", "#E0782F", "#2F5BD3", "#7357C9", "#1597A8", "#2E8B57", "#D0368A",
           "#8B5A3C", "#3F4A59", "#B8860B"]

_kilit = threading.Lock()          # önbellek sözlükleri
_okuma_kilidi = threading.Lock()   # aynı anda tek Shopify okuması
_veri_onbellek = {"veri": None, "an": 0.0}
_son_shopify = {"veri": None, "an": 0.0}
_gorulen = {"veri": None, "an": 0.0}     # sayfa isteklerinin kendi ?p=veri önbelleğinden gördüğü son veri
_onbellek = OrderedDict()     # (tür, sürüm) -> sonuç
_son_durum = {}               # /api/durum için son okuma tanısı
TANI_ALANLARI = ("okuma_yolu", "sure_sn", "istek_sayisi", "menu", "denemeler", "son_hata_denemeleri")


def simdi_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _surum(urunler, menu_metni):
    h = hashlib.sha256()
    h.update(json.dumps(urunler, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    h.update((menu_metni or "").encode("utf-8"))
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------
# Menü (Shopify ana menüsü -> site_menu.txt biçimi)
# ------------------------------------------------------------------------------------------------
def _koleksiyon_handle(url):
    import re
    m = re.search(r"/collections/([^/?#]+)", url or "")
    if not m:
        return None
    h = m.group(1)
    return None if h in ("all", "vendors", "types") else h


def menu_metni(menu):
    """Shopify menü ağacı -> girintili metin. Koleksiyona bağlı en az 2 alt öğesi olmayan üst öğeler
    (Ana sayfa, İletişim, Blog …) atlanır. Kullanışlı bir menü çıkmazsa None (dosyadaki menü kullanılır)."""
    if not isinstance(menu, list):
        return None
    lines, toplam, ust = [], 0, 0
    for top in menu:
        mids = top.get("items") or []
        sayi = sum(1 for m in mids for x in ([m] + (m.get("items") or [])) if _koleksiyon_handle(x.get("url")))
        if sayi < 2 or not (top.get("title") or "").strip():
            continue
        ust += 1
        lines.append(top["title"].strip())
        for m in mids:
            t = (m.get("title") or "").strip()
            if not t:
                continue
            leaves = m.get("items") or []
            if leaves:
                lines.append("  " + t)
                for l in leaves:
                    lt = (l.get("title") or "").strip()
                    if lt:
                        lines.append("    %s |%s" % (lt, _koleksiyon_handle(l.get("url")) or "-"))
                        toplam += 1
            else:
                lines.append("  %s |%s" % (t, _koleksiyon_handle(m.get("url")) or "-"))
                toplam += 1
    if ust < 3 or toplam < 10:
        return None
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------------
# Veri
# ------------------------------------------------------------------------------------------------
def yedek_oku():
    """veri/yedek/urunler.json -> veri sözlüğü. Dosya okunamazsa boş ürün listesi (yine de katalog açılır)."""
    try:
        d = json.loads(YEDEK.read_text(encoding="utf-8"))
        urunler = d.get("urunler") if isinstance(d, dict) else d
        meta = d.get("meta", {}) if isinstance(d, dict) else {}
        if not isinstance(urunler, list):
            raise ValueError
        return {"urunler": urunler, "kaynak": "yedek", "zaman": meta.get("zaman"),
                "menu_metni": meta.get("menu_metni"), "yedek_kaynagi": meta.get("kaynak")}
    except (OSError, ValueError):
        return {"urunler": [], "kaynak": "yedek", "zaman": None, "menu_metni": None, "hata_kodu": "yedek_okunamadi"}


def _shopify_oku(son_tarih=None):
    t0 = time.monotonic()
    ist = shopify.Istemci(shopify.ayarlar(),
                          son_tarih=son_tarih if son_tarih is not None else time.monotonic() + shopify.TOPLAM_SURE)
    ham = shopify.tum_urunleri_oku(ist)
    urunler = urun_mod.normallestir(ham, kaynak="shopify")
    if not urunler:
        raise shopify.ShopifyHatasi("bos_yanit", "Shopify'dan ürün gelmedi.")
    menu, mt = None, None
    if ist.kalan() > 5:
        menu = shopify.menu_oku(ist)
        mt = menu_metni(menu)
    _son_durum.update(okuma_yolu=getattr(shopify.tum_urunleri_oku, "son_yol", None), sure_sn=round(time.monotonic() - t0, 2),
                      istek_sayisi=ist.istek_sayisi, menu=("shopify" if mt else ("okunamadi" if menu is None else "kullanilmadi")),
                      denemeler=list(shopify.tum_urunleri_oku.son_denemeler))
    tani = {k: _son_durum.get(k) for k in TANI_ALANLARI}
    return {"urunler": urunler, "kaynak": "shopify", "zaman": simdi_iso(), "menu_metni": mt, "tani": tani}


def veri_al(son_tarih=None, yedek_zorla=False):
    """Önce Shopify (süreç içi 60 sn önbellek), olmazsa son sağlam Shopify verisi, o da yoksa yedek dosya."""
    hata = None
    if not yedek_zorla and shopify.ayar_var():
        with _okuma_kilidi:
            v = _veri_onbellek["veri"]
            if v is not None and time.monotonic() - _veri_onbellek["an"] < VERI_TTL:
                return v
            try:
                v = _shopify_oku(son_tarih)
                v["surum"] = _surum(v["urunler"], v["menu_metni"])
                _veri_onbellek.update(veri=v, an=time.monotonic())
                _son_shopify.update(veri=v, an=time.monotonic())
                _son_durum.update(hata_kodu=None, son_basarili=v["zaman"])
                return v
            except shopify.ShopifyHatasi as e:
                hata = e.kod
            except Exception:  # noqa: BLE001 — ayrıntı yazılmaz (gizli bilgi içerebilir)
                hata = "beklenmeyen_hata"
            _son_durum.update(hata_kodu=hata, son_deneme=simdi_iso(),
                              son_hata_denemeleri=list(shopify.tum_urunleri_oku.son_denemeler))
            if _son_shopify["veri"] is not None:  # bu süreçte daha önce okunmuş sağlam veri
                v = dict(_son_shopify["veri"], hata_kodu=hata)
                v["tani"] = dict(v.get("tani") or {}, son_hata_denemeleri=_son_durum.get("son_hata_denemeleri"))
                return v
    elif not yedek_zorla:
        hata = "configuration_missing"
        _son_durum.update(hata_kodu=hata)
    v = yedek_oku()
    if hata:
        v["hata_kodu"] = v.get("hata_kodu") or hata
        v["tani"] = {"son_hata_denemeleri": _son_durum.get("son_hata_denemeleri")}
    v["surum"] = _surum(v["urunler"], v.get("menu_metni"))
    return v


def surec_verisi():
    """-> (bu süreçteki en yeni veri ya da None, yaşı sn). Shopify'a gitmez, beklemez."""
    adaylar = [(x["an"], x["veri"]) for x in (_son_shopify, _gorulen) if x["veri"] is not None]
    if not adaylar:
        return None, float("inf")
    an, v = max(adaylar, key=lambda a: a[0])
    return v, time.monotonic() - an


def gorulen_kaydet(v):
    if isinstance(v, dict) and v.get("urunler"):
        _gorulen.update(veri=v, an=time.monotonic())


def veri_dogrula(d):
    """Başka bir kaynaktan (kendi ?p=veri adresimiz) gelen veri sözlüğünü denetler."""
    if not isinstance(d, dict) or not isinstance(d.get("urunler"), list) or not d["urunler"]:
        return None
    if not all(isinstance(p, dict) and p.get("handle") is not None for p in d["urunler"][:50]):
        return None
    v = {"urunler": d["urunler"], "kaynak": d.get("kaynak") if d.get("kaynak") in ("shopify", "yedek") else "yedek",
         "zaman": d.get("zaman"), "menu_metni": d.get("menu_metni") if isinstance(d.get("menu_metni"), str) else None}
    if d.get("hata_kodu"):
        v["hata_kodu"] = str(d["hata_kodu"])[:60]
    if isinstance(d.get("tani"), dict):
        v["tani"] = {k: d["tani"].get(k) for k in TANI_ALANLARI}
    v["surum"] = d.get("surum") if isinstance(d.get("surum"), str) else _surum(v["urunler"], v["menu_metni"])
    return v


# ------------------------------------------------------------------------------------------------
# Önbellek
# ------------------------------------------------------------------------------------------------
def _onbellekli(tur, veri, fn):
    key = (tur, veri.get("surum") or _surum(veri["urunler"], veri.get("menu_metni")))
    with _kilit:
        if key in _onbellek:
            _onbellek.move_to_end(key)
            return _onbellek[key]
    val = fn()
    with _kilit:
        _onbellek[key] = val
        while len(_onbellek) > 8:   # 2-3 veri sürümü × (yapı, kitap, site)
            _onbellek.popitem(last=False)
    return val


def yapi(veri):
    import yapi_kur
    return _onbellekli("yapi", veri, lambda: yapi_kur.yapi_kur(veri["urunler"], menu_metni=veri.get("menu_metni")))


def _meta(veri, y=None):
    m = OrderedDict([("kaynak", veri.get("kaynak")), ("zaman", veri.get("zaman")), ("surum", veri.get("surum"))])
    if veri.get("hata_kodu"):
        m["hata_kodu"] = veri["hata_kodu"]
    if y is not None:
        ym = y.get("meta", {})
        m["urun"] = ym.get("urun_yerlesen")
        m["satir"] = ym.get("satir")
        m["aile"] = ym.get("aile")
    return m


# ------------------------------------------------------------------------------------------------
# Üreticiler (iş B) ve yedekleri
# ------------------------------------------------------------------------------------------------
def _uretici(modul, ad):
    try:
        mod = __import__(modul)
        fn = getattr(mod, ad)
        return fn if callable(fn) else None
    except Exception:  # noqa: BLE001 — ImportError, AttributeError ya da modül içi hata
        return None


def _bolum_rengi(i):
    return RENKLER[i] if i < len(RENKLER) else RENKLER[-1]


def _e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def _yedek_kitap(y, urunler):
    """Sade A4 sayfaları: kapak, içindekiler, bölüm başına aile listeleri. Sözleşmedeki işaretlemeyi kullanır."""
    by_handle = {p.get("handle"): p for p in urunler}
    pages, dizin, aileler = [], [], {}

    def sayfa(icerik, bolum, renk="#111"):
        n = len(pages) + 1
        pages.append('<section class="sayfa" id="s%d" data-no="%d" data-bolum="%s" style="--bolum:%s">%s</section>'
                     % (n, n, bolum, renk, icerik))
        return n
    sayfa('<div class="kapak"><h1>Alaçam Dağıtım</h1><p>Ürün kataloğu</p></div>', "kapak")
    ic = sayfa("", "icindekiler")
    for i, b in enumerate(y.get("bolumler", [])):
        renk = _bolum_rengi(i)
        bas = None
        gruplar = []
        satirlar = []
        for g in b.get("gruplar", []):
            for yp in g.get("yapraklar", []):
                for f in yp.get("aileler", []):
                    rows = list(f.get("satirlar", [])) + [r for a in f.get("alt_gruplar", []) for r in a.get("satirlar", [])]
                    p = by_handle.get(rows[0].get("handle")) if rows else None
                    gal = "|".join((p or {}).get("images", [])[:8])
                    satirlar.append((f, '<div class="aile" data-aile="%s"><h3>%s</h3>%s<ul>%s</ul></div>' % (
                        _e(f.get("id")), _e(f.get("baslik")),
                        ('<img class="foto" src="%s" data-galeri="%s" data-baslik="%s" data-url="%s" alt="">'
                         % (_e(f.get("gorsel")), _e(gal), _e((p or {}).get("title")), _e((p or {}).get("url"))))
                        if f.get("gorsel") else "",
                        "".join("<li>%s%s</li>" % (_e(r.get("etiket")), (" · " + _e(r.get("sku"))) if r.get("sku") else "")
                                for r in rows[:40]))))
        parca = []
        for k, (f, h) in enumerate(satirlar):
            parca.append((f, h))
            if len(parca) == 6 or k == len(satirlar) - 1:
                n = sayfa("<h2>%s</h2>%s" % (_e(b.get("ad")), "".join(x[1] for x in parca)), b.get("no"), renk)
                bas = bas or n
                for f2, _ in parca:
                    aileler[f2.get("id")] = n
                parca = []
        if bas is None:
            bas = sayfa("<h2>%s</h2>" % _e(b.get("ad")), b.get("no"), renk)
        dizin.append({"no": b.get("no"), "ad": b.get("ad"), "sayfa": bas, "renk": renk, "gruplar": gruplar})
    pages[ic - 1] = ('<section class="sayfa" id="s%d" data-no="%d" data-bolum="icindekiler" style="--bolum:#111">'
                     '<h2>İçindekiler</h2><ol>%s</ol></section>'
                     % (ic, ic, "".join('<li><a href="#s%d">%s</a></li>' % (d["sayfa"], _e(d["ad"])) for d in dizin)))
    css = ("@page{size:A4;margin:0}.sayfa{width:210mm;height:297mm;box-sizing:border-box;padding:14mm;"
           "break-after:page;overflow:hidden;font:10pt sans-serif;border-top:3mm solid var(--bolum)}"
           ".foto{width:24mm;height:24mm;object-fit:contain;float:right}.aile{clear:both;margin:3mm 0}")
    return {"html": "".join(pages), "css": css, "sayfa_sayisi": len(pages), "dizin": dizin, "aileler": aileler,
            "yedek_uretici": True}


def _yedek_site(y, urunler):
    out = {"css": ".bolum h2{border-bottom:2px solid var(--bolum)}"}
    ana = []
    arama = []
    for i, b in enumerate(y.get("bolumler", [])):
        ana.append('<li><a href="#bolum-%s" style="--bolum:%s">%s</a></li>' % (_e(b.get("no")), _bolum_rengi(i), _e(b.get("ad"))))
        body = []
        for g in b.get("gruplar", []):
            body.append("<h3>%s</h3>" % _e(g.get("ad")))
            for yp in g.get("yapraklar", []):
                body.append("<h4>%s</h4><ul>" % _e(yp.get("ad")))
                for f in yp.get("aileler", []):
                    body.append("<li>%s</li>" % _e(f.get("baslik")))
                    rows = list(f.get("satirlar", [])) + [r for a in f.get("alt_gruplar", []) for r in a.get("satirlar", [])]
                    for r in rows:
                        arama.append({"b": b.get("no"), "a": f.get("baslik"), "e": r.get("etiket"), "s": r.get("sku"),
                                      "u": r.get("url")})
                body.append("</ul>")
        out["bolum-%s" % b.get("no")] = '<section class="bolum" style="--bolum:%s"><h2>%s</h2>%s</section>' % (
            _bolum_rengi(i), _e(b.get("ad")), "".join(body))
    out["ana"] = '<nav class="bolumler"><ul>%s</ul></nav>' % "".join(ana)
    out["arama"] = json.dumps(arama, ensure_ascii=False, separators=(",", ":"))
    out["yedek_uretici"] = True
    return out


def kitap(veri):
    """-> {meta, html, css, sayfa_sayisi, dizin, aileler}"""
    y = yapi(veri)

    def uret():
        fn = _uretici("katalog_uret", "kitap_uret")
        sonuc, uyari = None, None
        if fn is not None:
            try:
                sonuc = fn(y, veri["urunler"], gorsel="cdn")
                if not isinstance(sonuc, dict) or not isinstance(sonuc.get("html"), str):
                    raise ValueError("kitap_uret biçimi")
            except Exception as e:  # noqa: BLE001
                sonuc, uyari = None, "kitap_uret: %s" % type(e).__name__
        else:
            uyari = "kitap_uret bulunamadı"
        if sonuc is None:
            sonuc = _yedek_kitap(y, veri["urunler"])
        sonuc = dict(sonuc)
        m = _meta(veri, y)
        m["sayfa_sayisi"] = sonuc.get("sayfa_sayisi")
        if uyari:
            m["uretici_uyarisi"] = uyari
        sonuc["meta"] = m
        return sonuc
    return _onbellekli("kitap", veri, uret)


def _site(veri):
    y = yapi(veri)

    def uret():
        fn = _uretici("web_uret", "site_uret")
        if fn is not None:
            try:
                s = fn(y, veri["urunler"])
                if isinstance(s, dict) and isinstance(s.get("ana"), str):
                    return s
            except Exception:  # noqa: BLE001
                pass
        return _yedek_site(y, veri["urunler"])
    return _onbellekli("site", veri, uret)


def bolum(veri, no):
    """no: 1 ya da "01" -> HTML parçası; böyle bir bölüm yoksa None."""
    try:
        key = "bolum-%02d" % int(str(no).replace("bolum-", ""))
    except ValueError:
        return None
    v = _site(veri).get(key)
    return v if isinstance(v, str) else None


def ana(veri):
    return _site(veri).get("ana") or ""


def arama(veri):
    a = _site(veri).get("arama")
    if isinstance(a, (list, dict)):
        return json.dumps(a, ensure_ascii=False, separators=(",", ":"))
    return a if isinstance(a, str) else "[]"


def liste_css(veri):
    return _site(veri).get("css") or ""


def son_durum():
    return dict(_son_durum)


def esitleme_ozeti(veri):
    """/api/durum için eşitleme durumu (veri sözlüğündeki 'esitleme' kaydından; gizli bilgi yok)."""
    e = veri.get("esitleme") if isinstance(veri, dict) else None
    if not isinstance(e, dict):
        return {"yenileme_suruyor": None, "sema": None}
    return {k: e.get(k) for k in ("sema", "zaman", "tam_okuma", "kol_tarama", "yenileme_suruyor", "bekleyen")}
