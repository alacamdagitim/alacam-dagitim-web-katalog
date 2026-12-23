#!/usr/bin/env python3
"""Alaçam Dağıtım ürün kataloğu: web sürümü üreticisi.

Çalıştırma (proje kökünden):
    python3 -I scripts/web_uret.py

Girdi : veri/katalog_yapi.json, veri/yedek/urunler.json (katalog_uret.Ctx aracılığıyla),
        cikti/fontlar/, marka/logo-yatay.png, cikti/alacam-katalog-2027.pdf
Çıktı : web/  (index.html, harf bandı başına bir sayfa (bant-1.html …), katalog.css, katalog.js, arama.json,
        fontlar/, logo.png, alacam-katalog-2027.pdf, README.md)

Düzen kitapla aynı: bölüm = Shopify ürün türü, grup = marka; türler baş harflerine göre sabit renkli harf
bantlarında (scripts/bant.py). Her bant tek sayfadır; türler (#t-<tür>) ve markalar (#t-<tür>--<marka>) çapadır.

İçerik kuralları PDF üreticisinden (scripts/katalog_uret.py) gelir: aile düzeni
(vitrin / liste / matris / teknik föy / tek satır), sütunlar (boş sütun kuralı,
sabit paket/koli içinin özellik satırına taşınması, birimin başlığa taşınması),
alt gruplar, matris koşulları, ana değerler, maddeler ve bağlantı kuralları
katalog_uret.Family sınıfından okunur. Web'de tek fark: tablo genişliği sınırı
yoktur, bu yüzden "Ölçü ve ambalaj" ikinci tablosu açılmaz; bütün dolu sütunlar
tek tabloda gösterilir (bkz. web_fit_split).

Derleme ağ kullanmaz ve deterministiktir. Python 3.9, yalnızca standart kütüphane.
"""
import json
import re
import shutil
import sys
import threading
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))     # -I kipinde betik klasörü sys.path'te değil
import katalog_uret as ku                     # noqa: E402
import bant as BT                             # noqa: E402

WEB = ROOT / "web"
PDF_SRC = ku.PDF_OUT
PDF_NAME = "alacam-katalog-2027.pdf"
FONT_SRC = ku.FONT_DIR
LOGO_SRC = ku.LOGO
LOGO_W, LOGO_H = 1200, 270

e = ku.e
def baslik():
    """"Ürün Kataloğu <yıl>" (yıl: katalog_uret.katalog_yili; tasarim.json > katalog_yili)."""
    return "Ürün Kataloğu " + ku.katalog_yili()
SLOGAN = "Tüm ihtiyaçlarınız, tek adres."
TEL = "tel:+905301480040"
NEW = ' target="_blank" rel="noopener"'
OK = ku.OK_SVG                       # bağlantı oku: satır içi SVG (telefonlarda emoji olmaz)
SEPET_TH = '<th scope="col" class="se"><span class="vh">Sipariş listesi</span></th>'     # fiyatlı düzen: sepet düğmesi sütunu
INDIR = ('<svg class="ik ik--i" viewBox="0 0 12 12" aria-hidden="true"><path d="M6 1.5v7M3 5.5l3 3 3-3M2 10.5h8"/></svg>')

# görsel genişlikleri (CDN): 1x / 2x
ROW_W = 160        # satır görseli (kutu 40 px)
CELL_W = 320       # vitrin hücresi ve aile başı görselleri (kutu 64-80 px)
HERO_W = 900       # teknik föy kahraman görseli


# ==========================================================================
# Üretim bağlamı: bağlantı kipi (dosya / canlı) ve görsel -> ürün eşlemesi (galeri)
# ==========================================================================
_KILIT = threading.Lock()
_BAG = {"kip": "dosya", "ctx": None, "renk": {}, "u": {}, "m": {}}


def bant_href(n):
    """Bant sayfası. dosya: bant-3.html; canlı: #/b3 (liste görünümü aynı sayfada yükler)."""
    if _BAG["kip"] == "canli":
        return "#/b" + str(n)
    return bant_file(n)


def tur_href(sec):
    n = ku.sec_bant(sec)["no"]
    if _BAG["kip"] == "canli":
        return "#/b%d/%s" % (n, ku.tur_kimligi(sec))
    return bant_file(n) + "#" + ku.tur_kimligi(sec)


def renk_stil(sec):
    return ku.renk_stil(_BAG["renk"].get(sec.get("no")) or ku.INK)


def bant_stil(n):
    return ku.renk_stil(ku.bant_rengi(n))


def iletisim_html(baslik=True):
    """İletişim bloğu (liste görünümü ve kitap çekmecesi): adres, telefon / WhatsApp, e-posta, web, saatler, Instagram."""
    c = ku.ilt()
    satir = [("Adres", e(c["adres"]) + '<br>' + e(c["ilce_il"])),
             ("Telefon · WhatsApp", '<a href="' + e(c["tel"]) + '">' + e(c["telefon"]) + '</a> · <a href="' + e(c["wa"]) + '"' + NEW +
              '>WhatsApp\'tan yaz</a>'),
             ("E-posta", '<a href="' + e(c["mailto"]) + '">' + e(c["eposta"]) + '</a>'),
             ("Web", '<a href="' + e(c["web_url"]) + '/?utm_source=katalog&amp;utm_medium=web"' + NEW + '>' + e(c["web"]) + '</a>'),
             ("Çalışma saatleri", e(c["saatler"]).replace(" · ", "<br>")),
             ("Instagram", '<a href="' + e(c["ig"]) + '"' + NEW + '>' + e(c["instagram"]) + '</a>')]
    return (('<h2 class="il-h">İletişim</h2>' if baslik else "") + '<dl class="il">' +
            "".join('<div><dt>' + e(a) + '</dt><dd>' + b + '</dd></div>' for a, b in satir) + '</dl>')


def web_link(url):
    """PDF/QR bağlantısını web'e çevirir (utm_medium=web). WhatsApp teklif bağlantısı olduğu gibi kalır."""
    return re.sub(r"utm_medium=(?:pdf|qr)\b", "utm_medium=web", url)


def cdn(u, w):
    base, _, q = u.partition("?")
    parts = [p for p in q.split("&") if p and not re.match(r"(?:width|height|format|crop)=", p)]
    parts.append("width=" + str(w))
    return base + "?" + "&".join(parts)


def foto_attrs(u, handle=None):
    ctx = _BAG["ctx"]
    if ctx is None:
        return ""
    return ku.Images(True, "cdn", ctx).foto_attrs(u, handle)


def ZM():
    """atmosfer v3: zemini görüntüleyicide örneklenen ürün görseli (site/zemin.js); CORS'lu istek."""
    return ' crossorigin="anonymous" data-zm=""' if ku.bayrak("v3") else ""


def img(u, w2, box, cls, alt="", handle=None):
    """Kare kutulu, tembel yüklenen CDN görseli. src = 1x (w2/2), srcset = 2x (w2). Galeri öznitelikleri taşır."""
    if not isinstance(u, str) or "cdn.shopify.com" not in u:
        return '<span class="ph ' + cls + '" aria-hidden="true"></span>'
    return ('<img class="foto ' + cls + '"' + ZM() + ' src="' + e(cdn(u, w2 // 2)) + '" srcset="' + e(cdn(u, w2)) + ' 2x" width="' + str(box) +
            '" height="' + str(box) + '" alt="' + e(alt) + '" loading="lazy" decoding="async"' + foto_attrs(u, handle) + '>')


def bant_file(n):
    return "bant-%d.html" % n


def num_tr(n):
    return ku.num_tr(n)


def mb(path):
    return ("%.1f" % (path.stat().st_size / 1e6)).replace(".", ",") + " MB"


# ==========================================================================
# Bileşenler
# ==========================================================================
class Out:
    """Çizilen satırların kaydı (doğrulama için)."""
    rows = Counter()


def props_line(items):
    return '<p class="pr">' + "".join('<span><i>' + e(a) + '</i> <b>' + e(b) + '</b></span>' for a, b in items) + '</p>'


def store_link(fam):
    return '<a class="mg" href="' + e(web_link(fam.qr)) + '"' + NEW + '>' + e(fam.qr_label) + ' ' + OK + '</a>'


def fam_title(fam):
    return '<div class="fh"><h3>' + e(fam.title) + '</h3>' + ('<span class="br">' + e(fam.brand) + '</span>' if fam.brand else "") + '</div>'


def fam_head(fam):
    ims = ""
    if fam.head_imgs:
        ims = '<div class="fi">' + "".join(img(u, CELL_W, 80, "fim", handle=fam.img_handle(u)) for u in fam.head_imgs) + '</div>'
    txt = (('<p class="fd">' + e(fam.aciklama) + '</p>' if fam.aciklama else "") + (props_line(fam.props) if fam.props else ""))
    if not ims and not txt:      # PDF'in küçük aile başı: ad, marka ve bağlantı tek satırda
        return ('<div class="fh fh--c"><h3>' + e(fam.title) + '</h3><span class="fh-r">' +
                ('<span class="br">' + e(fam.brand) + '</span>' if fam.brand else "") + store_link(fam) + '</span></div>')
    return (fam_title(fam) + '<div class="fb' + (" fb--i" if ims else "") + '">' + ims + '<div class="ftx">' + txt + '</div>' +
            store_link(fam) + '</div>')


def count_row(r):
    Out.rows[id(r)] += 1


def du(fam, r):
    """data-u: süzgeç dizinindeki birimin (aile + ürün) sırası (bkz. filter_index). Liste görünümünün süzgeci (site/liste.js)
    satırları bununla seçer; her satır öğesi taşır: tablo satırı, iki sütunlu liste ve vitrin öğesi, işaret tablosu hücresi,
    tek ürün bloğu."""
    n = _BAG["u"].get((id(fam), r.get("handle")))
    return "" if n is None else ' data-u="%d"' % n


def table_html(fam, seg, stack, primary):
    """Liste tablosu. stack=True: telefonda satırlar yığılır; False: kendi kabında yatay kayar."""
    cols = seg.cols
    photo = seg.photo
    has_img = photo is not None
    pieces = ku.photo_pieces(seg.units, photo) if has_img else {}
    ncols = len(cols) + 1 + (1 if has_img else 0) + (1 if ku.fiyatli() else 0)
    th = '<th scope="col" class="im"><span class="vh">Görsel</span></th>' if has_img else ""
    for c in cols:
        if c["key"] == "fy":
            th += '<th class="fy" scope="col">' + e(c["head"]) + '</th>'
            continue
        th += '<th scope="col" class="' + c["cls"] + '">' + e(c["head"]) + '</th>'
    th += '<th scope="col" class="go"><span class="vh">Bağlantı</span></th>' + (SEPET_TH if ku.fiyatli() else "")
    body = []
    covered = 0
    zebra, zi = bool(ku.bayrak("v3")), 0      # v3 zebra: çift satırlar; tablo ve alt grup başında yeniden başlar
    for u in seg.units:
        if u["t"] == "sg":
            zi = 0
            sg = u["sg"]
            pic = img(sg.get("gorsel"), ROW_W, 28, "sgi", handle=fam.img_handle(sg.get("gorsel"))) if seg.extra.get("sgimg") and sg.get("gorsel") else ""
            body.append('<tr class="sg"><th colspan="' + str(ncols) + '" scope="colgroup">' + pic + e(sg.get("baslik") or "") + '</th></tr>')
            covered = 0
            continue
        r = u["row"]
        i = fam.row_index[id(r)]
        href = e(web_link(fam.href(r)))
        vk = fam.ctx.varyant(r)
        tds = ""
        cls = []
        if primary:
            cls.append("r")
            count_row(r)
        if has_img:
            if id(r) in pieces:
                sp = pieces[id(r)][0]
                tds += ('<td class="im"' + (' rowspan="' + str(sp) + '"' if sp > 1 else "") + '>' +
                        img(photo.img_of[id(r)], ROW_W, 40, "ti", handle=r.get("handle")) + '</td>')
                covered = sp - 1
                cls.append("ri")
            elif covered > 0:
                covered -= 1
            else:
                tds += '<td class="im"></td>'
        for c in cols:
            if c["key"] == "fy":
                # fiyatlı düzen: boş hücre, fiyatı görüntüleyici yazar (data-h: telefonda yığılan satırın etiketi)
                tds += '<td class="fy"' + ku.dv(vk) + ' data-h="' + e(c["head"]) + '"></td>'
                continue
            v = c["vals"][i]
            if c["key"] == "nm":
                sub = c["subs"][i] if c.get("subs") else ""
                tds += ('<th scope="row" class="nm' + (" nm2" if sub else "") + '"><a href="' + href + '"' + NEW + '>' +
                        ('<b>' + e(v or ku.DASH) + '<span class="ik-m">' + OK + '</span></b><small>' + e(sub) + '</small>' if sub else
                         e(v or ku.DASH) + '<span class="ik-m">' + OK + '</span>') + '</a></th>')
            else:
                empty = v in (None, "")
                tds += ('<td class="' + c["cls"] + (" e" if empty else "") + '" data-h="' + e(c["head"]) + '">' +
                        e(ku.DASH if empty else v) + '</td>')
        tds += '<td class="go"><a href="' + href + '"' + NEW + ' aria-label="' + e(fam.qr_label) + '">' + OK + '</a></td>' + ku.sepet_hucresi(vk)
        zi += 1
        if zebra and zi % 2 == 0:
            cls.append("z")
        body.append('<tr' + ku.dv(vk, r) + du(fam, r) + (' class="' + " ".join(cls) + '"' if cls else "") + '>' + tds + '</tr>')
    tcls = "lt" + (" lt--s" if stack else "") + (" lt--p" if has_img else "") + (" lt--r" if seg.extra.get("satir") else "")
    return ('<div class="tw"><table class="' + tcls + '"><thead><tr>' + th + '</tr></thead><tbody>' + "".join(body) +
            '</tbody></table></div>')


def two_col_html(fam, seg):
    """Yalnız stok kodu + etiket sütunlu uzun liste (PDF'te iki sütuna akan tablo): web'de iki sütunlu satır listesi."""
    cols = {c["key"]: c for c in seg.cols}
    head = " · ".join(c["head"] for c in seg.cols)
    out = []
    for u in seg.units:
        for r in u["rows"]:
            count_row(r)
            i = fam.row_index[id(r)]
            pic = ""
            if seg.photo is not None:
                pic = img(seg.photo.img_of.get(id(r)), ROW_W, 40, "ti", handle=r.get("handle"))
            sku = cols["sku"]["vals"][i] if "sku" in cols else ""
            lab = cols["nm"]["vals"][i] if "nm" in cols else ku.label_of(r)
            out.append(('<li class="z"' if ku.bayrak("v3") and len(out) % 2 == 1 else '<li') + du(fam, r) + '><a class="r" href="' + e(web_link(fam.href(r))) + '"' + NEW + '>' + pic +
                       ('<b>' + e(sku) + '</b>' if sku else "") + '<span>' + e(lab or ku.DASH) + '</span><i>' + OK + '</i></a></li>')
    return ('<p class="l2h">' + e(head) + '</p><ul class="l2' + (" l2--p" if seg.photo is not None else "") + '">' +
            "".join(out) + '</ul>')


def matrix_html(fam, seg):
    x = seg.extra
    keys = x["col_keys"]
    photos = x["photos"]
    if x["two_level"]:
        tops = []
        for k in keys:
            if tops and tops[-1][0] == k[0]:
                tops[-1][1] += 1
            else:
                tops.append([k[0], 1])
        r1 = ('<th scope="col" class="nm" rowspan="2">' + e(x["row_axis"]) + '</th>' +
              "".join('<th scope="colgroup" class="mt" colspan="' + str(n) + '">' + e(v) + '</th>' for v, n in tops))
        r2 = "".join('<th scope="col" class="mc">' + e(k[1]) + '</th>' for k in keys)
        thead = '<thead><tr>' + r1 + '</tr><tr>' + r2 + '</tr></thead>'
    else:
        thead = ('<thead><tr><th scope="col" class="nm">' + e(x["row_axis"]) + '</th>' +
                 "".join('<th scope="col" class="mc">' + e(k[-1]) + '</th>' for k in keys) + '</tr></thead>')
    body = []
    for u in seg.units:
        v, cells = u["mrow"]
        pic = img(photos.get(v), ROW_W, 32, "ti", handle=fam.img_handle(photos.get(v))) if photos else ""
        tds = '<th scope="row" class="nm">' + pic + '<span>' + e(v) + '</span></th>'
        for k in keys:
            r = cells.get(k)
            if r is None:
                tds += '<td class="mc"></td>'
            else:
                count_row(r)
                inner = e(r["sku"]) if r.get("sku") else '<i class="sq"></i>'
                tds += ('<td class="mc"' + ku.dv(fam.ctx.varyant(r), r) + du(fam, r) + '><a class="r" href="' + e(web_link(fam.href(r))) + '"' + NEW + ' aria-label="' +
                        e(v + ", " + " ".join(k) + (" · " + r["sku"] if r.get("sku") else "")) + '">' + inner + '</a></td>')
        body.append(('<tr class="z">' if ku.bayrak("v3") and len(body) % 2 == 1 else '<tr>') + tds + '</tr>')
    return ('<div class="tw"><table class="lt mx' + (" mx--p" if photos else "") + '">' + thead + '<tbody>' + "".join(body) +
            '</tbody></table></div>')


def vitrin_html(fam, seg=None):
    out = []
    parts = seg.extra.get("parts") if seg is not None and seg.extra.get("parts") is not None else fam.parts
    for sg, rs in parts:
        if sg is not None:
            out.append('<h4 class="sgh">' + e(sg.get("baslik") or "") + '</h4>')
        cells = []
        for r in rs:
            count_row(r)
            c = fam.cells[id(r)]
            k = ' <i>·</i> '.join(e(m) for m in c["meta"])
            cells.append('<li' + du(fam, r) + '><a class="vc r" href="' + e(web_link(c["href"])) + '"' + NEW + '>' + img(c["img"], CELL_W, 64, "vi", handle=c.get("handle")) +
                         '<span class="vt"><b class="vn">' + e(c["name"]) + '</b>' +
                         ('<span class="vs">' + e(c["sub"]) + '</span>' if c["sub"] else "") +
                         '<span class="vk">' + k + (' ' if k else "") + '<i>' + OK + '</i></span></span></a></li>')
        out.append('<ul class="vg">' + "".join(cells) + '</ul>')
    return "".join(out)


def single_html(fam):
    r = fam.rows[0]
    count_row(r)
    href = e(web_link(fam.href(r)))
    vk = fam.ctx.varyant(r)
    # fiyatlı düzen: ad satırında fiyat yeri ve sepet düğmesi
    fy = ('<span class="fy"' + ku.dv(vk) + '></span>' + ku.sepet_dugmesi(vk)) if ku.fiyatli() else ""
    return ('<article class="fm fm--s" id="' + e(fam.f["id"]) + '" data-aile="' + e(fam.aile_id) + '"' + ku.dv(vk, r) + du(fam, r) + '><div class="sx">' +
            img(fam.single_img, CELL_W, 64, "vi", handle=r.get("handle")) +
            '<div class="sxt"><div class="fh"><h3><a class="r" href="' + href + '"' + NEW + '>' + e(fam.title) + ' <i>' + OK + '</i></a></h3>' +
            ('<span class="br">' + e(fam.brand) + '</span>' if fam.brand else "") + fy + '</div>' +
            (props_line(fam.single_bits) if fam.single_bits else "") + '</div>' + store_link(fam) + '</div></article>')


def hero_html(fam):
    kv = ""
    if fam.figures:
        kv = '<dl class="kv">' + "".join('<div><dt>' + e(lab) + '</dt><dd>' + e(val) + '</dd></div>' for val, lab in fam.figures) + '</dl>'
    feats = '<ul class="fl">' + "".join('<li>' + e(x) + '</li>' for x in fam.bullets) + '</ul>' if fam.bullets else ""
    hero = ""
    if fam.hero_img and "cdn.shopify.com" in fam.hero_img:
        hero = ('<img class="foto hi"' + ZM() + ' src="' + e(cdn(fam.hero_img, 450)) + '" srcset="' + e(cdn(fam.hero_img, 450)) + ' 450w, ' +
                e(cdn(fam.hero_img, HERO_W)) + ' 900w" sizes="(min-width:1000px) 420px, calc(100vw - 32px)" width="900" height="675" alt="' +
                e(fam.title) + '" loading="lazy" decoding="async"' + foto_attrs(fam.hero_img, fam.img_handle(fam.hero_img)) + '>')
    else:
        hero = '<span class="ph hi" aria-hidden="true"></span>'
    return (fam_title(fam) + '<div class="hr"><div class="hr-i">' + hero + '</div><div class="hr-t">' +
            ('<p class="fd">' + e(fam.intro) + '</p>' if fam.intro else "") + kv + feats + store_link(fam) + '</div></div>')


def family_html(fam):
    """Bir aile çizilemezse sade liste olarak çizilir (satırlar kaybolmaz)."""
    try:
        return _family_html(fam)
    except Exception:
        rows = "".join('<li' + du(fam, r) + '><a class="r" href="' + e(web_link(fam.href(r))) + '"' + NEW + '>' + ('<b>' + e(r.get("sku")) + '</b>' if r.get("sku") else "") +
                       '<span>' + e(ku.label_of(r) or fam.title or ku.DASH) + '</span><i>' + OK + '</i></a></li>' for r in fam.rows)
        for r in fam.rows:
            count_row(r)
        return ('<article class="fm" id="' + e(fam.f.get("id") or fam.aile_id) + '" data-aile="' + e(fam.aile_id) + '"><div class="fh"><h3>' +
                e(fam.title) + '</h3></div><ul class="l2">' + rows + '</ul></article>')


def _family_html(fam):
    if fam.layout == "single":
        return single_html(fam)
    parts = []
    if fam.layout == "teknik":
        parts.append(hero_html(fam))
    else:
        parts.append(fam_head(fam))
    primary_done = False
    for seg in fam.segs:
        pre = '<h4 class="tt">' + e(seg.title) + '</h4>' if seg.title else ""
        if seg.kind == "vgrid":
            parts.append(vitrin_html(fam, seg))
        elif seg.kind == "matrix":
            parts.append(pre + matrix_html(fam, seg))
        elif seg.twocol:
            parts.append(pre + two_col_html(fam, seg))
        else:
            # teknik föyün ilk tablosu satırları sayar; "Ambalaj ve lojistik" aynı satırların ikinci görünümü
            primary = not (fam.layout == "teknik" and primary_done)
            parts.append(pre + table_html(fam, seg, stack=fam.layout != "teknik", primary=primary))
            if fam.layout == "teknik":
                primary_done = True
    cls = "fm" + (" fm--t" if fam.layout == "teknik" else "")
    return '<article class="' + cls + '" id="' + e(fam.f["id"]) + '" data-aile="' + e(fam.aile_id) + '">' + "".join(parts) + '</article>'


# ==========================================================================
# Sayfalar
# ==========================================================================
def section_stats(secs):
    handles, rows, fams = set(), 0, 0
    for sec in secs:
        for g in sec.get("gruplar") or []:
            for l in g.get("yapraklar") or []:
                for f in l.get("aileler") or []:
                    rs = ku.rows_of(f)
                    fams += 1
                    rows += len(rs)
                    handles |= {r.get("handle") for r in rs}
    return len(handles), rows, fams


def stat_line(secs):
    p, r, _f = section_stats(secs if isinstance(secs, list) else [secs])
    return num_tr(p) + " ürün · " + num_tr(r) + " kalem"


def page(title, desc, body_cls, main, pdf_mb, home=False):
    hd_l = ('<a class="hd-l" href="index.html"><img src="logo.png" width="' + str(LOGO_W) + '" height="' + str(LOGO_H) +
            '" alt="Alaçam Dağıtım, katalog ana sayfası"></a>')
    header = ('<header class="hd"><div class="w hd-w"><div class="hd-r">' + hd_l + '<span class="hd-t">' + baslik() + '</span></div>'
              '<div class="hd-s"><div class="sr" role="search"><label class="vh" for="q">Katalogda ara</label>'
              '<input id="q" class="sr-i" type="search" placeholder="Ürün, marka ya da stok kodu ara" autocomplete="off" '
              'spellcheck="false" enterkeyhint="search" role="combobox" aria-expanded="false" aria-controls="sr-p" aria-autocomplete="list">'
              '<div id="sr-p" class="sr-p" role="listbox" aria-label="Arama sonuçları" hidden></div></div>'
              '<a class="pdf" href="' + PDF_NAME + '" download>Kataloğu PDF olarak indir <span>' + pdf_mb + '</span></a></div>'
              '</div></header>')
    footer = ('<footer class="ft"><div class="w ft-w"><img src="logo.png" width="' + str(LOGO_W) + '" height="' + str(LOGO_H) +
              '" alt="Alaçam Dağıtım"><p class="ft-s">' + SLOGAN + '</p>' + iletisim_html(False) +
              '<p class="ft-k">' + baslik() + ' · Fiyat ve stok mağazada güncellenir.</p></div></footer>')
    bar = ('<a class="pb" href="' + PDF_NAME + '" download><span>Kataloğu PDF olarak indir</span><small>' + pdf_mb +
           '</small><b aria-hidden="true">' + INDIR + '</b></a>')
    return ('<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>' + e(title) + '</title><meta name="description" content="' + e(desc) + '"><meta name="theme-color" content="#111111">'
            '<meta name="color-scheme" content="light">'
            '<link rel="stylesheet" href="fontlar/fontlar.css"><link rel="stylesheet" href="katalog.css">'
            '<script>if(/[?&]gomulu=1(&|$)/.test(location.search))document.documentElement.className+=" gm"</script>'
            '<script src="katalog.js" defer></script></head><body class="' + body_cls + '">'
            '<a class="skip" href="#main">İçeriğe geç</a>' + header + '<main id="main">' + main + '</main>' + footer + bar +
            '</body></html>')


def bant_adi(n):
    return BT.BANT[n]["etiket"]


def marka_baglantisi(ad):
    """Ana sayfadaki marka adı: canlı liste görünümünde o markanın süzülmüş listesine (#/f/m=…) bağlanır."""
    k = _BAG["m"].get(ad)
    if _BAG["kip"] != "canli" or not k:
        return e(ad)
    return '<a href="#/f/m=' + e(k) + '">' + e(ad) + '</a>'


def index_main(groups, brands):
    """Ana sayfa: harf bantları ve her bandın türleri (tür sayfasına bağlantı), sipariş bilgisi, markalar."""
    items = ""
    for n, secs in groups:
        turler = "".join('<li><a href="' + e(tur_href(s_)) + '" data-tur="' + e(s_["no"]) + '" data-bant="' + str(n) + '"><span>' +
                         e(s_["ad"]) + '</span><i>' + num_tr(section_stats([s_])[0]) + '</i></a></li>' for s_ in secs)
        n_tur = sum(1 for s_ in secs if s_.get("tur", s_.get("ad")))
        items += ('<li class="bx" style="' + bant_stil(n) + '"><a class="bx-h" href="' + e(bant_href(n)) + '" data-bant="' + str(n) + '"><b class="bl-n">' +
                  e(bant_adi(n)) + '</b><span class="bl-c">' + (("%d tür · " % n_tur) if n != 8 else "") + stat_line(secs) +
                  '</span><i aria-hidden="true">›</i></a><ul class="bx-t">' + turler + '</ul></li>')
    steps = [
        ("1", "Ürünü bulun", "Arayın ya da türlere göz atın. Ürün satırına dokununca sipariş kartı açılır; “Mağazada gör” mağaza sayfasını açar."),
        ("2", "Listeye ekleyin", "Kartta miktarı yazıp “Listeye ekle” deyin."),
        ("3", "Siparişi gönderin", "Sipariş listesinde “Siparişi gönder” deyip firma bilgilerinizi yazın ya da listeyi WhatsApp'tan yollayın. "
                                   "Fiyat ve stok bilgisi yanıtla gelir."),
    ]
    st = "".join('<li><b>' + a + '</b><div><h3>' + e(b) + '</h3><p>' + e(c) + '</p></div></li>' for a, b, c in steps)
    c = ku.ilt()
    order = ('<section class="or" aria-labelledby="h-or"><h2 id="h-or">Nasıl sipariş verilir</h2><ol class="or-s">' + st + '</ol>'
             '<div class="or-c"><p><span>Telefon ve WhatsApp</span><a class="or-t" href="' + e(c["tel"]) + '">' + e(c["telefon"]) + '</a></p>'
             '<p class="or-l"><a class="mg" href="' + e(c["wa"]) + '"' + NEW + '>WhatsApp\'tan yaz ' + OK + '</a>'
             '<a class="mg" href="https://alacamdagitim.com/?utm_source=katalog&amp;utm_medium=web"' + NEW + '>Mağazaya git ' + OK + '</a></p></div>'
             '<p class="or-n"><b>Baskılı ürünler</b> Logolu bardak, çanta, kutu ve ambalajda fiyat adede ve baskıya göre değişir. '
             'Bu ürünlerde “Mağazada gör” yerine “Teklif al” yazar; bağlantı WhatsApp\'ta teklif isteğini açar.</p>'
             '<p class="or-n"><b>Firma hesabı</b> Hesabı olan firmalar “Firma girişi” ile kendi fiyatlarını görür.</p>' +
             '<div class="or-il">' + iletisim_html() + '</div></section>')
    br = ('<section class="bm" aria-labelledby="h-bm"><h2 id="h-bm">Katalogdaki markalar</h2><ul>' +
          "".join('<li>' + marka_baglantisi(n) + '</li>' for n in brands) + '</ul></section>')
    return ('<div class="w ix" data-katalog-yili="' + ku.katalog_yili() + '"><h1 class="vh">Alaçam Dağıtım ' + baslik() + '</h1><div class="ix-g"><section aria-labelledby="h-bl">'
            '<h2 id="h-bl" class="ix-h">Ürün türleri A–Z</h2><ol class="bl">' + items + '</ol></section>' + order + '</div>' + br + '</div>')


def tur_section(sec, fams_by_leaf):
    """Bir tür: tür başlığı (ad, ürün/kalem sayısı, markalar), markalar (birden çok markada görünür başlıkla) ve aileler."""
    gruplar = [g for g in sec.get("gruplar") or []]
    cok = len(gruplar) > 1
    tid = ku.tur_kimligi(sec)
    n_urun, n_satir, markalar = ku.sec_sayilari(sec)
    fot = ""
    if ku.bayrak("tur") in ("kahraman", "panel"):
        ims = ku.tur_strip_imgs(sec)
        if ims:
            fot = '<div class="tu-f">' + "".join('<span class="tu-k">' + img(u, CELL_W, 80, "tui", handle=hd) + '</span>' for u, hd in ims) + '</div>'
    head = ('<header class="tu' + (" tu--f" if fot else "") + '" id="' + tid + '"><div class="tu-t"><h2>' + e(sec["ad"]) + '</h2><p class="tu-s">' +
            num_tr(n_urun) + ' ürün · ' + num_tr(n_satir) + ' kalem</p><p class="tu-m">' + ('Marka: ' if not cok else "") +
            e(" · ".join(markalar)) + '</p></div>' + fot + '</header>')
    body = []
    for g in gruplar:
        gid = ku.marka_kimligi(sec, g)
        fams = [f for l in g.get("yapraklar") or [] for f in fams_by_leaf.get(id(l), [])]
        n = len({r.get("handle") for f in fams for r in f.rows})
        if ku.bayrak("v3"):
            # sahip (4 Aralık, "kenar çubuğu"): solda bandın vurgu renginde çubuk, ad, altında "Tür · N ürün"
            bas = '<span class="lhk-a">' + e(g["ad"]) + '</span><span class="lhk-m">' + e(sec["ad"]) + ' · ' + num_tr(n) + ' ürün</span>'
        else:
            bas = '<i class="lfb" aria-hidden="true"></i>' + e(g["ad"]) + '<span>' + e(sec["ad"]) + ' · ' + num_tr(n) + ' ürün</span>'
        body.append('<section class="lf" aria-labelledby="' + gid + '"><h3 id="' + gid + '" class="lh' + (" lh--k" if ku.bayrak("v3") else "") +
                    ("" if cok else " vh") + '">' + bas + '</h3>' +
                    "".join(family_html(f) for f in fams) + '</section>')
    return '<section class="tsec" aria-labelledby="' + tid + '-h">' + head.replace('<h2>', '<h2 id="' + tid + '-h">', 1) + "".join(body) + '</section>'


def bant_main(n, secs, groups, fams_by_leaf):
    """Bant sayfası: açılış (bant rengi, harfler), gezinme sütunu (bu bandın türleri ve markaları, bütün bantlar) ve türler."""
    lab = bant_adi(n)
    n_tur = sum(1 for s_ in secs if s_.get("tur", s_.get("ad")))
    op = ('<div class="op" style="' + bant_stil(n) + '"><div class="w op-w"><span class="op-n" aria-hidden="true">' + e(lab if n != 8 else "–") +
          '</span><div class="op-t"><p class="op-k">Ürün türleri · ' + e(lab) + '</p><h1>' +
          e(("%d ürün türü" % n_tur) if n != 8 else "Türü boş ürünler") + '</h1><p class="op-s">' + stat_line(secs) + '</p></div></div></div>')
    nav = []
    for s_ in secs:
        tid = ku.tur_kimligi(s_)
        gs = s_.get("gruplar") or []
        sub = ""
        if len(gs) > 1:
            sub = '<ol>' + "".join('<li><a href="#' + ku.marka_kimligi(s_, g) + '"><span>' + e(g["ad"]) + '</span><i>' +
                                   num_tr(len({r.get("handle") for l in g.get("yapraklar") or [] for f in l.get("aileler") or []
                                               for r in ku.rows_of(f)})) + '</i></a></li>' for g in gs) + '</ol>'
        nav.append('<li><a class="nv-g" href="#' + tid + '"><span>' + e(s_["ad"]) + '</span><i>' + num_tr(section_stats([s_])[0]) +
                   '</i></a>' + sub + '</li>')
    body = "".join(tur_section(s_, fams_by_leaf) for s_ in secs)
    nos = [k for k, _ in groups]
    i = nos.index(n)
    pn = '<nav class="pn" aria-label="Bantlar arası">'
    if i > 0:
        pn += '<a class="pn-p" href="' + e(bant_href(nos[i - 1])) + '" data-bant="' + str(nos[i - 1]) + '"><span>Önceki bant</span>' + e(bant_adi(nos[i - 1])) + '</a>'
    if i + 1 < len(nos):
        pn += '<a class="pn-n" href="' + e(bant_href(nos[i + 1])) + '" data-bant="' + str(nos[i + 1]) + '"><span>Sonraki bant</span>' + e(bant_adi(nos[i + 1])) + '</a>'
    pn += '</nav>'
    allb = "".join('<li' + (' aria-current="page"' if k == n else "") + ' style="' + bant_stil(k) + '"><a href="' + e(bant_href(k)) +
                   '" data-bant="' + str(k) + '"><b>' + e(bant_adi(k) if k != 8 else "–") + '</b> ' +
                   e(("%d tür" % len(ss)) if k != 8 else "Türü girilmemiş") + '</a></li>' for k, ss in groups)
    side = ('<nav class="nv" aria-label="Bu bantta"><details id="nv"><summary>Bu bantta · ' + str(len(secs)) + ' tür</summary><ol class="nv-l">' +
            "".join(nav) + '</ol></details><div class="nv-a"><p>Harf bantları</p><ol>' + allb + '</ol></div></nav>')
    return ('<div class="bolum" data-bant="' + str(n) + '" data-katalog-yili="' + ku.katalog_yili() + '" style="' + bant_stil(n) + ku.bant_stil(n) + '">' + op + '<div class="w lay">' + side +
            '<div class="ct">' + body + pn + '</div></div></div>')


# ==========================================================================
# Arama dizini
# ==========================================================================
def search_index(secs, fam_list):
    """s: türler [no, ad, bant sayfası (dosya ya da #/bN), bant no]; f: aileler [tür sırası, kimlik, başlık, marka, marka grubu];
    r: satırlar [aile sırası, etiket, alt etiket, stok kodu, barkod]."""
    s_rows = [[s_["no"], s_["ad"], bant_href(ku.sec_bant(s_)["no"]), ku.sec_bant(s_)["no"]] for s_ in secs]
    sec_idx = {s_["no"]: i for i, s_ in enumerate(secs)}
    f_rows, r_rows = [], []
    for fam in fam_list:
        fi = len(f_rows)
        f_rows.append([sec_idx[fam.sec["no"]], fam.f.get("id") or fam.aile_id, fam.title, fam.brand, fam.grp["ad"]])
        for r in fam.rows:
            r_rows.append([fi, (r.get("etiket") or "").strip(), (r.get("alt_etiket") or "").strip(), r.get("sku") or "",
                           r.get("barcode") or ""])
    return {"s": s_rows, "f": f_rows, "r": r_rows}


# ==========================================================================
# Süzgeç dizini (liste görünümü: tür, marka, etiket)
# ==========================================================================
SUZ_BOS = {"t": [], "m": [], "e": [], "f": [], "u": []}


def _kisa_adlar(adlar):
    """Adlar -> adreste kullanılan kısa adlar (benzersiz; aynı kısa ada düşen ikinci ad sayı alır)."""
    out, kullanilan = {}, set()
    for ad in adlar:
        taban = ku.slug(ad) or "x"
        k, n = taban, 1
        while k in kullanilan:
            n += 1
            k = "%s-%d" % (taban, n)
        kullanilan.add(k)
        out[ad] = k
    return out


def filter_index(secs, fam_list, ctx, brands):
    """Liste görünümünün süzgeci. Bütün değerler veriden gelir (Shopify ürün türü, marka ve ürün etiketleri); sabit liste yoktur.
    t: türler [kısa ad, ad, bant no]; m: markalar [kısa ad, ad]; e: etiketler [kısa ad, ad] (Türkçe sırada);
    f: aileler [tür sırası, kimlik]; u: birimler [aile sırası, marka sırası (yoksa -1), [etiket sıraları], satır sayısı, ürün sırası].
    Birim = bir ailedeki bir ürün; sırası sayfadaki data-u değeridir (bkz. du). Marka satırdaki markadır ("Katalogdaki markalar"
    listesiyle aynı kaynak), yoksa ailenin markası, o da yoksa ailenin listede altında durduğu marka grubu. -> (dizin, {(id(aile), handle): birim sırası}, {marka adı: kısa ad})"""
    sec_idx = {s_["no"]: i for i, s_ in enumerate(secs)}
    t_rows = [[ku.tur_kimligi(s_)[2:], s_["ad"], ku.sec_bant(s_)["no"]] for s_ in secs]
    birimler, etiketler, markalar = [], set(), list(brands)
    for fi, fam in enumerate(fam_list):
        sirali = {}
        for r in fam.rows:
            sirali.setdefault(r.get("handle"), []).append(r)
        for h, rs in sirali.items():
            marka = next((r.get("marka") for r in rs if r.get("marka")), None) or fam.brand or (fam.grp or {}).get("ad") or ""
            if marka and marka not in markalar:
                markalar.append(marka)
            tags = (ctx.products.get(h) or {}).get("tags")
            tags = [t.strip() for t in tags if isinstance(t, str) and t.strip()] if isinstance(tags, (list, tuple)) else []
            tags = list(dict.fromkeys(tags))
            etiketler.update(tags)
            birimler.append((fi, fam, h, marka, tags, len(rs)))
    e_adlar = sorted(etiketler, key=BT.tr_sira)
    m_kisa, e_kisa = _kisa_adlar(markalar), _kisa_adlar(e_adlar)
    m_idx = {ad: i for i, ad in enumerate(markalar)}
    e_idx = {ad: i for i, ad in enumerate(e_adlar)}
    urun_idx, u_rows, yer = {}, [], {}
    for n, (fi, fam, h, marka, tags, adet) in enumerate(birimler):
        yer[(id(fam), h)] = n
        u_rows.append([fi, m_idx.get(marka, -1), sorted(e_idx[t] for t in tags), adet, urun_idx.setdefault(h, len(urun_idx))])
    idx = {"t": t_rows, "m": [[m_kisa[ad], ad] for ad in markalar], "e": [[e_kisa[ad], ad] for ad in e_adlar],
           "f": [[sec_idx[fam.sec["no"]], fam.f.get("id") or fam.aile_id] for fam in fam_list], "u": u_rows}
    return idx, yer, m_kisa


# ==========================================================================
# Ana akış
# ==========================================================================
def _hazirla(yapi, urunler, urun_kimlikleri=None):
    y = ku.temiz_yapi(yapi)
    ctx = ku.Ctx(y, ku.temiz_urunler(urunler), web=True, urun_kimlikleri=urun_kimlikleri)
    secs = y["bolumler"]
    fam_list, fams_by_leaf = [], {}
    for sec in secs:
        for g in sec.get("gruplar") or []:
            for l in g.get("yapraklar") or []:
                fs = [ku.make_family(ctx, sec, g, l, f) for f in l.get("aileler") or []]
                fams_by_leaf[id(l)] = fs
                fam_list += fs
    brands = set()
    for fam in fam_list:
        for r in fam.rows:
            if r.get("marka"):
                brands.add(r["marka"])
    brands.discard("Alaçam Dağıtım")
    brands = ["Alaçam Dağıtım"] + sorted(brands, key=BT.tr_sira)
    return ctx, secs, fam_list, fams_by_leaf, brands


def _parcalar(yapi, urunler, kip, tema=None, renk=None, fiyat=False, urun_kimlikleri=None):
    """Ana sayfa ve bant parçaları, arama dizini. kip: 'dosya' (web/ klasörü) ya da 'canli' (#/bN bağlantıları).
    fiyat=True: fiyatlı düzen (katalog_uret.fiyatli)."""
    with _KILIT, ku.tema_baglami(tema, None, renk, fiyat):
        _BAG["kip"] = kip
        try:
            ctx, secs, fam_list, fams_by_leaf, brands = _hazirla(yapi, urunler, urun_kimlikleri)
            _BAG["ctx"] = ctx
            _BAG["renk"] = ku.bolum_renkleri(secs)
            try:
                suz, _BAG["u"], _BAG["m"] = filter_index(secs, fam_list, ctx, brands)
            except Exception:
                suz, _BAG["u"], _BAG["m"] = dict(SUZ_BOS), {}, {}
            Out.rows = Counter()
            groups = ku.bant_gruplari(secs)
            ana = index_main(groups, brands)
            bantlar = {}
            for n, bsecs in groups:
                try:
                    bantlar[n] = bant_main(n, bsecs, groups, fams_by_leaf)
                except Exception:
                    bantlar[n] = ('<div class="bolum" data-bant="' + str(n) + '" data-katalog-yili="' + ku.katalog_yili() + '"><div class="w"><h1>' + e(bant_adi(n)) +
                                  '</h1></div></div>')
            idx = search_index(secs, fam_list)
            return secs, fam_list, ana, bantlar, idx, suz
        finally:
            _BAG["kip"], _BAG["ctx"], _BAG["renk"], _BAG["u"], _BAG["m"] = "dosya", None, {}, {}, {}


def liste_css(tema=None, renk=None, fiyat=False):
    """Liste görünümünün CSS'i: taban + temanın ekleri + renk paletinin sabit değişkenleri (+ fiyatlı düzende fiyat yerleri)."""
    with ku.tema_baglami(tema, None, renk):
        c = CSS.strip() + "\n" + WEB_TEMA_CSS.get(ku.TEMA_SU["ad"], "").strip() + "\n" + ku.palet_css(":root")
        # fiyatlı düzen: sepet düğmesinin rengi temada okunkiyle aynı (katalog_uret.sepet_ok_kurallari)
        return c + ((WEB_FIYAT_CSS + ku.sepet_ok_kurallari(c)) if fiyat else "")


def site_uret(yapi, urunler, *, tema=None, renk=None, fiyat=False, urun_kimlikleri=None):
    """Liste görünümünün parçaları. Saf işlev: dosya okumaz/yazmaz, ağ kullanmaz, istisna fırlatmaz.
    tema: katalog_uret.TEMALAR'dan biri; renk: katalog_uret.PALETLER'den biri; verilmezse varsayılan seçim.
    döner: {"ana": html, "bant-1": html, …, "arama": json metni, "suz": json metni (süzgeç dizini), "css": metin, "js": metin, "iletisim": html, "tema": ad, "renk": ad}
    fiyat=True: fiyatlı düzen (satırlı tablolarda boş fiyat sütunu, tek ürün satırında fiyat yeri, matris yok; fiyat içermez).
    urun_kimlikleri: Shopify ürün kimlikleri (data-v ürün kimliği taşımasın)."""
    c = ku.tasarim_coz(tema, None, renk)
    ad = c["tema"]
    renk = c["renk"]
    try:
        secs, _fl, ana, bantlar, idx, suz = _parcalar(yapi, urunler, "canli", ad, renk, fiyat, urun_kimlikleri)
        out = {"ana": ana}
        for no, h in bantlar.items():
            out["bant-%d" % no] = h
        out["arama"] = json.dumps(idx, ensure_ascii=False, separators=(",", ":"))
        out["suz"] = json.dumps(suz, ensure_ascii=False, separators=(",", ":"))
        out["css"] = ku.font_css(ku.CANLI_FONT) + liste_css(ad, renk, fiyat)
        out["js"] = JS.strip() + "\n"
        out["iletisim"] = iletisim_html()
        out["tema"] = ad
        out["renk"] = renk
        return out
    except Exception:
        return {"ana": "", "arama": json.dumps({"s": [], "f": [], "r": []}), "suz": json.dumps(SUZ_BOS), "css": liste_css(ad, renk, fiyat), "js": JS.strip() + "\n",
                "iletisim": "", "tema": ad, "renk": renk}


def build():
    yapi = json.loads(ku.YAPI.read_text(encoding="utf-8"))
    d = json.loads(ku.DATA.read_text(encoding="utf-8"))
    products = d["urunler"] if isinstance(d, dict) and "urunler" in d else d.get("products", [])
    if not PDF_SRC.exists():
        raise SystemExit("PDF yok: önce python3 -I scripts/katalog_uret.py")
    pdf_mb = mb(PDF_SRC)
    secs, fam_list, ana, bantlar, idx, _suz = _parcalar(yapi, products, "dosya")

    if WEB.exists():
        shutil.rmtree(WEB)
    (WEB / "fontlar").mkdir(parents=True)
    for p in sorted(FONT_SRC.iterdir()):
        if p.suffix in (".woff2", ".css"):
            shutil.copyfile(p, WEB / "fontlar" / p.name)
    shutil.copyfile(LOGO_SRC, WEB / "logo.png")
    shutil.copyfile(PDF_SRC, WEB / PDF_NAME)
    (WEB / "katalog.css").write_text(CSS.strip() + "\n", encoding="utf-8")
    (WEB / "katalog.js").write_text(JS.strip() + "\n", encoding="utf-8")
    (WEB / "README.md").write_text(README.strip().replace("@PDFMB@", pdf_mb) + "\n", encoding="utf-8")

    files = {}
    files["index.html"] = page("Alaçam Dağıtım · " + baslik(),
                               "Alaçam Dağıtım toptan horeca ürün kataloğu: Shopify ürün türlerine ve markalarına göre A–Z.",
                               "p-ix", ana, pdf_mb, home=True)
    groups = ku.bant_gruplari(secs)
    for n, bsecs in groups:
        files[bant_file(n)] = page(bant_adi(n) + " · Alaçam " + baslik(), bant_adi(n) + ": " + stat_line(bsecs) + ".",
                                   "p-sec", bantlar[n], pdf_mb)
    for name, doc in files.items():
        (WEB / name).write_text(doc, encoding="utf-8")
    (WEB / "arama.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return secs, fam_list, files, idx


def verify(secs, fam_list, files, idx):
    """Statik doğrulama: aile kimlikleri, satır sayısı, iç bağlantılar, dizin."""
    problems = []
    all_rows = [r for f in fam_list for r in f.rows]
    want_ids = [f.f.get("id") or f.aile_id for f in fam_list]
    found = Counter()
    ids_by_file = {}
    row_marks = 0
    for name, doc in files.items():
        ids = re.findall(r'\sid="([^"]+)"', doc)
        c = Counter(ids)
        dup = [k for k, v in c.items() if v > 1]
        if dup:
            problems.append(name + ": yinelenen id " + ", ".join(dup[:5]))
        ids_by_file[name] = set(ids)
        for m in re.finditer(r'<article class="fm[^"]*" id="([^"]+)"', doc):
            found[m.group(1)] += 1
        row_marks += sum(1 for c in re.findall(r'class="([^"]*)"', doc) if "r" in c.split())
    missing = [i for i in want_ids if found[i] == 0]
    multi = [i for i in want_ids if found[i] > 1]
    extra = [i for i in found if i not in set(want_ids)]
    if missing or multi or extra:
        problems.append("aile kimliği: eksik %d, birden çok %d, fazla %d" % (len(missing), len(multi), len(extra)))
    rendered = sum(1 for r in all_rows if Out.rows[id(r)] >= 1)
    twice = sum(1 for r in all_rows if Out.rows[id(r)] > 1)
    if rendered != len(all_rows) or twice:
        problems.append("satır: çizilen %d / %d, iki kez çizilen %d" % (rendered, len(all_rows), twice))
    # iç bağlantılar
    links = 0
    for name, doc in files.items():
        for href in re.findall(r'href="([^"]+)"', doc):
            if re.match(r"(?:https?:|tel:|mailto:)", href):
                continue
            links += 1
            f, _, frag = href.partition("#")
            f = f or name
            if f.endswith(".html"):
                if f not in files:
                    problems.append(name + ": bağlantı hedefi yok " + href)
                elif frag and frag not in ids_by_file[f] and frag != "main":
                    problems.append(name + ": kimlik yok " + href)
            elif not (WEB / f).exists():
                problems.append(name + ": dosya yok " + href)
    # arama dizini: aile kimlikleri
    for fr in idx["f"]:
        if fr[1] not in ids_by_file[idx["s"][fr[0]][2].partition("#")[0]]:
            problems.append("arama: kimlik yok " + fr[1])
    return dict(families=len(want_ids), families_found=sum(1 for i in want_ids if found[i] == 1), rows=len(all_rows), rows_rendered=rendered,
                row_marks=row_marks, internal_links=links, index_rows=len(idx["r"]), problems=problems)


def main():
    secs, fam_list, files, idx = build()
    rep = verify(secs, fam_list, files, idx)
    print("web/ yazıldı")
    for name in files:
        print("  %-42s %7.0f KB" % (name, (WEB / name).stat().st_size / 1024))
    for name in ("katalog.css", "katalog.js", "arama.json"):
        print("  %-42s %7.1f KB" % (name, (WEB / name).stat().st_size / 1024))
    print("  %-42s %s" % (PDF_NAME, mb(WEB / PDF_NAME)))
    print("aile: %(families_found)d / %(families)d tek kez | satır: %(rows_rendered)d / %(rows)d (işaret %(row_marks)d) | "
          "iç bağlantı: %(internal_links)d | arama dizini: %(index_rows)d satır" % rep)
    if rep["problems"]:
        print("SORUNLAR:")
        for p in rep["problems"][:40]:
            print("  -", p)
        sys.exit(1)
    print("doğrulama: sorun yok")


# ==========================================================================
# CSS
# ==========================================================================
CSS = r"""
:root{--i:#111;--y:#fec61f;--s:#6c7280;--l:#e2e2de;--m:#c9c9c4;--z:#f4f4f1;
--fh:"Poppins","Helvetica Neue",Arial,sans-serif;--fb:"Instrument Sans","Helvetica Neue",Arial,sans-serif;color-scheme:light;
--bolum:#111;--bolum-yazi:#111;--bolum-ust:#fff;--bolum-no:#fec61f}
*,*::before,*::after{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;text-size-adjust:100%;scroll-padding-top:16px}
body{margin:0;background:#fff;color:var(--i);font:400 15px/1.45 var(--fb);padding-bottom:60px}
img{display:block;max-width:100%}
a{color:inherit}
h1,h2,h3,h4{font-family:var(--fh);font-weight:700;letter-spacing:-.02em;line-height:1.15;margin:0}
p{margin:0}
ol,ul{margin:0;padding:0;list-style:none}
:focus-visible{outline:2px solid var(--i);outline-offset:2px}
.vh{position:absolute!important;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
.skip{position:absolute;left:16px;top:-60px;z-index:50;background:var(--i);color:#fff;padding:8px 12px;font-weight:600}
.skip:focus{top:8px}
.w{max-width:1320px;margin:0 auto;padding:0 16px}
.ph{display:block;background:var(--z)}

/* başlık */
.hd-r{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 0 12px;border-bottom:2px solid var(--i)}
.hd-l{display:block;padding:5px 0;margin:-5px 0}
.hd-l img{height:30px;width:auto}
.hd-t{font-family:var(--fh);font-weight:600;font-size:14px;color:var(--s);white-space:nowrap}
.hd-s{padding:16px 0 4px}
.sr{position:relative}
.sr-i{display:block;width:100%;height:48px;margin:0;padding:0 14px;border:1.5px solid var(--i);border-radius:0;background:#fff;color:var(--i);
  font:400 16px var(--fb);-webkit-appearance:none;appearance:none}
.sr-i::placeholder{color:var(--s)}
.sr-i:focus{outline:2px solid var(--y);outline-offset:0;box-shadow:inset 0 0 0 1.5px var(--i)}
.sr-i::-webkit-search-cancel-button{-webkit-appearance:none}
.pdf{display:none}
.sr-p{position:absolute;left:0;right:0;top:100%;z-index:30;background:#fff;border:1.5px solid var(--i);border-top:0;
  max-height:min(72vh,600px);overflow-y:auto;overscroll-behavior:contain}
.sr-h{display:flex;justify-content:space-between;gap:8px;padding:10px 14px 4px;font:600 11px var(--fb);letter-spacing:.12em;text-transform:uppercase;color:var(--s);
  border-top:1px solid var(--l)}
.sr-h:first-child{border-top:0}
.sr-o{display:block;padding:7px 14px;text-decoration:none;border-left:3px solid transparent}
.sr-o b{font:600 15px/1.25 var(--fh);letter-spacing:-.01em}
.sr-o span{color:#3d414a;font-size:13px}
.sr-o small{display:block;font-size:12px;color:var(--s);font-stretch:87%;font-variant-numeric:tabular-nums}
.sr-o.on,.sr-o:hover{background:var(--z);border-left-color:var(--y)}
.sr-m,.sr-e{display:block;width:100%;margin:0;padding:10px 14px 12px;font:400 13px var(--fb);color:var(--s);text-align:left;background:#fff;border:0;border-top:1px solid var(--l)}
button.sr-m{cursor:pointer;color:var(--i);font-weight:600}
button.sr-m:hover,button.sr-m:focus-visible{background:var(--z)}
.sr-e{border-top:0}

/* telefon PDF çubuğu */
.pb{position:fixed;left:0;right:0;bottom:0;z-index:40;display:flex;align-items:center;gap:10px;height:60px;padding:0 16px;
  background:var(--i);color:#fff;text-decoration:none;font:600 15px var(--fh)}
.pb small{font:500 12px var(--fb);color:#a9adb6}
.pb b{margin-left:auto;font-size:20px}

/* ana sayfa: harf bantları ve türler */
.ix{padding-top:18px;padding-bottom:40px}
.ix-h{font-size:22px;margin-bottom:10px}
.bl{border-top:2px solid var(--i)}
.bx{border-bottom:1px solid var(--l);padding-bottom:10px}
.bx-h{display:flex;align-items:center;gap:10px;padding:12px 0 8px;text-decoration:none}
.bl-n{display:inline-block;min-width:44px;padding:3px 8px;background:var(--bolum);color:var(--bolum-ust);font:700 15px var(--fh);text-align:center;
  font-variant-numeric:tabular-nums}
.bl-c{flex:1;font-size:13px;color:var(--s);font-variant-numeric:tabular-nums}
.bx-h i{font-style:normal;color:var(--s);font-size:18px}
.bx-h:hover .bl-c{color:var(--i)}
.bx-t{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:20px}
.bx-t a{display:flex;justify-content:space-between;gap:8px;padding:5px 0 5px 10px;border-left:3px solid var(--bolum);text-decoration:none;font-size:14px}
.bx-t a i{font-style:normal;color:var(--s);font-size:12px;font-variant-numeric:tabular-nums}
.bx-t a:hover span{text-decoration:underline;text-decoration-color:var(--y);text-decoration-thickness:3px;text-underline-offset:3px}
.or{margin-top:36px;border-top:2px solid var(--i);padding-top:12px}
.or h2,.bm h2{font-size:22px}
.or-s{margin-top:12px}
.or-s li{display:grid;grid-template-columns:34px minmax(0,1fr);padding:10px 0;border-bottom:1px solid var(--l)}
.or-s b{font:700 20px/1.1 var(--fh)}
.or-s h3{font-size:16px;font-weight:600}
.or-s p{font-size:14px;color:#3d414a;margin-top:2px}
.or-c{margin-top:16px}
.or-c span{display:block;font-size:12px;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--s)}
.or-t{font:700 26px var(--fh);letter-spacing:-.02em;text-decoration:none}
.or-l{display:flex;flex-wrap:wrap;gap:18px;margin-top:10px}
.or-n{margin-top:18px;font-size:14px;color:#3d414a;max-width:62ch}
.or-n b{color:var(--i);margin-right:4px}
.bm{margin-top:40px;border-top:2px solid var(--i);padding-top:12px}
.bm ul{margin-top:10px;columns:2;column-gap:24px;font-size:14px}
.bm li{padding:3px 0;break-inside:avoid}
.bm a{color:inherit;text-decoration:none}
.bm a:hover{text-decoration:underline}

/* bağlantı oku ve simgeler (satır içi SVG) */
.ik{display:inline-block;width:1em;height:1em;fill:none;stroke:currentColor;stroke-width:1.35;stroke-linecap:square;vertical-align:-.12em;overflow:visible}
.ik-m{display:none}
.pb b .ik{width:20px;height:20px;stroke-width:1.2}
.lt th.nm2 b{display:block;font-weight:600}
.lt th.nm2 small{display:block;font-size:12.5px;color:#4a4f59;font-weight:400;margin-top:1px}

/* iletişim */
.il-h{font-size:18px;margin:24px 0 8px}
.il{display:grid;grid-template-columns:minmax(0,1fr);gap:10px 24px;margin:0;font-size:14px}
.il div{min-width:0}
.il dt{font:600 11px var(--fb);letter-spacing:.12em;text-transform:uppercase;color:var(--s)}
.il dd{margin:2px 0 0;color:var(--i)}
.il a{text-decoration:none;font-weight:600}
.il a:hover{text-decoration:underline;text-decoration-color:var(--y);text-decoration-thickness:3px}
.ft .il{margin:12px 0 4px}
.or-il{margin-top:6px;border-top:1px solid var(--l)}

/* tür başlığı görselleri (vitrin, görsel temaları) */
.tu-f{display:flex;gap:6px;margin-top:10px;overflow:hidden}
.tu-k{flex:none;display:block;width:64px;height:64px;padding:4px;background:#fff}
.tui{width:100%;height:100%;object-fit:contain}

/* ortak bağlantı işareti */
.mg{display:inline-block;font:600 13px/1.3 var(--fh);text-decoration:none;border-bottom:3px solid var(--y);white-space:nowrap;padding-bottom:1px}
.mg:hover{background:var(--y)}

/* bölüm açılışı */
.op{background:var(--bolum);color:var(--bolum-ust);clip-path:polygon(0 0,100% 0,100% calc(100% - 14px),0 100%)}
.op-w{display:flex;align-items:flex-end;gap:14px;padding-top:18px;padding-bottom:30px}
.op-n{font:700 64px/.78 var(--fh);color:var(--bolum-no);letter-spacing:-.05em;font-variant-numeric:tabular-nums}
.op-t{min-width:0}
.op-k{font-size:11px;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:var(--bolum-ust)}
.op h1{font-size:26px;letter-spacing:-.03em;margin-top:4px;overflow-wrap:anywhere;color:#fff}
.op-s{margin-top:4px;font-size:13px;font-weight:500;color:var(--bolum-ust);font-variant-numeric:tabular-nums}

/* bölüm düzeni ve gezinme */
.lay{padding-top:16px;padding-bottom:40px}
.nv{margin-bottom:8px}
.nv details{border-top:2px solid var(--i);border-bottom:1px solid var(--i)}
.nv summary{display:flex;justify-content:space-between;align-items:center;padding:11px 0;cursor:pointer;font:600 15px var(--fh);list-style:none}
.nv summary::-webkit-details-marker{display:none}
.nv summary::after{content:"+";font:500 20px/1 var(--fb)}
.nv details[open] summary::after{content:"–"}
.nv-l{padding-bottom:10px}
.nv-l>li{padding-top:6px}
.nv-g{display:flex;justify-content:space-between;gap:12px;font:600 14px var(--fh);text-decoration:none;padding:4px 0}
.nv-g i{font:400 12px var(--fb);font-style:normal;color:var(--s);font-variant-numeric:tabular-nums}
.nv-l ol li a{display:flex;justify-content:space-between;gap:12px;padding:4px 0 4px 12px;font-size:14px;text-decoration:none;border-left:1px solid var(--l)}
.nv-l ol li a i{font-style:normal;color:var(--s);font-size:12px;font-variant-numeric:tabular-nums}
.nv a:hover span,.nv-g:hover{text-decoration:underline}
.nv-a{display:none}
.ct{min-width:0}

/* tür başlığı, marka ve aile */
.tsec{margin-top:40px}
.tsec:first-child{margin-top:20px}
.tu{background:var(--bolum);color:var(--bolum-ust);padding:12px 16px 12px;clip-path:polygon(0 0,100% 0,calc(100% - 12px) 100%,0 100%);scroll-margin-top:8px}
.tu h2{font-size:24px;color:#fff;overflow-wrap:anywhere}
.tu-s{margin-top:2px;font-size:13px;font-weight:500;font-variant-numeric:tabular-nums}
.tu-m{font-size:13px;font-weight:600}
.lf{margin-top:30px}
.tu+.lf{margin-top:18px}
.lh{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 10px;font-size:22px;margin-bottom:10px}
.lh span{margin-left:auto;font:600 11px var(--fb);letter-spacing:.14em;text-transform:uppercase;color:var(--s)}
.lfb{display:inline-block;width:20px;height:4px;background:var(--imle,var(--bolum));align-self:center}
.lh.vh+.fm{margin-top:0}
.fm{position:relative;border-top:2px solid var(--cizgi,var(--bolum));padding-top:9px;margin-top:28px}
.lh+.fm{margin-top:0}
.fm.hit::before{content:"";position:absolute;left:-12px;top:-2px;bottom:0;width:4px;background:var(--y)}
.fh{display:flex;justify-content:space-between;align-items:baseline;gap:6px 16px;flex-wrap:wrap}
.fh h3{font-size:19px;line-height:1.2;min-width:0;overflow-wrap:anywhere}
.fh h3 a{text-decoration:none}
.fh h3 a i{font-style:normal;font-family:var(--fb);font-weight:500;color:var(--s);font-size:15px}
.fh-r{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap}
.fh--c+.tw,.fh--c+.vg,.fh--c+.sgh,.fh--c+.l2h{margin-top:8px}
.br{font:600 11px var(--fb);letter-spacing:.14em;text-transform:uppercase;color:var(--aksan,var(--bolum-yazi));white-space:nowrap}
.fb{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin-top:6px}
.fi{display:flex;gap:8px}
.fim{width:72px;height:72px;object-fit:contain}
.ftx{min-width:0;max-width:72ch}
.fd{font-size:15px;line-height:1.45}
.pr{font-size:13px;line-height:1.7;margin-top:2px}
.pr span{display:inline-block;margin-right:10px;padding-right:10px;border-right:1px solid var(--m)}
.pr span:last-child{border-right:0;margin-right:0;padding-right:0}
.pr i{font-style:normal;color:var(--s)}
.pr b{font-weight:600}
.sgh,.tt{font:600 15px var(--fh);letter-spacing:-.01em;padding:16px 0 5px;border-bottom:1.5px solid var(--cizgi,var(--bolum))}
.tt{border-bottom:0;padding-bottom:0}

/* vitrin */
.vg{display:grid;grid-template-columns:minmax(0,1fr);column-gap:28px;margin-top:4px}
.vg li{border-bottom:1px solid var(--l)}
.vc{display:grid;grid-template-columns:64px minmax(0,1fr);gap:14px;align-items:center;padding:10px 0;text-decoration:none;min-height:84px}
.vi{width:64px;height:64px;object-fit:contain}
.vt{min-width:0}
.vn{display:block;font:600 16px/1.25 var(--fh);letter-spacing:-.01em}
.vs{display:block;font-size:13px;color:#3d414a;margin-top:1px}
.vk{display:block;font-size:12.5px;font-stretch:87%;font-variant-numeric:tabular-nums;margin-top:2px;overflow-wrap:anywhere}
.vk i{font-style:normal;color:var(--s)}
.vc:hover .vn{text-decoration:underline;text-decoration-color:var(--y);text-decoration-thickness:3px;text-underline-offset:3px}

/* tablolar */
.tw{position:relative;overflow-x:auto;margin-top:6px;-webkit-overflow-scrolling:touch}
.lt{width:100%;border-collapse:collapse;font-size:14px;font-stretch:87%;font-variant-numeric:tabular-nums}
.lt thead th{padding:8px 8px 5px;font:600 11px/1.2 var(--fb);font-stretch:87%;letter-spacing:.06em;text-transform:uppercase;color:var(--s);text-align:left;
  border-bottom:1.5px solid var(--cizgi,var(--bolum));white-space:nowrap;vertical-align:bottom}
.lt td,.lt tbody th{padding:6px 8px;border-bottom:1px solid var(--l);white-space:nowrap;vertical-align:middle;text-align:left;font-weight:400}
.lt:not(.lt--p) tr>:first-child,.lt .im,.lt tr.sg>th{padding-left:0}
.lt .n{text-align:right}
.lt td.sk{font-weight:600}
.lt th.nm{font-weight:500;white-space:normal;min-width:11em}
.lt th.nm a{text-decoration:none}
.lt th.nm a:hover{text-decoration:underline}
.lt .go{width:24px;padding-right:0;text-align:right}
.lt td.go a{color:var(--s);text-decoration:none;display:inline-block;padding:2px 0 2px 6px}
.lt .im{width:52px;padding-right:10px}
.ti{width:40px;height:40px;object-fit:contain}
.lt td.im .ti{border:1px solid #ececE8}
.lt tr.sg th{padding:16px 0 5px;border-bottom:1.5px solid var(--cizgi,var(--bolum));font:600 14px var(--fh);letter-spacing:-.01em;text-align:left;white-space:normal}
.sgi{display:inline-block;vertical-align:bottom;width:28px;height:28px;object-fit:contain;margin-right:8px}
/* matris */
.mx .nm{position:sticky;left:0;z-index:1;background:#fff}
.mx tbody th.nm{display:table-cell}
.mx tbody th.nm .ti{display:inline-block;vertical-align:middle;width:32px;height:32px;margin-right:8px}
.mx .mt{text-align:center;border-bottom:1px solid var(--l)}
.mx thead tr+tr th{border-bottom:1.5px solid var(--cizgi,var(--bolum))}
.mx thead tr:first-child th.mt{border-bottom:1px solid var(--m)}
.mx .mc{text-align:center;min-width:76px}
.lt.mx thead th.mc,.lt.mx thead th.mt{text-transform:none}   /* seçenek adı mağazadaki yazımıyla ("Single Wall") */
.mx td,.mx tbody th{padding-top:4px;padding-bottom:4px}
.mx td.mc a{display:inline-block;padding:4px 6px;text-decoration:none;font-weight:600}
.mx td.mc a:hover{background:var(--y)}
.sq{display:inline-block;width:9px;height:9px;background:var(--imle,var(--bolum));vertical-align:middle}
/* iki sütunlu liste */
.l2h{margin-top:6px;padding:8px 0 5px;font:600 11px var(--fb);letter-spacing:.06em;color:var(--s);border-bottom:1.5px solid var(--cizgi,var(--bolum))}
.l2{display:grid;grid-template-columns:minmax(0,1fr);column-gap:28px;font-size:14px;font-stretch:87%}
.l2 li{border-bottom:1px solid var(--l)}
.l2 a{display:flex;align-items:center;gap:10px;padding:7px 0;text-decoration:none;min-height:34px}
.l2--p a{min-height:52px}
.l2 b{font-weight:600;white-space:nowrap}
.l2 span{flex:1;min-width:0}
.l2 i{font-style:normal;color:var(--s)}
.l2 a:hover span{text-decoration:underline}
/* tek satır */
.sx{display:grid;grid-template-columns:64px minmax(0,1fr);gap:6px 14px;align-items:start}
.sx .mg{grid-column:2;justify-self:start}
.sxt{min-width:0}
.sxt .pr{margin-top:4px}
/* teknik föy */
.hr{display:grid;grid-template-columns:minmax(0,1fr);gap:14px;margin-top:10px}
.hr-i{border:1px solid var(--l)}
.hi{width:100%;height:auto;aspect-ratio:4/3;object-fit:contain}
.hr-t .fd{font-size:16px}
.kv{display:grid;grid-auto-columns:minmax(0,1fr);grid-auto-flow:column;margin:12px 0;border-top:1px solid var(--m);border-bottom:1px solid var(--m)}
.kv div{display:flex;flex-direction:column-reverse;justify-content:flex-end;padding:10px 10px 9px;border-left:1px solid var(--m);min-width:0}
.kv div:first-child{border-left:0;padding-left:0}
.kv dd{margin:0;font:700 26px/1.05 var(--fh);letter-spacing:-.03em;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.kv dt{margin-top:4px;font-size:12px;color:var(--s)}
.fl{display:grid;grid-template-columns:minmax(0,1fr);column-gap:20px;margin-bottom:14px;font-size:14px}
.fl li{padding:6px 0;border-bottom:1px solid var(--l)}
.fm--t .tw .lt{min-width:560px}

/* kutusuna sığmayan tablo (site/liste.js > tablolariOlc): önce sıkışır, yine sığmazsa yana kayar ve kayacak yer olan kenarı solar */
.tw--siki .lt thead th,.tw--siki .lt td,.tw--siki .lt tbody th{padding-left:4px;padding-right:4px}
.tw--siki .lt:not(.lt--p) tr>:first-child,.tw--siki .lt .im,.tw--siki .lt tr.sg>th{padding-left:0}
.tw--kayar.tw--sag{-webkit-mask-image:linear-gradient(to left,transparent,#000 36px);mask-image:linear-gradient(to left,transparent,#000 36px)}
.tw--kayar.tw--sol{-webkit-mask-image:linear-gradient(to right,transparent,#000 36px);mask-image:linear-gradient(to right,transparent,#000 36px)}
.tw--kayar.tw--sol.tw--sag{-webkit-mask-image:linear-gradient(to right,transparent,#000 36px,#000 calc(100% - 36px),transparent);
  mask-image:linear-gradient(to right,transparent,#000 36px,#000 calc(100% - 36px),transparent)}
.tw--kayar:focus-visible{outline-offset:-2px}

/* bölüm sonu */
.pn{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;margin-top:48px;border-top:2px solid var(--i);padding-top:12px}
.pn a{display:block;text-decoration:none;font:600 16px var(--fh)}
.pn span{display:block;font:600 11px var(--fb);letter-spacing:.12em;text-transform:uppercase;color:var(--s)}
.pn-n{text-align:right}
.pn a:hover{text-decoration:underline;text-decoration-color:var(--y);text-decoration-thickness:3px}

/* alt bilgi */
.ft{border-top:2px solid var(--i)}
.ft-w{padding-top:20px;padding-bottom:28px;font-size:13px;color:var(--s)}
.ft img{height:26px;width:auto}
.ft-s{margin:10px 0 6px;font:600 15px var(--fh);color:var(--i)}
.ft a{text-decoration:none}
.ft b{color:var(--i);font-weight:600}
.ft-k{margin-top:4px}

/* telefon: yığılan liste satırları */
@media (max-width:639.98px){
  .lt--s,.lt--s tbody{display:block}
  .lt--s thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
  .lt--s tr{display:flex;flex-wrap:wrap;align-items:baseline;column-gap:12px;row-gap:1px;position:relative;padding:8px 0;border-bottom:1px solid var(--l)}
  .lt--s.lt--p tr{padding-left:54px}
  .lt--s.lt--p tr.ri{min-height:58px}
  .lt--s td,.lt--s tbody th{display:block;padding:0;border:0;white-space:normal}
  .lt--s tbody th.nm{order:-1;flex:1 0 100%;min-width:0;font:600 15px/1.3 var(--fh);letter-spacing:-.01em}
  .lt--s th.nm .ik-m{display:inline;color:var(--s);margin-left:4px}
  .lt--s td{font-size:13px}
  .lt--s td::before{content:attr(data-h) " ";color:var(--s);font-weight:400}
  .lt--s td.e,.lt--s td.go{display:none}
  .lt--s td.im{position:absolute;left:0;top:8px;width:auto}
  .lt--s tr.sg{padding-left:0!important;border-bottom:0}
  .lt--s tr.sg th{flex:1 0 100%;padding:14px 0 5px}
  .tw:has(.lt--s){overflow:visible}
  .fm--t .lt{font-size:13px}
}

@media (min-width:640px){
  .w{padding:0 24px}
  .vg,.l2{grid-template-columns:repeat(2,minmax(0,1fr))}
  .fl{grid-template-columns:repeat(2,minmax(0,1fr))}
  .fb{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:start;column-gap:24px}
  .fb--i{grid-template-columns:auto minmax(0,1fr) auto}
  .fb .mg{margin-top:2px}
  .sx{grid-template-columns:72px minmax(0,1fr) auto;align-items:center}
  .sx .vi{width:72px;height:72px}
  .sx .mg{grid-column:auto}
  .pn{grid-template-columns:1fr 1fr}
  .pn-n{grid-column:2}
  .op-n{font-size:96px}
  .op h1{font-size:36px}
  .op-w{padding-top:28px;padding-bottom:40px;gap:22px}
  .op{clip-path:polygon(0 0,100% 0,100% calc(100% - 24px),0 100%)}
  .bm ul{columns:4}
  .bl-n{font-size:18px;min-width:56px}
  .il{grid-template-columns:repeat(2,minmax(0,1fr))}
  .tu--f{display:flex;align-items:center;justify-content:space-between;gap:20px}
  .tu--f .tu-f{margin-top:0}
}
@media (min-width:1000px){
  .ft .il{grid-template-columns:repeat(3,minmax(0,1fr))}
}

@media (min-width:1000px){
  body{padding-bottom:0}
  .pb{display:none}
  .hd-w{display:flex;align-items:center;gap:24px;background:linear-gradient(var(--i),var(--i)) left bottom/100% 2px no-repeat;background-origin:content-box;background-clip:content-box}
  .hd-r{flex:1;border-bottom:0;justify-content:flex-start;padding:18px 0}
  .hd-l img{height:34px}
  .hd-t{padding-left:16px;border-left:1px solid var(--m)}
  .hd-s{display:flex;align-items:center;gap:12px;padding:0;width:min(640px,56%)}
  .sr{flex:1}
  .sr-p{left:auto;width:min(600px,calc(100vw - 48px))}
  .pdf{display:flex;align-items:center;gap:8px;height:48px;padding:0 16px;background:var(--i);color:#fff;text-decoration:none;
    font:600 14px var(--fh);white-space:nowrap}
  .pdf span{font:500 12px var(--fb);color:#a9adb6}
  .pdf:hover{background:#000;box-shadow:inset 0 -3px 0 var(--y)}
  .lay{display:grid;grid-template-columns:250px minmax(0,1fr);column-gap:48px;align-items:start;padding-top:8px}
  .nv{position:sticky;top:0;max-height:100vh;overflow-y:auto;padding:20px 4px 24px 0;margin:0}
  .nv details{border-bottom:0}
  .nv summary{pointer-events:none}
  .nv summary::after,.nv details[open] summary::after{content:none}
  .nv-a{display:block;margin-top:18px;border-top:2px solid var(--i);padding-top:10px;font-size:13px}
  .nv-a p{font:600 11px var(--fb);letter-spacing:.12em;text-transform:uppercase;color:var(--s);margin-bottom:4px}
  .nv-a a{display:block;padding:3px 0;text-decoration:none}
  .nv-a b{display:inline-block;min-width:34px;margin-right:6px;padding:1px 4px;font-family:var(--fh);text-align:center;background:var(--bolum);color:var(--bolum-ust)}
  .nv-a [aria-current] a{font-weight:600;box-shadow:inset 3px 0 0 var(--bolum);padding-left:8px}
  .hr{grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:28px}
  .kv dd{font-size:34px}
  .fh h3{font-size:22px}
  .lh{font-size:24px}
  .tu h2{font-size:32px}
  .bx-t{grid-template-columns:repeat(3,minmax(0,1fr))}
  .op-n{font-size:128px}
  .op h1{font-size:48px}
  .op-w{padding-top:36px;padding-bottom:52px}
  .op{clip-path:polygon(0 0,100% 0,100% calc(100% - 36px),0 100%)}
  .ix-g{display:grid;grid-template-columns:minmax(0,7fr) minmax(0,5fr);gap:56px;align-items:start}
  .or{margin-top:0}
  .ix{padding-top:28px}
}
@media (min-width:1100px){
  .vg{grid-template-columns:repeat(3,minmax(0,1fr))}
}

/* gömülü kip (?gomulu=1) */
.gm .hd-r,.gm .ft,.gm .skip{display:none}
.gm .w{padding-left:0;padding-right:0}
.gm .hd-s{padding-top:0}
.gm .op-w{padding-left:12px;padding-right:12px}
.gm .fm.hit::before{left:0}
.gm .fm.hit{padding-left:12px}
@media (min-width:1000px){.gm .hd-w{background:none}.gm .hd-s{width:100%;padding:0 0 12px}}

@media (prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
@media print{.hd,.pb,.nv,.pn{display:none}.op{clip-path:none}}
"""

# Temaların liste görünümü ekleri (katalog_uret.TEMALAR ile aynı adlar)
# Fiyatlı düzen (?f=1; yalnız o zaman CSS'e eklenir): fiyat sütunu ve tek ürün satırındaki fiyat yeri. Değeri görüntüleyici yazar.
# Telefonda yığılan satırda boş fiyat hücresi gizlenir (dolunca "Fiyat 1.250,00 TL" olarak görünür).
WEB_FIYAT_CSS = r"""
.lt thead th.fy,.lt td.fy{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}
/* fiyat sonradan dolar: sütun baştan yerini alsın ki dolunca tablo kaymasın (yığılmış telefon düzeninde hücre blok, etkisiz) */
@media (min-width:640px){.lt thead th.fy,.lt td.fy{min-width:7em}}
.lt td.fy{font-weight:600;color:var(--i)}
.fm--s .fh .br{margin-left:auto}
.fm--s .fh .fy{font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap;color:var(--i)}
.fm--s .fh .fy:empty{display:none}
@media (max-width:639.98px){.lt--s td.fy{text-align:left}.lt--s td.fy:empty{display:none}}
/* sepet düğmesi (okun ardında, satırın en sağında; simge okla aynı boy ve renk). Telefonda yığılan satırda: ad satırının sağ ucunda
   (ad satırı düğme kadar daralır; etiketli satır açılmaz), kimliksiz satırın boş hücresi gizlenir. Dokunmatikte hedef 40 px;
   görünen simge küçük kalır, artan yer negatif boşlukla satır yüksekliğine eklenmez. Listedeki ürünün işareti site/sepet.css'te */
.lt .se{width:30px;padding-right:0;text-align:right}
.se-b{display:inline-flex;align-items:center;justify-content:flex-end;margin:0;padding:2px 0 2px 8px;border:0;border-radius:0;background:none;
  color:var(--s);font:inherit;line-height:1;cursor:pointer;vertical-align:middle}
.fm--s .fh .se-b{flex:none;align-self:center;font-size:15px}
.se-b:focus-visible{outline:2px solid var(--i);outline-offset:2px}
@media (max-width:639.98px){
  .lt--s td.se{order:-1;flex:none;width:auto;margin-left:auto;align-self:flex-start}
  .lt--s td.se::before{content:none}
  .lt--s td.se:empty{display:none}
  .lt--s tr:has(>td.se>.se-b)>th.nm{flex-basis:calc(100% - 52px)}     /* düğme (en çok 40 px) + satır içi ara (12 px) */
}
@media (pointer:coarse){
  .lt td.se .se-b,.fm--s .fh .se-b{min-width:40px;min-height:40px;margin:-10px 0;padding:0}
  .lt--s td.se .se-b{margin:-10px 0 -12px}
}
@media print{.lt .se,.se-b{display:none}}
"""
WEB_TEMA_CSS = {
    "secki": "",
    "canli": "",
    "atmosfer": r"""
/* atmosfer v3 (H.12): her satır görselle başlar (yer tutucu kum zeminli), sakin bağlantı işareti, kitapla aynı metin renkleri */
:root{--i:#16181D;--s:#5F646E;--l:#E6E3DA;--z:#F7F5EF}
body{color:#16181D}
.lt td.im .ti{border:0}
.lt td.go a{color:#7A7F89}
.lt th{color:#5F646E}
.lt td{color:#3A3E47}
.lt td.sk,.lt th.nm{color:#16181D}
.lt th.nm2 small{color:#5F646E}
.br{color:#5F646E}
/* görsel kutuları zeminsiz (zemin.js örnekler); zebra: çift satırlar sıcak açık zemin, gövde kılları saydam; alt grup satırı zeminsiz */
.lt td.im,.lt td.im .ti{background:transparent;mix-blend-mode:normal}
.lt tbody tr.z{background:#FAFAFA}
.lt tbody tr:not(.sg)>td,.lt tbody tr:not(.sg)>th{border-bottom-color:transparent}
.l2 li{border-bottom-color:transparent}
.l2 li.z{background:#FAFAFA}
@media print{.lt tbody tr.z,.l2 li.z{background:#F7F7F7}}
.lt tbody tr.z img[data-zemin="a"],.l2 li.z img[data-zemin="a"]{mix-blend-mode:multiply}
/* marka başlığı (sahip, 4 Aralık, "kenar çubuğu") */
.lh.lh--k{position:relative;display:flex;flex-direction:column;align-items:flex-start;gap:3px;margin-bottom:12px;padding-left:17px}
.lh--k::before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--b-ana,#FEC61F)}
.lh--k .lhk-a{margin:0;max-width:100%;overflow-wrap:anywhere;font:600 22px/1.05 var(--fh);letter-spacing:-.01em;text-transform:none;color:#16181D}
.lh--k .lhk-m{margin:0;font:500 12px/1.25 var(--fb);letter-spacing:0;text-transform:none;color:#5F646E}
.lf{margin-top:26px}
.tu+.lf{margin-top:18px}
/* aile çizgisi (sahip, 4 Aralık: "ince siyah"; kitaptaki 0,25 mm çizginin karşılığı): her aile adının üstünde 1 px m1, adın büyük
   harf yüksekliğine ~10 px (kitapta 2,75 mm); alt grup başlıklarında yok */
.fm{border-top:1px solid #16181D;padding-top:5px}
@media (max-width:639.98px){.lt--s tr:not(.sg){border-bottom-color:transparent}}
""",
    "klasik": r"""
/* klasik: renkli tablo başlık çubukları, zebra satırlar, büyük harfli başlıklar */
.tu{clip-path:none;border-left:6px solid var(--i)}
.tu h2{text-transform:uppercase;letter-spacing:.005em}
.tu-s,.tu-m{text-transform:uppercase;letter-spacing:.06em;font-size:12px}
.lh{text-transform:uppercase;letter-spacing:.03em;font-size:19px}
.lfb{width:12px;height:12px}
.fm{border-top:3px solid var(--bolum)}
.fh h3{text-transform:uppercase;letter-spacing:.005em;font-size:17px}
.lt thead th{background:var(--bolum);color:var(--bolum-ust);border-bottom:0;padding:7px 8px 6px}
.lt:not(.lt--p) thead tr>:first-child{padding-left:8px}
.lt:not(.lt--p) tbody tr>:first-child{padding-left:8px}
.lt tbody tr:nth-child(even){background:color-mix(in srgb,var(--bolum) 8%,#fff)}
.lt tr.sg{background:#fff!important}
.lt tr.sg th{text-transform:uppercase;letter-spacing:.04em;border-bottom:2px solid var(--i)}
.l2h{background:var(--bolum);color:var(--bolum-ust);padding:7px 8px;border:0}
.sgh{text-transform:uppercase;letter-spacing:.04em;border-bottom:2px solid var(--i)}
.bl-n,.nv-a b{text-transform:uppercase}
@media (min-width:1000px){.fh h3{font-size:19px}}
""",
    "vitrin": r"""
/* vitrin: sarı imza, açık renkli tür panelleri, gri kareler üstünde görseller */
.tu{clip-path:none;background:color-mix(in srgb,var(--bolum) 11%,#fff);color:var(--i);border-left:6px solid var(--bolum)}
.tu h2{color:var(--i);display:inline;box-shadow:inset 0 -9px 0 var(--y)}
.tu-m{color:var(--bolum-yazi)}
.fm{border-top:0;padding-top:0}
.fm>.fh,.fm>.fb{background:#f1f2f4;margin:0;padding:10px 14px 0}
.fm>.fb{padding:6px 14px 12px}
.fm>.fh--c{padding:10px 14px 10px}
.fm--s{background:#f1f2f4;padding:10px 14px 12px}
.fm--t>.fh{padding-bottom:10px}
.mg{border-bottom:0;background:var(--y);padding:3px 8px}
.mg:hover{background:#111;color:var(--y)}
.vc{background:linear-gradient(#f1f2f4,#f1f2f4) 0 50%/64px 64px no-repeat}
.vi{mix-blend-mode:multiply;background:transparent;padding:3px}
.lt td.im{background:#f1f2f4}
.lt td.im .ti{mix-blend-mode:multiply;border:0}
.pn a:hover,.bx-t a:hover span{text-decoration-color:var(--y)}
@media (min-width:640px){.sx .vi{background:#fff}}
""",
    "gorsel": r"""
/* görsel: büyük görseller */
.vc{grid-template-columns:84px minmax(0,1fr);min-height:104px}
.vi{width:84px;height:84px}
.ti{width:56px;height:56px}
.lt .im{width:68px}
.fim{width:96px;height:96px}
.tu-k{width:76px;height:76px}
.lt td.im{background:#f4f4f1}
.lt td.im .ti{mix-blend-mode:multiply;border:0}
@media (max-width:639.98px){.lt--s.lt--p tr{padding-left:70px}.lt--s.lt--p tr.ri{min-height:74px}}
@media (min-width:1000px){.tu-k{width:96px;height:96px}}
""",
}


# ==========================================================================
# JS
# ==========================================================================
JS = r"""
(function(){
"use strict";
var d=document,de=d.documentElement,qs=new URLSearchParams(location.search),GM=qs.get("gomulu")==="1";
function keep(h){
  if(!GM||!h||/^(https?:|tel:|mailto:|#)/.test(h))return h;
  var i=h.indexOf("#"),p=i<0?h:h.slice(0,i),f=i<0?"":h.slice(i);
  return p+(p.indexOf("?")<0?"?":"&")+"gomulu=1"+f;
}
function fold(s){
  return String(s||"").replace(/İ/g,"i").replace(/I/g,"ı").toLowerCase().replace(/ı/g,"i").normalize("NFD")
    .replace(/[̀-ͯ]/g,"").replace(/[^a-z0-9]+/g," ").trim();
}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}

/* aile vurgusu */
var hitT;
function mark(){
  var id=decodeURIComponent(location.hash.slice(1)),el=id&&d.getElementById(id);
  if(!el||!el.classList.contains("fm"))return;
  d.querySelectorAll(".fm.hit").forEach(function(x){x.classList.remove("hit")});
  el.classList.add("hit");clearTimeout(hitT);hitT=setTimeout(function(){el.classList.remove("hit")},2600);
}
addEventListener("hashchange",mark);

/* arama */
var IDX=null,load=null,inp,pan,res=[],act=-1,MAX=30,ALL=false,LASTQ="";
function getIdx(){
  if(!load)load=fetch("arama.json").then(function(r){return r.json()}).then(function(j){
    var F=j.f.map(function(f){return{s:f[0],id:f[1],t:f[2],b:f[3],l:f[4],k:" "+fold(f[2]+" "+f[3])+" ",x:" "+fold(f[4]+" "+j.s[f[0]][1])+" "}});
    IDX={s:j.s,f:F,r:j.r.map(function(r,i){
      var c=(r[3]||"").replace(/[^0-9A-Za-z]/g,"");
      return{f:F[r[0]],a:r[1],b:r[2],sku:r[3],bc:r[4],o:i,k:" "+fold(r[1]+" "+r[2]+" "+r[3]+" "+r[4]+" "+c)+" "};
    })};
    return IDX;
  });
  return load;
}
/* kaba Türkçe kök: çoğul/iyelik ekini at, sondaki yumuşamayı geri al (kazanı: kazan, bardağı: bardak) */
function stem(w){
  if(w.length<5||/^\d/.test(w))return null;
  var s=w.replace(/(lari|leri|lar|ler|si|su|i|u|a|e)$/,"");
  if(s===w||s.length<3)return null;
  return s.replace(/g$/,"k").replace(/b$/,"p").replace(/d$/,"t");
}
function hit(txt,w,st){return txt.indexOf(w)>=0||(st!==null&&txt.indexOf(st)>=0)}
function search(q){
  var t=fold(q).split(" ").filter(Boolean);if(!t.length)return[];
  var tw=t.map(function(x){return" "+x}),ts=t.map(function(x){var s=stem(x);return s?" "+s:null});
  var out=[];
  IDX.r.forEach(function(r){
    var sc=0;
    for(var i=0;i<t.length;i++){
      var w=tw[i],st=ts[i];
      if(hit(r.k,w,st))sc+=3;else if(hit(r.f.k,w,st))sc+=2;else if(hit(r.f.x,w,st))sc+=1;else return;
    }
    out.push({r:r,sc:sc});
  });
  out.sort(function(a,b){return b.sc-a.sc||a.r.o-b.r.o});
  return out;
}
function href(r){return keep(IDX.s[r.f.s][2]+"#"+r.f.id)}
function render(q){
  if(!IDX)return;
  if(q!==LASTQ){ALL=false;LASTQ=q}
  var all=search(q),top=ALL?all:all.slice(0,MAX);res=[];act=-1;
  if(!fold(q)){close();return}
  var g={},h="";
  top.forEach(function(x){(g[x.r.f.s]=g[x.r.f.s]||[]).push(x.r)});
  Object.keys(g).map(Number).sort(function(a,b){return a-b}).forEach(function(s){
    var sec=IDX.s[s];
    h+='<div class="sr-h" role="presentation"><span>'+esc(sec[1])+'</span></div>';
    g[s].forEach(function(r){
      var n=res.length;res.push(r);
      var lab=r.a||r.f.t,meta=[r.f.t,r.sku,r.bc].filter(Boolean);
      if(!r.a)meta.shift();
      h+='<a class="sr-o" role="option" id="so-'+n+'" href="'+esc(href(r))+'"><b>'+esc(lab)+'</b>'+(r.b?' <span>'+esc(r.b)+'</span>':"")+
        '<small>'+esc(meta.join(" · "))+'</small></a>';
    });
  });
  if(!all.length)h='<p class="sr-e">Sonuç yok. Ürün adı, marka, stok kodu ya da barkod deneyin.</p>';
  else if(all.length>top.length)h+='<button type="button" class="sr-m" data-tumu="1">'+(all.length-top.length)+' sonuç daha · hepsini göster</button>';
  pan.innerHTML=h;pan.hidden=false;inp.setAttribute("aria-expanded","true");inp.removeAttribute("aria-activedescendant");
}
function close(){if(!pan)return;pan.hidden=true;inp.setAttribute("aria-expanded","false");inp.removeAttribute("aria-activedescendant");act=-1}
function move(k){
  if(!res.length)return;
  var o=pan.querySelector(".sr-o.on");if(o)o.classList.remove("on");
  act=(act+k+res.length)%res.length;
  var el=d.getElementById("so-"+act);el.classList.add("on");inp.setAttribute("aria-activedescendant",el.id);el.scrollIntoView({block:"nearest"});
}
function go(a){
  var u=new URL(a.href,location.href);close();
  if(u.pathname===location.pathname&&u.hash===location.hash)mark();
  location.href=a.href;
}
function initSearch(){
  inp=d.getElementById("q");pan=d.getElementById("sr-p");if(!inp)return;
  inp.addEventListener("focus",function(){getIdx().then(function(){if(inp.value)render(inp.value)})});
  inp.addEventListener("input",function(){var v=inp.value;getIdx().then(function(){if(inp.value===v)render(v)})});
  inp.addEventListener("keydown",function(ev){
    if(ev.key==="ArrowDown"){ev.preventDefault();if(pan.hidden&&inp.value)render(inp.value);move(1)}
    else if(ev.key==="ArrowUp"){ev.preventDefault();move(-1)}
    else if(ev.key==="Enter"){ev.preventDefault();var a=d.getElementById("so-"+(act<0?0:act));if(a)go(a)}
    else if(ev.key==="Escape"){if(!pan.hidden){ev.preventDefault();close()}else if(inp.value){inp.value=""}}
  });
  pan.addEventListener("click",function(ev){
    var b=ev.target.closest("[data-tumu]");if(b){ev.preventDefault();ev.stopPropagation();ALL=true;render(inp.value);inp.focus();return}
    var a=ev.target.closest(".sr-o");if(a){ev.preventDefault();go(a)}});
  d.addEventListener("click",function(ev){if(!ev.target.closest(".sr"))close()});
  var q=qs.get("q");
  if(q){inp.value=q;getIdx().then(function(){render(q)})}
}

/* bölüm gezinmesi: masaüstünde açık, telefonda katlanır */
function initNav(){
  var nv=d.getElementById("nv");if(!nv)return;
  var mq=matchMedia("(min-width:1000px)");
  function set(){nv.open=mq.matches}
  set();mq.addEventListener?mq.addEventListener("change",set):mq.addListener(set);
  nv.addEventListener("click",function(ev){if(ev.target.closest("a")&&!mq.matches)nv.open=false});
}

/* denetim (?denetim=1) */
function audit(){
  var vw=de.clientWidth,wide=[],seen=0;
  function clipped(el){
    for(var a=el.parentElement;a&&a!==d.body;a=a.parentElement){var o=getComputedStyle(a).overflowX;if(o!=="visible")return true}
    return false;
  }
  function desc(el){return el.tagName.toLowerCase()+(el.id?"#"+el.id:"")+(el.className&&typeof el.className==="string"?"."+el.className.trim().split(/\s+/).join("."):"")}
  d.body.querySelectorAll("*").forEach(function(el){
    var r=el.getBoundingClientRect();if(!r.width||!r.height)return;
    if((r.right>vw+1||r.left<-1)&&!clipped(el)){seen++;if(wide.length<20)wide.push(desc(el)+" "+Math.round(r.left)+".."+Math.round(r.right))}
  });
  var ids={},dup=[];
  d.querySelectorAll("[id]").forEach(function(el){if(ids[el.id])dup.push(el.id);ids[el.id]=1});
  var noDim=[].filter.call(d.images,function(i){return!i.getAttribute("width")||!i.getAttribute("height")}).map(function(i){return i.src.slice(0,80)});
  var empty=[].filter.call(d.querySelectorAll("a"),function(a){
    return!a.textContent.trim()&&!a.getAttribute("aria-label")&&!a.querySelector("img[alt]:not([alt=''])");
  }).map(desc);
  var out={url:location.pathname+location.search,viewport:vw,bodyOverflow:de.scrollWidth-vw,wide:seen,wideSample:wide,
    imgNoDim:noDim.length,emptyLinks:empty.length,emptySample:empty.slice(0,5),dupIds:dup.slice(0,10),dupCount:dup.length,
    families:d.querySelectorAll("article.fm").length,rows:d.querySelectorAll(".r").length,images:d.images.length,
    links:d.querySelectorAll("a").length,htmlBytes:de.outerHTML.length};
  var pre=d.createElement("pre");pre.id="denetim-sonuc";pre.textContent=JSON.stringify(out);d.body.appendChild(pre);
}

function init(){
  if(GM)d.querySelectorAll("a[href]").forEach(function(a){var h=a.getAttribute("href");var k=keep(h);if(k!==h)a.setAttribute("href",k)});
  initNav();initSearch();mark();
  if(qs.get("denetim")==="1")setTimeout(audit,200);
}
d.readyState==="loading"?d.addEventListener("DOMContentLoaded",init):init();
})();
"""

# ==========================================================================
# README
# ==========================================================================
README = r"""
# Alaçam Dağıtım · Ürün Kataloğu 2027 (web sürümü)

Bu klasör kataloğun statik web sürümüdür. Basılı katalogla (PDF) aynı veriden üretilir.

## Dosyalar

- `index.html` · ana sayfa: arama, harf bantları ve ürün türleri, sipariş bilgisi, markalar
- `bant-1.html` … `bant-8.html` · harf bandı sayfaları (türler ve markalar)
- `katalog.css`, `katalog.js` · görünüm ve arama
- `arama.json` · arama dizini (aramaya ilk tıklandığında yüklenir)
- `fontlar/`, `logo.png`
- `alacam-katalog-2027.pdf` · indirilebilir katalog (@PDFMB@)

Ürün görselleri doğrudan Shopify CDN'inden (`cdn.shopify.com`) gelir. Çerez ve analiz kodu yoktur.

## Bilgisayarda önizleme

Proje kökünden:

    python3 -I -m http.server 8000 --bind 127.0.0.1 --directory web

Sonra tarayıcıda `http://127.0.0.1:8000/` açın. Durdurmak için Ctrl+C.
(Dosyayı çift tıklayıp açmak da çalışır, ama arama `file://` altında tarayıcı izin vermediği için çalışmaz.)

## Yeniden üretme

Veri (`veri/katalog_yapi.json`) değişince önce PDF'i, sonra web sürümünü üretin:

    python3 -I scripts/katalog_uret.py
    python3 -I scripts/web_uret.py

`web/` klasörü her seferinde baştan yazılır; elle değişiklik yapmayın.

## Yayınlama (statik barındırma)

`web/` klasörünün **tamamını** olduğu gibi yükleyin (Netlify, Cloudflare Pages, GitHub Pages ya da herhangi bir statik sunucu).
Bütün bağlantılar görelidir; site bir alt klasörde de çalışır (ör. `https://katalog.ornek.com/2027/`).
Yüklenecekler: `index.html`, bant sayfaları, `katalog.css`, `katalog.js`, `arama.json`, `logo.png`, `fontlar/` klasörü ve PDF.

## Shopify'a ekleme

**Basit yol: menü bağlantısı.** Shopify yönetimi › Online Mağaza › Gezinme › ana menüye "Katalog" ekleyin ve bağlantı olarak kataloğun
adresini yazın. Katalog kendi sayfasında açılır.

**Sayfaya gömme (iframe).** Online Mağaza › Sayfalar › Sayfa ekle › içerik düzenleyicide `<>` (HTML göster) düğmesine basın ve
şunu yapıştırın (adresi kendi adresinizle değiştirin):

    <iframe src="https://katalog.ornek.com/index.html?gomulu=1"
            title="Alaçam Dağıtım Ürün Kataloğu 2027"
            style="display:block;width:100%;height:85vh;border:0"
            loading="lazy"></iframe>

`?gomulu=1` kataloğun kendi logo satırını ve alt bilgisini gizler, kenar boşluklarını kaldırır; arama ve içerik kalır.
Katalog içindeki bağlantılar bu ayarı korur. Ürün bağlantıları yeni sekmede mağaza sayfasını açar.

## Arama

Arama kutusu ürün adı, alt etiket, aile adı, marka, stok kodu, barkod ve ürün türünde arar. Türkçe harfler eşit sayılır
(`cay` = `çay`, `IT0876` = `it0876`). Birden çok kelime yazılırsa hepsi aranır. Paylaşmak için: `index.html?q=monin vanilya`.

## Denetim

Herhangi bir sayfanın adresine `?denetim=1` eklenirse sayfanın sonuna bir JSON özeti yazılır: ekrandan taşan öğeler,
boyutsuz görseller, boş bağlantılar, yinelenen kimlikler, satır sayısı.
"""


if __name__ == "__main__":
    main()
