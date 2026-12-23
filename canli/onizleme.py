"""Kitap sayfasına bağlantı önizlemesi (Open Graph) bilgilerini ekler.

Başlık ve açıklama her istekte günün tarihini (İstanbul saati) taşır; görsel site/paylasim.jpg.
Sayılar acil durum kopyasından okunur ve yuvarlanır, böylece Shopify beklenmez.
"""
import datetime
import html
import json
import os

from canli import yanit

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SABLON = os.path.join(_KOK, "canli", "sablon_kitap.html")
_YEDEK = os.path.join(_KOK, "veri", "yedek", "urunler.json")
_AYLAR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz",
          "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
_ISTANBUL = datetime.timezone(datetime.timedelta(hours=3))
_onbellek = {}


def _sablon():
    if "sablon" not in _onbellek:
        with open(_SABLON, encoding="utf-8") as f:
            _onbellek["sablon"] = f.read()
    return _onbellek["sablon"]


def _sayilar():
    if "sayilar" not in _onbellek:
        urun = tur = 0
        try:
            with open(_YEDEK, encoding="utf-8") as f:
                d = json.load(f)
            liste = d.get("urunler", []) if isinstance(d, dict) else d
            urun = len(liste)
            tur = len({(u.get("type") or "").strip() for u in liste if (u.get("type") or "").strip()})
        except Exception:  # noqa: BLE001
            pass
        _onbellek["sayilar"] = (urun, tur)
    return _onbellek["sayilar"]


def _sayi(n):
    return "{:,}".format(n).replace(",", ".")


def bugun(simdi=None):
    t = (simdi or datetime.datetime.now(datetime.timezone.utc)).astimezone(_ISTANBUL)
    return "%d %s %d" % (t.day, _AYLAR[t.month - 1], t.year)


def meta_bloku(taban, simdi=None):
    tarih = bugun(simdi)
    urun, tur = _sayilar()
    baslik = "Alaçam Dağıtım Ürün Kataloğu · %s" % tarih
    parcalar = ["Güncel dijital katalog, %s" % tarih]
    if urun >= 100:
        parcalar.append("%s'ü aşkın ürün" % _sayi(urun // 100 * 100) if (urun // 100 * 100) % 1000 == 0
                        else "%s+ ürün" % _sayi(urun // 100 * 100))
    if tur:
        parcalar.append("%d ürün türü" % tur)
    aciklama = " · ".join(parcalar) + ". Sayfaları çevirin, ürünü tek dokunuşla mağazada açın."
    gorsel = taban + "/paylasim.jpg"
    e = html.escape
    satirlar = [
        "<title>%s</title>" % e(baslik),
        '<meta name="description" content="%s">' % e(aciklama),
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Alaçam Dağıtım">',
        '<meta property="og:locale" content="tr_TR">',
        '<meta property="og:title" content="%s">' % e(baslik),
        '<meta property="og:description" content="%s">' % e(aciklama),
        '<meta property="og:url" content="%s/">' % e(taban),
        '<meta property="og:image" content="%s">' % e(gorsel),
        '<meta property="og:image:secure_url" content="%s">' % e(gorsel),
        '<meta property="og:image:type" content="image/jpeg">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        '<meta property="og:image:alt" content="Alaçam Dağıtım Ürün Kataloğu">',
        '<meta name="twitter:card" content="summary_large_image">',
        '<meta name="twitter:title" content="%s">' % e(baslik),
        '<meta name="twitter:description" content="%s">' % e(aciklama),
        '<meta name="twitter:image" content="%s">' % e(gorsel),
    ]
    return "\n".join(satirlar)


def sayfa_html(taban, simdi=None):
    s = _sablon()
    bas = s.find("<title>")
    son = s.find("</title>")
    if bas < 0 or son < 0:
        return s
    # Şablondaki <title> ve hemen ardından gelen description satırı yeni blokla değişir.
    devam = son + len("</title>")
    satir_sonu = s.find("\n", devam)
    sonraki = s[devam:s.find("\n", satir_sonu + 1)] if satir_sonu >= 0 else ""
    if 'name="description"' in sonraki:
        devam = s.find("\n", satir_sonu + 1)
    return s[:bas] + meta_bloku(taban, simdi) + s[devam:]


def _taban(h):
    host = (h.headers.get("X-Forwarded-Host") or h.headers.get("Host") or "").split(",")[0].strip()
    proto = (h.headers.get("X-Forwarded-Proto") or "").split(",")[0].strip()
    if not host:
        return "https://alacam-dagitim-web-katalog.vercel.app"
    if not proto:
        proto = "http" if host.startswith(("127.0.0.1", "localhost")) else "https"
    return "%s://%s" % (proto, host)


def sayfa_get(h):
    try:
        govde = sayfa_html(_taban(h))
    except Exception:  # noqa: BLE001
        govde = _sablon()
    yanit.gonder(h, 200, govde, "text/html; charset=utf-8",
                 onbellek="public, max-age=0, s-maxage=600, stale-while-revalidate=86400",
                 etag=yanit.etiket(govde, "sayfa"))
