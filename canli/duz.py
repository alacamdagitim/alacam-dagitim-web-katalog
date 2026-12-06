"""Makinelerin okuyabildiği katalog: arama motorları ve yapay zekâ araçları için düz çıktılar.

Kitap görünümü tarayıcıda çizilir; bir tarayıcı robotu ya da dil modeli içini göremez. Bu modül aynı veriden (yalnız yayındaki
ürünler, eşitlemenin verdiği liste) betik gerektirmeyen çıktılar üretir:

  duz_html   /urunler        bütün ürünler tek HTML sayfasında: tür > marka > ürün > çeşitler (stok kodu, barkod), mağaza bağlantıları
                             ve schema.org ItemList / Product yapılı verisi
  besleme    /urunler.json   aynı içerik JSON olarak
  robots     /robots.txt     taramaya izin + site haritasının adresi
  harita     /sitemap.xml    kitap, liste görünümü ve düz sayfa
  llms       /llms.txt       dil modelleri için kısa tanıtım ve yukarıdaki adresler

Fiyat yok (kataloğun kuralı). Ürün eklenmez, çıkarılmaz, adı değiştirilmez: veri neyse o yazılır; eksik alan boş kalır.
Saf işlevler: dosya okumaz, ağ kullanmaz.
"""
import html
import json
import re

AD = "Alaçam Dağıtım Ürün Kataloğu"
MAGAZA = "https://alacamdagitim.com"
TURSUZ = "Türü girilmemiş"
_TR = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosucgiosuaiuaiu")


def _anahtar(s):
    return (s or "").translate(_TR).casefold()


def _kisa(s, n):
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def _urunler(veri):
    """-> [(tür, marka, ürün)] tür, marka ve ada göre sıralı; türü boş olanlar sonda."""
    liste = veri.get("urunler") if isinstance(veri, dict) else veri
    out = []
    for p in liste or []:
        if not isinstance(p, dict) or not (p.get("title") or "").strip():
            continue
        tur = (p.get("type") or "").strip() or TURSUZ
        out.append((tur, (p.get("brand") or "").strip(), p))
    out.sort(key=lambda t: (t[0] == TURSUZ, _anahtar(t[0]), _anahtar(t[1]), _anahtar(t[2].get("title"))))
    return out


def _satirlar(p):
    return [r for r in (p.get("rows") or []) if isinstance(r, dict)]


def _url(p):
    u = p.get("url") or ""
    return u if isinstance(u, str) and u.startswith("https://") else (MAGAZA + "/products/" + p["handle"] if p.get("handle") else "")


def _gorsel(p):
    u = p.get("image") or ""
    return u if isinstance(u, str) and u.startswith("https://cdn.shopify.com/") else ""


def _gtin(v):
    v = re.sub(r"\D", "", str(v or ""))
    return v if len(v) in (8, 12, 13, 14) else ""


def _zaman(veri):
    m = veri.get("meta") if isinstance(veri, dict) else None
    z = (veri.get("zaman") if isinstance(veri, dict) else None) or (m.get("zaman") if isinstance(m, dict) else None)
    return z if isinstance(z, str) else ""


def besleme(veri, taban):
    """Bütün ürünler JSON olarak. -> str"""
    urunler = []
    for tur, marka, p in _urunler(veri):
        cesitler = []
        for r in _satirlar(p):
            c = {"ad": (r.get("traits") or "").strip() or None, "stok_kodu": r.get("sku") or None, "barkod": r.get("barcode") or None}
            if r.get("packSize"):
                c["paket_ici"] = r.get("packSize")
            if r.get("caseSize"):
                c["koli_ici"] = r.get("caseSize")
                if r.get("caseUnit"):
                    c["koli_birimi"] = r.get("caseUnit")
            cesitler.append(c)
        urunler.append({"ad": p.get("title"), "marka": marka or None, "tur": tur, "url": _url(p) or None, "gorsel": _gorsel(p) or None,
                        "aciklama": _kisa(p.get("description"), 300) or None, "cesitler": cesitler})
    return json.dumps({"ad": AD, "aciklama": "Alaçam Dağıtım'ın toptan horeca ürünleri. Fiyat ve stok bilgisi mağazadadır.",
                       "magaza": MAGAZA, "katalog": taban + "/", "guncelleme": _zaman(veri) or None, "urun_sayisi": len(urunler),
                       "urunler": urunler}, ensure_ascii=False, separators=(",", ":"))


def _yapili(veri, taban):
    ogeler = []
    for i, (tur, marka, p) in enumerate(_urunler(veri), 1):
        u = {"@type": "Product", "name": p.get("title"), "category": tur}
        if marka:
            u["brand"] = {"@type": "Brand", "name": marka}
        if _url(p):
            u["url"] = _url(p)
        if _gorsel(p):
            u["image"] = _gorsel(p)
        rs = _satirlar(p)
        if len(rs) == 1:
            if rs[0].get("sku"):
                u["sku"] = str(rs[0]["sku"])
            if _gtin(rs[0].get("barcode")):
                u["gtin"] = _gtin(rs[0]["barcode"])
        ogeler.append({"@type": "ListItem", "position": i, "item": u})
    d = {"@context": "https://schema.org", "@type": "ItemList", "name": AD, "url": taban + "/urunler", "numberOfItems": len(ogeler),
         "itemListElement": ogeler}
    return json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


_STIL = ("body{margin:0 auto;max-width:980px;padding:24px 16px 64px;font:16px/1.5 system-ui,-apple-system,'Segoe UI',Arial,sans-serif;color:#16181d;background:#fff}"
         "h1{font-size:30px;line-height:1.15;margin:0 0 8px}h2{font-size:22px;margin:40px 0 4px;padding-top:12px;border-top:2px solid #16181d}"
         "h3{font-size:16px;margin:22px 0 6px;padding-left:8px;border-left:4px solid #fec61f}h4{font-size:16px;margin:14px 0 2px}"
         "p{margin:0 0 10px}a{color:#16181d}nav{columns:3 180px;margin:16px 0}nav a{display:block;padding:2px 0}"
         "table{border-collapse:collapse;width:100%;font-size:14px;margin:4px 0 10px}th,td{text-align:left;padding:5px 12px 5px 0;border-bottom:1px solid #e2e2de}"
         "th{font-size:11px;letter-spacing:.06em;text-transform:uppercase;color:#6b6f78}.k{color:#55554f;font-size:14px}"
         "td{overflow-wrap:anywhere}")   # boşluksuz uzun stok kodu dar ekranda sayfayı yana taşırmasın


def duz_html(veri, taban):
    """Bütün ürünler betiksiz tek HTML sayfasında. -> str"""
    e = html.escape
    sirali = _urunler(veri)
    turler, son = [], None
    for tur, _m, _p in sirali:
        if tur != son:
            turler.append(tur)
            son = tur
    kim = {t: "t%d" % i for i, t in enumerate(turler, 1)}
    z = _zaman(veri)
    g = ['<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
         "<title>%s · bütün ürünler</title>" % e(AD),
         '<meta name="description" content="Alaçam Dağıtım toptan horeca ürünlerinin tamamı: %d ürün, %d ürün türü. Stok kodu ve barkodlarıyla, mağaza bağlantılarıyla.">'
         % (len(sirali), len(turler)),
         '<link rel="canonical" href="%s/urunler"><link rel="alternate" type="application/json" href="%s/urunler.json">' % (e(taban), e(taban)),
         '<link rel="icon" href="/favicon.svg" type="image/svg+xml">',
         "<style>%s</style>" % _STIL,
         '<script type="application/ld+json">%s</script></head><body>' % _yapili(veri, taban),
         "<h1>%s</h1>" % e(AD),
         '<p class="k">%d ürün, %d ürün türü%s. Fiyat ve stok bilgisi mağazadadır: <a href="%s">alacamdagitim.com</a>. '
         'Sayfa çevirmeli katalog: <a href="%s/">%s</a> · <a href="%s/urunler.json">JSON</a></p>'
         % (len(sirali), len(turler), (" · son güncelleme " + e(z[:10])) if z else "", MAGAZA, e(taban), e(taban.split("//")[-1]), e(taban)),
         '<nav aria-label="Ürün türleri">' + "".join('<a href="#%s">%s</a>' % (kim[t], e(t)) for t in turler) + "</nav>"]
    tur0, marka0 = None, None
    for tur, marka, p in sirali:
        if tur != tur0:
            g.append('<h2 id="%s">%s</h2>' % (kim[tur], e(tur)))
            tur0, marka0 = tur, None
        if marka != marka0:
            if marka:
                g.append("<h3>%s</h3>" % e(marka))
            marka0 = marka
        u = _url(p)
        g.append("<h4>%s</h4>" % ('<a href="%s">%s</a>' % (e(u), e(p["title"])) if u else e(p["title"])))
        ac = _kisa(p.get("description"), 220)
        if ac:
            g.append('<p class="k">%s</p>' % e(ac))
        rs = _satirlar(p)
        if rs and (len(rs) > 1 or rs[0].get("sku") or rs[0].get("barcode")):
            g.append("<table><thead><tr><th>Çeşit</th><th>Stok kodu</th><th>Barkod</th></tr></thead><tbody>" + "".join(
                "<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (e((r.get("traits") or "").strip() or "—"), e(str(r.get("sku") or "—")),
                                                              e(str(r.get("barcode") or "—"))) for r in rs) + "</tbody></table>")
    g.append("</body></html>")
    return "".join(g)


def robots(taban):
    return "User-agent: *\nAllow: /\nDisallow: /api/\n\nSitemap: %s/sitemap.xml\n" % taban


def harita(veri, taban):
    z = _zaman(veri)[:10]
    son = "<lastmod>%s</lastmod>" % z if re.fullmatch(r"\d{4}-\d{2}-\d{2}", z or "") else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
            "".join("  <url><loc>%s%s</loc>%s</url>\n" % (html.escape(taban), yol, son) for yol in ("/", "/urunler", "/liste.html")) + "</urlset>\n")


def llms(veri, taban):
    n = len(_urunler(veri))
    return ("# %s\n\n> Alaçam Dağıtım'ın toptan horeca (otel, restoran, kafe) ürün kataloğu: %d ürün. Fiyat yoktur; fiyat ve stok bilgisi "
            "mağazadadır (%s).\n\n## Ürün verisi\n\n- [Bütün ürünler, düz HTML](%s/urunler): tür, marka, ürün, çeşit, stok kodu, barkod, mağaza bağlantısı\n"
            "- [Bütün ürünler, JSON](%s/urunler.json): aynı içerik yapılandırılmış olarak\n\n## Okurlar için\n\n- [Sayfa çevirmeli katalog](%s/)\n"
            "- [Liste görünümü](%s/liste.html)\n- [PDF](%s/katalog.pdf)\n" % (AD, n, MAGAZA, taban, taban, taban, taban, taban))
