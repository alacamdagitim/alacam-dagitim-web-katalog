#!/usr/bin/env python3
"""Kapak görselleri listesi (çevrimdışı, elle çalıştırılır): beyaz zeminde temiz kesik ürün fotoğrafları.

Canlı üretici ağ kullanmaz; hangi ürün fotoğrafının "beyaz zeminde kesik" olduğunu bilemez. Bu betik bunu önceden ölçer:
  1. Aday ürünler: her harf bandının en büyük ailelerinden (açılış ve kapakta görünecek olanlar, bantlar arasında sırayla),
     sonra kalan bütün aileler; varsayılan bütün ürünler (--adet ile sınırlanabilir).
  2. Her adayın ilk görseli cdn.shopify.com'dan küçük boyutta (160 px, JPG) indirilir; macOS `sips` ile BMP'ye çevrilir,
     BMP standart kütüphaneyle okunur (saydam alan beyaz sayılır).
  3. Puan: kenar halkasındaki (dış %6) piksellerin ne kadarının beyaz (her kanal >= 247) olduğu, kenar parlaklığının
     tekdüzeliği (standart sapma) ve ürünün kareyi ne kadar doldurduğu (çok küçük ya da kenardan kenara fotoğraf elenir).
  4. Eşiği geçenlerin hepsi "temiz" listesine, en iyi 40'ı `veri/kaynak/kapak_gorselleri.json` > "kapak" listesine yazılır (ürün handle'ı, tür,
     ölçülen görselin CDN adresi, puan). Eşiği geçemeyen adaylar "elenen" listesindedir: açılış ve fotoğraf dolgusu bu
     görselleri sona bırakır (doku / ortam fotoğrafı, renkli zemin).

Üretici yalnız listedeki görsel ürünün bugünkü görseliyle aynıysa kullanır (görsel Shopify'da değişirse liste o ürün için
kendiliğinden geçersizleşir); liste boşsa "serit" kapağı "sade"ye düşer.

    python3 -I scripts/kapak_gorselleri.py [--adet 200] [--en-iyi 40]
Yalnız standart kütüphane + macOS sips. İndirilen dosyalar geçici bir klasöre yazılır ve silinir.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import katalog_uret as ku   # noqa: E402
import yapi_kur             # noqa: E402

DATA = ROOT / "veri" / "yedek" / "urunler.json"
OUT = ROOT / "veri" / "kaynak" / "kapak_gorselleri.json"
UA = "katalog-kapak-gorselleri/1.0"

BEYAZ = 247          # kanal eşiği: bu ve üstü beyaz (beyaz karede zemini görünmeyecek kadar beyaz)
HALKA = 0.06         # kenar halkası (kenarın oranı)
ESIK_KENAR = 0.975   # kenar piksellerinin en az bu kadarı beyaz
ESIK_SAPMA = 9.0     # kenar parlaklığının standart sapması en çok
DOLU_MIN, DOLU_MAX = 0.07, 0.72   # ürünün kapladığı alan (beyaz olmayan piksel oranı)


def adaylar(urunler, adet):
    """Bantların en büyük ailelerinden sırayla, sonra kalan en büyük aileler: [(handle, tür, görsel)]."""
    yapi = yapi_kur.yapi_kur(urunler)
    by_h = {p.get("handle"): p for p in urunler if isinstance(p, dict)}
    ku.elenen_gorseller = lambda: frozenset()     # aday sırası önceki ölçümden bağımsız olsun
    with ku.tema_baglami(None):
        secs = ku.temiz_yapi(yapi)["bolumler"]
        bantlar = ku.bant_gruplari(secs)
        per = [ku.opener_pics(ku.bant_aileleri(bs), 60) for _n, bs in bantlar]
        tum = ku.opener_pics(ku.bant_aileleri(secs), 2000)
    sira, seen = [], set()
    k = 0
    while any(k < len(x) for x in per):
        for x in per:
            if k < len(x):
                sira.append(x[k][1])
        k += 1
    sira += [hd for _u, hd in tum]
    out = []
    for hd in sira:
        if hd in seen or hd not in by_h:
            continue
        seen.add(hd)
        p = by_h[hd]
        imgs = [u for u in (p.get("images") or []) if isinstance(u, str) and "cdn.shopify.com" in u]
        u = imgs[0] if imgs else p.get("image")
        if isinstance(u, str) and "cdn.shopify.com" in u:
            out.append((hd, p.get("type") or "", u))
        if len(out) >= adet:
            break
    return out


def bmp_oku(yol):
    """24/32 bit sıkıştırmasız BMP -> (gen, yük, [(r, g, b)]) ; saydam piksel beyaz sayılır."""
    b = Path(yol).read_bytes()
    if b[:2] != b"BM":
        raise ValueError("BMP değil")
    off = struct.unpack_from("<I", b, 10)[0]
    hsz = struct.unpack_from("<I", b, 14)[0]
    w, h = struct.unpack_from("<ii", b, 18)
    bpp = struct.unpack_from("<H", b, 28)[0]
    comp = struct.unpack_from("<I", b, 30)[0]
    if bpp not in (24, 32) or comp not in (0, 3):
        raise ValueError("BMP biçimi %d/%d" % (bpp, comp))
    alfa_var = bpp == 32 and hsz >= 56
    ust = h < 0
    h = abs(h)
    sat = ((w * bpp + 31) // 32) * 4
    px = [None] * (w * h)
    alfa = []
    for y in range(h):
        sy = y if ust else h - 1 - y
        o = off + sy * sat
        for x in range(w):
            i = o + x * (bpp // 8)
            bl, g, r = b[i], b[i + 1], b[i + 2]
            if bpp == 32:
                alfa.append(b[i + 3])
            px[y * w + x] = (r, g, bl)
    if alfa_var and alfa and 0 < sum(1 for a in alfa if a < 250) < len(alfa):
        # saydam alanı beyazın üstüne bindir
        for k_, a in enumerate(alfa):
            if a < 255:
                r, g, bl = px[k_]
                t = a / 255.0
                px[k_] = (int(r * t + 255 * (1 - t)), int(g * t + 255 * (1 - t)), int(bl * t + 255 * (1 - t)))
    return w, h, px


def olc(w, h, px):
    """-> {kenar: beyaz oranı, sapma: kenar parlaklığı std, dolu: beyaz olmayan piksel oranı, puan}"""
    hx, hy = max(1, int(w * HALKA)), max(1, int(h * HALKA))
    kenar, parl = 0, []
    beyaz_k = 0
    dolu = 0
    for y in range(h):
        for x in range(w):
            r, g, b = px[y * w + x]
            byz = r >= BEYAZ and g >= BEYAZ and b >= BEYAZ
            if not byz:
                dolu += 1
            if x < hx or x >= w - hx or y < hy or y >= h - hy:
                kenar += 1
                beyaz_k += byz
                parl.append((r + g + b) / 3.0)
    ort = sum(parl) / len(parl)
    sapma = (sum((v - ort) ** 2 for v in parl) / len(parl)) ** 0.5
    kenar_oran = beyaz_k / kenar
    dolu_oran = dolu / float(w * h)
    gecti = kenar_oran >= ESIK_KENAR and sapma <= ESIK_SAPMA and DOLU_MIN <= dolu_oran <= DOLU_MAX
    # puan: temiz kenar önce; dolulukta 0,32 civarı en iyi (ürün kareyi rahatça doldurur)
    puan = kenar_oran * 100 - sapma * 0.6 - abs(dolu_oran - 0.32) * 25
    neden = []
    if kenar_oran < ESIK_KENAR:
        neden.append("kenar beyaz değil %.2f" % kenar_oran)
    if sapma > ESIK_SAPMA:
        neden.append("kenar dokulu %.1f" % sapma)
    if dolu_oran < DOLU_MIN:
        neden.append("ürün çok küçük %.2f" % dolu_oran)
    if dolu_oran > DOLU_MAX:
        neden.append("kenardan kenara %.2f" % dolu_oran)
    return {"kenar": round(kenar_oran, 4), "sapma": round(sapma, 2), "dolu": round(dolu_oran, 3), "puan": round(puan, 2),
            "gecti": gecti, "neden": "; ".join(neden)}


def isle(arg):
    i, (hd, tur, u), tmp = arg
    src = Path(tmp) / ("g%04d.jpg" % i)
    bmp = Path(tmp) / ("g%04d.bmp" % i)
    try:
        url = ku.cdn_url(u, 160) + "&format=jpg"
        if not url.startswith("https://cdn.shopify.com/"):
            raise ValueError("CDN dışı adres")
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            src.write_bytes(r.read(4_000_000))
        subprocess.run(["sips", "-s", "format", "bmp", "-Z", "96", str(src), "--out", str(bmp)], capture_output=True, timeout=60,
                       check=True)
        m = olc(*bmp_oku(bmp))
    except Exception as ex:  # noqa: BLE001
        m = {"gecti": False, "neden": "okunamadı: %s" % type(ex).__name__, "puan": -1}
    m.update(handle=hd, tur=tur, gorsel=ku.cdn_base(u))
    return m


def main(argv):
    adet = int(argv[argv.index("--adet") + 1]) if "--adet" in argv else 2000     # bütün ürünler
    en_iyi = int(argv[argv.index("--en-iyi") + 1]) if "--en-iyi" in argv else 40
    urunler = json.loads(DATA.read_text(encoding="utf-8"))["urunler"]
    ad = adaylar(urunler, adet)
    tmp = tempfile.mkdtemp(prefix="kapak-gorsel-")
    t0 = time.time()
    try:
        with ThreadPoolExecutor(8) as ex:
            sonuc = list(ex.map(isle, [(i, a, tmp) for i, a in enumerate(ad)]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    gecen = sorted([m for m in sonuc if m["gecti"]], key=lambda m: -m["puan"])
    elenen = [m for m in sonuc if not m["gecti"]]
    secim = gecen[:en_iyi]
    out = {
        "_aciklama": ("Beyaz zeminde temiz kesik ürün fotoğrafları (scripts/kapak_gorselleri.py yazar; elle düzenlenebilir). "
                      "'kapak': kapak şeridi ve kartları bu listeden seçer (türler farklı olacak biçimde). 'elenen': ölçülen ama "
                      "dokulu / renkli zeminli bulunan görseller; açılış ve fotoğraf dolgusu bunları sona bırakır. Bir ürünün "
                      "görseli Shopify'da değişirse kaydı yok sayılır."),
        "olcum": {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), "aday": len(ad), "gecen": len(gecen), "elenen": len(elenen),
                  "esik": {"beyaz_kanal": BEYAZ, "kenar_halkasi": HALKA, "kenar_beyaz_min": ESIK_KENAR, "kenar_sapma_max": ESIK_SAPMA,
                           "doluluk": [DOLU_MIN, DOLU_MAX]}, "sure_sn": round(time.time() - t0, 1)},
        "kapak": [{k: m[k] for k in ("handle", "tur", "gorsel", "puan", "kenar", "sapma", "dolu")} for m in secim],
        # eşiği geçen bütün görseller (kesik ürün şeritleri, kenar kümeleri bunlardan seçer)
        "temiz": [{k: m[k] for k in ("handle", "gorsel", "puan")} for m in gecen],
        "elenen": [{k: m.get(k) for k in ("handle", "gorsel", "neden")} for m in elenen],
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("aday %d · geçen %d · elenen %d · yazılan %d · %.1f sn" % (len(ad), len(gecen), len(elenen), len(secim), time.time() - t0))
    for m in secim[:12]:
        print("  + %-48s %-22s kenar %.3f sapma %.1f dolu %.2f" % (m["handle"][:48], m["tur"][:22], m["kenar"], m["sapma"], m["dolu"]))
    for m in elenen[:12]:
        print("  - %-48s %s" % (m["handle"][:48], m["neden"]))


if __name__ == "__main__":
    main(sys.argv)
