"""Alaçam Dağıtım ürün kataloğu: liste görünümünün üreticisi. Canlı servis site_uret() ile kullanır (canli/derle.py); dosya
yazmaz, ağ kullanmaz. Python 3.9, yalnızca standart kütüphane.

Düzen kitapla aynı: bölüm = Shopify ürün türü, grup = marka; türler baş harflerine göre sabit renkli harf
bantlarında (scripts/bant.py). Her bant tek parçadır; türler (#t-<tür>) ve markalar (#t-<tür>--<marka>) çapadır.

İçerik kuralları kitabın üreticisinden (scripts/katalog_uret.py) gelir: aile düzeni
(satır / liste / matris / teknik föy / tek satır), sütunlar (boş sütun kuralı,
sabit paket/koli içinin özellik satırına taşınması, birimin başlığa taşınması),
alt gruplar, matris koşulları, ana değerler, maddeler ve bağlantı kuralları
katalog_uret.Family sınıfından okunur. Web'de tek fark: tablo genişliği sınırı
yoktur, bu yüzden "Ölçü ve ambalaj" ikinci tablosu açılmaz; bütün dolu sütunlar
tek tabloda gösterilir (Family._fit, ctx.web).
"""
import json
import re
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))     # -I kipinde betik klasörü sys.path'te değil
import katalog_uret as ku                     # noqa: E402
import bant as BT                             # noqa: E402


e = ku.e


def baslik():
    """"Ürün Kataloğu <yıl>" (yıl: katalog_uret.katalog_yili; tasarim.json > katalog_yili)."""
    return "Ürün Kataloğu " + ku.katalog_yili()


NEW = ' target="_blank" rel="noopener"'
OK = ku.OK_SVG                       # bağlantı oku: satır içi SVG (telefonlarda emoji olmaz)
SEPET_TH = '<th scope="col" class="se"><span class="vh">Sipariş listesi</span></th>'     # fiyatlı düzen: sepet düğmesi sütunu

# görsel genişlikleri (CDN): 1x / 2x
ROW_W = 160        # satır görseli (kutu 40 px)
CELL_W = 320       # tek ürün görseli (kutu 64 px)
HERO_W = 900       # teknik föy kahraman görseli


# ==========================================================================
# Üretim bağlamı: görsel -> ürün eşlemesi (galeri), bölüm renkleri, süzgeç sıraları
# ==========================================================================
_KILIT = threading.Lock()
_BAG = {"ctx": None, "renk": {}, "u": {}, "m": {}}


def bant_href(n):
    """Bandın adresi: #/b3 (liste görünümü aynı sayfada yükler)."""
    return "#/b" + str(n)


def tur_href(sec):
    n = ku.sec_bant(sec)["no"]
    return "#/b%d/%s" % (n, ku.tur_kimligi(sec))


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
    return ku.Images(ctx).foto_attrs(u, handle)


def ZM():
    """atmosfer v3: zemini görüntüleyicide örneklenen ürün görseli (site/zemin.js); CORS'lu istek."""
    return ' crossorigin="anonymous" data-zm=""'


def img(u, w2, box, cls, alt="", handle=None):
    """Kare kutulu, tembel yüklenen CDN görseli. src = 1x (w2/2), srcset = 2x (w2). Galeri öznitelikleri taşır."""
    if not isinstance(u, str) or "cdn.shopify.com" not in u:
        return '<span class="ph ' + cls + '" aria-hidden="true"></span>'
    return ('<img class="foto ' + cls + '"' + ZM() + ' src="' + e(cdn(u, w2 // 2)) + '" srcset="' + e(cdn(u, w2)) + ' 2x" width="' + str(box) +
            '" height="' + str(box) + '" alt="' + e(alt) + '" loading="lazy" decoding="async"' + foto_attrs(u, handle) + '>')


def num_tr(n):
    return ku.num_tr(n)


def props_line(items):
    return '<p class="pr">' + "".join('<span><i>' + e(a) + '</i> <b>' + e(b) + '</b></span>' for a, b in items) + '</p>'


def store_link(fam):
    return '<a class="mg" href="' + e(web_link(fam.qr)) + '"' + NEW + '>' + e(fam.qr_label) + ' ' + OK + '</a>'


def fam_title(fam):
    return '<div class="fh"><h3>' + e(fam.title) + '</h3>' + ('<span class="br">' + e(fam.brand) + '</span>' if fam.brand else "") + '</div>'


def fam_head(fam):
    txt = (('<p class="fd">' + e(fam.aciklama) + '</p>' if fam.aciklama else "") + (props_line(fam.props) if fam.props else ""))
    if not txt:      # kitabın küçük aile başı: ad, marka ve bağlantı tek satırda
        return ('<div class="fh fh--c"><h3>' + e(fam.title) + '</h3><span class="fh-r">' +
                ('<span class="br">' + e(fam.brand) + '</span>' if fam.brand else "") + store_link(fam) + '</span></div>')
    return (fam_title(fam) + '<div class="fb"><div class="ftx">' + txt + '</div>' +
            store_link(fam) + '</div>')


def du(fam, r):
    """data-u: süzgeç dizinindeki birimin (aile + ürün) sırası (bkz. filter_index). Liste görünümünün süzgeci (site/liste.js)
    satırları bununla seçer; her satır öğesi taşır: tablo satırı, sade listenin öğesi, işaret tablosu hücresi,
    tek ürün bloğu."""
    n = _BAG["u"].get((id(fam), r.get("handle")))
    return "" if n is None else ' data-u="%d"' % n


def table_html(fam, seg, stack, primary):
    """Liste tablosu. stack=True: telefonda satırlar yığılır; False: kendi kabında yatay kayar."""
    cols = seg.cols
    photo = seg.photo
    ncols = len(cols) + 2 + (1 if ku.fiyatli() else 0)
    th = '<th scope="col" class="im"><span class="vh">Görsel</span></th>'
    for c in cols:
        if c["key"] == "fy":
            th += '<th class="fy" scope="col">' + e(c["head"]) + '</th>'
            continue
        th += '<th scope="col" class="' + c["cls"] + '">' + e(c["head"]) + '</th>'
    th += '<th scope="col" class="go"><span class="vh">Bağlantı</span></th>' + (SEPET_TH if ku.fiyatli() else "")
    body = []
    zi = 0      # v3 zebra: çift satırlar; tablo ve alt grup başında yeniden başlar
    for u in seg.units:
        if u["t"] == "sg":
            zi = 0
            sg = u["sg"]
            body.append('<tr class="sg"><th colspan="' + str(ncols) + '" scope="colgroup">' + e(sg.get("baslik") or "") + '</th></tr>')
            continue
        r = u["row"]
        i = fam.row_index[id(r)]
        href = e(web_link(fam.href(r)))
        vk = fam.ctx.varyant(r)
        tds = ""
        cls = []
        if primary:
            cls.append("r")
        tds += '<td class="im">' + img(photo.img_of[id(r)], ROW_W, 40, "ti", handle=r.get("handle")) + '</td>'
        cls.append("ri")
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
        if zi % 2 == 0:
            cls.append("z")
        body.append('<tr' + ku.dv(vk, r) + du(fam, r) + (' class="' + " ".join(cls) + '"' if cls else "") + '>' + tds + '</tr>')
    tcls = "lt" + (" lt--s" if stack else "") + " lt--p" + (" lt--r" if seg.extra.get("satir") else "")
    return ('<div class="tw"><table class="' + tcls + '"><thead><tr>' + th + '</tr></thead><tbody>' + "".join(body) +
            '</tbody></table></div>')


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
                inner = e(r["sku"]) if r.get("sku") else '<i class="sq"></i>'
                tds += ('<td class="mc"' + ku.dv(fam.ctx.varyant(r), r) + du(fam, r) + '><a class="r" href="' + e(web_link(fam.href(r))) + '"' + NEW + ' aria-label="' +
                        e(v + ", " + " ".join(k) + (" · " + r["sku"] if r.get("sku") else "")) + '">' + inner + '</a></td>')
        body.append(('<tr class="z">' if len(body) % 2 == 1 else '<tr>') + tds + '</tr>')
    return ('<div class="tw"><table class="lt mx' + (" mx--p" if photos else "") + '">' + thead + '<tbody>' + "".join(body) +
            '</tbody></table></div>')


def single_html(fam):
    r = fam.rows[0]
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
        if seg.kind == "matrix":
            parts.append(pre + matrix_html(fam, seg))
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


def bant_adi(n):
    return BT.BANT[n]["etiket"]


def marka_baglantisi(ad):
    """Ana sayfadaki marka adı: canlı liste görünümünde o markanın süzülmüş listesine (#/f/m=…) bağlanır."""
    k = _BAG["m"].get(ad)
    if not k:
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
    head = ('<header class="tu' + (" tu--f" if fot else "") + '" id="' + tid + '"><div class="tu-t"><h2>' + e(sec["ad"]) + '</h2><p class="tu-s">' +
            num_tr(n_urun) + ' ürün · ' + num_tr(n_satir) + ' kalem</p><p class="tu-m">' + ('Marka: ' if not cok else "") +
            e(" · ".join(markalar)) + '</p></div>' + fot + '</header>')
    body = []
    for g in gruplar:
        gid = ku.marka_kimligi(sec, g)
        fams = [f for l in g.get("yapraklar") or [] for f in fams_by_leaf.get(id(l), [])]
        n = len({r.get("handle") for f in fams for r in f.rows})
        # sahip (4 Aralık, "kenar çubuğu"): solda bandın vurgu renginde çubuk, ad, altında "Tür · N ürün"
        bas = '<span class="lhk-a">' + e(g["ad"]) + '</span><span class="lhk-m">' + e(sec["ad"]) + ' · ' + num_tr(n) + ' ürün</span>'
        body.append('<section class="lf" aria-labelledby="' + gid + '"><h3 id="' + gid + '" class="lh' + (" lh--k") +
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


def _parcalar(yapi, urunler, fiyat=False, urun_kimlikleri=None):
    """Ana sayfa ve bant parçaları, arama ve süzgeç dizini. fiyat=True: fiyatlı düzen (katalog_uret.fiyatli)."""
    with _KILIT, ku.uretim_baglami(fiyat):
        try:
            ctx, secs, fam_list, fams_by_leaf, brands = _hazirla(yapi, urunler, urun_kimlikleri)
            _BAG["ctx"] = ctx
            _BAG["renk"] = ku.bolum_renkleri(secs)
            try:
                suz, _BAG["u"], _BAG["m"] = filter_index(secs, fam_list, ctx, brands)
            except Exception:
                suz, _BAG["u"], _BAG["m"] = dict(SUZ_BOS), {}, {}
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
            return ana, bantlar, idx, suz
        finally:
            _BAG["ctx"], _BAG["renk"], _BAG["u"], _BAG["m"] = None, {}, {}, {}


def liste_css(fiyat=False):
    """Liste görünümünün CSS'i: taban + v3 ekleri + renk değişkenleri (+ fiyatlı düzende fiyat yerleri)."""
    c = CSS.strip() + "\n" + ATMOSFER_CSS.strip() + "\n" + ku.renk_css(":root")
    # fiyatlı düzen: sepet düğmesinin rengi okunkiyle aynı (katalog_uret.sepet_ok_kurallari)
    return c + ((WEB_FIYAT_CSS + ku.sepet_ok_kurallari(c)) if fiyat else "")


def site_uret(yapi, urunler, *, fiyat=False, urun_kimlikleri=None):
    """Liste görünümünün parçaları. Saf işlev: dosya yazmaz, ağ kullanmaz, istisna fırlatmaz.
    döner: {"ana": html, "bant-1": html, …, "arama": json metni, "suz": json metni (süzgeç dizini), "css": metin, "iletisim": html}
    fiyat=True: fiyatlı düzen (satırlı tablolarda boş fiyat sütunu, tek ürün satırında fiyat yeri, matris yok; fiyat içermez).
    urun_kimlikleri: Shopify ürün kimlikleri (data-v ürün kimliği taşımasın)."""
    try:
        ana, bantlar, idx, suz = _parcalar(yapi, urunler, fiyat, urun_kimlikleri)
        out = {"ana": ana}
        for no, h in bantlar.items():
            out["bant-%d" % no] = h
        out["arama"] = json.dumps(idx, ensure_ascii=False, separators=(",", ":"))
        out["suz"] = json.dumps(suz, ensure_ascii=False, separators=(",", ":"))
        out["css"] = ku.font_css(ku.CANLI_FONT) + liste_css(fiyat)
        out["iletisim"] = iletisim_html()
        return out
    except Exception:
        return {"ana": "", "arama": json.dumps({"s": [], "f": [], "r": []}), "suz": json.dumps(SUZ_BOS), "css": liste_css(fiyat),
                "iletisim": ""}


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
.sr-e{display:block;width:100%;margin:0;padding:10px 14px 12px;font:400 13px var(--fb);color:var(--s);text-align:left;background:#fff;border:0;border-top:1px solid var(--l)}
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
.lh.vh+.fm{margin-top:0}
.fm{position:relative;border-top:2px solid var(--cizgi,var(--bolum));padding-top:9px;margin-top:28px}
.lh+.fm{margin-top:0}
.fm.hit::before{content:"";position:absolute;left:-12px;top:-2px;bottom:0;width:4px;background:var(--y)}
.fh{display:flex;justify-content:space-between;align-items:baseline;gap:6px 16px;flex-wrap:wrap}
.fh h3{font-size:19px;line-height:1.2;min-width:0;overflow-wrap:anywhere}
.fh h3 a{text-decoration:none}
.fh h3 a i{font-style:normal;font-family:var(--fb);font-weight:500;color:var(--s);font-size:15px}
.fh-r{display:flex;align-items:baseline;gap:16px;flex-wrap:wrap}
.fh--c+.tw{margin-top:8px}
.br{font:600 11px var(--fb);letter-spacing:.14em;text-transform:uppercase;color:var(--aksan,var(--bolum-yazi));white-space:nowrap}
.fb{display:flex;flex-direction:column;align-items:flex-start;gap:8px;margin-top:6px}
.ftx{min-width:0;max-width:72ch}
.fd{font-size:15px;line-height:1.45}
.pr{font-size:13px;line-height:1.7;margin-top:2px}
.pr span{display:inline-block;margin-right:10px;padding-right:10px;border-right:1px solid var(--m)}
.pr span:last-child{border-right:0;margin-right:0;padding-right:0}
.pr i{font-style:normal;color:var(--s)}
.pr b{font-weight:600}
.tt{font:600 15px var(--fh);letter-spacing:-.01em;padding:16px 0 5px;border-bottom:1.5px solid var(--cizgi,var(--bolum))}
.tt{border-bottom:0;padding-bottom:0}
.vi{width:64px;height:64px;object-fit:contain}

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
.l2{display:grid;grid-template-columns:minmax(0,1fr);column-gap:28px;font-size:14px;font-stretch:87%}
.l2 li{border-bottom:1px solid var(--l)}
.l2 a{display:flex;align-items:center;gap:10px;padding:7px 0;text-decoration:none;min-height:34px}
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
  .l2{grid-template-columns:repeat(2,minmax(0,1fr))}
  .fl{grid-template-columns:repeat(2,minmax(0,1fr))}
  .fb{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:start;column-gap:24px}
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
ATMOSFER_CSS = r"""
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
"""
