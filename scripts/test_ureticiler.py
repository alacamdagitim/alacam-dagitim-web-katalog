#!/usr/bin/env python3
"""Sayfa üreticilerinin dayanıklılık sınaması.

Çalıştırma (proje kökünden):
    python3 -I scripts/test_ureticiler.py

katalog_uret.kitap_uret ve web_uret.site_uret gerçek yapıyla (veri/yedek/urunler.json -> yapi_kur), değişmiş Shopify
verisinden kurulan yapılarla (yeni / kaybolan tür, 150 tür, 400 satırlı tür, türü ya da markası boş ürün) ve bozulmuş
yapılarla çağrılır. Beklenen: hiçbir durumda istisna yok, sayfa sayısı geçerli (kapak + içindekiler + her harf bandı için
açılış + marka dizini + sipariş sayfası en az), her A4 sayfa sözleşmedeki kabı taşır, içindekiler bütün türleri ve marka
dizini bütün tür × marka çiftlerini sayfa numarasıyla verir, hiçbir satır kaybolmaz, dosya yazılmaz.
Dokuz tasarım teması (atmosfer, secki, satir, urunkarti, yatay, canli, klasik, vitrin, gorsel) gerçek ve değiştirilmiş veriyle, Seçki ayrıca her kapak (sade, serit,
kartlar) × her palet (sakin, gecis, marka, canli) ile aynı kontrollerden geçer. Ayrıca: üretilen
HTML/CSS/JS ile site/ altındaki statik dosyalarda ok karakteri (U+2190–U+21FF, U+2B00–U+2BFF; telefonlarda emoji olur) yoktur,
kalabalık aileler (SATIR_ESIK ve üstü) satır olarak çizilir, iletişim bilgileri kapakta, her içerik sayfasının altında, bant
açılışlarında ve sipariş sayfasındadır. Atmosfer v2: kart yok, dar kolon kuralı (her dar aile 110 mm'ye kesilmeden sığar, blokları dar
çizilir, şartnamedeki örnekler), vurgu paneli yerleşimi (dar bölgenin içinde, bölgede en çok iki panel), her ürün bir kez öne çıkar
(kapak ve kenar görseli hariç), aynı veriyle iki üretim bayt bayt aynı.
    python3 -I scripts/test_ureticiler.py --tarayici    her tema × (gerçek, değiştirilmiş veri) headless Chrome'da: 0 taşma
Python 3.9, yalnızca standart kütüphane.
"""
import html as html_mod
import copy
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import bant as BT           # noqa: E402
import katalog_uret as ku   # noqa: E402
import web_uret as wu       # noqa: E402
import yapi_kur             # noqa: E402


def _chrome_bul():
    """Chrome yolu: CHROME ortam değişkeni > katalog_uret.CHROME (macOS) > PATH'te google-chrome / chromium (Linux, CI)."""
    import shutil
    for aday in (os.environ.get("CHROME"), ku.CHROME):
        if aday and Path(aday).exists():
            return aday
    for ad in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        yol = shutil.which(ad)
        if yol:
            return yol
    return ku.CHROME


ku.CHROME = _chrome_bul()
# Linux koşucusunda (Ubuntu 24.04) kullanıcı ad alanı kısıtı Chrome'un kum havuzunu açtırmaz (pdf_uret.mjs ile aynı)
CHROME_EK = ["--no-sandbox"] if (os.environ.get("CI") or sys.platform.startswith("linux")) else []

URUNLER = json.loads((ROOT / "veri" / "yedek" / "urunler.json").read_text(encoding="utf-8"))["urunler"]
YAPI = yapi_kur.yapi_kur(URUNLER)

SAYFA_RE = re.compile(r'<section class="sayfa[^"]*" id="s(\d+)" data-no="(\d+)" data-bolum="([^"]*)"(?: data-bant="(\d)")? '
                      r'style="--bolum:(#[0-9A-Fa-f]{6})')


def ilk_aile(y):
    for s in y["bolumler"]:
        for g in s.get("gruplar") or []:
            for l in g.get("yapraklar") or []:
                for f in l.get("aileler") or []:
                    return f
    return None


def aileler(y):
    for s in y.get("bolumler") or []:
        for g in s.get("gruplar") or []:
            for l in g.get("yapraklar") or []:
                for f in l.get("aileler") or []:
                    yield f


def mut(fn):
    y = copy.deepcopy(YAPI)
    fn(y)
    return y


def urun_vakasi(fn):
    """Shopify verisi değişince: ürünler değiştirilir, yapı yapi_kur ile yeniden kurulur. -> (yapı, ürünler)"""
    ur = copy.deepcopy(URUNLER)
    ur = fn(ur) or ur
    return yapi_kur.yapi_kur(ur), ur


def u_yeni_tur(ur):
    ur[3]["type"] = "Zeytinyağı"
    ur[4]["type"] = "Ayran"


def u_tur_kayboldu(ur):
    return [p for p in ur if p.get("type") != "Şurup"]


def u_tur_yeniden(ur):
    for p in ur:
        if p.get("type") == "Kapak":
            p["type"] = "Bardak Kapağı"


def u_bos_tur_marka(ur):
    for p in ur[:40]:
        p["type"] = ""
    for p in ur[40:80]:
        p["brand"] = ""


def u_150_tur(ur):
    harf = "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ0Q"
    for i, p in enumerate(ur):
        p["type"] = "%s tür %03d" % (harf[(i % 150) % len(harf)], i % 150)


def u_400_satir_tur(ur):
    base = next(p for p in ur if len(p.get("rows") or []) == 1)
    for i in range(400):
        q = copy.deepcopy(base)
        q["handle"] = "dev-tur-%03d" % i
        q["title"] = "Dev ürün %d, %d ml" % (i, 100 + 50 * (i % 4))
        q["type"], q["brand"] = "Dev Tür", "Marka %d" % (i % 3)
        q["rows"] = [dict(q["rows"][0], id="dev-%d" % i, sku="DEV%03d" % i)]
        ur.append(q)
    p = next(p for p in ur if len(p.get("rows") or []) >= 2)     # bir ürün de 400 varyantlı
    p["rows"] = [dict(p["rows"][0], id="var-%d" % i, traits="Çeşit %d" % i, sku="V%04d" % i) for i in range(400)]


def m_bos_bolum(y):
    y["bolumler"].insert(1, {"no": "09", "ad": "Boş bölüm", "gruplar": []})
    y["bolumler"].append({"no": "10", "ad": "Gruplu ama boş", "gruplar": [{"ad": "G", "yapraklar": [{"ad": "Y", "aileler": []}]}]})


def m_satirsiz_aile(y):
    f = ilk_aile(y)
    f["satirlar"] = []
    f["alt_gruplar"] = []


def m_etiketsiz_satir(y):
    for f in aileler(y):
        for r in ku.rows_of(f)[:2]:
            r.pop("etiket", None)
            r["alt_etiket"] = None


def m_400_satir(y):
    f = ilk_aile(y)
    base = (f.get("satirlar") or ku.rows_of(f))[0]
    f["alt_gruplar"] = []
    f["satirlar"] = [dict(base, id="t%d" % i, etiket="Satır %d" % i, sku="SK%04d" % i) for i in range(400)]
    f["sablon"] = "liste"
    # ikinci bir 400 satırlı vitrin ailesi
    g = list(aileler(y))[5]
    b2 = ku.rows_of(g)[0]
    g["alt_gruplar"] = []
    g["satirlar"] = [dict(b2, id="v%d" % i, etiket="Vitrin %d" % i) for i in range(400)]
    g["sablon"] = "vitrin"


def m_bilinmeyen_sablon(y):
    for k, f in enumerate(aileler(y)):
        if k % 7 == 0:
            f["sablon"] = "yeni-sablon-%d" % k


def m_eksen_yok(y):
    for f in aileler(y):
        f.pop("eksenler", None)
        for sg in f.get("alt_gruplar") or []:
            sg.pop("eksenler", None)
        for r in ku.rows_of(f):
            r["eksen"] = ["x"] * 3      # eksen sayısı uyuşmaz


def m_none_alanlar(y):
    y["bolumler"][0]["ad"] = None
    y["bolumler"][1]["no"] = None
    y["bolumler"][2]["gruplar"][0]["ad"] = None
    y["bolumler"][2]["gruplar"][0]["yapraklar"][0]["ad"] = None
    for k, f in enumerate(aileler(y)):
        if k % 3 == 0:
            for key in ("baslik", "marka", "sablon", "gorsel", "aciklama", "ozellikler", "tablo_sutunlari", "alt_gruplar", "id"):
                f[key] = None
        if k % 3 == 1:
            for r in ku.rows_of(f):
                for key in ("url", "image", "sku", "barcode", "packSize", "caseSize", "teknik", "handle", "id"):
                    r[key] = None


def m_cok_uzun_metin(y):
    uzun = "Çok uzun bir başlık " * 60
    for k, f in enumerate(aileler(y)):
        if k % 5 == 0:
            f["baslik"] = uzun
            f["aciklama"] = uzun * 3
            f["ozellikler"] = [{"etiket": uzun, "deger": uzun}]
            for r in ku.rows_of(f):
                r["etiket"] = uzun
                r["teknik"] = {"Ölçü": uzun}
    y["bolumler"][0]["ad"] = uzun


def m_yeni_bolumler(y):
    for i in range(11, 16):
        s = copy.deepcopy(y["bolumler"][1])
        s["no"] = str(i)
        s["ad"] = "Yeni bölüm %d" % i
        for f in aileler({"bolumler": [s]}):
            f["id"] = (f.get("id") or "") + "-k%d" % i
        y["bolumler"].append(s)


def m_tur_bozuk(y):
    y["bolumler"][0]["gruplar"].append("bu bir grup değil")
    y["bolumler"][0]["gruplar"][0]["yapraklar"].append(None)
    f = ilk_aile(y)
    f["satirlar"] = (f.get("satirlar") or []) + [None, 42, "x"]
    f["ozellikler"] = "yanlış tür"
    f["tablo_sutunlari"] = {"a": 1}
    y["bolumler"].append(7)


def m_yinelenen(y):
    f = ilk_aile(y)
    for s in y["bolumler"][:2]:
        s["gruplar"][0]["yapraklar"][0]["aileler"].append(copy.deepcopy(f))
    y["bolumler"].append(copy.deepcopy(y["bolumler"][1]))      # aynı bölüm no iki kez


def m_matris_yinelenen_hucre(y):
    for f in aileler(y):
        for sg in [f] + list(f.get("alt_gruplar") or []):
            rs = sg.get("satirlar") or []
            if len(rs) >= 12 and len(sg.get("eksenler") or []) >= 2:
                rs.append(copy.deepcopy(rs[0]))
                rs[-1]["id"] = "kopya"
                rs[1]["eksen"] = ["olmayan-değer"] * len(rs[1].get("eksen") or [])


VAKALAR = [
    ("gerçek yapı", lambda: copy.deepcopy(YAPI), URUNLER),
    ("yeni tür", lambda: urun_vakasi(u_yeni_tur), None),
    ("tür kayboldu", lambda: urun_vakasi(u_tur_kayboldu), None),
    ("tür yeniden adlandırıldı", lambda: urun_vakasi(u_tur_yeniden), None),
    ("türü/markası boş ürün", lambda: urun_vakasi(u_bos_tur_marka), None),
    ("150 tür", lambda: urun_vakasi(u_150_tur), None),
    ("400 satırlı tür", lambda: urun_vakasi(u_400_satir_tur), None),
    ("boş bölüm", lambda: mut(m_bos_bolum), URUNLER),
    ("satırsız aile", lambda: mut(m_satirsiz_aile), URUNLER),
    ("etiketsiz satır", lambda: mut(m_etiketsiz_satir), URUNLER),
    ("400 satırlı aile", lambda: mut(m_400_satir), URUNLER),
    ("bilinmeyen şablon", lambda: mut(m_bilinmeyen_sablon), URUNLER),
    ("eksenler yok", lambda: mut(m_eksen_yok), URUNLER),
    ("None alanlar", lambda: mut(m_none_alanlar), URUNLER),
    ("çok uzun metin", lambda: mut(m_cok_uzun_metin), URUNLER),
    ("tablo dışı yeni bölümler", lambda: mut(m_yeni_bolumler), URUNLER),
    ("yanlış türler", lambda: mut(m_tur_bozuk), URUNLER),
    ("yinelenen aile/bölüm", lambda: mut(m_yinelenen), URUNLER),
    ("matris çakışan hücre", lambda: mut(m_matris_yinelenen_hucre), URUNLER),
    ("ürün listesi yok", lambda: copy.deepcopy(YAPI), None),
    ("ürünler bozuk", lambda: copy.deepcopy(YAPI), [None, 1, {"handle": None, "images": None, "rows": "x"}]),
    ("yapı boş sözlük", lambda: {}, []),
    ("yapı None", lambda: None, None),
    ("bölümler None", lambda: {"bolumler": None}, URUNLER),
]


def satir_sayisi(y):
    """Temizlenmiş yapıdaki satırlar (dict olmayanlar atılır, geri kalan hepsi çizilmeli)."""
    t = ku.temiz_yapi(y)
    return sum(len(ku.rows_of(f)) for f in aileler(t)), len(t["bolumler"])


def tasarim_parca(tema):
    """'secki|serit|gecis' -> ('secki', 'serit', 'gecis'); düz tema adı -> (ad, None, None)."""
    p = (tema or "").split("|") if tema else []
    p += [None] * (3 - len(p))
    return p[0] or None, p[1] or None, p[2] or None


def kontrol_kitap(ad, y, urunler, out, tema=None):
    t0 = time.time()
    tm, kp, rn = tasarim_parca(tema)
    r = ku.kitap_uret(y, urunler, gorsel="cdn", tema=tm, kapak=kp, renk=rn)
    if tema:
        ad = ad + " [" + tema + "]"
    dt = time.time() - t0
    hatalar = []
    for k in ("html", "css", "sayfa_sayisi", "dizin", "aileler"):
        if k not in r:
            hatalar.append("anahtar yok: " + k)
    n_rows, n_secs = satir_sayisi(y)
    t = ku.temiz_yapi(y)
    n_bant = len({ku.sec_bant(s_)["no"] for s_ in t["bolumler"]})
    pages = SAYFA_RE.findall(r["html"])
    n = r["sayfa_sayisi"]
    if n < 4 + n_bant:
        hatalar.append("sayfa sayısı az: %d (bant %d)" % (n, n_bant))
    if len(pages) != n:
        hatalar.append("kap sayısı %d != sayfa_sayisi %d" % (len(pages), n))
    if [int(p[0]) for p in pages] != list(range(1, n + 1)) or any(p[0] != p[1] for p in pages):
        hatalar.append("sayfa numaraları sıralı değil")
    if pages and (pages[0][2] != "_kapak" or pages[1][2] != "_icindekiler" or pages[-1][2] != "_siparis" or pages[-2][2] != "_markalar"):
        hatalar.append("kapak/içindekiler/marka dizini/sipariş yerinde değil")
    if [p[3] for p in pages if p[2] == "_bant"] != [str(k) for k in sorted({ku.sec_bant(s_)["no"] for s_ in t["bolumler"]})]:
        hatalar.append("bant açılışları eksik ya da sırasız")
    c = ku.tasarim_coz(tm, kp, rn)
    if (r.get("tema"), r.get("kapak"), r.get("renk")) != (c["tema"], c["kapak"], c["renk"]):
        hatalar.append("tasarım %r != %r" % ((r.get("tema"), r.get("kapak"), r.get("renk")), c))
    for b in r.get("bantlar") or []:
        if b["renk"].upper() != ku.PALETLER[c["renk"]]["renk"][b["no"]].upper():
            hatalar.append("bant %d rengi paletten değil" % b["no"])
            break
    with ku.tema_baglami(tm, kp, rn):
        for p in pages:
            if p[2] and p[2][0] != "_":
                b = next((s_ for s_ in t["bolumler"] if s_["no"] == p[2]), None)
                if b is None or p[3] != str(ku.sec_bant(b)["no"]) or p[4].upper() != ku.sec_bant(b)["renk"].upper():
                    hatalar.append("içerik sayfası %s: tür/bant/renk tutarsız" % p[0])
                    break
    if len(r["dizin"]) != n_secs:
        hatalar.append("dizin %d != bölüm %d" % (len(r["dizin"]), n_secs))
    if len(r.get("bantlar") or []) != n_bant:
        hatalar.append("bantlar %d != %d" % (len(r.get("bantlar") or []), n_bant))
    for d in r["dizin"]:
        if not (1 <= d["sayfa"] <= n) or not ku.renk_gecerli(d["renk"]) or d.get("bant") not in BT.BANT:
            hatalar.append("dizin girdisi geçersiz: " + d["no"])
    # içindekiler: her tür bir kez; marka dizini: her tür × marka çifti bir kez
    parca = re.split(r'(?=<section class="sayfa)', r["html"])
    toc = "".join(x for x in parca if 'data-bolum="_icindekiler"' in x)
    idx = "".join(x for x in parca if 'data-bolum="_markalar"' in x)
    n_toc = len(re.findall(r'<li><a href="#s\d+"><span>', toc))
    if n_toc != n_secs:
        hatalar.append("içindekilerde %d tür != %d" % (n_toc, n_secs))
    n_cift = sum(len(s_["gruplar"]) for s_ in t["bolumler"])
    n_idx = len(re.findall(r'<li style="[^"]*"><a href="#s\d+"><u>', idx))
    if n_idx != n_cift:
        hatalar.append("marka dizininde %d satır != %d tür × marka" % (n_idx, n_cift))
    for a, p in r["aileler"].items():
        if not (1 <= p <= n):
            hatalar.append("aile sayfası geçersiz: " + a)
    ids = re.findall(r'\sid="([^"]+)"', r["html"])
    if len(ids) != len(set(ids)):
        hatalar.append("yinelenen id: %d" % (len(ids) - len(set(ids))))
    for href in set(re.findall(r'href="#s(\d+)"', r["html"])):
        if not (1 <= int(href) <= n):
            hatalar.append("iç bağlantı hedefsiz: #s" + href)
    if re.search(r'src="(?!https://cdn\.shopify\.com/|/logo-yatay\.png)', r["html"]):
        hatalar.append("cdn kipinde CDN dışı görsel adresi")
    if "alacamdagitim.com/cdn" in r["html"]:
        hatalar.append("mağaza alan adından görsel")
    placed = yerlesen_satir(y, urunler)
    if placed != n_rows:
        hatalar.append("yerleşen satır %d != %d" % (placed, n_rows))
    yedek = r["html"].count(" yedek\"")
    if ad == "gerçek yapı" and yedek:
        hatalar.append("gerçek yapıda yedek blok: %d" % yedek)
    out.append((ad, "kitap", n, round(dt, 2), "%d/%d" % (placed, n_rows) + (" y%d" % yedek if yedek else ""), hatalar))


def yerlesen_satir(y, urunler):
    """Sayfalara yerleşen benzersiz satır sayısı (tablo, iki sütun, matris, vitrin, tek satır)."""
    ctx = ku.Ctx(ku.temiz_yapi(y), ku.temiz_urunler(urunler))
    try:
        pages, _si, _st, _f = ku.paginate(ctx)
    except Exception:
        pages, _si, _st, _f = ku.paginate(ctx, plain=True)
    seen = set()
    for p in pages:
        for b in p.get("blocks", []):
            fam = b.get("fam")
            if b["type"] == "head" and fam.layout == "single":
                seen.add(id(fam.rows[0]))
            for u in b.get("units") or []:
                if u.get("row") is not None:
                    seen.add(id(u["row"]))
                for r in u.get("rows") or []:
                    seen.add(id(r))
                for r in u.get("cells") or []:
                    seen.add(id(r))
                if u.get("mrow"):
                    for r in u["mrow"][1].values():
                        if r is not None:
                            seen.add(id(r))
    return len(seen)


def kontrol_site(ad, y, urunler, out, tema=None):
    t0 = time.time()
    tm, _kp, rn = tasarim_parca(tema)
    r = wu.site_uret(y, urunler, tema=tm, renk=rn)
    if tema:
        ad = ad + " [" + tema + "]"
    dt = time.time() - t0
    hatalar = []
    for k in ("ana", "arama", "css"):
        if k not in r:
            hatalar.append("anahtar yok: " + k)
    t = ku.temiz_yapi(y)
    for k in {ku.sec_bant(s_)["no"] for s_ in t["bolumler"]}:
        if "bant-%d" % k not in r:
            hatalar.append("bant parçası yok: %d" % k)
    for s_ in t["bolumler"]:
        if 'id="%s"' % ku.tur_kimligi(s_) not in r.get("bant-%d" % ku.sec_bant(s_)["no"], ""):
            hatalar.append("tür çapası yok: " + s_["no"])
            break
    try:
        idx = json.loads(r["arama"])
        n_rows, _ = satir_sayisi(y)
        if len(idx["r"]) != n_rows:
            hatalar.append("arama dizini satır %d != %d" % (len(idx["r"]), n_rows))
    except Exception as ex:
        hatalar.append("arama JSON değil: %s" % ex)
    hatalar += suzgec_hatalari(r, t)
    rows = sum(len(re.findall(r'class="r[" ]|class="vc r"|class="r"', v)) for k, v in r.items() if k.startswith("bant-"))
    out.append((ad, "site", len([k for k in r if k.startswith("bant-")]), round(dt, 2), rows, hatalar))


def suzgec_hatalari(r, t):
    """Süzgeç dizini (site_uret()["suz"]) ile sayfa parçaları birbirini tutuyor mu: her birim sayfada en az bir satır öğesinde
    (data-u), sayfadaki her data-u dizinde; satır toplamı arama dizinininkiyle aynı; aile kimlikleri kendi bandının parçasında;
    kısa adlar adreste kullanılabilir ve benzersiz."""
    h = []
    try:
        z = json.loads(r["suz"])
    except Exception as ex:
        return ["süzgeç dizini JSON değil: %s" % ex]
    for k in ("t", "m", "e", "f", "u"):
        if not isinstance(z.get(k), list):
            return ["süzgeç dizininde anahtar yok: " + k]
    sayfada = set()
    for k, v in r.items():
        if k.startswith("bant-"):
            sayfada |= {int(x) for x in re.findall(r' data-u="(\d+)"', v)}
    beklenen = set(range(len(z["u"])))
    if sayfada != beklenen:
        h.append("süzgeç: birim / data-u uyuşmuyor (sayfada olmayan %d, dizinde olmayan %d)" % (len(beklenen - sayfada), len(sayfada - beklenen)))
    try:
        n_arama = len(json.loads(r["arama"])["r"])
        if sum(u[3] for u in z["u"]) != n_arama:
            h.append("süzgeç: satır toplamı %d != arama dizini %d" % (sum(u[3] for u in z["u"]), n_arama))
    except Exception:
        pass
    if len(z["t"]) != len(t["bolumler"]):
        h.append("süzgeç: tür sayısı %d != %d" % (len(z["t"]), len(t["bolumler"])))
    for k in ("t", "m", "e"):
        kisa = [x[0] for x in z[k]]
        if len(set(kisa)) != len(kisa) or any(not re.fullmatch(r"[a-z0-9-]+", x or "") for x in kisa):
            h.append("süzgeç: '%s' kısa adları benzersiz ya da adrese uygun değil" % k)
    for u in z["u"]:
        if not (0 <= u[0] < len(z["f"]) and -1 <= u[1] < len(z["m"]) and all(0 <= e_ < len(z["e"]) for e_ in u[2]) and u[3] >= 1):
            h.append("süzgeç: birim sıraları geçersiz")
            break
    for ti, fid in z["f"]:
        if not (0 <= ti < len(z["t"])) or ('id="%s"' % html_mod.escape(str(fid), quote=True)) not in r.get("bant-%d" % z["t"][ti][2], ""):
            h.append("süzgeç: aile kendi bandının parçasında yok: %s" % fid)
            break
    return h


# her tema bu vakalarla da sınanır (varsayılan tema bütün vakalarla)
TEMA_VAKALARI = ("gerçek yapı", "yeni tür", "150 tür", "400 satırlı tür", "400 satırlı aile", "None alanlar", "çok uzun metin",
                 "yanlış türler", "türü/markası boş ürün")
OK_RE = re.compile("[\u2190-\u21ff\u2b00-\u2bff]")
STATIK_UZANTI = {".html", ".js", ".css", ".md", ".svg", ".json", ".txt"}


def ok_karakteri(ad, metin, hatalar):
    m = OK_RE.search(metin or "")
    if m:
        i = m.start()
        hatalar.append("%s: ok karakteri U+%04X: %r" % (ad, ord(m.group(0)), metin[max(0, i - 40):i + 10]))


def bant_sonu_kontrolu(out):
    """Neredeyse boş bant sonu kuralı (paginate_bant_sonu): her bantta sıradan sayfalamaya göre aynı satırlar aynı sırayla, sayfa sayısı
    en çok aynı, son sayfa daha boş değil, taşan sayfa yok. Mutlak doluluk veriye bağlıdır; burada şart koşulmaz."""
    hatalar, t0, not_ = [], time.time(), []
    asil = ku.paginate_bant_sonu

    def satirlar(pages):
        o = []

        def gez(b):
            if b["type"] == "akis":
                for kol in b["kol"]:
                    for x in kol:
                        gez(x)
            elif b["type"] == "head":
                o.append(b["fam"].anchor)
            elif b["type"] == "seg":
                # tablo iki parçaya bölünmüş ailede (seg) aynı satır iki kez geçer: parça sırasıyla birlikte
                o.extend((b["fam"].segs.index(b["seg"]), u["row"].get("id")) for u in b["units"] if u["t"] == "u" and u.get("row"))
        for p in pages:
            for b in p["blocks"]:
                gez(b)
        return o

    def olc(ctx, bn, secs, plain=False):
        y = asil(ctx, bn, secs, plain)
        d = ku.paginate_bant(ctx, bn, secs, plain)
        a, b = y[0], d[0]
        if satirlar(a) != satirlar(b):
            hatalar.append("bant %s: satırlar ya da sıraları değişti" % bn)
        if len(a) > len(b) or (len(a) == len(b) and a[-1]["used"] < b[-1]["used"] - 0.01):
            hatalar.append("bant %s: %d sayfa / son %.0f mm, önce %d / %.0f mm" % (bn, len(a), a[-1]["used"], len(b), b[-1]["used"]))
        if any(p["used"] > ku.BODY_H + 0.01 for p in a):
            hatalar.append("bant %s: taşan sayfa" % bn)
        if len(a) != len(b) or a[-1]["used"] != b[-1]["used"]:
            not_.append("%s: %d/%.0f%% -> %d/%.0f%%" % (bn, len(b), 100 * b[-1]["used"] / ku.BODY_H, len(a), 100 * a[-1]["used"] / ku.BODY_H))
        return y
    ku.paginate_bant_sonu = olc
    try:
        for fiyat in (False, True):
            with ku.yedek_sayaci() as kayit:
                ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", fiyat=fiyat)
            hatalar += ["yedek yol: %s" % (k,) for k in kayit]
    finally:
        ku.paginate_bant_sonu = asil
    out.append(("bant sonu dengesi", "-", len(not_), round(time.time() - t0, 2), "; ".join(not_) or "-", hatalar))


def ek_kontroller(out):
    """Oklar, satır düzeni, iletişim, temalar."""
    hatalar = []
    t0 = time.time()
    for tema in ku.TEMA_SIRASI:
        r = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema=tema)
        ok_karakteri("kitap " + tema + " html", r["html"], hatalar)
        ok_karakteri("kitap " + tema + " css", r["css"], hatalar)
        sr = wu.site_uret(YAPI, URUNLER, tema=tema)
        for k, v in sr.items():
            if isinstance(v, str):
                ok_karakteri("site " + tema + " " + k, v, hatalar)
        # iletişim: kapak, içerik sayfası altı, bant açılışı, sipariş sayfası
        c = ku.iletisim()
        parca = re.split(r'(?=<section class="sayfa)', r["html"])
        for p in parca:
            m = re.search(r'data-bolum="([^"]*)"', p)
            if not m:
                continue
            b = m.group(1)
            gerek = {"_kapak": ("eposta", "telefon", "adres", "web"), "_bant": ("eposta", "telefon", "web"),
                     "_siparis": ("eposta", "telefon", "adres", "saatler", "instagram")}.get(b, ("eposta", "telefon", "web", "adres"))
            for k in gerek:
                if ku.e(c[k].split(" · ")[0]) not in p:
                    hatalar.append("%s: %s sayfasında iletişim eksik: %s" % (tema, b, k))
                    break
        # E: kalabalık aileler satır olarak
        if tema == "canli":
            ctx = ku.Ctx(ku.temiz_yapi(YAPI), ku.temiz_urunler(URUNLER))
            with ku.tema_baglami(tema):
                _pg, _bi, _st, fams = ku.paginate(ctx)
            for f in fams:
                if f.kind != "vitrin":
                    continue
                for sg, rs in f.parts:
                    seg = next((s_ for s_ in f.segs if any(u.get("row") is rs[0] or rs[0] in (u.get("cells") or []) for u in s_.units)), None) if rs else None
                    satir = seg is not None and seg.kind == "table" and seg.extra.get("satir")
                    if (len(rs) >= ku.SATIR_ESIK) != bool(satir):
                        hatalar.append("satır düzeni: %s / %s (%d ürün) %s" % (f.title, (sg or {}).get("baslik") or "-", len(rs),
                                                                                "satır olmalı" if len(rs) >= ku.SATIR_ESIK else "hücre olmalı"))
            for adlar in (("Unicomix topping sosları",), ("Monin şurupları",), ("DaVinci Gourmet şurupları",), ("FO şurupları, 700 ml",),
                          ("FO Fodekor şeker hamurları, 1 kg",), ("FO kek karışımları",)):
                f = next((f for f in fams if f.title.startswith(adlar[0])), None)
                if f is None or f.layout != "satir":
                    hatalar.append("satır düzeni bekleniyordu: " + adlar[0])
    # yinelenen stok kodu: yalnız uyarı; satırlar olduğu gibi kalır
    yk = [{"handle": "a%d" % i, "title": "Ürün %d" % i, "type": "Bardak", "brand": "COOK", "rows": [{"id": "r%d" % i, "sku": k}]}
          for i, k in enumerate(("K-1", "K-2", " K-1 ", None, None, "K-3"))]
    ym = yapi_kur.yapi_kur(yk)["meta"]
    uy = [u["neden"] for u in ym["uyarilar"]]
    if uy != ["stok kodu K-1 2 satırda: a0, a2"] or ym["kontrol"]["satir_cikti"] != 6 or not ym["kontrol"]["tamam"]:
        hatalar.append("yinelenen stok kodu uyarısı: %s" % uy)
    # statik dosyalar
    for p in sorted((ROOT / "site").rglob("*")):
        if p.is_file() and p.suffix in STATIK_UZANTI:
            ok_karakteri("site/" + str(p.relative_to(ROOT / "site")), p.read_text(encoding="utf-8", errors="replace"), hatalar)
    for k, v in (("katalog_uret.JS", ku.JS), ("web_uret.CSS", wu.CSS), ("web_uret.JS", wu.JS)):
        ok_karakteri(k, v, hatalar)
    if ku.tema_adi("yok-boyle-tema") != ku.varsayilan_tema() or ku.tema_adi("KLASİK") != "klasik":
        hatalar.append("tema adı çözümlemesi")
    # kapaklar ve paletler (Seçki üzerinde)
    for kp in ku.KAPAK_SECENEK:
        for rn in ku.PALET_SECENEK:
            r = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema="secki", kapak=kp, renk=rn)
            kap = re.split(r'(?=<section class="sayfa)', r["html"])[1]
            n_img = kap.count('class="cvs-t"') + len(re.findall(r'class="[^"]*cvk-i', kap))
            bek = {"sade": 0, "serit": ku.SERIT_ADET, "kartlar": 8}[kp]
            if n_img != bek:
                hatalar.append("kapak %s/%s: %d görsel, beklenen %d" % (kp, rn, n_img, bek))
            if kp == "serit":
                tur = [ku.temiz_gorseller(ku.Ctx(YAPI, URUNLER))]
                if not tur[0]:
                    hatalar.append("temiz görsel listesi boş (veri/kaynak/kapak_gorselleri.json)")
            ok_karakteri("kitap secki/%s/%s" % (kp, rn), r["html"] + r["css"], hatalar)
            pal = ku.PALETLER[rn]
            for k, v in (pal.get("ek") or {}).items():
                if k + ":" + v not in r["css"]:
                    hatalar.append("palet %s: %s CSS'te yok" % (rn, k))
    # palet kontrastı: dolgu rengi üstünde beyaz yazı (sakin, geçiş, marka) en az 4,5:1
    for rn in ("sakin", "gecis", "marka"):
        for n, h in ku.PALETLER[rn]["renk"].items():
            if ku.kontrast(h, ku.WHITE) < 4.5:
                hatalar.append("palet %s bant %d: beyaz kontrastı %.2f" % (rn, n, ku.kontrast(h, ku.WHITE)))
    if ku.tasarim_coz("secki", "yok", "yok") != dict({"tema": "secki"}, **ku.tema_secimi("secki")):
        hatalar.append("kapak/renk çözümlemesi")
    out.append(("oklar · satırlar · iletişim · kapak · renk", "ek", len(ku.TEMA_SIRASI), round(time.time() - t0, 2), "-", hatalar))


# Atmosfer v2 (oneriler/atmosfer-v2-sartname.md): dar kolon kuralı, her ürün bir kez öne çıkar, belirlenimlilik; v3 (atmosfer-v3-sartname.md):
# vurgu paneli kademeleri (45 / 70 / 104 / 180), sayfada en çok iki panel, her satırda kare görsel, rowspan yok, marka etiketi yok, QR eşiği,
# tür başlığı biçimleri (F / B / C), sarı kapak, üçlü palet, sayfa tavanı
# Veriye göre kademe (sahip, 6 Aralık 2026): (aile adı başı, beklenen kademe, düzen). Kademeyi kural seçer (tablonun istediği genişlik);
# bu örnekler kuralın bilinen sonuçlarıdır, veri değişip aile kaybolursa atlanır.
KADEME_BEKLENEN = (("Unicomix bazları, 700 ml", "yarim", None), ("FO Madame Sorrel", "yarim", "single"), ("DaVinci Gourmet şurupları", "yarim", None),
                   ("Baskılı ıslak mendil", "yarim", None), ("Doğuş klasik bitki", "yarim", "liste"), ("FO bazları, 700 ml", "orta", None),
                   ("Kahveci tezgahı", "orta", "liste"), ("Rubikap kadehleri", "tam", None), ("Rubikap kapakları", "tam", None),
                   ("Bakır Pro Compact elektrikli çay makinesi", "tam", "teknik"))
V3_SAYFA_TAVANI = 163          # şartname E: v2 (154) + %6


def atmosfer_v2_kontrolleri(out):
    hatalar = []
    t0 = time.time()
    r1 = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema="atmosfer")
    r2 = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema="atmosfer")
    if r1["html"] != r2["html"] or r1.get("vurgu") != r2.get("vurgu"):
        hatalar.append("belirlenimlilik: aynı veriyle iki üretim farklı")
    h = r1["html"]
    if (r1.get("kapak"), r1.get("renk")) != ("sade", "uclu"):
        hatalar.append("varsayılan atmosfer kapak/renk %r (beklenen sade/uclu)" % ((r1.get("kapak"), r1.get("renk")),))
    if r1["sayfa_sayisi"] > V3_SAYFA_TAVANI:
        hatalar.append("sayfa %d > %d" % (r1["sayfa_sayisi"], V3_SAYFA_TAVANI))
    # 1. kart yok; aile başında görsel yok; tek ürün satırı 14 mm; v3: rowspan, marka etiketi, kenar görseli yok
    for k in ("vc--k", 'class="vg"', "fims", "tub--k", "rowspan", 'class="br"', "kk1", "vp-m", "vp-e"):
        if k in h:
            hatalar.append("atmosfer HTML'inde olmamalı: " + k)
    for m in re.finditer(r'<div class="blk (?:dar )?fam fam--s fam--t"[^>]*data-h="([\d.]+)"', h):
        if abs(float(m.group(1)) - 14.0) > 0.01:
            hatalar.append("tek ürün satırı %s mm" % m.group(1))
            break
    if 'fam--t' not in h:
        hatalar.append("tek ürün satırı (fam--t) yok")
    # v3 G: sarı kapak, eğik A, 8 bant kutusu; fotoğraf yok
    kap = re.split(r'(?=<section class="sayfa)', h)[1]
    if "pg--cover-s" not in kap or "cvs-a" not in kap or kap.count("<li ") != len(r1.get("bantlar") or []) or "<img class=\"ph" in kap:
        hatalar.append("kapak: sarı A kapağı değil")
    # sahip (4 Aralık): ürün görselleri zemin örneklemesi için CORS'lu ve işaretli; zebra sınıfı
    for m in re.finditer(r'<img class="ph foto (timg|tb3-ki|vpi|sxi|tfi|ogi)"([^>]*)>', h):
        if 'crossorigin="anonymous" data-zm=""' not in m.group(2):
            hatalar.append("zemin işareti yok: " + m.group(1))
            break
    if 'data-zm' in re.sub(r'<img class="ph foto (?:timg|tb3-ki|vpi|sxi|tfi|ogi)"[^>]*>', "", h):
        hatalar.append("data-zm ürün görseli dışında")
    if ' z"' not in h and 'class="z"' not in h:
        hatalar.append("zebra satırı yok")
    if 'class="lfh lfh--k"' not in h or 'class="lfb"' in h:
        hatalar.append("marka başlığı kenar çubuğu değil")
    rs_ = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema="secki")
    if "data-zm" in rs_["html"] or "crossorigin" in rs_["html"]:
        hatalar.append("başka temada zemin işareti")
    # çizgiler (sahip, 4 Aralık: v2'nin yatay çizgileri ölçülü): aile adının üstünde 0,25 mm çizgi (2,75 mm ara), üst şeritte 0,2 mm kıl
    # (4 mm boşluk), devam başlığından sonra 0,2 mm kıl; ölçüler tema tablosunda. Her aile başı (tam, küçük, tek ürün, föy) çizgiyle
    # başlar; devam başında ve alt grupta çizgi yok; başka temada yok
    # veriye göre kademe (sahip, 6 Aralık): dar kolon ve sağ panel yok; az verili aileler iki sütunlu akışta, orta verili ailede solda
    # büyük görsel + tablo. Künyesiz ürün görseli yok (sahip, 5 Aralık: "boşlukta süzülüyor"): her büyük görselin altında ad yazar
    if 'class="blk dar ' in h or '<div class="vz dek"' in h:
        hatalar.append("kademede dar blok ya da sağ panel olmamalı")
    n_og, n_ogad = h.count('<figure class="og">'), h.count('class="og-ad"')
    if not n_og or n_og != n_ogad:
        hatalar.append("orta kademe görseli: %d görsel, %d künye" % (n_og, n_ogad))
    if 'class="blk ikili"' not in h:
        hatalar.append("iki sütunlu akış yok")
    olc = ku.TEMALAR["atmosfer"]["olcu"]
    for k, v in (("FAM_KURAL", 0.25), ("FAM_KURAL_ARA", 2.75), ("RH_KIL", 0.2), ("RH_KIL_ARA", 4.0), ("DEVAM_KIL", 0.2)):
        if olc.get(k) != v:
            hatalar.append("çizgi ölçüsü %s %r (beklenen %r)" % (k, olc.get(k), v))
    bas = re.findall(r'<div class="blk (?:dar )?(fam(?: fam--[a-z]+)*|tf)"[^>]*>(<i class="fk"|<div class="fh"><h3 class="fh-d">.*?</div>)?', h)
    if not bas:
        hatalar.append("aile başı bulunamadı")
    for cls, ic in bas:
        devam = "fam--d" in cls
        if devam != ic.startswith('<div class="fh"><h3 class="fh-d">') or (not devam and ic != '<i class="fk"'):
            hatalar.append("aile çizgisi: %s başı %s" % (cls, "devam kılı yok" if devam else "çizgiyle başlamıyor"))
            break
        if devam and ('class="dk"' not in ic or 'class="fk"' in ic):
            hatalar.append("devam başlığı kılı yok ya da aile çizgisi var")
            break
    if h.count('class="fk"') != sum(1 for c, _i in bas if "fam--d" not in c) + h.count('class="how-l fam"'):
        hatalar.append("aile çizgisi sayısı başlarla eşit değil (%d)" % h.count('class="fk"'))
    if re.search(r'<tr class="sg[^"]*">(?:(?!</tr>).)*class="fk"', h):
        hatalar.append("alt grup satırında aile çizgisi")
    icerik_s = [s_ for s_ in re.split(r'(?=<section class="sayfa)', h) if 'class="ts ts--r"' in s_]
    if not icerik_s or any('<i class="rh-c" aria-hidden="true"></i>' not in s_ for s_ in icerik_s):
        hatalar.append("üst şerit kılı (rh-c) eksik")
    if ".rh-c{display:block" not in r1["css"] or ".fk{display:block" not in r1["css"] or ".fam--d .dk{display:block" not in r1["css"]:
        hatalar.append("çizgi CSS'i eksik")
    if 'class="fk"' in rs_["html"] or 'class="dk"' in rs_["html"]:
        hatalar.append("başka temada aile çizgisi / devam kılı")
    wcss = wu.site_uret(YAPI, URUNLER, tema="atmosfer")["css"]
    if ".fm{border-top:1px solid #16181D" not in wcss:
        hatalar.append("liste görünümünde aile çizgisi (1 px #16181D) yok")
    # 2. kademe kuralı: her aile ölçüsüne uyan kademede; az verili aileler iki sütunlu akışta; orta ailede tek görselli parça
    ctx = ku.Ctx(ku.temiz_yapi(YAPI), ku.temiz_urunler(URUNLER))
    with ku.tema_baglami("atmosfer"):
        pages, _bi, _st, fams = ku.paginate(ctx)
        body_h = ku.BODY_H
        say_k = {"yarim": 0, "orta": 0, "tam": 0}
        for f in fams:
            say_k[f.kademe] = say_k.get(f.kademe, 0) + 1
            if f.dar:
                hatalar.append("kademede dar aile: " + f.title)
            olcu = f.kademe_need
            if f.kademe == "yarim" and not (olcu is not None and olcu <= ku.YARIM_W + 1e-6 and f.layout in ("liste", "satir", "single")):
                hatalar.append("yarım kademe ölçüsü: %s (%s mm)" % (f.title, olcu))
            if f.kademe == "orta" and not (olcu is not None and olcu <= ku.ORTA_W + 1e-6 and f.orta_uygun(ku.ORTA_YALNIZ_MIN_SATIR)):
                hatalar.append("orta kademe ölçüsü: %s (%s mm)" % (f.title, olcu))
            if f.kademe != "tam" and (f.layout == "teknik" or any(s_.title or s_.twocol for s_ in f.segs)):
                hatalar.append("föy / ikinci tablo kademeye girmemeli: " + f.title)
        akista, gorselli = set(), {}
        for p in pages:
            for b in p.get("blocks") or []:
                if b["type"] != "akis":
                    continue
                if len(b["kol"]) not in (1, 2) or any(not kol for kol in b["kol"]):
                    hatalar.append("akış sütunu boş: sayfa %s" % p["no"])
                for kol in b["kol"]:
                    if sum(x.get("gap", 0.0) + x["h"] for x in kol) > b["h"] + 0.01:
                        hatalar.append("akış sütunu bloktan uzun: sayfa %s" % p["no"])
                    for x in kol:
                        if x["fam"].kademe != "yarim" or x["type"] not in ("head", "seg", "cont"):
                            hatalar.append("akışta az verili olmayan blok: sayfa %s %s" % (p["no"], x["fam"].title))
                        akista.add(x["fam"].aile_id)
            if p["kind"] == "content" and p["used"] > body_h + 0.01:
                hatalar.append("sayfa taşıyor: %s (%.1f mm)" % (p["no"], p["used"]))
            for b in ku.acik_bloklar(p.get("blocks")):
                if b.get("gorselli"):
                    gorselli[b["fam"].aile_id] = gorselli.get(b["fam"].aile_id, 0) + 1
                    if b["h"] < ku.ORTA_KUTU_MIN + ku.ORTA_KUNYE_H - 0.01 or b["fam"].kademe != "orta":
                        hatalar.append("görselli parça: " + b["fam"].title)
        for f in fams:
            if f.kademe == "yarim" and f.aile_id not in akista:
                hatalar.append("az verili aile akışta değil: " + f.title)
            if f.kademe == "orta" and gorselli.get(f.aile_id) != 1:
                hatalar.append("orta kademede görselli parça %s: %s" % (gorselli.get(f.aile_id), f.title))
        if n_og > len(gorselli):
            hatalar.append("görselli parçadan çok görsel: %d > %d" % (n_og, len(gorselli)))
        # aile çizgisi başla birlikte: sayfa sonunda tablosuz kalan baş (çizgi + ad) yok (iki sütunlu akış da tablodur)
        for p in pages:
            bl = [b for b in p.get("blocks") or [] if b.get("type") in ("head", "seg", "cont", "tur", "leaf", "akis")]
            if bl and bl[-1]["type"] == "head" and bl[-1]["fam"].segs and bl[-1]["fam"].layout != "single":
                hatalar.append("aile başı sayfa sonunda yalnız: sayfa %s %s" % (p["no"], bl[-1]["fam"].title))
                break
        for ad, kademe, duzen in KADEME_BEKLENEN:
            f = next((f for f in fams if f.title.startswith(ad)), None)
            if f is None:
                continue                          # veri değişmiş: örnek aile yok
            if f.kademe != kademe or (duzen and f.layout != duzen):
                hatalar.append("kademe örneği: %s kademe=%s düzen=%s (beklenen %s %s)" % (ad, f.kademe, f.layout, kademe, duzen or ""))
        # v3 E: her tablo bölümü (matris, iki sütun, ikinci tablo, föy tabloları dahil) satır başına görsel taşır; birleşik hücre yok
        for f in fams:
            for s_ in f.segs:
                if s_.kind == "table" and not (s_.photo is not None and getattr(s_.photo, "her", False)):
                    hatalar.append("satır görseli planı yok: %s / %s" % (f.title, s_.title or "-"))
                    break
                if s_.kind == "matrix" and not s_.extra.get("her"):
                    hatalar.append("matriste görsel sütunu yok: " + f.title)
        # v3 H.2: aile QR'ı yalnız qr_esik ve üstü satırlı ailede; tek ürün satırında yok
        esik = int(ku.bayrak("qr_esik", 6))
        for f in fams:
            if f.qr_goster != (len(f.rows) >= esik and f.layout != "single"):
                hatalar.append("QR eşiği: %s (%d satır)" % (f.title, len(f.rows)))
                break
        n_qr = sum(1 for p in pages for b in ku.acik_bloklar(p.get("blocks")) if b["type"] == "head" and b["fam"].qr_goster)
        # v3 D: tür başlığı biçimleri; B ve F'de tür QR'ı, C'de yok
        bicim = {}
        for p in pages:
            for b in p.get("blocks") or []:
                if b["type"] == "tur":
                    bicim[b["fam"].sec["no"]] = (ku.TUR_H if b["h"] >= ku.TUR_H - 0.01 else ku.TUR_H_B if b["h"] >= ku.TUR_H_B - 0.01 else ku.TUR_H_C)
        if any(v not in (ku.TUR_H, ku.TUR_H_B, ku.TUR_H_C) for v in bicim.values()):
            hatalar.append("tür başlığı biçimi dışı yükseklik")
    v = r1.get("vurgu") or []
    pan = [x for x in v if x["tur"] in ("urun", "foto")]
    if pan:
        hatalar.append("kademede sağ panel kaydı olmamalı: %d" % len(pan))
    n_tur_qr = h.count('class="tb3-qr"')
    if n_tur_qr != sum(1 for x in bicim.values() if x >= ku.TUR_H_B - 0.01) or h.count('<a class="qr qr--k"') != n_qr:
        hatalar.append("QR sayısı: tür %d, aile %d" % (n_tur_qr, h.count('<a class="qr qr--k"')))
    # 4. her ürün katalogda bir kez öne çıkar; kapakta kullanılan ürün öne çıkmaz
    hd = [x["handle"] for x in pan if x["tur"] == "urun"]
    if len(hd) != len(set(hd)):
        hatalar.append("aynı ürün iki kez öne çıktı")
    rr = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema="atmosfer", kapak="raf")
    with ku.tema_baglami("atmosfer", "raf"):
        raf = {x[1] for x in ku.raf_gorselleri(ctx, [])}
    if raf & {x["handle"] for x in rr.get("vurgu") or [] if x["tur"] == "urun"}:
        hatalar.append("raf kapağındaki ürün öne çıktı")
    rc = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema="atmosfer", kapak="cerceve")
    if 'class="cvr-k"' not in rr["html"] or 'class="cvc-f' not in rc["html"]:
        hatalar.append("önceki kapaklar: çerçeve fotoğrafı ya da raf kutuları yok")
    # 5. kademe dağılımı: üç kademe de kullanılıyor (kural veriyle birlikte çalışıyor)
    icerik = [p for p in pages if p["kind"] == "content"]
    if not all(say_k.get(k) for k in ("yarim", "orta", "tam")):
        hatalar.append("kademe dağılımı: %r" % (say_k,))
    out.append(("atmosfer v3 · kademe yarım %d / orta %d / tam %d · QR %d" % (say_k["yarim"], say_k["orta"], say_k["tam"], n_tur_qr + n_qr), "v3",
                r1["sayfa_sayisi"], round(time.time() - t0, 2), "%d görsel" % n_og, hatalar))


# tarayıcıda: her tema (kendi seçimiyle) üç veriyle; Seçki × kapak × palet gerçek veriyle
TARAYICI_TASARIMLARI = (list(ku.TEMA_SIRASI) + ["secki|%s|%s" % (k, r) for k in ku.KAPAK_SECENEK for r in ku.PALET_SECENEK] +
                        ["%s|sade|sakin" % t for t in ku.RUBIKAP_TEMALARI] + ["atmosfer|atmosfer|sakin", "atmosfer|raf|marka", "atmosfer|cerceve|sakin", "secki|atmosfer|sakin", "yatay|serit|marka", "yatay|kartlar|marka",
                                                                             "urunkarti|serit|marka", "satir|kartlar|sakin"] +
                        # fiyatlı düzen (?f=1): fiyat sütunu ve fiyat yeri ile de taşma yok
                        ["atmosfer+fiyat", "klasik+fiyat"])


def tarayici_denetimi(out):
    """Her tema × (gerçek veri, değiştirilmiş veri) headless Chrome'da çizilir; sayfa denetimi (katalog_uret.JS) 0 taşma vermeli."""
    import functools
    import html as H
    import shutil
    import subprocess
    import tempfile
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    chrome = ku.CHROME
    if not Path(chrome).exists():
        out.append(("tarayıcı denetimi", "chrome", 0, 0, "-", ["Chrome yok: " + chrome]))
        return
    tmp = Path(tempfile.mkdtemp(prefix="katalog-denetim-"))
    (tmp / "fontlar").symlink_to(ROOT / "site" / "fontlar")
    for f in ("logo-yatay.png", "qrcode.min.js", "zemin.js"):
        (tmp / f).symlink_to(ROOT / "site" / f)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(type("I", (SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}),
                                                                  directory=str(tmp)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    veriler = [("gerçek", YAPI, URUNLER)]
    for ad in ("400 satırlı tür", "çok uzun metin"):
        yf, ur = next((v[1], v[2]) for v in VAKALAR if v[0] == ad)
        y = yf()
        if ur is None and isinstance(y, tuple):
            y, ur = y
        veriler.append((ad, y, ur))
    try:
        for tema in TARAYICI_TASARIMLARI:
            for vad, y, ur in (veriler if "|" not in tema else veriler[:1]):
                t0 = time.time()
                tm, kp, rn = tasarim_parca(tema.replace("+fiyat", ""))
                r = ku.kitap_uret(y, ur, gorsel="cdn", tema=tm, kapak=kp, renk=rn, fiyat=tema.endswith("+fiyat"))
                doc = ('<!doctype html><html lang="tr"><head><meta charset="utf-8"><style>' + r["css"] + ku.CSS_BELGE + '</style></head><body>' +
                       r["html"] + '<script src="/qrcode.min.js"></script><script src="/zemin.js"></script><script>' + ku.JS + '</script></body></html>')
                f = tmp / ("k-%s.html" % tema.replace("|", "-").replace("+", "-"))
                f.write_text(doc, encoding="utf-8")
                prof = tmp / ".profil"
                res = subprocess.run([chrome, *CHROME_EK, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + str(prof),
                                      "--virtual-time-budget=90000", "--window-size=1000,1400", "--dump-dom",
                                      "http://127.0.0.1:%d/%s?denetim=1" % (port, f.name)], capture_output=True, timeout=600)
                m = re.search(r'<pre id="denetim-sonuc">(.*?)</pre>', res.stdout.decode("utf-8", "replace"), re.S)
                hatalar = []
                if not m:
                    hatalar.append("denetim okunamadı")
                else:
                    d = json.loads(H.unescape(m.group(1)))
                    if d["pages"] != r["sayfa_sayisi"]:
                        hatalar.append("sayfa %d != %d" % (d["pages"], r["sayfa_sayisi"]))
                    # footerOverlap (T6): içindekiler / nasıl okunur / marka dizini sayfasında alt bilgiyle kesişen öğe
                    for k in ("overflow", "blockOverflow", "wideTables", "heightMismatch", "openerOverlap", "darEllipsis", "footerOverlap", "birlesikKesik"):
                        if d.get(k):
                            hatalar.append("%s %d: %s" % (k, len(d[k]), json.dumps(d[k][0], ensure_ascii=False)[:160]))
                    if tm == "atmosfer":
                        v3 = d.get("v3")
                        if not v3:
                            hatalar.append("v3 denetimi yok")
                        else:
                            for k in ("agirlik", "renk", "kenar", "gorselsiz", "objpos", "merkez", "zemin", "isaret", "zebra", "cizgi"):
                                if v3[k]:
                                    hatalar.append("v3 %s %d: %s" % (k, len(v3[k]), json.dumps(v3[k][0], ensure_ascii=False)[:160]))
                            # harf altı / üstü kesilen yazı (dikeyKesik): yazı tipinin gerçek mürekkebi kesen kutunun içinde
                            dk = d.get("dikey") or {}
                            if not dk.get("olculen"):
                                hatalar.append("dikey kesik ölçülmedi")
                            elif dk["kesik"]:
                                hatalar.append("dikey kesik %d: %s" % (len(dk["kesik"]), json.dumps(dk["kesik"][0], ensure_ascii=False)[:200]))
                            if v3["rowspan"]:
                                hatalar.append("v3 rowspan %d" % v3["rowspan"])
                            # çizgiler (sahip, 4 Aralık): aile çizgisi, üst şerit kılı ve devam kılı ölçüldü (gerçek veride üçü de var)
                            if not v3.get("kural") or not v3.get("serit") or (vad == "gerçek" and not v3.get("devam")):
                                hatalar.append("v3 çizgi ölçülmedi: aile %s, şerit %s, devam %s" % (v3.get("kural"), v3.get("serit"), v3.get("devam")))
                out.append(("tarayıcı · %s [%s]" % (vad, tema), "chrome", r["sayfa_sayisi"], round(time.time() - t0, 2),
                            "dolgu %d" % len(r.get("dolgu") or []), hatalar))
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)


def _png(w, h, piksel):
    """Saf Python PNG (RGBA): piksel(x, y) -> (r, g, b, a)."""
    import struct
    import zlib
    ham = b"".join(b"\x00" + b"".join(bytes(piksel(x, y)) for x in range(w)) for y in range(h))

    def parca(t, v):
        return struct.pack(">I", len(v)) + t + v + struct.pack(">I", zlib.crc32(t + v) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + parca(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + parca(b"IDAT", zlib.compress(ham, 9)) +
            parca(b"IEND", b""))


ZEMIN_GRI = (214, 211, 205)


def zemin_testi(out):
    """site/zemin.js: beyaz zeminli (a), tekdüze gri zeminli (b), dokulu (c) üç yerel test görseli; saydam PNG (a); CORS başlığı olmayan
    başka kökenden görsel (x: crossorigin'siz yeniden yüklenir, olduğu gibi kalır); ikinci geçişte kararlar önbellekten, yüklemeden önce."""
    import functools
    import html as H
    import shutil
    import subprocess
    import tempfile
    import threading
    from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
    chrome = ku.CHROME
    if not Path(chrome).exists():
        out.append(("zemin.js", "chrome", 0, 0, "-", ["Chrome yok: " + chrome]))
        return
    t0 = time.time()
    tmp = Path(tempfile.mkdtemp(prefix="katalog-zemin-"))
    dis = tmp / "dis"
    dis.mkdir()

    def urun(x, y, zemin):
        return (120, 30, 40, 255) if 30 <= x < 66 and 26 <= y < 72 else zemin
    (tmp / "beyaz.png").write_bytes(_png(96, 96, lambda x, y: urun(x, y, (255, 255, 255, 255))))
    (tmp / "gri.png").write_bytes(_png(96, 96, lambda x, y: urun(x, y, ZEMIN_GRI + (255,))))
    (tmp / "doku.png").write_bytes(_png(96, 96, lambda x, y: ((x * 37 + y * 11) % 256, (x * 5 + y * 29) % 200, (x * y) % 180, 255)))
    (tmp / "saydam.png").write_bytes(_png(96, 96, lambda x, y: urun(x, y, (0, 0, 0, 0))))
    (dis / "dis.png").write_bytes(_png(96, 96, lambda x, y: urun(x, y, ZEMIN_GRI + (255,))))
    (tmp / "zemin.js").symlink_to(ROOT / "site" / "zemin.js")
    kutu = '<span class="kare" style="display:grid;place-items:center;width:40mm;height:30mm;margin:2mm"><img id="%s" data-zm="" ' \
           'crossorigin="anonymous" src="%s" style="width:20mm;height:20mm;object-fit:contain;object-position:50%% 50%%"></span>'
    sessiz = type("I", (SimpleHTTPRequestHandler,), {"log_message": lambda *a: None})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(sessiz, directory=str(tmp)))
    srv2 = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(sessiz, directory=str(dis)))     # CORS başlığı yok
    for s_ in (srv, srv2):
        threading.Thread(target=s_.serve_forever, daemon=True).start()
    imgs = [("a", "beyaz.png"), ("b", "gri.png"), ("c", "doku.png"), ("s", "saydam.png"),
            ("x", "http://127.0.0.1:%d/dis.png" % srv2.server_address[1])]
    betik = r"""
    <script src="/zemin.js"></script><script>
    function sonuc(){
      var o = {};
      document.querySelectorAll('img[data-zm]').forEach(function(im){
        var k = im.parentElement, a = k.getBoundingClientRect(), b = im.getBoundingClientRect();
        o[im.id] = {k: im.getAttribute('data-zemin'), bg: getComputedStyle(k).backgroundColor, fit: getComputedStyle(im).objectFit,
                    dolu: Math.abs(a.width - b.width) < 1 && Math.abs(a.height - b.height) < 1, nw: im.naturalWidth};
      });
      return o;
    }
    window.addEventListener('load', function(){
      AlacamZemin.hepsi(document).then(function(){
        var r = {ilk: sonuc(), sayac: JSON.parse(JSON.stringify(AlacamZemin.sayac))};
        // sayfa çevirme gibi: yeni kopyalar; önbellekteki karar görsel yüklenmeden uygulanır
        var kap = document.getElementById('kap'), yeni = kap.cloneNode(true);
        yeni.querySelectorAll('img').forEach(function(im){ im.removeAttribute('data-zemin'); im.removeAttribute('style');
          im.setAttribute('style', 'width:20mm;height:20mm;object-fit:contain'); im.id = im.id + '2';
          im.parentElement.removeAttribute('style');
          im.parentElement.setAttribute('style', 'display:grid;place-items:center;width:40mm;height:30mm'); });
        var tutucu = document.createElement('div'); tutucu.appendChild(yeni);
        AlacamZemin.uygula(yeni);
        r.ikinci = {}; yeni.querySelectorAll('img').forEach(function(im){ r.ikinci[im.id] = im.getAttribute('data-zemin'); });
        try { r.depo = Object.keys(JSON.parse(sessionStorage.getItem('alacam-zemin-2') || '{}')).length; } catch (e) { r.depo = -1; }
        setTimeout(function(){ try { r.depo = Object.keys(JSON.parse(sessionStorage.getItem('alacam-zemin-2') || '{}')).length; } catch (e) {}
          var pre = document.createElement('pre'); pre.id = 'sonuc'; pre.textContent = JSON.stringify(r); document.body.appendChild(pre); }, 1200);
      });
    });
    </script>"""
    doc = ('<!doctype html><html><head><meta charset="utf-8"></head><body><div id="kap">' +
           "".join(kutu % (k, u) for k, u in imgs) + '</div>' + betik + '</body></html>')
    (tmp / "z.html").write_text(doc, encoding="utf-8")
    hatalar = []
    try:
        res = subprocess.run([chrome, *CHROME_EK, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + str(tmp / ".profil"),
                              "--virtual-time-budget=10000", "--window-size=800,1200", "--dump-dom",
                              "http://127.0.0.1:%d/z.html" % srv.server_address[1]], capture_output=True, timeout=120)
        m = re.search(r'<pre id="sonuc">(.*?)</pre>', res.stdout.decode("utf-8", "replace"), re.S)
        if not m:
            hatalar.append("sonuç okunamadı")
        else:
            r = json.loads(H.unescape(m.group(1)))
            ilk = r["ilk"]
            gri = "rgb(%d, %d, %d)" % ZEMIN_GRI
            bek = {"a": ("a", ("rgba(0, 0, 0, 0)",), "contain", False), "s": ("a", ("rgba(0, 0, 0, 0)",), "contain", False),
                   "b": ("b:#%02x%02x%02x" % ZEMIN_GRI, (gri,), "contain", False), "c": ("c", ("rgba(0, 0, 0, 0)",), "cover", True),
                   "x": ("x", ("rgba(0, 0, 0, 0)",), "contain", False)}
            for k, (kk, bg, fit, dolu) in bek.items():
                v = ilk.get(k) or {}
                if v.get("k") != kk or v.get("bg") not in bg or v.get("fit") != fit or bool(v.get("dolu")) != dolu or not v.get("nw"):
                    hatalar.append("%s: %s (beklenen %s %s %s dolu=%s)" % (k, json.dumps(v), kk, bg[0], fit, dolu))
            for k in ("a", "b", "c", "s"):
                if r["ikinci"].get(k + "2") != ilk.get(k, {}).get("k"):
                    hatalar.append("önbellek: %s2 = %r" % (k, r["ikinci"].get(k + "2")))
            if r.get("depo", 0) < 4:
                hatalar.append("sessionStorage kaydı %r" % r.get("depo"))
    finally:
        srv.shutdown()
        srv2.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
    out.append(("zemin.js · a/b/c/saydam/CORS'suz + önbellek", "chrome", 5, round(time.time() - t0, 2), "-", hatalar))


# PDF düğmesi (CANLI-MIMARI.md > "İndirilebilir PDF"): varsayılan tasarımda hazır dosya /katalog.pdf (indirilir), gömülü kipte yeni sekmede;
# ?tema= / ?kapak= / ?renk= ile o tasarımın baskı sayfası. /katalog.pdf ve /alacam-katalog.pdf GitHub sürüm dosyasına geçici yönlendirme.
PDF_SURUM_ADRESI = "https://github.com/alacamdagitim/alacam-dagitim-web-katalog/releases/download/katalog-pdf/alacam-dagitim-katalog.pdf"


def pdf_dugmesi_testi(out, tarayici=False):
    import shutil
    import subprocess
    import tempfile
    t0, hatalar = time.time(), []
    vc = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
    yon = {r.get("source"): r for r in vc.get("redirects") or []}
    for kaynak in ("/katalog.pdf", "/alacam-katalog.pdf"):
        r = yon.get(kaynak)
        if not r or r.get("destination") != PDF_SURUM_ADRESI or r.get("permanent") is not False or r.get("statusCode") in (301, 308):
            hatalar.append("vercel.json: %s geçici yönlendirme değil" % kaynak)
    # arama ekleri (eş anlam, oz–ml, yazım hatası) iki görünümde de asıl betikten önce yüklenir
    for sayfa, betik in (("canli/sablon_kitap.html", "kitap.js"), ("site/liste.html", "liste.js")):
        h = (ROOT / sayfa).read_text(encoding="utf-8")
        a, b = h.find('<script src="arama-ek.js" defer>'), h.find('<script src="%s" defer>' % betik)
        if a < 0 or b < 0 or a > b:
            hatalar.append("%s: arama-ek.js %s'ten önce yüklenmiyor" % (sayfa, betik))
    for f in ("site/kitap.js", "site/liste.js"):
        # PDF dosyası fetch ile yoklanmaz (HEAD denemesi indirmeyi geciktiriyordu); kitabın sürüm başlığını soran HEAD ayrı iştir
        if re.search(r'fetch\(\s*[^,)]*(?:PDF|pdf)', (ROOT / f).read_text(encoding="utf-8")):
            hatalar.append(f + ": PDF için HEAD denemesi kaldı")
    n = 0
    if tarayici and Path(ku.CHROME).exists():
        tmp = Path(tempfile.mkdtemp(prefix="katalog-pdf-dugme-"))
        try:
            shutil.copy(ROOT / "canli" / "sablon_kitap.html", tmp / "index.html")
            for f in ("liste.html", "kitap.js", "arama-ek.js", "sepet.js", "tara.js", "telefon.js", "liste.js", "galeri.js", "zemin.js"):
                shutil.copy(ROOT / "site" / f, tmp / f)
            # (sayfa, sorgu, düğmeler, beklenen href parçası, yeni sekme, download)
            vakalar = [("index.html", "?test=iskelet", ("k-pdf",), "/katalog.pdf", False, True),
                       ("index.html", "?test=iskelet&gomulu=1", ("k-pdf",), "/katalog.pdf", True, True),
                       ("index.html", "?test=iskelet&tema=klasik&renk=sakin", ("k-pdf",), "index.html?yazdir=1&tema=klasik&renk=sakin", True, False),
                       ("liste.html", "", ("l-pdf", "l-pb"), "/katalog.pdf", False, True),
                       ("liste.html", "?gomulu=1&g=liste", ("l-pdf", "l-pb"), "/katalog.pdf", True, True),
                       # gömülü kipte liste.html açık istek (g=liste, bant, tür, #/…) olmadan kitaba gider: kitabın PDF düğmesi görünür
                       ("liste.html", "?test=iskelet&gomulu=1", ("k-pdf",), "/katalog.pdf", True, True),
                       ("liste.html", "?kapak=sade", ("l-pdf", "l-pb"), "index.html?yazdir=1&kapak=sade", True, False)]
            for sayfa, sorgu, dugmeler, href, yeni, indir in vakalar:
                res = subprocess.run([ku.CHROME, *CHROME_EK, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + str(tmp / ".profil"),
                                      "--virtual-time-budget=3000", "--dump-dom", (tmp / sayfa).as_uri() + sorgu], capture_output=True, timeout=120)
                dom = res.stdout.decode("utf-8", "replace")
                for dg in dugmeler:
                    n += 1
                    m = re.search(r'<a [^>]*id="%s"[^>]*>' % dg, dom)
                    if not m:
                        hatalar.append("%s%s: #%s yok" % (sayfa, sorgu, dg))
                        continue
                    a = m.group(0)
                    h = re.search(r'href="([^"]*)"', a)
                    h = h.group(1).replace("&amp;", "&") if h else ""
                    ok = (h == href if href.startswith("/") else h.endswith(href)) and ('target="_blank"' in a) == yeni and (" download=" in a) == indir
                    if not ok:
                        hatalar.append("%s%s: #%s %s" % (sayfa, sorgu, dg, a[:200]))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    out.append(("PDF düğmesi · yönlendirme", "pdf", n, round(time.time() - t0, 2), "-", hatalar))


def kapsama_kontrolu(out):
    """Her tema (varsayılan kapak ve paletiyle) bütün ürünleri yerleştirir: içerik sayfalarındaki ürün bağlantılarının kümesi girdideki
    ürün kümesine eşit, boş gövdeli içerik sayfası yok, hiçbir aile ilk göründüğü sayfada "devam" başlığıyla başlamaz.
    (Bir sayfa çizilemezse render_pages yerine boş gövdeli sayfa koyar; 4f0c563'ten beri Seçki, Canlı, Klasik, Vitrin ve Görsel'de
    tür başlığı None dönüyor, tür başlayan sayfalar boş çıkıyordu.)"""
    import urllib.parse
    beklenen = {p["handle"] for p in URUNLER}
    for tema in ku.TEMALAR:
        t0 = time.time()
        hatalar = []
        r = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema=tema)
        bulunan, bos, yetim, gorulen = set(), [], [], set()
        n_ic = 0
        for parca in re.split(r'(?=<section class="sayfa)', r["html"]):
            m = SAYFA_RE.match(parca)
            if not m or m.group(3).startswith("_"):
                continue
            n_ic += 1
            if re.search(r'<div class="body[^"]*"[^>]*>\s*</div>', parca):
                bos.append(int(m.group(1)))
            bulunan |= {urllib.parse.unquote(h) for h in re.findall(r'/products/([^"?#&/]+)', parca)}
            for cls, aile in re.findall(r'<div class="blk ([^"]*)"[^>]*? data-aile="([^"]*)"', parca):
                if aile not in gorulen and "fam--d" in cls.split():
                    yetim.append("%s s%s" % (aile, m.group(1)))
                gorulen.add(aile)
        if bos:
            hatalar.append("boş içerik sayfası %d/%d: %s" % (len(bos), n_ic, bos[:10]))
        if bulunan & beklenen != beklenen:
            eksik = sorted(beklenen - bulunan)
            hatalar.append("yerleşmeyen ürün %d: %s" % (len(eksik), eksik[:5]))
        if yetim:
            hatalar.append("devam ile başlayan aile %d: %s" % (len(yetim), yetim[:5]))
        yc = r.get("yedek_cizim")
        if not isinstance(yc, dict) or yc.get("toplam") != 0:
            hatalar.append("yedek çizim (S2): %s" % json.dumps(yc, ensure_ascii=False)[:200])
        out.append(("kapsama [" + tema + "]", "kitap", r["sayfa_sayisi"], round(time.time() - t0, 2),
                    "%d/%d" % (len(bulunan & beklenen), len(beklenen)), hatalar))


def yedek_sayaci_testi(out):
    """S2: bir blok çizicisi istisna fırlatınca kitap yine çizilir (aynı sayfa sayısı, blok yerinde sade yedek) ve yedek_cizim sayar:
    tür "blok", kimlik ailenin id'si, istisna türü; istisnanın iletisi yazılmaz. Sayaç üretim başına sıfırlanır."""
    t0 = time.time()
    hatalar = []
    temel = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn")
    hedef = {}
    asil = ku.seg_block

    def bozuk(b, R):
        fam = b.get("fam")
        fid = (getattr(fam, "f", None) or {}).get("id")
        if not hedef:
            hedef["id"] = fid
        if fid == hedef["id"]:
            raise KeyError("GIZLI-ILETI")
        return asil(b, R)
    ku.seg_block = bozuk
    try:
        r = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn")
    finally:
        ku.seg_block = asil
    yc = r.get("yedek_cizim") or {}
    if not (yc.get("toplam", 0) >= 1 and (yc.get("tur") or {}).get("blok", 0) == yc.get("toplam")):
        hatalar.append("sayaç artmadı: %s" % json.dumps(yc, ensure_ascii=False)[:200])
    if yc.get("ornek") and (yc["ornek"][0].get("kimlik") != hedef.get("id") or yc["ornek"][0].get("istisna") != "KeyError"):
        hatalar.append("örnek kaydı yanlış: %s" % yc["ornek"][0])
    if "GIZLI-ILETI" in json.dumps(yc, ensure_ascii=False):
        hatalar.append("istisna iletisi yazılmış")
    if len(yc.get("ornek") or []) > ku.YEDEK_ORNEK:
        hatalar.append("örnek sayısı > %d" % ku.YEDEK_ORNEK)
    if r["sayfa_sayisi"] != temel["sayfa_sayisi"] or r["html"].count(' yedek"') < 1:
        hatalar.append("kitap çizilmedi: sayfa %s/%s" % (r["sayfa_sayisi"], temel["sayfa_sayisi"]))
    if (temel.get("yedek_cizim") or {}).get("toplam") != 0 or (ku.kitap_uret(YAPI, URUNLER).get("yedek_cizim") or {}).get("toplam") != 0:
        hatalar.append("sayaç sıfırlanmıyor")
    sys.path.insert(0, str(ROOT))
    from canli import derle
    if derle._yedek_toplam(r) != yc.get("toplam") or derle._yedek_toplam({}) != 0 or derle._yedek_toplam({}, "kitap_uret: X") != 1:
        hatalar.append("derle._yedek_toplam")
    out.append(("yedek çizim sayacı (S2)", "kitap", r["sayfa_sayisi"], round(time.time() - t0, 2), "%s" % yc.get("toplam"), hatalar))


def birlesik_etiket(fam):
    """T3: ailenin bütün sütunları tek tabloda (iki satırlık başlıkla) olsaydı etiket sütununa kalan genişlik (mm)."""
    cols, photo_w = getattr(fam, "ham_cols", (None, None))
    if cols is None:
        return None
    cs = [c for c in cols if (c["key"] == "nm" or any(v not in (None, "") for v in c["vals"])) and c["head"] not in (fam.dropped or [])]
    return ku.BODY_W - photo_w - ku.COL_GO - sum((c["w"] or 0) if c["key"] in ("sku", "nm") else ku.iki_satir_genisligi(c) for c in cs)


# T3: birleşik tabloda etiket sütunu 40 mm'nin altında kaldığı için iki tabloda kalmasına izin verilen aileler: {aile id: ölçülen mm}.
# 4 Aralık 2026 verisiyle boş (8 ailenin hepsi tek tabloda; en dar Rubikap kokteyl bardakları 40,7 mm).
IKI_TABLO_IZIN = {}


def satir_kumesi_testi(out):
    """T3 + sahibin şartı: varsayılan temada kitaba basılan (ürün handle, satır id) çoklu kümesi girdideki satırlara eşit (her satır bir
    kez; "Ölçü ve ambalaj" ikinci tablosu sayılmaz) ve hiçbir aile bir satırı iki tabloda basmaz (yalnız IKI_TABLO_IZIN'deki, birleşik
    tabloda etiketi 40 mm'nin altında kalan aileler hariç)."""
    from collections import Counter, defaultdict
    t0 = time.time()
    hatalar = []
    beklenen = Counter((p.get("handle"), r.get("id")) for p in URUNLER for r in (p.get("rows") or []) if isinstance(r, dict))
    with ku.tema_baglami(None):
        ctx = ku.Ctx(ku.temiz_yapi(YAPI), ku.temiz_urunler(URUNLER))
        pages, _bi, _st, _f = ku.paginate(ctx)
        basilan, tablolar, aileler_ = Counter(), defaultdict(Counter), {}
        for p in pages:
            for b in ku.acik_bloklar(p.get("blocks")):
                fam = b.get("fam")
                if fam is None:
                    continue
                aileler_[fam.f.get("id")] = fam
                tablo = b["seg"].title if b.get("seg") is not None else b["type"]
                rows = [fam.rows[0]] if (b["type"] == "head" and fam.layout == "single") else []
                for u in b.get("units") or []:
                    rows += ([u["row"]] if u.get("row") is not None else []) + list(u.get("rows") or []) + list(u.get("cells") or [])
                    if u.get("mrow"):
                        rows += [r for r in u["mrow"][1].values() if r is not None]
                for r in rows:
                    k = (r.get("handle"), r.get("id"))
                    tablolar[(fam.f.get("id"),) + k][tablo] += 1
                    if tablo != "Ölçü ve ambalaj":
                        basilan[k] += 1
        if basilan != beklenen:
            eksik, fazla = beklenen - basilan, basilan - beklenen
            hatalar.append("basılan satırlar girdiden farklı: eksik %d %s, fazla %d %s" % (sum(eksik.values()), list(eksik)[:3],
                                                                                         sum(fazla.values()), list(fazla)[:3]))
        iki = sorted({k[0] for k, v in tablolar.items() if len(v) > 1})
        for a in iki:
            w = birlesik_etiket(aileler_[a])
            if a not in IKI_TABLO_IZIN:
                hatalar.append("%s satırları iki tabloda basıyor (birleşik tabloda etiket %s mm)" % (a, w if w is None else round(w, 1)))
            elif w is None or w >= 40.0:
                hatalar.append("%s izin listesinde ama birleşik tablo sığıyor (etiket %s mm): listeden çıkarın" % (a, w if w is None else round(w, 1)))
        tek = sum(1 for k, v in tablolar.items() if len(v) == 1 and next(iter(v.values())) > 1 and next(iter(v)) not in ("head",))
        if tek:
            hatalar.append("aynı tabloda iki kez basılan satır: %d" % tek)
    out.append(("satır kümesi (T3) · iki tablolu aile %d: %s" % (len(iki), ", ".join(a.split("-", 1)[-1][:14] for a in iki)), "kitap",
                len(pages), round(time.time() - t0, 2), "%d/%d" % (sum(basilan.values()), sum(beklenen.values())), hatalar))


def gorsel_olcum_testi(out):
    """Görsel ölçüm listelerinin artımlı yenilenmesi (scripts/kapak_gorselleri.py, atmosfer_gorselleri.py; ağ yok): eski ölçüm korunur,
    yalnız yeni görsel eklenir, katalogdan çıkan ya da görseli değişen ürünün kaydı düşer, aynı girdi aynı çıktıyı verir; depodaki
    listeyle yedek veri birleştirildiğinde liste değişmez."""
    import kapak_gorselleri as kg
    import atmosfer_gorselleri as ag
    t0 = time.time()
    hatalar = []
    C = "https://cdn.shopify.com/s/files/1/1/files/"
    eski_dosya = {"kapak": [{"handle": "a", "tur": "T", "gorsel": C + "a.jpg", "puan": 99.0, "kenar": 1.0, "sapma": 0.0, "dolu": 0.3}],
                  "temiz": [{"handle": "a", "gorsel": C + "a.jpg", "puan": 99.0}, {"handle": "b", "gorsel": C + "b.jpg", "puan": 98.0},
                            {"handle": "b2", "gorsel": C + "b.jpg", "puan": 98.0}, {"handle": "eski", "gorsel": C + "eski.jpg", "puan": 97.0}],
                  "elenen": [{"handle": "c", "gorsel": C + "c.jpg", "neden": "kenar beyaz değil 0.50"},
                             {"handle": "d", "gorsel": C + "d.jpg", "neden": "okunamadı: URLError"}]}
    eski, sira = kg.eski_kayitlar(eski_dosya)
    if set(eski) != {C + "a.jpg", C + "b.jpg", C + "eski.jpg", C + "c.jpg"}:
        hatalar.append("eski kayıtlar: %s" % sorted(x[len(C):] for x in eski))        # okunamayan (d) yeniden denenmeli
    ad = [("yeni", "T2", C + "yeni.jpg?width=160"), ("a", "T", C + "a.jpg?width=160&format=jpg"), ("b", "T", C + "b.jpg"), ("b2", "T", C + "b.jpg"),
          ("c", "T3", C + "c2.jpg"), ("d", "T", C + "d.jpg"), ("x", "T", C + "indirilemedi.jpg")]
    yeni = {C + "yeni.jpg": {"gecti": True, "puan": 99.5, "neden": ""}, C + "c2.jpg": {"gecti": False, "puan": -1, "neden": "kenar dokulu 20.0"},
            C + "d.jpg": {"gecti": True, "puan": 90.0, "neden": ""}}
    sonuc = kg.birlestir(eski, sira, ad, yeni)
    cik = kg.cikti(sonuc, 40, len(ad), t0)
    if [m["handle"] for m in cik["temiz"]] != ["yeni", "a", "b", "b2", "d"]:
        hatalar.append("temiz sırası %s" % [m["handle"] for m in cik["temiz"]])
    if [(m["handle"], m["gorsel"]) for m in cik["elenen"]] != [("c", C + "c2.jpg")]:
        hatalar.append("elenen %s" % [(m["handle"], m["gorsel"][len(C):]) for m in cik["elenen"]])
    if any(m["handle"] in ("eski", "x") for m in sonuc):
        hatalar.append("katalogda olmayan ya da ölçülemeyen ürün listede")
    if cik["kapak"][1].get("kenar") != 1.0 or cik["kapak"][0].get("tur") != "T2":
        hatalar.append("kapak ayrıntısı korunmadı")
    cik2 = kg.cikti(kg.birlestir(*kg.eski_kayitlar(cik), ad, {}), 40, len(ad), t0)
    if any(cik2[k] != cik[k] for k in ("kapak", "temiz", "elenen")):
        hatalar.append("ikinci çalışma listeyi değiştirdi")
    # depodaki liste + yedek veri: değişiklik yok (yeni ölçüm olmadan), temiz liste boşalmaz
    dosya = json.loads(kg.OUT.read_text(encoding="utf-8"))
    ad_g = kg.adaylar(URUNLER, 2000)
    e_g, s_g = kg.eski_kayitlar(dosya)
    c_g = kg.cikti(kg.birlestir(e_g, s_g, ad_g, {}), 40, len(ad_g), t0)
    if len(c_g["temiz"]) < 0.8 * len(dosya.get("temiz") or []) or not c_g["temiz"]:
        hatalar.append("depodaki listeyle birleştirme temiz görselleri düşürdü: %d -> %d" % (len(dosya.get("temiz") or []), len(c_g["temiz"])))
    # acil durum kopyası: ürünler aynı ve kopya 7 günden yeniyse yazılmaz
    import yedek_guncelle as yg
    kopya = {"meta": {"zaman": "2026-12-20T08:00:00Z"}, "esitleme": {"sema": 3, "zaman": "x"}, "urunler": [{"handle": "a"}]}
    an = 1797753600.0                                                              # 2026-12-20T08:00:00Z
    for ad_, bek, arg in (("aynı", False, (kopya, [{"handle": "a"}], {"sema": 3}, an + 86400)), ("ürün değişti", True, (kopya, [], {"sema": 3}, an + 60)),
                          ("sema değişti", True, (kopya, [{"handle": "a"}], {"sema": 4}, an + 60)),
                          ("7 gün", True, (kopya, [{"handle": "a"}], {"sema": 3}, an + 7 * 86400)), ("kopya yok", True, (None, [], {}, an))):
        if yg.yazmak_gerek(*arg) is not bek:
            hatalar.append("yedek_guncelle.yazmak_gerek: " + ad_)
    # atmosfer: seçim puan sırasıyla, türden en çok 3, üründen 1; bellekte olmayan aday seçilmez
    olc = {C + "p%d.jpg" % i: {"gecti": True, "puan": 100.0 - i, "gen": 1500} for i in range(6)}
    olc[C + "kalmadi.jpg"] = {"gecti": True, "puan": 500.0, "gen": 1500}
    olc[C + "gecmedi.jpg"] = {"gecti": False, "puan": 400.0}
    ad_a = [("u%d" % i, "T", C + "p%d.jpg?width=160" % i) for i in range(5)] + [("u0", "T", C + "p5.jpg"), ("v", "S", C + "gecmedi.jpg"),
                                                                       ("w", "S", C + "olculmedi.jpg")]
    secim, gecen = ag.sec(ad_a, olc, 60, 3)
    if [m["handle"] for m in secim] != ["u0", "u1", "u2"] or gecen != 6:
        hatalar.append("atmosfer seçimi %s (geçen %d)" % ([m["handle"] for m in secim], gecen))
    # asıl genişlik: tür başlığına küçük kalan fotoğraf atlanır, sıradaki geçer; 90–120 dpi arası yalnız boş kalan yere, en sona
    olc[C + "p0.jpg"]["gen"], olc[C + "p1.jpg"]["gen"], olc[C + "p2.jpg"]["gen"] = 500, 800, None
    secim = ag.sec(ad_a, olc, 60, 3)[0]
    if [m["handle"] for m in secim] != ["u3", "u4", "u0"]:                       # u0: ikinci görseli (p5) yeterli
        hatalar.append("genişlik sınırı: %s" % [m["handle"] for m in secim])
    if [m["handle"] for m in ag.sec(ad_a, olc, 60, 5)[0]] != ["u3", "u4", "u0", "u1"]:
        hatalar.append("genişlik sınırı, son çare sırası")
    if ku.foto_min_px(183, 44) != 865 or ku.foto_min_px(210, 150, 1.9) != ku.foto_min_px(285, 1) or not ku.foto_yeter({}, (183, 44)):
        hatalar.append("foto_min_px / foto_yeter")
    basliklar = {(640, 480): (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x02\x80\x00\x00\x01\xe0",
                              b"\xff\xd8\xff\xe0\x00\x04AB\xff\xc2\x00\x11\x08\x01\xe0\x02\x80\x03",
                              b"RIFF\x00\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00\x7f\x02\x00\xdf\x01\x00",
                              b"GIF89a\x80\x02\xe0\x01"), None: (b"", b"\xff\xd8\xff\xe0\x40\x00", b"<svg>")}
    for bek, l in basliklar.items():
        if any(kg.baslik_olcusu(b) != bek for b in l):
            hatalar.append("görsel başlığı ölçüsü %s: %s" % (bek, [kg.baslik_olcusu(b) for b in l]))
    bellek = json.loads(ag.OLCUM.read_text(encoding="utf-8")).get("olcum") if ag.OLCUM.exists() else None
    if not isinstance(bellek, dict) or not bellek:
        hatalar.append("atmosfer ölçüm belleği yok (veri/kaynak/atmosfer_olcum.json)")
    else:
        liste = json.loads(ag.OUT.read_text(encoding="utf-8")).get("gorseller") or []
        eksik = [x["gorsel"] for x in liste if ku.cdn_base(x["gorsel"]) not in bellek]
        if eksik:
            hatalar.append("atmosfer listesindeki %d görsel bellekte yok" % len(eksik))
    out.append(("görsel ölçüm · artımlı yenileme", "ek", 0, round(time.time() - t0, 2), len(c_g["temiz"]), hatalar))


def pdf_yukleme_testi(out):
    """scripts/pdf_yukle.py (ağ yok, sahte gh): başarılı yolda sabit adlı PDF yalnız iki ad değişikliği arasında yoktur; yükleme, ad
    değişikliği ya da not başarısız olursa yayındaki PDF yerinde kalır; yarım kalmış çalışma onarılır."""
    import contextlib
    import io
    import tempfile
    import pdf_yukle as py
    t0, hatalar = time.time(), []
    AD, YENI, ESKI = "k.pdf", "k-yeni.pdf", "k-eski.pdf"

    class Sahte:
        """Sürüm dosyaları: {kimlik: [ad, içerik]}; boz(kaçıncı istek, argümanlar) -> None | "once" (yapılmadan) | "sonra" (yapılıp yanıt kaybolur)"""
        def __init__(self, dosyalar, boz=lambda n, a: None):
            self.d, self.boz, self.n, self.not_, self.yok = dict(dosyalar), boz, 0, None, []

        def __call__(self, *a):
            self.n += 1
            b = self.boz(self.n, a)
            if b == "once":
                raise py.Hata("HTTP 500")
            sonuc = ""
            adlar = [v[0] for v in self.d.values()]
            if a[0] == "release" and a[1] == "upload":
                ad = Path(a[3]).name
                self.d = {k: v for k, v in self.d.items() if v[0] != ad}
                self.d[max(self.d, default=0) + 1] = [ad, Path(a[3]).read_bytes()]
            elif a[0] == "release" and a[1] == "edit":
                self.not_ = a[-1]
            elif a[0] == "api" and "PATCH" in a:
                k, ad = int(a[3].rsplit("/", 1)[1]), a[-1].split("=", 1)[1]
                if ad in adlar:
                    raise py.Hata("already_exists")
                self.d[k][0] = ad
            elif a[0] == "api" and "DELETE" in a:
                del self.d[int(a[3].rsplit("/", 1)[1])]
            elif a[0] == "api":
                sonuc = json.dumps({"assets": [{"id": k, "name": v[0], "size": len(v[1]), "state": "uploaded"} for k, v in self.d.items()]})
            self.yok.append(AD not in [v[0] for v in self.d.values()])
            if b == "sonra":
                raise py.Hata("EOF")
            return sonuc

    def kos(dosyalar, boz=lambda n, a: None):
        g = Sahte(dosyalar, boz)
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stdout(io.StringIO()):
            yol = Path(t) / "x.pdf"
            yol.write_bytes(b"YENI PDF")
            s = py.Surum("a/b", "e", g, bekle=lambda _s: None)
            try:
                s.degistir(str(yol), AD)
                s.notu_yaz("not")
                h = None
            except py.Hata as ex:
                h = ex
        return g, h, {v[0]: v[1] for v in g.d.values()}

    def patch(ad, kez=99, tur="once"):
        say = []

        def f(_n, a):
            if "PATCH" in a and a[-1] == "name=" + ad and len(say) < kez:
                say.append(1)
                return tur
        return f

    def ilk(kosul, kez):
        say = []

        def f(_n, a):
            if kosul(a) and len(say) < kez:
                say.append(1)
                return "once"
        return f
    E, Y = {1: [AD, b"ESKI"]}, b"YENI PDF"
    yukleme = lambda a: a[1] == "upload"          # noqa: E731
    vakalar = [  # ad, başlangıç, bozulma, hata beklenir, son durum, sabit adın olmadığı istek sayısı en çok
        ("olağan", E, None, False, {AD: Y}, 1),
        ("ilk yayım", {}, None, False, {AD: Y}, 99),
        ("yükleme iki kez 500", E, ilk(yukleme, 2), False, {AD: Y}, 1),
        ("yükleme hiç olmuyor", E, ilk(yukleme, 99), True, {AD: b"ESKI"}, 0),
        ("sürüm notu iki kez 500", E, ilk(lambda a: a[1] == "edit", 2), False, {AD: Y}, 1),
        ("yeni ad verilemiyor", E, patch(AD, 5), True, {AD: b"ESKI", YENI: Y}, 99),
        ("ad değişti, yanıt kayboldu", E, patch(AD, 1, "sonra"), False, {AD: Y}, 1),
        ("önceki çalışma yarıda: sabit ad yok", {1: [ESKI, b"ESKI"], 2: [YENI, b"yarim"]}, None, False, {AD: Y}, 3),
        ("önceki çalışmadan kalan eski", {1: [AD, b"ESKI"], 2: [ESKI, b"cok eski"]}, None, False, {AD: Y}, 1),
        ("eski silinemiyor", E, ilk(lambda a: "DELETE" in a, 99), False, {AD: Y, ESKI: b"ESKI"}, 1)]
    for ad, bas, boz, hata_bek, bek, yok_max in vakalar:
        g, h, son = kos({k: list(v) for k, v in bas.items()}, boz or (lambda n, a: None))
        if bool(h) != hata_bek or son != bek or sum(g.yok) > yok_max or (not hata_bek and g.not_ != "not"):
            hatalar.append("%s: hata=%s son=%s sabit ad yokken istek %d" % (ad, h, son, sum(g.yok)))
    n = py.surum_notu("https://x", {"sayfa": 111, "surum": "6fb495361025c565", "kod": "1600266"}, 7.4, 55.8, "23.12.2026 12:04")
    if not re.search(r"veri sürümü ([0-9a-f]{8,})", n) or not re.search(r"kod sürümü ([0-9a-f]{7,})", n.split("\n")[-1]):
        hatalar.append("sürüm notu biçimi: " + n)
    out.append(("PDF yükleme sırası", "pdf", len(vakalar), round(time.time() - t0, 2), "-", hatalar))


FY_SINIF = re.compile(r'class="(?:[^"]*\s)?fy(?:\s[^"]*)?"')
SE_SINIF = re.compile(r'class="(?:[^"]*\s)?se(?:-b)?(?:\s[^"]*)?"')
SE_CSS = re.compile(r'\.se(?:-b)?(?![\w-])')
LT_TABLO = re.compile(r'<table class="(lt(?: [^"]*)?)">(.*?)</table>', re.S)


def _lt_tablolari(h):
    """-> [(sınıf, thead'in son satırı, [(tr öznitelikleri, tr içi)])]: satırlı / matris tabloları (tr.sg hariç)."""
    out_ = []
    for m in LT_TABLO.finditer(h):
        th = re.search(r"<thead>(.*?)</thead>", m.group(2), re.S)
        son = re.findall(r"<tr[^>]*>(.*?)</tr>", th.group(1), re.S)[-1] if th else ""
        tb = re.search(r"<tbody>(.*?)</tbody>", m.group(2), re.S)
        satir = [(a, b) for a, b in re.findall(r"<tr([^>]*)>(.*?)</tr>", tb.group(1) if tb else "", re.S)
                 if not re.search(r'class="sg[ "]', a)]
        out_.append((m.group(1), son, satir))
    return out_


def fiyat_duzeni_testi(out):
    """Toptan fiyat yeri. Herkese açık düzen: sipariş verilebilen her öğe (satırlı tablo satırı, matris hücresi, tek ürün satırı) varyant
    kimliğini taşır (data-v; kimlik kümesi = girdideki satırlar), fy sınıflı öğe ve CSS kuralı yok. Fiyatlı düzen (fiyat=True): her
    satırlı tablonun başlığında th.fy "Fiyat" ve her satırında bağlantı okundan hemen önce BOŞ td.fy (data-v satırınkiyle aynı),
    matris yok, her tek ürün satırında span.fy; önbellek anahtarları ayrı. Varyant kimliği kuralı (Ctx.varyant).
    Sepet düğmesi (yalnız fiyatlı): her satırın son hücresi tek bir td.se (okun ardında), satırın data-v'si varsa içinde tek
    button.se-b, yoksa boş; başlığın son hücresi th.se; tek ürün satırında span.fy'nin ardında button.se-b (kimlik varsa).
    Herkese açık düzende se sınıflı öğe ve .se / .se-b CSS kuralı yok."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from canli import derle
    t0 = time.time()
    hatalar = []
    kimlikler = {str(r.get("id")) for p in URUNLER for r in (p.get("rows") or []) if isinstance(r, dict)}
    sayi = {}
    for tema in (None, "klasik"):
        ad = tema or "varsayılan"
        acik = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema=tema)
        fy = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn", tema=tema, fiyat=True)
        sa = wu.site_uret(YAPI, URUNLER, tema=tema)
        sf = wu.site_uret(YAPI, URUNLER, tema=tema, fiyat=True)
        acik_parca = [("kitap", acik["html"])] + [("liste " + k, v) for k, v in sa.items() if k == "ana" or k.startswith("bant-")]
        fy_parca = [("kitap", fy["html"])] + [("liste " + k, v) for k, v in sf.items() if k == "ana" or k.startswith("bant-")]
        # herkese açık: fy yok, data-v her öğede
        for yer, h in acik_parca:
            if FY_SINIF.search(h):
                hatalar.append("%s · %s: herkese açık düzende fy sınıflı öğe" % (ad, yer))
            if SE_SINIF.search(h):
                hatalar.append("%s · %s: herkese açık düzende sepet düğmesi (se)" % (ad, yer))
        # süzgeç dizini düzenden bağımsız: fiyatlı düzenin parçalarındaki data-u aynı birimleri gösterir
        if sa.get("suz") != sf.get("suz"):
            hatalar.append("%s: süzgeç dizini fiyatlı düzende farklı" % ad)
        hatalar += ["%s · fiyatlı · %s" % (ad, x) for x in suzgec_hatalari(sf, ku.temiz_yapi(YAPI))]
        if ".fy" in acik["css"] or ".fy" in sa["css"]:
            hatalar.append("%s: herkese açık CSS'te .fy kuralı" % ad)
        if SE_CSS.search(acik["css"]) or SE_CSS.search(sa["css"]):
            hatalar.append("%s: herkese açık CSS'te .se kuralı" % ad)
        for gorunum, parcalar in (("kitap", acik_parca[:1]), ("liste", acik_parca[1:])):
            h = "".join(x for _y, x in parcalar)
            eksik = 0
            for _cls, _son, satirlar in _lt_tablolari(h):
                eksik += sum(1 for a, _b in satirlar if "data-v=" not in a and 'class="mc"' not in _b)
            eksik += len(re.findall(r'<td class="mc"><a', h))
            eksik += len(re.findall(r'<(?:div class="blk (?:dar )?fam fam--s|article class="fm fm--s")(?:(?!data-v=)[^>])*>', h))
            gorulen = set(re.findall(r' data-v="([0-9]+)"', h))
            if eksik:
                hatalar.append("%s · %s: data-v taşımayan sipariş öğesi %d" % (ad, gorunum, eksik))
            if tema is None and gorulen != kimlikler:
                hatalar.append("%s · %s: data-v kümesi girdiden farklı (eksik %d, fazla %d)" % (ad, gorunum, len(kimlikler - gorulen),
                                                                                         len(gorulen - kimlikler)))
            sayi[(ad, gorunum)] = len(gorulen)
        # fiyatlı: her satırlı tabloda başlık ve boş hücre, matris yok, tek ürün satırında fiyat yeri
        for yer, h in fy_parca:
            n_tablo = n_satir = 0
            for cls, son, satirlar in _lt_tablolari(h):
                if "lt--mx" in cls or " mx" in cls:
                    hatalar.append("%s · %s: fiyatlı düzende matris" % (ad, yer))
                    continue
                n_tablo += 1
                if son and not re.search(r'<th class="fy" scope="col">Fiyat</th><th (?:class="go"|scope="col" class="go")', son):
                    hatalar.append("%s · %s: fiyat başlığı yok ya da yerinde değil: %s" % (ad, yer, son[-160:]))
                if son and not re.search(r'<th (?:class="se"|scope="col" class="se")>(?:<span class="vh">[^<]+</span>)?</th>\s*$', son):
                    hatalar.append("%s · %s: sepet başlığı (th.se) yok ya da sonda değil: %s" % (ad, yer, son[-160:]))
                for a, b in satirlar:
                    n_satir += 1
                    hucre = re.findall(r'<td class="fy"([^>]*)>(.*?)</td>', b, re.S)
                    v = re.search(r'data-v="([0-9]+)"', a)
                    if len(hucre) != 1 or not re.search(r'<td class="fy"[^>]*></td><td class="go"', b):
                        hatalar.append("%s · %s: satırda fiyat hücresi %d (okun önünde değil): %s" % (ad, yer, len(hucre), b[-120:]))
                    elif hucre[0][1]:
                        hatalar.append("%s · %s: fiyat hücresi boş değil" % (ad, yer))
                    elif (re.search(r'data-v="([0-9]+)"', hucre[0][0]) or v) and (
                            (re.search(r'data-v="([0-9]+)"', hucre[0][0]) or [None, None])[1] != (v.group(1) if v else None)):
                        hatalar.append("%s · %s: fiyat hücresinin data-v'si satırınkinden farklı" % (ad, yer))
                    se = re.search(r'<td class="se">((?:(?!</td>).)*)</td>\s*$', b, re.S)
                    beklenen = '<button type="button" class="se-b" aria-label="Listeye ekle"><svg class="ik"' if v else None
                    if b.count('class="se"') != 1 or not se:
                        hatalar.append("%s · %s: satırın sonunda tek td.se yok: %s" % (ad, yer, b[-120:]))
                    elif (se.group(1).count("<button") != (1 if v else 0) or (v and not se.group(1).startswith(beklenen))
                          or "se-b" in se.group(1) and not v):
                        hatalar.append("%s · %s: td.se içeriği satırın kimliğine uymuyor (data-v %s): %s" % (ad, yer, bool(v), se.group(1)[:80]))
            tek = len(re.findall(r'<(?:div class="blk (?:dar )?fam fam--s|article class="fm fm--s")', h))
            tek_fy = len(re.findall(r'<span class="fy"(?: data-v="[0-9]+")?></span>', h))
            if tek != tek_fy:
                hatalar.append("%s · %s: tek ürün satırı %d, fiyat yeri %d" % (ad, yer, tek, tek_fy))
            tek_v = len(re.findall(r'<span class="fy" data-v="[0-9]+"></span><button type="button" class="se-b" aria-label="Listeye ekle">', h))
            if tek_v != len(re.findall(r'<span class="fy" data-v="[0-9]+"></span>', h)) or \
                    len(re.findall(r'<span class="fy"></span><button', h)):
                hatalar.append("%s · %s: tek ürün satırında sepet düğmesi fiyat yerinin ardında değil" % (ad, yer))
            if yer == "kitap":
                sayi[(ad, "fiyatlı tablo")] = n_tablo
                sayi[(ad, "fiyatlı satır")] = n_satir
        if ".lt td.fy" not in fy["css"] or ".lt td.fy" not in sf["css"]:
            hatalar.append("%s: fiyatlı CSS'te .fy kuralı yok" % ad)
        if ".se-b{" not in fy["css"] or ".se-b{" not in sf["css"]:
            hatalar.append("%s: fiyatlı CSS'te .se-b kuralı yok" % ad)
        if re.search("[\u2190-\u21ff\u2b00-\u2bff\U0001F300-\U0001FAFF]", "".join(x for _y, x in fy_parca) + fy["css"] + sf["css"]):
            hatalar.append("%s: fiyatlı düzende ok karakteri ya da emoji" % ad)
        if (fy.get("yedek_cizim") or {}).get("toplam"):
            hatalar.append("%s: fiyatlı kitapta yedek çizim %s" % (ad, fy["yedek_cizim"]))
        sayi[(ad, "sayfa")] = "%d -> %d" % (acik["sayfa_sayisi"], fy["sayfa_sayisi"])
    # varyant kimliği kuralı: yalnız rakam, Shopify verisi, normalleştirme yedeği değil, ürün kimliği değil
    ur = [{"handle": "a", "source": "shopify", "rows": [{"id": "111"}, {"id": "gid-x"}]}, {"handle": "b", "source": "yedek", "rows": [{"id": "222"}]},
          {"handle": "c", "source": "shopify", "_hata": "normalleştirme", "rows": [{"id": "333"}]},
          {"handle": "d", "source": "shopify", "rows": [{"id": "444"}]}]
    ctx = ku.Ctx({"bolumler": []}, ur, urun_kimlikleri={"444"})
    got = [ctx.varyant({"id": k}) for k in ("111", "gid-x", "222", "333", "444", "999")]
    if got != ["111", None, None, None, None, None]:
        hatalar.append("Ctx.varyant: %s" % got)
    # önbellek anahtarları ayrı
    if derle.anahtar() == derle.anahtar(fiyat=True) or not derle.anahtar(fiyat=True).endswith("|f"):
        hatalar.append("derle.anahtar fiyatlı düzeni ayırmıyor")
    v = {"urunler": URUNLER, "kaynak": "yedek", "surum": "test-fiyat-1"}
    try:
        k1, k2 = derle.kitap(v), derle.kitap(v, fiyat=True)
        n = next(i for i in range(1, 9) if derle.bant(v, i) is not None)
        s1, s2 = derle.bant(v, n), derle.bant(v, n, fiyat=True)
        anah = [k for k in derle._onbellek if k[1] == "test-fiyat-1"]
        if len([k for k in anah if k[0].startswith("kitap:")]) != 2 or len([k for k in anah if k[0].startswith("site:")]) != 2:
            hatalar.append("derle önbelleği: %s" % anah)
        if FY_SINIF.search(k1["html"] + s1) or not FY_SINIF.search(k2["html"]) or not FY_SINIF.search(s2):
            hatalar.append("derle: fiyatlı / herkese açık düzen karıştı")
    finally:
        for k in [k for k in derle._onbellek if k[1] == "test-fiyat-1"]:
            derle._onbellek.pop(k, None)
    out.append(("fiyat yeri (data-v, ?f=1)", "ek", sayi.get(("varsayılan", "sayfa"), 0), round(time.time() - t0, 2),
                "%s/%s" % (sayi.get(("varsayılan", "fiyatlı tablo")), sayi.get(("varsayılan", "fiyatlı satır"))), hatalar))


def katalog_yili_testi(out):
    """T9: katalog yılı tasarim.json > katalog_yili'dan; yoksa İstanbul saatiyle Ekim–Aralık'ta gelecek yıl. Kitapta ve liste
    görünümünde yıl elle yazılmaz (başka bir yıl verilince 2027 hiçbir yerde kalmaz)."""
    import datetime as dt
    t0 = time.time()
    hatalar = []
    asil = ku._tasarim_ayar
    try:
        ku._tasarim_ayar = lambda: {}
        for gun, bek in (((2026, 9, 30), "2026"), ((2026, 10, 1), "2027"), ((2026, 12, 31), "2027"), ((2027, 1, 1), "2027")):
            if ku.katalog_yili(dt.datetime(*gun)) != bek:
                hatalar.append("varsayılan yıl %s -> %s" % (gun, ku.katalog_yili(dt.datetime(*gun))))
        ku._tasarim_ayar = lambda: dict(asil(), katalog_yili="2031")
        if ku.katalog_yili() != "2031":
            hatalar.append("tasarim.json yılı okunmadı")
        r = ku.kitap_uret(YAPI, URUNLER, gorsel="cdn")
        s = wu.site_uret(YAPI, URUNLER)
        kapak = re.split(r'(?=<section class="sayfa)', r["html"])[1]
        if "2031" not in kapak or "Kataloğu 2027" in r["html"]:
            hatalar.append("kitapta yıl: kapakta 2031 %s, 'Kataloğu 2027' %d" % ("2031" in kapak, r["html"].count("Kataloğu 2027")))
        if 'data-katalog-yili="2031"' not in s["ana"] or "Ürün Kataloğu 2031" not in s["ana"]:
            hatalar.append("liste görünümünde yıl yok")
    finally:
        ku._tasarim_ayar = asil
    out.append(("katalog yılı (T9)", "ek", 0, round(time.time() - t0, 2), "-", hatalar))


def main():
    before = {p: p.stat().st_mtime for p in (ROOT / "cikti").glob("*") if p.is_file()}
    out = []
    for ad, yf, ur in VAKALAR:
        y = yf()
        if ur is None and isinstance(y, tuple):
            y, ur = y
        temalar = [None] + ([t for t in ku.TEMA_SIRASI if t != ku.varsayilan_tema()] if ad in TEMA_VAKALARI else [])
        if ad in ("gerçek yapı", "150 tür", "türü/markası boş ürün"):
            temalar += ["secki|serit|gecis", "secki|kartlar|marka", "canli|sade|sakin", "klasik|serit|canli"]
        for tema in temalar:
            for fn in (kontrol_kitap, kontrol_site):
                try:
                    fn(ad, y, ur, out, tema)
                except Exception as ex:      # üreticinin kendisi istisna fırlatmamalı
                    out.append((ad, fn.__name__, 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        ek_kontroller(out)
        bant_sonu_kontrolu(out)
    except Exception as ex:
        out.append(("ek kontroller", "ek", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        kapsama_kontrolu(out)
    except Exception as ex:
        out.append(("kapsama", "kitap", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        satir_kumesi_testi(out)
    except Exception as ex:
        out.append(("satır kümesi", "kitap", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        fiyat_duzeni_testi(out)
    except Exception as ex:
        out.append(("fiyat yeri", "ek", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        katalog_yili_testi(out)
    except Exception as ex:
        out.append(("katalog yılı", "ek", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        gorsel_olcum_testi(out)
    except Exception as ex:
        out.append(("görsel ölçüm", "ek", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        yedek_sayaci_testi(out)
    except Exception as ex:
        out.append(("yedek çizim sayacı", "kitap", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        atmosfer_v2_kontrolleri(out)
    except Exception as ex:
        out.append(("atmosfer v3", "v3", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        pdf_dugmesi_testi(out, "--tarayici" in sys.argv)
    except Exception as ex:
        out.append(("PDF düğmesi", "pdf", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    try:
        pdf_yukleme_testi(out)
    except Exception as ex:
        out.append(("PDF yükleme sırası", "pdf", 0, 0, 0, ["İSTİSNA: %r" % ex]))
    if "--tarayici" in sys.argv:
        try:
            zemin_testi(out)
        except Exception as ex:
            out.append(("zemin.js", "chrome", 0, 0, 0, ["İSTİSNA: %r" % ex]))
        tarayici_denetimi(out)
    after = {p: p.stat().st_mtime for p in (ROOT / "cikti").glob("*") if p.is_file()}
    bad = 0
    print("%-38s %-6s %7s %7s %9s  %s" % ("vaka", "işlev", "sayfa", "sn", "satır", "sonuç"))
    for ad, fn, n, dt, rows, h in out:
        bad += bool(h)
        print("%-38s %-6s %7s %7s %9s  %s" % (ad, fn, n, dt, rows, "tamam" if not h else "; ".join(h[:4])))
    if before != after:
        print("HATA: cikti/ altında dosya değişti")
        bad += 1
    print("sonuç:", "BAŞARILI" if not bad else "%d HATA" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
