#!/usr/bin/env python3
"""Kapak görselleri listesi (çevrimdışı; GitHub'da günde bir kendiliğinden, bkz. .github/workflows/gorsel-olcum.yml): beyaz
zeminde temiz kesik ürün fotoğrafları.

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

    python3 -I scripts/kapak_gorselleri.py [--adet 200] [--en-iyi 40]      yedek veriden, hepsini yeniden ölçer
    python3 scripts/kapak_gorselleri.py --canli --artimli                  yayındaki ürün listesinden, yalnız yeni görseller

--canli   : ürünler veri/yedek yerine yayındaki /api/katalog?p=veri'den okunur (yalnız Shopify'dan gelmiş, tam veri; değilse çıkılır).
--artimli : dosyadaki ölçümler korunur; yalnız dosyada olmayan görseller indirilip ölçülür, artık hiçbir ürünün ilk görseli
            olmayan kayıtlar düşer. İndirilemeyen görsel kaydedilmez (sonraki çalışmada yeniden denenir). Liste değişmediyse
            dosyaya dokunulmaz. Temiz görsel sayısı bir çalışmada %20'den fazla düşecekse yazılmaz (--zorla ile yazılır).
Görsel çözme: macOS'ta `sips`, yoksa Pillow (GitHub'daki Linux). Başka bağımlılık yok. İndirilen dosyalar geçici bir klasöre
yazılır ve silinir. Ürün eklenmez, çıkarılmaz, değiştirilmez: bu dosya yalnız hangi fotoğrafın büyük gösterileceğini sıralar.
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
import yedek_guncelle       # noqa: E402  (indir: yayındaki ürün listesi)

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
    asil = ku.elenen_gorseller
    ku.elenen_gorseller = lambda: frozenset()     # aday sırası önceki ölçümden bağımsız olsun
    try:
        with ku.tema_baglami(None):
            secs = ku.temiz_yapi(yapi)["bolumler"]
            bantlar = ku.bant_gruplari(secs)
            per = [ku.opener_pics(ku.bant_aileleri(bs), 60) for _n, bs in bantlar]
            tum = ku.opener_pics(ku.bant_aileleri(secs), 2000)
    finally:
        ku.elenen_gorseller = asil                # içe aktaran (test) süreçte kalıcı değişmesin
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


def urunleri_oku(argv, bekle=30, deneme=8):
    """--canli: yayındaki ürün listesi (yalnız Shopify'dan gelmiş, tam veri); yoksa veri/yedek. Yeni bir yayından hemen sonra katalog
    kısa süre yedek veriyle yanıt verir: uygun veri gelene dek `deneme` kez, `bekle` saniye arayla yeniden denenir.
    -> ürünler ya da None (uygun değil)."""
    if "--canli" not in argv:
        return json.loads(DATA.read_text(encoding="utf-8"))["urunler"]
    adres = argv[argv.index("--adres") + 1] if "--adres" in argv else yedek_guncelle.ADRES
    sorun = []
    for k in range(deneme):
        if k:
            time.sleep(bekle)
        sorun = []
        try:
            d = yedek_guncelle.indir(adres)
        except Exception as ex:  # noqa: BLE001
            sorun.append("okunamadı: %s" % type(ex).__name__)
            continue
        e = d.get("esitleme") or {}
        if d.get("kaynak") != "shopify":
            sorun.append("kaynak=%s" % d.get("kaynak"))
        if d.get("hata_kodu"):
            sorun.append("hata_kodu=%s" % d.get("hata_kodu"))
        if e.get("yenileme_suruyor") or e.get("bekleyen"):
            sorun.append("tam okuma sürüyor")
        if d.get("kirpildi"):
            sorun.append("gövde kırpılmış")
        if not isinstance(d.get("urunler"), list) or not d.get("urunler"):
            sorun.append("ürün yok")
        if not sorun:
            return d["urunler"]
    print("Canlı veri uygun değil, ölçüm yapılmadı: " + ", ".join(sorun))
    return None


def piksel_oku(src, tmp_bmp):
    """İndirilmiş görsel -> (gen, yük, [(r, g, b)]), en uzun kenar 96 px. macOS'ta sips (dosyadaki eski ölçümlerle aynı yol), yoksa
    Pillow."""
    if shutil.which("sips"):
        subprocess.run(["sips", "-s", "format", "bmp", "-Z", "96", str(src), "--out", str(tmp_bmp)], capture_output=True, timeout=60,
                       check=True)
        return bmp_oku(tmp_bmp)
    from PIL import Image
    with Image.open(str(src)) as im:
        im = im.convert("RGBA")
        zemin = Image.new("RGBA", im.size, (255, 255, 255, 255))
        im = Image.alpha_composite(zemin, im).convert("RGB")
        im.thumbnail((96, 96), Image.LANCZOS)
        w, h = im.size
        return w, h, list(im.getdata())


def indir_olc(u, tmp, ad, olc_fn, ua):
    """Görseli (160 px JPG, yalnız cdn.shopify.com) indirir ve ölçer; hata fırlatabilir."""
    src, bmp = Path(tmp) / (ad + ".jpg"), Path(tmp) / (ad + ".bmp")
    url = ku.cdn_url(u, 160) + "&format=jpg"
    if not url.startswith("https://cdn.shopify.com/"):
        raise ValueError("CDN dışı adres")
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=30) as r:
        src.write_bytes(r.read(4_000_000))
    return olc_fn(*piksel_oku(src, bmp))


def baslik_olcusu(b):
    """Görsel dosyasının ilk baytlarından (gen, yük): JPEG, PNG, WebP, GIF. Bulunamazsa None (dosyanın tamamı gerekmez)."""
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24:
        return struct.unpack(">II", b[16:24])
    if b[:6] in (b"GIF87a", b"GIF89a") and len(b) >= 10:
        return struct.unpack("<HH", b[6:10])
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP" and len(b) >= 30:
        if b[12:16] == b"VP8X":
            return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
        if b[12:16] == b"VP8 ":
            g, y = struct.unpack("<HH", b[26:30])
            return g & 0x3FFF, y & 0x3FFF
        if b[12:16] == b"VP8L":
            n = int.from_bytes(b[21:25], "little")
            return (n & 0x3FFF) + 1, ((n >> 14) & 0x3FFF) + 1
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 <= len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            t = b[i + 1]
            if t == 0xFF or t == 0x01 or 0xD0 <= t <= 0xD8:
                i += 1 if t == 0xFF else 2
                continue
            if 0xC0 <= t <= 0xCF and t not in (0xC4, 0xC8, 0xCC):
                y, g = struct.unpack(">HH", b[i + 5:i + 9])
                return g, y
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None


def asil_genislik(u, ua):
    """Görselin CDN'deki asıl genişliği (px): boyut parametresiz adresin yalnız başı okunur (cdn.shopify.com); hata fırlatabilir."""
    url = ku.cdn_base(u)
    if not url.startswith("https://cdn.shopify.com/"):
        raise ValueError("CDN dışı adres")
    b = b""
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=30) as r:
        while len(b) < 2_000_000:
            p = r.read(65536)
            b += p
            o = baslik_olcusu(b)
            if o or not p:
                break
    if not o or not o[0]:
        raise ValueError("ölçü okunamadı")
    return int(o[0])


def isle(arg):
    i, (hd, tur, u), tmp = arg
    try:
        m = indir_olc(u, tmp, "g%04d" % i, olc, UA)
    except Exception as ex:  # noqa: BLE001
        m = {"gecti": False, "neden": "okunamadı: %s" % type(ex).__name__, "puan": -1}
    m.update(handle=hd, tur=tur, gorsel=ku.cdn_base(u))
    return m


def eski_kayitlar(eski):
    """Dosyadaki ölçümler: ({görsel (parametresiz CDN adresi): ölçüm}, [(handle, görsel)] dosya sırasıyla: temiz, sonra elenen).
    Okunamadığı için elenmiş görseller alınmaz (yeniden denenir)."""
    olcum, sira = {}, []
    ayrinti = {ku.cdn_base(x["gorsel"]): x for x in (eski.get("kapak") or []) if isinstance(x, dict) and isinstance(x.get("gorsel"), str)}
    for x in eski.get("temiz") or []:
        if isinstance(x, dict) and isinstance(x.get("gorsel"), str) and isinstance(x.get("puan"), (int, float)):
            b = ku.cdn_base(x["gorsel"])
            olcum.setdefault(b, dict(ayrinti.get(b) or {}, puan=x["puan"], gecti=True, neden=""))
            sira.append((x.get("handle"), b))
    for x in eski.get("elenen") or []:
        if isinstance(x, dict) and isinstance(x.get("gorsel"), str) and not str(x.get("neden") or "").startswith("okunamadı"):
            b = ku.cdn_base(x["gorsel"])
            olcum.setdefault(b, {"gecti": False, "neden": x.get("neden") or "", "puan": -1})
            sira.append((x.get("handle"), b))
    return olcum, sira


def birlestir(eski, sira, ad, yeni):
    """Artımlı birleştirme (ağ yok). eski, sira: eski_kayitlar() çıktısı; ad: bugünkü adaylar [(handle, tür, görsel)]; yeni: bu
    çalışmada ölçülenler {görsel: ölçüm}. -> bugünkü adayların sonuç listesi (ürün başına bir kayıt): önce dosyadaki sırayla hâlâ
    aynı görseli taşıyan ürünler, sonra yeni / görseli değişen ürünler aday sırasıyla; tür bugünkü üründen. Ölçümü olmayan
    (indirilemeyen) aday listede yer almaz; katalogda olmayan ya da görseli değişmiş ürünün eski kaydı düşer."""
    bugun = {(hd, ku.cdn_base(u)): tur for hd, tur, u in ad}
    out, yazilan = [], set()
    for hd, b in sira:
        if (hd, b) in bugun and (hd, b) not in yazilan:
            yazilan.add((hd, b))
            out.append(dict(eski[b], handle=hd, tur=bugun[(hd, b)], gorsel=b))
    for hd, tur, u in ad:
        b = ku.cdn_base(u)
        m = eski.get(b) or yeni.get(b)
        if m is not None and (hd, b) not in yazilan:
            yazilan.add((hd, b))
            out.append(dict(m, handle=hd, tur=tur, gorsel=b))
    return out


def cikti(sonuc, en_iyi, aday, t0):
    gecen = sorted([m for m in sonuc if m["gecti"]], key=lambda m: -m["puan"])       # kararlı: eşit puanda eski sıra korunur
    elenen = [m for m in sonuc if not m["gecti"]]
    return {
        "_aciklama": ("Beyaz zeminde temiz kesik ürün fotoğrafları (scripts/kapak_gorselleri.py yazar; GitHub'da günde bir, yalnız yeni "
                      "görseller ölçülerek yenilenir; elle düzenlenebilir). 'kapak': kapak şeridi ve kartları bu listeden seçer (türler "
                      "farklı olacak biçimde). 'elenen': ölçülen ama dokulu / renkli zeminli bulunan görseller; açılış ve fotoğraf "
                      "dolgusu bunları sona bırakır. Bir ürünün görseli Shopify'da değişirse kaydı yok sayılır."),
        "olcum": {"zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), "aday": aday, "gecen": len(gecen), "elenen": len(elenen),
                  "esik": {"beyaz_kanal": BEYAZ, "kenar_halkasi": HALKA, "kenar_beyaz_min": ESIK_KENAR, "kenar_sapma_max": ESIK_SAPMA,
                           "doluluk": [DOLU_MIN, DOLU_MAX]}, "sure_sn": round(time.time() - t0, 1)},
        "kapak": [{k: m[k] for k in ("handle", "tur", "gorsel", "puan", "kenar", "sapma", "dolu") if k in m} for m in gecen[:en_iyi]],
        # eşiği geçen bütün görseller (kesik ürün şeritleri, kenar kümeleri bunlardan seçer)
        "temiz": [{k: m[k] for k in ("handle", "gorsel", "puan")} for m in gecen],
        "elenen": [{k: m.get(k) for k in ("handle", "gorsel", "neden")} for m in elenen],
    }


def olc_hepsi(ad, isle_fn, is_parcacigi=8, onek="kapak-gorsel-"):
    tmp = tempfile.mkdtemp(prefix=onek)
    try:
        with ThreadPoolExecutor(is_parcacigi) as ex:
            return list(ex.map(isle_fn, [(i, a, tmp) for i, a in enumerate(ad)]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    adet = int(argv[argv.index("--adet") + 1]) if "--adet" in argv else 2000     # bütün ürünler
    en_iyi = int(argv[argv.index("--en-iyi") + 1]) if "--en-iyi" in argv else 40
    urunler = urunleri_oku(argv)
    if urunler is None:
        return 1
    ad = adaylar(urunler, adet)
    t0 = time.time()
    try:
        eski_dosya = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        eski_dosya = {}
    okunamayan = 0
    if "--artimli" in argv:
        eski, sira = eski_kayitlar(eski_dosya)
        yeni_ad, gorulen = [], set()
        for a in ad:
            b = ku.cdn_base(a[2])
            if b not in eski and b not in gorulen:
                gorulen.add(b)
                yeni_ad.append(a)
        olculen = olc_hepsi(yeni_ad, isle)
        okunamayan = sum(1 for m in olculen if str(m.get("neden") or "").startswith("okunamadı"))
        yeni = {m["gorsel"]: m for m in olculen if not str(m.get("neden") or "").startswith("okunamadı")}
        sonuc = birlestir(eski, sira, ad, yeni)
        print("aday %d · dosyada %d · yeni ölçülen %d · okunamayan %d" % (len(ad), len(eski), len(yeni), okunamayan))
    else:
        sonuc = olc_hepsi(ad, isle)
    out = cikti(sonuc, en_iyi, len(ad), t0)
    onceki = len(eski_dosya.get("temiz") or [])
    if "--artimli" in argv and onceki and len(out["temiz"]) < 0.8 * onceki and "--zorla" not in argv:
        print("Yazılmadı: temiz görsel %d -> %d (%%20'den fazla düşüş; --zorla ile yazılır)" % (onceki, len(out["temiz"])))
        return 1
    if "--artimli" in argv and all(out[k] == eski_dosya.get(k) for k in ("kapak", "temiz", "elenen")):
        print("değişiklik yok · temiz %d · elenen %d" % (len(out["temiz"]), len(out["elenen"])))
        return 0
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("aday %d · geçen %d · elenen %d · kapak %d · %.1f sn" % (len(ad), len(out["temiz"]), len(out["elenen"]), len(out["kapak"]),
                                                                    time.time() - t0))
    for m in out["kapak"][:12]:
        print("  + %-48s %-22s puan %.2f" % (m["handle"][:48], m["tur"][:22], m["puan"]))
    for m in out["elenen"][:12]:
        print("  - %-48s %s" % (m["handle"][:48], m["neden"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
