import json, html, sys

IMG = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
TPL = sys.argv[3]
S = "https://alacamdagitim.com"
MARK = '<svg class="mk" viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="9" fill="#fec61f"/><path d="M10 34 22.4 13h3.2L38 34h-6.8l-7.2-12.9L16.8 34z" fill="#171717"/><path d="M21 31h6l1.8 3h-9.6z" fill="#171717"/></svg>'

def u(path, medium="pdf"):
    sep = "&" if "?" in path else "?"
    return f"{S}{path}{sep}utm_source=katalog&utm_medium={medium}"

def e(x):
    return html.escape(str(x))

EX = lambda s: ("ex", s)

def val(v):
    if isinstance(v, tuple) and v[0] == "ex":
        return f'<i class="ex">{e(v[1])}</i>'
    if isinstance(v, tuple) and v[0] == "pk":
        return "".join(f'<span class="pk">{val(a)}<small>{b}</small></span>' for a, b in v[1])
    if isinstance(v, tuple) and v[0] == "code":
        return f'<span class="cd">{e(v[1])}</span>'
    if isinstance(v, tuple) and v[0] == "nm":
        return f'<b class="nm">{e(v[1])}</b><span class="sb">{v[2]}</span>'
    return e(v)

def thumb(k):
    return f'<span class="tile"><img src="{IMG[k]}" alt=""></span>'

def table(cols, rows, cls=""):
    h = "".join(f'<th class="{c}">{l}</th>' for l, c in cols) + '<th class="go"></th>'
    body = []
    for r in rows:
        *data, link = r
        tds = []
        for (l, c), v in zip(cols, data):
            if c == "th":
                tds.append(f'<td class="th">{thumb(v)}</td>')
            else:
                tds.append(f'<td class="{c}">{val(v)}</td>')
        tds.append(f'<td class="go"><a href="{u(link)}" aria-label="Mağazada gör">↗</a></td>')
        body.append("<tr>" + "".join(tds) + "</tr>")
    return f'<table class="t {cls}"><thead><tr>{h}</tr></thead><tbody>{"".join(body)}</tbody></table>'

def qr(path, label="Mağazada gör"):
    return f'<div class="qrw"><div class="qr-code" data-qr="{e(u(path, "qr"))}"></div><span class="gopill">{label} ↗</span></div>'

def gh(brand, title, desc, img, chips, qpath):
    ch = "".join(f'<span class="chip">{c}</span>' for c in chips)
    return f'''<div class="gh"><div class="gh-img"><img src="{IMG[img]}" alt=""></div>
<div class="gh-txt"><span class="eb">{brand}</span><h3>{title}</h3><p>{desc}</p><div class="chips">{ch}</div></div>{qr(qpath)}</div>'''

LOGO = IMG["logo"]

def top(cat, sub, n):
    return f'<div class="tb"><img class="tb-logo" src="{LOGO}" alt="Alaçam Dağıtım"><div class="crumb"><b>{cat}</b><span>{sub}</span></div><span class="pno">{n}</span></div>'

def tab(label):
    return f'<div class="tab"><span>{label}</span></div>'

def foot():
    return '<div class="rf"><span>alacamdagitim.com</span><span>Güncel fiyat ve stok için ürünü mağazada açın · ↗ işaretine tıklayın ya da QR kodu okutun</span></div>'

PK = lambda *a: ("pk", list(a))
CD = lambda s: ("code", s)

# ---------------- PAGE A : Liste ----------------
A_cols = [("", "th"), ("Stok kodu", "code"), ("Ürün", "name"), ("Hacim", "num"), ("Paket / koli", "pkc"), ("Koli ebatı (cm)", "num"), ("Koli kg", "num")]
kb = [
    ("kb_b04", EX("KB-B04"), "Beyaz · 4 oz", "120 ml", PK(("50", "paket"), (EX("2.000"), "koli")), EX("46 × 38 × 40"), EX("6,1"), "/products/arnes-4-oz-beyaz-karton-bardak"),
    ("kb_b07", EX("KB-B07"), "Beyaz · 7 oz", "200 ml", PK(("50", "paket"), (EX("1.000"), "koli")), EX("50 × 41 × 44"), EX("6,8"), "/products/7-oz-beyaz-karton-bardak"),
    ("kb_b09", EX("KB-B09"), "Beyaz · 9 oz", "270 ml", PK(("50", "paket"), ("500", "koli")), EX("42 × 34 × 46"), EX("4,9"), "/products/karton-bardak-beyaz-9-oz-50-adet"),
    ("kb_b12", EX("KB-B12"), "Beyaz · 12 oz", "350 ml", PK(("50", "paket"), (EX("500"), "koli")), EX("46 × 37 × 52"), EX("6,2"), "/products/karton-bardak-12-oz-50-adet"),
    ("kb_b14", EX("KB-B14"), "Beyaz · 14 oz", "400 ml", PK(("50", "paket"), (EX("500"), "koli")), EX("47 × 38 × 55"), EX("6,9"), "/products/14-oz-beyaz-karton-bardak"),
    ("kb_b16", EX("KB-B16"), "Beyaz · 16 oz", "480 ml", PK(("50", "paket"), (EX("500"), "koli")), EX("47 × 38 × 60"), EX("7,4"), "/products/arnes-16-oz-beyaz-karton-bardak-sicak-icecek"),
    ("kb_k04", EX("KB-K04"), "Kraft · 4 oz", "120 ml", PK(("50", "paket"), (EX("2.000"), "koli")), EX("46 × 38 × 40"), EX("6,1"), "/products/arnes-4-oz-kraft-karton-bardak"),
    ("kb_k08", EX("KB-K08"), "Kraft · 8 oz", "230 ml", PK(("50", "paket"), (EX("1.000"), "koli")), EX("50 × 41 × 46"), EX("7,0"), "/products/arnes-8-oz-kraft-karton-bardak"),
    ("kb_k14", EX("KB-K14"), "Kraft · 14 oz", "400 ml", PK(("50", "paket"), (EX("500"), "koli")), EX("47 × 38 × 55"), EX("6,9"), "/products/arnes-14-oz-kraft-karton-bardak"),
]
kb_rows = [(i, CD(c[1]) if not isinstance(c, tuple) else c, n, h, p, k, w, l) for i, c, n, h, p, k, w, l in kb]
C_cols = [("", "th"), ("Stok kodu", "code"), ("Tabak çapı", "name"), ("Yük. mm", "num"), ("Maks. çap mm", "num"), ("Ağırlık g", "num"), ("Koli içi", "num"), ("Koli ebatı (cm)", "num")]
kp = "/products/rubikap-polikarbonat-tabak-kapagi-16-17-cm-32-cm"
kp_rows = [
    ("c17", CD("C.17-PC001"), "16/17 cm", "63", "172", "109", "100", "18 × 40 × 21", kp),
    ("c24", CD("C.24-PC001"), "24 cm", "68", "243", "212", "25", "40 × 30 × 36", kp),
    ("c26", CD("C.26-PC001"), "26 cm", "72", "258", "220", "25", "40 × 30 × 36", kp),
    ("c27", CD("C.27-PC001"), "27 cm", "64", "277", "230", "25", "40 × 30 × 36", kp),
    ("c28", CD("C.28-PC001"), "28 cm", "70", "282", "280", "25", "40 × 30 × 36", kp),
    ("c29", CD("C.29-PC001"), "29 cm", "64", "286", "223", "25", "40 × 30 × 36", kp),
    ("c30", CD("C.30-PC001"), "27/30 cm", "70", "304", "330", "25", "40 × 30 × 36", kp),
    ("c31", CD("C.31-PC001"), "28/31 cm", "75", "314", "334", "25", "41 × 41 × 36", kp),
    ("c32", CD("C.32-PC001"), "32 cm", "78", "323", "418", "25", "41 × 41 × 36", kp),
]
pageA = f'''<div class="sheet" style="--cat:#2F5BD3"><div class="pg">
{top("Bardak &amp; Kapaklar", "Karton bardaklar · Tabak kapakları", 24)}
{tab("BARDAK &amp; KAPAKLAR")}
<section class="g">{gh("Arnes", "Karton bardak, tek katlı", "Sıcak ve soğuk içecek için PE kaplı, baskısız karton bardak.", "kb_b09",
   ["Beyaz ve kraft", "Ø80 / Ø90 kapak uyumlu", "Etikete uygun"], "/search?q=karton+bardak")}
{table(A_cols, kb_rows)}</section>
<section class="g">{gh("Rubikap", "Polikarbonat tabak kapağı", "Büfe ve paket serviste tabağı kapatan şeffaf kapak; 9 çap.", "c26",
   ["Polikarbonat · Tritan · SAN", "Şeffaf", "16–32 cm"], kp)}
{table(C_cols, kp_rows)}</section>
{foot()}
</div></div>'''

# ---------------- PAGE B : Vitrin satırı ----------------
B_cols = [("", "th"), ("Ürün", "name2"), ("Stok kodu", "code"), ("Hacim", "num"), ("Koli içi", "num"), ("Barkod", "num")]
dv = [
    ("dv_kar", "Caramel", "Karamel", "9556592513578", "davinci-gourmet-caramel-karamel-surubu-750-ml"),
    ("dv_fin", "Hazelnut", "Fındık", "9556592513585", "davinci-gourmet-hazelnut-findik-surubu-750-ml"),
    ("dv_cik", "Chocolate", "Çikolata", "9556592121971", "davinci-gourmet-chocolate-cikolata-surubu-750-ml"),
    ("dv_hin", "Coconut", "Hindistan cevizi", "9556592166811", "davinci-gourmet-coconut-hindistan-cevizi-surubu-750-ml"),
    ("dv_muz", "Banana Cream", "Muz kreması", "9556592849547", "davinci-gourmet-banana-cream-muz-kremasi-surubu-750-ml"),
    ("dv_cil", "European Strawberry", "Avrupa çileği", "9556592529128", "davinci-gourmet-european-strawberry-avrupa-cilegi-surubu-750-ml"),
    ("dv_ahu", "Raspberry Rhapsody", "Ahududu rapsodisi", "9556592529241", "davinci-gourmet-ahududu-rapsodisi-surubu-750-ml"),
    ("dv_nar", "Grenadine Pomegranate", "Grenadin nar", "9556592513165", "davinci-gourmet-grenadine-pomegranate-grenadin-nar-surubu-750-ml"),
    ("dv_lic", "Fragrant Lychee", "Kokulu liçi", "9556592710120", "davinci-gourmet-fragrant-lychee-kokulu-lici-surubu-750-ml"),
    ("dv_lav", "Lavender", "Lavanta", "9556592065176", "davinci-gourmet-lavender-lavanta-surubu-750-ml"),
]
B_rows = [(i, ("nm", en, f"{tr} aromalı şurup"), EX("DV-" + bc[-4:]), "750 ml", EX("12"), bc, "/products/" + h) for i, en, tr, bc, h in dv]
S_cols = [("", "th"), ("Stok kodu", "code"), ("Ürün", "name"), ("Hacim", "num"), ("Koli içi", "num"), ("Barkod", "num")]
ds = [
    ("ds_kar", "Caramel · karamel sos", "9556592584608", "davinci-gourmet-caramel-karamel-sosu-2-l"),
    ("ds_tuz", "Salted Caramel · tuzlu karamel sos", "9556592584905", "davinci-gourmet-salted-caramel-tuzlu-karamel-sosu-2-l"),
    ("ds_cik", "Chocolate · çikolata sos", "9556592513530", "davinci-gourmet-chocolate-cikolata-sosu-2-l"),
    ("ds_bcik", "White Chocolate · beyaz çikolata sos", "9556592584899", "davinci-gourmet-white-chocolate-beyaz-cikolata-sosu-2-l"),
    ("ds_but", "Butterscotch sos", "9556592513516", "davinci-gourmet-butterscotch-sosu-2-l"),
    ("ds_che", "Cheesecake sos", "9556592849554", "davinci-gourmet-cheesecake-sosu-2-l"),
]
S_rows = [(i, EX("DVS-" + bc[-4:]), n, "2 lt", EX("6"), bc, "/products/" + h) for i, n, bc, h in ds]
pageB = f'''<div class="sheet" style="--cat:#C2334D"><div class="pg">
{top("Şurup &amp; Soslar", "DaVinci Gourmet · şurup ve soslar", 57)}
{tab("ŞURUP &amp; SOSLAR")}
<section class="g">{gh("DaVinci Gourmet", "Aromalı şuruplar, 750 ml", "Kahve, frappe, kokteyl ve limonata için; 36 aroma.", "dv_kar",
   ["750 ml PET şişe", "Pompa ile dozlanır", "36 aroma"], "/search?q=davinci+gourmet")}
{table(B_cols, B_rows, "t--lg")}</section>
<section class="g"><div class="gh gh--slim"><div class="gh-txt"><span class="eb">DaVinci Gourmet</span><h3>Dekor ve topping soslar, 2 lt</h3></div>{qr("/search?q=davinci+sos")}</div>
{table(S_cols, S_rows)}</section>
{foot()}
</div></div>'''

# ---------------- PAGE C : Teknik föy ----------------
kz_cols = [("Stok kodu", "code"), ("Kapasite", "num"), ("Demlik", "num"), ("Ebat G × D × Y mm", "num"), ("Ağırlık", "num"), ("Güç", "num"), ("Su girişi", "txt"), ("Sigorta", "num")]
kzp = "/products/eko-bakir-cay-kazani-pleytli"
kz_rows = [
    (CD("EBE1-P"), "14 lt", "1", "500 × 320 × 400", "6 kg", "1,5 + 1 kW", "R 3/8″", "32 A", kzp),
    (CD("EBE2-P"), "24 lt", "2", "600 × 360 × 500", "9 kg", "2 + 1 kW", "R 3/8″", "32 A", kzp),
    (CD("EBE3-P"), "34 lt", "3", "740 × 360 × 500", "11 kg", "2,5 + 1 kW", "R 3/8″", "32 A", kzp),
]
amb_cols = [("Stok kodu", "code"), ("Ambalaj", "txt"), ("Koli U × G × Y cm", "num"), ("Brüt", "num"), ("Hacim m³", "num"), ("Palet içi", "num"), ("Koli barkodu", "num")]
amb_rows = [
    (CD("EBE1-P"), "Tekli koli", EX("54 × 36 × 46"), EX("7,8 kg"), EX("0,089"), EX("24"), EX("869 …"), kzp),
    (CD("EBE2-P"), "Tekli koli", EX("64 × 40 × 56"), EX("11,2 kg"), EX("0,143"), EX("16"), EX("869 …"), kzp),
    (CD("EBE3-P"), "Tekli koli", EX("78 × 40 × 56"), EX("13,5 kg"), EX("0,175"), EX("12"), EX("869 …"), kzp),
]
pp_cols = [("Stok kodu", "code"), ("Kapasite", "num"), ("Demlik", "num"), ("Ebat G × D × Y mm", "num"), ("Ağırlık", "num"), ("Elektrik", "num"), ("Gaz", "num"), ("Sigorta", "num")]
ppp = "/products/bakir-pro-plus-hibrit-smart-cay-makinesi"
pp_rows = [
    (CD("APPO-S2"), "20 lt", "2", "570 × 550 × 600", "25 kg", "2,5 kW", "2,94 kW", "32 A", ppp),
    (CD("APPO-S3"), "30 lt", "3", "730 × 550 × 600", "30 kg", "2,5 kW", "5,43 kW", "32 A", ppp),
    (CD("APPO-S4"), "40 lt", "4", "880 × 550 × 600", "36 kg", "2,5 kW", "5,8 kW", "32 A", ppp),
    (CD("APPO-S5"), "50 lt", "5", "1030 × 550 × 600", "42 kg", "2 × 2,5 kW", "8,56 kW", "32 A", ppp),
    (CD("APPO-S6"), "60 lt", "6", "1180 × 550 × 600", "50 kg", "2 × 2,5 kW", "8,92 kW", "32 A", ppp),
]
pageC = f'''<div class="sheet" style="--cat:#3F4A59"><div class="pg">
{top("Ekipman &amp; Makineler", "Çay kazanları ve çay makineleri", 112)}
{tab("EKİPMAN")}
<section class="g">
<div class="feat"><div class="feat-img"><img src="{IMG['kazan']}" alt=""></div>
<div class="feat-txt"><span class="eb">Anka</span><h3 class="big">Eko bakır çay kazanı, pleytli</h3>
<p>Elektrikli, pleyt ısıtıcılı; akıllı su sistemi ve paslanmaz çelik su haznesi. Çift cidarlı gövde enerji tasarrufu sağlar.</p>
<div class="stats"><div><b>14–34</b><span>litre</span></div><div><b>1–3</b><span>demlik</span></div><div><b>32 A</b><span>sigorta</span></div></div>
<div class="feat-foot"><div class="chips"><span class="chip">Isı kontrolü</span><span class="chip">Otomatik su</span><span class="chip">Demlik dahil değil</span></div>{qr(kzp)}</div></div></div>
<h4 class="sub">Teknik özellikler</h4>
{table(kz_cols, kz_rows, "t--tech")}
<h4 class="sub sub--amb">Ambalaj ve lojistik</h4>
<div class="amb">{table(amb_cols, amb_rows, "t--tech")}</div>
</section>
<section class="g">{gh("Anka", "Bakır Pro Plus hibrit çay makinesi", "Gaz ve elektrikle çalışır; su 100 °C'de ısıtmayı keser. Demlikler dahil.", "pro_plus",
   ["Aqua Guard filtre", "Dijital zaman programı", "Gaz emniyeti"], ppp)}
{table(pp_cols, pp_rows, "t--tech")}</section>
{foot()}
</div></div>'''

# ---------------- COVER ----------------
cover_tiles = "".join(f'<span class="ct"><img src="{IMG[k]}" alt=""></span>' for k in ["kb_k08", "dv_kar", "kazan", "c26", "ek25", "ds_cik"])
cover = f'''<div class="sheet sheet--cover"><div class="pg pg--cover">
<div class="cv-top"><img class="cv-logo" src="{IMG['logo']}" alt="Alaçam Dağıtım"><span class="cv-yr">2027</span></div>
<h2 class="cv-h">Toptan<br>ürün<br>kataloğu</h2>
<div class="cv-grid">{cover_tiles}</div>
<div class="cv-bot"><div><b>1.325 ürün · 30 marka · 8 bölüm</b><span>Horeca, kafe ve paketleme ürünleri</span></div>
<div class="qrw qrw--cv"><div class="qr-code" data-qr="{e(u('/', 'qr'))}"></div><span class="gopill gopill--ink">alacamdagitim.com ↗</span></div></div>
</div></div>'''

# ---------------- SECTION OPENER ----------------
subs = [("Karton bardaklar", 24), ("PET ve plastik bardaklar", 31), ("Polikarbonat bardaklar", 38), ("Kokteyl ve shot bardakları", 44), ("Kapaklar", 48), ("Pipet ve karıştırıcılar", 58), ("Bardak taşıyıcı ve tutacaklar", 62)]
sub_html = "".join(f'<li><span>{a}</span><i></i><b>{b}</b></li>' for a, b in subs)
op_tiles = "".join(f'<span class="ot"><img src="{IMG[k]}" alt=""></span>' for k in ["kb_b12", "ek35", "c30"])
opener = f'''<div class="sheet sheet--open" style="--cat:#2F5BD3"><div class="pg pg--open">
<div class="op-top"><span>Bölüm</span><span>alacamdagitim.com</span></div>
<span class="op-n">01</span>
<h2 class="op-h">Bardak &amp;<br>kapaklar</h2>
<p class="op-p">Karton, PET, plastik ve polikarbonat bardaklar; uyumlu kapaklar, pipetler ve taşıyıcılar. 192 ürün, 441 satır.</p>
<ul class="op-list">{sub_html}</ul>
<div class="op-tiles">{op_tiles}</div>
</div></div>'''

t = open(TPL).read()
for k, v in {"{{PAGE_A}}": pageA, "{{PAGE_B}}": pageB, "{{PAGE_C}}": pageC, "{{COVER}}": cover, "{{OPENER}}": opener, "{{LOGO}}": IMG["logo"]}.items():
    t = t.replace(k, v)
open(OUT, "w").write(t)
print("ok", len(t))
