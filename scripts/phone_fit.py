#!/usr/bin/env python3
"""Phone fit for the standalone tool pages under writeups/.

House rule: no page may scroll sideways at 390 px. The tool pages are written
by many generators, each with its own inline style. ``fit(html)`` adds one
shared block of phone rules before the page's first ``</style>`` and a viewport
tag when the page has none. It is idempotent: a page that already has the
block is returned unchanged. Desktop layout is untouched (the rules sit inside
a max-width media query).

Generators call it at write time:  OUT.write_text(fit(page_html))
To refit pages already built:      python3 scripts/phone_fit.py writeups/a.html ...
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

MARK = "/* phone-fit v1 */"
CSS = (
    MARK
    + "@media (max-width:699px){"
    "h1,h2,h3,h4,h5,h6,p,li,dt,dd,summary,label,figcaption,blockquote,a,span,b,strong,em,code{overflow-wrap:anywhere}"
    "th,td,th *,td *{overflow-wrap:normal}"
    "img,svg,video,canvas,iframe,input,select,textarea{max-width:100%}"
    "select{width:100%}"
    "pre{white-space:pre-wrap;overflow-wrap:anywhere}"
    "table{display:block;max-width:100%;overflow-x:auto}th,td{min-width:7em}"
    "}"
)
VIEWPORT = '<meta name="viewport" content="width=device-width,initial-scale=1">'


def fit(html: str) -> str:
    if MARK in html:
        return html
    if not re.search(r"<meta\s+name=['\"]viewport['\"]", html, re.I):
        m = re.search(r"<meta\s+charset=['\"]?[^'\">]+['\"]?\s*/?>", html, re.I)
        html = html[: m.end()] + VIEWPORT + html[m.end():] if m else VIEWPORT + html
    i = html.find("</style>")
    if i < 0:
        h = html.lower().find("</head>")
        block = f"<style>{CSS}</style>"
        return html[:h] + block + html[h:] if h >= 0 else block + html
    return html[:i] + CSS + html[i:]


def main(paths: list[str]) -> int:
    for p in map(Path, paths):
        old = p.read_text(encoding="utf-8")
        new = fit(old)
        if new != old:
            p.write_text(new, encoding="utf-8")
            print(f"fitted {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
