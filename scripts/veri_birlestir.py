"""Katalog veri setini oluşturur.

Kaynaklar (veri/kaynak/ altında):
  snapshot.json            alacam-katalog uygulamasının /api/catalog kaydı (toptan katalog satırları)
  products.json            mağazanın /products.json çıktısı (tüm ürünler, açıklama ve teknik tablolar)
  collection_members.json  koleksiyon -> ürün handle listesi
  missing_codes.json       toptan katalogda olmayan ürünlerin sayfadan okunan SKU/barkodları

Çıktı: veri/katalog.json ve veri/katalog_satirlar.csv
"""
import csv, html, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "veri" / "kaynak"
OUT = ROOT / "veri"
STORE = "https://alacamdagitim.com"
QTY_OPTIONS = {"adet"}


def fold(s):
    s = (s or "").replace("İ", "i").replace("I", "ı").lower()
    return s.translate(str.maketrans("çğıöşü", "cgiosu")).strip()


def text(fragment):
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ")


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


def parse_body(body):
    body = body or ""
    body = re.sub(r"<style.*?</style>", "", body, flags=re.S | re.I)
    specs = None
    m = re.search(r"<table[^>]*product-specs-table[^>]*>(.*?)</table>", body, flags=re.S | re.I)
    if m:
        rows = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1), flags=re.S | re.I):
            cells = [clean(text(c)) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr, flags=re.S | re.I)]
            if cells:
                rows.append(cells)
        if rows:
            head, rest = rows[0], rows[1:]
            if fold(head[0]) == "ozellik" and len(head) > 1:
                specs = {"columns": head[1:], "rows": [{"label": r[0], "values": r[1:]} for r in rest]}
            else:  # two-column key/value table
                specs = {"columns": [], "rows": [{"label": r[0], "values": r[1:]} for r in rows]}
        body = body[: m.start()] + body[m.end():]
    bullets = [clean(text(li)) for li in re.findall(r"<li[^>]*>(.*?)</li>", body, flags=re.S | re.I)]
    bullets = [b for b in bullets if b]
    no_lists = re.sub(r"<(ul|ol)[^>]*>.*?</\1>", "", body, flags=re.S | re.I)
    paras = [clean(text(p)) for p in re.split(r"</p>|\n\s*\n", no_lists)]
    desc = " ".join(p for p in paras if p)
    return clean(desc), bullets, specs


def codes_from(s):
    out = {}
    for part in (s or "").split(";"):
        if "|" in part:
            k, v = part.split("|", 1)
            out[k.strip()] = v.strip()
    return out


def rows_from_store(p, codes):
    """Toptan katalogda olmayan ürün için satırlar: miktar seçeneği satıra değil koli içine dönüşür."""
    opts = p["options"]
    qty_idx = next((i for i, o in enumerate(opts) if fold(o["name"]) in QTY_OPTIONS), None)
    groups = {}
    for v in p["variants"]:
        vals = [v.get(f"option{i + 1}") for i in range(len(opts))]
        key = tuple(x for i, x in enumerate(vals) if i != qty_idx and x != "Default Title")
        groups.setdefault(key, []).append(v)
    rows = []
    for key, vs in groups.items():
        qtys = []
        if qty_idx is not None:
            for v in vs:
                try:
                    qtys.append(int(str(v.get(f"option{qty_idx + 1}")).replace(".", "")))
                except ValueError:
                    pass
        first = vs[0]
        img = (first.get("featured_image") or {}).get("src") or (p["images"][0]["src"] if p["images"] else None)
        rows.append({
            "id": str(first["id"]),
            "traits": " · ".join(key),
            "sku": first.get("sku") or codes.get("SKU"),
            "barcode": codes.get("Barkod") if len(groups) == 1 else None,
            "caseBarcode": None,
            "packSize": min(qtys) if qtys else 1,
            "caseSize": max(qtys) if len(qtys) > 1 else None,
            "caseUnit": "adet" if len(qtys) > 1 else None,
            "image": img,
            "gramsPerUnit": first.get("grams") or None,
        })
    return rows


def main():
    snap = json.load(open(SRC / "snapshot.json"))
    store = json.load(open(SRC / "products.json"))
    members = json.load(open(SRC / "collection_members.json")) if (SRC / "collection_members.json").exists() else {}
    missing = json.load(open(SRC / "missing_codes.json"))

    coll_of = {}
    for ch, c in members.items():
        for h in c["handles"]:
            coll_of.setdefault(h, []).append(c["title"])

    snap_rows = {}
    for r in snap["rows"]:
        snap_rows.setdefault(r["handle"], []).append(r)

    products = []
    for p in store:
        h = p["handle"]
        desc, bullets, specs = parse_body(p.get("body_html"))
        if h in snap_rows:
            source = "toptan_katalog"
            rows = [{
                "id": r["id"], "traits": r.get("traits") or "", "sku": r.get("sku"), "barcode": r.get("barcode"),
                "caseBarcode": r.get("caseBarcode"), "packSize": r.get("quantity") or 1,
                "caseSize": r.get("caseSize"), "caseUnit": r.get("caseUnit"), "image": r.get("image"),
                "gramsPerUnit": None,
            } for r in snap_rows[h]]
        else:
            source = "magaza"
            rows = rows_from_store(p, codes_from(missing.get(h, "")))
        for r in rows:
            r["box"] = {"dims_cm": None, "gross_kg": None, "pallet_qty": None}  # kutu ölçüleri ayrıca eklenecek
        products.append({
            "handle": h,
            "title": p["title"],
            "brand": p["vendor"],
            "type": p["product_type"],
            "tags": p["tags"],
            "collections": sorted(set(coll_of.get(h, []))),
            "url": f"{STORE}/products/{h}",
            "image": p["images"][0]["src"] if p["images"] else None,
            "images": [i["src"] for i in p["images"]],
            "description": desc,
            "bullets": bullets,
            "specs": specs,
            "options": [o["name"] for o in p["options"] if o["name"] != "Title"],
            "source": source,
            "rows": rows,
        })

    meta = {
        "generatedFrom": {"snapshotSyncedAt": snap.get("syncedAt"), "storeProducts": len(store)},
        "productCount": len(products),
        "rowCount": sum(len(p["rows"]) for p in products),
    }
    OUT.mkdir(exist_ok=True)
    json.dump({"meta": meta, "products": products}, open(OUT / "katalog.json", "w"), ensure_ascii=False, indent=1)

    with open(OUT / "katalog_satirlar.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["handle", "urun", "marka", "tur", "varyant", "stok_kodu", "barkod", "koli_barkodu",
                    "paket_ici", "koli_ici", "koli_birim", "koli_ebati_cm", "koli_brut_kg", "palet_ici", "url", "gorsel"])
        for p in products:
            for r in p["rows"]:
                w.writerow([p["handle"], p["title"], p["brand"], p["type"], r["traits"], r["sku"] or "", r["barcode"] or "",
                            r["caseBarcode"] or "", r["packSize"] or "", r["caseSize"] or "", r["caseUnit"] or "",
                            "", "", "", p["url"], r["image"] or ""])
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
