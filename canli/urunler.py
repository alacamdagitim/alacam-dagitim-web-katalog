"""Shopify ürünlerini katalogun normalleştirilmiş ürün biçimine çevirir (veri/katalog.json ile aynı biçim).

Girdi ("ham ürün", canli/shopify.py ve fixturden() aynı biçimi üretir):
  {id, handle, title, vendor, productType, tags[], descriptionHtml, onlineStoreUrl, images[url],
   options[{name, position}], variants[{id, sku, barcode, title, options[değer1, değer2, ...], image, grams}],
   collections[{handle, title}]}

Satır kuralları eski alacam-katalog uygulamasının lib/catalog.cjs > parseProduct() kurallarıdır:
  - "Adet" / "Miktar" / "Paket Seçimi" seçeneği satır üretmez; değeri paket içi (packSize) ya da koli içi
    (caseSize) olur. Koli varyantı açıklamadaki koli içi miktarıyla ya da "1 Koli (150 Adet)" değeriyle tanınır.
  - Koli içi, birim ve koli barkodu açıklamadaki tablolardan / metinden okunur.
  - Ürünün varyantı yoksa tek satır üretilir. Hiçbir ürün atlanmaz.
Teknik tablo, madde işaretleri ve açıklama scripts/veri_birlestir.py > parse_body() kurallarıdır.

Yalnızca standart kütüphane; ağ ve dosya yazımı yok (kutu ölçüleri CSV'si varsa okunur).
"""
import csv
import html
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORE = "https://alacamdagitim.com"
KUTU_CSV = ROOT / "veri" / "kutu_olculeri.csv"


# ------------------------------------------------------------------------------------------------
# Metin yardımcıları
# ------------------------------------------------------------------------------------------------
def fold(s):
    """JS: toLocaleLowerCase('tr').replaceAll('ı','i').normalize('NFD') + işaretleri at."""
    s = str(s or "").replace("I", "ı").replace("İ", "i").lower().replace("ı", "i")
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def _fold_b(s):
    """veri_birlestir.fold: büyük/küçük ve Türkçe harfleri sadeleştirir."""
    s = (s or "").replace("İ", "i").replace("I", "ı").lower()
    return s.translate(str.maketrans("çğıöşü", "cgiosu")).strip()


def _text(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ")


def _clean(s):
    return re.sub(r"\s+", " ", s).strip()


def plain_text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", fragment or "")).replace("\xa0", " ")).strip()


def _str(v):
    if v is None:
        return None
    s = str(v).strip()
    return s or None


# ------------------------------------------------------------------------------------------------
# Açıklama: metin, madde işaretleri, teknik tablo (veri_birlestir.parse_body)
# ------------------------------------------------------------------------------------------------
def parse_body(body):
    body = body if isinstance(body, str) else ""
    body = re.sub(r"<style.*?</style>", "", body, flags=re.S | re.I)
    specs = None
    m = re.search(r"<table[^>]*product-specs-table[^>]*>(.*?)</table>", body, flags=re.S | re.I)
    if m:
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), flags=re.S | re.I):
            cells = [_clean(_text(c)) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S | re.I)]
            if cells:
                rows.append(cells)
        if rows:
            head, rest = rows[0], rows[1:]
            if _fold_b(head[0]) == "ozellik" and len(head) > 1:
                specs = {"columns": head[1:], "rows": [{"label": r[0], "values": r[1:]} for r in rest]}
            else:
                specs = {"columns": [], "rows": [{"label": r[0], "values": r[1:]} for r in rows]}
        body = body[: m.start()] + body[m.end():]
    bullets = [_clean(_text(li)) for li in re.findall(r"<li[^>]*>(.*?)</li>", body, flags=re.S | re.I)]
    bullets = [b for b in bullets if b]
    no_lists = re.sub(r"<(ul|ol)[^>]*>.*?</\1>", "", body, flags=re.S | re.I)
    paras = [_clean(_text(p)) for p in re.split(r"</p>|\n\s*\n", no_lists)]
    desc = " ".join(p for p in paras if p)
    return _clean(desc), bullets, specs


# ------------------------------------------------------------------------------------------------
# Miktar ve koli bilgisi (catalog.cjs)
# ------------------------------------------------------------------------------------------------
def amount(value):
    digits = re.sub(r"[.\s]", "", str(value if value is not None else "").strip())
    if re.fullmatch(r"\d{1,7}", digits) and int(digits) > 0:
        return int(digits)
    return None


def option_amount(value):
    a = amount(value)
    if a is not None:
        return a
    m = re.match(r"^([\d.]+)\s*(?:adet|paket|rulo|kutu)\b", str(value if value is not None else ""), flags=re.I)
    return amount(m.group(1)) if m else None


def image_url(value, width="180"):
    if not value or not isinstance(value, str):
        return None
    v = value.strip()
    if v.startswith("//"):
        v = "https:" + v
    elif v.startswith("/"):
        v = STORE + v
    m = re.match(r"^https://(cdn\.shopify\.com|alacamdagitim\.com)/", v)
    if not m:
        return None
    v = re.sub(r"([?&])width=[^&#]*&?", r"\1", v).rstrip("?&")
    return v + ("&" if "?" in v else "?") + "width=" + width


def _barcode_columns(rows):
    by_label = {}
    for r in rows:
        if not r:
            continue
        by_label[re.sub(r"\s*:\s*$", "", fold(r[0] or ""))] = r[1:]
    skus = by_label.get("stok kodu") or []
    barcode = by_label.get("urun barkodu") or []
    case_barcode = by_label.get("koli barkodu") or []

    def digits(v):
        return v if re.fullmatch(r"\d{8,14}", v or "") else None

    out = {}
    for i, sku in enumerate(skus):
        if not sku or skus.count(sku) > 1:
            continue
        regular = digits(barcode[i]) if len(barcode) == len(skus) else None
        box = digits(case_barcode[i]) if len(case_barcode) == len(skus) else None
        if regular or box:
            out[sku] = {"regular": regular, "box": box}
    return out


def packaging_info(body):
    sizes, barcodes, unit = [], {}, "adet"
    body = body if isinstance(body, str) else ""
    for table in re.findall(r"<table\b[^>]*>([\s\S]*?)</table>", body, flags=re.I):
        rows = [[plain_text(c) for c in re.findall(r"<t[hd]\b[^>]*>([\s\S]*?)</t[hd]>", tr, flags=re.I)]
                for tr in re.findall(r"<tr\b[^>]*>([\s\S]*?)</tr>", table, flags=re.I)]
        for sku, codes in _barcode_columns(rows).items():
            barcodes[sku] = None if sku in barcodes else codes
        for r in rows:
            if not r:
                continue
            heading = fold(r[0] or "")
            if not re.fullmatch(r"koli(?: ici(?: (?:adet|satis birimi|miktar))?)?\s*:?", heading):
                continue
            if "satis birimi" in heading:
                unit = "birim"
            for v in r[1:]:
                s = option_amount(v)
                if s and s not in sizes:
                    sizes.append(s)
    desc = fold(plain_text(body))
    m = re.search(r"\bkoli ici(?:\s+adet)?\s*[:=]?\s*([\d.]+)\s*(?:adet|paket|rulo|kutu)\b", desc)
    if m and amount(m.group(1)) and amount(m.group(1)) not in sizes:
        sizes.append(amount(m.group(1)))
    return sizes, unit, barcodes


QTY_RE = re.compile(r"^(adet|miktar|paket secimi)$")


def satirlar(p):
    """Ham ürün -> satır listesi (lib/catalog.cjs parseProduct)."""
    options = [o for o in (p.get("options") or []) if isinstance(o, dict)]
    q_idx = next((i for i, o in enumerate(options) if QTY_RE.match(fold(o.get("name")))), -1)
    q_opt = options[q_idx] if q_idx >= 0 else None
    sizes, unit, barcodes = packaging_info(p.get("descriptionHtml"))
    groups = {}
    order = []
    for v in p.get("variants") or []:
        if not isinstance(v, dict):
            continue
        values = list(v.get("options") or [])[:max(3, len(options))]
        quantity = values[q_idx] if 0 <= q_idx < len(values) else None
        quantity = None if quantity is None else str(quantity)
        count = option_amount(quantity)
        fq = fold(quantity or "")
        m = re.match(r"^([\d.]+)\s*adet$", fq)
        piece = amount(m.group(1)) if m else None
        if piece is None and unit == "adet" and q_opt and fold(q_opt.get("name")) == "adet":
            piece = amount(quantity)
        ex = re.match(r"^(\d+)\s*koli(?:\s*\(\s*([\d.]+)\s*adet\s*\))?$", fq)
        opt_value = quantity if (quantity and (count or ex)) else None
        traits = []
        for i, val in enumerate(values):
            if val is None or val == "" or val == "Default Title" or (i == q_idx and opt_value):
                continue
            traits.append(str(val))
        key = tuple(traits)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append({
            "id": str(v.get("id") or ""), "count": count, "piece": piece,
            "ex_cases": amount(ex.group(1)) if ex else None,
            "ex_pieces": amount(ex.group(2)) if (ex and ex.group(2)) else None,
            "opt": opt_value, "barcode": _str(v.get("barcode")), "sku": _str(v.get("sku")),
            "image": v.get("image"), "grams": v.get("grams"),
        })
    title = str(p.get("title") or "")
    m = re.search(r"\b([\d.]+)\s*adet\b", title, flags=re.I)
    title_count = amount(m.group(1)) if m else None
    rows = []
    for key in order:
        vs = sorted(groups[key], key=lambda x: x["count"] if x["count"] is not None else float("inf"))
        box = next((x for x in vs if x["ex_cases"] == 1), None)
        if box is None:
            box = next((x for i, x in enumerate(vs) if x["count"] and x["count"] > 1 and x["count"] in sizes
                        and (len(vs) == 1 or i > 0)), None)
        if box is None:  # koli varyantının stok kodu tekinin kodu + "-N" (ör. IT1015 / IT1015-6)
            box = next((x for i, x in enumerate(vs) if i > 0 and x["count"] and x["count"] > 1 and x["sku"]
                        and any(y is not x and y["sku"] and x["sku"] == "%s-%d" % (y["sku"], x["count"]) for y in vs)),
                       None)
        base =next((x for x in vs if not x["ex_cases"] and x is not box), None)
        primary = base or box or vs[0]
        if box is not None and box["ex_pieces"] is not None:
            case_size = box["ex_pieces"]
        elif box is not None and box["count"] is not None:
            case_size = box["count"]
        else:
            case_size = sizes[0] if (len(groups) == 1 and len(sizes) == 1) else None

        def get_barcode(x):
            codes = barcodes.get(x["sku"]) if x["sku"] else None
            dc = None
            if codes:
                dc = codes.get("box") if x is box else codes.get("regular") if x is base else None
            return x["barcode"] or dc or None

        grams = primary.get("grams")
        try:
            grams = float(grams) if grams not in (None, "") and float(grams) > 0 else None
        except (TypeError, ValueError):
            grams = None
        if grams is not None and grams == int(grams):
            grams = int(grams)
        rows.append({
            "id": primary["id"] or str(p.get("id") or p.get("handle") or ""),
            "traits": " · ".join(key),
            "sku": primary["sku"],
            "barcode": get_barcode(primary),
            "caseBarcode": get_barcode(box) if box is not None else None,
            "packSize": (base["count"] or title_count or 1) if base is not None else 1,
            "caseSize": case_size,
            "caseUnit": unit if case_size else None,
            "image": image_url(primary["image"] or ((p.get("images") or [None])[0])),
            "gramsPerUnit": grams,
        })
    if not rows:  # varyantsız ürün: yine de tek satır
        rows.append({
            "id": str(p.get("id") or p.get("handle") or "0"), "traits": "", "sku": None, "barcode": None,
            "caseBarcode": None, "packSize": title_count or 1, "caseSize": sizes[0] if len(sizes) == 1 else None,
            "caseUnit": unit if len(sizes) == 1 else None, "image": image_url((p.get("images") or [None])[0]),
            "gramsPerUnit": None,
        })
    return rows


# ------------------------------------------------------------------------------------------------
# Kutu ölçüleri (isteğe bağlı CSV)
# ------------------------------------------------------------------------------------------------
def _num(s):
    s = (s or "").strip().replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return int(v) if v == int(v) else v


def kutu_olculeri(path=KUTU_CSV):
    """-> (stok_kodu, barkod, (handle, varyant)) sözlükleri. Dosya yoksa ya da okunamazsa boş."""
    by_sku, by_bc, by_hv = {}, {}, {}
    try:
        if not Path(path).exists():
            return by_sku, by_bc, by_hv
        with open(path, encoding="utf-8-sig", newline="") as fh:
            sample = fh.read(4096)
            fh.seek(0)
            delim = ";" if sample.count(";") >= sample.count(",") else ","
            for r in csv.DictReader(fh, delimiter=delim):
                box = {"dims_cm": (r.get("koli_ebati_cm") or "").strip() or None,
                       "gross_kg": _num(r.get("koli_brut_kg")),
                       "pallet_qty": _num(r.get("palet_ici"))}
                if not any(box.values()):
                    continue
                sku, bc = (r.get("stok_kodu") or "").strip(), (r.get("barkod") or "").strip()
                if sku:
                    by_sku.setdefault(sku, box)
                if bc:
                    by_bc.setdefault(bc, box)
                by_hv.setdefault(((r.get("handle") or "").strip(), (r.get("varyant") or "").strip()), box)
    except Exception:  # bozuk CSV katalogu durdurmaz
        return {}, {}, {}
    return by_sku, by_bc, by_hv


def _box_for(p_handle, r, olcu):
    by_sku, by_bc, by_hv = olcu
    box = None
    if r.get("sku"):
        box = by_sku.get(r["sku"])
    if box is None and r.get("barcode"):
        box = by_bc.get(r["barcode"])
    if box is None:
        box = by_hv.get((p_handle, r.get("traits") or ""))
    return dict(box) if box else {"dims_cm": None, "gross_kg": None, "pallet_qty": None}


# ------------------------------------------------------------------------------------------------
# Ürün
# ------------------------------------------------------------------------------------------------
def _url(p, handle):
    u = p.get("onlineStoreUrl")
    if isinstance(u, str) and u.startswith(STORE + "/"):
        return u.split("?")[0]
    return "%s/products/%s" % (STORE, handle)


def urun(p, olcu=None, kaynak="shopify"):
    handle = str(p.get("handle") or p.get("id") or "").strip()
    desc, bullets, specs = parse_body(p.get("descriptionHtml"))
    images = []
    for u in p.get("images") or []:
        if isinstance(u, dict):
            u = u.get("url") or u.get("src")
        if isinstance(u, str) and u and u not in images:
            images.append(u)
    rows = satirlar(p)
    olcu = olcu or ({}, {}, {})
    for r in rows:
        r["box"] = _box_for(handle, r, olcu)
    colls, seen = [], set()
    for c in p.get("collections") or []:
        if isinstance(c, dict) and c.get("handle") and c["handle"] not in seen:
            seen.add(c["handle"])
            colls.append({"handle": str(c["handle"]), "title": str(c.get("title") or c["handle"])})
    colls.sort(key=lambda c: c["handle"])
    tags = p.get("tags") or []
    if isinstance(tags, str):
        tags = tags.split(",")
    tags = list(dict.fromkeys(t.strip() for t in tags if isinstance(t, str) and t.strip()))
    return {
        "handle": handle,
        "title": str(p.get("title") or ""),
        "brand": str(p.get("vendor") or ""),
        "type": str(p.get("productType") or ""),
        "tags": tags,
        "collections": colls,
        "url": _url(p, handle),
        "image": images[0] if images else None,
        "images": images,
        "description": desc,
        "bullets": bullets,
        "specs": specs,
        "options": [str(o.get("name")) for o in (p.get("options") or [])
                    if isinstance(o, dict) and o.get("name") and o.get("name") != "Title"],
        "source": kaynak,
        "rows": rows,
    }


def normallestir(admin_urunleri, kaynak="shopify"):
    """Ham ürünler -> normalleştirilmiş ürünler. Bozuk bir kayıt atlanmaz; en azından iskelet olarak çıkar."""
    olcu = kutu_olculeri()
    out = []
    for i, p in enumerate(admin_urunleri or []):
        if not isinstance(p, dict):
            continue
        try:
            out.append(urun(p, olcu, kaynak))
        except Exception:
            h = str(p.get("handle") or p.get("id") or "urun-%d" % i)
            out.append({"handle": h, "title": str(p.get("title") or h), "brand": str(p.get("vendor") or ""),
                        "type": str(p.get("productType") or ""), "tags": [], "collections": [],
                        "url": "%s/products/%s" % (STORE, h), "image": None, "images": [], "description": "",
                        "bullets": [], "specs": None, "options": [], "source": kaynak,
                        "rows": [{"id": str(p.get("id") or h), "traits": "", "sku": None, "barcode": None,
                                  "caseBarcode": None, "packSize": 1, "caseSize": None, "caseUnit": None,
                                  "image": None, "gramsPerUnit": None,
                                  "box": {"dims_cm": None, "gross_kg": None, "pallet_qty": None}}],
                        "_hata": "normalleştirme"})
    return out


# ------------------------------------------------------------------------------------------------
# Mağazanın herkese açık /products.json biçimi (yerel çalışma ve yedek)
# ------------------------------------------------------------------------------------------------
def storefront_to_ham(sp, barkodlar=None, eksik_kodlar=None, koleksiyonlar=None):
    """Storefront ürünü -> ham ürün. barkodlar: varyant id -> barkod (storefront barkod vermez);
    eksik_kodlar: handle -> "SKU|..;Barkod|.." (sayfadan okunmuş); koleksiyonlar: handle -> [{handle,title}]."""
    barkodlar = barkodlar or {}
    opts = [{"name": o.get("name"), "position": o.get("position")} for o in sp.get("options") or [] if isinstance(o, dict)]
    variants = []
    for v in sp.get("variants") or []:
        vid = str(v.get("id"))
        variants.append({
            "id": vid, "sku": v.get("sku"), "barcode": v.get("barcode") or barkodlar.get(vid),
            "title": v.get("title"), "options": [v.get("option1"), v.get("option2"), v.get("option3")][:max(1, len(opts))],
            "image": (v.get("featured_image") or {}).get("src"), "grams": v.get("grams"),
        })
    codes = {}
    for part in ((eksik_kodlar or {}).get(sp.get("handle")) or "").split(";"):
        if "|" in part:
            k, val = part.split("|", 1)
            codes[k.strip()] = val.strip()
    if codes:
        qty = next((i for i, o in enumerate(opts) if QTY_RE.match(fold(o.get("name")))), -1)
        keys = {tuple(x for i, x in enumerate(v["options"]) if i != qty and x not in (None, "Default Title"))
                for v in variants}
        for v in variants:
            if not v["sku"] and codes.get("SKU"):
                v["sku"] = codes["SKU"]
            unit_variant = qty < 0 or (option_amount(v["options"][qty] if qty < len(v["options"]) else None) or 1) <= 1
            if not v["barcode"] and codes.get("Barkod") and len(keys) == 1 and unit_variant:
                v["barcode"] = codes["Barkod"]
    tags = sp.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]
    return {
        "id": str(sp.get("id")), "handle": sp.get("handle"), "title": sp.get("title"),
        "vendor": sp.get("vendor"), "productType": sp.get("product_type"), "tags": tags,
        "descriptionHtml": sp.get("body_html"),
        "onlineStoreUrl": "%s/products/%s" % (STORE, sp.get("handle")),
        "images": [i.get("src") for i in sp.get("images") or [] if isinstance(i, dict) and i.get("src")],
        "options": opts, "variants": variants,
        "collections": (koleksiyonlar or {}).get(sp.get("handle"), []),
    }


def fixturden(storefront_products, barkodlar=None, eksik_kodlar=None, koleksiyonlar=None):
    ham = [storefront_to_ham(sp, barkodlar, eksik_kodlar, koleksiyonlar)
           for sp in storefront_products or [] if isinstance(sp, dict)]
    return normallestir(ham, kaynak="fixtur")


def fixtur_ekleri(kaynak_dir=None):
    """Yerel fixtur dosyalarından ekler: snapshot barkodları, sayfadan okunmuş kodlar, koleksiyon üyelikleri.
    Dosya yoksa boş döner (yalnızca yerelde kullanılır)."""
    import json
    d = Path(kaynak_dir or (ROOT / "veri" / "kaynak"))
    barkodlar, eksik, koll = {}, {}, {}
    try:
        snap = json.load(open(d / "snapshot.json", encoding="utf-8"))
        for r in snap.get("rows", []):
            if r.get("barcode"):
                barkodlar.setdefault(str(r["id"]), r["barcode"])
            for v in r.get("variants") or []:
                if v.get("barcode"):
                    barkodlar[str(v["id"])] = v["barcode"]
    except (OSError, ValueError):
        pass
    try:
        eksik = json.load(open(d / "missing_codes.json", encoding="utf-8"))
    except (OSError, ValueError):
        pass
    try:
        members = json.load(open(d / "collection_members.json", encoding="utf-8"))
        for ch, c in members.items():
            for h in c.get("handles", []):
                koll.setdefault(h, []).append({"handle": ch, "title": c.get("title") or ch})
    except (OSError, ValueError):
        pass
    return {"barkodlar": barkodlar, "eksik_kodlar": eksik, "koleksiyonlar": koll}
