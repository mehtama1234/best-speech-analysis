#!/usr/bin/env python3
"""Shared pieces for the house-style reader pages.

This module holds three things that the page builders share:

1. ``page()``: the page frame. It links the current house kit, vendored in
   ``writeups/kit`` (tokens, fonts, board and course styles, theme button), then
   ``writeups/site/bridge.css`` (built from the kit's tokens by
   ``scripts/build_kit_bridge.py``), the older layout parts still kept in
   ``writeups/house-kit`` and the small project sheet ``writeups/site/site.css``.
2. ``render_markdown()``: a small Markdown renderer written with the standard
   library only. It handles headings, paragraphs, nested lists, tables, fenced
   code, block quotes, rules, links, images, emphasis and inline code. Raw HTML
   in the source is shown as text, except for bare ``<a id="..."></a>`` anchors.
3. ``pipeline_figure()``: one isometric line drawing made with the kit's
   drawkit library from real counts, with one evidence label.

Nothing here reads or changes research data.
"""

from __future__ import annotations

import html
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITEUPS = ROOT / "writeups"
KIT = WRITEUPS / "house-kit"          # older layout parts and drawkit
HOUSE_KIT = WRITEUPS / "kit"          # the current house kit (vendored, see kit/VENDORED)
sys.path.insert(0, str(KIT))

from drawkit.scene import Scene, defs  # noqa: E402  (vendored house kit, standard library only)

BRAND = "Speech patterns"
BRAND_SUB = "Study notes"

# The evidence labels a figure or a number may carry on these pages.
LABELS = ("Measured", "Simulated", "Planning estimate", "Assumed", "Not known", "Illustrative")
LABEL_MEANINGS = (
    ("Measured", "Counted from the project's own saved records."),
    ("Simulated", "Worked out by a program, not observed."),
    ("Planning estimate", "A number chosen to plan work, not observed."),
    ("Assumed", "Taken as true without a check."),
    ("Not known", "Nobody has checked this yet."),
    ("Illustrative", "A drawing that explains an idea. Its shapes are not data."),
)

esc = html.escape


# --------------------------------------------------------------------------- page frame

def rel(from_file: Path, to_file: Path) -> str:
    """A relative URL from one output file to another file."""
    return Path(os.path.relpath(to_file, from_file.parent)).as_posix()


def page(out: Path, *, title: str, description: str, body: str, nav_current: str = "", extra_head: str = "") -> str:
    """Wrap a page body in the shared frame. ``out`` is where the page will be written."""
    kit = rel(out, KIT / "components.css").rsplit("/", 1)[0]
    hk = rel(out, HOUSE_KIT / "tokens.css").rsplit("/", 1)[0]
    bridge = rel(out, WRITEUPS / "site/bridge.css")
    site_css = rel(out, WRITEUPS / "site/site.css")
    home = rel(out, WRITEUPS / "index.html")
    start = rel(out, WRITEUPS / "read/start-here.html")
    library = rel(out, WRITEUPS / "read/index.html")
    items = (("home", home, "Home"), ("start", start, "Start here"), ("library", library, "All write-ups"))
    cur = ' aria-current="page"'
    nav = "".join(f'<a href="{href}"{cur if key == nav_current else ""}>{label}</a>' for key, href, label in items)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="stylesheet" href="{hk}/tokens.css">
<link rel="stylesheet" href="{hk}/boards.css">
<link rel="stylesheet" href="{hk}/course.css">
<link rel="stylesheet" href="{hk}/slides.css">
<link rel="stylesheet" href="{bridge}">
<link rel="stylesheet" href="{kit}/components.css">
<link rel="stylesheet" href="{kit}/drawkit/drawkit.css">
<link rel="stylesheet" href="{kit}/premium.css">
<link rel="stylesheet" href="{site_css}">
<script src="{kit}/premium.js"></script>
{extra_head}</head>
<body>
{defs()}
<a class="hk-skip" href="#main">Skip to the page</a>
<header class="hk-appbar">
  <a class="hk-appbar__brand" href="{home}"><b>{BRAND}</b><span>{BRAND_SUB}</span></a>
  <nav class="hk-appbar__nav rs-nav" aria-label="Site">{nav}<button type="button" class="ck-theme rs-theme">Theme: auto</button></nav>
</header>
{body}
<script src="{hk}/charts.js"></script>
<script src="{hk}/course.js"></script>
</body>
</html>
"""


def hero(*, kicker: list[str], title_html: str, opening: list[str], figure_html: str = "", meta: list[str] | None = None) -> str:
    """The first screen: kicker, headline with an italic turn, a 2-3 sentence opening and one drawn figure."""
    k = "".join(f"<span>{esc(x)}</span>" for x in kicker)
    flags = "".join(f'<span class="hk-flag">{esc(m)}</span>' for m in (meta or []))
    paras = "".join(f"<p>{x}</p>" for x in opening)
    return f"""<section class="rs-opening" aria-labelledby="page-h">
  <div class="rs-opening__top">
    <div>
      <p class="hk-kicker">{k}</p>
      <h1 id="page-h" class="rs-opening__h">{title_html}</h1>
    </div>
    {f'<div class="hk-board__meta">{flags}</div>' if flags else ''}
  </div>
  <div class="rs-opening__open">{paras}</div>
  {f'<div class="rs-opening__fig">{figure_html}</div>' if figure_html else ''}
</section>"""


def counts(rows: list[tuple[str, str, str, str]], label: str) -> str:
    """A count row. Each row is (heading, figure, what it counts, evidence label). A "Not known" figure is drawn hatched."""
    cells = []
    for head, fig, what, lab in rows:
        state = ' data-state="notrun"' if lab == "Not known" else ""
        cells.append(
            f'<div{state}><dt>{esc(head)}</dt><dd><b class="hk-fig">{esc(fig)}</b><span>{esc(what)}</span>'
            f'<span class="rs-label">{esc(lab)}</span></dd></div>'
        )
    return f'<dl class="hk-counts rs-counts" aria-label="{esc(label)}">{"".join(cells)}</dl>'


def labels_key() -> str:
    rows = "".join(f"<li><b>{esc(k)}</b> {esc(v)}</li>" for k, v in LABEL_MEANINGS)
    return (
        '<details class="hk-fold rs-key"><summary><span>What the labels on numbers mean</span></summary>'
        f'<div class="hk-fold__body"><ul class="rs-keylist">{rows}</ul></div></details>'
    )


def numlabel(label: str) -> str:
    """The evidence label for a number in running text, set after the sentence that holds it."""
    return f' <span class="rs-numlabel">{esc(label)}</span>'


def next_step(href: str, label: str, why: str, more: list[tuple[str, str]] | None = None, why_html: str = "") -> str:
    """``why`` is plain text; ``why_html`` replaces it when the reason holds a labelled number."""
    links = "".join(f'<li><a href="{esc(h)}">{esc(t)}</a></li>' for h, t in (more or []))
    return f"""<section class="rs-next" aria-labelledby="next-h">
  <h2 id="next-h">Your next step</h2>
  <p>{why_html or esc(why)}</p>
  <p><a class="hk-btn" href="{esc(href)}">{esc(label)}</a></p>
  {f'<ul class="rs-next__more">{links}</ul>' if links else ''}
</section>"""


# --------------------------------------------------------------------------- figure

def pipeline_figure(stations: list[tuple[str, str]], focus: int, notrun: int | None, *, title: str, caption: str, n: int = 1,
                    label: str = "Illustrative", source: str = "") -> str:
    """Boxes in a row joined by tubes. ``stations`` holds (name, value) pairs taken from real records.
    The box at ``focus`` is the page's one rust mark; the box at ``notrun`` is drawn as a dashed ghost.
    House rule: Illustrative only when no station shows a number. A figure that shows counts takes
    ``label="Measured"`` and names the record the counts come from in ``source``."""
    if label == "Illustrative" and any(re.search(r"\d", v) for _n, v in stations):
        raise ValueError(f"{title!r} shows numbers, so it cannot be labelled Illustrative")
    if label == "Measured" and not source:
        raise ValueError(f"{title!r} is labelled Measured but names no source")
    S = Scene(14, gp=False)
    gap = 8
    S.slab(-1, -1, gap * (len(stations) - 1) + 6, 7, .5, grid=None)
    for i, (name, _value) in enumerate(stations):
        x = i * gap
        S.sub(name)
        if i == notrun:
            S.ghost(x, 0, .5, 4, 4, 3.2, key=x)
        else:
            S.shadow(x, 0, 4, 4, .8, .8)
            S.box(x, 0, .5, 4, 4, 3.2, cls="focus" if i == focus else "", key=x + 1)
        if i < len(stations) - 1:
            S.tube([(x + 4, 2, 2.1), (x + gap, 2, 2.1)], .3, key=x + 3)
    for i, (name, value) in enumerate(stations):
        state = "focus" if i == focus else "notrun" if i == notrun else ""
        if i % 2 == 0:
            S.callout((i * gap + 2, 2, 3.7), 0, -44, str(i + 1), name, value, state=state, side="above", phone=True)
        else:
            S.callout((i * gap + 2, 4, 1.2), -10, 56, str(i + 1), name, value, state=state, side="below", phone=True)
    fig = S.figure(title, label, n=n, caption=caption, labels_ok=LABELS)
    if source:
        fig = fig[: -len("</figure>")] + f'<p class="rs-figsrc">Source: {esc(source)}</p></figure>'
    return fig


def icon(name: str) -> str:
    """A house icon from kit/glyphs/icons, inline, so it takes the colour of the text beside it."""
    svg = (HOUSE_KIT / "glyphs" / "icons" / f"{name}.svg").read_text(encoding="utf-8").strip()
    return svg.replace('class="kit-glyph kit-glyph-icons"', 'class="kit-glyph kit-glyph-icons rs-icon"', 1)


def scale_bars(rows: list[tuple[str, int, bool]], *, title: str, caption: str, unit: str, source: str, n: int | None = None) -> str:
    """Bars drawn to scale on one axis that starts at zero. ``rows`` holds (label, value, focus) for counts of the
    same unit, taken from a record named in ``source``. The focus bar is the figure's one rust mark.
    House rule: a chart of real counts is labelled Measured and names its source."""
    if not source:
        raise ValueError(f"{title!r} shows counts, so it must name a source")
    if sum(1 for *_x, f in rows if f) > 1:
        raise ValueError(f"{title!r} has more than one bar in rust")
    top = max(v for _l, v, _f in rows)
    step = 100 if top > 300 else 50 if top > 120 else 20
    axis_max = -(-top // step) * step
    W, x0, x1, row_h = 420, 8, 316, 66
    X = lambda v: x0 + (x1 - x0) * v / axis_max  # noqa: E731
    out, y = [], 10
    for label, value, focus in rows:
        out.append(f'<text class="ti" x="{x0}" y="{y + 16}">{esc(label)}</text>')
        out.append(f'<rect class="f-sand" x="{x0}" y="{y + 26}" width="{x1 - x0}" height="22"/>')
        out.append(f'<rect class="{"f-rust" if focus else "f-mute"}" x="{x0}" y="{y + 26}" width="{X(value) - x0:.1f}" height="22"/>')
        out.append(f'<text class="tb" x="{X(value) + 8:.1f}" y="{y + 43}">{value:,} {esc(unit)}</text>')
        y += row_h
    out.append(f'<path class="ax" d="M{x0} {y + 4}H{x1}"/>')
    for t in range(0, axis_max + 1, step):
        out.append(f'<path class="ax" d="M{X(t):.1f} {y + 4}v6"/><text class="ti" x="{X(t):.1f}" y="{y + 26}" text-anchor="middle">{t:,}</text>')
    h = y + 32
    svg = (f'<svg class="cx rs-scale" viewBox="0 0 {W} {h}" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
           + "".join(out) + "</svg>")
    plate = (f'<figcaption class="hk-figplate">' + (f'<b class="hk-figplate__n">FIG. {n}</b>' if n is not None else "")
             + f'<span class="hk-figplate__t">{esc(caption)}</span><span class="hk-pill hk-label" data-hk-label>Measured</span></figcaption>')
    return (f'<figure class="hk-figure rs-scalefig"><p class="rs-scalefig__h">{esc(title)} <span class="hk-flag">drawn to scale</span></p>'
            f'{svg}{plate}<p class="rs-figsrc">Source: {esc(source)}</p></figure>')


def shape_trail(name: str, steps: list[str]) -> str:
    """A talk shape drawn as its order of steps: numbered discs down the side, joined by ink lines, with the step
    names beside them. Adapted from the kit's trail_svg (components.py): vertical, so the names stay readable on a
    phone, and only the first disc, where the talk starts, is in rust. It shows no numbers but the step order."""
    row, r, W = 58, 17, 340
    out = []
    for i, step in enumerate(steps):
        cy = 26 + i * row
        if i < len(steps) - 1:
            out.append(f'<path class="rs-trail__join" d="M28 {cy + r + 4}V{cy + row - r - 4}"/>')
        out.append(f'<circle class="{"rs-trail__start" if i == 0 else "rs-trail__disc"}" cx="28" cy="{cy}" r="{r}"/>')
        out.append(f'<text class="rs-trail__n" x="28" y="{cy + 6}" text-anchor="middle">{i + 1}</text>')
        out.append(f'<text class="rs-trail__name" x="58" y="{cy + 6}">{esc(step)}</text>')
    h = 26 + (len(steps) - 1) * row + 26
    label = f"{name}: " + "; ".join(f"step {i + 1}, {st}" for i, st in enumerate(steps))
    svg = f'<svg class="rs-trail" viewBox="0 0 {W} {h}" role="img" aria-label="{esc(label)}">{"".join(out)}</svg>'
    return (f'<figure class="hk-figure rs-trailfig">{svg}<figcaption class="hk-figplate"><span class="hk-figplate__t">'
            f'The order of steps, with step names as the sequence library records them</span>'
            f'<span class="hk-pill hk-label" data-hk-label>Illustrative</span></figcaption></figure>')


# --------------------------------------------------------------------------- markdown

TABLE_SEP = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_SLUG_STRIP = re.compile(r"[^\w\- ]+", re.UNICODE)


def gh_slug(text: str, seen: dict[str, int]) -> str:
    """GitHub-style heading id, so existing #anchors in links keep working."""
    plain = re.sub(r"<[^>]+>", "", text)
    plain = html.unescape(plain)
    s = _SLUG_STRIP.sub("", plain.strip().lower()).replace(" ", "-")
    n = seen.get(s, 0)
    seen[s] = n + 1
    return s if n == 0 else f"{s}-{n}"


class Renderer:
    """Markdown to HTML. ``link`` maps a raw href to the href to print."""

    def __init__(self, link=lambda href: href):
        self.link = link
        self.seen: dict[str, int] = {}
        self.toc: list[tuple[int, str, str]] = []
        self.h1_used = False

    # ---- inline
    def inline(self, text: str) -> str:
        codes: list[str] = []

        def keep_code(m):
            codes.append(f"<code>{esc(m.group(2))}</code>")
            return f"\x00{len(codes) - 1}\x00"

        text = re.sub(r"(`+)(.+?)\1", keep_code, text)
        stash: list[str] = []

        def keep(s: str) -> str:
            stash.append(s)
            return f"\x01{len(stash) - 1}\x01"

        def img(m):
            return keep(f'<img src="{esc(self.link(m.group(2)))}" alt="{esc(m.group(1))}" loading="lazy">')

        def lnk(m):
            label, href = m.group(1) or m.group(2).strip().split()[0], m.group(2).strip()
            title = ""
            mt = re.match(r'(\S+)\s+"(.*)"$', href)
            if mt:
                href, title = mt.group(1), mt.group(2)
            href = href.strip("<>")
            t = f' title="{esc(title)}"' if title else ""
            return keep(f'<a href="{esc(self.link(href))}"{t}>') + label + keep("</a>")

        text = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)", img, text)
        text = re.sub(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(((?:[^()\s]|\([^)]*\))+(?:\s+\"[^\"]*\")?)\)", lnk, text)
        text = re.sub(r"<(https?://[^>\s]+)>", lambda m: keep(f'<a href="{esc(m.group(1))}">{esc(m.group(1))}</a>'), text)
        text = esc(text, quote=False)
        text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"<strong>\1</strong>", text, flags=re.S)
        text = re.sub(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])", r"<em>\1</em>", text)
        text = re.sub(r"(?<![\w_])_(?=[^\s_])(.+?)(?<=[^\s_])_(?![\w_])", r"<em>\1</em>", text)
        text = re.sub(r"~~(?=\S)(.+?)(?<=\S)~~", r"<del>\1</del>", text)
        text = re.sub(r"  \n|\\\n", "<br>", text)
        for _ in range(3):
            text = re.sub(r"\x01(\d+)\x01", lambda m: stash[int(m.group(1))], text)
        text = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)
        return text

    # ---- blocks
    def render(self, src: str) -> str:
        lines = src.replace("\r\n", "\n").replace("\t", "    ").split("\n")
        return self.blocks(lines)

    def blocks(self, lines: list[str]) -> str:
        out: list[str] = []
        i, n = 0, len(lines)
        while i < n:
            line = lines[i]
            s = line.strip()
            if not s:
                i += 1
                continue
            m = re.match(r"^\s*(`{3,}|~{3,})\s*([\w+-]*)", line)
            if m:
                fence = m.group(1)
                lang = m.group(2)
                i += 1
                body = []
                while i < n and not lines[i].strip().startswith(fence):
                    body.append(lines[i])
                    i += 1
                i += 1
                cls = f' class="language-{esc(lang)}"' if lang else ""
                out.append(f'<pre class="rs-code"><code{cls}>{esc(chr(10).join(body))}</code></pre>')
                continue
            m = re.match(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$", line)
            if m:
                level = len(m.group(1))
                if level == 1:
                    if self.h1_used:
                        level = 2
                    self.h1_used = True
                inner = self.inline(m.group(2))
                hid = gh_slug(inner, self.seen)
                if level in (2, 3):
                    self.toc.append((level, hid, re.sub(r"<[^>]+>", "", inner)))
                tag = f"h{min(level, 6)}"
                if level == 1:
                    out.append(f'<h1 id="{hid}" class="rs-h1">{inner}</h1>')
                else:
                    out.append(f'<{tag} id="{hid}">{inner}</{tag}>')
                i += 1
                continue
            if re.match(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$", line):
                out.append("<hr>")
                i += 1
                continue
            m = re.match(r'^\s*<a\s+(?:id|name)="([^"]+)"\s*>\s*</a>\s*$', line)
            if m:
                out.append(f'<a id="{esc(m.group(1))}"></a>')
                i += 1
                continue
            if s.startswith(">"):
                body = []
                while i < n and lines[i].strip().startswith(">"):
                    body.append(re.sub(r"^\s*>\s?", "", lines[i]))
                    i += 1
                out.append(f"<blockquote>{self.blocks(body)}</blockquote>")
                continue
            if "|" in s and i + 1 < n and TABLE_SEP.match(lines[i + 1]):
                closed = lines[i].rstrip().endswith("|")
                head = self.cells(lines[i])
                i += 2
                rows = []
                while i < n and "|" in lines[i] and lines[i].strip():
                    row = lines[i]
                    i += 1
                    # a cell that runs over several lines in the source: join them until the row closes
                    while closed and not row.rstrip().endswith("|") and i < n and lines[i].strip():
                        row += "  \n" + lines[i].strip()
                        i += 1
                    rows.append(self.cells(row))
                out.append(self.table(head, rows))
                continue
            if self.list_marker(line):
                i, h = self.list_block(lines, i)
                out.append(h)
                continue
            para = [s]
            i += 1
            while i < n and lines[i].strip() and not self.starts_block(lines, i):
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{self.inline(chr(10).join(para))}</p>")
        return "\n".join(out)

    @staticmethod
    def list_marker(line: str):
        return re.match(r"^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$", line)

    def starts_block(self, lines, i) -> bool:
        line = lines[i]
        s = line.strip()
        if re.match(r"^\s{0,3}(#{1,6})\s", line) or s.startswith(">") or re.match(r"^\s*(`{3,}|~{3,})", line):
            return True
        if re.match(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$", line):
            return True
        m = self.list_marker(line)
        if m and len(m.group(1)) < 4:
            return True
        if "|" in s and i + 1 < len(lines) and TABLE_SEP.match(lines[i + 1]):
            return True
        return False

    def list_block(self, lines, i):
        first = self.list_marker(lines[i])
        base = len(first.group(1))
        ordered = first.group(2)[0].isdigit()
        start = int(first.group(2)[:-1]) if ordered else 1
        items: list[list[str]] = []
        n = len(lines)
        while i < n:
            line = lines[i]
            m = self.list_marker(line)
            if m and len(m.group(1)) == base and (m.group(2)[0].isdigit()) == ordered:
                items.append([m.group(3)])
                content_indent = len(m.group(1)) + len(m.group(2)) + 1
                i += 1
                continue
            if m and len(m.group(1)) < base:
                break
            if not line.strip():
                j = i + 1
                while j < n and not lines[j].strip():
                    j += 1
                if j < n and (len(lines[j]) - len(lines[j].lstrip())) > base:
                    items[-1].append("")
                    i += 1
                    continue
                if j < n:
                    mj = self.list_marker(lines[j])
                    if mj and len(mj.group(1)) == base and (mj.group(2)[0].isdigit()) == ordered:
                        i = j
                        continue
                break
            indent = len(line) - len(line.lstrip())
            if indent > base or (m and len(m.group(1)) > base):
                items[-1].append(line[min(indent, content_indent):] if indent >= content_indent else line.lstrip())
                i += 1
                continue
            if m:  # a list of the other kind at the same depth ends this one
                break
            if self.starts_block(lines, i):
                break
            items[-1].append(line.strip())  # lazy continuation
            i += 1
        lis = []
        for it in items:
            text = "\n".join(it)
            if any(self.list_marker(x) or x.strip().startswith(("```", ">", "|")) for x in it[1:]) or "" in it[1:]:
                inner = self.blocks(it)
                if "" not in it[1:]:
                    inner = re.sub(r"^<p>(.*?)</p>", r"\1", inner, count=1, flags=re.S)
            else:
                inner = self.inline(text)
            m = re.match(r"^\[( |x|X)\]\s+", inner)
            if m:
                box = "☑" if m.group(1).lower() == "x" else "☐"
                inner = f'<span class="rs-check" aria-hidden="true">{box}</span> ' + inner[m.end():]
            lis.append(f"<li>{inner}</li>")
        tag = "ol" if ordered else "ul"
        st = f' start="{start}"' if ordered and start != 1 else ""
        return i, f"<{tag}{st}>{''.join(lis)}</{tag}>"

    @staticmethod
    def cells(line: str) -> list[str]:
        s = line.strip()
        if s.startswith("|"):
            s = s[1:]
        if s.endswith("|") and not s.endswith("\\|"):
            s = s[:-1]
        parts, buf, code, depth = [], "", False, 0
        for ch in s:
            if ch == "`":
                code = not code
            if not code and ch == "[":
                depth += 1
            if not code and ch == "]" and depth:
                depth -= 1
            if ch == "|" and not code and not depth and not buf.endswith("\\"):
                parts.append(buf)
                buf = ""
            else:
                buf += ch
        parts.append(buf)
        return [p.strip().replace("\\|", "|") for p in parts]

    def table(self, head, rows) -> str:
        heads = [self.inline(h) for h in head]
        plain = [re.sub(r"<[^>]+>", "", h) for h in heads]
        th = "".join(f'<th scope="col">{h}</th>' for h in heads)
        body = []
        for r in rows:
            r = (r + [""] * len(head))[: len(head)]
            body.append("<tr>" + "".join(f'<td data-label="{esc(plain[k], quote=True)}">{self.inline(c)}</td>' for k, c in enumerate(r)) + "</tr>")
        return f'<div class="rs-table"><table><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def fold_sections(body: str, keep_open: int = 2) -> str:
    """Put each h2 section after the first ``keep_open`` into a native fold, so a long page stays short.
    The heading stays visible as the fold's label and keeps its id, so links to it still land."""
    parts = re.split(r"(?=<h2 id=)", body)
    if len(parts) - 1 <= keep_open + 1:
        return body
    out = parts[:1 + keep_open]
    for sec in parts[1 + keep_open:]:
        m = re.match(r"(<h2 id=\"[^\"]*\">.*?</h2>)(.*)", sec, re.S)
        if not m:
            out.append(sec)
            continue
        out.append(f'<details class="hk-fold rs-sec"><summary>{m.group(1)}</summary><div class="hk-fold__body">{m.group(2)}</div></details>')
    return "".join(out)


def render_markdown(src: str, link=lambda h: h) -> tuple[str, list[tuple[int, str, str]]]:
    r = Renderer(link)
    return r.render(src), r.toc
