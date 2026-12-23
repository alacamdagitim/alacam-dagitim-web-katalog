"""api/katalog.py ve api/durum.py'nin ortak HTTP mantığı (Vercel ve scripts/yerel_sunucu.py aynı kodu çalıştırır).

Yanıt biçimleri CANLI-MIMARI.md > "Yanıt biçimleri" bölümünde yazılıdır.
Katalog sayfası hiçbir koşulda 500 dönmez: hata olursa bu süreçteki son sağlam yanıt, o da yoksa yedek veriyle
kurulan yanıt, o da olmazsa en sade bir yanıt döner.
"""
import calendar
import gzip
import hashlib
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import zlib
from collections import OrderedDict

from canli import derle, shopify

# max-age=0: tarayıcı her seferinde ETag ile sorar (değişmediyse 304, gövde inmez); s-maxage ve SWR yalnız Vercel önbelleğinedir
ONBELLEK = "public, max-age=0, s-maxage=60, stale-while-revalidate=604800"
KISA = "public, max-age=0, s-maxage=15"   # yedek / geçici veriyle kurulan yanıt: kısa sürede yenisiyle değişir
IC_BASLIK = "X-Katalog-Ic"     # ?p=veri'nin kendi önbelleğinden taban isterken gönderdiği başlık
JSON_T = "application/json; charset=utf-8"
HTML_T = "text/html; charset=utf-8"
CSS_T = "text/css; charset=utf-8"
SINIR = 4_000_000            # Vercel yanıt sınırı 4,5 MB; her yanıt 4 MB altında tutulur. Sınır sıkıştırılmış gövdeye uygulanır
                             # (23 Aralık 2026'da yayında ölçüldü: ?p=kitap&f=1 açık hali 6,0 MB, gzip'li 0,4 MB, yanıt 200)
PARCA = 3_000_000            # sıkıştırma kabul etmeyen istemci için kitap HTML parçası
TOPLAM = 55.0                # işlev süresi 60 sn
SABIR = 9.0                  # sayfa isteği: eldeki veri eskiyse canlı veri en çok bu kadar beklenir (sn)
ESKI_VERI = 600.0            # son eşitlemesi bundan eski veri "eski" sayılır (sn): uzun süre kimse girmemiş
ON_SINIR = 12                # ?p=kitap&on=N: kitabın yalnız ilk N sayfası (hızlı açılış); N en çok bu kadar
_SAYFA_BASI = re.compile(r'(?=<(?:section|div) class="(?:sayfa|pg)[ "])')

PARCA_SINIR = 20             # ?parca=N en çok bu kadar (6 MB'lık kitap 3 parçadır); başka her değer 1 sayılır


class SonSaglam:
    """Son sağlam yanıtlar (anahtar -> (gövde, tür, kaynak, başlıklar)); en eski kullanılan atılır. Adet ve toplam gövde boyu
    sınırlıdır: tasarım birleşimleri 1000'i aşar, süreç belleği dolmasın."""

    def __init__(self, adet=60, boy=48_000_000):
        self.adet, self.boy, self.toplam = adet, boy, 0
        self._d, self._kilit = OrderedDict(), threading.Lock()

    def __iter__(self):
        with self._kilit:
            return iter(list(self._d))

    def __len__(self):
        return len(self._d)

    def koy(self, anahtar, yanit):
        govde = yanit[0].encode("utf-8") if isinstance(yanit[0], str) else yanit[0]
        with self._kilit:
            self._at(anahtar)
            self._d[anahtar] = (govde,) + tuple(yanit[1:])
            self.toplam += len(govde)
            while self._d and (len(self._d) > self.adet or self.toplam > self.boy):
                self._at(next(iter(self._d)))

    def _at(self, anahtar):
        eski = self._d.pop(anahtar, None)
        if eski is not None:
            self.toplam -= len(eski[0])

    def al(self, anahtar):
        with self._kilit:
            if anahtar in self._d:
                self._d.move_to_end(anahtar)
            return self._d.get(anahtar)

    def clear(self):
        with self._kilit:
            self._d.clear()
            self.toplam = 0


_son_saglam = SonSaglam()


def _json(o):
    return json.dumps(o, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def etiket(govde, anahtar, zaman=None):
    """Zayıf ETag: gövde (son eşitleme zamanı hariç) + yayındaki kod sürümü + tam yanıt anahtarı. Yalnız zaman değiştiyse etiket
    aynı kalır: 304 yanıtı yeni zamanı X-Katalog-Zaman başlığında taşır."""
    if isinstance(govde, str):
        govde = govde.encode("utf-8")
    if zaman:
        govde = govde.replace(json.dumps(str(zaman)).encode("utf-8"), b'""')
    o = hashlib.sha256()
    for x in ((os.environ.get("VERCEL_GIT_COMMIT_SHA") or "").encode(), anahtar.encode("utf-8"), govde):
        o.update(x + b"\x00")
    return 'W/"%s"' % o.hexdigest()[:32]


def _ayni_etiket(h, e):
    """If-None-Match bu etiketi taşıyor mu? (zayıf karşılaştırma; liste ve * olabilir)"""
    gelen = (h.headers.get("If-None-Match") or "").strip()
    return gelen == "*" or e[2:] in re.findall(r'"[^"]*"', gelen)


def iletisiz(x):
    """Tanıdaki Shopify hata metinleri ("ileti") herkese açık yanıta yazılmaz; hata kodu kalır, metin işlev günlüğündedir."""
    if isinstance(x, dict):
        return {k: iletisiz(v) for k, v in x.items() if k != "ileti"}
    return [iletisiz(v) for v in x] if isinstance(x, (list, tuple)) else x


def gonder(h, durum, govde, tur, kaynak=None, ek=None, onbellek=ONBELLEK, etag=None):
    if isinstance(govde, str):
        govde = govde.encode("utf-8")
    basliklar = {"Content-Type": tur, "Cache-Control": onbellek, "Vary": "Accept-Encoding",
                 "X-Content-Type-Options": "nosniff", "Access-Control-Allow-Origin": "*"}
    if kaynak:
        basliklar["X-Katalog-Kaynak"] = kaynak
    basliklar.update(ek or {})
    if etag:
        basliklar["ETag"] = etag
        if durum == 200 and _ayni_etiket(h, etag):
            durum, govde = 304, b""
            basliklar.pop("Content-Type")
    if _gzip_kabul(h) and len(govde) > 1024:
        govde = gzip.compress(govde, compresslevel=6)
        basliklar["Content-Encoding"] = "gzip"
    if durum != 304:
        basliklar["Content-Length"] = str(len(govde))
    h.send_response(durum)
    for k, v in basliklar.items():
        h.send_header(k, v)
    h.end_headers()
    if h.command != "HEAD" and durum != 304:
        h.wfile.write(govde)


def _gzip_kabul(h):
    return "gzip" in (h.headers.get("Accept-Encoding") or "").lower()


def _sorgu(h):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(h.path).query)
    return {k: v[0] for k, v in q.items() if v}


# ------------------------------------------------------------------------------------------------
# ?p=veri
# ------------------------------------------------------------------------------------------------
def _sigar(b, gzipli):
    """Yanıt Vercel sınırına sığıyor mu? gzip kabul eden istemcide sıkıştırılmış boy ölçülür (gönderilen odur)."""
    return len(b) <= SINIR or (gzipli and len(gzip.compress(b, compresslevel=6)) <= SINIR)


def veri_govdesi(veri, gzipli=False):
    urunler = veri["urunler"]
    d = {"kaynak": veri.get("kaynak"), "zaman": veri.get("zaman"), "surum": veri.get("surum")}
    if veri.get("hata_kodu"):
        d["hata_kodu"] = veri["hata_kodu"]
    if veri.get("tani"):
        d["tani"] = iletisiz(veri["tani"])
    if veri.get("esitleme"):
        d["esitleme"] = veri["esitleme"]
    if veri.get("yapi_ozeti"):
        d["yapi_ozeti"] = veri["yapi_ozeti"]
    d.update(urun=len(urunler), satir=sum(len(p.get("rows") or []) for p in urunler), urunler=urunler)
    b = _json(d)
    # 4 MB sınırı (gzip'li istemcide sıkıştırılmış boy): önce açıklamalar kısalır, sonra madde işaretleri azalır (ürün ve satır asla atılmaz)
    for adim, (dl, bl) in enumerate(((600, 12), (300, 6), (120, 3), (0, 0)), 1):
        if _sigar(b, gzipli):
            break
        kis = []
        for p in urunler:
            q = dict(p)
            q["description"] = (p.get("description") or "")[:dl]
            q["bullets"] = (p.get("bullets") or [])[:bl]
            kis.append(q)
        d["urunler"] = kis
        d["kirpildi"] = adim
        b = _json(d)
    return b


# ------------------------------------------------------------------------------------------------
# Sayfa işlevleri veriyi önce kendi ?p=veri adresinden (CDN önbelleği) alır
# ------------------------------------------------------------------------------------------------
_HOST = re.compile(r"^[A-Za-z0-9.-]+(:\d{1,5})?$")


def _taban(h):
    """İsteğin geldiği site kökü (https://alan; yerelde http). Tanınmayan başlıkta yayın adresi."""
    host = (h.headers.get("X-Forwarded-Host") or h.headers.get("Host") or "").split(",")[0].strip()
    if not host or not _HOST.match(host):
        return "https://alacam-dagitim-web-katalog.vercel.app"
    yerel = host.split(":")[0] in ("127.0.0.1", "localhost", "[::1]") or host.split(":")[0].endswith(".localhost")
    return "%s://%s" % ("http" if yerel else "https", host)


def kendi_verisi(h, zaman_asimi, taban=False):
    host = (h.headers.get("X-Forwarded-Host") or h.headers.get("Host") or "").split(",")[0].strip()
    if not host or not _HOST.match(host) or zaman_asimi < 2:
        return None
    yerel = host.split(":")[0] in ("127.0.0.1", "localhost", "[::1]") or host.split(":")[0].endswith(".localhost")
    url = "%s://%s/api/katalog?p=veri" % ("http" if yerel else "https", host)
    bas = {"Accept": "application/json", "Accept-Encoding": "gzip", "User-Agent": "alacam-katalog-ic/1"}
    if taban:   # eşitleme tabanı isteği: önbellekte yoksa karşı taraf Shopify okumaz (özyineleme olmaz)
        bas[IC_BASLIK] = "taban"
    req = urllib.request.Request(url, headers=bas)
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            if r.status != 200:
                return None
            raw = r.read()
            if (r.headers.get("Content-Encoding") or "").lower() == "gzip":
                raw = zlib.decompress(raw, 16 + zlib.MAX_WBITS)
        return derle.veri_dogrula(json.loads(raw.decode("utf-8")))
    except Exception:  # noqa: BLE001
        return None


def veri_yasi(v):
    """Verinin son eşitlemesinden bu yana geçen süre (sn); okunamazsa None."""
    try:
        return time.time() - calendar.timegm(time.strptime(str(v.get("zaman"))[:19], "%Y-%m-%dT%H:%M:%S"))
    except Exception:  # noqa: BLE001
        return None


def veri_bayat(v):
    """Shopify'dan okunmuş ama son eşitlemesi ESKI_VERI'den eski veri: uzun süre kimse girmeyince önbellekte kalan kopya."""
    if v is None or v.get("kaynak") != "shopify":
        return False
    y = veri_yasi(v)
    return y is not None and y > ESKI_VERI


def hazir_veri(h, zaman_asimi=3.0, sabir=0.0):
    """Sayfalar ve /api/durum için eldeki en iyi veri.
    Sıra: süreç içi taze veri (<120 sn) -> kendi ?p=veri önbelleği -> süreç içi eski veri -> yedek dosya.
    sabir = 0 (/api/durum): Shopify HİÇ beklenmez, yanıt ~zaman_asimi içinde döner.
    sabir > 0 (sayfalar): eldeki veri canlı mağazanın gerisindeyse canlı veri toplam `sabir` sn'ye dek beklenir:
      - soğuk başlangıç (süreçte veri yok ya da yalnız acil durum kopyası var): kendi ?p=veri isteği `sabir` kadar beklenir;
      - bayat kopya (uzun süre kimse girmemiş, önbellekteki veri saatler öncesinin): CDN o kopyayı verirken arka planda
        yeniler; kısa aralıkla yeniden sorulur. Süre dolarsa bayat veriyle kurulan yanıt kısa ömürlü önbelleklenir.
    -> (veri, gecici): gecici=True ise yanıt kısa ömürlü önbelleklenmeli (yedek ya da bayat veriyle kuruldu)."""
    t0 = time.monotonic()
    sabirli = sabir > 0

    def gecici(x):
        return derle.gecici_mi(x) or (sabirli and veri_bayat(x))

    v, yas = derle.surec_verisi()
    if v is not None and yas < (20 if derle.gecici_mi(v) else 120) and not (sabirli and veri_bayat(v)):
        return v, derle.gecici_mi(v)
    geride = v is None or v.get("kaynak") != "shopify" or veri_bayat(v)
    son = t0 + (sabir if sabirli and geride else 0.0)
    k = kendi_verisi(h, max(zaman_asimi, son - time.monotonic()))
    while k is not None and veri_bayat(k) and not k.get("hata_kodu") and son - time.monotonic() > 3.0:
        time.sleep(1.5)
        k2 = kendi_verisi(h, max(2.0, son - time.monotonic()))
        if k2 is None:
            break
        k = k2
    if k is not None:
        derle.gorulen_kaydet(k)
        return k, gecici(k)
    if v is not None:
        return v, gecici(v)
    return derle.veri_al(yedek_zorla=True), True


# ------------------------------------------------------------------------------------------------
# /api/katalog
# ------------------------------------------------------------------------------------------------
def _on_sayisi(q):
    try:
        n = int(q.get("on") or 0)
    except (TypeError, ValueError):
        return 0
    return n if 1 <= n <= ON_SINIR else 0


def _on_govdesi(k, on):
    """Hızlı açılış: kitabın bütün bilgisi (dizin, bantlar, stil, sayfa sayısı) ve yalnız ilk `on` sayfanın HTML'i.
    Görüntüleyici kapağı bununla hemen kurar, kalan sayfalar tam yanıt (?p=kitap) inince yerine oturur. Sayfalar güvenle
    ayrılamıyorsa (sayfa sayısı tutmuyor) boş döner: görüntüleyici tam yanıtı bekler. Ürün eklemez, çıkarmaz."""
    html = k.get("html") if isinstance(k, dict) else None
    try:
        toplam = int(k.get("sayfa_sayisi") or 0)
    except (TypeError, ValueError, AttributeError):
        toplam = 0
    bolumler = [x for x in _SAYFA_BASI.split(html)] if isinstance(html, str) else []
    if bolumler and not bolumler[0].strip():
        bolumler = bolumler[1:]
    if toplam <= on or len(bolumler) != toplam:
        return _json({"meta": k.get("meta") if isinstance(k, dict) else None, "on": 0, "html": "", "parca": 1, "parca_sayisi": 1})
    return _json(dict(k, html="".join(bolumler[:on]), on=on, parca=1, parca_sayisi=1))


def _parca_no(q):
    try:
        return max(1, min(PARCA_SINIR, int(q.get("parca") or 1)))
    except (TypeError, ValueError):
        return 1


def _kitap_govdesi(k, h, parca, on=0):
    """Sıkıştırma kabul eden istemciye tek JSON; etmeyene ve gövde 4 MB'ı aşıyorsa HTML parçalara bölünür.
    on > 0: yalnız ilk sayfalar (bkz. _on_govdesi)."""
    if on:
        return _on_govdesi(k, on)
    parca = parca or 1
    tam = dict(k, parca=1, parca_sayisi=1)
    b = _json(tam)
    if len(b) <= SINIR or _gzip_kabul(h):
        return b if parca == 1 else _json({"meta": k.get("meta"), "parca": 1, "parca_sayisi": 1, "html": ""})
    parcalar, cur = [], []
    boy = 0
    for sec in re.split(r"(?<=</section>)", k.get("html") or ""):
        if cur and boy + len(sec) > PARCA:
            parcalar.append("".join(cur))
            cur, boy = [], 0
        cur.append(sec)
        boy += len(sec.encode("utf-8"))
    parcalar.append("".join(cur))
    i = min(len(parcalar), parca)
    if i == 1:
        return _json(dict(k, html=parcalar[0], parca=1, parca_sayisi=len(parcalar)))
    return _json({"meta": k.get("meta"), "parca": i, "parca_sayisi": len(parcalar), "html": parcalar[i - 1]})


def fiyat_istendi(q):
    """?f=1: fiyatlı düzen (toptan girişi; boş fiyat sütunu ve fiyat yerleri, fiyatın kendisi yok). Başka her değer: herkese açık."""
    return (q.get("f") or "").strip() == "1"


def _katalog_uret(h, p, q, veri):
    """-> (durum, gövde, tür). ?tema=<ad>&kapak=<ad>&renk=<ad> kitap ve ornek için; tema ve renk ana, bant-N ve css için
    (bilinmeyen ad: temanın varsayılanı). ?f=1 kitap, ornek, ana, bant-N ve css için fiyatlı düzen."""
    c = derle.tasarim(q.get("tema"), q.get("kapak"), q.get("renk"))
    tema, kapak, renk = c["tema"], c["kapak"] or None, c["renk"] or None
    f = fiyat_istendi(q)
    if p == "kitap":
        return 200, _kitap_govdesi(derle.kitap(veri, tema, kapak, renk, f), h, _parca_no(q), _on_sayisi(q)), JSON_T
    if p == "ornek":
        return 200, _json(derle.ornek(veri, tema, kapak, renk, f)), JSON_T
    if p == "temalar":
        return 200, _json(derle.secenekler()), JSON_T
    if p == "ana":
        return 200, derle.ana(veri, tema, renk, f), HTML_T
    if p == "arama":
        return 200, derle.arama(veri), JSON_T
    if p == "suz":
        return 200, derle.suz(veri), JSON_T
    if p == "css":
        return 200, derle.liste_css(veri, tema, renk, f), CSS_T
    if p == "iletisim":
        return 200, derle.iletisim(veri), HTML_T
    # makinelerin okuyabildiği çıktılar (canli/duz.py): /urunler, /urunler.json, /robots.txt, /sitemap.xml, /llms.txt (vercel.json)
    if p in ("duz", "besleme", "robots", "harita", "llms"):
        from canli import duz
        taban = _taban(h)
        if p == "duz":
            return 200, duz.duz_html(veri, taban), HTML_T
        if p == "besleme":
            return 200, duz.besleme(veri, taban), JSON_T
        if p == "robots":
            return 200, duz.robots(taban), "text/plain; charset=utf-8"
        if p == "harita":
            return 200, duz.harita(veri, taban), "application/xml; charset=utf-8"
        return 200, duz.llms(veri, taban), "text/plain; charset=utf-8"
    m = re.fullmatch(r"bant-(\d{1,2})", p)
    if m:
        b = derle.bant(veri, m.group(1), tema, renk, f)
        if b is None:
            return 404, _json({"hata": "bant_yok", "p": p}), JSON_T
        return 200, b, HTML_T
    return 404, _json({"hata": "bilinmeyen_sayfa", "gecerli": ["veri", "kitap", "ornek", "temalar", "ana", "bant-N", "arama", "suz", "css",
                                                               "iletisim", "duz", "besleme", "robots", "harita", "llms"]}), JSON_T


def katalog_get(h):
    t0 = time.monotonic()
    q = _sorgu(h)
    p = (q.get("p") or "kitap").strip().lower()
    # fiyatlı düzen (?f=1) ayrı anahtarla (derle.anahtar "|f" ekler); düzen fiyat içermediği için başlıklar aynıdır
    anahtar = ((p if p != "kitap" else "kitap:%d:%d" % (_parca_no(q), _on_sayisi(q))) + "|" +
               derle.anahtar(q.get("tema"), q.get("kapak"), q.get("renk"), fiyat_istendi(q)))
    try:
        if p == "veri" and h.headers.get(IC_BASLIK):
            # başka bir ?p=veri isteğinin taban sorusu: asla Shopify okuma, önbelleğe alınmasın
            v, _ = derle.surec_verisi()
            if v is None or v.get("kaynak") != "shopify":
                return gonder(h, 503, _json({"hata": "taban_yok"}), JSON_T, onbellek="no-store")
            return gonder(h, 200, veri_govdesi(v, _gzip_kabul(h)), JSON_T, v.get("kaynak"), onbellek="no-store")
        if p == "veri":
            veri = derle.veri_al(son_tarih=t0 + derle.SURE,
                                 taban_fn=lambda: kendi_verisi(h, min(3.0, max(0.0, 8 - (time.monotonic() - t0))), taban=True))
            gecici = derle.gecici_mi(veri)
            if not veri.get("yapi_ozeti") and time.monotonic() - t0 < 40:
                veri["yapi_ozeti"] = derle.yapi_ozeti(veri)   # sürüm başına bir kez (yapı süreç içinde önbellekli)
            durum, govde, tur = 200, veri_govdesi(veri, _gzip_kabul(h)), JSON_T
        else:
            veri, gecici = hazir_veri(h, sabir=SABIR)
            durum, govde, tur = _katalog_uret(h, p, q, veri)
        ek = {"X-Katalog-Surum": str(veri.get("surum") or "")}
        if veri.get("zaman"):
            ek["X-Katalog-Zaman"] = str(veri["zaman"])[:32]
        if veri.get("hata_kodu"):
            ek["X-Katalog-Hata"] = str(veri["hata_kodu"])
        if durum == 200 and not gecici:
            _son_saglam.koy(anahtar, (govde, tur, veri.get("kaynak"), ek))
        # ?p=veri etiketsizdir: gövdesindeki zaman ve eşitleme durumu sürüm değişmeden de değişir, okuyanlar onlara bakar
        e = (etiket(govde, "%s|%s|%s" % (veri.get("surum"), anahtar, "gzip" if _gzip_kabul(h) else "duz"),
                    veri.get("zaman") if p in ("kitap", "ornek") else None) if durum == 200 and p != "veri" else None)
        return gonder(h, durum, govde, tur, veri.get("kaynak"), ek, onbellek=KISA if gecici else ONBELLEK, etag=e)
    except Exception:  # noqa: BLE001 — katalog sayfası 500 dönmez
        pass
    son = _son_saglam.al(anahtar)
    if son:
        govde, tur, kaynak, ek = son
        return gonder(h, 200, govde, tur, kaynak, dict(ek, **{"X-Katalog-Durum": "son-saglam"}))
    try:
        veri = derle.veri_al(yedek_zorla=True)
        if p == "veri":
            durum, govde, tur = 200, veri_govdesi(veri, _gzip_kabul(h)), JSON_T
        else:
            durum, govde, tur = _katalog_uret(h, p, q, veri)
        return gonder(h, durum, govde, tur, "yedek", {"X-Katalog-Durum": "yedek-derleme"}, onbellek=KISA)
    except Exception:  # noqa: BLE001
        pass
    sade = {"hata": "gecici", "kaynak": "yedek"} if p in ("veri", "kitap", "arama") else None
    if sade is not None:
        return gonder(h, 200, _json(dict(sade, urunler=[]) if p == "veri" else sade), JSON_T, "yedek",
                      onbellek="public, max-age=0, s-maxage=10")
    return gonder(h, 200, "<p>Katalog birkaç saniye içinde yüklenecek.</p>", HTML_T, "yedek",
                  onbellek="public, max-age=0, s-maxage=10")


# ------------------------------------------------------------------------------------------------
# /api/durum
# ------------------------------------------------------------------------------------------------
def _arka(fn, sure):
    """fn'i ayrı iş parçacığında çalıştırır, en çok `sure` sn bekler -> (bitti, sonuç)."""
    import threading
    kutu = {}

    def calis():
        try:
            kutu["s"] = fn()
        except Exception as e:  # noqa: BLE001
            kutu["e"] = e
    t = threading.Thread(target=calis, daemon=True)
    t.start()
    t.join(max(0.0, sure))
    if t.is_alive():
        return False, None
    if "e" in kutu:
        raise kutu["e"]
    return True, kutu.get("s")


DURUM_ONBELLEK = "public, max-age=0, s-maxage=15"   # Vercel önbelleği yayına özeldir: yeni yayın kendi surum_kaydi'nı hemen bildirir
TOPTAN_YETKILERI = frozenset(("read_customers", "write_customers", "read_companies", "write_companies", "write_draft_orders"))
_durum_kilidi = threading.Lock()
_durum_sh = {"an": None, "omur": 0.0, "sonuc": None, "is": None}      # /api/durum'un Shopify bölümü (süreç içi)


def _durum_shopify_oku():
    """Shopify'a iki kısa sorgu (yetkiler, etkin ürün sayımı) -> {"yetki"?, "aktif"?, "kod"?, "aktif_hata"?}. Hata fırlatmaz."""
    k = {}
    try:
        ist = shopify.Istemci(shopify.ayarlar(), son_tarih=time.monotonic() + 2.4)
        k["yetki"] = shopify.yetkiler(ist)
        try:
            k["aktif"] = shopify.aktif_sayisi(ist)
        except shopify.ShopifyHatasi as e:
            k["aktif_hata"] = shopify.deneme_kaydi("productsCount", e)
    except shopify.ShopifyHatasi as e:
        k["kod"] = e.kod
    except Exception:  # noqa: BLE001
        k["kod"] = "beklenmeyen_hata"
    return k


def _durum_shopify():
    """-> (hazır sonuç | None, süren okuma | None). Sağlam sonuç 60 sn, hatalı ya da katalogla tutmayan sayım 10 sn saklanır
    (scripts/pdf_uret.mjs sayılar eşitlenene dek 20 sn arayla sorar); aynı anda tek okuma yapılır."""
    with _durum_kilidi:
        if _durum_sh["an"] is not None and time.monotonic() - _durum_sh["an"] < _durum_sh["omur"]:
            return _durum_sh["sonuc"], None
        if _durum_sh["is"] is None or not _durum_sh["is"].is_alive():
            def calis():
                k = _durum_shopify_oku()
                with _durum_kilidi:
                    _durum_sh.update(sonuc=k, an=time.monotonic(), omur=60.0 if "aktif" in k else 10.0)
            _durum_sh["is"] = threading.Thread(target=calis, daemon=True)
            _durum_sh["is"].start()
        return None, _durum_sh["is"]


def durum_get(h):
    """Her zaman ~3 sn içinde döner: Shopify okuması BEKLENMEZ; veri kendi ?p=veri önbelleğinden ya da yedekten. Herkese açıktır:
    yetki listesi, ortam değişkeni adları ve Shopify hata metinleri yazılmaz."""
    t0 = time.monotonic()
    d = {"zaman": derle.simdi_iso(),
         "ortam": {"vercel_env": os.environ.get("VERCEL_ENV"),
                   "surum_kaydi": (os.environ.get("VERCEL_GIT_COMMIT_SHA") or "")[:7] or None,
                   "yayin_kimligi": (os.environ.get("VERCEL_DEPLOYMENT_ID") or "")[-8:] or None}}
    sh = {"ayar_var": shopify.ayar_var(), "erisilebilir": False, "hata_kodu": None, "toptan_yetkileri_tam": None}
    k, yt = _durum_shopify() if sh["ayar_var"] else ({"kod": "configuration_missing"}, None)
    try:
        veri, gecici = hazir_veri(h, 2.0)
        d.update(kaynak=veri.get("kaynak"), veri_yolu="yedek" if gecici and veri.get("kaynak") != "shopify" else "hazir",
                 son_esitleme=veri.get("zaman"), surum=veri.get("surum"), veri_hata_kodu=veri.get("hata_kodu"),
                 shopify_okumasi=veri.get("tani"), esitleme=derle.esitleme_ozeti_tam(veri),
                 sayilar={"urun": len(veri["urunler"]), "satir": sum(len(p.get("rows") or []) for p in veri["urunler"])})
        d["_yapi_ozeti"] = veri.get("yapi_ozeti")
        bitti, y = _arka(lambda: derle.yapi(veri), 2.6 - (time.monotonic() - t0))
        if bitti and y:
            d["_yapi_ozeti"] = derle.yapi_ozeti(veri)
            ym = y.get("meta", {})
            d["sayilar"].update(tur=ym.get("tur"), bolum=ym.get("bolum"), marka=ym.get("marka"), bant=ym.get("bant"),
                                aile=ym.get("aile"), sayfa_tahmini=ym.get("sayfa_tahmini"))
            d.update(kontrol=ym.get("kontrol"), uyari_sayisi=len(ym.get("uyarilar") or []),
                     uyarilar=(ym.get("uyarilar") or [])[:20])
        else:
            d["yapi"] = "hesaplaniyor"
        ko = derle._onbellek.get(("kitap", veri.get("surum")))
        if ko:
            d["sayilar"]["kitap_sayfa"] = ko.get("sayfa_sayisi")
        # S2: varsayılan tasarımın kitabı süreç önbelleğindeyse yedek çizim sayısı (üretmez; yoksa alan yok)
        kv = derle.kitap_onbellekte(veri)
        if kv:
            d["sayilar"].setdefault("kitap_sayfa", kv.get("sayfa_sayisi"))
            d["uretim"] = {"yedek_cizim": derle._yedek_toplam(kv, kv.get("_uyari"))}
    except Exception:  # noqa: BLE001
        d["veri_hatasi"] = True
    if yt is not None:
        yt.join(max(0.0, 2.8 - (time.monotonic() - t0)))
        with _durum_kilidi:
            k = {"kod": "yanit_gecikti"} if yt.is_alive() else _durum_sh["sonuc"]
    k = k or {"kod": "beklenmeyen_hata"}
    if "yetki" in k:
        ad, scopes = k["yetki"]
        sh.update(erisilebilir=True, magaza=ad, toptan_yetkileri_tam=TOPTAN_YETKILERI <= set(scopes))
    else:
        sh["hata_kodu"] = k.get("kod")
    # Ürün kümesi kanıtı: Shopify'daki ACTIVE ürün sayısı = katalogdaki ürün = yapıya yerleşen ürün
    try:
        aktif = k.get("aktif") or (None, None)
        yo = d.pop("_yapi_ozeti", None) or {}
        us = {"shopify_aktif": aktif[0], "shopify_sayim_kesinligi": aktif[1],
              "tarama_aktif": (d.get("shopify_okumasi") or {}).get("dahil_urun"),
              "katalog_urun": (d.get("sayilar") or {}).get("urun"), "yapi_urun": yo.get("urun_yerlesen"),
              "yapi_satir_tamam": yo.get("tamam")}
        if k.get("aktif_hata"):
            us["shopify_sayim_hatasi"] = k["aktif_hata"]
        sayilar = [us["shopify_aktif"], us["katalog_urun"], us["yapi_urun"]]
        us["esit"] = None if None in sayilar else len(set(sayilar)) == 1
        d["urun_sayilari"] = us
        if None not in sayilar[:2] and sayilar[0] != sayilar[1]:      # sayım eskimiş olabilir: çabuk yeniden sorulsun
            with _durum_kilidi:
                _durum_sh["omur"] = min(_durum_sh["omur"], 10.0)
    except Exception:  # noqa: BLE001
        pass
    sh.update({k: v for k, v in derle.son_durum().items() if k not in sh or sh[k] is None})
    d["shopify"] = sh
    d["sure_sn"] = round(time.monotonic() - t0, 2)
    return gonder(h, 200, _json(iletisiz(d)), JSON_T, d.get("kaynak"), onbellek=DURUM_ONBELLEK)
