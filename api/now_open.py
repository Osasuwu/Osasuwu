"""Vercel function: /now/open (rewritten to /api/now_open) -> 302 to the track the now card shows."""
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
import web  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        web.redirect(self, web.now_link(self.path))
