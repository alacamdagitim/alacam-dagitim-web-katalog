#!/usr/bin/env python3
"""Görüntüleyici (site/) için geliştirme sunucusu. Yalnızca standart kütüphane.

    python3 -I site_test/sahte_sunucu.py            # http://127.0.0.1:8790/
    python3 -I site_test/sahte_sunucu.py --pdf      # /alacam-katalog.pdf de sunulur
    python3 -I site_test/sahte_sunucu.py --yedek    # yanıtta kaynak: "yedek"
    python3 -I site_test/sahte_sunucu.py --port 8791 --pdf --yedek

Sunduğu adresler:
  /                     site/ klasörü
  /_test/…              site_test/ klasörü (deneme sayfaları)
  /cikti/gorseller/…    bugünkü katalog görselleri
  /api/katalog?p=kitap  cikti/katalog.html sayfaları, CANLI-MIMARI.md "Yanıt biçimleri"ndeki JSON biçiminde
                        (sayfa adresinde bicim=html varsa düz text/html döner;
                        hata=1 varsa 500 döner; yavas=1 varsa 2 sn bekletir)
  /api/katalog?p=arama  web/arama.json
  /api/katalog?p=ana    web/index.html gövdesi (text/html; sayfa adresinde bicim=json varsa JSON {html})
  /api/katalog?p=bolum-NN  web/NN-*.html gövdesi (aynı)
  /api/katalog?p=css    web/katalog.css (text/css)

Bugünkü işaretlemeyi sözleşmeye yaklaştırır: section.sayfa#sN[data-bolum][--bolum],
iç bağlantılar #sN, ürün görsellerine .foto[data-galeri][data-baslik][data-url].
"""
import html
import json
import os
import re
import sys
import time
import urllib.parse
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(KOK, "site")
TEST = os.path.join(KOK, "site_test")
CIKTI = os.path.join(KOK, "cikti")
WEB = os.path.join(KOK, "web")
PORT = int(sys.argv[sys.argv.index("--port") + 1]) if "--port" in sys.argv else 8790
PDF = "--pdf" in sys.argv
YEDEK = "--yedek" in sys.argv

RENK = {"01": "#C2334D", "02": "#E0782F", "03": "#2F5BD3", "04": "#7357C9",
        "05": "#1597A8", "06": "#2E8B57", "07": "#D0368A"}


def _urunler():
    try:
        with open(os.path.join(KOK, "veri", "katalog.json"), encoding="utf-8") as f:
            d = json.load(f)
        return {p["handle"]: p for p in d.get("products", [])}
    except Exception:
        return {}


def kitap_derle():
    with open(os.path.join(CIKTI, "katalog.html"), encoding="utf-8") as f:
        s = f.read()
    css = s[s.find("<style>") + 7:s.find("</style>")]
    try:
        with open(os.path.join(CIKTI, "sayfa_dizini.json"), encoding="utf-8") as f:
            sd = json.load(f)
        turler = {p["no"]: p for p in sd["sayfalar"]}
    except Exception:
        turler = {}
    urunler = _urunler()

    govde = s[s.find("<body>") + 6:]
    govde = govde[:govde.find("<script")]
    parcalar = re.split(r'(?=<section class="(?:sayfa )?pg[ "])', govde)
    sayfalar = [p for p in parcalar if re.match(r'<section class="(?:sayfa )?pg[ "]', p)]
    aileler = {}
    cikis = []
    for p in sayfalar:
        no = int(re.search(r'data-no="(\d+)"', p).group(1))
        yeni = p.startswith('<section class="sayfa')   # B'nin sözleşmeye uyan işaretlemesi
        t = {} if yeni else turler.get(no, {})
        tur = t.get("tur")
        bolum = {"cover": "kapak", "toc": "icindekiler", "order": "siparis"}.get(tur) or t.get("bolum") or ""
        renk = RENK.get(bolum, "#111111")
        p = re.sub(r'^<section class="pg([^"]*)" id="p-\d+" data-no="\d+"',
                   lambda m: '<section class="sayfa pg%s" id="s%d" data-no="%d" data-bolum="%s" style="--bolum:%s"'
                   % (m.group(1), no, no, bolum, renk), p)
        p = re.sub(r'href="#p-(\d+)"', r'href="#s\1"', p)
        p = p.replace('src="gorseller/', 'src="/cikti/gorseller/').replace('src="logo-yatay.png"', 'src="/cikti/logo-yatay.png"')
        for m in re.finditer(r'data-aile="([^"]+)"|id="f-([^"]+)"', p):
            aileler.setdefault(html.unescape(m.group(1) or m.group(2)), no)
        if yeni:
            cikis.append(p.strip())
            continue
        p = re.sub(r'id="f-([^"]+)"', r'id="f-\1" data-aile="\1"', p)

        # ürün görsellerine galeri öznitelikleri (sözleşmedeki .foto kancası)
        def foto(m):
            etiket = m.group(0)
            if 'class="ph ' not in etiket or "opi" in etiket:
                return etiket
            sonra = p[m.end():m.end() + 4000]
            u = re.search(r'href="(https://alacamdagitim\.com/products/([^"?]+)[^"]*)"', sonra)
            src = re.search(r'src="([^"]+)"', etiket).group(1)
            galeri, baslik, url = [src], "", ""
            if u:
                handle = urllib.parse.unquote(html.unescape(u.group(2)))
                url = html.unescape(u.group(1))
                pr = urunler.get(handle)
                if pr:
                    baslik = pr.get("title") or ""
                    imgs = [i for i in (pr.get("images") or []) if isinstance(i, str)]
                    if not imgs and pr.get("image"):
                        imgs = [pr["image"]]
                    if imgs:
                        galeri = imgs[:8]
            if not baslik:
                h = re.findall(r'<h3>(.*?)</h3>', p[:m.start()])
                baslik = re.sub(r"<[^>]+>", "", html.unescape(h[-1])) if h else ""
            ek = ' data-galeri="%s" data-baslik="%s"%s' % (
                html.escape("|".join(galeri)), html.escape(baslik),
                (' data-url="%s"' % html.escape(url)) if url else "")
            return etiket.replace('class="ph ', 'class="foto ph ', 1).replace("<img ", "<img" + ek + " ", 1)
        p = re.sub(r"<img [^>]*>", foto, p)
        cikis.append(p.strip())

    # dizin: içindekiler sayfası + bölüm açılışları
    dizin = []
    toc = cikis[1] if len(cikis) > 1 else ""
    for li in re.findall(r'<li(?: style="([^"]*)")?><b class="tn">(\d\d)</b>(.*?)</li>', toc):
        stil, no, ic = li
        rm = re.search(r'--bolum:(#[0-9A-Fa-f]{6})', stil or "")
        h = re.search(r'<h3><a href="#s(\d+)">(.*?)</a></h3>', ic)
        if not h:
            continue
        acilis = int(h.group(1))
        bolum = {"no": no, "ad": html.unescape(h.group(2)), "sayfa": acilis, "renk": rm.group(1) if rm else RENK.get(no, "#8B5A3C"), "gruplar": []}
        op = cikis[acilis - 1] if acilis - 1 < len(cikis) else ""
        grup = None
        for og, sayfa, ad in re.findall(r'<li( class="og")?><a href="#s(\d+)">(?:<b>|<span>)(.*?)(?:</b>|</span>)', op):
            ad = html.unescape(re.sub(r"<[^>]+>", "", ad))
            if og:
                if "· devam" in ad:
                    continue
                grup = {"ad": ad, "sayfa": int(sayfa), "yapraklar": []}
                bolum["gruplar"].append(grup)
            elif grup is not None:
                grup["yapraklar"].append({"ad": ad, "sayfa": int(sayfa)})
        dizin.append(bolum)

    zaman = (datetime.now(timezone.utc) - timedelta(minutes=4)).isoformat(timespec="seconds")
    kaynak = "yedek" if YEDEK else "shopify"
    # CANLI-MIMARI.md "Yanıt biçimleri": kaynak ve zaman meta içinde
    return {"meta": {"kaynak": kaynak, "zaman": zaman, "surum": "sahte", "sayfa_sayisi": len(cikis)},
            "html": "\n".join(cikis), "css": css, "sayfa_sayisi": len(cikis), "dizin": dizin,
            "aileler": aileler, "parca": 1, "parca_sayisi": 1}


KITAP = None
KITAP_ZAMAN = 0


def kitap():
    """cikti/katalog.html değiştikçe (B yeniden ürettikçe) yeniden derler."""
    global KITAP, KITAP_ZAMAN
    try:
        z = os.path.getmtime(os.path.join(CIKTI, "katalog.html"))
    except OSError:
        z = 0
    if KITAP is None or z != KITAP_ZAMAN:
        KITAP, KITAP_ZAMAN = kitap_derle(), z
    return KITAP


def govde_parcasi(yol):
    with open(yol, encoding="utf-8") as f:
        s = f.read()
    i = s.find("<body")
    i = s.find(">", i) + 1
    j = s.rfind("</body>")
    g = s[i:j]
    return re.sub(r"<script[\s\S]*?</script>", "", g)


class Isleyici(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=SITE, **k)

    def log_message(self, fmt, *args):
        if "--sessiz" not in sys.argv:
            sys.stderr.write("[sahte] " + fmt % args + "\n")

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _gonder(self, kod, tur, veri):
        if isinstance(veri, str):
            veri = veri.encode("utf-8")
        self.send_response(kod)
        self.send_header("Content-Type", tur)
        self.send_header("Content-Length", str(len(veri)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(veri)

    def translate_path(self, path):
        yol = urllib.parse.unquote(urllib.parse.urlsplit(path).path)
        if yol.startswith("/cikti/gorseller/") or yol == "/cikti/logo-yatay.png":
            return os.path.join(CIKTI, os.path.normpath(yol[len("/cikti/"):]).lstrip("./"))
        if yol.startswith("/_test/"):
            return os.path.join(TEST, os.path.normpath(yol[len("/_test/"):]).lstrip("./"))
        return super().translate_path(path)

    def do_HEAD(self):
        if self.path.split("?")[0] == "/alacam-katalog.pdf":
            if PDF:
                return self._pdf()
            return self._gonder(404, "text/plain", "")
        return super().do_HEAD()

    def _pdf(self):
        yol = os.path.join(WEB, "alacam-katalog-2027.pdf")
        self.send_response(200)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(os.path.getsize(yol)))
        self.end_headers()
        if self.command != "HEAD":
            with open(yol, "rb") as f:
                self.wfile.write(f.read())

    def do_GET(self):
        global KITAP
        u = urllib.parse.urlsplit(self.path)
        if u.path == "/alacam-katalog.pdf":
            return self._pdf() if PDF else self._gonder(404, "text/plain", "yok")
        if u.path != "/api/katalog":
            return super().do_GET()
        q = urllib.parse.parse_qs(u.query)
        p = (q.get("p") or [""])[0]
        ref = self.headers.get("Referer", "")
        if "hata=1" in ref:
            return self._gonder(500, "text/plain", "sahte hata")
        if "yavas=1" in ref:
            time.sleep(2)
        if p == "kitap":
            KITAP = kitap()
            if "bicim=html" in ref:
                return self._gonder(200, "text/html; charset=utf-8",
                                    "<style>" + KITAP["css"] + "</style>\n" + KITAP["html"])
            return self._gonder(200, "application/json; charset=utf-8", json.dumps(KITAP, ensure_ascii=False))
        if p == "arama":
            with open(os.path.join(WEB, "arama.json"), encoding="utf-8") as f:
                return self._gonder(200, "application/json; charset=utf-8", f.read())
        if p == "css":
            with open(os.path.join(WEB, "katalog.css"), encoding="utf-8") as f:
                return self._gonder(200, "text/css; charset=utf-8", f.read())
        yol = None
        if p == "ana":
            yol = os.path.join(WEB, "index.html")
        m = re.fullmatch(r"bolum-(\d\d)", p)
        if m:
            for ad in sorted(os.listdir(WEB)):
                if ad.startswith(m.group(1) + "-") and ad.endswith(".html"):
                    yol = os.path.join(WEB, ad)
            if not yol:
                return self._gonder(404, "application/json", json.dumps({"hata": "bolum_yok"}))
        if yol:
            g = govde_parcasi(yol)
            if "bicim=json" in ref:   # diğer biçimi denemek için
                return self._gonder(200, "application/json; charset=utf-8", json.dumps({"html": g}, ensure_ascii=False))
            return self._gonder(200, "text/html; charset=utf-8", g)
        return self._gonder(404, "application/json", json.dumps({"hata": "bilinmeyen parça"}))


if __name__ == "__main__":
    t = time.time()
    kitap()
    print("kitap: %d sayfa, %d bölüm, %d aile (%.1f sn)" % (KITAP["sayfa_sayisi"], len(KITAP["dizin"]),
                                                           len(KITAP["aileler"]), time.time() - t))
    print("http://127.0.0.1:%d/" % PORT)
    ThreadingHTTPServer(("127.0.0.1", PORT), Isleyici).serve_forever()
