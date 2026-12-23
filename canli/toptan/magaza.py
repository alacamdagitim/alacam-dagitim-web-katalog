"""Shopify arka ucu: toptan girişin BÜTÜN Admin GraphQL belgeleri bu dosyanın başındadır (ilk gerçek çalıştırmadan sonra
tek yerden düzeltilebilsin diye). canli/shopify.Istemci kullanılır, o dosya değiştirilmez.

Alan adları Shopify belgelerinden (API 2026-10) alınmıştır; "DENENMEDİ" işaretli her belge gerçek mağazada sınanmalıdır.
Yetkiler: bugün var olanlar read_products, read_publications, read_companies, read_draft_orders, write_draft_orders;
girişin açılması için customer_read_customers (+ customer_read_companies), şirketle başvuru için
write_companies (yoksa başvuru taslak sipariş olarak kaydedilir), yeniden denetimde müşteri okuması için read_customers,
girişsiz sipariş talebinden yeni müşteri kaydı için write_customers (yoksa taslak müşterisiz düşer).
"""
import contextlib
import sys
import re
import threading
import time

from canli import shopify
from canli.shopify import ShopifyHatasi
from canli.toptan import kimlik
from canli.toptan.ortak import Belirsiz, eposta_ozeti, kurus

SURE = 24.0               # bir HTTP isteğinde Shopify'a ayrılan TOPLAM süre: bütün çağrılar aynı son tarihi paylaşır (işlev 30 sn)
YAZMA_PAYI = 8.0          # bundan az süre kaldıysa değiştirme isteği hiç gönderilmez (kesin hata: hiçbir şey oluşmadı)
HESAP_PAYI = 3.0          # draftOrderCalculate hiçbir şey oluşturmaz: daha az süre yeter
YETKI_OMRU, YETKI_HATA_OMRU = 300, 60
YETKI_SON_IYI_OMRU = 3600  # yetkiler okunamazsa son sağlam okuma en çok bu kadar kullanılır
FIYAT_PARCASI = 40        # nodes(ids:) başına varyant: kademeler (first: 10) ile maliyet ~15/varyant, sınır 1000

# ======================================================================================================================
# GraphQL belgeleri (Admin API 2026-10) — DENENMEDİ işaretliler gerçek mağazada doğrulanmalı
# ======================================================================================================================
YETKI = "query ToptanYetki { shop { taxesIncluded } currentAppInstallation { accessScopes { handle } } }"

# Katalog kuralı (sahip, 6 Aralık 2026: "bu e-posta adresine B2B toptan kataloğu atanmış mı; atandıysa izin ver"): konuma atanmış
# ACTIVE bir katalog yeter. Fiyat listesi ŞART DEĞİLDİR (fiyat ayarı olmayan katalogda priceList null gelir; gerçek mağazada
# görüldü: fiyat listesi şartı kataloglu şirketi "bekliyor" gösteriyordu). İki yoldan bakılır: konumun kendi listesi, orada
# yoksa mağazanın katalog araması (company_location_id; pazar üzerinden bağlanan kataloglar için).
_KATALOG_ALANLARI = "__typename id title status priceList { id currency } publication { id }"
KONUM = """query ToptanKonum($id: ID!) {
  companyLocation(id: $id) {
    id name company { id name }
    catalogs(first: 10) { nodes { %s } }
  }
}""" % _KATALOG_ALANLARI
KONUM_KATALOG_ARA = """query ToptanKonumKatalogAra($q: String!) {
  catalogs(first: 10, query: $q) { nodes { %s } }
}""" % _KATALOG_ALANLARI

# Gerçek mağazada çalıştı (6 Aralık 2026): contextualPricing alt alanları (quantityRule, quantityPriceBreaks). Katalog yayını varsa ürünün o yayında
# olup olmadığı da sorulur (contextualPricing katalogda olmayan varyantta da taban fiyatı verebilir).
_FIYAT_ALANLARI = """contextualPricing(context: {companyLocationId: $loc}) {
        price { amount currencyCode } compareAtPrice { amount currencyCode }
        quantityRule { minimum maximum increment }
        quantityPriceBreaks(first: 10) { nodes { minimumQuantity price { amount currencyCode } } }
      }"""
FIYAT = """query ToptanFiyat($ids: [ID!]!, $loc: ID!%(pub_deg)s) {
  nodes(ids: $ids) {
    ... on ProductVariant {
      id sku title availableForSale
      product { id handle title status%(pub)s }
      %(fiyat)s
    }
  }
}"""
URUN = """query ToptanUrun($id: ID!, $loc: ID!%(pub_deg)s) {
  node(id: $id) {
    ... on ProductVariant {
      id
      product {
        id handle title status%(pub)s
        options { name }
        variants(first: 50) { nodes {
          id sku title availableForSale selectedOptions { name value }
          %(fiyat)s
        } }
      }
    }
  }
}"""
_PUB_DEG, _PUB = ", $pub: ID!", " publishedOnPublication(publicationId: $pub)"

# Gerçek mağazada çalıştı (6 Aralık 2026): Customer.companyContactProfiles (read_customers gerekir); CompanyContact yolu DENENMEDİ
_KISI_ALANLARI = """id company { id name locations(first: 20) { nodes { id name } } }
      roleAssignments(first: 20) { nodes { companyLocation { id name } } }"""
MUSTERI_KISILERI = """query ToptanMusteriKisileri($id: ID!) {
  customer(id: $id) { id companyContactProfiles { %s } }
}""" % _KISI_ALANLARI
# Doğrulamasız giriş (sahibin kararı, 6 Aralık 2026): e-postanın Shopify müşterisi ve şirket kişileri. email aranan alanı
# parçalanır (tokenized): tam eşleşme için tırnaklı sorulur, dönen adres ayrıca birebir karşılaştırılır.
MUSTERI_EPOSTA = """query ToptanMusteriEposta($q: String!) {
  customers(first: 5, query: $q) { nodes { id defaultEmailAddress { emailAddress } companyContactProfiles { %s } } }
}""" % _KISI_ALANLARI
KISI = """query ToptanKisi($id: ID!) {
  companyContact(id: $id) { customer { id } %s }
}""" % _KISI_ALANLARI

# draftOrders(query: "tag:…") — eski uygulamada çalışıyordu
TASLAK_BUL = """query ToptanTaslakBul($q: String!) {
  draftOrders(first: 2, query: $q) { nodes { id name tags customAttributes { key value } } }
}"""
# DENENMEDİ: girişsiz taleplerde fren (misafir.py): son bir saatin etiketli taslakları, en yenisi önce
SON_TASLAKLAR = """query ToptanSonTaslaklar($q: String!, $n: Int!) {
  draftOrders(first: $n, query: $q, sortKey: ID, reverse: true) { nodes { id createdAt tags } }
}"""
# DENENMEDİ: purchasingEntity.purchasingCompany ile Shopify katalog fiyatını ve ödeme koşullarını kendisi uygular
# (fiyat üzerine yazılmaz).
TASLAK_OLUSTUR = """mutation ToptanTaslak($input: DraftOrderInput!) {
  draftOrderCreate(input: $input) { draftOrder { id name } userErrors { field message } }
}"""
# Gerçek mağazada çalıştı (6 Aralık 2026): draftOrderCalculate, purchasingCompany ile katalog fiyatını Shopify uygular
HESAPLA = """mutation ToptanHesapla($input: DraftOrderInput!) {
  draftOrderCalculate(input: $input) {
    calculatedDraftOrder {
      lineItems {
        quantity variant { id }
        approximateDiscountedUnitPriceSet { presentmentMoney { amount currencyCode } }
        discountedTotalSet { presentmentMoney { amount currencyCode } }
      }
      subtotalPriceSet { presentmentMoney { amount currencyCode } }
      totalTaxSet { presentmentMoney { amount currencyCode } }
      totalPriceSet { presentmentMoney { amount currencyCode } }
      warnings { message }
    }
    userErrors { field message }
  }
}"""
# DENENMEDİ: companyCreate (write_companies), companies(query: "external_id:…"), companyAssignCustomerAsContact.
# Not: CompanyLocationInput.taxRegistrationId yeni sürümlerde taxSettings { taxRegistrationId } olabilir.
SIRKET_BUL = """query ToptanSirketBul($q: String!) {
  companies(first: 1, query: $q) { nodes { id name contacts(first: 5) { nodes { id customer { id } } } } }
}"""
SIRKET_OLUSTUR = """mutation ToptanSirket($input: CompanyCreateInput!) {
  companyCreate(input: $input) { company { id name } userErrors { field message code } }
}"""
KISI_ATA = """mutation ToptanKisiAta($companyId: ID!, $customerId: ID!) {
  companyAssignCustomerAsContact(companyId: $companyId, customerId: $customerId) {
    companyContact { id } userErrors { field message }
  }
}"""
# Girişsiz sipariş talebinden müşteri kaydı (sahip, 7 Aralık 2026: "otomatik şekilde yeni müşteri olarak eklenebilirdi ...
# telefon telefona isim isime"). DENENMEDİ: customerCreate (write_customers gerekir; CustomerInput.addresses 2026-10'da
# "deprecated" işaretli ama var), customerByIdentifier (read_customers; arama dizini gecikmesinden etkilenmez).
MUSTERI_OLUSTUR = """mutation ToptanMusteri($input: CustomerInput!) {
  customerCreate(input: $input) { customer { id } userErrors { field message } }
}"""
MUSTERI_KIMLIK = """query ToptanMusteriKimlik($e: String!) {
  customerByIdentifier(identifier: {emailAddress: $e}) { id }
}"""
# ======================================================================================================================


# ------------------------------------------------------------------------------------------------
# İstek süresi: http.isle her isteğin başında istek_basladi() der; o istekte kurulan her Istemci aynı son tarihi alır.
# ------------------------------------------------------------------------------------------------
_saat = time.monotonic
_istek = threading.local()


def istek_basladi(sure=SURE):
    _istek.son, _istek.pay = _saat() + sure, 0.0


def istek_bitti():
    _istek.son, _istek.pay = None, 0.0


def son_tarih():
    son = getattr(_istek, "son", None)
    return (_saat() + SURE if son is None else son) - getattr(_istek, "pay", 0.0)


def kalan():
    """Bu istekte Shopify için kalan süre (sn)."""
    return son_tarih() - _saat()


@contextlib.contextmanager
def pay_birak(sn):
    """İçindeki çağrılar son `sn` saniyeyi kullanamaz: ardından gelecek asıl yazmaya (taslak sipariş) kalır."""
    onceki = getattr(_istek, "pay", 0.0)
    _istek.pay = onceki + sn
    try:
        yield
    finally:
        _istek.pay = onceki


def gid(tur, no):
    return "gid://shopify/%s/%s" % (tur, no)


def kisa(g):
    s = str(g or "").rsplit("/", 1)[-1]
    return s if re.fullmatch(r"[1-9]\d{0,19}", s) else None


def _para(p):
    """{amount, currencyCode} ya da {presentmentMoney:{…}} -> (kuruş, para) | (None, None)."""
    if isinstance(p, dict) and isinstance(p.get("presentmentMoney"), dict):
        p = p["presentmentMoney"]
    if not isinstance(p, dict):
        return None, None
    return kurus(p.get("amount")), p.get("currencyCode")


def _tam(x, en_az=1):
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= en_az else None


def ham_fiyat(n, urun=None, yayin=False):
    """ProductVariant düğümü -> {k, e, min, art, mak, kd, satista, ad, sku, para} | None (katalogda yok)."""
    if not isinstance(n, dict) or not kisa(n.get("id")):
        return None
    urun = urun if urun is not None else (n.get("product") or {})
    if (urun.get("status") or "").upper() != "ACTIVE":
        return None
    if yayin and urun.get("publishedOnPublication") is not True:
        return None
    cp = n.get("contextualPricing")
    if not isinstance(cp, dict):
        return None
    k, para = _para(cp.get("price"))
    if k is None:
        return None
    e, epara = _para(cp.get("compareAtPrice"))
    if e is None or epara != para or e <= k:
        e = None
    kural = cp.get("quantityRule") or {}
    mn, art, mak = _tam(kural.get("minimum")) or 1, _tam(kural.get("increment")) or 1, _tam(kural.get("maximum"))
    if mak is not None and mak < mn:
        mak = None
    kd = {}
    for b in ((cp.get("quantityPriceBreaks") or {}).get("nodes") or []):
        if not isinstance(b, dict):
            continue
        esik, (bk, bp) = _tam(b.get("minimumQuantity")), _para(b.get("price"))
        if esik and bk is not None and bp == para:
            kd[esik] = bk
    baslik = n.get("title")
    ad = str(urun.get("title") or "") + ((" · " + baslik) if baslik and baslik != "Default Title" else "")
    return {"k": k, "e": e, "min": mn, "art": art, "mak": mak, "kd": sorted([a, b] for a, b in kd.items()),
            "satista": n.get("availableForSale") is True, "ad": ad[:200], "sku": n.get("sku") or None,
            "para": para or "TRY"}


def _kisiler_coz(profiller):
    out = []
    for p in profiller or []:
        if not isinstance(p, dict) or not kisa(p.get("id")):
            continue
        sirket = p.get("company") or {}
        rol = [((r or {}).get("companyLocation") or {}) for r in ((p.get("roleAssignments") or {}).get("nodes") or [])]
        konumlar = [l for l in rol if kisa(l.get("id"))] or \
            [l for l in ((sirket.get("locations") or {}).get("nodes") or []) if isinstance(l, dict) and kisa(l.get("id"))]
        out.append({"id": kisa(p["id"]), "sirket_id": kisa(sirket.get("id")), "sirket": str(sirket.get("name") or "")[:160],
                    "konumlar": [{"id": kisa(l["id"]), "ad": str(l.get("name") or "")[:120]} for l in konumlar[:20]]})
    return out


def belirsiz_mi(e):
    """Değiştirme isteği sırasında gelen hata: gönderildikten sonra mı (sonuç bilinmiyor) yoksa kesin başarısız mı?
    Istemci.sorgu: ağ hatası / zaman aşımı / 5xx -> shopify_unavailable; 200 ama gövde okunamadı -> query_failed
    'HTTP 200'. THROTTLED, 401 yenileme, ACCESS_DENIED ve GraphQL hataları değişikliği çalıştırmaz (kesin)."""
    if e.kod == "shopify_unavailable":
        return True
    return e.kod == "query_failed" and (e.shopify_iletisi in (None, "HTTP 200"))


def _katalog_sec(dugumler):
    """Katalog düğümleri -> seçilen {id, ad, para, yayin} | None. ACTIVE olan ilk katalog; fiyat listesi olan öne alınır."""
    etkin = [c for c in dugumler or [] if c.get("status") == "ACTIVE" and kisa(c.get("id"))]
    etkin.sort(key=lambda c: 0 if isinstance(c.get("priceList"), dict) else 1)
    for c in etkin:
        return {"id": kisa(c.get("id")), "ad": c.get("title"), "para": (c.get("priceList") or {}).get("currency") or "TRY",
                "yayin": (c.get("publication") or {}).get("id")}
    return None


def _katalog_gunlugu(dogrudan, aranan, secilen):
    """Tanı satırı (kişisel bilgi, ad, kimlik yok): Shopify'ın konum için döndürdüğü katalogların türü, durumu, fiyat listesi
    ve yayını var mı; hangi yoldan seçildi."""
    def bicim(x):
        if not isinstance(x, list):
            return str(x)
        return "[" + ",".join("%s/%s/fl%s/yy%s" % (str(c.get("__typename") or "?")[:24], str(c.get("status") or "?")[:10],
                                                  "+" if c.get("priceList") else "-", "+" if c.get("publication") else "-")
                              for c in x[:10]) + "]"
    try:
        sys.stderr.write("toptan: konum_katalog dogrudan=%s arama=%s secilen=%s\n" % (
            bicim(dogrudan), "bakilmadi" if aranan is None else bicim(aranan), "var" if secilen else "yok"))
    except Exception:  # noqa: BLE001
        pass


class ShopifyArka:
    deneme = False

    def __init__(self, cfg=None, istemci_yap=None, simdi=time.monotonic):
        self.cfg = cfg or shopify.ayarlar()
        self._istemci_yap = istemci_yap or (lambda: shopify.Istemci(self.cfg, son_tarih=son_tarih()))
        self.simdi = simdi
        self._belirtec = None
        self._yetki = None             # (zaman, ömür, küme, kdv_dahil)
        self._yetki_iyi = None         # son başarılı okuma: (zaman, küme, kdv_dahil)
        self._kilit = threading.Lock()

    # --- taşıyıcı
    def _ist(self):
        ist = self._istemci_yap()
        with self._kilit:
            if self._belirtec and hasattr(ist, "_token"):
                ist._token = self._belirtec     # belirteç süreç içinde yeniden kullanılır (Istemci süresine uyar)
        return ist

    def _sakla(self, ist):
        tok = getattr(ist, "_token", None)
        if tok:
            with self._kilit:
                self._belirtec = tok

    def _sor(self, belge, degiskenler=None, tahmini=10):
        ist = self._ist()
        try:
            return ist.sorgu(belge, degiskenler or {}, tahmini=tahmini)
        finally:
            self._sakla(ist)

    def _yaz(self, belge, degiskenler, tahmini=10, pay=YAZMA_PAYI):
        """Değiştirme: belirteç önceden alınır (hatası kesindir); süre azaldıysa istek hiç gönderilmez (timeout: kesin,
        hiçbir şey oluşmadı); gönderimden sonraki belirsizlik Belirsiz olur."""
        ist = self._ist()
        try:
            if hasattr(ist, "token"):
                ist.token()
            if kalan() < pay:
                raise ShopifyHatasi("timeout", "Shopify için ayrılan süre azaldı; istek gönderilmedi.")
            try:
                return ist.sorgu(belge, degiskenler, tahmini=tahmini, yazma=True)
            except ShopifyHatasi as e:
                if belirsiz_mi(e):
                    raise Belirsiz(e.kod) from None
                raise
        finally:
            self._sakla(ist)

    # --- yetkiler ve hazırlık
    def _yetki_oku(self):
        with self._kilit:
            y = self._yetki
        if y and self.simdi() - y[0] < y[1]:
            return y
        try:
            d = self._sor(YETKI, tahmini=3)
            kume = frozenset(h for h in ((s or {}).get("handle") for s in
                                         ((d.get("currentAppInstallation") or {}).get("accessScopes") or [])) if h)
            kdv = (d.get("shop") or {}).get("taxesIncluded")
            y = (self.simdi(), YETKI_OMRU, kume, kdv if isinstance(kdv, bool) else None)
            with self._kilit:
                self._yetki_iyi = (y[0], y[2], y[3])
        except Exception:  # noqa: BLE001 — okunamadı: son sağlam okuma (en çok 1 saat) geçerli kalır, yoksa giriş kapalı;
            with self._kilit:             # iki durumda da kısa süre sonra yeniden sorulur
                iyi = self._yetki_iyi
            if iyi and self.simdi() - iyi[0] < YETKI_SON_IYI_OMRU:
                y = (self.simdi(), YETKI_HATA_OMRU, iyi[1], iyi[2])
            else:
                y = (self.simdi(), YETKI_HATA_OMRU, frozenset(), None)
        with self._kilit:
            self._yetki = y
        return y

    def yetkiler(self):
        return self._yetki_oku()[2]

    def hazir(self):
        return "customer_read_customers" in self.yetkiler()

    def hazir_eposta(self):
        """Doğrulamasız (yalnız e-posta) giriş için gereken okuma yetkileri."""
        return {"read_customers", "read_companies"} <= self.yetkiler()

    def kdv_dahil(self):
        return self._yetki_oku()[3]

    # --- giriş (Customer Account API)
    def giris_adresi(self, donus, state, meydan, nonce, eposta=None):
        k = kimlik.kesif(self.cfg["shop"])
        return kimlik.yetki_adresi(k, self.cfg["client_id"], donus, state, meydan, nonce, eposta)

    def musteri(self, kod, dogrulayici, donus, koken):
        k = kimlik.kesif(self.cfg["shop"])
        tok = kimlik.kod_degistir(k, self.cfg["client_id"], donus, kod, dogrulayici, koken)
        try:
            return kimlik.musteri(k, tok)
        finally:
            del tok                    # Shopify erişim belirteci girişten sonra atılır

    def musteri_eposta(self, eposta):
        """Doğrulamasız giriş: e-postanın Shopify müşterisi -> {id, eposta, ad, kisiler} | None (o e-postayla müşteri yok).
        Ad okunmaz (e-postayı yazan kişinin o müşteri olduğu doğrulanmadı)."""
        d = self._sor(MUSTERI_EPOSTA, {"q": 'email:"%s"' % eposta.replace("\\", "").replace('"', "")}, tahmini=60)
        for c in ((d.get("customers") or {}).get("nodes") or []):
            if not isinstance(c, dict) or not kisa(c.get("id")):
                continue
            if str((c.get("defaultEmailAddress") or {}).get("emailAddress") or "").strip().lower() == eposta:
                return {"id": kisa(c["id"]), "eposta": eposta, "ad": "",
                        "kisiler": _kisiler_coz(c.get("companyContactProfiles"))}
        return None

    def musteri_olustur(self, girdi):
        """Girişsiz sipariş talebi: yeni müşteri kaydı -> müşteri no. Shopify kabul etmezse ShopifyHatasi
        (musteri_reddedildi; .alanlar = Shopify'ın gösterdiği alan adları). Gönderim sonrası belirsizlik Belirsiz olur."""
        r = (self._yaz(MUSTERI_OLUSTUR, {"input": girdi}) or {}).get("customerCreate") or {}
        no = kisa((r.get("customer") or {}).get("id"))
        if r.get("userErrors") or not no:
            hatalar = [x for x in r.get("userErrors") or [] if isinstance(x, dict)]
            e = ShopifyHatasi("musteri_reddedildi", "Shopify müşteri kaydını kabul etmedi.", [x.get("message") for x in hatalar])
            e.alanlar = [str(a).lower() for x in hatalar for a in (x.get("field") or [])]
            raise e
        return no

    def musteri_kimlik(self, eposta):
        """E-postanın müşteri numarası | None (customerByIdentifier: birebir eşleşme, yeni açılan kaydı da görür)."""
        d = self._sor(MUSTERI_KIMLIK, {"e": eposta}, tahmini=5)
        return kisa((d.get("customerByIdentifier") or {}).get("id"))

    # --- şirket kişisi ve konum
    def kisiler(self, musteri_id, kisi_id=None):
        """Admin API ile yeniden denetim. read_customers yoksa yalnız oturumdaki kişi denetlenir; o da yoksa None."""
        try:
            d = self._sor(MUSTERI_KISILERI, {"id": gid("Customer", musteri_id)}, tahmini=30)
            c = d.get("customer")
            if c is None:
                return []
            return _kisiler_coz(c.get("companyContactProfiles"))
        except ShopifyHatasi as e:
            if e.kod != "access_denied":
                raise
        if not kisi_id:
            return None
        d = self._sor(KISI, {"id": gid("CompanyContact", kisi_id)}, tahmini=30)
        k = d.get("companyContact")
        if not isinstance(k, dict) or kisa((k.get("customer") or {}).get("id")) != str(musteri_id):
            return []                  # kişi silinmiş ya da başka müşteriye geçmiş
        return _kisiler_coz([k])

    def konum(self, konum_id):
        d = self._sor(KONUM, {"id": gid("CompanyLocation", konum_id)}, tahmini=10)
        l = d.get("companyLocation")
        if not isinstance(l, dict) or not kisa(l.get("id")):
            return None
        dogrudan = [c for c in ((l.get("catalogs") or {}).get("nodes") or []) if isinstance(c, dict)]
        katalog, aranan = _katalog_sec(dogrudan), None
        if katalog is None:
            try:
                d2 = self._sor(KONUM_KATALOG_ARA, {"q": "company_location_id:%s" % kisa(l["id"])}, tahmini=10)
                aranan = [c for c in ((d2.get("catalogs") or {}).get("nodes") or []) if isinstance(c, dict)]
                katalog = _katalog_sec(aranan)
            except ShopifyHatasi as e:
                aranan = "hata:" + str(e.kod)
        _katalog_gunlugu(dogrudan, aranan, katalog)
        sirket = l.get("company") or {}
        return {"id": kisa(l["id"]), "ad": str(l.get("name") or "")[:120], "sirket_id": kisa(sirket.get("id")),
                "sirket": str(sirket.get("name") or "")[:160], "katalog": katalog}

    # --- fiyat
    def _belge(self, sablon, konum):
        yayin = (konum.get("katalog") or {}).get("yayin")
        return sablon % {"pub_deg": _PUB_DEG if yayin else "", "pub": _PUB if yayin else "", "fiyat": _FIYAT_ALANLARI}, yayin

    def fiyatlar(self, konum, ids):
        belge, yayin = self._belge(FIYAT, konum)
        out = {}
        for i in range(0, len(ids), FIYAT_PARCASI):
            parca = ids[i:i + FIYAT_PARCASI]
            deg = {"ids": [gid("ProductVariant", v) for v in parca], "loc": gid("CompanyLocation", konum["id"])}
            if yayin:
                deg["pub"] = yayin
            d = self._sor(belge, deg, tahmini=15 * len(parca))
            for n in d.get("nodes") or []:
                v = kisa((n or {}).get("id"))
                if v in parca:
                    out[v] = ham_fiyat(n, yayin=bool(yayin))
        return {v: out.get(v) for v in ids}

    def urun(self, konum, v):
        belge, yayin = self._belge(URUN, konum)
        deg = {"id": gid("ProductVariant", v), "loc": gid("CompanyLocation", konum["id"])}
        if yayin:
            deg["pub"] = yayin
        d = self._sor(belge, deg, tahmini=800)
        n = d.get("node")
        if not isinstance(n, dict) or not isinstance(n.get("product"), dict):
            return None
        p = n["product"]
        adlar = [str((o or {}).get("name") or "") for o in p.get("options") or []]
        vs = []
        for x in ((p.get("variants") or {}).get("nodes") or []):
            if not isinstance(x, dict) or not kisa(x.get("id")):
                continue
            by = {(s or {}).get("name"): (s or {}).get("value") for s in x.get("selectedOptions") or []}
            vs.append({"v": kisa(x["id"]), "sku": x.get("sku") or None, "baslik": x.get("title"),
                       "degerler": [by.get(a) for a in adlar], "fiyat": ham_fiyat(x, urun=p, yayin=bool(yayin))})
        return {"secenekler": adlar, "varyantlar": vs}

    # --- taslak sipariş
    def taslak_bul(self, etiket, talep=None, musteri_id=None):
        d = self._sor(TASLAK_BUL, {"q": "tag:%s" % etiket}, tahmini=10)
        for n in ((d.get("draftOrders") or {}).get("nodes") or []):
            if not isinstance(n, dict) or etiket not in (n.get("tags") or []):
                continue
            oz = {(a or {}).get("key"): (a or {}).get("value") for a in n.get("customAttributes") or []}
            if talep and oz.get("talep_kodu") != talep:
                continue
            return {"ad": n.get("name"), "sahip": musteri_id is None or oz.get("musteri") == str(musteri_id)}
        return None

    def son_taslaklar(self, etiket, sure_sn, en_cok):
        """Son `sure_sn` saniyede açılmış, bu etiketi taşıyan taslak sayısı (en çok `en_cok` sayılır)."""
        esik = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - sure_sn))
        d = self._sor(SON_TASLAKLAR, {"n": en_cok, "q": 'tag:"%s" created_at:>=\'%s\'' % (etiket, esik)}, tahmini=10)
        return sum(1 for n in ((d.get("draftOrders") or {}).get("nodes") or [])
                   if isinstance(n, dict) and etiket in (n.get("tags") or []) and str(n.get("createdAt") or "") >= esik)

    def taslak_olustur(self, girdi):
        d = self._yaz(TASLAK_OLUSTUR, {"input": girdi})
        r = d.get("draftOrderCreate") or {}
        if r.get("userErrors"):
            raise ShopifyHatasi("taslak_reddedildi", "Shopify taslak siparişi kabul etmedi.",
                                [(e or {}).get("message") for e in r["userErrors"]])
        t = r.get("draftOrder") or {}
        if not t.get("name"):
            raise Belirsiz("yanit_eksik")
        return {"ad": t["name"]}

    def hesapla(self, girdi):
        try:
            d = self._yaz(HESAPLA, {"input": girdi}, pay=HESAP_PAYI)
        except Belirsiz:
            raise ShopifyHatasi("shopify_unavailable", "Shopify hesaplaması alınamadı.") from None
        r = d.get("draftOrderCalculate") or {}
        if r.get("userErrors"):
            raise ShopifyHatasi("hesap_reddedildi", "Shopify tutarları hesaplayamadı.",
                                [(e or {}).get("message") for e in r["userErrors"]])
        c = r.get("calculatedDraftOrder")
        if not isinstance(c, dict):
            raise ShopifyHatasi("query_failed", "Shopify hesaplaması okunamadı.")
        kalemler = []
        for li in c.get("lineItems") or []:
            if not isinstance(li, dict):
                continue
            kalemler.append({"v": kisa((li.get("variant") or {}).get("id")), "adet": li.get("quantity"),
                             "k": _para(li.get("approximateDiscountedUnitPriceSet"))[0],
                             "tutar": _para(li.get("discountedTotalSet"))[0]})
        return {"kalemler": kalemler, "ara": _para(c.get("subtotalPriceSet"))[0],
                "kdv": _para(c.get("totalTaxSet"))[0], "toplam": _para(c.get("totalPriceSet"))[0],
                "uyari": [shopify.temizle((w or {}).get("message")) for w in c.get("warnings") or []
                          if (w or {}).get("message")]}

    # --- başvuru
    def basvuru_var(self, eposta):
        return self.taslak_bul("basvuru-e-%s" % eposta_ozeti(eposta)) is not None

    def basvuru_kaydet(self, b):
        """b: basvuru.kayit() çıktısı. write_companies varsa şirket (katalogsuz: sahibin katalog ataması onaydır),
        yoksa ya da şirket kesin olarak oluşturulamazsa taslak sipariş. Belirsiz yukarı iletilir."""
        y = self.yetkiler()
        if "write_companies" in y or "write_customers" in y:
            try:
                if self._sirket_basvurusu(b):
                    return "sirket"
            except ShopifyHatasi:
                pass
        self._taslak_basvurusu(b)
        return "taslak"

    def _sirket_basvurusu(self, b):
        """-> True: şirket var ve müşteri kişisi; False: şirket oluştu ama kişi atanamadı (taslak da yazılır)."""
        dis = "basvuru-%s" % b["talep"]
        d = self._sor(SIRKET_BUL, {"q": "external_id:%s" % dis}, tahmini=10)
        var = next(iter((d.get("companies") or {}).get("nodes") or []), None)
        if isinstance(var, dict) and kisa(var.get("id")):
            sirket_id = kisa(var["id"])
            if not b["musteri_id"] or any(kisa(((c or {}).get("customer") or {}).get("id")) == str(b["musteri_id"])
                                          for c in ((var.get("contacts") or {}).get("nodes") or [])):
                return True
        else:
            # Müşteri Shopify'da varsa şirket kişisiz oluşturulur, müşteri sonra kişi olarak atanır. Müşteri yoksa
            # (doğrulamasız girişte yeni e-posta) şirket, kişisiyle birlikte oluşturulur (girdide companyContact).
            r = (self._yaz(SIRKET_OLUSTUR, {"input": b["sirket_girdisi"]}) or {}).get("companyCreate") or {}
            if r.get("userErrors") or not kisa((r.get("company") or {}).get("id")):
                raise ShopifyHatasi("sirket_reddedildi", "Shopify şirketi kabul etmedi.",
                                    [(e or {}).get("message") for e in r.get("userErrors") or []])
            sirket_id = kisa(r["company"]["id"])
        if not b["musteri_id"]:
            return True
        try:
            r = (self._yaz(KISI_ATA, {"companyId": gid("Company", sirket_id),
                                      "customerId": gid("Customer", b["musteri_id"])}) or {})
        except ShopifyHatasi:
            return False
        r = r.get("companyAssignCustomerAsContact") or {}
        return not r.get("userErrors") and bool(r.get("companyContact"))

    def _taslak_basvurusu(self, b):
        d = self._yaz(TASLAK_OLUSTUR, {"input": b["taslak_girdisi"]})
        r = d.get("draftOrderCreate") or {}
        if r.get("userErrors") or not (r.get("draftOrder") or {}).get("name"):
            raise ShopifyHatasi("taslak_reddedildi", "Shopify başvuruyu kabul etmedi.",
                                [(e or {}).get("message") for e in r.get("userErrors") or []])
