"""veri/yedek/urunler.json'u (Shopify'a ulaşılamadığında kullanılan son sağlam veri) yeniden üretir.

  python3 -I scripts/yedek_guncelle.py            Shopify ayarları varsa (ortam ya da .env) canlı veriden,
                                                  yoksa yerel fixtur dosyalarından (veri/kaynak/products.json …)
  python3 -I scripts/yedek_guncelle.py --fixtur   her zaman yerel fixtur dosyalarından
  python3 -I scripts/yedek_guncelle.py --shopify  yalnız canlı veriden (ulaşılamazsa dosyaya dokunmaz)

Gizli değerler ekrana yazılmaz. Yazım atomiktir (geçici dosya + yeniden adlandırma).
"""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from canli import ortam, shopify, urunler as U, derle  # noqa: E402

HEDEF = ROOT / "veri" / "yedek" / "urunler.json"


def _fixtur():
    st = json.load(open(ROOT / "veri" / "kaynak" / "products.json", encoding="utf-8"))
    return U.fixturden(st, **U.fixtur_ekleri()), None


def _canli():
    ist = shopify.Istemci(shopify.ayarlar(), son_tarih=time.monotonic() + 600)   # yerelde süre sınırı geniş
    ham = shopify.tum_urunleri_oku(ist)
    urunler = U.normallestir(ham, kaynak="shopify")
    if not urunler:
        raise shopify.ShopifyHatasi("bos_yanit")
    return urunler, derle.menu_metni(shopify.menu_oku(ist))


def main(argv):
    ortam.env_yukle()
    kaynak = "fixtur"
    if "--fixtur" in argv or (not shopify.ayar_var() and "--shopify" not in argv):
        urunler, menu = _fixtur()
    else:
        try:
            urunler, menu = _canli()
            kaynak = "shopify"
        except shopify.ShopifyHatasi as e:
            print("Shopify okunamadı (%s); yedek dosyaya dokunulmadı." % e.kod)
            return 1
    meta = {"kaynak": kaynak, "zaman": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "urun": len(urunler), "satir": sum(len(p["rows"]) for p in urunler), "menu_metni": menu}
    HEDEF.parent.mkdir(parents=True, exist_ok=True)
    tmp = HEDEF.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump({"meta": meta, "urunler": urunler}, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    os.replace(tmp, HEDEF)
    print(json.dumps({k: v for k, v in meta.items() if k != "menu_metni"}, ensure_ascii=False),
          "->", HEDEF.relative_to(ROOT), "(%d bayt)" % HEDEF.stat().st_size)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
