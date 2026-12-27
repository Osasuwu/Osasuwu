"""One response path for every card: the Vercel functions and the local dev server share it."""
from __future__ import annotations

import os
import traceback
from datetime import datetime
from urllib.parse import parse_qs, urlparse

import journal
import line
import now

# How long Vercel's CDN may reuse a card. The hero is coloured per visit; the cards call
# rate-limited APIs, so the CDN keeps them briefly. Browsers and GitHub's image proxy are
# told not to keep anything (max-age=0).
CACHE = {
    "hero": "no-cache, no-store, must-revalidate, max-age=0",
    "journal": "public, max-age=0, s-maxage=300, stale-while-revalidate=900",
    "now": "public, max-age=0, s-maxage=15, stale-while-revalidate=30",
}


def draw(card: str, path: str, env=os.environ) -> tuple[int, str]:
    q = {k: v[0] for k, v in parse_qs(urlparse(path).query).items()}
    try:
        if card == "hero":
            when = datetime.fromisoformat(q["at"]).replace(tzinfo=line.ALMATY) if "at" in q else None
            return 200, line.render(when, q.get("part"))
        if card == "journal":
            try:
                # A value piped in from Windows PowerShell can carry a BOM: strip it with the whitespace.
                return 200, journal.render(journal.fetch(env["GH_TOKEN"].strip("﻿ \r\n")))
            except Exception as e:  # noqa: BLE001 - a broken card must still be an image
                traceback.print_exc()
                return 200, journal.error_card(type(e).__name__)
        if card == "now":
            if "demo" in q:
                return 200, now.render(now.DEMO.get(q["demo"]))
            try:
                return 200, now.render(now.fetch(env["SPOTIFY_CLIENT_ID"], env["SPOTIFY_CLIENT_SECRET"],
                                                 env["SPOTIFY_REFRESH_TOKEN"]))
            except Exception:  # noqa: BLE001
                traceback.print_exc()
                return 200, now.render(None)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        return 500, f"<svg xmlns='http://www.w3.org/2000/svg'><!-- {type(e).__name__} --></svg>"
    return 404, "<svg xmlns='http://www.w3.org/2000/svg'/>"


def now_link(path: str, env=os.environ) -> str:
    """The track the now card shows, for the link around it. Same cache window as the card."""
    q = {k: v[0] for k, v in parse_qs(urlparse(path).query).items()}
    if "demo" in q:
        return now.track_url(now.DEMO.get(q["demo"]))
    try:
        return now.track_url(now.fetch(env["SPOTIFY_CLIENT_ID"], env["SPOTIFY_CLIENT_SECRET"],
                                       env["SPOTIFY_REFRESH_TOKEN"], art=False))
    except Exception:  # noqa: BLE001 - a broken lookup still has to land somewhere
        traceback.print_exc()
        return now.track_url(None)


def redirect(h, url: str) -> None:
    h.send_response(302)
    h.send_header("Location", url)
    h.send_header("Cache-Control", CACHE["now"])
    h.send_header("Content-Length", "0")
    h.end_headers()


def send(h, card: str, env=os.environ) -> None:
    status, body = draw(card, h.path, env)
    raw = body.encode()
    h.send_response(status)
    h.send_header("Content-Type", "image/svg+xml; charset=utf-8")
    h.send_header("Cache-Control", CACHE.get(card, "no-store"))
    h.send_header("Content-Length", str(len(raw)))
    h.end_headers()
    h.wfile.write(raw)
