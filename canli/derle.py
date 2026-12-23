"""Canlı katalog hattı: veri -> yapı -> sayfalar.

  veri_al()          Shopify (ortam değişkenleri varsa ve ulaşılabilirse) ya da veri/yedek/urunler.json
                     -> {urunler, kaynak: "shopify"|"yedek", zaman, surum, hata_kodu?}
  yapi(veri)         scripts/yapi_kur.yapi_kur — bölüm = Shopify ürün türü, grup = marka; veri sürümü başına önbellekli
  kitap(veri, tema, kapak, renk)  scripts/katalog_uret.kitap_uret(yapi, urunler, gorsel="cdn", tema=, kapak=, renk=)
  ornek(veri, tema, kapak, renk)  kitabın dört örnek sayfası (kapak, bant açılışı, içerik, sipariş): tasarım karşılaştırma sayfası
  bant(veri, n, tema, renk) scripts/web_uret.site_uret(..., tema=, renk=)["bant-N"] (harf bandı, 1–8)
  ana(veri, tema, renk), arama(veri), suz(veri), liste_css(veri, tema, renk), iletisim(veri), temalar(), secenekler()
Tema / kapak / renk verilmezse ya da bilinmiyorsa varsayılan seçim (scripts/katalog_uret.py, veri/kaynak/tasarim.json). Her
(tema, kapak, renk) bileşimi ayrı önbelleklenir.
fiyat=True (istekte ?f=1): fiyatlı düzen (kitap, ornek, ana, bant, liste_css): satırlı tablolarda boş fiyat sütunu, tek ürün
satırında fiyat yeri, matris yok. Fiyatın kendisini içermez; herkese açık düzenle aynı biçimde önbelleklenir, anahtarı ayrıdır.

Üreticiler (iş B) henüz yoksa ya da hata verirse küçük bir yedek üretici devreye girer; hiçbir fonksiyon
istisna fırlatmaz. Gizli değerler hiçbir çıktıya yazılmaz.
"""
import hashlib
import html
import json
import sys
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from canli import esitle, shopify, urunler as urun_mod  # noqa: E402

YEDEK = ROOT / "veri" / "yedek" / "urunler.json"
VERI_TTL = 60.0          # aynı süreç içinde Shopify'ı en fazla dakikada bir oku
VERI_TTL_GECICI = 10.0   # tam okuma sürerken sonraki adım daha erken başlayabilir
SURE = 22.0              # bir ?p=veri eşitleme adımının süre bütçesi (yanıt hızlı dönsün)
EKSIK_TARAMA = "eksik_tarama"            # Shopify taraması yarım geldi: önceki sağlam veri korunur, yanıt kısa önbelleklenir
EKSILME_EN_AZ, EKSILME_ORANI = 10, 0.01  # bir adımda bundan çok ürün eksilirse etkin ürün sayımıyla karşılaştırılır
SAYIM_PAYI, SAYIM_ORANI = 3, 0.005       # sayım ile tarama arasında olağan sayılan fark (ikisi arasında yapılan değişiklikler)

_kilit = threading.Lock()          # önbellek sözlükleri
_okuma_kilidi = threading.Lock()   # aynı anda tek Shopify okuması
_veri_onbellek = {"veri": None, "an": 0.0}
_son_shopify = {"veri": None, "an": 0.0}
_gorulen = {"veri": None, "an": 0.0}     # sayfa isteklerinin kendi ?p=veri önbelleğinden gördüğü son veri
_onbellek = OrderedDict()     # (tür, sürüm) -> sonuç
_son_durum = {}               # /api/durum için son okuma tanısı
TANI_ALANLARI = ("okuma_yolu", "taban", "sure_sn", "istek_sayisi", "tarama_urun", "dahil_urun", "kol_dilimi", "koleksiyon_ertelenen", "asamalar", "bekleme_sn", "butce",
                 "degisen_urun", "yeni_urun", "cikarilan", "koleksiyon_degisen", "getirilen", "getirme_istegi",
                 "bekleyen", "toplu", "denemeler", "son_hata_denemeleri", "eksilme_denetimi")


def simdi_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _surum(urunler):
    h = hashlib.sha256()
    h.update(json.dumps(urunler, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return h.hexdigest()[:16]


# ------------------------------------------------------------------------------------------------
# Veri
# ------------------------------------------------------------------------------------------------
def yedek_oku():
    """veri/yedek/urunler.json -> veri sözlüğü. Dosya okunamazsa boş ürün listesi (yine de katalog açılır)."""
    try:
        d = json.loads(YEDEK.read_text(encoding="utf-8"))
        urunler = d.get("urunler") if isinstance(d, dict) else d
        meta = d.get("meta", {}) if isinstance(d, dict) else {}
        if not isinstance(urunler, list):
            raise ValueError
        v = {"urunler": urunler, "kaynak": "yedek", "zaman": meta.get("zaman"), "yedek_kaynagi": meta.get("kaynak")}
        if isinstance(d, dict) and isinstance(d.get("esitleme"), dict):
            v["esitleme"] = d["esitleme"]   # canlı veriden alınmış kopya: artımlı eşitlemenin tabanı olabilir
        return v
    except (OSError, ValueError):
        return {"urunler": [], "kaynak": "yedek", "zaman": None, "hata_kodu": "yedek_okunamadi"}


def _gecerli_taban(v):
    return isinstance(v, dict) and isinstance(v.get("urunler"), list) and bool(v["urunler"])


def taban_sec(taban_fn=None):
    """Artımlı eşitlemenin tabanı: süreç içi son Shopify verisi -> kendi ?p=veri önbelleği -> yedek dosya.
    -> (taban, nereden)"""
    v = _son_shopify["veri"]
    if _gecerli_taban(v):
        return v, "surec"
    if taban_fn is not None:
        try:
            k = taban_fn()
        except Exception:  # noqa: BLE001
            k = None
        if _gecerli_taban(k):
            return k, "kendi-onbellek"
    return yedek_oku(), "yedek"


def gecici_mi(v):
    """Yanıt kısa ömürlü önbelleklenmeli mi (yedek veri, süren bir tam okuma ya da yarım gelen tarama)?"""
    e = v.get("esitleme") if isinstance(v, dict) else None
    return (v.get("kaynak") != "shopify" or v.get("hata_kodu") == EKSIK_TARAMA
            or bool(isinstance(e, dict) and e.get("yenileme_suruyor")))


def eksik_tarama(taban, tani, ist):
    """Tarama yarım mı geldi? Yalnız bir adımda çok ürün eksildiğinde (EKSILME_*) Shopify'ın etkin ürün sayımına bir kez
    bakılır: sayım taramadan belirgin büyükse (SAYIM_*) tarama yarımdır. Gerçek toplu kapatmada sayım taramayla aynıdır,
    değişiklik hemen geçer. Sayım okunamazsa güvenli taraf seçilir: ürünler silinmiş sayılmaz (True). Ürün eklemez, çıkarmaz."""
    onceki, simdi = len(taban.get("urunler") or []), tani.get("dahil_urun") or 0
    eksilen = max(onceki - simdi, tani.get("cikarilan") or 0)
    if eksilen <= max(EKSILME_EN_AZ, onceki * EKSILME_ORANI):
        return False
    try:
        sayim = shopify.aktif_sayisi(ist)[0]
    except shopify.ShopifyHatasi:
        sayim = None
    tani["eksilme_denetimi"] = {"onceki": onceki, "tarama": simdi, "eksilen": eksilen, "sayim": sayim}
    if not isinstance(sayim, int) or isinstance(sayim, bool):
        return True
    return sayim - simdi > max(SAYIM_PAYI, sayim * SAYIM_ORANI)


def _shopify_oku(son_tarih=None, taban_fn=None):
    t0 = time.monotonic()
    ist = shopify.Istemci(shopify.ayarlar(),
                          son_tarih=son_tarih if son_tarih is not None else time.monotonic() + SURE)
    taban, nereden = taban_sec(taban_fn)
    _son_durum["taban"] = nereden
    try:
        r = esitle.adim(taban, ist)
    except shopify.ShopifyHatasi as e:
        e.taban = taban
        raise
    kod = "bos_yanit" if not r["urunler"] else EKSIK_TARAMA if eksik_tarama(taban, r["tani"], ist) else None
    if kod:                      # yayımlanmaz ve taban olmaz; sonraki adım aynı sağlam tabandan yeniden dener
        e = shopify.ShopifyHatasi(kod)
        e.taban = taban
        e.tani = {k: r["tani"].get(k) for k in ("asamalar", "tarama_urun", "eksilme_denetimi")}
        raise e
    tani = dict(r["tani"], taban=nereden, sure_sn=round(time.monotonic() - t0, 2), istek_sayisi=ist.istek_sayisi)
    _son_durum.update({k: tani.get(k) for k in TANI_ALANLARI})
    return {"urunler": r["urunler"], "kaynak": "shopify", "zaman": simdi_iso(), "tani": tani, "esitleme": r["esitleme"]}


def veri_al(son_tarih=None, yedek_zorla=False, taban_fn=None):
    """Shopify'dan artımlı eşitleme (süreç içi kısa önbellek); okunamazsa taban (son sağlam veri), o da yoksa yedek."""
    hata = None
    if not yedek_zorla and shopify.ayar_var():
        if not _okuma_kilidi.acquire(timeout=1.0):   # başka bir okuma sürüyor: beklemeden eldekini ver
            v, _ = surec_verisi()
            if v is not None:
                return v
            v = yedek_oku()
            v["surum"] = _surum(v["urunler"])
            return v
        try:
            v = _veri_onbellek["veri"]
            ttl = VERI_TTL_GECICI if (v is not None and gecici_mi(v)) else VERI_TTL
            if v is not None and time.monotonic() - _veri_onbellek["an"] < ttl:
                return v
            try:
                v = _shopify_oku(son_tarih, taban_fn)
                v["surum"] = _surum(v["urunler"])
                _veri_onbellek.update(veri=v, an=time.monotonic())
                _son_shopify.update(veri=v, an=time.monotonic())
                _son_durum.update(hata_kodu=None, son_basarili=v["zaman"], son_hata_denemeleri=None)
                return v
            except shopify.ShopifyHatasi as e:
                hata = e.kod
                try:     # hata metni herkese açık yanıtlara yazılmaz (yanit.iletisiz); tanı için işlev günlüğünde durur
                    sys.stderr.write("shopify okuma: %s %s\n" % (e.kod, shopify.temizle(getattr(e, "shopify_iletisi", None)) or ""))
                except Exception:  # noqa: BLE001
                    pass
                _son_durum["son_hata_denemeleri"] = [dict(shopify.deneme_kaydi("artimli", e),
                                                          **({"ilerleme": e.tani} if getattr(e, "tani", None) else {}))]
                taban = getattr(e, "taban", None)
            except Exception as e:  # noqa: BLE001 — ayrıntı yazılmaz (gizli bilgi içerebilir)
                hata = "beklenmeyen_hata"
                _son_durum["son_hata_denemeleri"] = [{"yol": "artimli", "kod": hata, "tur": type(e).__name__}]
                taban = _son_shopify["veri"]     # süreçte sağlam Shopify verisi varsa o korunur (yoksa yedek dosya)
            _son_durum.update(hata_kodu=hata, son_deneme=simdi_iso())
            if _gecerli_taban(taban) and taban.get("kaynak") == "shopify":   # son sağlam Shopify verisi
                v = dict(taban, hata_kodu=hata)
                v["tani"] = dict(v.get("tani") or {}, son_hata_denemeleri=_son_durum.get("son_hata_denemeleri"))
                v["surum"] = v.get("surum") or _surum(v["urunler"])
                return v
        finally:
            _okuma_kilidi.release()
    elif not yedek_zorla:
        hata = "configuration_missing"
        _son_durum.update(hata_kodu=hata)
    v = yedek_oku()
    if hata:
        v["hata_kodu"] = v.get("hata_kodu") or hata
        v["tani"] = {"son_hata_denemeleri": _son_durum.get("son_hata_denemeleri")}
    v["surum"] = _surum(v["urunler"])
    return v


def surec_verisi():
    """-> (bu süreçteki en yeni veri ya da None, yaşı sn). Shopify'a gitmez, beklemez."""
    adaylar = [(x["an"], x["veri"]) for x in (_son_shopify, _gorulen) if x["veri"] is not None]
    if not adaylar:
        return None, float("inf")
    an, v = max(adaylar, key=lambda a: a[0])
    return v, time.monotonic() - an


def gorulen_kaydet(v):
    if isinstance(v, dict) and v.get("urunler"):
        _gorulen.update(veri=v, an=time.monotonic())


def veri_dogrula(d):
    """Başka bir kaynaktan (kendi ?p=veri adresimiz) gelen veri sözlüğünü denetler."""
    if not isinstance(d, dict) or not isinstance(d.get("urunler"), list) or not d["urunler"]:
        return None
    if not all(isinstance(p, dict) and p.get("handle") is not None for p in d["urunler"][:50]):
        return None
    v = {"urunler": d["urunler"], "kaynak": d.get("kaynak") if d.get("kaynak") in ("shopify", "yedek") else "yedek",
         "zaman": d.get("zaman")}
    if d.get("hata_kodu"):
        v["hata_kodu"] = str(d["hata_kodu"])[:60]
    if isinstance(d.get("tani"), dict):
        v["tani"] = {k: d["tani"].get(k) for k in TANI_ALANLARI}
    if isinstance(d.get("yapi_ozeti"), dict):
        v["yapi_ozeti"] = d["yapi_ozeti"]
    if isinstance(d.get("esitleme"), dict):
        # kırpılmış (4 MB) gövde de taban olabilir: kırpma her yanıtta yeniden uygulandığı için sonuç aynıdır
        v["esitleme"] = d["esitleme"]
    v["surum"] = d.get("surum") if isinstance(d.get("surum"), str) else _surum(v["urunler"])
    return v


# ------------------------------------------------------------------------------------------------
# Önbellek
# ------------------------------------------------------------------------------------------------
def _onbellekli(tur, veri, fn):
    key = (tur, veri.get("surum") or _surum(veri["urunler"]))
    with _kilit:
        if key in _onbellek:
            _onbellek.move_to_end(key)
            return _onbellek[key]
    val = fn()
    with _kilit:
        _onbellek[key] = val
        while len(_onbellek) > 40:   # 2 veri sürümü × (yapı, ~12 tasarım bileşimi × kitap, ~6 × site); kitap ~6 MB
            _onbellek.popitem(last=False)
    return val


def yapi(veri):
    import yapi_kur
    return _onbellekli("yapi", veri, lambda: yapi_kur.yapi_kur(veri["urunler"]))


def yapi_ozeti(veri):
    """Kurulan yapıdaki ürün / satır sayıları (katalogdaki ürün sayısıyla karşılaştırmak için)."""
    try:
        k = (yapi(veri).get("meta") or {}).get("kontrol") or {}
        return {"urun_girdi": k.get("urun_girdi"), "urun_yerlesen": k.get("urun_yerlesen"),
                "satir_girdi": k.get("satir_girdi"), "satir_cikti": k.get("satir_cikti"), "tamam": k.get("tamam")}
    except Exception:  # noqa: BLE001
        return None


def _meta(veri, y=None):
    m = OrderedDict([("kaynak", veri.get("kaynak")), ("zaman", veri.get("zaman")), ("surum", veri.get("surum"))])
    if veri.get("hata_kodu"):
        m["hata_kodu"] = veri["hata_kodu"]
    if y is not None:
        ym = y.get("meta", {})
        m["urun"] = ym.get("urun_yerlesen")
        m["satir"] = ym.get("satir")
        m["aile"] = ym.get("aile")
    return m


# ------------------------------------------------------------------------------------------------
# Üreticiler (iş B) ve yedekleri
# ------------------------------------------------------------------------------------------------
def _uretici(modul, ad):
    try:
        mod = __import__(modul)
        fn = getattr(mod, ad)
        return fn if callable(fn) else None
    except Exception:  # noqa: BLE001 — ImportError, AttributeError ya da modül içi hata
        return None


def _bolum_rengi(b):
    """Bölümün (türün) harf bandının rengi; yapıda yoksa nötr koyu."""
    r = (b.get("bant") or {}).get("renk") if isinstance(b, dict) and isinstance(b.get("bant"), dict) else None
    return r if isinstance(r, str) and r.startswith("#") else "#3F4A59"


def _bant_no(b):
    n = (b.get("bant") or {}).get("no") if isinstance(b, dict) and isinstance(b.get("bant"), dict) else None
    return n if isinstance(n, int) and 1 <= n <= 8 else 8


def _e(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def _yedek_kitap(y, urunler):
    """Sade A4 sayfaları: kapak, içindekiler, bölüm başına aile listeleri. Sözleşmedeki işaretlemeyi kullanır."""
    by_handle = {p.get("handle"): p for p in urunler}
    pages, dizin, aileler = [], [], {}

    def sayfa(icerik, bolum, renk="#111"):
        n = len(pages) + 1
        pages.append('<section class="sayfa" id="s%d" data-no="%d" data-bolum="%s" style="--bolum:%s">%s</section>'
                     % (n, n, bolum, renk, icerik))
        return n
    sayfa('<div class="kapak"><h1>Alaçam Dağıtım</h1><p>Ürün kataloğu</p></div>', "kapak")
    ic = sayfa("", "icindekiler")
    for i, b in enumerate(y.get("bolumler", [])):
        renk = _bolum_rengi(b)
        bas = None
        gruplar = []
        satirlar = []
        for g in b.get("gruplar", []):
            for yp in g.get("yapraklar", []):
                for f in yp.get("aileler", []):
                    rows = list(f.get("satirlar", [])) + [r for a in f.get("alt_gruplar", []) for r in a.get("satirlar", [])]
                    p = by_handle.get(rows[0].get("handle")) if rows else None
                    gal = "|".join((p or {}).get("images", [])[:8])
                    satirlar.append((f, '<div class="aile" data-aile="%s"><h3>%s</h3>%s<ul>%s</ul></div>' % (
                        _e(f.get("id")), _e(f.get("baslik")),
                        ('<img class="foto" src="%s" data-galeri="%s" data-baslik="%s" data-url="%s" alt="">'
                         % (_e(f.get("gorsel")), _e(gal), _e((p or {}).get("title")), _e((p or {}).get("url"))))
                        if f.get("gorsel") else "",
                        "".join("<li>%s%s</li>" % (_e(r.get("etiket")), (" · " + _e(r.get("sku"))) if r.get("sku") else "")
                                for r in rows[:40]))))
        parca = []
        for k, (f, h) in enumerate(satirlar):
            parca.append((f, h))
            if len(parca) == 6 or k == len(satirlar) - 1:
                n = sayfa("<h2>%s</h2>%s" % (_e(b.get("ad")), "".join(x[1] for x in parca)), b.get("no"), renk)
                bas = bas or n
                for f2, _ in parca:
                    aileler[f2.get("id")] = n
                parca = []
        if bas is None:
            bas = sayfa("<h2>%s</h2>" % _e(b.get("ad")), b.get("no"), renk)
        dizin.append({"no": b.get("no"), "ad": b.get("ad"), "sayfa": bas, "renk": renk, "bant": _bant_no(b), "gruplar": gruplar})
    pages[ic - 1] = ('<section class="sayfa" id="s%d" data-no="%d" data-bolum="icindekiler" style="--bolum:#111">'
                     '<h2>İçindekiler</h2><ol>%s</ol></section>'
                     % (ic, ic, "".join('<li><a href="#s%d">%s</a></li>' % (d["sayfa"], _e(d["ad"])) for d in dizin)))
    css = ("@page{size:A4;margin:0}.sayfa{width:210mm;height:297mm;box-sizing:border-box;padding:14mm;"
           "break-after:page;overflow:hidden;font:10pt sans-serif;border-top:3mm solid var(--bolum)}"
           ".foto{width:24mm;height:24mm;object-fit:contain;float:right}.aile{clear:both;margin:3mm 0}")
    return {"html": "".join(pages), "css": css, "sayfa_sayisi": len(pages), "dizin": dizin, "aileler": aileler,
            "yedek_uretici": True}


def _yedek_site(y, urunler):
    out = {"css": ".bolum h2{border-bottom:2px solid var(--bolum)}"}
    ana = []
    arama = []
    bantlar = {}
    for i, b in enumerate(y.get("bolumler", [])):
        n = _bant_no(b)
        ana.append('<li><a href="#/b%d" style="--bolum:%s">%s</a></li>' % (n, _bolum_rengi(b), _e(b.get("ad"))))
        body = []
        for g in b.get("gruplar", []):
            body.append("<h3>%s</h3>" % _e(g.get("ad")))
            for yp in g.get("yapraklar", []):
                body.append("<ul>")
                for f in yp.get("aileler", []):
                    body.append("<li>%s</li>" % _e(f.get("baslik")))
                    rows = list(f.get("satirlar", [])) + [r for a in f.get("alt_gruplar", []) for r in a.get("satirlar", [])]
                    for r in rows:
                        arama.append({"b": b.get("no"), "a": f.get("baslik"), "e": r.get("etiket"), "s": r.get("sku"),
                                      "u": r.get("url")})
                body.append("</ul>")
        bantlar.setdefault(n, []).append('<section class="bolum" id="t-%s" style="--bolum:%s"><h2>%s</h2>%s</section>' % (
            _e(b.get("no")), _bolum_rengi(b), _e(b.get("ad")), "".join(body)))
    for n, parcalar in bantlar.items():
        out["bant-%d" % n] = "".join(parcalar)
    out["ana"] = '<nav class="bolumler"><ul>%s</ul></nav>' % "".join(ana)
    out["arama"] = json.dumps(arama, ensure_ascii=False, separators=(",", ":"))
    out["yedek_uretici"] = True
    return out


def tema_adi(tema):
    try:
        import katalog_uret
        return katalog_uret.tema_adi(tema)
    except Exception:  # noqa: BLE001
        return "canli"


def tasarim(tema=None, kapak=None, renk=None):
    """-> {"tema", "kapak", "renk"}: çözümlenmiş adlar (bilinmeyen değer: temanın varsayılanı)."""
    try:
        import katalog_uret
        return katalog_uret.tasarim_coz(tema, kapak, renk)
    except Exception:  # noqa: BLE001
        return {"tema": tema_adi(tema), "kapak": "", "renk": ""}


def anahtar(tema=None, kapak=None, renk=None, fiyat=False):
    c = tasarim(tema, kapak, renk)
    return "%s|%s|%s" % (c["tema"], c["kapak"], c["renk"]) + ("|f" if fiyat else "")


def urun_kimlikleri(veri):
    """Shopify ürün kimlikleri (eşitleme kaydının anahtarları): üretici bunları varyant kimliği (data-v) saymaz. Yoksa boş."""
    e = veri.get("esitleme") if isinstance(veri, dict) else None
    u = e.get("urunler") if isinstance(e, dict) else None
    return frozenset(str(k) for k in u) if isinstance(u, dict) else frozenset()


def secenekler():
    try:
        import katalog_uret
        return katalog_uret.secenekler()
    except Exception:  # noqa: BLE001
        return {"temalar": temalar()}


def temalar():
    try:
        import katalog_uret
        return katalog_uret.temalar()
    except Exception:  # noqa: BLE001
        return [{"ad": "canli", "baslik": "Canlı", "aciklama": "", "varsayilan": True}]


def kitap(veri, tema=None, kapak=None, renk=None, fiyat=False):
    """-> {meta, html, css, sayfa_sayisi, dizin, aileler, tema, kapak, renk, …}. fiyat=True: fiyatlı düzen (ayrı önbellek)."""
    y = yapi(veri)
    c = tasarim(tema, kapak, renk)
    ad = c["tema"]
    fiyat = bool(fiyat)

    def uret():
        fn = _uretici("katalog_uret", "kitap_uret")
        sonuc, uyari = None, None
        if fn is not None:
            try:
                sonuc = fn(y, veri["urunler"], gorsel="cdn", tema=ad, kapak=c["kapak"] or None, renk=c["renk"] or None,
                           urun_kimlikleri=urun_kimlikleri(veri), **({"fiyat": True} if fiyat else {}))
                if not isinstance(sonuc, dict) or not isinstance(sonuc.get("html"), str):
                    raise ValueError("kitap_uret biçimi")
            except Exception as e:  # noqa: BLE001
                sonuc, uyari = None, "kitap_uret: %s" % type(e).__name__
        else:
            uyari = "kitap_uret bulunamadı"
        if sonuc is None:
            sonuc = _yedek_kitap(y, veri["urunler"])
        sonuc = dict(sonuc)
        sonuc["_uyari"] = uyari
        return sonuc
    # sayfalar veri sürümüne göre önbelleklenir; meta (kaynak, zaman) her istekte o anki veriden yazılır:
    # yedek kopya ile Shopify verisi aynı sürümdeyse önbellekteki "yedek" damgası canlı yanıta taşınmaz
    sonuc = dict(_onbellekli("kitap:%s|%s|%s" % (ad, c["kapak"], c["renk"]) + ("|f" if fiyat else ""), veri, uret))
    uyari = sonuc.pop("_uyari", None)
    m = _meta(veri, y)
    m["sayfa_sayisi"] = sonuc.get("sayfa_sayisi")
    m["tema"] = sonuc.get("tema") or ad
    m["kapak"] = sonuc.get("kapak") or c["kapak"]
    m["renk"] = sonuc.get("renk") or c["renk"]
    if uyari:
        m["uretici_uyarisi"] = uyari
    m["yedek_cizim"] = _yedek_toplam(sonuc, uyari)
    sonuc["meta"] = m
    return sonuc


def _yedek_toplam(sonuc, uyari=None):
    """Üretimde sessizce yedeğe dönülen çizim sayısı (kitap_uret > yedek_cizim > toplam); üretici hiç çalışmadıysa en az 1."""
    try:
        n = int(((sonuc or {}).get("yedek_cizim") or {}).get("toplam") or 0)
    except Exception:  # noqa: BLE001
        n = 0
    return max(n, 1 if uyari else 0)


def kitap_onbellekte(veri, tema=None, kapak=None, renk=None):
    """Süreç önbelleğindeki kitap (varsayılan tasarım); yoksa None. Üretmez (/api/durum için)."""
    try:
        c = tasarim(tema, kapak, renk)
        with _kilit:
            return _onbellek.get(("kitap:%s|%s|%s" % (c["tema"], c["kapak"], c["renk"]), veri.get("surum") or _surum(veri["urunler"])))
    except Exception:  # noqa: BLE001
        return None


def ornek(veri, tema=None, kapak=None, renk=None, fiyat=False):
    """Tasarım karşılaştırması: kitabın kapak, bant açılışı, içerik ve sipariş sayfaları (tam kitaptan, önbellekli)."""
    import re
    k = kitap(veri, tema, kapak, renk, fiyat)
    o = k.get("ornek") if isinstance(k.get("ornek"), dict) else {}
    sayfalar = {}
    for sec in re.findall(r'<section class="sayfa[^>]*>.*?</section>(?=<section class="sayfa|$)', k.get("html") or "", re.S):
        m = re.search(r'data-no="(\d+)"', sec)
        if m:
            sayfalar[int(m.group(1))] = sec
    secim = [(a, o.get(a)) for a in ("kapak", "acilis", "icerik", "tur", "kenar", "surup", "siparis", "baz", "fo", "davinci", "cift", "dar",
                                     "barsos", "teknik", "kadeh", "poli", "kahve", "matris", "baharat", "torba", "anka")
             if o.get(a) in sayfalar]
    if not secim and sayfalar:
        nos = sorted(sayfalar)
        secim = [("kapak", nos[0]), ("siparis", nos[-1])]
    return {"meta": k.get("meta"), "tema": k.get("tema") or tema_adi(tema), "kapak": (k.get("meta") or {}).get("kapak"),
            "renk": (k.get("meta") or {}).get("renk"), "sayfa_boyu": k.get("sayfa_boyu") or [210.0, 297.0],
            "temalar": k.get("temalar") or temalar(), "css": k.get("css") or "",
            "sayfa_sayisi": k.get("sayfa_sayisi"), "sayfalar": [{"ad": a, "no": n} for a, n in secim],
            "html": "".join(sayfalar[n] for n in sorted({n for _a, n in secim}))}


def _site(veri, tema=None, renk=None, fiyat=False):
    y = yapi(veri)
    c = tasarim(tema, None, renk)
    ad = c["tema"]
    fiyat = bool(fiyat)

    def uret():
        fn = _uretici("web_uret", "site_uret")
        if fn is not None:
            try:
                s = fn(y, veri["urunler"], tema=ad, renk=c["renk"] or None, urun_kimlikleri=urun_kimlikleri(veri),
                       **({"fiyat": True} if fiyat else {}))
                if isinstance(s, dict) and isinstance(s.get("ana"), str):
                    return s
            except Exception:  # noqa: BLE001
                pass
        return _yedek_site(y, veri["urunler"])
    return _onbellekli("site:%s|%s" % (ad, c["renk"]) + ("|f" if fiyat else ""), veri, uret)


def bant(veri, n, tema=None, renk=None, fiyat=False):
    """n: 1–8 -> harf bandının liste görünümü parçası; böyle bir bant yoksa None."""
    try:
        key = "bant-%d" % int(str(n).replace("bant-", ""))
    except ValueError:
        return None
    v = _site(veri, tema, renk, fiyat).get(key)
    return v if isinstance(v, str) else None


def ana(veri, tema=None, renk=None, fiyat=False):
    return _site(veri, tema, renk, fiyat).get("ana") or ""


def arama(veri):
    a = _site(veri).get("arama")
    if isinstance(a, (list, dict)):
        return json.dumps(a, ensure_ascii=False, separators=(",", ":"))
    return a if isinstance(a, str) else "[]"


def suz(veri):
    """Liste görünümünün süzgeç dizini (tür, marka, etiket): scripts/web_uret.filter_index; düzenden bağımsızdır."""
    a = _site(veri).get("suz")
    return a if isinstance(a, str) and a.startswith("{") else '{"t":[],"m":[],"e":[],"f":[],"u":[]}'


def liste_css(veri, tema=None, renk=None, fiyat=False):
    return _site(veri, tema, renk, fiyat).get("css") or ""


def iletisim(veri):
    return _site(veri).get("iletisim") or ""


def son_durum():
    return dict(_son_durum)


def esitleme_ozeti(veri):
    """/api/durum için eşitleme durumu (veri sözlüğündeki 'esitleme' kaydından; gizli bilgi yok)."""
    e = veri.get("esitleme") if isinstance(veri, dict) else None
    if not isinstance(e, dict):
        return {"yenileme_suruyor": None, "sema": None}
    return {k: e.get(k) for k in ("sema", "zaman", "tam_okuma", "kol_tarama", "yenileme_suruyor", "bekleyen")}


def esitleme_ozeti_tam(veri):
    o = esitleme_ozeti(veri)
    e = veri.get("esitleme") if isinstance(veri, dict) else None
    if isinstance(e, dict):
        o["urun_kaydi"] = len(e.get("urunler") or {})
        o["koleksiyon"] = len(e.get("koleksiyonlar") or {})
    return o
