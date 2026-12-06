"""GET|HEAD|POST /api/toptan?i=… — toptan giriş, fiyat, sipariş, başvuru (sözleşme: canli/toptan/SOZLESME.md)."""
import os
import sys
from http.server import BaseHTTPRequestHandler

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_KOK, os.path.join(_KOK, "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from canli.toptan import http as toptan  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        toptan.isle(self)

    def do_HEAD(self):
        toptan.isle(self)

    def do_POST(self):
        toptan.isle(self)

    def log_message(self, *args):  # istek günlüğü yazılmaz (adres ve çerez içerir)
        pass
