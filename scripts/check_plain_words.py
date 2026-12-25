#!/usr/bin/env python3
"""Check a plain-words rewrite of the site's pages against the version before it.

For each page given, this reads the page's prose (the opening, paragraphs, list items, table cells, captions and
labels; not code, scripts or styles) now and at a git ref, and reports:

- facts: every distinct number in the prose (digits, and number words such as "seven"), before and after. A
  number that appears or disappears is a changed fact. The rewrite must report 0 changed facts: it may reword,
  but not add, drop or alter a number. A number that is still on the page but said fewer times (for example taken
  out of a headline and kept in the labelled counts below it) is reported as a repeat removed, not a change.
- long sentences: any sentence over 26 words in the new prose.

    python3 scripts/check_plain_words.py writeups/index.html writeups/read/index.html
    python3 scripts/check_plain_words.py --ref origin/master writeups/index.html

Exit 1 if any page has a changed fact or a long sentence. Standard library only.
"""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_WORDS = 26
DROP = re.compile(r"<(script|style|code|pre|svg|noscript|nav|header|footer)\b.*?</\1>", re.S)
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?%?")
WORD_NUMBERS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
                "seventeen eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million").split()
WORD_NUMBER = re.compile(r"\b(" + "|".join(WORD_NUMBERS) + r")\b", re.I)


def prose(page_html: str) -> str:
    """The page's reading text, one block per line, with code, scripts, drawings and the menus removed."""
    body = page_html.split("<main", 1)[-1]
    body = DROP.sub(" ", body)
    blocks = []
    for m in re.finditer(r"<(p|li|dt|dd|td|th|h1|h2|h3|figcaption|summary)\b[^>]*>(.*?)</\1>", body, re.S):
        # A block that holds other blocks (a list item with a heading and a paragraph) is read part by part.
        inner = re.sub(r"<(?:p|li|div|dt|dd|h[1-6]|br|ul|ol)\b[^>]*>|</(?:p|li|div|dt|dd|h[1-6]|ul|ol)>", "\n", m.group(2))
        for part in inner.split("\n"):
            text = html.unescape(re.sub(r"<[^>]+>", " ", part))
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                blocks.append(text)
    return "\n".join(blocks)


def facts(text: str) -> Counter:
    nums = [n.replace(",", "") for n in NUMBER.findall(text)]
    words = [w.lower() for w in WORD_NUMBER.findall(text)]
    return Counter(nums + ["(word) " + w for w in words])


def sentences(text: str) -> list[str]:
    out = []
    for block in text.splitlines():
        for s in re.split(r"(?:(?<=[.!?])|(?<=[.!?][\"”’]))\s+(?=[A-Z0-9\"“‘(])", block):
            if s.strip():
                out.append(s.strip())
    return out


def long_sentences(text: str) -> list[str]:
    return [s for s in sentences(text) if len(s.split()) > MAX_WORDS]


def at_ref(path: str, ref: str) -> str:
    r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--ref", default="origin/master", help="the version to compare with (default origin/master)")
    args = ap.parse_args()
    bad = 0
    total_changed = total_long = 0
    for path in args.pages:
        new = prose((ROOT / path).read_text(encoding="utf-8"))
        old = prose(at_ref(path, args.ref))
        before, after = facts(old), facts(new)
        added = {n: after[n] for n in after if n not in before}
        dropped = {n: before[n] for n in before if n not in after}
        fewer = {n: before[n] - after[n] for n in before if n in after and after[n] < before[n]}
        longs = long_sentences(new)
        changed = len(added) + len(dropped)
        total_changed += changed
        total_long += len(longs)
        status = "ok" if not changed and not longs else "CHECK"
        print(f"{path}: {status} · {len(after)} distinct numbers, {changed} changed · {sum(fewer.values())} repeats removed"
              f" · {len(longs)} sentences over {MAX_WORDS} words")
        for n, c in sorted(added.items()):
            print(f"    added   {n} (x{c})")
        for n, c in sorted(dropped.items()):
            print(f"    dropped {n} (x{c})")
        for s in longs:
            print(f"    long ({len(s.split())} words): {s[:160]}")
        bad += status != "ok"
    print(f"{len(args.pages)} pages · {total_changed} changed facts · {total_long} long sentences")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
