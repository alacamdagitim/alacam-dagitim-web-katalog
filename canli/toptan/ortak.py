"""Arka uçtan bağımsız hizmet mantığı: durum (toptan / bekliyor / tanimsiz), fiyat biçimi, satır seçenekleri, önbellek.

Arka uç arayüzü (magaza.ShopifyArka ve deneme.DenemeArka aynı yöntemleri verir; testler sahte bir Istemci ile sınar):
  deneme                         bool
  yetkiler() -> set              uygulamanın Shopify yetkileri (süreç içi birkaç dakika önbellekli; hata -> boş küme)
  hazir() -> bool                giriş kurulmuş mu ('customer_read_customers' yetkisi var mı); hata -> False
  kdv_dahil() -> bool|None       shop.taxesIncluded
  giris_adresi(donus, state, meydan, nonce, eposta) -> url
  musteri(kod, dogrulayici, donus, koken) -> {id, eposta, ad, kisiler:[{id, sirket_id, sirket, konumlar:[{id, ad}]}]}
  kisiler(musteri_id, kisi_id) -> aynı 'kisiler' listesi | None (bilinemiyor)
  konum(konum_id) -> {id, ad, sirket_id, sirket, katalog:{id, ad, para, yayin}|None} | None
  fiyatlar(konum, [v]) -> {v: ham|None}       ham = {k, e, min, art, mak, kd, satista, ad, sku, para}
  urun(konum, v) -> {secenekler:[ad], varyantlar:[{v, sku, baslik, degerler:[...], fiyat: ham|None}]} | None
  hesapla(girdi) -> {kalemler:[{v, adet, k, tutar}], ara, kdv, toplam, uyari:[...]}
  taslak_bul(etiket, talep, musteri_id) -> {ad}|None
  taslak_olustur(girdi) -> {ad}       Belirsiz: sonuç bilinmiyor; ShopifyHatasi: kesin olarak oluşmadı
  basvuru_var(eposta) -> bool;  basvuru_kaydet(b) -> "sirket"|"taslak"
"""
import hashlib
import re
import threading
import time
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from canli.urunler import QTY_RE, fold


class Belirsiz(Exception):
    """Değiştirme isteği gönderildi ama sonucu bilinmiyor: yeniden denenmez."""


# ------------------------------------------------------------------------------------------------
# Para
# ------------------------------------------------------------------------------------------------
def kurus(tutar):
    """Shopify Decimal metni ("1250.5") -> kuruş (125050); yarım kuruş yukarı yuvarlanır. Geçersizse None."""
    if isinstance(tutar, (int, float)) and not isinstance(tutar, bool):
        tutar = repr(tutar)
    if not isinstance(tutar, str) or not re.fullmatch(r"\d{1,15}(\.\d{1,10})?", tutar.strip()):
        return None
    try:
        return int((Decimal(tutar.strip()) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except InvalidOperation:
        return None


def tutar_metni(k):
    return "%d.%02d" % (k // 100, k % 100)


def bicim(ham):
    """Arka uç fiyatı -> sözleşmedeki {k, e, min, art, mak, kd} (null: katalogda yok)."""
    if not ham:
        return None
    return {"k": ham["k"], "e": ham.get("e"), "min": ham.get("min") or 1, "art": ham.get("art") or 1,
            "mak": ham.get("mak"), "kd": [list(x) for x in ham.get("kd") or []]}


def birim_fiyat(ham, adet):
    """Miktar kademeleri uygulanmış birim fiyat (adet ve üstü için kademe fiyatı)."""
    k = ham["k"]
    for esik, fiyat in sorted(ham.get("kd") or []):
        if esik <= adet:
            k = fiyat
    return k


def kural_uygun(ham, adet):
    mn, art, mak = ham.get("min") or 1, ham.get("art") or 1, ham.get("mak")
    return adet >= mn and (adet - mn) % art == 0 and (mak is None or adet <= mak)


def kural_metni(ham):
    mn, art, mak = ham.get("min") or 1, ham.get("art") or 1, ham.get("mak")
    s = "en az %d" % mn
    if art > 1:
        s += ", %d'er artışla" % art
    if mak:
        s += ", en çok %d" % mak
    return s


# ------------------------------------------------------------------------------------------------
# Süreç içi kısa önbellek (fiyatlar konum başına; hiçbir yere yazılmaz)
# ------------------------------------------------------------------------------------------------
class Onbellek:
    def __init__(self, omur, en_cok=20_000, simdi=time.monotonic):
        self.omur, self.en_cok, self.simdi = omur, en_cok, simdi
        self._d = {}
        self._kilit = threading.Lock()

    def al(self, anahtar, yok=None):
        with self._kilit:
            x = self._d.get(anahtar)
            if x is None or self.simdi() - x[0] > self.omur:
                return yok
            return x[1]

    def koy(self, anahtar, deger):
        with self._kilit:
            if len(self._d) >= self.en_cok:
                self._d.clear()
            self._d[anahtar] = (self.simdi(), deger)

    def temizle(self):
        with self._kilit:
            self._d.clear()


FIYAT_OMRU = 180
KONUM_OMRU = 300
fiyat_onbellegi = Onbellek(FIYAT_OMRU)
konum_onbellegi = Onbellek(KONUM_OMRU, en_cok=2000)
_YOK = object()


def konum_al(arka, konum_id, taze=False):
    if not taze:
        k = konum_onbellegi.al((id(arka), konum_id), _YOK)
        if k is not _YOK:
            return k
    k = arka.konum(konum_id)
    konum_onbellegi.koy((id(arka), konum_id), k)
    return k


def fiyatlar(arka, konum, ids, taze=False):
    """-> {v: ham|None}; önbellekte olmayanlar arka uçtan okunur (taze=True: hepsi yeniden)."""
    out, eksik = {}, []
    for v in ids:
        x = _YOK if taze else fiyat_onbellegi.al((id(arka), konum["id"], v), _YOK)
        if x is _YOK:
            eksik.append(v)
        else:
            out[v] = x
    if eksik:
        yeni = arka.fiyatlar(konum, eksik)
        for v in eksik:
            out[v] = yeni.get(v)
            fiyat_onbellegi.koy((id(arka), konum["id"], v), out[v])
    return out


# ------------------------------------------------------------------------------------------------
# Durum
# ------------------------------------------------------------------------------------------------
def eposta_ozeti(eposta):
    """Başvuru etiketi için e-postanın kısa özeti (Shopify'da etiket olarak görünür; e-postanın kendisi notta)."""
    return hashlib.sha256(("alacam-basvuru:" + eposta.strip().lower()).encode("utf-8")).hexdigest()[:20]


def toptan_konumlari(arka, kisiler, en_cok=10, taze=False):
    """Katalogu (ACTIVE; fiyat listesi şart değil) olan konumlar, sırayla. İleride müşteriye seçtirmek için hepsi üretilir."""
    bakilan = 0
    for kisi in kisiler or []:
        for kon in kisi.get("konumlar") or []:
            if bakilan >= en_cok:
                return
            bakilan += 1
            k = konum_al(arka, kon["id"], taze)
            if k and k.get("katalog"):
                yield kisi, k


def durum_coz(arka, kisiler, eposta, taze=False):
    """-> {durum, firma?, sirket_id?, kisi_id?, konum_id?, konum?, para?}. Birden çok konumda ilk katalogu olan seçilir
    (taze: konum katalogları önbelleğe bakılmadan okunur)."""
    for kisi, k in toptan_konumlari(arka, kisiler, taze=taze):
        return {"durum": "toptan", "firma": kisi.get("sirket") or k.get("sirket"), "sirket_id": kisi.get("sirket_id")
                or k.get("sirket_id"), "kisi_id": kisi["id"], "konum_id": k["id"], "konum": k.get("ad"),
                "para": k["katalog"].get("para") or "TRY"}
    if kisiler:
        kisi = kisiler[0]
        kon = (kisi.get("konumlar") or [{}])[0]
        return {"durum": "bekliyor", "firma": kisi.get("sirket"), "sirket_id": kisi.get("sirket_id"),
                "kisi_id": kisi["id"], "konum_id": kon.get("id"), "konum": kon.get("ad")}
    try:
        if arka.basvuru_var(eposta):
            return {"durum": "bekliyor"}
    except Exception:  # noqa: BLE001 — okunamazsa başvuru formu gösterilir; başvuru yine tek kayıt kuralına uyar
        pass
    return {"durum": "tanimsiz"}


# ------------------------------------------------------------------------------------------------
# Satır seçenekleri (?i=urun): canli/urunler.py satır kuralının aynısı (Adet / Miktar / Paket Seçimi satır üretmez)
# ------------------------------------------------------------------------------------------------
def _nitelik(degerler, q):
    return tuple(str(x) for i, x in enumerate(degerler or []) if i != q and x not in (None, "", "Default Title"))


def satir_secenekleri(urun, v):
    """Ürünün varyantlarından istenen varyantın satırına ait olanlar: satırın kendi varyantı ilk, sonra miktar dışı
    seçenek değerleri aynı olanlar (katalogda olmayan diğer varyantlar atlanır). Varyant üründe yoksa None."""
    vs = urun.get("varyantlar") or []
    istenen = next((x for x in vs if x["v"] == v), None)
    if istenen is None:
        return None
    q = next((i for i, ad in enumerate(urun.get("secenekler") or []) if QTY_RE.match(fold(ad))), -1)
    anahtar = _nitelik(istenen.get("degerler"), q)
    grup = [istenen] + [x for x in vs if x is not istenen and x.get("fiyat")
                        and _nitelik(x.get("degerler"), q) == anahtar]
    out = []
    for x in grup:
        deg = x.get("degerler") or []
        ad = deg[q] if 0 <= q < len(deg) and deg[q] else x.get("baslik")
        if not ad or ad == "Default Title":
            ad = "Standart"
        d = {"v": x["v"], "ad": str(ad), "sku": x.get("sku")}
        d.update(bicim(x.get("fiyat")) or {"k": None, "e": None, "min": None, "art": None, "mak": None, "kd": []})
        out.append(d)
    return out
