"""Shared look for the small cards under the hero: system font, two themes, one accent."""
from __future__ import annotations

from html import escape

W = 840
FONT = '-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans",Helvetica,Arial,sans-serif'
RED = "#a3262a"  # Aport red: merged flags, failures, the playing marker
GOLD = "#c9a04a"  # steppe gold: passed checkpoints

# Text and line colours per theme. GitHub shows README images on white or #0d1117, so the
# card is transparent and only the ink changes with the viewer's colour scheme.
THEME = """
.inks{stroke:#1f2328}.ink{fill:#1f2328}.soft{fill:#59636e}.faint{fill:#8c959f}.line{stroke:#d0d7de}.fillsoft{fill:#d0d7de}
.pass{fill:#3b4658}.ridge{fill:#3b4658;opacity:.16}.played{fill:#3b4658;opacity:.55}
@media (prefers-color-scheme:dark){
.inks{stroke:#e6edf3}.ink{fill:#e6edf3}.soft{fill:#9198a1}.faint{fill:#6e7681}.line{stroke:#30363d}.fillsoft{fill:#30363d}
.pass{fill:#c9a04a}.ridge{fill:#c9a04a;opacity:.14}.played{fill:#c9a04a;opacity:.5}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def esc(s: str) -> str:
    return escape(s, quote=True)


def clip(s: str, px: float, size: float = 13) -> str:
    """Cut text to roughly px wide at the given font size (no font metrics in an SVG image)."""
    budget = px / (size * 0.53)
    out, used = "", 0.0
    for ch in s:
        w = 1.25 if ord(ch) > 0x2E80 else (0.6 if ch in "il.,:;'|! " else 1.0)
        if used + w > budget:
            return out.rstrip() + "…"
        out, used = out + ch, used + w
    return out


def svg(h: int, body: str, css: str = "", label: str = "") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
            f'role="img" aria-label="{esc(label)}" font-family=\'{FONT}\'>'
            f"<style>{THEME}{css}</style>{body}</svg>")
