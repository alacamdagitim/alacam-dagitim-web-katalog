"""Dayanıklılık testi: yapi_kur() bozuk / beklenmedik veride istisna fırlatmamalı, her ürünü tam bir kez
yerleştirmeli ve satır sayısını korumalı. Normalleştirme (canli/urunler.py) de bozuk ham veride çökmemeli.

  python3 -I scripts/test_dayaniklilik.py        (yaklaşık 20-30 sn)
"""
import copy
import json
import random
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import yapi_kur as Y  # noqa: E402
from canli import urunler as U  # noqa: E402

TUHAF = ["", " ", "​", "İıIi̇", "🍵☕️ Çay", "ﷺ عربي", "á̂̃", "\x00\x07", "x" * 400,
         "%s|%s" % ("ü" * 3, "ğ" * 3), "<b>kalın</b>", "  çok   boşluk  ", "Ⅻ ½ ℃ ㎖", "퟿", "…", "\n\t"]


def _urunler():
    p = ROOT / "veri" / "yedek" / "urunler.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))["urunler"]
    return json.loads((ROOT / "veri" / "katalog.json").read_text(encoding="utf-8"))["products"]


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
    def kontrol(self, urunler, menu_metni=None, ad=""):
        n_urun = sum(1 for p in urunler if isinstance(p, dict))
        n_satir = beklenen_satir(urunler)
        y = Y.yapi_kur(urunler, menu_metni=menu_metni)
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
        return y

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
        self.assertTrue(any(b["ad"] == Y.DIGER_BOLUM or any(yy["ad"] == Y.DIGER_YAPRAK for g in b["gruplar"]
                                                            for yy in g["yapraklar"]) for b in y["bolumler"])
                        or y["meta"]["urun_yerlesen"] == 200)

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

    def test_bos_tur_esleme_ve_bozuk_menu(self):
        eski = dict(Y._AYAR_ONBELLEK) if Y._AYAR_ONBELLEK else None
        try:
            Y.ayarlar()
            Y._AYAR_ONBELLEK["cfg"] = {}
            self.kontrol(TABAN[:400], ad="boş tur_esleme")
            Y._AYAR_ONBELLEK["words"] = {}
            self.kontrol(TABAN[:200], menu_metni="  yanlış girinti\n\t\tsekme\nÜst\n      çok derin |x\n", ad="bozuk menü")
            self.kontrol(TABAN[:200], menu_metni="Tek Bölüm\n", ad="yapraksız menü")
            Y._AYAR_ONBELLEK["cfg"] = {"turler": {"Şurup": {"yaprak": "Yok > Böyle > Yaprak", "zorla": True}},
                                       "anahtar_kurallari": [{"tur": None, "baslik_iceren": None, "yaprak": 5}],
                                       "aile": {"buyuk_aile_esigi": "kırk", "marka_koleksiyonu": None}}
            self.kontrol(TABAN[:300], ad="bozuk tur_esleme")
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
