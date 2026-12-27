"""Vercel function: /journal.svg (rewritten to /api/journal)."""
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))
import web  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        web.send(self, "journal")
