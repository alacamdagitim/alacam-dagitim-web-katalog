"""Katalog PDF'ine gezinme ekler (scripts/pdf_uret.mjs çağırır; PDF yerinde güncellenir).

  · Yer imleri (outline): "İçindekiler", her harf bandı (düzey 1) ve bandın türleri (düzey 2), "Marka dizini", "Sipariş".
    Kaynak kitabın kendi dizini: görüntüleyicinin AlacamKitap.gezinme() çıktısı (?p=kitap > dizin / bantlar / ozel).
  · İç bağlantılar: Chrome <a href="#sN"> bağlantılarını (baskıda sayfa kimliği id="sN") iç bağlantı olarak yazar. Hiç iç bağlantı
    çıkmazsa sayfadan ölçülen bağlantı kutularından (gezinme JSON'undaki "baglantilar") bağlantı açıklamaları eklenir.
  · Belge bilgisi: başlık "Alaçam Dağıtım Ürün Kataloğu · <gün Ay yıl>" (İstanbul saati), yazar "Alaçam Dağıtım".
Yer imi yoksa ya da iç bağlantı sayısı 0 ise çıkış kodu 1 (yayımlanmaz). Sonuç sayıları stdout'a tek satır JSON.

Kullanım: python3 scripts/pdf_gezinme.py KATALOG.pdf GEZINME.json [CIKTI.pdf]
Bağımlılık: PyMuPDF.
"""
import json
import sys
from datetime import datetime, timedelta, timezone

import pymupdf as fitz

AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
YAZAR = "Alaçam Dağıtım"
MM = 72 / 25.4


def istanbul_bugun():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/Istanbul"))
    except Exception:
        return datetime.now(timezone(timedelta(hours=3)))     # İstanbul yaz saati uygulamıyor (UTC+3)


def baslik(t=None):
    t = t or istanbul_bugun()
    return "Alaçam Dağıtım Ürün Kataloğu · %d %s %d" % (t.day, AYLAR[t.month - 1], t.year)


def yer_imleri(g, n):
    """-> PyMuPDF set_toc listesi [[düzey, başlık, sayfa], …], sayfa sırasıyla."""
    def gecerli(s):
        try:
            s = int(s)
        except (TypeError, ValueError):
            return 0
        return s if 1 <= s <= n else 0
    ozel = g.get("ozel") or {}
    ust = []    # (sayfa, sıra, [girdiler])
    if gecerli(ozel.get("icindekiler")):
        ust.append((gecerli(ozel["icindekiler"]), 0, [[1, "İçindekiler", gecerli(ozel["icindekiler"])]]))
    if gecerli(ozel.get("nasil")) and ozel.get("nasil") != ozel.get("icindekiler"):
        ust.append((gecerli(ozel["nasil"]), 1, [[1, "Bu katalog nasıl okunur", gecerli(ozel["nasil"])]]))
    for b in g.get("bantlar") or []:
        s = gecerli(b.get("sayfa"))
        if not s:
            continue
        alt = [[2, str(t.get("ad") or t.get("no") or ""), gecerli(t.get("sayfa"))] for t in b.get("turler") or [] if gecerli(t.get("sayfa"))]
        alt.sort(key=lambda x: x[2])
        ust.append((s, 2, [[1, str(b.get("etiket") or b.get("no")), s]] + alt))
    if gecerli(ozel.get("markalar")):
        ust.append((gecerli(ozel["markalar"]), 3, [[1, "Marka dizini", gecerli(ozel["markalar"])]]))
    if gecerli(ozel.get("siparis")):
        ust.append((gecerli(ozel["siparis"]), 4, [[1, "Sipariş", gecerli(ozel["siparis"])]]))
    ust.sort(key=lambda x: (x[0], x[1]))
    return [girdi for _s, _k, gs in ust for girdi in gs]


def ic_baglantilar(doc):
    n = 0
    for page in doc:
        for l in page.get_links():
            if l.get("kind") in (fitz.LINK_GOTO, fitz.LINK_NAMED):
                n += 1
    return n


def dis_baglantilar(doc):
    return sum(1 for page in doc for l in page.get_links() if l.get("kind") == fitz.LINK_URI)


def baglanti_ekle(doc, baglantilar):
    """Sayfadan ölçülen kutular: [[kaynak sayfa, hedef sayfa, x, y, w, h (mm, sayfanın sol üstünden)], …]."""
    n = 0
    for k in baglantilar or []:
        try:
            s, hedef, x, y, w, h = (float(v) for v in k)
        except (TypeError, ValueError):
            continue
        s, hedef = int(s), int(hedef)
        if not (1 <= s <= len(doc) and 1 <= hedef <= len(doc)) or w <= 0 or h <= 0:
            continue
        doc[s - 1].insert_link({"kind": fitz.LINK_GOTO, "page": hedef - 1, "from": fitz.Rect(x * MM, y * MM, (x + w) * MM, (y + h) * MM),
                                "to": fitz.Point(0, 0), "zoom": 0})
        n += 1
    return n


def gezinme_ekle(girdi, gezinme, cikti=None):
    g = json.loads(open(gezinme, encoding="utf-8").read()) if isinstance(gezinme, str) else gezinme
    doc = fitz.open(girdi)
    n = len(doc)
    sonuc = {"sayfa": n, "ic_chrome": ic_baglantilar(doc), "eklenen": 0}
    if sonuc["ic_chrome"] == 0:
        sonuc["eklenen"] = baglanti_ekle(doc, g.get("baglantilar"))
    toc = yer_imleri(g, n)
    doc.set_toc(toc)
    md = dict(doc.metadata or {})
    md.update({"title": baslik(), "author": YAZAR, "subject": "Ürün kataloğu", "creator": "alacam-dagitim-web-katalog"})
    doc.set_metadata(md)
    if cikti and cikti != girdi:
        doc.save(cikti, garbage=1, deflate=True)
    else:
        doc.saveIncr() if doc.can_save_incrementally() else doc.save(girdi + ".tmp", garbage=1, deflate=True)
    doc.close()
    if not cikti or cikti == girdi:
        import os
        if os.path.exists(girdi + ".tmp"):
            os.replace(girdi + ".tmp", girdi)
    return dogrula(cikti or girdi, sonuc)


def dogrula(pdf, sonuc=None):
    """Yayımlanacak PDF'te yer imi, iç bağlantı ve belge bilgisi sayıları."""
    doc = fitz.open(pdf)
    toc = doc.get_toc()
    r = dict(sonuc or {})
    r.update({"yer_imi": len(toc), "yer_imi_d1": sum(1 for t in toc if t[0] == 1), "yer_imi_d2": sum(1 for t in toc if t[0] == 2),
              "ic_baglanti": ic_baglantilar(doc), "dis_baglanti": dis_baglantilar(doc), "baslik": (doc.metadata or {}).get("title", ""),
              "yazar": (doc.metadata or {}).get("author", "")})
    doc.close()
    hatalar = []
    if not r["yer_imi"]:
        hatalar.append("yer imi (outline) yok")
    if not r["ic_baglanti"]:
        hatalar.append("iç bağlantı yok")
    r["hatalar"] = hatalar
    return r


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    r = gezinme_ekle(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    print(json.dumps(r, ensure_ascii=False))
    if r["hatalar"]:
        print("YAYIMLANMADI: " + "; ".join(r["hatalar"]), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
