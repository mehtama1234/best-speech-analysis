#!/usr/bin/env python3
"""Build a searchable presenter-facing browser for all mined pattern candidates."""

from __future__ import annotations

import html
import json
from pathlib import Path
try:  # house rule: no sideways scroll at 390 px
    from phone_fit import fit
    from house_style_site import WRITEUPS, hero, page, rel, scale_bars
except ModuleNotFoundError:  # imported as scripts.<name> by the tests
    from scripts.phone_fit import fit
    from scripts.house_style_site import WRITEUPS, hero, page, rel, scale_bars

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "research/exhaustive-pattern-inventory.json"
EVIDENCE = ROOT / "research/all-55-pattern-evidence.json"
OUTPUT = ROOT / "writeups/amazing-presentation-patterns.html"


def load_cards() -> list[dict]:
    inventory = json.loads(INVENTORY.read_text())
    evidence = {
        item["pattern_id"]: item
        for item in json.loads(EVIDENCE.read_text())["patterns"]
    }
    cards = []
    groups = [
        ("core theme", "themes", "theme_id", "episode_hit_count"),
        ("structural subtheme", "relation_patterns", "relation_type", "relation_count"),
        ("additional subtheme", "unmatched_clusters", "cluster_id", "label_hit_count"),
    ]
    for category, collection, id_key, count_key in groups:
        for item in inventory[collection]:
            example = (item.get("examples") or [{}])[0]
            cards.append({
                "id": item[id_key],
                "category": category,
                "form": item.get("candidate_form", ""),
                "video_count": item.get("video_count", 0),
                "source_count": item.get(count_key, 0),
                "example_video": example.get("video_id", ""),
                "example_label": example.get("label") or example.get("claim", "source-linked candidate"),
                "writeup": example.get("writeup", ""),
                "evidence_ids": example.get("evidence_ids", [])[:3],
                "direct_recovered_video_count": evidence[item[id_key]].get("direct_recovered_video_count", 0),
                "alternate_source_video_count": evidence[item[id_key]].get("alternate_source_video_count", 0),
                "external_transcript_video_count": evidence[item[id_key]].get("external_transcript_video_count", 0),
                "direct_recovered_flagged_video_count": evidence[item[id_key]].get("direct_recovered_flagged_video_count", 0),
            })
    return cards


def render(cards: list[dict]) -> str:
    payload = json.dumps(cards, ensure_ascii=False).replace("</", "<\\/")
    categories = sorted({card["category"] for card in cards})
    options = "".join(
        '<option value="' + html.escape(category) + '">' + html.escape(category.title()) + "</option>"
        for category in categories
    )
    figure = scale_bars(
        [("Videos in the fixed list", 480, False), ("Videos whose full transcript the project read", 395, True)],
        title="How many listed videos had their full transcript read", unit="videos", n=1,
        caption="Both bars count videos on the same scale, and both start at the same baseline. The same comparison is on the home page.",
        source="research/corpus-overview.json (video_count, nonempty_transcript_count)",
    )
    opening = [
        "This page lets you search all 55 possible speaking patterns the project found. They come from a fixed list of 480 videos. <span class=\"rs-label\">Measured</span>",
        "For 395 of those videos, the project read the full transcript once, on its own. Nobody outside the project has checked those readings. <span class=\"rs-label\">Measured</span>",
    ]
    body = f"""<main id="main" class="rs-main pb-browser">
{hero(kicker=["Talk patterns", "Search"], title_html="Amazing presentation patterns: <em>search all 55.</em>", opening=opening, figure_html=figure,
      meta=["candidate patterns", "audience test: not run"])}
<p class="pb-note">The project also recovered 71 transcripts directly, 11 from other sources and 1 from an outside transcript. These are possible matches that nobody has checked by hand. <span class="rs-label">Measured</span></p>
<p class="pb-links"><a href="all-55-pattern-evidence.md">See the evidence for all 55 patterns</a> · <a href="recovered-pattern-candidate-cards.md">See the cards for recovered transcripts</a> · <a href="recovered-pattern-independent-review.html">See the blind review</a> · <a href="corpus-coverage-audit.md">See the coverage check</a></p>
<p class="boundary">Use these patterns to help you draft a talk. They do not show what a speaker meant. They do not show that a pattern works for every audience, or how listeners responded. Change each pattern to fit your own facts, audience and voice.</p>
<div class="controls"><input id="search" type="search" placeholder="Search themes, forms, or source labels…" aria-label="Search the patterns"><select id="category" aria-label="Filter by category"><option value="">All categories</option>{options}</select><input id="topic" type="text" placeholder="Presentation topic" aria-label="Presentation topic"><input id="audience" type="text" placeholder="Audience" aria-label="Audience"><input id="outcome" type="text" placeholder="Desired outcome" aria-label="Desired outcome"></div>
<p id="count" class="muted"></p><section id="cards" class="grid"></section><p id="empty" class="empty" hidden>No patterns match that search.</p>
</main>
"""
    script = """<script>
const PATTERNS = __PAYLOAD__;
const cards = document.querySelector("#cards");
const empty = document.querySelector("#empty");
const count = document.querySelector("#count");
const esc = value => String(value || "").replace(/[&<>"']/g, function(char) {
  return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char];
});
const many = (n, word) => esc(n) + " " + word + (Number(n) === 1 ? "" : "s");
function render() {
  const query = document.querySelector("#search").value.toLowerCase().trim();
  const category = document.querySelector("#category").value;
  const shown = PATTERNS.filter(function(item) {
    return (!category || item.category === category) &&
      (!query || JSON.stringify(item).toLowerCase().includes(query));
  });
  count.textContent = shown.length + " of " + PATTERNS.length + " patterns";
  empty.hidden = shown.length !== 0;
  cards.innerHTML = shown.map(function(item) {
    const evidence = (item.evidence_ids || []).map(esc).join(", ");
    const source = item.writeup
      ? "<a href='../" + esc(item.writeup) + "'>" + esc(item.writeup) + "</a>"
      : "source record";
    return "<article class='card'><span class='tag'>" + esc(item.category) + "</span>" +
      "<h2>" + esc(item.id) + "</h2><p class='form'>" + esc(item.form) + "</p>" +
      "<p class='stats'>Found in " + many(item.video_count, "main video") + ", in " + many(item.source_count, "record") + " from them.<br>" +
      "Possible matches nobody has checked: " + many(item.direct_recovered_video_count, "recovered transcript") + " (" +
      esc(item.direct_recovered_flagged_video_count) + " with a transcript quality warning) · " +
      many(item.alternate_source_video_count, "transcript") + " from other sources · " + many(item.external_transcript_video_count, "outside transcript") + "</p>" +
      "<p class='use'><strong>How to use:</strong> Turn each stage of this form into one sentence in your own presentation. Add a concrete example, name the condition or limit, then ask a listener to restate the point.</p>" +
      "<button class='draft' data-pattern='" + esc(item.id) + "'>Download a worksheet</button> " +
      "<details><summary>See where this comes from</summary><p><strong>Video:</strong> <code>" + esc(item.example_video) +
      "</code><br><strong>Label in the records:</strong> " + esc(item.example_label) + "<br><strong>Write-up:</strong> " + source +
      "<br><strong>Evidence:</strong> <code>" + evidence + "</code></p></details></article>";
  }).join("");
}
document.querySelector("#search").addEventListener("input", render);
document.querySelector("#category").addEventListener("change", render);
function downloadWorksheet(id) {
  const item = PATTERNS.find(function(candidate) { return candidate.id === id; });
  if (!item) return;
  const topic = document.querySelector("#topic").value || "Your presentation topic";
  const audience = document.querySelector("#audience").value || "Your audience";
  const outcome = document.querySelector("#outcome").value || "What should the audience understand, decide, or do?";
  const text = "# Presentation worksheet: " + topic + "\\n\\n" +
    "- Audience: " + audience + "\\n- Desired outcome: " + outcome + "\\n" +
    "- Pattern: `" + item.id + "`\\n\\n" +
    "## Possible pattern\\n\\n" + item.form + "\\n\\n" +
    "## Draft in your own words\\n\\n" +
    "1. First move:\\n\\n2. Next move:\\n\\n3. Evidence or example:\\n\\n4. Condition, boundary, or non-fit:\\n\\n" +
    "## Listener check\\n\\n- What is the main point?\\n- What changed or became clearer?\\n- What remains uncertain?\\n- Did any part feel pressuring, exclusionary, or hard to access?\\n\\n" +
    "## Revision\\n\\n" +
    "## Where this comes from\\n\\n" + item.writeup + " / " + (item.evidence_ids || []).join(", ") + "\\n\\n" +
    "This worksheet helps you draft. It is not evidence that the pattern works for every audience.\\n";
  const blob = new Blob([text], {type: "text/markdown"});
  const link = document.createElement("a"); link.href = URL.createObjectURL(blob);
  link.download = "presentation-" + item.id + ".md"; link.click(); URL.revokeObjectURL(link.href);
}
document.querySelector("#cards").addEventListener("click", function(event) {
  const button = event.target.closest("button[data-pattern]");
  if (button) downloadWorksheet(button.dataset.pattern);
});
render();
</script>
"""
    return page(OUTPUT, title="Amazing presentation patterns",
                description="Search all 55 possible speaking patterns the project found, with a worksheet for each.",
                body=body + script.replace("__PAYLOAD__", payload),
                extra_head=f'<link rel="stylesheet" href="{rel(OUTPUT, WRITEUPS / "site/patterns.css")}">\n')


if __name__ == "__main__":
    cards = load_cards()
    OUTPUT.write_text(fit(render(cards)))
    print("amazing presentation patterns: " + str(len(cards)) + " cards written to " + str(OUTPUT))
