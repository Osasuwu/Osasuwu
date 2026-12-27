"""Trail log: the newest jarvis pull requests walking through their seven merge gates,
plus how many pull requests merged this week in public and in private repos.

    fetch(token) -> dict      (GitHub GraphQL; private repos are only ever counted, never named)
    render(data) -> str       (SVG)
"""
from __future__ import annotations

import json
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from card import RED, W, clip, esc, svg
except ImportError:  # imported as lib.journal
    from .card import RED, W, clip, esc, svg

OWNER, REPO, LOGIN = "Osasuwu", "jarvis", "Osasuwu"
ROWS = 5
# The order a pull request meets them in, left to right along its route.
GATES = [
    ("require-linked-issue", "issue"),
    ("ruff", "lint"),
    ("pytest", "tests"),
    ("gitleaks", "secrets"),
    ("code-gate", "review"),
    ("risk-tier", "risk"),
    ("waiting-human-review", "human"),
]

QUERY = """
query($pub: String!, $priv: String!) {
  repository(owner: "%s", name: "%s") {
    pullRequests(last: %d, orderBy: {field: UPDATED_AT, direction: ASC}, states: [OPEN, MERGED]) {
      nodes { number title state isDraft mergedAt
        commits(last: 1) { nodes { commit { statusCheckRollup { contexts(first: 80) { nodes {
          __typename
          ... on CheckRun { name status conclusion }
          ... on StatusContext { context state }
        } } } } } } }
    }
  }
  pub: search(query: $pub, type: ISSUE) { issueCount }
  priv: search(query: $priv, type: ISSUE) { issueCount }
}
""" % (OWNER, REPO, ROWS)


def _gate_states(contexts: list[dict]) -> list[str]:
    """pass | fail | wait | none for each gate; the last real run of a gate wins."""
    seen: dict[str, str] = {}
    for c in contexts:
        if c.get("__typename") == "CheckRun":
            name = c["name"]
            if c["status"] != "COMPLETED":
                state = "wait"
            else:
                state = {"SUCCESS": "pass", "NEUTRAL": "pass", "SKIPPED": None, "CANCELLED": None}.get(
                    c["conclusion"], "fail")
        else:
            name = c.get("context", "")
            state = {"SUCCESS": "pass", "PENDING": "wait", "EXPECTED": "wait"}.get(c.get("state"), "fail")
        if state is not None:
            seen[name] = state
    return [seen.get(g, "none") for g, _ in GATES]


def fetch(token: str, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    base = f"is:pr author:{LOGIN} is:merged merged:>={since}"
    body = json.dumps({"query": QUERY, "variables": {"pub": base + " is:public", "priv": base + " is:private"}})
    req = urllib.request.Request("https://api.github.com/graphql", body.encode(), {
        "Authorization": f"bearer {token}", "Content-Type": "application/json", "User-Agent": "profile-card"})
    with urllib.request.urlopen(req, timeout=3) as r:
        d = json.load(r)
    if "errors" in d:
        raise RuntimeError(d["errors"][0].get("message", "graphql error"))
    d = d["data"]
    prs = []
    for n in reversed(d["repository"]["pullRequests"]["nodes"]):  # newest first
        rollup = (n["commits"]["nodes"] or [{}])[0].get("commit", {}).get("statusCheckRollup") or {}
        prs.append({
            "number": n["number"], "title": n["title"],
            "state": "draft" if n["isDraft"] else n["state"].lower(),
            "gates": _gate_states((rollup.get("contexts") or {}).get("nodes") or []),
        })
    return {"prs": prs, "public": d["pub"]["issueCount"], "private": d["priv"]["issueCount"]}


# layout
X0, TITLE_W = 0, 450
GX0, GSTEP = 500, 44  # first gate column, spacing
FLAG_X = GX0 + GSTEP * len(GATES) + 6
TOP, ROW = 46, 36


def _row(i: int, pr: dict) -> str:
    y = TOP + i * ROW + 18
    t0 = .25 + i * .14  # this row starts walking
    out = [f'<g class="r" style="animation-delay:{t0:.2f}s">',
           f'<text x="{X0}" y="{y + 4.5}" font-size="13" class="faint">#{pr["number"]}</text>',
           f'<text x="{X0 + 52}" y="{y + 4.5}" font-size="13.5" class="ink">{esc(clip(pr["title"], TITLE_W - 52, 13.5))}</text>']
    end = FLAG_X if pr["state"] == "merged" else GX0 + GSTEP * (len(GATES) - 1)
    out.append(f'<path d="M{GX0 - 14} {y}H{end}" class="line route" stroke-width="1.5" '
               f'style="animation-delay:{t0:.2f}s"/>')
    for k, st in enumerate(pr["gates"]):
        x, d = GX0 + k * GSTEP, t0 + .12 + k * .07
        style = f' style="animation-delay:{d:.2f}s"'
        if st == "pass":
            out.append(f'<circle cx="{x}" cy="{y}" r="4.5" class="pass dot"{style}/>')
        elif st == "fail":
            out.append(f'<g class="dot"{style}><circle cx="{x}" cy="{y}" r="6" fill="none" stroke="{RED}" '
                       f'stroke-width="1.6"/><circle cx="{x}" cy="{y}" r="2.2" fill="{RED}"/></g>')
        elif st == "wait":
            out.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="none" stroke-width="1.6" class="line dot wait"{style}/>')
        else:
            out.append(f'<circle cx="{x}" cy="{y}" r="2" class="fillsoft dot"{style}/>')
    d = t0 + .12 + len(GATES) * .07
    if pr["state"] == "merged":  # summit flag
        out.append(f'<g class="dot" style="animation-delay:{d:.2f}s;transform-origin:{FLAG_X}px {y}px">'
                   f'<path d="M{FLAG_X} {y + 6}V{y - 11}" stroke-width="1.6" class="inks"/>'
                   f'<path d="M{FLAG_X} {y - 11}l11 3.5-11 3.5z" fill="{RED}"/></g>')
    else:  # still on the way: a camp
        label = "draft" if pr["state"] == "draft" else "open"
        out.append(f'<text x="{FLAG_X - 8}" y="{y + 4}" font-size="11.5" class="soft dot" '
                   f'style="animation-delay:{d:.2f}s">{label}</text>')
    out.append("</g>")
    return "".join(out)


CSS = """
.r{animation:fade .5s ease-out both}
.route{stroke-dasharray:420;animation:walk 1.1s ease-out both}
.dot{transform-box:fill-box;transform-origin:center;animation:pop .32s cubic-bezier(.3,1.6,.5,1) both}
.wait{animation:pop .32s cubic-bezier(.3,1.6,.5,1) both,breathe 2.4s ease-in-out 1.5s infinite}
@keyframes fade{from{opacity:0}}
@keyframes walk{from{stroke-dashoffset:420}}
@keyframes pop{from{transform:scale(0)}}
@keyframes breathe{50%{opacity:.35}}
"""


def render(data: dict) -> str:
    prs = data["prs"][:ROWS]
    h = TOP + len(prs) * ROW + 44
    head = [f'<text x="{X0}" y="24" font-size="13" class="soft">Newest pull requests in jarvis, and the gates each one passes before it merges</text>']
    for k, (_, label) in enumerate(GATES):
        head.append(f'<text x="{GX0 + k * GSTEP}" y="{TOP - 6}" font-size="11" text-anchor="middle" class="faint">{label}</text>')
    head.append(f'<text x="{FLAG_X + 4}" y="{TOP - 6}" font-size="11" text-anchor="middle" class="faint">merged</text>')
    rows = "".join(_row(i, pr) for i, pr in enumerate(prs))
    pub, priv = data["public"], data["private"]
    foot = (f'<text x="{X0}" y="{h - 16}" font-size="12.5" class="soft">This week: {pub} merged in public repos, '
            f'{priv} more in private ones.</text>')
    return svg(h, "".join(head) + rows + foot, CSS, "Newest pull requests in jarvis and their merge gates")


def error_card(msg: str) -> str:
    return svg(60, f'<text x="{X0}" y="34" font-size="13" class="soft">The trail log is offline right now ({esc(msg)}).</text>',
               "", "Trail log offline")


if __name__ == "__main__":
    import subprocess
    import sys
    tok = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
    data = fetch(tok)
    if "--json" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=1))
    else:
        sys.stdout.write(render(data))
