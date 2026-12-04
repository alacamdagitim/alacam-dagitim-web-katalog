"""Katalog PDF'ini telefona uygun boya indirir (scripts/pdf_uret.mjs çıktısı için).

Chrome ürün görsellerini (Shopify CDN'den WebP) PDF'e sıkıştırılmamış piksel (Flate) olarak yazar: ~150 sayfa ~70 MB.
Bu betik yalnız görselleri yeniden yazar; yazı, vektör çizimler ve QR kodları (SVG -> vektör) ve gömülü yazı tipleri olduğu gibi kalır:
  · her görselin sayfadaki en büyük çizim boyutundan etkin çözünürlüğü hesaplanır; HEDEF_DPI x 1,5'ten yüksekse HEDEF_DPI'ya küçültülür,
  · saydamlık maskesi olmayan görseller JPEG (kalite JPEG_KALITE) olur (yalnız küçülüyorsa),
  · saydamlık maskeli görseller (logo, kesik PNG) küçültülür ama kayıpsız (Flate) kalır, maske de aynı boya iner.
Sonra kullanılmayan nesneler atılır, aynı akışlar birleştirilir. Sayfa sayısı değişirse, bir sayfada gömülü olmayan yazı tipi
kalırsa ya da yer imleri / iç bağlantılar (pdf_gezinme.py) kaybolduysa çıkış kodu 1 (yayımlanmaz).

Kullanım: python3 scripts/pdf_sikistir.py GIRDI.pdf CIKTI.pdf [--dpi 150] [--kalite 80] [--ornek KLASOR 1,5,60]
Bağımlılık: PyMuPDF (pip install pymupdf).
"""
import sys
import time
from pathlib import Path

import pymupdf as fitz

HEDEF_DPI = 150
JPEG_KALITE = 80


def arg(ad, varsayilan=None):
    a = sys.argv
    return a[a.index("--" + ad) + 1] if "--" + ad in a and a.index("--" + ad) + 1 < len(a) else varsayilan


def gomulu_degil(doc):
    """Gömülü olmayan yazı tipleri (Type3 kendi çizimini taşır, sayılmaz)."""
    eksik = set()
    for pno in range(len(doc)):
        for xref, ext, tip, ad, *_ in doc.get_page_fonts(pno):
            if tip != "Type3" and ext in ("n/a", ""):
                eksik.add(ad)
    return eksik


def sikistir(girdi, cikti, dpi=HEDEF_DPI, kalite=JPEG_KALITE):
    t0 = time.time()
    doc = fitz.open(girdi)
    n0 = len(doc)
    # her görselin sayfadaki en büyük çizim boyutu (pt)
    boy = {}
    for page in doc:
        for im in page.get_images(full=True):
            xref = im[0]
            for r in page.get_image_rects(xref):
                w, h = boy.get(xref, (0, 0))
                boy[xref] = (max(w, r.width), max(h, r.height))
    sayac = {"jpeg": 0, "kucuk": 0, "maskeli": 0, "ayni": 0}
    for xref, (gw, gh) in boy.items():
        if gw <= 0 or gh <= 0:
            continue
        tanim = doc.xref_object(xref, compressed=True)
        if "/DCTDecode" in tanim or "/JPXDecode" in tanim:
            sayac["ayni"] += 1
            continue
        try:
            pix = fitz.Pixmap(doc, xref)
        except Exception:
            sayac["ayni"] += 1
            continue
        if pix.n - pix.alpha not in (1, 3) or pix.colorspace is None:
            sayac["ayni"] += 1
            continue
        etkin = max(pix.width / (gw / 72), pix.height / (gh / 72))
        oran = dpi / etkin if etkin > dpi * 1.5 else 1.0
        w, h = max(1, round(pix.width * oran)), max(1, round(pix.height * oran))
        if oran < 1:
            pix = fitz.Pixmap(pix, w, h, None)
        smask = doc.xref_get_key(xref, "SMask")
        eski = len(doc.xref_stream_raw(xref))
        if smask[0] == "xref":
            # saydam görsel: kayıpsız kalır, yalnız küçülür; maske de aynı boya
            if oran >= 1:
                sayac["ayni"] += 1
                continue
            mx = int(smask[1].split()[0])
            m = fitz.Pixmap(doc, mx)
            m = fitz.Pixmap(m, w, h, None)
            if pix.alpha:
                pix = fitz.Pixmap(pix, 0)
            renk = "/DeviceGray" if pix.n == 1 else "/DeviceRGB"
            doc.update_stream(xref, pix.samples, compress=True)
            for k, v in (("Width", str(w)), ("Height", str(h)), ("BitsPerComponent", "8"), ("DecodeParms", "null"),
                         ("ColorSpace", renk), ("Decode", "null")):
                doc.xref_set_key(xref, k, v)
            doc.update_stream(mx, m.samples, compress=True)
            for k, v in (("Width", str(w)), ("Height", str(h)), ("BitsPerComponent", "8"), ("DecodeParms", "null")):
                doc.xref_set_key(mx, k, v)
            sayac["maskeli"] += 1
            continue
        if pix.alpha:
            pix = fitz.Pixmap(pix, 0)
        jpg = pix.tobytes("jpeg", jpg_quality=kalite)
        if len(jpg) >= eski * 0.9 and oran >= 1:
            sayac["ayni"] += 1
            continue
        doc.update_stream(xref, jpg, compress=False)
        renk = "/DeviceGray" if pix.n == 1 else "/DeviceRGB"
        for k, v in (("Filter", "/DCTDecode"), ("DecodeParms", "null"), ("Width", str(pix.width)), ("Height", str(pix.height)),
                     ("BitsPerComponent", "8"), ("ColorSpace", renk), ("Decode", "null")):
            doc.xref_set_key(xref, k, v)
        sayac["jpeg" if oran >= 1 else "kucuk"] += 1
    doc.save(cikti, garbage=4, deflate=True, deflate_fonts=True, use_objstms=1)
    doc.close()
    son = fitz.open(cikti)
    n1, eksik = len(son), gomulu_degil(son)
    son.close()
    return {"sayfa_once": n0, "sayfa_sonra": n1, "gomulu_olmayan_yazi_tipi": sorted(eksik), "gorsel": sayac,
            "boyut_once": Path(girdi).stat().st_size, "boyut_sonra": Path(cikti).stat().st_size, "sure_sn": round(time.time() - t0, 1)}


def ornekler(pdf, klasor, sayfalar, dpi=110):
    Path(klasor).mkdir(parents=True, exist_ok=True)
    doc = fitz.open(pdf)
    for s in sayfalar:
        if 1 <= s <= len(doc):
            doc[s - 1].get_pixmap(dpi=dpi).save(str(Path(klasor) / ("%s-s%03d.png" % (Path(pdf).stem, s))))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    girdi, cikti = sys.argv[1], sys.argv[2]
    r = sikistir(girdi, cikti, int(arg("dpi", HEDEF_DPI)), int(arg("kalite", JPEG_KALITE)))
    mb = lambda b: "%.1f MB" % (b / 1048576)
    print("sıkıştırma: %s -> %s, %d sayfa, görsel %s, %s sn" % (mb(r["boyut_once"]), mb(r["boyut_sonra"]), r["sayfa_sonra"], r["gorsel"], r["sure_sn"]))
    hata = []
    if r["sayfa_sonra"] != r["sayfa_once"]:
        hata.append("sayfa sayısı değişti: %d -> %d" % (r["sayfa_once"], r["sayfa_sonra"]))
    if r["gomulu_olmayan_yazi_tipi"]:
        hata.append("gömülü olmayan yazı tipi: " + ", ".join(r["gomulu_olmayan_yazi_tipi"]))
    # gezinme (pdf_gezinme.py, üretici ekler) sıkıştırmadan sonra da yerinde olmalı: yer imi ve iç bağlantı
    from pdf_gezinme import dogrula
    g = dogrula(cikti)
    print("gezinme: yer imi %d (düzey 1: %d, düzey 2: %d), iç bağlantı %d, dış bağlantı %d, başlık %r" % (
        g["yer_imi"], g["yer_imi_d1"], g["yer_imi_d2"], g["ic_baglanti"], g["dis_baglanti"], g["baslik"]))
    hata += g["hatalar"]
    if arg("ornek"):
        ornekler(cikti, arg("ornek"), [int(x) for x in sys.argv[sys.argv.index("--ornek") + 2].split(",")] if len(sys.argv) > sys.argv.index("--ornek") + 2 else [1])
    if hata:
        print("YAYIMLANMADI: " + "; ".join(hata))
        sys.exit(1)


if __name__ == "__main__":
    main()
