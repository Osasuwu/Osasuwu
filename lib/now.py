"""Now playing on Spotify, drawn as a ridge: the song is a mountain profile seeded by its id,
and a walker marks how far into it the listener is. Paused or idle -> the last played track.

    fetch(client_id, client_secret, refresh_token) -> dict | None
    render(data) -> str  (SVG)
    DEMO: sample states for layout work, ?demo=playing|paused|idle
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import random
import urllib.parse
import urllib.request

try:
    from card import RED, W, clip, esc, svg
except ImportError:
    from .card import RED, W, clip, esc, svg

H = 112
ART = 72
X0 = 0
RX0, RX1 = 340, W  # the ridge band
RY_TOP, RY_BASE = 22, 92


def _get(url: str, token: str) -> dict | None:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=2.5) as r:
        if r.status == 204:
            return None
        raw = r.read()
        return json.loads(raw) if raw else None


def _image(url: str) -> str:
    """Album art inlined: an SVG inside <img> may not load anything external."""
    with urllib.request.urlopen(url, timeout=2) as r:
        return "data:image/jpeg;base64," + base64.b64encode(r.read()).decode()


def _pick(track: dict) -> dict:
    imgs = sorted(track["album"]["images"], key=lambda i: i.get("width") or 0)
    small = next((i for i in imgs if (i.get("width") or 0) >= ART), imgs[-1] if imgs else None)
    return {"id": track["id"], "title": track["name"], "artist": ", ".join(a["name"] for a in track["artists"]),
            "duration": track["duration_ms"] / 1000, "art_url": small["url"] if small else None}


def track_url(d: dict | None) -> str:
    """Where the card's link goes: the track on the card, or Spotify itself when there is none."""
    return f"https://open.spotify.com/track/{d['id']}" if d and d.get("id") else "https://open.spotify.com/"


def fetch(client_id: str, client_secret: str, refresh_token: str, art: bool = True) -> dict | None:
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    req = urllib.request.Request(
        "https://accounts.spotify.com/api/token",
        urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": refresh_token}).encode(),
        {"Authorization": f"Basic {basic}", "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=2.5) as r:
        token = json.load(r)["access_token"]
    cur = _get("https://api.spotify.com/v1/me/player/currently-playing", token)
    if cur and cur.get("item") and cur.get("currently_playing_type") == "track":
        d = _pick(cur["item"])
        d.update(state="playing" if cur.get("is_playing") else "paused", progress=cur.get("progress_ms", 0) / 1000)
    else:
        recent = _get("https://api.spotify.com/v1/me/player/recently-played?limit=1", token) or {}
        items = recent.get("items") or []
        if not items:
            return None
        d = _pick(items[0]["track"])
        d.update(state="idle", progress=0)
    if art and d.get("art_url"):
        try:
            d["art"] = _image(d["art_url"])
        except OSError:
            pass
    return d


def _ridge(seed: str) -> list[tuple[float, float]]:
    """A mountain profile unique to the song: a few peaks, rougher at small scale."""
    rnd = random.Random(int(hashlib.sha1(seed.encode()).hexdigest()[:8], 16))
    waves = [(rnd.uniform(.8, 1.0), 1.0, rnd.uniform(0, 6.3)), (rnd.uniform(.35, .55), 2.3, rnd.uniform(0, 6.3)),
             (rnd.uniform(.15, .25), 5.1, rnd.uniform(0, 6.3)), (rnd.uniform(.05, .1), 13.7, rnd.uniform(0, 6.3))]
    n, pts = 120, []
    for i in range(n + 1):
        t = i / n
        v = sum(a * math.sin(f * math.pi * 2 * t + p) for a, f, p in waves)
        edge = math.sin(math.pi * t) ** .6  # starts and ends low, like walking in and out
        pts.append((t, edge * (.55 + .45 * v / 1.6)))
    lo, hi = min(p[1] for p in pts), max(p[1] for p in pts)
    return [(RX0 + t * (RX1 - RX0), RY_BASE - (v - lo) / (hi - lo) * (RY_BASE - RY_TOP)) for t, v in pts]


def _path(pts) -> str:
    return "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)


def _fmt(sec: float) -> str:
    return f"{int(sec // 60)}:{int(sec % 60):02d}"


def render(d: dict | None) -> str:
    if not d:
        return svg(56, f'<text x="{X0}" y="32" font-size="13" class="soft">Quiet for now: nothing on Spotify lately.</text>',
                   "", "Nothing playing")
    pts = _ridge(d["id"])
    line = _path(pts)
    area = line + f" L{RX1} {RY_BASE} L{RX0} {RY_BASE} Z"
    frac = max(0.0, min(1.0, d["progress"] / d["duration"])) if d["duration"] else 0
    playing = d["state"] == "playing"
    remain = max(1.0, d["duration"] - d["progress"])
    px = RX0 + frac * (RX1 - RX0)

    head = {"playing": "Listening now", "paused": "Paused", "idle": "Last played"}[d["state"]]
    art = (f'<image href="{d["art"]}" x="{X0}" y="{(H - ART) / 2}" width="{ART}" height="{ART}" clip-path="url(#ac)" '
           f'preserveAspectRatio="xMidYMid slice"/>' if d.get("art") else
           f'<rect x="{X0}" y="{(H - ART) / 2}" width="{ART}" height="{ART}" rx="6" class="fillsoft"/>')
    tx = X0 + ART + 16
    text = (f'<text x="{tx}" y="36" font-size="12" class="soft">{head}</text>'
            f'<text x="{tx}" y="60" font-size="15.5" font-weight="600" class="ink">{esc(clip(d["title"], RX0 - tx - 28, 15.5))}</text>'
            f'<text x="{tx}" y="81" font-size="13" class="soft">{esc(clip(d["artist"], RX0 - tx - 28, 13))}</text>')

    # the walked part of the ridge, and the walker itself
    walked_w = f'{frac * (RX1 - RX0):.1f}'
    grow = (f'<animate attributeName="width" from="{walked_w}" to="{RX1 - RX0}" dur="{remain:.1f}s" fill="freeze"/>'
            if playing else "")
    walker_motion = ""
    if playing:
        rest = [(x, y) for x, y in pts if x >= px]
        if len(rest) > 1:
            rel = _path([(x - px, y - _y_at(pts, px)) for x, y in [(px, _y_at(pts, px))] + rest])
            walker_motion = f'<animateMotion path="{rel}" dur="{remain:.1f}s" fill="freeze"/>'
    wy = _y_at(pts, px)
    pulse = (f'<circle r="5" fill="none" stroke="{RED}" stroke-width="1.4">'
             f'<animate attributeName="r" values="5;12" dur="1.8s" repeatCount="indefinite"/>'
             f'<animate attributeName="opacity" values=".8;0" dur="1.8s" repeatCount="indefinite"/></circle>'
             if playing else "")
    walker = (f'<g transform="translate({px:.1f} {wy:.1f})"><g>{walker_motion}{pulse}'
              f'<circle r="4.5" fill="{RED}"/></g></g>')
    times = (f'<text x="{RX0}" y="{RY_BASE + 16}" font-size="11" class="faint">{_fmt(d["progress"]) if d["state"] != "idle" else ""}</text>'
             f'<text x="{RX1}" y="{RY_BASE + 16}" font-size="11" text-anchor="end" class="faint">{_fmt(d["duration"])}</text>')
    body = (f'<defs><clipPath id="ac"><rect x="{X0}" y="{(H - ART) / 2}" width="{ART}" height="{ART}" rx="6"/></clipPath>'
            f'<clipPath id="walked"><rect x="{RX0}" y="0" width="{walked_w}" height="{H}">{grow}</rect></clipPath></defs>'
            f'{art}{text}<path d="{area}" class="ridge"/>'
            f'<path d="{area}" class="played" clip-path="url(#walked)"/>'
            f'{times}{walker if d["state"] != "idle" else ""}')
    return svg(H, body, "", f'{head}: {d["title"]} by {d["artist"]}')


def _y_at(pts, x: float) -> float:
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0 or 1)
    return pts[-1][1]


DEMO = {
    "playing": {"id": "5KONnBIQ9LqCxyeSPin26k", "title": "Wildfire", "artist": "Demo Artist", "duration": 214,
                "progress": 61, "state": "playing"},
    "paused": {"id": "1nZKDrM9tcrKuFtW1yQ1qB", "title": "Long Road Down", "artist": "Another Band", "duration": 251,
               "progress": 170, "state": "paused"},
    "idle": {"id": "3xYz", "title": "Morning on the Ridge", "artist": "Someone Quiet", "duration": 188,
             "progress": 0, "state": "idle"},
}
