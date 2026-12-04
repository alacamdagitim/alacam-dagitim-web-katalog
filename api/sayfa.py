"""GET / ve /index.html — kitap görünümünün HTML'i.

Statik şablona (canli/sablon_kitap.html) bağlantı önizlemesi bilgilerini ekler:
WhatsApp, Telegram, iMessage vb. linki paylaşınca görünen başlık, açıklama (günün tarihiyle) ve görsel.
"""
import os
import sys
from http.server import BaseHTTPRequestHandler

_KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (_KOK, os.path.join(_KOK, "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from canli import onizleme  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        onizleme.sayfa_get(self)

    def do_HEAD(self):
        onizleme.sayfa_get(self)

    def log_message(self, *args):
        pass
