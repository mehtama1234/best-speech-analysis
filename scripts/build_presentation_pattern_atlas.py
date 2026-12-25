#!/usr/bin/env python3
"""Build one presenter-facing index over the current corpus pattern system."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
OUT = ROOT / "research/presentation-pattern-atlas.json"
MD = ROOT / "writeups/presentation-pattern-atlas.md"
HTML = ROOT / "writeups/presentation-pattern-atlas.html"


def read(path: str) -> dict:
    return json.loads((ROOT / path).read_text())


def build() -> dict:
    inventory = read("research/exhaustive-pattern-inventory.json")
    corpus = read("research/corpus-overview.json")
    cards = read("research/expanded-pattern-candidate-cards.json")
    bundles = read("research/compound-pattern-bundles.json")
    triads = read("research/compound-pattern-triads.json")
    sequences = read("research/presentation-sequence-library.json")
    shortlist = read("research/expanded-pattern-llm-shortlist.json")
    browser = read("research/expanded-pattern-browser-smoke.json")
    compound_browser = read("research/compound-pattern-browser-smoke.json")
    triad_browser = read("research/compound-triad-browser-smoke.json")
    draft_judge = read("research/local-llm-draft-judge.json")
    return {
        "schema_version": "1.0",
        "atlas_id": "presentation-pattern-atlas",
        "status": "corpus_mined_candidate_system_indexed_for_practice",
        "coverage": {
            "unique_inventory_videos": corpus["video_count"],
            "nonempty_transcript_videos": corpus["nonempty_transcript_count"],
            "full_context_reviews": inventory["review_count"],
            "inspected_captions": corpus["segment_count"],
            "episode_records": inventory["episode_record_count"],
            "relation_records": inventory["relation_record_count"],
        },
        "discovery_layers": {
            "broad_themes": inventory["theme_count"],
            "relation_architectures": inventory["relation_pattern_count"],
            "unmatched_clusters": inventory["unmatched_cluster_count"],
            "expanded_cards": cards["card_count"],
            "all_compound_bundles": bundles["candidate_bundle_count"],
            "practice_compound_bundles": bundles["bundle_count"],
            "all_compound_triads": triads["candidate_triad_count"],
            "practice_compound_triads": triads["practice_triad_count"],
            "presentation_sequences": sequences["sequence_count"],
            "llm_shortlist_cards": shortlist["candidate_count"],
        },
        "practice_surfaces": [
            {"id": "expanded_pattern_browser", "path": "writeups/expanded-pattern-candidate-cards.html", "smoke_status": browser["status"]},
            {"id": "compound_pattern_browser", "path": "writeups/compound-pattern-bundles.html", "smoke_status": compound_browser["status"]},
            {"id": "compound_triad_browser", "path": "writeups/compound-pattern-triads.html", "smoke_status": triad_browser["status"]},
            {"id": "sequence_library", "path": "writeups/presentation-sequence-library.md", "smoke_status": "source_linked_library_generated"},
            {"id": "cli_speech_worksheet", "path": "scripts/build_speech_draft.py", "smoke_status": "sequence_stems_and_boundaries_tested"},
            {"id": "local_llm_draft_judge", "path": "writeups/local-llm-draft-judge.md", "smoke_status": draft_judge["status"]},
        ],
        "sequence_ids": [sequence["sequence_id"] for sequence in sequences["sequences"]],
        "claim_boundary": "This atlas indexes transcript-derived candidate patterns and local practice surfaces. It does not establish speaker intent, universal effectiveness, learner improvement, listener outcomes, causality, or independent human validation.",
    }


SEQUENCE_NAMES = {
    "explain_an_unfamiliar_idea": "Explain an unfamiliar idea",
    "make_a_proposal": "Make a proposal",
    "report_an_incident": "Report an incident",
    "lead_a_room": "Lead a room",
    "answer_a_hard_question": "Answer a hard question",
    "tell_a_story_with_a_point": "Tell a story with a point",
}

# A house kit icon for each talk shape (writeups/kit/glyphs/icons).
SHAPE_ICONS = {
    "explain_an_unfamiliar_idea": "question",
    "make_a_proposal": "stamp",
    "report_an_incident": "pulse",
    "lead_a_room": "nodes",
    "answer_a_hard_question": "shield",
    "tell_a_story_with_a_point": "lines",
}

SURFACE_TEXT = {
    "expanded_pattern_browser": ("Practice cards for single moves", "Pick one move and draft each of its sentences."),
    "compound_pattern_browser": ("Two-move practice", "Rehearse two moves that often appear together."),
    "compound_triad_browser": ("Three-move practice", "Rehearse three moves that often appear together."),
    "sequence_library": ("Talk shapes", "Read the six full talk shapes, with sentence starters."),
    "cli_speech_worksheet": ("Draft worksheet program", "A small program that prints a draft worksheet for one talk shape."),
    "local_llm_draft_judge": ("Draft screen by a local language model", "A model on the project's own computer checks a draft's layout. It does not judge if the talk works."),
}

GLOSSARY = [
    ("Transcript", "the written words of a video."),
    ("Caption", "one short, timed line of those words."),
    ("Full-context review", "the project read the whole transcript of one video, not only short parts of it."),
    ("Pattern", "a way of speaking that turns up again and again, such as giving the answer first and the reason second."),
    ("Move", "one step inside a pattern, such as \"name the earlier view\"."),
]


def surface_href(path: str) -> str:
    """Links on the atlas pages are relative to writeups/."""
    return path.split("/", 1)[1] if path.startswith("writeups/") else "../" + path


def render(report: dict) -> str:
    coverage = report["coverage"]
    layers = report["discovery_layers"]
    lines = [
        "# Presentation pattern atlas",
        "",
        "This page is a map of every speaking pattern the project found and every tool for practising them.",
        "It is for anyone who is getting ready to give a talk.",
        "You will learn which talk shape to start from, and where to practise each step.",
        "",
        "## Words used on this page",
        "",
    ]
    lines.extend(f"- **{term}**: {meaning}" for term, meaning in GLOSSARY)
    lines += [
        "",
        "## What the patterns come from",
        "",
        "Every number here is counted from the project's saved records (label: Measured).",
        "",
        f"- **{coverage['unique_inventory_videos']}** videos are in the project's list of sources.",
        f"- **{coverage['nonempty_transcript_videos']}** of them have a transcript with words in it.",
        f"- **{coverage['full_context_reviews']}** full-context reviews were written by the project, one pass each.",
        f"- **{coverage['inspected_captions']}** captions were read.",
        f"- **{coverage['episode_records']}** passages were marked as one move each. The project calls these episode records.",
        f"- **{coverage['relation_records']}** notes link one passage to another. The project calls these relation records.",
        "",
        "## What the project found",
        "",
        "Each line counts one kind of finding (label: Measured).",
        "",
        f"- **{layers['broad_themes']}** broad themes: kinds of move that recur across many talks.",
        f"- **{layers['relation_architectures']}** common orders in which two linked moves appear.",
        f"- **{layers['unmatched_clusters']}** groups of notes that fit none of the themes.",
        f"- **{layers['expanded_cards']}** practice cards, each for one move, each linked to its sources.",
        f"- **{layers['all_compound_bundles']}** pairs of moves that appear together in at least three different reviews. The top **{layers['practice_compound_bundles']}** are set up for practice.",
        f"- **{layers['all_compound_triads']}** groups of three moves that recur. The top **{layers['practice_compound_triads']}** are kept as practice candidates.",
        f"- **{layers['presentation_sequences']}** talk shapes: full orders of moves for a whole talk.",
        f"- **{layers['llm_shortlist_cards']}** cards picked first by a language model running on the project's own computer.",
        "",
        "## Limits of this evidence",
        "",
        "These are candidate patterns found in transcripts.",
        "They do not show what a speaker meant to do.",
        "They do not show that a pattern works for every audience.",
        "No learner or listener has been tested with them.",
        "They do not show cause and effect.",
        "No independent person has checked them.",
        "",
        "## Start a presentation",
        "",
        "1. Choose a talk shape in the [sequence library](presentation-sequence-library.md). There are six: explain, propose, report, lead, answer, or tell a story. A shape gives you the order of your points.",
        "2. Open the [presentation builder](presentation-builder.html). Enter your topic, your audience and the result you want. Then add up to three moves to the shape.",
        "3. Use the [practice cards](expanded-pattern-candidate-cards.html) to write each sentence of a move.",
        "4. Use the [two-move practice page](compound-pattern-bundles.html) when two moves must be rehearsed together.",
        "5. Give the talk to a listener. Write down what they say back, what is still unclear, where the move did not fit, and what you will change. Then save the practice record.",
        "",
        "For every theme with its examples and uses, read the [amazing presentation patterns guide](amazing-presentation-patterns.md).",
        "",
        "## The six talk shapes",
        "",
    ]
    lines.extend(f"- {SEQUENCE_NAMES.get(sid, sid)} (`{sid}`)" for sid in report["sequence_ids"])
    lines += ["", "## Practice tools and their checks", ""]
    for surface in report["practice_surfaces"]:
        name, what = SURFACE_TEXT.get(surface["id"], (surface["id"], ""))
        lines.append(f"- [{name}]({surface_href(surface['path'])}): {what} Check result: `{surface['smoke_status']}`.")
    lines += [
        "",
        "The language model screen only helps decide what to look at first.",
        "It does not turn a pattern into a proven one.",
        "It does not replace a check by an independent person.",
        "",
    ]
    return "\n".join(lines)


def render_html(report: dict) -> str:
    from house_style_site import WRITEUPS, counts, esc, hero, icon, labels_key, next_step, numlabel, page, pipeline_figure, shape_trail

    coverage = report["coverage"]
    layers = report["discovery_layers"]
    figure = pipeline_figure(
        [
            ("Reviews", f"{coverage['full_context_reviews']} read once"),
            ("Practice cards", f"{layers['expanded_cards']} moves"),
            ("Pairs", f"{layers['all_compound_bundles']} found"),
            ("Threes", f"{layers['all_compound_triads']} found"),
            ("Talk shapes", f"{layers['presentation_sequences']} to start from"),
            ("Audience test", "Not run"),
        ],
        focus=4,
        notrun=5,
        title="From transcript reviews to six talk shapes",
        caption="How the reviews became six talk shapes; no audience test yet",
        label="Measured",
        source="research/presentation-pattern-atlas.json (coverage and discovery layers)",
    )
    open_ = [
        "This page lists every speaking pattern the project found, and every tool for practising them.",
        "It is for anyone getting ready to give a talk. A talk shape is a full order of steps for a whole talk."
        " You will learn which of six talk shapes to start from, and where to practise each step." + numlabel("Measured"),
    ]
    numbers = counts(
        [
            ("Videos listed", str(coverage["unique_inventory_videos"]), "in the source list", "Measured"),
            ("With words", str(coverage["nonempty_transcript_videos"]), "have a transcript", "Measured"),
            ("Reviewed", str(coverage["full_context_reviews"]), "read in full, one pass", "Measured"),
            ("Captions", f"{coverage['inspected_captions']:,}", "timed lines read", "Measured"),
            ("Audience effect", "Not known", "no listener test yet", "Not known"),
        ],
        "Where the patterns come from",
    )
    found = "".join(
        f"<li><b>{n}</b> {esc(t)}</li>"
        for n, t in (
            (layers["broad_themes"], "broad themes: kinds of move that recur across many talks."),
            (layers["relation_architectures"], "common orders in which two linked moves appear."),
            (layers["unmatched_clusters"], "groups of notes that fit none of the themes."),
            (layers["expanded_cards"], "practice cards, each for one move."),
            (layers["all_compound_bundles"], f"pairs of moves seen together in at least three reviews. The top {layers['practice_compound_bundles']} are set up for practice."),
            (layers["all_compound_triads"], f"groups of three moves that recur. The top {layers['practice_compound_triads']} are kept for practice."),
            (layers["presentation_sequences"], "talk shapes: full orders of moves for a whole talk."),
            (layers["llm_shortlist_cards"], "cards picked first by a language model on the project's own computer."),
        )
    )
    steps = {q["sequence_id"]: [st["title"] for st in q["steps"]] for q in read("research/presentation-sequence-library.json")["sequences"]}
    shapes = "".join(
        f'<li><h3>{icon(SHAPE_ICONS.get(sid, "lines"))}<span>{esc(SEQUENCE_NAMES.get(sid, sid))}</span></h3>'
        f'<p><code>{esc(sid)}</code></p>{shape_trail(SEQUENCE_NAMES.get(sid, sid), steps.get(sid, []))}</li>'
        for sid in report["sequence_ids"]
    )
    tools = "".join(
        f'<li><a href="{esc(surface_href(s["path"]))}"><b>{esc(SURFACE_TEXT.get(s["id"], (s["id"], ""))[0])}</b>'
        f'<span>{esc(SURFACE_TEXT.get(s["id"], ("", ""))[1])} Check: {esc(s["smoke_status"])}</span></a></li>'
        for s in report["practice_surfaces"]
    )
    gloss = "".join(f"<li><b>{esc(term)}</b>: {esc(meaning)}</li>" for term, meaning in GLOSSARY)
    body = f"""<main id="main" class="rs-main">
{hero(kicker=["Talk patterns", "Map"], title_html="Presentation pattern atlas: <em>start from one of six talk shapes.</em>", opening=open_, figure_html=figure, meta=["candidate patterns", "audience test: not run"])}
{numbers}
{labels_key()}
<div class="rs-doc">
<h2 id="words">Words used on this page</h2>
<ul>{gloss}</ul>
<h2 id="found">What the project found</h2>
<p>Each line counts one kind of finding. Label: Measured.</p>
<ul>{found}</ul>
<h2 id="limits">Limits of this evidence</h2>
<p>These are candidate patterns found in transcripts.</p>
<ul><li>They do not show what a speaker meant to do.</li><li>They do not show that a pattern works for every audience.</li><li>No learner or listener has been tested with them.</li><li>They do not show cause and effect.</li><li>No independent person has checked them.</li></ul>
<h2 id="start">Start a presentation</h2>
<ol>
<li>Choose a talk shape in the <a href="read/presentation-sequence-library.html">sequence library</a>. A shape gives you the order of your points.</li>
<li>Open the <a href="presentation-builder.html">presentation builder</a>. Enter your topic, your audience and the result you want. Then add up to three moves.</li>
<li>Use the <a href="expanded-pattern-candidate-cards.html">practice cards</a> to write each sentence of a move.</li>
<li>Use the <a href="compound-pattern-bundles.html">two-move practice page</a> or the <a href="compound-pattern-triads.html">three-move practice page</a> when moves must be rehearsed together.</li>
<li>Give the talk to a listener. Write down what they say back, what is still unclear, and what you will change.</li>
</ol>
</div>
<section class="rs-shapesec" aria-labelledby="shapes"><h2 id="shapes">The six talk shapes</h2>
<ul class="rs-shapes">{shapes}</ul></section>
<section class="rs-shelf" aria-labelledby="tools-h"><h2 id="tools-h">Practice tools</h2><ul>{tools}</ul></section>
<p class="rs-source">The same map as a write-up: <a href="read/presentation-pattern-atlas.html">read it as a page</a> or open the <a href="presentation-pattern-atlas.md">Markdown file</a>. The language model screen only helps decide what to look at first. It does not replace a check by an independent person.</p>
{next_step("read/presentation-sequence-library.html", "Choose a talk shape", "Pick the shape that matches the job of your talk, then draft its first move.", [("amazing-presentation-patterns.html", "Browse every pattern with examples"), ("index.html", "Back to the home page")])}
</main>"""
    return page(WRITEUPS / "presentation-pattern-atlas.html", title="Presentation pattern atlas", description="A map of the speaking patterns the project found and the tools for practising them.", body=body)


if __name__ == "__main__":
    report = build()
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    MD.write_text(render(report))
    HTML.write_text(render_html(report))
    print(f"presentation pattern atlas: {len(report['sequence_ids'])} sequences, {report['discovery_layers']['expanded_cards']} cards, {report['discovery_layers']['all_compound_bundles']} compound candidates")
