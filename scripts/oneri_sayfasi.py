#!/usr/bin/env python3
"""Alaçam katalog tasarımı v4 öneri sayfasını üretir.

Çalıştırma (proje kökünden):  python3 -I scripts/oneri_sayfasi.py

Üretilenler
  oneriler/katalog-tasarim-onerileri.html   artifact sayfası (yalnızca içerik)
  oneriler/onizleme/tum.html                bütün sayfa, tam belge olarak
  oneriler/onizleme/sayfa-N-*.html         her örnek sayfa tek başına

Görseller cdn.shopify.com'dan indirilir, oneriler/.onbellek/ altında
saklanır, sips ile JPEG'e çevrilip data URI olarak gömülür.
Python 3.9, yalnızca standart kütüphane.
"""
import base64
import html
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "veri" / "katalog.json"
LOGO = ROOT / "marka" / "logo-yatay.png"
OUT_DIR = ROOT / "oneriler"
OUT = OUT_DIR / "katalog-tasarim-onerileri.html"
PREV = OUT_DIR / "onizleme"
CACHE = OUT_DIR / ".onbellek"

SITE = "https://alacamdagitim.com"
PHONE = "+90 530 148 00 40"
WA = "https://wa.me/905301480040"

PRODUCTS = {p["handle"]: p for p in json.load(open(DATA, encoding="utf-8"))["products"]}


def P(handle):
    return PRODUCTS[handle]


def e(x):
    return html.escape(str(x), quote=True)


def link(path, medium="pdf"):
    sep = "&" if "?" in path else "?"
    return SITE + path + sep + "utm_source=katalog&utm_medium=" + medium


def plink(handle, medium="pdf"):
    return link("/products/" + handle, medium)


def num_tr(n):
    s = "{:,}".format(n).replace(",", ".")
    return s


# --------------------------------------------------------------------------
# Görseller: indir, önbelleğe al, JPEG'e çevir, CSS sınıfı olarak bir kez göm
# --------------------------------------------------------------------------
IMG_CSS = {}


def _cdn(url, width):
    url = re.sub(r"[&?]width=\d+", "", url)
    url = re.sub(r"[&?]format=\w+", "", url)
    sep = "&" if "?" in url else "?"
    return url + sep + "width=" + str(width) + "&format=jpg"


def img(key, url, width=400):
    """key için bir CSS sınıfı döndürür; görseli gerekirse indirir."""
    cls = "i-" + key
    if cls in IMG_CSS:
        return cls
    if not url or "cdn.shopify.com" not in url:
        raise SystemExit("Görsel adresi cdn.shopify.com değil: " + str(url))
    CACHE.mkdir(parents=True, exist_ok=True)
    src = CACHE / (key + "-" + str(width) + ".src")
    jpg = CACHE / (key + "-" + str(width) + ".jpg")
    if not jpg.exists():
        if not src.exists():
            subprocess.run(["curl", "-sSfL", "--retry", "2", "-o", str(src), _cdn(url, width)], check=True)
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "72", "-Z", str(width),
                        str(src), "--out", str(jpg)], check=True, capture_output=True)
    b64 = base64.b64encode(jpg.read_bytes()).decode("ascii")
    IMG_CSS[cls] = "data:image/jpeg;base64," + b64
    return cls


def pimg(handle, width=400, idx=None):
    p = P(handle)
    url = p["images"][idx] if idx is not None else p["image"]
    key = re.sub(r"[^a-z0-9]+", "-", handle)[:40] + ("" if idx is None else "-" + str(idx))
    return img(key, url, width)


def ph(cls, extra=""):
    return '<i class="ph ' + cls + (" " + extra if extra else "") + '" role="img" aria-hidden="true"></i>'


LOGO_URI = "data:image/png;base64," + base64.b64encode(LOGO.read_bytes()).decode("ascii")


def logo(cls=""):
    return '<span class="lg ' + cls + '" role="img" aria-label="Alaçam Dağıtım"></span>'


# Logodaki eğik A: logo-yatay.png'den çizgi çizgi ölçülerek çıkarılan çokgen
# (görüntü pikseli birimiyle, 298 × 270). İçteki üçgen evenodd ile boşaltılır.
A_PATH = "M128 0H190L297.5 220.5H231.5L209 191.5L0 270ZM159.5 64.5L206.5 161.5H112.8Z"


def a_mark(cls):
    return ('<svg class="' + cls + '" viewBox="0 0 298 270" aria-hidden="true" focusable="false">'
            '<path fill-rule="evenodd" d="' + A_PATH + '"/></svg>')


# --------------------------------------------------------------------------
# Site menüsü: 7 bölüm (veri/kaynak/site_menu.txt sırası)
# --------------------------------------------------------------------------
SECTIONS = [
    ("01", "Gıda Ürünleri", "GIDA", (3, 38),
     [("Çaylar", 4), ("Kahveler", 10), ("Şurup, Sos & Püreler", 14), ("Tuz, Şeker & Baharatlar", 31), ("Toz Grubu", 33)]),
    ("02", "Kullan At Grubu", "KULLAN AT", (39, 45),
     [("Servis Kapları", 40), ("Karton Kutular", 42), ("Tabaklar", 44), ("Paket Servis Kutuları", 45)]),
    ("03", "Bardak & Kapaklar", "BARDAK", (46, 70),
     [("Karton Bardaklar", 47), ("Plastik Bardaklar", 54), ("Polikarbonat Bardaklar", 59), ("Parti Bardakları", 65), ("Bardak Aksesuarları", 68)]),
    ("04", "Ekipman & Makineler", "EKİPMAN", (71, 84),
     [("Çay Kazanları", 72), ("Slush Makineleri", 79), ("Izgaralar", 81), ("Kokteyl Ekipmanları", 83), ("Bulaşık Makineleri", 84)]),
    ("05", "Sarf Malzemeleri", "SARF", (85, 108),
     [("Peçete ve Mendiller", 86), ("Servis Gereçleri", 89), ("Mutfak Gereçleri", 92), ("Eldivenler", 97), ("Poşetler", 99), ("Temizlik Ürünleri", 101), ("Kişisel Bakım", 106)]),
    ("06", "Ambalaj, Kağıt Çanta & Torbalar", "AMBALAJ", (109, 120),
     [("Doypack Ambalaj", 110), ("Yan Körüklü Torbalar", 114), ("Çantalar", 116), ("Kese Kağıtları", 120)]),
    ("07", "Baskılı Ürünler", "BASKILI", (121, 126),
     [("Bardaklar", 122), ("Çantalar", 123), ("Esnek Ambalaj", 124), ("Kutular", 125), ("Gıda Dolum Ürünleri", 126)]),
]


def tab(n):
    s = SECTIONS[n - 1]
    return ('<div class="tab" style="--i:' + str(n - 1) + '"><b>' + s[0] + '</b><span>' + e(s[2]) + '</span></div>')


def top(section, sub, page):
    return ('<div class="ts">' + logo() + '<div class="crumb"><b>' + e(section) + '</b><span>›</span>' + e(sub) +
            '</div><span class="pno">' + str(page) + '</span></div>')


def foot(note=False):
    n = '<span class="fn">Örnek sayfa: koli ebatı ve ağırlık değerleri temsilidir.</span>' if note else ""
    return ('<div class="fs"><span><b>alacamdagitim.com</b> · ' + PHONE + ' · Güncel fiyat ve stok mağazada</span>' + n + '</div>')


def qr(url, label="Mağazada gör", cls="", mark=None):
    mk = '<b class="mk mk--qr">' + mark + '</b>' if mark else ""
    return ('<a class="qr ' + cls + '" href="' + e(url) + '">' + mk + '<span class="qrc" data-qr="' + e(url) + '"><span>QR</span></span>'
            '<span class="mg">' + e(label) + '</span></a>')


def props(items):
    return '<p class="props">' + "".join('<span><i>' + e(a) + '</i> <b>' + e(b) + '</b></span>' for a, b in items) + '</p>'


def fam_head(name, brand, sentence, prop_items, qr_url, images=(), img_cls="fim", mark=None):
    """Aile başlığı: 0,6 mm çizgi (CSS), ad + marka, isteğe bağlı görseller, cümle, özellik satırı, QR."""
    ims = ""
    if images:
        ims = '<div class="fims">' + "".join(ph(c, img_cls) for c in images) + '</div>'
    return ('<div class="fx' + (" fx--img" if images else "") + '">'
            '<div class="fh"><h3>' + e(name) + '</h3><span class="br">' + e(brand) + '</span></div>' + ims +
            '<div class="ft"><p class="fd">' + e(sentence) + '</p>' + props(prop_items) + '</div>' +
            qr(qr_url, mark=mark) + '</div>')


DASH = "—"


def _img_mm(span):
    """Birleşik görsel hücresinde görsel kutusunun kenarı (mm): satır sayısıyla büyür."""
    return 15 if span >= 3 else (9 if span == 2 else 4.6)


def table(cols, rows, cls="lt"):
    """cols: [(başlık, genişlik_mm|None, sınıf)]; rows: dict listesi.
    Satır alanları: cells (liste), href, img (sınıf|None), span (görsel hücresi kaç satır kaplar), frame (beyaz/şeffaf ürün).
    Genel kural: bir sütunun bütün hücreleri boşsa o sütun bu tabloda hiç açılmaz; genişliği esnek etiket
    sütununa kalır. En az bir değeri olan sütun kalır ve boş hücrelerde "—" gösterir."""
    keep = [i for i in range(len(cols)) if any(r["cells"][i] not in (None, "") for r in rows)]
    cols = [cols[i] for i in keep]
    rows = [dict(r, cells=[r["cells"][i] for i in keep]) for r in rows]
    has_img = any("img" in r for r in rows)
    cg = ""
    if has_img:
        im_w = max(_img_mm(r.get("span", 1)) for r in rows if "img" in r) + 1.6
        cg += '<col style="width:calc(var(--mm)*' + str(im_w) + ')">'
    for _, w, _c in cols:
        cg += '<col style="width:calc(var(--mm)*' + str(w) + ')">' if w else '<col>'
    cg += '<col style="width:calc(var(--mm)*4)">'
    first = 0 if has_img else 1   # sol kenara yaslanan sütun: görsel ya da ilk veri sütunu
    th = ('<th class="im c1"></th>' if has_img else "") + "".join(
        '<th class="' + c + (" c1" if i == 0 and first else "") + '">' + h + '</th>' for i, (h, _w, c) in enumerate(cols)) + '<th class="go"></th>'
    body = []
    for r in rows:
        tds = ""
        if has_img and r.get("img") is not None:
            sp = r.get("span", 1)
            box = _img_mm(sp)
            st = ' style="width:calc(var(--mm)*' + str(box) + ');height:calc(var(--mm)*' + str(box) + ')"'
            tds += ('<td class="im c1"' + (' rowspan="' + str(sp) + '"' if sp > 1 else "") + '><i class="ph tim ' + r["img"] +
                    (" fr" if r.get("frame") else "") + '"' + st + ' role="img" aria-hidden="true"></i></td>')
        for i, ((h, w, c), v) in enumerate(zip(cols, r["cells"])):
            if i == 0 and first:
                c += " c1"
            v = DASH if v in (None, "") else v
            if c.startswith("nm"):
                v = '<a href="' + e(r["href"]) + '">' + e(v) + '</a>'
            else:
                v = e(v)
            tds += '<td class="' + c + '">' + v + '</td>'
        tds += '<td class="go"><a href="' + e(r["href"]) + '" aria-label="Mağazada gör">↗</a></td>'
        body.append('<tr>' + tds + '</tr>')
    return ('<table class="' + cls + '"><colgroup>' + cg + '</colgroup><thead><tr>' + th + '</tr></thead><tbody>' +
            "".join(body) + '</tbody></table>')


def spec_map(p):
    """specs -> {sütun_adı_küçük: {etiket: değer}}"""
    out = {}
    s = p.get("specs") or {}
    cols = s.get("columns") or []
    for i, c in enumerate(cols):
        out[c.lower()] = {r["label"]: r["values"][i] for r in s.get("rows", [])}
    return out


def mm_num(v):
    return re.sub(r"\s*(mm|gr|g)$", "", v.strip(), flags=re.I)


def koli(v):
    v = re.sub(r"\s*\(cm\)", "", v)
    return v.replace("x", " × ")


def oz_ml(title):
    m = re.search(r"(\d+)\s*OZ\s*-\s*(\d+)\s*ML", title, re.I)
    return (m.group(1) + " oz", m.group(2) + " ml") if m else ("", "")


def case_from_desc(p):
    m = re.search(r"Koli İçerisinde (\d+) Adet", p.get("description") or "")
    return m.group(1) if m else None


# --------------------------------------------------------------------------
# 4 · A Liste — Bardak & Kapaklar › Karton Bardaklar
# --------------------------------------------------------------------------
# Koli ebatı ve kg sitede yok: temsili değerler (sayfa altında tek not).
CUP_BOX = {"4": ("46 × 38 × 40", "6,1"), "7": ("50 × 41 × 44", "6,8"), "8": ("50 × 41 × 46", "7,0"),
           "9": ("42 × 34 × 46", "4,9"), "12": ("46 × 37 × 52", "6,2"), "14": ("47 × 38 × 55", "6,9"),
           "16": ("47 × 38 × 60", "7,4")}
CUP_COLS = [("Stok kodu", 22, "sk"), ("Renk · ölçü", None, "nm"), ("Hacim", 15, "n"), ("Paket içi", 15, "n"),
            ("Koli içi", 15, "n"), ("Koli ebatı cm", 27, "n"), ("Koli kg", 14, "n")]


def cup_rows(groups, dw=False):
    rows = []
    for label, handles in groups:
        frame = label == "Beyaz"   # beyaz kâğıtta beyaz bardak: kılçık çerçeve
        first = True
        for h in handles:
            p = P(h)
            oz, ml = oz_ml(p["title"])
            r = p["rows"][0]
            box, kg = CUP_BOX[oz.split()[0]]
            if dw:
                kg = str(round(float(kg.replace(",", ".")) * 1.35, 1)).replace(".", ",")
            row = {"cells": [r["sku"], label + " · " + oz, ml, str(r["packSize"]), r["caseSize"] or case_from_desc(p),
                             box, kg], "href": plink(h)}
            if first:
                row["img"] = pimg(handles[0])
                row["span"] = len(handles)
                row["frame"] = frame
                first = False
            rows.append(row)
    return rows


def page_list():
    single = cup_rows([
        ("Beyaz", ["arnes-4-oz-beyaz-karton-bardak", "7-oz-beyaz-karton-bardak", "karton-bardak-beyaz-9-oz-50-adet",
                   "karton-bardak-12-oz-50-adet", "14-oz-beyaz-karton-bardak", "arnes-16-oz-beyaz-karton-bardak-sicak-icecek"]),
        ("Kraft", ["arnes-4-oz-kraft-karton-bardak", "arnes-8-oz-kraft-karton-bardak", "arnes-14-oz-kraft-karton-bardak"]),
    ])
    double = cup_rows([
        ("Kraft", ["4-oz-kraft-double-wall-karton-bardak", "8oz-kraft-double-wall-karton-bardak-ekstra-kalin",
                   "14oz-kraft-double-wall-karton-bardak-ekstra-kalin"]),
        ("Beyaz", ["karton-bardak-beyaz-8-oz-double-wall", "karton-bardak-beyaz-14-oz-double-wall"]),
        ("Siyah", ["double-wall-siyah-karton-bardak-8-oz-25-adet", "double-wall-siyah-karton-bardak-14-oz-25-adet"]),
        ("Kraft ripple", ["8-oz-kraft-ripple-karton-bardak", "14-oz-kraft-ripple-karton-bardak"]),
    ], dw=True)

    # Rubikap tabak kapağı: teknik değerler sitenin spec tablosundan
    kh = "rubikap-polikarbonat-tabak-kapagi-16-17-cm-32-cm"
    kp = P(kh)
    sm = spec_map(kp)
    kap_rows = []
    for r in kp["rows"]:
        s = sm[r["traits"].lower()]
        kap_rows.append({"cells": [r["sku"], r["traits"].replace(" CM", " cm"), mm_num(s["Yükseklik"]), mm_num(s["Max. Çap"]),
                                   mm_num(s["Ağırlık"]), s["Koli İçi Adet"], koli(s["Koli Ebatı"]), "0,0"], "href": plink(kh)})
    kap_kg = ["3,2", "6,1", "6,3", "6,5", "9,0", "7,7", "9,1", "6,3", "11,3"]
    for row, kg in zip(kap_rows, kap_kg):
        row["cells"][7] = kg
    kap_cols = [("Stok kodu", 22, "sk"), ("Tabak çapı", None, "nm"), ("Yük. mm", 15, "n"), ("Maks. çap mm", 19, "n"),
                ("Ağırlık g", 15, "n"), ("Koli içi", 15, "n"), ("Koli ebatı cm", 27, "n"), ("Koli kg", 14, "n")]

    # Rubikap Ekon kumlu bardak: 350 ml satırları aynı görseli taşıyor -> birleşik hücre
    eh = "rubikap-ekon-kumlu-bardak"
    ep = P(eh)
    esm = spec_map(ep)
    ek_rows = []
    prev_img = None
    for r in ep["rows"]:
        vol, renk = [x.strip() for x in r["traits"].split("·")]
        s = esm[vol.lower()]
        mat = "Polipropilen" if "WPP" in r["sku"] else "Polikarbonat"
        row = {"cells": [r["sku"], vol.replace(" ML", " ml") + " · " + renk.lower(), mat, mm_num(s["Yükseklik"]),
                         mm_num(s["Max. Çap"]), mm_num(s["Ağırlık"]), str(r["caseSize"]), koli(s["Koli Ebatı"]),
                         "8,6" if vol.startswith("250") else "8,2"],
               "href": plink(eh)}
        if r["image"] != prev_img:
            idx = [i for i, u in enumerate(ep["images"]) if u.split("?")[0] == r["image"].split("?")[0]][0]
            row["img"] = pimg(eh, idx=idx)
            row["span"] = sum(1 for x in ep["rows"] if x["image"] == r["image"])
            row["frame"] = True   # şeffaf ürün
            prev_img = r["image"]
        ek_rows.append(row)
    ek_cols = [("Stok kodu", 22, "sk"), ("Hacim · renk", None, "nm"), ("Malzeme", 22, "tx"), ("Yük. mm", 13, "n"),
               ("Çap mm", 13, "n"), ("Ağırlık g", 14, "n"), ("Koli içi", 13, "n"), ("Koli ebatı cm", 24, "n"), ("Koli kg", 12, "n")]

    body = (
        '<section class="fam">' + fam_head(
            "Tek duvarlı karton bardak", "Alaçam",
            "Sıcak ve soğuk içecek için PE kaplı, baskısız karton bardak; paket 50 adet.",
            [("Malzeme", "PE kaplı karton"), ("Renk", "Beyaz, kraft"), ("Uyumlu kapak", "Ø80, Ø90")],
            link("/collections/tek-duvarli-bardaklar")) + table(CUP_COLS, single) + '</section>'
        '<section class="fam">' + fam_head(
            "Çift duvarlı karton bardak", "Alaçam",
            "Çift duvar ısıyı ele geçirmez, kılıf gerekmez; paket 25 ya da 50 adet.",
            [("Yapı", "Çift duvar"), ("Renk", "Kraft, beyaz, siyah"), ("Yüzey", "Düz, ripple")],
            link("/collections/cift-duvarli-bardaklar")) + table(CUP_COLS, double) + '</section>'
        '<section class="fam">' + fam_head(
            "Polikarbonat tabak kapağı, 16–32 cm", "Rubikap",
            "Büfe ve paket serviste tabağı kapatan, çok kullanımlık yüksek kapak; dokuz çap.",
            [("Malzeme", "Polikarbonat, Tritan, SAN"), ("Renk", "Şeffaf"), ("Çap", "16–32 cm")],
            plink(kh), images=[pimg(kh), pimg(kh, idx=9)], img_cls="fim fim--w") + table(kap_cols, kap_rows) + '</section>'
        '<section class="fam">' + fam_head(
            "Ekon kumlu bardak", "Rubikap",
            "Kumlu yüzeyli, çok kullanımlık bardak; 350 ml kahverengi Wastepresso polipropilendir.",
            [("Malzeme", "PC, Wastepresso PP"), ("Hacim", "250, 350 ml"), ("Kullanım", "Çok kullanımlık")],
            plink(eh)) + table(ek_cols, ek_rows) + '</section>'
    )
    nrows = len(single) + len(double) + len(kap_rows) + len(ek_rows)
    html_ = ('<div class="sheet"><div class="pg pg--in">' + top("Bardak & Kapaklar", "Karton Bardaklar · Polikarbonat", 49) +
             tab(3) + '<div class="body">' + body + '</div>' + foot(note=True) + '</div></div>')
    return html_, nrows


# --------------------------------------------------------------------------
# 5 · B Vitrin — Gıda Ürünleri › Şurup, Sos & Püreler › Şuruplar (Monin 700 ml)
# --------------------------------------------------------------------------
MONIN = [
    "badem-surubu-700-ml", "beyaz-cikolata-surubu-700-ml", "blue-curacao-portakal-kabugu-surubu-700-ml",
    "bogurtlen-surubu-700-ml", "bubble-gum-balonlu-sakiz-surubu-700-ml", "chai-tea-surubu-700-ml",
    "creme-brulee-yanik-krema-surubu-700-ml", "cikolata-surubu-700-ml", "cilek-surubu-700-ml",
    "findik-surubu-700-ml", "frambuaz-surubu-700-ml", "gingerbread-zencefilli-corek-surubu-700-ml",
    "hindistan-cevizi-surubu-700-ml", "karamel-surubu-700-ml", "kavrulmus-findik-surubu-700-ml",
    "kivi-surubu-700-ml", "lavanta-surubu-700-ml", "mango-surubu-700-ml", "muz-surubu-700-ml",
    "speculoos-biskuvi-surubu-700-ml", "tarcin-surubu-700-ml", "tiramisu-surubu-700-ml",
    "tuzlu-karamel-surubu-700-ml", "vanilya-surubu-700-ml",
]


TR_ALPHA = "abcçdefgğhıijklmnoöprsştuüvwxyz"


def tr_key(s):
    """Türkçe alfabe sırası (ç, ğ, ı, ö, ş, ü kendi yerinde)."""
    t = tr_lower(s)
    return [TR_ALPHA.index(ch) if ch in TR_ALPHA else 100 + ord(ch) for ch in t]


def tr_lower(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def monin_item(h):
    p = P(h)
    t = re.sub(r"^Monin\s+", "", p["title"])
    t = re.sub(r",\s*700 ML$", "", t)
    if "|" in t:
        name, sub = [x.strip() for x in t.split("|", 1)]
        sub = sub[0] + tr_lower(sub[1:])
    else:
        name = re.sub(r"\s+Şurubu$", "", t)
        b = [x for x in p["bullets"] if x and len(x) < 26][:2]
        sub = " · ".join(x[0] + tr_lower(x[1:]) for x in b) if b else "Aromalı şurup"
    r = p["rows"][0]
    kunye = [r["sku"] or DASH, "700 ml", "koli " + str(r["caseSize"]) if r["caseSize"] else None, r["barcode"] or DASH]
    return {"name": name, "sub": sub, "kunye": [k for k in kunye if k], "img": pimg(h), "handle": h}


def vitrin_cell(it, medium="pdf"):
    k = ' <i>·</i> '.join(e(x) for x in it["kunye"])
    return ('<div class="vc">' + ph(it["img"], "vi") + '<div class="vt"><a class="vn" href="' + e(plink(it["handle"], medium)) +
            '">' + e(it["name"]) + '</a><span class="vs">' + e(it["sub"]) + '</span><span class="vk">' + k +
            ' <a class="ar" href="' + e(plink(it["handle"], medium)) + '" aria-label="Mağazada gör">↗</a></span></div></div>')


def page_vitrin():
    items = [monin_item(h) for h in MONIN]
    n_store = sum(1 for x in PRODUCTS.values() if x["brand"] == "Monin" and x["type"] == "Şurup" and "700 ML" in x["title"])
    hdr = fam_head("Monin şurupları, 700 ml", "Monin",
                   "Kahve, frappe, kokteyl ve limonata için Fransız şurupları; 1 ölçü şuruba 8 ölçü su ya da süt.",
                   [("Ambalaj", "700 ml cam şişe"), ("Koli içi", "6 şişe"), ("Mağazada", str(n_store) + " aroma")],
                   link("/collections/suruplar"),
                   images=[it["img"] for it in items if it["handle"] in ("vanilya-surubu-700-ml", "karamel-surubu-700-ml",
                                                                          "blue-curacao-portakal-kabugu-surubu-700-ml")])
    grid = '<div class="vg">' + "".join(vitrin_cell(it) for it in items) + '</div>'
    html_ = ('<div class="sheet"><div class="pg pg--in">' + top("Gıda Ürünleri", "Şurup, Sos & Püreler · Şuruplar", 17) + tab(1) +
             '<div class="body body--fill"><section class="fam fam--vt">' + hdr + '</section>' + grid + '</div>' + foot() + '</div></div>')
    return html_, items


# --------------------------------------------------------------------------
# 6 · C Teknik föy — Ekipman & Makineler › Çay Kazanları
# --------------------------------------------------------------------------
def kazan_block(h, title, kv, intro, tech_cols, tech_fn, amb_vals, img_idx, photo=False):
    p = P(h)
    sm = spec_map(p)
    trows, arows = [], []
    for r, av in zip(p["rows"], amb_vals):
        s = sm[r["traits"].lower()]
        model = r["traits"].replace(" LT - ", " lt · ").replace("Demlik", "demlik")
        trows.append({"cells": [r["sku"], model] + tech_fn(s), "href": plink(h)})
        arows.append({"cells": [r["sku"], model, "Tekli koli"] + list(av) + [r.get("caseBarcode")], "href": plink(h)})
    amb_cols = [("Stok kodu", 22, "sk"), ("Model", None, "nm"), ("Ambalaj", 22, "tx"), ("Koli ebatı cm", 30, "n"),
                ("Brüt kg", 16, "n"), ("Hacim m³", 17, "n"), ("Palet içi", 16, "n"), ("Koli barkodu", 26, "n")]   # veride hiç yoksa table() sütunu düşürür
    feats = "".join('<li>' + e(b) + '</li>' for b in [x for x in p["bullets"] if len(x) <= 34][:6])
    kvh = "".join('<div><b>' + e(a) + '</b><span>' + e(b) + '</span></div>' for a, b in kv)
    # Kahraman blok: başlık + marka ve QR üst satırda; altında aynı çerçevede görsel ve sıkı dizilmiş metin sütunu.
    # Görsel çerçevesi metin sütununun yüksekliğine uzar (grid stretch).
    return ('<section class="tf"><div class="tfb"><div class="fh"><h3>' + e(title) + '</h3><span class="br">' + e(p["brand"]) + '</span></div>' +
            ph(pimg(h, 900, idx=img_idx), "tfi" + (" tfi--photo" if photo else "")) +
            '<div class="tft"><p class="fd">' + e(intro) + '</p><div class="kv3">' + kvh + '</div>'
            '<ul class="feat">' + feats + '</ul></div>' + qr(plink(h, "qr")) + '</div>'
            '<h4>Teknik özellikler</h4>' + table(tech_cols, trows) +
            '<h4>Ambalaj ve lojistik</h4>' + table(amb_cols, arows) + '</section>')


def page_foy():
    def num_unit(v, unit):
        return re.sub(r"\s*" + unit + r"$", "", v.strip(), flags=re.I)

    def ebat(v):
        return v.replace(" mm", "").replace("x", " × ")

    k_cols = [("Stok kodu", 22, "sk"), ("Model", None, "nm"), ("Ebat G × D × Y mm", 34, "n"), ("Ağırlık kg", 17, "n"),
              ("Güç kW", 18, "n"), ("Su girişi", 17, "n"), ("Sigorta", 15, "n")]
    k = kazan_block(
        "eko-bakir-cay-kazani-pleytli", "Eko bakır çay kazanı, pleytli",
        [("14–34", "litre kapasite"), ("1–3", "demlik"), ("32 A", "sigorta")],
        "Elektrikli, pleyt ısıtıcılı bakır çay kazanı. Çift cidarlı gövde ısıyı tutar; su seviyesi kendiliğinden tamamlanır. Demlikler fiyata dahil değildir.",
        k_cols,
        lambda s: [ebat(s["Ebat"]), num_unit(s["Ağırlık"], "Kg"), num_unit(s["Güç"], "kW").replace("+", " + "), s["Su girişi"], s["Sigorta"]],
        [("54 × 36 × 46", "7,8", "0,089", "24"), ("64 × 40 × 56", "11,2", "0,143", "16"), ("78 × 40 × 56", "13,5", "0,175", "12")],
        1)
    pr_cols = [("Stok kodu", 22, "sk"), ("Model", None, "nm"), ("Ebat G × D × Y mm", 34, "n"), ("Ağırlık kg", 17, "n"),
               ("Elektrik kW", 18, "n"), ("Gaz kW", 15, "n"), ("Sigorta", 15, "n")]
    pr = kazan_block(
        "bakir-pro-plus-hibrit-smart-cay-makinesi", "Bakır Pro Plus hibrit smart çay makinesi",
        [("20–60", "litre kapasite"), ("2–6", "demlik"), ("Hibrit", "gaz + elektrik")],
        "Bakır gövdeli, gazla ya da elektrikle çalışan çay makinesi. Su 100 °C'ye ulaşınca ısıtmayı keser; 2 yıl üretici garantisi.",
        pr_cols,
        lambda s: [ebat(s["Ebat"]), num_unit(s["Ağırlık"], "Kg"), num_unit(s["Güç"], "kW"), num_unit(s["Gaz Tüketim"], "kW"), s["Sigorta"]],
        [("63 × 61 × 70", "31", "0,269", "6"), ("79 × 61 × 70", "37", "0,337", "6"), ("94 × 61 × 70", "44", "0,401", "4"),
         ("109 × 61 × 70", "51", "0,465", "4"), ("124 × 61 × 70", "60", "0,529", "2")],
        6, photo=True)
    return ('<div class="sheet"><div class="pg pg--in">' + top("Ekipman & Makineler", "Çay Kazanları", 76) + tab(4) +
            '<div class="body">' + k + pr + '</div>' + foot(note=True) + '</div></div>')


# --------------------------------------------------------------------------
# 1 · Kapak
# --------------------------------------------------------------------------
def page_cover():
    secs = "".join('<li><b>' + s[0] + '</b>' + e(s[1]) + '</li>' for s in SECTIONS)
    return ('<div class="sheet sheet--cover"><div class="pg pg--cover">' + logo("lg--cover") +
            '<h2 class="cv-h">Ürün<br>Kataloğu<br><span>2027</span></h2>'
            '<p class="cv-s">Tüm ihtiyaçlarınız, tek adres.</p>'
            '<ol class="cv-l">' + secs + '</ol>'
            '<p class="cv-c"><b>alacamdagitim.com</b><br>' + PHONE + '</p>' + a_mark("cv-a") + '</div></div>')


# --------------------------------------------------------------------------
# 2 · İçindekiler + Bu katalog nasıl okunur
# --------------------------------------------------------------------------
def page_contents():
    rows = ""
    for num, name, _short, (a, b), subs in SECTIONS:
        sb = "".join('<span>' + e(n) + ' <i>' + str(pg) + '</i></span>' for n, pg in subs)
        rows += ('<li><b class="tn">' + num + '</b><div><h3>' + e(name) + '</h3><p>' + sb + '</p></div><span class="tr">' +
                 str(a) + '–' + str(b) + '</span></li>')
    rows += ('<li class="tl"><b class="tn"></b><div><h3>Nasıl sipariş verilir · iletişim</h3></div><span class="tr">127</span></li>')

    kh = "rubikap-polikarbonat-tabak-kapagi-16-17-cm-32-cm"
    kp = P(kh)
    sm = spec_map(kp)
    ex = []
    for r in kp["rows"][2:4]:
        s = sm[r["traits"].lower()]
        ex.append({"cells": [r["sku"], r["traits"].replace(" CM", " cm"), mm_num(s["Yükseklik"]), str(1), s["Koli İçi Adet"]],
                   "href": plink(kh)})
    ex_cols = [('<b class="mk">1</b> Stok kodu', 30, "sk"), ('<b class="mk">2</b> Ölçü · çeşit', None, "nm"),
               ("Yük. mm", 18, "n"), ('<b class="mk">3</b> Paket içi', 22, "n"), ("Koli içi", 18, "n")]
    tbl = table(ex_cols, ex, "lt lt--ex")
    tbl = tbl.replace('<th class="go"></th>', '<th class="go"><b class="mk">4</b></th>')
    legend = [
        ("1", "Stok kodu", "Siparişte ve aramada kullanılan kod. Kodu olmayan satırda “—” görünür."),
        ("2", "Ölçü ve çeşit", "Aynı ailenin satırları ölçüye ya da renge göre sıralanır."),
        ("3", "Paket içi, koli içi", "Paket içi satılan birim; koli içi koli başına adet."),
        ("4", "↗ bağlantısı", "PDF'te satırın tamamı ürün sayfasına gider: fiyat, stok, sepet."),
        ("5", "QR ve Mağazada gör", "Basılı sayfada telefonla okutun; aile sayfası açılır."),
        ("6", "Kenar sekmesi", "Siyah sekme ve sarı numara bölümü gösterir; her bölüm bir basamak aşağıdadır."),
    ]
    lg = "".join('<li><b class="mk">' + a + '</b><div><strong>' + e(b) + '</strong> ' + e(c) + '</div></li>' for a, b, c in legend)
    how = ('<section class="how"><h2>Bu katalog nasıl okunur</h2>'
           '<div class="how-ex">' +
           fam_head("Polikarbonat tabak kapağı, 16–32 cm", "Rubikap",
                    "Ailenin adı, markası, tek cümle açıklaması ve ayırt edici özellikleri başlıkta durur.",
                    [("Malzeme", "Polikarbonat"), ("Renk", "Şeffaf"), ("Çap", "16–32 cm")],
                    plink(kh, "qr"), images=[pimg(kh)], img_cls="fim fim--w", mark="5") + tbl + '</div>'
           '<ol class="lgd">' + lg + '</ol></section>')
    return ('<div class="sheet"><div class="pg pg--in pg--toc">' + top("İçindekiler", "Ürün Kataloğu 2027", 2) +
            '<h2 class="toc-h">İçindekiler</h2><ol class="toc">' + rows + '</ol>' + how + foot() + '</div></div>')


# --------------------------------------------------------------------------
# 3 · Bölüm açılışı — 03 Bardak & Kapaklar
# --------------------------------------------------------------------------
def page_opener():
    sec = SECTIONS[2]
    # site_menu.txt 3. seviye; sayfa numaraları içindekilerle uyumlu ve temsili
    menu = {
        "Karton Bardaklar": [("Tek Duvarlı Karton Bardaklar", 47), ("Çift Duvarlı Karton Bardaklar", 49),
                             ("Karton Bardak Kapakları", 51), ("Desenli Karton Bardaklar", 53)],
        "Plastik Bardaklar": [("PET Bardaklar ve Kapakları", 54), ("Kristal Bardaklar", 56), ("PET Şişeler ve Kapakları", 57),
                              ("Diğer Plastik Bardaklar", 58)],
        "Polikarbonat Bardaklar": [("Su ve Meşrubat Bardakları", 59), ("Kupa ve Fincanlar", 62), ("Diğer Polikarbonat Ürünler", 63)],
        "Parti Bardakları": [("Kadehler", 65), ("Shot Bardakları", 66), ("Kokteyl Bardakları", 67)],
        "Bardak Aksesuarları": [("Bardak Tutacakları", 68), ("Bardak Taşıyıcıları", 69), ("Bardak Standları", 70)],
    }

    def grp(n, pg):
        return ('<li class="og"><b>' + e(n) + '</b><i>' + str(pg) + '</i></li>' +
                "".join('<li><span>' + e(a) + '</span><i>' + str(b) + '</i></li>' for a, b in menu[n]))
    left = "".join(grp(n, pg) for n, pg in sec[4][:2])
    right = "".join(grp(n, pg) for n, pg in sec[4][2:])
    items = '<ul>' + left + '</ul><ul>' + right + '</ul>'
    ps = [x for x in PRODUCTS.values() if "Bardak & Kapaklar" in x["collections"]]
    stat = num_tr(len(ps)) + " ürün · " + num_tr(sum(len(x["rows"]) for x in ps)) + " kalem"
    pics = ["arnes-8-oz-kraft-karton-bardak", "8-oz-kraft-ripple-karton-bardak", "rubikap-premium-polikarbonat-bardak",
            "rubikap-premium-sarap-polikarbonat-bardagi", "karton-bardak-tasiyici-kraft-karton-sapli-2-li-100-adetli"]
    band = "".join(ph(pimg(h), "opi") for h in pics)
    return ('<div class="sheet sheet--open"><div class="pg pg--open">'
            '<div class="op-top"><span>Bölüm</span><span>alacamdagitim.com</span></div>'
            '<span class="op-n">03</span><h2 class="op-h">Bardak &amp; Kapaklar</h2>'
            '<p class="op-s">' + stat + ' · sayfa ' + str(sec[3][0]) + '–' + str(sec[3][1]) + '</p>'
            '<div class="op-l">' + items + '</div>'
            '<div class="op-band"><div class="op-pics">' + band + '</div></div>' + tab(3) + '</div></div>'), stat


# --------------------------------------------------------------------------
# 7 · Sipariş sayfası / arka kapak
# --------------------------------------------------------------------------
def page_order():
    steps = [
        ("1", "Ürünü bulun", "Basılı katalogda QR kodu telefonla okutun. PDF'te satıra ya da ↗ işaretine tıklayın."),
        ("2", "Sepete ekleyin", "Mağazada güncel fiyatı ve stoğu görün, sepete ekleyin. İsterseniz listeyi WhatsApp'tan yazın."),
        ("3", "Teslimat", "Siparişiniz hazırlanır ve gönderilir. Koli ve palet siparişlerinde teslim günü ayrıca bildirilir."),
    ]
    st = "".join('<li><b>' + a + '</b><h3>' + e(b) + '</h3><p>' + e(c) + '</p></li>' for a, b, c in steps)
    names = sorted({x["brand"] for x in PRODUCTS.values() if x["brand"] and x["brand"] != "Alaçam Dağıtım"}, key=tr_key)
    brands = "".join('<li>' + e(n) + '</li>' for n in ["Alaçam Dağıtım"] + names)
    return ('<div class="sheet sheet--order"><div class="pg pg--order">'
            '<h2 class="or-h">Nasıl sipariş verilir</h2><ol class="or-s">' + st + '</ol>'
            '<div class="or-c"><div class="or-t"><span>Telefon ve WhatsApp</span><b>' + PHONE + '</b>'
            '<span>Web</span><b>alacamdagitim.com</b></div>' +
            qr(WA, "WhatsApp'tan yaz", "qr--l") + qr(link("/", "qr"), "Mağazaya git", "qr--l") + '</div>'
            '<p class="or-n"><b>Baskılı ürünler</b> Logolu bardak, çanta, kutu ve ambalajda fiyat adede ve baskıya göre değişir. '
            'Bu ürünlerde “Mağazada gör” yerine “Teklif al” yazar; QR teklif formunu açar.</p>'
            '<section class="or-m"><h3>Katalogdaki markalar</h3><ul>' + brands + '</ul></section>'
            '<div class="or-band">' + logo("lg--back") + '<p>Tüm ihtiyaçlarınız, tek adres.</p>'
            '<span class="or-sm">Ürün Kataloğu 2027 · Fiyat ve stok mağazada güncellenir.</span>' + a_mark("or-a") + '</div>'
            '</div></div>')


# --------------------------------------------------------------------------
# 8 · Web sürümü (390 px telefon)
# --------------------------------------------------------------------------
def page_web(items):
    secs = "".join('<li><b>' + s[0] + '</b><span>' + e(s[1]) + '</span><i>›</i></li>' for s in SECTIONS)
    cells = "".join(vitrin_cell(it, "web") for it in items[:6])
    return ('<div class="phone"><div class="wb-top">' + logo("lg--web") + '<span class="wb-pdf">Ürün Kataloğu 2027</span></div>'
            '<div class="wb-in"><div class="wb-search">Ürün, marka ya da stok kodu ara</div>'
            '<ol class="wb-secs">' + secs + '</ol>'
            '<div class="wb-h"><span>01 · Gıda Ürünleri › Şuruplar</span><b>Monin şurupları, 700 ml</b></div>'
            '<div class="wb-cells">' + cells + '</div></div>'
            '<div class="wb-bar"><span>Kataloğu PDF olarak indir</span><b>↓</b></div></div>')


# --------------------------------------------------------------------------
# CSS
# --------------------------------------------------------------------------
CSS = r"""
/* ===== 1. Tokenlar ===== */
:root{
  --bg:#f4f4f1; --surface:#ffffff; --ink:#111111; --ink-2:#5c616d; --line:#dcdcd7;
  --yellow:#fec61f; --slate:#6c7280;
  --fh:"Poppins", "Helvetica Neue", Arial, sans-serif;
  --fb:"Instrument Sans", "Helvetica Neue", Arial, system-ui, sans-serif;
}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){
  --bg:#141414; --surface:#1d1d1c; --ink:#f1f1ee; --ink-2:#a6a9b1; --line:#323230; color-scheme:dark }}
:root[data-theme="dark"]{
  --bg:#141414; --surface:#1d1d1c; --ink:#f1f1ee; --ink-2:#a6a9b1; --line:#323230; color-scheme:dark }

/* ===== 2. Sayfa (ekran) ===== */
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--fb);font-size:16px;line-height:1.55}
.wrap{max-width:1240px;margin:0 auto;padding-block:32px 96px;
  padding-left:max(16px, env(safe-area-inset-left, 0px));padding-right:max(16px, env(safe-area-inset-right, 0px))}
a{color:inherit}
:focus-visible{outline:2px solid var(--yellow);outline-offset:2px}
h1,h2,h3{font-family:var(--fh);font-weight:600;letter-spacing:-.02em;margin:0}
.hd{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.2fr);gap:24px 48px;align-items:end;padding-bottom:28px;border-bottom:2px solid var(--ink)}
.hd .lg{display:block;width:220px;height:50px;margin-bottom:28px}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]) .hd .lg{filter:invert(1)}}
:root[data-theme="dark"] .hd .lg{filter:invert(1)}
.hd h1{font-weight:700;font-size:clamp(34px,5.6vw,64px);line-height:1}
.hd p{margin:0;max-width:60ch;color:var(--ink-2)}
.hd p+p{margin-top:10px}
.hd p.src{font-size:14px}
.sec{margin-top:72px}
.sec>h2{font-size:clamp(24px,3vw,34px);font-weight:700;padding-bottom:12px;border-bottom:1px solid var(--line);margin-bottom:24px}
.chg{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:48px}
.chg li{min-width:0;display:grid;grid-template-columns:20px minmax(0,1fr);gap:0 12px;padding:14px 0;border-bottom:1px solid var(--line);color:var(--ink-2);font-size:15px}
.chg li::before{content:"";width:8px;height:8px;background:var(--yellow);margin-top:.55em}
.chg b{display:block;color:var(--ink);font-weight:600}

.mocks{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:56px 40px}
.mock{margin:0;min-width:0}
.mock.big{grid-column:1/-1}
.mock.big .sbox{max-width:1000px;margin:0 auto}
.sbox{min-width:0}
.mock .sheet{cursor:zoom-in}
.mock.big .sheet{cursor:zoom-out}
.mock figcaption{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 16px;margin-top:16px;font-size:15px;color:var(--ink-2)}
.mock.big figcaption{max-width:1000px;margin-left:auto;margin-right:auto}
.mock figcaption b{display:block;color:var(--ink);font-family:var(--fh);font-weight:600;font-size:17px}
.mock figcaption b em{font-style:normal;font-variant-numeric:tabular-nums;color:var(--ink-2);font-weight:500;margin-right:8px}
.zb{align-self:start;font:inherit;font-size:14px;font-weight:600;color:var(--ink);background:none;border:0;border-bottom:2px solid var(--yellow);padding:2px 0;cursor:pointer}
.webbox{display:block;overflow-x:auto}

.sys{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:40px 48px}
.sys h3{font-size:18px;margin-bottom:14px}
.sw{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px 16px}
.sw li{min-width:0;font-size:14px;color:var(--ink-2)}
.sw i{display:block;height:64px;border:1px solid var(--line);margin-bottom:8px}
.sw b{display:block;color:var(--ink);font-weight:600}
.sw code{font-family:var(--fb);font-variant-numeric:tabular-nums}
.ty{border-top:1px solid var(--line);padding:14px 0}
.ty:last-child{border-bottom:1px solid var(--line)}
.ty span{font-size:13px;color:var(--ink-2)}
.ty p{margin:4px 0 0;font-size:26px;line-height:1.2;overflow-wrap:anywhere}
.ty .t1{font-family:var(--fh);font-weight:700;letter-spacing:-.02em}
.ty .t2{font-family:var(--fb);font-stretch:87%;font-variant-numeric:tabular-nums;font-size:20px}
.rules{margin:0;padding:0;list-style:none;grid-column:1/-1;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:40px}
.rules li{min-width:0;padding:14px 0;border-top:1px solid var(--line);font-size:15px;color:var(--ink-2)}
.rules b{display:block;color:var(--ink);font-weight:600}
.road{margin:0;padding:0;list-style:none;counter-reset:r}
.road li{display:grid;grid-template-columns:48px minmax(0,1fr);gap:12px;padding:16px 0;border-top:1px solid var(--line);color:var(--ink-2)}
.road li:last-child{border-bottom:1px solid var(--line)}
.road li::before{counter-increment:r;content:counter(r);font-family:var(--fh);font-weight:700;font-size:28px;line-height:1;color:var(--ink)}
.road li::before{justify-self:start}
.road li.now::before{background:linear-gradient(transparent 62%, var(--yellow) 62%)}
.road b{color:var(--ink);font-weight:600}
.dec{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:48px}
.dec li{min-width:0;padding:16px 0;border-top:1px solid var(--line);color:var(--ink-2);font-size:15px}
.dec b{display:block;color:var(--ink);font-family:var(--fh);font-weight:600;font-size:17px;margin-bottom:4px}
.dec code{font-family:var(--fb);font-weight:600;color:var(--ink)}

@media (max-width:860px){
  .hd,.sys{grid-template-columns:minmax(0,1fr)}
  .mocks{grid-template-columns:minmax(0,1fr)}
  .rules{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media (max-width:600px){
  .chg,.dec,.rules{grid-template-columns:minmax(0,1fr)}
  .sw{grid-template-columns:repeat(2,minmax(0,1fr))}
  .sbox{overflow-x:auto}
  .sbox .sheet{min-width:560px}
}

/* ===== 3. Kâğıt: A4, kap birimi milimetre ===== */
.sheet{container-type:inline-size;position:relative;width:100%;aspect-ratio:210/297;background:#fff;color:#111;overflow:hidden;
  box-shadow:0 1px 2px rgba(0,0,0,.08),0 18px 40px -20px rgba(0,0,0,.45)}
.pg{--mm:calc(100cqw / 210);position:absolute;inset:0;font-family:var(--fb);font-size:calc(var(--mm)*2.4);line-height:1.3;color:#111}
.pg h2,.pg h3,.pg h4{font-family:var(--fh);letter-spacing:-.02em;margin:0;color:inherit}
.pg a{text-decoration:none;color:inherit}
.pg--in{padding:calc(var(--mm)*10) calc(var(--mm)*15) calc(var(--mm)*12) calc(var(--mm)*12);display:flex;flex-direction:column}
.lg{display:inline-block;background:url(LOGO_URI) left center/contain no-repeat;aspect-ratio:1200/270}
.ph{display:block;background:#fff center/contain no-repeat;filter:brightness(1.025)}
.tfi--photo{filter:none}

/* üst şerit, alt şerit, sekme */
.ts{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:calc(var(--mm)*4);
  padding-bottom:calc(var(--mm)*2);border-bottom:calc(var(--mm)*.6) solid #111;margin-bottom:calc(var(--mm)*3.5)}
.ts .lg{height:calc(var(--mm)*7)}
.crumb{text-align:center;font-size:calc(var(--mm)*2.45);color:#111;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.crumb b{font-family:var(--fh);font-weight:600}
.crumb span{color:var(--slate);margin:0 calc(var(--mm)*1.4)}
.pno{display:grid;place-items:center;min-width:calc(var(--mm)*10);height:calc(var(--mm)*7);padding:0 calc(var(--mm)*1.5);
  background:#111;color:#fff;font-family:var(--fh);font-weight:600;font-size:calc(var(--mm)*3.2);font-variant-numeric:tabular-nums}
.fs{position:absolute;left:calc(var(--mm)*12);right:calc(var(--mm)*15);bottom:calc(var(--mm)*5);display:flex;justify-content:space-between;gap:calc(var(--mm)*4);
  font-size:calc(var(--mm)*1.9);color:var(--slate);white-space:nowrap}
.fs b{color:#111;font-weight:600}
.tab{position:absolute;right:0;width:calc(var(--mm)*8.5);top:calc(var(--mm)*(26 + var(--i) * 35));height:calc(var(--mm)*31);
  background:#111;display:flex;flex-direction:column;align-items:center;gap:calc(var(--mm)*2);padding-top:calc(var(--mm)*2.2)}
.tab b{font-family:var(--fh);font-weight:700;color:var(--yellow);font-size:calc(var(--mm)*3.4);line-height:1;font-variant-numeric:tabular-nums}
.tab span{writing-mode:vertical-rl;color:#fff;font-weight:600;font-size:calc(var(--mm)*1.7);letter-spacing:.14em}
.body{flex:1;min-height:0;display:flex;flex-direction:column}

/* aile bloğu */
.fam{border-top:calc(var(--mm)*.6) solid #111;padding-top:calc(var(--mm)*1.3)}
.fam+.fam{margin-top:calc(var(--mm)*3.8)}
.fx{display:grid;grid-template-columns:minmax(0,1fr) calc(var(--mm)*15);grid-template-areas:"h q" "t q";column-gap:calc(var(--mm)*4);margin-bottom:calc(var(--mm)*.8)}
.fx--img{grid-template-columns:auto minmax(0,1fr) calc(var(--mm)*15);grid-template-areas:"h h q" "i t q"}
.fx .fh{grid-area:h}
.fx .fims{grid-area:i;margin-top:calc(var(--mm)*.8)}
.fx .ft{grid-area:t;margin-top:calc(var(--mm)*1);min-width:0}
.fx .qr{grid-area:q;align-self:start}
.fh{display:flex;justify-content:space-between;align-items:baseline;gap:calc(var(--mm)*4)}
.fh h3{font-weight:700;font-size:calc(var(--mm)*4.4);line-height:1.15}
.br{font-family:var(--fb);font-weight:600;font-size:calc(var(--mm)*1.9);letter-spacing:.14em;text-transform:uppercase;color:var(--slate);white-space:nowrap}
.fims{display:flex;gap:calc(var(--mm)*1)}
.fim{width:calc(var(--mm)*22);height:calc(var(--mm)*22)}
.fim--w{width:calc(var(--mm)*30);height:calc(var(--mm)*14);background-size:cover}
.fim--s{width:calc(var(--mm)*17);height:calc(var(--mm)*17)}
.fd{margin:0 0 calc(var(--mm)*1.3);font-size:calc(var(--mm)*2.45);color:#111;max-width:64em}
.props{margin:0;display:flex;flex-wrap:wrap;row-gap:calc(var(--mm)*.8);font-size:calc(var(--mm)*2.2)}
.props span{padding:0 calc(var(--mm)*2.2);border-left:calc(var(--mm)*.2) solid #c9c9c4;white-space:nowrap}
.props span:first-child{padding-left:0;border-left:0}
.props i{font-style:normal;color:var(--slate)}
.props b{font-weight:600}
.qr{position:relative;display:flex;flex-direction:column;align-items:center;gap:calc(var(--mm)*.6);width:calc(var(--mm)*15)}
.mk--qr{position:absolute;left:calc(var(--mm)*-4.2);bottom:0}
.qrc{display:block;width:calc(var(--mm)*13);height:calc(var(--mm)*13)}
.qrc>span{display:grid;place-items:center;width:100%;height:100%;border:calc(var(--mm)*.3) dashed #b5b5b0;color:#8a8a86;font-weight:600;font-size:calc(var(--mm)*2.2)}
.qrc canvas{display:none!important}
.qrc img{display:block;width:100%!important;height:100%!important;image-rendering:pixelated}
.mg{font-weight:600;font-size:calc(var(--mm)*1.9);white-space:nowrap;border-bottom:calc(var(--mm)*.8) solid var(--yellow);line-height:1.25}

/* liste tablosu */
.lt{width:100%;table-layout:fixed;border-collapse:collapse;font-family:var(--fb);font-stretch:87%;font-size:calc(var(--mm)*2.3);
  color:#111;font-variant-numeric:tabular-nums;line-height:1.15}
.lt th{font-size:calc(var(--mm)*1.7);font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--slate);text-align:left;
  padding:0 calc(var(--mm)*1.2) calc(var(--mm)*.9);border-bottom:calc(var(--mm)*.3) solid #111;vertical-align:bottom;white-space:nowrap;overflow:hidden}
.lt td{height:calc(var(--mm)*5.2);padding:0 calc(var(--mm)*1.2);border-bottom:calc(var(--mm)*.2) solid #e2e2de;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;vertical-align:middle}
.lt .c1{padding-left:0}
.lt .n{text-align:right}
.lt td.sk{font-weight:600}
.lt td.nm{font-weight:500}
.lt td.im{padding:calc(var(--mm)*.3) calc(var(--mm)*1) calc(var(--mm)*.3) 0;vertical-align:middle}
.lt td.im{text-align:left}
.lt .tim{margin:0;background-size:125%}
.lt .tim.fr{border:calc(var(--mm)*.15) solid #e2e2de}
.lt .go{padding:0;text-align:right}
.lt th.go{border-bottom:calc(var(--mm)*.3) solid #111}
.lt td.go a{color:var(--slate);font-size:calc(var(--mm)*2.2)}

/* vitrin */
.body--fill{min-height:0}
.fam--vt{border-top:calc(var(--mm)*.6) solid #111}
.vg{flex:1;min-height:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));grid-template-rows:repeat(12,minmax(0,1fr));grid-auto-flow:column;
  border-top:calc(var(--mm)*.3) solid #111}
.vc{display:grid;grid-template-columns:calc(var(--mm)*15) minmax(0,1fr);gap:calc(var(--mm)*3);align-items:center;min-height:0;
  border-bottom:calc(var(--mm)*.2) solid #e2e2de;padding-right:calc(var(--mm)*3)}
.vc:nth-child(n+13){border-left:calc(var(--mm)*.2) solid #e2e2de;padding-left:calc(var(--mm)*3);padding-right:0}
.vi{width:calc(var(--mm)*15);height:calc(var(--mm)*15)}
.vt{display:flex;flex-direction:column;min-width:0;gap:calc(var(--mm)*.35)}
.vn{font-family:var(--fh);font-weight:600;font-size:calc(var(--mm)*2.9);line-height:1.15;letter-spacing:-.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vs{font-size:calc(var(--mm)*2.2);color:#3d414a;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.vk{font-stretch:87%;font-size:calc(var(--mm)*2.1);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#111}
.vk i{font-style:normal;color:var(--slate)}
.vk .ar{color:var(--slate);margin-left:calc(var(--mm)*.6)}

/* teknik föy */
.tf{border-top:calc(var(--mm)*.6) solid #111;padding-top:calc(var(--mm)*1.3)}
.tf+.tf{margin-top:calc(var(--mm)*8)}
.tfb{display:grid;grid-template-columns:calc(var(--mm)*70) minmax(0,1fr) calc(var(--mm)*15);grid-template-areas:"h h q" "i t q";column-gap:calc(var(--mm)*5);row-gap:calc(var(--mm)*2)}
.tfb .fh{grid-area:h}
.tfb .qr{grid-area:q;align-self:start}
.tfi{grid-area:i;width:calc(var(--mm)*70);min-height:calc(var(--mm)*30);align-self:stretch;border:calc(var(--mm)*.15) solid #e2e2de;background-size:contain}
.tfi--photo{background-size:cover}
.tft{grid-area:t;min-width:0}
.tft .fd{font-size:calc(var(--mm)*2.7);line-height:1.35}
.kv3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));border-top:calc(var(--mm)*.2) solid #c9c9c4;border-bottom:calc(var(--mm)*.2) solid #c9c9c4;margin:calc(var(--mm)*1) 0 calc(var(--mm)*2)}
.kv3 div{padding:calc(var(--mm)*2) calc(var(--mm)*2.2);border-left:calc(var(--mm)*.2) solid #c9c9c4;min-width:0}
.kv3 div:first-child{border-left:0;padding-left:0}
.kv3 b{display:block;font-family:var(--fh);font-weight:700;font-size:calc(var(--mm)*7);line-height:1.05;letter-spacing:-.03em;font-variant-numeric:tabular-nums;white-space:nowrap}
.kv3 span{display:block;margin-top:calc(var(--mm)*.6);font-size:calc(var(--mm)*2.1);color:var(--slate)}
.feat{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:calc(var(--mm)*4);font-size:calc(var(--mm)*2.45)}
.feat li{padding:calc(var(--mm)*1.25) 0;border-bottom:calc(var(--mm)*.2) solid #e2e2de}
.tf h4{font-weight:600;font-size:calc(var(--mm)*2.9);margin:calc(var(--mm)*4.6) 0 calc(var(--mm)*1.6)}

/* kapak */
.sheet--cover{background:var(--yellow)}
.pg--cover{padding:calc(var(--mm)*16) calc(var(--mm)*16)}
.lg--cover{height:calc(var(--mm)*13.5);width:calc(var(--mm)*60)}
.cv-h{margin-top:calc(var(--mm)*26)!important;font-weight:700;font-size:calc(var(--mm)*19);line-height:.95;letter-spacing:-.035em!important}
.cv-h span{display:inline-block;margin-top:calc(var(--mm)*2)}
.cv-s{margin:calc(var(--mm)*6) 0 0;font-size:calc(var(--mm)*4.6);font-weight:500}
.cv-l{position:absolute;left:calc(var(--mm)*16);bottom:calc(var(--mm)*32);margin:0;padding:0;list-style:none;font-size:calc(var(--mm)*2.9);font-weight:500;line-height:1.55}
.cv-l b{display:inline-block;width:calc(var(--mm)*8);font-family:var(--fh);font-weight:700;font-variant-numeric:tabular-nums}
.cv-c{position:absolute;left:calc(var(--mm)*16);bottom:calc(var(--mm)*14);margin:0;font-size:calc(var(--mm)*3);line-height:1.4;font-variant-numeric:tabular-nums}
.cv-c b{font-family:var(--fh);font-weight:700}
.cv-a{position:absolute;left:calc(var(--mm)*48);top:calc(var(--mm)*95);height:calc(var(--mm)*215);width:auto;aspect-ratio:298/270;fill:#111}

/* içindekiler */
.pg--toc .toc-h{font-weight:700;font-size:calc(var(--mm)*9);margin-bottom:calc(var(--mm)*4)}
.toc{list-style:none;margin:0;padding:0;border-top:calc(var(--mm)*.6) solid #111}
.toc li{display:grid;grid-template-columns:calc(var(--mm)*17) minmax(0,1fr) calc(var(--mm)*20);gap:calc(var(--mm)*2);align-items:baseline;padding:calc(var(--mm)*4.3) 0 calc(var(--mm)*4.6);border-bottom:calc(var(--mm)*.2) solid #e2e2de}
.tn{font-family:var(--fh);font-weight:700;font-size:calc(var(--mm)*7);line-height:1;font-variant-numeric:tabular-nums}
.toc h3{font-weight:600;font-size:calc(var(--mm)*4.6);line-height:1.2}
.toc p{margin:calc(var(--mm)*1.2) 0 0;font-size:calc(var(--mm)*2.5);color:#111;display:flex;flex-wrap:wrap;column-gap:calc(var(--mm)*4);row-gap:calc(var(--mm)*.4)}
.toc p i{font-style:normal;color:var(--slate);font-variant-numeric:tabular-nums}
.tr{text-align:right;font-family:var(--fh);font-weight:600;font-size:calc(var(--mm)*3.8);font-variant-numeric:tabular-nums}
.toc li.tl h3{font-size:calc(var(--mm)*3.4)}
.toc li.tl .tr{font-size:calc(var(--mm)*3.4)}
.how{margin-top:auto;padding-top:calc(var(--mm)*4)}
.how>h2{font-weight:700;font-size:calc(var(--mm)*4.8);margin-bottom:calc(var(--mm)*3)!important}
.how-ex{padding:calc(var(--mm)*1.4) 0 0;border-top:calc(var(--mm)*.6) solid #111}
.how-ex .fh h3{font-size:calc(var(--mm)*4)}
.how-ex .lt{font-size:calc(var(--mm)*2.6)}
.how-ex .lt td{height:calc(var(--mm)*6.2)}
.how-ex .lt th{font-size:calc(var(--mm)*1.9)}
.mk{display:inline-grid;place-items:center;width:calc(var(--mm)*3.2);height:calc(var(--mm)*3.2);background:#111;color:#fff;font-family:var(--fh);font-weight:600;
  font-size:calc(var(--mm)*1.9);letter-spacing:0;vertical-align:middle;margin-right:calc(var(--mm)*.6);line-height:1}
.lt--ex th{color:#111}
.lt--ex th .mk{margin-right:calc(var(--mm)*.8)}
.lt--ex th.go{overflow:visible;vertical-align:bottom}
.lt--ex th.go .mk{margin:0}
.lgd{list-style:none;margin:calc(var(--mm)*4) 0 0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:calc(var(--mm)*3) calc(var(--mm)*5);font-size:calc(var(--mm)*2.3);line-height:1.35}
.lgd li{display:grid;grid-template-columns:calc(var(--mm)*4.2) minmax(0,1fr);align-items:start}
.lgd strong{font-weight:600}

/* bölüm açılışı */
.sheet--open{background:#111;color:#fff}
.pg--open{padding:calc(var(--mm)*14) calc(var(--mm)*20) 0 calc(var(--mm)*16);color:#fff}
.op-top{display:flex;justify-content:space-between;font-size:calc(var(--mm)*2.2);font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#a9adb6}
.op-n{display:block;font-family:var(--fh);font-weight:700;color:var(--yellow);font-size:calc(var(--mm)*62);line-height:.8;letter-spacing:-.05em;margin:calc(var(--mm)*10) 0 0 calc(var(--mm)*-3);font-variant-numeric:tabular-nums}
.op-h{font-weight:700;font-size:calc(var(--mm)*12);line-height:1;letter-spacing:-.03em!important;margin-top:calc(var(--mm)*6)!important}
.op-s{margin:calc(var(--mm)*3) 0 0;font-size:calc(var(--mm)*3.2);color:#c9ccd2;font-variant-numeric:tabular-nums}
.op-l{margin:calc(var(--mm)*9) 0 0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:calc(var(--mm)*10);align-items:start}
.op-l ul{list-style:none;margin:0;padding:0}
.op-l li{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:calc(var(--mm)*3);align-items:baseline;padding:calc(var(--mm)*1.15) 0;border-bottom:calc(var(--mm)*.2) solid #3a3b3f;font-size:calc(var(--mm)*2.6);color:#c9ccd2}
.op-l li.og{border-top:calc(var(--mm)*.4) solid #fff;border-bottom-color:#5a5b60;padding-top:calc(var(--mm)*1.8);color:#fff}
.op-l li.og:not(:first-child){margin-top:calc(var(--mm)*4)}
.op-l b{font-family:var(--fh);font-weight:600;font-size:calc(var(--mm)*3.6)}
.op-l i{font-style:normal;font-family:var(--fh);font-weight:600;font-variant-numeric:tabular-nums}
.op-l li.og i{font-size:calc(var(--mm)*3.6)}
.op-band{position:absolute;left:0;right:0;bottom:0;height:calc(var(--mm)*96);background:#fff;clip-path:polygon(0 52%, 100% 13.7%, 100% 100%, 0 100%)}
.op-pics{position:absolute;left:calc(var(--mm)*12);right:calc(var(--mm)*14);bottom:calc(var(--mm)*10);display:flex;align-items:flex-end;justify-content:space-between}
.opi{width:calc(var(--mm)*34);height:calc(var(--mm)*36)}
.op-pics .opi:nth-child(2){height:calc(var(--mm)*42)}
.op-pics .opi:nth-child(3){height:calc(var(--mm)*48)}
.op-pics .opi:nth-child(4){height:calc(var(--mm)*54)}
.op-pics .opi:nth-child(5){height:calc(var(--mm)*60)}

/* sipariş / arka kapak */
.pg--order{padding:calc(var(--mm)*20) calc(var(--mm)*16) 0}
.or-h{font-weight:700;font-size:calc(var(--mm)*11);line-height:1}
.or-s{list-style:none;margin:calc(var(--mm)*11) 0 0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:calc(var(--mm)*7)}
.or-s li{border-top:calc(var(--mm)*.6) solid #111;padding-top:calc(var(--mm)*2.5)}
.or-s b{display:block;font-family:var(--fh);font-weight:700;font-size:calc(var(--mm)*20);line-height:1}
.or-s h3{font-weight:600;font-size:calc(var(--mm)*4.2);margin:calc(var(--mm)*3) 0 calc(var(--mm)*1.6)}
.or-s p{margin:0;font-size:calc(var(--mm)*2.8);line-height:1.4}
.or-c{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:calc(var(--mm)*7);align-items:end;margin-top:calc(var(--mm)*14);padding-top:calc(var(--mm)*4);border-top:calc(var(--mm)*.6) solid #111}
.or-t span{display:block;font-size:calc(var(--mm)*2.2);color:var(--slate)}
.or-t b{display:block;font-family:var(--fh);font-weight:700;font-size:calc(var(--mm)*7.4);line-height:1.15;letter-spacing:-.02em;font-variant-numeric:tabular-nums;margin-bottom:calc(var(--mm)*2.5)}
.or-t b:last-child{margin-bottom:0}
.qr--l{width:calc(var(--mm)*32)}
.qr--l .qrc{width:calc(var(--mm)*30);height:calc(var(--mm)*30)}
.qr--l .mg{font-size:calc(var(--mm)*2.3)}
.or-n{margin:calc(var(--mm)*9) 0 0;padding-top:calc(var(--mm)*3);border-top:calc(var(--mm)*.2) solid #c9c9c4;font-size:calc(var(--mm)*2.8);line-height:1.4;max-width:calc(var(--mm)*125)}
.or-n b{font-family:var(--fh);font-weight:600;margin-right:calc(var(--mm)*1.5)}
.or-m{margin-top:calc(var(--mm)*5);padding-top:calc(var(--mm)*2.4);border-top:calc(var(--mm)*.6) solid #111;max-width:calc(var(--mm)*178)}
.or-m h3{font-weight:600;font-size:calc(var(--mm)*3)}
.or-m ul{list-style:none;margin:calc(var(--mm)*2) 0 0;padding:0;columns:5;column-gap:calc(var(--mm)*4);font-size:calc(var(--mm)*2.3);line-height:1.6;color:#111}
.or-m li{break-inside:avoid;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.or-band{position:absolute;left:0;right:0;bottom:0;height:calc(var(--mm)*100);background:var(--yellow);clip-path:polygon(0 50%, 100% 0, 100% 100%, 0 100%);overflow:hidden}
.lg--back{position:absolute;left:calc(var(--mm)*16);bottom:calc(var(--mm)*30);height:calc(var(--mm)*13.5);width:calc(var(--mm)*60)}
.or-band p{position:absolute;left:calc(var(--mm)*16);bottom:calc(var(--mm)*19);margin:0;font-family:var(--fh);font-weight:600;font-size:calc(var(--mm)*4.6);letter-spacing:-.01em}
.or-band .or-sm{position:absolute;left:calc(var(--mm)*16);bottom:calc(var(--mm)*12);font-size:calc(var(--mm)*2.3)}
.or-a{position:absolute;left:calc(var(--mm)*112);top:calc(var(--mm)*24);height:calc(var(--mm)*98);width:auto;aspect-ratio:298/270;fill:#111}

/* web (telefon) */
.phone{width:390px;height:844px;margin:0 auto;position:relative;overflow:hidden;background:#fff;color:#111;border:1px solid #cfcfca;font-family:var(--fb);font-size:15px;line-height:1.35;
  box-shadow:0 1px 2px rgba(0,0,0,.08),0 18px 40px -20px rgba(0,0,0,.45)}
.phone a{text-decoration:none;color:inherit}
.wb-top{display:flex;justify-content:space-between;align-items:center;height:56px;padding:0 16px;border-bottom:2px solid #111}
.lg--web{height:26px}
.wb-pdf{font-size:13px;font-weight:600;color:#6c7280}
.wb-in{padding:12px 16px 80px}
.wb-search{border:1px solid #111;height:44px;display:flex;align-items:center;padding:0 12px;color:#6c7280;font-size:15px}
.wb-secs{list-style:none;margin:14px 0 0;padding:0;border-top:2px solid #111}
.wb-secs li{display:grid;grid-template-columns:32px minmax(0,1fr) auto;align-items:center;height:38px;border-bottom:1px solid #e2e2de;font-size:15px}
.wb-secs b{font-family:var(--fh);font-weight:600;font-variant-numeric:tabular-nums}
.wb-secs i{font-style:normal;color:#6c7280}
.wb-h{margin-top:22px;padding-top:6px;border-top:2px solid #111}
.wb-h span{display:block;font-size:12px;color:#6c7280;letter-spacing:.04em}
.wb-h b{display:block;font-family:var(--fh);font-weight:700;font-size:20px;letter-spacing:-.02em}
.wb-cells{--mm:2.9px;margin-top:6px;border-top:1px solid #111}
.wb-cells .vc{height:76px;padding:0;border-left:0}
.wb-cells .vc:nth-child(n+13){padding-left:0;border-left:0}
.wb-cells .vi{width:52px;height:52px}
.wb-cells .vc{grid-template-columns:56px minmax(0,1fr);gap:12px}
.wb-cells .vn{font-size:16px}
.wb-cells .vs{font-size:13px}
.wb-cells .vk{font-size:12.5px}
.wb-bar{position:absolute;left:0;right:0;bottom:0;height:56px;background:#111;color:#fff;display:flex;justify-content:space-between;align-items:center;padding:0 16px;font-weight:600;font-size:15px}
.wb-bar b{font-size:18px}
"""

JS = r"""
(function(){
  document.querySelectorAll('.qrc[data-qr]').forEach(function(el){
    if (!window.QRCode) return;
    try {
      el.innerHTML = '';
      new QRCode(el, {text: el.getAttribute('data-qr'), width: 256, height: 256, colorDark: '#111111', colorLight: '#ffffff', correctLevel: QRCode.CorrectLevel.M});
    } catch (err) { el.innerHTML = '<span>QR</span>'; }
  });
  function toggle(fig){
    var on = fig.classList.toggle('big');
    var b = fig.querySelector('.zb'); if (b) { b.textContent = on ? 'Küçült' : 'Büyüt'; b.setAttribute('aria-expanded', on ? 'true' : 'false'); }
  }
  document.querySelectorAll('.mock[data-zoom]').forEach(function(fig){
    var s = fig.querySelector('.sheet');
    if (s) s.addEventListener('click', function(ev){ if (ev.target.closest('a')) return; toggle(fig); });
    var b = fig.querySelector('.zb'); if (b) b.addEventListener('click', function(){ toggle(fig); });
  });
})();
"""

HEAD = ('<title>Alaçam Katalog Tasarımı</title>\n'
        '<meta name="claude:viewport-fit-sides" content="cover">\n'
        '<link rel="preconnect" href="https://fonts.googleapis.com">\n'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wdth,wght@75..100,400..700&amp;family=Poppins:wght@500;600;700&amp;display=swap">\n')
QR_LIB = '<script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>\n'


def build():
    cover = page_cover()
    contents = page_contents()
    opener, stat = page_opener()
    plist, nrows = page_list()
    vitrin, items = page_vitrin()
    fiche = page_foy()
    order = page_order()
    web = page_web(items)

    mocks = [
        ("kapak", "1", "Kapak", cover,
         "Sarı zemin, sağ alttan taşan logo A'sı; işaret logodan vektör olarak yeniden çizildi. Ürün karesi yok: başlık, slogan, yedi bölüm, site ve telefon."),
        ("icindekiler", "2", "İçindekiler ve nasıl okunur", contents,
         "Sitenin yedi bölümü, alt grupları ve sayfa aralıkları. Alt üçte birde gerçek bir satır üzerinde sütunlar, QR, ↗ ve sekme anlatılıyor."),
        ("acilis", "3", "Bölüm açılışı · 03 Bardak & Kapaklar", opener,
         "Siyah sayfa, sarı dev numara. Eğik kesimli beyaz bantta bölümün beş ürünü; alt gruplar sayfa numaralarıyla. " + stat + " veriden sayıldı."),
        ("liste", "4", "A · Liste", plist,
         "Çok ölçülü ürünler için. Dört aile, " + str(nrows) + " satır; sabit sütunlar, sağa hizalı sayılar. Görsel yalnızca değiştiği yerde, birleşik hücrede."),
        ("vitrin", "5", "B · Vitrin", vitrin,
         "Kataloğun ana şablonu. Monin 700 ml şurupları: iki sütunda " + str(len(items)) + " ürün; stok kodu, barkod ve koli içi veriden."),
        ("foy", "6", "C · Teknik föy", fiche,
         "Ekipman için. İki çay kazanı; her birinde üç ana değer, özellik listesi, QR, teknik tablo ve ambalaj tablosu."),
        ("siparis", "7", "Sipariş sayfası ve arka kapak", order,
         "Üç adımda sipariş, telefon, WhatsApp ve mağaza QR'ı. Baskılı ürünler için teklif notu. Alt bant arka kapak olarak kapanır."),
        ("web", "8", "Web sürümü · 390 px", web,
         "Aynı veriden akan telefon sayfası: arama, bölüm listesi, tek sütun vitrin ve sabit PDF indirme şeridi. Bağlantılar utm_medium=web taşır."),
    ]

    figs = ""
    for slug, n, title, sheet, cap in mocks:
        if slug == "web":
            figs += ('<figure class="mock" id="m-' + slug + '"><div class="webbox">' + sheet + '</div><figcaption><div><b><em>' + n + '</em>' +
                     e(title) + '</b>' + e(cap) + '</div></figcaption></figure>')
        else:
            figs += ('<figure class="mock" id="m-' + slug + '" data-zoom><div class="sbox">' + sheet + '</div><figcaption><div><b><em>' + n +
                     '</em>' + e(title) + '</b>' + e(cap) + '</div><button class="zb" type="button" aria-expanded="false">Büyüt</button></figcaption></figure>')

    changes = [
        ("Bölümler sitenin menüsünden", "8 uydurma renkli bölüm yerine sitenin 7 ana grubu; sıra ve numara aynı."),
        ("Birim ürün değil aile", "“Monin şurupları, 700 ml” tek başlık; her aroma o ailenin bir satırı ya da hücresi."),
        ("Dolu sayfa", "Listede 30, vitrinde 24 ürün; teknik föyde iki tam ürün. Sayfanın alt üçte biri boş kalmıyor."),
        ("Görsel kuralı", "Aynı görsel tekrar etmiyor: ardışık satırlar birleşik hücrede, hepsi aynıysa başlıkta."),
        ("Kutu ve hap yok", "Renkli zemin, hap etiket, mono kod kutusu kalktı. Yerine çizgi, hiza ve boşluk."),
        ("Sarı yalnızca vurgu", "Kapak, açılış, sekmedeki numara ve “Mağazada gör” çizgisi. Satırlarda sarı düğme yok."),
        ("Sitenin yazısı ve gerçek logo", "Poppins ve Instrument Sans; logo-yatay.png her yerde, A işareti ondan çizildi."),
        ("Eksik sayfalar eklendi", "İçindekiler, nasıl okunur, sipariş ve arka kapak, telefon için web görünümü."),
    ]
    chg = "".join('<li><div><b>' + e(a) + '</b>' + e(b) + '</div></li>' for a, b in changes)

    swatches = [("Mürekkep", "#111111", "#111111"), ("Beyaz", "#FFFFFF", "#ffffff"), ("Sarı", "#FEC61F", "#fec61f"),
                ("Arduvaz", "#6C7280", "#6c7280"), ("İnce çizgi", "#E2E2DE", "#e2e2de"), ("Zemin", "#F4F4F1", "#f4f4f1")]
    sw = "".join('<li><i style="background:' + c + '"></i><b>' + e(n) + '</b><code>' + h + '</code></li>' for n, h, c in swatches)
    rules = [
        ("Sarı", "Yalnızca kapak ve açılış zemini, sekmedeki bölüm numarası, QR altındaki “Mağazada gör” çizgisi ve rozetler."),
        ("Görsel", "Ürün fotoğrafı beyaz zeminde durur; gri zeminde multiply ile. Ardışık aynı görsel bir kez, birleşik hücrede."),
        ("Köşe ve gölge", "Her yerde köşe 0. Gölge yalnızca ekrandaki kâğıdın altında."),
        ("Sekme", "Bölüm rengi yok. Dış kenarda siyah sekme, sarı numara; 7 bölüm için 7 basamak, her bölüm bir basamak aşağıda."),
        ("Tablo", "Sabit sütun genişliği, 1,7 mm büyük harf arduvaz başlık, 0,3 mm siyah çizgi, 5,2 mm satır, zebra yok, sayılar sağa hizalı."),
        ("Eksik veri", "Kod uydurulmaz; stok kodu ya da barkod yoksa “—”. Temsili kutu değerleri sayfa altında tek notla belirtilir."),
    ]
    rl = "".join('<li><b>' + e(a) + '</b>' + e(b) + '</li>' for a, b in rules)
    road = [
        ("Tasarım sistemi", "v4 öneri sayfası ve onay. Şu an buradayız."),
        ("Veri yapısı", "Bölüm eşleme ve aile kurucu (veri/katalog_yapi.json); kutu ölçülerinin eklenmesi."),
        ("Katalog üretici", "Aynı veriden A4 sayfalar (PDF) ve web sürümü; içindekiler, dizinler ve sayfa numaraları otomatik."),
        ("Yayın", "Web bağlantısı, sitede “Katalog” sayfası, PDF indirme."),
        ("Bakım", "Ürün değişince tek komutla yeniden üretim."),
    ]
    rd = "".join('<li' + (' class="now"' if i == 0 else "") + '><div><b>' + e(a) + '.</b> ' + e(b) + '</div></li>' for i, (a, b) in enumerate(road))
    rows_all = [r for p in PRODUCTS.values() for r in p["rows"]]
    nosku = sum(1 for r in rows_all if not r["sku"])
    decisions = [
        ("Tasarım onayı", "Yön, yazı, renk ve sekiz örnek sayfa uygunsa veri yapısına geçiyorum. Düzeltme varsa önce burada yapılır."),
        ("Kutu ölçülerinin kaynağı", "Koli ebatı, brüt kg ve palet içi sitede yok; örnek sayfalarda temsili. <code>veri/katalog_satirlar.csv</code> dosyasında her satır için bu sütunlar boş ve hazır; doldurulursa doğrudan bağlanır."),
        ("Stok kodu olmayan satırlar", num_tr(len(rows_all)) + " satırın " + num_tr(nosku) + " tanesinde stok kodu yok (yaklaşık yarısı). Bu öneride “—” görünüyor. Seçenekler: “—” kalsın, ailede hiç kod yoksa sütun gizlensin, ya da kodlar baskıdan önce sitede tamamlansın."),
        ("Baskılı ürünler", "Fiyat adede ve baskıya göre değiştiği için bu bölümde “Mağazada gör” yerine “Teklif al” öneriyorum; QR teklif formunu ya da WhatsApp'ı açar."),
    ]
    dc = "".join('<li><b>' + e(a) + '</b>' + b + '</li>' for a, b in decisions)

    css = CSS.replace("LOGO_URI", LOGO_URI)
    css += "\n/* ===== 4. Görseller (her biri bir kez) ===== */\n" + "".join(
        "." + k + "{background-image:url(" + v + ")}\n" for k, v in IMG_CSS.items())

    content = (
        '<div class="wrap" lang="tr">'
        '<header class="hd"><div>' + logo() + '<h1>Katalog tasarımı · v4</h1></div><div>'
        '<p>Logodaki eğik A kataloğun tek jesti: kapakta ve bölüm açılışlarında büyük ve taşan, iç sayfalarda hiç yok. '
        'İç sayfalar sakin ve yoğun bir ızgara; kutuların yerini çizgi, hiza ve boşluk aldı.</p>'
        '<p>Örnek sayfalardaki ürünler, kodlar ve barkodlar sitenin gerçek verisi (veri/katalog.json). Sayfaya tıklayınca büyür.</p>'
        '<p class="src">Kritik ve brif: oneriler/tasarim-kritigi-ve-v4-brifi.md</p></div></header>'
        '<section class="sec" id="degisiklik"><h2>v3’ten v4’e ne değişti</h2><ul class="chg">' + chg + '</ul></section>'
        '<section class="sec" id="sayfalar"><h2>Örnek sayfalar</h2><div class="mocks">' + figs + '</div></section>'
        '<section class="sec" id="sistem"><h2>Sistem</h2><div class="sys"><div><h3>Renk</h3><ul class="sw">' + sw + '</ul></div>'
        '<div><h3>Yazı</h3><div class="ty"><span>Poppins 600 / 700 · başlık, numara</span><p class="t1">Ürün Kataloğu 2027</p></div>'
        '<div class="ty"><span>Instrument Sans 400–600 · metin ve tablo, dar genişlik, tablo rakamı</span>'
        '<p class="t2">IT0876 · 700 ml · koli 6 · 3052910056469</p></div></div>'
        '<ul class="rules">' + rl + '</ul></div></section>'
        '<section class="sec" id="yol"><h2>Yol haritası</h2><ol class="road">' + rd + '</ol></section>'
        '<section class="sec" id="kararlar"><h2>Kararlar</h2><ul class="dec">' + dc + '</ul></section>'
        '</div>\n')

    page = HEAD + '<style>' + css + '</style>\n' + content + QR_LIB + '<script>' + JS + '</script>\n'
    OUT.write_text(page, encoding="utf-8")

    # Önizleme dosyaları
    PREV.mkdir(parents=True, exist_ok=True)
    doc_open = ('<!doctype html><html lang="tr"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0">')
    (PREV / "tum.html").write_text(doc_open + page + '</body></html>', encoding="utf-8")
    one_css = ".solo{padding:0}.solo .sheet{box-shadow:none}.solo .phone{margin:24px auto}"
    for slug, n, title, sheet, cap in mocks:
        f = PREV / ("sayfa-" + n + "-" + slug + ".html")
        f.write_text(doc_open + HEAD + '<style>' + css + one_css + '</style><div class="solo" lang="tr">' + sheet + '</div>' + QR_LIB +
                     '<script>' + JS + '</script></body></html>', encoding="utf-8")
    print("yazıldı:", OUT.relative_to(ROOT), "{:.2f} MB".format(len(page.encode("utf-8")) / 1e6),
          "| görsel:", len(IMG_CSS), "| liste satırı:", nrows, "| vitrin:", len(items))


if __name__ == "__main__":
    build()
