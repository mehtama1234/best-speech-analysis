#!/usr/bin/env python3
"""Build the house-style reader site from the repository's Markdown files.

Writes:

- ``writeups/index.html``: the home page.
- ``writeups/read/<slug>.html``: one readable page for every tracked ``.md`` file.
- ``writeups/read/index.html``: the library of all write-ups.
- ``writeups/stakeholder-tutorial.html``: the stakeholder tutorial, rendered from its Markdown.
- ``research/reader-site-coverage.json``: which page shows which Markdown file.

Run: ``python3 scripts/build_reader_site.py``. Standard library only; the output is deterministic.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from house_style_site import (  # noqa: E402
    ROOT, WRITEUPS, counts, esc, fold_sections, hero, icon, scale_bars, labels_key, next_step, numlabel, page, pipeline_figure, rel,
    render_markdown,
)

READ = WRITEUPS / "read"
COVERAGE = ROOT / "research/reader-site-coverage.json"
# Maintainer notes kept out of the reader library.
SKIP_FILES = {"artwork.md"}
SKIP_PREFIXES = ("writeups/house-kit/", "writeups/kit/", ".github/", ".claude/")


def md_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    files = [p for p in out.splitlines() if p and not p.startswith(SKIP_PREFIXES) and p not in SKIP_FILES]
    return sorted(files)


def slug_for(path: str) -> str:
    p = Path(path)
    if p.parts[0] == "writeups":
        stem = "-".join(p.with_suffix("").parts[1:])
    elif len(p.parts) == 1:
        stem = "project-" + p.stem.lower().replace("_", "-")
    else:
        stem = "-".join(p.with_suffix("").parts).lower().replace("_", "-")
    return re.sub(r"[^a-z0-9.\-]+", "-", stem.lower()).strip("-")


def first_h1(src: str) -> str | None:
    in_code = False
    for line in src.splitlines():
        if line.strip().startswith(("```", "~~~")):
            in_code = not in_code
        if not in_code:
            m = re.match(r"^#\s+(.*?)\s*#*\s*$", line)
            if m:
                return m.group(1)
    return None


def strip_md(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[`*_]", "", text)


def short_title(title: str) -> str:
    """The part of a long title before its first colon, for the library list. The page keeps the full title."""
    head, sep, _rest = title.partition(":")
    return head if sep and len(title.split()) > 12 else title


def words(src: str) -> int:
    return len(re.findall(r"\w+", src))


def group_for(path: str) -> str:
    name = Path(path).name
    if not path.startswith("writeups/"):
        return "Project records"
    if name.startswith(("full-context-", "full-reading-batch")):
        return "Transcript reviews, one video each"
    if any(k in name for k in ("start-here", "tutorial", "fieldbook", "playbook", "guide", "learner", "my-speech", "presentation-", "amazing", "master-speech", "phrase-transfer", "speaking")):
        return "Guides for learners"
    if any(k in name for k in ("pattern", "compound", "corpus", "findings", "catalog", "synthesis", "atlas", "inventory", "sequence")):
        return "Patterns and the source collection"
    if any(k in name for k in ("delivery", "pause", "visual", "multimodal", "pose", "media", "timing")):
        return "Voice, timing and body"
    if any(k in name for k in ("review", "audit", "validation", "gate", "reconciliation", "counterexample", "handoff", "acceptance", "boundar")):
        return "Checks, reviews and open gates"
    return "Other write-ups"


GROUP_ORDER = [
    "Guides for learners",
    "Patterns and the source collection",
    "Voice, timing and body",
    "Checks, reviews and open gates",
    "Other write-ups",
    "Transcript reviews, one video each",
    "Project records",
]


class Site:
    def __init__(self) -> None:
        self.files = md_files()
        self.pages = {f: READ / f"{slug_for(f)}.html" for f in self.files}
        if len(set(self.pages.values())) != len(self.pages):
            raise SystemExit("two Markdown files map to the same page")
        self.broken: list[tuple[str, str]] = []

    def linker(self, src_path: str, out: Path):
        src_dir = (ROOT / src_path).parent

        def link(href: str) -> str:
            if not href or href.startswith(("#", "mailto:", "data:")) or re.match(r"^[a-z][a-z0-9+.-]*:", href, re.I):
                return href
            path, _, frag = href.partition("#")
            frag = f"#{frag}" if frag else ""
            if not path:
                return href
            target = (src_dir / unquote(path)).resolve()
            try:
                key = target.relative_to(ROOT).as_posix()
            except ValueError:
                self.broken.append((src_path, href))
                return Path(os.path.relpath(target, out.parent)).as_posix() + frag
            if key in self.pages:
                return rel(out, self.pages[key]) + frag
            if not target.exists():
                self.broken.append((src_path, href))
            return rel(out, target) + frag

        return link

    # ---- one Markdown page
    def doc_page(self, path: str) -> dict:
        src = (ROOT / path).read_text(encoding="utf-8")
        out = self.pages[path]
        title = strip_md(first_h1(src) or Path(path).stem.replace("-", " ").replace("_", " ").capitalize())
        body_src = src
        h1 = first_h1(src)
        if h1 is not None:
            body_src = re.sub(r"^#\s+" + re.escape(h1) + r"\s*#*\s*$", "", src, count=1, flags=re.M)
        html_body, toc = render_markdown(body_src, self.linker(path, out))
        n_words = words(src)
        minutes = max(1, round(n_words / 220))
        special = SPECIAL.get(path)
        folder = str(Path(path).parent) if str(Path(path).parent) != "." else "project root"
        if special:
            top = hero(kicker=special["kicker"], title_html=special["title_html"], opening=special["opening"],
                       figure_html=special["figure"](), meta=special.get("meta"))
            extra = special.get("counts", lambda: "")()
        else:
            top = hero(
                kicker=[group_for(path), f"{minutes} min read"],
                title_html=esc(title),
                opening=[
                    f"This page shows the project file <code>{esc(path)}</code> as a readable page.",
                    "Its words are the file's own words. Numbers and limits are as the file states them.",
                ],
            )
            extra = ""
        toc_html = ""
        h2s = [t for t in toc if t[0] == 2]
        if len(h2s) >= 4:
            items = "".join(f'<li><a href="#{esc(h)}">{esc(t)}</a></li>' for _lvl, h, t in h2s[:40])
            more = f" <span>· first 40 of {len(h2s)}</span>" if len(h2s) > 40 else ""
            toc_html = (f'<details class="hk-fold rs-toc"{" open" if len(h2s) <= 12 else ""}><summary><span>On this page{more}</span></summary>'
                        f'<div class="hk-fold__body"><ol>{items}</ol></div></details>')
        source = rel(out, ROOT / path)
        group = group_for(path)
        nxt = special.get("next") if special else None
        if nxt is None:
            nxt = (rel(out, READ / "index.html"), "See all write-ups", "Pick the next write-up from the library, or go back to the start.",
                   [(rel(out, self.pages["writeups/start-here.md"]), "Start here"), (rel(out, WRITEUPS / "index.html"), "Home")])
        else:
            nxt = nxt(out)
        body = f"""<main id="main" class="rs-main">
{top}
{extra}
<p class="rs-source">From <a href="{esc(source)}">{esc(path)}</a> · {n_words:,} words · in {esc(folder)}</p>
{toc_html}
<article class="rs-doc">
{fold_sections(html_body)}
</article>
{next_step(*nxt)}
</main>"""
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page(out, title=title, description=f"{title}: a readable page from the speech-pattern study.", body=body,
                            nav_current="start" if path == "writeups/start-here.md" else "library"), encoding="utf-8")
        return {"md": path, "page": out.relative_to(ROOT).as_posix(), "title": title, "group": group, "words": n_words,
                "headings": len(toc), "tables": html_body.count("<table"), "code_blocks": html_body.count("<pre"),
                "links": html_body.count("<a href")}

    def library(self, rows: list[dict]) -> None:
        out = READ / "index.html"
        by_group: dict[str, list[dict]] = {}
        for r in rows:
            by_group.setdefault(r["group"], []).append(r)
        shelves = []
        first = True
        for g in GROUP_ORDER:
            items = by_group.get(g, [])
            if not items:
                continue
            lis = "".join(
                f'<li><a href="{esc(rel(out, ROOT / r["page"]))}"><b>{esc(short_title(r["title"]))}</b><span>{esc(r["md"])}</span></a></li>'
                for r in sorted(items, key=lambda r: r["md"])
            )
            gid = re.sub(r"[^a-z]+", "-", g.lower()).strip("-")
            shelves.append(f'<details class="hk-fold rs-shelf"{" open" if first else ""}><summary><h2 id="{gid}">{esc(g)} <span class="rs-label">{len(items)} files</span></h2></summary>'
                           f'<div class="hk-fold__body"><ul>{lis}</ul></div></details>')
            first = False
        body = f"""<main id="main" class="rs-main">
{hero(kicker=["Library", "All write-ups"], title_html="Every write-up, <em>as a readable page.</em>",
      opening=[f"This library lists all {len(rows)} written reports in the project, each shown as a page." + numlabel("Measured")
               + " It is for readers who want one topic in full. Guides for learners come first and project records come last.",
               "Each group opens when you press its name."],
      figure_html=self.library_figure(by_group))}
{''.join(shelves)}
{next_step(rel(out, self.pages["writeups/start-here.md"]), "Start here", "If you are new, the start page gives the shortest route from the evidence to a practice attempt.", [(rel(out, WRITEUPS / "index.html"), "Home")])}
</main>"""
        out.write_text(page(out, title="All write-ups", description="Every Markdown write-up of the speech-pattern study, as a page.", body=body, nav_current="library"), encoding="utf-8")

    @staticmethod
    def library_figure(by_group: dict) -> str:
        names = {"Guides for learners": "Guides", "Patterns and the source collection": "Patterns", "Voice, timing and body": "Voice and body",
                 "Checks, reviews and open gates": "Checks", "Transcript reviews, one video each": "Video reviews"}
        stations = [(names[g], f"{len(by_group.get(g, []))} files") for g in names]
        return pipeline_figure(stations, focus=0, notrun=None, title="The groups of write-ups in this library",
                               caption="Five of the library's groups, with how many files each holds", label="Measured",
                               source="counted from the tracked Markdown files listed on this page (research/reader-site-coverage.json)")

    def stakeholder_html(self) -> None:
        """The standalone tutorial page next to its Markdown file (it keeps the same relative links)."""
        path = "writeups/stakeholder-tutorial.md"
        out = WRITEUPS / "stakeholder-tutorial.html"
        src = (ROOT / path).read_text(encoding="utf-8")
        h1 = first_h1(src) or "Stakeholder tutorial"
        src = re.sub(r"^#\s+" + re.escape(h1) + r"\s*$", "", src, count=1, flags=re.M)
        html_body, toc = render_markdown(src, self.linker(path, out))
        sp = SPECIAL[path]
        items = "".join(f'<li><a href="#{esc(h)}">{esc(t)}</a></li>' for lvl, h, t in toc if lvl == 2)
        body = f"""<main id="main" class="rs-main">
{hero(kicker=sp["kicker"], title_html=sp["title_html"], opening=sp["opening"], figure_html=sp["figure"](), meta=sp.get("meta"))}
{sp["counts"]()}
<p class="rs-source">Also as <a href="stakeholder-tutorial.md">the Markdown file</a>.</p>
<details class="hk-fold rs-toc" open><summary><span>On this page</span></summary><div class="hk-fold__body"><ol>{items}</ol></div></details>
<article class="rs-doc">
{fold_sections(html_body)}
</article>
{next_step("read/start-here.html", "Start here", "Try one pattern yourself: the start page walks through one practice attempt.", [("index.html", "Home"), ("read/index.html", "All write-ups")])}
</main>"""
        out.write_text(page(out, title=strip_md(h1), description="A plain-words tour of the speech-pattern study for people who will review or share it.", body=body), encoding="utf-8")

    def home(self, n_docs: int) -> None:
        out = WRITEUPS / "index.html"
        r = lambda p: rel(out, p)  # noqa: E731
        routes = [
            ("pencil", "Write a talk", "A practice book with seven speaking problems and 55 entries. Each entry has an exercise. The book ends with a full sample talk.",
             "Measured", "speaking-patterns-fieldbook.html", "Open the practice book"),
            ("check", "Learn the method", "One lesson, step by step. You start from a real example and put it in your own words. Then you practise it and ask a listener what they heard.",
             "", r(self.pages["writeups/start-here.md"]), "Start here"),
            ("nodes", "Choose a talk shape", "Six talk shapes, each a full order of steps for a whole talk. Each step has a tool to practise it.",
             "Measured", "presentation-pattern-atlas.html", "Open the pattern atlas"),
            ("badge", "Explain the project to others", "A plain guide for people who will review or share this work.", "", "stakeholder-tutorial.html", "Read the guide"),
            ("lines", "Browse every pattern", "Search all 55 patterns. Each one has examples from the sources and ways to use it.",
             "Measured", "amazing-presentation-patterns.html", "Open the pattern browser"),
            ("database", "Read every write-up", f"All {n_docs} written reports from the project, each shown as a page.", "Measured", r(READ / "index.html"), "Open the library"),
        ]
        cards = "".join(f'<li><h3>{icon(ic)}<span>{esc(t)}</span></h3><p>{esc(d)}{numlabel(lab) if lab else ""}</p><a href="{esc(h)}">{esc(a)} &rarr;</a></li>'
                        for ic, t, d, lab, h, a in routes)
        figure = pipeline_figure(
            [("Source list", "480 videos"), ("Transcripts", "395 with words"), ("Project reviews", "395, read once each"),
             ("Patterns", "55 possible"), ("Outside check", "Not run")],
            focus=2, notrun=4, title="From a list of videos to possible speaking patterns",
            caption="How 480 listed videos led to 55 possible patterns. Nobody outside the project has checked them yet.", label="Measured",
            source="research/corpus-overview.json (videos listed, transcripts with words) and research/all-55-pattern-evidence.json (reviews, patterns)",
        )
        numbers = counts([
            ("Videos listed", "480", "videos in the source list", "Measured"),
            ("Reviewed", "395", "full transcripts, each read once by the project", "Measured"),
            ("Patterns", "55", "possible patterns found in the reviews", "Measured"),
            ("Jobs passed", "0 of 18", "speaking jobs have passed every check", "Measured"),
            ("Audience effect", "Not known", "no audience test yet", "Not known"),
        ], "The study in numbers")
        to_scale = scale_bars(
            [("Videos in the source list", 480, False), ("Videos whose transcript has words", 395, True)],
            title="How many listed videos have a transcript with words", unit="videos", n=2,
            caption="Both bars count videos on the same scale, and both start at the same baseline. Each transcript with words was read once by the project.",
            source="research/corpus-overview.json (video_count, nonempty_transcript_count)",
        )
        body = f"""<main id="main" class="rs-main">
{hero(kicker=["Speech study", "Home"], title_html="How talks are built, <em>read from real transcripts.</em>",
      opening=["This site holds one project's study of public speeches, interviews and conversations. It is for anyone who plans, gives or reviews a talk. You will find ways to open, explain, answer and close a talk. Each comes with a real example and a short exercise.",
               "The patterns are early findings, not proven rules. The project read each transcript once, on its own. Nobody outside the project has checked those readings. Nobody has tested the patterns on an audience."],
      figure_html=figure, meta=["possible patterns", "outside check: not run"])}
{numbers}
{to_scale}
{labels_key()}
<section aria-labelledby="routes-h"><h2 id="routes-h">Where to go</h2><ul class="rs-routes">{cards}</ul></section>
<section class="rs-limits" aria-labelledby="limits-h"><h2 id="limits-h">What this study cannot tell you yet</h2>
<ul><li>It cannot show that a pattern works for every audience.</li>
<li>It cannot show what a speaker meant to do.</li>
<li>Measures of timing and body movement cannot show what a speaker felt. They cannot show how sure a speaker was, or whether they were honest.</li>
<li>Nobody has yet tested the patterns with learners or listeners.</li></ul>
<p>The checks still to be done are listed on the page of open checks, the <a href="{esc(r(self.pages["writeups/validation-handoff.md"]))}">validation handoff</a>.</p></section>
{next_step(r(self.pages["writeups/start-here.md"]), "Start here", "", [(r(READ / "index.html"), "See all write-ups")],
           why_html="The start page takes you through one lesson, from a real example to your own practice attempt. It takes about five minutes." + numlabel("Planning estimate"))}
</main>"""
        out.write_text(page(out, title="Speech patterns: study notes", description="A study of how public talks are built, with practice guides and honest limits.", body=body, nav_current="home"), encoding="utf-8")

    def build(self) -> dict:
        READ.mkdir(parents=True, exist_ok=True)
        keep = {p.name for p in self.pages.values()} | {"index.html"}
        for old in READ.glob("*.html"):
            if old.name not in keep:
                old.unlink()
        rows = [self.doc_page(f) for f in self.files]
        self.library(rows)
        self.stakeholder_html()
        self.home(len(rows))
        report = {
            "schema_version": "1.0",
            "report_id": "reader-site-coverage",
            "markdown_file_count": len(rows),
            "page_count": len(rows),
            "pages": rows,
            "unresolved_local_links": [{"md": m, "href": h} for m, h in sorted(set(self.broken))],
            "claim_boundary": "This records which page shows which Markdown file. It does not check the meaning of any file.",
        }
        COVERAGE.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return report


# --------------------------------------------------------------------------- key pages

def _start_figure() -> str:
    return pipeline_figure(
        [("Listener problem", "what they need"), ("Real example", "exact words"), ("Your words", "same steps"),
         ("Practice run", "one change"), ("Listener check", "what they heard")],
        focus=2, notrun=None, title="The five steps of one practice attempt",
        caption="One practice attempt, from a listener's need to their feedback",
    )


def _tutorial_figure() -> str:
    return pipeline_figure(
        [("Transcripts", "395 reviewed"), ("Jobs", "18 provisional"), ("Lessons", "practice prompts"),
         ("Practice", "with a listener"), ("Outcome test", "Not run")],
        focus=2, notrun=4, title="How the study turns transcripts into lessons",
        caption="From reviewed transcripts to lessons; the outcome test is not run", label="Measured",
        source="research/all-55-pattern-evidence.json (reviews) and research/communication-job-promotion-readiness.json (jobs)",
    )


def _tutorial_counts() -> str:
    return counts([
        ("Reviewed", "395", "videos, full transcript", "Measured"),
        ("Captions", "102,816", "timed lines read", "Measured"),
        ("Jobs", "18", "provisional speaking jobs", "Measured"),
        ("Phrase forms", "50", "exact forms to study", "Measured"),
        ("Listener outcome", "Not known", "no outcome test yet", "Not known"),
    ], "The tutorial in numbers") + labels_key()


SPECIAL = {
    "writeups/start-here.md": {
        "kicker": ["Start here", "Practice guide"],
        "title_html": "Start here: <em>one lesson, from example to practice.</em>",
        "opening": [
            "This page shows the shortest way to use the study. It is for anyone who wants to try one speaking pattern this week. It takes about 5 minutes." + numlabel("Planning estimate"),
            "You pick a real example and put its steps into your own words. Then you try it and ask a listener what they heard.",
            "The patterns are early findings, not proven rules. Nobody outside the project has checked them yet.",
        ],
        "figure": _start_figure,
        "meta": ["practice guide", "outside check: not run"],
        "next": lambda out: ("../speaking-patterns-fieldbook.html", "Open the fieldbook",
                             "Pick one of its seven speaking problems and do its first exercise.",
                             [("../stakeholder-tutorial.html", "Read the stakeholder tutorial"), ("index.html", "See all write-ups")]),
    },
    "writeups/stakeholder-tutorial.md": {
        "kicker": ["Tutorial", "For reviewers"],
        "title_html": "Speech Learning System: <em>a guide for reviewers.</em>",
        "opening": [
            "This guide explains what the study is, how much it has covered and how a learner uses it. It is for people who will review, fund or share the work.",
            "You will learn what the evidence can show and what it cannot. You will also learn what you can check yourself.",
            "The counts show how much material the study covered. They do not show that any pattern works.",
        ],
        "figure": _tutorial_figure,
        "counts": _tutorial_counts,
        "meta": ["tutorial", "outcome test: not run"],
    },
}


def main() -> int:
    report = Site().build()
    print(f"reader site: {report['page_count']} pages from {report['markdown_file_count']} Markdown files; "
          f"{len(report['unresolved_local_links'])} local links point at missing files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
