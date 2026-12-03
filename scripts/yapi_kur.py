"""Katalog yapısını kurar: her ürünü tek bir menü yaprağına yerleştirir, yapraklardaki ürünleri
sayfada tek blok olacak "ailelere" toplar ve bir rapor yazar.

Canlı kullanım (canli/derle.py):
  from yapi_kur import yapi_kur
  yapi = yapi_kur(urunler, menu_metni=None)   # dosya yazmaz, istisna fırlatmaz
  -> {meta, bolumler:[{no, ad, gruplar:[{ad, yapraklar:[{ad, koleksiyon, aileler:[...]}]}]}]}

Kurallar:
  - Hiçbir ürün dışlanmaz. Varyantı/satırı olmayan ürün bir satırla, başlığı boş ürün handle'ından türetilen adla yer alır.
  - Koleksiyon üyeliği her ürünün kendi `collections` alanından gelir ({handle,title} ya da başlık listesi).
  - veri/kaynak/tur_esleme.json yalnızca yerleşim ipucudur; boş ya da eksik olsa da yapı kurulur.
    Menüde olmayan yaprağa işaret eden kurallar yok sayılır (meta.uyarilar).
  - Kuralı ve koleksiyonu olmayan ürün: aynı türdeki ürünlerin en çok bulunduğu yaprak -> aynı markanınki ->
    başlığına en çok benzeyen bölümde "Diğer ürünler" yaprağı -> son bölüm "Diğer".
  - Veri yüzünden derleme durmaz: bir yaprak ya da ürün işlenemezse basit bir aileyle yerleşir ve olay
    meta.uyarilar'a (handle + neden) yazılır. Değişmezler (ürün girdi = yerleşen, satır girdi = çıktı) meta.kontrol'de.
  - Aynı girdi her çalıştırmada aynı çıktıyı verir (ürünler handle'a göre sıralanarak işlenir).

Komut satırı (veri/katalog.json -> veri/katalog_yapi.json + veri/yapi_raporu.md):
  python3 -I scripts/yapi_kur.py            (yazar)
  python3 -I scripts/yapi_kur.py --ornek    (yazar ve örnek aileleri ekrana basar)
Okunan ayar dosyaları (bir kez): veri/kaynak/site_menu.txt, tur_esleme.json, baslik_kelimeleri.json.
Ağ kullanmaz.
"""
import copy
import json
import math
import re
import sys
import unicodedata
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERI = ROOT / "veri"
KAYNAK = VERI / "kaynak"

GIDA = "Gıda Ürünleri"
EKIPMAN = "Ekipman & Makineler"
BASKILI = "Baskılı Ürünler"
SEP = " > "

LISTE_SATIR_SAYFA = 34
VITRIN_HUCRE_SAYFA = 24
TEKNIK_AILE_SAYFA = 2
ON_ARKA_SAYFA = 6

# ----------------------------------------------------------------------------------------------
# Metin yardımcıları (Türkçe büyük/küçük harf: I/ı, İ/i)
# ----------------------------------------------------------------------------------------------
LETTERS = "a-zA-ZçğıöşüÇĞİÖŞÜâîûÂÎÛ"
ALPHABET = "0123456789abcçdefgğhıijklmnoöpqrsştuüvwxyz"


def tr_lower(s):
    return (s or "").replace("I", "ı").replace("İ", "i").lower()


def tr_upper(s):
    return (s or "").replace("i", "İ").replace("ı", "I").upper()


def fold(s):
    s = tr_lower(s).translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def cap_first(s):
    return tr_upper(s[:1]) + s[1:] if s else s


def coll_key(s):
    """Türk alfabesine göre sıralama anahtarı."""
    out = []
    for part in re.split(r"(\d+(?:[.,]\d+)?)", tr_lower(s)):
        if not part:
            continue
        if part[0].isdigit():
            out.append((0, float(part.replace(",", ".")), ()))
        else:
            out.append((1, 0.0, tuple(ALPHABET.index(c) if c in ALPHABET else 100 + ord(c) for c in part)))
    return tuple(out)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", fold(s)).strip("-")


def word_core(w):
    return re.sub(r"^[^0-9%s]+|[^0-9%s]+$" % (LETTERS, LETTERS), "", w)


LEMMA = {
    "surubu": "surup", "sosu": "sos", "puresi": "pure", "karisimi": "karisim", "tozu": "toz",
    "bardagi": "bardak", "kapagi": "kapak", "tabagi": "tabak", "cayi": "cay", "kahvesi": "kahve",
    "kasesi": "kase", "hamuru": "hamur", "boyasi": "boya", "jeli": "jel", "konsantresi": "konsantre",
    "torbasi": "torba", "poseti": "poset", "kagidi": "kagit", "makinesi": "makine", "kazani": "kazan",
    "kabi": "kap", "bazi": "baz", "kremasi": "krema",
}


def wkey(w):
    f = fold(word_core(w))
    return LEMMA.get(f, f)


STRUCT_WORDS = {"seti", "set", "kutu", "paket", "toz", "tozu", "stand", "standi", "sos", "sosu", "surup", "surubu",
                "kapak", "kapagi", "seri", "serisi"}
STOP = {"ve", "ile", "icin"}
UNIT_WORDS = {"ml", "l", "g", "kg", "cc", "cm", "mm", "oz", "m", "mt", "gr", "lt", "x", "adet"}
UNIT_MAP = {"gram": "g", "ml": "ml", "lt": "L", "l": "L", "gr": "g", "g": "g", "kg": "kg", "cc": "cc",
            "cm": "cm", "mm": "mm", "oz": "oz", "mt": "m", "m": "m"}
UNIT_RE = re.compile(r"(\d\+?)\s?(gram|ml|lt|l|gr|g|kg|cc|cm|mm|oz|mt|m)(?![a-zA-ZçğıöşüÇĞİÖŞÜ])", re.I)
SIZE_RE = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?) (ml|L|g|kg|cc)(?![a-zA-ZçğıöşüÇĞİÖŞÜ0-9])")


def norm_units(s):
    s = re.sub(r"(\d\s?(?:cm|mm|m)\.?)\s?x\s?(\d)", r"\1 x \2", s or "", flags=re.I)
    s = re.sub(r"(\d) [X×] (\d)", r"\1 x \2", s)
    return UNIT_RE.sub(lambda m: m.group(1) + " " + UNIT_MAP[m.group(2).lower()], s or "")


def find_size(title_norm):
    """Başlıktaki son hacim/ağırlık ifadesi -> (anahtar, gösterim, (başlangıç, bitiş))."""
    ms = list(SIZE_RE.finditer(title_norm))
    if not ms:
        return None
    m = ms[-1]
    num = float(m.group(1).replace(",", "."))
    unit = m.group(2)
    factor = {"ml": ("v", 1), "cc": ("v", 1), "L": ("v", 1000), "g": ("m", 1), "kg": ("m", 1000)}[unit]
    key = (factor[0], round(num * factor[1], 3))
    return key, m.group(1) + " " + unit, m.span()


def clean_title(t):
    """Başlıktaki bozuk birleşimleri onarır (boyutun sona taşınmasından kalan 've ,' vb.)."""
    t = re.sub(r"\s+", " ", t or "").strip()
    t = t.replace("( ", "(").replace(" )", ")").replace(" ,", ",")
    m = re.match(r"^ve\s+(.+?),\s*(\d+)\s*([A-Za-z]+)\s+(\d+)\s*([A-Za-z]+)$", t)
    if m:
        t = "%s, %s ve %s %s" % (m.group(1), m.group(2), m.group(4), m.group(5))
    t = re.sub(r"\s(\d+)\s+ve,\s*(\d+)", r", \1 ve \2", t)
    t = re.sub(r"\s+ve,\s*(\d+)\s*([A-Za-z]+)\s+(\d+)\s*([A-Za-z]+)$", r", \1 ve \3 \4", t)
    t = re.sub(r"(\d+-\d+)-\s+(.+),\s*(\d+)\s*([A-Za-z]+)$", r"\1-\3 \4 \2", t)
    t = re.sub(r"^(.+?)\s+x\s+(\d+\s*[A-Za-z]+),\s*(\d+\s*CM)$", r"\1 \3 x \2", t, flags=re.I)
    t = re.sub(r"\s-\s\.,", ",", t)
    t = re.sub(r"(\d)-\s", r"\1 - ", t)
    return t.strip(" ,-–")


def tidy(s):
    """Etiket/başlık kenarlarındaki artık noktalama ve boşlukları temizler."""
    s = re.sub(r"\(\s*\)", "", s or "")
    s = re.sub(r"\s+", " ", s)
    if s.count("(") != s.count(")"):
        s = s.replace("(", "").replace(")", "")
    s = re.sub(r"\s+([,.)])", r"\1", s)
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"([-–|,])\s*([-–|,])", r"\1", s)
    s = s.strip(" ,;:-–|/+&")
    s = re.sub(r"\s+(ve|ile|için|-|–)$", "", s)
    s = re.sub(r"^(ve|ile|-|–)\s+", "", s)
    return s.strip(" ,;:-–|/")


def short_sentence(text, limit=160):
    if len(text) <= limit:
        return text
    cut = text[:limit]
    for sep in (", ", "; ", " ve "):
        i = cut.rfind(sep)
        if i > 60:
            return cut[:i].rstrip(" ,;") + "…"
    return cut[: cut.rfind(" ")].rstrip(" ,;") + "…"


# ----------------------------------------------------------------------------------------------
# Menü
# ----------------------------------------------------------------------------------------------
def parse_menu(path):
    return parse_menu_metni(Path(path).read_text(encoding="utf-8"))


def parse_menu_metni(text):
    """Girintili menü metni (2 boşluk = 1 düzey, "Ad |koleksiyon-handle") -> {üst: {orta: {eklenen, yapraklar}}}.
    Bozuk girinti ya da eksik üst düzey hata vermez: en yakın uygun düzeye bağlanır."""
    tops = OrderedDict()
    top = mid = None
    for raw in (text or "").splitlines():
        raw = raw.replace("\t", "  ").rstrip("\r")
        if not raw.strip():
            continue
        ind = (len(raw) - len(raw.lstrip(" "))) // 2
        s = raw.strip()
        name, coll = (s.split("|", 1) + [None])[:2] if "|" in s else (s, None)
        name = name.strip()
        coll = coll.strip() if coll else None
        if coll == "-" or coll == "":
            coll = None
        if not name:
            continue
        if ind == 0 or top is None:
            if ind == 0:
                top = tops.setdefault(name, OrderedDict())
                mid = None
                continue
            top = tops.setdefault("Diğer", OrderedDict())
        if ind == 1 or mid is None:
            if ind == 1:
                mid = top.setdefault(name, {"eklenen": False, "yapraklar": OrderedDict()})
                if "|" in s:  # alt grubu olmayan orta düğüm -> aynı adlı tek yaprak
                    mid["yapraklar"].setdefault(name, {"ad": name, "koleksiyon": coll, "eklenen": False})
                continue
            mid = top.setdefault(name, {"eklenen": False, "yapraklar": OrderedDict()})
        mid["yapraklar"].setdefault(name, {"ad": name, "koleksiyon": coll, "eklenen": False})
    return tops


# ----------------------------------------------------------------------------------------------
# Ayarlar (bir kez okunur; eksik ya da bozuk dosya yapıyı durdurmaz)
# ----------------------------------------------------------------------------------------------
AILE_VARSAYILAN = {
    "buyuk_aile_esigi": 40, "jenerik_markalar": [], "marka_takma_adlari": {}, "alt_turler": {}, "seriler": [],
    "kaplama_kelimeleri": {"liste": []},
    "marka_koleksiyonu": {"kucuk_aile_satir": 4, "en_az_aile": 3, "en_cok_satir": 45, "adlar": {}, "bolme": {}},
    "baslik_marka": {},
}
_AYAR_ONBELLEK = {}


def _json_oku(path, varsayilan):
    try:
        with open(path, encoding="utf-8") as fh:
            v = json.load(fh)
        return v if isinstance(v, type(varsayilan)) else varsayilan
    except (OSError, ValueError):
        return varsayilan


def cfg_tamamla(cfg):
    """tur_esleme.json içeriğini varsayılanlarla tamamlar; tür uymayan alanlar yok sayılır."""
    cfg = dict(cfg) if isinstance(cfg, dict) else {}
    for k, v in (("menu_duzeltmeleri", []), ("eklenen_dugumler", []), ("anahtar_kurallari", []),
                 ("turler", {}), ("baskili", {}), ("karisik_koleksiyonlar", {})):
        if not isinstance(cfg.get(k), type(v)):
            cfg[k] = copy.deepcopy(v)
    if not isinstance(cfg["baskili"].get("anahtarlar"), list):
        cfg["baskili"] = dict(cfg["baskili"], anahtarlar=[])
    a = dict(cfg.get("aile")) if isinstance(cfg.get("aile"), dict) else {}
    for k, v in AILE_VARSAYILAN.items():
        if not isinstance(a.get(k), type(v)):
            a[k] = copy.deepcopy(v)
    mk = dict(AILE_VARSAYILAN["marka_koleksiyonu"])
    mk.update({k: v for k, v in a["marka_koleksiyonu"].items() if isinstance(v, type(mk.get(k, v)))})
    a["marka_koleksiyonu"] = mk
    if not isinstance(a["kaplama_kelimeleri"].get("liste"), list):
        a["kaplama_kelimeleri"] = {"liste": []}
    cfg["aile"] = a
    return cfg


def ayarlar():
    """(tur_esleme, baslik_kelimeleri, menü metni) — süreç içinde bir kez okunur."""
    if not _AYAR_ONBELLEK:
        words = _json_oku(KAYNAK / "baslik_kelimeleri.json", {})
        try:
            menu = (KAYNAK / "site_menu.txt").read_text(encoding="utf-8")
        except OSError:
            menu = ""
        _AYAR_ONBELLEK.update(cfg=_json_oku(KAYNAK / "tur_esleme.json", {}), words=words, menu=menu)
    return _AYAR_ONBELLEK["cfg"], _AYAR_ONBELLEK["words"], _AYAR_ONBELLEK["menu"]


# ----------------------------------------------------------------------------------------------
# Yerleşim
# ----------------------------------------------------------------------------------------------
def contains_any(text_f, keys):
    return next((k for k in keys if fold(k) in text_f), None)


def _koleksiyonlar(p):
    """Ürünün koleksiyonları -> [(handle, başlık)]. {handle,title} ya da yalnız başlık kabul edilir."""
    out = []
    for c in p.get("collections") or []:
        if isinstance(c, dict):
            h = c.get("handle") or slug(c.get("title") or "")
            t = c.get("title") or h
        elif isinstance(c, str):
            h, t = slug(c), c
        else:
            continue
        if h and h not in [x[0] for x in out]:
            out.append((str(h), str(t)))
    return out


DIGER_YAPRAK = "Diğer ürünler"
DIGER_BOLUM = "Diğer"


class Placer:
    """Ürün -> menü yaprağı. tur_esleme.json kuralları yalnız ipucudur; hiçbir kural ürünü dışarıda bırakamaz."""

    def __init__(self, cfg, tree, products, uyarilar):
        self.cfg = cfg
        self.tree = tree
        self.uyarilar = uyarilar
        self.reindex()
        self.prod_colls = defaultdict(list)
        self.coll_size = Counter()
        for p in products:
            for h, _ in _koleksiyonlar(p):
                self.prod_colls[p["handle"]].append(h)
                self.coll_size[h] += 1
        self.check_paths()

    def reindex(self):
        tree = self.tree
        self.leaf_paths = []
        for t, mids in tree.items():
            for m, md in mids.items():
                for l in md["yapraklar"]:
                    self.leaf_paths.append(SEP.join([t, m, l]))
        self.order = {p: i for i, p in enumerate(self.leaf_paths)}
        self.coll_leaves = defaultdict(list)
        for p in self.leaf_paths:
            t, m, l = p.split(SEP)
            c = tree[t][m]["yapraklar"][l].get("koleksiyon")
            if c:
                self.coll_leaves[c].append(p)

    def check_paths(self):
        """Menüde olmayan yaprağa işaret eden kurallar atılır (hata değil, uyarı)."""
        cfg = self.cfg
        ok = lambda r: isinstance(r, dict) and r.get("yaprak") in self.order and isinstance(r.get("baslik_iceren", []), list)
        bad = set()
        for key in ("anahtar_kurallari",):
            bad |= {str(r.get("yaprak")) for r in cfg[key] if isinstance(r, dict) and not ok(r)}
            cfg[key] = [r for r in cfg[key] if ok(r)]
        bk = cfg["baskili"].get("anahtarlar") or []
        bad |= {str(r.get("yaprak")) for r in bk if isinstance(r, dict) and not ok(r)}
        cfg["baskili"] = dict(cfg["baskili"], anahtarlar=[r for r in bk if ok(r)])
        turler = {}
        for t, r in cfg["turler"].items():
            if isinstance(r, dict) and r.get("yaprak") in self.order:
                turler[t] = r
            elif isinstance(r, dict):
                bad.add(str(r.get("yaprak")))
                if r.get("cogul"):  # çoğul adı aile başlıklarında yine kullanılır
                    turler[t] = {"cogul": r["cogul"]}
        cfg["turler"] = turler
        for b in sorted(bad):
            self.uyarilar.append(OrderedDict([("handle", None), ("neden", "tur_esleme.json: menüde olmayan yaprak yok sayıldı: %s" % b)]))

    def candidates(self, handle):
        out = []
        for c in self.prod_colls.get(handle, []):
            for p in self.coll_leaves.get(c, []):
                out.append((p, c))
        seen, res = set(), []
        for p, c in sorted(out, key=lambda x: (self.coll_size.get(x[1], 0), self.order[x[0]], x[1])):
            if p not in seen:
                seen.add(p)
                res.append((p, c))
        return res  # en dar koleksiyon önce, eşitlikte menü sırası

    def place(self, p):
        """-> (yol, kural, şüphe) ya da kural ve koleksiyon yoksa None (ikinci geçişte yerleşir)."""
        cfg = self.cfg
        h, typ = p["handle"], p["type"]
        title_f = fold(p["title"])
        cand_paths = [c[0] for c in self.candidates(h)]
        tags = " ".join(p["tags"] or [])
        if "baskili" in fold(p["title"] + " " + typ + " " + tags):
            b = [c for c in cand_paths if c.startswith(BASKILI + SEP)]
            if b:
                return b[0], "2 baskılı (koleksiyon) → " + b[0].split(SEP)[-1], None
            for r in cfg["baskili"]["anahtarlar"]:
                k = contains_any(title_f, r.get("baslik_iceren") or [])
                if k:
                    return r["yaprak"], "2 baskılı (anahtar) → " + r["yaprak"].split(SEP)[-1], r.get("suphe")
        for i, r in enumerate(cfg["anahtar_kurallari"]):
            if r.get("tur") is not None and typ not in r["tur"]:
                continue
            k = contains_any(title_f, r.get("baslik_iceren") or [])
            if k:
                return r["yaprak"], "3 anahtar #%02d: %s + %s → %s" % (
                    i + 1, "/".join(t or "(boş)" for t in (r.get("tur") or ["*"])),
                    "/".join("'%s'" % x for x in r["baslik_iceren"]), r["yaprak"].split(SEP)[-1]), r.get("suphe")
        rule = cfg["turler"].get(typ)
        if rule and rule.get("yaprak") and rule.get("zorla"):
            return rule["yaprak"], "4 tür (zorla): %s" % typ, rule.get("suphe")
        if rule and rule.get("yaprak"):
            top = rule["yaprak"].split(SEP)[0]
            same = [c for c in cand_paths if c.startswith(top + SEP)]
            if rule["yaprak"] in same:
                return rule["yaprak"], "5 koleksiyon: türün yaprağı", None
            if same:
                return same[0], "5 koleksiyon: en dar (türün ana grubunda)", None
            return rule["yaprak"], "6 tür (varsayılan): %s" % typ, rule.get("suphe")
        if cand_paths:
            return cand_paths[0], "7 koleksiyon: kuralsız, en dar", "Türün kuralı yok; en dar koleksiyon seçildi."
        return None

    def place_rest(self, p, placed_by_type, placed_by_brand, generic_brands):
        """İkinci geçiş: kuralı ve koleksiyonu olmayan ürün."""
        typ, brand = p["type"], p["brand"]
        if typ and placed_by_type.get(typ):
            path = sorted(placed_by_type[typ].items(), key=lambda kv: (-kv[1], self.order.get(kv[0], 1e9)))[0][0]
            return path, "8 tür çoğunluğu: %s" % typ, "Türün kuralı ve koleksiyonu yok; aynı türdeki ürünlerin çoğunun yaprağı."
        if brand and brand not in generic_brands and placed_by_brand.get(brand):
            path = sorted(placed_by_brand[brand].items(), key=lambda kv: (-kv[1], self.order.get(kv[0], 1e9)))[0][0]
            return path, "9 marka çoğunluğu: %s" % brand, "Türü tanınmıyor; aynı markanın ürünlerinin çoğunun yaprağı."
        return self.other_leaf(p), "10 diğer ürünler", "Hiçbir kural, koleksiyon, tür ya da marka ipucu yok."

    def other_leaf(self, p):
        """Başlık/tür/etiket kelimelerine en çok benzeyen bölümün en benzer grubunda "Diğer ürünler" yaprağı;
        hiç benzerlik yoksa son bölüm "Diğer"."""
        words = set()
        for w in (p["title"] + " " + p["type"] + " " + " ".join(p["tags"] or [])).split():
            f = fold(word_core(w))
            if len(f) >= 4 and not re.search(r"\d", f):
                words.add(f[:5])
        best, best_score = None, 0
        for t, mids in self.tree.items():
            if t == DIGER_BOLUM:
                continue
            for m, md in mids.items():
                names = [t, m] + list(md["yapraklar"])
                stems = {fold(word_core(w))[:5] for n in names for w in n.split() if len(fold(word_core(w))) >= 4}
                score = len(words & stems)
                if score > best_score:
                    best, best_score = (t, m), score
        if best is None:
            t, m = DIGER_BOLUM, DIGER_BOLUM
            self.tree.setdefault(t, OrderedDict()).setdefault(m, {"eklenen": True, "yapraklar": OrderedDict()})
        else:
            t, m = best
        ys = self.tree[t][m]["yapraklar"]
        if DIGER_YAPRAK not in ys:
            ys[DIGER_YAPRAK] = {"ad": DIGER_YAPRAK, "koleksiyon": None, "eklenen": True}
            self.reindex()
        return SEP.join([t, m, DIGER_YAPRAK])


# ----------------------------------------------------------------------------------------------
# Teknik tablo eşleme
# ----------------------------------------------------------------------------------------------
CANON = {}


def canon_label(label):
    key = re.sub(r"[^a-z0-9]", "", fold(label))
    if key not in CANON:
        lab = re.sub(r"^max\.?\s*", "maks. ", tr_lower(label.strip()))
        CANON[key] = cap_first(lab)
    return CANON[key]


SPEC_UNITS = {"mm": "mm", "cm": "cm", "m": "m", "gr": "g", "g": "g", "kg": "kg", "ml": "ml", "lt": "L", "l": "L",
              "kw": "kW", "w": "W", "v": "V", "a": "A", "cc": "cc"}
SPEC_UNIT_RE = re.compile(r"(\d)\s*(mm|cm|kg|gr|ml|lt|kw|cc|m|g|l|w|v|a)(?![a-zA-ZçğıöşüÇĞİÖŞÜ])", re.I)


def norm_spec_value(v):
    """Teknik değer biçimi: birim ayrık ve standart, ölçü ayırıcı ×, ilk harf büyük (anlam değişmez)."""
    v = re.sub(r"\s+", " ", (v or "").strip())
    v = re.sub(r"(\d)\s*[xX×]\s*(?=[\dØ])", r"\1 × ", v)
    v = SPEC_UNIT_RE.sub(lambda m: m.group(1) + " " + SPEC_UNITS[m.group(2).lower()], v)
    return cap_first(v) if v[:1].isalpha() else v


def norm_spec_values(values):
    """Bir sütun: önce tek tek biçimle; birimli değerlerin hepsi aynı birimdeyse çıplak sayılara da o birim eklenir."""
    vals = [norm_spec_value(v) for v in values]
    units = set()
    bare = []
    for i, v in enumerate(vals):
        if not v:
            continue
        m = re.fullmatch(r"[\d.,]+ ([A-Za-z]+)", v)
        if m:
            units.add(m.group(1))
        elif re.fullmatch(r"[\d.,]+", v):
            bare.append(i)
        else:
            units.add(None)
    if bare and len(units) == 1 and None not in units:
        u = units.pop()
        for i in bare:
            vals[i] = vals[i] + " " + u
    return vals


def nk(s):
    s = fold(norm_units(s)).replace("×", "x")
    return re.sub(r"[\s.]", "", s)


def nums(s):
    return re.findall(r"\d+(?:[.,]\d+)?", s or "")


def match_columns(rows, cols):
    ncols = [nk(c) for c in cols]
    out = {}
    for r in rows:
        t = r["traits"] or ""
        parts = [t] + [x for x in t.split(" · ") if x]
        npart = [nk(x) for x in parts]
        cand = [i for i, c in enumerate(ncols) if c and c == npart[0]]
        if not cand:
            cand = [i for i, c in enumerate(ncols) if c and c in npart[1:]]
        if not cand and npart[0]:
            cand = [i for i, c in enumerate(ncols)
                    if c and re.search(r"(?<![0-9])" + re.escape(c), npart[0])]
        if not cand and npart[0]:
            cand = [i for i, c in enumerate(ncols) if c and npart[0] in c]
        if not cand and nums(parts[0]):
            cand = [i for i, c in enumerate(cols) if nums(c) and nums(c) == nums(parts[0])]
        if not cand and nums(t):  # "11,5 × 20 cm" ~ "11,5 × 20 + 8 cm": sütunun sayıları satırda sırayla geçiyor
            tn = nums(t)

            def subseq(a, b):
                it = iter(b)
                return all(x in it for x in a)
            sub = [i for i, c in enumerate(cols) if nums(c) and subseq(nums(c), tn)]
            best = max((len(nums(cols[i])) for i in sub), default=0)
            sub = [i for i in sub if len(nums(cols[i])) == best]
            if len(sub) == 1:
                cand = sub
        sku = nk(r.get("sku") or "")
        if not cand and sku:  # Anka: sütun başlığı model/stok kodu
            cand = [i for i, c in enumerate(ncols) if c and (c == sku or sku.startswith(c))]
        if not cand and len(cols) == 1:
            cand = [0]
        if cand:
            out[r["id"]] = max(cand, key=lambda i: (len(ncols[i]), -i))
    return out


def product_specs(p, stats):
    """-> (satır id -> {etiket: değer}, ürün düzeyi ortak bilgiler)."""
    s = p.get("specs")
    if not s or not s.get("rows"):
        return {}, {}
    rows = p["rows"]
    teknik, facts = {}, {}
    cols = s.get("columns") or []
    if cols:
        assign = match_columns(rows, cols)
        if not assign and len(cols) == len(rows) > 1:  # hiçbir ipucu yok, sayılar eşit: sırayla eşle
            assign = {r["id"]: i for i, r in enumerate(rows)}
            stats["sira_ile"] += len(rows)
        used = set(assign.values())
        for r in rows:
            idx = assign.get(r["id"])
            if idx is None:
                stats["satir_eslesmedi"] += 1
                continue
            d = OrderedDict()
            for sr in s["rows"]:
                vals = norm_spec_values(sr["values"])
                v = vals[idx] if idx < len(vals) else ""
                if v:
                    d[canon_label(sr["label"])] = v
            teknik[r["id"]] = d
        for i, c in enumerate(cols):
            if i not in used:
                stats["sutun_eslesmedi"] += 1
                stats["sutun_ornek"].append("%s: '%s'" % (p["handle"], c))
    else:
        srows = s["rows"]
        if fold(srows[0]["label"]) == "urun":
            head = canon_label(srows[0]["values"][0] if srows[0]["values"] else "Açıklama")
            for r in rows:
                tf = fold(r["traits"] or "")
                best = None
                for sr in srows[1:]:
                    lf = fold(sr["label"])
                    if lf and tf.startswith(lf) and (best is None or len(lf) > len(fold(best["label"]))):
                        best = sr
                if best and best["values"]:
                    teknik[r["id"]] = OrderedDict([(head, norm_spec_value(best["values"][0]))])
                else:
                    stats["satir_eslesmedi"] += 1
        else:
            for sr in srows:
                if sr["values"] and sr["values"][0].strip():
                    facts[canon_label(sr["label"])] = norm_spec_value(sr["values"][0])
            if len(rows) == 1:
                teknik[rows[0]["id"]] = OrderedDict(facts)
    return teknik, facts


TR_ROOTS = {"kapağı": ("kapak", True), "bardağı": ("bardak", True), "tabağı": ("tabak", True), "kabı": ("kap", True),
            "kasesi": ("kase", True), "çayı": ("çay", True), "şurubu": ("şurup", True), "sosu": ("sos", True),
            "torbası": ("torba", True), "poşeti": ("poşet", True), "kağıdı": ("kağıt", True),
            "makinesi": ("makine", True), "kazanı": ("kazan", True), "karışımı": ("karışım", True),
            "kahvesi": ("kahve", True), "püresi": ("püre", True), "tozu": ("toz", True), "standı": ("stand", True),
            "dispenseri": ("dispenser", True), "aparatı": ("aparat", True), "kılıfı": ("kılıf", True), "naylonu": ("naylon", True), "folyosu": ("folyo", True)}
PROPER = {"turk", "turkiye", "rize", "karadeniz", "antep", "maras", "dubai", "madagaskar", "bodrum", "cin",
          "japon", "avrupa", "irlanda", "kuba", "roma", "osmanli", "ege", "akdeniz"}
DISCOURSE = ("cesitleri", "ambalaj bilgisi", "bu anlamda", "bu nedenle", "bu sayede", "ayrica", "bunun yani sira",
             "ancak", "ozellikle bu", "bu urun", "bu urunu", "bu urunumuz")
MACHINE_TYPES = {"Çay Kazanı", "Semaver", "Türk Kahvesi Makinesi", "Salep Makinesi", "Bulaşık Makinesi",
                 "Davlumbaz", "Kahve Tezgahı"}
ACCESSORY_TYPES = {"Demlik", "Damlalık", "Çay Sunum", "Buz Kovası", "Pompa", "Diğer Ürünler", "Bar Standı",
                   "Şurup Standı", "Sos Standı", "Tepsi", "Bardak Standı"}
SPEC_MACHINE_TYPES = MACHINE_TYPES | {"Izgara", "Damlalık", "Çay Sunum"}
POWER_KEYS = {"guc", "kapasite", "sigorta", "gaztuketim", "sugirisi"}
OZ_HARIC = {"stokkodu", "koliiciadet", "koliebati", "kutuiciadet", "agirlik"}


def diff_labels(f, items):
    """Kaplama kardeşleriyle hangi teknik etiketlerde fark var."""
    out = set()
    mine = {r["etiket"]: r["teknik"] for r in f["satirlar"]}
    for _, _, o in items:
        if o is f:
            continue
        for r in o["satirlar"]:
            a = mine.get(r["etiket"], {})
            for k in set(a) | set(r["teknik"]):
                if lkey(k) != "stokkodu" and a.get(k) != r["teknik"].get(k):
                    out.add(k)
    return out or {"satır seti"}


def all_rows(f):
    """Bir ailenin bütün satırları: satirlar + alt_gruplar[].satirlar (alt grup varsa satirlar boştur)."""
    return list(f["satirlar"]) + [r for g in f.get("alt_gruplar", []) for r in g["satirlar"]]


def lite(f, sablon=None):
    return {"sablon": sablon or f["sablon"], "gorsel_kurali": f["gorsel_kurali"],
            "n": len(all_rows(f)), "alts": [len(g["satirlar"]) for g in f.get("alt_gruplar", [])]}


UNIT_FACTOR = {"ml": 1, "cc": 1, "l": 1000, "g": 1, "kg": 1000, "cm": 10, "mm": 1, "m": 1000, "oz": 29.57}
MEASURE_RE = re.compile(r"^(\d+(?:[.,]\d+)?)(?:\s*[/-]\s*\d+(?:[.,]\d+)?)?\+?\s*(?:x\s*(\d+(?:[.,]\d+)?)\s*)?(ml|cc|l|g|kg|cm|mm|m|oz)?(?![a-zçğıöşü])",
                        re.I)


SIZE_RANK = {w: i for i, w in enumerate(["mini", "kucuk", "orta", "buyuk", "battal", "jumbo"])}
SIZE_RANK.update({w: 10 + i for i, w in enumerate(["xs", "s", "m", "l", "xl", "xxl"])})


def row_key(label):
    """Ölçü etiketleri sayısal miktara göre (N x M g: toplam, sonra N), boy kelimeleri boy sırasına göre
    (Mini < Küçük < Orta < Büyük < Battal < Jumbo; XS … XXL), adlar Türkçe alfabeyle."""
    first = fold(word_core((label or "").split(" ")[0])) if label else ""
    if first in SIZE_RANK:
        return (0.5, SIZE_RANK[first], 0, coll_key(label))
    m = MEASURE_RE.match(label or "")
    if m:
        n = float(m.group(1).replace(",", "."))
        f = UNIT_FACTOR.get((m.group(3) or "").lower(), 1)
        if m.group(2):
            return (0, n * float(m.group(2).replace(",", ".")) * f, n, coll_key(label))
        return (0, n * f, 0, coll_key(label))
    return (1, 0, 0, coll_key(label or ""))


def sort_rows(rows):
    return sorted(rows, key=lambda r: row_key(r["etiket"]))


def lkey(label):
    return re.sub(r"[^a-z0-9]", "", fold(label))


# ----------------------------------------------------------------------------------------------
# Aileler
# ----------------------------------------------------------------------------------------------
def tekil_basliklar(fams):
    """Bir yaprakta aynı başlık iki kez çıkarsa sonrakilere (2), (3) … eklenir."""
    seen = set()
    for f in fams:
        t = f["baslik"] or "Ürünler"
        if t in seen:
            n = 2
            while "%s (%d)" % (t, n) in seen:
                n += 1
            t = "%s (%d)" % (t, n)
        f["baslik"] = t
        seen.add(t)
    return fams


class Builder:
    def __init__(self, cfg, products, words=None):
        a = cfg["aile"]
        self.cfg = a
        self.turler = cfg["turler"]
        self.generic_brands = set(a["jenerik_markalar"])
        self.aliases = a["marka_takma_adlari"]
        self.threshold = a["buyuk_aile_esigi"]
        self.spec_stats = {"satir_eslesmedi": 0, "sutun_eslesmedi": 0, "sutun_ornek": [], "sira_ile": 0}
        self.build_vocab(products)
        words = words if isinstance(words, dict) else {}
        self.ozel = sorted({tuple(fold(w) for w in ph.split()) for ph in words.get("ozel_adlar") or []
                            if isinstance(ph, str) and ph.split()}, key=lambda t: (-len(t), t))
        self.tanim = {fold(w) for w in words.get("tanimlayicilar") or [] if isinstance(w, str)}
        self.unclassified = Counter()
        self.kaplama = [tuple(fold(w) for w in ph.split()) for ph in a["kaplama_kelimeleri"]["liste"]
                        if isinstance(ph, str) and ph.split()]
        self.kaplama.sort(key=lambda t: -len(t))
        self.mk = a["marka_koleksiyonu"]
        self.before = defaultdict(list)   # yaprak -> bu turdan önceki aileler (sayfa simülasyonu için)
        self.log = defaultdict(list)      # birleştirme kayıtları (rapor)
        self.ids = Counter()
        self.opts = {p["handle"]: tuple(p.get("options") or []) for p in products}
        self.boilerplate = set()
        seen = defaultdict(set)
        for p in products:
            for s in re.split(r"(?<=[.!?])\s+", p.get("description") or ""):
                seen[fold(s.strip())].add(p["type"])
        self.boilerplate = {s for s, types in seen.items() if len(types) >= 3 and len(s) > 20}

    # --- kelime dağarcığı: en az 3 markada geçen kelimeler "genel" sayılır (cümle düzeni için)
    def build_vocab(self, products):
        brands_of = defaultdict(set)
        for p in products:
            for w in p["title"].split():
                f = fold(word_core(w))
                if len(f) > 1 and not re.search(r"\d", f):
                    brands_of[f].add(p["brand"])
        self.generic = {w for w, b in brands_of.items() if len(b) >= 3}
        # açıklamalarda küçük harfle geçen kelimeler sıradan kelimedir (özel ad değildir)
        for p in products:
            text = " ".join([p.get("description") or ""] + (p.get("bullets") or []))
            for m in re.finditer(r"(?<![%s])([a-zçğıöşü][a-zçğıöşü]+)" % LETTERS, text):
                self.generic.add(fold(m.group(1)))
        self.generic |= set(self.generic_manual(products))
        for w in ["ve", "ile", "için", "x", "kapağı", "kapak", "bardak", "bardağı", "tabak", "kase",
                  "kasesi", "kap", "kabı", "çay", "çayı", "şurup", "şurubu", "sos", "sosu", "poşet",
                  "demlik", "makinesi", "kazanı", "ocağı", "ızgara", "ızgarası", "kahve", "kahvesi"]:
            self.generic.add(fold(w))
        protected = set(self.generic_manual(products))
        brand_words = set()
        for p in products:
            for w in (p["brand"] or "").split():
                brand_words.add(fold(w))
        self.generic -= (brand_words - protected)

    @staticmethod
    def generic_manual(products):
        out = []
        for p in products:
            for w in (p["type"] or "").split():
                out.append(fold(word_core(w)))
        return out

    def brand_words(self, brand):
        ws = set(fold(w) for w in (brand or "").split())
        for al in self.aliases.get(brand, []):
            ws |= set(fold(w) for w in al.split())
        return ws

    def sentence_case(self, text, brand, count=True):
        """Cümle düzeni: ilk kelime, baştaki marka, kısaltmalar, rakamlı kelimeler ve
        baslik_kelimeleri.json'daki özel adlar büyük harfini korur; diğer her kelime Türkçe küçük harfe iner."""
        bw = self.brand_words(brand)
        words = text.split(" ")
        folds = [fold(word_core(w)) for w in words]
        keep = [False] * len(words)
        i = 0
        while i < len(words) and folds[i] in bw:
            keep[i] = True
            i += 1
        for ph in self.ozel:
            n = len(ph)
            for j in range(len(words) - n + 1):
                if tuple(folds[j:j + n]) == ph:
                    keep[j:j + n] = [True] * n
        out = []
        for j, w in enumerate(words):
            core = word_core(w)
            if not core or re.search(r"\d", core) or core == "L" or (core.isupper() and 2 <= len(core) <= 5):
                keep[j] = True
            if j == 0:
                out.append(cap_first(w))
            elif keep[j]:
                out.append(w)
            else:
                if count and core[:1].isupper() and folds[j] not in self.tanim:
                    self.unclassified[core] += 1
                out.append(tr_lower(w))
        return " ".join(out)

    def lower_phrase(self, text):
        """Yaprak adını cümle içinde kullanmak için: özel adlar ve kısaltmalar dışında küçük harf."""
        t = self.sentence_case("x " + text, None, count=False)
        return t[2:]

    def strip_brand(self, title, brand):
        words = title.split()
        cands = [brand] + self.aliases.get(brand, [])
        changed = True
        while changed and words:
            changed = False
            for c in cands:
                bw = [fold(x) for x in (c or "").split()]
                k = 0
                while k < len(bw) and k < len(words) and fold(words[k].rstrip(",.:")) == bw[k]:
                    k += 1
                if k and len(words) > k:
                    words = words[k:]
                    changed = True
                    break
        return " ".join(words)

    def brand_disp(self, brand):
        return None if (not brand or brand in self.generic_brands) else brand

    def plural(self, typ):
        r = self.turler.get(typ)
        return r["cogul"] if r and r.get("cogul") else tr_lower(typ or "ürünler")

    def pluralize(self, phrase):
        """'Kraft karton salata kase kapağı' -> '... kase kapakları'; 'Stick şeker' -> 'Stick şekerler'."""
        ws = phrase.split()
        if not ws:
            return None
        last = tr_lower(ws[-1])
        if re.search(r"(lar|ler|ları|leri)$", last):
            return self.sentence_case(phrase, None)
        root, poss = TR_ROOTS.get(last, (last, False))
        if last not in TR_ROOTS and len(last) > 4:
            if re.search(r"(sı|si|su|sü)$", last):
                root, poss = last[:-2], True
            elif last.endswith(("ğı", "ği", "ğu", "ğü")):
                root, poss = last[:-2] + "k", True
        vowels = [c for c in root if c in "aıoueiöü"]
        back = bool(vowels) and vowels[-1] in "aıou"
        ws[-1] = root + ("lar" if back else "ler") + (("ı" if back else "i") if poss else "")
        return self.sentence_case(" ".join(ws), None)

    @staticmethod
    def possessive(noun):
        if re.search(r"(lar|ler)$", noun):
            return noun + ("ı" if noun.endswith("lar") else "i")
        return noun

    def new_id(self, title):
        base = slug(title)[:60].strip("-") or "aile"
        self.ids[base] += 1
        return base if self.ids[base] == 1 else "%s-%d" % (base, self.ids[base])

    # --- satır nesnesi
    def row_obj(self, p, r, etiket, alt, teknik):
        return OrderedDict([
            ("handle", p["handle"]), ("id", r["id"]), ("etiket", etiket), ("alt_etiket", alt or None),
            ("marka", self.brand_disp(p["brand"])),
            ("sku", r.get("sku")), ("barcode", r.get("barcode")), ("packSize", r.get("packSize")),
            ("caseSize", r.get("caseSize")), ("caseUnit", r.get("caseUnit")),
            ("image", r.get("image") or p.get("image")), ("url", p["url"]),
            ("teknik", teknik or {}), ("diger_yerler", p["_diger"]),
        ])

    # --- açıklama
    def title_variants(self, p):
        t = p["title"]
        v = {t, p["_ct"], norm_units(p["_ct"]), self.strip_brand(t, p["brand"])}
        sz = find_size(norm_units(p["_ct"]))
        if sz:
            nt = norm_units(p["_ct"])
            v.add(tidy(nt[: sz[2][0]] + nt[sz[2][1]:]))
        return sorted((x for x in v if x), key=len, reverse=True)

    def sentences(self, p):
        d = (p.get("description") or "").strip()
        if not d:
            return []
        changed = True
        while changed:
            changed = False
            for tv in self.title_variants(p):
                if len(tv) > 6 and fold(d).startswith(fold(tv)):
                    d = d[len(tv):].lstrip(" ,;:–-")
                    changed = True
        out = []
        tf = fold(p["title"]).strip(" .")
        for s in re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ0-9\"'])", d):
            s = s.strip()
            f = fold(s)
            if len(s.split()) < 4 or f.strip(" .") == tf or s.startswith("("):
                continue
            if f.startswith(DISCOURSE) or " hakkinda " in " ".join(f.split()[:6]) + " ":
                continue
            if re.search(r"(urun secenekleri|teknik bilgiler|ozellik\s+\d|koli ici \d)", f):
                continue
            if f in self.boilerplate:
                continue
            out.append(cap_first(s))
        return out

    def own_description(self, p):
        ss = self.sentences(p)
        if not ss:
            return None
        short = [s for s in ss[:3] if len(s) <= 170]
        return short[0] if short else short_sentence(ss[0])

    def shared_description(self, members, labels):
        cnt, first = Counter(), {}
        for p, lab in zip(members, labels):
            ss = self.sentences(p)
            if not ss:
                continue
            s = ss[0]
            if lab and fold(lab) in fold(s):
                continue
            k = fold(s)
            cnt[k] += 1
            first.setdefault(k, s)
        if not cnt:
            return None
        k, n = cnt.most_common(1)[0]
        if n >= 2 and n >= 0.25 * len(members):
            return short_sentence(first[k])
        return None

    # --- özellikler ve tablo sütunları
    def facts_and_columns(self, rows, prod_facts):
        tek = [r["teknik"] for r in rows]
        has_specs = any(tek) or any(prod_facts)
        if not has_specs:
            return [], []
        shared = OrderedDict()
        labels = []
        for d in tek:
            for k in d:
                if k not in labels:
                    labels.append(k)
        for k in labels:
            vals = [d.get(k) for d in tek]
            if all(vals) and len(set(vals)) == 1 and lkey(k) not in OZ_HARIC:
                shared[k] = vals[0]
        for f in prod_facts:  # tüm üyelerde aynı olan ürün düzeyi bilgiler
            for k, v in f.items():
                if k not in shared and lkey(k) not in OZ_HARIC and all(x.get(k) == v for x in prod_facts):
                    shared[k] = v
        pri = ["materyal", "malzeme", "renk", "yuzey", "yapi", "guc", "sugirisi", "sigorta"]
        order = sorted(shared, key=lambda k: (pri.index(lkey(k)) if lkey(k) in pri else len(pri)))
        oz = [OrderedDict([("etiket", k), ("deger", shared[k])]) for k in order[:4]]
        ozk = {o["etiket"] for o in oz}
        cols = [k for k in labels if k not in ozk and lkey(k) != "stokkodu"]
        return oz, cols

    # --- aile nesnesi
    def family(self, kind, title, brand, leaf_ctx, rows, members, aciklama, prod_facts):
        oz, cols = self.facts_and_columns(rows, prod_facts)
        images = [r["image"] for r in rows if r["image"]]
        distinct = len(set(images))
        top = leaf_ctx[0]
        power = any(lkey(k) in POWER_KEYS for r in rows for k in r["teknik"])
        turler = sorted({m["type"] for m in members})
        eski = None
        if top == EKIPMAN:
            eski = "teknik"
            sablon = "teknik" if self.is_machine(rows, turler) else "liste"
        elif power:
            sablon = "teknik"
        elif kind == "kardes" and distinct >= 2 and distinct >= 0.8 * len(rows) and (top == GIDA or leaf_ctx[3]):
            sablon = "vitrin"
        elif kind == "karma" and top == GIDA and distinct >= 2:
            sablon = "vitrin"
        else:
            sablon = "liste"
        return OrderedDict([
            ("id", None), ("baslik", title), ("marka", brand), ("aile_turu", kind),
            ("sablon", sablon), ("gorsel_kurali", "satir" if distinct >= 2 else "aile"),
            ("gorsel", images[0] if images else (members[0].get("image") if members else None)),
            ("aciklama", aciklama), ("ozellikler", oz), ("tablo_sutunlari", cols),
            ("alt_gruplar", []), ("satirlar", rows),
            ("_turler", turler), ("_sablon_eski", eski or sablon),
        ])

    @staticmethod
    def is_machine(rows, turler):
        """Ekipman: teknik föy yalnız teknik tablolu ya da makine türündeki ailelere."""
        keys = {lkey(k) for r in rows for k in r["teknik"]}
        if set(turler) <= ACCESSORY_TYPES:
            return False
        if keys & POWER_KEYS or ({"ebat", "agirlik"} <= keys and set(turler) & SPEC_MACHINE_TYPES):
            return True
        if set(turler) & MACHINE_TYPES:
            return True
        return bool(set(turler) & {"Izgara"}) and bool(keys)

    # --- çok satırlı ürün: kendi ailesi
    def multi_family(self, p, leaf_ctx):
        teknik, facts = product_specs(p, self.spec_stats)
        rows = []
        for r in p["rows"]:
            lab = " · ".join(cap_first(x.strip()) for x in norm_units(r["traits"] or "").split(" · ") if x.strip())
            rows.append(self.row_obj(p, r, lab or "Standart", None, teknik.get(r["id"])))
        title = self.sentence_case(norm_units(p["_ct"]), p["brand"])
        return self.family("coklu_satir", title, self.brand_disp(p["brand"]), leaf_ctx, rows, [p],
                           self.own_description(p), [facts] if facts else [])

    # --- etiket türetme (kardeş ailesi)
    def split_bilingual(self, t):
        if " | " in t:
            a, b = t.split(" | ", 1)
            return a, b
        m = re.search(r"\(([^)]*)\)", t)
        if m and not re.search(r"[\d%]", m.group(1)):
            return t[: m.start()] + t[m.end():], m.group(1)
        return t, None

    def derive_labels(self, members, food, drop_phrases, extra_drop=()):
        parsed = []
        for p in members:
            t = norm_units(self.strip_brand(p["_ct"], p["brand"]))
            t = re.sub(r"(?<=[a-zçğıöşü])-(?=[A-ZÇĞİÖŞÜ0-9])", " - ", t)
            if food:
                sz = find_size(t)
                if sz:
                    a, b = sz[2]
                    t = t[:a] + t[b:]
            parsed.append(self.split_bilingual(tidy(t)))
        n = len(members)
        cnt = Counter()
        for main, alt in parsed:
            cnt.update(set(wkey(w) for w in (main + " " + (alt or "")).split() if wkey(w)))
        thr = max(2, math.ceil(0.75 * n))
        shared = {w for w, c in cnt.items()
                  if c >= thr and not re.search(r"\d", w) and w not in UNIT_WORDS and w not in STOP}
        allf = [fold(m + " " + (a or "")) for m, a in parsed]
        drop_phrases = [ph for ph in drop_phrases if sum(1 for t in allf if fold(ph) in t) >= 0.75 * n
                        or ph in extra_drop]
        drop_words = [fold(w) for ph in drop_phrases for w in ph.split() if len(w) >= 3]

        def keep(w, use_shared=True, use_drop=True):
            k = wkey(w)
            if not k:
                return True
            if use_shared and k in shared:
                return False
            return not (use_drop and any(fold(word_core(w)).startswith(d) for d in drop_words))

        def strip(text, use_shared=True, use_drop=True):
            ws = text.split()
            flags = [keep(w, use_shared, use_drop) for w in ws]
            for i in range(1, len(ws)):  # sayıdan sonra gelen birim kelimesi kalır: "2 Katlı 6 Bölmeli"
                if not flags[i] and re.fullmatch(r"\d+([.,]\d+)?", word_core(ws[i - 1]) or "") and flags[i - 1]:
                    flags[i] = True
            for i, w in enumerate(ws):  # "Kraft ve Beyaz": bağlacın bir yanı kalıyorsa ikisi de kalır
                if fold(w) == "ve" and 0 < i < len(ws) - 1 and (flags[i - 1] or flags[i + 1]):
                    flags[i - 1] = flags[i] = flags[i + 1] = True
            return tidy(" ".join(w for w, k in zip(ws, flags) if k))

        first_main = parsed[0][0] if parsed else ""
        phrase = [w for w in first_main.split()
                  if wkey(w) in shared and not keep(w) and wkey(w) not in STOP] if n >= 2 else []
        self.last_phrase = tidy(" ".join(phrase))
        out = []
        for (main, alt), p in zip(parsed, members):
            lab = strip(main)
            alt2 = strip(alt) if alt else None
            weak = (not re.search("[%s]" % LETTERS, lab)
                    or (len(lab.split()) == 1 and fold(word_core(lab)) in STRUCT_WORDS)
                    or (not food and len(main.split()) > 3 and len(lab.split()) < 0.5 * len(main.split())))
            if not lab or weak:
                for cand in (strip(main, use_shared=False), strip(main, use_drop=False), tidy(main)):
                    if cand and re.search("[%s]" % LETTERS, cand) and cand != lab:
                        lab = cand
                        break
            if not lab:
                lab = alt2 or tidy(main)
                alt2 = None if lab == alt2 else alt2
            if alt2 is None:
                parts = re.split(r"\s+[-–]\s+|(?<=[a-zçğıöşü])-(?=[A-ZÇĞİÖŞÜ])", lab, maxsplit=1)
                if len(parts) == 2 and parts[0].strip() and parts[1].strip():
                    right = parts[1].strip()
                    if not re.search(r"\d", right) and not all(fold(word_core(w)) in self.generic for w in right.split()):
                        lab, alt2 = right, parts[0].strip()
                        if all(fold(word_core(w)) in self.generic for w in alt2.split()) and len(alt2.split()) <= 1:
                            alt2 = None
            lab = " ".join(w if not (w.isupper() and len(w) >= 4 and w.isalpha())
                           else (cap_first(tr_lower(w)) if fold(w) in self.generic else w.capitalize())
                           for w in lab.split())
            lab = cap_first(lab)
            if alt2:
                alt2 = cap_first(tr_lower(alt2))
            if not alt2 and (p["rows"][0]["traits"] or "").strip():
                tr = norm_units(p["rows"][0]["traits"].strip())
                if fold(tr) not in fold(lab):
                    alt2 = tr
            out.append((lab, alt2))
        return out

    def sibling_family(self, members, leaf_ctx, brand, typ, sub, series, size_disp):
        food = leaf_ctx[0] == GIDA
        drop = []
        if sub:
            drop += sub["anahtar"] + sub.get("etiketten_cikar", [])
        if series:
            drop += series["anahtar"]
        labels = self.derive_labels(members, food and bool(size_disp), drop,
                                    tuple((sub or {}).get("etiketten_cikar", [])) + tuple((series or {}).get("anahtar", [])))
        noun = (series or {}).get("ad") or (sub or {}).get("ad") or self.plural(typ)
        on_ek = (series or {}).get("on_ek")
        bd = self.brand_disp(brand)
        parts = []
        if bd:
            parts.append(bd)
        if on_ek:
            parts.append(on_ek)
        parts.append(self.possessive(noun) if bd else noun)
        title = cap_first(" ".join(parts))
        phrase = self.last_phrase
        yedek = []
        if not bd and not on_ek:
            leaf_f = fold(leaf_ctx[2])
            pw = [wkey(w)[:5] for w in phrase.split() if wkey(w)]
            ph_title = self.pluralize(phrase) if len(pw) >= 2 else None
            if (fold(noun) in leaf_f and fold(noun) != leaf_f) or (pw and all(x in leaf_f for x in pw)):
                yedek = [ph_title, title]
                title = self.sentence_case(leaf_ctx[2], None)
            elif ph_title:
                yedek = [title]
                title = ph_title
        if size_disp:
            title += ", " + size_disp
            yedek = [y + ", " + size_disp for y in yedek if y]
        rows, facts = [], []
        for p, (lab, alt) in zip(members, labels):
            teknik, f = product_specs(p, self.spec_stats)
            if f:
                facts.append(f)
            r = p["rows"][0]
            rows.append(self.row_obj(p, r, lab, alt, teknik.get(r["id"])))
        order = sorted(range(len(rows)), key=lambda i: (coll_key(rows[i]["etiket"]),
                                                         (members[i]["_size"] or (0, (0, 0)))[0][1] if members[i]["_size"] else 0))
        rows = [rows[i] for i in order]
        members = [members[i] for i in order]
        desc = self.shared_description(members, [r["etiket"] for r in rows])
        if len(facts) != len(members):
            facts = []
        fam = self.family("kardes", title, bd, leaf_ctx, rows, members, desc, facts)
        fam["_yedek"] = yedek
        if bd:  # marka koleksiyonunda alt grup başlığı olarak (markasız, iyelik ekisiz yazım)
            fam["_alt_baslik"] = " ".join(([on_ek] if on_ek else []) + [noun]) + (", " + size_disp if size_disp else "")
        return fam

    def leftover_family(self, items, leaf_ctx):
        if len(items) == 1:
            p = items[0]
            teknik, facts = product_specs(p, self.spec_stats)
            r = p["rows"][0]
            lab = norm_units(self.strip_brand(p["_ct"], p["brand"]))
            alt = norm_units((r["traits"] or "").strip()) or None
            title = self.sentence_case(norm_units(p["_ct"]), p["brand"])
            return self.family("tekil", title, self.brand_disp(p["brand"]), leaf_ctx,
                               [self.row_obj(p, r, lab, alt, teknik.get(r["id"]))], [p],
                               self.own_description(p), [facts] if facts else [])
        rows = []
        for p in sorted(items, key=lambda p: (coll_key(p["brand"] or ""), coll_key(p["_ct"]))):
            teknik, _ = product_specs(p, self.spec_stats)
            r = p["rows"][0]
            lab = norm_units(self.strip_brand(p["_ct"], p["brand"]))
            alt = norm_units((r["traits"] or "").strip()) or None
            if alt and fold(alt) in fold(lab):
                alt = None
            rows.append(self.row_obj(p, r, lab, alt, teknik.get(r["id"])))
        leaf_l = self.lower_phrase(leaf_ctx[2])
        title = cap_first(leaf_l) if fold(leaf_l).startswith("diger ") else "Diğer " + leaf_l
        return self.family("karma", title, None, leaf_ctx, rows, items, None, [])

    # --- güvenli yol: kural zinciri bir ürünü işleyemezse
    def basit_aile(self, p, leaf_ctx, rows=None):
        """Bir ürünün (ya da verilen satırlarının) kendi başına, en sade biçimdeki ailesi."""
        rows = p["rows"] if rows is None else rows
        out_rows = []
        for r in rows:
            lab = norm_units((r.get("traits") or "").strip()) or norm_units(p["_ct"]) or p["handle"]
            ro = self.row_obj(p, r, lab, None, {})
            ro["eksen"] = []
            out_rows.append(ro)
        img = next((r["image"] for r in out_rows if r["image"]), None) or p.get("image")
        fam = OrderedDict([
            ("id", None), ("baslik", p["_ct"] or p["handle"]), ("marka", self.brand_disp(p["brand"])),
            ("aile_turu", "coklu_satir" if len(out_rows) > 1 else "tekil"), ("sablon", "liste"),
            ("gorsel_kurali", "satir" if len({r["image"] for r in out_rows if r["image"]}) >= 2 else "aile"),
            ("gorsel", img), ("aciklama", None), ("ozellikler", []), ("tablo_sutunlari", []),
            ("alt_gruplar", []), ("satirlar", out_rows), ("eksenler", []),
        ])
        fam["id"] = self.new_id(fam["baslik"])
        return fam

    def leaf_families_safe(self, prods, leaf_ctx, uyarilar):
        """leaf_families; bir hata olursa yaprağı ürün ürün kurar, kurulamayan ürüne basit aile verir."""
        try:
            return self.leaf_families(prods, leaf_ctx)
        except Exception as e:  # noqa: BLE001 — veri ne olursa olsun yapı kurulur
            uyarilar.append(OrderedDict([("handle", None), ("neden", "yaprak '%s' toplu kurulamadı (%s); ürün ürün kuruldu"
                                                                     % (SEP.join(leaf_ctx[:3]), type(e).__name__))]))
        fams = []
        for p in prods:
            try:
                fams.extend(self.leaf_families([p], leaf_ctx))
            except Exception as e:  # noqa: BLE001
                uyarilar.append(OrderedDict([("handle", p["handle"]), ("neden", "aile kurulamadı (%s); basit aile" % type(e).__name__)]))
                fams.append(self.basit_aile(p, leaf_ctx))
        tekil_basliklar(fams)
        fams.sort(key=lambda f: (f.get("aile_turu") == "karma", coll_key(f["baslik"]), f["id"] or ""))
        return fams

    # --- bir yaprağın aileleri
    def leaf_families(self, prods, leaf_ctx):
        food = leaf_ctx[0] == GIDA
        multi = [p for p in prods if len(p["rows"]) >= 2]
        singles = [p for p in prods if len(p["rows"]) == 1]
        fams, leftovers, buckets = [], [], []

        groups = OrderedDict()
        for p in sorted(singles, key=lambda p: (coll_key(p["brand"] or ""), p["type"], coll_key(p["_ct"]))):
            groups.setdefault((p["brand"], p["type"]), []).append(p)
        for (brand, typ), ps in groups.items():
            subs = OrderedDict()
            for p in ps:
                tf = fold(p["_ct"])
                sub = next((s for s in self.cfg["alt_turler"].get(typ, [])
                            if contains_any(tf, s["anahtar"])), None)
                subs.setdefault(id(sub), (sub, []))[1].append(p)
            for sub, sps in subs.values():
                pre = [(None, sps)]
                if sub and sub.get("seriler_her_zaman"):
                    pre = self.split_series(sps, sub["seriler"], force=True)
                for series, ss in pre:
                    for size_disp, bs in (self.split_size(ss) if food else [(None, ss)]):
                        if len(bs) > self.threshold and series is None:
                            for ser2, bs2 in self.split_series(bs, self.cfg["seriler"], force=False):
                                buckets.append((brand, typ, sub, ser2, size_disp, bs2))
                        else:
                            buckets.append((brand, typ, sub, series, size_disp, bs))
        for brand, typ, sub, series, size_disp, bs in buckets:
            if len(bs) < 2:
                leftovers.extend(bs)
                continue
            # vitrin için ölçü tekdüze mi? (gıda dışı kardeşlerde ölçüye göre bölünmez)
            sizes = set(p["_size"][0] if p["_size"] else None for p in bs)
            fam = self.sibling_family(bs, leaf_ctx + (len(sizes) == 1 and None not in sizes,), brand, typ, sub, series, size_disp)
            fams.append(((coll_key(self.brand_disp(brand) or "~"), coll_key(fam["baslik"])), fam))
        for p in multi:
            fam = self.multi_family(p, leaf_ctx + (False,))
            fams.append(((coll_key(self.brand_disp(p["brand"]) or "~"), coll_key(fam["baslik"])), fam))
        fams.sort(key=lambda x: x[0])
        out = [f for _, f in fams]
        if leftovers:
            out.append(self.leftover_family(leftovers, leaf_ctx + (False,)))
        # aynı yaprakta aynı başlık iki kez çıkarsa yedek başlıklara geç
        titles = Counter(f["baslik"] for f in out)
        for f in out:
            alts = f.pop("_yedek", [])
            if titles[f["baslik"]] > 1:
                for a in alts:
                    if a and titles[a] == 0:
                        titles[f["baslik"]] -= 1
                        f["baslik"] = a
                        titles[a] += 1
                        break
        path = SEP.join(leaf_ctx[:3])
        self.before[path] = [lite(f, f["_sablon_eski"]) for f in out]
        out = self.consolidate(out, leaf_ctx, path)
        for f in out:
            f["id"] = self.new_id(f["baslik"])
            f.pop("_turler", None)
            f.pop("_sablon_eski", None)
        return out

    # ------------------------------------------------------------------------------------------
    # Bu tur: parçalanmayı azaltma (kaplama varyantları, aynı başlıklar, marka koleksiyonları)
    # ------------------------------------------------------------------------------------------
    def consolidate(self, fams, leaf_ctx, path):
        if leaf_ctx[0] == EKIPMAN:
            fams = self.merge_finishes(fams, path)
        fams = self.merge_same_titles(fams, path)
        fams = self.brand_collections(fams, leaf_ctx, path)
        fams = self.gather_singles(fams, leaf_ctx, path)
        # kalan aynı başlıklar: ayırt edici ek
        seen = Counter(f["baslik"] for f in fams)
        for f in fams:
            if seen[f["baslik"]] > 1:
                old = f["baslik"]
                f["baslik"] = "%s (%s)" % (old, f["marka"] or "diğer")
                n = 2
                while f["baslik"] in seen:
                    f["baslik"] = "%s (%d)" % (old, n)
                    n += 1
                seen[old] -= 1
                seen[f["baslik"]] += 1
                self.log["ayirt"].append((path, old, f["baslik"]))
        tekil_basliklar(fams)
        for f in fams:
            f["satirlar"] = sort_rows(f["satirlar"])
            for g in f["alt_gruplar"]:
                g["satirlar"] = sort_rows(g["satirlar"])
            self.prune_columns(f, path)
            self.add_axes(f, path)
        fams.sort(key=lambda f: (f["aile_turu"] == "karma", coll_key(f["baslik"])))
        return fams

    # --- 6: yaprakta 2+ tek satırlı aile varsa "Diğer …" ailesine toplanır
    def gather_singles(self, fams, leaf_ctx, path):
        singles = [f for f in fams if not f["alt_gruplar"] and len(f["satirlar"]) == 1 and f["aile_turu"] != "karma"]
        if len(singles) < 2:
            return fams
        karma = next((f for f in fams if f["aile_turu"] == "karma"), None)
        ids = {id(f) for f in singles}
        rows = [r for f in singles for r in f["satirlar"]]
        if karma is None:
            leaf_l = self.lower_phrase(leaf_ctx[2])
            title = cap_first(leaf_l) if fold(leaf_l).startswith("diger ") else "Diğer " + leaf_l
            karma = OrderedDict(singles[0])
            karma.update([("baslik", title), ("marka", None), ("aile_turu", "karma"), ("aciklama", None),
                          ("ozellikler", []), ("tablo_sutunlari", []), ("alt_gruplar", []), ("satirlar", [])])
            fams = fams + [karma]
            created = True
        else:
            created = False
        karma["satirlar"] = karma["satirlar"] + rows
        karma["_turler"] = sorted(set(karma["_turler"]) | {t for f in singles for t in f["_turler"]})
        imgs = {r["image"] for r in karma["satirlar"] if r["image"]}
        karma["gorsel_kurali"] = "satir" if len(imgs) >= 2 else "aile"
        if leaf_ctx[0] == GIDA and len(imgs) >= 2:
            karma["sablon"] = "vitrin"
        elif leaf_ctx[0] == EKIPMAN and self.is_machine(karma["satirlar"], karma["_turler"]):
            karma["sablon"] = "teknik"
        else:
            karma["sablon"] = "liste"
        karma["ozellikler"], karma["tablo_sutunlari"] = self.facts_and_columns(karma["satirlar"], [])
        self.log["tekiller"].append((path, karma["baslik"], [f["baslik"] for f in singles], created))
        return [f for f in fams if id(f) not in ids]

    # --- 5: tabloya ait olmayan sütunlar
    def prune_columns(self, f, path):
        rows = all_rows(f)
        keep = []
        for col in f["tablo_sutunlari"]:
            vals = [r["teknik"].get(col) for r in rows if r["teknik"].get(col)]
            lens = sorted(len(v) for v in vals)
            if lens and lens[len(lens) // 2] > 24:
                for r in rows:
                    if r["teknik"].get(col):
                        r["not"] = (r.get("not") + "; " if r.get("not") else "") + (
                            r["teknik"][col] if len(f["tablo_sutunlari"]) == 1 else col + ": " + r["teknik"][col])
                self.log["sutun_uzun"].append((path, f["baslik"], col))
                continue
            if vals and len(vals) == len(rows) and all(fold(r["teknik"][col]) in fold(r["etiket"]) for r in rows):
                self.log["sutun_tekrar"].append((path, f["baslik"], col))
                continue
            keep.append(col)
        f["tablo_sutunlari"] = keep

    # --- 1: çok seçenekli ürünlerde eksenler
    def axes_for(self, rows, path, title):
        hs = sorted({r["handle"] for r in rows})
        names = {tuple(self.opts.get(h, ())) for h in hs}
        if len(names) != 1:
            return []
        opts = list(names.pop())
        no_qty = [o for o in opts if fold(o) != "adet"]
        parts = [r["etiket"].split(" · ") for r in rows]
        if len(no_qty) >= 2 and all(len(p) == len(no_qty) for p in parts):
            axn = no_qty
        elif len(opts) >= 2 and all(len(p) == len(opts) for p in parts):
            axn = opts  # "Adet" seçeneği miktar değil, gerçek bir eksen (ör. 50 kg / 100 kg)
        elif len(no_qty) >= 2:
            self.log["eksen_yok"].append((path, title, ", ".join(no_qty)))
            return None
        else:
            return []
        axes = []
        for i, name in enumerate(axn):
            vals = sorted({p[i] for p in parts}, key=row_key)
            if fold(name) == "adet" and all(re.search(r"\d\s*(kg|g)$", v) for v in vals):
                name = "Ağırlık"
            axes.append(OrderedDict([("ad", name), ("degerler", vals)]))
        for r, p in zip(rows, parts):
            r["eksen"] = p
        self.log["eksen_var"].append((path, title, [a["ad"] for a in axes], len(rows)))
        return axes

    def add_axes(self, f, path):
        for r in all_rows(f):
            r["eksen"] = []
        f["eksenler"] = []
        for g in f["alt_gruplar"]:
            g["eksenler"] = self.axes_for(g["satirlar"], path, f["baslik"] + " ▸ " + g["baslik"]) or []
        if f["satirlar"] and f["aile_turu"] != "karma":
            f["eksenler"] = self.axes_for(f["satirlar"], path, f["baslik"]) or []

    def finish_split(self, title):
        ws = title.split()
        fw = [fold(word_core(w)) for w in ws]
        for ph in self.kaplama:
            if tuple(fw[:len(ph)]) == ph and len(ws) > len(ph):
                return " ".join(ws[:len(ph)]), " ".join(ws[len(ph):])
        return None, None

    @staticmethod
    def spec_signature(f):
        return tuple((r["etiket"], tuple(sorted((k, v) for k, v in r["teknik"].items() if lkey(k) != "stokkodu")))
                     for r in sorted(f["satirlar"], key=lambda r: r["etiket"]))

    def merge_finishes(self, fams, path):
        groups = OrderedDict()
        for f in fams:
            if f["alt_gruplar"] or f["aile_turu"] == "karma":
                continue
            fin, base = self.finish_split(f["baslik"])
            if fin:
                groups.setdefault((f["marka"], fold(base)), []).append((fin, base, f))
        drop = set()
        new = []
        for (marka, _), items in groups.items():
            if len(items) < 2:
                continue
            if not any(r["teknik"] for _, _, f in items for r in f["satirlar"]):
                self.log["kaplama_ayri"].append((path, ", ".join(f["baslik"] for _, _, f in items), "teknik tablo yok"))
                continue
            by_sig = OrderedDict()
            for it in items:
                by_sig.setdefault(self.spec_signature(it[2]), []).append(it)
            groups_ok = [g for g in by_sig.values() if len(g) >= 2]
            for g in by_sig.values():
                if len(g) < 2:
                    self.log["kaplama_ayri"].append((path, g[0][2]["baslik"], "teknik tablosu kardeşlerinden farklı ("
                                                     + ", ".join(sorted(diff_labels(g[0][2], items))) + ")"))
            for items in groups_ok:
                self.merge_finish_group(items, marka, path, new, drop)
        return [f for f in fams if id(f) not in drop] + new

    def merge_finish_group(self, items, marka, path, new, drop):
            items.sort(key=lambda x: coll_key(x[0]))
            first = items[0][2]
            base = items[0][1]
            m = OrderedDict(first)
            m["baslik"] = self.sentence_case(cap_first(base), marka)
            m["aile_turu"] = "kaplama_birlesik"
            m["gorsel_kurali"] = "satir"
            m["alt_gruplar"] = [OrderedDict([("baslik", cap_first(tr_lower(fin)) if fold(fin) not in {"black"} else fin),
                                             ("gorsel", f["gorsel"]), ("aciklama", f["aciklama"]),
                                             ("satirlar", f["satirlar"])]) for fin, _, f in items]
            m["satirlar"] = []
            m["aciklama"] = next((f["aciklama"] for _, _, f in items if f["aciklama"]), None)
            new.append(m)
            drop |= {id(f) for _, _, f in items}
            self.log["kaplama_birlesti"].append((path, m["baslik"], [g["baslik"] for g in m["alt_gruplar"]],
                                                 sum(len(g["satirlar"]) for g in m["alt_gruplar"])))

    def merge_same_titles(self, fams, path):
        by = OrderedDict()
        for f in fams:
            by.setdefault((f["marka"], f["baslik"], f["sablon"]), []).append(f)
        out = []
        for (marka, title, _), fs in by.items():
            if len(fs) == 1 or any(f["alt_gruplar"] for f in fs):
                out.extend(fs)
                continue
            m = fs[0]
            for f in fs[1:]:
                m["satirlar"] = m["satirlar"] + f["satirlar"]
                m["aciklama"] = m["aciklama"] or f["aciklama"]
                m["_turler"] = sorted(set(m["_turler"]) | set(f["_turler"]))
            m["ozellikler"], m["tablo_sutunlari"] = self.facts_and_columns(m["satirlar"], [])
            m["aile_turu"] = "coklu_satir"
            m["gorsel_kurali"] = "satir" if len({r["image"] for r in m["satirlar"] if r["image"]}) >= 2 else "aile"
            out.append(m)
            self.log["ayni_baslik"].append((path, title, len(fs), len(m["satirlar"])))
        return out

    def sub_title(self, f):
        if f.get("_alt_baslik"):
            return cap_first(f["_alt_baslik"])
        t = self.strip_brand(f["baslik"], f["marka"]) if f["marka"] else f["baslik"]
        return cap_first(t.strip()) or f["baslik"]

    def title_brand(self, marka):
        return self.cfg.get("baslik_marka", {}).get(marka, marka)

    def brand_collections(self, fams, leaf_ctx, path):
        mk = self.mk
        small = OrderedDict()
        for f in fams:
            if (f["marka"] and not f["alt_gruplar"] and f["aile_turu"] in ("coklu_satir", "tekil", "kardes")
                    and len(f["satirlar"]) <= mk["kucuk_aile_satir"]):
                small.setdefault((f["marka"], f["sablon"]), []).append(f)
        leaf = leaf_ctx[2]
        noun = mk["adlar"].get(leaf) or self.possessive(self.lower_phrase(leaf))
        drop, new = set(), []
        for (marka, sablon), fs in small.items():
            if len(fs) < mk["en_az_aile"]:
                continue
            total = sum(len(f["satirlar"]) for f in fs)
            parts = [(None, fs)]
            if total > mk["en_cok_satir"]:
                rule = mk["bolme"].get(leaf)
                if rule:
                    buckets = OrderedDict()
                    for f in fs:
                        tf = fold(f["baslik"] + " " + " ".join(r["handle"].replace("-", " ") for r in f["satirlar"][:1]))
                        ad = next((k["ad"] for k in rule["anahtarlar"] if contains_any(tf, k["anahtar"])), rule["varsayilan"])
                        buckets.setdefault(ad, []).append(f)
                    parts = sorted(buckets.items(), key=lambda kv: coll_key(kv[0]))
                else:
                    self.log["bolunemedi"].append((path, marka, total))
            for ad, part in parts:
                if len(part) < 2:
                    continue
                title = "%s %s" % (self.title_brand(marka), noun) + (" — %s" % ad if ad else "")
                clash = [f for f in fams if f["baslik"] == title and id(f) not in drop and f not in part]
                absorbed = [f for f in clash if f["marka"] == marka and f["sablon"] == sablon and not f["alt_gruplar"]]
                if absorbed:  # aynı marka, aynı başlık, aynı şablon: koleksiyona alt grup olarak katılır
                    part = part + absorbed
                    self.log["ayni_baslik_koleksiyon"].append((path, title, [f["baslik"] for f in absorbed]))
                sablon_final = sablon
                if not absorbed and clash:
                    same = [f for f in clash if f["marka"] == marka and not f["alt_gruplar"]]
                    if same:  # (a) şablonu birleştir: küçük olan büyüğün şablonunu alır, alt grup olarak katılır
                        n_part = sum(len(f["satirlar"]) for f in part)
                        n_clash = sum(len(f["satirlar"]) for f in same)
                        sablon_final = same[0]["sablon"] if n_clash > n_part else sablon
                        self.log["sablon_birlesti"].append((path, title, sablon, same[0]["sablon"], sablon_final,
                                                            n_part, n_clash))
                        part = part + same
                    else:  # (b) alt grupların ortak içeriğiyle adlandır
                        names = [tr_lower(self.sub_title(f)) for f in part]
                        joined = ", ".join(names[:-1]) + " ve " + names[-1] if len(names) > 1 else names[0]
                        new_title = "%s %s" % (self.title_brand(marka), joined)
                        self.log["ayirt"].append((path, title, new_title))
                        title = new_title
                subs = sorted(part, key=lambda f: coll_key(self.sub_title(f)))
                rows_all = [r for f in subs for r in f["satirlar"]]
                m = OrderedDict(subs[0])
                m["baslik"] = title
                m["sablon"] = sablon_final
                m["aile_turu"] = "marka_koleksiyonu"
                m["gorsel_kurali"] = "satir"
                m["aciklama"] = None
                m["ozellikler"], m["tablo_sutunlari"] = self.facts_and_columns(rows_all, [])
                m["alt_gruplar"] = [OrderedDict([("baslik", self.sub_title(f)), ("gorsel", f["gorsel"]),
                                                 ("aciklama", f["aciklama"]), ("satirlar", f["satirlar"])]) for f in subs]
                m["satirlar"] = []
                m["_turler"] = sorted({t for f in subs for t in f["_turler"]})
                new.append(m)
                drop |= {id(f) for f in part}
                self.log["koleksiyon"].append((path, title, sablon, [g["baslik"] for g in m["alt_gruplar"]], len(rows_all)))
        return [f for f in fams if id(f) not in drop] + new

    def split_size(self, ps):
        by = OrderedDict()
        for p in ps:
            k = p["_size"][0] if p["_size"] else None
            by.setdefault(k, []).append(p)
        big = [k for k, v in by.items() if k is not None and len(v) >= 2]
        if None in by and len(big) == 1:  # ölçüsü yazılmamış üye, tek ölçülü kardeşlerine katılır
            by[big[0]].extend(by.pop(None))
        rest = by.pop(None, [])
        out = []
        for k, v in by.items():
            if len(v) >= 2:
                disp = Counter(p["_size"][1] for p in v if p["_size"]).most_common(1)[0][0]
                out.append((disp, v))
            else:
                rest.extend(v)
        if rest:
            out.append((None, rest))
        return out

    def split_series(self, ps, series_list, force):
        buckets = OrderedDict()
        base = []
        for p in ps:
            tf = fold(p["_ct"])
            s = next((s for s in series_list if contains_any(tf, s["anahtar"])), None)
            if s is None:
                base.append(p)
            else:
                buckets.setdefault(id(s), (s, []))[1].append(p)
        out = []
        for s, v in buckets.values():
            if len(v) >= 2 or force:
                out.append((s, v))
            else:
                base.extend(v)
        if base:
            out.append((None, base))
        return out


# ----------------------------------------------------------------------------------------------
# Ana akış
# ----------------------------------------------------------------------------------------------
def _uyari(uyarilar, handle, neden):
    uyarilar.append(OrderedDict([("handle", handle), ("neden", neden)]))


def _s(v):
    return v if isinstance(v, str) else ("" if v is None else str(v))


def _hazirla(urunler, uyarilar):
    """Girdiyi kopyalar ve alanları güvenli türlere çevirir. Hiçbir ürün atlanmaz.
    Yinelenen handle'a "-2" … eklenir; boş başlık handle'dan türetilir; satırı olmayan ürüne bir satır verilir."""
    prods, handles = [], set()
    items = [p for p in (urunler or []) if isinstance(p, dict)]
    for i, src in enumerate(items):
        p = dict(src)
        h = _s(p.get("handle")).strip() or slug(_s(p.get("title")))[:60] or "urun-%d" % (i + 1)
        if h in handles:
            n = 2
            while "%s-%d" % (h, n) in handles:
                n += 1
            _uyari(uyarilar, h, "yinelenen handle; '%s-%d' olarak işlendi" % (h, n))
            h = "%s-%d" % (h, n)
        handles.add(h)
        p["handle"] = h
        title = re.sub(r"\s+", " ", _s(p.get("title"))).strip()
        if not title:
            title = cap_first(re.sub(r"[-_]+", " ", h).strip()) or "Adsız ürün"
            _uyari(uyarilar, h, "başlık boş; handle'dan türetildi")
        p["title"] = title
        p["brand"] = _s(p.get("brand")).strip()
        p["type"] = _s(p.get("type")).strip()
        p["tags"] = [_s(t) for t in (p.get("tags") or []) if isinstance(t, (str, int, float))] if isinstance(p.get("tags"), list) else []
        p["url"] = _s(p.get("url")) or "https://alacamdagitim.com/products/" + h
        p["description"] = _s(p.get("description"))
        p["bullets"] = [_s(b) for b in p.get("bullets") or [] if b is not None] if isinstance(p.get("bullets"), list) else []
        p["options"] = [_s(o) for o in p.get("options") or [] if o is not None] if isinstance(p.get("options"), list) else []
        p["image"] = p.get("image") if isinstance(p.get("image"), str) else None
        p["collections"] = p.get("collections") if isinstance(p.get("collections"), list) else []
        sp = p.get("specs")
        try:
            ok = (isinstance(sp, dict) and isinstance(sp.get("rows"), list) and isinstance(sp.get("columns") or [], list)
                  and all(isinstance(r, dict) and isinstance(r.get("label"), str) and isinstance(r.get("values"), list)
                          for r in sp["rows"]))
        except Exception:
            ok = False
        if ok:
            p["specs"] = {"columns": [_s(c) for c in sp.get("columns") or []],
                          "rows": [{"label": r["label"], "values": [_s(v) for v in r["values"]]} for r in sp["rows"]]}
        else:
            if sp:
                _uyari(uyarilar, h, "teknik tablo biçimi bozuk; yok sayıldı")
            p["specs"] = None
        rows, ids = [], set()
        for j, r in enumerate(p.get("rows") or [] if isinstance(p.get("rows"), list) else []):
            if not isinstance(r, dict):
                continue
            r = dict(r)
            rid = _s(r.get("id")).strip() or "%s-%d" % (h, j + 1)
            if rid in ids:
                rid = "%s~%d" % (rid, j + 1)
            ids.add(rid)
            r["id"] = rid
            r["traits"] = _s(r.get("traits"))
            for k in ("sku", "barcode", "caseBarcode", "caseUnit", "image"):
                if r.get(k) is not None and not isinstance(r.get(k), str):
                    r[k] = _s(r[k])
            rows.append(r)
        if not rows:
            _uyari(uyarilar, h, "varyant/satır yok; tek satırla yerleşti")
            rows = [{"id": "%s-1" % h, "traits": "", "sku": None, "barcode": None, "caseBarcode": None,
                     "packSize": 1, "caseSize": None, "caseUnit": None, "image": p["image"], "gramsPerUnit": None,
                     "box": {"dims_cm": None, "gross_kg": None, "pallet_qty": None}, "_eklendi": True}]
        p["rows"] = rows
        prods.append(p)
    prods.sort(key=lambda p: p["handle"])
    return prods


def _agac(cfg, menu_metni, uyarilar):
    tree = parse_menu_metni(menu_metni)
    for d in cfg["menu_duzeltmeleri"]:
        try:
            t, m, l = d["yaprak"].split(SEP)
            tree[t][m]["yapraklar"][l]["koleksiyon"] = d["koleksiyon"]
            tree[t][m]["yapraklar"][l]["duzeltildi"] = d.get("neden")
        except Exception:
            _uyari(uyarilar, None, "tur_esleme.json: menü düzeltmesi uygulanamadı: %s" % (d.get("yaprak") if isinstance(d, dict) else d))
    for d in cfg["eklenen_dugumler"]:
        try:
            t, m, l = d["yol"].split(SEP)
        except Exception:
            _uyari(uyarilar, None, "tur_esleme.json: eklenen düğüm yolu bozuk: %r" % (d,))
            continue
        if t not in tree:
            _uyari(uyarilar, None, "tur_esleme.json: eklenen düğümün bölümü menüde yok: %s" % d["yol"])
            continue
        mid = tree[t].setdefault(m, {"eklenen": True, "yapraklar": OrderedDict()})
        if l not in mid["yapraklar"]:
            mid["yapraklar"][l] = {"ad": l, "koleksiyon": d.get("koleksiyon"), "eklenen": True}
    return tree


def _kur(urunler, menu_metni=None):
    """-> (yapı, bağlam). Bağlam yalnız raporda kullanılır."""
    uyarilar = []
    cfg0, words, menu_dosya = ayarlar()
    cfg = cfg_tamamla(copy.deepcopy(cfg0))
    menu = menu_metni if (isinstance(menu_metni, str) and menu_metni.strip()) else menu_dosya
    products = _hazirla(urunler, uyarilar)
    tree = _agac(cfg, menu, uyarilar)
    placer = Placer(cfg, tree, products, uyarilar)
    generic_brands = set(cfg["aile"]["jenerik_markalar"])

    # --- yerleşim: önce kurallar ve koleksiyonlar, sonra kalanlar tür/marka çoğunluğuyla
    by_leaf = defaultdict(list)
    rule_count = Counter()
    polluted = set(cfg.get("karisik_koleksiyonlar", {}).get("liste", []) or [])
    doubtful = []
    sonra = []
    by_type, by_brand = defaultdict(Counter), defaultdict(Counter)
    placements = {}
    for p in products:
        try:
            res = placer.place(p)
        except Exception as e:  # noqa: BLE001
            _uyari(uyarilar, p["handle"], "yerleşim kuralı çalışmadı (%s)" % type(e).__name__)
            res = None
        if res is None:
            sonra.append(p)
            continue
        placements[p["handle"]] = res
        by_type[p["type"]][res[0]] += 1
        by_brand[p["brand"]][res[0]] += 1
    for p in sonra:
        try:
            res = placer.place_rest(p, by_type, by_brand, generic_brands)
        except Exception as e:  # noqa: BLE001
            _uyari(uyarilar, p["handle"], "ikinci geçiş yerleşimi çalışmadı (%s)" % type(e).__name__)
            res = (placer.other_leaf(p), "10 diğer ürünler", "Yerleşim hatası.")
        placements[p["handle"]] = res
    for p in products:
        path, rule, suphe = placements[p["handle"]]
        cand_full = placer.candidates(p["handle"])
        cands = [c[0] for c in cand_full]
        trusted = [c[0] for c in cand_full if c[1] not in polluted]
        p["_leaf"] = path
        p["_rule"] = rule
        p["_diger"] = [c for c in cands if c != path]
        p["_ct"] = clean_title(p["title"]) or p["title"]
        try:
            p["_size"] = find_size(norm_units(p["_ct"]))
        except Exception:  # noqa: BLE001
            p["_size"] = None
        by_leaf[path].append(p)
        rule_count[rule] += 1
        top = path.split(SEP)[0]
        cand_tops = {c.split(SEP)[0] for c in trusted}
        if suphe:
            doubtful.append((p, path, suphe))
        elif trusted and top not in cand_tops:
            doubtful.append((p, path, "Site ürünü yalnızca %s altında gösteriyor; tür kuralı %s'e taşıdı."
                             % (", ".join(sorted(cand_tops)), top)))
        elif not cands and rule.startswith(("4", "6")) and p["type"] in ("Diğer Ürünler", ""):
            doubtful.append((p, path, "Hiç koleksiyonu yok; tür '%s' çok genel." % p["type"]))

    # --- aileler
    builder = Builder(cfg, products, words)
    bolumler = []
    empty_leaves = []
    for top, mids in tree.items():
        gruplar = []
        mid_items = sorted(mids.items(), key=lambda kv: kv[1]["eklenen"])  # eklenenler sona (kararlı)
        for mid, md in mid_items:
            yapraklar = []
            leaf_items = sorted(md["yapraklar"].items(), key=lambda kv: kv[1]["eklenen"])
            for leaf, ld in leaf_items:
                path = SEP.join([top, mid, leaf])
                prods = by_leaf.get(path, [])
                if not prods:
                    empty_leaves.append(path)
                    continue
                fams = builder.leaf_families_safe(prods, (top, mid, leaf), uyarilar)
                y = OrderedDict([("ad", leaf), ("koleksiyon", ld.get("koleksiyon"))])
                if ld.get("eklenen"):
                    y["eklenen"] = True
                y["aileler"] = fams
                yapraklar.append(y)
            if yapraklar:
                g = OrderedDict([("ad", mid)])
                if md.get("eklenen"):
                    g["eklenen"] = True
                g["yapraklar"] = yapraklar
                gruplar.append(g)
        if gruplar:  # boş bölüm çıktıya girmez
            bolumler.append(OrderedDict([("no", "%02d" % (len(bolumler) + 1)), ("ad", top), ("gruplar", gruplar)]))

    # --- kontroller (hata yerine onarım + rapor)
    kontrol = _dogrula_onar(bolumler, products, builder, uyarilar)
    all_fams = [(b, g, y, f) for b in bolumler for g in b["gruplar"] for y in g["yapraklar"] for f in y["aileler"]]

    sab = Counter(f["sablon"] for (_, _, _, f) in all_fams)
    kind = Counter(f["aile_turu"] for (_, _, _, f) in all_fams)
    meta = OrderedDict([
        ("kaynak", "ürünler + site menüsü + tur_esleme.json (ipucu)"),
        ("urun_yerlesen", kontrol["urun_yerlesen"]), ("urun_dislanan", 0),
        ("satir", kontrol["satir_cikti"]), ("bolum", len(bolumler)),
        ("grup", sum(len(b["gruplar"]) for b in bolumler)),
        ("yaprak", sum(len(g["yapraklar"]) for b in bolumler for g in b["gruplar"])),
        ("aile", len(all_fams)), ("aile_sablon", dict(sorted(sab.items()))),
        ("aile_turu", dict(sorted(kind.items()))),
    ])
    try:
        sim_before, sim_after = [], []
        for b in bolumler:
            before, after = [], []
            for g in b["gruplar"]:
                for y in g["yapraklar"]:
                    before += builder.before.get(SEP.join([b["ad"], g["ad"], y["ad"]]), [])
                    after += [lite(f) for f in y["aileler"]]
            sim_before.append((b["ad"], before, simulate_section(before)))
            sim_after.append((b["ad"], after, simulate_section(after)))
        meta["sayfa_tahmini"] = sum(x[2] for x in sim_after) + ON_ARKA_SAYFA
        builder.sims = (sim_before, sim_after)
    except Exception:  # noqa: BLE001
        meta["sayfa_tahmini"] = None
        builder.sims = ([], [])
    meta["sayfa_tahmini_yontem"] = "akış simülasyonu (273 mm sütun), bölüm açılışları ve +6 ön/arka dahil"
    meta["kural_dagilimi"] = dict(sorted(Counter(r.split(":")[0].split(" #")[0].split(" (")[0].split(" →")[0].strip()
                                                 for r in rule_count.elements()).items()))
    meta["kontrol"] = kontrol
    meta["uyarilar"] = uyarilar
    out = OrderedDict([("meta", meta), ("bolumler", bolumler)])
    ctx = dict(bolumler=bolumler, all_fams=all_fams, placed=products, rule_count=rule_count, doubtful=doubtful,
               empty_leaves=empty_leaves, cfg=cfg, tree=tree, builder=builder, meta=meta)
    return out, ctx


def _dogrula_onar(bolumler, products, builder, uyarilar):
    """Değişmezleri denetler ve bozulmuşsa onarır: boş aile/alt grup atılır, hem satır hem alt grubu olan aile
    düzeltilir, yinelenen satır bir kez kalır, kayıp satır ürünün yaprağına basit aileyle eklenir, birden çok
    aileye dağılmış ürün tek ailede toplanır, aile başlıkları yaprakta ve id'ler katalogda tekil olur."""
    by_handle = {p["handle"]: p for p in products}
    leaves = {}
    for b in bolumler:
        for g in b["gruplar"]:
            for y in g["yapraklar"]:
                leaves[SEP.join([b["ad"], g["ad"], y["ad"]])] = y
                fams = []
                for f in y["aileler"]:
                    f.setdefault("alt_gruplar", [])
                    f.setdefault("satirlar", [])
                    f.setdefault("eksenler", [])
                    f["alt_gruplar"] = [a for a in f["alt_gruplar"] if a.get("satirlar")]
                    if f["satirlar"] and f["alt_gruplar"]:
                        f["alt_gruplar"].insert(0, OrderedDict([("baslik", f["baslik"]), ("gorsel", f.get("gorsel")),
                                                                ("aciklama", None), ("satirlar", f["satirlar"])]))
                        f["satirlar"] = []
                    if all_rows(f):
                        fams.append(f)
                y["aileler"] = fams
    # satır sayımı
    seen = Counter()
    fam_of = defaultdict(Counter)
    for y in leaves.values():
        for f in y["aileler"]:
            for cont in [f] + f["alt_gruplar"]:
                keep = []
                for r in cont["satirlar"]:
                    k = (r.get("handle"), r.get("id"))
                    if seen[k]:
                        _uyari(uyarilar, r.get("handle"), "yinelenen satır kaldırıldı: %s" % r.get("id"))
                        continue
                    seen[k] += 1
                    fam_of[r.get("handle")][id(f)] += 1
                    keep.append(r)
                cont["satirlar"] = keep
    expected = {(p["handle"], r["id"]) for p in products for r in p["rows"]}
    extra = [k for k in seen if k not in expected]
    missing = defaultdict(list)
    for p in products:
        for r in p["rows"]:
            if (p["handle"], r["id"]) not in seen:
                missing[p["handle"]].append(r)
    for h, rows in sorted(missing.items()):
        p = by_handle[h]
        _uyari(uyarilar, h, "%d satır yapıda yoktu; basit aileyle eklendi" % len(rows))
        y = leaves.get(p.get("_leaf"))
        if y is None:
            y = next(iter(leaves.values()), None)
        if y is None:  # hiç yaprak yok: tek bölümlük yapı kur
            y = OrderedDict([("ad", DIGER_YAPRAK), ("koleksiyon", None), ("eklenen", True), ("aileler", [])])
            bolumler.append(OrderedDict([("no", "%02d" % (len(bolumler) + 1)), ("ad", DIGER_BOLUM), ("gruplar", [
                OrderedDict([("ad", DIGER_BOLUM), ("eklenen", True), ("yapraklar", [y])])])]))
            leaves[SEP.join([DIGER_BOLUM, DIGER_BOLUM, DIGER_YAPRAK])] = y
        fam = builder.basit_aile(p, None, rows)
        y["aileler"].append(fam)
        for r in rows:
            seen[(h, r["id"])] += 1
            fam_of[h][id(fam)] += 1
    # birden çok aileye dağılmış ürün: satırları en çok satırının bulunduğu ailede toplanır
    split = {h for h, c in fam_of.items() if len(c) > 1}
    if split:
        fams_by_id = {id(f): (y, f) for y in leaves.values() for f in y["aileler"]}
        for h in sorted(split):
            target_id = sorted(fam_of[h].items(), key=lambda kv: -kv[1])[0][0]
            ty, tf = fams_by_id[target_id]
            moved = []
            for fid in fam_of[h]:
                if fid == target_id:
                    continue
                _, f = fams_by_id[fid]
                for cont in [f] + f["alt_gruplar"]:
                    moved += [r for r in cont["satirlar"] if r.get("handle") == h]
                    cont["satirlar"] = [r for r in cont["satirlar"] if r.get("handle") != h]
                f["alt_gruplar"] = [a for a in f["alt_gruplar"] if a["satirlar"]]
            (tf["alt_gruplar"][-1] if tf["alt_gruplar"] else tf)["satirlar"].extend(moved)
            _uyari(uyarilar, h, "ürün birden çok aileye dağılmıştı; tek ailede toplandı")
        for y in leaves.values():
            y["aileler"] = [f for f in y["aileler"] if all_rows(f)]
    # tekil başlık ve id
    ids = set()
    for y in leaves.values():
        tekil_basliklar(y["aileler"])
        for f in y["aileler"]:
            if not f.get("id") or f["id"] in ids:
                f["id"] = builder.new_id(f["baslik"])
                while f["id"] in ids:
                    f["id"] = builder.new_id(f["baslik"] + " x")
            ids.add(f["id"])
    handles_in = Counter()
    for y in leaves.values():
        for f in y["aileler"]:
            for hh in {r.get("handle") for r in all_rows(f)}:
                handles_in[hh] += 1
    rows_in = sum(len(p["rows"]) for p in products)
    rows_out = sum(len(all_rows(f)) for y in leaves.values() for f in y["aileler"])
    k = OrderedDict([
        ("urun_girdi", len(products)), ("urun_yerlesen", len(handles_in)),
        ("urun_tek_ailede", sum(1 for v in handles_in.values() if v == 1)),
        ("satir_girdi", rows_in), ("satir_cikti", rows_out),
        ("satir_eklenen", sum(1 for p in products for r in p["rows"] if r.get("_eklendi"))),
        ("fazla_satir", len(extra)),
    ])
    k["tamam"] = (k["urun_girdi"] == k["urun_yerlesen"] == k["urun_tek_ailede"] and rows_in == rows_out and not extra)
    return k


def yapi_kur(urunler, *, menu_metni=None):
    """Normalleştirilmiş ürünler -> katalog yapısı. Dosya yazmaz, istisna fırlatmaz; her ürün tam bir kez yerleşir."""
    try:
        return _kur(urunler, menu_metni)[0]
    except Exception as e:  # noqa: BLE001 — son çare: her ürün kendi ailesinde, tek bölüm
        return _acil_yapi(urunler, "%s: %s" % (type(e).__name__, str(e)[:200]))


def _acil_yapi(urunler, neden):
    uyarilar = [OrderedDict([("handle", None), ("neden", "yapı kurulamadı, acil düzen kullanıldı (%s)" % neden)])]
    try:
        products = _hazirla(urunler, uyarilar)
    except Exception:  # noqa: BLE001
        products = []
    fams = []
    for i, p in enumerate(products):
        rows = []
        for r in p.get("rows") or []:
            rows.append(OrderedDict([
                ("handle", p["handle"]), ("id", r.get("id")), ("etiket", r.get("traits") or p.get("title") or p["handle"]),
                ("alt_etiket", None), ("marka", p.get("brand") or None), ("sku", r.get("sku")), ("barcode", r.get("barcode")),
                ("packSize", r.get("packSize")), ("caseSize", r.get("caseSize")), ("caseUnit", r.get("caseUnit")),
                ("image", r.get("image") or p.get("image")), ("url", p.get("url")), ("teknik", {}), ("diger_yerler", []),
                ("eksen", [])]))
        fams.append(OrderedDict([
            ("id", "aile-%d" % (i + 1)), ("baslik", p.get("title") or p["handle"]), ("marka", p.get("brand") or None),
            ("aile_turu", "tekil"), ("sablon", "liste"), ("gorsel_kurali", "aile"), ("gorsel", p.get("image")),
            ("aciklama", None), ("ozellikler", []), ("tablo_sutunlari", []), ("alt_gruplar", []), ("satirlar", rows),
            ("eksenler", [])]))
    tekil_basliklar(fams)
    rows_n = sum(len(f["satirlar"]) for f in fams)
    meta = OrderedDict([("kaynak", "acil düzen"), ("urun_yerlesen", len(products)), ("urun_dislanan", 0),
                        ("satir", rows_n), ("bolum", 1), ("grup", 1), ("yaprak", 1), ("aile", len(fams)),
                        ("kontrol", OrderedDict([("urun_girdi", len(products)), ("urun_yerlesen", len(products)),
                                                 ("satir_girdi", rows_n), ("satir_cikti", rows_n), ("tamam", True)])),
                        ("uyarilar", uyarilar)])
    yaprak = OrderedDict([("ad", "Bütün ürünler"), ("koleksiyon", None), ("aileler", fams)])
    grup = OrderedDict([("ad", "Ürünler"), ("yapraklar", [yaprak])])
    bolum = OrderedDict([("no", "01"), ("ad", "Ürünler"), ("gruplar", [grup])])
    return OrderedDict([("meta", meta), ("bolumler", [bolum])])


def _cli_urunleri():
    """Komut satırı: veri/katalog.json; ürünlerde koleksiyon handle'ı yoksa collection_members.json'dan eklenir."""
    data = json.load(open(VERI / "katalog.json", encoding="utf-8"))
    products = data["products"]
    if any(c and not isinstance(c, dict) for p in products for c in p.get("collections") or []) \
            or not any(p.get("collections") for p in products):
        mpath = KAYNAK / "collection_members.json"
        if mpath.exists():
            members = json.load(open(mpath, encoding="utf-8"))
            coll_of = defaultdict(list)
            for ch, c in members.items():
                for h in c.get("handles", []):
                    coll_of[h].append({"handle": ch, "title": c.get("title") or ch})
            for p in products:
                p["collections"] = coll_of.get(p["handle"], [])
    return products


def main(show_examples=False):
    import time
    t0 = time.time()
    products = _cli_urunleri()
    out, ctx = _kur(products)
    dt = time.time() - t0
    with open(VERI / "katalog_yapi.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    report = build_report(ctx["meta"], ctx["bolumler"], ctx["all_fams"], ctx["placed"], [], ctx["rule_count"],
                          ctx["doubtful"], ctx["empty_leaves"], ctx["cfg"], ctx["tree"], ctx["builder"])
    with open(VERI / "yapi_raporu.md", "w", encoding="utf-8") as fh:
        fh.write(report)
    m = OrderedDict((k, v) for k, v in out["meta"].items() if k != "uyarilar")
    m["uyari_sayisi"] = len(out["meta"]["uyarilar"])
    m["sure_sn"] = round(dt, 2)
    print(json.dumps(m, ensure_ascii=False))
    if show_examples:
        print_examples(ctx["all_fams"])


# ----------------------------------------------------------------------------------------------
# Rapor
# ----------------------------------------------------------------------------------------------
SAYFA_MM = 273.0


def simulate_section(fams):
    """Akış simülasyonu: bölüm açılışı 1 sayfa, içerik yeni sayfada başlar; aile başlığı sayfanın son 35 mm'sinde
    başlamaz; satırlar sayfaya sığmazsa yeni sayfaya geçer; yapraklar sayfa kırmaz."""
    st = {"pages": 2, "y": 0.0}

    def put(h):
        if st["y"] + h > SAYFA_MM + 1e-9:
            st["pages"] += 1
            st["y"] = 0.0
        st["y"] += h

    def gap(h):
        st["y"] = min(st["y"] + h, SAYFA_MM)

    def table_rows(f, per_row, sub=6.5):
        if f["alts"]:
            for a in f["alts"]:
                put(sub)
                for _ in range(a):
                    put(per_row)
        else:
            for _ in range(f["n"]):
                put(per_row)

    for f in fams:
        if not fams:
            break
        if st["y"] > SAYFA_MM - 35:
            st["pages"] += 1
            st["y"] = 0.0
        if f["sablon"] == "liste":
            put(12 if (f["n"] <= 3 and f["gorsel_kurali"] == "aile") else 24)
            put(5)
            table_rows(f, 5.2)
            gap(5)
        elif f["sablon"] == "vitrin":
            put(30)
            if f["alts"]:
                for a in f["alts"]:
                    put(6.5)
                    for _ in range(math.ceil(a / 2)):
                        put(16)
            else:
                for _ in range(math.ceil(f["n"] / 2)):
                    put(16)
            gap(5)
        else:
            put(62)
            for _ in range(2):  # teknik özellikler + ambalaj ve lojistik
                put(6)
                put(5)
                table_rows(f, 5.2)
            gap(8)
    return st["pages"] if fams else 0


def page_estimate(fams):
    liste = sum(len(all_rows(f)) for f in fams if f["sablon"] == "liste")
    vitrin = sum(len(all_rows(f)) for f in fams if f["sablon"] == "vitrin")
    teknik = sum(1 for f in fams if f["sablon"] == "teknik")
    pages = math.ceil(liste / LISTE_SATIR_SAYFA) + math.ceil(vitrin / VITRIN_HUCRE_SAYFA) \
        + math.ceil(teknik / TEKNIK_AILE_SAYFA) + 1
    return liste, vitrin, teknik, pages


def md_escape(s):
    return (s or "").replace("|", "\\|")


def build_report(meta, bolumler, all_fams, placed, excluded, rule_count, doubtful, empty_leaves,
                 cfg, tree, builder):
    L = []
    w = L.append
    w("# Katalog yapısı raporu\n")
    w("`scripts/yapi_kur.py` tarafından üretildi. Kaynak: `veri/katalog.json` (koleksiyonlar ürünlerin kendi alanından), "
      "`site_menu.txt`, `tur_esleme.json` (yalnız ipucu).\n")

    w("## 1. Toplamlar\n")
    w("- Yerleşen ürün: **%d**, dışlanan: **%d**, satır: **%d**, aile: **%d** (%d bölüm, %d grup, %d yaprak)"
      % (meta["urun_yerlesen"], meta["urun_dislanan"], meta["satir"], meta["aile"], meta["bolum"],
         meta["grup"], meta["yaprak"]))
    w("- Şablon: " + ", ".join("%s %d" % kv for kv in meta["aile_sablon"].items()))
    w("- Aile türü: " + ", ".join("%s %d" % kv for kv in meta["aile_turu"].items())
      + " (kardes = tek satırlı kardeşlerden, coklu_satir = çok satırlı ürünün kendisi, karma = yaprakta artan tekler, "
        "tekil = yaprakta tek kalan ürün, marka_koleksiyonu = aynı markanın küçük ailelerinin alt gruplu birleşimi, "
        "kaplama_birlesik = yalnız kaplama/malzemesi farklı, teknik tablosu aynı ekipmanlar)\n")
    w("**Satır temsili:** Bir ailenin satırları = `satirlar` + `alt_gruplar[].satirlar`. Alt grubu olan ailede `satirlar` boştur; "
      "alt grup = `{baslik, gorsel, aciklama, satirlar}` (sayfada kalın alt başlık satırı, ardından varyant satırları). "
      "Alt grubu olmayan ailede `alt_gruplar` boş listedir. Satır sayısı kontrolü bu birleşik listeyle yapılır.\n")
    w("| # | Bölüm | Ürün | Satır | Aile | Liste satır | Vitrin hücre | Teknik aile | Tahmini sayfa |")
    w("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    tot_pages = 0
    for b in bolumler:
        fams = [f for (bb, _, _, f) in all_fams if bb is b]
        prods = {r["handle"] for f in fams for r in all_rows(f)}
        rows = sum(len(all_rows(f)) for f in fams)
        li, vi, te, pg = page_estimate(fams)
        tot_pages += pg
        w("| %s | %s | %d | %d | %d | %d | %d | %d | %d |" % (b["no"], b["ad"], len(prods), rows, len(fams), li, vi, te, pg))
    w("\n**Sayfa tahmini (kaba): %d iç sayfa + %d ön/arka = ~%d sayfa.** Hesap: liste %d satır/sayfa, vitrin %d hücre/sayfa, "
      "teknik %d aile/sayfa, her bölüme +1 açılış; aile başlıkları ve yarım kalan sayfalar hesaba katılmadı, gerçek sayı %%10-20 fazla çıkabilir.\n"
      % (tot_pages, ON_ARKA_SAYFA, tot_pages + ON_ARKA_SAYFA, LISTE_SATIR_SAYFA, VITRIN_HUCRE_SAYFA, TEKNIK_AILE_SAYFA))

    k = meta.get("kontrol") or {}
    w("**Dışlanan ürün yok.** Kontrol: ürün girdi %s = yerleşen %s (tek ailede %s); satır girdi %s = çıktı %s "
      "(satırı olmadığı için eklenen %s) → %s\n" % (k.get("urun_girdi"), k.get("urun_yerlesen"), k.get("urun_tek_ailede"),
                                              k.get("satir_girdi"), k.get("satir_cikti"), k.get("satir_eklenen"),
                                              "tamam" if k.get("tamam") else "ONARILDI, uyarılara bakın"))
    uy = meta.get("uyarilar") or []
    w("**Uyarılar (%d):** " % len(uy) + ("; ".join("%s%s" % (("`%s`: " % u["handle"]) if u.get("handle") else "",
                                                             md_escape(u["neden"])) for u in uy[:40]) or "yok") + "\n")

    w("## 2. Yerleşim kuralları (öncelik tablosu)\n")
    w("Bir ürün için ilk uyan kural kazanır; ürün tek yere konur, uyduğu diğer menü yaprakları `diger_yerler`'de tutulur.\n")
    w("| Öncelik | Kural | Ürün |")
    w("|---|---|---:|")
    grp = Counter()
    for r, n in rule_count.items():
        grp[r.split(":")[0].split(" #")[0].split(" (")[0].split(" →")[0].strip()] += n
    names = OrderedDict([
        ("2 baskılı", "Başlık/tür/etiket 'Baskılı' içeriyor → Baskılı Ürünler (önce o bölümdeki koleksiyon, yoksa anahtar kelime)"),
        ("3 anahtar", "`anahtar_kurallari`: tür + başlık kelimesi (sırayla, ilk uyan)"),
        ("4 tür (zorla)", "`turler[tür].zorla=true`: sitenin koleksiyonu karışık olan türler, doğrudan türün yaprağı"),
        ("5 koleksiyon", "Koleksiyon yaprakları içinden türün ana grubundakiler: türün yaprağı varsa o, yoksa en dar koleksiyon"),
        ("6 tür (varsayılan)", "Koleksiyonu türün ana grubunda değilse ya da hiç yoksa türün yaprağı"),
        ("7 koleksiyon", "Türün kuralı yok: en dar koleksiyonun yaprağı"),
        ("8 tür çoğunluğu", "Kural ve koleksiyon yok: aynı türdeki ürünlerin en çok bulunduğu yaprak"),
        ("9 marka çoğunluğu", "Tür de tanınmıyor: aynı markanın ürünlerinin en çok bulunduğu yaprak"),
        ("10 diğer ürünler", "Hiç ipucu yok: en benzer bölümde \"Diğer ürünler\" yaprağı, yoksa son bölüm \"Diğer\""),
    ])
    for k, desc in names.items():
        w("| %s | %s | %d |" % (k.split(" ")[0], desc, grp.get(k, 0)))
    w("\nEşitlikte: en az ürünlü (en dar) koleksiyon, sonra menü sırası. Aynı koleksiyon menüde iki yaprağa bağlıysa (ör. "
      "`pasta-malzemeleri`, `cop-torbasi`, `kagit-havlular`) menüde önce gelen yaprak birincildir.\n")
    w("### tur_esleme.json kullanımı\n")
    other = [(r, n) for r, n in rule_count.items() if not r.startswith("4 ")]
    w("| Kural | Ürün |")
    w("|---|---:|")
    for r, n in sorted(other, key=lambda x: x[0]):
        w("| %s | %d |" % (md_escape(r), n))
    zorla = sorted(((r.split(": ", 1)[1], n) for r, n in rule_count.items() if r.startswith("4 ")), key=lambda x: -x[1])
    w("\n**Tür (zorla)**, %d tür / %d ürün: %s\n" % (len(zorla), sum(n for _, n in zorla),
                                                     ", ".join("%s %d" % kv for kv in zorla)))
    w("Koleksiyonu karışık sayılıp şüphe hesabında yok sayılan koleksiyonlar: %s\n"
      % ", ".join("`%s`" % c for c in cfg.get("karisik_koleksiyonlar", {}).get("liste", [])))
    w("### Menü düzeltmesi\n")
    for d in cfg["menu_duzeltmeleri"]:
        w("- %s → `%s`. %s" % (d.get("yaprak"), d.get("koleksiyon"), d.get("neden") or ""))
    w("\n### Eklenen (menüde olmayan) düğümler\n")
    leaf_count = Counter(p["_leaf"] for p in placed)
    for d in cfg["eklenen_dugumler"]:
        t, m, l = d["yol"].split(SEP)
        mid_new = tree.get(t, {}).get(m, {}).get("eklenen")
        w("- %s > %s%s > **%s** (%d ürün)%s" % (t, m, " *(grup da eklendi)*" if mid_new else "", l,
                                                leaf_count.get(d["yol"], 0), (" — " + d["neden"]) if d.get("neden") else ""))
    w("\n### Boş kalan menü yaprakları (çıktıya alınmadı)\n")
    w(", ".join(e.split(SEP, 1)[1] for e in empty_leaves) + "\n")

    w("### Şüpheli yerleşimler\n")
    if len(doubtful) > 60:
        w("İlk 60 tanesi (toplam %d):\n" % len(doubtful))
    w("| handle | başlık | yer | neden |")
    w("|---|---|---|---|")
    for p, path, why in doubtful[:60]:
        w("| `%s` | %s | %s | %s |" % (p["handle"][:60], md_escape(p["title"][:60]), md_escape(path.split(SEP, 1)[1]), md_escape(why)))
    w("")

    w("## 3. Aileler\n")
    sizes = Counter()
    for (_, _, _, f) in all_fams:
        n = len(all_rows(f))
        sizes["1" if n == 1 else "2-3" if n <= 3 else "4-8" if n <= 8 else "9-20" if n <= 20 else "21-40" if n <= 40 else "41+"] += 1
    w("Satır sayısına göre aile dağılımı: " + ", ".join("%s satır: %d" % (k, sizes.get(k, 0)) for k in ["1", "2-3", "4-8", "9-20", "21-40", "41+"]) + "\n")
    w("### En büyük 15 aile\n")
    w("| Aile | Marka | Yaprak | Şablon | Satır |")
    w("|---|---|---|---|---:|")
    for (b, g, y, f) in sorted(all_fams, key=lambda x: -len(all_rows(x[3])))[:15]:
        w("| %s | %s | %s | %s | %d |" % (md_escape(f["baslik"]), f["marka"] or "—", y["ad"], f["sablon"], len(all_rows(f))))
    mixed = [(y, f) for (b, g, y, f) in all_fams if f["aile_turu"] == "karma"]
    w("\n### Karma (artan tekler) aileler: %d aile, %d satır\n" % (len(mixed), sum(len(f["satirlar"]) for _, f in mixed)))
    for y, f in sorted(mixed, key=lambda x: -len(x[1]["satirlar"]))[:8]:
        w("- **%s** (%d): %s" % (y["ad"], len(f["satirlar"]), "; ".join(md_escape(r["etiket"]) for r in f["satirlar"][:5]) + ("…" if len(f["satirlar"]) > 5 else "")))
    w("")

    w("## 4. Teknik tablo eşleşmesi\n")
    st = builder.spec_stats
    rows_tek = sum(1 for (_, _, _, f) in all_fams for r in all_rows(f) if r["teknik"])
    w("- `teknik` değeri olan satır: **%d**" % rows_tek)
    w("- Tablosu olduğu hâlde hiçbir sütuna eşleşmeyen satır: **%d**" % st["satir_eslesmedi"])
    w("- Sütun başlığı ne varyantla ne stok koduyla eşleşmediği için sütun sırasıyla eşlenen satır: **%d** (sütun ve satır sayısı eşit olan ürünlerde; kontrol edilmeli)" % st["sira_ile"])
    w("- Hiçbir satıra eşleşmeyen tablo sütunu: **%d**%s\n" % (
        st["sutun_eslesmedi"], (". Örnekler: " + "; ".join(md_escape(x) for x in st["sutun_ornek"][:10])) if st["sutun_ornek"] else ""))
    w("- Eşleme sırası: sütun başlığı = varyant adı → varyantın bir parçası → başlık varyant içinde geçiyor → aynı sayılar → "
      "sütunun sayıları varyantta sırayla geçiyor → sütun başlığı = stok kodu → tek sütun tüm satırlara.\n")

    w("## 5. Veri kalitesi notları\n")
    w("| Bölüm | Satır | SKU yok | Barkod yok | Koli içi yok |")
    w("|---|---:|---:|---:|---:|")
    for b in bolumler:
        rs = [r for (bb, _, _, f) in all_fams if bb is b for r in all_rows(f)]
        w("| %s | %d | %d | %d | %d |" % (b["ad"], len(rs), sum(1 for r in rs if not r["sku"]),
                                          sum(1 for r in rs if not r["barcode"]), sum(1 for r in rs if not r["caseSize"])))
    # yinelenen başlık ve SKU
    tcount = Counter(fold(p["title"]) for p in placed)
    dup_titles = sorted({p["title"] for p in placed if tcount[fold(p["title"])] > 1})
    sku_rows = defaultdict(list)
    for p in placed:
        for r in p["rows"]:
            if r.get("sku"):
                sku_rows[r["sku"]].append(p["handle"])
    dup_sku = [(s, hs) for s, hs in sku_rows.items() if len(hs) > 1]
    w("\n- Aynı başlıklı birden çok ürün (%d başlık): %s" % (len(dup_titles), "; ".join(dup_titles[:10])))
    w("- Birden çok satırda kullanılan SKU: %d SKU. Örnekler: %s" % (
        len(dup_sku), "; ".join("%s (%s)" % (s, ", ".join(sorted(set(h))[:2])) for s, h in sorted(dup_sku)[:8])))
    fixed = [(p["title"], p["_ct"]) for p in placed if p["_ct"] != re.sub(r"\s+", " ", p["title"]).strip()]
    w("- Başlığı bozuk görünen ve yalnız katalog için onarılan ürün: %d. Örnekler: %s" % (
        len(fixed), "; ".join("\"%s\" → \"%s\"" % (md_escape(a), md_escape(b)) for a, b in fixed[:6])))
    seo = [p for p in placed if len(p["title"]) > 70 or len(p["title"].split()) >= 12
           or re.search(r"(için|fiyat listesi|\bhediyeli\b)", tr_lower(p["title"]))]
    w("- SEO cümlesi gibi uzun başlıklar (%d): %s" % (len(seo), "; ".join("\"%s\"" % md_escape(p["title"]) for p in seo[:10])))
    seo_h = [p for p in placed if len(p["handle"]) > 80]
    w("- Handle'ı SEO cümlesi olan ürün (%d, başlıkları temiz): ör. `%s`" % (len(seo_h), seo_h[0]["handle"] if seo_h else ""))
    generic = sum(1 for p in placed if p["brand"] in builder.generic_brands)
    w("- Markası 'Alaçam Dağıtım' olan %d ürün katalogda markasız (`marka: null`) gösteriliyor." % generic)
    notype = [p["handle"] for p in placed if not p["type"]]
    w("- Shopify türü boş ürün: %d (%s)." % (len(notype), ", ".join(notype[:8])))
    w("")
    round_report(w, builder, bolumler, all_fams)
    return "\n".join(L) + "\n"


def size_bucket(n):
    return "1" if n == 1 else "2-3" if n <= 3 else "4-8" if n <= 8 else "9-20" if n <= 20 else "21-40" if n <= 40 else "41+"


def old_pages(lites):
    li = sum(f["n"] for f in lites if f["sablon"] == "liste")
    vi = sum(f["n"] for f in lites if f["sablon"] == "vitrin")
    te = sum(1 for f in lites if f["sablon"] == "teknik")
    return math.ceil(li / LISTE_SATIR_SAYFA) + math.ceil(vi / VITRIN_HUCRE_SAYFA) + math.ceil(te / TEKNIK_AILE_SAYFA) + 1


def family_text(f, max_alt=4, max_rows=3):
    out = ["%s  [%s, %s%s, %d satır]" % (f["baslik"], f["sablon"], f["aile_turu"],
                                         (", marka: " + f["marka"]) if f["marka"] else "", len(all_rows(f)))]
    if f["alt_gruplar"]:
        for g in f["alt_gruplar"][:max_alt]:
            out.append("  ▸ " + g["baslik"])
            for r in g["satirlar"][:max_rows]:
                out.append("      " + r["etiket"] + ((" / " + r["alt_etiket"]) if r["alt_etiket"] else ""))
        if len(f["alt_gruplar"]) > max_alt:
            out.append("  … +%d alt grup" % (len(f["alt_gruplar"]) - max_alt))
    else:
        for r in f["satirlar"][:5]:
            out.append("    " + r["etiket"] + ((" / " + r["alt_etiket"]) if r["alt_etiket"] else ""))
    return out


def round_report(w, builder, bolumler, all_fams):
    sim_before, sim_after = builder.sims
    w("## 6. Bu tur: parçalanmanın azaltılması\n")
    before = [f for _, fs, _ in sim_before for f in fs]
    after = [lite(f) for (_, _, _, f) in all_fams]
    w("- Aile sayısı: önce **%d**, sonra **%d** (aile başı bloğu sayısı kadar azaldı)." % (len(before), len(after)))
    keys = ["1", "2-3", "4-8", "9-20", "21-40", "41+"]
    cb, ca = Counter(size_bucket(f["n"]) for f in before), Counter(size_bucket(f["n"]) for f in after)
    w("- Satır sayısına göre dağılım (önce → sonra): " + ", ".join("%s: %d → %d" % (k, cb[k], ca[k]) for k in keys))
    sb = Counter(f["sablon"] for f in before)
    sa = Counter(f["sablon"] for f in after)
    w("- Şablon (önce → sonra): " + ", ".join("%s %d → %d" % (k, sb[k], sa[k]) for k in ["liste", "vitrin", "teknik"]) + "\n")
    w("### Sayfa tahmini (akış simülasyonu)\n")
    w("Ölçüler: 273 mm kullanılabilir sütun; liste aile başı 24 mm (≤3 satır ve tek görsel ise 12 mm), tablo başlığı 5, satır 5,2, "
      "alt grup başlığı 6,5, aile sonrası 5 mm; vitrin başı 30 mm + iki sütun hücre çifti 16 mm; teknik 62 mm görsel + "
      "(6 + 5 + 5,2×satır) teknik tablo + aynısı ambalaj tablosu + 8 mm; aile başı sayfanın son 35 mm'sinde başlamaz; "
      "yaprak sayfa kırmaz; her bölüm 1 açılış sayfası + yeni sayfa; +6 ön/arka.\n")
    w("| Bölüm | Eski yöntem (satır/sayfa) | Simülasyon, bu turdan önce | Simülasyon, bu turdan sonra |")
    w("|---|---:|---:|---:|")
    tb = ta = to = 0
    for (name, fb, pb), (_, fa, pa) in zip(sim_before, sim_after):
        op = old_pages(fb)
        tb, ta, to = tb + pb, ta + pa, to + op
        w("| %s | %d | %d | %d |" % (name, op, pb, pa))
    w("| **Toplam (+6 ön/arka)** | **%d** | **%d** | **%d** |\n" % (to + ON_ARKA_SAYFA, tb + ON_ARKA_SAYFA, ta + ON_ARKA_SAYFA))
    w("Not: simülasyon aile başlarının, alt başlıkların ve sayfa sonu boşluklarının maliyetini sayar; eski yöntem saymıyordu. "
      "Bu yüzden simülasyon eski yöntemden yüksek çıkabilir; bu turun etkisi 'önce → sonra' sütunlarında okunmalı.\n")

    log = builder.log
    w("### Marka koleksiyonları (%d)\n" % len(log["koleksiyon"]))
    w("Kural: bir yaprakta aynı markanın ≥3 küçük (≤4 satır) ve aynı şablonlu ailesi tek aileye alt grup olarak toplanır; "
      "≥5 satırlı aileler ayrı kalır; marka ya da şablon karışmaz; 45 satırı aşan koleksiyon `tur_esleme.json > aile > "
      "marka_koleksiyonu > bolme` anahtarlarıyla bölünür.\n")
    w("| Koleksiyon | Yaprak | Şablon | Alt grup | Satır |")
    w("|---|---|---|---:|---:|")
    for path, title, sab, subs, n in log["koleksiyon"]:
        w("| %s | %s | %s | %d: %s | %d |" % (md_escape(title), path.split(SEP)[-1], sab, len(subs),
                                             md_escape("; ".join(subs[:6]) + ("…" if len(subs) > 6 else "")), n))
    if log["bolunemedi"]:
        w("\n45 satırı aşıp bölme anahtarı olmadığı için bütün bırakılanlar: " +
          "; ".join("%s / %s (%d satır)" % (p.split(SEP)[-1], m, n) for p, m, n in log["bolunemedi"]))
    w("\n### Kaplama varyantları (Ekipman)\n")
    w("Birleşen (%d):\n" % len(log["kaplama_birlesti"]))
    for path, title, subs, n in log["kaplama_birlesti"]:
        w("- **%s** ← %s (%d satır)" % (title, ", ".join(subs), n))
    w("\nBirleşmeyen (%d):\n" % len(log["kaplama_ayri"]))
    for path, title, why in log["kaplama_ayri"]:
        w("- %s — %s" % (title, why))
    w("\n### Aynı başlıklar\n")
    for path, title, k, n in log["ayni_baslik"]:
        w("- Birleşti: \"%s\" (%d aile → 1, %d satır), %s" % (title, k, n, path.split(SEP)[-1]))
    for path, title, subs in log["ayni_baslik_koleksiyon"]:
        w("- Koleksiyonla aynı başlıklı aile alt grup oldu: \"%s\" ← %s" % (title, ", ".join(subs)))
    for path, old, new in log["ayirt"]:
        w("- Ayırt edildi (şablon farklı): \"%s\" → \"%s\"" % (old, new))
    w("\n### Başlık düzeni\n")
    w("Başlıklar cümle düzeninde: ilk kelime, baştaki marka, kısaltmalar, rakamlı kelimeler ve `veri/kaynak/baslik_kelimeleri.json` "
      "içindeki özel adlar (%d ifade) büyük harfini korur; tanımlayıcılar (%d kelime) Türkçe küçük harfe iner (İ→i, I→ı)."
      % (len(builder.ozel), len(builder.tanim)))
    if builder.unclassified:
        w(" Listelerde olmayan ve küçültülen kelimeler: " + ", ".join("%s (%d)" % kv for kv in builder.unclassified.most_common(20)))
    w("\nSıralama: ölçü etiketleri sayısal miktara göre (\"N x M g\" toplam miktara, sonra N'ye göre), ad etiketleri Türk "
      "alfabesine göre; yaprak içinde aileler başlığa göre alfabetik, \"Diğer …\" karma aile en sonda.\n")
    round3_report(w, builder, all_fams)
    w("### Örnekler\n")
    picks = []
    for want in ["Doğuş siyah çayları — demlik poşet", "Eska flat bottom torbalar — pocket kilitli", "Pro Plus hibrit Smart çay makinesi",
                 "Rubikap kokteyl bardakları", "Monin şurupları, 700 ml", "Tek duvarlı karton bardaklar"]:
        f = next((f for (_, _, _, f) in all_fams if f["baslik"] == want), None)
        if f:
            picks.append(f)
    w("```")
    for f in picks:
        w("\n".join(family_text(f)))
        w("")
    w("```\n")


def round3_report(w, builder, all_fams):
    log = builder.log
    w("\n## 7. 3. tur: eksenler, tablo temizliği, tek satırlılar\n")
    fam_ax = sum(1 for (_, _, _, f) in all_fams if f["eksenler"])
    alt_ax = sum(1 for (_, _, _, f) in all_fams for g in f["alt_gruplar"] if g.get("eksenler"))
    w("- **Eksenler (`eksenler`, satırda `eksen`):** %d aile + %d alt grup eksen aldı; seçenek adları katalog.json'daki "
      "seçeneklerden, değerler satır sıralama kuralıyla. Varyant adı seçeneklere güvenilir biçimde bölünemediği için "
      "eksensiz bırakılan: %d. `Adet` seçeneği miktar değil gerçek bir eksen olduğunda (ör. 50 kg / 100 kg) "
      "eksen adı `Ağırlık` yazıldı." % (fam_ax, alt_ax, len(log["eksen_yok"])))
    for path, title, names, n in sorted(log["eksen_var"], key=lambda x: -x[3])[:6]:
        w("  - %s: %s (%d satır)" % (title, " × ".join(names), n))
    w("- **Boy sırası:** boy kelimeleriyle başlayan etiketler Mini < Küçük < Orta < Büyük < Battal < Jumbo ve "
      "XS < S < M < L < XL < XXL sırasıyla dizilir; baştaki sayı sayısal sıralanır (1 Demlikli < 2 Demlikli).")
    w("- **Şablonu farklı aynı başlıklı aileler (\"— diğer ürünler\" / \"— demlik poşet\" ekleri kaldırıldı):**")
    for path, title, s_koleksiyon, s_diger, s_son, n1, n2 in log["sablon_birlesti"]:
        w("  - \"%s\": koleksiyon %s (%d satır) + aynı başlıklı %s aile (%d satır) → tek aile, şablon %s, "
          "eski aile alt grup oldu." % (title, s_koleksiyon, n1, s_diger, n2, s_son))
    for path, old, new in log["ayirt"]:
        w("  - Ortak içerikle adlandırıldı: \"%s\" → \"%s\"" % (old, new))
    w("- **Teknik değerler:** birimler ayrık ve standart (mm, cm, g, kg, ml, L, kW, W, V, A), ölçü ayırıcı ×, metin değerin "
      "ilk harfi büyük; etiketler cümle düzeninde (Max. → Maks.); aynı sütunda birimli değerlerin hepsi aynı birimdeyse "
      "çıplak sayılara o birim eklendi.")
    w("- **Tablodan çıkarılan sütunlar:** uzun serbest metin (medyan > 24 karakter; metin satırda `not` anahtarına "
      "taşındı) %d; satır etiketini tekrar eden %d." % (len(log["sutun_uzun"]), len(log["sutun_tekrar"])))
    for path, title, col in log["sutun_uzun"][:4]:
        w("  - uzun metin: %s / %s" % (title, col))
    for path, title, col in log["sutun_tekrar"][:4]:
        w("  - tekrar: %s / %s" % (title, col))
    singles = [f for (_, _, _, f) in all_fams if len(all_rows(f)) == 1]
    w("- **Tek satırlı aileler:** %d yaprakta 2+ tek satırlı aile vardı ve \"Diğer …\" ailesine toplandı. Kalan %d tek satırlı "
      "ailenin her biri kendi yaprağındaki tek tek-satırlı aile; kurala göre yerinde kaldı.\n"
      % (len(log["tekiller"]), len(singles)))


def print_examples(all_fams):
    want = ["monin", "karton bardak", "rubikap-polikarbonat-tabak-kapagi-16-17-cm-32-cm", "rubikap-ekon-kumlu-bardak",
            "eko-bakir-cay-kazani-pleytli", "seker hamur", "dogus", "cook streç", "cook-strec"]
    for (b, g, y, f) in all_fams:
        hay = fold(f["baslik"] + " " + " ".join(r["handle"] for r in f["satirlar"][:3]))
        if any(fold(x) in hay for x in want):
            print("\n[%s > %s > %s] %s | marka=%s | %s/%s | %d satır | id=%s" % (
                b["ad"], g["ad"], y["ad"], f["baslik"], f["marka"], f["sablon"], f["gorsel_kurali"], len(f["satirlar"]), f["id"]))
            if f["aciklama"]:
                print("   açıklama:", f["aciklama"])
            if f["ozellikler"]:
                print("   özellik:", "; ".join("%s=%s" % (o["etiket"], o["deger"]) for o in f["ozellikler"]))
            if f["tablo_sutunlari"]:
                print("   sütunlar:", f["tablo_sutunlari"])
            for r in f["satirlar"][:8]:
                print("   - %s%s%s" % (r["etiket"], (" / " + r["alt_etiket"]) if r["alt_etiket"] else "",
                                       ("  " + json.dumps(r["teknik"], ensure_ascii=False)[:110]) if r["teknik"] else ""))
            if len(f["satirlar"]) > 8:
                print("   … +%d" % (len(f["satirlar"]) - 8))


if __name__ == "__main__":
    main(show_examples="--ornek" in sys.argv)
