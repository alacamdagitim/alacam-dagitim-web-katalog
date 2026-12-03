#!/usr/bin/env python3
"""Sayfa üreticilerinin dayanıklılık sınaması.

Çalıştırma (proje kökünden):
    python3 -I scripts/test_ureticiler.py

katalog_uret.kitap_uret ve web_uret.site_uret gerçek yapıyla ve bozulmuş yapılarla çağrılır.
Beklenen: hiçbir durumda istisna yok, sayfa sayısı geçerli (kapak + içindekiler + her bölüm için açılış
+ sipariş sayfası en az), her A4 sayfa sözleşmedeki kabı taşır, hiçbir satır kaybolmaz, dosya yazılmaz.
Python 3.9, yalnızca standart kütüphane.
"""
import copy
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import katalog_uret as ku   # noqa: E402
import web_uret as wu       # noqa: E402

YAPI = json.loads((ROOT / "veri" / "katalog_yapi.json").read_text(encoding="utf-8"))
URUNLER = json.loads((ROOT / "veri" / "katalog.json").read_text(encoding="utf-8"))["products"]

SAYFA_RE = re.compile(r'<section class="sayfa[^"]*" id="s(\d+)" data-no="(\d+)" data-bolum="([^"]*)" style="--bolum:(#[0-9A-Fa-f]{6})')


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


def kontrol_kitap(ad, y, urunler, out):
    t0 = time.time()
    r = ku.kitap_uret(y, urunler, gorsel="cdn")
    dt = time.time() - t0
    hatalar = []
    for k in ("html", "css", "sayfa_sayisi", "dizin", "aileler"):
        if k not in r:
            hatalar.append("anahtar yok: " + k)
    n_rows, n_secs = satir_sayisi(y)
    pages = SAYFA_RE.findall(r["html"])
    n = r["sayfa_sayisi"]
    if n < 3 + n_secs:
        hatalar.append("sayfa sayısı az: %d (bölüm %d)" % (n, n_secs))
    if len(pages) != n:
        hatalar.append("kap sayısı %d != sayfa_sayisi %d" % (len(pages), n))
    if [int(p[0]) for p in pages] != list(range(1, n + 1)) or any(p[0] != p[1] for p in pages):
        hatalar.append("sayfa numaraları sıralı değil")
    if pages and (pages[0][2] != "kapak" or pages[1][2] != "icindekiler" or pages[-1][2] != "siparis"):
        hatalar.append("kapak/içindekiler/sipariş yerinde değil")
    if len(r["dizin"]) != n_secs:
        hatalar.append("dizin %d != bölüm %d" % (len(r["dizin"]), n_secs))
    for d in r["dizin"]:
        if not (1 <= d["sayfa"] <= n) or not ku.renk_gecerli(d["renk"]):
            hatalar.append("dizin girdisi geçersiz: " + d["no"])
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


def kontrol_site(ad, y, urunler, out):
    t0 = time.time()
    r = wu.site_uret(y, urunler)
    dt = time.time() - t0
    hatalar = []
    for k in ("ana", "arama", "css"):
        if k not in r:
            hatalar.append("anahtar yok: " + k)
    t = ku.temiz_yapi(y)
    for s in t["bolumler"]:
        if "bolum-" + s["no"] not in r:
            hatalar.append("bölüm parçası yok: " + s["no"])
    try:
        idx = json.loads(r["arama"])
        n_rows, _ = satir_sayisi(y)
        if len(idx["r"]) != n_rows:
            hatalar.append("arama dizini satır %d != %d" % (len(idx["r"]), n_rows))
    except Exception as ex:
        hatalar.append("arama JSON değil: %s" % ex)
    rows = sum(len(re.findall(r'class="r[" ]|class="vc r"|class="r"', v)) for k, v in r.items() if k.startswith("bolum-"))
    out.append((ad, "site", len([k for k in r if k.startswith("bolum-")]), round(dt, 2), rows, hatalar))


def main():
    before = {p: p.stat().st_mtime for p in (ROOT / "cikti").glob("*") if p.is_file()}
    out = []
    for ad, yf, ur in VAKALAR:
        y = yf()
        for fn in (kontrol_kitap, kontrol_site):
            try:
                fn(ad, y, ur, out)
            except Exception as ex:      # üreticinin kendisi istisna fırlatmamalı
                out.append((ad, fn.__name__, 0, 0, 0, ["İSTİSNA: %r" % ex]))
    after = {p: p.stat().st_mtime for p in (ROOT / "cikti").glob("*") if p.is_file()}
    bad = 0
    print("%-28s %-6s %7s %7s %7s  %s" % ("vaka", "işlev", "sayfa", "sn", "satır", "sonuç"))
    for ad, fn, n, dt, rows, h in out:
        bad += bool(h)
        print("%-28s %-6s %7s %7s %7s  %s" % (ad, fn, n, dt, rows, "tamam" if not h else "; ".join(h[:4])))
    if before != after:
        print("HATA: cikti/ altında dosya değişti")
        bad += 1
    print("sonuç:", "BAŞARILI" if not bad else "%d HATA" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
