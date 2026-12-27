"""The profile header: one line drawing, coloured by where the sun stands in Almaty right now.

line.svg is the whole animation with two placeholders, line-palettes.json the four colour sets.
"""
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
LAT, LON = 43.24, 76.89
ALMATY = timezone(timedelta(hours=5))  # no summer time


def sun_height(now):
    """Degrees above the horizon, good to about half a degree."""
    now = now.astimezone(timezone.utc)
    hours = now.hour + now.minute / 60
    g = 2 * math.pi / 365 * (now.timetuple().tm_yday - 1 + (hours - 12) / 24)
    eq = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                   - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
           + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    angle = math.radians((hours * 60 + eq + 4 * LON) / 4 - 180)
    lat = math.radians(LAT)
    return math.degrees(math.asin(math.sin(lat) * math.sin(dec)
                                  + math.cos(lat) * math.cos(dec) * math.cos(angle)))


def part_of_day(now):
    h = sun_height(now)
    if h < -5:
        return "night"
    if h > 9:
        return "day"
    return "dawn" if now.astimezone(ALMATY).hour < 13 else "dusk"


def render(now=None, part=None):
    """The SVG text. `part` forces dawn, day, dusk or night, for checks."""
    now = now or datetime.now(timezone.utc)
    part = part or part_of_day(now)
    palette = json.loads((HERE / "line-palettes.json").read_text("utf-8"))[part]
    label = (f"One line turns from a snowboard into a surfboard, a kayak, a bike, a wingsuit and skis, "
             f"{now.astimezone(ALMATY):%H:%M} in Almaty, {part}")
    return (HERE / "line.svg").read_text("utf-8").replace("/*LABEL*/", label, 1).replace("/*PALETTE*/", palette, 1)
