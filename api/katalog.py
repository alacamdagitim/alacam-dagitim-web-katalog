"""GET /api/katalog?p=veri|kitap|ana|bant-N|arama|suz|css — canlı katalog (biçimler: CANLI-MIMARI.md > Yanıt biçimleri)."""
import os
import sys
from http.server import BaseHTTPRequestHandler

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_KOK, os.path.join(_KOK, "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from canli import yanit  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        yanit.katalog_get(self)

    def do_HEAD(self):
        yanit.katalog_get(self)

    def log_message(self, *args):  # istek günlüğü yazılmaz
        pass
