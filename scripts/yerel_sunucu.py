"""Yerel geliştirme sunucusu: http://127.0.0.1:8780

  /api/katalog, /api/durum  -> api/katalog.py ve api/durum.py'deki handler sınıflarının do_GET'i (Vercel ile aynı kod)
  /api/toptan, /toptan/donus -> api/toptan.py (GET, HEAD, POST). Shopify ayarı yoksa toptan giriş YEREL DENEME arka ucuyla
                                çalışır (örnek giriş sayfası, uydurma fiyatlar; kayıtlar: /api/toptan?i=deneme-kutu)
  diğer her yol              -> site/ klasöründen statik dosya; orada yoksa arsiv-tasarim/ (yayından çıkarılan tasarım arşivi:
                                yalnız yerelde, http://127.0.0.1:PORT/tasarimlar.html)

Proje kökünde .env varsa (SHOPIFY_SHOP=…, SHOPIFY_CLIENT_ID=…, SHOPIFY_CLIENT_SECRET=…) yüklenir; değerler yazılmaz.
Ayar yoksa katalog veri/yedek/urunler.json ile çalışır.

  python3 -I scripts/yerel_sunucu.py [--port 8780] [--deneme-dosya YOL]
"""
import functools
import importlib.util
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from canli import ortam, shopify  # noqa: E402


def _modul(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(argv):
    adlar = ortam.env_yukle()
    port = int(argv[argv.index("--port") + 1]) if "--port" in argv else 8780
    katalog = _modul("api_katalog", ROOT / "api" / "katalog.py").handler
    durum = _modul("api_durum", ROOT / "api" / "durum.py").handler
    sayfa = _modul("api_sayfa", ROOT / "api" / "sayfa.py").handler
    toptan = _modul("api_toptan", ROOT / "api" / "toptan.py").handler
    yollar = {"/api/katalog": katalog, "/api/durum": durum, "/api/sayfa": sayfa, "/api/toptan": toptan,
              "/toptan/donus": toptan, "": sayfa, "/index.html": sayfa}   # Vercel'deki rewrites ile aynı
    toptan_kipi = "Shopify"
    if not shopify.ayar_var():   # Shopify ayarı yok: toptan giriş yerel deneme arka ucuyla (Vercel'de açılamaz)
        from canli.toptan import deneme
        dosya = argv[argv.index("--deneme-dosya") + 1] if "--deneme-dosya" in argv else None
        toptan_kipi = "yerel deneme, kayıtlar: %s" % deneme.etkinlestir(dosya).dosya

    class Isleyici(SimpleHTTPRequestHandler):
        def _api(self):
            sinif = yollar.get(urlsplit(self.path).path.rstrip("/"))
            if sinif is None:
                return False
            sinif.do_GET(self)   # Vercel'deki handler ile aynı fonksiyon
            return True

        def translate_path(self, path):
            yol = super().translate_path(path)
            if not os.path.exists(yol):   # yayında olmayan tasarım arşivi (arsiv-tasarim/) yerelde aynı adresle açılır
                try:
                    ek = (ROOT / "arsiv-tasarim" / os.path.relpath(yol, self.directory)).resolve()
                    if ek.exists() and (ROOT / "arsiv-tasarim").resolve() in ek.parents:
                        return str(ek)
                except ValueError:
                    pass
            return yol

        def do_GET(self):
            if not self._api():
                super().do_GET()

        def do_HEAD(self):
            if urlsplit(self.path).path.startswith(("/api/", "/toptan/")):
                return self._api() or self.send_error(404)
            super().do_HEAD()

        def do_POST(self):
            sinif = yollar.get(urlsplit(self.path).path.rstrip("/"))
            if sinif is None or not hasattr(sinif, "do_POST"):
                return self.send_error(405)
            sinif.do_POST(self)

        def end_headers(self):
            yol = urlsplit(self.path).path
            if not yol.startswith(("/api/", "/toptan/")) and yol not in ("/", "/index.html"):
                self.send_header("Cache-Control", "no-store")
            super().end_headers()

        def log_message(self, fmt, *args):
            sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % args))

    site = ROOT / "site"
    handler = functools.partial(Isleyici, directory=str(site))
    srv = ThreadingHTTPServer(("127.0.0.1", port), handler)
    srv.daemon_threads = True
    print("http://127.0.0.1:%d  (site/: %s, .env: %s, toptan: %s)" % (
        port, "var" if site.is_dir() else "YOK", ("yüklendi: " + ", ".join(adlar)) if adlar else "yok", toptan_kipi),
        flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
