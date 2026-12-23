"""Toptan giriş testi (canli/toptan/): ağ yok; Shopify yerine sahte bir Istemci (Admin GraphQL) ve sahte Customer Account
API uçları kullanılır, gerçek arka uç kodu (magaza.ShopifyArka) bu sahte mağazaya karşı sınanır. Yerel deneme arka ucu
da uçtan uca denenir.

Kapsam: oturum imzası ve kurcalama, süre, dönüş yolu (açık yönlendirme denemeleri), state uyuşmazlığı, PKCE, üç durum,
fiyat biçimi (kuruş yuvarlama, kademe, katalogda olmayan varyant), 120 kimlik sınırı, sipariş doğrulaması ve her 409 durumu,
yinelenen gönderim, sonucu bilinmeyen yazma, başvuru doğrulaması (vergi no, bot tuzağı), yetki yoksa taslak siparişle başvuru,
köken ve içerik türü reddi, istek sınırları, deneme arka ucunun Vercel'de açılmaması, her yanıtta "private, no-store".

  python3 -I scripts/test_toptan.py        (birkaç saniye)
"""
import base64
import email.message
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from canli.shopify import ShopifyHatasi  # noqa: E402
from canli.toptan import basvuru, deneme, kimlik, koruma, magaza, misafir, ortak, oturum, siparis  # noqa: E402
from canli.toptan import http as T  # noqa: E402

SITE = "https://katalog.ornek.test"
ORTAM = {"SHOPIFY_SHOP": "sahte-magaza.myshopify.com", "SHOPIFY_CLIENT_ID": "sahte-istemci",
         "SHOPIFY_CLIENT_SECRET": "yalniz-test-icin-uydurma-deger"}
UUID = "3f2b8c1e-4d5a-4b6c-8d7e-9f0a1b2c3d4e"


def uuid(n):
    return "3f2b8c1e-4d5a-4b6c-8d7e-%012x" % n


# ================================================================================================================
# Sahte HTTP isteği (BaseHTTPRequestHandler'ın kullanılan yüzü)
# ================================================================================================================
YANITLAR = []


class SahteIstek:
    def __init__(self, yontem, yol, govde=None, basliklar=None, ip="203.0.113.7"):
        self.command, self.path, self.client_address = yontem, yol, (ip, 50000)
        self.headers = email.message.Message()
        ham = b""
        if govde is not None:
            ham = govde if isinstance(govde, bytes) else json.dumps(govde).encode()
            self.headers["Content-Length"] = str(len(ham))
        for k, v in (basliklar or {}).items():
            self.headers[k] = v
        self.rfile, self.wfile = io.BytesIO(ham), io.BytesIO()
        self.durum, self.basliklar = None, []

    def send_response(self, d):
        self.durum = d

    def send_header(self, k, v):
        self.basliklar.append((k, v))

    def end_headers(self):
        YANITLAR.append(self)

    def baslik(self, ad):
        return next((v for k, v in self.basliklar if k.lower() == ad.lower()), None)

    def json(self):
        return json.loads(self.wfile.getvalue().decode())

    def set_cookie(self):
        out = {}
        for k, v in self.basliklar:
            if k == "Set-Cookie":
                ad, deger = v.split(";")[0].split("=", 1)
                out[ad] = (deger, v)
        return out


class Tarayici:
    """Çerez kavanozu tutan küçük istemci."""

    def __init__(self, ip="203.0.113.7", host="katalog.ornek.test"):
        self.cerez, self.ip, self.host = {}, ip, host

    def istek(self, yontem, yol, govde=None, basliklar=None, koken=True, json_tur=True):
        bas = {"Host": self.host}
        if self.cerez:
            bas["Cookie"] = "; ".join("%s=%s" % kv for kv in self.cerez.items())
        if yontem == "POST":
            if koken:
                bas["Origin"] = "https://%s" % self.host
            if json_tur:
                bas["Content-Type"] = "application/json"
        bas.update(basliklar or {})
        h = SahteIstek(yontem, yol, govde, bas, self.ip)
        T.isle(h)
        for ad, (deger, satir) in h.set_cookie().items():
            if "Max-Age=0" in satir:
                self.cerez.pop(ad, None)
            else:
                self.cerez[ad] = deger
        return h

    def get(self, yol, **k):
        return self.istek("GET", yol, **k)

    def post(self, i, govde, **k):
        return self.istek("POST", "/api/toptan?i=" + i, govde, **k)


# ================================================================================================================
# Sahte Shopify (Admin GraphQL + Customer Account API)
# ================================================================================================================
def gid(t, n):
    return "gid://shopify/%s/%s" % (t, n)


def para(a):
    return {"amount": a, "currencyCode": "TRY"}


class SahteMagaza:
    def __init__(self):
        self.yetkiler = {"read_products", "read_publications", "read_companies", "read_draft_orders",
                         "write_draft_orders", "customer_read_customers", "read_customers"}
        self.musteriler = {
            "101": {"eposta": "toptan@ornek.test", "ad": "Ali", "soyad": "Toptan", "kisiler": ["201"]},
            "102": {"eposta": "bekliyor@ornek.test", "ad": "Bea", "soyad": "Bekler", "kisiler": ["202"]},
            "103": {"eposta": "yeni@ornek.test", "ad": "Can", "soyad": "Yeni", "kisiler": []},
        }
        self.kisiler = {"201": {"musteri": "101", "sirket": "301", "konumlar": ["401"]},
                        "202": {"musteri": "102", "sirket": "302", "konumlar": ["402"]}}
        self.sirketler = {"301": "Toptan A.Ş.", "302": "Bekleyen Ltd."}
        self.konumlar = {"401": {"ad": "Merkez", "sirket": "301", "katalog": True},
                         "402": {"ad": "Şube", "sirket": "302", "katalog": False}}
        P1 = {"id": gid("Product", 1), "handle": "p1", "title": "Bardak", "status": "ACTIVE", "yayinda": True,
              "options": [{"name": "Renk"}, {"name": "Adet"}]}
        P2 = {"id": gid("Product", 2), "handle": "p2", "title": "Kapak", "status": "ACTIVE", "yayinda": False,
              "options": [{"name": "Title"}]}
        P3 = {"id": gid("Product", 3), "handle": "p3", "title": "Taslak", "status": "DRAFT", "yayinda": True,
              "options": [{"name": "Title"}]}

        def v(n, urun, sec, fiyat, kiyas=None, kural=None, kademe=(), satista=True, sku=None):
            return {"id": gid("ProductVariant", n), "urun": urun, "secim": sec, "fiyat": fiyat, "kiyas": kiyas,
                    "kural": kural or {"minimum": 1, "maximum": None, "increment": 1}, "kademe": list(kademe),
                    "satista": satista, "sku": sku or "SKU%s" % n,
                    "title": " / ".join(x[1] for x in sec) if sec else "Default Title"}
        self.varyantlar = {x["id"].rsplit("/", 1)[1]: x for x in [
            v("1001", P1, [("Renk", "Kırmızı"), ("Adet", "1")], "125.50", "150.00",
              kademe=[(10, "118.00"), (50, "110.00")]),
            v("1006", P1, [("Renk", "Kırmızı"), ("Adet", "1 Koli (150 Adet)")], "17000"),
            v("1007", P1, [("Renk", "Mavi"), ("Adet", "1")], "126"),
            v("1002", P1, [("Renk", "Yeşil"), ("Adet", "1")], "10.005",
              kural={"minimum": 12, "maximum": 120, "increment": 12}),
            v("1003", P2, [("Title", "Default Title")], "5.00"),
            v("1004", P1, [("Renk", "Sarı"), ("Adet", "1")], "7.00", satista=False),
            v("1005", P3, [("Title", "Default Title")], "9.00"),
        ]}
        self.taslaklar, self.sirket_kayitlari, self.atamalar = [], [], []
        self.adres_reddi = self.varyant_reddi = self.telefon_reddi = False   # draftOrderCreate userErrors (girişsiz talep)
        self.musteri_kayitlari = []     # customerCreate girdileri
        self.musteri_telefon_reddi = self.musteri_adres_reddi = self.musteri_belirsiz = self.arama_bos = False
        self.hatalar = {}               # işlem adı -> ShopifyHatasi (o sorgu hep bu hatayı verir)
        self.taslak_gizli = False       # taslak araması yeni taslağı henüz göstermiyor
        self.cagrilar = []
        self.yazma_belirsiz = None      # None | "olustu" | "olusmadi"
        self.kodlar = {}                # Customer Account yetki kodu -> (müşteri, meydan okuma)

    # --- Customer Account API
    def kimlik_istegi(self, yontem, url, govde=None, basliklar=None, zaman_asimi=10):
        self.cagrilar.append(("kimlik", url))
        if url.endswith("/.well-known/openid-configuration"):
            return 200, json.dumps({"authorization_endpoint": "https://hesap.ornek.test/oauth/authorize",
                                    "token_endpoint": "https://hesap.ornek.test/oauth/token",
                                    "end_session_endpoint": "https://hesap.ornek.test/logout"}).encode()
        if url.endswith("/.well-known/customer-account-api"):
            return 200, json.dumps({"graphql_api": "https://hesap.ornek.test/customer/api/graphql"}).encode()
        if url.endswith("/oauth/token"):
            f = dict(urllib.parse.parse_qsl(govde.decode()))
            kayit = self.kodlar.pop(f.get("code"), None)
            if (not kayit or "client_secret" in f or f.get("grant_type") != "authorization_code"
                    or f.get("client_id") != ORTAM["SHOPIFY_CLIENT_ID"] or f.get("redirect_uri") != SITE + "/toptan/donus"):
                return 400, b'{"error":"invalid_grant","detail":"gizli-ayrinti"}'
            meydan = base64.urlsafe_b64encode(hashlib.sha256(f["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            if meydan != kayit[1]:
                return 400, b'{"error":"invalid_grant"}'
            return 200, json.dumps({"access_token": "tok-" + kayit[0], "id_token": "x.y.z"}).encode()
        if url.endswith("/customer/api/graphql"):
            mid = (basliklar.get("Authorization") or "")[4:]
            m = self.musteriler.get(mid)
            if not m:
                return 401, b""
            kisiler = [{"id": gid("CompanyContact", k), "company": {"id": gid("Company", self.kisiler[k]["sirket"]),
                                                                     "name": self.sirketler[self.kisiler[k]["sirket"]]},
                        "locations": {"nodes": [{"id": gid("CompanyLocation", l), "name": self.konumlar[l]["ad"]}
                                                for l in self.kisiler[k]["konumlar"]]}}
                       for k in m["kisiler"] if k in self.kisiler]
            return 200, json.dumps({"data": {"customer": {
                "id": gid("Customer", mid), "emailAddress": {"emailAddress": m["eposta"]}, "firstName": m["ad"],
                "lastName": m["soyad"], "companyContacts": {"nodes": kisiler}}}}).encode()
        raise AssertionError("beklenmeyen kimlik adresi: " + url)

    # --- Admin GraphQL
    def _kisi_dugumu(self, k):
        x = self.kisiler[k]
        return {"id": gid("CompanyContact", k), "customer": {"id": gid("Customer", x["musteri"])},
                "company": {"id": gid("Company", x["sirket"]), "name": self.sirketler[x["sirket"]],
                            "locations": {"nodes": []}},
                "roleAssignments": {"nodes": [{"companyLocation": {"id": gid("CompanyLocation", l),
                                                                   "name": self.konumlar[l]["ad"]}}
                                              for l in x["konumlar"]]}}

    def _varyant_dugumu(self, x, deg):
        u = dict(x["urun"])
        urun = {"id": u["id"], "handle": u["handle"], "title": u["title"], "status": u["status"]}
        if "pub" in deg:
            assert deg["pub"] == "gid://shopify/Publication/77"
            urun["publishedOnPublication"] = u["yayinda"]
        return {"id": x["id"], "sku": x["sku"], "title": x["title"], "availableForSale": x["satista"],
                "selectedOptions": [{"name": a, "value": b} for a, b in x["secim"]], "product": urun,
                "contextualPricing": {"price": para(x["fiyat"]), "compareAtPrice": para(x["kiyas"]) if x["kiyas"] else None,
                                      "quantityRule": x["kural"],
                                      "quantityPriceBreaks": {"nodes": [{"minimumQuantity": a, "price": para(b)}
                                                                        for a, b in x["kademe"]]}}}

    def birim(self, v, adet):
        x = self.varyantlar[v]
        k = ortak.kurus(x["fiyat"])
        for a, b in x["kademe"]:
            if a <= adet:
                k = ortak.kurus(b)
        return k

    def sorgu(self, belge, deg, tahmini=None, yazma=False):
        op = re.search(r"(?:query|mutation)\s+(\w+)", belge).group(1)
        self.cagrilar.append((op, deg))
        if op in self.hatalar:
            raise self.hatalar[op]
        if op.startswith("Toptan") and belge.lstrip().startswith("mutation") and not yazma:
            raise AssertionError("değiştirme yazma=True olmadan")
        if op == "ToptanYetki":
            return {"shop": {"taxesIncluded": True}, "currentAppInstallation": {
                "accessScopes": [{"handle": s} for s in sorted(self.yetkiler)]}}
        if op == "ToptanKonum":
            l = deg["id"].rsplit("/", 1)[1]
            x = self.konumlar.get(l)
            if not x:
                return {"companyLocation": None}
            # katalog: True (fiyat listeli, konumun listesinde) | "listesiz" (fiyat listesi yok) | "arama" (yalnız mağazanın
            # katalog aramasında görünür) | "taslak" (ACTIVE değil) | False
            kat = [{"__typename": "CompanyLocationCatalog", "id": gid("CompanyLocationCatalog", 9), "title": "Toptan",
                    "status": "DRAFT" if x["katalog"] == "taslak" else "ACTIVE",
                    "priceList": None if x["katalog"] == "listesiz" else {"id": gid("PriceList", 5), "currency": "TRY"},
                    "publication": {"id": gid("Publication", 77)}}]
            return {"companyLocation": {"id": deg["id"], "name": x["ad"], "company": {
                "id": gid("Company", x["sirket"]), "name": self.sirketler[x["sirket"]]},
                "catalogs": {"nodes": kat if x["katalog"] and x["katalog"] != "arama" else []}}}
        if op == "ToptanKonumKatalogAra":
            l = deg["q"].split(":", 1)[1]
            assert deg["q"] == "company_location_id:" + l and l.isdigit()
            if self.konumlar.get(l, {}).get("katalog") != "arama":
                return {"catalogs": {"nodes": []}}
            return {"catalogs": {"nodes": [{"__typename": "MarketCatalog", "id": gid("MarketCatalog", 12), "title": "Toptan",
                                            "status": "ACTIVE", "priceList": {"id": gid("PriceList", 6), "currency": "TRY"},
                                            "publication": None}]}}
        if op == "ToptanFiyat":
            assert len(deg["ids"]) <= magaza.FIYAT_PARCASI
            return {"nodes": [self._varyant_dugumu(self.varyantlar[i.rsplit("/", 1)[1]], deg)
                              if i.rsplit("/", 1)[1] in self.varyantlar else None for i in deg["ids"]]}
        if op == "ToptanUrun":
            x = self.varyantlar.get(deg["id"].rsplit("/", 1)[1])
            if not x:
                return {"node": None}
            u = dict(x["urun"])
            dugumler = [self._varyant_dugumu(y, deg) for y in self.varyantlar.values() if y["urun"]["id"] == u["id"]]
            urun = {"id": u["id"], "handle": u["handle"], "title": u["title"], "status": u["status"],
                    "options": u["options"], "variants": {"nodes": dugumler}}
            if "pub" in deg:
                urun["publishedOnPublication"] = u["yayinda"]
            return {"node": {"id": x["id"], "product": urun}}
        if op == "ToptanMusteriEposta":
            if "read_customers" not in self.yetkiler:
                raise ShopifyHatasi("access_denied", "", ["ACCESS_DENIED: read_customers"])
            m_ = re.fullmatch(r'email:"([^"]+)"', deg["q"])
            assert m_, deg["q"]
            dugumler = []
            for no, m in ({} if self.arama_bos else self.musteriler).items():
                # parçalı arama: aynı alan adındaki başka adres de dönebilir (kod birebir karşılaştırmalı)
                if m["eposta"].split("@")[1] == m_.group(1).split("@")[1]:
                    dugumler.append({"id": gid("Customer", no), "defaultEmailAddress": {"emailAddress": m["eposta"]},
                                     "companyContactProfiles": [self._kisi_dugumu(k) for k in m["kisiler"] if k in self.kisiler]})
            return {"customers": {"nodes": dugumler}}
        if op == "ToptanMusteri":
            if "write_customers" not in self.yetkiler:
                raise ShopifyHatasi("access_denied", "", ["ACCESS_DENIED: write_customers"])
            g = deg["input"]
            assert "emailMarketingConsent" not in g and "smsMarketingConsent" not in g
            if self.musteri_telefon_reddi and (g.get("phone") or any(a.get("phone") for a in g.get("addresses") or [])):
                return {"customerCreate": {"customer": None, "userErrors": [{"field": ["phone"], "message": "gizli-ayrinti"}]}}
            if self.musteri_adres_reddi and g.get("addresses"):
                return {"customerCreate": {"customer": None, "userErrors": [{"field": ["addresses"], "message": "gizli-ayrinti"}]}}
            if any(m["eposta"] == g["email"] for m in self.musteriler.values()):
                return {"customerCreate": {"customer": None, "userErrors": [{"field": ["email"], "message": "gizli-ayrinti"}]}}
            no = str(501 + len(self.musteri_kayitlari))
            self.musteri_kayitlari.append(g)
            self.musteriler[no] = {"eposta": g["email"], "ad": g["firstName"], "soyad": g["lastName"], "kisiler": []}
            if self.musteri_belirsiz:
                raise ShopifyHatasi("shopify_unavailable", "Shopify verisi okunamadı.")
            return {"customerCreate": {"customer": {"id": gid("Customer", no)}, "userErrors": []}}
        if op == "ToptanMusteriKimlik":
            no = next((no for no, m in self.musteriler.items() if m["eposta"] == deg["e"]), None)
            return {"customerByIdentifier": {"id": gid("Customer", no)} if no else None}
        if op == "ToptanMusteriKisileri":
            if "read_customers" not in self.yetkiler:
                raise ShopifyHatasi("access_denied", "", ["ACCESS_DENIED: read_customers"])
            m = self.musteriler.get(deg["id"].rsplit("/", 1)[1])
            if not m:
                return {"customer": None}
            return {"customer": {"id": deg["id"], "companyContactProfiles": [
                self._kisi_dugumu(k) for k in m["kisiler"] if k in self.kisiler]}}
        if op == "ToptanKisi":
            k = deg["id"].rsplit("/", 1)[1]
            return {"companyContact": self._kisi_dugumu(k) if k in self.kisiler else None}
        if op == "ToptanTaslakBul":
            etiket = deg["q"][4:]
            return {"draftOrders": {"nodes": [] if self.taslak_gizli else [t for t in self.taslaklar if etiket in t["tags"]][:2]}}
        if op == "ToptanSonTaslaklar":
            m_ = re.fullmatch(r"""tag:"([^"]+)" created_at:>='(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)'""", deg["q"])
            assert m_, deg["q"]
            return {"draftOrders": {"nodes": [{"id": t["id"], "createdAt": t["createdAt"], "tags": t["tags"]}
                                              for t in reversed(self.taslaklar)
                                              if m_.group(1) in t["tags"] and t["createdAt"] >= m_.group(2)][:deg["n"]]}}
        if op in ("ToptanTaslak", "ToptanHesapla"):
            girdi = deg["input"]
            for li in girdi.get("lineItems", []):
                assert "originalUnitPrice" not in li and "priceOverride" not in li
            if op == "ToptanHesapla":
                ara, kalemler = 0, []
                for li in girdi["lineItems"]:
                    v = li["variantId"].rsplit("/", 1)[1]
                    k = self.birim(v, li["quantity"])
                    ara += k * li["quantity"]
                    kalemler.append({"quantity": li["quantity"], "variant": {"id": li["variantId"]},
                                     "approximateDiscountedUnitPriceSet": {"presentmentMoney": para("%.2f" % (k / 100))},
                                     "discountedTotalSet": {"presentmentMoney": para("%.2f" % (k * li["quantity"] / 100))}})
                kdv = round(ara / 6)
                return {"draftOrderCalculate": {"calculatedDraftOrder": {
                    "lineItems": kalemler, "subtotalPriceSet": {"presentmentMoney": para("%.2f" % (ara / 100))},
                    "totalTaxSet": {"presentmentMoney": para("%.2f" % (kdv / 100))},
                    "totalPriceSet": {"presentmentMoney": para("%.2f" % (ara / 100))},
                    "warnings": [{"message": "Kargo seçilmedi"}]}, "userErrors": []}}
            if self.telefon_reddi and (girdi.get("phone") or girdi.get("localizedFields")):
                return {"draftOrderCreate": {"draftOrder": None, "userErrors": [{"field": ["phone"], "message": "gizli-ayrinti"}]}}
            if self.adres_reddi and (girdi.get("shippingAddress") or girdi.get("email")):
                return {"draftOrderCreate": {"draftOrder": None, "userErrors": [{"field": ["shippingAddress"], "message": "gizli-ayrinti"}]}}
            if self.varyant_reddi:
                return {"draftOrderCreate": {"draftOrder": None, "userErrors": [{"field": ["lineItems"], "message": "gizli-ayrinti"}]}}
            ad = "#D%d" % (1000 + len(self.taslaklar) + 1)
            if self.yazma_belirsiz != "olusmadi":
                self.taslaklar.append({"id": gid("DraftOrder", len(self.taslaklar) + 1), "name": ad,
                                       "tags": girdi.get("tags", []), "customAttributes": girdi.get("customAttributes", []),
                                       "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "girdi": girdi})
            if self.yazma_belirsiz:
                raise ShopifyHatasi("shopify_unavailable", "Shopify verisi okunamadı.")
            return {"draftOrderCreate": {"draftOrder": {"id": gid("DraftOrder", 1), "name": ad}, "userErrors": []}}
        if op == "ToptanSirketBul":
            dis = deg["q"].split(":", 1)[1]
            return {"companies": {"nodes": [s for s in self.sirket_kayitlari if s["externalId"] == dis][:1]}}
        if op == "ToptanSirket":
            s = {"id": gid("Company", 900 + len(self.sirket_kayitlari)), "name": deg["input"]["company"]["name"],
                 "externalId": deg["input"]["company"]["externalId"], "girdi": deg["input"], "contacts": {"nodes": []}}
            self.sirket_kayitlari.append(s)
            return {"companyCreate": {"company": {"id": s["id"], "name": s["name"]}, "userErrors": []}}
        if op == "ToptanKisiAta":
            self.atamalar.append((deg["companyId"], deg["customerId"]))
            for s in self.sirket_kayitlari:
                if s["id"] == deg["companyId"]:
                    s["contacts"]["nodes"].append({"id": gid("CompanyContact", 999), "customer": {"id": deg["customerId"]}})
            return {"companyAssignCustomerAsContact": {"companyContact": {"id": gid("CompanyContact", 999)},
                                                        "userErrors": []}}
        raise AssertionError("beklenmeyen sorgu: " + op)

    def sayi(self, op):
        return sum(1 for c in self.cagrilar if c[0] == op)


class SahteIstemci:
    def __init__(self, m):
        self.m, self._token = m, None

    def token(self):
        self._token = ("sahte", 1e12)
        return "sahte"

    def sorgu(self, belge, degiskenler=None, tahmini=None, yazma=False):
        if not yazma and not re.match(r"^\s*query\b", belge):
            raise ShopifyHatasi("query_invalid")
        return self.m.sorgu(belge, degiskenler or {}, tahmini, yazma)


# ================================================================================================================
class Taban(unittest.TestCase):
    KIP = "shopify"            # eski sınıflar Shopify girişiyle oturum açar; EpostaGiris geçerli kipi ("eposta") sınar

    def setUp(self):
        self._env = {k: os.environ.get(k) for k in list(ORTAM) + ["VERCEL"]}
        os.environ.update(ORTAM)
        os.environ.pop("VERCEL", None)
        deneme.kapat()
        self.m = SahteMagaza()
        self.arka = magaza.ShopifyArka(dict(shop=ORTAM["SHOPIFY_SHOP"], client_id=ORTAM["SHOPIFY_CLIENT_ID"],
                                            secret=ORTAM["SHOPIFY_CLIENT_SECRET"]), istemci_yap=lambda: SahteIstemci(self.m))
        self._asil = (T.arka, kimlik._istek, koruma.sinir)
        self._kip = T.GIRIS_KIPI
        T.GIRIS_KIPI = self.KIP
        T.arka = lambda: self.arka
        kimlik._istek = self.m.kimlik_istegi
        koruma.sinir = koruma.Sinirlayici()
        kimlik._kesif.clear()
        ortak.fiyat_onbellegi.temizle()
        ortak.konum_onbellegi.temizle()
        siparis._kayitlar.clear()
        basvuru._alindi.clear()
        del YANITLAR[:]

    def tearDown(self):
        T.GIRIS_KIPI = self._kip
        # her yanıt kişiye özel ve önbelleklenemez olmalı (hata ve yönlendirmeler dahil)
        for h in YANITLAR:
            self.assertEqual(h.baslik("Cache-Control"), "private, no-store", h.path)
            self.assertEqual(h.baslik("X-Robots-Tag"), "noindex", h.path)
            self.assertIsNone(h.baslik("Access-Control-Allow-Origin"))
            govde = h.wfile.getvalue().decode("utf-8", "replace")
            for gizli in (ORTAM["SHOPIFY_CLIENT_SECRET"], "tok-10", "gizli-ayrinti", "x.y.z"):
                self.assertNotIn(gizli, govde + " ".join(v for _, v in h.basliklar))
        T.arka, kimlik._istek, koruma.sinir = self._asil
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        deneme.kapat()

    def giris(self, mid, don="/liste.html", tarayici=None):
        t = tarayici or Tarayici()
        h = t.get("/api/toptan?i=giris&don=" + urllib.parse.quote(don, safe="") + "&eposta=x%40ornek.test")
        self.assertEqual(h.durum, 302)
        adres = h.baslik("Location")
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(adres).query))
        self.assertTrue(adres.startswith("https://hesap.ornek.test/oauth/authorize?"))
        self.assertEqual(q["code_challenge_method"], "S256")
        self.assertEqual(q["redirect_uri"], SITE + "/toptan/donus")
        kod = "kod-%s-%d" % (mid, len(self.m.kodlar))
        self.m.kodlar[kod] = (mid, q["code_challenge"])
        h = t.get("/toptan/donus?code=%s&state=%s" % (kod, q["state"]))
        self.assertEqual(h.durum, 302)
        return t, h


# ================================================================================================================
class Oturum(Taban):
    def test_imza_ve_kurcalama(self):
        v = {"v": 1, "c": "101", "e": "a@b.co", "d": "toptan", "x": 4102444800}
        s = oturum.imzala(v, "oturum")
        self.assertEqual(oturum.coz(s, "oturum"), v)
        govde, imza = s.split(".")
        sahte = base64.urlsafe_b64encode(json.dumps(dict(v, d="toptan", c="999")).encode()).rstrip(b"=").decode()
        self.assertIsNone(oturum.coz(sahte + "." + imza, "oturum"))           # gövde değişti
        self.assertIsNone(oturum.coz(govde + "." + imza[:-2] + "AA", "oturum"))  # imza değişti
        self.assertIsNone(oturum.coz(s, "giris"))                               # başka türün anahtarı
        self.assertIsNone(oturum.coz(s + "x", "oturum"))
        self.assertIsNone(oturum.coz(None, "oturum"))
        os.environ["SHOPIFY_CLIENT_SECRET"] = "baska-deger"
        self.assertIsNone(oturum.coz(s, "oturum"))                              # anahtar değişti

    def test_sure(self):
        s = oturum.imzala({"v": 1, "x": 1000}, "oturum")
        self.assertIsNotNone(oturum.coz(s, "oturum", simdi=999))
        self.assertIsNone(oturum.coz(s, "oturum", simdi=1000))
        self.assertIsNone(oturum.coz(oturum.imzala({"v": 2, "x": 4102444800}, "oturum"), "oturum"))

    def test_kurcalanmis_cerez_girissiz_sayilir(self):
        t, _ = self.giris("101")
        t.cerez[oturum.OTURUM] = t.cerez[oturum.OTURUM][:-3] + "abc"
        self.assertEqual(t.get("/api/toptan?i=ben").json(), {"hazir": True, "giris": False, "kip": "shopify", "talep": True})

    def test_cerez_ozellikleri(self):
        t, h = self.giris("101")
        c = h.set_cookie()
        self.assertIn("HttpOnly", c[oturum.OTURUM][1])
        self.assertIn("Secure", c[oturum.OTURUM][1])
        self.assertIn("SameSite=Lax", c[oturum.OTURUM][1])
        self.assertIn("Max-Age=25", c[oturum.OTURUM][1])                       # ~30 gün
        self.assertNotIn("HttpOnly", c[oturum.ISARET][1])
        self.assertEqual(c[oturum.ISARET][0], "1")
        self.assertIn("Max-Age=0", c[oturum.GIRIS][1])                          # giriş çerezi silinir
        veri = json.loads(base64.urlsafe_b64decode(c[oturum.OTURUM][0].split(".")[0] + "=="))
        self.assertFalse(set(veri) - {"v", "c", "e", "a", "d", "f", "fi", "k", "l", "ln", "p", "i", "s", "x"})
        self.assertNotIn("tok", json.dumps(veri))
        h = t.post("cikis", {})
        self.assertEqual(h.json(), {"giris": False})
        self.assertNotIn(oturum.OTURUM, t.cerez)
        self.assertNotIn(oturum.ISARET, t.cerez)

    def test_yerelde_secure_yok(self):
        t = Tarayici(host="127.0.0.1:8821")
        h = t.get("/api/toptan?i=giris&don=/")
        self.assertNotIn("Secure", h.set_cookie()[oturum.GIRIS][1])
        os.environ["VERCEL"] = "1"
        h = t.get("/api/toptan?i=giris&don=/")
        self.assertIn("Secure", h.set_cookie()[oturum.GIRIS][1])


class Giris(Taban):
    def test_yonlendirme_basligi_ascii(self):
        h = SahteIstek("GET", "/", {}, b"")
        T._yonlendir(h, "/ş?a=%C4%B1&b=ö#toptan=hata")
        self.assertEqual((h.durum, h.baslik("Location")), (302, "/%C5%9F?a=%C4%B1&b=%C3%B6#toptan=hata"))

    def test_gunlukte_kisisel_bilgi_yok(self):
        yaz, sys.stderr = sys.stderr, io.StringIO()
        try:
            T._gunluk("talep_x", ["Email can.yeni@ornek.test is taken", "Phone +90 (532) 111-22-33 invalid; 1234567890", "kod 422"])
            cikti = sys.stderr.getvalue()
        finally:
            sys.stderr = yaz
        for gizli in ("can.yeni", "ornek.test", "532", "111", "1234567890"):
            self.assertNotIn(gizli, cikti)
        self.assertIn("kod 422", cikti)
        self.assertIn("is taken", cikti)

    def test_don_dogrulama(self):
        for kotu in ("//evil.example", "/\\evil.example", "https://evil.example/", "javascript:alert(1)", " /x",
                     "", None, "/a//b", "evil.example", "/\t/evil", "/" + "a" * 600, "\\\\evil"):
            self.assertEqual(T.don_dogrula(kotu), "/", repr(kotu))
        self.assertEqual(T.don_dogrula("/liste.html?b=1#/b3"), "/liste.html?b=1")
        self.assertEqual(T.don_dogrula("/"), "/")
        t, h = self.giris("101", don="//evil.example/x")
        self.assertEqual(h.baslik("Location"), "/#toptan=toptan")
        t, h = self.giris("101", don="https://evil.example/")
        self.assertEqual(h.baslik("Location"), "/#toptan=toptan")

    def test_uc_durum(self):
        t, h = self.giris("101")
        self.assertEqual(h.baslik("Location"), "/liste.html#toptan=toptan")
        b = t.get("/api/toptan?i=ben").json()
        self.assertEqual(b, {"hazir": True, "giris": True, "kip": "shopify", "dogrulanmamis": False, "durum": "toptan",
                             "eposta": "toptan@ornek.test", "ad": "Ali Toptan", "firma": "Toptan A.Ş.", "konum": "Merkez", "para": "TRY",
                             "kdv_dahil": True, "deneme": False, "talep": True})
        t, h = self.giris("102")
        self.assertEqual(h.baslik("Location"), "/liste.html#toptan=bekliyor")
        self.assertEqual(t.get("/api/toptan?i=ben").json()["firma"], "Bekleyen Ltd.")
        t, h = self.giris("103")
        self.assertEqual(h.baslik("Location"), "/liste.html#toptan=tanimsiz")
        b = t.get("/api/toptan?i=ben").json()
        self.assertEqual((b["durum"], b["firma"], b["konum"]), ("tanimsiz", None, None))

    def test_state_ve_pkce(self):
        t = Tarayici()
        h = t.get("/api/toptan?i=giris&don=/x")
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(h.baslik("Location")).query))
        self.assertEqual((q["scope"], q["locale"]), ("openid email customer-account-api:full", "tr"))
        self.m.kodlar["k1"] = ("101", q["code_challenge"])
        h = t.get("/toptan/donus?code=k1&state=" + q["state"] + "x")                # state uyuşmuyor
        self.assertEqual(h.baslik("Location"), "/x#toptan=hata")
        self.assertNotIn(oturum.OTURUM, t.cerez)
        self.assertEqual(self.m.sayi("kimlik"), 2)                                 # belirteç istenmedi (yalnız keşif)
        h = t.get("/toptan/donus?code=k1&state=" + q["state"])                     # giriş çerezi silinmişti
        self.assertEqual(h.baslik("Location"), "/#toptan=hata")
        t2 = Tarayici()                                                             # çerezsiz dönüş
        self.assertEqual(t2.get("/toptan/donus?code=k1&state=" + q["state"]).baslik("Location"), "/#toptan=hata")
        t3 = Tarayici()                                                             # meydan okuma uyuşmazlığı
        h = t3.get("/api/toptan?i=giris&don=/y")
        q3 = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(h.baslik("Location")).query))
        self.m.kodlar["k3"] = ("101", "baska-meydan-okuma")
        self.assertEqual(t3.get("/toptan/donus?code=k3&state=" + q3["state"]).baslik("Location"), "/y#toptan=hata")
        t4 = Tarayici()
        h = t4.get("/api/toptan?i=giris")
        q4 = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(h.baslik("Location")).query))
        self.assertEqual(t4.get("/api/toptan?i=donus&error=access_denied&state=" + q4["state"]).baslik("Location"),
                         "/#toptan=hata")

    def test_hazir(self):
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json(), {"hazir": True, "giris": False, "kip": "shopify", "talep": True})
        self.m.yetkiler.discard("customer_read_customers")
        self.arka._yetki = None
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json(), {"hazir": False, "giris": False, "kip": "shopify", "talep": True})
        h = Tarayici().get("/api/toptan?i=giris&don=/a")
        self.assertEqual(h.baslik("Location"), "/a#toptan=hata")
        T.arka = lambda: None                                                       # Shopify ayarı yok
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json(), {"hazir": False, "giris": False})
        self.assertEqual(Tarayici().post("fiyat", {"v": ["1"]}).durum, 503)

    def test_hazir_hata(self):
        def bozuk(*a, **k):
            raise ShopifyHatasi("shopify_unavailable")
        self.m.sorgu = bozuk
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json(), {"hazir": False, "giris": False, "kip": "shopify", "talep": False})

    def test_kimlik_cozumleme(self):
        k = {"yetki": "https://h.test/a", "belirtec": "https://h.test/t", "graphql": "https://h.test/g"}
        u = kimlik.yetki_adresi(k, "cid", "https://s.test/toptan/donus", "st", "mo", "no", "a@b.co")
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(u).query))
        self.assertEqual((q["login_hint"], q["response_type"], q["client_id"]), ("a@b.co", "code", "cid"))
        self.assertNotIn("client_secret", u)
        with self.assertRaises(kimlik.KimlikHatasi):
            kimlik.musteri_coz({"customer": {"id": "gid://shopify/Customer/1", "emailAddress": None}})
        d, m = kimlik.pkce()
        self.assertTrue(43 <= len(d) <= 128)
        self.assertEqual(m, base64.urlsafe_b64encode(hashlib.sha256(d.encode()).digest()).rstrip(b"=").decode())


class Fiyat(Taban):
    def test_bicim(self):
        t, _ = self.giris("101")
        h = t.post("fiyat", {"v": ["1001", "1002", "1003", "1005", "88", "1001"]})
        self.assertEqual(h.durum, 200)
        d = h.json()
        self.assertEqual((d["para"], d["kdv_dahil"]), ("TRY", True))
        self.assertEqual(d["f"]["1001"], {"k": 12550, "e": 15000, "min": 1, "art": 1, "mak": None,
                                          "kd": [[10, 11800], [50, 11000]]})
        self.assertEqual(d["f"]["1002"], {"k": 1001, "e": None, "min": 12, "art": 12, "mak": 120, "kd": []})  # 10.005 -> 1001
        self.assertIsNone(d["f"]["1003"])      # katalog yayınında değil
        self.assertIsNone(d["f"]["1005"])      # ürün ACTIVE değil
        self.assertIsNone(d["f"]["88"])        # Shopify'da yok
        self.assertEqual(len(d["f"]), 5)

    def test_kurus(self):
        self.assertEqual([ortak.kurus(x) for x in ("1", "0.5", "1.005", "1.004", "12.3456", "1250")],
                         [100, 50, 101, 100, 1235, 125000])
        for kotu in ("-1", "1e3", "", None, "abc", "1,5"):
            self.assertIsNone(ortak.kurus(kotu))

    def test_sinir_120_ve_parcalar(self):
        t, _ = self.giris("101")
        self.assertEqual(t.post("fiyat", {"v": [str(5000 + i) for i in range(121)]}).durum, 400)
        h = t.post("fiyat", {"v": [str(5000 + i) for i in range(120)]})
        self.assertEqual((h.durum, len(h.json()["f"])), (200, 120))
        self.assertEqual(self.m.sayi("ToptanFiyat"), 3)                              # 40'lık parçalar
        t.post("fiyat", {"v": [str(5000 + i) for i in range(120)]})
        self.assertEqual(self.m.sayi("ToptanFiyat"), 3)                              # süreç içi kısa önbellek
        for kotu in (["01"], ["12a"], [12], ["1" * 21], "1001", [None]):
            self.assertEqual(t.post("fiyat", {"v": kotu}).durum, 400, kotu)

    def test_yetki(self):
        self.assertEqual(Tarayici().post("fiyat", {"v": ["1001"]}).json()["kod"], "giris_gerekli")
        t, _ = self.giris("102")
        h = t.post("fiyat", {"v": ["1001"]})
        self.assertEqual((h.durum, h.json()["kod"]), (403, "toptan_degil"))
        t, _ = self.giris("103")
        self.assertEqual(t.get("/api/toptan?i=urun&v=1001").durum, 403)

    def test_urun_secenekleri(self):
        t, _ = self.giris("101")
        d = t.get("/api/toptan?i=urun&v=1001").json()
        self.assertEqual(d["v"], "1001")
        self.assertEqual([(s["v"], s["ad"]) for s in d["secenekler"]], [("1001", "1"), ("1006", "1 Koli (150 Adet)")])
        self.assertEqual(d["secenekler"][1]["k"], 1700000)
        self.assertEqual([s["v"] for s in t.get("/api/toptan?i=urun&v=1006").json()["secenekler"]], ["1006", "1001"])
        self.assertEqual(t.get("/api/toptan?i=urun&v=1003").json()["secenekler"][0]["k"], None)
        self.assertEqual(t.get("/api/toptan?i=urun&v=77").durum, 404)
        self.assertEqual(t.get("/api/toptan?i=urun&v=abc").durum, 400)

    def test_katalog_kaldirilinca_duser(self):
        t, _ = self.giris("101")
        self.assertEqual(t.post("fiyat", {"v": ["1001"]}).durum, 200)
        self.m.konumlar["401"]["katalog"] = False
        ortak.konum_onbellegi.temizle()
        h = t.post("fiyat", {"v": ["1001"]})
        self.assertEqual(h.durum, 403)
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "bekliyor")

    def test_katalog_kurali(self):
        """Sahibin kuralı: konuma atanmış ACTIVE katalog yeter. Fiyat listesi olmayan katalog ve yalnız mağazanın katalog
        aramasında görünen katalog da toptan sayılır; taslak katalog sayılmaz."""
        for bicim, beklenen in (("listesiz", "toptan"), ("arama", "toptan"), ("taslak", "bekliyor"), (True, "toptan")):
            self.m.konumlar["401"]["katalog"] = bicim
            ortak.konum_onbellegi.temizle()
            t, _ = self.giris("101")
            self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], beklenen, bicim)
            if beklenen == "toptan":
                h = t.post("fiyat", {"v": ["1001"]})
                self.assertEqual(h.durum, 200, bicim)
                self.assertEqual(h.json()["f"]["1001"]["k"], 12550, bicim)

    def test_alti_saatte_yeniden_denetim(self):
        t, _ = self.giris("101")
        self.m.kisiler.pop("201")                                                  # sahip müşteriyi şirketten çıkardı
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "toptan")      # henüz denetim zamanı değil
        v = oturum.coz(t.cerez[oturum.OTURUM], "oturum")
        v["s"] -= oturum.DENETIM_ARALIGI + 1
        t.cerez[oturum.OTURUM] = oturum.imzala(v, "oturum")
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "tanimsiz")

    def test_onay_cabuk_gorunur(self):
        t, _ = self.giris("102")
        self.m.konumlar["402"]["katalog"] = True                                    # sahip katalogu atadı
        ortak.konum_onbellegi.temizle()
        v = oturum.coz(t.cerez[oturum.OTURUM], "oturum")
        v["s"] -= oturum.BEKLEYEN_ARALIGI + 1
        t.cerez[oturum.OTURUM] = oturum.imzala(v, "oturum")
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "toptan")
        self.assertEqual(t.post("fiyat", {"v": ["1001"]}).durum, 200)

    def test_denetim_read_customers_olmadan(self):
        self.m.yetkiler.discard("read_customers")
        t, _ = self.giris("101")
        v = oturum.coz(t.cerez[oturum.OTURUM], "oturum")
        v["s"] = 0
        t.cerez[oturum.OTURUM] = oturum.imzala(v, "oturum")
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "toptan")      # companyContact ile denetlendi
        self.assertEqual(self.m.sayi("ToptanKisi"), 1)


class Siparis(Taban):
    def gonder(self, t, kalemler, talep=UUID, not_=None):
        g = {"talep": talep, "kalemler": kalemler}
        if not_ is not None:
            g["not"] = not_
        return t.post("siparis", g)

    def test_ozet(self):
        t, _ = self.giris("101")
        h = t.post("ozet", {"kalemler": [{"v": "1001", "adet": 10}, {"v": "1002", "adet": 5}, {"v": "1003", "adet": 1}]})
        d = h.json()
        self.assertEqual(h.durum, 200)
        self.assertEqual(d["kalemler"], [{"v": "1001", "adet": 10, "k": 11800, "tutar": 118000},
                                         {"v": "1002", "adet": 5, "k": 1001, "tutar": 5005}])
        self.assertEqual((d["ara"], d["toplam"], d["kdv"]), (123005, 123005, 20501))
        self.assertTrue(any("miktar kuralı" in u for u in d["uyari"]))
        self.assertTrue(any("kataloğunuzda yok" in u for u in d["uyari"]))
        self.assertIn("Kargo seçilmedi", d["uyari"])
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)

    def test_olustur_ve_yineleme(self):
        t, _ = self.giris("101")
        h = self.gonder(t, [{"v": "1001", "adet": 10, "k": 11800}, {"v": "1002", "adet": 24, "k": 1001}], not_="Kapıya")
        self.assertEqual((h.durum, h.json()), (201, {"durum": "olustu", "ad": "#D1001", "talep": UUID}))
        g = self.m.taslaklar[0]["girdi"]
        self.assertEqual(g["purchasingEntity"], {"purchasingCompany": {
            "companyId": gid("Company", 301), "companyContactId": gid("CompanyContact", 201),
            "companyLocationId": gid("CompanyLocation", 401)}})
        self.assertEqual(g["tags"], ["Dijital Katalog", "Sipariş Talebi", "talep-" + UUID])
        self.assertEqual(g["lineItems"], [{"variantId": gid("ProductVariant", 1001), "quantity": 10},
                                          {"variantId": gid("ProductVariant", 1002), "quantity": 24}])
        self.assertIn("Müşteri notu: Kapıya", g["note"])
        self.assertIn("toptan@ornek.test", g["note"])
        h = self.gonder(t, [{"v": "1001", "adet": 10, "k": 11800}])                  # aynı talep: ikinci taslak yok
        self.assertEqual((h.durum, h.json()["ad"]), (200, "#D1001"))
        siparis._kayitlar.clear()                                                   # başka bir örnek (süreç)
        h = self.gonder(t, [{"v": "1001", "adet": 10, "k": 11800}])
        self.assertEqual((h.durum, h.json()["ad"]), (200, "#D1001"))
        self.assertEqual(len(self.m.taslaklar), 1)
        t2, _ = self.giris("101")                                                   # başka müşteri aynı kodu kullanamaz
        self.m.musteriler["104"] = dict(self.m.musteriler["101"], eposta="diger@ornek.test")
        t3, _ = self.giris("104")
        self.assertEqual(self.gonder(t3, [{"v": "1001", "adet": 1, "k": 12550}]).durum, 400)

    def test_409(self):
        t, _ = self.giris("101")
        durumlar = [
            ([{"v": "1001", "adet": 10, "k": 12550}], "fiyat_degisti"),             # kademe uygulanmadı
            ([{"v": "1002", "adet": 5, "k": 1001}], "miktar"),
            ([{"v": "1002", "adet": 132, "k": 1001}], "miktar"),                    # en çok 120
            ([{"v": "1002", "adet": 18, "k": 1001}], "miktar"),                     # 12'şer artış
            ([{"v": "1003", "adet": 1, "k": 500}, {"v": "1001", "adet": 1, "k": 12550}], "katalogda_yok"),
            ([{"v": "1004", "adet": 1, "k": 700}], "tukendi"),
            ([{"v": "99", "adet": 1, "k": 700}], "katalogda_yok"),
        ]
        for i, (kalemler, kod) in enumerate(durumlar):
            h = self.gonder(t, kalemler, talep=uuid(i))
            self.assertEqual((h.durum, h.json()["kod"]), (409, kod), kalemler)
        d = self.gonder(t, [{"v": "1001", "adet": 10, "k": 12550}, {"v": "1003", "adet": 2, "k": 5}],
                        talep=uuid(50)).json()
        self.assertEqual(d["kalemler"], [{"v": "1001", "k": 11800, "min": 1, "art": 1, "mak": None},
                                         {"v": "1003", "k": None, "min": None, "art": None, "mak": None}])
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)
        self.assertEqual(self.gonder(t, [{"v": "1001", "adet": 10, "k": 11800}], talep=uuid(0)).durum, 201)

    def test_dogrulama(self):
        t, _ = self.giris("101")
        iyi = {"v": "1001", "adet": 1, "k": 12550}
        for talep, kalemler, not_ in (
                ("123", [iyi], None), (UUID.replace("-4b", "-1b"), [iyi], None), (UUID.upper(), [iyi], 5), (UUID, [], None),
                (UUID, [dict(iyi, adet=0)], None), (UUID, [dict(iyi, adet=True)], None),
                (UUID, [dict(iyi, adet=1.5)], None), (UUID, [dict(iyi, adet=2 ** 31)], None),
                (UUID, [dict(iyi, k=-1)], None), (UUID, [dict(iyi, k="12550")], None),
                (UUID, [iyi, iyi], None), (UUID, [dict(iyi, v=str(2000 + i)) for i in range(51)], None),
                (UUID, [iyi], "x" * 501), (UUID, [iyi], "a\x00b"), (UUID, [dict(iyi, v="1001 ")], None)):
            h = self.gonder(t, kalemler, talep, not_)
            self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"), (talep, kalemler, not_))
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)

    def test_belirsiz_yazma(self):
        t, _ = self.giris("101")
        self.m.yazma_belirsiz = "olusmadi"
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}])
        self.assertEqual((h.durum, h.json()), (409, {"kod": "sonuc_belirsiz", "ileti": siparis.BELIRSIZ_ILETI,
                                                     "talep": UUID}))
        self.m.yazma_belirsiz = None
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}])                  # yeniden denenmez, yalnız sorulur
        self.assertEqual((h.durum, h.json()["kod"]), (409, "sonuc_belirsiz"))
        self.assertEqual(self.m.sayi("ToptanTaslak"), 1)
        self.m.yazma_belirsiz = "olustu"
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}], talep=uuid(7))
        self.assertEqual(h.json()["kod"], "sonuc_belirsiz")
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}], talep=uuid(7))  # etiketle bulundu
        self.assertEqual((h.durum, h.json()["durum"]), (200, "olustu"))
        self.assertEqual(self.m.sayi("ToptanTaslak"), 2)

    def test_yineleme_denetimi_okunamazsa_gonderilmez(self):
        """Etiket araması hata verirse "taslak yok" sayılmaz: 503, hiçbir şey gönderilmez; düzelince aynı kodla bulunur."""
        t, _ = self.giris("101")
        kalem = [{"v": "1001", "adet": 1, "k": 12550}]
        self.assertEqual(self.gonder(t, kalem).durum, 201)
        siparis._kayitlar.clear()                                                   # yanıt yolda kayboldu, başka örnek
        self.m.hatalar["ToptanTaslakBul"] = ShopifyHatasi("rate_limited")
        h = self.gonder(t, kalem)
        self.assertEqual((h.durum, h.json()["kod"], h.json()["bekle"], h.baslik("Retry-After")), (503, "shopify_yok", 10, "10"))
        self.assertEqual((len(self.m.taslaklar), siparis._kayitlar), (1, {}))
        self.m.hatalar.clear()
        h = self.gonder(t, kalem)
        self.assertEqual((h.durum, h.json()["ad"], len(self.m.taslaklar)), (200, "#D1001", 1))

    def test_yarida_kesilen_istek_belirsiz_sayilir(self):
        t, _ = self.giris("101")
        kim = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}]) and siparis._kayitlar[UUID]["musteri"]
        siparis._kayitlar[uuid(3)] = {"durum": "suruyor", "musteri": kim, "zaman": time.time() - 5}
        self.assertEqual(self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}], talep=uuid(3)).durum, 429)
        siparis._kayitlar[uuid(3)]["zaman"] -= siparis.SURUYOR_OMRU
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}], talep=uuid(3))    # firma girişli: yalnız sorulur
        self.assertEqual((h.durum, h.json()["kod"], len(self.m.taslaklar)), (409, "sonuc_belirsiz", 1))

    def test_sure_azaldiysa_yazma_baslamaz(self):
        t, _ = self.giris("101")
        asil, sure = magaza.kalan, [magaza.YAZMA_PAYI - 1]
        magaza.kalan = lambda: sure[0]
        try:
            h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}])
            self.assertEqual((h.durum, self.m.sayi("ToptanTaslak")), (503, 0))        # kesin hata: hiçbir şey gönderilmedi
            sure[0] = magaza.YAZMA_PAYI + 1
            self.assertEqual(self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}]).durum, 201)
        finally:
            magaza.kalan = asil

    def test_istek_suresi_ortaktir(self):
        """Bir istekte kurulan bütün Shopify istemcileri aynı son tarihi alır; istek bitince süre sıfırlanır."""
        asil, an = magaza._saat, [1000.0]
        magaza._saat = lambda: an[0]
        try:
            magaza.istek_basladi()
            ilk = magaza.son_tarih()
            an[0] += 10
            self.assertEqual((magaza.son_tarih(), magaza.kalan()), (ilk, magaza.SURE - 10))
            with magaza.pay_birak(10):
                self.assertEqual(magaza.kalan(), magaza.SURE - 20)
            self.assertEqual(magaza.kalan(), magaza.SURE - 10)
            magaza.istek_bitti()
            self.assertEqual(magaza.kalan(), magaza.SURE)
        finally:
            magaza._saat = asil
            magaza.istek_bitti()

    def test_belirsiz_siniflama(self):
        self.assertTrue(magaza.belirsiz_mi(ShopifyHatasi("shopify_unavailable")))
        self.assertTrue(magaza.belirsiz_mi(ShopifyHatasi("query_failed", "", "HTTP 200")))
        for kod in ("rate_limited", "access_denied", "timeout", "authentication_failed"):
            self.assertFalse(magaza.belirsiz_mi(ShopifyHatasi(kod)))
        self.assertFalse(magaza.belirsiz_mi(ShopifyHatasi("query_failed", "", ["INTERNAL: x"])))

    def test_kesin_hata_yeniden_gonderilebilir(self):
        t, _ = self.giris("101")
        asil = self.m.sorgu

        def reddet(belge, deg, tahmini=None, yazma=False):
            if "ToptanTaslak(" in belge:
                raise ShopifyHatasi("rate_limited", "Shopify şu anda yoğun.")
            return asil(belge, deg, tahmini, yazma)
        self.m.sorgu = reddet
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}])
        self.assertEqual((h.durum, h.json()["kod"], h.baslik("Retry-After")), (429, "shopify_yogun", "5"))
        self.m.sorgu = asil
        self.assertEqual(self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}]).durum, 201)

    def test_siparis_oncesi_denetim(self):
        t, _ = self.giris("101")
        self.m.konumlar["401"]["katalog"] = False                                  # önbellekte hâlâ kataloglu
        h = self.gonder(t, [{"v": "1001", "adet": 1, "k": 12550}])
        self.assertEqual((h.durum, h.json()["kod"]), (403, "toptan_degil"))
        self.assertEqual(oturum.coz(t.cerez[oturum.OTURUM], "oturum")["d"], "bekliyor")
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)


class Basvuru(Taban):
    IYI = {"talep": UUID, "firma": "Yeni Kafe", "ad": "Can", "soyad": "Yeni", "telefon": "0532 111 22 33",
           "vergi_dairesi": "Kadıköy", "vergi_no": "1234567890", "il": "İstanbul", "ilce": "Kadıköy",
           "adres": "Moda Cd. 1\nKat 2", "posta_kodu": "34710", "isletme_turu": "Kafe", "not": "Haftada iki koli",
           "liste": [{"ad": "Bardak", "kod": "SKU1001", "adet": 3}], "web": ""}

    def test_dogrulama(self):
        t, _ = self.giris("103")
        for degisen, alan in (({"vergi_no": "123456789"}, "vergi_no"), ({"vergi_no": "123456789012"}, "vergi_no"),
                              ({"vergi_no": "12345678a0"}, "vergi_no"), ({"firma": ""}, "firma"),
                              ({"telefon": "12"}, "telefon"), ({"il": None}, "il"), ({"adres": "x" * 301}, "adres"),
                              ({"posta_kodu": "3471"}, "posta_kodu"), ({"ad": "a\x07"}, "ad"),
                              ({"liste": [{"ad": "x", "adet": 0}]}, "liste"), ({"liste": [{}] * 51}, "liste")):
            h = t.post("basvuru", dict(self.IYI, **degisen))
            self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"), degisen)
            self.assertIn(alan, h.json()["alanlar"], degisen)
        self.assertEqual(t.post("basvuru", dict(self.IYI, vergi_no="12345678901")).durum, 201)

    def test_bot_tuzagi(self):
        t, _ = self.giris("103")
        h = t.post("basvuru", dict(self.IYI, web="http://spam.example"))
        self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"))
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)

    def test_yetki_yoksa_taslak(self):
        t, _ = self.giris("103")
        h = t.post("basvuru", self.IYI)
        self.assertEqual((h.durum, h.json()), (201, {"durum": "alindi"}))
        self.assertEqual(self.m.sayi("ToptanSirket"), 0)
        g = self.m.taslaklar[0]["girdi"]
        self.assertEqual(g["tags"][:3], ["Dijital Katalog", "Toptan Başvurusu", "basvuru-" + UUID])
        self.assertTrue(g["tags"][3].startswith("basvuru-e-"))
        self.assertEqual(g["lineItems"][0]["title"], "Toptan başvurusu")
        for parca in ("Firma: Yeni Kafe", "Vergi no: 1234567890", "Vergi dairesi: Kadıköy", "İşletme türü: Kafe",
                      "yeni@ornek.test", "- 3 × Bardak (SKU1001)", "İlçe / İl: Kadıköy / İstanbul"):
            self.assertIn(parca, g["note"])
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "bekliyor")
        self.assertEqual(t.post("basvuru", dict(self.IYI, talep=uuid(2))).json(), {"durum": "alindi"})
        basvuru._alindi.clear()                                                     # başka örnek, yeni giriş
        t2, h = self.giris("103")
        self.assertEqual(h.baslik("Location"), "/liste.html#toptan=bekliyor")      # etiketli taslaktan
        self.assertEqual(len(self.m.taslaklar), 1)

    def test_write_companies_ile_sirket(self):
        self.m.yetkiler.add("write_companies")
        t, _ = self.giris("103")
        self.assertEqual(t.post("basvuru", self.IYI).durum, 201)
        s = self.m.sirket_kayitlari[0]
        self.assertEqual(s["externalId"], "basvuru-" + UUID)
        self.assertEqual(s["girdi"]["companyLocation"]["taxRegistrationId"], "1234567890")
        self.assertEqual(s["girdi"]["companyLocation"]["phone"], "+905321112233")
        self.assertNotIn("companyContact", s["girdi"])
        self.assertEqual(self.m.atamalar, [(s["id"], gid("Customer", 103))])
        self.assertEqual(self.m.taslaklar, [])

    def test_toptan_ve_bekliyor(self):
        t, _ = self.giris("101")
        self.assertEqual(t.post("basvuru", self.IYI).json()["kod"], "zaten_toptan")
        t, _ = self.giris("102")
        self.assertEqual(t.post("basvuru", self.IYI).json(), {"durum": "alindi"})
        self.assertEqual(self.m.sayi("ToptanTaslak") + self.m.sayi("ToptanSirket"), 0)
        self.assertEqual(Tarayici().post("basvuru", self.IYI).durum, 401)

    def test_silinen_basvuru_yeniden_kaydedilir(self):
        t, _ = self.giris("103")
        self.assertEqual(t.post("basvuru", self.IYI).durum, 201)
        del self.m.taslaklar[:]                                                     # sahip taslağı sildi
        asil, an = basvuru._simdi, [basvuru._simdi()]
        basvuru._simdi = lambda: an[0]
        try:
            eski = Tarayici()
            for sn, n in ((1, 0), (basvuru.ALINDI_OMRU + 1, 1)):                     # hemen: çift tıklama; sonra: yeni kayıt
                an[0] += sn
                eski, _ = self.giris("103") if n else (t, None)
                self.assertEqual(eski.post("basvuru", dict(self.IYI, talep=uuid(20 + n))).json(), {"durum": "alindi"})
                self.assertEqual(len(self.m.taslaklar), n)
        finally:
            basvuru._simdi = asil

    def test_eski_oturum_yeniden_denetlenir(self):
        """Oturum açıldıktan sonra sahip şirketi kurmuşsa başvuru ikinci bir kayıt açmaz."""
        t, _ = self.giris("103")
        self.m.kisiler["203"] = {"musteri": "103", "sirket": "302", "konumlar": ["402"]}
        self.m.musteriler["103"]["kisiler"] = ["203"]
        v = oturum.coz(t.cerez[oturum.OTURUM], "oturum")
        v["s"] -= T.BASVURU_DENETIM + 1
        t.cerez[oturum.OTURUM] = oturum.imzala(v, "oturum")
        self.assertEqual(t.post("basvuru", self.IYI).json(), {"durum": "alindi"})
        self.assertEqual(self.m.sayi("ToptanTaslak") + self.m.sayi("ToptanSirket"), 0)

    def test_belirsiz(self):
        t, _ = self.giris("103")
        self.m.yazma_belirsiz = "olustu"
        h = t.post("basvuru", self.IYI)
        self.assertEqual((h.durum, h.json()["kod"]), (503, "sonuc_belirsiz"))
        self.m.yazma_belirsiz = None
        self.assertEqual(t.post("basvuru", self.IYI).json(), {"durum": "alindi"})   # etiketle bulundu
        self.assertEqual(len(self.m.taslaklar), 1)


class Koruma(Taban):
    def test_koken_ve_tur(self):
        t, _ = self.giris("101")
        g = {"v": ["1001"]}
        self.assertEqual(t.post("fiyat", g, koken=False).json()["kod"], "yasak_koken")
        self.assertEqual(t.post("fiyat", g, basliklar={"Origin": "https://evil.example"}).durum, 403)
        self.assertEqual(t.post("fiyat", g, basliklar={"Origin": "null"}).durum, 403)
        self.assertEqual(t.post("fiyat", g, basliklar={"Sec-Fetch-Site": "cross-site"}).durum, 403)
        self.assertEqual(t.post("fiyat", g, basliklar={"Origin": "https://katalog.ornek.test.evil.example"}).durum, 403)
        self.assertEqual(t.post("fiyat", g, json_tur=False).durum, 415)
        self.assertEqual(t.post("fiyat", g, basliklar={"Content-Type": "text/plain"}).durum, 415)
        self.assertEqual(t.post("fiyat", {"v": ["1"], "dolgu": "x" * 20_001}).durum, 413)
        self.assertEqual(t.post("fiyat", b"{bozuk").durum, 400)
        self.assertEqual(t.post("fiyat", b"[1]").durum, 400)
        self.assertEqual(t.post("cikis", {}, koken=False).durum, 403)
        self.assertEqual(t.post("fiyat", g).durum, 200)

    def test_yontem_ve_bilinmeyen(self):
        t = Tarayici()
        h = t.get("/api/toptan?i=fiyat")
        self.assertEqual((h.durum, h.baslik("Allow")), (405, "POST"))
        self.assertEqual(t.post("ben", {}).durum, 405)
        self.assertEqual(t.get("/api/toptan?i=yok").durum, 404)
        self.assertEqual(t.get("/api/toptan?i=deneme-kutu").durum, 404)             # yalnız yerel denemede
        self.assertEqual(t.istek("HEAD", "/api/toptan?i=ben").wfile.getvalue(), b"")

    def test_sinirlayici(self):
        saat = [1000.0]
        s = koruma.Sinirlayici({"x": [("ip", 60, 3), ("oturum", 60, 2), ("genel", 60, 5)]}, simdi=lambda: saat[0])
        for _ in range(3):
            s.al("x", "1.1.1.1")
        with self.assertRaises(koruma.Hata) as c:
            s.al("x", "1.1.1.1")
        self.assertEqual((c.exception.durum, c.exception.bekle), (429, 60))
        s.al("x", "2.2.2.2", "o1")
        s.al("x", "3.3.3.3", "o1")
        with self.assertRaises(koruma.Hata):
            s.al("x", "4.4.4.4", "o1")                                              # oturum sınırı
        with self.assertRaises(koruma.Hata):
            s.al("x", "5.5.5.5")                                                    # genel üst sınır (5)
        saat[0] += 61
        s.al("x", "1.1.1.1", "o1")                                                  # pencere kaydı

    def test_varsayilan_siparis_siniri(self):
        t, _ = self.giris("101")
        kalem = [{"v": "1001", "adet": 1, "k": 12550}]
        for i in range(15):                                                         # geçersiz gövde sipariş hakkı harcamaz
            self.assertEqual(t.post("siparis", {"talep": "x", "kalemler": kalem}).durum, 400)
        sonuc = [t.post("siparis", {"talep": uuid(100 + i), "kalemler": kalem}).durum for i in range(11)]
        self.assertEqual(sonuc, [201] * 10 + [429])

    def test_istek_siniri_uctan_uca(self):
        koruma.sinir = koruma.Sinirlayici(dict(koruma.KURALLAR, fiyat=[("oturum", 60, 2)]))
        t, _ = self.giris("101")
        self.assertEqual([t.post("fiyat", {"v": ["1001"]}).durum for _ in range(3)], [200, 200, 429])
        h = t.post("fiyat", {"v": ["1001"]})
        self.assertTrue(int(h.baslik("Retry-After")) >= 1 and h.json()["bekle"] >= 1)

    def test_istemci_adresi(self):
        h = SahteIstek("GET", "/", basliklar={"x-vercel-forwarded-for": "198.51.100.9",
                                               "X-Forwarded-For": "1.2.3.4"}, ip="10.0.0.1")
        self.assertEqual(koruma.istemci_adresi(h), "10.0.0.1")
        os.environ["VERCEL"] = "1"
        self.assertEqual(koruma.istemci_adresi(h), "198.51.100.9")
        h = SahteIstek("GET", "/", basliklar={"x-vercel-forwarded-for": "2001:db8:1:2:3:4:5:6"})
        self.assertEqual(koruma.istemci_adresi(h), "2001:db8:1:2::/64")
        h = SahteIstek("GET", "/", basliklar={"X-Forwarded-For": "1.2.3.4"})
        self.assertEqual(koruma.istemci_adresi(h), "bilinmiyor")


class Deneme(Taban):
    def test_vercelde_acilmaz(self):
        os.environ["VERCEL"] = "1"
        with self.assertRaises(RuntimeError):
            deneme.etkinlestir()
        os.environ.pop("VERCEL")
        a = deneme.etkinlestir(tempfile.mktemp(suffix=".json"))
        self.assertIs(deneme.etkin_arka(), a)
        os.environ["VERCEL"] = "1"
        self.assertIsNone(deneme.etkin_arka())

    def test_uctan_uca(self):
        T.arka = self._asil[0]                                                      # gerçek seçim: deneme > Shopify
        for k in ORTAM:
            os.environ.pop(k)
        with tempfile.TemporaryDirectory() as d:
            a = deneme.etkinlestir(os.path.join(d, "kutu.json"))
            self.assertIs(T.arka(), a)
            dizin = a.dizin()
            satir = next(v for v, (p, r, koli) in dizin.items() if not koli and r.get("caseSize") and a.ham(v)
                         and a.ham(v)["min"] == 1 and a.ham(v)["satista"] and a.ham(v)["mak"] is None)
            yok = next(v for v in dizin if a.ham(v) is None)
            kd = next(v for v in dizin if a.ham(v) and a.ham(v)["kd"])
            kural = next(v for v in dizin if a.ham(v) and a.ham(v)["min"] > 1)

            def gir(eposta):
                t = Tarayici(host="127.0.0.1:8821")
                h = t.get("/api/toptan?i=giris&don=/liste.html")
                adres = h.baslik("Location")
                self.assertTrue(adres.startswith("/api/toptan?i=deneme-giris&state="))
                sayfa = t.get(adres)
                self.assertIn("Örnek giriş: yerel deneme, Shopify'a bağlı değil", sayfa.wfile.getvalue().decode())
                self.assertIn("default-src 'none'", sayfa.baslik("Content-Security-Policy"))
                st = dict(urllib.parse.parse_qsl(adres.split("?", 1)[1]))["state"]
                h = t.get("/toptan/donus?state=%s&code=%s" % (st, urllib.parse.quote(eposta)))
                return t, h.baslik("Location")
            t, yer = gir("toptan@ornek.test")
            self.assertEqual(yer, "/liste.html#toptan=toptan")
            ben = t.get("/api/toptan?i=ben").json()
            self.assertEqual((ben["durum"], ben["deneme"]), ("toptan", True))
            f = t.post("fiyat", {"v": [satir, yok, kd, kural]}, basliklar={"Origin": "http://127.0.0.1:8821"}).json()["f"]
            self.assertIsNone(f[yok])
            self.assertTrue(f[kd]["kd"] and f[kural]["min"] > 1)
            sec = t.get("/api/toptan?i=urun&v=" + satir).json()["secenekler"]
            self.assertEqual(sec[0]["v"], satir)
            self.assertIn(satir + "9", [s["v"] for s in sec])
            self.assertTrue(any("Koli" in s["ad"] for s in sec))
            o = {"Origin": "http://127.0.0.1:8821"}
            oz = t.post("ozet", {"kalemler": [{"v": satir, "adet": 2}]}, basliklar=o).json()
            self.assertEqual(oz["ara"], 2 * f[satir]["k"])
            g = {"talep": UUID, "kalemler": [{"v": satir, "adet": 2, "k": f[satir]["k"]}], "not": "deneme"}
            self.assertEqual(t.post("siparis", g, basliklar=o).durum, 201)
            self.assertEqual(t.post("siparis", g, basliklar=o).durum, 200)
            t2, yer = gir("yeni@ornek.test")
            self.assertEqual(yer, "/liste.html#toptan=tanimsiz")
            self.assertEqual(t2.post("basvuru", Basvuru.IYI, basliklar=o).durum, 201)
            self.assertEqual(t2.get("/api/toptan?i=ben").json()["durum"], "bekliyor")
            t3, yer = gir("yeni@ornek.test")
            self.assertEqual(yer, "/liste.html#toptan=bekliyor")
            _, yer = gir("bekliyor@ornek.test")
            self.assertEqual(yer, "/liste.html#toptan=bekliyor")
            kutu = t.get("/api/toptan?i=deneme-kutu").wfile.getvalue().decode()
            self.assertIn("Shopify'a düşecek kayıtlar: yerel deneme", kutu)
            self.assertIn("#D1001", kutu)
            self.assertIn("Toptan Başvurusu", kutu)
            self.assertEqual(len(a.kayitlar()), 2)


class GomuluOturum(Taban):
    """Gömülü kip (katalog başka bir sitenin çerçevesinde; çerez gönderilmez): oturum X-Alacam-Oturum başlığıyla taşınır."""
    KIP = "eposta"
    B = "X-Alacam-Oturum"

    def gir(self, eposta="toptan@ornek.test"):
        t = Tarayici()
        h = t.post("eposta", {"eposta": eposta}, basliklar={self.B: "0"})
        return t, h, h.baslik(self.B)

    def test_giris_cerezsiz(self):
        t, h, jeton = self.gir()
        self.assertEqual((h.durum, h.json()), (200, {"giris": True, "durum": "toptan"}))
        self.assertEqual(h.set_cookie(), {})                          # hiç çerez yazılmaz
        self.assertEqual(oturum.coz(jeton, "oturum")["e"], "toptan@ornek.test")
        self.assertIn("X-Alacam-Oturum", h.baslik("Vary"))
        # başlıksız istek (çerez de yok): oturum yok
        self.assertEqual(t.get("/api/toptan?i=ben").json()["giris"], False)
        b = t.get("/api/toptan?i=ben", basliklar={self.B: jeton})
        self.assertEqual((b.json()["durum"], b.json()["firma"], b.json()["ad"]), ("toptan", "Toptan A.Ş.", ""))
        self.assertIsNone(b.baslik(self.B))                           # değişmeyen oturum yeniden yazılmaz
        f = t.post("fiyat", {"v": ["1001"]}, basliklar={self.B: jeton})
        self.assertEqual(f.json()["f"]["1001"]["k"], 12550)
        self.assertEqual(t.post("fiyat", {"v": ["1001"]}, basliklar={self.B: "0"}).durum, 401)

    def test_baslik_cerezin_onunde(self):
        """Başlık geldiyse çerez okunmaz: çerçevede çerez gönderen tarayıcıda da tek kaynak başlıktır."""
        t = Tarayici()
        t.post("eposta", {"eposta": "toptan@ornek.test"})             # çerezli oturum
        self.assertEqual(t.get("/api/toptan?i=ben").json()["giris"], True)
        self.assertEqual(t.get("/api/toptan?i=ben", basliklar={self.B: "0"}).json()["giris"], False)
        _t, _h, jeton = self.gir("bekliyor@ornek.test")
        self.assertEqual(t.get("/api/toptan?i=ben", basliklar={self.B: jeton}).json()["durum"], "bekliyor")

    def test_bozuk_deger(self):
        _t, _h, jeton = self.gir()
        t = Tarayici()
        for kotu in ("", "x", jeton[:-2] + "AA", jeton + "x", "a" * 5000, "0"):
            self.assertEqual(t.get("/api/toptan?i=ben", basliklar={self.B: kotu}).json()["giris"], False, kotu[:20])

    def test_yenilenen_oturum_basliga_yazilir(self):
        t, _h, jeton = self.gir("bekliyor@ornek.test")
        self.m.konumlar["402"]["katalog"] = True                      # sahip katalogu atadı
        ortak.konum_onbellegi.temizle()
        v = oturum.coz(jeton, "oturum")
        v["s"] -= oturum.BEKLEYEN_ARALIGI + 1
        h = t.get("/api/toptan?i=ben", basliklar={self.B: oturum.imzala(v, "oturum")})
        self.assertEqual(h.json()["durum"], "toptan")
        self.assertEqual(oturum.coz(h.baslik(self.B), "oturum")["d"], "toptan")
        self.assertEqual(h.set_cookie(), {})

    def test_cikis(self):
        t, _h, jeton = self.gir()
        h = t.post("cikis", {}, basliklar={self.B: jeton})
        self.assertEqual((h.durum, h.baslik(self.B), h.set_cookie()), (200, "0", {}))

    def test_siparis_baslikla(self):
        t, _h, jeton = self.gir()
        self.m.yetkiler.add("write_draft_orders")
        h = t.post("ozet", {"kalemler": [{"v": "1001", "adet": 2}]}, basliklar={self.B: jeton})
        self.assertEqual(h.durum, 200, h.json())


class Misafir(Taban):
    """Girişsiz sipariş talebi (i=talep): oturum yok, firma bilgileri formdan, yanıtta fiyat yok."""
    KIP = "eposta"
    IYI = {"talep": UUID, "eposta": "Satin.Alma@YeniKafe.example", "firma": "Yeni Kafe", "ad": "Can", "soyad": "Yeni",
           "telefon": "0532 111 22 33", "vergi_dairesi": "Kadıköy", "vergi_no": "1234567890", "il": "İstanbul",
           "ilce": "Kadıköy", "adres": "Moda Cd. 1\nKat 2", "posta_kodu": "34710", "isletme_turu": "Kafe",
           "not": "Sabah teslim", "web": "", "kalemler": [{"v": "1001", "adet": 10}, {"v": "1002", "adet": 24}],
           "liste": [{"ad": "Eski Bardak", "kod": "ESK1", "adet": 3}]}

    def test_ben_bildirir(self):
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json()["talep"], True)
        self.m.yetkiler.discard("write_draft_orders")
        self.arka._yetki = None
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json()["talep"], False)
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["kod"]), (503, "kapali"))
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)

    def test_olustur(self):
        t = Tarayici()
        h = t.post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()), (201, {"durum": "olustu", "ad": "#D1001", "talep": UUID}))
        self.assertEqual(h.set_cookie(), {})                                          # oturum açılmaz
        g = self.m.taslaklar[0]["girdi"]
        self.assertNotIn("purchasingEntity", g)                                       # write_customers yok: müşteri açılmaz
        self.assertEqual(self.m.sayi("ToptanMusteri"), 0)
        self.assertEqual(g["lineItems"][:2], [{"variantId": gid("ProductVariant", 1001), "quantity": 10},
                                              {"variantId": gid("ProductVariant", 1002), "quantity": 24}])
        self.assertEqual((g["lineItems"][2]["title"], g["lineItems"][2]["quantity"]), ("Eski Bardak (ESK1)", 3))
        self.assertEqual(g["lineItems"][2]["originalUnitPriceWithCurrency"], {"amount": "0.00", "currencyCode": "TRY"})
        self.assertEqual(g["tags"], ["Dijital Katalog", "Sipariş Talebi", "Girişsiz talep", "talep-" + UUID, "E-posta doğrulanmadı"])
        self.assertEqual(g["email"], "satin.alma@yenikafe.example")
        self.assertEqual(g["shippingAddress"], {"address1": "Moda Cd. 1, Kat 2", "address2": "Kadıköy", "city": "İstanbul",
                                                "countryCode": "TR", "zip": "34710", "company": "Yeni Kafe",
                                                "firstName": "Can", "lastName": "Yeni", "phone": "+905321112233"})
        self.assertEqual(g["billingAddress"], g["shippingAddress"])
        self.assertEqual((g["phone"], g["localizedFields"]), ("+905321112233", [{"key": "TAX_CREDENTIAL_TR", "value": "1234567890"}]))
        for parca in ("Firma: Yeni Kafe", "Yetkili: Can Yeni", "satin.alma@yenikafe.example (DOĞRULANMADI", "Telefon: +905321112233",
                      "Vergi no: 1234567890", "Vergi dairesi: Kadıköy", "İlçe / İl: Kadıköy / İstanbul", "Sabah teslim",
                      "- 3 × Eski Bardak (ESK1)", "Talep kodu: " + UUID, "toptan katalog uygulanmadı"):
            self.assertIn(parca, g["note"], parca)
        govde = json.dumps(h.json())
        for yasak in ("tutar", "toplam", "fiyat", "118"):                             # yanıtta fiyat yok
            self.assertNotIn(yasak, govde)
        # aynı talep kodu: ikinci taslak oluşmaz (süreç içi kayıt, sonra Shopify'daki etiket)
        h = t.post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["ad"]), (200, "#D1001"))
        siparis._kayitlar.clear()
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["ad"]), (200, "#D1001"))
        self.assertEqual(len(self.m.taslaklar), 1)
        # başka e-posta aynı talep kodunu kullanamaz
        h = Tarayici().post("talep", dict(self.IYI, eposta="baska@ornek.test"))
        self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"))
        siparis._kayitlar.clear()
        h = Tarayici().post("talep", dict(self.IYI, eposta="baska@ornek.test"))
        self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"))
        self.assertEqual(len(self.m.taslaklar), 1)

    def test_oturum_gerekmez_ve_degismez(self):
        """Toptan oturumu olan da bu ucu kullanabilir; oturum okunmaz, taslak yine şirketsizdir."""
        t = Tarayici()
        t.post("eposta", {"eposta": "toptan@ornek.test"})
        h = t.post("talep", self.IYI)
        self.assertEqual(h.durum, 201)
        self.assertNotIn("purchasingEntity", self.m.taslaklar[0]["girdi"])
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "toptan")

    def test_yalniz_eslenmemis_satirlar(self):
        h = Tarayici().post("talep", dict(self.IYI, kalemler=[]))
        self.assertEqual(h.durum, 201)
        self.assertEqual([li.get("title") for li in self.m.taslaklar[0]["girdi"]["lineItems"]], ["Eski Bardak (ESK1)"])

    def test_dogrulama(self):
        t = Tarayici()
        for degisen, alan in (({"eposta": ""}, "eposta"), ({"eposta": "yok"}, "eposta"), ({"eposta": None}, "eposta"),
                              ({"firma": ""}, "firma"), ({"vergi_no": "12"}, "vergi_no"), ({"telefon": "12"}, "telefon"),
                              ({"il": ""}, "il"), ({"adres": ""}, "adres"), ({"ad": "a\x07"}, "ad"),
                              ({"liste": [{}] * 51}, "liste")):
            h = t.post("talep", dict(self.IYI, **degisen))
            self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"), degisen)
            self.assertIn(alan, h.json()["alanlar"], degisen)
        for degisen in ({"kalemler": [], "liste": []}, {"kalemler": None, "liste": None},
                        {"kalemler": [{"v": "1001", "adet": 0}]}, {"kalemler": [{"v": "abc", "adet": 1}]},
                        {"kalemler": [{"v": "1001", "adet": 1}] * 2}, {"kalemler": [{"v": str(2000 + i), "adet": 1} for i in range(51)]},
                        {"talep": "x"}, {"web": "http://spam.example"}):
            h = t.post("talep", dict(self.IYI, **degisen))
            self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"), degisen)
        self.assertEqual(self.m.sayi("ToptanTaslak"), 0)

    def test_adres_reddedilirse_yalin_girdi(self):
        self.m.adres_reddi = True
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["ad"]), (201, "#D1001"))
        g = self.m.taslaklar[0]["girdi"]
        self.assertTrue("shippingAddress" not in g and "billingAddress" not in g and "email" not in g)
        self.assertIn("Firma: Yeni Kafe", g["note"])
        self.assertEqual(self.m.sayi("ToptanTaslak"), 3)

    def test_telefon_reddedilirse_telefonsuz_girdi(self):
        self.m.telefon_reddi = True
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["ad"]), (201, "#D1001"))
        g = self.m.taslaklar[0]["girdi"]
        self.assertTrue("phone" not in g and "localizedFields" not in g and "phone" not in g["shippingAddress"])
        self.assertEqual((g["email"], g["shippingAddress"]["company"]), ("satin.alma@yenikafe.example", "Yeni Kafe"))
        self.assertIn("Telefon: +905321112233", g["note"])
        self.assertEqual(self.m.sayi("ToptanTaslak"), 2)

    # --- müşteri kaydı (sahip: "otomatik şekilde yeni müşteri olarak eklenebilirdi ... telefon telefona isim isime")
    def _yetkili(self):
        self.m.yetkiler.add("write_customers")
        self.arka._yetki = None

    def test_yeni_musteri_acilir(self):
        self._yetkili()
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()), (201, {"durum": "olustu", "ad": "#D1001", "talep": UUID}))
        adres = {"address1": "Moda Cd. 1, Kat 2", "address2": "Kadıköy", "city": "İstanbul", "countryCode": "TR", "zip": "34710",
                 "company": "Yeni Kafe", "firstName": "Can", "lastName": "Yeni", "phone": "+905321112233"}
        m = self.m.musteri_kayitlari[0]
        self.assertEqual({k: m[k] for k in ("firstName", "lastName", "email", "phone", "addresses", "tags")},
                         {"firstName": "Can", "lastName": "Yeni", "email": "satin.alma@yenikafe.example", "phone": "+905321112233",
                          "addresses": [adres], "tags": ["Dijital Katalog", "Girişsiz talep", "E-posta doğrulanmadı"]})
        for parca in ("Firma: Yeni Kafe", "Vergi no: 1234567890", "Vergi dairesi: Kadıköy", "İşletme türü: Kafe", "E-posta doğrulanmadı"):
            self.assertIn(parca, m["note"], parca)
        g = self.m.taslaklar[0]["girdi"]
        self.assertEqual(g["purchasingEntity"], {"customerId": gid("Customer", 501)})      # şirket yok: toptan katalog uygulanmaz
        self.assertEqual((g["email"], g["shippingAddress"]), ("satin.alma@yenikafe.example", adres))
        for parca in ("Firma: Yeni Kafe", "Vergi no: 1234567890", "Müşteri kaydı: yeni açıldı", "Sabah teslim", "Talep kodu: " + UUID):
            self.assertIn(parca, g["note"], parca)
        for parca in ("Yetkili:", "Telefon:", "Adres:", "Posta kodu:", "İlçe / İl:"):      # alanlarda duran bilgi notta yinelenmez
            self.assertNotIn(parca, g["note"], parca)
        # aynı e-postayla ikinci talep: ikinci müşteri açılmaz, var olan kayda bağlanır
        h = Tarayici().post("talep", dict(self.IYI, talep=UUID[:-1] + "1", ad="Başka"))
        self.assertEqual(h.durum, 201)
        self.assertEqual(len(self.m.musteri_kayitlari), 1)
        g = self.m.taslaklar[1]["girdi"]
        self.assertEqual(g["purchasingEntity"], {"customerId": gid("Customer", 501)})
        self.assertIn("Yetkili: Başka Yeni", g["note"])

    def test_kayitli_eposta_var_olan_musteriye_baglanir(self):
        """Kayıtlı müşterinin kartı değiştirilmez; yanıt yeni müşteriyle aynıdır (e-posta kayıtlı mı belli olmaz)."""
        for yetkili in (False, True):
            if yetkili:
                self._yetkili()
            h = Tarayici().post("talep", dict(self.IYI, eposta="Toptan@ornek.test", talep=UUID[:-1] + str(int(yetkili))))
            self.assertEqual((h.durum, sorted(h.json())), (201, ["ad", "durum", "talep"]))
            g = self.m.taslaklar[-1]["girdi"]
            self.assertEqual(g["purchasingEntity"], {"customerId": gid("Customer", 101)})
            self.assertNotIn("purchasingCompany", g["purchasingEntity"])
            for parca in ("Yetkili: Can Yeni", "Telefon: +905321112233", "kayıtlı müşteriye bağlandı", "DEĞİŞTİRİLMEDİ"):
                self.assertIn(parca, g["note"], parca)
        self.assertEqual(self.m.sayi("ToptanMusteri"), 0)

    def test_musteri_telefonu_reddedilirse(self):
        self._yetkili()
        self.m.musteri_telefon_reddi = True
        self.assertEqual(Tarayici().post("talep", self.IYI).durum, 201)
        m = self.m.musteri_kayitlari[0]                                               # telefonsuz, adres kartta
        self.assertTrue("phone" not in m and "phone" not in m["addresses"][0])
        self.assertEqual((m["firstName"], m["email"], m["addresses"][0]["company"]), ("Can", "satin.alma@yenikafe.example", "Yeni Kafe"))
        g = self.m.taslaklar[0]["girdi"]
        self.assertEqual(g["purchasingEntity"], {"customerId": gid("Customer", 501)})
        self.assertEqual(g["shippingAddress"]["phone"], "+905321112233")              # taslağın adresinde telefon durur
        for parca in ("Telefon: +905321112233", "Adres: Moda Cd. 1, Kat 2", "TELEFON karta yazılamadı"):
            self.assertIn(parca, g["note"], parca)
        self.m.musteri_adres_reddi = True                                             # adres de reddedilirse: yalnız ad + e-posta
        self.assertEqual(Tarayici().post("talep", dict(self.IYI, talep=UUID[:-1] + "3", eposta="iki@yenikafe.example")).durum, 201)
        m = self.m.musteri_kayitlari[1]
        self.assertTrue("phone" not in m and "addresses" not in m)
        self.assertIn("yalnız ad ve e-posta", self.m.taslaklar[1]["girdi"]["note"])

    def test_telefon_ulke_kodu(self):
        """Sahip: "ülke kodu bilgisini de ekle ki tam geçsin müşteriye". Numara her yere +<ülke kodu><numara> olarak gider."""
        self._yetkili()
        t = Tarayici()
        for i, (tel, ulke, tam) in enumerate((("532 111 22 33", "90", "+905321112233"), ("0532 111 22 33", "90", "+905321112233"),
                                              ("(0212) 555-00-00", "90", "+902125550000"), ("0151 23456789", "49", "+4915123456789"),
                                              ("+971 50 123 4567", "90", "+971501234567"), ("0090 532 111 22 33", "", "+905321112233"),
                                              ("0532 111 22 33", None, "+905321112233"))):       # None: ülke kodu göndermeyen eski sayfa
            koruma.sinir = koruma.Sinirlayici()
            govde = dict(self.IYI, talep=UUID[:-1] + str(i), eposta="m%d@yenikafe.example" % i, telefon=tel)
            if ulke is not None:
                govde["telefon_ulke"] = ulke
            self.assertEqual(t.post("talep", govde).durum, 201, tel)
            m, g = self.m.musteri_kayitlari[-1], self.m.taslaklar[-1]["girdi"]
            self.assertEqual((m["phone"], m["addresses"][0]["phone"], g["phone"], g["shippingAddress"]["phone"]), (tam,) * 4, tel)
        for tel, ulke in (("532 111 22", "90"), ("1112223344", "90"), ("5321112233", ""), ("532 111 22 33", "abc"),
                          ("532 111 22 33", 90), ("12345", "49")):
            h = t.post("talep", dict(self.IYI, telefon=tel, telefon_ulke=ulke))
            self.assertEqual((h.durum, h.json()["kod"]), (400, "gecersiz"), (tel, ulke))
            self.assertIn("telefon", h.json()["alanlar"], (tel, ulke))

    def test_arama_gecikirse_eposta_tekildir(self):
        self._yetkili()
        self.m.arama_bos = True                                                       # arama dizini müşteriyi henüz göstermiyor
        self.assertEqual(Tarayici().post("talep", dict(self.IYI, eposta="toptan@ornek.test")).durum, 201)
        self.assertEqual(self.m.musteri_kayitlari, [])
        self.assertEqual(self.m.taslaklar[0]["girdi"]["purchasingEntity"], {"customerId": gid("Customer", 101)})

    def test_musteri_acilamazsa_siparis_yine_duser(self):
        self._yetkili()
        self.m.musteri_belirsiz = True
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual(h.durum, 201)
        g = self.m.taslaklar[0]["girdi"]
        self.assertNotIn("purchasingEntity", g)
        self.assertIn("Yetkili: Can Yeni", g["note"])
        self.m.musteri_belirsiz = False
        self.m.yetkiler.discard("read_customers")                                     # müşteri okunamıyorsa da düşer
        self.arka._yetki = None
        self.assertEqual(Tarayici().post("talep", dict(self.IYI, talep=UUID[:-1] + "2")).durum, 201)
        self.assertEqual((self.m.sayi("ToptanMusteri"), len(self.m.musteri_kayitlari)), (2, 1))   # e-posta tekil: ikincisi açılmaz

    def test_shopify_reddederse(self):
        self.m.varyant_reddi = True
        t = Tarayici()
        h = t.post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["kod"]), (422, "reddedildi"))
        self.assertEqual(self.m.taslaklar, [])
        self.m.varyant_reddi = False                                                  # kesin ret: aynı kodla yeniden gönderilebilir
        self.assertEqual(t.post("talep", self.IYI).durum, 201)

    def test_sonucu_belirsiz_yazma(self):
        self.m.yazma_belirsiz = "olustu"
        t = Tarayici()
        h = t.post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["kod"]), (409, "sonuc_belirsiz"))
        self.m.yazma_belirsiz = None
        h = t.post("talep", self.IYI)                                                 # yeniden oluşturulmaz, sorulur
        self.assertEqual((h.durum, h.json()["ad"]), (200, "#D1001"))
        self.assertEqual(len(self.m.taslaklar), 1)

    def test_belirsiz_yazma_bir_kez_yinelenir(self):
        asil, an = siparis._simdi, [1000.0]
        siparis._simdi = lambda: an[0]
        try:
            t = Tarayici()
            self.m.yazma_belirsiz = "olusmadi"
            h = t.post("talep", self.IYI)
            self.assertEqual((h.durum, h.json()["kod"], h.json()["talep"], h.json()["bekle"]), (409, "sonuc_belirsiz", UUID, 75))
            self.assertIn(UUID, h.json()["ileti"])
            self.m.yazma_belirsiz = None
            an[0] += 30                                                             # erken: yalnız sorulur
            h = t.post("talep", self.IYI)
            self.assertEqual((h.durum, h.json()["bekle"], self.m.sayi("ToptanTaslak")), (409, 45, 1))
            an[0] += 50
            self.m.hatalar["ToptanTaslakBul"] = ShopifyHatasi("rate_limited")      # arama okunamadı: "yok" sayılmaz
            h = t.post("talep", self.IYI)
            self.assertEqual((h.durum, h.json()["bekle"], self.m.sayi("ToptanTaslak")), (409, 10, 1))
            self.m.hatalar.clear()
            h = t.post("talep", self.IYI)
            self.assertEqual((h.durum, h.json()["ad"]), (201, "#D1001"))
            self.assertEqual(t.post("talep", self.IYI).json()["ad"], "#D1001")
            self.assertEqual((len(self.m.taslaklar), self.m.sayi("ToptanTaslak")), (1, 2))
        finally:
            siparis._simdi = asil

    def test_ikinci_yazma_da_belirsizse_durur(self):
        asil, an = siparis._simdi, [1000.0]
        siparis._simdi = lambda: an[0]
        try:
            t = Tarayici()
            self.m.yazma_belirsiz = "olusmadi"
            t.post("talep", self.IYI)
            an[0] += 80
            self.m.yazma_belirsiz, self.m.varyant_reddi = None, True               # kesin ret ikinci hakkı harcamaz
            self.assertEqual(t.post("talep", self.IYI).durum, 422)
            self.m.yazma_belirsiz, self.m.varyant_reddi = "olusmadi", False
            h = t.post("talep", self.IYI)
            self.assertEqual((h.durum, h.json()["kod"], "bekle" in h.json()), (409, "sonuc_belirsiz", False))
            self.assertIn(UUID, h.json()["ileti"])
            n = self.m.sayi("ToptanTaslak")
            self.m.yazma_belirsiz = None
            an[0] += 5000
            koruma.sinir = koruma.Sinirlayici()
            self.assertEqual(t.post("talep", self.IYI).durum, 409)                 # artık yalnız sorulur
            self.assertEqual((self.m.sayi("ToptanTaslak"), len(self.m.taslaklar)), (n, 0))
        finally:
            siparis._simdi = asil

    def test_yineleme_denetimi_okunamazsa_gonderilmez(self):
        self._yetkili()
        self.m.hatalar["ToptanTaslakBul"] = ShopifyHatasi("shopify_unavailable")
        h = Tarayici().post("talep", self.IYI)
        self.assertEqual((h.durum, h.json()["kod"], h.json()["bekle"]), (503, "shopify_yok", 10))
        self.assertEqual((self.m.taslaklar, self.m.musteri_kayitlari, siparis._kayitlar), ([], [], {}))

    def test_fren(self):
        """Son bir saatte çok girişsiz talep: yeni müşteri açılmaz, sipariş yine düşer; kayıtlı müşteri yine bağlanır."""
        self._yetkili()
        etiket = {"id": "x", "name": "#E", "tags": [misafir.ETIKET], "customAttributes": [], "girdi": {}}
        eski, yeni = (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - s)) for s in (7200, 60))
        self.m.taslaklar = [dict(etiket, createdAt=eski)] * 50 + [dict(etiket, createdAt=yeni)] * (misafir.FREN_SAYISI - 1)
        self.assertEqual(Tarayici().post("talep", self.IYI).durum, 201)             # eşiğin altında: müşteri açılır
        self.assertEqual(len(self.m.musteri_kayitlari), 1)
        h = Tarayici().post("talep", dict(self.IYI, talep=UUID[:-1] + "1", eposta="iki@yenikafe.example"))
        self.assertEqual((h.durum, sorted(h.json())), (201, ["ad", "durum", "talep"]))
        g = self.m.taslaklar[-1]["girdi"]
        self.assertEqual(len(self.m.musteri_kayitlari), 1)
        for alan in ("email", "phone", "shippingAddress", "billingAddress", "purchasingEntity"):
            self.assertNotIn(alan, g)                                                # Shopify e-postadan kendisi müşteri açmasın
        for parca in ("AÇILMADI", "iki@yenikafe.example", "+905321112233", "Moda Cd. 1", "Firma: Yeni Kafe", "1234567890"):
            self.assertIn(parca, g["note"], parca)
        self.assertEqual(Tarayici().post("talep", dict(self.IYI, talep=UUID[:-1] + "2", eposta="toptan@ornek.test")).durum, 201)
        self.assertEqual(self.m.taslaklar[-1]["girdi"]["purchasingEntity"], {"customerId": gid("Customer", 101)})
        self.m.hatalar["ToptanSonTaslaklar"] = ShopifyHatasi("query_failed")         # sayılamadı: olağan akış
        self.assertEqual(Tarayici().post("talep", dict(self.IYI, talep=UUID[:-1] + "3", eposta="uc@yenikafe.example")).durum, 201)
        self.assertEqual(len(self.m.musteri_kayitlari), 2)

    def test_sure_azaldiysa_musteri_adimi_atlanir(self):
        self._yetkili()
        asil = magaza.kalan
        magaza.kalan = lambda: 12.0 - getattr(magaza._istek, "pay", 0.0)
        try:
            h = Tarayici().post("talep", self.IYI)
        finally:
            magaza.kalan = asil
        self.assertEqual((h.durum, self.m.musteri_kayitlari, self.m.sayi("ToptanTaslak")), (201, [], 1))
        self.assertIn("Yetkili: Can Yeni", self.m.taslaklar[0]["girdi"]["note"])

    def test_sinir(self):
        t = Tarayici()
        for i in range(5):
            talep = UUID[:-1] + str(i)
            self.assertEqual(t.post("talep", dict(self.IYI, talep=talep)).durum, 201, i)
        h = t.post("talep", dict(self.IYI, talep=UUID[:-1] + "9"))
        self.assertEqual((h.durum, h.json()["kod"]), (429, "cok_istek"))
        self.assertTrue(h.baslik("Retry-After"))
        self.assertEqual(len(self.m.taslaklar), 5)

    def test_koken_ve_yontem(self):
        self.assertEqual(Tarayici().istek("POST", "/api/toptan?i=talep", self.IYI, koken=False).durum, 403)
        self.assertEqual(Tarayici().get("/api/toptan?i=talep").durum, 405)

    def test_yerel_deneme_arkasi(self):
        deneme.etkinlestir(tempfile.mktemp(suffix=".json"))
        T.arka = self._asil[0]
        try:
            h = Tarayici().post("talep", self.IYI)
            self.assertEqual(h.durum, 201)
            mk, k = deneme.etkin_arka().kayitlar()[-2:]
            self.assertEqual((mk["tur"], mk["musteri_eposta"]), ("Müşteri kaydı (yeni müşteri)", "satin.alma@yenikafe.example"))
            self.assertIn("telefon: +905321112233", mk["alici"])
            self.assertEqual(k["ad"], "#D1001")
            self.assertIn("müşteri " + mk["musteri_no"], k["alici"])
            self.assertIn("şirketsiz (girişsiz talep)", k["alici"])
            self.assertIn("Girişsiz talep", k["etiketler"])
            self.assertEqual([s["ad"] for s in k["satirlar"]][-1], "Eski Bardak (ESK1)")
        finally:
            deneme.kapat()


class EpostaGiris(Taban):
    """Doğrulamasız giriş (sahibin kararı): POST i=eposta. Kural: e-postanın şirketine etkin katalog atanmışsa fiyat açılır."""
    KIP = "eposta"

    def test_shopify_kipinde_kapali(self):
        T.GIRIS_KIPI = "shopify"
        self.assertEqual(self.gir("toptan@ornek.test")[1].durum, 503)

    def gir(self, eposta, t=None):
        t = t or Tarayici()
        return t, t.post("eposta", {"eposta": eposta})

    def test_shopify_uclari_kapali(self):
        for yol in ("/api/toptan?i=giris&don=/", "/api/toptan?i=donus", "/toptan/donus?code=k&state=s"):
            h = Tarayici().get(yol)
            self.assertEqual((h.durum, h.json()["kod"], h.baslik("Location")), (404, "bilinmeyen", None), yol)

    def test_yetki_okunamazsa_son_saglam_okuma(self):
        asil, an = self.arka.simdi, [5000.0]
        self.arka.simdi = lambda: an[0]
        try:
            hazir = lambda: Tarayici().get("/api/toptan?i=ben").json()["hazir"]
            self.assertTrue(hazir())
            self.m.hatalar["ToptanYetki"] = ShopifyHatasi("rate_limited")
            an[0] += magaza.YETKI_OMRU + 1
            self.assertTrue(hazir())                                                # tek hata girişi kapatmaz
            n = self.m.sayi("ToptanYetki")
            an[0] += magaza.YETKI_HATA_OMRU - 1
            self.assertTrue(hazir())
            self.assertEqual(self.m.sayi("ToptanYetki"), n)
            an[0] += 2                                                              # 60 sn sonra yeniden sorulur
            self.assertTrue(hazir())
            self.assertEqual(self.m.sayi("ToptanYetki"), n + 1)
            an[0] += magaza.YETKI_SON_IYI_OMRU
            self.assertFalse(hazir())                                               # 1 saatten eski bilgiye güvenilmez
            self.m.hatalar.clear()
            an[0] += magaza.YETKI_HATA_OMRU + 1
            self.assertTrue(hazir())
            self.m.yetkiler.discard("read_customers")                               # başarılı okumada eksilen yetki hemen geçer
            an[0] += magaza.YETKI_OMRU + 1
            self.assertFalse(hazir())
        finally:
            self.arka.simdi = asil

    def test_kip_ve_hazir(self):
        t = Tarayici()
        self.assertEqual(t.get("/api/toptan?i=ben").json(), {"hazir": True, "giris": False, "kip": "eposta", "talep": True})
        self.m.yetkiler.discard("read_customers")
        self.arka._yetki = None
        self.assertEqual(Tarayici().get("/api/toptan?i=ben").json()["hazir"], False)
        self.assertEqual(self.gir("toptan@ornek.test")[1].durum, 503)

    def test_katalogu_olan_eposta(self):
        t, h = self.gir("  Toptan@Ornek.TEST ")
        self.assertEqual((h.durum, h.json()), (200, {"giris": True, "durum": "toptan"}))
        self.assertEqual(t.cerez.get(oturum.ISARET), "1")
        b = t.get("/api/toptan?i=ben").json()
        self.assertEqual((b["durum"], b["eposta"], b["firma"], b["ad"], b["dogrulanmamis"]),
                         ("toptan", "toptan@ornek.test", "Toptan A.Ş.", "", True))      # kişinin adı dönmez
        self.assertEqual(t.post("fiyat", {"v": ["1001"]}).json()["f"]["1001"]["k"], 12550)
        self.assertNotIn("eposta", "".join(str(c) for c in self.m.cagrilar if c[0] == "ToptanKonum"))

    def test_katalogu_olmayan_ve_bilinmeyen(self):
        t, h = self.gir("bekliyor@ornek.test")
        self.assertEqual(h.json()["durum"], "bekliyor")
        self.assertEqual(t.post("fiyat", {"v": ["1001"]}).durum, 403)
        self.assertNotIn(oturum.ISARET, {k for k, v in t.cerez.items() if v})
        t, h = self.gir("yeni@ornek.test")                                           # müşteri var, şirketi yok
        self.assertEqual(h.json()["durum"], "tanimsiz")
        t, h = self.gir("kimse@ornek.test")                                          # aynı alan adı, başka adres: müşteri yok
        self.assertEqual(h.json()["durum"], "tanimsiz")
        self.assertEqual(oturum.coz(t.cerez[oturum.OTURUM], "oturum")["c"], "")
        self.assertEqual(t.post("fiyat", {"v": ["1001"]}).durum, 403)

    def test_gecersiz_eposta(self):
        for e in ("", "x", "a@b", "a b@c.de", 'a"b@c.de', None, 5, "a@b.c" + "d" * 300):
            t, h = self.gir(e)
            self.assertEqual(h.durum, 400, e)
            self.assertNotIn(oturum.OTURUM, t.cerez)
        self.assertEqual(self.m.sayi("ToptanMusteriEposta"), 0)

    def test_yeniden_denetim_epostayla(self):
        t, _ = self.gir("bekliyor@ornek.test")
        self.m.konumlar["402"]["katalog"] = True                                    # sahip katalogu atadı
        ortak.konum_onbellegi.temizle()
        v = oturum.coz(t.cerez[oturum.OTURUM], "oturum")
        v["s"] -= oturum.BEKLEYEN_ARALIGI + 1
        t.cerez[oturum.OTURUM] = oturum.imzala(v, "oturum")
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "toptan")
        self.m.musteriler["102"]["kisiler"] = []                                    # sahip müşteriyi şirketten çıkardı
        v = oturum.coz(t.cerez[oturum.OTURUM], "oturum")
        v["s"] -= oturum.DENETIM_ARALIGI + 1
        t.cerez[oturum.OTURUM] = oturum.imzala(v, "oturum")
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "tanimsiz")
        self.assertEqual(self.m.sayi("ToptanMusteriKisileri"), 0)                   # denetim e-postadan yapılır

    def test_taslak_dogrulanmadi_etiketi(self):
        t, _ = self.gir("toptan@ornek.test")
        h = t.post("siparis", {"talep": UUID, "kalemler": [{"v": "1001", "adet": 10, "k": 11800}]})
        self.assertEqual(h.durum, 201)
        g = self.m.taslaklar[0]["girdi"]
        self.assertEqual(g["tags"], ["Dijital Katalog", "Sipariş Talebi", "talep-" + UUID, "E-posta doğrulanmadı"])
        self.assertIn("DOĞRULANMADI", g["note"])
        self.assertEqual(g["purchasingEntity"]["purchasingCompany"]["companyContactId"], gid("CompanyContact", 201))

    def test_basvuru_musterisiz_eposta(self):
        self.m.yetkiler.add("write_companies")
        t, _ = self.gir("kimse@ornek.test")
        h = t.post("basvuru", Basvuru.IYI)
        self.assertEqual((h.durum, h.json()), (201, {"durum": "alindi"}))
        g = self.m.sirket_kayitlari[0]["girdi"]
        self.assertEqual(g["companyContact"], {"email": "kimse@ornek.test", "firstName": "Can", "lastName": "Yeni",
                                               "phone": "+905321112233"})
        self.assertIn("DOĞRULANMADI", g["company"]["note"])
        self.assertEqual(self.m.sayi("ToptanKisiAta"), 0)
        self.assertEqual(t.get("/api/toptan?i=ben").json()["durum"], "bekliyor")

    def test_basvuru_musterili_eposta(self):
        self.m.yetkiler.add("write_companies")
        t, _ = self.gir("yeni@ornek.test")
        self.assertEqual(t.post("basvuru", Basvuru.IYI).durum, 201)
        self.assertNotIn("companyContact", self.m.sirket_kayitlari[0]["girdi"])
        self.assertEqual(self.m.atamalar, [(self.m.sirket_kayitlari[0]["id"], gid("Customer", 103))])


if __name__ == "__main__":
    unittest.main(verbosity=2)
