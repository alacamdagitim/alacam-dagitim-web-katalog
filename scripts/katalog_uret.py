"""Alaçam Dağıtım ürün kataloğu: A4 kitabın üreticisi. Canlı servis kitap_uret() ile kullanır (canli/derle.py); PDF aynı
sayfalardan basılır (scripts/pdf_uret.mjs). Dosya yazmaz, ağ kullanmaz. Python 3.9, yalnızca standart kütüphane.

Düzen: bölüm = Shopify ürün türü, grup = marka (scripts/yapi_kur.py). Türler baş harflerine göre sabit
renkli harf bantlarına ayrılır (scripts/bant.py): her bandın bir açılış sayfası var; türler akış içinde renkli
bir tür başlığıyla, markalar kenar çubuklu marka başlığıyla başlar; kenar sekmesi bandın harflerini gösterir.
İçindekiler bütün türleri, arkadaki marka dizini her markanın türlerini sayfa numaralarıyla verir.
Ölçüler gerçek milimetredir. Sayfalama burada, her bileşenin sabit yüksekliğiyle aritmetik olarak yapılır (aşağıdaki MM
sabitleri); tarayıcı yalnızca çizer. Tarayıcı denetimi (JS, ?denetim=1) çizimin bu ölçülere uyduğunu ölçer
(scripts/test_ureticiler.py --tarayici).
"""
import base64
import contextlib
import datetime
import functools
import html
import json
import math
import re
import sys
import threading
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))
import bant as BT  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SITE = "https://alacamdagitim.com"
WA = "https://wa.me/905301480040"
DASH = "—"
ILETISIM_DOSYA = ROOT / "veri" / "kaynak" / "iletisim.json"
TASARIM_DOSYA = ROOT / "veri" / "kaynak" / "tasarim.json"


# --------------------------------------------------------------------------
# Yedek çizim sayacı (S2): üretici hiçbir veri durumunda istisna fırlatmaz; bir parça çizilemezse sessizce sade bir yedeğe döner
# (blok -> fallback_block, sayfa -> boş gövde, aile -> düz aile, bant -> plain sayfalama …). Her yedeğe dönüş
# burada sayılır: (tür, sayfa / aile kimliği, istisna türü). İstisnanın iletisi asla yazılmaz. Sayaç üretim başına (iş parçacığına göre).
# --------------------------------------------------------------------------
_YEDEK = threading.local()
YEDEK_ORNEK = 10


def yedek_say(tur, kimlik, ex):
    """Bir yedek yola düşüldü: kaydet (etkin sayaç yoksa hiçbir şey yapmaz)."""
    k = getattr(_YEDEK, "kayit", None)
    if k is not None:
        k.append((str(tur), str(kimlik if kimlik is not None else "")[:120], type(ex).__name__ if ex is not None else ""))


@contextlib.contextmanager
def yedek_sayaci():
    """with yedek_sayaci() as kayit: … -> kayit [(tür, kimlik, istisna türü)]; iç içe kullanılabilir (iç sayım dışa da eklenir)."""
    dis = getattr(_YEDEK, "kayit", None)
    kayit = []
    _YEDEK.kayit = kayit
    try:
        yield kayit
    finally:
        _YEDEK.kayit = dis
        if dis is not None:
            dis.extend(kayit)


def yedek_ozeti(kayit):
    tur = {}
    for t, _k, _x in kayit:
        tur[t] = tur.get(t, 0) + 1
    return {"toplam": len(kayit), "tur": tur, "ornek": [{"tur": t, "kimlik": k, "istisna": x} for t, k, x in kayit[:YEDEK_ORNEK]]}

# ==========================================================================
# Ölçüler (mm). Sayfalama yalnızca bu sabitlerle hesaplanır; CSS aynı değerleri
# kullanır (css() içinde bu sabitlerden yazılır).
# ==========================================================================
PAGE_W, PAGE_H = 210.0, 297.0
M_TOP, M_BOTTOM, M_LEFT, M_RIGHT = 10.0, 12.0, 12.0, 15.0
RUNHEAD_H = 13.1          # logo 7 + alt boşluk 2 + çizgi 0,6 + ara 3,5
BODY_W = PAGE_W - M_LEFT - M_RIGHT                      # 183
BODY_H = PAGE_H - M_TOP - M_BOTTOM - RUNHEAD_H          # 261,9
HEAD_FREE_ZONE = 35.0     # aile başı sayfanın son 35 mm'sinde başlamaz
FILL_LIMIT = 45.0         # sayfa sonu boşluğu üst sınırı (rapor)

TUR_H = 70.0              # tür başlığı, biçim F: üstte atmosfer fotoğrafı (44), altında renkli bant (26)
TUR_H_C = 13.0            # tür başlığı, biçim C: kompakt, görselsiz
TUR_GAP = 9.0             # tür başlığından önce
TUR_AFTER = 5.0           # tür başlığından sonra
TUR_FREE_ZONE = 60.0      # tür başlığı sayfanın son 60 mm'sinde başlamaz
LEAF_H = 10.0             # marka (yaprak) başlığı satırı
LEAF_GAP = 7.0            # yaprak başlığından önce
AFTER_LEAF_GAP = 3.5      # yaprak başlığı ile aile başı arası
FAM_GAP = 8.0             # iki aile arası
TEK_GAP = 8.0             # iki teknik föy arası

HEAD_FULL_H = 17.0        # aile başı: ad, iki satır cümle, özellik satırı, QR
HEAD_COMPACT_H = 10.0     # küçük aile: ad satırı + QR
HEAD_CONT_H = 7.0         # "<aile> (devam)"

TH_H = 5.0                # tablo başlığı
ROW_H = 7.0               # tablo satırı
SG_H = 6.5                # alt grup başlık satırı
HERO_H = 57.0             # teknik föy kahraman bloğu
TITLE_H = 10.0            # "Teknik özellikler" / "Ambalaj ve lojistik" başlığı

MIN_KEEP_ROWS = 3         # bir ailenin sayfa altında ve üstünde en az satırı
FILL_KEEP = 2             # I: boşluk 45 mm'yi aşacaksa aile baş + 2 satırla başlar
HERO_KEEP_ROWS = 4        # I: teknik föy, kahramanın altına en az 4 satır sığıyorsa bölünebilir

ROW_PH_H = 7.0            # kendi görselini taşıyan satır
PHOTO_BOX_1 = 6.0         # satır görseli kutusu
SINGLE_H = 14.0           # E: tek satırlı aile bloğu
TH2_H = 9.0               # A: iki katlı matris başlığı
MATRIX_MIN_ROWS = 12      # A: matris koşulları
MATRIX_COVER = 0.75
MATRIX_MAX_COLS = 6
MATRIX_COL_MIN, MATRIX_COL_MAX = 14.0, 30.0
MATRIX_LABEL_MIN = 40.0
SECOND_LABEL_MIN = 30.0   # F: "Ölçü ve ambalaj" tablosunda etiket sütunu en az

# Sütun genişliği modeli (mm)
COL_GO = 4.0              # bağlantı oku
COL_PACK = 13.0           # Paket içi
COL_CASE = 13.0           # Koli içi (birimli ise 18)
COL_CASE_UNIT = 18.0
COL_BOXDIM = 22.0         # Koli ebatı cm
COL_BOXKG = 12.0          # Koli kg
COL_BARCODE = 25.0        # Barkod
# Toptan fiyat sütunu (yalnız fiyatlı düzende, ?f=1): "123.456,78 TL" tablo yazısıyla (2,4 mm, %87, 600: 14,3 mm) + iç boşluk
# 2,4 mm = 16,7 mm. Hücre boş gelir; fiyatı görüntüleyici yazar. Tek ürün satırında fiyat yeri de bu genişlikte ayrılır.
COL_PRICE = 17.0
# Sepet düğmesi sütunu (yalnız fiyatlı düzende): bağlantı okundan SONRA, satırın en sağında. Simge okla aynı boyda (2,3–2,4 mm),
# sütun okunkiyle aynı genişlikte; simge sağa yaslı, okla arasında 1,6 mm boşluk kalır. 5 mm denendi (boşluk 2,6 mm): yedek veride
# kitap 2 sayfa uzuyor ve 19 aile kademe değiştiriyordu; 4 mm'de sayfa sayısı aynı, 11 aile. Tek ürün satırında düğmenin yeri de bu
# genişlikte ayrılır.
COL_CART = 4.0
COL_LABEL_MIN = 42.0      # etiket sütunu en az
COL_SPEC_MIN, COL_SPEC_MAX = 11.0, 34.0
COL_TEXT_MAX = 26.0      # metin teknik sütunu (renk, materyal…) en çok; taşan kısım üç noktayla kesilir
CH_VAL, CH_HEAD, CELL_PAD = 1.1, 1.2, 2.4   # karakter başı mm (değer, başlık), hücre iç boşluğu

HERO_PAD = 1.5            # H: kahraman görselinin çerçeve içi boşluğu (mm)


# Tek varyantlı kardeşlerden oluşan ailede her ürün kendi görselli satırında çizilir (sahip, 4 Aralık 2026)
SROW_H = 9.0              # satır düzeni: satır yüksekliği
SROW_IMG = 8.0            # satır düzeni: görsel kutusu
SXI = 11.0                # tek satırlı aile görseli
# Atmosfer v3 (oneriler/atmosfer-v3-sartname.md): tür başlığı üç biçim (F fotoğraf + bant, B bant, C kompakt), her satırda kare görsel,
# sekiz basamaklı tipografi, tek çizgi türü (satır kılı), üç renk ailesi.
TUR_H_B = 26.0            # v3 biçim B: renkli bant (tür adı, künye, 3–5 ürün karesi, tür QR'ı)
TUR_FOTO_H = 44.0         # v3 biçim F: bandın üstündeki atmosfer fotoğrafı (F = 44 + 26 = 70)
TUR_KARE = 18.0           # v3 bant karesi (beyaz), içinde 15 mm görsel
TUR_KARE_IMG = 15.0
TUR_QR = 12.0             # v3 tür QR'ı (bandın en sağında)
TUR_F_MIN_SATIR = 10      # v3: biçim F yalnız en az bu kadar kalemli türde
# Atmosfer v3 çizgileri (sahip, 4 Aralık: v2'nin yatay çizgileri ölçülü olarak geri). Basamak: tür = renkli bant, marka = kenar çubuğu,
# aile = siyah çizgi, satır = zebra. Aile adının üstünde 0,25 mm çizgi, 2,75 mm ara (çizgi + ara = 3 mm); üst şeritte 0,2 mm kıl,
# 4 mm boşlukla; devam başlığından sonra 0,2 mm kıl. Aile başı yükseklikleri çizgiyle: tam 17 + 3, küçük (QR'lı) 10 + 3, QR'sız
# küçük 7 (çizgi + ara + ad satırı + 0,35), föy 57 + 3 (blok); tek ürün satırı 14'e sığar (0,25 + 2,75 + 11).
FAM_KURAL = 0.25          # aile adının üstünde, ailenin tablosu genişliğinde çizgi (kalınlık); alt grup başlığında yok
FAM_KURAL_ARA = 2.75      # çizginin altı ile aile adının büyük harf yüksekliği arası (ad, QR ve föy / tek ürün görseli buna hizalı)
HEAD_COMPACT_NQ_H = 7.0   # QR'sız küçük aile başı (çizgi + ad satırı)
RH_KIL = 0.2              # üst şeritte TÜR / Marka ile web adresi arasındaki kıl (kalınlık), metne ortalı
RH_KIL_ARA = 4.0          # kılın iki yanındaki boşluk
DEVAM_KIL = 0.2           # "… (devam)" başlığından bloğun sağ kenarına kıl (kalınlık), x yüksekliğine ortalı
DEVAM_KIL_ARA = 3.0       # devam başlığı ile kıl arası
FAM_KURAL_RENK = "#16181D"
RH_KIL_RENK = "#E6E3DA"
DEVAM_KIL_RENK = "#C9C5BA"
# Instrument Sans ölçüleri (em; Chrome'da canvas measureText ile ölçüldü): çizgiler büyük harf / x yüksekliğine bu değerlerle hizalanır
IS_ASC, IS_DESC, IS_CAP, IS_XH = 0.97, 0.25, 0.72, 0.51
FH_BOY, FH_SATIR = 3.8, 1.2       # v3 aile adı (.fh h3): boy (mm), satır yüksekliği
SXN_BOY, SXN_SATIR = 3.4, 1.15    # v3 tek ürün satırı adı (.sxn)
DEVAM_BOY = 3.0                   # v3 "… (devam)" (.fh-d), satır yüksekliği FH_SATIR


def cap_ust(boy, satir):
    """Satır kutusunun üstünden büyük harf yüksekliğinin üstüne (mm), Instrument Sans."""
    return ((satir - IS_ASC - IS_DESC) / 2.0 + IS_ASC - IS_CAP) * boy


def x_orta_alt(boy, satir):
    """Satır kutusunun altından x yüksekliğinin ortasına (mm), Instrument Sans."""
    return ((satir - IS_ASC - IS_DESC) / 2.0 + IS_DESC + IS_XH / 2.0) * boy


# ==========================================================================
# Yardımcılar
# ==========================================================================
def e(x):
    return html.escape(str(x), quote=True)


def tr_lower(s):
    return s.replace("I", "ı").replace("İ", "i").lower()


def num_tr(n):
    return "{:,}".format(n).replace(",", ".")


def fmt_mm(v):
    s = ("%.2f" % v).rstrip("0").rstrip(".")
    return s + "mm"


def with_utm(url, medium):
    url = urllib.parse.quote(url, safe=":/?&=%#+@;,~")
    sep = "&" if "?" in url else "?"
    return url + sep + "utm_source=katalog&utm_medium=" + medium


def search_url(title):
    words = re.sub(r"[—–,()/|]+", " ", title)
    words = re.sub(r"\s+", " ", words).strip()
    return SITE + "/search?q=" + urllib.parse.quote_plus(words) + "&utm_source=katalog&utm_medium=qr"


def rows_of(fam):
    return list(fam.get("satirlar") or []) + [r for sg in (fam.get("alt_gruplar") or []) for r in sg.get("satirlar") or []]


def label_of(r):
    a = (r.get("etiket") or "").strip()
    b = (r.get("alt_etiket") or "").strip()
    return a + (" · " + b if b and a else b)


def sentence(s):
    s = s.strip()
    return s[:1].upper() + tr_lower(s[1:]) if s else s


def clip(s, n):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


# ==========================================================================
# Bölüm renkleri ve kontrast
# ==========================================================================
INK, WHITE, YELLOW = "#111111", "#FFFFFF", "#FEC61F"


def _lum(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def kontrast(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def koyult(h, hedef=4.5):
    """Beyaz zeminde küçük yazı için: rengi aynı tonda, kontrast hedefe ulaşana kadar koyulaştırır."""
    h = h.lstrip("#")
    rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    k = 1.0
    out = "#" + h.upper()
    while kontrast(out, WHITE) < hedef and k > 0.2:
        k -= 0.02
        out = "#" + "".join("%02X" % int(round(v * k)) for v in rgb)
    return out


def renk_gecerli(h):
    return isinstance(h, str) and re.match(r"^#[0-9A-Fa-f]{6}$", h) is not None


def bolum_renkleri(secs):
    """Bölüm no -> renk: bölümün (türün) harf bandının sabit rengi (scripts/bant.py)."""
    out = {}
    for s_ in secs:
        no = s_.get("no")
        if no not in out:
            out[no] = sec_bant(s_)["renk"].upper()
    return out


def renk_degiskenleri(renk):
    """Bir renk için CSS değişkenleri.
    --bolum      : çizgi, sekme, açılış zemini (grafik öğe; tablodaki renk)
    --bolum-yazi : beyaz zeminde küçük yazı (≥4,5:1 olacak kadar koyulaştırılmış)
    --bolum-ust  : renkli zemin üstünde küçük yazı (beyaz ≥4,5 ise beyaz, değilse mürekkep ≥4,5 ise mürekkep, yoksa beyaz)
    --bolum-no   : açılış numarası (sarı ≥4,5 ise sarı, değilse beyaz)"""
    renk = renk.upper() if renk_gecerli(renk) else INK
    ust = WHITE if kontrast(renk, WHITE) >= 4.5 else (INK if kontrast(renk, INK) >= 4.5 else WHITE)
    no = YELLOW if kontrast(renk, YELLOW) >= 4.5 else WHITE
    return {"--bolum": renk, "--bolum-yazi": koyult(renk), "--bolum-ust": ust, "--bolum-no": no}


def renk_stil(renk):
    return ";".join(k + ":" + v for k, v in renk_degiskenleri(renk).items())


# ==========================================================================
# İletişim bilgileri (veri/kaynak/iletisim.json; sahibi düzenler) — her sayfada
# ==========================================================================
ILETISIM_VARSAYILAN = {
    "web": "alacamdagitim.com",
    "telefon": "+90 530 148 00 40",
    "whatsapp": "+90 530 148 00 40",
    "eposta": "feridun@alacam.co",
    "adres": "Atatürk Mah., Mustafa Kemal Cd. No:46",
    "ilce_il": "Ataşehir / İstanbul",
    "saatler": "Pazartesi–Cuma 08:00–18:00 · Cumartesi–Pazar 08:00–13:00",
    "instagram": "@alacamdagitim",
}
_ILETISIM = {"mtime": None, "veri": None}


def iletisim():
    """İletişim bilgileri: dosyadaki geçerli metin alanları, eksikler varsayılandan. Türetilmiş: tel, wa, mailto, ig, adres_tam."""
    d = dict(ILETISIM_VARSAYILAN)
    try:
        mt = ILETISIM_DOSYA.stat().st_mtime
        if _ILETISIM["mtime"] == mt and _ILETISIM["veri"] is not None:
            return dict(_ILETISIM["veri"])
        j = json.loads(ILETISIM_DOSYA.read_text(encoding="utf-8"))
        if isinstance(j, dict):
            for k in ILETISIM_VARSAYILAN:
                v = j.get(k)
                if isinstance(v, str) and v.strip():
                    d[k] = " ".join(v.split())
    except Exception:
        mt = None
    rakam = re.sub(r"\D", "", d["telefon"])
    wa = re.sub(r"\D", "", d["whatsapp"]) or rakam
    d["tel"] = "tel:+" + rakam if rakam else ""
    d["wa"] = "https://wa.me/" + wa if wa else WA
    d["mailto"] = "mailto:" + d["eposta"]
    d["ig"] = "https://instagram.com/" + d["instagram"].lstrip("@")
    d["web_url"] = "https://" + re.sub(r"^https?://", "", d["web"]).strip("/")
    d["adres_tam"] = d["adres"] + (", " + d["ilce_il"] if d["ilce_il"] else "")
    _ILETISIM["mtime"], _ILETISIM["veri"] = mt, dict(d)
    return d


def ilt():
    return URETIM["iletisim"] or iletisim()


# ==========================================================================
# Renkler: sayfa CSS değişkenleri ve harf bantlarının üç renk ailesi
# ==========================================================================
# --cizgi (tablo, aile ve alt grup çizgileri), --imle (marka başlığı çubuğu, matris karesi), --aksan (beyaz zeminde küçük renkli
# yazı: üst şerit tür adı, marka etiketi), --pno-z / --pno-y (sayfa numarası kutusu zemin / yazı).
# Kontrast değişkenleri (--bolum-ust, --bolum-yazi, --bolum-no) her renk için renk_degiskenleri() ile hesaplanır.
RENK_CSS = {"--cizgi": "#E6E3DA", "--imle": "var(--b-ana)", "--aksan": "var(--b-koyu)", "--pno-z": "var(--b-koyu)",
            "--pno-y": "var(--b-koyu-yazi)", "--vurgu": "var(--b-ana)"}
# Atmosfer v3 (C.2): üç renk ailesi bantlara dönüşümlü; her bandın beş değişkeni (+ çizimde kullanılan türevler)
UCLU_AILE = {
    "sari": {"--b-koyu": "#16181D", "--b-koyu-yazi": "#FEC61F", "--b-ana": "#FEC61F", "--b-ton2": "#FFE9A6", "--b-ton1": "#FFF4D1",
             "--b-rh": "#3A3E47", "--b-acilis": "#FFE9A6", "--b-acilis-yazi": "#16181D", "--b-acilis-kil": "#E6D08A", "--b-cubuk": "#16181D"},
    "petrol": {"--b-koyu": "#1D5C63", "--b-koyu-yazi": "#FFFFFF", "--b-ana": "#2E8A8F", "--b-ton2": "#CFE3E2", "--b-ton1": "#E6F0EF",
               "--b-rh": "#1D5C63", "--b-acilis": "#1D5C63", "--b-acilis-yazi": "#FFFFFF", "--b-acilis-kil": "rgba(255,255,255,.28)",
               "--b-cubuk": "#FEC61F"},
    "kiremit": {"--b-koyu": "#9A4A2A", "--b-koyu-yazi": "#FFFFFF", "--b-ana": "#C96A3F", "--b-ton2": "#F2D6C7", "--b-ton1": "#FAEDE5",
                "--b-rh": "#9A4A2A", "--b-acilis": "#9A4A2A", "--b-acilis-yazi": "#FFFFFF", "--b-acilis-kil": "rgba(255,255,255,.28)",
                "--b-cubuk": "#FEC61F"},
    "notr": {"--b-koyu": "#4A4F59", "--b-koyu-yazi": "#FFFFFF", "--b-ana": "#8A8F98", "--b-ton2": "#E4E2DC", "--b-ton1": "#EFECE3",
             "--b-rh": "#4A4F59", "--b-acilis": "#4A4F59", "--b-acilis-yazi": "#FFFFFF", "--b-acilis-kil": "rgba(255,255,255,.28)",
             "--b-cubuk": "#FEC61F"},
}
UCLU_BANT = {1: "sari", 2: "petrol", 3: "kiremit", 4: "sari", 5: "petrol", 6: "kiremit", 7: "sari", 8: "notr"}

# O anki üretimin durumu (uretim_baglami): fiyatlı düzen mi, iletişim bilgisi
URETIM = {"fiyat": False, "iletisim": None}
_URETIM_KILIT = threading.RLock()
_TASARIM = {"mtime": None, "veri": {}}


def _tasarim_ayar():
    """veri/kaynak/tasarim.json (sahibi düzenler): "katalog_yili" ve "atmosfer" altında görsel seçimleri; okunamazsa {}."""
    try:
        mt = TASARIM_DOSYA.stat().st_mtime
        if _TASARIM["mtime"] != mt:
            j = json.loads(TASARIM_DOSYA.read_text(encoding="utf-8"))
            _TASARIM["mtime"], _TASARIM["veri"] = mt, (j if isinstance(j, dict) else {})
        return _TASARIM["veri"]
    except Exception:
        return {}


def istanbul_simdi():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("Europe/Istanbul"))
    except Exception:
        return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=3)))     # İstanbul: UTC+3, yaz saati yok


def katalog_yili(simdi=None):
    """Kapakta ve başlıklarda yazan katalog yılı (T9): tasarim.json > "katalog_yili"; yoksa İstanbul saatiyle Ekim–Aralık'ta gelecek
    yıl, diğer aylarda bu yıl."""
    v = _tasarim_ayar().get("katalog_yili")
    if isinstance(v, (str, int)) and re.fullmatch(r"\s*\d{4}\s*", str(v)):
        return str(v).strip()
    t = simdi or istanbul_simdi()
    return str(t.year + 1 if t.month >= 10 else t.year)


@contextlib.contextmanager
def uretim_baglami(fiyat=False):
    """Bir üretimin durumu (iş parçacığı kilidiyle; çıkışta geri alınır). fiyat=True: fiyatlı düzen (toptan girişi, ?f=1): satırlı
    tablolarda boş fiyat sütunu, tek ürün satırında fiyat yeri, matris yok."""
    with _URETIM_KILIT:
        eski = dict(URETIM)
        URETIM.update(fiyat=bool(fiyat), iletisim=iletisim())
        try:
            yield
        finally:
            URETIM.update(eski)


# ---- Toptan fiyat yeri (giriş yapan müşteri; fiyatlar sayfaya görüntüleyicide, varyant kimliğiyle yazılır)
# Herkese açık düzen fiyat taşımaz; yalnız sipariş verilebilen her öğe varyant kimliğini taşır (data-v): satırlı tablonun satırı
# (tr), matris hücresi (td.mc) ve tek ürün satırı (.fam--s / article.fm--s). Fiyatlı düzen (fiyat=True, ?f=1) yalnız yer açar:
#   1. her satırlı tabloda bağlantı okundan hemen önce boş fiyat sütunu (th.fy "Fiyat", td.fy data-v); genişliği COL_PRICE, sütun
#      sığdırma kuralına zorunlu sütun olarak girer (önce barkod düşer, sonra tablo bölünür; ikinci tablo da fiyat sütunu taşır),
#   2. tek ürün satırında ad satırının sonunda fiyat yeri (span.fy data-v; ad kesilmesin diye yarım genişlik ölçüsüne eklenir),
#   3. matris çizilmez: matris olacak aile satırlı tablo olur (matris hücresinde fiyata yer yok),
#   4. satırın en sağında, bağlantı okundan sonra sepet düğmesi (td.se > button.se-b; th.se boş; genişliği COL_CART, zorunlu
#      sütun olarak bütün genişlik hesaplarına go_w() ile girer; kimliksiz satırda hücre boş). Tek ürün satırında fiyat yerinin
#      ardında aynı düğme. Düğme satırın içindedir: site/sepet.js satırın kartını açar.
# Düzen fiyatın kendisini hiçbir zaman içermez; herkese açık önbelleklenebilir.
def fiyatli():
    return URETIM["fiyat"]


def go_w():
    """Satır sonundaki zorunlu sütunlar: bağlantı oku, fiyatlı düzende ardından sepet düğmesi (COL_CART)."""
    return COL_GO + (COL_CART if fiyatli() else 0.0)


def sepet_dugmesi(kimlik):
    """Fiyatlı düzende sipariş kartını açan düğme (site/sepet.js satırı çözer); varyant kimliği yoksa ve herkese açık düzende boş."""
    if not (fiyatli() and kimlik):
        return ""
    return '<button type="button" class="se-b" aria-label="Listeye ekle">' + SEPET_SVG + '</button>'


def sepet_hucresi(kimlik):
    """Satırlı tablonun son hücresi (yalnız fiyatlı düzende): sepet düğmesi; kimliksiz satırda boş hücre."""
    return '<td class="se">' + sepet_dugmesi(kimlik) + '</td>' if fiyatli() else ""


def fiyat_sutunu(n):
    """Satırlı tablonun fiyat sütunu (değerleri boş; hücre görüntüleyicide dolar)."""
    return dict(key="fy", head="Fiyat", w=COL_PRICE, cls="fy", vals=[""] * n, must=True)


def fiyat_ekle(cols):
    """Fiyatlı düzende sütun listesinin sonuna fiyat sütunu (bir kez); herkese açık düzende liste aynen döner."""
    if not fiyatli() or any(c.get("key") == "fy" for c in cols):
        return cols
    n = max([len(c.get("vals") or []) for c in cols] + [0])
    return list(cols) + [fiyat_sutunu(n)]


def dv(kimlik, r=None):
    """data-v özniteliği (varyant kimliği yoksa boş). r verilirse (sipariş verilebilen öğe: satır, matris hücresi, tek ürün) satırın
    kendi verisinden data-pk (paket içi) ve data-kl (koli içi; birimi adet değilse birimiyle: "12 birim") de yazılır. Boş ya da 1
    olan değer yazılmaz; site/sepet.js sipariş kartında ve listesinde önce bunları okur."""
    oz = ' data-v="' + kimlik + '"' if kimlik else ""
    if r is None:
        return oz
    pk, kl, birim = fmt_num(r.get("packSize")), fmt_num(r.get("caseSize")), r.get("caseUnit")
    if pk not in ("", "0", "1"):
        oz += ' data-pk="' + e(pk) + '"'
    if kl not in ("", "0", "1"):
        oz += ' data-kl="' + e(kl + (" " + str(birim) if birim and birim != "adet" else "")) + '"'
    return oz


# ---- Veriye göre kademe (sahip, 6 Aralık 2026: "2 tane veriye sahipse yarı olabilir, daha fazlaysa tam genişlik; orta
# derecedeyse görsel 1/3 kadarını kaplar, satırlar onun yanına girer"). Kademeyi ailenin tablosunun istediği genişlik seçer:
#   az veri  (tablo <= YARIM_W): aileler iki sütunda akar (bkz. akis_yerlestir)
#   orta veri (tablo <= ORTA_W, görseli var, en az ORTA_MIN_SATIR satır): solda büyük görsel, sağda tablo
#   çok veri: tam genişlik
# Tek başına kalan kısa az verili aile (yanı boş kalırdı) yarım çizilmez: orta ya da tam.
YARIM_ARA = 7.0                                  # iki sütun arası
YARIM_W = (BODY_W - YARIM_ARA) / 2.0             # 88
ORTA_GORSEL_W = 57.0                             # orta kademe: görsel kutusu
ORTA_ARA = 8.0
ORTA_W = BODY_W - ORTA_GORSEL_W - ORTA_ARA       # 118
ORTA_MIN_SATIR = 4
ORTA_YALNIZ_MIN_SATIR = 3                        # yalnız kalan az verili aile orta çizilecekse en az satır
ORTA_KUTU_MIN, ORTA_KUTU_MAX = 34.0, 57.0        # görsel kutusunun yüksekliği
ORTA_KUNYE_H = 12.0                              # görselin altındaki ad (en çok iki satır) + kod
YALNIZ_MIN_SATIR = 6                             # tek başına kalan az verili aile bundan kısaysa iki sütuna bölünmez
KADEME_PAY = 3.4                                 # hücre iç boşluğu (2 × 1,2 mm) + 1 mm pay (ölçü hatası üç noktaya dönmesin)
OZELLIK_ARA = 3.0                                # aile başındaki özellik satırında öğeler arası (.props span)

# Harf genişlikleri (1/100 mm): tablo yazısı (Instrument Sans 2,4 mm, 400, %87 genişlik) ve sütun başlığı (1,7 mm, büyük harf,
# harf aralığı dahil). Yayındaki sayfada tarayıcıda ölçüldü (6 Aralık 2026). Yazı tipi ya da boyu değişirse yeniden ölçülmeli;
# ölçü tutmazsa az verili tablolarda ad üç noktayla kesilir (tarayıcıda: td.nm a için scrollWidth > clientWidth).
_KAR_NM = {
    ' ': 41, '!': 52, '"': 67, '#': 139, '%': 131, '&': 154, "'": 31, '(': 71, ')': 70, '*': 79, '+': 131, ',': 44,
    '-': 73, '.': 44, '/': 70, '0': 131, '1': 131, '2': 131, '3': 131, '4': 131, '5': 131, '6': 131, '7': 131, '8': 131,
    '9': 131, ':': 54, ';': 54, '<': 131, '=': 131, '>': 131, '?': 101, '@': 190, 'A': 138, 'B': 121, 'C': 137, 'D': 144,
    'E': 119, 'F': 103, 'G': 141, 'H': 146, 'I': 55, 'J': 86, 'K': 137, 'L': 110, 'M': 187, 'N': 147, 'O': 146, 'P': 126,
    'Q': 150, 'R': 126, 'S': 116, 'T': 87, 'U': 132, 'V': 120, 'W': 186, 'X': 131, 'Y': 108, 'Z': 118, '[': 79, ']': 78,
    '_': 78, 'a': 105, 'b': 119, 'c': 99, 'd': 119, 'e': 103, 'f': 71, 'g': 121, 'h': 121, 'i': 47, 'j': 47, 'k': 107,
    'l': 52, 'm': 187, 'n': 121, 'o': 109, 'p': 119, 'q': 119, 'r': 76, 's': 90, 't': 78, 'u': 117, 'v': 108, 'w': 163,
    'x': 111, 'y': 108, 'z': 100, '®': 201, '°': 92, '²': 75, '³': 75, 'µ': 120, '·': 23, '½': 173, 'Â': 138, 'Ç': 137,
    'Î': 55, 'Ö': 146, '×': 131, 'Ø': 151, 'Û': 132, 'Ü': 132, 'â': 105, 'ç': 99, 'è': 103, 'é': 103, 'î': 51, 'ö': 109,
    'û': 117, 'ü': 117, 'Ğ': 147, 'ğ': 125, 'İ': 55, 'ı': 47, 'Ş': 121, 'ş': 94, '–': 87, '—': 146, '’': 34, '“': 74,
    '”': 71, '…': 141, '€': 138, '₺': 133, '™': 159}
_KAR_TH = {
    ' ': 40, '!': 49, '"': 70, '#': 111, '%': 103, '&': 122, "'": 42, '(': 63, ')': 64, '*': 69, '+': 103, ',': 45,
    '-': 59, '.': 45, '/': 65, '0': 103, '1': 103, '2': 103, '3': 103, '4': 103, '5': 103, '6': 103, '7': 103, '8': 103,
    '9': 103, ':': 49, ';': 49, '<': 103, '=': 103, '>': 103, '?': 83, '@': 131, 'A': 109, 'B': 98, 'C': 101, 'D': 109,
    'E': 97, 'F': 90, 'G': 105, 'H': 114, 'I': 51, 'J': 71, 'K': 110, 'L': 90, 'M': 144, 'N': 115, 'O': 106, 'P': 98,
    'Q': 114, 'R': 102, 'S': 94, 'T': 99, 'U': 107, 'V': 109, 'W': 154, 'X': 106, 'Y': 107, 'Z': 100, '[': 73, ']': 73,
    '_': 63, 'a': 109, 'b': 98, 'c': 101, 'd': 109, 'e': 97, 'f': 90, 'g': 105, 'h': 114, 'i': 51, 'j': 71, 'k': 110,
    'l': 90, 'm': 144, 'n': 115, 'o': 106, 'p': 98, 'q': 114, 'r': 102, 's': 94, 't': 99, 'u': 107, 'v': 109, 'w': 154,
    'x': 106, 'y': 107, 'z': 100, '®': 142, '°': 75, '²': 64, '³': 64, 'µ': 152, '·': 31, '½': 133, 'Â': 109, 'Ç': 101,
    'Î': 51, 'Ö': 106, '×': 103, 'Ø': 120, 'Û': 107, 'Ü': 107, 'â': 109, 'ç': 101, 'è': 96, 'é': 96, 'î': 51, 'ö': 106,
    'û': 107, 'ü': 107, 'Ğ': 116, 'ğ': 116, 'İ': 51, 'ı': 51, 'Ş': 99, 'ş': 99, '–': 72, '—': 113, '’': 44, '“': 72,
    '”': 74, '…': 117, '€': 111, '₺': 105, '™': 130}
KAR_KAT = {"nm": 1.0, "sk": 0.98, "n": 0.958, "b": 1.04, "small": 0.813, "sxn": 1.45, "h3": 1.6, "props": 1.12}


def yazi_w(s, stil="nm"):
    """Metnin basılı genişliği (mm), harf harf. stil: nm (ad), sk (stok kodu), n (sayı / değer), b, small, sxn, h3, props, th (başlık)."""
    t = _KAR_TH if stil == "th" else _KAR_NM
    return sum(t.get(ch, 131) for ch in str(s if s is not None else "")) * (1.0 if stil == "th" else KAR_KAT.get(stil, 1.0)) / 100.0


def icerik_w(c, stil=None):
    """Sütunun içeriği kadar genişliği: başlık ve en geniş değer + iç boşluk. Boş değer "—" olarak çizilir."""
    stil = stil or ("sk" if c.get("key") == "sku" else "n")
    w = max([yazi_w(c.get("head") or "", "th")] + [yazi_w(v if v not in (None, "") else DASH, stil) for v in c.get("vals") or []])
    return round(w + KADEME_PAY, 1)


def metin_sutunlarini_genislet(cols, photo_w, label_min):
    """Üç noktayla kesilecek metin sütunu (renk, ölçü metni …), etiket sütununun ihtiyacından artan yer kadar genişler.
    Etiket sütunu en uzun etiketin ölçülen genişliğinden (ve kendi alt sınırından) dar kalmaz: hiçbir etiket bu yüzden
    kesilmez ya da sarmaz. Artan yer yoksa sütun eskisi gibi COL_TEXT_MAX'ta kalır ve taşan kısım üç noktayla kesilir."""
    nm = next((c for c in cols if c.get("key") == "nm"), None)
    if nm is None or nm.get("sar"):
        return cols
    subs = [x for x in (nm.get("subs") or []) if x]
    etiket = max([yazi_w(nm.get("head") or "", "th")] + [yazi_w(v or DASH, "b" if subs else "nm") for v in nm.get("vals") or []] +
                 [yazi_w(x, "small") for x in subs]) + KADEME_PAY
    alt = max(etiket, BIRLESIK_ETIKET_MIN if any(c.get("th2") for c in cols) else label_min)
    artan = BODY_W - (photo_w + go_w() + sum(c["w"] for c in cols if c.get("w")) + alt)
    out = []
    for c in cols:
        if artan > 0 and c.get("cls") == "tx" and c.get("w"):
            eksik = max([yazi_w(v if v not in (None, "") else DASH, "n") for v in c.get("vals") or []] + [0]) + KADEME_PAY - c["w"]
            if eksik > 0:
                ek = min(eksik, artan)
                artan -= ek
                c = dict(c, w=round(c["w"] + ek, 1))
        out.append(c)
    return out


def bant_rengi(n):
    return UCLU_AILE[UCLU_BANT.get(n, "notr")]["--b-koyu"]


def tbant(n):
    """Harf bandı, renk ailesinin koyu rengiyle."""
    b = dict(BT.BANT.get(n) or BT.BANT[8])
    b["renk"] = bant_rengi(b["no"])
    return b


def bant_degiskenleri(n):
    """Bandın renk değişkenleri (--b-koyu, --b-koyu-yazi, --b-ana, --b-ton2, --b-ton1 ve türevleri)."""
    return dict(UCLU_AILE[UCLU_BANT.get(n, "notr")])


def bant_stil(n):
    """Sayfa ya da öğe style'ına eklenecek bant değişkenleri."""
    return ";" + ";".join(k + ":" + v for k, v in bant_degiskenleri(n).items())


def renk_css(kok=".pg"):
    """Sabit CSS değişkenleri."""
    return kok + "{" + ";".join(k + ":" + v for k, v in RENK_CSS.items()) + "}\n"


# ==========================================================================
# Temiz ürün görselleri (veri/kaynak/kapak_gorselleri.json; scripts/kapak_gorselleri.py çevrimdışı yazar)
# ==========================================================================
KAPAK_GORSEL_DOSYA = ROOT / "veri" / "kaynak" / "kapak_gorselleri.json"
_KG = {"mtime": None, "elenen": frozenset(), "temiz": frozenset(), "puan": {}}


def _kapak_gorsel_listesi():
    try:
        mt = KAPAK_GORSEL_DOSYA.stat().st_mtime
        if _KG["mtime"] != mt:
            j = json.loads(KAPAK_GORSEL_DOSYA.read_text(encoding="utf-8"))
            kap = [x for x in (j.get("kapak") or []) if isinstance(x, dict) and isinstance(x.get("handle"), str)
                   and isinstance(x.get("gorsel"), str)]
            el = frozenset(cdn_base(x.get("gorsel")) for x in (j.get("elenen") or []) if isinstance(x, dict) and isinstance(x.get("gorsel"), str))
            tz = frozenset(cdn_base(x.get("gorsel")) for x in (j.get("temiz") or []) + kap if isinstance(x, dict)
                           and isinstance(x.get("gorsel"), str))
            pn = {}
            for x in (j.get("temiz") or []) + kap:
                if isinstance(x, dict) and isinstance(x.get("gorsel"), str) and isinstance(x.get("puan"), (int, float)):
                    b = cdn_base(x["gorsel"])
                    pn[b] = max(pn.get(b, 0.0), float(x["puan"]))
            _KG.update(mtime=mt, elenen=el, temiz=tz, puan=pn)
    except Exception:
        _KG.update(mtime=None, elenen=frozenset(), temiz=frozenset(), puan={})
    return _KG


def temiz_puan(url):
    """Temiz kesik görselin ölçüm puanı (kapak_gorselleri.json > temiz > puan); bilinmiyorsa 0."""
    return _kapak_gorsel_listesi().get("puan", {}).get(cdn_base(url), 0.0)


def elenen_gorseller():
    """Ölçülüp dokulu / renkli zeminli bulunan ürün görselleri (CDN adresi, parametresiz)."""
    return _kapak_gorsel_listesi()["elenen"]


def temiz_kume():
    """Ölçülüp beyaz zeminde temiz kesik bulunan bütün ürün görselleri (CDN adresi, parametresiz)."""
    return _kapak_gorsel_listesi()["temiz"]


ATMOSFER_DOSYA = ROOT / "veri" / "kaynak" / "atmosfer_gorselleri.json"
_ATM = {"mtime": None, "liste": []}


def _atmosfer_listesi():
    try:
        mt = ATMOSFER_DOSYA.stat().st_mtime
        if _ATM["mtime"] != mt:
            j = json.loads(ATMOSFER_DOSYA.read_text(encoding="utf-8"))
            _ATM.update(mtime=mt, liste=[x for x in (j.get("gorseller") or []) if isinstance(x, dict) and isinstance(x.get("handle"), str)
                                         and isinstance(x.get("gorsel"), str)])
    except Exception:
        _ATM.update(mtime=None, liste=[])
    return _ATM["liste"]


FOTO_MIN_DPI = 120.0         # geniş fotoğraf yerlerinde (tür başlığı, bant açılışı, kapak, sipariş sayfası) baskıda en az çözünürlük


ACILIS_ALT_DPI = 90.0        # bant açılışının fotoğrafsız biçimi yok: bandın yeterli fotoğrafı yoksa en genişi, en az bu çözünürlükte


def foto_min_px(en, boy, oran=1.0, dpi=None):
    """en × boy mm yeri kenardan kenara dolduran fotoğrafın asıl dosyasının en az genişliği (px): yer fotoğraftan yatıksa genişlik,
    fotoğraf yerden yatıksa (yükseklikten kırpılmaz, yanlardan kırpılır) yükseklik × oran belirler."""
    return int(math.ceil(max(en, boy * (oran or 1.0)) / 25.4 * (dpi or FOTO_MIN_DPI)))


def foto_yeter(x, yer, dpi=None):
    """Listedeki atmosfer fotoğrafı (gen: asıl genişlik, px) bu yere (en, boy mm) yetecek kadar büyük mü. Ölçülmemişse yeter sayılır."""
    return yer is None or not isinstance(x.get("gen"), (int, float)) or x["gen"] >= foto_min_px(yer[0], yer[1], x.get("oran"), dpi)


def atmosfer_tur(sec, ctx, yer=None, dpi=None):
    """Bir türün atmosfer (ortam) fotoğrafları: [(url, handle)] puan sırasıyla; görsel ürünün görselleri arasında olmalı.
    yer: fotoğrafın konacağı (en, boy) mm; asıl dosyası bu yere küçük kalan (bulanık basılacak) fotoğraf atlanır."""
    tur = (sec.get("tur") if "tur" in sec else sec.get("ad")) or ""
    prods = getattr(ctx, "products", None) or {}
    out = []
    haric = atmosfer_haric()
    for x in _atmosfer_listesi():
        if x.get("tur") != tur or (x.get("puan") or 0) < ATMOSFER_MIN_PUAN or x["handle"] in haric or not foto_yeter(x, yer, dpi):
            continue
        p = prods.get(x["handle"])
        if isinstance(p, dict) and any(cdn_base(u) == cdn_base(x["gorsel"]) for u in (p.get("images") or []) if isinstance(u, str)):
            out.append((next(u for u in p["images"] if isinstance(u, str) and cdn_base(u) == cdn_base(x["gorsel"])), x["handle"]))
    return out


ATMOSFER_MIN_PUAN = 78.0     # bunun altındaki atmosfer fotoğrafları (grafik zeminli, beyaza yakın) kullanılmaz


def acilis_fotografi(secs, ctx, kullanilan):
    """Bant açılışının fotoğrafı: bandın türlerinden (kalabalık tür önce) kullanılmamış ve yere yeten ilk atmosfer fotoğrafı; bantta
    yeten yoksa kullanılmamışların en genişi (en az ACILIS_ALT_DPI). -> (url, handle) ya da None"""
    yer = (PAGE_W, acilis_foto_h(secs))
    sirali = sorted(secs, key=lambda s_: -sec_sayilari(s_)[1])
    for sec in sirali:
        for u, hd in atmosfer_tur(sec, ctx, yer):
            if cdn_base(u) not in kullanilan:
                return u, hd
    gen = {cdn_base(x["gorsel"]): x.get("gen") or 0 for x in _atmosfer_listesi()}
    kalan = [(u, hd) for sec in sirali for u, hd in atmosfer_tur(sec, ctx, yer, ACILIS_ALT_DPI) if cdn_base(u) not in kullanilan]
    return max(kalan, key=lambda t: gen.get(cdn_base(t[0]), 0), default=None)


def atmosfer_haric():
    """tasarim.json > "atmosfer" > "haric": atmosfer olarak kullanılmayacak ürünler (ör. ortam değil grafik zeminli görsel)."""
    a = _tasarim_ayar().get("atmosfer")
    h = a.get("haric") if isinstance(a, dict) else None
    return {x for x in h if isinstance(x, str)} if isinstance(h, list) else set()


def atmosfer_tum(ctx, yer=None):
    """Bütün geçerli atmosfer fotoğrafları (puan sırasıyla): [(url, handle, tür)]. yer: bkz. atmosfer_tur."""
    prods = getattr(ctx, "products", None) or {}
    out = []
    haric = atmosfer_haric()
    for x in _atmosfer_listesi():
        if (x.get("puan") or 0) < ATMOSFER_MIN_PUAN or x["handle"] in haric or not foto_yeter(x, yer):
            continue
        p = prods.get(x["handle"])
        u = next((u for u in (p.get("images") or []) if isinstance(u, str) and cdn_base(u) == cdn_base(x["gorsel"])), None) \
            if isinstance(p, dict) else None
        if u:
            out.append((u, x["handle"], x.get("tur") or ""))
    return out


def temiz_tur(sec, ctx, adet=5):
    """Bir türün beyaz zeminde temiz kesik ürün görselleri (ürünlerin ilk görseli, ölçülmüş): en büyük ailelerden, [(url, handle)]."""
    temiz = temiz_kume()
    prods = getattr(ctx, "products", None) or {}
    fams = []
    for g in sec.get("gruplar") or []:
        for l in g.get("yapraklar") or []:
            for f in l.get("aileler") or []:
                rs = rows_of(f)
                fams.append((len(rs), len(fams), rs))
    out, seen = [], set()
    for _n, _i, rs in sorted(fams, key=lambda t: (-t[0], t[1])):
        for r in rs:
            p = prods.get(r.get("handle"))
            imgs = [u for u in ((p or {}).get("images") or []) if isinstance(u, str) and "cdn.shopify.com" in u]
            u = imgs[0] if imgs else (p or {}).get("image")
            if isinstance(u, str) and cdn_base(u) in temiz and cdn_base(u) not in seen:
                seen.add(cdn_base(u))
                out.append((u, r.get("handle")))
                break
        if len(out) >= adet:
            break
    return out


# ==========================================================================
# QR (bayt kipi, hata düzeltme M, sürüm 1–40). site/qrcode.min.js (qrcodejs) ile aynı tablolar;
# maske seçimi ISO 18004 ceza kurallarıyla. Çıktı: satır başına bit tamsayıları.
# ==========================================================================
_QR_RS_M = [[1, 26, 16], [1, 44, 28], [1, 70, 44], [2, 50, 32], [2, 67, 43], [4, 43, 27], [4, 49, 31], [2, 60, 38, 2, 61, 39],
            [3, 58, 36, 2, 59, 37], [4, 69, 43, 1, 70, 44], [1, 80, 50, 4, 81, 51], [6, 58, 36, 2, 59, 37], [8, 59, 37, 1, 60, 38],
            [4, 64, 40, 5, 65, 41], [5, 65, 41, 5, 66, 42], [7, 73, 45, 3, 74, 46], [10, 74, 46, 1, 75, 47], [9, 69, 43, 4, 70, 44],
            [3, 70, 44, 11, 71, 45], [3, 67, 41, 13, 68, 42], [17, 68, 42], [17, 74, 46], [4, 75, 47, 14, 76, 48],
            [6, 73, 45, 14, 74, 46], [8, 75, 47, 13, 76, 48], [19, 74, 46, 4, 75, 47], [22, 73, 45, 3, 74, 46],
            [3, 73, 45, 23, 74, 46], [21, 73, 45, 7, 74, 46], [19, 75, 47, 10, 76, 48], [2, 74, 46, 29, 75, 47],
            [10, 74, 46, 23, 75, 47], [14, 74, 46, 21, 75, 47], [14, 74, 46, 23, 75, 47], [12, 75, 47, 26, 76, 48],
            [6, 75, 47, 34, 76, 48], [29, 74, 46, 14, 75, 47], [13, 74, 46, 32, 75, 47], [40, 75, 47, 7, 76, 48],
            [18, 75, 47, 31, 76, 48]]
_QR_ALIGN = [[], [6, 18], [6, 22], [6, 26], [6, 30], [6, 34], [6, 22, 38], [6, 24, 42], [6, 26, 46], [6, 28, 50], [6, 30, 54],
             [6, 32, 58], [6, 34, 62], [6, 26, 46, 66], [6, 26, 48, 70], [6, 26, 50, 74], [6, 30, 54, 78], [6, 30, 56, 82],
             [6, 30, 58, 86], [6, 34, 62, 90], [6, 28, 50, 72, 94], [6, 26, 50, 74, 98], [6, 30, 54, 78, 102],
             [6, 28, 54, 80, 106], [6, 32, 58, 84, 110], [6, 30, 58, 86, 114], [6, 34, 62, 90, 118], [6, 26, 50, 74, 98, 122],
             [6, 30, 54, 78, 102, 126], [6, 26, 52, 78, 104, 130], [6, 30, 56, 82, 108, 134], [6, 34, 60, 86, 112, 138],
             [6, 30, 58, 86, 114, 142], [6, 34, 62, 90, 118, 146], [6, 30, 54, 78, 102, 126, 150], [6, 24, 50, 76, 102, 128, 154],
             [6, 28, 54, 80, 106, 132, 158], [6, 32, 58, 84, 110, 136, 162], [6, 26, 54, 82, 110, 138, 166],
             [6, 30, 58, 86, 114, 142, 170]]
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]
_RS_GEN = {}
_QR_LAYOUT = {}


def _rs_gen(n):
    g = _RS_GEN.get(n)
    if g is None:
        g = [1]
        for i in range(n):
            ng = [0] * (len(g) + 1)
            for j, c in enumerate(g):
                ng[j] ^= c
                if c:
                    ng[j + 1] ^= _GF_EXP[_GF_LOG[c] + i]
            g = ng
        _RS_GEN[n] = g
    return g


def _rs_ecc(data, n):
    g = _rs_gen(n)
    res = list(data) + [0] * n
    for i in range(len(data)):
        c = res[i]
        if c:
            lc = _GF_LOG[c]
            for j in range(1, n + 1):
                if g[j]:
                    res[i + j] ^= _GF_EXP[lc + _GF_LOG[g[j]]]
    return res[len(data):]


def _bch(data, poly, bits):
    d = data << bits
    pl = poly.bit_length()
    while d.bit_length() >= pl:
        d ^= poly << (d.bit_length() - pl)
    return (data << bits) | d


def _qr_layout(v):
    """Sürüm v için işlev desenleri (maskesiz, biçim bilgisi hariç) ve veri modüllerinin yerleşim sırası."""
    lay = _QR_LAYOUT.get(v)
    if lay is not None:
        return lay
    n = 4 * v + 17
    m = [[None] * n for _ in range(n)]

    def finder(r0, c0):
        for r in range(-1, 8):
            for c in range(-1, 8):
                rr, cc = r0 + r, c0 + c
                if 0 <= rr < n and 0 <= cc < n:
                    m[rr][cc] = (0 <= r <= 6 and c in (0, 6)) or (0 <= c <= 6 and r in (0, 6)) or (2 <= r <= 4 and 2 <= c <= 4)

    finder(0, 0)
    finder(n - 7, 0)
    finder(0, n - 7)
    pos = _QR_ALIGN[v - 1]
    for r in pos:
        for c in pos:
            if m[r][c] is None:
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        m[r + dr][c + dc] = dr in (-2, 2) or dc in (-2, 2) or (dr == 0 and dc == 0)
    for i in range(8, n - 8):
        if m[i][6] is None:
            m[i][6] = i % 2 == 0
        if m[6][i] is None:
            m[6][i] = i % 2 == 0
    fmt_pos = []
    for i in range(15):
        a = (i, 8) if i < 6 else ((i + 1, 8) if i < 8 else (n - 15 + i, 8))
        b = (8, n - i - 1) if i < 8 else ((8, 15 - i) if i < 9 else (8, 15 - i - 1))
        fmt_pos.append((a, b))
        m[a[0]][a[1]] = False
        m[b[0]][b[1]] = False
    m[n - 8][8] = True
    if v >= 7:
        bits = _bch(v, 0x1F25, 12)
        for i in range(18):
            d = (bits >> i) & 1 == 1
            m[i // 3][i % 3 + n - 11] = d
            m[i % 3 + n - 11][i // 3] = d
    order = []
    row, inc = n - 1, -1
    col = n - 1
    while col > 0:
        if col == 6:
            col -= 1
        while True:
            for c in range(2):
                if m[row][col - c] is None:
                    order.append((row, col - c))
            row += inc
            if row < 0 or row >= n:
                row -= inc
                inc = -inc
                break
        col -= 2
    func = [sum(1 << c for c in range(n) if m[r][c]) for r in range(n)]
    dmask = [0] * n
    for r, c in order:
        dmask[r] |= 1 << c
    masks = []
    fns = [lambda i, j: (i + j) % 2 == 0, lambda i, j: i % 2 == 0, lambda i, j: j % 3 == 0, lambda i, j: (i + j) % 3 == 0,
           lambda i, j: (i // 2 + j // 3) % 2 == 0, lambda i, j: (i * j) % 2 + (i * j) % 3 == 0,
           lambda i, j: ((i * j) % 2 + (i * j) % 3) % 2 == 0, lambda i, j: ((i * j) % 3 + (i + j) % 2) % 2 == 0]
    for f in fns:
        masks.append([sum(1 << c for c in range(n) if f(r, c)) & dmask[r] for r in range(n)])
    lay = dict(n=n, func=func, order=order, masks=masks, fmt_pos=fmt_pos)
    _QR_LAYOUT[v] = lay
    return lay


def _qr_codewords(data, v):
    tab = _QR_RS_M[v - 1]
    blocks = []
    for k in range(0, len(tab), 3):
        blocks += [(tab[k + 1], tab[k + 2])] * tab[k]
    dcw = sum(d for _t, d in blocks)
    bits = []

    def put(val, n):
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    put(4, 4)
    put(len(data), 8 if v < 10 else 16)
    for b in data:
        put(b, 8)
    if len(bits) + 4 <= dcw * 8:
        put(0, 4)
    while len(bits) % 8:
        bits.append(0)
    buf = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0
    while len(buf) < dcw:
        buf.append(0xEC if pad % 2 == 0 else 0x11)
        pad += 1
    dat, ecc, off = [], [], 0
    for total, d in blocks:
        blk = buf[off:off + d]
        off += d
        dat.append(blk)
        ecc.append(_rs_ecc(blk, total - d))
    out = []
    for i in range(max(len(b) for b in dat)):
        for b in dat:
            if i < len(b):
                out.append(b[i])
    for i in range(max(len(b) for b in ecc)):
        for b in ecc:
            if i < len(b):
                out.append(b[i])
    return out


def _qr_penalty(rows, n):
    strs = [format(r, "0%db" % n)[::-1] for r in rows]
    cols = ["".join(s[c] for s in strs) for c in range(n)]
    p = 0
    run = re.compile(r"0{5,}|1{5,}")
    pat = re.compile(r"(?=(10111010000|00001011101))")
    for s in strs + cols:
        for mt in run.finditer(s):
            p += 3 + (len(mt.group(0)) - 5)
        p += 40 * len(pat.findall(s))
    full = (1 << (n - 1)) - 1
    for r in range(n - 1):
        a, b = rows[r], rows[r + 1]
        eq = ~(a ^ b) & ~(a ^ (a >> 1)) & ~(b ^ (b >> 1)) & full
        p += 3 * bin(eq).count("1")
    dark = sum(bin(r).count("1") for r in rows)
    p += 10 * int(abs(dark * 100.0 / (n * n) - 50) // 5)
    return p


def qr_matris(text, mask=None, surum=None):
    """Metin -> (n, satır tamsayıları [bit c = sütun c], maske). Sığmazsa None. (mask/surum: yalnız sınama için)"""
    data = text.encode("utf-8")
    v = None
    for ver in (range(1, 41) if surum is None else [surum]):
        tab = _QR_RS_M[ver - 1]
        dcw = sum(tab[k] * tab[k + 2] for k in range(0, len(tab), 3))
        if 4 + (8 if ver < 10 else 16) + 8 * len(data) <= dcw * 8:
            v = ver
            break
    if v is None:
        return None
    lay = _qr_layout(v)
    n = lay["n"]
    cw = _qr_codewords(data, v)
    raw = [0] * n
    for k, (r, c) in enumerate(lay["order"]):
        bi = k // 8
        if bi < len(cw) and (cw[bi] >> (7 - k % 8)) & 1:
            raw[r] |= 1 << c
    best = None
    for mk in (range(8) if mask is None else [mask]):
        fmt = _bch((0 << 3) | mk, 0x537, 10) ^ 0x5412          # M = 00
        rows = [lay["func"][r] | (raw[r] ^ lay["masks"][mk][r]) for r in range(n)]
        for i, (a, b) in enumerate(lay["fmt_pos"]):
            if (fmt >> i) & 1:
                rows[a[0]] |= 1 << a[1]
                rows[b[0]] |= 1 << b[1]
        sc = _qr_penalty(rows, n) if mask is None else 0
        if best is None or sc < best[0]:
            best = (sc, rows, mk)
    return n, best[1], best[2]


# ==========================================================================
# Görseller
# ==========================================================================
def cdn_base(url):
    """CDN adresinin boyut/biçim parametresiz hali (aynı görseli tanımak için)."""
    return _cdn_base(url) if isinstance(url, str) else ""


@functools.lru_cache(maxsize=16384)
def _cdn_base(url):
    base, _, q = url.partition("?")
    keep = [x for x in q.split("&") if x and not re.match(r"(?:width|height|format|crop)=", x)]
    return base + ("?" + "&".join(keep) if keep else "")


def cdn_url(url, width):
    base = cdn_base(url)
    return base + ("&" if "?" in base else "?") + "width=" + str(int(width))


def mm_px(mm):
    """Basılı ölçü (mm) için CDN genişliği: CSS pikseli × 3, 60'ın katına yuvarlanır, en çok 1200."""
    return int(min(1200, max(60, math.ceil(mm * 96 / 25.4 * 3 / 60.0) * 60)))


class Images:
    """Sayfadaki görseller: doğrudan cdn.shopify.com adresi (width parametresiyle), tembel yükleme."""

    def __init__(self, ctx=None):
        self.ctx = ctx
        self.sayfa = set()        # o anki sayfada çizilen görseller (cdn_base)

    def foto_attrs(self, url, handle=None):
        """Galeri öznitelikleri: ürünün bütün görselleri (en çok 8), adı ve mağaza adresi."""
        p = self.ctx.urun_bul(url, handle) if self.ctx is not None else None
        if p is None:
            return ' data-galeri="' + e(cdn_url(url, 1200)) + '"'
        ims = []
        for u in [url] + list(p.get("images") or []):
            if isinstance(u, str) and "cdn.shopify.com" in u and cdn_base(u) not in [cdn_base(x) for x in ims]:
                ims.append(u)
        ims = ims[:8]
        a = ' data-galeri="' + e("|".join(cdn_url(u, 1200) for u in ims)) + '"'
        if p.get("title"):
            a += ' data-baslik="' + e(p["title"]) + '"'
        if p.get("url"):
            a += ' data-url="' + e(p["url"]) + '"'
        return a

    def tag(self, url, cls, mm, style="", trim=False, handle=None):
        """mm: kutunun basılı ölçüsü (genişlik, yükseklik); görselin istenen genişliğini ve width/height'ı belirler."""
        st = ' style="' + style + '"' if style else ""
        if not (isinstance(url, str) and "cdn.shopify.com" in url):
            return '<span class="ph ph--yok ' + cls + '"' + st + ' aria-hidden="true"></span>'
        self.sayfa.add(cdn_base(url))
        w_mm, h_mm = mm
        px = mm_px(max(w_mm, h_mm))
        wa, ha = int(round(w_mm * 96 / 25.4)), int(round(h_mm * 96 / 25.4))
        if trim:
            cls += " kk"          # kırpılmamış: CDN görseli kenar boşluğuyla gelir (bkz. .opi.kk)
        # atmosfer v3 (sahip, 4 Aralık): ürün görsellerinin kutu zemini görüntüleyicide görselin kenarından örneklenir (site/zemin.js);
        # canvas okuyabilmek için CORS'lu istek (Shopify CDN her yanıtta Access-Control-Allow-Origin: * gönderir)
        if cls.split(" ")[0] in ZEMIN_SINIF:
            st += ' crossorigin="anonymous" data-zm=""'
        return ('<img class="ph foto ' + cls + '"' + st + ' src="' + e(cdn_url(url, px)) + '" width="' + str(wa) + '" height="' +
                str(ha) + '" alt="" loading="lazy" decoding="async"' + self.foto_attrs(url, handle) + '>')


# ==========================================================================
# Veri modeli: aile -> baş türü, bölümler (segment), sayfalama birimleri
# ==========================================================================
UNIT_RE = re.compile(r"^((?:Ø\s*)?\d[\d.,]*(?:\s*[x×/+\-–]\s*(?:Ø\s*)?\d[\d.,]*)*)\s*(mm|cm|kg|gr|g|ml|lt|l|kw|w|cl|mic|oz)\.?$", re.I)
UNIT_NAME = {"mm": "mm", "cm": "cm", "kg": "kg", "gr": "g", "g": "g", "ml": "ml", "lt": "lt", "l": "l", "kw": "kW",
             "w": "W", "cl": "cl", "mic": "mic", "oz": "oz"}
NUMERIC_RE = re.compile(r"^[Ø\d][\d.,x×/+\-– Ø%]*$")


def dims(v):
    return re.sub(r"\s*[x×]\s*", " × ", v)


def spec_column(label, values):
    """Bir teknik sütunu: ortak birimi başlığa taşır, değerleri sadeleştirir. (başlık, değerler, hizalama)"""
    vals = [(v or "").strip() if isinstance(v, str) or v is None else fmt_num(v) for v in values]
    present = [v for v in vals if v]
    head = label
    units = set()
    ok = bool(present)
    for v in present:
        m = UNIT_RE.match(v)
        if not m:
            ok = False
            break
        units.add(UNIT_NAME[m.group(2).lower()])
    if ok and len(units) == 1:
        u = units.pop()
        if not tr_lower(head).endswith(" " + tr_lower(u)):
            head = head + " " + u
        vals = [dims(UNIT_RE.match(v).group(1)) if v else "" for v in vals]
    else:
        vals = [dims(v) if re.match(r"^\d+(?:[.,]\d+)?\s*[x×]\s*\d", v) else v for v in vals]
    numeric = all(NUMERIC_RE.match(v) for v in vals if v) and any(vals)
    return head, vals, ("n" if numeric else "tx")


def col_width(head, vals, bold=False):
    n = max([len(v) for v in vals] + [0])
    w = max(len(head) * CH_HEAD, n * (CH_VAL * (1.2 if bold else 1.0))) + CELL_PAD
    return round(min(COL_SPEC_MAX, max(COL_SPEC_MIN, w)), 1)


_OLCU_ETIKET = ("hacim", "ağırlık", "agirlik", "net ağırlık", "net hacim", "gramaj", "net miktar")


def tek_deger_sutunu(label, vals, n_rows):
    """Atmosfer v2 (F.2): bütün satırlarda aynı (boş olmayan) hacim / ağırlık değeri taşıyan teknik sütun mu?"""
    if n_rows < 2 or not vals:
        return False
    v = [str(x).strip() if x not in (None, "") else "" for x in vals]
    if not v[0] or any(x != v[0] for x in v):
        return False
    lab = tr_lower(label or "").strip()
    return any(lab.startswith(k) for k in _OLCU_ETIKET)


def _olcu_anahtari(s):
    """'750 ml' / '750ml' / 'Net ağırlık: 750 ML' -> '750ml' (sayı + birim; bulunamazsa '')."""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(ml|cl|lt|l|kg|gr|g)\b", tr_lower(s or ""))
    if not m:
        return ""
    u = {"lt": "l", "gr": "g"}.get(m.group(2), m.group(2))
    return m.group(1).replace(",", ".") + u


def alt_satir_temizle(sub, size):
    """Atmosfer v2 (F.1): alt satırdaki 'Net ağırlık: …' parçası satırın hacim / ölçü değerini yineliyorsa atılır."""
    k = _olcu_anahtari(size)
    if not k:
        return sub
    out = []
    for parca in (sub or "").split(" · "):
        p = tr_lower(parca).strip()
        if p.startswith(("net ağırlık", "net agirlik", "net hacim", "hacim")) and _olcu_anahtari(parca) == k:
            continue
        out.append(parca)
    return " · ".join(out)


class Ctx:
    """Veri kaynakları: ürünler (handle), satırlar (id)."""

    def __init__(self, yapi, products, web=False, urun_kimlikleri=None):
        self.yapi = yapi
        self.web = web            # web liste görünümü: tablo genişliği sınırı yok (bkz. Family._fit)
        # Shopify ürün kimlikleri (eşitleme kaydından; bilinmiyorsa boş): varyantsız ürünün satırı ürün kimliğini taşır, o
        # kimlik varyant kimliği sayılmaz (bkz. varyant)
        self.urun_kimlikleri = frozenset(str(k) for k in (urun_kimlikleri or ()))
        products = [p for p in (products or []) if isinstance(p, dict)]
        self.products = {p.get("handle"): p for p in products if p.get("handle")}
        self.prow = {}
        self._by_img = None
        for p in products:
            for r in p.get("rows") or []:
                if isinstance(r, dict):
                    self.prow[str(r.get("id"))] = (p, r)

    def urun_bul(self, url, handle=None):
        """Görselin ait olduğu ürün: önce satırın handle'ı, sonra görsel adresinden."""
        if handle and handle in self.products:
            p = self.products[handle]
            if not url or cdn_base(url) in {cdn_base(u) for u in [p.get("image")] + list(p.get("images") or []) + [
                    r.get("image") for r in p.get("rows") or [] if isinstance(r, dict)] if u}:
                return p
        if self._by_img is None:
            self._by_img = {}
            for p in self.products.values():
                us = [p.get("image")] + list(p.get("images") or []) + [r.get("image") for r in p.get("rows") or [] if isinstance(r, dict)]
                for u in us:
                    if isinstance(u, str) and u:
                        self._by_img.setdefault(cdn_base(u), p)
        p = self._by_img.get(cdn_base(url)) if url else None
        if p is None and handle:
            p = self.products.get(handle)
        return p

    def box(self, row):
        pr = self.prow.get(str(row.get("id")))
        b = (pr[1].get("box") if pr else None) or {}
        cb = pr[1].get("caseBarcode") if pr else None
        return b.get("dims_cm"), b.get("gross_kg"), b.get("pallet_qty"), cb

    def product(self, row):
        return self.products.get(row.get("handle"))

    def varyant(self, row):
        """Satırın Shopify varyant kimliği (data-v) ya da None. Yalnız: kimlik ürün verisindeki bir satırın kimliği, yalnız
        rakam, ürün Shopify verisinden (source), ürün normalleştirmede yedeğe düşmemiş (_hata; satırı varyanttan değil) ve kimlik
        bilinen bir ürün kimliği değil (varyantsız ürünün tek satırı ürün kimliğini taşır)."""
        if not isinstance(row, dict):
            return None
        k = str(row.get("id") or "")
        pr = self.prow.get(k)
        if pr is None or not re.fullmatch(r"[0-9]+", k) or k in self.urun_kimlikleri:
            return None
        p = pr[0]
        if p.get("source") != "shopify" or p.get("_hata"):
            return None
        return k


def fmt_box_dims(v):
    if v in (None, ""):
        return ""
    if isinstance(v, (list, tuple)):
        return " × ".join(str(x).replace(".", ",") for x in v)
    v = re.sub(r"\s*\(?cm\)?\s*$", "", str(v), flags=re.I)
    return dims(v)


def fmt_num(v):
    if v in (None, ""):
        return ""
    if isinstance(v, float):
        return ("%g" % v).replace(".", ",")
    return str(v)


def axis_header(eksenler):
    """L: eksen adları ' · ' ile; ilki büyük harfle başlar."""
    names = [(a.get("ad") or "").strip() for a in eksenler or [] if (a.get("ad") or "").strip()]
    if not names:
        return None
    s = " · ".join([names[0]] + [tr_lower(n) for n in names[1:]])
    return s[:1].upper() + s[1:]


def quote_link(title):
    """K: baskılı ürünlerde teklif isteği WhatsApp'ta, hazır mesajla."""
    return ilt()["wa"] + "?text=" + urllib.parse.quote("Merhaba, " + title + " için teklif almak istiyorum.")


class Seg:
    """Aile başının altındaki bir tablo. kind: table | matrix."""

    def __init__(self, kind, units, cols=None, title=None, th_h=TH_H, photo=None, extra=None):
        self.kind, self.units, self.cols, self.title = kind, units, cols, title
        self.th_h, self.photo, self.extra = th_h, photo, extra or {}

    def start_over(self):
        return self.th_h + (TITLE_H if self.title else 0.0)

    def cont_over(self):
        return self.th_h

    def height(self):
        return self.start_over() + sum(u["h"] for u in self.units)


class HerSatir:
    """Atmosfer v3 (E): her gövde satırı birinci sütunda kendi kare görselini taşır; birleşik hücre yok. img_of: satır id -> görsel
    (bulunamazsa None: yer tutucu). box: kare görsel; satır yüksekliği ROW_H (G1 ürün satırında SROW_H)."""

    def __init__(self, img_of, box=None, row_h=None, satir=False):
        self.img_of = img_of
        self.box = PHOTO_BOX_1 if box is None else box
        self.col_w = self.box + 2.0
        self._h = ROW_H if row_h is None else row_h
        self.satir = satir          # satır düzeni (G1)

    def row_h(self, row):
        return self._h


def satir_gorselleri(fam, items, ek=None):
    """Atmosfer v3 (E): satır başına görsel kaynağı sırası: satırın görseli, alt grubun, ailenin, (föyde) kahraman görseli, ailede görseli
    olan ilk satırın görseli; hiçbiri yoksa None (yer tutucu). -> {satır id: url ya da None}"""
    def ok(u):
        return u if isinstance(u, str) and "cdn.shopify.com" in u else None
    ilk = next((ok(r.get("image")) for r in fam.rows if ok(r.get("image"))), None)
    out = {}
    for it in items:
        if it[0] != "row":
            continue
        r, sg = it[1], it[2]
        out[id(r)] = (ok(r.get("image")) or ok((sg or {}).get("gorsel")) or ok(fam.f.get("gorsel")) or ok(ek) or ilk)
    return out


BIRLESIK_ETIKET_MIN = 40.0   # T3: tek tabloda (ölçü ve ambalaj sütunları ana tabloda) etiket sütunu en az


ROW_SAR_H = 6.4              # T3: etiketi iki satıra saran satır en az (2 × 2,4 mm × 1,15 + pay)


def sarma_uygula(fam, seg):
    """T3: birleşik tabloda etiketi iki satıra saran satırların yüksekliği (sayfalama bununla yapılır)."""
    nm = next((c for c in seg.cols or [] if c["key"] == "nm"), None)
    sar = (nm or {}).get("sar") or ()
    for u in seg.units:
        if u["t"] == "u" and fam.row_index.get(id(u["row"])) in sar:
            u["h_ilk"] = u.get("h_ilk", u["h"])
            u["h"] = max(u["h_ilk"], ROW_SAR_H)
            u["sar"] = True
    return seg


def baslik_h(cols):
    """Tablo başlığının yüksekliği: birleşik tabloda (T3) iki satırlık başlık."""
    return TH2_H if any(c.get("th2") for c in cols or []) else TH_H


def iki_satir_genisligi(c):
    """T3: başlığı iki satıra saran sütunun genişliği: başlığın en dengeli iki satırlık bölünmesinin uzun yarısı ile en uzun değer."""
    sozcuk = (c.get("head") or "").split()
    bas = len(c.get("head") or "")
    for k in range(1, len(sozcuk)):
        bas = min(bas, max(len(" ".join(sozcuk[:k])), len(" ".join(sozcuk[k:]))))
    n = max([len(v or "") for v in c.get("vals") or []] + [0])
    w = max(bas * CH_HEAD, n * CH_VAL) + CELL_PAD
    return round(min(COL_TEXT_MAX if c.get("cls") == "tx" else COL_SPEC_MAX, max(COL_SPEC_MIN, w)), 1)


def fit_split(cols, photo_w, label_min=COL_LABEL_MIN, width=None, photo_w2=0.0):
    """F: boş sütun kuralı + sığdırma. Önce barkod düşer; yine sığmazsa tablo ikiye bölünür:
    ana tablo (stok kodu, etiket, sığan ilk teknik sütunlar) + 'Ölçü ve ambalaj' (stok kodu, etiket, kalanlar).
    width: tablo genişliği (varsayılan gövde, BODY_W)."""
    W = BODY_W if width is None else width
    # fiyat sütunu (fiyatlı düzen) zorunludur ve boştur: boş sütun kuralına girmez, genişliği her denemede ayrılır, her tablonun
    # (ana ve "Ölçü ve ambalaj") sonunda, bağlantı okundan önce durur
    fy = [c for c in cols if c["key"] == "fy"][:1]
    fy_w = sum(c["w"] for c in fy)
    cols = [c for c in cols if c["key"] != "fy" and (c["key"] == "nm" or any(v not in (None, "") for v in c["vals"]))]
    dropped = []
    main_, second_, dropped_ = _fit_split(cols, photo_w, label_min, width, photo_w2, W, fy_w, dropped)
    return main_ + fy, (second_ + fy if second_ is not None else None), dropped_


def _fit_split(cols, photo_w, label_min, width, photo_w2, W, fy_w, dropped):
    def width_(cs, pw, lm):
        return pw + go_w() + fy_w + sum(c["w"] for c in cs if c["w"]) + lm

    if width_(cols, photo_w, label_min) > W:
        bc = next((c for c in cols if c["key"] == "barcode"), None)
        if bc:
            cols.remove(bc)
            dropped.append(bc["head"])
    if width_(cols, photo_w, label_min) <= W:
        return cols, None, dropped
    if width is None:
        # T3: ikinci tablo ("Ölçü ve ambalaj") aynı satırları ikinci kez listeler. Önce tek tablo denenir: sütun başlıkları iki
        # satıra sarar (TH2_H), sütun genişliği en uzun değere ve başlığın iki satırlık yarısına göre; etiket sütunu en az BIRLESIK_ETIKET_MIN
        birlesik = [c if c["key"] in ("sku", "nm") else dict(c, w=iki_satir_genisligi(c), th2=True) for c in cols]
        if width_(birlesik, photo_w, BIRLESIK_ETIKET_MIN) <= W:
            # etiket kesilmez: tek satıra sığmayacağı tahmin edilen etiket ikinci satıra sarar (satırı ROW_SAR_H); satırların
            # dörtte birinden çoğu sarmak zorundaysa tek tablo yerine eskisi gibi iki tablo
            etiket_w = W - width_(birlesik, photo_w, 0.0)
            k = next(i for i, c in enumerate(birlesik) if c["key"] == "nm")
            sar = {i for i, v in enumerate(birlesik[k]["vals"]) if len(v or "") * CH_VAL + CELL_PAD > etiket_w}
            if len(sar) * 4 <= len(birlesik[k]["vals"]):
                birlesik[k] = dict(birlesik[k], sar=sar)
                return birlesik, None, dropped
    base = [c for c in cols if c["key"] in ("sku", "nm")]
    rest = [c for c in cols if c["key"] not in ("sku", "nm")]
    main = list(base)
    k = 0
    while k < len(rest) and rest[k]["key"] == "spec" and width_(main + [rest[k]], photo_w, label_min) <= W:
        main.append(rest[k])
        k += 1
    second = list(base) + rest[k:]
    while width_(second, photo_w2, SECOND_LABEL_MIN) > W and len(second) > len(base):
        dropped.append(second.pop()["head"])
    return main, second, dropped


class Family:
    def __init__(self, ctx, sec, grp, leaf, fam):
        self.ctx, self.sec, self.grp, self.leaf, self.f = ctx, sec, grp, leaf, fam
        self.title = fam.get("baslik") or ""
        self.brand = fam.get("marka") or ""
        self.kind = fam.get("sablon") or "liste"
        self.subs = fam.get("alt_gruplar") or []
        self.rows = rows_of(fam)
        self.items = []     # ('sg', sg) / ('row', row, sg)
        if self.subs:
            for sg in self.subs:
                self.items.append(("sg", sg))
                for r in sg.get("satirlar") or []:
                    self.items.append(("row", r, sg))
        else:
            for r in fam.get("satirlar") or []:
                self.items.append(("row", r, None))
        self.row_index = {id(r): i for i, r in enumerate(self.rows)}
        self.aciklama = (fam.get("aciklama") or "").strip()
        self.props = [(p.get("etiket"), p.get("deger")) for p in fam.get("ozellikler") or [] if p.get("deger")]
        # baskılı ürünlerde (türünde ya da aile adında "baskılı" geçen) "Mağazada gör" yerine WhatsApp'ta teklif
        self.quote = "baskili" in slug(sec.get("ad") or "") or "baskili" in slug(fam.get("baslik") or "")
        turu = fam.get("aile_turu")
        if self.quote:
            self.qr = quote_link(self.title)
        elif turu in ("marka_koleksiyonu", "kardes", "karma") or not self.rows:
            self.qr = search_url(self.title)
        else:
            self.qr = with_utm(self.rows[0].get("url") or SITE, "qr")
        self.qr_label = "Teklif al" if self.quote else "Mağazada gör"
        self.aile_id = fam.get("id") or slug(self.title) or "aile"
        self.anchor = "f-" + re.sub(r"[^a-z0-9-]+", "-", self.aile_id.lower())[:120]
        self.dropped = []
        self.segs = []
        if len(self.rows) == 1 and self.kind in ("liste", "vitrin"):
            self.layout = "single"
            self._single()
        elif self.kind == "teknik" and not self._is_finish_family():
            self.layout = "liste"            # G: farklı ürünlerden teknik koleksiyon
            self._liste(teknik=True)
        elif self.kind == "teknik" and len(key_figures(self.rows, self.props)) < 2:
            self.layout = "liste"            # atmosfer v2 (D.4): kahraman bloklu föy yalnız gerçek makinelerde (en az iki ana değer)
            self._liste(teknik=True)
        elif self.kind == "teknik":
            self.layout = "teknik"
            self._teknik()
        elif self.kind == "vitrin":
            self.layout = "satir"
            self._satir()
        else:
            self.layout = "liste"
            self._liste()
        self._head()
        # v3 (H.2): aile QR'ı yalnız qr_esik ve üstü satırlı ailelerde (tek ürün satırında yok)
        self.qr_goster = len(self.rows) >= 6 and self.layout != "single"
        self._bas_h0 = self.head_h
        self.head_h = aile_basi_v3(self)     # çizgili baş; tam başın yüksekliği genişliğe göre
        # veriye göre kademe: yarim / orta / tam (bkz. YARIM_W). Liste görünümünde hep tam.
        self.kademe, self.yarim, self.orta, self.kademe_need = "tam", False, False, None
        if not ctx.web:
            try:
                self.kademe_uygula(self._kademe_olc())
            except Exception as ex:
                self.kademe_uygula("tam")
                yedek_say("kademe", fam.get("id") if isinstance(fam, dict) else "", ex)

    def href(self, row):
        return quote_link(self.title) if self.quote else with_utm(row.get("url") or SITE, "pdf")

    def img_handle(self, url):
        """Aile/alt grup görselinin hangi satırın ürününe ait olduğu (galeri için); bulunamazsa ilk satırın ürünü."""
        b = cdn_base(url)
        for r in self.rows:
            if cdn_base(r.get("image")) == b:
                return r.get("handle")
        return None

    def _fit(self, cols, photo_w, label_min=COL_LABEL_MIN):
        """Web görünümünde sayfa genişliği sınırı yok: her zaman tek tablo, düşen sütun yok. v3: ikinci tablo da görsel sütunu taşır.
        Fiyatlı düzende fiyat sütunu burada eklenir (her satırlı tablo bu yoldan geçer)."""
        cols = fiyat_ekle(cols)
        if self.ctx.web:
            return fit_split(cols, -1e9, label_min)
        main, second, dropped = fit_split(cols, photo_w, label_min, photo_w2=photo_w)
        main = metin_sutunlarini_genislet(main, photo_w, label_min)
        return main, second, dropped

    # ---- G: alt gruplar aynı makinenin kaplamaları mı?
    def _is_finish_family(self):
        if not self.subs:
            return True
        base = [(r.get("teknik") or {}) for r in self.subs[0].get("satirlar") or []]
        for sg in self.subs[1:]:
            other = [(r.get("teknik") or {}) for r in sg.get("satirlar") or []]
            if len(other) != len(base) or any(a != b for a, b in zip(base, other)) or not base:
                return False
        return len(self.subs) > 1

    # ---- baş türü
    def _head(self):
        if self.layout == "single":
            self.head, self.head_h = "single", SINGLE_H
            return
        if self.layout == "teknik":
            self.head, self.head_h = "hero", HERO_H
            return
        # v3 (H.1): değeri aile adında geçen özellik atılır ("… şurupları, 750 ml" + "Hacim 750 ml"); açıklaması ve özelliği
        # kalmayan aile küçük başla
        ad = re.sub(r"\s+", "", tr_lower(self.title))
        self.props = [(k, v) for k, v in self.props if not (v and re.sub(r"\s+", "", tr_lower(str(v))) in ad)]
        # atmosfer v2 (A.1): aile başında görsel yok; baş yalnız full ya da compact
        self.head, self.head_h = ("full", HEAD_FULL_H) if self.aciklama or self.props else ("compact", HEAD_COMPACT_H)

    # ---- E: tek satırlı aile
    def _single(self):
        r = self.rows[0]
        self.single_img = r.get("image") or self.f.get("gorsel")
        bits = []
        lab = label_of(r)
        if lab and tr_lower(lab) not in tr_lower(self.title):
            bits.append(("Çeşit", lab))
        if r.get("sku"):
            bits.append(("Stok kodu", r["sku"]))
        for k, v in (r.get("teknik") or {}).items():
            if v and len(str(v)) <= 40:
                bits.append((k, str(v)))
        if r.get("packSize") not in (None, "", 1):
            bits.append(("Paket içi", fmt_num(r["packSize"])))
        if r.get("caseSize"):
            u = r.get("caseUnit")
            bits.append(("Koli içi", fmt_num(r["caseSize"]) + " " + (u if u and u != "adet" else "adet")))
        if r.get("barcode"):
            bits.append(("Barkod", r["barcode"]))
        self.single_bits = bits + [p for p in self.props if p not in bits]

    # ---- liste (ve G'deki teknik koleksiyonlar)
    def _liste(self, teknik=False):
        rows = self.rows
        ctx = self.ctx
        img_of = satir_gorselleri(self, self.items)
        # sütunlar
        spec_labels = list(self.f.get("tablo_sutunlari") or [])
        caseq_label = next((l for l in spec_labels if tr_lower(l).startswith("koli içi")), None)
        boxdim_label = next((l for l in spec_labels if tr_lower(l).startswith("koli ebat")), None)
        spec_labels = [l for l in spec_labels if l not in (caseq_label, boxdim_label)]
        eks = self.f.get("eksenler") or next((sg.get("eksenler") for sg in self.subs if sg.get("eksenler")), None) or []
        nm_head = "Model" if teknik else (axis_header(eks) or "Ölçü · çeşit")
        cols = []
        sku_vals = [r.get("sku") or "" for r in rows]
        cols.append(dict(key="sku", head="Stok kodu", w=max(16.0, col_width("Stok kodu", sku_vals, True)), cls="sk",
                         vals=sku_vals, must=True))
        cols.append(dict(key="nm", head=nm_head, w=None, cls="nm", vals=[label_of(r) for r in rows], must=True))
        for l in spec_labels:
            ham = [(r.get("teknik") or {}).get(l) for r in rows]
            if tek_deger_sutunu(l, ham, len(rows)):
                # atmosfer v2 (F.2): bütün satırlarda aynı hacim / ağırlık sütun olarak yinelenmez, aile başına çıkar
                v = str(ham[0]).strip()
                if l not in {k for k, _ in self.props}:
                    self.props = [(l, v)] + self.props
                    self.tasinan = getattr(self, "tasinan", 0) + 1
                continue
            h, vals, al = spec_column(l, ham)
            w = min(COL_TEXT_MAX, col_width(h, vals)) if al == "tx" else col_width(h, vals)
            cols.append(dict(key="spec", head=h, w=w, cls=al, vals=vals, must=False))
        if not teknik:
            pack_vals = [fmt_num(r.get("packSize")) for r in rows]
            case_vals, unit_used = [], False
            for r in rows:
                c = r.get("caseSize")
                if c in (None, "") and caseq_label:
                    c = (r.get("teknik") or {}).get(caseq_label)
                u = r.get("caseUnit")
                v = fmt_num(c)
                if v and u and u != "adet":
                    v += " " + u
                    unit_used = True
                case_vals.append(v)
            # C: bütün satırlarda aynı paket/koli içi -> sütun yerine özellik satırı
            extra_props = []
            if len(rows) > 1 and all(pack_vals) and len(set(pack_vals)) == 1:
                if pack_vals[0] != "1":
                    extra_props.append(("Paket içi", pack_vals[0]))
                pack_vals = [""] * len(rows)
            if len(rows) > 1 and all(case_vals) and len(set(case_vals)) == 1:
                v = case_vals[0]
                extra_props.append(("Koli içi", v if unit_used else v + " adet"))
                case_vals = [""] * len(rows)
            yeni = [p for p in extra_props if p[0] not in {k for k, _ in self.props}]
            # iki sütunlu akıştaki aile başında en çok 3 özellik: sütun yerine başa çıkan değerler önce gelir (yoksa sayfadan kaybolurlar)
            n_t = getattr(self, "tasinan", 0)
            self.props = self.props[:n_t] + yeni + self.props[n_t:]
            self.tasinan = n_t + len(yeni)
            cols.append(dict(key="pack", head="Paket içi", w=COL_PACK, cls="n", vals=pack_vals, must=True))
            cols.append(dict(key="case", head="Koli içi", w=COL_CASE_UNIT if unit_used else COL_CASE, cls="n", vals=case_vals, must=True))
            bd, bk = [], []
            for r in rows:
                d, kg, _pal, _cb = ctx.box(r)
                if not d and boxdim_label:
                    d = (r.get("teknik") or {}).get(boxdim_label)
                bd.append(fmt_box_dims(d))
                bk.append(fmt_num(kg))
            cols.append(dict(key="boxd", head="Koli ebatı cm", w=COL_BOXDIM, cls="n", vals=bd, must=False))
            cols.append(dict(key="boxkg", head="Koli kg", w=COL_BOXKG, cls="n", vals=bk, must=False))
            cols.append(dict(key="barcode", head="Barkod", w=COL_BARCODE, cls="n", vals=[r.get("barcode") or "" for r in rows], must=False))
        # A: eksenli alt gruplar / aile -> matris; geri kalanlar liste
        holders = [(sg, sg.get("satirlar") or []) for sg in self.subs] if self.subs else [(None, self.f.get("satirlar") or [])]
        matrices = {}
        for sg, rs in holders:
            mx = build_matrix((sg or self.f).get("eksenler") or [], rs, img_of, self)
            if mx:
                matrices[id(sg) if sg else 0] = mx
        photo = HerSatir(img_of)
        self.ham_cols = (cols, photo.col_w)      # dar denemesi aynı sütun kümesiyle (A.3/2)
        main, second, dropped = self._fit(cols, photo.col_w, COL_LABEL_MIN)
        self.dropped = dropped
        self.cols = main
        # bölümleri kur
        pending = []      # ardışık liste öğeleri

        def flush_list():
            if not pending:
                return
            its = list(pending)
            pending.clear()
            self.segs.append(sarma_uygula(self, Seg("table", list_units(its, photo), cols=main, photo=photo, th_h=baslik_h(main))))
            if second is not None:
                p2 = photo       # v3 (E): ikinci tablo da aynı satır görsellerini taşır
                self.segs.append(Seg("table", list_units(its, p2), cols=second, title="Ölçü ve ambalaj", photo=p2))

        for sg, rs in holders:
            key = id(sg) if sg else 0
            if key in matrices:
                flush_list()
                self.segs.append(matrices[key])
            else:
                if sg is not None:
                    pending.append(("sg", sg))
                for r in rs:
                    pending.append(("row", r, sg))
        flush_list()
        # ikinci tablo bir alt gruptan fazlasını kapsıyorsa önce ana tablo bütünüyle, sonra ikinci tablo
        if second is not None:
            firsts = [s for s in self.segs if s.title is None]
            seconds = [s for s in self.segs if s.title]
            self.segs = firsts + seconds

    # ---- satır düzeni (yapıdaki şablon adı "vitrin": tek varyantlı kardeşler)
    def _satir(self):
        if self.subs:
            self.parts = [(sg, list(sg.get("satirlar") or [])) for sg in self.subs]
        else:
            self.parts = [(None, list(self.f.get("satirlar") or []))]
        cols, photo = self._satir_sutunlari()
        self.segs = []
        for sg, rs in self.parts:
            items = ([("sg", sg)] if sg is not None else []) + [("row", r, sg) for r in rs]
            self.segs.append(Seg("table", list_units(items, photo), cols=cols, photo=photo, extra={"satir": True}))

    def _kisa_maddeler(self, r):
        """Ürünün ilk iki kısa maddesi (alt satır için)."""
        p = self.ctx.product(r)
        b = [x for x in (p.get("bullets") if p else []) or [] if x and len(x) < 26][:2]
        return " · ".join(sentence(x) for x in b)

    def _satir_sutunlari(self):
        """E: satır düzeninin sütunları: stok kodu, ürün (ad + alt satır), hacim/ölçü, koli içi, barkod (+ bağlantı)."""
        rows = self.rows
        names, subs, sizes = [], [], []
        size_fam = size_of(self.title)
        for r in rows:
            sg = next((s for s, rs in self.parts if any(x is r for x in rs)), None)
            size = (size_of(sg.get("baslik") or "") if sg else None) or size_fam
            alt = (r.get("alt_etiket") or "").strip()
            sub = alt or self._kisa_maddeler(r)
            if not size and alt and UNIT_RE.match(alt):
                size = alt
                if sub == alt:
                    sub = self._kisa_maddeler(r)
            if sub:
                sub = alt_satir_temizle(sub, size)      # atmosfer v2 (F.1): alt satır ölçüyü yinelemez
            if sub and tr_lower(sub).strip() == tr_lower(r.get("etiket") or "").strip():
                sub = ""                                # v3 (H.10): alt satır adın birebir aynısıysa yazılmaz
            names.append(r.get("etiket") or "")
            subs.append(sub)
            sizes.append(size or "")
        self.row_size = {id(r): s_ for r, s_ in zip(rows, sizes)}
        units = {UNIT_NAME.get(m.group(2).lower()) for m in (UNIT_RE.match(v) for v in sizes if v) if m}
        sh = "Hacim" if units and units <= {"ml", "l", "lt", "cl"} else ("Ağırlık" if units and units <= {"g", "kg"} else "Ölçü")
        if len(rows) > 1 and sizes[0] and all(v == sizes[0] for v in sizes):
            # atmosfer v2 (F.2): bütün satırlarda aynı hacim / ağırlık sütun olarak yinelenmez, aile başının özellik satırına çıkar
            if sh not in {k for k, _ in self.props}:
                self.props = [(sh, sizes[0])] + self.props
                self.tasinan = getattr(self, "tasinan", 0) + 1
            sizes = [""] * len(rows)
        h, svals, al = spec_column(sh, sizes)
        sku_vals = [r.get("sku") or "" for r in rows]
        case_vals = []
        for r in rows:
            v = fmt_num(r.get("caseSize"))
            u = r.get("caseUnit")
            case_vals.append(v + (" " + u if v and u and u != "adet" else ""))
        cols = [dict(key="sku", head="Stok kodu", w=max(16.0, col_width("Stok kodu", sku_vals, True)), cls="sk", vals=sku_vals, must=True),
                dict(key="nm", head="Ürün", w=None, cls="nm", vals=names, subs=subs, must=True),
                dict(key="spec", head=h, w=col_width(h, svals), cls=al, vals=svals, must=False),
                dict(key="case", head="Koli içi", w=COL_CASE_UNIT if any(" " in v for v in case_vals) else COL_CASE, cls="n", vals=case_vals, must=True),
                dict(key="barcode", head="Barkod", w=COL_BARCODE, cls="n", vals=[r.get("barcode") or "" for r in rows], must=False)]
        photo = HerSatir(satir_gorselleri(self, [("row", r, sg) for sg, rs in self.parts for r in rs]), box=SROW_IMG, row_h=SROW_H,
                         satir=True)
        main, _second, dropped = self._fit(cols, photo.col_w, 50.0)
        self.dropped = dropped
        self.cols = main
        self.ham_cols = (cols, photo.col_w)        # dar denemesi aynı sütun kümesiyle (A.3/2)
        return main, photo

    # ---- veriye göre kademe
    def _kademe_olc(self):
        """Ailenin tablosunun istediği genişlik (ad kesilmeden, sütunlar içeriği kadar) -> "yarim" | "orta" | "tam".
        Ölçülen sütun genişlikleri seg._kd_cols / seg._kd_w olarak saklanır; kademe_uygula bunları tabloya yazar."""
        bas_w = yazi_w(self.title, "h3") + (15.0 if self.qr_goster else 0.0)
        if self.layout == "single":
            if not self.single_img or self.quote:
                return "tam"
            deger = sum(yazi_w(str(a) + " " + str(v), "props") for a, v in self.single_bits) + OZELLIK_ARA * max(0, len(self.single_bits) - 1)
            # fiyatlı düzende ad satırının sonunda fiyat yeri (COL_PRICE) ve sepet düğmesi (COL_CART): ad kesilmesin diye yarım
            # genişlik ölçüsüne girer
            self.kademe_need = SXI + 3.0 + max(yazi_w(self.title, "sxn") + 6.0 + ((COL_PRICE + COL_CART) if fiyatli() else 0.0), deger)
            return "yarim" if self.kademe_need <= YARIM_W else "tam"
        if self.layout not in ("liste", "satir") or self.dropped or not self.segs:
            return "tam"
        need, gorsel, matris = 0.0, False, False
        for s in self.segs:
            if s.title:
                return "tam"
            pw = s.photo.col_w if s.photo is not None else 0.0
            if s.photo is not None and any(s.photo.img_of.get(id(u.get("row"))) for u in s.units if u["t"] == "u" and u.get("row") is not None):
                gorsel = True
            if s.kind == "table":
                if any(c.get("th2") or c.get("sar") for c in s.cols):
                    return "tam"
                cols, w = [], pw + go_w()
                for c in s.cols:
                    if c["key"] == "nm":
                        subs = [x for x in (c.get("subs") or []) if x]
                        ad = max([yazi_w(c["head"], "th")] + [yazi_w(v or DASH, "b" if subs else "nm") for v in c["vals"]] +
                                 [yazi_w(x, "small") for x in subs]) + KADEME_PAY
                        w += ad
                        cols.append(c)
                    elif c["key"] == "fy":
                        w += c["w"]                       # fiyat sütunu: içeriği sonradan gelir, genişliği sabit
                        cols.append(c)
                    else:
                        cw = icerik_w(c)
                        if c.get("cls") == "tx" and c.get("w"):
                            cw = min(cw, c["w"])          # metin sütunu bugünkü gibi üç noktayla kesilebilir
                        w += cw
                        cols.append(dict(c, w=cw))
                s._kd_cols, s._tam_cols = cols, s.cols
            elif s.kind == "matrix":
                x = s.extra
                if x.get("two_level"):
                    return "tam"
                ws = []
                for k in x["col_keys"]:
                    skus = [(cells.get(k) or {}).get("sku") or "" for _v, cells in (u["mrow"] for u in s.units)]
                    ws.append(round(max([9.0, yazi_w(k[-1], "th") + KADEME_PAY] + [yazi_w(v, "sk") + KADEME_PAY for v in skus if v]), 1))
                pw = PHOTO_BOX_1 + 2.0
                w = pw + sum(ws) + max([yazi_w(x.get("row_axis") or "", "th")] + [yazi_w(u["mrow"][0], "nm") for u in s.units]) + KADEME_PAY
                s._kd_w, s._tam_w = ws, x["widths"]
                matris = True
            else:
                return "tam"
            need = max(need, w)
        self.kademe_need = round(need, 1)
        # yarım genişlikteki başta özellik satırı kesilmemeli, öğe düşmemeli (dar başta en çok 3 öğe çizilir)
        ozl_w = sum(yazi_w(str(a) + " " + str(v), "props") for a, v in self.props) + OZELLIK_ARA * max(0, len(self.props) - 1)
        if need <= YARIM_W and bas_w <= YARIM_W and len(self.props) <= 3 and ozl_w <= YARIM_W - (15.0 if self.qr_goster else 0.0):
            return "yarim"
        if need <= ORTA_W and self.orta_uygun(ORTA_MIN_SATIR) and not matris:
            return "orta"
        return "tam"

    def orta_uygun(self, enaz):
        """Orta kademe (görsel + tablo): tek tablo, en az bir satırda görsel, en az 'enaz' satır."""
        if self.layout not in ("liste", "satir") or len(self.segs) != 1 or self.segs[0].kind != "table" or len(self.rows) < enaz:
            return False
        s = self.segs[0]
        return s.photo is not None and any(s.photo.img_of.get(id(u.get("row"))) for u in s.units if u["t"] == "u" and u.get("row") is not None)

    def kademe_uygula(self, kd):
        """Kademeyi aileye yazar: yarım ve ortada sütunlar içeriği kadar (ad sütunu kalan yeri alır), yarımda baş yarım genişlikte."""
        self.kademe, self.yarim, self.orta = kd, kd == "yarim", kd == "orta"
        for s in self.segs:
            if hasattr(s, "_kd_cols"):
                s.cols = s._kd_cols if kd in ("yarim", "orta") else s._tam_cols
            if hasattr(s, "_kd_w"):
                s.extra["widths"] = s._kd_w if kd == "yarim" else s._tam_w
        if self.segs and self.segs[0].kind == "table" and self.layout != "single":
            self.cols = self.segs[0].cols
        self.head_h = self._bas_h0
        self.head_h = aile_basi_v3(self)

    def bas_tam_genislik(self):
        """Tek aileli iki sütunlu akış: tablolar yarım genişlikte kalır, baş tam genişlikte çizilir."""
        self.yarim = False
        self.head_h = self._bas_h0
        self.head_h = aile_basi_v3(self)

    # ---- teknik föy (tek makine ya da aynı makinenin kaplamaları)
    def _teknik(self):
        rows = self.rows
        labels = list(self.f.get("tablo_sutunlari") or [])
        cols = [dict(key="sku", head="Stok kodu", w=max(16.0, col_width("Stok kodu", [r.get("sku") or "" for r in rows], True)),
                     cls="sk", vals=[r.get("sku") or "" for r in rows], must=True),
                dict(key="nm", head="Model", w=None, cls="nm", vals=[label_of(r) for r in rows], must=True)]
        for l in labels:
            h, vals, al = spec_column(l, [(r.get("teknik") or {}).get(l) for r in rows])
            cols.append(dict(key="spec", head=h, w=col_width(h, vals), cls=al, vals=vals, must=False))
        first_sg = self.subs[0] if self.subs else None
        self.hero_img = (first_sg.get("gorsel") if first_sg else None) or self.f.get("gorsel") or (rows[0].get("image") if rows else None)
        # v3 (E): föyün tabloları da her satırda kendi kare görselini taşır (alt grup satırında görsel yok)
        tp = HerSatir(satir_gorselleri(self, self.items, self.hero_img))
        main, second, self.dropped = self._fit(cols, tp.col_w, label_min=30.0)
        self.cols = main
        self.segs = [sarma_uygula(self, Seg("table", list_units(self.items, tp), cols=main, title="Teknik özellikler", photo=tp, th_h=baslik_h(main)))]
        if second is not None:
            self.segs.append(Seg("table", list_units(self.items, tp), cols=second, title="Ölçü ve ambalaj", photo=tp))
        bd, bk, bp, cb = [], [], [], []
        for r in rows:
            d, kg, pal, c = self.ctx.box(r)
            bd.append(fmt_box_dims(d))
            bk.append(fmt_num(kg))
            bp.append(fmt_num(pal))
            cb.append(c or "")
        if any(bd + bk + bp + cb):
            pc = [cols[0], cols[1],
                  dict(key="boxd", head="Koli ebatı cm", w=COL_BOXDIM + 6, cls="n", vals=bd, must=False),
                  dict(key="boxkg", head="Brüt kg", w=16.0, cls="n", vals=bk, must=False),
                  dict(key="pal", head="Palet içi", w=16.0, cls="n", vals=bp, must=False),
                  dict(key="cb", head="Koli barkodu", w=COL_BARCODE + 1, cls="n", vals=cb, must=False)]
            pcols, _s, _d = self._fit(pc, tp.col_w, label_min=30.0)
            self.segs.append(Seg("table", list_units([("row", r, None) for r in rows], tp), cols=pcols, title="Ambalaj ve lojistik", photo=tp))
        p0 = self.ctx.product(rows[0]) if rows else None
        intro = self.aciklama
        if not intro and p0:
            intro = (p0.get("description") or "").strip()
        self.intro = clip(intro, 260)
        self.figures = key_figures(rows, self.props)
        bullets = [b for b in (p0.get("bullets") if p0 else []) or [] if b and len(b) <= 40][:6]
        for k, v in self.props:
            if len(bullets) >= 6:
                break
            bullets.append(k + " " + v)
        self.bullets = bullets[:6]


def list_units(items, photo):
    units = []
    for it in items:
        if it[0] == "sg":
            units.append(dict(t="sg", h=SG_H, w=0, sg=it[1]))
        else:
            units.append(dict(t="u", h=photo.row_h(it[1]), w=1, row=it[1], sg=it[2]))
    return units


def build_matrix(eksenler, rows, img_of, fam):
    """A: iki ya da daha çok eksenli, en az 12 satırlı ve çapraz çarpımın ≥ %75'ini dolduran grup -> matris.
    Fiyatlı düzende matris yok (hücrede fiyata yer yok): grup satırlı tablo olur."""
    if fiyatli():
        return None
    allx = list(eksenler or [])
    if len(rows) < MATRIX_MIN_ROWS or any(len(r.get("eksen") or []) != len(allx) for r in rows):
        return None
    keep_idx = [i for i, a in enumerate(allx) if len(a.get("degerler") or []) >= 2]   # tek değerli eksen sayılmaz
    eks = [allx[i] for i in keep_idx]
    if len(eks) < 2:
        return None
    rows = [dict(r, eksen=[r["eksen"][i] for i in keep_idx], _src=r) for r in rows]
    cross = 1
    for a in eks:
        cross *= len(a["degerler"])
    combos = {tuple(r["eksen"]) for r in rows}
    if len(combos) / float(cross) < MATRIX_COVER:
        return None
    ri = max(range(len(eks)), key=lambda i: (len(eks[i]["degerler"]), -i))
    ci = [i for i in range(len(eks)) if i != ri]
    if len(ci) > 2:
        return None
    col_keys = [()]
    for i in ci:
        col_keys = [k + (v,) for k in col_keys for v in eks[i]["degerler"]]
    present = {tuple(r["eksen"][i] for i in ci) for r in rows}
    col_keys = [k for k in col_keys if k in present]
    if len(col_keys) > MATRIX_MAX_COLS:
        return None
    grid = {}
    for r in rows:
        key = (r["eksen"][ri], tuple(r["eksen"][i] for i in ci))
        if key in grid:
            return None          # aynı hücreye iki satır düşüyor: matris satır gizler, liste kalsın
        grid[key] = r["_src"]
    rvals = [v for v in eks[ri]["degerler"] if any((v, k) in grid for k in col_keys)]
    if sum(1 for v in rvals for k in col_keys if (v, k) in grid) != len(rows):
        return None              # eksen değer listesinde olmayan satır var: hiçbir satır düşmesin
    photos = {}
    for v in rvals:
        for k in col_keys:
            r = grid.get((v, k))
            if r is not None and r.get("image"):
                photos[v] = r["image"]
                break
    # v3 (E): matriste her satır görsel taşır: satır ekseninin görseli, yoksa satırların (alt grup / aile) görseli, yoksa yer tutucu
    for v in rvals:
        if v not in photos:
            photos[v] = next(((img_of or {}).get(id(grid[(v, k)])) for k in col_keys if (v, k) in grid
                              and (img_of or {}).get(id(grid[(v, k)]))), None)
    widths = []
    for k in col_keys:
        skus = [grid[(v, k)].get("sku") or "" for v in rvals if (v, k) in grid]
        head = k[-1]
        widths.append(round(min(MATRIX_COL_MAX, max(MATRIX_COL_MIN, len(head) * CH_HEAD + CELL_PAD,
                                                  max([len(s) for s in skus] + [0]) * CH_VAL * 1.2 + CELL_PAD)), 1))
    photo_w = PHOTO_BOX_1 + 2.0
    if photo_w + go_w() + sum(widths) + MATRIX_LABEL_MIN > BODY_W:
        return None
    two_level = len(ci) == 2
    rh = ROW_PH_H
    units = [dict(t="u", h=rh, w=1, mrow=(v, {k: grid.get((v, k)) for k in col_keys}), sg=None) for v in rvals]
    return Seg("matrix", units, th_h=TH2_H if two_level else TH_H,
               extra=dict(col_keys=col_keys, widths=widths, photos=photos, row_axis=eks[ri].get("ad") or "",
                          col_axes=[eks[i].get("ad") or "" for i in ci], two_level=two_level))


def size_of(title):
    m = re.search(r",\s*(\d[\d.,]*\s*(?:ml|l|lt|g|kg|gr|cl|oz|cc))\s*$", title or "", re.I)
    return m.group(1) if m else None


def key_figures(rows, props):
    """Teknik föy için en çok üç ana değer; veride yoksa daha az."""
    pmap = {k: v for k, v in props}

    def col(label):
        """Bir etiketin bütün satırlardaki değerleri; bir satırda bile yoksa boş (eksik veriden aralık uydurulmaz)."""
        out = []
        for r in rows:
            v = (r.get("teknik") or {}).get(label) or pmap.get(label)
            if not v:
                return []
            out.append(v)
        return out

    def nums(vals, unit_re):
        out = []
        for v in vals:
            m = re.match(r"^\s*(\d+(?:[.,]\d+)?)\s*" + unit_re + r"\b", v, re.I)
            if not m:
                return None
            out.append((float(m.group(1).replace(",", ".")), m.group(1)))
        return out or None

    def rng(ns):
        lo = min(ns)
        hi = max(ns)
        return lo[1] if lo[0] == hi[0] else lo[1] + "–" + hi[1]

    figs = []
    cap = nums(col("Kapasite"), r"(?:lt|l|litre)")
    if cap:
        figs.append((rng(cap), "litre kapasite"))
    dem = nums(col("Demlik"), r"")
    if not dem:
        ds = []
        for r in rows:
            m = re.search(r"(\d+)\s*Demlik", label_of(r), re.I)
            if m:
                ds.append((float(m.group(1)), m.group(1)))
        dem = ds if len(ds) == len(rows) and ds else None
    if dem:
        figs.append((rng(dem), "demlik"))
    pw = nums(col("Güç"), r"kW")
    if pw:
        r_ = rng(pw)
        figs.append((r_ + " kW", "güç") if "–" not in r_ else (r_, "kW güç"))
    else:
        sig = set(col("Sigorta"))
        if len(sig) == 1:
            figs.append((sig.pop(), "sigorta"))
    return figs[:3]


# ==========================================================================
# Sayfalama (yalnız aritmetik)
# ==========================================================================
class Flow:
    """Bir harf bandının içerik sayfaları. sinir: {sayfa sırası: kullanılacak yükseklik}; yoksa sayfa gövdesi (BODY_H)."""

    def __init__(self, bant, sinir=None):
        self.bant = bant
        self.sinir = sinir or {}
        self.pages = []
        self.new_page()

    def boy(self, ileri=0):
        """Bu sayfanın (ileri=n: n sayfa sonrakinin) kullanılabilir yüksekliği."""
        return self.sinir.get(len(self.pages) - 1 + ileri, BODY_H)

    def new_page(self):
        self.cur = dict(kind="content", bant=self.bant, sec=None, blocks=[], used=0.0, crumb=None)
        self.pages.append(self.cur)

    def empty(self):
        return not self.cur["blocks"]

    def room(self):
        return self.boy() - self.cur["used"]

    def add(self, blk, gap, fam=None):
        g = 0.0 if self.empty() else gap
        blk["gap"] = g
        self.cur["blocks"].append(blk)
        self.cur["used"] += g + blk["h"]
        if fam is not None and self.cur["crumb"] is None:
            self.cur["crumb"] = (fam.sec["ad"], fam.grp["ad"])
            self.cur["sec"] = fam.sec


def wsum(units, a, b):
    return sum(u["w"] for u in units[a:b])


def lead_units_h(units, i, keep):
    """Bir parçanın ilk 'keep' veri birimine kadar yüksekliği."""
    h, n, j = 0.0, 0, i
    while j < len(units) and n < keep:
        h += units[j]["h"]
        n += units[j]["w"]
        j += 1
    return h


def take_units(seg, i, avail, keep_bottom, keep_top):
    """units[i:] içinden avail'e sığan en uzun parça; sayfa sonu kuralları. Alınan birim sayısı."""
    units = seg.units
    h, j = 0.0, i
    while j < len(units) and h + units[j]["h"] <= avail + 1e-6:
        h += units[j]["h"]
        j += 1
    take = j - i
    total_rest = wsum(units, i, len(units))
    while take > 0:
        end = i + take
        if end < len(units) and units[end - 1]["t"] == "sg":
            take -= 1
            continue
        last_sg = max([k for k in range(i, end) if units[k]["t"] == "sg"] or [-1])
        if last_sg >= 0 and end < len(units) and units[end]["t"] == "u" and units[end].get("sg") is units[last_sg].get("sg"):
            after = wsum(units, last_sg + 1, end)
            size, k = 0, last_sg + 1
            while k < len(units) and units[k]["t"] == "u":
                size += 1
                k += 1
            if after < min(2, size):
                take = last_sg - i
                continue
        break
    if 0 < take < len(units) - i:
        rest = total_rest - wsum(units, i, i + take)
        if 0 < rest < keep_top:
            k = i + take
            need = keep_top - rest
            while need > 0 and k > i:
                k -= 1
                if units[k]["w"]:
                    need -= 1
            while k > i and units[k - 1]["t"] == "sg":
                k -= 1
            if wsum(units, i, k) >= keep_bottom:
                take = k - i
    if 0 < take < len(units) - i and wsum(units, i, i + take) < min(keep_bottom, total_rest):
        return 0
    return take


def pre_blocks(fam, lh):
    """Ailenin önündeki başlıklar: [(tür, yükseklik, önceki boşluk)]. Tür başlığı türün ilk ailesinin, marka başlığı
    (türde birden çok marka varsa) markanın ilk ailesinin önündedir; ikisi de ailesiyle aynı sayfada başlar."""
    out = []
    if getattr(fam, "tur_lead", False):
        out.append(("tur", fam.tur_h, TUR_GAP))
    if lh:
        out.append(("leaf", LEAF_H, TUR_AFTER if out else LEAF_GAP))
    return out


def lead_h(fam, lh, fresh):
    pre = pre_blocks(fam, lh)
    h = 0.0
    for i, (_t, hh, g) in enumerate(pre):
        h += (0.0 if (fresh and i == 0) else g) + hh
    if pre:
        return h + (TUR_AFTER if pre[-1][0] == "tur" else AFTER_LEAF_GAP)
    return 0.0 if fresh else (TEK_GAP if fam.layout == "teknik" else FAM_GAP)


def start_need(fam, lh, fresh, keep):
    """Ailenin bu sayfada başlayabilmesi için gereken yükseklik."""
    h = lead_h(fam, lh, fresh) + fam.head_h
    if fam.segs:
        s = fam.segs[0]
        tot = wsum(s.units, 0, len(s.units))
        ilk = s.start_over() + lead_units_h(s.units, 0, min(keep, tot))
        h += max(ilk, ORTA_KUTU_MIN + ORTA_KUNYE_H) if getattr(fam, "orta", False) else ilk
    return h


def whole_h(fam, lh, fresh):
    return lead_h(fam, lh, fresh) + fam.head_h + sum(s.height() for s in fam.segs)


def first_keep(fam):
    return HERO_KEEP_ROWS if fam.layout == "teknik" else MIN_KEEP_ROWS


def can_start(flow, fam, lh, keep):
    if flow.empty():
        return True
    room = flow.room()
    # tür başlığı sayfanın son 40 mm'sinde başlamaz
    if getattr(fam, "tur_lead", False) and flow.cur["used"] + TUR_GAP > flow.boy() - TUR_FREE_ZONE:
        return False
    head_top = flow.cur["used"] + lead_h(fam, lh, False)
    # aile başı son 35 mm'de başlamaz; aile bütünüyle sayfaya sığıyorsa (öksüz baş riski yoksa) başlayabilir
    if fam.layout != "single" and head_top > flow.boy() - HEAD_FREE_ZONE and whole_h(fam, lh, False) > room + 1e-6:
        return False
    if start_need(fam, lh, False, keep) > room + 1e-6:
        return False
    # ilk bölüm sayfa sonu kurallarıyla (birleşik görsel hücresi bölünmez) gerçekten en az 'keep' birimle başlayabilmeli;
    # yoksa aile başı sayfa sonunda yalnız kalır
    if fam.segs:
        s0 = fam.segs[0]
        av = room - lead_h(fam, lh, False) - fam.head_h - s0.start_over()
        tot0 = wsum(s0.units, 0, len(s0.units))
        normal = MIN_KEEP_ROWS
        if tot0 and (av <= 0 or take_units(s0, 0, av, min(keep, tot0), normal) <= 0):
            return False
    # küçük aile (2×keep'ten az satır) bölünmesin, sığmıyorsa bütünüyle sonraki sayfaya
    tot = sum(wsum(s.units, 0, len(s.units)) for s in fam.segs)
    if fam.layout != "teknik" and tot < 2 * keep and whole_h(fam, lh, False) > room + 1e-6 and whole_h(fam, lh, True) <= BODY_H:
        return False
    return True


def place_family(flow, fam, lh, keep_first, bassiz=False):
    """bassiz: aile başı çağıran tarafından çizildi (tek aileli iki sütunlu akış); yalnız tablolar yerleşir."""
    def devam_basi():
        if not (bassiz and getattr(flow, "devamsiz", lambda: False)()):
            flow.add(dict(type="cont", h=HEAD_CONT_H, fam=fam), 0, fam)

    pre = [] if bassiz else pre_blocks(fam, lh)
    for t, hh, g in pre:
        flow.add(dict(type=t, h=hh, fam=fam), g, fam)
    if bassiz:
        pass
    elif pre:
        flow.add(dict(type="head", h=fam.head_h, fam=fam), TUR_AFTER if pre[-1][0] == "tur" else AFTER_LEAF_GAP, fam)
    else:
        flow.add(dict(type="head", h=fam.head_h, fam=fam), TEK_GAP if fam.layout == "teknik" else FAM_GAP, fam)
    normal = MIN_KEEP_ROWS
    for si, seg in enumerate(fam.segs):
        i = 0
        first = True
        cont_sg = None
        while i < len(seg.units):
            prefix = []
            if cont_sg is not None:
                prefix = [dict(t="sg", h=SG_H, w=0, sg=cont_sg, devam=True)]
            over = (seg.start_over() if first else seg.cont_over()) + sum(u["h"] for u in prefix)
            kb = keep_first if (si == 0 and first) else normal
            take = take_units(seg, i, flow.room() - over, kb, normal) if flow.room() > over else 0
            if take <= 0:
                last = flow.cur["blocks"][-1]["type"] if flow.cur["blocks"] else None
                if last == "cont" or flow.empty():
                    take = max(1, take_units(seg, i, flow.room() - over, 1, 1))
                else:
                    flow.new_page()
                    devam_basi()
                    continue
            chunk = prefix + seg.units[i:i + take]
            hh = over + sum(u["h"] for u in seg.units[i:i + take])
            gorselli = getattr(fam, "orta", False) and si == 0 and first
            if gorselli:
                hh = max(hh, ORTA_KUTU_MIN + ORTA_KUNYE_H)      # orta kademe: ilk parça görsel + künye kadar yer tutar
            flow.add(dict(type="seg", h=hh, fam=fam, seg=seg, units=chunk, first=first, gorselli=gorselli), 0)
            i += take
            first = False
            if i < len(seg.units):
                nxt = seg.units[i]
                cont_sg = nxt.get("sg") if nxt["t"] == "u" and nxt.get("sg") is not None and seg.kind != "matrix" else None
                flow.new_page()
                devam_basi()
        # sonraki bölüm bu sayfada başlayamıyorsa
        if si + 1 < len(fam.segs):
            nseg = fam.segs[si + 1]
            need = nseg.start_over() + lead_units_h(nseg.units, 0, min(normal, wsum(nseg.units, 0, len(nseg.units))))
            if need > flow.room() + 1e-6:
                flow.new_page()
                devam_basi()


class KolAkis(Flow):
    """İki sütunlu akışın sütunları: her "sayfa" bir sütundur; k. sütunun yüksekliği hfn(k)."""

    def __init__(self, hfn):
        self.hfn = hfn
        Flow.__init__(self, None)

    def boy(self, ileri=0):
        return self.hfn(len(self.pages) - 1 + ileri)

    def devamsiz(self):
        """Sağ sütun (aynı sayfanın ikinci sütunu): tek aileli akışta devam başı yazılmaz, baş zaten üstte."""
        return len(self.pages) % 2 == 0


def akis_kolonlari(run, hfn, bassiz=False):
    """Aileleri sırayla sütunlara yerleştirir (bir ailenin sayfa sonu kurallarının aynısı sütun sonunda geçerlidir: bölünen ailede
    iki yanda en az MIN_KEEP_ROWS satır, devam başlığı, alt grup kuralları). -> [sütun: {"blocks", "used"}]"""
    kf = KolAkis(hfn)
    for f in run:
        keep = first_keep(f)
        if not kf.empty() and not can_start(kf, f, False, keep):
            if f.layout in ("liste", "satir") and kf.room() > FILL_LIMIT and can_start(kf, f, False, FILL_KEEP):
                keep = FILL_KEEP
            else:
                kf.new_page()
        place_family(kf, f, False, keep, bassiz=bassiz)
    return [p for p in kf.pages if p["blocks"]]


def akis_yerlestir(flow, run, lh):
    """Az verili ardışık aileler iki sütunda akar: sol sütun dolar, sağdan devam eder; sayfa dolunca sonraki sayfada sürer.
    Son sayfadaki iki sütun dengelenir (ikisine de sığan en küçük yükseklik). Başlıklar (tür, marka) akışın üstünde, tam genişlikte."""
    fam = run[0]
    pre = pre_blocks(fam, lh)
    for t, hh, g in pre:
        flow.add(dict(type=t, h=hh, fam=fam), g, fam)
    gap = (TUR_AFTER if pre[-1][0] == "tur" else AFTER_LEAF_GAP) if pre else (0.0 if flow.empty() else FAM_GAP)
    for f in run:
        f.tur_lead = False
    # tek aile: baş tam genişlikte üstte, satırlar altında iki sütuna bölünür (sütun değiştirirken devam başı yok)
    bassiz = len(run) == 1 and bool(fam.segs) and fam.layout != "single"
    if bassiz:
        flow.add(dict(type="head", h=fam.head_h, fam=fam), gap, fam)
        gap = 0.0
    ilk = max(0.0, flow.room() - gap)
    hfn = lambda k: ilk if k < 2 else flow.boy(k // 2)
    kols = akis_kolonlari(run, hfn, bassiz)
    taban = ((len(kols) - 1) // 2) * 2                       # son sayfanın ilk sütunu
    tavan = hfn(taban)
    alt = sum(k["used"] for k in kols[taban:]) / 2.0
    ust = tavan
    for _ in range(12):                                      # ikiye bölerek en küçük ortak yükseklik
        if ust - alt < 1.0:
            break
        orta = (alt + ust) / 2.0
        if len(akis_kolonlari(run, lambda k, o=orta: o if k >= taban else hfn(k), bassiz)) <= taban + 2:
            ust = orta
        else:
            alt = orta
    if ust < tavan:
        kols = akis_kolonlari(run, lambda k, o=ust: o if k >= taban else hfn(k), bassiz)
    for i in range(0, len(kols), 2):
        cift = kols[i:i + 2]
        if i > 0:
            flow.new_page()
        flow.add(dict(type="akis", h=max(k["used"] for k in cift), kol=[k["blocks"] for k in cift], fam=cift[0]["blocks"][0]["fam"]),
                 gap if i == 0 else 0.0, fam)


def acik_bloklar(bloklar):
    """Sayfanın blokları; iki sütunlu akışın içindeki bloklar da (sütun sırasıyla)."""
    for b in bloklar or []:
        if b.get("type") == "akis":
            for kol in b["kol"]:
                for x in kol:
                    yield x
        else:
            yield b


def aile_basi_v3(fam):
    """v3 aile başı yüksekliği, adın üstündeki çizgiyle (FAM_KURAL + FAM_KURAL_ARA). Çizgi başla birlikte çizilir; sayfa sonunda ad
    olmadan kalamaz (sayfalayıcı başı bölmez). Tek ürün satırı: çizgi + ara + görsel SINGLE_H'ye sığar."""
    pay = FAM_KURAL + FAM_KURAL_ARA
    if fam.head == "single":
        return max(SINGLE_H, round(pay + SXI, 2))
    if fam.head == "hero":
        return HERO_H + pay
    if fam.head == "full":
        return min(HEAD_FULL_H + pay, tam_bas_v3(fam))
    if fam.head == "compact":
        return HEAD_COMPACT_H + pay if fam.qr_goster else HEAD_COMPACT_NQ_H
    return fam.head_h


FD_KAR = 0.55             # v3 açıklama (2,4 mm Instrument Sans) karakter başı genişlik, em (ihtiyatlı: satır sayısı fazla tahmin edilir)
TAM_BAS_PAY = 0.4         # v3 tam aile başının altında tabloya kadar pay


def tam_bas_v3(fam):
    """v3 tam aile başı içeriğe göre: çizgi + ara + ad satırı + açıklama (iki sütunlu akışta 1, genişte 1–2 satır) + özellik satırı; QR'lı
    ailede en az çizgi + ara + QR. Boşluk başın içinde kalmaz (çizgi bir önceki tablodan hep FAM_GAP kadar uzakta), üst sınır
    HEAD_FULL_H + çizgi."""
    pay = FAM_KURAL + FAM_KURAL_ARA
    yarim = getattr(fam, "yarim", False)
    gen = (YARIM_W if yarim else BODY_W) - (15.0 if fam.qr_goster else 0.0)     # .fx: 1fr + 5 mm + 10 mm QR
    h = pay - cap_ust(FH_BOY, FH_SATIR) + FH_BOY * FH_SATIR
    if fam.aciklama or fam.props:
        h += 0.9                                                    # .fx .ft
    if fam.aciklama:
        n = 1 if yarim or len(fam.aciklama) * FD_KAR * 2.4 <= min(gen, 64 * 2.4) else 2
        h += n * 2.4 * 1.3 + 0.9                                    # .fd: 2,4 mm, satır 1,3, alt boşluk 0,9
    if fam.props:
        h += 2.3 * 1.3                                              # .props: tek satır (nowrap)
    if fam.qr_goster:
        h = max(h, pay + 10.0)                                      # QR üstü büyük harf yüksekliğinde
    return round(h + TAM_BAS_PAY, 2)


def plain_family(f):
    """Çizimi başarısız olan aile için sade liste ailesi: bütün satırlar korunur."""
    rows = []
    for r in rows_of(f) if isinstance(f, dict) else []:
        if isinstance(r, dict):
            r2 = dict(r)
            r2["eksen"] = []
            rows.append(r2)
    return {"id": (f.get("id") if isinstance(f, dict) else None) or "aile", "baslik": (f.get("baslik") if isinstance(f, dict) else "") or "",
            "marka": (f.get("marka") if isinstance(f, dict) else "") or "", "sablon": "liste", "aile_turu": "karma",
            "gorsel_kurali": "aile", "gorsel": f.get("gorsel") if isinstance(f, dict) else None, "aciklama": None,
            "ozellikler": [], "tablo_sutunlari": [], "alt_gruplar": [], "satirlar": rows, "eksenler": []}


def make_family(ctx, sec, grp, leaf, f):
    try:
        return Family(ctx, sec, grp, leaf, f)
    except Exception as ex:
        yedek_say("aile", f.get("id") if isinstance(f, dict) else "", ex)
        fam = Family(ctx, sec, grp, leaf, plain_family(f))
        fam.yedek = True
        return fam


def tur_strip_imgs(sec, ctx=None):
    """Tür başlığının görselleri: türün en büyük ailelerinden 4–6 farklı ürün görseli (her aileden önce biri).
    Türün atmosfer fotoğrafı ya da en az 3 temiz kesik ürün görseli varsa şerit (yoksa boş: sade başlık)."""
    a = atmosfer_tur(sec, ctx, (BODY_W, TUR_FOTO_H))
    # v3 (D.4): [("atm", kullanılmamış atmosfer fotoğrafları, bant kareleri)] — fotoğraf F biçimine, kareler B bandına
    plan = getattr(ctx, "atm_plan", None) or set()
    a = [x for x in a if cdn_base(x[0]) not in plan]
    return [("atm", a, tur_bant_gorselleri(sec, ctx))]


def tur_bant_gorselleri(sec, ctx, adet=6):
    """v3 (D.1): tür bandının ürün kareleri: önce temiz kesik görseller (temiz_tur); 3'ten azsa türün en büyük ailelerinden farklı
    ürünlerin ilk görselleri (bütün ilk görseller 1:1 beyaz zeminli): önce farklı aile ve farklı marka, sonra farklı aile, sonra kalanlar;
    dokulu diye elenenler en sonda. -> [(url, handle)]"""
    out = list(temiz_tur(sec, ctx, adet))
    if len(out) >= 3:
        return out[:adet]
    prods = getattr(ctx, "products", None) or {}
    kotu = elenen_gorseller()
    fams = []
    for g in sec.get("gruplar") or []:
        for l in g.get("yapraklar") or []:
            for f in l.get("aileler") or []:
                rs = rows_of(f)
                fams.append((len(rs), len(fams), f, rs))
    fams.sort(key=lambda t: (-t[0], t[1]))
    seen = {cdn_base(u) for u, _h in out}
    hseen = {h for _u, h in out}

    def ilk(r):
        p = prods.get(r.get("handle"))
        imgs = [u for u in ((p or {}).get("images") or []) if isinstance(u, str) and "cdn.shopify.com" in u]
        u = imgs[0] if imgs else (p or {}).get("image") or r.get("image")
        return u if isinstance(u, str) and "cdn.shopify.com" in u else None

    geri = []
    markalar = set()
    for gecis in (0, 1, 2):
        for _n, _i, f, rs in fams:
            for r in rs:
                u, hd = ilk(r), r.get("handle")
                if not u or cdn_base(u) in seen or hd in hseen:
                    continue
                m = f.get("marka") or ""
                if gecis == 0 and m in markalar:
                    break
                if cdn_base(u) in kotu:
                    geri.append((u, hd))
                    seen.add(cdn_base(u))
                    continue
                seen.add(cdn_base(u))
                hseen.add(hd)
                markalar.add(m)
                out.append((u, hd))
                if gecis < 2:
                    break
            if len(out) >= adet:
                return out[:adet]
    return (out + geri)[:adet]


def tur_kare_sayisi(ad, n_img, maks=5):
    """v3 (D.1, H.2): bant karesi sayısı ve tür adı boyu: 5'ten (F'de 4'ten) başlayıp 4,1 mm × harf ≤ 183 − 18 − (20n − 2) − 16 (QR)
    sağlanana dek azalır; 3'ün altına inerse ad 6,0 mm ile yeniden; yine 3'ün altındaysa (0, None): biçim C. -> (n, ad boyu mm)"""
    for boy in (7.0, 6.0):
        n = min(maks, n_img)
        while n >= 3 and 4.1 * boy / 7.0 * len(ad or "") > BODY_W - 18.0 - (20.0 * n - 2.0) - (TUR_QR + 4.0):
            n -= 1
        if n >= 3:
            return n, boy
    return 0, None


def tur_bicimleri(sec, strip):
    """v3 (D.4): türün başlık yükseklikleri, tercih sırasıyla: F (70; kullanılmamış atmosfer fotoğrafı ve ≥ 10 kalem), B (26; ≥ 3 kare),
    C (13). Sayfalayıcı sığmazsa sıradakini dener."""
    out = []
    atm, kare = (strip[0][1], strip[0][2]) if strip else ([], [])
    n_b = tur_kare_sayisi(sec.get("ad") or "", len(kare))[0]
    if atm and sec_sayilari(sec)[1] >= TUR_F_MIN_SATIR:
        out.append(TUR_H)
    if n_b >= 3:
        out.append(TUR_H_B)
    out.append(TUR_H_C)
    return out


def sec_sayilari(sec):
    """-> (ürün sayısı, satır sayısı, [marka adları])"""
    handles, n = set(), 0
    for g in sec.get("gruplar") or []:
        for l in g.get("yapraklar") or []:
            for f in l.get("aileler") or []:
                rs = rows_of(f)
                n += len(rs)
                handles |= {r.get("handle") for r in rs}
    return len(handles), n, [g.get("ad") or "" for g in sec.get("gruplar") or []]


# Bant sonu: bandın son sayfası bu orandan az doluysa sayfalama yeniden denenir (paginate_bant_sonu)
KUYRUK_ESIK = 0.40
KUYRUK_ARA = 0.90          # birinci deneme: aile, marka ve tür başlığı araları bu oranda
KUYRUK_BANT_MAX = 3        # ikinci deneme: bandın sonundan en çok bu kadar türün görsel bandı (B) sade başlığa (C) iner
KUYRUK_BOLME = 40.0        # denge: son sayfanın bölünmüş aileyle başlamasının bedeli (mm)
KUYRUK_ARALAR = ("TUR_GAP", "LEAF_GAP", "FAM_GAP", "TUR_AFTER", "TEK_GAP", "AFTER_LEAF_GAP")


@contextlib.contextmanager
def _aralar(oran):
    """Bloklar arası boşluklar geçici olarak oran katı (üretim zaten _URETIM_KILIT altında)."""
    g = globals()
    eski = {k: g[k] for k in KUYRUK_ARALAR}
    g.update({k: v * oran for k, v in eski.items()})
    try:
        yield
    finally:
        g.update(eski)


def paginate_bant_sonu(ctx, bant_no, secs, plain=False):
    """Bandın sayfaları; son sayfası neredeyse boş kalan bant (KUYRUK_ESIK) için sayfalama yeniden denenir. Kural her bant için
    aynıdır; sayfa sonu kuralları değişmez (her deneme paginate_bant'ın kendisidir) ve ailelerin sırası ilk sayfalamadakiyle aynı
    olmayan deneme kabul edilmez (boşluğa sonraki aileyi çeken kural başka bir aileyi seçebilir):
      1. araları KUYRUK_ARA oranında daraltmak bir sayfa kazandırıyorsa o,
      2. sondan 1, 2, 3 türün görsel bandını sade başlığa indirmek (fotoğraflı başlığa dokunulmaz) kazandırıyorsa en azı,
      3. sayfa kazanılamıyorsa son iki sayfa dengelenir: içerik ikisine paylaştırılır, sayfa sayısı ve önceki sayfalar aynı kalır."""
    ilk = paginate_bant(ctx, bant_no, secs, plain)
    pages = ilk[0]
    if plain or len(pages) < 2 or pages[-1]["used"] >= KUYRUK_ESIK * BODY_H:
        return ilk
    try:
        sonuc, ayar, sira = ilk, (1.0, 0), _aile_sirasi(pages)
        inebilen = sum(1 for s_ in secs if bant_inebilir(s_, ctx))
        for ayar_ in [(KUYRUK_ARA, 0)] + [(o, k) for k in range(1, min(KUYRUK_BANT_MAX, inebilen) + 1) for o in (1.0, KUYRUK_ARA)]:
            with _aralar(ayar_[0]):
                y = paginate_bant(ctx, bant_no, secs, sade_son=ayar_[1])
            if len(y[0]) < len(pages) and _aile_sirasi(y[0]) == sira:
                sonuc, ayar = y, ayar_
                break
        n = len(sonuc[0])
        if n < 2 or sonuc[0][-1]["used"] >= KUYRUK_ESIK * BODY_H:
            return sonuc
        en_iyi = sonuc[0][-1]["used"]                 # son sayfa hiçbir durumda bugünkünden boş kalmaz
        alt = sum(p["used"] for p in sonuc[0][-2:]) / 2.0
        k = 0
        while alt + k * 8.0 < BODY_H - 8.0:
            with _aralar(ayar[0]):
                y = paginate_bant(ctx, bant_no, secs, sade_son=ayar[1], sinir={n - 2: alt + k * 8.0})
            k += 1
            if len(y[0]) == n and _kuyruk_puani(y[0]) > en_iyi + 1.0 and _aile_sirasi(y[0]) == sira:
                en_iyi, sonuc = _kuyruk_puani(y[0]), y
        return sonuc
    except Exception as ex:
        yedek_say("bant_sonu", "bant-%s" % bant_no, ex)
        return ilk


def _aile_sirasi(pages):
    """Sayfalardaki ailelerin sırası (aile başları; iki sütunlu akışta sütun sırasıyla)."""
    out = []

    def gez(bloklar):
        for b in bloklar:
            if b["type"] == "akis":
                for kol in b["kol"]:
                    gez(kol)
            elif b["type"] == "head":
                out.append((b["fam"].sec["no"], b["fam"].anchor))
    for p in pages:
        gez(p["blocks"])
    return out


def _kuyruk_puani(pages):
    """Son iki sayfanın dengesi: az dolu olanın yüksekliği; son sayfa bölünmüş bir ailenin devamıyla başlıyorsa KUYRUK_BOLME eksik
    (birbirine yakın iki denge arasında aileyi bölmeyen seçilir)."""
    b = pages[-1]["blocks"][0]
    while b["type"] == "akis":
        b = b["kol"][0][0]
    return min(p["used"] for p in pages[-2:]) - (KUYRUK_BOLME if b["type"] == "cont" else 0.0)


def bant_inebilir(sec, ctx):
    """Türün başlığı görsel bant (B) mı ve sade başlığa (C) inebilir mi: fotoğraflı başlık ve büyük tür (≥ 40 kalem) kalır."""
    b = tur_bicimleri(sec, tur_strip_imgs(sec, ctx))
    return b[0] == TUR_H_B and sec_sayilari(sec)[1] < 40


def paginate_bant(ctx, bant_no, secs, plain=False, sade_son=0, sinir=None):
    """I: sayfa doldurma, bir harf bandı. Türler arka arkaya akar (küçük tür öncekinin sayfasında devam eder); her tür bir
    tür başlığıyla, birden çok markalı türde her marka bir marka başlığıyla başlar. Sığmayan aile yerine aynı markanın
    sonraki, sayfaya bütünüyle sığan bir ailesi öne alınabilir; liste ailesi gerekirse baş + 2 satırla başlar.
    sade_son: sondan bu kadar türün görsel bandı sade başlıkla; sinir: {sayfa sırası: yükseklik} (bkz. paginate_bant_sonu)."""
    flow = Flow(bant_no, sinir)
    fams = []
    sade = {id(s_) for s_ in [s_ for s_ in secs if bant_inebilir(s_, ctx)][-sade_son:]} if sade_son else ()
    for sec in secs:
        gruplar = [g for g in sec.get("gruplar") or [] if any(l.get("aileler") for l in g.get("yapraklar") or [])]
        cok_marka = len(gruplar) > 1
        tur_strip = [] if plain else tur_strip_imgs(sec, ctx)
        bicim = [TUR_H_C] if plain or id(sec) in sade else tur_bicimleri(sec, tur_strip)
        # büyük tür (≥ 40 kalem) en küçük biçimle başlamaz (atmosfer): sığmıyorsa yeni sayfada başlar
        buyuk = sec_sayilari(sec)[1] >= 40
        izinli = [h for h in bicim if not (buyuk and h <= TUR_H_C + 0.01 and len(bicim) > 1)]
        tur_basladi = False
        for grp in gruplar:
            for leaf in grp.get("yapraklar") or []:
                aileler_ = leaf.get("aileler") or []
                if plain:
                    queue = [Family(ctx, sec, grp, leaf, plain_family(f)) for f in aileler_]
                else:
                    queue = [make_family(ctx, sec, grp, leaf, f) for f in aileler_]
                for f_ in queue:
                    f_.tur_strip = tur_strip
                fams += queue
                placed_any = False
                while queue:
                    fam = queue[0]
                    lh = cok_marka and not placed_any
                    for f_ in queue:
                        f_.tur_lead = not tur_basladi
                        f_.tur_h = bicim[0]
                    keep = first_keep(fam)
                    if not flow.empty() and not can_start(flow, fam, lh, keep):
                        # sığmıyorsa sıradaki (daha kısa) başlık biçimi; büyük tür (≥ 40 kalem) en kısa biçimle başlamaz
                        ok = False
                        for h_ in (izinli[1:] if fam.tur_lead else []) + ([] if fam.tur_lead else [bicim[0]]):
                            fam.tur_h = h_
                            if can_start(flow, fam, lh, keep):
                                ok = True
                                break
                        if not ok:
                            fam.tur_h = bicim[0]
                    if not plain and fam.kademe == "yarim":
                        run = [fam]
                        for g in queue[1:]:
                            if g.kademe != "yarim":
                                break
                            run.append(g)
                        if len(run) == 1 and len(fam.rows) < YALNIZ_MIN_SATIR:
                            # tek başına kısa aile: yanı boş kalırdı; görseli varsa görsel + tablo, yoksa tam genişlik
                            fam.kademe_uygula("orta" if fam.orta_uygun(ORTA_YALNIZ_MIN_SATIR) else "tam")
                            continue
                        if len(run) == 1 and fam.segs and fam.layout != "single":
                            fam.bas_tam_genislik()
                        if not flow.empty() and not can_start(flow, fam, lh, keep):
                            flow.new_page()
                            fam.tur_h = bicim[0]
                        akis_yerlestir(flow, run, lh)
                        del queue[:len(run)]
                        placed_any = True
                        tur_basladi = True
                        continue
                    if can_start(flow, fam, lh, keep):
                        place_family(flow, fam, lh, keep)
                    elif fam.layout in ("liste", "satir") and flow.room() > FILL_LIMIT and can_start(flow, fam, lh, FILL_KEEP):
                        place_family(flow, fam, lh, FILL_KEEP)
                    else:
                        filler = None
                        if flow.room() > FILL_LIMIT:
                            for g in queue[1:]:
                                g.tur_h = izinli[-1]
                                if whole_h(g, lh, False) <= flow.room() + 1e-6 and can_start(flow, g, lh, first_keep(g)):
                                    filler = g
                                    break
                        if filler is not None:
                            queue.remove(filler)
                            place_family(flow, filler, lh, first_keep(filler))
                            placed_any = True
                            tur_basladi = True
                            continue
                        flow.new_page()
                        fam.tur_h = bicim[0]
                        place_family(flow, fam, lh, keep)
                    queue.pop(0)
                    placed_any = True
                    tur_basladi = True
    pages = [p for p in flow.pages if p["blocks"]]
    return pages, fams


def bant_gruplari(secs):
    """Bölümler (türler) -> [(bant no, [bölümler])], bant sırasıyla; bant içinde yapıdaki sıra korunur."""
    by = {}
    for s_ in secs:
        by.setdefault(sec_bant(s_)["no"], []).append(s_)
    return [(k, by[k]) for k in sorted(by)]


def sec_bant(sec):
    b = sec.get("bant") if isinstance(sec.get("bant"), dict) else None
    if b and b.get("no") in BT.BANT:
        return tbant(b["no"])
    return tbant(BT.bant_no(sec.get("tur", sec.get("ad"))))


# İçindekiler ve marka dizini: sütunlara akan sık liste (mm)
TOC_COLS = 4
TOC_COL_GAP = 6.0
TOC_TITLE_H = 14.0        # sayfa başlığı (yalnız ilk sayfada)
TOC_BANT_H = 9.0          # bant satırı (üst boşluk dahil)
TOC_LINE_H = 4.6          # tür satırı
IDX_MARKA_H = 7.4         # marka dizini: marka satırı (üst boşluk dahil)
IDX_LINE_H = 4.3          # marka dizini: tür satırı
HOW_H = 104.0             # "Bu katalog nasıl okunur" bölümü
TOC_NOT_H = 3.6           # başlığın altındaki açıklama satırı (başlık payına ek; başlığın altı 4 -> 1,6 mm)
TOC_Z_H = 10.0            # "Marka dizini · Nasıl sipariş verilir" satırı (4 + 2 + yazı)
# Atmosfer v3 (T6): "Bu katalog nasıl okunur" sayfanın altında ayrılmış yükseklikli şerit; liste satır boyu buna göre küçülür
HOW_S_H = 40.0            # şeridin ayrılmış yüksekliği (üst çizgi dahil; içerik bu kutudan taşmaz, denetim ölçer)
HOW_S_ARA = 4.0           # şerit ile üstündeki satır arasında en az
HOW_S_ALT = 6.0           # şeridin altı ile gövdenin altı arası (alt bilgiye mesafe)
HOW_S_X = 92.0            # şeridin solundaki örnek tablonun genişliği (.hs-g ilk sütunu)
TOC_LINE_H_MAX = 5.8      # v3: tür satırı en çok; tek sayfaya sığmazsa TOC_LINE_H_MIN'e dek küçülür
TOC_LINE_H_MIN = 4.2


def _akit(items, limits, cont_h=None):
    """Öğeleri sırayla sütunlara akıtır; limits(i) i. sütunun yüksekliği. -> [sütun]."""
    cols, col, used = [], [], 0.0
    last_head = None
    i = 0
    while i < len(items):
        it = items[i]
        need = it["h"]
        if it["t"] == "h":
            nxt = items[i + 1] if i + 1 < len(items) and items[i + 1]["t"] == "l" else None
            need += nxt["h"] if nxt else 0.0
            last_head = it
        if col and used + need > limits(len(cols)) + 1e-6:
            cols.append(col)
            col, used = [], 0.0
            if it["t"] == "l" and last_head is not None:
                c = dict(last_head, devam=True, h=cont_h or last_head["h"])
                col.append(c)
                used += c["h"]
            continue
        col.append(it)
        used += it["h"]
        i += 1
    if col:
        cols.append(col)
    return cols


def kolonla(items, h_first, h_rest, ncols=None, cont_h=None):
    """Sık listeyi sütunlara ve sayfalara böler. items: [{'t': 'h'|'l', 'h': mm, …}].
    Başlık sütun sonunda yalnız kalmaz; bir grup yeni sütuna taşarsa sütun başına başlığın 'devam' kopyası gelir.
    Son sayfanın sütunları dengelenir (en kısa eşit boy). -> [[sütun: [öğe]]] (sayfa başına ncols sütun)."""
    ncols = ncols or TOC_COLS
    if not items:
        return [[[] for _ in range(ncols)]]
    cols = _akit(items, lambda k: h_first if k < ncols else h_rest, cont_h)
    pages = [cols[k:k + ncols] for k in range(0, len(cols), ncols)]
    # son sayfa: aynı öğeleri en kısa sütun boyuyla yeniden akıt
    son = [it for c in pages[-1] for it in c if not it.get("devam")]
    bas = pages[-1][0][0] if pages[-1] and pages[-1][0] else None
    if bas is not None and bas.get("devam"):
        son = [bas] + son
    limit = h_first if len(pages) == 1 else h_rest
    lo, hi = max(it["h"] for it in son) + max([it["h"] for it in son if it["t"] == "l"] + [0.0]), limit
    best = pages[-1]
    for _ in range(30):
        mid = (lo + hi) / 2
        c = _akit(son, lambda k, m=mid: m, cont_h)
        if len(c) <= ncols:
            best, hi = c, mid
        else:
            lo = mid
    pages[-1] = best
    for pg in pages:
        while len(pg) < ncols:
            pg.append([])
    return pages


def toc_ogeleri(band_groups, line_h=None):
    items = []
    for bn, secs in band_groups:
        items.append({"t": "h", "h": TOC_BANT_H, "bant": bn, "n": sum(1 for s_ in secs if s_.get("tur", s_.get("ad")))})
        for s_ in secs:
            items.append({"t": "l", "h": line_h or TOC_LINE_H, "sec": s_, "bant": bn})
    return items


def dizin_ogeleri(band_groups):
    """Marka dizini: her marka (Türkçe A–Z, Markasız en sonda) ve geçtiği türler."""
    by = {}
    for _bn, secs in band_groups:
        for s_ in secs:
            for g in s_.get("gruplar") or []:
                ad = g.get("ad") or ""
                by.setdefault(ad, []).append((s_, g))
    names = sorted(by, key=lambda m: (m == "Markasız" or not m, BT.tr_sira(m), m))
    items = []
    for m in names:
        items.append({"t": "h", "h": IDX_MARKA_H, "marka": m, "n": len(by[m])})
        for s_, g in by[m]:
            items.append({"t": "l", "h": IDX_LINE_H, "sec": s_, "grp": g, "marka": m})
    return items


def atm_plani(ctx, groups):
    """Bant açılışlarının alacağı atmosfer fotoğrafları (cdn_base kümesi), çizimdeki sırayla aynı kuralla. Tür bandı yalnız kalan
    fotoğraflarla kurulur; sayfalama tür başlığının yüksekliğini buna göre ayırır."""
    used = set()
    try:
        for _bn, secs in groups:
            x = acilis_fotografi(secs, ctx, used)
            if x:
                used.add(cdn_base(x[0]))
    except Exception as ex:
        yedek_say("atm_plani", "", ex)
    return used


def paginate(ctx, plain=False):
    secs = ctx.yapi["bolumler"]
    groups = bant_gruplari(secs)
    toc_avail = BODY_H
    bas_h = TOC_TITLE_H + TOC_NOT_H
    li_h = None
    # T6: şerit sayfanın altında ayrılmış yüksekliğiyle; liste kalan yere tek sayfada sığan en büyük satır boyuyla akar
    liste_h = toc_avail - bas_h - TOC_Z_H - HOW_S_ARA - HOW_S_H - HOW_S_ALT
    h = TOC_LINE_H_MAX
    while h >= TOC_LINE_H_MIN - 1e-6:
        tp = kolonla(toc_ogeleri(groups, h), liste_h, liste_h)
        if len(tp) == 1:
            li_h, toc_pages = round(h, 2), tp
            break
        h -= 0.1
    if li_h is not None:
        how_ayri = False
    else:
        toc_pages = kolonla(toc_ogeleri(groups), toc_avail - bas_h, toc_avail)
        last_used = max([sum(it["h"] for it in c) for c in toc_pages[-1]] + [0.0])
        how_ayri = (bas_h if len(toc_pages) == 1 else 0.0) + last_used + TOC_Z_H + HOW_H > toc_avail
    pages = [dict(kind="cover")]
    for k, cols in enumerate(toc_pages):
        pages.append(dict(kind="toc", cols=cols, ilk=(k == 0), how=(not how_ayri and k == len(toc_pages) - 1), li_h=li_h))
    if how_ayri:
        pages.append(dict(kind="how"))
    band_info = []
    all_fams = []
    if not plain:
        ctx.atm_plan = atm_plani(ctx, groups)
    for bn, bsecs in groups:
        opener = dict(kind="opener", bant=bn)
        pages.append(opener)
        try:
            content, fams = paginate_bant_sonu(ctx, bn, bsecs, plain=plain)
        except Exception as ex:
            yedek_say("bant", "bant-%s" % bn, ex)
            content, fams = paginate_bant(ctx, bn, bsecs, plain=True)
        all_fams += fams
        pages += content
        band_info.append(dict(no=bn, bant=tbant(bn), secs=bsecs, opener=opener, content=content))
    for k, cols in enumerate(kolonla(dizin_ogeleri(groups), BODY_H - TOC_TITLE_H, BODY_H, cont_h=IDX_MARKA_H)):
        pages.append(dict(kind="index", cols=cols, ilk=(k == 0)))
    pages.append(dict(kind="order"))
    for n, p in enumerate(pages, 1):
        p["no"] = n
    starts, ends = {}, {}
    for p in pages:
        for b in p.get("blocks", []):
            fam = b.get("fam")
            if fam is None:
                continue
            for key in (("t", fam.sec["no"]), ("m", fam.sec["no"], fam.grp["ad"])):
                if key not in starts or p["no"] < starts[key]:
                    starts[key] = p["no"]
                ends[key] = max(ends.get(key, 0), p["no"])
    for bi in band_info:
        starts[("bant", bi["no"])] = bi["opener"]["no"]
        ends[("bant", bi["no"])] = bi["content"][-1]["no"] if bi["content"] else bi["opener"]["no"]
    starts["_son"] = ends
    return pages, band_info, starts, all_fams


# ==========================================================================
# Bileşenler (HTML)
# ==========================================================================
class R:
    """Çizim bağlamı (her üretimde yeni bir örnek; bkz. Cizim)."""
    img = None
    logo_src = "logo-yatay.png"
    qr_svg = True
    renk = {}


class Cizim:
    """Bir üretimin çizim durumu: görseller ve tek kullanımlık seçimler."""

    def __init__(self, img):
        self.img = img
        self.atm_kul = set()       # tür bandı ve açılışlarda kullanılan atmosfer fotoğrafları
        self.vurgu_satir = set()   # o sayfada öne çıkan satırlar (orta_gorsel)
        self.yer_tutucu = 0        # görselsiz satır kutuları


CANLI_LOGO = "/logo-yatay.png"     # görüntüleyicinin sunduğu logo


def logo(cls=""):
    return '<img class="lg ' + cls + '" src="' + CANLI_LOGO + '" alt="Alaçam Dağıtım">'


A_PATH = "M128 0H190L297.5 220.5H231.5L209 191.5L0 270ZM159.5 64.5L206.5 161.5H112.8Z"


# Bağlantı oku: satır içi SVG (Unicode ok karakterleri telefonlarda renkli emoji olarak çiziliyor)
OK_SVG = '<svg class="ik" viewBox="0 0 10 10" aria-hidden="true"><path d="M2.6 7.4 7.2 2.8M3.4 2.6h4v4"/></svg>'
# Sepet simgesi (yalnız fiyatlı düzende, sepet düğmesinde): okla aynı çizgi (.ik: dolgusuz, currentColor, kare uç). Sap ve iki tekerlek
# bir yolda, sepet gövdesi kapalı ayrı yolda (.sb): ürün listedeyken site/sepet.css gövdeyi doldurur.
SEPET_SVG = ('<svg class="ik" viewBox="0 0 10 10" aria-hidden="true"><path d="M1.4 2.4h1.2l.4 1.2M4.3 8.4h.2M7.2 8.4h.2"/>'
             '<path class="sb" d="M3 3.6h5.6l-.9 3H3.9z"/></svg>')


def a_mark(cls):
    return ('<svg class="' + cls + ' dek" viewBox="0 0 298 270" aria-hidden="true" focusable="false">'
            '<path fill-rule="evenodd" d="' + A_PATH + '"/></svg>')


TAB_TOP, TAB_STEP = 26.0, 32.0     # kenar sekmesi: 8 basamak (bant 1 en üstte)


def side_tab(bant, sec=None):
    """Kenar sekmesi: bant renginde, bandın harfleri; basamak banda göre (8 basamak) sayfa kenarından aşağı iner.
    Dikey yazı: sayfadaki ilk tür (yoksa bandın etiketi)."""
    b = BT.BANT.get(bant) or BT.BANT[8]
    top = TAB_TOP + (b["no"] - 1) * TAB_STEP
    lab = b["etiket"] if b["no"] != 8 else "–"
    sub = clip(tr_upper((sec or {}).get("ad") or ("ürün türleri" if b["no"] != 8 else "türsüz")), 22)
    return ('<div class="tab' + (" tab--k" if len(lab) > 1 else "") + '" style="top:' + fmt_mm(top) + '"><b>' + e(lab) +
            '</b><span>' + e(sub) + '</span></div>')


def tr_upper(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def running_head(section, sub, page):
    # ince gri şerit, küçük büyük harfle "TÜR / Marka"; sayfa numarası ve logo alttaki vurgu şeridinde
    return ('<div class="ts ts--r"><span class="rh"><b>' + e(tr_upper(section)) + '</b>' + (' / ' + e(sub) if sub else "") +
            '</span><i class="rh-c" aria-hidden="true"></i><span class="rh-w">' + e(ilt()["web"]) + '</span></div>')


def footer(no=None):
    """Alt şerit: web · telefon/WhatsApp · e-posta · adres (tek satır). Altında kalın vurgu şeridi: kutulu sayfa
    numarası ve logo."""
    c = ilt()
    return ('<div class="fs fs--r"><span><a href="' + e(with_utm(c["web_url"] + "/", "pdf")) + '"><b>' + e(c["web"]) + '</b></a><i>·</i>'
            '<a href="' + e(c["tel"]) + '">Tel / WhatsApp ' + e(c["telefon"]) + '</a><i>·</i><a href="' + e(c["mailto"]) + '">' +
            e(c["eposta"]) + '</a><i>·</i>' + e(c["adres_tam"]) + '</span>' + logo("lg--fb") + '</div>'
            '<div class="fb-r dek"><span class="fb-n">' + (str(no) if no else "") + '</span><span class="fb-t">Fiyat ve stok mağazada</span></div>')


def iletisim_satiri(cls="op-c"):
    """Tek satır: web · telefon · e-posta · adres (bant açılışları)."""
    c = ilt()
    return ('<p class="' + cls + '"><b>' + e(c["web"]) + '</b><i>·</i>Tel / WhatsApp ' + e(c["telefon"]) + '<i>·</i>' + e(c["eposta"]) +
            '<i>·</i>' + e(c["adres_tam"]) + '</p>')


def iletisim_blok(cls="", saat=False, tel=True):
    """Kapak / arka kapak iletişim bloğu: adres, telefon ve WhatsApp, e-posta, web (isteğe bağlı saatler, Instagram)."""
    c = ilt()
    parca = [("Adres", e(c["adres"]) + '<br>' + e(c["ilce_il"]), None),
             ("Telefon · WhatsApp", e(c["telefon"]), c["tel"]),
             ("E-posta", e(c["eposta"]), c["mailto"]),
             ("Web", e(c["web"]), with_utm(c["web_url"] + "/", "pdf"))]
    if not tel:
        parca = [x for x in parca if x[0] != "Telefon · WhatsApp"]
    if saat:
        parca += [("Çalışma saatleri", e(c["saatler"]).replace(" · ", "<br>"), None), ("Instagram", e(c["instagram"]), c["ig"])]
    return ('<address class="ilt ' + cls + '">' + "".join(
        '<span class="ilt-' + str(k) + '"><i>' + e(a) + '</i>' + ('<a href="' + e(u) + '">' + b + '</a>' if u else '<b>' + b + '</b>') + '</span>'
        for k, (a, b, u) in enumerate(parca)) + '</address>')


_QR_BIT = {}


def qr_bit(text):
    """QR matrisi "n:base64" olarak (satır satır, her baytta soldan sağa 8 kare; 1 = koyu). Sığmazsa None.
    Görüntüleyici (site/kitap.js > qrMatris) kareleri bundan çizer; SVG'nin kendisinden çok daha kısadır."""
    s = _QR_BIT.get(text)
    if s is not None:
        return s
    try:
        res = qr_matris(text)
    except Exception:
        res = None
    if res is None:
        return None
    n, rows, _mk = res
    buf = bytearray((n * n + 7) // 8)
    for r, bits in enumerate(rows):
        for c in range(n):
            if (bits >> c) & 1:
                k = r * n + c
                buf[k >> 3] |= 0x80 >> (k & 7)
    s = "%d:%s" % (n, base64.b64encode(bytes(buf)).decode("ascii"))
    if len(_QR_BIT) < 5000:
        _QR_BIT[text] = s
    return s


def qr_kutu(url):
    """QR kutusu: hesaplanmış matris data-qrm ile (görüntüleyici çizer); hesaplanamazsa yalnız data-qr."""
    m = qr_bit(url)
    return '<span class="qrc" data-qr="' + e(url) + '"' + (' data-qrm="' + m + '"' if m else '') + '></span>'


def qr(url, label="Mağazada gör", cls="", etiketsiz=False):
    """QR bağlantısı (bkz. qr_kutu). etiketsiz (v3 H.2): altında yazı yok; etiket yalnız aria-label."""
    if etiketsiz:
        return '<a class="qr ' + cls + '" href="' + e(url) + '" aria-label="' + e(label) + '">' + qr_kutu(url) + '</a>'
    return '<a class="qr ' + cls + '" href="' + e(url) + '">' + qr_kutu(url) + '<span class="mg">' + e(label) + '</span></a>'


# Zemini görüntüleyicide örneklenen ürün görselleri (atmosfer v3): satır, tür bandı karesi, tek ürün satırı, föy
ZEMIN_SINIF = ("timg", "tb3-ki", "sxi", "tfi", "ogi")
# Zebra satır zemini (atmosfer v3; sahip: nötr gri, çok açık): ekranda #FAFAFA, baskıda #F7F7F7 (#FAFAFA kâğıtta kaybolur)
ZEBRA = "#FAFAFA"
ZEBRA_BASKI = "#F7F7F7"


def kare_gorsel(url, box, R, handle=None, cls="timg"):
    """v3 (E, F): satırın kare görseli; görsel yoksa yer tutucu (kum zeminli kare, ortasında logodaki A). Yer tutucular sayılır."""
    if isinstance(url, str) and "cdn.shopify.com" in url:
        return R.img.tag(url, cls, mm=(box, box), handle=handle)
    R.yer_tutucu += 1
    return '<span class="ph ph--yt ' + cls + '" aria-hidden="true">' + a_mark("yt-a") + '</span>'


def props_line(items):
    return '<p class="props">' + "".join('<span><i>' + e(a) + '</i> <b>' + e(b) + '</b></span>' for a, b in items) + '</p>'


def blk(cls, gap, h, inner, extra=""):
    return ('<div class="blk ' + cls + '" style="margin-top:' + fmt_mm(gap) + ';height:' + fmt_mm(h) + '" data-h="' +
            ("%.2f" % h) + '"' + extra + '>' + inner + '</div>')


def aile_attr(fam):
    return ' data-aile="' + e(fam.aile_id) + '"'


def leaf_heading(b, R):
    """Marka başlığı: kısa renkli çizgi + marka adı (türde birden çok marka varsa). Başlığın bütün çizimi bu işlevde; ölçüleri
    LEAF_H, LEAF_GAP, AFTER_LEAF_GAP ve sayfalayıcı pre_blocks / lead_h ile bunları okur."""
    fam = b["fam"]
    n = len({r.get("handle") for l in fam.grp.get("yapraklar") or [] for f in l.get("aileler") or [] for r in rows_of(f)})
    # sahip (4 Aralık, seçenek 1 "kenar çubuğu"): solda iki satır boyu 1,4 mm çubuk (bandın vurgu rengi); ad Poppins 600 5,6 mm,
    # altında "Tür · N ürün"; zemin, çizgi, monogram yok. Ölçüler: LEAF_H 10, LEAF_GAP 7, AFTER_LEAF_GAP 3,5
    return blk("lf lf--k", b["gap"], b["h"],
               '<h2 class="lfh lfh--k"><span class="lfk-a">' + e(fam.grp["ad"]) + '</span><span class="lfk-m">' + e(fam.sec["ad"]) +
               ' · ' + num_tr(n) + ' ürün</span></h2>', ' id="' + marka_kimligi(fam.sec, fam.grp) + '"')


def tur_kimligi(sec):
    return "t-" + re.sub(r"[^a-z0-9-]+", "-", str(sec.get("no") or "").lower())[:70]


def marka_kimligi(sec, grp):
    return tur_kimligi(sec) + "--" + (slug(grp.get("ad") or "") or "marka")


def tur_kunye(sec):
    """v3 (D.1): "<n> ürün · <markalar>" (kalem sayısı üründen farklıysa "<n> ürün · <k> kalem · …")."""
    n_urun, n_satir, markalar = sec_sayilari(sec)
    s = num_tr(n_urun) + " ürün" + ((" · " + num_tr(n_satir) + " kalem") if n_satir != n_urun else "")
    mk = [m for m in markalar if m]
    return s + (" · " + ", ".join(mk) if mk else "")


def tur_bant_secimi(fam, h):
    """v3: bant kareleri. -> (biçim, [(url, handle)], ad boyu)"""
    bicim = "F" if h >= TUR_H - 0.01 else ("B" if h >= TUR_H_B - 0.01 else "C")
    kare = fam.tur_strip[0][2] if fam.tur_strip else []
    if bicim == "C":
        return bicim, [], 5.0
    n, boy = tur_kare_sayisi(fam.sec.get("ad") or "", len(kare), 4 if bicim == "F" else 5)
    return bicim, (kare[:n] if n >= 3 else []), (boy or 6.0)


def tur_bant(b, R):
    """Atmosfer v3 (D): tür başlığı. F: 44 mm atmosfer fotoğrafı + 26 mm bant; B: 26 mm bant (--b-ton1 zemin; solda tür adı ve künye,
    sağda 3–5 beyaz ürün karesi ve tür QR'ı); C: 13 mm kompakt bant (ad ve künye aynı satırda)."""
    fam = b["fam"]
    sec = fam.sec
    bicim, kare, boy = b.get("_kare") or tur_bant_secimi(fam, b["h"])
    kunye = tur_kunye(sec)
    if bicim == "C":
        inner = ('<div class="tb3 tb3--c"><h2 class="tb3-ad">' + e(sec["ad"]) + '</h2><p class="tb3-k">' + e(kunye) + '</p></div>')
        return blk("tu tu--v3 tu--c3", b["gap"], b["h"], inner, ' id="' + tur_kimligi(sec) + '"')
    foto = ""
    if bicim == "F":
        f = b.get("_ban")
        if f is None and fam.tur_strip:
            f = tur_banner_sec(fam.tur_strip[0], R)
        foto = ('<figure class="tb3-f dek">' + (R.img.tag(f[0], "tb3-fi", mm=(BODY_W, TUR_FOTO_H), handle=f[1]) if f else "") +
                '</figure>')
    kareler = "".join('<span class="tb3-kare kare">' + R.img.tag(u, "tb3-ki", mm=(TUR_KARE_IMG, TUR_KARE_IMG), handle=hd) +
                      '</span>' for u, hd in kare)
    url = search_url(sec["ad"])
    q = ('<a class="tb3-qr" href="' + e(url) + '" aria-label="' + e(sec["ad"]) + ': mağazada gör">' +
         qr_kutu(url) +
         '<span class="mg">Mağazada gör</span></a>')
    inner = (foto + '<div class="tb3"><div class="tb3-t"><h2 class="tb3-ad"' + ('' if boy >= 7.0 else ' style="font-size:' + fmt_mm(boy) + '"') +
             '>' + e(sec["ad"]) + '</h2><p class="tb3-k">' + e(kunye) + '</p></div><div class="tb3-r">' + kareler + q + '</div></div>')
    return blk("tu tu--v3 tu--" + bicim.lower() + "3", b["gap"], b["h"], inner, ' id="' + tur_kimligi(sec) + '"')


def tur_banner_sec(strip, R):
    """Tür bandının fotoğrafı: türün henüz kullanılmamış atmosfer fotoğrafı (kullanılmış sayılır); yoksa None."""
    _t, atm, kes = strip
    sec_a = next(((u, hd) for u, hd in atm if cdn_base(u) not in R.atm_kul), None)
    if sec_a is None and len(kes) < 3 and atm:
        sec_a = atm[0]
    if sec_a is not None:
        R.atm_kul.add(cdn_base(sec_a[0]))
    return sec_a


def slug(s):
    t = tr_lower(s)
    for a, b in (("ç", "c"), ("ğ", "g"), ("ı", "i"), ("ö", "o"), ("ş", "s"), ("ü", "u")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60]


def aile_kurali():
    """v3: aile adının üstündeki siyah çizgi (FAM_KURAL); başın ilk öğesi, blok genişliğinde (= ailenin tablosu). Alt grup ve devam başlıklarında yok."""
    return '<i class="fk" aria-hidden="true"></i>'


def fam_head(b, R):
    """v3 (H.1): aile başı: ad (Instrument Sans %85, 3,8 mm), açıklama (iki sütunlu akışta 1, geniş ailede 2 satır), özellik satırı; marka
    etiketi yok; QR yalnız qr_esik ve üstü satırlı ailede (10 mm, etiketsiz)."""
    fam = b["fam"]
    dar = getattr(fam, "yarim", False)
    q = qr(fam.qr, fam.qr_label, "qr--k", etiketsiz=True) if fam.qr_goster else ""
    nq = "" if q else " fx--nq"
    if fam.head == "compact":
        inner = aile_kurali() + '<div class="fx fx--c' + nq + '"><div class="fh"><h3>' + e(fam.title) + '</h3></div>' + q + '</div>'
        return blk("fam fam--c", b["gap"], b["h"], inner, ' id="' + fam.anchor + '"' + aile_attr(fam))
    props = fam.props[:3] if dar else fam.props
    txt = ('<div class="ft">' + ('<p class="fd' + (" fd--1" if dar else "") + '">' + e(fam.aciklama) + '</p>' if fam.aciklama else "") +
           (props_line(props) if props else "") + '</div>')
    inner = aile_kurali() + '<div class="fx' + nq + '"><div class="fh"><h3>' + e(fam.title) + '</h3></div>' + txt + q + '</div>'
    return blk("fam", b["gap"], b["h"], inner, ' id="' + fam.anchor + '"' + aile_attr(fam))


def cont_head(b):
    fam = b["fam"]
    # v3 (H.9): "Aile adı (devam)" tek öğe, gri ve ince; marka yok
    kil = '<i class="dk" aria-hidden="true"></i>'
    return blk("fam fam--d", b["gap"], b["h"], '<div class="fh"><h3 class="fh-d">' + e(fam.title or fam.brand) + ' (devam)</h3>' + kil +
               '</div>', aile_attr(fam))


def colgroup(cols, photo_w):
    cg = ""
    if photo_w:
        cg += '<col style="width:' + fmt_mm(photo_w) + '">'
    for c in cols:
        cg += '<col style="width:' + fmt_mm(c["w"]) + '">' if c["w"] else "<col>"
    return cg + '<col style="width:' + fmt_mm(COL_GO) + '">' + ('<col style="width:' + fmt_mm(COL_CART) + '">' if fiyatli() else "")


def thead(cols):
    th = '<th class="im c1"></th>'
    for c in cols:
        if c["key"] == "fy":
            th += '<th class="fy" scope="col">' + e(c["head"]) + '</th>'
            continue
        th += '<th class="' + c["cls"] + '">' + e(c["head"]) + '</th>'
    return '<thead><tr' + (' class="th2"' if baslik_h(cols) != TH_H else '') + '>' + th + '<th class="go"></th>' + \
        ('<th class="se"></th>' if fiyatli() else "") + '</tr></thead>'


def table_html(fam, seg, units, R):
    cols = seg.cols
    photo = seg.photo
    ncols = len(cols) + 2 + (1 if fiyatli() else 0)
    body = []
    zi = 0     # v3 zebra: çift satırlar; tablo ve alt grup başında yeniden başlar
    for u in units:
        if u["t"] == "sg":
            zi = 0
            sg = u["sg"]
            devam = '<i> (devam)</i>' if u.get("devam") else ""
            body.append('<tr class="sg"><td colspan="' + str(ncols) + '"><span>' + e(sg.get("baslik") or "") + devam +
                        '</span></td></tr>')
            continue
        r = u["row"]
        i = fam.row_index[id(r)]
        href = fam.href(r)
        vk = fam.ctx.varyant(r)
        bx = round(photo.box, 2)
        tds = ('<td class="im c1"><span class="tim kare" style="width:' + fmt_mm(bx) + ';height:' + fmt_mm(bx) + '">' +
               kare_gorsel(photo.img_of.get(id(r)), bx, R, r.get("handle")) + '</span></td>')
        for c in cols:
            if c["key"] == "fy":
                tds += '<td class="fy"' + dv(vk) + '></td>'       # boş: fiyatı görüntüleyici yazar
                continue
            v = c["vals"][i]
            cls = c["cls"] + (" bc" if c["key"] in ("barcode", "cb") else "")
            if c["key"] == "nm":
                sub = (c.get("subs") or [""] * (i + 1))[i] if c.get("subs") else ""
                tds += ('<td class="' + cls + (' nm2' if sub else "") + '"><a href="' + e(href) + '">' +
                        ('<b>' + e(v or DASH) + '</b><small>' + e(sub) + '</small>' if sub else e(v or DASH)) + '</a></td>')
            else:
                tds += '<td class="' + cls + '">' + e(v if v not in (None, "") else DASH) + '</td>'
        tds += '<td class="go"><a href="' + e(href) + '" aria-label="' + e(fam.qr_label) + '">' + OK_SVG + '</a></td>' + sepet_hucresi(vk)
        rc = "rs" if photo.satir else ("r8" if u.get("h_ilk", u["h"]) > ROW_H + 0.01 else "")
        if id(r) in R.vurgu_satir:
            # atmosfer v2 (C.1): öne çıkan ürünün satırı; görsel sütununun solunda satır boyunca sarı çizgi
            rc = (rc + " vr").strip()
        zi += 1
        if zi % 2 == 0:
            rc = (rc + " z").strip()
        if u.get("sar"):
            rc = (rc + " r2").strip()     # T3: etiket iki satıra sarar
        st = (' style="height:' + fmt_mm(u["h"]) + '"') if u.get("sar") and u["h"] > u.get("h_ilk", u["h"]) + 0.01 else ""
        body.append('<tr' + dv(vk, r) + (' class="' + rc + '"' if rc else "") + st + '>' + tds + '</tr>')
    return ('<table class="lt"><colgroup>' + colgroup(cols, photo.col_w) + '</colgroup>' + thead(cols) +
            '<tbody>' + "".join(body) + '</tbody></table>')


def matrix_html(fam, seg, units, R):
    x = seg.extra
    keys, widths = x["col_keys"], x["widths"]
    cg = '<col style="width:' + fmt_mm(PHOTO_BOX_1 + 2.0) + '"><col>' + "".join('<col style="width:' + fmt_mm(w) + '">' for w in widths)
    if x["two_level"]:
        tops = []
        for k in keys:
            if tops and tops[-1][0] == k[0]:
                tops[-1][1] += 1
            else:
                tops.append([k[0], 1])
        # v3 (I.15): rowspan yok: üst satırda görsel ve ad sütunları boş, eksen adı alt satırda
        r1 = '<th class="im c1"></th><th class="nm"></th>' + "".join('<th class="mt" colspan="' + str(n) + '">' + e(v) + '</th>' for v, n in tops)
        r2 = '<th class="im c1"></th><th class="nm">' + e(x["row_axis"]) + '</th>' + "".join('<th class="mc">' + e(k[1]) + '</th>' for k in keys)
        th = '<thead><tr class="th2a">' + r1 + '</tr><tr class="th2b">' + r2 + '</tr></thead>'
    else:
        th = '<thead><tr><th class="im c1"></th><th class="nm">' + e(x["row_axis"]) + '</th>' + "".join(
            '<th class="mc">' + e(k[-1]) + '</th>' for k in keys) + '</tr></thead>'
    body = []
    for u in units:
        v, cells = u["mrow"]
        pic = x["photos"].get(v)
        tds = ('<td class="im c1"><span class="tim kare" style="width:' + fmt_mm(PHOTO_BOX_1) + ';height:' + fmt_mm(PHOTO_BOX_1) + '">' +
               kare_gorsel(pic, PHOTO_BOX_1, R, fam.img_handle(pic) if pic else None) + '</span></td><td class="nm">' + e(v) + '</td>')
        for k in keys:
            r = cells.get(k)
            if r is None:
                tds += '<td class="mc"></td>'
            else:
                inner = e(r["sku"]) if r.get("sku") else '<i class="sq"></i>'
                tds += '<td class="mc"' + dv(fam.ctx.varyant(r), r) + '><a href="' + e(fam.href(r)) + '">' + inner + '</a></td>'
        rc = ("r8" if u["h"] > ROW_H + 0.01 else "") + (" z" if len(body) % 2 == 1 else "")
        body.append('<tr' + (' class="' + rc.strip() + '"' if rc.strip() else "") + '>' + tds + '</tr>')
    return '<table class="lt lt--mx"><colgroup>' + cg + '</colgroup>' + th + '<tbody>' + "".join(body) + '</tbody></table>'


def seg_block(b, R):
    fam, seg, units = b["fam"], b["seg"], b["units"]
    pre = ""
    if seg.title and b.get("first"):
        pre += '<h4 class="tt">' + e(seg.title) + '</h4>'
    if seg.kind == "matrix":
        return blk("tb", b["gap"], b["h"], pre + matrix_html(fam, seg, units, R), aile_attr(fam))
    if b.get("gorselli"):
        og = orta_gorsel(fam, units, b["h"], R)          # önce görsel: öne çıkan satır tablo çizilirken işaretlenir
        if og:
            return blk("tb tb--og", b["gap"], b["h"], pre + '<div class="ogg">' + og + '<div class="og-t">' + table_html(fam, seg, units, R) +
                       '</div></div>', aile_attr(fam) + ' data-og="' + ("%.2f" % (ORTA_KUTU_MIN + ORTA_KUNYE_H)) + '"')
    return blk("tb", b["gap"], b["h"], pre + table_html(fam, seg, units, R), aile_attr(fam))


def single_block(b, R):
    """E: tek satırlı aile: küçük görsel, ad, değerler tek satırda, bağlantı oku."""
    fam = b["fam"]
    r = fam.rows[0]
    href = fam.href(r)
    vk = fam.ctx.varyant(r)
    # fiyatlı düzen: ad satırının sonunda fiyat yeri ve sepet düğmesi
    fy = ('<span class="fy"' + dv(vk) + '></span>' + sepet_dugmesi(vk)) if fiyatli() else ""
    # atmosfer v2 (A.4): 14 mm tek ürün satırı; 11 mm görsel, ad (tek satır) + bağlantı, altında değerler
    vr = id(r) in R.vurgu_satir
    # v3 (H.1, H.2): tek ürün satırında marka etiketi ve QR yok; ad bağlantı, sonunda sakin bağlantı işareti
    inner = (aile_kurali() + '<div class="sx sx--t' + (" vr" if vr else "") + '"><span class="sxk kare">' +
             kare_gorsel(fam.single_img, SXI, R, r.get("handle"), "sxi") + '</span>'
             '<div class="sxt"><div class="sxa"><a class="sxn" href="' + e(href) + '">' + e(fam.title) + '</a><a class="ar" href="' +
             e(href) + '" aria-label="' + e(fam.qr_label) + '">' + OK_SVG + '</a>' + fy + '</div>' +
             (props_line(fam.single_bits) if fam.single_bits else "") + '</div></div>')
    return blk("fam fam--s fam--t", b["gap"], b["h"], inner, ' id="' + fam.anchor + '"' + aile_attr(fam) + dv(vk, r))


def hero_block(b, R):
    fam = b["fam"]
    kv = ""
    if fam.figures:
        kv = '<div class="kv3" style="grid-template-columns:repeat(3,minmax(0,1fr))">' + "".join(
            '<div><b' + (' class="kvs"' if len(a) > 6 else "") + '>' + e(a) + '</b><span>' + e(l) + '</span></div>'
            for a, l in fam.figures) + '</div>'
    feats = '<ul class="feat">' + "".join('<li>' + e(x) + '</li>' for x in fam.bullets) + '</ul>' if fam.bullets else ""
    # v3 (B, F): görsel kutusu kum zeminli, çerçevesiz, 57 × 57 (görsel 49 × 49, ortalı); marka etiketi yok; QR yalnız büyük ailede
    k = HERO_H - 8.0
    inner = (aile_kurali() + '<div class="tfb tfb3' + ("" if fam.qr_goster else " tfb--nq") + '"><span class="tfk kare">' +
             kare_gorsel(fam.hero_img, k, R, fam.img_handle(fam.hero_img), "tfi") + '</span><div class="fh"><h3>' + e(fam.title) +
             '</h3></div><div class="tft"><p class="fd">' + e(fam.intro) + '</p>' + kv + feats + '</div>' +
             (qr(fam.qr, fam.qr_label, "qr--k", etiketsiz=True) if fam.qr_goster else "") + '</div>')
    return blk("tf", b["gap"], b["h"], inner, ' id="' + fam.anchor + '"' + aile_attr(fam))


def orta_gorsel(fam, units, h, R):
    """Orta kademe: ailenin öne çıkan ürünü solda büyük görsel, altında adı ve (varsa) stok kodu; satırı sarı çizgiyle işaretlenir.
    Önce temiz kesik görselli satır, yoksa görseli olan ilk satır. -> html ("" ise görsel yok)"""
    satirlar = [u["row"] for u in units if u["t"] == "u" and u.get("row") is not None]
    aday = []
    for r in satirlar:
        u, tz = _aday_gorseli(r, fam, R)
        if u:
            aday.append((not tz, len(aday), r, u))
    if not aday:
        return ""
    _tz, _k, r, u = min(aday, key=lambda t: t[:2])
    R.vurgu_satir.add(id(r))
    kutu = max(ORTA_KUTU_MIN, min(ORTA_KUTU_MAX, h - ORTA_KUNYE_H))
    kare = min(kutu, ORTA_GORSEL_W) - 4.0
    href = fam.href(r)
    ad = (r.get("etiket") or "").strip() or label_of(r) or fam.title
    alt = (r.get("sku") or "").strip()                 # aile adı hemen üstteki başta yazıyor; künyede yinelenmez
    return ('<figure class="og"><a class="og-k kare" href="' + e(href) + '" style="height:' + fmt_mm(kutu) + '">' +
            R.img.tag(u, "ogi", mm=(kare, kare), handle=r.get("handle")) + '</a><figcaption><a class="og-ad" href="' + e(href) +
            '">' + e(ad) + '</a>' + ('<span class="og-alt">' + e(alt) + '</span>' if alt else "") + '</figcaption></figure>')


def render_block(b, R):
    try:
        t = b["type"]
        if t == "akis":
            # iki sütunlu akış: her sütun kendi bloklarıyla (baş, tablo, devam); yükseklik uzun sütununki
            return ('<div class="blk ikili" style="margin-top:' + fmt_mm(b["gap"]) + ';height:' + fmt_mm(b["h"]) + '" data-h="' +
                    ("%.2f" % b["h"]) + '">' + "".join('<div class="kol">' + "".join(render_block(x, R) for x in kol) + '</div>'
                                                       for kol in b["kol"]) + '</div>')
        if t == "tur":
            return tur_bant(b, R)
        if t == "leaf":
            return leaf_heading(b, R)
        if t == "head":
            fam = b["fam"]
            if fam.head == "hero":
                return hero_block(b, R)
            if fam.head == "single":
                return single_block(b, R)
            if fam.head == "yok":
                return blk("fam fam--y", b["gap"], b["h"], "", ' id="' + fam.anchor + '"' + aile_attr(fam))
            return fam_head(b, R)
        if t == "cont":
            return cont_head(b)
        return seg_block(b, R)
    except Exception as ex:
        yedek_say("blok", _blok_kimligi(b), ex)
        return fallback_block(b)


def _blok_kimligi(b):
    try:
        fam = b.get("fam")
        return (getattr(fam, "f", None) or {}).get("id") or b.get("type") or ""
    except Exception:
        return ""


def fallback_block(b):
    """Bir blok çizilemezse: aynı yükseklikte sade liste (ad, stok kodu, bağlantı). Sayfalama bozulmaz."""
    fam = b.get("fam")
    try:
        title = e(fam.title) if fam is not None else ""
        rows = []
        for u in b.get("units") or []:
            for r in ([u.get("row")] if u.get("row") is not None else []) + list(
                    (u.get("mrow") or (None, {}))[1].values()):
                if isinstance(r, dict):
                    rows.append(r)
        if b.get("type") in ("head", "cont", "leaf", "tur") or not rows:
            inner = '<div class="fh"><h3>' + title + '</h3></div>'
            cls = "fam fam--d" if b.get("type") != "leaf" else "lf"
        else:
            ctx = getattr(fam, "ctx", None)
            vks = [ctx.varyant(r) if ctx is not None else None for r in rows]
            inner = '<table class="lt"><tbody>' + "".join(
                '<tr' + dv(vk, r) + '><td class="sk c1">' + e(r.get("sku") or DASH) + '</td><td class="nm"><a href="' + e(with_utm(r.get("url") or SITE, "pdf")) +
                '">' + e(label_of(r) or DASH) + '</a></td>' + ('<td class="fy"' + dv(vk) + '></td>' if fiyatli() else "") + sepet_hucresi(vk) + '</tr>'
                for r, vk in zip(rows, vks)) + '</tbody></table>'
            cls = "tb"
        return blk(cls + " yedek", b.get("gap", 0), b.get("h", 0), inner, aile_attr(fam) if fam is not None else "")
    except Exception as ex:
        yedek_say("blok_bos", _blok_kimligi(b), ex)
        return blk("tb yedek", b.get("gap", 0), b.get("h", 0), "")


def page_wrap(no, cls, inner, bolum="", renk=INK, bant=None):
    return ('<section class="sayfa pg ' + cls + '" id="s' + str(no) + '" data-no="' + str(no) + '" data-bolum="' + e(bolum) + '"' +
            (' data-bant="' + str(bant) + '"' if bant else "") + ' style="' + renk_stil(renk) + (bant_stil(bant) if bant else "") + '">' +
            inner + '</section>')


def content_page(p, R):
    sec = p.get("sec") or {}
    b = tbant(p.get("bant") if p.get("bant") in BT.BANT else 8)
    crumb = p.get("crumb")
    R.img.sayfa = set()
    R.vurgu_satir = set()                             # öne çıkan satırlar (orta_gorsel): solda bant renginde çizgi
    # tür bandının fotoğrafı ve kareleri çizimden önce seçilir
    for x in p["blocks"]:
        f_ = x.get("fam")
        if x["type"] == "tur" and f_ is not None and f_.tur_strip and x["h"] >= TUR_H - 0.01:
            x["_ban"] = tur_banner_sec(f_.tur_strip[0], R)
        if x["type"] == "tur" and f_ is not None:
            x["_kare"] = tur_bant_secimi(f_, x["h"])
    body = "".join(render_block(x, R) for x in p["blocks"])
    unused = BODY_H - p["used"]
    return page_wrap(p["no"], "pg--in pg--ic pg--v3", running_head(crumb[0] if crumb else sec.get("ad", ""), crumb[1] if crumb else "", p["no"]) +
                     side_tab(b["no"], sec) + '<div class="body" data-bos="' + ("%.1f" % unused) + '">' + body + '</div>' +
                     footer(p["no"]), sec.get("no") or "", b["renk"], b["no"])


def _aday_gorseli(r, fam, R):
    """Satırın öne çıkarılacak görseli ve temiz kesik olup olmadığı: (url, temiz) ya da (None, False)."""
    p = R.img.ctx.product(r) if R.img.ctx is not None else None
    imgs = [u for u in ((p or {}).get("images") or []) if isinstance(u, str) and "cdn.shopify.com" in u]
    ilk = imgs[0] if imgs else (p or {}).get("image")
    ri = r.get("image") if fam.layout != "single" else (r.get("image") or fam.single_img)
    temiz = temiz_kume()
    if isinstance(ri, str) and "cdn.shopify.com" in ri:
        if cdn_base(ri) in temiz:
            return ri, True
        if isinstance(ilk, str) and cdn_base(ilk) == cdn_base(ri):
            return ri, False
        return ri, False
    if isinstance(ilk, str) and "cdn.shopify.com" in ilk:
        return ilk, cdn_base(ilk) in temiz
    return None, False


def katalog_sayilari(secs):
    """-> (tür sayısı, marka sayısı, ürün sayısı) — yapıdaki veriden."""
    turler, markalar, handles = 0, set(), set()
    for s_ in secs:
        if s_.get("tur", s_.get("ad")):
            turler += 1
        for g in s_.get("gruplar") or []:
            m = g.get("marka") if "marka" in g else g.get("ad")
            if m and m != "Markasız":
                markalar.add(m)
            for l in g.get("yapraklar") or []:
                for f in l.get("aileler") or []:
                    handles |= {r.get("handle") for r in rows_of(f)}
    return turler, len(markalar), len(handles)


def bant_aileleri(secs):
    """Bir bandın (ya da bütün kataloğun) aileleri: [(satır sayısı, sıra, aile, satırlar)]."""
    fams = []
    for s_ in secs:
        for g in s_.get("gruplar") or []:
            for l in g.get("yapraklar") or []:
                for f in l.get("aileler") or []:
                    rs = rows_of(f)
                    fams.append((len(rs), len(fams), f, rs))
    return fams


def cover_page(p, band_info, secs, R):
    t, m, u = katalog_sayilari(secs)
    sayi = num_tr(t) + ' ürün türü · ' + num_tr(m) + ' marka · ' + num_tr(u) + ' ürün'
    # sarı zemin, logo, başlık, sayılar, logodaki eğik A, harf bantları (tür sayılarıyla), iletişim;
    # şerit: alt üçte birde beş eşit beyaz kare, beyaz zeminde kesik ürün fotoğrafları
    bl = ('<ol class="cvs-l">' + "".join(
        '<li style="' + renk_stil(bi["bant"]["renk"]) + bant_stil(bi["no"]) + '"><b>' + e(bi["bant"]["etiket"] if bi["no"] != 8 else "–") + '</b><span>' +
        e(("%d ürün türü" % len(bi["secs"])) if bi["no"] != 8 else "Türü girilmemiş") + '</span></li>' for bi in band_info) + '</ol>')
    return page_wrap(p["no"], "pg--cover pg--cover-s pg--cover-sade",
                     logo("lg--cover") + iletisim_blok("ilt--cv ilt--sag") +
                     '<h2 class="cvs-h">Ürün<br>Kataloğu<br><span>' + katalog_yili() + '</span></h2>'
                     '<p class="cvs-s">Tüm ihtiyaçlarınız, tek adres.</p><p class="cvs-n">' + sayi + '</p>' +
                     '<div class="cvs-b"><h3>Ürün türleri, harf bantlarında</h3>' + bl + '</div>' + a_mark("cvs-a"), "_kapak")


def how_to_read_v2(R, fams):
    """Atmosfer: "nasıl okunur" örneği için gerçek bir aileden iki satır seçer, şeridi how_serit çizer."""
    temiz = temiz_kume()
    ex = None
    # kademe: örnek, görsel + tablo çizilen (orta) bir aileden; yoksa az verili bir aileden
    sirali = sorted(fams, key=lambda f: 0 if getattr(f, "kademe", "") == "orta" else 1)
    for f in sirali:
        if not (getattr(f, "kademe", "tam") in ("orta", "yarim") and f.layout in ("satir", "liste") and f.segs and f.segs[0].kind == "table" and f.segs[0].photo is not None):
            continue
        us = [u for u in f.segs[0].units if u["t"] == "u"][:3]
        if len(us) == 3 and all(u["row"].get("sku") for u in us) and not any(u2["t"] == "sg" for u2 in f.segs[0].units[:4]):
            if not serit_sigar(f, us[:2]):
                continue
            if any(cdn_base(f.segs[0].photo.img_of.get(id(u["row"])) or "") in temiz for u in us):
                ex = (f, us)
                break
    return how_serit(ex, R)


HOW_S_LEGEND = [
    ("1", "Stok kodu", "Siparişte ve aramada kullanılan kod. Kodu olmayan satırda “—” görünür."),
    ("2", "Ürün", "Satıra dokunun: PDF'te mağaza sayfası, internetteki katalogda sipariş kartı açılır."),
    ("3", "Ölçü ve ambalaj", "Hacim, koli içi, barkod. Bütün satırlarda aynı olan değer ailenin başında yazar."),
    ("4", "Öne çıkan ürün, QR", "Solunda renkli çizgi olan satırın ürünü tablonun solunda büyük görselle. Türün bandındaki QR: "
                                "türün mağaza sayfası."),
]


def serit_sigar(fam, us):
    """v3 şeridi örneği: ailenin tam genişlik sütunlarıyla (görsel, ok ve fiyatlı düzende fiyat ve sepet dahil) HOW_S_X genişliğinde
    örnek satırların adı kesilmeden sığar mı. Sığmayan aile örnek seçilmez (sıradaki uygun aileye geçilir)."""
    seg = fam.segs[0]
    cols = getattr(seg, "_tam_cols", seg.cols)
    nm = next((c for c in cols if c["key"] == "nm"), None)
    if nm is None:
        return False
    stil = "b" if any(nm.get("subs") or []) else "nm"
    kalan = HOW_S_X - (seg.photo.col_w if seg.photo is not None else 0.0) - go_w() - sum(c["w"] for c in cols if c["key"] != "nm" and c.get("w"))
    gerek = max([yazi_w(nm["vals"][fam.row_index[id(u["row"])]] or DASH, stil) for u in us] + [yazi_w(nm.get("head") or "", "th")]) + KADEME_PAY
    return gerek <= kalan


def how_serit(ex, R):
    """Atmosfer v3 (T6): içindekilerin altında sabit yükseklikli (HOW_S_H) şerit: solda gerçek bir ailenin iki satırı (1–4 işaretli),
    sağda 2 × 2 açıklama. ex: (aile, satır birimleri) ya da None (yalnız açıklama)."""
    tbl = fam_ad = ""
    if ex is not None:
        fam, us = ex
        us = us[:2]
        ad = sorted([(r, _aday_gorseli(r, fam, R)) for r in (u["row"] for u in us)], key=lambda t: (not t[1][1], -temiz_puan(t[1][0] or "")))
        eski = R.vurgu_satir
        R.vurgu_satir = {id(ad[0][0])}
        seg0 = fam.segs[0]
        eski_cols = seg0.cols
        seg0.cols = getattr(seg0, "_tam_cols", seg0.cols)     # örnek şeritte sütunlar işaretlere yer bırakan tam genişlik ölçüsüyle
        try:
            tbl = table_html(fam, seg0, us, R)
        finally:
            R.vurgu_satir = eski
            seg0.cols = eski_cols
        th = re.search(r"<thead>.*?</thead>", tbl, re.S)
        if th:
            t = th.group(0)
            t = t.replace('>Stok kodu</th>', '><b class="mk">1</b> Stok kodu</th>', 1)
            t = re.sub(r'(<th class="nm[^"]*">)', r'\1<b class="mk">2</b> ', t, count=1)
            t = re.sub(r'(<th class="(?:n|tx)">)', r'\1<b class="mk">3</b> ', t, count=1)
            tbl = tbl.replace(th.group(0), t)
        tbl = re.sub(r'(<tr(?: data-(?:v|pk|kl)="[^"]*")* class="[^"]*\bvr\b[^"]*"><td class="[^"]*\bim\b[^"]*">)', r'\1<b class="mk mk--vr">4</b>', tbl, count=1)
        fam_ad = '<p class="hs-f">' + e(fam.title) + '</p>'
    lg = "".join('<li><b class="mk">' + a + '</b><div><strong>' + e(b_) + '</strong> ' +
                 e(c) + '</div></li>' for a, b_, c in HOW_S_LEGEND)
    return ('<section class="how how-s" style="height:' + fmt_mm(HOW_S_H) + ';margin-bottom:' + fmt_mm(HOW_S_ALT) + '">'
            '<h2>Bu katalog nasıl okunur</h2><div class="hs-g"><div class="hs-x fam">' + fam_ad + tbl + '</div><ol class="lgd hs-l">' + lg +
            '</ol></div></section>')


def how_to_read(R, fams):
    """"Bu katalog nasıl okunur" şeridi (how_serit); örnek seçilemezse yalnız açıklama."""
    try:
        return how_to_read_v2(R, fams)
    except Exception as ex:
        yedek_say("nasil", "", ex)
        return how_serit(None, R)


def _kolon_html(cols, satir):
    return '<div class="tc">' + "".join('<ol>' + "".join(satir(it) for it in c) + '</ol>' for c in cols) + '</div>'


def toc_page(p, starts, order_no, index_no, ctx, R, fams):
    ends = starts.get("_son", {})

    def satir(it):
        if it["t"] == "h":
            b = tbant(it["bant"])
            a = starts.get(("bant", it["bant"]), 1)
            z = ends.get(("bant", it["bant"]), a)
            lab = b["etiket"]
            return ('<li class="tb" style="' + renk_stil(b["renk"]) + bant_stil(b["no"]) + '"><a href="#s' + str(a) + '"><b>' + e(lab) + '</b><span>' +
                    ("devam" if it.get("devam") else ("%d tür" % it["n"] if b["no"] != 8 else "")) + '</span><i>' +
                    str(a) + ("–" + str(z) if z != a else "") + '</i></a></li>')
        sec = it["sec"]
        n = starts.get(("t", sec["no"]), starts.get(("bant", it["bant"]), 1))
        return ('<li><a href="#s' + str(n) + '"><span>' + e(sec["ad"]) + '</span><small>' + str(sec_sayilari(sec)[0]) + '</small><i>' +
                str(n) + '</i></a></li>')
    son = ""
    if p.get("how") or p.get("son"):
        son = ('<p class="toc-z"><a href="#s' + str(index_no) + '">Marka dizini <i>' + str(index_no) + '</i></a>'
               '<a href="#s' + str(order_no) + '">Nasıl sipariş verilir · iletişim <i>' + str(order_no) + '</i></a></p>')
    how = how_to_read(R, fams) if p.get("how") else ""
    kolon = _kolon_html(p["cols"], satir)
    if p.get("li_h"):
        kolon = kolon.replace('<div class="tc">', '<div class="tc tc--v" style="--li-h:' + fmt_mm(p["li_h"]) + '">', 1)
    return page_wrap(p["no"], "pg--in pg--toc", running_head("İçindekiler", "Ürün Kataloğu " + katalog_yili(), p["no"]) +
                     '<div class="body body--toc">' + ('<h2 class="toc-h">İçindekiler</h2><p class="toc-not">Her türün yanında '
                                                       '<small>ürün sayısı</small> ve başladığı sayfa. Bir türe dokunun: o sayfa açılır.</p>'
                                                       if p.get("ilk") else "") +
                     kolon + son + how + '</div>' + footer(p["no"]), "_icindekiler")


def how_page(p, order_no, index_no, ctx, R, fams):
    son = ('<p class="toc-z"><a href="#s' + str(index_no) + '">Marka dizini <i>' + str(index_no) + '</i></a>'
           '<a href="#s' + str(order_no) + '">Nasıl sipariş verilir · iletişim <i>' + str(order_no) + '</i></a></p>')
    return page_wrap(p["no"], "pg--in pg--toc pg--how", running_head("Bu katalog nasıl okunur", "Ürün Kataloğu " + katalog_yili(), p["no"]) +
                     '<div class="body body--toc">' + son + how_to_read(R, fams) + '</div>' + footer(p["no"]), "_nasil")


def index_page(p, starts, R):
    def satir(it):
        if it["t"] == "h":
            return ('<li class="mb"><b>' + e(it["marka"]) + '</b><span>' + ("devam" if it.get("devam") else
                                                                          ("%d tür" % it["n"] if it["n"] > 1 else "")) + '</span></li>')
        sec, g = it["sec"], it["grp"]
        b = sec_bant(sec)
        n = starts.get(("m", sec["no"], g.get("ad")), starts.get(("t", sec["no"]), 1))
        return ('<li style="' + renk_stil(b["renk"]) + bant_stil(b["no"]) + '"><a href="#s' + str(n) + '"><u></u><span>' + e(sec["ad"]) + '</span><i>' +
                str(n) + '</i></a></li>')
    return page_wrap(p["no"], "pg--in pg--toc pg--idx", running_head("Marka dizini", "Markalar ve türleri", p["no"]) +
                     '<div class="body body--toc">' + ('<h2 class="toc-h">Marka dizini</h2>' if p.get("ilk") else "") +
                     _kolon_html(p["cols"], satir) + '</div>' + footer(p["no"]), "_markalar")


# Açılış listesi yoğunluk kademeleri: (sınıf, sütun, satır yüksekliği mm, iki satırlı mı)
OPENER_DENSITY = [("", 2, 9.6, True), ("op-l--d", 2, 7.4, True), ("op-l--s", 2, 5.0, False), ("op-l--s op-l--3", 3, 4.3, False)]
OPENER_LIST_TOP = 112.0    # liste başlangıcı (mm, sayfa üstünden)


def opener_page(p, bi, starts, ctx, R):
    """Bant açılışı: üstte kenardan kenara atmosfer fotoğrafı (sayfanın %47'si; çok türlü bantta %38), altta orta
    gri zeminde dev bant harfi, ince "N ürün türü" satırı, sarı çizgi, sayı satırı, iki sütunlu tür listesi, en altta iletişim."""
    b, secs = bi["bant"], bi["secs"]
    a = bi["opener"]["no"]
    z = starts.get("_son", {}).get(("bant", bi["no"]), a)
    rng = str(a) + ("–" + str(z) if z != a else "")
    fams = bant_aileleri(secs)
    nrows = sum(x[0] for x in fams)
    handles = {r.get("handle") for x in fams for r in x[3]}
    n_tur = sum(1 for s_ in secs if s_.get("tur", s_.get("ad")))
    # fotoğraf: bandın türlerinden kullanılmamış atmosfer fotoğrafı (kalabalık tür önce), yoksa büyük temiz kesik ürün
    foto, foto_h = acilis_fotografi(secs, ctx, R.atm_kul), acilis_foto_h(secs)
    top = foto_h + 50.0                       # liste başı
    limit = 297.0 - 12.0
    dens = OPENER_DENSITY[-1]
    for d in OPENER_DENSITY:
        if math.ceil(len(secs) / d[1]) * d[2] <= limit - top + 1e-6:
            dens = d
            break
    per = max(1, int((limit - top) / dens[2] + 1e-6))
    shown, more = secs, 0
    if math.ceil(len(secs) / dens[1]) > per:
        shown = secs[:per * dens[1] - 1]
        more = len(secs) - len(shown)
    k = math.ceil(len(shown) / dens[1]) if shown else 0

    def line(s_):
        n = starts.get(("t", s_["no"]), a)
        mk = " · ".join(g.get("ad") or "" for g in s_.get("gruplar") or [])
        if dens[3]:
            return ('<li><a href="#s' + str(n) + '"><b>' + e(s_["ad"]) + '</b><i>' + str(n) + '</i></a><span class="op-m">' + e(mk) +
                    '</span></li>')
        return '<li><a href="#s' + str(n) + '"><b>' + e(s_["ad"]) + '</b><span class="op-m">' + e(mk) + '</span><i>' + str(n) + '</i></a></li>'
    cols = [shown[i * k:(i + 1) * k] for i in range(dens[1])] if k else [[] for _ in range(dens[1])]
    items = "".join('<ul>' + "".join(line(x) for x in c) + '</ul>' for c in cols)
    if more:
        items += '<p class="op-more">… ve ' + str(more) + ' tür daha: içindekiler, sayfa 2</p>'
    if foto:
        R.atm_kul.add(cdn_base(foto[0]))
        ust = ('<figure class="opa-f dek">' + R.img.tag(foto[0], "opa-i", mm=(210, foto_h), handle=foto[1]).replace(
            'loading="lazy"', 'loading="eager"') + '</figure>')
    else:
        k_ = next(iter(temiz_tur(max(secs, key=lambda s_: sec_sayilari(s_)[1]), ctx, 1)), None) if secs else None
        k_ = k_ or (opener_pics(fams, 1) or [None])[0]
        ust = ('<figure class="opa-f opa-f--k dek">' + (R.img.tag(k_[0], "opa-i", mm=(foto_h - 24, foto_h - 24), handle=k_[1])
                                                       if k_ else "") + '</figure>')
    lab = b["etiket"] if b["no"] != 8 else "Türsüz"
    return page_wrap(p["no"], "pg--open pg--open-atmosfer",
                     '<div class="opa-ic" style="height:' + fmt_mm(foto_h) + '">' + ust + '</div>'
                     '<div class="opa-u" style="top:' + fmt_mm(foto_h + 9) + '"><span class="opa-n">' + e(lab) + '</span><div class="opa-t">'
                     '<span class="opa-k">Ürün türleri · ' + e(ilt()["web"]) + '</span><h2 class="opa-h">' +
                     e(("%d ürün türü" % n_tur) if b["no"] != 8 else "Türü boş ürünler") + '</h2><i class="opr-c" aria-hidden="true"></i>'
                     '<p class="opr-s">' + num_tr(len(handles)) + " ürün · " + num_tr(nrows) + " kalem · sayfa " + rng + '</p></div></div>'
                     '<div class="op-l ' + dens[0] + '" style="top:' + fmt_mm(top) + ';grid-template-columns:repeat(' + str(dens[1]) +
                     ',minmax(0,1fr))">' + items + '</div>' + iletisim_satiri() + side_tab(b["no"]), "_bant", b["renk"], b["no"])


def acilis_foto_h(secs):
    """Bant açılışının fotoğraf yüksekliği (mm): tür listesine kalan yere göre."""
    if len(secs) <= 6:
        return 150.0                          # az türlü bant: fotoğraf yarı sayfa, liste sakin
    if math.ceil(len(secs) / 2) * 9.6 <= 297.0 - 140.0 - 58.0 - 12.0:
        return 140.0
    return 113.0                              # çok türlü bant: fotoğraf %38, liste sıkışmaz


OPENER_PICS = 7            # açılış bandında görsel sayısı (6–8 aralığında)


def opener_pics(fams, adet=None):
    """En büyük ailelerden (satır sayısına göre) farklı görseller; her aileden önce bir tane. Dokulu / renkli zeminli diye
    elenen görseller (kapak_gorselleri.json > elenen) yalnız başka görsel kalmazsa, en sonda gelir."""
    adet = adet or OPENER_PICS
    order = sorted(fams, key=lambda t: (-t[0], t[1]))
    out, seen, geri = [], set(), []
    kotu = elenen_gorseller()

    def add(u, hd):
        if isinstance(u, str) and "cdn.shopify.com" in u and cdn_base(u) not in seen:
            seen.add(cdn_base(u))
            (geri if cdn_base(u) in kotu else out).append((u, hd))

    for _n, _i, f, rs in order:
        u = f.get("gorsel") or next((r.get("image") for r in rs if r.get("image")), None)
        hd = next((r.get("handle") for r in rs if cdn_base(r.get("image")) == cdn_base(u)), None) if u else None
        add(u, hd)
        if len(out) >= adet:
            return out
    for _n, _i, f, rs in order:
        for r in rs:
            add(r.get("image"), r.get("handle"))
            if len(out) >= adet:
                return out
    return (out + geri)[:adet]


def order_page(p, ctx, R):
    steps = [
        ("1", "Ürünü bulun", "Basılı katalogda QR kodu telefonla okutun, PDF'te satıra dokunun: mağaza sayfası açılır. "
                             "İnternetteki katalogda satıra dokunun: sipariş kartı açılır."),
        ("2", "Listeye ekleyin", "Sipariş kartında miktarı yazıp “Listeye ekle” deyin. “Mağazada gör” ürünün mağaza sayfasını açar."),
        ("3", "Siparişi gönderin", "Listede “Siparişi gönder” deyip firma bilgilerinizi yazın ya da listeyi WhatsApp'tan yollayın. "
                                   "Fiyat ve stok bilgisi yanıtla gelir."),
    ]
    st = "".join('<li><b>' + a + '</b><h3>' + e(b) + '</h3><p>' + e(c) + '</p></li>' for a, b, c in steps)
    TR_ALPHA = "abcçdefgğhıijklmnoöprsştuüvwxyz"

    def tr_key(s):
        return [TR_ALPHA.index(ch) if ch in TR_ALPHA else 100 + ord(ch) for ch in tr_lower(s)]

    names = set()
    for sec in ctx.yapi["bolumler"]:
        for g in sec.get("gruplar") or []:
            for l in g.get("yapraklar") or []:
                for f in l.get("aileler") or []:
                    for r in rows_of(f):
                        if r.get("marka"):
                            names.add(r["marka"])
    names.discard("Alaçam Dağıtım")
    brands = "".join('<li>' + e(n) + '</li>' for n in ["Alaçam Dağıtım"] + sorted(names, key=tr_key))
    c = ilt()
    return page_wrap(p["no"], "pg--order",
                     '<h2 class="or-h">Nasıl sipariş verilir</h2><ol class="or-s">' + st + '</ol>'
                     '<div class="or-c"><div class="or-t"><span>Telefon ve WhatsApp</span><a href="' + e(c["tel"]) + '"><b>' + e(c["telefon"]) +
                     '</b></a>' + iletisim_blok("ilt--or", saat=True, tel=False) + '</div>' +
                     qr(c["wa"], "WhatsApp'tan yaz", "qr--l") + qr(with_utm(c["web_url"] + "/", "qr"), "Mağazaya git", "qr--l") + '</div>'
                     '<p class="or-n"><b>Baskılı ürünler</b> Logolu bardak, çanta, kutu ve ambalajda fiyat adede ve baskıya göre değişir. '
                     'Bu ürünlerde “Mağazada gör” yerine “Teklif al” yazar; QR, WhatsApp\'ta teklif isteğini açar.<br>'
                     '<b>Firma hesabı</b> Hesabı olan firmalar internetteki katalogda “Firma girişi” ile kendi fiyatlarını görür.</p>'
                     '<section class="or-m"><h3>Katalogdaki markalar</h3><ul>' + brands + '</ul></section>'
                     + siparis_alti(ctx, R), "_siparis")


def siparis_fotografi(ctx):
    """Sipariş sayfasının fotoğrafı: tasarim.json > "atmosfer" > "siparis_gorseli" (ürün handle'ı) geçerliyse o, yoksa üçüncü en iyi
    yatay atmosfer fotoğrafı. -> (url, handle) ya da None"""
    ayar = _tasarim_ayar().get("atmosfer")
    hd = ayar.get("siparis_gorseli") if isinstance(ayar, dict) else None
    for u, h, _t in atmosfer_tum(ctx):               # elle seçilen fotoğrafa çözünürlük sınırı uygulanmaz
        if h == hd:
            return (u, h)
    tum = atmosfer_tum(ctx, (PAGE_W, 74.0))
    return (tum[2][0], tum[2][1]) if len(tum) > 2 else None


def siparis_alti(ctx, R):
    f = siparis_fotografi(ctx)
    return (('<figure class="orf dek">' + R.img.tag(f[0], "orf-i", mm=(210, 74), handle=f[1]) +
             '<span class="orf-l">' + logo("lg--orf") + '<b>Tüm ihtiyaçlarınız, tek adres.</b></span></figure>' if f else "") +
            '<div class="fb-r dek"><span class="fb-t">Ürün Kataloğu ' + katalog_yili() + ' · Fiyat ve stok mağazada güncellenir</span>' +
            '<span class="fb-t">' + e(ilt()["web"]) + '</span></div>')


# ==========================================================================
# CSS (v4 tasarımı, gerçek milimetre)
# ==========================================================================
CSS_BELGE = r"""
html{-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:#d9d9d4;color:#111;font-family:var(--fb)}
@media screen{body{padding:8mm 0}.pg{margin:0 auto 8mm;box-shadow:0 1px 2px rgba(0,0,0,.08),0 18px 40px -20px rgba(0,0,0,.45)}}
@media print{body{background:#fff;padding:0}}
html.solo body{padding:0;background:#fff}
html.solo .pg{margin:0;box-shadow:none}
"""

# Görüntüleyicinin sunduğu yazı tipleri (/fontlar/…): cikti/fontlar ile aynı dosyalar, yalnız latin + latin-ext.
_UR_EXT = ("U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+0304, U+0308, U+0329, U+1D00-1DBF, U+1E00-1E9F, "
           "U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C4, U+2113, U+2C60-2C7F, U+A720-A7FF")
_UR_LAT = ("U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-206F, U+20AC, "
           "U+2122, U+2191, U+2193, U+2212, U+2215, U+FEFF, U+FFFD")
FONT_FILES = [("Instrument Sans", "400 700", "75% 100%", "pxicypc9vsFDm051Uf6KVwgkfoSbQWlBgGygpspO.woff2", _UR_EXT),
              ("Instrument Sans", "400 700", "75% 100%", "pxicypc9vsFDm051Uf6KVwgkfoSbT2lBgGygpg.woff2", _UR_LAT),
              ("Poppins", "500", None, "pxiByp8kv8JHgFVrLGT9Z1JlFd2JQEl8qw.woff2", _UR_EXT),
              ("Poppins", "500", None, "pxiByp8kv8JHgFVrLGT9Z1xlFd2JQEk.woff2", _UR_LAT),
              ("Poppins", "600", None, "pxiByp8kv8JHgFVrLEj6Z1JlFd2JQEl8qw.woff2", _UR_EXT),
              ("Poppins", "600", None, "pxiByp8kv8JHgFVrLEj6Z1xlFd2JQEk.woff2", _UR_LAT),
              ("Poppins", "700", None, "pxiByp8kv8JHgFVrLCz7Z1JlFd2JQEl8qw.woff2", _UR_EXT),
              ("Poppins", "700", None, "pxiByp8kv8JHgFVrLCz7Z1xlFd2JQEk.woff2", _UR_LAT)]


CANLI_FONT = "/fontlar/"


def font_css(prefix=CANLI_FONT):
    out = []
    for fam, w, st, f, ur in FONT_FILES:
        out.append("@font-face{font-family:'" + fam + "';font-style:normal;font-weight:" + w + ";" +
                   ("font-stretch:" + st + ";" if st else "") + "font-display:swap;src:url(" + prefix + f + ") format('woff2');"
                   "unicode-range:" + ur + "}")
    return "\n".join(out) + "\n"


def css():
    c = r"""
@page{size:A4;margin:0}
:root{--yellow:#fec61f;--slate:#6c7280;--fh:"Poppins","Helvetica Neue",Arial,sans-serif;--fb:"Instrument Sans","Helvetica Neue",Arial,sans-serif}
.pg,.pg *{box-sizing:border-box}
.pg{--bolum:#111;--bolum-yazi:#111;--bolum-ust:#fff;--bolum-no:#fec61f;
  position:relative;width:210mm;height:297mm;overflow:hidden;background:#fff;color:#111;page-break-after:always;break-after:page;
  font-family:var(--fb);font-size:2.4mm;line-height:1.3;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.pg:last-child{page-break-after:auto;break-after:auto}
.pg h2,.pg h3,.pg h4{font-family:var(--fh);letter-spacing:-.02em;margin:0;color:inherit}
.pg a{text-decoration:none;color:inherit}
.pg--in{padding:@M_TOP@ @M_RIGHT@ @M_BOTTOM@ @M_LEFT@}
.lg{display:block;width:auto;object-fit:contain;object-position:left center}
.ph{display:block;object-fit:contain;background:#fff}
.ph--yok{background:#f4f4f1}

/* üst şerit, alt şerit, sekme */
.ts{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:center;gap:4mm;height:9.6mm;
  padding-bottom:2mm;border-bottom:.6mm solid #111;margin-bottom:3.5mm}
.fs{position:absolute;left:@M_LEFT@;right:@M_RIGHT@;bottom:5mm;display:flex;justify-content:space-between;gap:4mm;font-size:1.9mm;
  color:var(--slate);white-space:nowrap}
.fs b{color:#111;font-weight:600}
.fs>span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis}
.fs i{font-style:normal;margin:0 1.3mm;color:#b9bcc3}
.fs a{color:inherit}
.tab{position:absolute;right:0;width:8.5mm;height:31mm;background:var(--bolum);display:flex;flex-direction:column;align-items:center;gap:2mm;padding-top:2.2mm;overflow:hidden}
.tab b{font-family:var(--fh);font-weight:700;color:var(--sekme-harf,var(--bolum-ust));font-size:3.4mm;line-height:1;font-variant-numeric:tabular-nums}
.tab span{writing-mode:vertical-rl;color:var(--bolum-ust);font-weight:600;font-size:1.7mm;letter-spacing:.14em;white-space:nowrap}
.tab--k b{font-size:2.6mm;letter-spacing:-.02em}
.body{height:@BODY_H@;position:relative}
.blk{position:relative;overflow:visible}

/* tür başlığı (akış içinde, tür renginde bant) */
.tu{display:flex;align-items:center;justify-content:space-between;gap:4mm;padding:0 8mm 0 4mm;background:var(--bolum);color:var(--bolum-ust);
  clip-path:polygon(0 0,100% 0,calc(100% - 4mm) 100%,0 100%);overflow:hidden}
.pg .tu h2{font-weight:700;font-size:5.2mm;line-height:1.1;color:#fff;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}

/* yaprak (marka) başlığı */
.lfh{display:flex;align-items:baseline;gap:2.4mm;height:100%;padding-top:1.6mm;font-weight:600;font-size:3.6mm;line-height:1.2;white-space:nowrap;overflow:hidden;min-width:0}
.lfh span{font-family:var(--fb);font-weight:500;font-size:2.3mm;letter-spacing:.02em;color:var(--slate)}

/* aile bloğu */
.fam{border-top:.6mm solid var(--cizgi,var(--bolum));padding-top:1.3mm}
.fx{display:grid;grid-template-columns:minmax(0,1fr) 15mm;grid-template-areas:"h q" "t q";column-gap:4mm;align-content:start}
.fx .fh{grid-area:h;min-width:0}
.fx .ft{grid-area:t;margin-top:1mm;min-width:0}
.fx .qr{grid-area:q;align-self:start}
.fh{display:flex;justify-content:space-between;align-items:baseline;gap:4mm;min-width:0}
.fh h3{font-weight:700;font-size:4.4mm;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.fd{margin:0 0 1.3mm;font-size:2.45mm;color:#111;max-width:64em;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.props{margin:0;font-size:2.2mm;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.props span{padding:0 2.2mm;border-left:.2mm solid #c9c9c4}
.props span:first-child{padding-left:0;border-left:0}
.props i{font-style:normal;color:var(--slate)}
.props b{font-weight:600}
.qr{position:relative;display:flex;flex-direction:column;align-items:center;gap:.6mm;width:15mm}
.qrc{display:block;width:13mm;height:13mm}
.qrc svg{display:block;width:100%;height:100%}
.mg{font-weight:600;font-size:1.9mm;white-space:nowrap;border-bottom:.8mm solid var(--yellow);line-height:1.25}
/* küçük aile başı */
.fx--c{display:flex;align-items:flex-start;gap:4mm}
.fx--c .fh{flex:1}
/* devam başı */
.fam--d .fh h3{font-size:3.4mm}

/* liste tablosu */
.lt{width:100%;table-layout:fixed;border-collapse:separate;border-spacing:0;font-family:var(--fb);font-stretch:87%;font-size:2.3mm;color:#111;
  font-variant-numeric:tabular-nums;line-height:1.15}
.lt thead tr{height:@TH_H@}
.lt th{height:@TH_H@;font-size:1.7mm;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:var(--slate);text-align:left;
  padding:0 1.2mm .9mm;border-bottom:.3mm solid var(--cizgi,var(--bolum));vertical-align:bottom;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* T3: birleşik tablo (ölçü ve ambalaj sütunları ana tabloda): başlık iki satıra sarar */
.lt thead tr.th2,.lt thead tr.th2 th{height:@TH2_H@}
.lt thead tr.th2 th{white-space:normal;line-height:1.3;text-overflow:clip}
.lt tr.r2 td.nm a{white-space:normal!important;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;line-height:1.15;overflow:hidden}
.lt tbody tr{height:@ROW_H@}
.lt td{height:@ROW_H@;padding:0 1.2mm;border-bottom:.2mm solid #e2e2de;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;vertical-align:middle}
.lt .c1{padding-left:0}
.lt .n{text-align:right}
.lt td.sk{font-weight:600}
.lt td.nm{font-weight:500}
.lt td.nm a{display:block;overflow:hidden;text-overflow:ellipsis}
.lt td.im{padding:.3mm 1mm .3mm 0;vertical-align:middle;text-align:left}
.lt .tim{display:block;overflow:hidden;border:.15mm solid #ececE8}
.lt .tim .timg{width:100%;height:100%;transform:scale(1.18)}
.lt .go{padding:0;text-align:right}
.lt td.go a{color:var(--slate);font-size:2.2mm}
.lt tr.sg{height:@SG_H@}
.lt tr.sg td{height:@SG_H@;padding:0;border-bottom:.3mm solid var(--cizgi,var(--bolum));vertical-align:bottom;font-family:var(--fh);font-stretch:100%;font-weight:600;
  font-size:2.5mm;letter-spacing:-.01em;padding-bottom:.7mm}
.lt tr.sg td span{display:inline-block;vertical-align:bottom}
.lt tr.sg td i{font-style:normal;font-family:var(--fb);font-weight:500;color:var(--slate)}
.lt tr.r8,.lt tr.r8 td{height:@ROW_PH_H@}
.lt--mx .th2a,.lt--mx .th2b{height:@TH2_HALF@}
.lt--mx .th2a th,.lt--mx .th2b th{height:@TH2_HALF@}
.lt--mx .th2a th.mt{text-align:center;color:#111;border-bottom:.2mm solid #c9c9c4;padding-bottom:.5mm}
.lt--mx th.mc,.lt--mx td.mc{text-align:center}
.lt--mx th.mc,.lt--mx th.mt{text-transform:none}   /* seçenek adı mağazadaki yazımıyla ("Single Wall") */
.lt--mx td.nm{font-weight:600}
.lt--mx td.mc a{display:block;font-weight:500}
.lt--mx .sq{display:inline-block;width:1.8mm;height:1.8mm;background:var(--imle,var(--bolum));vertical-align:middle}
.fam--s{border-top:.6mm solid var(--cizgi,var(--bolum));padding-top:1.3mm}
.sx{display:grid;grid-template-columns:@SXI@ minmax(0,1fr) auto;column-gap:3mm;align-items:center}
.sxi{width:@SXI@;height:@SXI@}
.sxt{min-width:0}
.sxt .props{margin-top:1.2mm}
.tt{font-weight:600;font-size:2.9mm;line-height:1.2;padding-top:4.6mm;height:@TITLE_H_MINUS@;margin:0}


/* teknik föy */
.tf{border-top:.6mm solid var(--cizgi,var(--bolum));padding-top:1.3mm}
.tfb{display:grid;height:100%;grid-template-columns:70mm minmax(0,1fr) 15mm;grid-template-rows:5.1mm minmax(0,1fr);
  grid-template-areas:"h h q" "i t q";column-gap:5mm;row-gap:2mm;padding-bottom:.6mm}
.tfb .fh{grid-area:h}
.tfb .qr{grid-area:q;align-self:start}
.tfi{grid-area:i;width:70mm;height:100%;border:.15mm solid #e2e2de;object-fit:contain;padding:@HERO_PAD@;background:#fff}
.tft{grid-area:t;min-width:0;overflow:hidden}
.tft .fd{font-size:2.7mm;line-height:1.35;-webkit-line-clamp:3}
.kv3{display:grid;border-top:.2mm solid #c9c9c4;border-bottom:.2mm solid #c9c9c4;margin:1mm 0 2mm}
.kv3 div{padding:2mm 2.2mm;border-left:.2mm solid #c9c9c4;min-width:0}
.kv3 div:first-child{border-left:0;padding-left:0}
.kv3 b{display:block;font-family:var(--fh);font-weight:700;font-size:7mm;line-height:1.05;letter-spacing:-.03em;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden}
.kv3 b.kvs{font-size:5.4mm;line-height:1.36}
.kv3 span{display:block;margin-top:.6mm;font-size:2.1mm;color:var(--slate);white-space:nowrap}
.feat{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:4mm;font-size:2.45mm}
.feat li{padding:1.25mm 0;border-bottom:.2mm solid #e2e2de;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}

/* kapak */
.pg--cover{background:var(--yellow);padding:16mm}
.lg--cover{height:13.5mm;width:60mm}

/* içindekiler ve marka dizini: sütunlara akan sık liste */
.tc{display:grid;grid-template-columns:repeat(@TOC_COLS@,minmax(0,1fr));column-gap:@TOC_COL_GAP@;align-items:start}
.tc ol{list-style:none;margin:0;padding:0;min-width:0}
.tc li{height:@TOC_LINE_H@;border-bottom:.2mm solid #e2e2de;font-size:2.4mm;line-height:1;overflow:hidden}
.tc li a{display:flex;justify-content:space-between;align-items:center;gap:2mm;height:100%}
.tc li span{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tc li i{font-style:normal;font-family:var(--fh);font-weight:600;font-size:2.4mm;font-variant-numeric:tabular-nums;flex:none}
.tc li.tb{height:@TOC_BANT_H@;padding-top:3.2mm;border-bottom:.6mm solid var(--bolum)}
.tc li.tb a{align-items:center}
.tc li.tb b{display:inline-block;flex:none;padding:.6mm 1.4mm;background:var(--bolum);color:var(--bolum-ust);font-family:var(--fh);font-weight:700;font-size:2.8mm;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}
.tc li.tb span{flex:1;font-size:2.1mm;color:var(--slate)}
.tc li.tb i{color:var(--bolum-yazi)}
.pg--idx .tc li{height:@IDX_LINE_H@}
.pg--idx .tc li u{display:block;flex:none;width:1.6mm;height:1.6mm;background:var(--bolum);margin-right:-.6mm}
.pg--idx .tc li a{justify-content:flex-start}
.pg--idx .tc li a span{flex:1}
.pg--idx .tc li.mb{height:@IDX_MARKA_H@;display:flex;align-items:flex-end;justify-content:space-between;gap:2mm;padding-bottom:.7mm;border-bottom:.4mm solid #111}
.tc li.mb b{font-family:var(--fh);font-weight:700;font-size:2.9mm;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.tc li.mb span{font-size:2.1mm;color:var(--slate);flex:none}
.toc-z{display:flex;gap:8mm;margin:4mm 0 0;padding-top:2mm;border-top:.6mm solid #111;font-size:2.6mm;font-weight:600}
.toc-z a{display:flex;gap:2mm}
.toc-z i{font-style:normal;font-family:var(--fh);font-variant-numeric:tabular-nums}
.pg--how .toc-z{margin:0 0 6mm}
.pg--how .how{margin-top:0;padding-top:0}

/* içindekiler sayfası */
.body--toc{display:flex;flex-direction:column}
.pg--toc .toc-h{font-weight:700;font-size:9mm;line-height:1;height:10mm;margin-bottom:4mm;flex:none}
.toc-not{flex:none;height:3mm;margin:-2.4mm 0 3mm;font-size:2.3mm;line-height:3mm;color:#5F646E;white-space:nowrap;overflow:hidden}
.toc-not small{font-size:inherit;color:#8a8f98}
.pg--toc:not(.pg--idx) .tc li:not(.tb) a{gap:0}
.pg--toc:not(.pg--idx) .tc li:not(.tb) span{flex:1}
.pg--toc:not(.pg--idx) .tc li small{flex:none;width:7mm;padding-right:2mm;box-sizing:content-box;text-align:right;font-size:1.95mm;font-weight:400;
  color:#8a8f98;font-variant-numeric:tabular-nums}
.pg--toc:not(.pg--idx) .tc li:not(.tb) i{min-width:6mm;text-align:right}
.tc--v li:not(.tb){height:var(--li-h)}
.how{margin-top:auto;padding-top:4mm;margin-bottom:3mm}   /* Rubikap alt bilgisi (.fs--r) gövdenin altına 0,4 mm biner */
.how>h2{font-weight:700;font-size:4.8mm;margin-bottom:3mm!important}
.mk{display:inline-grid;place-items:center;width:3.2mm;height:3.2mm;background:#111;color:#fff;font-family:var(--fh);font-weight:600;
  font-size:1.9mm;letter-spacing:0;vertical-align:middle;margin-right:.6mm;line-height:1}
.lgd{list-style:none;margin:4mm 0 0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3mm 5mm;font-size:2.3mm;line-height:1.35}
.lgd li{display:grid;grid-template-columns:4.2mm minmax(0,1fr);align-items:start}
.lgd strong{font-weight:600}

/* bölüm açılışı */
.pg--open{background:var(--bolum);color:var(--bolum-ust);padding:14mm 20mm 0 16mm}
.pg--open .tab{z-index:2}
.op-l{position:absolute;left:16mm;right:20mm;top:@OP_TOP@;display:grid;column-gap:9mm;align-items:start}
.op-l ul{list-style:none;margin:0;padding:0;min-width:0}
.op-l li{height:9.6mm;overflow:hidden;border-bottom:.2mm solid color-mix(in srgb,var(--bolum-ust) 32%,transparent);color:var(--bolum-ust)}
.op-l li a{display:flex;justify-content:space-between;align-items:baseline;gap:3mm;padding-top:1.3mm}
.op-l b{font-family:var(--fh);font-weight:600;font-size:3.5mm;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
.op-l i{font-style:normal;font-family:var(--fh);font-weight:600;font-size:3.3mm;font-variant-numeric:tabular-nums;flex:none}
.op-m{display:block;margin-top:.4mm;font-size:2.3mm;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.op-l--d li{height:7.4mm}
.op-l--d li a{padding-top:.8mm}
.op-l--d b{font-size:3.1mm}
.op-l--d .op-m{font-size:2.1mm;margin-top:.2mm}
.op-l--s li{height:5mm}
.op-l--s li a{padding-top:1mm;gap:2mm}
.op-l--s b{font-size:2.8mm;flex:none;max-width:60%}
.op-l--s .op-m{flex:1;margin:0;font-size:2.1mm}
.op-l--s i{font-size:2.8mm}
.op-l--3 li{height:4.3mm}
.op-l--3 li a{padding-top:.7mm}
.op-l--3 b,.op-l--3 i{font-size:2.5mm}
.op-more{grid-column:1/-1;margin:1.4mm 0 0;font-size:2.4mm;font-weight:600;color:var(--bolum-ust)}

/* sipariş / arka kapak */
.pg--order{padding:20mm 16mm 0}
.or-h{font-weight:700;font-size:11mm;line-height:1}
.or-s{list-style:none;margin:9mm 0 0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:7mm}
.or-s li{border-top:.6mm solid #111;padding-top:2.5mm}
.or-s b{display:block;font-family:var(--fh);font-weight:700;font-size:15mm;line-height:1}
.or-s h3{font-weight:600;font-size:4.2mm;margin:3mm 0 1.6mm}
.or-s p{margin:0;font-size:2.8mm;line-height:1.4}
.or-c{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:7mm;align-items:end;margin-top:10mm;padding-top:4mm;border-top:.6mm solid #111}
.or-t .ilt{grid-template-columns:repeat(2,minmax(0,1fr));gap:2.6mm 6mm;margin-top:3.4mm}
.or-t .ilt span{font-size:2.6mm;color:#111;margin:0}
.or-t .ilt i{font-size:1.8mm;color:var(--slate)}
.or-t .ilt b,.or-t .ilt a{font-family:var(--fb);font-size:2.7mm;font-weight:600;letter-spacing:0;line-height:1.3;margin:0}
.or-t>a b{margin-bottom:0}
.or-t span{display:block;font-size:2.2mm;color:var(--slate)}
.or-t b{display:block;font-family:var(--fh);font-weight:700;font-size:7.4mm;line-height:1.15;letter-spacing:-.02em;font-variant-numeric:tabular-nums;margin-bottom:2.5mm}
.or-t b:last-child{margin-bottom:0}
.qr--l{width:32mm}
.qr--l .qrc{width:30mm;height:30mm}
.qr--l .mg{font-size:2.3mm}
.or-n{margin:7mm 0 0;padding-top:3mm;border-top:.2mm solid #c9c9c4;font-size:2.8mm;line-height:1.4;max-width:125mm}
.or-n b{font-family:var(--fh);font-weight:600;margin-right:1.5mm}
.or-m{margin-top:5mm;padding-top:2.4mm;border-top:.6mm solid #111;max-width:178mm}
.or-m h3{font-weight:600;font-size:3mm}
.or-m ul{list-style:none;margin:2mm 0 0;padding:0;columns:5;column-gap:4mm;font-size:2.3mm;line-height:1.6;color:#111}
.or-m li{break-inside:avoid;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}

/* bağlantı oku (satır içi SVG; telefonlarda emoji olmaz) */
.ik{display:inline-block;width:1em;height:1em;fill:none;stroke:currentColor;stroke-width:1.35;stroke-linecap:square;vertical-align:-.14em;overflow:visible}
.lt td.go a{display:inline-flex;align-items:center;justify-content:flex-end;height:100%}
.lt td.go .ik{width:2.3mm;height:2.3mm}

/* satır düzeni (kalabalık aileler) */
.lt tr.rs,.lt tr.rs td{height:@SROW_H@}
.lt tr.rs td.nm a{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lt td.nm2 a{display:block;line-height:1.12}
.lt td.nm2 b{display:block;font-weight:600;overflow:hidden;text-overflow:ellipsis}
.lt td.nm2 small{display:block;font-size:1.95mm;color:#4a4f59;overflow:hidden;text-overflow:ellipsis;margin-top:.25mm}

/* iletişim */
.ilt{font-style:normal;display:grid;gap:1.6mm;font-size:2.7mm;line-height:1.3;font-variant-numeric:tabular-nums}
.ilt span{display:block;min-width:0}
.ilt i{display:block;font-style:normal;font-size:1.9mm;font-weight:600;letter-spacing:.12em;text-transform:uppercase;color:var(--slate)}
.ilt b,.ilt a{display:block;font-weight:600;color:#111}
.op-c{position:absolute;left:16mm;right:16mm;bottom:4.2mm;margin:0;font-size:2.05mm;line-height:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;color:#3d414a;z-index:3}
.op-c b{font-weight:700;color:#111}
.op-c i{font-style:normal;margin:0 1.3mm;color:#a5a9b1}

/* kapak (canlı): sağ üstte iletişim, solda kesik ürün görselleri */
.ilt--sag{position:absolute;right:16mm;top:16mm;width:64mm;text-align:right;z-index:1}
.ilt--cv i{color:#3d3a2c}


/* denetim çıktısı */
#denetim-sonuc{display:none}
"""
    rep = {"@M_TOP@": fmt_mm(M_TOP), "@M_RIGHT@": fmt_mm(M_RIGHT), "@M_BOTTOM@": fmt_mm(M_BOTTOM), "@M_LEFT@": fmt_mm(M_LEFT),
           "@BODY_H@": fmt_mm(BODY_H), "@TH_H@": fmt_mm(TH_H), "@ROW_H@": fmt_mm(ROW_H), "@SG_H@": fmt_mm(SG_H),
           "@ROW_PH_H@": fmt_mm(ROW_PH_H), "@TH2_HALF@": fmt_mm(TH2_H / 2), "@TH2_H@": fmt_mm(TH2_H), "@HERO_PAD@": fmt_mm(HERO_PAD), "@TITLE_H_MINUS@": fmt_mm(TITLE_H), "@OP_TOP@": fmt_mm(OPENER_LIST_TOP),
           "@SXI@": fmt_mm(SXI),
           "@SROW_H@": fmt_mm(SROW_H), "@YARIM_ARA@": fmt_mm(YARIM_ARA), "@ORTA_GORSEL_W@": fmt_mm(ORTA_GORSEL_W), "@ORTA_ARA@": fmt_mm(ORTA_ARA),
           "@TOC_COLS@": str(TOC_COLS), "@TOC_COL_GAP@": fmt_mm(TOC_COL_GAP), "@TOC_LINE_H@": fmt_mm(TOC_LINE_H),
           "@TOC_BANT_H@": fmt_mm(TOC_BANT_H), "@IDX_LINE_H@": fmt_mm(IDX_LINE_H), "@IDX_MARKA_H@": fmt_mm(IDX_MARKA_H),
           "@TUR_FOTO_H@": fmt_mm(TUR_FOTO_H), "@TUR_H_B@": fmt_mm(TUR_H_B), "@TUR_H_C@": fmt_mm(TUR_H_C), "@TUR_KARE@": fmt_mm(TUR_KARE),
           "@TUR_KARE_IMG@": fmt_mm(TUR_KARE_IMG), "@TUR_QR@": fmt_mm(TUR_QR), "@ZEBRA@": ZEBRA, "@ZEBRA_BASKI@": ZEBRA_BASKI,
           # v3 çizgileri: aile çizgisi, üst şerit kılı, devam kılı; hizalar Instrument Sans ölçülerinden (cap_ust, x_orta_alt)
           "@FAM_KURAL@": fmt_mm(FAM_KURAL), "@FAM_KURAL_ARA@": fmt_mm(FAM_KURAL_ARA), "@FAM_KURAL_RENK@": FAM_KURAL_RENK,
           "@HERO_H@": fmt_mm(HERO_H), "@FY_YER@": fmt_mm(COL_PRICE - CELL_PAD), "@SE_YER@": fmt_mm(COL_CART), "@HOW_S_X@": fmt_mm(HOW_S_X),
           "@FK_ARA_FH@": fmt_mm(FAM_KURAL_ARA - cap_ust(FH_BOY, FH_SATIR)), "@FH_CAP@": fmt_mm(cap_ust(FH_BOY, FH_SATIR)),
           "@FK_ARA_SX@": fmt_mm(FAM_KURAL_ARA - cap_ust(SXN_BOY, SXN_SATIR)), "@SX_CAP@": fmt_mm(cap_ust(SXN_BOY, SXN_SATIR)),
           "@RH_KIL@": fmt_mm(RH_KIL), "@RH_KIL_ARA@": fmt_mm(RH_KIL_ARA), "@RH_KIL_RENK@": RH_KIL_RENK,
           "@DEVAM_KIL@": fmt_mm(DEVAM_KIL), "@DEVAM_KIL_ARA@": fmt_mm(DEVAM_KIL_ARA), "@DEVAM_KIL_RENK@": DEVAM_KIL_RENK,
           "@DK_ALT@": fmt_mm(x_orta_alt(DEVAM_BOY, FH_SATIR) - DEVAM_KIL / 2.0)}
    c += KAPAK_CSS
    c += RUBIKAP_CSS
    c += ATMOSFER_CSS
    c += ATMOSFER_V3_CSS
    c += renk_css()
    if fiyatli():
        c += FIYAT_CSS + sepet_ok_kurallari(c)
    for k, v in rep.items():
        c = c.replace(k, v)
    return c


# Taban CSS'in sonuna sırayla eklenen parçalar (css()): kapak, Rubikap dili, yerleşim, v3. Sıra önemlidir: sonraki öncekini ezer.
KAPAK_CSS = r"""
/* kapak: sarı zemin, tipografi, logodaki eğik A; ürün ızgarası yok */
.pg--cover-s{background:var(--yellow);padding:16mm}
.cvs-h{position:relative;z-index:1;margin-top:34mm!important;font-weight:700;font-size:22mm;line-height:.93;letter-spacing:-.04em!important}
.cvs-h span{display:inline-block;margin-top:2.5mm}
.cvs-s{position:relative;z-index:1;margin:8mm 0 0;font-size:4.8mm;font-weight:500}
.cvs-n{position:relative;z-index:1;margin:2.2mm 0 0;font-family:var(--fh);font-size:3.6mm;font-weight:600;font-variant-numeric:tabular-nums}
.cvs-a{position:absolute;left:48mm;top:95mm;height:215mm;width:237.3mm;fill:#111}
.cvs-b{position:absolute;left:16mm;bottom:16mm;z-index:1;width:70mm}
.pg .cvs-b h3{font-family:var(--fb);font-size:2mm;font-weight:600;letter-spacing:.12em;text-transform:uppercase;margin:0 0 3mm;color:#3d3a2c}
.cvs-l{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:13mm max-content;column-gap:3mm;row-gap:1.6mm;align-items:center;
  font-size:3mm;font-weight:500;font-variant-numeric:tabular-nums}
.cvs-l li{display:contents}
.cvs-l b{display:block;padding:.8mm 0;background:var(--bolum);color:var(--bolum-ust);font-family:var(--fh);font-weight:700;font-size:3mm;
  line-height:1.2;text-align:center}
.cvs-l span{white-space:nowrap}

"""
RUBIKAP_CSS = r"""
/* ===== Rubikap dili: ince gri üst şerit, kalın vurgu şeridi, ferah satırlar, yoğun aile başlıkları ===== */
.ts--r{display:flex;align-items:center;gap:3mm;border-bottom:0}
.rh{flex:none;font-size:2.15mm;letter-spacing:.03em;color:#6c7280;white-space:nowrap;max-width:70%;overflow:hidden;text-overflow:ellipsis}
.rh b{font-family:var(--fh);font-weight:700;color:#3d414a;letter-spacing:.08em}
.rh-c{flex:1;height:1.1mm;background:#d9dbdf}
.rh-w{flex:none;font-size:2.15mm;color:#8a8f98}
.fs--r{bottom:8.2mm;align-items:center}
.lg--fb{height:4.2mm;flex:none}
.fb-r{position:absolute;left:0;right:0;bottom:0;height:6mm;background:var(--vurgu,var(--bolum));display:flex;align-items:center;
  justify-content:space-between;padding:0 @M_RIGHT@ 0 @M_LEFT@}
.fb-n{display:grid;place-items:center;min-width:9mm;height:6mm;padding:0 2mm;background:#111;color:var(--vurgu,#fff);font-family:var(--fh);
  font-weight:700;font-size:3mm;font-variant-numeric:tabular-nums}
.fb-t{font-size:1.9mm;font-weight:600;letter-spacing:.06em;color:var(--vurgu-yazi,#fff)}
.pg .fh h3{font-family:var(--fb);font-stretch:75%;font-weight:700;font-size:4.6mm;letter-spacing:.005em}
.fam,.fam--s,.tf{border-top-width:.35mm}
.fam--y{border-top:0;padding:0}
.props span{border-left-color:#d9dbdf}
.lt th{color:#8a8f98}
.lt td{border-bottom-color:#ececE9}
.lt td.sk{font-stretch:75%;font-weight:700;font-size:2.5mm}
.lt .tim{border:0}
.lfh{font-size:3.4mm}
.lfh span{color:#8a8f98}
.mg{border-bottom-color:var(--vurgu,var(--yellow))}
"""
ATMOSFER_CSS = r"""
/* ===== atmosfer: Yatay'ın dili dikey A4'te ===== */
.pg .tab{display:none}
/* bant açılışı: üstte kenardan kenara fotoğraf, altta orta gri zemin */
.pg--open-atmosfer{background:#74777C;color:#fff;padding:0}
.opa-ic{position:absolute;left:0;right:0;top:0;overflow:hidden;background:#eceef0}
.opa-f{margin:0;width:100%;height:100%}
.opa-f .opa-i{width:100%;height:100%;object-fit:cover}
.opa-f--k{display:grid;place-items:center}
.opa-f--k .opa-i{width:auto;height:calc(100% - 24mm);aspect-ratio:1/1;object-fit:contain;mix-blend-mode:multiply;filter:brightness(1.045)}
.opa-u{position:absolute;left:16mm;right:20mm;display:flex;align-items:flex-start;gap:8mm}
.opa-n{flex:none;font-family:var(--fh);font-weight:700;font-size:34mm;line-height:.8;letter-spacing:-.05em;color:#fff;white-space:nowrap}
.opa-t{padding-top:.6mm;min-width:0}
.opa-k{display:block;font-size:2.1mm;font-weight:600;letter-spacing:.14em;text-transform:uppercase;color:#e4e5e8;white-space:nowrap}
.pg .opa-h{margin-top:2.4mm;font-family:var(--fb);font-weight:400;font-size:9mm;line-height:1;letter-spacing:-.02em;color:#fff;white-space:nowrap}
.opa-t .opr-c{display:block;width:16mm;height:1.6mm;margin-top:4mm;background:var(--vurgu,#fff)}
.opa-t .opr-s{margin:2.6mm 0 0;font-size:3.1mm;font-weight:500;color:#fff;white-space:nowrap;font-variant-numeric:tabular-nums}
.pg--open-atmosfer .op-l{left:16mm;right:20mm}
.pg--open-atmosfer .op-l li{color:#fff;border-bottom:.2mm solid rgba(255,255,255,.35)}
.pg--open-atmosfer .op-l i,.pg--open-atmosfer .op-l b{color:#fff}
.pg--open-atmosfer .op-m{color:#e4e5e8}
.pg--open-atmosfer .op-more{color:#fff}
.pg--open-atmosfer .op-c{color:#f1f2f4}
.pg--open-atmosfer .op-c b{color:#fff}
.pg--open-atmosfer .op-c i{color:#c4c7cc}
/* ===== atmosfer: kademeler, tek ürün satırı ===== */
/* veriye göre kademe: iki sütunlu akış (az veri) ve görsel + tablo (orta veri) */
.blk.ikili{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));column-gap:@YARIM_ARA@;align-items:start}
.ikili .kol{min-width:0}
.ogg{display:grid;grid-template-columns:@ORTA_GORSEL_W@ minmax(0,1fr);column-gap:@ORTA_ARA@;align-items:start}
.og{margin:0;min-width:0}
.og-k{display:grid;grid-template:minmax(0,1fr)/minmax(0,1fr);place-items:center;width:@ORTA_GORSEL_W@;overflow:hidden}   /* zemin yok: kutu rengi görselden örneklenir (site/zemin.js), çift çerçeve olmaz */
.og figcaption{display:flex;flex-direction:column;gap:.5mm;margin-top:1.6mm}
.og-ad{font-family:var(--fb);font-stretch:85%;font-weight:600;font-size:2.9mm;line-height:1.2;color:var(--m1);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.og-alt{font-size:2.1mm;line-height:1.2;color:var(--m3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.og-t{min-width:0}
.fam--t{border-top:.35mm solid #111;padding-top:1.3mm}
.sx--t{grid-template-columns:@SXI@ minmax(0,1fr) auto;column-gap:3mm}
.sx--t .sxi{width:@SXI@;height:@SXI@;object-fit:contain}
.sxa{display:flex;align-items:baseline;gap:1.2mm;min-width:0}
.sxn{flex:0 1 auto;min-width:0;font-family:var(--fb);font-stretch:75%;font-weight:700;font-size:4mm;line-height:1.15;white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis}
.sxa .ar{flex:none;color:#8a8f98}
.sxa .ar .ik{width:2.4mm;height:2.4mm}
.sx--t .props{margin-top:.9mm;font-size:2.4mm}
.lt tr.vr>td:first-child{box-shadow:-1.4mm 0 0 -.5mm var(--vurgu,var(--yellow))}
.sx--t.vr .sxi{box-shadow:-1.4mm 0 0 -.5mm var(--vurgu,var(--yellow))}
/* sipariş sayfası: altta yatay ortam fotoğrafı, sarı şerit */
.orf{position:absolute;left:0;right:0;bottom:6mm;height:74mm;margin:0;overflow:hidden;background:#eceef0}
.orf-i{width:100%;height:100%;object-fit:cover}
.orf-l{position:absolute;left:16mm;bottom:7mm;display:flex;align-items:center;gap:5mm;background:#fff;padding:3mm 5mm}
.lg--orf{height:8mm;width:auto}
.orf-l b{font-family:var(--fh);font-weight:600;font-size:3.6mm;white-space:nowrap}
.pg--order .fb-r{justify-content:space-between}
"""
# Fiyatlı düzen (?f=1; yalnız o zaman CSS'e eklenir): boş fiyat sütunu ve tek ürün satırındaki fiyat yeri. Değeri görüntüleyici yazar;
# satır yüksekliği değişmez (tek satır, kesilirse üç nokta). Fiyat stok kodundan biraz kalın, rakamlar eş genişlikte. Tek ürün
# satırında yer ayrılır (.sxa .fy, en az COL_PRICE - iç boşluk): ad kesilmesin diye yarım genişlik
# ölçüsü fiyat yerini sayar (Family._kademe_olc).
FIYAT_CSS = r"""
/* fiyatlı düzen */
.lt th.fy{text-align:right}
.lt td.fy{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;font-weight:600;color:var(--m1,#111)}
.sxa .fy{flex:none;margin-left:auto;text-align:right;white-space:nowrap;font-family:var(--fb);font-stretch:87%;
  font-size:2.4mm;font-weight:600;line-height:1.15;font-variant-numeric:tabular-nums;color:var(--m1,#111)}
.sxa .fy{min-width:@FY_YER@}
/* sepet düğmesi: satırın en sağında, okun ardında (COL_CART); satır yüksekliğini değiştirmez. Renk ve simge boyu okunkiyle
   aynı (sepet_ok_kurallari okun kurallarını kopyalar); listedeki ürünün işareti site/sepet.css'te */
.lt .se{padding:0;text-align:right}
.se-b{display:inline-flex;align-items:center;justify-content:flex-end;margin:0;padding:0;border:0;border-radius:0;background:none;
  color:var(--slate,#5F646E);font:inherit;line-height:1;cursor:pointer}
.lt td.se .se-b{height:100%;font-size:2.2mm}
.lt td.se .ik{width:2.3mm;height:2.3mm}
.sxa .se-b{flex:none;align-self:center;width:@SE_YER@}
.sxa .se-b .ik{width:2.4mm;height:2.4mm}
.se-b:focus-visible{outline:.4mm solid var(--m1,#111);outline-offset:.2mm}
@media print{.se-b{visibility:hidden}}
"""
# Okun kuralları (seçici satır başında, medya sorgusu dışında) sepet düğmesine kopyalanır; yalnız renk, yazı boyu ve simge ölçüsü.
SEPET_OK_ESLEME = ((".lt td.go a", ".lt td.se .se-b"), (".lt td.go .ik", ".lt td.se .ik"), (".sxa .ar", ".sxa .se-b"),
                   (".sxa .ar .ik", ".sxa .se-b .ik"))


def sepet_ok_kurallari(css):
    """Fiyatlı düzen: bağlantı oku kurallarından sepet düğmesi kuralları (aynı sırayla; sonraki kural öncekini ezer)."""
    esle = dict(SEPET_OK_ESLEME)
    out = []
    for m in re.finditer(r"(?m)^(\.[^{}\n]+)\{([^{}]*)\}", css):
        hedef = esle.get(m.group(1).strip())
        if not hedef:
            continue
        bild = [x.strip() for x in m.group(2).split(";") if x.split(":")[0].strip() in ("color", "font-size", "width", "height", "stroke-width")]
        if bild:
            out.append(hedef + "{" + ";".join(bild) + "}")
    return "\n".join(out) + ("\n" if out else "")


ATMOSFER_V3_CSS = r"""
/* ===== atmosfer v3 (oneriler/atmosfer-v3-sartname.md): sekiz basamak, tek çizgi türü, üç renk ailesi ===== */
.pg{--m1:#16181D;--m2:#3A3E47;--m3:#5F646E;--m4:#7A7F89;--kum-1:#F7F5EF;--kum-2:#EFECE3;--kil:#E6E3DA;--slate:#5F646E;color:var(--m1);
  --b-koyu:#16181D;--b-koyu-yazi:#FEC61F;--b-ana:#FEC61F;--b-ton2:#FFE9A6;--b-ton1:#FFF4D1;--b-rh:#3A3E47;--b-acilis:#FFE9A6;
  --b-acilis-yazi:#16181D;--b-acilis-kil:#E6D08A;--b-cubuk:#16181D;--zebra:@ZEBRA@}
.pg th{font-weight:500}
/* kare görsel kalıbı (F): her yerde kare, iki eksende ortalı */
.kare{display:grid;place-items:center;overflow:hidden}
.kare>img{width:100%;height:100%;object-fit:contain;object-position:50% 50%}
/* satır görseli: kutuya sabitlenir (çok uzun görsel ızgara satırını büyütmesin) */
.lt .tim.kare{position:relative}
.lt .tim.kare>img,.lt .tim.kare>.ph{position:absolute;inset:0;margin:auto;width:100%;height:100%;max-height:100%}
.ph--yt{display:grid;place-items:center;background:var(--kum-1)}
.ph--yt .yt-a{display:block;width:45%;height:auto;fill:#D9D5C9}
/* üst şerit: solda TÜR / Marka, sağda web adresi; arada metne ortalı kıl (sahip, 4 Aralık: v2'nin çizgisi, gri çubuk değil),
   iki yanında RH_KIL_ARA boşluk */
.ts--r{justify-content:space-between;gap:0}
.rh-c{display:block;flex:1 1 auto;min-width:0;height:@RH_KIL@;margin:0 @RH_KIL_ARA@;background:@RH_KIL_RENK@}
.rh{font-family:var(--fb);font-weight:400;font-size:2.1mm;letter-spacing:.03em;color:var(--m3)}
.rh b{font-family:var(--fb);font-weight:500;letter-spacing:.06em;color:var(--b-rh)}
.rh-w{font-size:2.1mm;font-weight:400;color:var(--m3)}
/* alt bilgi ve alt şerit (6 mm, --b-ton2; sayfa numarası kutusu --b-koyu) */
.fs--r{font-size:1.9mm;font-weight:400;color:var(--m3)}
.fs--r b{font-weight:500;color:var(--m2)}
.fs--r i{color:var(--m4)}
.fb-r{background:var(--b-ton2)}
.fb-n{background:var(--b-koyu);color:var(--b-koyu-yazi);font-family:var(--fh);font-weight:700;font-size:3mm}
.fb-t{font-size:1.9mm;font-weight:500;letter-spacing:.04em;color:var(--m2)}
/* tür başlığı: F (44 mm fotoğraf + 26 mm bant), B (26 mm bant), C (13 mm) */
.pg .tu--v3{display:block;background:none;clip-path:none;padding:0;color:var(--m1);overflow:hidden}
.tb3-f{display:block;margin:0;height:@TUR_FOTO_H@;overflow:hidden;background:var(--kum-1)}
.tb3-f .tb3-fi{display:block;width:100%;height:100%;object-fit:cover;object-position:50% 50%}
.tb3{display:flex;align-items:center;justify-content:space-between;gap:4mm;height:@TUR_H_B@;background:var(--b-ton1);padding:0 4mm 0 6mm}
.tb3-t{flex:1;min-width:0}
.pg .tu--v3 .tb3-ad{margin:0;font-family:var(--fh);font-weight:600;font-size:7mm;line-height:1.12;letter-spacing:-.02em;color:var(--m1);white-space:nowrap;
  overflow:hidden;text-overflow:ellipsis}
.tb3-k{margin:1mm 0 0;font-family:var(--fb);font-weight:400;font-size:2.5mm;line-height:1.25;color:var(--m3);white-space:nowrap;overflow:hidden;
  text-overflow:ellipsis}
.tb3-r{display:flex;align-items:center;gap:2mm;flex:none}
.tb3-kare{width:@TUR_KARE@;height:@TUR_KARE@;background:#fff}
.tb3-kare>img{width:@TUR_KARE_IMG@;height:@TUR_KARE_IMG@}
.tb3-qr{display:flex;flex-direction:column;align-items:center;gap:.6mm;width:@TUR_QR@;margin-left:2mm;color:var(--m2)}
.tb3-qr .qrc{display:block;width:@TUR_QR@;height:@TUR_QR@;background:#fff}
.tb3-qr .mg{font-size:1.7mm;font-weight:500;line-height:1.2;color:var(--m2);border:0;white-space:nowrap}
.tu--c3 .tb3{height:@TUR_H_C@;display:flex;align-items:baseline;justify-content:flex-start;gap:3mm;padding:3.9mm 6mm 0}
.pg .tu--c3 .tb3-ad{flex:none;max-width:62%;font-size:5mm}
.tu--c3 .tb3-k{flex:1;margin:0}
/* marka başlığı: 2,2 mm kare (bant vurgu rengi) + ad (Poppins 500, 4,2 mm) + sayı */
.pg .lfh{align-items:baseline;gap:2.2mm;padding-top:2.4mm;font-family:var(--fh);font-weight:500;font-size:4.2mm;line-height:1.2;letter-spacing:-.01em;color:var(--m1)}
.lfh span{font-family:var(--fb);font-weight:400;font-size:2.4mm;letter-spacing:0;color:var(--m3)}
/* marka başlığı (sahip, 4 Aralık, "kenar çubuğu"): solda 1,4 mm çubuk (--b-ana) iki satır boyu, 3,2 mm boşluk, ad ve künye; zemin yok */
.pg .lfh.lfh--k{position:relative;display:flex;flex-direction:column;align-items:flex-start;gap:.8mm;height:auto;max-width:100%;padding:0 0 0 4.6mm;
  overflow:hidden;white-space:nowrap}
.lfh--k::before{content:"";position:absolute;left:0;top:0;bottom:0;width:1.4mm;background:var(--b-ana)}
.pg .lfh--k .lfk-a{display:block;max-width:100%;overflow:hidden;text-overflow:ellipsis;font-family:var(--fh);font-weight:600;font-size:5.6mm;
  line-height:1.05;letter-spacing:-.01em;color:var(--m1)}
/* harf altları (g, ç, p, ş) ve büyük harf noktaları (Ü, İ) kutudan taşınca kesilir: tek satırlık kesen yazılara pay, kutu yüksekliği ve konum değişmeden
   (denetim: dikeyKesik) */
.pg .lfh--k .lfk-a,.pg .tu--v3 .tb3-ad,.tc li.mb b,.tc li a span,.pg .op-c,.lt td.nm2 small,.lt td.nm2 a{padding-bottom:.24em;margin-bottom:-.24em!important}
.pg .lfh--k .lfk-a,.pg .tu--v3 .tb3-ad,.tc li.mb b,.pg .op-c{padding-top:.16em;margin-top:-.16em!important}
.lt td.nm2 small{padding-top:.16em;margin-top:calc(.25mm - .16em)}
.pg .lfh.lfh--k{overflow-x:clip;overflow-y:visible}
.pg .lfh--k .lfk-m{display:block;font-family:var(--fb);font-weight:500;font-size:2.6mm;line-height:1.25;letter-spacing:0;color:var(--m3)}
/* aile başı: marka yok; QR 10 mm etiketsiz. Üstte siyah çizgi (sahip, 4 Aralık; .fk, kenarlık değil): blok genişliğinde, ad / QR /
   görsel çizginin FAM_KURAL_ARA altında büyük harf yüksekliğine hizalı; blok tabloya oturur, boşluk çizginin üstünde kalır */
.pg--ic .fam,.pg--ic .fam--s,.pg--ic .fam--t,.pg--ic .tf{border-top:0;padding-top:0}
.pg--ic .blk.fam:not(.fam--d):not(.fam--y),.pg--ic .blk.tf{display:flex;flex-direction:column;justify-content:flex-end}
.fk{display:block;flex:none;height:@FAM_KURAL@;background:@FAM_KURAL_RENK@}
.pg{--fk:@FAM_KURAL@;--fk-ara:@FAM_KURAL_ARA@;--rh-kil:@RH_KIL@;--rh-kil-ara:@RH_KIL_ARA@;--dk:@DEVAM_KIL@;--dk-ara:@DEVAM_KIL_ARA@}
.fk+.fx{flex:none;margin-top:@FK_ARA_FH@}
.fk+.sx--t{flex:none;margin-top:@FK_ARA_SX@;align-items:start}
.fk+.sx--t .sxk{margin-top:@SX_CAP@}
.fk+.tfb{flex:none;height:@HERO_H@;margin-top:@FK_ARA_FH@}
.pg .fh h3{font-family:var(--fb);font-stretch:85%;font-weight:600;font-size:3.8mm;line-height:1.2;letter-spacing:0;color:var(--m1)}
.fx{grid-template-columns:minmax(0,1fr) 10mm;column-gap:5mm}
.fx--nq{grid-template-columns:minmax(0,1fr);grid-template-areas:"h" "t"}
.fx .ft{margin-top:.9mm}
.fd{margin:0 0 .9mm;font-size:2.4mm;line-height:1.3;font-weight:400;color:var(--m3)}
.fd--1{-webkit-line-clamp:1}
.props{font-size:2.3mm;line-height:1.3;color:var(--m3)}
.props span{padding:0;border:0;margin-right:3mm}
.props span:last-child{margin-right:0}
.props i{color:var(--m3);font-weight:400}
.props b{color:var(--m2);font-weight:500}
.qr--k{width:10mm;gap:0}
.qr--k .qrc{width:10mm;height:10mm}
.pg--ic .fam>.fx{height:auto;align-content:start}
.pg--ic .fam>.fx>.qr,.tfb3 .qr{align-self:start;margin-top:@FH_CAP@}
.fx--c{align-items:flex-start;height:auto}
.fx--c .fh{align-self:flex-start;padding-bottom:0}
.mg{font-size:2mm;font-weight:500;color:var(--m2);border-bottom:0}
.pg .fam--d .fh h3.fh-d{font-stretch:85%;font-weight:500;font-size:3mm;color:var(--m3);padding-top:1mm}
/* devam başlığı: sonunda bloğun sağ kenarına dek kıl, x yüksekliğine ortalı (ağırlık eklemeden devamı işaretler) */
.fam--d .fh{gap:0}
.fam--d .dk{display:block;flex:1 1 auto;min-width:6mm;align-self:flex-end;height:@DEVAM_KIL@;margin:0 0 @DK_ALT@ @DEVAM_KIL_ARA@;
  background:@DEVAM_KIL_RENK@}
/* tablolar: tek çizgi türü (satır kılı), zemin yok, zebra yok */
.lt{color:var(--m1)}
.lt th{font-size:1.7mm;font-weight:500;letter-spacing:.06em;color:var(--m3);border-bottom:.2mm solid var(--kil)}
.lt td{border-bottom:.2mm solid var(--kil);font-size:2.4mm;font-weight:400}
.lt tbody tr:last-child>td{border-bottom:0}
.lt td.sk{font-stretch:80%;font-weight:500;font-size:2.4mm;color:var(--m1)}
.lt td.nm{font-weight:400;color:var(--m1)}
.lt td.nm2 b{font-weight:500}
.lt td.nm2 small{font-size:1.95mm;font-weight:400;color:var(--m3)}
.lt td.n,.lt td.tx{font-size:2.3mm;color:var(--m2)}
.lt td.bc{font-size:2.2mm;color:var(--m3)}
.lt td.im{padding:0;text-align:left;vertical-align:middle}
.lt .tim{border:0;display:grid;place-items:center;overflow:hidden}
.lt .tim .timg{transform:none;width:100%;height:100%;object-fit:contain;object-position:50% 50%}
.lt tr.sg td{border-bottom:.2mm solid var(--kil);font-family:var(--fb);font-stretch:100%;font-weight:600;font-size:2.6mm;letter-spacing:0;color:var(--m2);
  padding-bottom:.9mm}
.lt tr.sg td i{font-family:var(--fb);font-weight:500;color:var(--m3)}
/* öne çıkan satır (v2 işareti): satırın solunda, satır boyunca 0,9 mm çizgi, bandın vurgu rengi; satır zemini yok */
.lt tr.vr>td:first-child{box-shadow:-.5mm 0 0 0 #fff,-1.4mm 0 0 0 var(--b-ana)}
/* zebra (sahip, 4 Aralık): gövde satırlarında çift satır sıcak açık zemin; tablo ve alt grup başında yeniden başlar (sınıf z, üretici).
   Zebra satırları ayırdığı için gövde kılları saydam (geometri aynı kalsın diye kenarlık kalkmaz, rengi silinir) */
.lt tbody tr:not(.sg)>td{border-bottom-color:transparent}
.lt tbody tr.z>td{background:var(--zebra)}
@media print{.pg{--zebra:@ZEBRA_BASKI@}}
.lt td.go a{color:var(--m4)}
.lt td.go .ik{width:2.4mm;height:2.4mm;stroke-width:1.2}
@media screen{.lt tr:hover td.nm{text-decoration:underline}}
.lt--mx td.nm{font-weight:400}
.lt--mx td.mc a{font-stretch:80%;font-weight:500;color:var(--m1)}
.lt--mx .th2a th.mt{color:var(--m3);border-bottom:.2mm solid var(--kil)}
.lt--mx .th2a th.im,.lt--mx .th2a th.nm{border-bottom:0}
.lt--mx .sq{background:var(--b-ana)}
.pg .tt{font-family:var(--fb);font-weight:600;font-size:2.6mm;color:var(--m2);letter-spacing:0}
/* tek ürün satırı (14 mm, 11 mm görsel): marka ve QR yok */
.sx--t{grid-template-columns:@SXI@ minmax(0,1fr);column-gap:3mm}
.sxk{display:grid;width:@SXI@;height:@SXI@}
.sxn{font-family:var(--fb);font-stretch:85%;font-weight:600;font-size:3.4mm;color:var(--m1)}
.sxa .ar{color:var(--m4)}
.sxa .ar .ik{width:2.4mm;height:2.4mm;stroke-width:1.2}
.sx--t .props{margin-top:.9mm;font-size:2.3mm}
.sx--t.vr{box-shadow:-.5mm 0 0 0 #fff,-1.4mm 0 0 0 var(--b-ana)}
.sx--t.vr .sxi{box-shadow:none}
/* görsel kutuları (sahip, 4 Aralık): renkli / kum zemin yok, multiply yok; kutunun zemini ya da kaplama görüntüleyicide görselin
   kenarından örneklenir (site/zemin.js, img[data-zm]) */
.pg img[data-zm]{mix-blend-mode:normal;background:transparent}
/* zebra satırında yalnız beyaz kenarlı (a) görsel satırın zeminine karışır: beyaz kare kalmaz; gri / dokulu görsel olduğu gibi */
.pg .lt tr.z .tim>img[data-zemin="a"]{mix-blend-mode:multiply}
/* teknik föy: kum zeminli 57 mm kutu, çerçevesiz; ana değerler arası boşluk, çizgi yok */
.tfb3{grid-template-columns:57mm minmax(0,1fr) 10mm;grid-template-rows:auto minmax(0,1fr);grid-template-areas:"i h q" "i t q";column-gap:6mm;
  row-gap:1.4mm;padding:0}
.tfb3.tfb--nq{grid-template-columns:57mm minmax(0,1fr);grid-template-areas:"i h" "i t"}
.tfk{grid-area:i;width:57mm;height:57mm;background:none}
.tfk>.tfi{width:49mm;height:49mm;border:0;padding:0;background:transparent}
.tfb3 .fh{grid-area:h}
.tfb3 .qr{grid-area:q;align-self:start}
.tfb3 .tft .fd{font-size:2.4mm;line-height:1.3;color:var(--m3);-webkit-line-clamp:3}
.tfb3 .kv3{display:flex!important;gap:8mm;border:0;margin:1.6mm 0 2mm}
.tfb3 .kv3 div{border:0;padding:0}
.tfb3 .kv3 b{font-family:var(--fh);font-weight:600;font-size:7.5mm;line-height:1.05;color:var(--m1)}
.tfb3 .kv3 b.kvs{font-size:5.4mm;line-height:1.36}
.tfb3 .kv3 span{font-size:2.2mm;color:var(--m3)}
.tfb3 .feat{row-gap:1.2mm;column-gap:6mm;font-size:2.3mm;color:var(--m2)}
.tfb3 .feat li{border:0;padding:0}
/* içindekiler, marka dizini, nasıl okunur: kıl çizgiler, bant etiketleri bandın rengiyle */
.tc li{border-bottom:.2mm solid var(--kil);color:var(--m1)}
.tc li span{font-weight:400}
.tc li i{font-weight:500}
.tc li.tb{border-bottom:0}
.tc li.tb b{background:var(--b-koyu);color:var(--b-koyu-yazi)}
.tc li.tb span{color:var(--m3)}
.tc li.tb i{color:var(--m2)}
.toc-z{border-top:.2mm solid var(--kil);font-weight:500}
.pg--idx .tc li.mb{border-bottom:.2mm solid var(--kil)}
.pg--idx .tc li u{background:var(--b-ana)}
.tc li.mb b{font-weight:600}
.mk{background:var(--m1)}
/* T6: "Bu katalog nasıl okunur" şeridi (yüksekliği sayfalamada ayrılmış: HOW_S_H; içerik kutudan taşmaz) */
.how-s{flex:none;margin-top:auto;padding-top:3.4mm;border-top:.2mm solid var(--kil);box-sizing:border-box}
.how-s>h2{font-family:var(--fh);font-weight:600;font-size:3.6mm!important;line-height:1.2;margin:0 0 2.6mm!important;color:var(--m1)}
.hs-g{display:grid;grid-template-columns:@HOW_S_X@ minmax(0,1fr);column-gap:8mm;align-items:start}
.hs-f{font-family:var(--fb);font-stretch:85%;font-weight:600;font-size:3mm;line-height:1.2;color:var(--m1);margin:0 0 1mm;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* örnek aile, sayfalardaki aile başı gibi ince siyah çizgiyle başlar (FAM_KURAL) */
.hs-x{--b-ana:#FEC61F}
.hs-x.fam{border-top:@FAM_KURAL@ solid @FAM_KURAL_RENK@}
.hs-x .lt{width:100%}
.hs-x .lt th{color:var(--m2);overflow:visible}
.hs-x .lt th .mk{margin-right:.6mm}
.hs-x .lt tr.rs,.hs-x .lt tr.rs td{height:7mm}
.hs-x td.im{position:relative;overflow:visible}
.hs-x .tim{width:6mm!important;height:6mm!important}
.mk--vr{position:absolute;left:-6.4mm;top:50%;transform:translateY(-50%)}
.hs-l{margin:0;grid-template-columns:repeat(2,minmax(0,1fr));gap:2.6mm 5mm;font-size:2.15mm;line-height:1.32;color:var(--m2)}
.hs-l strong{color:var(--m1);display:block;font-weight:600}
/* bant açılışı: alt panel bandın ailesinde (sarı ailede açık sarı, mürekkep yazı) */
.pg--open-atmosfer{background:var(--b-acilis);color:var(--b-acilis-yazi)}
.opa-ic{background:var(--kum-1)}
.opa-n,.pg .opa-h,.opa-k,.opa-t .opr-s{color:var(--b-acilis-yazi)}
.opa-t .opr-c{background:var(--b-cubuk)}
.pg--open-atmosfer .op-l li{color:var(--b-acilis-yazi);border-bottom:.2mm solid var(--b-acilis-kil)}
.pg--open-atmosfer .op-l i,.pg--open-atmosfer .op-l b,.pg--open-atmosfer .op-m,.pg--open-atmosfer .op-more,.pg--open-atmosfer .op-c,
.pg--open-atmosfer .op-c b,.pg--open-atmosfer .op-c i{color:var(--b-acilis-yazi)}
/* kapak (sade): sarı zemin, eğik A, logo, iletişim, başlık, sayılar, bant kutuları üç aile renginde */
.pg--cover-s{background:#FEC61F;color:#16181D}
.pg--cover-s .ilt--sag{gap:3mm}
.pg--cover-s .ilt i{font-size:2mm;font-weight:500;letter-spacing:.12em;color:#3d3a2c}
.pg--cover-s .ilt b,.pg--cover-s .ilt a{font-family:var(--fb);font-weight:600;font-size:2.9mm;color:#16181D}
.cvs-a{fill:#16181D}
.cvs-l b{background:var(--b-koyu);color:var(--b-koyu-yazi)}
"""


# ==========================================================================
# Sayfa içi betik: QR (SVG), tek sayfa görünümü, denetim
# ==========================================================================
JS = r"""
(function(){
  // QR: kütüphanenin modül matrisinden tek parça SVG yolu (canvas yok, eşzamanlı)
  var tmp = document.createElement('div');
  var cache = {};
  var q = new QRCode(tmp, {width: 64, height: 64, correctLevel: QRCode.CorrectLevel.M});
  q._oDrawing = {draw: function(){}, clear: function(){}};   // yalnız matris; çizim yok
  q.makeImage = function(){};
  function qrSvg(text){
    if (cache[text]) return cache[text];
    q.makeCode(text);
    var m = q._oQRCode, n = m.getModuleCount(), d = '';
    for (var r = 0; r < n; r++) for (var c = 0; c < n; c++) if (m.isDark(r, c)) d += 'M' + c + ' ' + r + 'h1v1h-1z';
    var s = '<svg viewBox="-1 -1 ' + (n + 2) + ' ' + (n + 2) + '" shape-rendering="crispEdges" aria-hidden="true"><rect x="-1" y="-1" width="' + (n + 2) + '" height="' + (n + 2) + '" fill="#fff"/><path fill="#111" d="' + d + '"/></svg>';
    cache[text] = s; return s;
  }
  var nodes = document.querySelectorAll('.qrc[data-qr]');
  for (var i = 0; i < nodes.length; i++) {
    try { nodes[i].innerHTML = qrSvg(nodes[i].getAttribute('data-qr')); } catch (err) { nodes[i].innerHTML = ''; }
  }
  var params = new URLSearchParams(location.search);
  var solo = parseInt(params.get('sayfa') || '0', 10);
  if (solo) {
    document.documentElement.classList.add('solo');
    var pgs = document.querySelectorAll('.pg');
    for (var k = 0; k < pgs.length; k++) if (k + 1 !== solo) pgs[k].parentNode.removeChild(pgs[k]);
    document.body.style.zoom = String(window.innerWidth / (210 * 96 / 25.4));
  }
  if (params.get('denetim') === '1') {
    // görsel zemini (site/zemin.js) varsa önce yüklenmiş görsellerin kararları, sonra denetim
    window.addEventListener('load', function(){
      if (window.AlacamZemin) window.AlacamZemin.hepsi(document, {yuklenmeyen: false}).then(function(){ setTimeout(audit, 50); });
      else setTimeout(audit, 50);
    });
  }
  function mm(px){ return Math.round(px / (96 / 25.4) * 100) / 100; }
  function txt(el){ return (el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 90); }
  // atmosfer v3 (I.14–I.16): ağırlık, renk, kenarlık, satır görseli, rowspan, object-position, panel görselinin ortalanması
  function rgb(h){ h = (h || '').trim(); var m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(h);
    return m ? 'rgb(' + parseInt(m[1], 16) + ', ' + parseInt(m[2], 16) + ', ' + parseInt(m[3], 16) + ')' : h; }
  // metnin taban çizgisi, büyük harf üstü ve x yüksekliği ortası (sayfa koordinatı, px): yüklü yazı tipinin canvas ölçüleriyle
  var tuval = document.createElement('canvas').getContext('2d');
  function harf(el){
    var st = getComputedStyle(el);
    tuval.font = st.fontStyle + ' ' + st.fontWeight + ' ' + st.fontSize + ' ' + st.fontFamily;
    var H = tuval.measureText('H'), x = tuval.measureText('x');
    var asc = H.fontBoundingBoxAscent, desc = H.fontBoundingBoxDescent, lh = parseFloat(st.lineHeight);
    if (isNaN(lh)) lh = asc + desc;
    var taban = el.getBoundingClientRect().top + parseFloat(st.paddingTop) + parseFloat(st.borderTopWidth) + (lh - asc - desc) / 2 + asc;
    return {taban: taban, cap: taban - H.actualBoundingBoxAscent, x: taban - x.actualBoundingBoxAscent / 2};
  }
  function ad(el){ return el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className ? '.' + el.className.split(' ').join('.') : ''); }
  function v3denetim(p, no, o){
    o.sayfa++;
    var cs = getComputedStyle(p);
    var izin = ['rgb(22, 24, 29)', 'rgb(58, 62, 71)', 'rgb(95, 100, 110)', 'rgb(122, 127, 137)', 'rgb(255, 255, 255)',
                rgb(cs.getPropertyValue('--b-koyu')), rgb(cs.getPropertyValue('--b-koyu-yazi'))];
    var kil = ['rgb(230, 227, 218)', 'rgba(255, 255, 255, 0.28)'];
    p.querySelectorAll('*').forEach(function(el){
      if (el.closest('svg')) return;
      if (!el.getClientRects().length) return;
      var st = getComputedStyle(el);
      if (st.visibility === 'hidden') return;
      ['Top', 'Right', 'Bottom', 'Left'].forEach(function(k){
        if (parseFloat(st['border' + k + 'Width']) > 0 && st['border' + k + 'Style'] !== 'none' && kil.indexOf(st['border' + k + 'Color']) < 0 &&
            st['border' + k + 'Color'] !== 'rgba(0, 0, 0, 0)')
          o.kenar.push({page: no, el: ad(el), kenar: k, renk: st['border' + k + 'Color']});
      });
      var metin = false;
      for (var c = el.firstChild; c; c = c.nextSibling) if (c.nodeType === 3 && c.nodeValue.trim()) { metin = true; break; }
      if (!metin) return;
      if (parseInt(st.fontWeight, 10) >= 700 && !el.classList.contains('fb-n')) o.agirlik.push({page: no, el: ad(el), w: st.fontWeight, text: txt(el).slice(0, 40)});
      if (izin.indexOf(st.color) < 0) o.renk.push({page: no, el: ad(el), renk: st.color, text: txt(el).slice(0, 40)});
    });
    o.rowspan += p.querySelectorAll('[rowspan]').length;
    p.querySelectorAll('.lt tbody tr').forEach(function(tr){
      if (tr.classList.contains('sg')) return;
      o.satir++;
      var td = tr.firstElementChild;
      var ok = td && td.classList.contains('im') && td.querySelector('img, .ph--yt');
      if (!ok) o.gorselsiz.push({page: no, text: txt(tr).slice(0, 50)});
      else if (td.querySelector('.ph--yt')) o.yerTutucu++;
      else o.gorselli++;
    });
    p.querySelectorAll('img').forEach(function(im){
      if (im.classList.contains('tb3-fi') || im.classList.contains('lg')) return;
      var op = getComputedStyle(im).objectPosition;
      if (op !== '50% 50%') o.objpos.push({page: no, el: ad(im), op: op});
    });
    // görsel kutuları (sahip, 4 Aralık): zemin yalnız örneklenen renk (b), kaplama yalnız örneklemenin seçtiği (c), multiply yok
    var bos = ['rgba(0, 0, 0, 0)', 'rgb(255, 255, 255)'];
    p.querySelectorAll('img[data-zm]').forEach(function(im){
      var k = im.getAttribute('data-zemin') || '', t = k.charAt(0) || '-';
      o.zm[t] = (o.zm[t] || 0) + 1;
      var st = getComputedStyle(im), kutu = im.parentElement, ks = getComputedStyle(kutu), sorun = [];
      var zebrada = t === 'a' && im.closest('tr.z') && im.parentElement.classList.contains('tim');
      if (st.mixBlendMode !== (zebrada ? 'multiply' : 'normal')) sorun.push('blend ' + st.mixBlendMode);
      if (st.backgroundColor !== 'rgba(0, 0, 0, 0)') sorun.push('görsel zemini ' + st.backgroundColor);
      if (t === 'b') { if (ks.backgroundColor !== rgb(k.slice(2))) sorun.push('kutu ' + ks.backgroundColor + ' != ' + k); }
      else if (bos.indexOf(ks.backgroundColor) < 0) sorun.push('kutu zemini ' + ks.backgroundColor);
      if ((t === 'c') !== (st.objectFit === 'cover') || (t !== 'c' && st.objectFit !== 'contain')) sorun.push('fit ' + st.objectFit);
      if (t === 'c') {
        var a = kutu.getBoundingClientRect(), b = im.getBoundingClientRect();
        if (Math.abs(a.width - b.width) > 2 || Math.abs(a.height - b.height) > 2) sorun.push('kaplama kutuyu doldurmuyor');
      }
      if (sorun.length) o.zemin.push({page: no, el: ad(im), zemin: k, sorun: sorun.join('; ')});
    });
    // öne çıkan satır: solda bandın vurgu renginde çizgi; satır zemini yok (zebra olabilir)
    var ana = rgb(cs.getPropertyValue('--b-ana')), zeb = rgb(cs.getPropertyValue('--zebra'));
    p.querySelectorAll('.lt tr.vr, .sx--t.vr').forEach(function(el){
      var hedef = el.tagName === 'TR' ? el.firstElementChild : el;
      if (getComputedStyle(hedef).boxShadow.indexOf(ana) < 0) o.isaret.push({page: no, text: txt(el).slice(0, 50), golge: getComputedStyle(hedef).boxShadow});
      var hs = el.tagName === 'TR' ? [].slice.call(el.children) : [el];
      hs.forEach(function(h){ var bg = getComputedStyle(h).backgroundColor;
        if (bg !== 'rgba(0, 0, 0, 0)' && bg !== zeb) o.isaret.push({page: no, text: txt(el).slice(0, 50), zemin: bg}); });
    });
    // marka başlığı ("kenar çubuğu"): çubuk bandın vurgu renginde, 1,4 mm, iki satır boyu; zemin yok
    p.querySelectorAll('.lfh--k').forEach(function(h){
      var bs = getComputedStyle(h, '::before'), hs = getComputedStyle(h), r = h.getBoundingClientRect();
      if (bs.backgroundColor !== ana || Math.abs(mm(parseFloat(bs.width)) - 1.4) > 0.05 || Math.abs(mm(parseFloat(bs.height)) - mm(r.height)) > 0.1 ||
          hs.backgroundColor !== 'rgba(0, 0, 0, 0)' || h.closest('.blk').scrollHeight > h.closest('.blk').clientHeight + 1)
        o.isaret.push({page: no, marka: txt(h).slice(0, 40), cubuk: bs.backgroundColor + ' ' + bs.width + ' ' + bs.height});
    });
    // zebra: gövde satırlarında çift satırlar --zebra; tablo ve alt grup başında yeniden başlar; alt grup satırı zeminsiz
    p.querySelectorAll('.lt tbody').forEach(function(tb){
      if (tb.closest('.yedek')) return;
      var i = 0;
      [].forEach.call(tb.children, function(tr){
        var bg = getComputedStyle(tr.firstElementChild || tr).backgroundColor;
        if (tr.classList.contains('sg')) { i = 0; if (bg !== 'rgba(0, 0, 0, 0)') o.zebra.push({page: no, sorun: 'alt grup zemini ' + bg}); return; }
        i++;
        var bek = i % 2 === 0;
        if (tr.classList.contains('z') !== bek || bg !== (bek ? zeb : 'rgba(0, 0, 0, 0)')) o.zebra.push({page: no, sira: i, zemin: bg, text: txt(tr).slice(0, 40)});
      });
    });
    // çizgiler (sahip, 4 Aralık): aile adının üstünde m1 çizgi (kalınlık --fk, büyük harf yüksekliğine --fk-ara, genişlik = ailenin
    // tablosu; alt grup ve devam başlığında yok), üst şeritte metne ortalı kıl (--rh-kil, iki yanda --rh-kil-ara), devam başlığından
    // sonra x yüksekliğine ortalı kıl (--dk, --dk-ara) bloğun sağ kenarına dek
    var fk = parseFloat(cs.getPropertyValue('--fk')), fka = parseFloat(cs.getPropertyValue('--fk-ara')),
        rk = parseFloat(cs.getPropertyValue('--rh-kil')), rka = parseFloat(cs.getPropertyValue('--rh-kil-ara')),
        dk = parseFloat(cs.getPropertyValue('--dk')), dka = parseFloat(cs.getPropertyValue('--dk-ara'));
    function hata(tur, el, s){ o.cizgi.push({page: no, tur: tur, text: txt(el).slice(0, 40), sorun: s}); }
    // yazıya göre hizalar (büyük harf üstü, x ortası) işletim sistemine göre ~1 px oynar: Chrome satır kutusundaki taban çizgisini
    // macOS'ta ve Linux'ta farklı yuvarlar (GitHub'daki Linux Chrome'da aile çizgisi arası 2,75 yerine 2,53 mm ölçüldü). Pay 0,3 mm;
    // eksik boşluk ya da yanlış hizalama (≥ 0,5 mm) yine yakalanır
    var YAZI_PAY = 0.3;
    p.querySelectorAll('.blk.fam:not(.fam--d):not(.fam--y), .blk.tf').forEach(function(b){
      var k = b.firstElementChild;
      if (!k || !k.classList.contains('fk') || b.querySelectorAll('.fk').length !== 1) { hata('aile', b, 'çizgi yok ya da ilk öğe değil'); return; }
      o.kural++;
      var r = k.getBoundingClientRect(), sorun = [];
      if (getComputedStyle(k).backgroundColor !== 'rgb(22, 24, 29)') sorun.push('renk ' + getComputedStyle(k).backgroundColor);
      if (Math.abs(mm(r.height) - fk) > 0.05) sorun.push('kalınlık ' + mm(r.height));
      var t = null;
      for (var n = b.nextElementSibling; n && !t; n = n.nextElementSibling) {
        if (n.getAttribute('data-aile') !== b.getAttribute('data-aile')) break;
        t = n.querySelector('.ogg') || n.querySelector('table.lt, .tc2');
      }
      var hd = (t || b).getBoundingClientRect();
      if (Math.abs(mm(r.left - hd.left)) > 0.3 || Math.abs(mm(r.right - hd.right)) > 0.3) sorun.push('genişlik ' + mm(r.width) + ' != tablo ' + mm(hd.width));
      var ad = b.querySelector('.fh h3, .sxn');
      if (!ad) sorun.push('ad yok');
      else { var g = mm(harf(ad).cap - r.bottom); if (Math.abs(g - fka) > YAZI_PAY) sorun.push('ara ' + g); }
      if (mm(b.getBoundingClientRect().top - r.top) > 0.1) sorun.push('çizgi bloğun üstünde');
      if (sorun.length) hata('aile', b, sorun.join('; '));
    });
    p.querySelectorAll('.fk').forEach(function(k){
      if (!k.parentElement.matches('.blk.fam:not(.fam--d):not(.fam--y), .blk.tf')) hata('yer', k.parentElement, 'aile başı dışında çizgi');
    });
    p.querySelectorAll('.lt tr.sg, .sgh, .vsg').forEach(function(sg){
      var bt = getComputedStyle(sg.firstElementChild || sg);
      if (sg.querySelector('.fk') || (parseFloat(bt.borderTopWidth) > 0 && bt.borderTopColor === 'rgb(22, 24, 29)')) hata('altgrup', sg, 'alt grupta çizgi');
    });
    p.querySelectorAll('.ts--r').forEach(function(ts){
      var c = ts.querySelector('.rh-c'), a = ts.querySelector('.rh'), w = ts.querySelector('.rh-w');
      if (!c || !a || !w || getComputedStyle(c).display === 'none') { hata('şerit', ts, 'kıl yok'); return; }
      o.serit++;
      var r = c.getBoundingClientRect(), ra = a.getBoundingClientRect(), rw = w.getBoundingClientRect(), sorun = [], hm = harf(a);
      if (getComputedStyle(c).backgroundColor !== 'rgb(230, 227, 218)') sorun.push('renk ' + getComputedStyle(c).backgroundColor);
      if (Math.abs(mm(r.height) - rk) > 0.05) sorun.push('kalınlık ' + mm(r.height));
      if (Math.abs(mm(r.left - ra.right) - rka) > 0.1 || Math.abs(mm(rw.left - r.right) - rka) > 0.1) sorun.push('boşluk ' + mm(r.left - ra.right) + ' / ' + mm(rw.left - r.right));
      if (Math.abs(mm((r.top + r.bottom) / 2 - (hm.cap + hm.taban) / 2)) > YAZI_PAY) sorun.push('ortalama ' + mm((r.top + r.bottom) / 2 - (hm.cap + hm.taban) / 2));
      if (sorun.length) hata('şerit', ts, sorun.join('; '));
    });
    p.querySelectorAll('.blk.fam--d').forEach(function(b){
      var k = b.querySelector('.dk'), h = b.querySelector('.fh-d');
      if (b.querySelector('.fk')) hata('devam', b, 'devamda aile çizgisi');
      if (!k || !h) { hata('devam', b, 'kıl yok'); return; }
      o.devam++;
      var r = k.getBoundingClientRect(), rh = h.getBoundingClientRect(), rb = b.getBoundingClientRect(), sorun = [], hm = harf(h);
      if (getComputedStyle(k).backgroundColor !== 'rgb(201, 197, 186)') sorun.push('renk ' + getComputedStyle(k).backgroundColor);
      if (Math.abs(mm(r.height) - dk) > 0.05) sorun.push('kalınlık ' + mm(r.height));
      if (Math.abs(mm(rb.right - r.right)) > 0.3) sorun.push('sağ kenar ' + mm(rb.right - r.right));
      if (Math.abs(mm(r.left - rh.right) - dka) > 0.15) sorun.push('boşluk ' + mm(r.left - rh.right));
      if (Math.abs(mm((r.top + r.bottom) / 2 - hm.x)) > YAZI_PAY) sorun.push('x ortası ' + mm((r.top + r.bottom) / 2 - hm.x));
      if (sorun.length) hata('devam', b, sorun.join('; '));
    });
  }
  // dikey kesik: yazının gerçek mürekkebi (harf altı / üstü) kendisini ya da üst öğelerini kesen kutunun dışında kalıyor mu. Satır
  // sınırlaması (line-clamp) kasıtlıdır: taban çizgisi kutunun altında kalan satırlar gizli sayılır, denetlenmez
  // mürekkep büyük puntoda ölçülüp küçültülür: Linux'ta Chrome küçük yazının ölçüsünü tam piksele yuvarlar (sağlam yazı 1 px kesik görünür)
  function murekkep(st, yazi){
    var px = parseFloat(st.fontSize), B = 200;
    tuval.font = st.fontStyle + ' ' + st.fontWeight + ' ' + B + 'px ' + st.fontFamily;
    var m = tuval.measureText(yazi);
    return {inis: m.actualBoundingBoxDescent * px / B, cikis: m.actualBoundingBoxAscent * px / B};
  }
  function dikeyKesik(p, no, o){
    var gez = document.createTreeWalker(p, NodeFilter.SHOW_TEXT), n, ar = document.createRange();
    while ((n = gez.nextNode())) {
      if (!n.nodeValue.trim()) continue;
      var el = n.parentElement;
      if (el.closest('svg')) continue;
      var st = getComputedStyle(el), alt = Infinity, ust = -Infinity, kes = null;
      if (st.visibility === 'hidden') continue;
      for (var k = el; k && k !== p; k = k.parentElement) {
        var ks = getComputedStyle(k);
        if (ks.overflowY === 'visible' || ks.display === 'inline') continue;
        var kr = k.getBoundingClientRect(), a = kr.bottom - parseFloat(ks.borderBottomWidth), u = kr.top + parseFloat(ks.borderTopWidth);
        if (a < alt) { alt = a; kes = k; }
        ust = Math.max(ust, u);
      }
      if (!kes) continue;
      ar.selectNodeContents(n);
      var kutular = ar.getClientRects();
      if (!kutular.length) continue;
      tuval.font = st.fontStyle + ' ' + st.fontWeight + ' ' + st.fontSize + ' ' + st.fontFamily;
      var yazi = n.nodeValue.replace(/\s+/g, ' ');
      if (st.textTransform === 'uppercase') yazi = yazi.toLocaleUpperCase('tr');
      var m = tuval.measureText(yazi), mk = murekkep(st, yazi), pay = Math.max(0.6, parseFloat(st.fontSize) * 0.04), en = 0;
      for (var i = 0; i < kutular.length; i++) {
        var q = kutular[i];
        if (!q.width || !q.height) continue;
        // satırın yazı kutusu yazı tipinin iniş + çıkışı kadardır (satır aralığından bağımsız)
        var taban = q.top + (q.height - m.fontBoundingBoxAscent - m.fontBoundingBoxDescent) / 2 + m.fontBoundingBoxAscent;
        if (taban > alt + 0.5 || taban < ust) continue;
        // çok satırlı yazıda hangi satırda kuyruklu harf olduğu ayrıca bakılır
        var inis = mk.inis, cikis = mk.cikis;
        if (kutular.length > 1 && (taban + inis > alt + pay || taban - cikis < ust - pay)) {
          var sat = '', kr2 = document.createRange();
          for (var c = 0; c < n.nodeValue.length; c++) {
            kr2.setStart(n, c); kr2.setEnd(n, c + 1);
            var cr = kr2.getBoundingClientRect();
            if (cr.width && Math.abs(cr.top - q.top) < 2) sat += n.nodeValue.charAt(c);
          }
          var ms = murekkep(st, sat);
          inis = ms.inis; cikis = ms.cikis;
        }
        en = Math.max(en, taban + inis - alt, ust - (taban - cikis));
      }
      o.olculen++;
      if (en > pay) o.kesik.push({page: no, el: ad(el), kesen: ad(kes), px: Math.round(en * 100) / 100, text: txt(el).slice(0, 40)});
      else if (en > o.enYakin) o.enYakin = Math.round(en * 100) / 100;
    }
  }
  function audit(){
    var out = {pages: 0, overflow: [], blockOverflow: [], wideTables: [], heightMismatch: [], imgFailed: [], qrEmpty: [],
               openerOverlap: [], ellipsis: [], unused: [], footerOverlap: [], birlesikKesik: [],
               dikey: {olculen: 0, enYakin: 0, kesik: []},
               v3: {sayfa: 0, agirlik: [], renk: [], kenar: [], gorselsiz: [], rowspan: 0, objpos: [], satir: 0, yerTutucu: 0, gorselli: 0,
                   zemin: [], isaret: [], zebra: [], zm: {}, cizgi: [], kural: 0, serit: 0, devam: 0}};
    var pgs = document.querySelectorAll('.pg');
    out.pages = pgs.length;
    pgs.forEach(function(p){
      var no = p.getAttribute('data-no');
      var pr = p.getBoundingClientRect();
      var body = p.querySelector('.body');
      if (body) {
        var br = body.getBoundingClientRect();
        var limitB = br.bottom + 1, limitR = br.right + 1;
        body.querySelectorAll('.blk, .blk table, .blk tr, .blk img, .blk .ph, .blk .qr, .blk .fh, .blk .vc, .blk .kv3, .blk .feat, .blk .ft, .toc, .tc, .toc-z, .how, .lgd').forEach(function(el){
          var r = el.getBoundingClientRect();
          if (!r.width && !r.height) return;
          if (r.bottom > limitB || r.right > limitR) out.overflow.push({page: +no, el: el.tagName.toLowerCase() + '.' + (el.className.baseVal !== undefined ? '' : el.className).split(' ').join('.'), below: mm(r.bottom - br.bottom), right: mm(r.right - br.right), text: txt(el)});
        });
        var last = null;
        // veriye göre kademe: iki sütunlu akışın (.ikili) içindeki bloklar da tek tek denetlenir
        body.querySelectorAll(':scope > .blk, :scope > .ikili > .kol > .blk').forEach(function(b){
          if (b.parentNode === body) last = b;
          if (b.scrollHeight > b.clientHeight + 1 || b.scrollWidth > b.clientWidth + 1) out.blockOverflow.push({page: +no, cls: b.className, dh: mm(b.scrollHeight - b.clientHeight), dw: mm(b.scrollWidth - b.clientWidth), text: txt(b)});
          if (b.classList.contains('ikili')) {
            // bloğun yüksekliği uzun sütununki; hiçbir sütun bloktan uzun değil
            var kh = 0;
            for (var kc = 0; kc < b.children.length; kc++) kh = Math.max(kh, b.children[kc].getBoundingClientRect().height);
            var phk = parseFloat(b.getAttribute('data-h'));
            if (Math.abs(mm(kh) - phk) > 0.3) out.heightMismatch.push({page: +no, predicted: phk, actual: mm(kh), text: txt(b).slice(0, 50)});
            return;
          }
          var t = b.querySelector('table.lt');
          if (t && b.classList.contains('tb--og')) {
            // görsel + tablo: blok tablo kadar, en az görsel + künye kadar; görsel kutuya sığar, künye bloktan taşmaz
            var ogm = parseFloat(b.getAttribute('data-og')) || 0, pho = parseFloat(b.getAttribute('data-h'));
            var th_ = mm(t.getBoundingClientRect().height), fg = b.querySelector('.og'), fh_ = fg ? mm(fg.getBoundingClientRect().height) : 0;
            if (Math.abs(Math.max(th_, ogm) - pho) > 0.3 || fh_ > pho + 0.3) out.heightMismatch.push({page: +no, predicted: pho, actual: Math.max(th_, fh_), text: txt(b).slice(0, 50)});
            var ok_ = b.querySelector('.og-k'), oi_ = ok_ ? ok_.querySelector('img') : null;
            if (oi_) { var kr_ = ok_.getBoundingClientRect(), ir_ = oi_.getBoundingClientRect(); if (ir_.height > kr_.height + 1 || ir_.width > kr_.width + 1) out.overflow.push({page: +no, el: 'og-k img', below: mm(ir_.height - kr_.height), right: mm(ir_.width - kr_.width), text: txt(b).slice(0, 40)}); }
          } else if (t) {
            b.querySelectorAll('table.lt').forEach(function(tt){ if (tt.getBoundingClientRect().width > tt.parentNode.getBoundingClientRect().width + 1) out.wideTables.push({page: +no, text: txt(b).slice(0, 60)}); });
            var kids0 = b.children, ah = 0;
            for (var z = 0; z < kids0.length; z++) ah += kids0[z].getBoundingClientRect().height;
            var ph = parseFloat(b.getAttribute('data-h'));
            var diff = mm(ah) - ph;
            if (Math.abs(diff) > 0.3) out.heightMismatch.push({page: +no, predicted: ph, actual: mm(ah), text: txt(b).slice(0, 50)});
          }
          if (b.classList.contains('vb')) {
            var kids = b.children, sum = 0;
            for (var q = 0; q < kids.length; q++) sum += kids[q].getBoundingClientRect().height;
            var ph2 = parseFloat(b.getAttribute('data-h'));
            var d2 = mm(sum) + 0.3 - ph2;
            if (Math.abs(d2) > 0.3) out.heightMismatch.push({page: +no, predicted: ph2, actual: mm(sum) + 0.3, text: txt(b).slice(0, 50)});
          }
        });
        // T3: birleşik tabloda (iki satırlık başlık) etiket kesilmez
        body.querySelectorAll('.lt thead tr.th2').forEach(function(th){
          th.closest('table').querySelectorAll('tbody td.nm a').forEach(function(el){
            if (el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1) out.birlesikKesik.push({page: +no, text: txt(el)});
          });
        });
        // T6: içindekiler, nasıl okunur ve marka dizini sayfalarında hiçbir öğe alt bilgiyle kesişmez; şerit kendi kutusundan taşmaz
        if (/^_(icindekiler|nasil|markalar)$/.test(p.getAttribute('data-bolum') || '')) {
          var alt = [].slice.call(p.querySelectorAll(':scope > .fs, :scope > .fb-r')).map(function(f){ return f.getBoundingClientRect(); });
          body.querySelectorAll('*').forEach(function(el){
            if (el.closest('svg')) return;
            var r = el.getBoundingClientRect();
            if (!r.width || !r.height) return;
            alt.forEach(function(f){
              if (r.left < f.right && r.right > f.left && r.top < f.bottom && r.bottom > f.top) out.footerOverlap.push({page: +no, el: el.tagName.toLowerCase() + '.' + el.className, over: mm(r.bottom - f.top), text: txt(el)});
            });
          });
          body.querySelectorAll('.how-s').forEach(function(hs){
            var hr = hs.getBoundingClientRect();
            hs.querySelectorAll('*').forEach(function(el){
              if (el.closest('svg')) return;
              var r = el.getBoundingClientRect();
              if ((r.width || r.height) && r.bottom > hr.bottom + 0.5) out.overflow.push({page: +no, el: 'how-s ' + el.tagName.toLowerCase(), below: mm(r.bottom - hr.bottom), right: 0, text: txt(el)});
            });
          });
        }
        if (body.getAttribute('data-bos') !== null) out.unused.push({page: +no, mm: last ? mm(br.bottom - last.getBoundingClientRect().bottom) : mm(br.height)});
      } else {
        p.querySelectorAll('*').forEach(function(el){
          if (el.closest('.dek') || el.closest('svg')) return;
          var r = el.getBoundingClientRect();
          if (!r.width && !r.height) return;
          if (r.bottom > pr.bottom + 1 || r.right > pr.right + 1 || r.left < pr.left - 1) out.overflow.push({page: +no, el: el.tagName.toLowerCase() + '.' + el.className, below: mm(r.bottom - pr.bottom), right: mm(r.right - pr.right), text: txt(el)});
        });
      }
      // açılış: liste eğik banda değmesin
      var band = p.querySelector('.op-band, .or-band');
      if (band) {
        var bb = band.getBoundingClientRect();
        var isOpen = band.classList.contains('op-band');
        var yl = isOpen ? 0.52 : 0.50, yr = isOpen ? 0.137 : 0.0;
        p.querySelectorAll(isOpen ? '.op-l ul' : '.or-m ul, .or-n, .or-c').forEach(function(u){
          var r = u.getBoundingClientRect();
          if (!r.height) return;
          var f = (r.right - bb.left) / bb.width;
          var line = bb.top + bb.height * (yl + (yr - yl) * f);
          if (r.bottom > line - 1) out.openerOverlap.push({page: +no, over: mm(r.bottom - line), text: txt(u).slice(0, 40)});
        });
      }
      p.querySelectorAll('.lt td.nm a, .lt td.tx, .lt td.n, .lt td.sk, .vn, .vs, .vk, .fh h3, .fd, .props, .feat li, .crumb, .kv3 b, .lt th, .op-l b, .tu h2, .tc li span').forEach(function(el){
        if (el.scrollWidth > el.clientWidth + 1) out.ellipsis.push({page: +no, cls: el.className || el.tagName.toLowerCase(), text: txt(el)});
      });
      dikeyKesik(p, +no, out.dikey);
      if (p.classList.contains('pg--v3')) v3denetim(p, +no, out.v3);
      p.querySelectorAll('img').forEach(function(im){ if (!im.complete || !im.naturalWidth) out.imgFailed.push({page: +no, src: im.getAttribute('src')}); });
      p.querySelectorAll('.qrc').forEach(function(q){ if (!q.querySelector('svg path')) out.qrEmpty.push({page: +no, url: q.getAttribute('data-qr')}); });
    });
    var pre = document.createElement('pre');
    pre.id = 'denetim-sonuc';
    if (!out.v3.sayfa) delete out.v3;
    pre.textContent = JSON.stringify(out);
    document.body.appendChild(pre);
  }
})();
"""


# ==========================================================================
# Belge
# ==========================================================================
def render_pages(pages, band_info, starts, ctx, R, fams):
    """Sayfa HTML'leri (liste). Bir sayfa çizilemezse yerine aynı numarada sade bir sayfa gelir."""
    secs = ctx.yapi["bolumler"]
    order_no = pages[-1]["no"]
    index_no = next((p["no"] for p in pages if p["kind"] == "index"), order_no)
    bi_of = {bi["no"]: bi for bi in band_info}
    out = []
    for p in pages:
        k = p["kind"]
        try:
            if k == "cover":
                out.append(cover_page(p, band_info, secs, R))
            elif k == "toc":
                out.append(toc_page(p, starts, order_no, index_no, ctx, R, fams))
            elif k == "how":
                out.append(how_page(p, order_no, index_no, ctx, R, fams))
            elif k == "opener":
                out.append(opener_page(p, bi_of[p["bant"]], starts, ctx, R))
            elif k == "content":
                out.append(content_page(p, R))
            elif k == "index":
                out.append(index_page(p, starts, R))
            else:
                out.append(order_page(p, ctx, R))
        except Exception as ex:
            yedek_say("sayfa", "s%s %s" % (p.get("no"), k), ex)
            b = tbant(p["bant"]) if p.get("bant") in BT.BANT else None
            sec = p.get("sec") or {}
            bol = sec.get("no") or {"cover": "_kapak", "toc": "_icindekiler", "how": "_nasil", "opener": "_bant",
                                    "index": "_markalar", "order": "_siparis"}.get(k, "")
            title = sec.get("ad") or (b["etiket"] if b else "Alaçam Dağıtım · Ürün Kataloğu " + katalog_yili())
            out.append(page_wrap(p["no"], "pg--in", running_head(title, "", p["no"]) + '<div class="body"></div>' + footer(p["no"]),
                                 bol, b["renk"] if b else INK, b["no"] if b else None))
    return out


# ==========================================================================
# Canlı servis girişi: saf işlev (dosya yok, ağ yok, istisna yok)
# ==========================================================================
def _s(v, default=""):
    if v is None:
        return default
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return fmt_num(v)
    return default


def _opt(v):
    s_ = _s(v, "").strip()
    return s_ or None


def _num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v if v == v else None
    if isinstance(v, str):
        try:
            f = float(v.replace(",", "."))
            return int(f) if f.is_integer() else f
        except ValueError:
            return None
    return None


def _list(v):
    return [x for x in v if x is not None] if isinstance(v, (list, tuple)) else []


def _temiz_satir(r):
    if not isinstance(r, dict):
        return None
    out = dict(r)
    for k in ("handle", "etiket", "url"):
        out[k] = _s(r.get(k), "")
    for k in ("alt_etiket", "marka", "sku", "barcode", "caseUnit", "image"):
        out[k] = _opt(r.get(k))
    out["id"] = _s(r.get("id"), "") or str(id(r))
    for k in ("packSize", "caseSize"):
        out[k] = _num(r.get(k))
    t = r.get("teknik")
    out["teknik"] = {_s(k): _s(v) for k, v in t.items() if _s(k)} if isinstance(t, dict) else {}
    out["eksen"] = [_s(x) for x in _list(r.get("eksen"))]
    if out["url"] and not re.match(r"https?://", out["url"]):
        out["url"] = SITE + "/" + out["url"].lstrip("/")
    if not out["url"]:
        out["url"] = SITE + ("/products/" + out["handle"] if out["handle"] else "/")
    return out


def _temiz_eksen(v):
    out = []
    for a in _list(v):
        if isinstance(a, dict):
            out.append({"ad": _s(a.get("ad")), "degerler": [_s(x) for x in _list(a.get("degerler"))]})
    return out


def _temiz_aile(f, seen):
    if not isinstance(f, dict):
        return None
    out = dict(f)
    for k in ("baslik", "marka"):
        out[k] = _s(f.get(k))
    for k in ("sablon", "aile_turu", "gorsel_kurali", "gorsel", "aciklama"):
        out[k] = _opt(f.get(k))
    fid = _s(f.get("id")) or slug(out["baslik"]) or "aile"
    base, k = fid, 2
    while fid in seen:
        fid = base + "-" + str(k)
        k += 1
    seen.add(fid)
    out["id"] = fid
    out["ozellikler"] = [{"etiket": _s(p.get("etiket")), "deger": _s(p.get("deger"))} for p in _list(f.get("ozellikler")) if isinstance(p, dict)]
    out["tablo_sutunlari"] = [_s(x) for x in _list(f.get("tablo_sutunlari")) if _s(x)]
    out["eksenler"] = _temiz_eksen(f.get("eksenler"))
    out["satirlar"] = [x for x in (_temiz_satir(r) for r in _list(f.get("satirlar"))) if x]
    subs = []
    for sg in _list(f.get("alt_gruplar")):
        if isinstance(sg, dict):
            subs.append(dict(sg, baslik=_s(sg.get("baslik")), gorsel=_opt(sg.get("gorsel")), eksenler=_temiz_eksen(sg.get("eksenler")),
                             satirlar=[x for x in (_temiz_satir(r) for r in _list(sg.get("satirlar"))) if x]))
    out["alt_gruplar"] = subs
    return out


def temiz_yapi(yapi):
    """Yapının savunmacı kopyası: eksik/yanlış türlü alanlar boş değerlere çevrilir; hiçbir ürün atılmaz.
    Her bölüme (türe) tekil bir `no` (URL anahtarı) ve geçerli bir `bant` verilir; bölümler bant sırasına dizilir
    (bant içinde yapıdaki sıra korunur)."""
    secs = []
    seen_no, seen_fam = set(), set()
    src = yapi.get("bolumler") if isinstance(yapi, dict) else None
    for i, sec in enumerate(_list(src)):
        if not isinstance(sec, dict):
            continue
        ad = _s(sec.get("ad")).strip()
        tur = _s(sec.get("tur")).strip() if "tur" in sec else ad
        no = re.sub(r"[^a-z0-9-]+", "-", _s(sec.get("no")).strip().lower()).strip("-") or BT.tur_slug(tur or ad) or "bolum-%d" % (i + 1)
        base, k = no, 2
        while no in seen_no:
            no = base + "-" + str(k)
            k += 1
        seen_no.add(no)
        b = sec.get("bant") if isinstance(sec.get("bant"), dict) else None
        bant = dict(BT.BANT[b["no"]]) if (b and b.get("no") in BT.BANT) else BT.bant(tur)
        groups = []
        for g in _list(sec.get("gruplar")):
            if not isinstance(g, dict):
                continue
            leaves = []
            for l in _list(g.get("yapraklar")):
                if not isinstance(l, dict):
                    continue
                fams = [x for x in (_temiz_aile(f, seen_fam) for f in _list(l.get("aileler"))) if x]
                leaves.append(dict(l, ad=_s(l.get("ad")) or _s(g.get("ad")) or "Markasız", aileler=fams))
            groups.append(dict(g, ad=_s(g.get("ad")) or "Markasız", yapraklar=leaves))
        secs.append(dict(sec, no=no, ad=ad or (BT.BOS_TUR_AD if not tur else tur), tur=tur, bant=bant, renk=bant["renk"],
                         gruplar=groups))
    secs.sort(key=lambda x: x["bant"]["no"])
    return {"meta": yapi.get("meta") if isinstance(yapi, dict) else {}, "bolumler": secs}


def temiz_urunler(urunler):
    out = []
    for p in _list(urunler):
        if not isinstance(p, dict):
            continue
        q = dict(p)
        q["handle"] = _s(p.get("handle"))
        q["title"] = _s(p.get("title"))
        q["url"] = _s(p.get("url"))
        q["image"] = _opt(p.get("image"))
        q["images"] = [u for u in (_s(x) for x in _list(p.get("images"))) if u]
        q["bullets"] = [b for b in (_s(x) for x in _list(p.get("bullets"))) if b]
        q["description"] = _s(p.get("description"))
        q["rows"] = [r for r in _list(p.get("rows")) if isinstance(r, dict)]
        out.append(q)
    return out


def _dizin(band_info, starts, renk):
    """Görüntüleyicinin içindekiler çekmecesi: türler (bölümler) ve markaları (gruplar); bantlar ayrıca."""
    ends = starts.get("_son", {})
    out, bantlar = [], []
    for bi in band_info:
        a = bi["opener"]["no"]
        turler = []
        for sec in bi["secs"]:
            tp = starts.get(("t", sec["no"]), a)
            gs = [{"ad": g["ad"], "sayfa": starts.get(("m", sec["no"], g["ad"]), tp), "yapraklar": []} for g in sec.get("gruplar") or []]
            out.append({"no": sec["no"], "ad": sec["ad"], "sayfa": tp, "son": ends.get(("t", sec["no"]), tp),
                        "renk": renk.get(sec["no"], bi["bant"]["renk"]), "bant": bi["no"], "gruplar": gs})
            turler.append(sec["no"])
        bantlar.append({"no": bi["no"], "etiket": bi["bant"]["etiket"], "harfler": bi["bant"]["harfler"], "renk": bi["bant"]["renk"],
                        "sayfa": a, "son": ends.get(("bant", bi["no"]), a), "turler": turler})
    return out, bantlar


def _kitap(yapi, urunler, plain, fiyat=False, urun_kimlikleri=None):
    with uretim_baglami(fiyat):
        return _kitap_ic(yapi, urunler, plain, urun_kimlikleri)


def _kitap_ic(yapi, urunler, plain, urun_kimlikleri=None):
    y = temiz_yapi(yapi)
    ctx = Ctx(y, temiz_urunler(urunler), urun_kimlikleri=urun_kimlikleri)
    pages, band_info, starts, fams = paginate(ctx, plain=plain)
    renk = bolum_renkleri(y["bolumler"])
    # QR'ı görüntüleyici çizer (site/kitap.js > qrCiz, baskıda da): sunucuda çizilmiş 192 QR'ın SVG'si sıkıştırılmış kitabın
    # yarısına yakınıydı (6 Aralık 2026 ölçümü: 552 KB'ın 262 KB'ı). Hesaplanan matris kısa bir bit dizisi olarak gider (data-qrm)
    R_ = Cizim(Images(ctx))
    html_ = "".join(render_pages(pages, band_info, starts, ctx, R_, fams))
    aileler = {}
    for p in pages:
        for b in acik_bloklar(p.get("blocks")):
            f = b.get("fam")
            if f is not None and b.get("type") not in ("tur", "leaf") and f.aile_id not in aileler:
                aileler[f.aile_id] = p["no"]
    dizin, bantlar = _dizin(band_info, starts, renk)
    ozel = {}
    for p in pages:
        if p["kind"] in ("toc", "how", "index", "order") and p["kind"] not in ozel:
            ozel[{"toc": "icindekiler", "how": "nasil", "index": "markalar", "order": "siparis"}[p["kind"]]] = p["no"]
    return {"html": html_, "css": font_css(CANLI_FONT) + css(), "sayfa_sayisi": len(pages), "dizin": dizin, "bantlar": bantlar,
            "ozel": ozel, "aileler": aileler, "sayfa_boyu": [PAGE_W, PAGE_H], "iletisim": dict(ilt()), "yer_tutucu": R_.yer_tutucu}


def kitap_uret(yapi, urunler, *, fiyat=False, urun_kimlikleri=None):
    """Sayfa çevirmeli görünümün bütün A4 sayfaları. Saf işlev: dosya yazmaz, ağ kullanmaz, istisna fırlatmaz.
    döner: {"html", "css", "sayfa_sayisi", "dizin", "bantlar", "ozel", "aileler", "sayfa_boyu", "iletisim", "yer_tutucu", "yedek_cizim"}
    yedek_cizim: {"toplam": N, "tur": {tür: n}, "ornek": [ilk 10: {tür, kimlik, istisna türü}]}: bu üretimde sessizce yedeğe dönülen
    çizimler (blok, sayfa, aile, bant …; bkz. yedek_say). Gerçek veriyle 0 olmalı.
    fiyat=True: fiyatlı düzen (bkz. fiyatli: boş fiyat sütunu ve fiyat yeri, matris yok); fiyat içermez. Baskı / PDF herkese açık
    düzeni kullanır (fiyat=False). urun_kimlikleri: Shopify ürün kimlikleri (eşitleme kaydı); data-v'nin ürün kimliği taşımaması için."""
    with yedek_sayaci() as kayit:
        r = _kitap_dene(yapi, urunler, fiyat, urun_kimlikleri)
    r["yedek_cizim"] = yedek_ozeti(kayit)
    if fiyat:
        r["fiyat"] = 1          # fiyatlı düzen (fiyat yeri var, fiyat yok)
    return r


def _kitap_dene(yapi, urunler, fiyat=False, urun_kimlikleri=None):
    for plain in (False, True):
        try:
            return _kitap(yapi, urunler, plain, fiyat, urun_kimlikleri)
        except Exception as ex:
            yedek_say("kitap", "plain" if plain else "tam", ex)
    # son çare: kapak ve sipariş sayfası
    try:
        return _kitap({"bolumler": []}, [], True, fiyat)
    except Exception as ex:
        yedek_say("kitap", "bos", ex)
        return {"html": "", "css": "", "sayfa_sayisi": 0, "dizin": [], "bantlar": [], "ozel": {}, "aileler": {}, "iletisim": iletisim()}
