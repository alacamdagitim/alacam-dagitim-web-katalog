"""Artımlı eşitleme testi (canli/esitle.py + canli/derle.veri_al) sahte bir Shopify taşıyıcısıyla.

  python3 -I scripts/test_esitleme.py        (birkaç saniye; ağ kullanmaz)

Sahte mağaza GraphQL sorgularını işlem adına göre yanıtlar, saati her istekte 0,4 sn ilerletir.
Denenenler: soğuk başlangıç (taban yok / eski şema) birkaç adımda tamamlanır ve tam okumayla aynı sonucu verir;
değişiklik yokken az istek; değişen, yeni, silinen, taslağa alınan (çıkar), çevrimiçi mağazada yayında olmayan
(ACTIVE olduğu için kalır) ürün; koleksiyon üyeliği
(koleksiyon updatedAt değişince hemen, değişmezse koleksiyon geçişinde), koleksiyon adı; hata sırasında taban korunur.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from canli import derle, esitle, shopify, urunler as U  # noqa: E402

STORE = "https://alacamdagitim.com"


class Saat:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class Magaza:
    """Sahte Shopify: ürünler ve koleksiyonlar; her değişiklik updatedAt'i ilerletir."""

    def __init__(self, n=600, kol=30):
        self.sayac = 0
        self.kollar = {}
        for c in range(1, kol + 1):
            self.kollar[str(9000 + c)] = {"handle": "kol-%d" % c, "title": "Koleksiyon %d" % c, "u": self._u()}
        self.urunler = {}
        for i in range(1, n + 1):
            pid = str(100000 + i)
            nv = 1 if i % 7 else (3 if i % 21 else (14 if i % 42 else 30))    # birkaç çok varyantlı ürün (30: taşma yolu)
            self.urunler[pid] = {
                "handle": "urun-%d" % i, "title": "Ürün %d" % i, "vendor": "Marka %d" % (i % 5), "productType": "Tür %d" % (i % 9),
                "tags": ["t%d" % (i % 4)], "descriptionHtml": "<p>Açıklama %d</p>" % i, "status": "ACTIVE",
                "url": "%s/products/urun-%d" % (STORE, i),
                "images": ["https://cdn.shopify.com/u%d_%d.jpg" % (i, k) for k in range(i % 4)],
                "options": [{"name": "Boy", "position": 1}] if nv > 1 else [{"name": "Title", "position": 1}],
                "variants": [{"id": str(500000 + i * 100 + v), "sku": "SKU-%d-%d" % (i, v), "barcode": None,
                              "title": ("Boy %d" % v) if nv > 1 else "Default Title",
                              "sel": [{"name": "Boy" if nv > 1 else "Title", "value": ("Boy %d" % v) if nv > 1 else "Default Title"}]}
                             for v in range(nv)],
                "cids": sorted({str(9000 + 1 + (i % kol)), str(9000 + 1 + (i * 7 % kol))} | ({str(9000 + 1 + k) for k in range(10)} if i == 5 else set())),
                "u": self._u(),
            }
        self.istek = 0
        self.ad_sayaci = {}
        self.hata_ver = None   # işlem adı -> ShopifyHatasi

    def _u(self):
        self.sayac += 1
        return "2026-12-01T%02d:%02d:%02dZ" % (self.sayac // 3600 % 24, self.sayac // 60 % 60, self.sayac % 60) + "#%d" % self.sayac

    def dokun(self, pid, **alan):
        self.urunler[pid].update(alan)
        self.urunler[pid]["u"] = self._u()

    # ---- GraphQL biçimleri
    def _sirali(self):
        return sorted(self.urunler, key=int)

    @staticmethod
    def _sayfa(liste, after, n):
        i = int(after) if after else 0
        parca = liste[i:i + n]
        return parca, {"hasNextPage": i + n < len(liste), "endCursor": str(i + n) if parca else None}

    def _dugum(self, pid, v):
        p = self.urunler[pid]
        cols = [{"id": "gid://shopify/Collection/%s" % c, "handle": self.kollar[c]["handle"], "title": self.kollar[c]["title"]}
                for c in p["cids"] if c in self.kollar]
        vs = [{"id": "gid://shopify/ProductVariant/%s" % x["id"], "sku": x["sku"], "barcode": x["barcode"],
               "title": x["title"], "selectedOptions": x["sel"], "image": None} for x in p["variants"]]
        return {"id": "gid://shopify/Product/%s" % pid, "handle": p["handle"], "title": p["title"], "vendor": p["vendor"],
                "productType": p["productType"], "tags": p["tags"], "descriptionHtml": p["descriptionHtml"],
                "onlineStoreUrl": p["url"], "status": p["status"], "options": p["options"], "updatedAt": p["u"],
                "images": {"nodes": [{"url": u} for u in p["images"][:10]]},
                "variants": {"nodes": vs[:v], "pageInfo": {"hasNextPage": len(vs) > v, "endCursor": str(v) if len(vs) > v else None}},
                "collections": {"nodes": cols[:esitle.KOL_URUN], "pageInfo": {"hasNextPage": len(cols) > esitle.KOL_URUN}}}

    def yanit(self, ad, d):
        if ad == "KatalogKoleksiyonlar":
            ids = sorted(self.kollar, key=int)
            parca, pi = self._sayfa(ids, d.get("after"), 250)
            return {"collections": {"pageInfo": pi, "nodes": [
                {"id": "gid://shopify/Collection/%s" % c, "handle": self.kollar[c]["handle"], "title": self.kollar[c]["title"],
                 "updatedAt": self.kollar[c]["u"]} for c in parca]}}, 30
        if ad == "KatalogKoleksiyonDilimi":
            import re
            m = re.search(r"id:>(\d+)", d["q"])
            assert "status:active" in d["q"]
            liste = [p for p in self._sirali() if self.urunler[p]["status"] == "ACTIVE" and (not m or int(p) > int(m.group(1)))]
            parca = liste[:d["n"]]
            nodes = []
            for pid in parca:
                cs = [c for c in self.urunler[pid]["cids"] if c in self.kollar]
                nodes.append({"id": "gid://shopify/Product/%s" % pid, "collections": {
                    "pageInfo": {"hasNextPage": len(cs) > esitle.KOL_URUN},
                    "nodes": [{"id": "gid://shopify/Collection/%s" % c} for c in cs[:esitle.KOL_URUN]]}})
            return {"products": {"pageInfo": {"hasNextPage": len(liste) > d["n"]}, "nodes": nodes}}, 2 + d["n"] * 11
        if ad in ("KatalogTarama", "KatalogKoleksiyonTaramasi"):
            n = 250 if ad == "KatalogTarama" else d["n"]
            parca, pi = self._sayfa([p for p in self._sirali() if self.urunler[p]["status"] == "ACTIVE"], d.get("after"), n)
            nodes = []
            for pid in parca:
                p = self.urunler[pid]
                x = {"id": "gid://shopify/Product/%s" % pid, "handle": p["handle"], "updatedAt": p["u"], "status": p["status"],
                     "onlineStoreUrl": p["url"]}
                if ad == "KatalogKoleksiyonTaramasi":
                    cs = [c for c in p["cids"] if c in self.kollar]
                    x["collections"] = {"pageInfo": {"hasNextPage": len(cs) > esitle.KOL_URUN},
                                        "nodes": [{"id": "gid://shopify/Collection/%s" % c} for c in cs[:esitle.KOL_URUN]]}
                nodes.append(x)
            return {"products": {"pageInfo": pi, "nodes": nodes}}, 2 + len(parca) * (11 if ad != "KatalogTarama" else 1)
        if ad == "KatalogKoleksiyonUyeleri":
            cid = d["id"].rsplit("/", 1)[-1]
            uy = [p for p in self._sirali() if cid in self.urunler[p]["cids"]]
            parca, pi = self._sayfa(uy, d.get("after"), 250)
            return {"collection": {"products": {"pageInfo": pi, "nodes": [{"id": "gid://shopify/Product/%s" % p} for p in parca]}}}, 252
        if ad == "KatalogUrunGetir":
            nodes = []
            for g in d["ids"]:
                pid = g.rsplit("/", 1)[-1]
                nodes.append(self._dugum(pid, d["v"]) if pid in self.urunler else None)
            return {"nodes": nodes}, 60 * len(d["ids"])
        if ad == "KatalogVaryantlari":
            pid = d["id"].rsplit("/", 1)[-1]
            vs = self._dugum(pid, 10 ** 6)["variants"]["nodes"]
            parca, pi = self._sayfa(vs, d.get("after"), 100)
            return {"product": {"variants": {"pageInfo": pi, "nodes": parca}}}, 303
        if ad == "KatalogUrunKoleksiyonlari":
            pid = d["id"].rsplit("/", 1)[-1]
            p = self.urunler[pid]
            cols = [{"id": "gid://shopify/Collection/%s" % c, "handle": self.kollar[c]["handle"], "title": self.kollar[c]["title"]}
                    for c in p["cids"] if c in self.kollar]
            parca, pi = self._sayfa(cols, d.get("after"), 250)
            return {"product": {"collections": {"pageInfo": pi, "nodes": parca}}}, 252
        if ad in ("KatalogTopluListe", "KatalogToplu", "KatalogTopluSimdiki"):   # menü artık hiç okunmaz
            raise shopify.ShopifyHatasi("access_denied", "", "ACCESS_DENIED: Access denied for %s field." % ad)
        raise AssertionError("bilinmeyen sorgu %s" % ad)

    # ---- beklenen sonuç: tam okuma
    def beklenen(self):
        hamlar = []
        for pid in self._sirali():
            p = self.urunler[pid]
            if p["status"] != "ACTIVE":
                continue
            n = self._dugum(pid, 10 ** 6)
            n["collections"]["nodes"] = [{"handle": self.kollar[c]["handle"], "title": self.kollar[c]["title"]}
                                         for c in p["cids"] if c in self.kollar]
            hamlar.append(shopify._ham(n, n["variants"]["nodes"], [i["url"] for i in n["images"]["nodes"]],
                                       n["collections"]["nodes"]))
        return U.normallestir(hamlar, kaynak="shopify")


class SahteIstemci(shopify.Istemci):
    def __init__(self, magaza, saat, butce=22.0):
        super().__init__({"shop": "x.myshopify.com", "client_id": "-", "secret": "-"}, simdi=saat, bekle=lambda s: None,
                         son_tarih=saat() + butce)
        self.magaza = magaza
        self.saat = saat

    def sorgu(self, belge, degiskenler=None, tahmini=None, yazma=False):
        import re
        ad = re.search(r"(?:query|mutation)\s+(\w+)", belge)
        ad = ad.group(1) if ad else "?"
        self._sure_kontrol()
        self.istek_sayisi += 1
        self.magaza.istek += 1
        self.magaza.ad_sayaci[ad] = self.magaza.ad_sayaci.get(ad, 0) + 1
        self.saat.t += 0.4
        if self.magaza.hata_ver and ad == self.magaza.hata_ver[0]:
            raise self.magaza.hata_ver[1]
        data, maliyet = self.magaza.yanit(ad, degiskenler or {})
        if maliyet > 1000:
            raise shopify.ShopifyHatasi("max_cost_exceeded")
        self.son_maliyet = maliyet
        return data


def _anahtar(urunler):
    return json.dumps(sorted(urunler, key=lambda p: p["handle"]), ensure_ascii=False, sort_keys=True)


class Esitleme(unittest.TestCase):
    def setUp(self):
        esitle._toplu_red["an"] = None
        self.m = Magaza()
        self.saat = Saat()

    def adim(self, taban, butce=22.0):
        ist = SahteIstemci(self.m, self.saat, butce)
        self.m.istek = 0
        self.m.ad_sayaci = {}
        r = esitle.adim(taban, ist)
        r["kaynak"] = "shopify"
        return r

    def tamamla(self, taban, en_cok=10):
        r = taban
        for i in range(en_cok):
            r = self.adim(r)
            if not r["esitleme"]["yenileme_suruyor"]:
                return r, i + 1
        self.fail("tam okuma %d adımda bitmedi" % en_cok)

    def sicak(self):
        r, _ = self.tamamla({"urunler": []})
        self.assertEqual(_anahtar(r["urunler"]), _anahtar(self.m.beklenen()))
        return r

    # --- soğuk başlangıç
    def test_taban_yok_birkac_adimda_tam_okuma(self):
        r = self.adim({"urunler": []})
        self.assertTrue(r["esitleme"]["yenileme_suruyor"], "600 ürün tek adımda bitmemeli (bütçe 22 sn)")
        self.assertGreater(len(r["urunler"]), 0)
        self.assertLess(self.m.istek, 60)
        r, adim = self.tamamla(r)
        self.assertEqual(_anahtar(r["urunler"]), _anahtar(self.m.beklenen()))
        self.assertIsNotNone(r["esitleme"]["tam_okuma"])
        self.assertEqual(r["esitleme"]["bekleyen"], 0)
        self.assertIn("toplu", r["tani"])  # toplu işlem yetkisi yok: tanıya yazıldı, okuma yine bitti

    def test_eski_sema_taban_handle_ile_eslenir_ve_dolu_kalir(self):
        dogru = self.m.beklenen()
        eski = copy.deepcopy(dogru)
        for p in eski:
            p["title"] = "ESKİ " + p["title"]
        eski.append(dict(copy.deepcopy(eski[0]), handle="artik-yok"))
        taban = {"urunler": eski, "esitleme": {"sema": 1, "urunler": {}}}
        r = self.adim(taban)
        # ilk adımda bile katalog dolu: getirilmeyenler eski haliyle durur, mağazada olmayan çıkar
        self.assertEqual(len(r["urunler"]), len(dogru))
        self.assertNotIn("artik-yok", {p["handle"] for p in r["urunler"]})
        self.assertTrue(any(p["title"].startswith("ESKİ") for p in r["urunler"]))
        r, _ = self.tamamla(r)
        self.assertEqual(_anahtar(r["urunler"]), _anahtar(dogru))

    # --- sıcak yenileme
    def test_degisiklik_yok_ucuz(self):
        r = self.sicak()
        r2 = self.adim(r)
        self.assertEqual(_anahtar(r2["urunler"]), _anahtar(r["urunler"]))
        self.assertLessEqual(self.m.istek, 8, self.m.ad_sayaci)
        self.assertEqual(r2["tani"]["getirilen"], 0)

    def test_degisen_yeni_silinen_yayindan_kalkan(self):
        r = self.sicak()
        self.m.dokun("100010", title="Yeni Başlık", descriptionHtml="<p>Değişti</p>")
        self.m.urunler["100999"] = copy.deepcopy(self.m.urunler["100011"])
        self.m.dokun("100999", handle="yepyeni", url=STORE + "/products/yepyeni")
        del self.m.urunler["100020"]
        self.m.dokun("100030", url=None)            # çevrimiçi mağazada yayında değil: ACTIVE olduğu için KALIR
        self.m.dokun("100040", status="DRAFT")      # taslağa alındı
        r2 = self.adim(r)
        self.assertEqual(_anahtar(r2["urunler"]), _anahtar(self.m.beklenen()))
        h = {p["handle"]: p for p in r2["urunler"]}
        self.assertEqual(h["urun-10"]["title"], "Yeni Başlık")
        self.assertIn("yepyeni", h)
        for yok in ("urun-20", "urun-40"):           # silinen ve taslağa alınan çıkar
            self.assertNotIn(yok, h)
        self.assertEqual(h["urun-30"]["url"], STORE + "/products/urun-30")   # onlineStoreUrl yok -> handle adresi
        self.assertEqual(len(r2["urunler"]), sum(1 for p in self.m.urunler.values() if p["status"] == "ACTIVE"))
        self.assertEqual(r2["tani"]["getirilen"], 3)
        self.assertLessEqual(self.m.istek, 10)
        # yeniden ACTIVE yapılan ürün geri gelir
        self.m.dokun("100040", status="ACTIVE")
        r3 = self.adim(r2)
        self.assertIn("urun-40", {p["handle"] for p in r3["urunler"]})
        self.assertEqual(_anahtar(r3["urunler"]), _anahtar(self.m.beklenen()))

    def test_koleksiyon_degisince_hemen(self):
        r = self.sicak()
        c = "9003"
        self.m.urunler["100050"]["cids"] = sorted(set(self.m.urunler["100050"]["cids"]) | {c})  # updatedAt değişmez
        self.m.kollar[c]["u"] = self.m._u()
        r2 = self.adim(r)
        self.assertEqual(_anahtar(r2["urunler"]), _anahtar(self.m.beklenen()))
        self.assertEqual(self.m.ad_sayaci.get("KatalogKoleksiyonUyeleri"), 1)
        self.assertEqual(r2["tani"]["getirilen"], 0)

    def test_koleksiyon_degisikligi_iz_birakmazsa_donen_dilim_yakalar(self):
        r = self.sicak()
        self.m.urunler["100060"]["cids"] = ["9010"]         # ne ürün ne koleksiyon updatedAt'i değişti
        self.m.urunler["100590"]["cids"] = ["9011", "9012"]
        tur = -(-len(self.m.urunler) // (esitle.KOL_DILIM * esitle.KOL_SAYFA))
        for i in range(tur + 1):
            r = self.adim(r)
            self.assertLessEqual(self.m.istek, 10, self.m.ad_sayaci)
            self.assertLessEqual(r["tani"]["getirilen"], 1)   # yalnız 8'den çok koleksiyonlu ürün (taşma) yeniden okunur
        self.assertEqual(_anahtar(r["urunler"]), _anahtar(self.m.beklenen()))
        self.assertIsNotNone(r["esitleme"]["kol_tarama"])

    def test_cok_koleksiyon_degisirse_adimlara_bolunur(self):
        r = self.sicak()
        for c in list(self.m.kollar)[:12]:
            self.m.kollar[c]["u"] = self.m._u()
        self.m.urunler["100070"]["cids"] = sorted(self.m.kollar)[:12]
        r2 = self.adim(r)
        self.assertEqual(r2["tani"]["koleksiyon_ertelenen"], 12 - esitle.KOL_TEK)
        r3 = self.adim(r2)
        r4 = self.adim(r3)
        self.assertEqual(r4["tani"]["koleksiyon_ertelenen"], 0)
        self.assertEqual(self.adim(r4)["tani"]["koleksiyon_degisen"], 0)
        h = {p["handle"]: p for p in r4["urunler"]}
        self.assertEqual(h["urun-70"]["collections"], next(p for p in self.m.beklenen() if p["handle"] == "urun-70")["collections"])

    def test_koleksiyon_adi_ve_silinmesi(self):
        r = self.sicak()
        self.m.kollar["9004"].update(title="Yeni Ad", u=self.m._u())
        del self.m.kollar["9005"]
        r2 = self.adim(r)
        self.assertEqual(_anahtar(r2["urunler"]), _anahtar(self.m.beklenen()))

    def test_cok_koleksiyonlu_ve_cok_varyantli(self):
        r = self.sicak()
        h = {p["handle"]: p for p in r["urunler"]}
        self.assertEqual(len(h["urun-5"]["collections"]), len(set(self.m.urunler["100005"]["cids"])))
        self.assertGreater(len(self.m.urunler["100005"]["cids"]), esitle.KOL_URUN)
        self.assertEqual(len(h["urun-21"]["rows"]), 14)
        self.assertEqual(len(h["urun-42"]["rows"]), 30)   # 25'ten fazla varyant: ayrı sayfadan okundu

    def test_tur_ve_marka_degisiklikleri_yapiya_yansir(self):
        """Shopify'da tür / marka değişince eşitlenen veriden kurulan yapı yalnız tür ve markayı izler:
        yeni tür yeni bölüm, boşalan tür kaybolur, yeniden adlandırılan tür yeni adıyla, boş tür ve boş marka en sonda."""
        sys.path.insert(0, str(ROOT / "scripts"))
        import yapi_kur

        def yapi(r):
            y = yapi_kur.yapi_kur(r["urunler"])
            self.assertTrue(y["meta"]["kontrol"]["tamam"])
            return y

        def turler(y):
            return [b["ad"] for b in y["bolumler"]]
        r = self.sicak()
        y0 = yapi(r)
        self.assertEqual(turler(y0), ["Tür %d" % i for i in range(9)])
        aktif = sorted(pid for pid, p in self.m.urunler.items() if p["status"] == "ACTIVE")
        self.m.dokun(aktif[0], productType="Zeytinyağı")                        # yeni tür
        for pid in aktif:                                                        # "Tür 3" yeniden adlandırıldı
            if self.m.urunler[pid]["productType"] == "Tür 3":
                self.m.dokun(pid, productType="Çay Bardağı")
        for pid in aktif:                                                        # "Tür 7" boşaldı (ürünleri başka türe)
            if self.m.urunler[pid]["productType"] == "Tür 7":
                self.m.dokun(pid, productType="Tür 8")
        self.m.dokun(aktif[1], productType="")                                   # türü boş
        self.m.dokun(aktif[2], vendor="")                                        # markası boş
        r2 = self.adim(r)
        self.assertEqual(_anahtar(r2["urunler"]), _anahtar(self.m.beklenen()))
        y = yapi(r2)
        ad = turler(y)
        self.assertIn("Zeytinyağı", ad)
        self.assertIn("Çay Bardağı", ad)
        self.assertNotIn("Tür 3", ad)
        self.assertNotIn("Tür 7", ad)
        self.assertEqual(ad[-1], "Türü girilmemiş ürünler")
        self.assertLess(ad.index("Çay Bardağı"), ad.index("Tür 0"))             # Ç, T'den önce (bant 2 < bant 7)
        self.assertLess(ad.index("Tür 8"), ad.index("Zeytinyağı"))
        no0 = {b["ad"]: b["no"] for b in y0["bolumler"]}
        for b in y["bolumler"]:                                                  # kalan türlerin URL anahtarı değişmez
            if b["ad"] in no0:
                self.assertEqual(b["no"], no0[b["ad"]])
        p2 = self.m.urunler[aktif[2]]
        b2 = next(b for b in y["bolumler"] if b["tur"] == p2["productType"])
        self.assertEqual(b2["gruplar"][-1]["ad"], "Markasız")
        self.assertEqual(len({r_["handle"] for b in y["bolumler"] for g in b["gruplar"] for yy in g["yapraklar"]
                              for f in yy["aileler"] for r_ in f["satirlar"] + [x for a in f["alt_gruplar"] for x in a["satirlar"]]}),
                         len(r2["urunler"]))

    # --- derle.veri_al ile
    def test_veri_al_hata_olursa_taban_korunur_istisna_yok(self):
        r = self.sicak()
        taban = dict(r, zaman="x", surum="s")
        eski = (derle.shopify.ayar_var, derle.shopify.ayarlar, derle.shopify.Istemci)
        try:
            derle.shopify.ayar_var = lambda env=None: True
            derle.shopify.ayarlar = lambda env=None: {}
            derle.shopify.Istemci = lambda cfg, son_tarih=None: SahteIstemci(self.m, self.saat)
            derle._son_shopify.update(veri=taban, an=0.0)
            derle._veri_onbellek.update(veri=None, an=0.0)
            self.m.hata_ver = ("KatalogTarama", shopify.ShopifyHatasi("shopify_unavailable"))
            v = derle.veri_al()
            self.assertEqual(v["hata_kodu"], "shopify_unavailable")
            self.assertIn("koleksiyonlar", v["tani"]["son_hata_denemeleri"][0]["ilerleme"]["asamalar"])
            self.assertEqual(len(v["urunler"]), len(r["urunler"]))
            self.m.hata_ver = ("KatalogTarama", RuntimeError("beklenmeyen"))
            derle._veri_onbellek.update(veri=None, an=0.0)
            v = derle.veri_al()
            self.assertEqual(v["hata_kodu"], "beklenmeyen_hata")
            self.assertTrue(v["urunler"])
            self.m.hata_ver = None
            derle._veri_onbellek.update(veri=None, an=0.0)
            self.m.dokun("100010", title="Veri al ile")
            v = derle.veri_al()
            self.assertEqual(v["kaynak"], "shopify")
            self.assertIsNone(v.get("hata_kodu"))
            self.assertIn("Veri al ile", {p["title"] for p in v["urunler"]})
            self.assertEqual(v["tani"]["taban"], "surec")
            # taban yok: kendi önbelleği de yoksa yedek dosya taban olur, sonuç yine mağazayla aynı olur
            derle._son_shopify.update(veri=None, an=0.0)
            derle._veri_onbellek.update(veri=None, an=0.0)
            v = derle.veri_al(taban_fn=lambda: None)
            self.assertEqual(v["tani"]["taban"], "yedek")
            self.assertTrue(v["urunler"])
            self.assertTrue(derle.gecici_mi(v) or v["esitleme"]["bekleyen"] == 0)
            # yanıt gövdesinden geri okunan veri (kendi önbelleği) yeniden taban olabilir
            from canli import yanit
            for _ in range(6):
                derle._veri_onbellek.update(veri=None, an=0.0)
                v = derle.veri_al()
            self.assertEqual(_anahtar(v["urunler"]), _anahtar(self.m.beklenen()))
            geri = derle.veri_dogrula(json.loads(yanit.veri_govdesi(v)))
            self.assertIsNotNone(esitle.gecerli_durum(geri["esitleme"]))
            derle._son_shopify.update(veri=None, an=0.0)
            derle._veri_onbellek.update(veri=None, an=0.0)
            v2 = derle.veri_al(taban_fn=lambda: geri)
            self.assertEqual(v2["tani"]["taban"], "kendi-onbellek")
            self.assertEqual(v2["tani"]["getirilen"], 0)
            self.assertEqual(v2["surum"], v["surum"])
            # canlı veriden alınmış acil durum kopyası (esitleme ile) soğuk başlangıçta artımlı taban olur
            import tempfile
            eski_yedek = derle.YEDEK
            with tempfile.TemporaryDirectory() as td:
                derle.YEDEK = Path(td) / "urunler.json"
                derle.YEDEK.write_text(json.dumps({"meta": {"kaynak": "shopify", "zaman": v["zaman"]},
                                                   "esitleme": v["esitleme"], "urunler": v["urunler"]}), encoding="utf-8")
                derle._son_shopify.update(veri=None, an=0.0)
                derle._veri_onbellek.update(veri=None, an=0.0)
                self.m.dokun("100011", title="Kopyadan sonra değişti")
                v3 = derle.veri_al(taban_fn=lambda: None)
                derle.YEDEK = eski_yedek
            self.assertEqual(v3["tani"]["taban"], "yedek")
            self.assertEqual(v3["tani"]["getirilen"], 1)
            self.assertEqual(_anahtar(v3["urunler"]), _anahtar(self.m.beklenen()))
        finally:
            derle.shopify.ayar_var, derle.shopify.ayarlar, derle.shopify.Istemci = eski
            derle._son_shopify.update(veri=None, an=0.0)
            derle._veri_onbellek.update(veri=None, an=0.0)


class SahteZaman:
    """canli/yanit.py'nin saati: uyku ve istekler gerçek zaman harcamaz."""
    def __init__(self):
        import time as _t
        self.t, self.time, self.strptime = 1000.0, _t.time, _t.strptime

    def monotonic(self):
        return self.t

    def sleep(self, sn):
        self.t += sn


class SayfaVerisi(unittest.TestCase):
    """canli/yanit.hazir_veri: sayfa isteği eski veriyle yetinmez, canlı veriyi sınırlı süre bekler (ağ yok)."""

    def setUp(self):
        import time as _t
        from canli import yanit
        self.yanit, self.saat, self.istekler = yanit, SahteZaman(), []
        self._eski = (yanit.time, yanit.kendi_verisi, derle.surec_verisi, derle.gorulen_kaydet)
        yanit.time = self.saat
        derle.gorulen_kaydet = lambda v: None
        self.simdi = _t.time()

    def tearDown(self):
        self.yanit.time, self.yanit.kendi_verisi, derle.surec_verisi, derle.gorulen_kaydet = self._eski

    def veri(self, kaynak="shopify", yas=0.0, **ek):
        import time as _t
        z = _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime(self.simdi - yas))
        return dict({"urunler": [{"handle": "a"}], "kaynak": kaynak, "zaman": z, "surum": "s%d" % yas}, **ek)

    def kur(self, surec, yanitlar, sure=0.5):
        """surec: (veri, yaş sn) ya da None; yanitlar: kendi ?p=veri isteğinin sırayla döndürdükleri (son değer yinelenir)."""
        derle.surec_verisi = lambda: surec if surec else (None, float("inf"))
        kalan = list(yanitlar)

        def kendi(h, zaman_asimi, taban=False):
            self.istekler.append(zaman_asimi)
            self.saat.t += sure
            return kalan.pop(0) if len(kalan) > 1 else kalan[0]
        self.yanit.kendi_verisi = kendi

    def test_soguk_baslangic_canli_veriyi_bekler(self):
        taze = self.veri()
        self.kur(None, [taze])
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertIs(v, taze)
        self.assertFalse(gecici)
        self.assertEqual(self.istekler, [self.yanit.SABIR])          # 3 sn değil: acil durum kopyasına erken dönülmez

    def test_durum_ucu_beklemez(self):
        self.kur(None, [None])
        v, gecici = self.yanit.hazir_veri(None, 2.0)
        self.assertEqual(self.istekler, [2.0])
        self.assertEqual(v.get("kaynak"), "yedek")
        self.assertTrue(gecici)

    def test_bayat_kopya_yenisi_gelene_dek_yeniden_sorulur(self):
        bayat, taze = self.veri(yas=5 * 3600), self.veri()
        self.kur(None, [bayat, bayat, taze])
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertIs(v, taze)
        self.assertFalse(gecici)
        self.assertEqual(len(self.istekler), 3)

    def test_bayat_kopya_suresi_dolunca_kisa_omurlu(self):
        bayat = self.veri(yas=5 * 3600)
        self.kur(None, [bayat])
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertIs(v, bayat)
        self.assertTrue(gecici)                                       # 60 sn + 7 gün değil, 15 sn önbellek
        self.assertLessEqual(self.saat.t - 1000.0, self.yanit.SABIR + 1.0)
        self.assertGreater(len(self.istekler), 1)

    def test_sureçteki_bayat_veri_taze_sayilmaz(self):
        bayat, taze = self.veri(yas=5 * 3600), self.veri()
        self.kur((bayat, 5.0), [taze])                                # 5 sn önce görüldü ama eşitlemesi 5 saat önce
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertIs(v, taze)
        self.assertFalse(gecici)

    def test_surecteki_taze_veri_istek_yapmaz(self):
        taze = self.veri(yas=90)
        self.kur((taze, 30.0), [None])
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertIs(v, taze)
        self.assertFalse(gecici)
        self.assertEqual(self.istekler, [])

    def test_magaza_yaniti_yedekse_dongu_yok(self):
        yedek = self.veri("yedek", yas=30 * 3600)
        self.kur(None, [yedek])                                       # Shopify ayarı yok / ulaşılamıyor
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertIs(v, yedek)
        self.assertEqual(len(self.istekler), 1)

    def test_hata_kodlu_bayat_veri_beklemez(self):
        bayat = self.veri(yas=5 * 3600, hata_kodu="ag")
        self.kur(None, [bayat])
        v, gecici = self.yanit.hazir_veri(None, sabir=self.yanit.SABIR)
        self.assertEqual(len(self.istekler), 1)
        self.assertTrue(gecici)


class PdfTetik(unittest.TestCase):
    """canli/pdf_tetik: katalog Shopify'da değişiklik görünce PDF iş akışını başlatır (ağ yok, sahte anahtar)."""

    def setUp(self):
        import os
        from canli import pdf_tetik
        self.pt, self.os = pdf_tetik, os
        self._ortam = {k: os.environ.get(k) for k in (pdf_tetik.ENV, "VERCEL_ENV")}
        os.environ[pdf_tetik.ENV] = "test-degeri"
        os.environ["VERCEL_ENV"] = "production"
        pdf_tetik._son.update(surum=None, an=None, kod=None)
        pdf_tetik._yedek_surum.update(okundu=False, surum=None)
        self.istekler, self.t = [], 1000.0
        self._tetikle = pdf_tetik.tetikle

        def sahte(surum, **kw):
            return self._tetikle(surum, saat=lambda: self.t, ac=self.ac)
        pdf_tetik.tetikle = sahte
        self.yanit_kodu = 204

    def tearDown(self):
        self.pt.tetikle = self._tetikle
        for k, v in self._ortam.items():
            if v is None:
                self.os.environ.pop(k, None)
            else:
                self.os.environ[k] = v

    def ac(self, req, timeout=None):
        self.istekler.append(req)
        if self.yanit_kodu == "ag":
            raise OSError("ağ yok")

        class R:
            status = self.yanit_kodu

            def __enter__(s):
                return s

            def __exit__(s, *a):
                return False
        return R()

    def veri(self, surum, **ek):
        return dict({"kaynak": "shopify", "surum": surum, "urunler": [{"handle": "a"}]}, **ek)

    def test_degisiklik_bir_kez_tetikler(self):
        a, b = "a" * 16, "b" * 16
        self.assertEqual(self.pt.veri_goruldu(self.veri(b), a, lambda: a), 204)
        req = self.istekler[0]
        self.assertTrue(req.full_url.endswith("/actions/workflows/katalog-pdf.yml/dispatches"))
        self.assertEqual(json.loads(req.data.decode("utf-8")), {"ref": "main", "inputs": {"yokla": "true", "surum": b}})
        self.t += 600
        self.assertIsNone(self.pt.veri_goruldu(self.veri(b), b, lambda: a))     # aynı sürüm yeniden tetiklenmez
        self.assertEqual(len(self.istekler), 1)

    def test_degisiklik_yoksa_tetik_yok(self):
        a = "a" * 16
        self.assertIsNone(self.pt.veri_goruldu(self.veri(a), a, lambda: a))
        self.assertEqual(self.istekler, [])

    def test_soguk_baslangic_gunluk_kopyayla_ayniysa_tetik_yok_farkliysa_var(self):
        a, b = "a" * 16, "b" * 16
        self.assertIsNone(self.pt.veri_goruldu(self.veri(a), None, lambda: a))
        self.assertEqual(self.pt.veri_goruldu(self.veri(b), None, lambda: a), 204)

    def test_anahtar_yoksa_ya_da_uretim_degilse_hicbir_sey_yapmaz(self):
        a, b = "a" * 16, "b" * 16
        self.os.environ.pop(self.pt.ENV)
        self.assertIsNone(self.pt.veri_goruldu(self.veri(b), a, lambda: a))
        self.os.environ[self.pt.ENV] = "test-degeri"
        self.os.environ["VERCEL_ENV"] = "preview"
        self.assertIsNone(self.pt.veri_goruldu(self.veri(b), a, lambda: a))
        self.assertEqual(self.istekler, [])

    def test_saglam_olmayan_veri_tetiklemez(self):
        a, b = "a" * 16, "b" * 16
        for v in (self.veri(b, kaynak="yedek"), self.veri(b, hata_kodu="ag"),
                  self.veri(b, esitleme={"yenileme_suruyor": True}), self.veri(b, esitleme={"bekleyen": 3}),
                  self.veri("'; rm -rf"), None):
            self.assertIsNone(self.pt.veri_goruldu(v, a, lambda: a))
        self.assertEqual(self.istekler, [])

    def test_ag_hatasi_istisna_vermez_sonra_yeniden_denenir_yetki_hatasi_denenmez(self):
        a, b = "a" * 16, "b" * 16
        self.yanit_kodu = "ag"
        self.assertEqual(self.pt.veri_goruldu(self.veri(b), a, lambda: a), "ag")
        self.assertIsNone(self.pt.veri_goruldu(self.veri(b), a, lambda: a))      # ARALIK dolmadan yeniden denenmez
        self.t += self.pt.ARALIK + 1
        self.yanit_kodu = 204
        self.assertEqual(self.pt.veri_goruldu(self.veri(b), a, lambda: a), 204)
        self.assertEqual(len(self.istekler), 2)

    def test_anahtar_yanita_ve_duruma_girmez(self):
        a, b = "a" * 16, "b" * 16
        self.assertEqual(self.pt.veri_goruldu(self.veri(b), a, lambda: a), 204)
        self.assertEqual(self.istekler[0].get_header("Authorization"), "Bearer test-degeri")
        self.assertNotIn("test-degeri", json.dumps(self.pt._son))


class IlkParca(unittest.TestCase):
    """?p=kitap&on=N (canli/yanit._on_govdesi): hızlı açılışın ilk parçası. Kitabın bilgisi tam, HTML yalnız ilk N sayfa;
    sayfalar güvenle ayrılamıyorsa boş döner (görüntüleyici tam yanıtı bekler)."""

    def kitap(self, n=10, ic=""):
        html = "".join('<section class="sayfa pg pg--in" id="s%d" data-no="%d">%s<p>sayfa %d</p></section>' % (i, i, ic, i)
                       for i in range(1, n + 1))
        return {"html": html, "css": ".pg{}", "sayfa_sayisi": n, "dizin": [{"no": "t1", "sayfa": 3, "son": n}],
                "meta": {"surum": "abc"}}

    def test_ilk_sayfalar(self):
        from canli import yanit
        d = json.loads(yanit._on_govdesi(self.kitap(), 3))
        self.assertEqual(d["on"], 3)
        self.assertEqual(d["html"].count("<section"), 3)
        self.assertIn('data-no="3"', d["html"])
        self.assertNotIn('data-no="4"', d["html"])
        self.assertEqual((d["sayfa_sayisi"], d["css"], d["meta"]["surum"], len(d["dizin"])), (10, ".pg{}", "abc", 1))

    def test_ic_ice_bolum_sayfa_sayilmaz(self):
        from canli import yanit
        d = json.loads(yanit._on_govdesi(self.kitap(8, '<section class="ic"><div class="pg-ic"></div></section>'), 2))
        self.assertEqual(d["on"], 2)
        self.assertEqual(d["html"].count('<section class="sayfa'), 2)
        self.assertTrue(d["html"].endswith("</section>"))

    def test_sayi_tutmazsa_bos(self):
        from canli import yanit
        k = self.kitap()
        k["sayfa_sayisi"] = 11
        d = json.loads(yanit._on_govdesi(k, 3))
        self.assertEqual((d["on"], d["html"]), (0, ""))
        for bozuk in ({}, {"html": None, "sayfa_sayisi": 5}, {"html": "<p>x</p>", "sayfa_sayisi": "üç"}):
            self.assertEqual(json.loads(yanit._on_govdesi(bozuk, 3))["on"], 0)

    def test_kisa_kitap_bos(self):
        from canli import yanit
        self.assertEqual(json.loads(yanit._on_govdesi(self.kitap(3), 3))["on"], 0)
        self.assertEqual(json.loads(yanit._on_govdesi(self.kitap(4), 3))["on"], 3)

    def test_on_sayisi(self):
        from canli import yanit
        for q, n in (({}, 0), ({"on": "6"}, 6), ({"on": "0"}, 0), ({"on": "-2"}, 0), ({"on": "abc"}, 0),
                     ({"on": str(yanit.ON_SINIR)}, yanit.ON_SINIR), ({"on": str(yanit.ON_SINIR + 1)}, 0)):
            self.assertEqual(yanit._on_sayisi(q), n, q)

    def test_tam_yanit_degismez(self):
        from canli import yanit

        class H:
            headers = {"Accept-Encoding": "gzip"}
        k = self.kitap()
        tam = json.loads(yanit._kitap_govdesi(k, H(), None))
        self.assertEqual(tam["html"], k["html"])
        self.assertNotIn("on", tam)
        self.assertEqual(json.loads(yanit._kitap_govdesi(k, H(), None, 4))["on"], 4)


class QrMatris(unittest.TestCase):
    """katalog_uret.qr_bit / qr_kutu: canlı kitapta QR, SVG yerine sunucunun hesapladığı matrisle gider (data-qrm);
    görüntüleyici aynı kareleri çizer. Matris, qr_matris ile birebir aynı olmalı."""

    ADRESLER = ("https://alacamdagitim.com/", "https://alacamdagitim.com/search?q=Bar+Stand%C4%B1&utm_source=katalog&utm_medium=qr",
                "https://alacamdagitim.com/collections/" + "uzun-ad-" * 20)

    def test_matris_ayni(self):
        import base64
        import katalog_uret as ku
        for u in self.ADRESLER:
            n, rows, _ = ku.qr_matris(u)
            v = ku.qr_bit(u)
            boy, b = v.split(":")
            b = base64.b64decode(b)
            self.assertEqual(int(boy), n)
            self.assertEqual(len(b), (n * n + 7) // 8)
            for r in range(n):
                for c in range(n):
                    k = r * n + c
                    self.assertEqual((b[k >> 3] >> (7 - (k & 7))) & 1, (rows[r] >> c) & 1, (u, r, c))

    def test_kutu_kipleri(self):
        import katalog_uret as ku
        u, eski = self.ADRESLER[1], ku.CUR["qr"]
        try:
            ku.CUR["qr"] = True
            self.assertIn("<svg", ku.qr_kutu(u))
            ku.CUR["qr"] = "matris"
            k = ku.qr_kutu(u)
            self.assertNotIn("<svg", k)
            self.assertIn(' data-qrm="%s"' % ku.qr_bit(u), k)
            self.assertIn(' data-qr="', k)
            ku.CUR["qr"] = False
            k = ku.qr_kutu(u)
            self.assertNotIn("data-qrm", k)
            self.assertIn(' data-qr="', k)
        finally:
            ku.CUR["qr"] = eski


class DuzCikti(unittest.TestCase):
    """Makinelerin okuyabildiği çıktılar (canli/duz.py): her ürün bir kez, fiyat alanı yok, ad değişmez, yapılı veri geçerli JSON."""

    VERI = {"meta": {"zaman": "2026-12-06T10:00:00Z"}, "urunler": [
        {"handle": "b", "title": "Şurup <Vanilya>", "brand": "FO", "type": "Şurup", "url": "https://alacamdagitim.com/products/b",
         "image": "https://cdn.shopify.com/x.jpg", "description": "Tatlı & sade", "price": 99,
         "rows": [{"id": "1", "traits": "700 ml", "sku": "S1", "barcode": "8691123462916", "price": 99, "packSize": 6}]},
        {"handle": "a", "title": "Bardak", "brand": "", "type": "", "url": "", "rows": [{"id": "2", "traits": "", "sku": None, "barcode": None},
                                                                                     {"id": "3", "traits": "Siyah", "sku": None, "barcode": None}]},
        {"title": "   "}, "bozuk"]}

    def test_besleme(self):
        import json as J
        from canli import duz
        d = J.loads(duz.besleme(self.VERI, "https://ornek.test"))
        self.assertEqual(d["urun_sayisi"], 2)
        self.assertEqual([u["ad"] for u in d["urunler"]], ["Şurup <Vanilya>", "Bardak"])      # türü olan önce, türsüz sonda
        self.assertEqual(d["urunler"][0]["cesitler"], [{"ad": "700 ml", "stok_kodu": "S1", "barkod": "8691123462916", "paket_ici": 6}])
        self.assertEqual(d["urunler"][1]["tur"], "Türü girilmemiş")
        self.assertEqual(d["urunler"][1]["url"], "https://alacamdagitim.com/products/a")
        self.assertNotIn("price", J.dumps(d))
        self.assertNotIn("99", J.dumps(d))

    def test_duz_html(self):
        import json as J
        import re as R
        from canli import duz
        h = duz.duz_html(self.VERI, "https://ornek.test")
        self.assertEqual(h.count("<h4>"), 2)
        self.assertIn("Şurup &lt;Vanilya&gt;", h)                       # ad kaçışlı, değişmeden
        self.assertIn('<link rel="canonical" href="https://ornek.test/urunler">', h)
        self.assertNotIn("<script src", h)
        j = J.loads(R.search(r'<script type="application/ld\+json">(.*?)</script>', h, R.S).group(1))
        self.assertEqual(j["numberOfItems"], 2)
        ilk = j["itemListElement"][0]["item"]
        self.assertEqual((ilk["name"], ilk["sku"], ilk["gtin"], ilk["brand"]["name"]), ("Şurup <Vanilya>", "S1", "8691123462916", "FO"))
        self.assertNotIn("offers", J.dumps(j))

    def test_robots_harita_llms(self):
        from canli import duz
        self.assertIn("Sitemap: https://ornek.test/sitemap.xml", duz.robots("https://ornek.test"))
        x = duz.harita(self.VERI, "https://ornek.test")
        self.assertEqual(x.count("<loc>"), 3)
        self.assertIn("<lastmod>2026-12-06</lastmod>", x)
        self.assertIn("https://ornek.test/urunler.json", duz.llms(self.VERI, "https://ornek.test"))


class AdetKoli(unittest.TestCase):
    """Adet seçeneği (canli/urunler.satirlar): en küçük değer paket içi, sonraki değer koli içi (sahibin kuralı, 6 Aralık 2026).
    Kanıtlar (değerde "Koli", açıklamadaki koli içi, stok kodu "-N") önce gelir. Değerler satır üretmez; satır sayısı değişmez."""

    @staticmethod
    def ham(varyantlar, secenekler=("Adet",), aciklama="", baslik="Deneme ürünü"):
        return {"id": "1", "handle": "deneme", "title": baslik, "descriptionHtml": aciklama,
                "options": [{"name": n, "position": i + 1} for i, n in enumerate(secenekler)], "images": [],
                "variants": [{"id": str(i + 1), "sku": v[-2], "barcode": v[-1], "options": list(v[:-2]), "image": None, "grams": None}
                             for i, v in enumerate(varyantlar)]}

    def satir(self, *a, **k):
        return U.satirlar(self.ham(*a, **k))

    def test_iki_deger_kanit_yok(self):
        r = self.satir([("50", "P-50", "8690000000017"), ("2500", "P-2500", "8690000000024")])
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"], r[0]["caseUnit"]), (50, 2500, "adet"))
        self.assertEqual((r[0]["sku"], r[0]["barcode"], r[0]["caseBarcode"]), ("P-50", "8690000000017", "8690000000024"))

    def test_sira_onemsiz_kucuk_olan_paket(self):
        r = self.satir([("5000", "A", ""), ("250", "B", "")])
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"], r[0]["sku"]), (250, 5000, "B"))

    def test_cok_deger_ikinci_koli_sonrakiler_satir_uretmez(self):
        r = self.satir([(x, "S" + x, "") for x in ("1", "20", "60", "80", "100")])
        self.assertEqual(len(r), 1)
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"]), (1, 20))

    def test_her_cesit_kendi_degerleriyle(self):
        r = self.satir([("Siyah", "50", "a", ""), ("Siyah", "2500", "b", ""), ("Beyaz", "25", "c", ""), ("Beyaz", "1000", "d", "")],
                       secenekler=("Renk", "Adet"))
        self.assertEqual([(x["traits"], x["packSize"], x["caseSize"]) for x in r], [("Siyah", 50, 2500), ("Beyaz", 25, 1000)])

    def test_tek_deger_koli_bos(self):
        r = self.satir([("100", "a", "")])
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"], r[0]["caseBarcode"]), (100, None, None))

    def test_ayni_deger_iki_kez_koli_sayilmaz(self):
        r = self.satir([("100", "a", ""), ("100", "b", "")])
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"]), (100, None))

    def test_aciklamadaki_koli_ici_once_gelir(self):
        ac = "<table><tr><td>Koli içi</td><td>1000 adet</td></tr></table>"
        r = self.satir([("100", "a", ""), ("500", "b", ""), ("1000", "c", "")], aciklama=ac)
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"]), (100, 1000))
        # açıklama tek bir koli içi veriyor ama hiçbir değerle eşleşmiyor: açıklamadaki sayı kalır
        r = self.satir([("1", "a", ""), ("12", "b", "")], aciklama="<p>Koli içi: 24 adet</p>")
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"]), (1, 24))

    def test_koli_yazan_deger_ve_stok_kodu_kurali_degismedi(self):
        r = self.satir([("1", "a", ""), ("1 Koli (150 Adet)", "b", "")])
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"]), (1, 150))
        r = self.satir([("1", "IT1015", ""), ("6", "IT1015-6", ""), ("3", "x", "")])
        self.assertEqual((r[0]["packSize"], r[0]["caseSize"]), (1, 6))

    def test_adet_secenegi_yoksa_ya_da_sayi_degilse_dokunulmaz(self):
        r = self.satir([("Siyah", "a", ""), ("Beyaz", "b", "")], secenekler=("Renk",))
        self.assertEqual([(x["traits"], x["packSize"], x["caseSize"]) for x in r], [("Siyah", 1, None), ("Beyaz", 1, None)])
        r = self.satir([("50 kg", "a", ""), ("100 kg", "b", "")])
        self.assertEqual([(x["traits"], x["caseSize"]) for x in r], [("50 kg", None), ("100 kg", None)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
