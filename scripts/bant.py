"""Harf bantları (başparmak dizini) ve Türkçe sıralama. yapi_kur, katalog_uret ve web_uret ortak kullanır.

Katalog Shopify ürün türüne (productType) göre bölümlenir; türler baş harflerine göre sabit renkli 7 banda
ayrılır, türü boş ürünler 8. banttadır. Bant sınırları ve renkleri sabittir (ürünler değiştikçe kaymaz);
4 Aralık 2026'daki satır dağılımına göre her bant kataloğun yaklaşık %10–20'si olacak biçimde seçildi.
Ağ ve dosya kullanmaz; hiçbir girdide istisna fırlatmaz.
"""
import re
import unicodedata

# (no, etiket, harfler, renk)
BANTLAR = [
    (1, "A–B", "AB", "#2F5BD3"),
    (2, "C–J", "CÇDEFGĞHIİJ", "#7357C9"),
    (3, "K", "K", "#E0782F"),
    (4, "L–P", "LMNOÖP", "#2E8B57"),
    (5, "R–S", "RS", "#1597A8"),
    (6, "Ş", "Ş", "#C2334D"),
    (7, "T–Z", "TUÜVYZ", "#D0368A"),      # ve listede olmayan her baş karakter (rakam, Q, W, X, simge…)
    (8, "Türü girilmemiş", "", "#3F4A59"),
]
BANT = {b[0]: {"no": b[0], "etiket": b[1], "harfler": b[2], "renk": b[3]} for b in BANTLAR}
BOS_TUR_AD = "Türü girilmemiş ürünler"
BOS_TUR_NO = "turu-girilmemis"
_HARF = {c: b[0] for b in BANTLAR for c in b[2]}

ALFABE = "abcçdefgğhıijklmnoöpqrsştuüvwxyz"


def tr_kucuk(s):
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def tr_buyuk(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def katla(s):
    """Türkçe harfleri ve aksanları düz ASCII'ye indirir (ı→i, ş→s …), küçük harf."""
    s = tr_kucuk(s).translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def tr_sira(s):
    """Türkçe alfabe sırası, büyük/küçük harf duyarsız (Ç C'den, Ğ G'den, İ I'dan, Ö O'dan, Ş S'den, Ü U'dan sonra).
    Boşluk ve noktalama harflerden önce gelir ("Bar Sos" < "Bardak"); rakamlar harflerden önce."""
    out = []
    for c in tr_kucuk(s if isinstance(s, str) else ""):
        if c in ALFABE:
            out.append((2, ALFABE.index(c)))
        elif c.isdigit():
            out.append((1, ord(c)))
        elif c.isspace() or not c.isalnum():
            out.append((0, 0))
        else:
            k = katla(c)
            out.append((2, ALFABE.index(k[0])) if k and k[0] in ALFABE else (3, ord(c)))
    return tuple(out)


def bant_no(tur):
    """Tür adı -> bant no (1–8). Boş tür 8; harf tablosunda olmayan baş karakter 7 (T–Z ve diğerleri)."""
    t = (tur if isinstance(tur, str) else "").strip()
    if not t:
        return 8
    c = tr_buyuk(t[0])[:1]
    if c in _HARF:
        return _HARF[c]
    k = unicodedata.normalize("NFKD", c)
    k = "".join(x for x in k if not unicodedata.combining(x)).upper()[:1]
    return _HARF.get(k, 7)


def bant(tur):
    return dict(BANT[bant_no(tur)])


def tur_slug(tur):
    """Tür adının kalıcı URL anahtarı (yalnız a-z, 0-9, -). Boş tür -> 'turu-girilmemis'."""
    t = (tur if isinstance(tur, str) else "").strip()
    if not t:
        return BOS_TUR_NO
    s = re.sub(r"[^a-z0-9]+", "-", katla(t)).strip("-")[:60].strip("-")
    if not s:   # yalnız simgeden oluşan tür adı: kod noktalarından kararlı bir anahtar
        s = "tur-" + "-".join("%x" % ord(c) for c in t[:8])
    return s
