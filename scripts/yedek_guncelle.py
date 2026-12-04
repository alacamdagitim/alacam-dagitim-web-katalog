"""veri/yedek/urunler.json'u (acil durum kopyası) canlı Shopify verisinden yeniler.

  python3 -I scripts/yedek_guncelle.py                    yayındaki /api/katalog?p=veri'den
  python3 -I scripts/yedek_guncelle.py --adres URL        başka bir dağıtımdan (ör. http://127.0.0.1:8780)

Yalnızca Shopify'dan okunmuş (kaynak: "shopify"), tam okuması bitmiş (esitleme.yenileme_suruyor: false) ve
hata kodu taşımayan veri yazılır; değilse dosyaya dokunulmaz. Ürün eklenmez, çıkarılmaz, değiştirilmez.
Eşitleme kaydı (esitleme) da saklanır: soğuk başlangıçta bu kopya artımlı eşitlemenin tabanı olur ve yalnızca
o zamandan beri değişen ürünler okunur. Yazım atomiktir (geçici dosya + yeniden adlandırma). Gizli bilgi yoktur.
"""
import gzip
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEDEF = ROOT / "veri" / "yedek" / "urunler.json"
ADRES = "https://alacam-dagitim-web-katalog.vercel.app"


def indir(adres):
    url = "%s/api/katalog?p=veri&t=%d" % (adres.rstrip("/"), int(time.time()))
    req = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "gzip",
                                               "User-Agent": "alacam-katalog-yedek/1"})
    with urllib.request.urlopen(req, timeout=90) as r:
        raw = r.read()
        if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
            raw = gzip.decompress(raw)
    return json.loads(raw.decode("utf-8"))


def main(argv):
    adres = argv[argv.index("--adres") + 1] if "--adres" in argv else ADRES
    d = indir(adres)
    urunler = d.get("urunler")
    e = d.get("esitleme") or {}
    sorun = []
    if d.get("kaynak") != "shopify":
        sorun.append("kaynak=%s" % d.get("kaynak"))
    if d.get("hata_kodu"):
        sorun.append("hata_kodu=%s" % d.get("hata_kodu"))
    if e.get("yenileme_suruyor") or e.get("bekleyen"):
        sorun.append("tam okuma sürüyor (bekleyen %s)" % e.get("bekleyen"))
    if d.get("kirpildi"):
        sorun.append("gövde kırpılmış")
    if not isinstance(urunler, list) or not urunler:
        sorun.append("ürün yok")
    if sorun:
        print("Yedek güncellenmedi: " + ", ".join(sorun))
        return 1
    meta = {"kaynak": "shopify", "zaman": d.get("zaman"), "urun": len(urunler),
            "satir": sum(len(p.get("rows") or []) for p in urunler), "menu_metni": d.get("menu_metni"),
            "indirilen": adres}
    HEDEF.parent.mkdir(parents=True, exist_ok=True)
    tmp = HEDEF.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "esitleme": e, "urunler": urunler}, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    os.replace(tmp, HEDEF)
    print(json.dumps({k: v for k, v in meta.items() if k != "menu_metni"}, ensure_ascii=False),
          "->", HEDEF.relative_to(ROOT), "(%d bayt)" % HEDEF.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
