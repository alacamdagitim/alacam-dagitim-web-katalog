"""Dayanıklılık testi: yapi_kur() bozuk / beklenmedik veride istisna fırlatmamalı, her ürünü tam bir kez
yerleştirmeli ve satır sayısını korumalı. Yerleşimi yalnız Shopify türü (bölüm) ve markası (grup) belirler:
bölümler türlerin Türkçe A–Z sırası (boş tür en sonda), gruplar markaların Türkçe A–Z sırası (boş marka en sonda).
Normalleştirme (canli/urunler.py) de bozuk ham veride çökmemeli.

  python3 -I scripts/test_dayaniklilik.py        (yaklaşık 20-30 sn)
"""
import copy
import json
import random
import re
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import yapi_kur as Y  # noqa: E402
import bant as BT  # noqa: E402
from canli import urunler as U  # noqa: E402

TUHAF = ["", " ", "​", "İıIi̇", "🍵☕️ Çay", "ﷺ عربي", "á̂̃", "\x00\x07", "x" * 400,
         "%s|%s" % ("ü" * 3, "ğ" * 3), "<b>kalın</b>", "  çok   boşluk  ", "Ⅻ ½ ℃ ㎖", "퟿", "…", "\n\t"]


def _urunler():
    """Gerçek veri: canlı Shopify verisinin depodaki kopyası (veri/yedek/urunler.json)."""
    return json.loads((ROOT / "veri" / "yedek" / "urunler.json").read_text(encoding="utf-8"))["urunler"]


TABAN = _urunler()


def _sentetik_ham(i, rnd):
    """Testin kendi sentetik ham ürünü (canli/shopify._ham biçimi)."""
    opts = [{"name": "Boyut", "position": 1}, {"name": "Adet", "position": 2}] if i % 3 == 0 else [{"name": "Title", "position": 1}]
    if i % 3 == 0:
        vs = [{"id": "v%d-%d" % (i, k), "sku": "S%d-%d" % (i, k), "barcode": "86900%05d%d" % (i, k), "title": None,
               "options": ["%d cm" % (10 + k // 2), ["1", "1 Koli (150 Adet)"][k % 2]], "image": None, "grams": None}
              for k in range(4)]
    else:
        vs = [{"id": "v%d" % i, "sku": "S%d" % i, "barcode": None, "title": "Default Title", "options": ["Default Title"],
               "image": None, "grams": None}]
    return {"id": str(1000 + i), "handle": "urun-%d" % i, "title": "Ürün %d" % i, "vendor": "Marka %d" % (i % 4),
            "productType": rnd.choice(["Kapak", "Şurup", "Karton Bardak", ""]), "tags": ["a", "b"],
            "descriptionHtml": "<p>Açıklama</p><ul><li>Madde</li></ul><p>Koli içi: 150 adet</p>",
            "onlineStoreUrl": None if i % 5 == 0 else "https://alacamdagitim.com/products/urun-%d" % i, "status": "ACTIVE",
            "images": ["https://cdn.shopify.com/x%d.jpg" % i], "options": opts, "variants": vs,
            "collections": [{"handle": "kol-%d" % (i % 7), "title": "Kol %d" % (i % 7)}]}


def beklenen_satir(urunler):
    return sum(max(1, sum(1 for r in (p.get("rows") or []) if isinstance(r, dict)) if isinstance(p.get("rows"), list) else 1)
               for p in urunler if isinstance(p, dict))


def sayim(yapi):
    """-> (ürün -> kaç ailede, toplam satır, (handle,id) sayacı)"""
    handles, rows = Counter(), Counter()
    for b in yapi["bolumler"]:
        for g in b["gruplar"]:
            for y in g["yapraklar"]:
                basliklar = [f["baslik"] for f in y["aileler"]]
                assert len(basliklar) == len(set(basliklar)), "yaprakta aynı başlık: %s" % y["ad"]
                for f in y["aileler"]:
                    rs = list(f["satirlar"]) + [r for a in f["alt_gruplar"] for r in a["satirlar"]]
                    assert rs, "boş aile"
                    assert not (f["satirlar"] and f["alt_gruplar"]), "hem satır hem alt grup"
                    for h in {r["handle"] for r in rs}:
                        handles[h] += 1
                    for r in rs:
                        rows[(r["handle"], r["id"])] += 1
    return handles, sum(rows.values()), rows


class Dayaniklilik(unittest.TestCase):
    def kontrol(self, urunler, ad=""):
        n_urun = sum(1 for p in urunler if isinstance(p, dict))
        n_satir = beklenen_satir(urunler)
        y = Y.yapi_kur(urunler)
        handles, satir, rows = sayim(y)
        self.assertEqual(len(handles), n_urun, "%s: yerleşen ürün" % ad)
        self.assertTrue(all(v == 1 for v in handles.values()), "%s: ürün birden çok ailede" % ad)
        self.assertEqual(satir, n_satir, "%s: satır sayısı" % ad)
        self.assertTrue(all(v == 1 for v in rows.values()), "%s: çift satır" % ad)
        k = y["meta"]["kontrol"]
        self.assertTrue(k["tamam"], "%s: meta.kontrol %s" % (ad, k))
        ids = [f["id"] for b in y["bolumler"] for g in b["gruplar"] for yy in g["yapraklar"] for f in yy["aileler"]]
        self.assertEqual(len(ids), len(set(ids)), "%s: aile id'leri tekil değil" % ad)
        json.dumps(y, ensure_ascii=False)  # serileştirilebilir
        if y["meta"].get("kaynak") != "acil düzen":
            self.duzen(urunler, y, ad)
        return y

    def duzen(self, urunler, y, ad=""):
        """Yerleşim yalnız tür + marka: her ürün kendi türünün bölümünde, kendi markasının grubunda; sıralar Türkçe A–Z."""
        tur_of, marka_of = {}, {}
        for p in urunler:
            if isinstance(p, dict) and isinstance(p.get("handle"), str) and p["handle"].strip():
                t = p.get("type") if isinstance(p.get("type"), str) else ""
                m = p.get("brand") if isinstance(p.get("brand"), str) else ""
                tur_of[p["handle"].strip()], marka_of[p["handle"].strip()] = t.strip(), m.strip()
        nolar = [b["no"] for b in y["bolumler"]]
        self.assertEqual(len(nolar), len(set(nolar)), "%s: bölüm no tekil değil" % ad)
        self.assertTrue(all(re.fullmatch(r"[a-z0-9-]+", n) for n in nolar), "%s: bölüm no URL anahtarı değil" % ad)
        turler = [b["tur"] for b in y["bolumler"]]
        self.assertEqual(len(turler), len(set(turler)), "%s: aynı tür iki bölümde" % ad)
        anahtar = [(t == "", BT.bant_no(t), BT.tr_sira(t)) for t in turler]
        self.assertEqual(anahtar, sorted(anahtar), "%s: türler Türkçe A–Z değil" % ad)
        for b in y["bolumler"]:
            self.assertEqual(b["bant"]["no"], BT.bant_no(b["tur"]), "%s: bant" % ad)
            self.assertEqual(b["ad"], b["tur"] or BT.BOS_TUR_AD)
            ms = [g.get("marka") or "" for g in b["gruplar"]]
            self.assertEqual(len(ms), len(set(ms)), "%s: aynı marka iki grupta (%s)" % (ad, b["ad"]))
            self.assertEqual([(m == "", BT.tr_sira(m)) for m in ms], sorted((m == "", BT.tr_sira(m)) for m in ms), "%s: markalar A–Z değil" % ad)
            for g in b["gruplar"]:
                self.assertEqual(g["ad"], g.get("marka") or "Markasız")
                self.assertEqual(len(g["yapraklar"]), 1)
                for f in g["yapraklar"][0]["aileler"]:
                    for r in list(f["satirlar"]) + [x for a in f["alt_gruplar"] for x in a["satirlar"]]:
                        h = r["handle"]
                        if h in tur_of:
                            self.assertEqual(tur_of[h], b["tur"], "%s: %s türünün bölümünde değil" % (ad, h))
                            self.assertEqual(marka_of[h], g.get("marka") or "", "%s: %s markasının grubunda değil" % (ad, h))

    # --- gerçek veri
    def test_fikstur_tam(self):
        y = self.kontrol(TABAN, ad="fikstür")
        self.assertEqual(y["meta"]["urun_yerlesen"], len(TABAN))
        self.assertFalse(y["meta"]["kaynak"] == "acil düzen")

    def test_belirlenimci(self):
        a = Y.yapi_kur(TABAN[:300])
        b = Y.yapi_kur(list(reversed(TABAN[:300])))
        self.assertEqual(json.dumps(a, ensure_ascii=False, sort_keys=True), json.dumps(b, ensure_ascii=False, sort_keys=True))

    # --- bozulmalar
    def test_karisik_bozulmalar(self):
        rnd = random.Random(20261203)
        for tur in range(4):
            urunler = copy.deepcopy(rnd.sample(TABAN, 350))
            for p in urunler:
                z = rnd.random()
                if z < 0.08:
                    p["type"] = "Yepyeni Tür %d" % rnd.randint(1, 5)
                elif z < 0.12:
                    p["title"] = rnd.choice(["", None, "   "])
                elif z < 0.16:
                    p["rows"] = rnd.choice([[], None])
                elif z < 0.20:
                    p["images"], p["image"] = [], None
                    for r in p.get("rows") or []:
                        r["image"] = None
                elif z < 0.24:
                    p["options"] = None
                elif z < 0.30:
                    p["title"] = rnd.choice(TUHAF) + (p.get("title") or "") + rnd.choice(TUHAF)
                    p["brand"] = rnd.choice(TUHAF)
                elif z < 0.34:
                    for k in ("brand", "type", "tags", "collections", "description", "bullets", "specs", "url"):
                        p[k] = None
                elif z < 0.37:
                    p["specs"] = rnd.choice([{"columns": None, "rows": [{"label": None}]}, "bozuk", {"rows": [1, 2]},
                                             {"columns": ["a"], "rows": [{"label": "x", "values": []}]}])
                elif z < 0.40:
                    for r in p.get("rows") or []:
                        r["traits"] = rnd.choice([None, "", " · ", "a · b · c · d", rnd.choice(TUHAF)])
                        r["id"] = rnd.choice([r.get("id"), None, 7, "dup"])
            # yinelenen başlık (handle'lar Shopify'da tekildir)
            for _ in range(10):
                a, b = rnd.sample(urunler, 2)
                b["title"] = a.get("title")
            urunler.append({"handle": None, "title": None, "rows": None})
            urunler.append({})
            self.kontrol(urunler, ad="karışık #%d" % tur)

    def test_bilinmeyen_turler_ve_koleksiyonsuz(self):
        urunler = copy.deepcopy(TABAN[:200])
        for i, p in enumerate(urunler):
            p["type"] = "Hiç Görülmemiş %d" % (i % 7)
            p["collections"] = []
            p["tags"] = []
        y = self.kontrol(urunler, ad="bilinmeyen türler")
        self.assertEqual([b["ad"] for b in y["bolumler"]], ["Hiç Görülmemiş %d" % i for i in range(7)])

    # --- tür ve marka değişiklikleri (yerleşimin tek kuralı)
    def test_yeni_tur_belirir_digerleri_yerinde(self):
        a = self.kontrol(TABAN, ad="taban")
        urunler = copy.deepcopy(TABAN)
        urunler[5]["type"] = "Zeytinyağı"
        urunler[6]["type"] = "Ayran"
        b = self.kontrol(urunler, ad="yeni tür")
        na, nb = {x["tur"]: x["no"] for x in a["bolumler"]}, {x["tur"]: x["no"] for x in b["bolumler"]}
        self.assertIn("Zeytinyağı", nb)
        self.assertIn("Ayran", nb)
        self.assertEqual(nb["Zeytinyağı"], "zeytinyagi")
        for t, no in na.items():
            if t in nb:
                self.assertEqual(nb[t], no, "kalan türün URL anahtarı değişti: %s" % t)
        self.assertEqual(next(x for x in b["bolumler"] if x["tur"] == "Ayran")["bant"]["no"], 1)

    def test_tur_kaybolur(self):
        urunler = [p for p in copy.deepcopy(TABAN) if p.get("type") != "Şurup"]
        y = self.kontrol(urunler, ad="tür kayboldu")
        self.assertNotIn("Şurup", [b["tur"] for b in y["bolumler"]])
        self.assertNotIn("surup", [b["no"] for b in y["bolumler"]])

    def test_tur_yeniden_adlandirilir(self):
        urunler = copy.deepcopy(TABAN)
        for p in urunler:
            if p.get("type") == "Kapak":
                p["type"] = "Bardak Kapağı"
        y = self.kontrol(urunler, ad="tür yeniden adlandırıldı")
        turler = [b["tur"] for b in y["bolumler"]]
        self.assertNotIn("Kapak", turler)
        b = next(x for x in y["bolumler"] if x["tur"] == "Bardak Kapağı")
        self.assertEqual((b["no"], b["bant"]["etiket"]), ("bardak-kapagi", "A–B"))

    def test_turu_bos_urun_en_sonda(self):
        urunler = copy.deepcopy(TABAN[:300])
        urunler[0]["type"] = ""
        urunler[1]["type"] = None
        urunler[2]["type"] = "   "
        y = self.kontrol(urunler, ad="türü boş")
        son = y["bolumler"][-1]
        self.assertEqual((son["no"], son["ad"], son["bant"]["no"]), (BT.BOS_TUR_NO, BT.BOS_TUR_AD, 8))
        self.assertEqual(sum(1 for b in y["bolumler"] if b["tur"] == ""), 1)

    def test_markasi_bos_urun_markasiz_grupta_en_sonda(self):
        urunler = copy.deepcopy(TABAN[:300])
        t = urunler[0]["type"]
        urunler[0]["brand"] = ""
        urunler[1]["type"], urunler[1]["brand"] = t, None
        y = self.kontrol(urunler, ad="markası boş")
        b = next(x for x in y["bolumler"] if x["tur"] == t)
        self.assertEqual(b["gruplar"][-1]["ad"], "Markasız")
        self.assertEqual(sum(1 for g in b["gruplar"] if g["ad"] == "Markasız"), 1)

    def test_400_satirli_tur(self):
        base = next(p for p in TABAN if len(p.get("rows") or []) == 1)
        urunler = copy.deepcopy(TABAN[:100])
        for i in range(400):
            q = copy.deepcopy(base)
            q["handle"] = "dev-tur-%03d" % i
            q["title"] = "Dev Tür Ürünü %d, %d ml" % (i, 100 + 50 * (i % 6))
            q["type"] = "Dev Tür"
            q["brand"] = "Marka %d" % (i % 3)
            q["rows"] = [dict(q["rows"][0], id="dev-%d" % i, sku="DEV%03d" % i)]
            urunler.append(q)
        y = self.kontrol(urunler, ad="400 satırlı tür")
        b = next(x for x in y["bolumler"] if x["tur"] == "Dev Tür")
        self.assertEqual([g["ad"] for g in b["gruplar"]], ["Marka 0", "Marka 1", "Marka 2"])

    def test_150_tur(self):
        urunler = copy.deepcopy(TABAN[:600])
        harf = "ABCÇDEFGĞHIİJKLMNOÖPRSŞTUÜVYZ0Qwx"
        for i, p in enumerate(urunler):
            p["type"] = "%s tür %03d" % (harf[(i % 150) % len(harf)], i % 150)
        y = self.kontrol(urunler, ad="150 tür")
        self.assertEqual(len(y["bolumler"]), len({p["type"] for p in urunler}))
        self.assertEqual(len(y["bolumler"]), 150)
        self.assertEqual(sorted({b["bant"]["no"] for b in y["bolumler"]}), [1, 2, 3, 4, 5, 6, 7])

    def test_ayni_slug_iki_tur(self):
        urunler = copy.deepcopy(TABAN[:200])
        urunler[0]["type"] = "Kapak"
        urunler[1]["type"] = "kapak"
        urunler[2]["type"] = "KAPAK "
        y = self.kontrol(urunler, ad="aynı slug")
        # Shopify'da üç ayrı değer: üç bölüm (birleştirme Shopify'da yapılır), URL anahtarları tekil
        nolar = sorted(b["no"] for b in y["bolumler"] if BT.tur_slug(b["tur"]) == "kapak")
        self.assertEqual(nolar, ["kapak", "kapak-2", "kapak-3"])

    def test_300_varyantli_urun(self):
        p = copy.deepcopy(next(x for x in TABAN if len(x["rows"]) >= 2))
        p["handle"] += "-300-varyant"   # Shopify'da handle tekildir: test ürünü de kendi handle'ını alır
        base = p["rows"][0]
        p["rows"] = []
        p["options"] = ["Renk", "Boy", "Adet"]
        for i in range(300):
            r = dict(base, id="v%d" % i, traits="Renk %d · %d cm" % (i % 15, 10 + i // 15), sku="SKU-%d" % i)
            p["rows"].append(r)
        q = copy.deepcopy(p)
        q["handle"] += "-ikiz"
        q["rows"] = q["rows"][:150]
        for r in q["rows"]:
            r["traits"] = "tek parça"  # bölünemeyen eksen
        self.kontrol(TABAN[:100] + [p, q], ad="300 varyant")

    def test_bos_ve_bozuk_aile_kurallari(self):
        eski = dict(Y._AYAR_ONBELLEK) if Y._AYAR_ONBELLEK else None
        try:
            Y.ayarlar()
            normal = Y.yapi_kur(TABAN[:400])
            Y._AYAR_ONBELLEK["cfg"] = {}
            bos = self.kontrol(TABAN[:400], ad="boş aile_kurallari")
            # aile kuralları yalnız satırların gruplanışını etkiler: bölüm ve gruplar aynı kalır
            self.assertEqual([(b["no"], [g["ad"] for g in b["gruplar"]]) for b in normal["bolumler"]],
                             [(b["no"], [g["ad"] for g in b["gruplar"]]) for b in bos["bolumler"]])
            Y._AYAR_ONBELLEK["words"] = {}
            self.kontrol(TABAN[:200], ad="boş başlık kelimeleri")
            Y._AYAR_ONBELLEK["cfg"] = {"buyuk_aile_esigi": "kırk", "marka_koleksiyonu": None, "alt_turler": {"Şurup": [5, None]},
                                       "cogul": {"Şurup": 7}, "seriler": "x"}
            self.kontrol(TABAN[:300], ad="bozuk aile_kurallari")
        finally:
            Y._AYAR_ONBELLEK.clear()
            if eski:
                Y._AYAR_ONBELLEK.update(eski)

    def test_bos_ve_tek(self):
        y = Y.yapi_kur([])
        self.assertEqual(y["meta"]["kontrol"]["urun_girdi"], 0)
        self.kontrol([{"handle": "tek"}], ad="tek ürün")
        self.kontrol([None, 5, "x", {"handle": "a", "rows": [None, {"id": None}]}], ad="çöp girdiler")

    # --- güvenlik ağları (kuralların içinde hata çıkarsa)
    def test_aile_kurucu_hata_verirse(self):
        asil = Y.Builder.leaf_families
        kotu = {p["handle"] for p in TABAN[:400:7]}

        def bozuk(self, prods, leaf_ctx):
            if any(p["handle"] in kotu for p in prods):
                raise RuntimeError("deneme")
            return asil(self, prods, leaf_ctx)
        Y.Builder.leaf_families = bozuk
        try:
            y = self.kontrol(TABAN[:400], ad="aile kurucu hatası")
        finally:
            Y.Builder.leaf_families = asil
        nedenler = " ".join(u["neden"] for u in y["meta"]["uyarilar"])
        self.assertIn("basit aile", nedenler)

    def test_satir_kaybi_onarilir(self):
        asil = Y.Builder.leaf_families

        def kayipli(self, prods, leaf_ctx):
            fams = asil(self, prods, leaf_ctx)
            for f in fams:  # her ailenin ilk satırını "kaybet", ikinci satırı çiftle
                if len(f["satirlar"]) >= 2:
                    f["satirlar"] = f["satirlar"][1:] + f["satirlar"][1:2]
            return fams
        Y.Builder.leaf_families = kayipli
        try:
            y = self.kontrol(TABAN[:300], ad="satır kaybı")
        finally:
            Y.Builder.leaf_families = asil
        self.assertTrue(any("basit aileyle eklendi" in u["neden"] for u in y["meta"]["uyarilar"]))

    def test_son_care_duzeni(self):
        asil = Y._kur
        Y._kur = lambda *a, **k: 1 / 0
        try:
            y = self.kontrol(TABAN[:50], ad="acil düzen")
        finally:
            Y._kur = asil
        self.assertEqual(y["meta"]["kaynak"], "acil düzen")

    # --- normalleştirme
    def test_normallestirme_bozuk_ham(self):
        rnd = random.Random(7)
        ham = [_sentetik_ham(i, rnd) for i in range(150)]
        for h in ham:
            z = rnd.random()
            if z < 0.1:
                h["variants"] = None
            elif z < 0.2:
                h["options"] = [None, {"name": None}]
            elif z < 0.3:
                h["descriptionHtml"] = "<table><tr><td>Koli içi</td><td>x</td></tr>" * 3
            elif z < 0.4:
                for v in h["variants"] or []:
                    v["options"] = None
            elif z < 0.5:
                h["images"] = [None, 5, {"url": None}]
        ham.append({"handle": "bos"})
        ham.append(None)
        big = {"handle": "cok-varyant", "title": "Çok varyantlı", "options": [{"name": "Renk"}, {"name": "Adet"}],
               "variants": [{"id": str(i), "options": ["R%d" % (i % 60), str((i // 60 + 1) * 10)]} for i in range(180)]}
        ham.append(big)
        out = U.normallestir(ham)
        self.assertEqual(len(out), len([h for h in ham if isinstance(h, dict)]))
        self.assertTrue(all(p["rows"] for p in out))
        by = {p["handle"]: p for p in out}
        self.assertEqual(by["urun-0"]["url"], "https://alacamdagitim.com/products/urun-0")   # onlineStoreUrl yok
        self.assertEqual(len(by), len([h for h in ham if isinstance(h, dict)]))              # ürün kaybı / ekleme yok
        cv = next(p for p in out if p["handle"] == "cok-varyant")
        self.assertEqual(len(cv["rows"]), 60)  # Adet satır üretmez
        self.kontrol(out, ad="normalleştirilmiş bozuk ham")


class FiyatDuzeniYaniti(unittest.TestCase):
    """/api/katalog ?f=1: fiyatlı düzen ayrı anahtarla önbelleklenir (süreç içi ve son sağlam yanıt), başlıklar herkese açık düzenle
    aynı; f yoksa ya da 1 değilse yanıt herkese açık düzendir. Shopify'a ve ağa gidilmez (veri: yedek dosya)."""

    class _Istek:
        def __init__(self, yol):
            import io
            self.path, self.command, self.headers = yol, "GET", {}
            self.durum, self.basliklar, self.wfile = None, {}, io.BytesIO()

        def send_response(self, d):
            self.durum = d

        def send_header(self, k, v):
            self.basliklar[k] = v

        def end_headers(self):
            pass

    def test_fiyatli_duzen_ayri_onbellek(self):
        sys.path.insert(0, str(ROOT))
        from canli import derle, yanit
        v = derle.yedek_oku()
        v.update(kaynak="shopify", surum="test-fiyat-yanit")       # sağlam veri gibi: yanıt önbelleğe girer
        eski = yanit.hazir_veri
        yanit.hazir_veri = lambda h, zaman_asimi=3.0, sabir=0.0: (v, False)
        try:
            sonuc = {}
            for yol in ("p=kitap", "p=kitap&f=1", "p=kitap&f=0", "p=css", "p=css&f=1", "p=bant-1", "p=bant-1&f=1", "p=ana&f=1"):
                h = self._Istek("/api/katalog?" + yol)
                yanit.katalog_get(h)
                self.assertEqual(h.durum, 200, yol)
                sonuc[yol] = (h.wfile.getvalue().decode("utf-8"), h.basliklar)
            fy = re.compile(r'class="(?:[^"]*\s)?fy(?:\s[^"]*)?"')
            kitap = json.loads(sonuc["p=kitap"][0])
            kitap_f = json.loads(sonuc["p=kitap&f=1"][0])
            self.assertIsNone(fy.search(kitap["html"]), "herkese açık kitapta fy")
            self.assertIn('<th class="fy" scope="col">Fiyat</th>', kitap_f["html"])
            self.assertEqual(sonuc["p=kitap&f=0"][0], sonuc["p=kitap"][0], "f=0 herkese açık düzen olmalı")
            self.assertNotIn(".fy", sonuc["p=css"][0])
            self.assertIn(".lt td.fy", sonuc["p=css&f=1"][0])
            self.assertIsNone(fy.search(sonuc["p=bant-1"][0]))
            self.assertIsNotNone(fy.search(sonuc["p=bant-1&f=1"][0]))
            self.assertIsNone(re.search(r'<td class="fy"[^>]*>[^<]', kitap_f["html"] + sonuc["p=bant-1&f=1"][0]), "fiyat hücresi boş değil")
            for yol in sonuc:
                self.assertEqual(sonuc[yol][1].get("Cache-Control"), yanit.ONBELLEK, yol)
            # son sağlam yanıt ve süreç önbelleği: ayrı anahtarlar
            for p in ("kitap:1:0", "css", "bant-1"):
                acik = [k for k in yanit._son_saglam if k.startswith(p + "|") and not k.endswith("|f")]
                fiyatli = [k for k in yanit._son_saglam if k.startswith(p + "|") and k.endswith("|f")]
                self.assertTrue(acik and fiyatli, "%s: %s" % (p, sorted(yanit._son_saglam)))
            ic = [k[0] for k in derle._onbellek if k[1] == "test-fiyat-yanit"]
            self.assertTrue({"kitap:a", "kitap:f", "site:a", "site:f"} <= set(ic), ic)
        finally:
            yanit.hazir_veri = eski
            for k in [k for k in derle._onbellek if k[1] == "test-fiyat-yanit"]:
                derle._onbellek.pop(k, None)
            yanit._son_saglam.clear()


class Yanitlar(unittest.TestCase):
    """canli/yanit.py: ETag / 304, son sağlam yanıtların sınırı, parca, yanıt boyu ve /api/durum'un herkese açık gövdesi (ağ yok)."""

    class _Istek(FiyatDuzeniYaniti._Istek):
        def __init__(self, yol, **bas):
            super().__init__(yol)
            self.headers = {k.replace("_", "-"): v for k, v in bas.items()}

    def setUp(self):
        import os
        from canli import derle, yanit
        self.derle, self.y, self.os = derle, yanit, os
        self.v = derle.yedek_oku()
        self.v.update(kaynak="shopify", surum="test-yanit", zaman="2026-12-23T10:00:00Z")
        self.gecici = False
        self._eski = (yanit.hazir_veri, derle.kitap, derle.ana, derle.veri_al, derle.yapi_ozeti, os.environ.get("VERCEL_GIT_COMMIT_SHA"))
        yanit.hazir_veri = lambda h, zaman_asimi=3.0, sabir=0.0: (self.v, self.gecici)
        derle.kitap = lambda veri, *a: {"html": '<section class="sayfa pg"></section>', "sayfa_sayisi": 1, "tasarim": list(map(str, a)),
                                        "meta": {"surum": veri["surum"], "zaman": veri["zaman"]}}
        derle.ana = lambda veri, *a: "<p>%s %s</p>" % (veri["zaman"], a)
        derle.veri_al = lambda **k: self.v
        derle.yapi_ozeti = lambda veri: {"tamam": True}
        os.environ["VERCEL_GIT_COMMIT_SHA"] = "aaaaaaa1"
        yanit._son_saglam.clear()

    def tearDown(self):
        y, d = self.y, self.derle
        y.hazir_veri, d.kitap, d.ana, d.veri_al, d.yapi_ozeti, sha = self._eski
        if sha is None:
            self.os.environ.pop("VERCEL_GIT_COMMIT_SHA", None)
        else:
            self.os.environ["VERCEL_GIT_COMMIT_SHA"] = sha
        y._son_saglam.clear()
        y._durum_sh.update({"an": None, "omur": 0.0, "sonuc": None, "is": None})

    def al(self, yol, yontem="GET", **bas):
        h = self._Istek("/api/katalog?" + yol, **bas)
        h.command = yontem
        self.y.katalog_get(h)
        return h

    def test_etag_ve_304(self):
        e = self.al("p=kitap").basliklar["ETag"]
        self.assertRegex(e, r'^W/"[0-9a-f]{32}"$')
        for inm in (e, e[2:], '"baska", ' + e, "*"):
            for yontem in ("GET", "HEAD"):
                h = self.al("p=kitap", yontem, If_None_Match=inm)
                self.assertEqual((h.durum, h.wfile.getvalue(), h.basliklar["ETag"]), (304, b"", e), inm)
                self.assertEqual((h.basliklar["Cache-Control"], h.basliklar["X-Katalog-Surum"], h.basliklar["Vary"]),
                                 (self.y.ONBELLEK, "test-yanit", "Accept-Encoding"))
                self.assertFalse({"Content-Type", "Content-Length", "Content-Encoding"} & set(h.basliklar))
        self.assertIn("max-age=0", self.y.ONBELLEK)
        self.assertIn("s-maxage=60, stale-while-revalidate=604800", self.y.ONBELLEK)
        h = self.al("p=kitap", If_None_Match='W/"0"')
        self.assertEqual((h.durum, bool(h.wfile.getvalue())), (200, True))

    def test_etag_neyi_ayirir(self):
        e = self.al("p=kitap").basliklar["ETag"]
        digerleri = [self.al(y).basliklar["ETag"] for y in ("p=kitap&f=1", "p=kitap&on=6", "p=kitap&parca=2", "p=ana", "p=ana&f=1")]
        digerleri.append(self.al("p=kitap", Accept_Encoding="gzip").basliklar["ETag"])
        self.assertEqual(len(set(digerleri + [e])), len(digerleri) + 1)
        self.os.environ["VERCEL_GIT_COMMIT_SHA"] = "bbbbbbb2"                       # yeni yayın
        self.assertNotEqual(self.al("p=kitap").basliklar["ETag"], e)

    def test_eski_tasarim_adresleri_normal_katalogu_acar(self):
        """Kaldırılan tasarımların ?tema= / ?kapak= / ?renk= adresleri: aynı yanıt, aynı etiket, aynı önbellek kaydı."""
        for temel in ("p=kitap", "p=kitap&f=1", "p=kitap&on=6", "p=ana", "p=ana&f=1"):
            b = self.al(temel)
            n = len(self.y._son_saglam)
            for ek in ("&tema=klasik", "&kapak=serit", "&renk=sakin", "&tema=yatay&kapak=kartlar&renk=gecis", "&tema=yok-boyle"):
                h = self.al(temel + ek)
                self.assertEqual((h.durum, h.wfile.getvalue(), h.basliklar["ETag"]), (200, b.wfile.getvalue(), b.basliklar["ETag"]), temel + ek)
                self.assertEqual(self.al(temel + ek, If_None_Match=b.basliklar["ETag"]).durum, 304)
            self.assertEqual(len(self.y._son_saglam), n, temel)

    def test_yalniz_zaman_degisirse_304_yeni_zamani_tasir(self):
        e, ana = self.al("p=kitap").basliklar["ETag"], self.al("p=ana").basliklar["ETag"]
        self.v = dict(self.v, zaman="2026-12-23T10:05:00Z")
        h = self.al("p=kitap", If_None_Match=e)
        self.assertEqual((h.durum, h.basliklar["X-Katalog-Zaman"]), (304, "2026-12-23T10:05:00Z"))
        self.assertEqual(self.al("p=ana", If_None_Match=ana).durum, 200)             # zamanı metinde gösteren sayfa yenilenir
        self.v = dict(self.v, surum="yeni-surum")
        self.assertEqual(self.al("p=kitap", If_None_Match=e).durum, 200)

    def test_veri_ve_hata_etiketsiz(self):
        for yol, durum in (("p=veri", 200), ("p=yok", 404)):
            h = self.al(yol, If_None_Match="*")
            self.assertEqual((h.durum, "ETag" in h.basliklar), (durum, False), yol)

    def test_parca_ve_son_saglam_siniri(self):
        for p in ["", "1", "0", "-5", "abc", "1.5"] + [str(i) for i in range(2, 200)]:
            self.assertEqual(self.al("p=kitap&parca=" + p).durum, 200)
        self.assertEqual(len(self.y._son_saglam), self.y.PARCA_SINIR)
        s = self.y.SonSaglam(adet=3, boy=100)
        for i in range(4):
            s.koy(i, (b"x" * 10, "t", None, {}))
        self.assertEqual((list(s), s.toplam), ([1, 2, 3], 30))
        s.al(1)
        s.koy(5, ("ü" * 30, "t", None, {}))
        self.assertEqual((list(s), s.toplam), ([3, 1, 5], 80))
        s.koy(5, (b"y" * 95, "t", None, {}))
        self.assertEqual((list(s), s.toplam), ([5], 95))
        s.koy(6, (b"z" * 101, "t", None, {}))
        self.assertEqual((list(s), s.toplam), ([], 0))

    def test_hata_olursa_son_saglam_yanit(self):
        iyi = self.al("p=kitap").wfile.getvalue()
        self.derle.kitap = lambda *a: 1 / 0
        h = self.al("p=kitap")
        self.assertEqual((h.durum, h.wfile.getvalue(), h.basliklar["X-Katalog-Durum"]), (200, iyi, "son-saglam"))

    def test_veri_siniri_sikistirilmis_boyla(self):
        """gzip'li istemciye sınır sıkıştırılmış boyla ölçülür: veri kırpılmaz; gzip'siz istemcide açık boy geçerlidir."""
        eski, self.y.SINIR = self.y.SINIR, 1_500_000
        try:
            ham = json.loads(self.al("p=veri").wfile.getvalue())
            import gzip
            gz = json.loads(gzip.decompress(self.al("p=veri", Accept_Encoding="gzip").wfile.getvalue()))
        finally:
            self.y.SINIR = eski
        self.assertTrue(ham["kirpildi"])
        self.assertNotIn("kirpildi", gz)
        self.assertEqual(gz["urunler"], self.v["urunler"])
        self.assertEqual(len(ham["urunler"]), len(self.v["urunler"]))

    def test_hata_metni_acik_yanitta_yok(self):
        self.v["tani"] = {"son_hata_denemeleri": [{"yol": "artimli", "kod": "query_failed", "ileti": "gizli ayrıntı"}]}
        g = self.al("p=veri").wfile.getvalue().decode("utf-8")
        self.assertNotIn("gizli ayrıntı", g)
        self.assertEqual(json.loads(g)["tani"]["son_hata_denemeleri"], [{"yol": "artimli", "kod": "query_failed"}])

    # --- /api/durum
    def _durum(self):
        h = self._Istek("/api/durum")
        self.y.durum_get(h)
        self.assertEqual((h.durum, h.basliklar["Cache-Control"]), (200, "public, max-age=0, s-maxage=15"))
        self.assertNotIn("ETag", h.basliklar)
        return json.loads(h.wfile.getvalue())

    def test_durum(self):
        sh, y = self.y.shopify, self.y
        eski = (sh.ayar_var, sh.ayarlar, sh.Istemci, sh.yetkiler, sh.aktif_sayisi, y.time)
        n, okuma, an = len(self.v["urunler"]), [], [1000.0]
        yetki = sorted(y.TOPTAN_YETKILERI) + ["read_products"]
        aktif = [n]

        class Saat:
            time, sleep, strptime = staticmethod(eski[5].time), staticmethod(lambda s: None), staticmethod(eski[5].strptime)
            monotonic = staticmethod(lambda: an[0])

        def yetkiler(ist):
            okuma.append(1)
            if isinstance(yetki, Exception):
                raise yetki
            return "Mağaza", list(yetki)
        sh.ayar_var, sh.ayarlar, sh.Istemci = lambda env=None: True, lambda env=None: {}, lambda cfg, son_tarih=None: None
        sh.yetkiler, sh.aktif_sayisi, y.time = yetkiler, lambda ist=None: (aktif[0], "EXACT"), Saat
        self.v["tani"] = {"dahil_urun": n, "son_hata_denemeleri": [{"kod": "x", "ileti": "gizli ayrıntı"}]}
        try:
            d = self._durum()
            self.assertEqual((d["ortam"]["surum_kaydi"], d["kaynak"], d["surum"]), ("aaaaaaa", "shopify", "test-yanit"))
            us = d["urun_sayilari"]
            self.assertEqual((us["shopify_aktif"], us["katalog_urun"], us["tarama_aktif"]), (n, n, n))
            self.assertIn("esit", us)
            for alan in ("sayilar", "kontrol", "uyari_sayisi", "esitleme", "zaman", "sure_sn"):
                self.assertIn(alan, d)
            self.assertEqual((d["shopify"]["erisilebilir"], d["shopify"]["toptan_yetkileri_tam"]), (True, True))
            metin = json.dumps(d, ensure_ascii=False)
            for yasak in ("degiskenler", "benzer_adlar", '"yetkiler"', "eksik_yetki", "read_products", "write_customers",
                          "SHOPIFY_", "gizli ayrıntı", '"ileti"', "pdf_tetik"):
                self.assertNotIn(yasak, metin)
            an[0] += 50
            self._durum()
            self.assertEqual(len(okuma), 1)                                            # 60 sn süreç içi
            aktif[0] = n + 1
            an[0] += 11
            self.assertFalse(self._durum()["urun_sayilari"]["esit"])
            self.assertEqual(len(okuma), 2)
            aktif[0] = n
            an[0] += 11                                                               # tutmayan sayım 10 sn sonra yeniden sorulur
            self.assertEqual(self._durum()["urun_sayilari"]["shopify_aktif"], n)
            self.assertEqual(len(okuma), 3)
            yetki.remove("write_customers")
            an[0] += 61
            self.assertIs(self._durum()["shopify"]["toptan_yetkileri_tam"], False)
            yetki = sh.ShopifyHatasi("access_denied", "", ["gizli ayrıntı"])
            an[0] += 61
            d = self._durum()
            self.assertEqual((d["shopify"]["hata_kodu"], d["shopify"]["toptan_yetkileri_tam"]), ("access_denied", None))
            self.assertIsNone(d["urun_sayilari"]["esit"])
            self.assertNotIn("gizli ayrıntı", json.dumps(d, ensure_ascii=False))
        finally:
            sh.ayar_var, sh.ayarlar, sh.Istemci, sh.yetkiler, sh.aktif_sayisi, y.time = eski


if __name__ == "__main__":
    unittest.main(verbosity=2)
