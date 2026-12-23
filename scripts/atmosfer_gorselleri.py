#!/usr/bin/env python3
"""Atmosfer görselleri listesi (çevrimdışı; GitHub'da günde bir kendiliğinden, bkz. .github/workflows/gorsel-olcum.yml): ürünün
kullanımda göründüğü ortam fotoğrafları.

Tür başlığı, bant açılışı ve sipariş sayfasının fotoğrafları için. Kapak görsellerinin (scripts/kapak_gorselleri.py) tersi:
  1. Adaylar: her ürünün ikinci ve sonraki görselleri (images[1..]); ilk görsel çoğunlukla beyaz zeminde kesik ürün.
  2. Her aday 160 px JPG olarak cdn.shopify.com'dan indirilir, `sips` ile BMP'ye çevrilir, standart kütüphaneyle okunur.
  3. Puan: kenar halkasında beyaz OLMAYAN piksel oranı, kenarın dokusu (parlaklık sapması), renklilik (ortalama doygunluk)
     ve görselin kenardan kenara dolu olması. Beyaz zeminli, düz renk zeminli ya da çok küçük görseller elenir; yatay ya da
     kareye yakın olanlar önce (çok yatay görsel kırpılınca anlamını yitirir).
  4. Asıl genişlik: görsel dosyasının yalnız başı okunur (gen, px). Geniş yerde FOTO_MIN_DPI'nin (katalog_uret) altında kalan,
     yani bulanık basılacak görsel seçilmez; yerine türün sıradaki görseli geçer, yoksa tür fotoğrafsız başlıkla açılır.
  5. En iyi ~60 görsel (bir türden en çok 3) `veri/kaynak/atmosfer_gorselleri.json` > "gorseller" listesine yazılır:
     ürün handle'ı, tür, görsel adresi, puan.
Üretici yalnız bu dosyayı okur; listedeki görsel ürünün görselleri arasında artık yoksa kaydı yok sayar.

    python3 -I scripts/atmosfer_gorselleri.py [--adet 60] [--tur-basina 3]     yedek veriden, hepsini yeniden ölçer
    python3 scripts/atmosfer_gorselleri.py --canli --artimli                    yayındaki ürün listesinden, yalnız yeni görseller

--canli / --artimli: scripts/kapak_gorselleri.py ile aynı. Liste yalnız en iyi ~60 görseli tuttuğundan, ölçülen bütün görsellerin
sonucu ayrı bir dosyada saklanır (veri/kaynak/atmosfer_olcum.json; katalog bu dosyayı okumaz): artımlı çalışma yalnız orada
olmayan görselleri indirir, artık hiçbir üründe olmayan görselin kaydı düşer. Liste değişmediyse dosyalara dokunulmaz.
Görsel çözme: macOS'ta `sips`, yoksa Pillow. İndirilen dosyalar geçici bir klasöre yazılır ve silinir.
"""
import colorsys
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import katalog_uret as ku          # noqa: E402
import kapak_gorselleri as kg      # noqa: E402  (bmp_oku)

DATA = ROOT / "veri" / "yedek" / "urunler.json"
OUT = ROOT / "veri" / "kaynak" / "atmosfer_gorselleri.json"
OLCUM = ROOT / "veri" / "kaynak" / "atmosfer_olcum.json"       # ölçülen bütün görseller (artımlı çalışmanın belleği)
UA = "katalog-atmosfer-gorselleri/1.0"
BEYAZ = 240
HALKA = 0.08
ESIK_KENAR_BEYAZ = 0.35     # kenar halkasının en çok bu kadarı beyaz olabilir
ESIK_DOLU = 0.80            # görselin en az bu kadarı beyaz olmayan piksel
ESIK_DOKU = 10.0            # kenar parlaklığı sapması en az (düz renk zemin değil)
FOTO_YERI = (ku.BODY_W, 44.0)   # en dar geniş yer: tür başlığının fotoğrafı (mm); daha büyük yerleri üretici kendisi eler


def olc(w, h, px):
    hx, hy = max(1, int(w * HALKA)), max(1, int(h * HALKA))
    kenar = beyaz_k = dolu = 0
    parl, doy = [], 0.0
    for y in range(h):
        for x in range(w):
            r, g, b = px[y * w + x]
            byz = r >= BEYAZ and g >= BEYAZ and b >= BEYAZ
            dolu += not byz
            _h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
            doy += s * v
            if x < hx or x >= w - hx or y < hy or y >= h - hy:
                kenar += 1
                beyaz_k += byz
                parl.append((r + g + b) / 3.0)
    ort = sum(parl) / len(parl)
    sapma = (sum((v - ort) ** 2 for v in parl) / len(parl)) ** 0.5
    kb, do, renk = beyaz_k / kenar, dolu / float(w * h), doy / float(w * h)
    oran = w / float(h)
    gecti = kb <= ESIK_KENAR_BEYAZ and do >= ESIK_DOLU and sapma >= ESIK_DOKU and 0.6 <= oran <= 1.9
    puan = (1 - kb) * 40 + min(sapma, 60) * 0.5 + renk * 60 + do * 10 - abs(oran - 1.0) * 8
    return {"kenar_beyaz": round(kb, 3), "dolu": round(do, 3), "doku": round(sapma, 1), "renk": round(renk, 3),
            "oran": round(oran, 2), "puan": round(puan, 2), "gecti": gecti}


def adaylar(urunler):
    out = []
    for p in urunler:
        if not isinstance(p, dict):
            continue
        imgs = [u for u in (p.get("images") or []) if isinstance(u, str) and "cdn.shopify.com" in u]
        for u in imgs[1:4]:
            out.append((p.get("handle"), p.get("type") or "", u))
    return out


def isle(arg):
    i, (hd, tur, u), tmp = arg
    try:
        m = kg.indir_olc(u, tmp, "a%05d" % i, olc, UA)
    except Exception as ex:  # noqa: BLE001
        m = {"gecti": False, "puan": -1, "hata": type(ex).__name__}
    m.update(handle=hd, tur=tur, gorsel=ku.cdn_base(u))
    return m


ALANLAR = ("puan", "gecti", "kenar_beyaz", "dolu", "doku", "renk", "oran", "gen")


def genislik_isle(b):
    """-> (görsel, asıl genişlik px ya da None)"""
    try:
        return b, kg.asil_genislik(b, UA)
    except Exception:  # noqa: BLE001
        return b, None


def genislikleri_tamamla(olcum, adaylar_):
    """Asıl genişliği (gen) bilinmeyen kayıtlar için görsel dosyasının başı okunur; okunamayan sonraki çalışmaya kalır.
    -> okunan sayısı"""
    eksik = sorted({ku.cdn_base(a[2]) for a in adaylar_ if not isinstance((olcum.get(ku.cdn_base(a[2])) or {"gen": 0}).get("gen"), int)})
    n = 0
    with ThreadPoolExecutor(10) as ex:
        for b, g in ex.map(genislik_isle, eksik):
            if g:
                olcum[b]["gen"] = g
                n += 1
    return n


def sec(ad, olcum, adet, tur_basina):
    """Bugünkü adaylar + ölçümler -> (seçilen kayıtlar, geçen sayısı). Puan sırasıyla (kararlı: eşit puanda aday sırası), bir türden
    en çok tur_basina, bir üründen bir görsel. Asıl dosyası tür başlığı fotoğrafının yerine küçük kalan (baskıda bulanık) ya da
    genişliği bilinmeyen görsel seçilmez, sıradaki alınır. Türün boş kalan yerine, en sona, yalnız bant açılışında son çare olabilecek
    (ACILIS_ALT_DPI) görseller girer. Ağ yok."""
    def yeter(m):
        return (m.get("gen") or 0) >= ku.foto_min_px(*FOTO_YERI, m.get("oran"))

    def son_care(m):
        return not yeter(m) and (m.get("gen") or 0) >= ku.foto_min_px(ku.PAGE_W, 113.0, m.get("oran"), ku.ACILIS_ALT_DPI)
    sonuc = []
    for hd, tur, u in ad:
        m = olcum.get(ku.cdn_base(u))
        if m is not None:
            sonuc.append(dict(m, handle=hd, tur=tur, gorsel=ku.cdn_base(u)))
    gecen = sorted([m for m in sonuc if m.get("gecti") and (yeter(m) or son_care(m))], key=lambda m: (son_care(m), -m["puan"]))
    secim, say, urun = [], {}, set()
    for m in gecen:
        if say.get(m["tur"], 0) >= tur_basina or m["handle"] in urun:
            continue
        say[m["tur"]] = say.get(m["tur"], 0) + 1
        urun.add(m["handle"])
        secim.append(m)
        if len(secim) >= adet:
            break
    return secim, len(gecen)


def main(argv):
    adet = int(argv[argv.index("--adet") + 1]) if "--adet" in argv else 60
    tur_basina = int(argv[argv.index("--tur-basina") + 1]) if "--tur-basina" in argv else 3
    urunler = kg.urunleri_oku(argv)
    if urunler is None:
        return 1
    ad = adaylar(urunler)
    t0 = time.time()
    olcum = {}
    if "--artimli" in argv:
        try:
            olcum = {b: m for b, m in json.loads(OLCUM.read_text(encoding="utf-8"))["olcum"].items() if isinstance(m, dict)}
        except Exception:  # noqa: BLE001
            olcum = {}
    eski_sayi = len(olcum)
    yeni_ad, gorulen = [], set()
    for a in ad:
        b = ku.cdn_base(a[2])
        if b not in olcum and b not in gorulen:
            gorulen.add(b)
            yeni_ad.append(a)
    olculen = kg.olc_hepsi(yeni_ad, isle, 10, "atmosfer-")
    okunamayan = sum(1 for m in olculen if m.get("hata"))
    for m in olculen:
        if not m.get("hata"):
            olcum[m["gorsel"]] = {k: m[k] for k in ALANLAR if k in m}
    bugun = {ku.cdn_base(a[2]) for a in ad}
    olcum = {b: olcum[b] for b in sorted(olcum) if b in bugun}        # katalogda kalmayan görselin kaydı düşer
    genislik = genislikleri_tamamla(olcum, ad)
    secim, gecen = sec(ad, olcum, adet, tur_basina)
    print("aday %d · bellekte %d · yeni ölçülen %d · okunamayan %d · genişliği okunan %d" % (
        len(ad), eski_sayi, len(olculen) - okunamayan, okunamayan, genislik))
    out = {
        "_aciklama": ("Ürünlerin ortam (atmosfer) fotoğrafları: scripts/atmosfer_gorselleri.py yazar (GitHub'da günde bir, yalnız yeni "
                      "görseller ölçülerek yenilenir), elle düzenlenebilir. Tür başlığı, bant açılışı ve sipariş sayfasının "
                      "fotoğrafları buradan seçilir. gen: görselin asıl genişliği (px); yerine küçük kalan fotoğraf kullanılmaz."),
        "olcum": {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), "aday": len(ad), "gecen": gecen, "yazilan": len(secim),
                  "esik": {"beyaz_kanal": BEYAZ, "kenar_halkasi": HALKA, "kenar_beyaz_max": ESIK_KENAR_BEYAZ, "dolu_min": ESIK_DOLU,
                           "doku_min": ESIK_DOKU, "oran": [0.6, 1.9], "dpi_min": ku.FOTO_MIN_DPI}, "sure_sn": round(time.time() - t0, 1)},
        "gorseller": [{k: m[k] for k in ("handle", "tur", "gorsel", "puan", "kenar_beyaz", "doku", "renk", "oran", "gen")} for m in secim],
    }
    try:
        eski_dosya = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        eski_dosya = {}
    onceki = len(eski_dosya.get("gorseller") or [])
    if "--artimli" in argv and onceki and len(secim) < 0.8 * onceki and "--zorla" not in argv:
        print("Yazılmadı: atmosfer görseli %d -> %d (%%20'den fazla düşüş; --zorla ile yazılır)" % (onceki, len(secim)))
        return 1
    # bellek: yalnız içeriği değiştiyse yazılır (zaman damgası yok: gereksiz commit olmasın)
    bellek = json.dumps({"_aciklama": "scripts/atmosfer_gorselleri.py'nin ölçtüğü bütün görseller (artımlı çalışmanın belleği). Katalog "
                                      "bu dosyayı okumaz; elle düzenlenmez.", "olcum": olcum}, ensure_ascii=False, indent=0) + "\n"
    if not OLCUM.exists() or OLCUM.read_text(encoding="utf-8") != bellek:
        OLCUM.write_text(bellek, encoding="utf-8")
    if "--artimli" in argv and out["gorseller"] == eski_dosya.get("gorseller"):
        print("değişiklik yok · atmosfer görseli %d" % len(secim))
        return 0
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("aday %d · geçen %d · yazılan %d · tür %d · %.1f sn" % (len(ad), gecen, len(secim), len({m["tur"] for m in secim}),
                                                                  time.time() - t0))
    for m in secim[:10]:
        print("  + %-46s %-20s kenar %.2f doku %.0f renk %.2f" % (m["handle"][:46], m["tur"][:20], m["kenar_beyaz"], m["doku"], m["renk"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
