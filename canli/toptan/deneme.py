"""Yerel deneme arka ucu: Shopify ayarı yokken scripts/yerel_sunucu.py bunu açar. Vercel'de AÇILAMAZ (VERCEL değişkeni).

Hizmet mantığı (oturum, durum, fiyat biçimi, 409 denetimleri, başvuru) gerçek arka uçla aynıdır; yalnız Shopify'ın yerine
burası cevap verir:
  - giriş: Shopify yerine yerel örnek giriş sayfası (?i=deneme-giris) -> aynı /toptan/donus ve oturum kodu
  - fiyatlar varyant kimliğinden türetilir (gerçek değildir; ?i=ben "deneme": true); bazı varyantlarda kademe, miktar kuralı
    (satırın koli içiyle), üstü çizili fiyat, tükenmiş ve katalogda olmayan (null) varyant vardır
  - ?i=urun seçenekleri veri/yedek/urunler.json satırlarından kurulur; koli içi olan satıra uydurma bir koli varyantı
    eklenir (kimliği satır kimliği + "9")
  - taslak siparişler ve başvurular sistem geçici klasöründeki bir JSON dosyasına yazılır; ?i=deneme-kutu listeler
"""
import hashlib
import html
import json
import os
import re
import secrets
import tempfile
import threading
import time
import urllib.parse
from pathlib import Path

from canli.toptan import oturum
from canli.toptan.ortak import birim_fiyat, eposta_ozeti

ROOT = Path(__file__).resolve().parent.parent.parent
YEDEK = ROOT / "veri" / "yedek" / "urunler.json"

HESAPLAR = {
    "toptan@ornek.test": {"id": "910000000001", "ad": "Ayşe Toptancı", "kisiler": [
        {"id": "920000000001", "sirket_id": "930000000001", "sirket": "Örnek Toptan Gıda Ltd. Şti.",
         "konumlar": [{"id": "940000000001", "ad": "Merkez Depo"}]}]},
    "bekliyor@ornek.test": {"id": "910000000002", "ad": "Mehmet Bekler", "kisiler": [
        {"id": "920000000002", "sirket_id": "930000000002", "sirket": "Örnek Kafe (onay bekliyor)",
         "konumlar": [{"id": "940000000002", "ad": "Kadıköy Şube"}]}]},
    "yeni@ornek.test": {"id": "910000000003", "ad": "Zeynep Yeni", "kisiler": []},
}
KATALOGLU_KONUM = "940000000001"
KDV_ORANI = 0.20

_etkin = None


def etkinlestir(dosya=None):
    """Yerel sunucu açılışında çağrılır. Vercel'de reddeder. İmza anahtarı her açılışta yeniden üretilir."""
    global _etkin
    if os.environ.get("VERCEL"):
        raise RuntimeError("Yerel deneme arka ucu Vercel'de açılamaz.")
    _etkin = DenemeArka(dosya)
    oturum.yerel_anahtar_koy(secrets.token_bytes(32))
    return _etkin


def kapat():
    global _etkin
    _etkin = None
    oturum.yerel_anahtar_koy(None)


def etkin_arka():
    if _etkin is not None and os.environ.get("VERCEL"):
        return None                   # ikinci güvence: Vercel'de hiçbir koşulda yanıt vermez
    return _etkin


def _kisa(g):
    return str(g or "").rsplit("/", 1)[-1]


def _h(s):
    return int(hashlib.sha256(("alacam-deneme:" + s).encode()).hexdigest()[:12], 16)


class DenemeArka:
    deneme = True

    def __init__(self, dosya=None):
        self.dosya = Path(dosya or os.path.join(tempfile.gettempdir(), "alacam-toptan-deneme.json"))
        self._dizin = None
        self._kilit = threading.Lock()

    # --- yerel katalog dizini
    def dizin(self):
        if self._dizin is None:
            try:
                urunler = json.loads(YEDEK.read_text(encoding="utf-8"))["urunler"]
            except Exception:  # noqa: BLE001
                urunler = []
            d = {}
            for p in urunler:
                for r in p.get("rows") or []:
                    rid = str(r.get("id") or "")
                    if not re.fullmatch(r"[1-9]\d{0,18}", rid):
                        continue
                    d[rid] = (p, r, False)
                    if r.get("caseSize"):
                        d[rid + "9"] = (p, r, True)
            self._dizin = d
        return self._dizin

    # --- kayıt dosyası
    def _oku(self):
        try:
            d = json.loads(self.dosya.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) and isinstance(d.get("kayitlar"), list) else {"kayitlar": []}
        except Exception:  # noqa: BLE001
            return {"kayitlar": []}

    def _ekle(self, kayit, ad=None):
        with self._kilit:
            d = self._oku()
            kayit["ad"] = ad or "#D%d" % (1001 + sum(1 for k in d["kayitlar"] if str(k.get("ad", "")).startswith("#D")))
            kayit["zaman"] = time.strftime("%Y-%m-%d %H:%M:%S")
            d["kayitlar"].append(kayit)
            self.dosya.parent.mkdir(parents=True, exist_ok=True)
            gecici = self.dosya.with_suffix(".tmp")
            gecici.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(gecici, self.dosya)
        return kayit

    def kayitlar(self):
        with self._kilit:
            return self._oku()["kayitlar"]

    # --- arayüz
    def yetkiler(self):
        return frozenset({"customer_read_customers", "read_customers", "write_customers", "read_products", "read_companies",
                          "write_draft_orders"})

    def hazir(self):
        return True

    def hazir_eposta(self):
        return True

    def musteri_eposta(self, eposta):
        """Yalnız e-postayla giriş: hazır hesaplar müşteridir; başka e-posta Shopify'da yok sayılır (None)."""
        eposta = (eposta or "").strip().lower()
        if eposta in HESAPLAR:
            return dict(self._hesap(eposta), ad="")
        no = self.musteri_kimlik(eposta)                    # girişsiz sipariş talebiyle açılmış müşteri kaydı
        return {"id": no, "eposta": eposta, "ad": "", "kisiler": []} if no else None

    def musteri_kimlik(self, eposta):
        if eposta in HESAPLAR:
            return HESAPLAR[eposta]["id"]
        for k in self.kayitlar():
            if k.get("musteri_eposta") == eposta:
                return k["musteri_no"]
        return None

    def musteri_olustur(self, girdi):
        """Girişsiz sipariş talebinden yeni müşteri kaydı (gerçekte customerCreate)."""
        no = str(970000000000 + _h(girdi["email"]) % 10_000_000)
        ad = (girdi.get("addresses") or [{}])[0]
        self._ekle({"tur": "Müşteri kaydı (yeni müşteri)", "etiketler": girdi.get("tags") or [], "satirlar": [], "ozellikler": [],
                    "musteri_eposta": girdi["email"], "musteri_no": no,
                    "alici": "ad: %s · soyad: %s · e-posta: %s · telefon: %s · adres: %s" % (
                        girdi.get("firstName"), girdi.get("lastName"), girdi["email"], girdi.get("phone") or "yok",
                        ", ".join(x for x in (ad.get("company"), ad.get("address1"), ad.get("address2"), ad.get("zip"),
                                              ad.get("city")) if x) or "yok"),
                    "not": girdi.get("note") or ""}, ad="Müşteri %s" % no)
        return no

    def kdv_dahil(self):
        return False

    def giris_adresi(self, donus, state, meydan, nonce, eposta=None):
        p = {"i": "deneme-giris", "state": state}
        if eposta:
            p["eposta"] = eposta
        return "/api/toptan?" + urllib.parse.urlencode(p)

    def _hesap(self, eposta):
        eposta = (eposta or "").strip().lower()
        if eposta in HESAPLAR:
            h = HESAPLAR[eposta]
            return {"id": h["id"], "eposta": eposta, "ad": h["ad"], "kisiler": [dict(k) for k in h["kisiler"]]}
        return {"id": str(950000000000 + _h(eposta) % 10_000_000), "eposta": eposta,
                "ad": eposta.split("@")[0][:60], "kisiler": []}

    def musteri(self, kod, dogrulayici, donus, koken):
        if not re.fullmatch(r"[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,}", (kod or "").strip()):
            raise ValueError("geçersiz örnek e-posta")
        return self._hesap(kod)

    def kisiler(self, musteri_id, kisi_id=None):
        for e, h in HESAPLAR.items():
            if h["id"] == str(musteri_id):
                return [dict(k) for k in h["kisiler"]]
        return []

    def konum(self, konum_id):
        for h in HESAPLAR.values():
            for k in h["kisiler"]:
                for l in k["konumlar"]:
                    if l["id"] == str(konum_id):
                        katalog = ({"id": "960000000001", "ad": "Toptan Katalog (deneme)", "para": "TRY", "yayin": None}
                                   if l["id"] == KATALOGLU_KONUM else None)
                        return {"id": l["id"], "ad": l["ad"], "sirket_id": k["sirket_id"], "sirket": k["sirket"],
                                "katalog": katalog}
        return None

    def ham(self, v):
        x = self.dizin().get(v)
        if x is None:
            return None
        p, r, koli = x
        h = _h(str(r["id"]))
        if h % 13 == 0:
            return None                                        # bu müşterinin kataloğunda yok
        birim = ((h // 13) % 9900 + 100) * 5                   # 5,00–495,00 TL (gerçek değil)
        cs = r.get("caseSize") if isinstance(r.get("caseSize"), int) and r.get("caseSize") > 1 else None
        ps = r.get("packSize") if isinstance(r.get("packSize"), int) and r.get("packSize") > 0 else 1
        kolide = (cs // ps if cs % ps == 0 else cs) if cs else None   # bir kolide kaç varyant birimi (paket) var
        mn, art, mak, kd = 1, 1, None, []
        if koli:
            k = int(round(birim * kolide * 0.95))
        else:
            k = birim
            if kolide and kolide > 1 and h % 4 == 1:
                mn = art = kolide                              # koli katlarıyla satılır (satırın koli içinden)
            elif h % 4 == 3:
                mak = 500
            if h % 3 == 0:
                kd = [[10, int(round(k * 0.95))], [50, int(round(k * 0.9))]]
        e = int(round(k * 1.25)) if h % 5 == 0 else None
        ad = p.get("title") or ""
        if r.get("traits"):
            ad += " · " + r["traits"]
        if koli:
            ad += " · 1 Koli (%d Adet)" % cs
        return {"k": k, "e": e, "min": mn, "art": art, "mak": mak, "kd": kd, "satista": h % 29 != 0,
                "ad": ad[:200], "sku": ((r.get("sku") or "") + ("-K" if koli else "")) or None, "para": "TRY"}

    def fiyatlar(self, konum, ids):
        return {v: self.ham(v) for v in ids}

    def urun(self, konum, v):
        x = self.dizin().get(v)
        if x is None:
            return None
        p = x[0]
        cok = any(r.get("traits") for r in p.get("rows") or [])
        vs = []
        for r in p.get("rows") or []:
            rid = str(r.get("id"))
            if rid not in self.dizin():
                continue
            nit = [r.get("traits") or None] if cok else []
            vs.append({"v": rid, "sku": r.get("sku"), "baslik": r.get("traits") or "Default Title",
                       "degerler": nit + ["%d Adet" % (r.get("packSize") or 1)], "fiyat": self.ham(rid)})
            if rid + "9" in self.dizin():
                vs.append({"v": rid + "9", "sku": (r.get("sku") + "-K") if r.get("sku") else None,
                           "baslik": "1 Koli", "degerler": nit + ["1 Koli (%d Adet)" % r["caseSize"]],
                           "fiyat": self.ham(rid + "9")})
        return {"secenekler": (["Model"] if cok else []) + ["Adet"], "varyantlar": vs}

    def hesapla(self, girdi):
        kalemler, ara = [], 0
        for li in girdi.get("lineItems") or []:
            v, adet = _kisa(li.get("variantId")), li.get("quantity")
            h = self.ham(v)
            if not h:
                continue
            k = birim_fiyat(h, adet)
            kalemler.append({"v": v, "adet": adet, "k": k, "tutar": k * adet})
            ara += k * adet
        kdv = int(round(ara * KDV_ORANI))
        return {"kalemler": kalemler, "ara": ara, "kdv": kdv, "toplam": ara + kdv,
                "uyari": ["Yerel deneme: tutarlar gerçek değildir."]}

    def taslak_bul(self, etiket, talep=None, musteri_id=None):
        for k in reversed(self.kayitlar()):
            if etiket in (k.get("etiketler") or []):
                oz = {a["key"]: a["value"] for a in k.get("ozellikler") or []}
                if talep and oz.get("talep_kodu") != talep:
                    continue
                return {"ad": k["ad"], "sahip": musteri_id is None or oz.get("musteri") == str(musteri_id)}
        return None

    def taslak_olustur(self, girdi):
        satirlar = []
        for li in girdi.get("lineItems") or []:
            adet = li.get("quantity")
            if not li.get("variantId"):         # özel satır (girişsiz talepte varyantı bilinmeyen ürün)
                satirlar.append({"v": "özel", "ad": li.get("title"), "sku": None, "adet": adet, "k": 0, "tutar": 0})
                continue
            v = _kisa(li.get("variantId"))
            h = self.ham(v) or {}
            k = birim_fiyat(h, adet) if h else None
            satirlar.append({"v": v, "ad": h.get("ad"), "sku": h.get("sku"), "adet": adet, "k": k,
                             "tutar": k * adet if k is not None else None})
        pc = (girdi.get("purchasingEntity") or {}).get("purchasingCompany")
        if pc:
            alici = "şirket %s · kişi %s · konum %s" % (_kisa(pc.get("companyId")), _kisa(pc.get("companyContactId")),
                                                        _kisa(pc.get("companyLocationId")))
        else:
            ad = girdi.get("shippingAddress") or {}
            mus = _kisa((girdi.get("purchasingEntity") or {}).get("customerId"))
            vergi = next((x.get("value") for x in girdi.get("localizedFields") or []), None)
            alici = "şirketsiz (girişsiz talep) · %s · %s · telefon: %s · vergi no alanı: %s · %s" % (
                ("müşteri %s" % mus) if mus else "müşteri kaydı yok", girdi.get("email") or "e-posta yok",
                girdi.get("phone") or "yok", vergi or "yok",
                ", ".join(x for x in (ad.get("company"), ad.get("address1"), ad.get("address2"), ad.get("city")) if x) or "adres yok")
        k = self._ekle({"tur": "Taslak sipariş", "etiketler": girdi.get("tags") or [], "not": girdi.get("note") or "",
                        "ozellikler": girdi.get("customAttributes") or [], "satirlar": satirlar, "alici": alici})
        return {"ad": k["ad"]}

    def basvuru_var(self, eposta):
        return self.taslak_bul("basvuru-e-%s" % eposta_ozeti(eposta)) is not None

    def basvuru_kaydet(self, b):
        g = b["taslak_girdisi"]
        self._ekle({"tur": "Toptan başvurusu (taslak sipariş; write_companies yetkisiyle şirket olarak düşer)",
                    "etiketler": g["tags"], "not": g["note"], "ozellikler": g["customAttributes"], "satirlar": [],
                    "alici": "müşteri %s (%s)" % (b["musteri_id"], b["eposta"])})
        return "taslak"


# ------------------------------------------------------------------------------------------------
# Yerel sayfalar (yalnız deneme kipinde; http.py çağırır)
# ------------------------------------------------------------------------------------------------
_STIL = ("body{font:16px/1.5 system-ui,sans-serif;max-width:46rem;margin:2rem auto;padding:0 1rem;color:#222}"
         "h1{font-size:1.3rem}.uyari{background:#fff4d6;border:1px solid #e0b84f;padding:.6rem .8rem;border-radius:6px}"
         "button{font:inherit;padding:.5rem .9rem;margin:.25rem .25rem .25rem 0;cursor:pointer}"
         "input{font:inherit;padding:.45rem;width:18rem}pre{white-space:pre-wrap;background:#f6f6f6;padding:.6rem}"
         "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:.3rem .5rem;text-align:left}"
         ".kayit{border:1px solid #ccc;border-radius:6px;padding:.8rem;margin:1rem 0}")


def _sayfa(baslik, govde):
    return ('<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="robots" content="noindex">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><style>%s</style>'
            '</head><body>%s</body></html>') % (html.escape(baslik), _STIL, govde)


def giris_sayfasi(state, donus, eposta=None):
    e = html.escape
    hesaplar = "".join('<button name="code" value="%s">%s · %s</button><br>' % (e(a), e(a), e(n)) for a, n in (
        ("toptan@ornek.test", "toptan kataloğu olan şirket"), ("bekliyor@ornek.test", "şirket var, katalog yok"),
        ("yeni@ornek.test", "şirketi yok (başvuru formu)")))
    govde = ('<h1>Örnek giriş: yerel deneme, Shopify\'a bağlı değil</h1>'
             '<p class="uyari">Bu sayfa yalnız bilgisayarınızdaki deneme sunucusunda görünür. Gerçek girişte Shopify '
             'e-postanıza tek kullanımlık bir kod gönderir.</p>'
             '<form method="get" action="%s"><input type="hidden" name="state" value="%s">'
             '<p><label>E-posta<br><input type="email" name="code" value="%s" required></label> '
             '<button>Giriş yap</button></p></form>'
             '<form method="get" action="%s"><input type="hidden" name="state" value="%s">'
             '<p>Hazır örnek hesaplar:</p>%s</form>') % (e(donus), e(state), e(eposta or ""), e(donus), e(state), hesaplar)
    return _sayfa("Örnek giriş (yerel deneme)", govde)


def kutu_sayfasi(arka):
    e = html.escape
    parcalar = []
    for k in reversed(arka.kayitlar()):
        satir = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
            e(str(s.get("v"))), e(str(s.get("ad") or "")), e(str(s.get("adet"))),
            e("%.2f TL" % (s["k"] / 100) if s.get("k") is not None else "—"),
            e("%.2f TL" % (s["tutar"] / 100) if s.get("tutar") is not None else "—")) for s in k.get("satirlar") or [])
        tablo = ("<table><tr><th>Varyant</th><th>Ürün</th><th>Adet</th><th>Birim</th><th>Tutar</th></tr>%s</table>"
                 % satir) if satir else ""
        parcalar.append('<div class="kayit"><strong>%s</strong> · %s · %s<br>Alıcı: %s<br>Etiketler: %s<pre>%s</pre>%s</div>' % (
            e(k.get("ad", "")), e(k.get("tur", "")), e(k.get("zaman", "")), e(k.get("alici", "")),
            e(", ".join(k.get("etiketler") or [])), e(k.get("not") or ""), tablo))
    govde = ("<h1>Shopify'a düşecek kayıtlar: yerel deneme</h1><p class=\"uyari\">Bu kayıtlar Shopify'a gönderilmedi; "
             "yalnız bu bilgisayarda <code>%s</code> dosyasında durur. Fiyatlar gerçek değildir.</p>%s") % (
        e(str(arka.dosya)), "".join(parcalar) or "<p>Henüz kayıt yok.</p>")
    return _sayfa("Shopify'a düşecek kayıtlar (yerel deneme)", govde)
