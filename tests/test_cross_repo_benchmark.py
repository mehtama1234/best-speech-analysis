import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_cross_repo_benchmark import (  # noqa: E402
    CANONICAL_ARENAS,
    CANONICAL_PORTAL_CORPORA,
    CANONICAL_YOUTUBE_CORPORA,
    main as benchmark_main,
    run_benchmark,
)
from scripts.validate_cross_repo_contracts import default_atlas_repo  # noqa: E402

YOUTUBE_DISK_COUNTS: dict[str, int] = {
    "alexander-lyon-wave-1": 23,
    "ali-siddiq-wave-2": 202,
    "andrew-tarvin-wave-1": 20,
    "chad-littlefield-wave-1": 32,
    "charisma-on-command-wave-1": 16,
    "dry-bar-comedy-wave-2-starter": 37,
    "jefferson-fisher-wave-1": 20,
    "matthew-dicks-wave-1": 14,
    "stand-up-studios-wave-3-starter": 1,
    "ted-wave-2-starter": 38,
    "think-fast-talk-smart-wave-1": 17,
    "toastmasters-wave-1": 20,
    "ultraspeaking-wave-1": 20,
    "vinh-giang-wave-1": 20,
}

PORTAL_DISK_COUNTS: dict[str, int] = {
    "oyez-scotus": 25,
    "govinfo-congress": 30,
    "millercenter-speeches": 30,
    "cpd-debates": 20,
}

# Balanced 300-excerpt allocation: 50 per arena across all 6 arenas, all 18 corpora >= 1,
# 170 primary + 130 YouTube.
SYNTHETIC_EXCERPT_PLAN: list[tuple[str, str, str, int]] = [
    ("oyez-scotus", "courtroom_cross_exam", "primary", 50),
    ("govinfo-congress", "congressional_hearing", "primary", 50),
    ("cpd-debates", "formal_debate", "primary", 50),
    ("millercenter-speeches", "motivational_keynote", "primary", 20),
    ("ted-wave-2-starter", "motivational_keynote", "youtube", 15),
    ("toastmasters-wave-1", "motivational_keynote", "youtube", 15),
    ("alexander-lyon-wave-1", "executive_qa", "youtube", 8),
    ("jefferson-fisher-wave-1", "executive_qa", "youtube", 7),
    ("think-fast-talk-smart-wave-1", "executive_qa", "youtube", 7),
    ("ultraspeaking-wave-1", "executive_qa", "youtube", 7),
    ("vinh-giang-wave-1", "executive_qa", "youtube", 7),
    ("chad-littlefield-wave-1", "executive_qa", "youtube", 7),
    ("charisma-on-command-wave-1", "executive_qa", "youtube", 7),
    ("ali-siddiq-wave-2", "standup_storytelling", "youtube", 20),
    ("dry-bar-comedy-wave-2-starter", "standup_storytelling", "youtube", 15),
    ("stand-up-studios-wave-3-starter", "standup_storytelling", "youtube", 5),
    ("andrew-tarvin-wave-1", "standup_storytelling", "youtube", 5),
    ("matthew-dicks-wave-1", "standup_storytelling", "youtube", 5),
]


def _build_valid_benchmark_atlas(target: Path, job_ids: list[str]) -> None:
    """Create a complete synthetic Repo 1 fixture with 585 disk transcripts, 300 excerpts, and 8 masterclasses."""
    (target / "site").mkdir(parents=True, exist_ok=True)
    (target / "analysis").mkdir(parents=True, exist_ok=True)

    # 1. Studio data (schema 2.6, 0/18 promoted, provisional Campaign 4, 5, 6, 8, 9 & 10 metadata)
    studio_data = {
        "schema_version": "2.6",
        "counts": {
            "primary_adversarial_transcripts": 105,
            "speaker_archetypes": 8,
            "masterclasses": 8,
            "masterclass_case_studies": 8,
            "evidence_search_excerpts": 300,
            "everyday_domains": 4,
            "applied_domains": 4,
            "company_atlas_companies": 10,
            "workbook_flashcards": 63,
            "sparring_personas": 13,
            "flight_simulator_arenas": 14,
            "promoted_jobs": 0,
        },
        "war_room_briefs": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
            "claim_boundary": "Provisional synthetic war-room brief fixture.",
        },
        "masterclass_case_studies": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "prosody_timing_atlas": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "red_team_coach": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "mastery_tracker": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "transition_escalation_atlas": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "teleprompter_coach": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "field_workbook": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
        },
        "everyday_domains_pack": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
            "totals": {"disk_verified_ratio": 1.0},
            "domains": [
                {"id": f"domain_{i}", "epistemic_status": "provisional", "promoted_jobs": 0}
                for i in range(4)
            ],
        },
        "applied_domains_pack": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
            "totals": {"disk_verified_ratio": 1.0},
            "domains": [
                {"id": f"applied_domain_{i}", "epistemic_status": "provisional", "promoted_jobs": 0}
                for i in range(4)
            ],
        },
        "company_communication_atlas": {
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
            "totals": {"disk_verified_ratio": 1.0},
            "companies": [
                {"ticker": f"CO{i}", "company": f"Company {i}", "epistemic_status": "provisional", "promoted_jobs": 0}
                for i in range(10)
            ],
        },
        "communication_jobs": [
            {"canonical_job": jid, "status": "provisional_not_validated"}
            for jid in job_ids
        ],
    }
    studio_json_text = json.dumps(studio_data)
    (target / "site" / "studio-data.json").write_text(studio_json_text, encoding="utf-8")
    (target / "site" / "studio-data.js").write_text(
        f"window.STUDIO_DATA = {studio_json_text};\n", encoding="utf-8"
    )

    # 2. Promotion status, speaker archetypes, and prosody timing atlas
    promo_status = {
        "summary": {"total_jobs": 18, "promoted_jobs": 0},
        "jobs": [{"canonical_job": jid, "promotion_tier": "provisional"} for jid in job_ids],
    }
    (target / "analysis" / "promotion-status.json").write_text(
        json.dumps(promo_status), encoding="utf-8"
    )

    archetypes = {
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "totals": {"primary_transcripts": 105, "total_transcripts": 585},
        "archetypes": [{"id": f"arch_{i}", "status": "provisional"} for i in range(8)],
    }
    (target / "analysis" / "speaker-archetypes.json").write_text(
        json.dumps(archetypes), encoding="utf-8"
    )

    prosody_atlas = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "claim_boundary": "Provisional synthetic prosody timing atlas fixture; 0/18 jobs promoted.",
        "totals": {
            "oyez_transcripts": 25,
            "youtube_transcripts": 480,
            "timestamped_transcripts": 505,
            "arenas_covered": 4,
        },
        "untimed_portals": [
            {"portal": "govinfo-congress", "arena_id": "congressional_hearing", "timestamped": False},
            {"portal": "cpd-debates", "arena_id": "formal_debate", "timestamped": False},
            {"portal": "millercenter-speeches", "arena_id": "motivational_keynote", "timestamped": False},
        ],
        "arena_target_bands": [
            {
                "arena_id": "courtroom_cross_exam",
                "wpm_band": {"p25": 156.4, "p50": 186.0, "p75": 214.9},
                "turn_duration_sec_band": {"p25": 1.17, "p50": 5.88, "p75": 19.87},
                "pause_rate_per_min_band": None,
                "pause_duration_sec_band": None,
                "epistemic_status": "provisional",
            },
            {
                "arena_id": "motivational_keynote",
                "wpm_band": {"p25": 123.2, "p50": 147.7, "p75": 170.1},
                "pause_rate_per_min_band": {"p25": 2.07, "p50": 4.29, "p75": 8.71},
                "pause_duration_sec_band": {"p25": 1.04, "p50": 1.28, "p75": 1.76},
                "turn_duration_sec_band": None,
                "epistemic_status": "provisional",
            },
            {
                "arena_id": "executive_qa",
                "wpm_band": {"p25": 176.6, "p50": 186.3, "p75": 198.3},
                "pause_rate_per_min_band": {"p25": 1.2, "p50": 6.03, "p75": 9.79},
                "pause_duration_sec_band": {"p25": 1.04, "p50": 1.28, "p75": 1.68},
                "turn_duration_sec_band": None,
                "epistemic_status": "provisional",
            },
            {
                "arena_id": "standup_storytelling",
                "wpm_band": {"p25": 115.4, "p50": 134.9, "p75": 158.8},
                "pause_rate_per_min_band": {"p25": 9.42, "p50": 11.67, "p75": 13.53},
                "pause_duration_sec_band": {"p25": 1.24, "p50": 1.84, "p75": 2.88},
                "turn_duration_sec_band": None,
                "epistemic_status": "provisional",
            },
        ],
    }
    (target / "analysis" / "prosody-timing-atlas.json").write_text(
        json.dumps(prosody_atlas), encoding="utf-8"
    )
    (target / "analysis" / "prosody-timing-atlas.md").write_text(
        "# Prosody & Turn-Timing Atlas (Provisional)\n\n"
        "See `analysis/transcript-backed-concrete-speaking-approaches.md` for canonical move definitions.\n",
        encoding="utf-8",
    )

    # 3. Onboarding funnel HTML pages, Studio modules, workbook.html, domains.html, roleplay.html, companies.html & Service Worker v18
    (target / "site" / "index.html").write_text(
        '<a href="./studio.html"></a><a href="./domains.html"></a><a href="./roleplay.html"></a>'
        '<a href="./companies.html"></a>'
        '<a href="./pilot-kit.html"></a><a href="./speaking-practice.html"></a><a href="./workbook.html"></a>',
        encoding="utf-8",
    )
    (target / "site" / "studio.html").write_text(
        '<a href="./index.html"></a><a href="./domains.html"></a><a href="./roleplay.html"></a>'
        '<a href="./companies.html"></a>'
        '<a href="./pilot-kit.html"></a><a href="./workbook.html"></a>'
        '<script src="./red-team-coach.js"></script>'
        '<script src="./mastery-tracker.js"></script>'
        '<script src="./teleprompter-coach.js"></script>',
        encoding="utf-8",
    )
    (target / "site" / "pilot-kit.html").write_text(
        '<a href="./index.html"></a><a href="./studio.html"></a>',
        encoding="utf-8",
    )
    (target / "site" / "workbook.html").write_text(
        "<!doctype html><html><head><style>@media print { .wb-no-print { display: none; } }</style></head>"
        "<body><main class='workbook-main'><p>Provisional (0/18 promoted)</p></main></body></html>",
        encoding="utf-8",
    )
    (target / "site" / "domains.html").write_text(
        "<!doctype html><html><body><p>Provisional (0/18 promoted)</p>"
        + "".join(f"<svg id='svg-{i}'></svg>" for i in range(1, 9))
        + "</body></html>",
        encoding="utf-8",
    )
    (target / "site" / "roleplay.html").write_text(
        "<!doctype html><html><body><h1>Live 2-Person Partner Roleplay</h1>"
        "<p>Provisional (0/18 promoted)</p><section>Observer Scorecard</section></body></html>",
        encoding="utf-8",
    )
    (target / "site" / "companies.html").write_text(
        "<!doctype html><html><body><h1>Company & Executive Communication Atlas</h1>"
        "<p>Provisional (0/18 promoted)</p>"
        "<svg id='svg-company-engine-map'></svg><svg id='svg-company-theme-prevalence'></svg></body></html>",
        encoding="utf-8",
    )
    (target / "site" / "red-team-coach.js").write_text(
        "window.RedTeamCoach = {};\n", encoding="utf-8"
    )
    (target / "site" / "mastery-tracker.js").write_text(
        "window.MasteryTracker = {};\n", encoding="utf-8"
    )
    (target / "site" / "teleprompter-coach.js").write_text(
        "window.TeleprompterCoach = {};\n", encoding="utf-8"
    )
    (target / "site" / "sw.js").write_text(
        'const CACHE_NAME = "speaking-practice-studio-v18";\n'
        'const PRECACHE_URLS = ["./studio.html", "./workbook.html", "./domains.html", "./roleplay.html", "./companies.html", '
        '"./red-team-coach.js", "./mastery-tracker.js", "./teleprompter-coach.js"];\n',
        encoding="utf-8",
    )

    # 4. Create 480 YouTube clean/*.txt files across 14 corpora
    yt_sample_rel: dict[str, str] = {}
    for corpus in CANONICAL_YOUTUBE_CORPORA:
        clean_dir = target / "raw-material" / "youtube" / "transcripts" / corpus / "clean"
        clean_dir.mkdir(parents=True, exist_ok=True)
        count = YOUTUBE_DISK_COUNTS[corpus]
        for i in range(count):
            fname = f"{corpus}-{i:03d}.txt"
            fpath = clean_dir / fname
            if i == 0:
                # Line-wrapped text to exercise whitespace-normalized matching
                fpath.write_text(
                    f"Opening context for {corpus}.\n"
                    f"Let me pause and frame the concrete\n"
                    f"question clearly for every listener in {corpus} right now.\n",
                    encoding="utf-8",
                )
                yt_sample_rel[corpus] = f"raw-material/youtube/transcripts/{corpus}/clean/{fname}"
            else:
                fpath.write_text(f"Transcript placeholder {i} for {corpus}.\n", encoding="utf-8")

    # 5. Create 105 portal turns/*.json (+ clean/*.txt for primary exact_literal & masterclasses) across 4 portals
    portal_txt_rel: dict[str, str] = {}
    portal_json_rel: dict[str, str] = {}
    masterclasses_list: list[dict] = []
    for portal in CANONICAL_PORTAL_CORPORA:
        turns_dir = target / "raw-material" / "portals" / portal / "turns"
        clean_dir = target / "raw-material" / "portals" / portal / "clean"
        turns_dir.mkdir(parents=True, exist_ok=True)
        clean_dir.mkdir(parents=True, exist_ok=True)
        count = PORTAL_DISK_COUNTS[portal]
        for i in range(count):
            stem = f"chrg-118shrg{i:05d}" if portal == "govinfo-congress" else f"{portal}-{i:03d}"
            tpath = turns_dir / f"{stem}.json"
            if i == 0:
                quote_json = f"Counsel, the statutory text in {portal} requires a clear boundary before we weigh policy."
                tpath.write_text(
                    json.dumps([{"turn_index": 0, "speaker": "Speaker", "text": quote_json}]),
                    encoding="utf-8",
                )
                portal_json_rel[portal] = f"raw-material/portals/{portal}/turns/{stem}.json"
            else:
                tpath.write_text("[]", encoding="utf-8")

            if i in (0, 1):
                beat_quotes = [
                    f"We need to separate the direct factual record in {portal} from speculation before deciding.",
                    f"When the premise shifts in {portal} case {i}, name the constraint first and answer the core question.",
                    f"The closing distinction in {portal} case {i} anchors the listener on verifiable evidence.",
                ]
                raw_lines = [
                    f"Speaker A: {beat_quotes[0]}",
                    f"Speaker B: {beat_quotes[1]}",
                    f"Speaker A: {beat_quotes[2]}",
                ]
                raw_text = "\n".join(raw_lines) + "\n"
                cpath = clean_dir / f"{stem}.txt"
                cpath.write_text(raw_text, encoding="utf-8")
                rel_clean = f"raw-material/portals/{portal}/clean/{stem}.txt"
                if i == 0:
                    portal_txt_rel[portal] = rel_clean

                beats = []
                for b_idx, b_quote in enumerate(beat_quotes):
                    char_start = raw_text.index(b_quote)
                    char_end = char_start + len(b_quote)
                    beats.append(
                        {
                            "beat_id": f"{stem}-b{b_idx + 1}",
                            "beat_number": b_idx + 1,
                            "turn_index": b_idx,
                            "speaker": "Speaker A" if b_idx % 2 == 0 else "Speaker B",
                            "char_start": char_start,
                            "char_end": char_end,
                            "verification_mode": "exact_literal",
                            "disk_verified": True,
                            "quote": b_quote,
                            "epistemic_status": "provisional",
                        }
                    )
                masterclasses_list.append(
                    {
                        "id": stem,
                        "portal": portal,
                        "source_file": rel_clean,
                        "epistemic_status": "provisional",
                        "beats": beats,
                    }
                )

    # 6. Write analysis/masterclass-case-studies.json (8 masterclasses, 2 per portal, 24 verbatim beats)
    masterclasses_payload = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "claim_boundary": "Provisional synthetic masterclass fixture; 0/18 jobs promoted.",
        "masterclasses": masterclasses_list,
    }
    (target / "analysis" / "masterclass-case-studies.json").write_text(
        json.dumps(masterclasses_payload), encoding="utf-8"
    )

    # 7. Build 300 verbatim excerpts balanced across 18 corpora & 6 arenas
    excerpts = []
    idx_num = 1
    for corpus, arena, source_type, count in SYNTHETIC_EXCERPT_PLAN:
        for k in range(count):
            if source_type == "primary":
                # Mix portal clean/*.txt (exact_literal) and portal turns/*.json
                if k % 2 == 0:
                    source_file = portal_txt_rel[corpus]
                    quote = f"We need to separate the direct factual record in {corpus} from speculation before deciding."
                    vmode = "exact_literal"
                else:
                    source_file = portal_json_rel[corpus]
                    quote = f"Counsel, the statutory text in {corpus} requires a clear boundary before we weigh policy."
                    vmode = "exact_slice_ws_collapsed"
            else:
                source_file = yt_sample_rel[corpus]
                quote = f"Let me pause and frame the concrete question clearly for every listener in {corpus} right now."
                vmode = "exact_slice_ws_collapsed"

            excerpts.append(
                {
                    "id": f"ev-{idx_num:03d}",
                    "corpus": corpus,
                    "arena": arena,
                    "source_type": source_type,
                    "source_file": source_file,
                    "verification_mode": vmode,
                    "quote": quote,
                    "epistemic_status": "provisional",
                }
            )
            idx_num += 1

    evidence_index = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "claim_boundary": "Provisional synthetic benchmark fixture; 0/18 jobs promoted.",
        "excerpts": excerpts,
    }
    (target / "analysis" / "evidence-search-index.json").write_text(
        json.dumps(evidence_index), encoding="utf-8"
    )

    # 8. Build analysis/transition-escalation-atlas.{json,md} with disk-verified quote_from & quote_to
    tr_examples = []
    for p_idx, portal in enumerate(CANONICAL_PORTAL_CORPORA):
        tr_examples.append(
            {
                "id": f"tr-{p_idx + 1:03d}",
                "from_move": "contrast_reframe",
                "to_move": "question_hook",
                "arena": CANONICAL_ARENAS[p_idx],
                "corpus": portal,
                "source_type": "primary",
                "source_file": portal_txt_rel[portal],
                "quote_from": f"We need to separate the direct factual record in {portal} from speculation before deciding.",
                "quote_to": f"When the premise shifts in {portal} case 0, name the constraint first and answer the core question.",
                "verification_mode": "exact_literal",
                "disk_verified": True,
                "epistemic_status": "provisional",
            }
        )
    transition_atlas = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "claim_boundary": "Provisional synthetic transition atlas fixture; 0/18 jobs promoted.",
        "totals": {
            "transcripts_scanned": 585,
            "primary_transcripts": 105,
            "youtube_transcripts": 480,
            "corpora_covered": 18,
            "arenas_covered": 6,
            "move_families": 12,
            "total_transitions": 4002,
            "verified_examples_count": len(tr_examples),
            "disk_verified_count": len(tr_examples),
            "disk_verified_ratio": 1.0,
        },
        "global_matrix": {
            "contrast_reframe": {
                "outgoing_total": 100,
                "transitions": {
                    "question_hook": {"count": 60, "prob": 0.6, "lift": 1.4},
                    "humor_callback": {"count": 40, "prob": 0.4, "lift": 1.1},
                },
            },
            "question_hook": {
                "outgoing_total": 50,
                "transitions": {
                    "contrast_reframe": {"count": 30, "prob": 0.6, "lift": 1.3},
                    "uncertainty_boundary": {"count": 20, "prob": 0.4, "lift": 1.2},
                },
            },
        },
        "by_arena": {
            arena: {
                "arena_id": arena,
                "transcripts_scanned": 25,
                "total_transitions": 200,
                "epistemic_status": "provisional",
            }
            for arena in CANONICAL_ARENAS
        },
        "verified_examples": tr_examples,
    }
    (target / "analysis" / "transition-escalation-atlas.json").write_text(
        json.dumps(transition_atlas), encoding="utf-8"
    )
    (target / "analysis" / "transition-escalation-atlas.md").write_text(
        "# Cross-Arena Move-Transition & Escalation Atlas (Provisional)\n\n"
        "Grounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

    # 8. Everyday High-Stakes Domains Pack (4 domains, 16 disk-verified verbatim quotes)
    ed_corpora = list(CANONICAL_YOUTUBE_CORPORA[:4])
    ed_domains = []
    for d_idx, dom_id in enumerate(
        (
            "negotiation_deal_closing",
            "crisis_conflict_1on1",
            "interview_fundraising_qa",
            "panel_facilitation_impromptu",
        )
    ):
        corpus = ed_corpora[d_idx]
        rel_path = yt_sample_rel[corpus]
        verbatim_q = f"Let me pause and frame the concrete question clearly for every listener in {corpus} right now."
        ed_domains.append(
            {
                "id": dom_id,
                "number": d_idx + 1,
                "title": f"Domain {d_idx + 1}",
                "epistemic_status": "provisional",
                "promoted_jobs": 0,
                "deep_why_chain": [{"layer": i + 1, "question": f"Why {i+1}?", "answer": f"Answer {i+1}."} for i in range(4)],
                "techniques": [{"id": f"{dom_id}_t{i+1}", "name": f"Tech {i+1}", "epistemic_status": "provisional"} for i in range(4)],
                "playbook_4_beats": [{"beat": i + 1, "label": f"Beat {i+1}"} for i in range(4)],
                "drill_90s": {"title": f"Drill {d_idx+1}", "setup": "Setup", "steps": ["Step 1"], "self_check": "Check"},
                "verified_transcript_links": [
                    {
                        "id": f"ed-d{d_idx+1}-{l_idx+1:02d}",
                        "corpus": corpus,
                        "source_file": rel_path,
                        "quote": verbatim_q,
                        "disk_verified": True,
                        "epistemic_status": "provisional",
                    }
                    for l_idx in range(4)
                ],
            }
        )
    everyday_pack = {
        "schema_version": "1.0",
        "pack_id": "everyday-high-stakes-domains-pack",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "totals": {
            "domains": 4,
            "techniques": 16,
            "playbook_beats": 16,
            "drills": 4,
            "verified_transcript_links": 16,
            "disk_verified_count": 16,
            "disk_verified_ratio": 1.0,
        },
        "domains": ed_domains,
    }
    (target / "analysis" / "everyday-domains-pack.json").write_text(
        json.dumps(everyday_pack), encoding="utf-8"
    )
    (target / "analysis" / "everyday-domains-pack.md").write_text(
        "# Everyday High-Stakes Domains Pack (Provisional)\n\n"
        "Grounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

    ap_domains = []
    for d_idx, dom_id in enumerate(
        (
            "sales_discovery_objections",
            "tech_to_exec_translation",
            "teaching_mentoring_feedback",
            "ceremonial_tribute_speeches",
        )
    ):
        corpus = ed_corpora[d_idx]
        rel_path = yt_sample_rel[corpus]
        verbatim_q = f"Let me pause and frame the concrete question clearly for every listener in {corpus} right now."
        ap_domains.append(
            {
                "id": dom_id,
                "number": d_idx + 5,
                "title": f"Applied Domain {d_idx + 5}",
                "epistemic_status": "provisional",
                "promoted_jobs": 0,
                "deep_why_chain": [{"layer": i + 1, "question": f"Why {i+1}?", "answer": f"Answer {i+1}."} for i in range(5)],
                "techniques": [{"id": f"{dom_id}_t{i+1}", "name": f"Tech {i+1}", "epistemic_status": "provisional"} for i in range(4)],
                "playbook_4_beats": [{"beat": i + 1, "label": f"Beat {i+1}"} for i in range(4)],
                "drill_90s": {"title": f"Drill {d_idx+5}", "setup": "Setup", "steps": ["Step 1"], "self_check": "Check"},
                "verified_transcript_links": [
                    {
                        "id": f"ap-d{d_idx+5}-{l_idx+1:02d}",
                        "corpus": corpus,
                        "source_file": rel_path,
                        "quote": verbatim_q,
                        "disk_verified": True,
                        "epistemic_status": "provisional",
                    }
                    for l_idx in range(4)
                ],
            }
        )
    applied_pack = {
        "schema_version": "1.0",
        "pack_id": "applied-high-stakes-domains-pack",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "totals": {
            "domains": 4,
            "techniques": 16,
            "playbook_beats": 16,
            "drills": 4,
            "verified_transcript_links": 16,
            "disk_verified_count": 16,
            "disk_verified_ratio": 1.0,
        },
        "domains": ap_domains,
    }
    (target / "analysis" / "applied-domains-pack.json").write_text(
        json.dumps(applied_pack), encoding="utf-8"
    )
    (target / "analysis" / "applied-domains-pack.md").write_text(
        "# Applied High-Stakes Domains Pack (Provisional)\n\n"
        "Grounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

    # 11. Build synthetic Campaign 10 company-communication-atlas.{json,md} (10 companies, 20 exact-literal disk-verified quotes)
    co_clean_dir = target / "raw-material" / "portals" / "company-comms" / "clean"
    co_clean_dir.mkdir(parents=True, exist_ok=True)
    co_companies = []
    for c_idx in range(10):
        ticker = f"CO{c_idx}"
        fname = f"co{c_idx}-10k-2026-10-31.txt"
        rel_path = f"raw-material/portals/company-comms/clean/{fname}"
        q1 = f"{ticker} management frames capital allocation around verifiable operating cash flow and disciplined execution."
        q2 = f"Supply chain and regulatory risks for {ticker} remain bounded by audited quarterly disclosure controls."
        raw_doc = f"{q1}\n\n{q2}\n"
        (co_clean_dir / fname).write_text(raw_doc, encoding="utf-8")
        co_companies.append(
            {
                "ticker": ticker,
                "company": f"Synthetic Corp {c_idx}",
                "sector": "Technology" if c_idx % 2 == 0 else "Industrials",
                "epistemic_status": "provisional",
                "promoted_jobs": 0,
                "verified_excerpts": [
                    {
                        "id": f"co{c_idx}-ex-1",
                        "source_file": rel_path,
                        "source_url": f"https://www.sec.gov/Archives/edgar/data/{100000 + c_idx}/10k.htm",
                        "filing_date": "2026-10-31",
                        "quote": q1,
                        "disk_verified": True,
                        "epistemic_status": "provisional",
                    },
                    {
                        "id": f"co{c_idx}-ex-2",
                        "source_file": rel_path,
                        "source_url": f"https://www.sec.gov/Archives/edgar/data/{100000 + c_idx}/10k.htm",
                        "filing_date": "2026-10-31",
                        "quote": q2,
                        "disk_verified": True,
                        "epistemic_status": "provisional",
                    },
                ],
            }
        )
    company_atlas_payload = {
        "schema_version": "1.0",
        "pack_id": "company-communication-atlas",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "totals": {
            "companies": 10,
            "documents": 10,
            "themes": 2,
            "subthemes": 4,
            "verified_excerpts": 20,
            "disk_verified_count": 20,
            "disk_verified_ratio": 1.0,
        },
        "cross_company_trends": {
            "sector_benchmarks": [{"sector": "Technology", "companies": 5}],
            "engine_averages": {"frame_reality_control": 50.0},
            "key_takeaways": ["Observable lexical trends only."],
        },
        "themes": [
            {
                "id": "capital_allocation",
                "name": "Capital Allocation Discipline",
                "subthemes": [{"id": "cash_flow", "name": "Operating Cash Flow"}],
            },
            {
                "id": "risk_boundaries",
                "name": "Risk Boundary Disclosure",
                "subthemes": [{"id": "regulatory_controls", "name": "Regulatory Controls"}],
            },
        ],
        "companies": co_companies,
    }
    (target / "analysis" / "company-communication-atlas.json").write_text(
        json.dumps(company_atlas_payload), encoding="utf-8"
    )
    (target / "analysis" / "company-communication-atlas.md").write_text(
        "# Company & Executive Communication Atlas (Provisional)\n\n"
        "Grounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )


class CrossRepoBenchmarkTests(unittest.TestCase):
    def setUp(self):
        shared = json.loads(
            (ROOT / "research" / "shared-lesson-cards.json").read_text(encoding="utf-8")
        )
        self.job_ids = [c["canonical_job"] for c in shared["cards"]]
        self.assertEqual(len(self.job_ids), 18)

    def test_synthetic_valid_benchmark_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertTrue(report["passed"], f"Unexpected benchmark errors: {report['errors']}")
            self.assertEqual(report["errors"], [])
            self.assertFalse(report["skipped_sibling"])
            self.assertEqual(len(report["gates"]), 12)
            for gate_name, gate_val in report["gates"].items():
                self.assertTrue(gate_val["passed"], f"Gate {gate_name} failed")
            self.assertEqual(report["metrics"]["verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 0)
            self.assertEqual(report["metrics"]["corpora_covered"], 18)
            self.assertEqual(report["metrics"]["arenas_covered"], 6)
            self.assertEqual(report["metrics"]["promoted_jobs"], 0)
            self.assertEqual(report["metrics"]["masterclasses_count"], 8)
            self.assertEqual(report["metrics"]["masterclass_beats_total"], 24)
            self.assertEqual(report["metrics"]["masterclass_beats_verified"], 24)
            self.assertEqual(report["metrics"]["masterclass_beats_failed"], 0)
            self.assertEqual(report["metrics"]["masterclass_verbatim_integrity_rate"], 1.0)
            self.assertTrue(report["metrics"]["workbook_html_present"])
            self.assertTrue(report["metrics"]["domains_html_present"])
            self.assertTrue(report["metrics"]["roleplay_html_present"])
            self.assertTrue(report["metrics"]["companies_html_present"])
            self.assertEqual(report["metrics"]["domains_svg_count"], 8)
            self.assertEqual(report["metrics"]["companies_svg_count"], 2)
            self.assertTrue(report["metrics"]["schema_26_sw_v18_lockstep"])
            self.assertEqual(report["metrics"]["everyday_domains_count"], 4)
            self.assertEqual(report["metrics"]["everyday_domains_links_verified"], 16)
            self.assertEqual(report["metrics"]["everyday_domains_links_failed"], 0)
            self.assertEqual(report["metrics"]["everyday_domains_verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["everyday_domains_forbidden_score_keys_found"], 0)
            self.assertTrue(report["metrics"]["everyday_domains_md_valid"])
            self.assertEqual(report["metrics"]["applied_domains_count"], 4)
            self.assertEqual(report["metrics"]["applied_domains_links_verified"], 16)
            self.assertEqual(report["metrics"]["applied_domains_links_failed"], 0)
            self.assertEqual(report["metrics"]["applied_domains_verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["applied_domains_forbidden_score_keys_found"], 0)
            self.assertTrue(report["metrics"]["applied_domains_md_valid"])
            self.assertTrue(report["metrics"]["applied_domains_roleplay_valid"])
            self.assertEqual(report["metrics"]["company_atlas_companies_count"], 10)
            self.assertEqual(report["metrics"]["company_atlas_themes_count"], 2)
            self.assertEqual(report["metrics"]["company_atlas_quotes_verified"], 20)
            self.assertEqual(report["metrics"]["company_atlas_quotes_failed"], 0)
            self.assertEqual(report["metrics"]["company_atlas_verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["company_atlas_forbidden_score_keys_found"], 0)
            self.assertTrue(report["metrics"]["company_atlas_md_valid"])
            self.assertEqual(report["metrics"]["company_atlas_svgs_count"], 2)
            self.assertEqual(report["metrics"]["prosody_timestamped_transcripts"], 505)
            self.assertEqual(report["metrics"]["prosody_arenas_covered"], 4)
            self.assertEqual(report["metrics"]["prosody_forbidden_score_keys_found"], 0)
            self.assertTrue(report["metrics"]["prosody_atlas_md_valid"])
            self.assertEqual(report["metrics"]["transition_transcripts_scanned"], 585)
            self.assertEqual(report["metrics"]["transition_corpora_covered"], 18)
            self.assertEqual(report["metrics"]["transition_arenas_covered"], 6)
            self.assertEqual(report["metrics"]["transition_examples_total"], 4)
            self.assertEqual(report["metrics"]["transition_examples_verified"], 4)
            self.assertEqual(report["metrics"]["transition_examples_failed"], 0)
            self.assertEqual(report["metrics"]["transition_examples_integrity_rate"], 1.0)
            self.assertTrue(report["metrics"]["transition_atlas_md_valid"])

            # Verify --write-report writes valid JSON & MD to TemporaryDirectory
            json_out = Path(tmp) / "out" / "benchmark.json"
            md_out = Path(tmp) / "out" / "benchmark.md"
            rc = benchmark_main(
                [
                    "--atlas-repo",
                    str(fake_atlas),
                    "--require-sibling",
                    "--write-report",
                    "--json-out",
                    str(json_out),
                    "--md-out",
                    str(md_out),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(json_out.is_file())
            self.assertTrue(md_out.is_file())
            written = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(written["passed"])
            self.assertEqual(written["metrics"]["verbatim_integrity_rate"], 1.0)
            self.assertEqual(written["metrics"]["masterclass_verbatim_integrity_rate"], 1.0)
            self.assertEqual(written["metrics"]["transition_examples_integrity_rate"], 1.0)
            self.assertEqual(written["metrics"]["everyday_domains_verbatim_integrity_rate"], 1.0)
            self.assertEqual(written["metrics"]["applied_domains_verbatim_integrity_rate"], 1.0)
            self.assertEqual(written["metrics"]["company_atlas_verbatim_integrity_rate"], 1.0)
            md_text = md_out.read_text(encoding="utf-8")
            self.assertIn("Cross-Repo Benchmark", md_text)
            self.assertIn("12 Fail-Closed Benchmark Gates", md_text)
            self.assertIn("100.00%", md_text)

    def test_tampered_quote_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"][0]["quote"] = data["excerpts"][0]["quote"].replace(
                "direct factual record", "fabricated synthetic record"
            )
            tampered_id = data["excerpts"][0]["id"]
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 1)
            self.assertLess(report["metrics"]["verbatim_integrity_rate"], 1.0)
            self.assertTrue(any(tampered_id in err for err in report["errors"]))
            self.assertEqual(benchmark_main(["--atlas-repo", str(fake_atlas), "--require-sibling"]), 1)

    def test_missing_source_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"][5]["source_file"] = "raw-material/portals/oyez-scotus/clean/nonexistent.txt"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 1)
            self.assertTrue(any("does not exist on disk" in err for err in report["errors"]))

    def test_path_traversal_source_path_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"][2]["source_file"] = "../../etc/passwd"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 1)
            self.assertTrue(any("path traversal rejected" in err for err in report["errors"]))

    def test_below_300_excerpts_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"] = data["excerpts"][:299]
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["total_excerpts"], 299)
            self.assertTrue(any(">= 300 excerpts" in err for err in report["errors"]))

    def test_missing_corpus_and_arena_imbalance_fails_closed(self):
        # Case A: Remove all excerpts for 1 corpus (17/18 corpora) while keeping >= 300 total
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            for ex in data["excerpts"]:
                if ex["corpus"] == "stand-up-studios-wave-3-starter":
                    ex["corpus"] = "ali-siddiq-wave-2"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report_missing = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report_missing["passed"])
            self.assertEqual(report_missing["metrics"]["corpora_covered"], 17)
            self.assertIn("stand-up-studios-wave-3-starter", report_missing["metrics"]["missing_corpora"])

        # Case B: Arena dominance (>50% share in a single arena)
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            dominant_sample = dict(data["excerpts"][0])
            # Append 200 extra courtroom_cross_exam excerpts -> 250/500 = 50%, add 210 -> 260/510 = 50.98%
            for k in range(210):
                clone = dict(dominant_sample)
                clone["id"] = f"ev-extra-{k:03d}"
                data["excerpts"].append(clone)
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report_dom = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report_dom["passed"])
            self.assertGreater(report_dom["metrics"]["max_arena_share_observed"], 0.50)
            self.assertTrue(any("exceeds max_arena_share" in err for err in report_dom["errors"]))

    def test_premature_promotion_and_epistemic_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["promoted_jobs"] = 1
            data["excerpts"][0]["epistemic_status"] = "validated"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            promo_path = fake_atlas / "analysis" / "promotion-status.json"
            promo = json.loads(promo_path.read_text(encoding="utf-8"))
            promo["summary"]["promoted_jobs"] = 1
            promo_path.write_text(json.dumps(promo), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertTrue(any("promoted_jobs == 0" in err for err in report["errors"]))
            self.assertTrue(any("non-provisional excerpts" in err for err in report["errors"]))

    def test_tampered_masterclass_quote_fails_closed(self):
        # Case A: Tampered beat quote fails verbatim disk verification
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            mc_path = fake_atlas / "analysis" / "masterclass-case-studies.json"
            mc_data = json.loads(mc_path.read_text(encoding="utf-8"))
            mc_data["masterclasses"][0]["beats"][1]["quote"] = (
                "This fabricated masterclass beat quote does not appear in the transcript."
            )
            mc_path.write_text(json.dumps(mc_data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["masterclass_verbatim_integrity"]["passed"])
            self.assertEqual(report["metrics"]["masterclass_beats_failed"], 1)
            self.assertLess(report["metrics"]["masterclass_verbatim_integrity_rate"], 1.0)
            self.assertTrue(
                any("failed verbatim verification" in err for err in report["errors"]),
                f"Expected verbatim failure error, got: {report['errors']}",
            )

        # Case B: Valid quote text but tampered char_start/char_end slice fails closed
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            mc_path = fake_atlas / "analysis" / "masterclass-case-studies.json"
            mc_data = json.loads(mc_path.read_text(encoding="utf-8"))
            mc_data["masterclasses"][0]["beats"][0]["char_start"] += 1
            mc_path.write_text(json.dumps(mc_data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["masterclass_verbatim_integrity"]["passed"])
            self.assertEqual(report["metrics"]["masterclass_beats_failed"], 1)
            self.assertTrue(
                any("!= quote" in err for err in report["errors"]),
                f"Expected char slice mismatch error, got: {report['errors']}",
            )

    def test_masterclass_portal_imbalance_fails_closed(self):
        # Case A: Portal imbalance (3 in oyez-scotus, 1 in cpd-debates)
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            mc_path = fake_atlas / "analysis" / "masterclass-case-studies.json"
            mc_data = json.loads(mc_path.read_text(encoding="utf-8"))
            for mc in mc_data["masterclasses"]:
                if mc["portal"] == "cpd-debates":
                    mc["portal"] = "oyez-scotus"
                    break
            mc_path.write_text(json.dumps(mc_data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["masterclass_verbatim_integrity"]["passed"])
            self.assertTrue(
                any("imbalanced" in err for err in report["errors"]),
                f"Expected portal imbalance error, got: {report['errors']}",
            )

        # Case B: govinfo-congress masterclass without Senate 'shrg' identifier
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            mc_path = fake_atlas / "analysis" / "masterclass-case-studies.json"
            mc_data = json.loads(mc_path.read_text(encoding="utf-8"))
            for mc in mc_data["masterclasses"]:
                if mc["portal"] == "govinfo-congress":
                    # Copy clean file to a non-shrg House hearing name
                    old_clean = fake_atlas / mc["source_file"]
                    new_rel = "raw-material/portals/govinfo-congress/clean/chrg-118hhrg99999.txt"
                    (fake_atlas / new_rel).write_text(
                        old_clean.read_text(encoding="utf-8"), encoding="utf-8"
                    )
                    mc["id"] = "chrg-118hhrg99999"
                    mc["source_file"] = new_rel
                    break
            mc_path.write_text(json.dumps(mc_data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["masterclass_verbatim_integrity"]["passed"])
            self.assertTrue(
                any("shrg" in err for err in report["errors"]),
                f"Expected Senate shrg error, got: {report['errors']}",
            )

    def test_schema_26_and_sw_v18_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["schema_version"] = "2.5"
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            (fake_atlas / "site" / "studio-data.js").write_text(
                'window.STUDIO_DATA = {"schema_version": "2.5"};\n', encoding="utf-8"
            )
            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v17";\n'
                'const PRECACHE_URLS = ["./studio.html"];\n',
                encoding="utf-8",
            )
            (fake_atlas / "site" / "teleprompter-coach.js").unlink()
            (fake_atlas / "site" / "workbook.html").unlink()
            (fake_atlas / "site" / "domains.html").unlink()
            (fake_atlas / "site" / "roleplay.html").unlink()
            (fake_atlas / "site" / "companies.html").unlink()

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["schema_26_sw_v18_lockstep"]["passed"])
            self.assertFalse(report["metrics"]["schema_26_sw_v18_lockstep"])
            self.assertFalse(report["metrics"]["workbook_html_present"])
            self.assertFalse(report["metrics"]["domains_html_present"])
            self.assertFalse(report["metrics"]["roleplay_html_present"])
            self.assertFalse(report["metrics"]["companies_html_present"])
            self.assertTrue(any("schema_version '2.6'" in err for err in report["errors"]))
            self.assertTrue(any("studio-data.js" in err for err in report["errors"]))
            self.assertTrue(any("speaking-practice-studio-v18" in err for err in report["errors"]))
            self.assertTrue(any("teleprompter-coach.js" in err for err in report["errors"]))
            self.assertTrue(any("workbook.html" in err for err in report["errors"]))
            self.assertTrue(any("domains.html" in err for err in report["errors"]))
            self.assertTrue(any("roleplay.html" in err for err in report["errors"]))
            self.assertTrue(any("companies.html" in err for err in report["errors"]))
            self.assertTrue(any("PRECACHE_URLS missing Studio module" in err for err in report["errors"]))
            self.assertTrue(any("PRECACHE_URLS missing workbook page" in err for err in report["errors"]))
            self.assertTrue(any("PRECACHE_URLS missing domains page" in err for err in report["errors"]))
            self.assertTrue(any("PRECACHE_URLS missing roleplay page" in err for err in report["errors"]))
            self.assertTrue(any("PRECACHE_URLS missing companies page" in err for err in report["errors"]))

    def test_prosody_timing_atlas_gate8_failures_fail_closed(self):
        # Case A: Missing prosody-timing-atlas.json and prosody-timing-atlas.md
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "prosody-timing-atlas.json").unlink()
            (fake_atlas / "analysis" / "prosody-timing-atlas.md").unlink()

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["prosody_timing_atlas"]["passed"])
            self.assertFalse(report["metrics"]["prosody_atlas_md_valid"])
            self.assertTrue(any("prosody-timing-atlas.json" in err for err in report["errors"]))
            self.assertTrue(any("prosody-timing-atlas.md" in err for err in report["errors"]))

        # Case B: Non-provisional prosody atlas, promoted_jobs=1, missing arena, forbidden score keys, bad md ref
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            prosody_path = fake_atlas / "analysis" / "prosody-timing-atlas.json"
            prosody = json.loads(prosody_path.read_text(encoding="utf-8"))
            prosody["epistemic_status"] = "validated"
            prosody["promoted_jobs"] = 1
            prosody["arena_target_bands"] = prosody["arena_target_bands"][:-1]
            prosody["arena_target_bands"][0]["confidence_score"] = 0.91
            prosody["arena_target_bands"][1]["charisma_score"] = 95
            prosody_path.write_text(json.dumps(prosody), encoding="utf-8")

            (fake_atlas / "analysis" / "prosody-timing-atlas.md").write_text(
                "# Prosody Atlas without required canonical reference\n",
                encoding="utf-8",
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["prosody_timing_atlas"]["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertEqual(report["metrics"]["prosody_arenas_covered"], 3)
            self.assertEqual(report["metrics"]["prosody_forbidden_score_keys_found"], 2)
            self.assertFalse(report["metrics"]["prosody_atlas_md_valid"])
            self.assertTrue(any("standup_storytelling" in err for err in report["errors"]))
            self.assertTrue(any("confidence_score" in err and "charisma_score" in err for err in report["errors"]))
            self.assertTrue(
                any("transcript-backed-concrete-speaking-approaches.md" in err for err in report["errors"])
            )

    def test_transition_atlas_gate9_failures_fail_closed(self):
        # Case A: Missing transition-escalation-atlas.json and .md
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "transition-escalation-atlas.json").unlink()
            (fake_atlas / "analysis" / "transition-escalation-atlas.md").unlink()

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["transition_escalation_atlas"]["passed"])
            self.assertFalse(report["metrics"]["transition_atlas_md_valid"])
            self.assertTrue(any("transition-escalation-atlas.json" in err for err in report["errors"]))
            self.assertTrue(any("transition-escalation-atlas.md" in err for err in report["errors"]))

        # Case B: Bad Markov row sum, tampered quote_from & quote_to, non-provisional example, promoted_jobs=1, bad md ref
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            tr_path = fake_atlas / "analysis" / "transition-escalation-atlas.json"
            tr = json.loads(tr_path.read_text(encoding="utf-8"))
            tr["epistemic_status"] = "validated"
            tr["promoted_jobs"] = 1
            tr["global_matrix"]["contrast_reframe"]["transitions"]["question_hook"]["prob"] = 0.85
            tr["verified_examples"][0]["quote_from"] = "Fabricated quote_from not in transcript."
            tr["verified_examples"][1]["quote_to"] = "Fabricated quote_to not in transcript."
            tr["verified_examples"][2]["epistemic_status"] = "validated"
            tr_path.write_text(json.dumps(tr), encoding="utf-8")

            (fake_atlas / "analysis" / "transition-escalation-atlas.md").write_text(
                "# Transition Atlas missing canonical reference\n",
                encoding="utf-8",
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["transition_escalation_atlas"]["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertEqual(report["promoted_jobs"], 1)
            self.assertEqual(report["metrics"]["transition_examples_failed"], 2)
            self.assertLess(report["metrics"]["transition_examples_integrity_rate"], 1.0)
            self.assertFalse(report["metrics"]["transition_atlas_md_valid"])
            self.assertTrue(any("Markov row 'contrast_reframe'" in err for err in report["errors"]))
            self.assertTrue(any("quote_from failed verbatim verification" in err for err in report["errors"]))
            self.assertTrue(any("quote_to failed verbatim verification" in err for err in report["errors"]))
            self.assertTrue(any("non-provisional verified_examples" in err for err in report["errors"]))
            self.assertTrue(
                any("transcript-backed-concrete-speaking-approaches.md" in err for err in report["errors"])
            )

    def test_campaign5_and_campaign6_studio_blocks_epistemic_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["prosody_timing_atlas"]["epistemic_status"] = "validated"
            studio["red_team_coach"]["promoted_jobs"] = 1
            studio["mastery_tracker"]["promoted_jobs"] = False
            studio["transition_escalation_atlas"]["epistemic_status"] = "validated"
            studio["teleprompter_coach"]["promoted_jobs"] = 1
            studio["field_workbook"]["promoted_jobs"] = False
            studio_json_text = json.dumps(studio)
            studio_path.write_text(studio_json_text, encoding="utf-8")
            (fake_atlas / "site" / "studio-data.js").write_text(
                f"window.STUDIO_DATA = {studio_json_text};\n", encoding="utf-8"
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertTrue(any("prosody_timing_atlas.epistemic_status" in err for err in report["errors"]))
            self.assertTrue(any("red_team_coach.promoted_jobs" in err for err in report["errors"]))
            self.assertTrue(any("mastery_tracker.promoted_jobs" in err for err in report["errors"]))
            self.assertTrue(any("transition_escalation_atlas.epistemic_status" in err for err in report["errors"]))
            self.assertTrue(any("teleprompter_coach.promoted_jobs" in err for err in report["errors"]))
            self.assertTrue(any("field_workbook.promoted_jobs" in err for err in report["errors"]))

    def test_war_room_or_masterclass_epistemic_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["war_room_briefs"]["epistemic_status"] = "validated"
            studio["war_room_briefs"]["promoted_jobs"] = 1
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            mc_path = fake_atlas / "analysis" / "masterclass-case-studies.json"
            mc_data = json.loads(mc_path.read_text(encoding="utf-8"))
            mc_data["promoted_jobs"] = 2
            mc_data["masterclasses"][0]["beats"][0]["epistemic_status"] = "validated"
            mc_path.write_text(json.dumps(mc_data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertEqual(report["promoted_jobs"], 2)
            self.assertTrue(
                any("war_room_briefs.epistemic_status" in err for err in report["errors"]),
                f"Expected war_room_briefs epistemic error, got: {report['errors']}",
            )
            self.assertTrue(
                any("war_room_briefs.promoted_jobs" in err for err in report["errors"]),
                f"Expected war_room_briefs promoted_jobs error, got: {report['errors']}",
            )
            self.assertTrue(
                any("non-provisional beats" in err for err in report["errors"]),
                f"Expected non-provisional beats error, got: {report['errors']}",
            )

    def test_solo_ci_skip_and_require_sibling_flag(self):
        missing_path = ROOT / "__nonexistent_sibling_atlas_repo__"
        report_skip = run_benchmark(ROOT, missing_path, require_sibling=False)
        self.assertTrue(report_skip["passed"])
        self.assertTrue(report_skip["skipped_sibling"])
        self.assertEqual(len(report_skip["gates"]), 12)
        self.assertTrue(report_skip["gates"]["masterclass_verbatim_integrity"]["skipped"])
        self.assertTrue(report_skip["gates"]["schema_26_sw_v18_lockstep"]["skipped"])
        self.assertTrue(report_skip["gates"]["prosody_timing_atlas"]["skipped"])
        self.assertTrue(report_skip["gates"]["transition_escalation_atlas"]["skipped"])
        self.assertTrue(report_skip["gates"]["everyday_domains_pack"]["skipped"])
        self.assertTrue(report_skip["gates"]["applied_domains_pack"]["skipped"])
        self.assertTrue(report_skip["gates"]["company_communication_atlas"]["skipped"])

        report_req = run_benchmark(ROOT, missing_path, require_sibling=True)
        self.assertFalse(report_req["passed"])
        self.assertTrue(report_req["skipped_sibling"])

        # CLI subprocess checks
        env = os.environ.copy()
        env["SPEAKING_ATLAS_REPO"] = str(missing_path)
        proc_skip = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "run_cross_repo_benchmark.py")],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_skip.returncode, 0, proc_skip.stderr or proc_skip.stdout)
        self.assertIn("skipped", proc_skip.stdout.lower())

        proc_req = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "run_cross_repo_benchmark.py"),
                "--require-sibling",
            ],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_req.returncode, 1)

    def test_live_cross_repo_benchmark_passes(self):
        atlas_root = default_atlas_repo(ROOT)
        index_path = atlas_root / "analysis" / "evidence-search-index.json"
        if not atlas_root.is_dir() or not index_path.is_file():
            self.skipTest(f"Sibling Repo 1 evidence index not present at {index_path}")

        report = run_benchmark(ROOT, atlas_root, require_sibling=True)
        self.assertEqual(report["errors"], [], f"Live benchmark errors: {report['errors']}")
        self.assertTrue(report["passed"])
        self.assertEqual(len(report["gates"]), 12)
        self.assertEqual(report["metrics"]["verbatim_integrity_rate"], 1.0)
        self.assertEqual(report["metrics"]["masterclasses_count"], 8)
        self.assertEqual(report["metrics"]["masterclass_verbatim_integrity_rate"], 1.0)
        self.assertTrue(report["metrics"]["workbook_html_present"])
        self.assertTrue(report["metrics"]["domains_html_present"])
        self.assertTrue(report["metrics"]["roleplay_html_present"])
        self.assertTrue(report["metrics"]["companies_html_present"])
        self.assertGreaterEqual(report["metrics"]["domains_svg_count"], 8)
        self.assertGreaterEqual(report["metrics"]["companies_svg_count"], 2)
        self.assertTrue(report["metrics"]["schema_26_sw_v18_lockstep"])
        self.assertEqual(report["metrics"]["everyday_domains_count"], 4)
        self.assertEqual(report["metrics"]["everyday_domains_links_failed"], 0)
        self.assertEqual(report["metrics"]["everyday_domains_verbatim_integrity_rate"], 1.0)
        self.assertEqual(report["metrics"]["everyday_domains_forbidden_score_keys_found"], 0)
        self.assertTrue(report["metrics"]["everyday_domains_md_valid"])
        self.assertEqual(report["metrics"]["applied_domains_count"], 4)
        self.assertEqual(report["metrics"]["applied_domains_links_verified"], 16)
        self.assertEqual(report["metrics"]["applied_domains_links_failed"], 0)
        self.assertEqual(report["metrics"]["applied_domains_verbatim_integrity_rate"], 1.0)
        self.assertEqual(report["metrics"]["applied_domains_forbidden_score_keys_found"], 0)
        self.assertTrue(report["metrics"]["applied_domains_md_valid"])
        self.assertTrue(report["metrics"]["applied_domains_roleplay_valid"])
        self.assertGreaterEqual(report["metrics"]["company_atlas_companies_count"], 10)
        self.assertGreaterEqual(report["metrics"]["company_atlas_quotes_verified"], 20)
        self.assertEqual(report["metrics"]["company_atlas_quotes_failed"], 0)
        self.assertEqual(report["metrics"]["company_atlas_verbatim_integrity_rate"], 1.0)
        self.assertEqual(report["metrics"]["company_atlas_forbidden_score_keys_found"], 0)
        self.assertTrue(report["metrics"]["company_atlas_md_valid"])
        self.assertGreaterEqual(report["metrics"]["company_atlas_svgs_count"], 2)
        self.assertEqual(report["metrics"]["prosody_timestamped_transcripts"], 505)
        self.assertEqual(report["metrics"]["prosody_arenas_covered"], 4)
        self.assertEqual(report["metrics"]["prosody_forbidden_score_keys_found"], 0)
        self.assertTrue(report["metrics"]["prosody_atlas_md_valid"])
        self.assertEqual(report["metrics"]["transition_transcripts_scanned"], 585)
        self.assertEqual(report["metrics"]["transition_corpora_covered"], 18)
        self.assertEqual(report["metrics"]["transition_arenas_covered"], 6)
        self.assertEqual(report["metrics"]["transition_examples_failed"], 0)
        self.assertEqual(report["metrics"]["transition_examples_integrity_rate"], 1.0)
        self.assertTrue(report["metrics"]["transition_atlas_md_valid"])
        self.assertEqual(report["metrics"]["corpora_covered"], 18)
        self.assertEqual(report["metrics"]["arenas_covered"], len(CANONICAL_ARENAS))
        self.assertEqual(report["metrics"]["promoted_jobs"], 0)

    def test_everyday_domains_pack_gate10_failures_fail_closed(self):
        # Case A: Missing everyday-domains-pack.{json,md}
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "everyday-domains-pack.json").unlink()
            (fake_atlas / "analysis" / "everyday-domains-pack.md").unlink()

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["everyday_domains_pack"]["passed"])
            self.assertFalse(report["metrics"]["everyday_domains_md_valid"])
            self.assertTrue(any("everyday-domains-pack.json" in err for err in report["errors"]))
            self.assertTrue(any("everyday-domains-pack.md" in err for err in report["errors"]))

        # Case B: Fabricated quote, promoted_jobs=1, forbidden confidence_score, <8 SVGs, missing canonical md ref
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            ed_path = fake_atlas / "analysis" / "everyday-domains-pack.json"
            ed = json.loads(ed_path.read_text(encoding="utf-8"))
            ed["promoted_jobs"] = 1
            ed["domains"][0]["confidence_score"] = 0.91
            ed["domains"][0]["verified_transcript_links"][0]["quote"] = "Completely fabricated quote never spoken."
            ed_path.write_text(json.dumps(ed), encoding="utf-8")

            (fake_atlas / "analysis" / "everyday-domains-pack.md").write_text(
                "# Everyday Pack missing canonical link\n", encoding="utf-8"
            )
            (fake_atlas / "site" / "domains.html").write_text(
                "<!doctype html><html><body><p>Provisional (0/18)</p><svg></svg></body></html>",
                encoding="utf-8",
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["everyday_domains_pack"]["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertEqual(report["promoted_jobs"], 1)
            self.assertEqual(report["metrics"]["everyday_domains_links_failed"], 1)
            self.assertLess(report["metrics"]["everyday_domains_verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["everyday_domains_forbidden_score_keys_found"], 1)
            self.assertFalse(report["metrics"]["everyday_domains_md_valid"])
            self.assertTrue(any("failed verbatim disk verification" in err for err in report["errors"]))
            self.assertTrue(any("confidence_score" in err for err in report["errors"]))
            self.assertTrue(any("inline <svg> illustrations" in err for err in report["errors"]))

    def test_applied_domains_pack_gate11_failures_fail_closed(self):
        # Case A: Missing applied-domains-pack.{json,md} and site/roleplay.html
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "applied-domains-pack.json").unlink()
            (fake_atlas / "analysis" / "applied-domains-pack.md").unlink()
            (fake_atlas / "site" / "roleplay.html").unlink()

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["applied_domains_pack"]["passed"])
            self.assertFalse(report["metrics"]["applied_domains_md_valid"])
            self.assertFalse(report["metrics"]["applied_domains_roleplay_valid"])
            self.assertTrue(any("applied-domains-pack.json" in err for err in report["errors"]))
            self.assertTrue(any("applied-domains-pack.md" in err for err in report["errors"]))
            self.assertTrue(any("roleplay.html" in err for err in report["errors"]))

        # Case B: Tampered quote, promoted_jobs=1, forbidden confidence_score, <8 SVGs (6 SVGs), missing canonical md ref
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            ap_path = fake_atlas / "analysis" / "applied-domains-pack.json"
            ap = json.loads(ap_path.read_text(encoding="utf-8"))
            ap["promoted_jobs"] = 1
            ap["domains"][0]["confidence_score"] = 0.89
            ap["domains"][0]["verified_transcript_links"][0]["quote"] = "Tampered applied-domain quote never spoken."
            ap_path.write_text(json.dumps(ap), encoding="utf-8")

            (fake_atlas / "analysis" / "applied-domains-pack.md").write_text(
                "# Applied Pack missing canonical link\n", encoding="utf-8"
            )
            (fake_atlas / "site" / "domains.html").write_text(
                "<!doctype html><html><body><p>Provisional (0/18)</p>"
                + "".join(f"<svg id='s{i}'></svg>" for i in range(6))
                + "</body></html>",
                encoding="utf-8",
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["applied_domains_pack"]["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertEqual(report["promoted_jobs"], 1)
            self.assertEqual(report["metrics"]["applied_domains_links_failed"], 1)
            self.assertLess(report["metrics"]["applied_domains_verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["applied_domains_forbidden_score_keys_found"], 1)
            self.assertFalse(report["metrics"]["applied_domains_md_valid"])
            self.assertTrue(any("applied-domains-pack.json" in err and "failed verbatim disk verification" in err for err in report["errors"]))
            self.assertTrue(any("applied-domains-pack.json" in err and "confidence_score" in err for err in report["errors"]))
            self.assertTrue(any("expected >= 8 inline <svg> illustrations" in err for err in report["errors"]))

    def test_company_communication_atlas_gate12_failures_fail_closed(self):
        # Case A: Missing company-communication-atlas.{json,md} and site/companies.html
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "company-communication-atlas.json").unlink()
            (fake_atlas / "analysis" / "company-communication-atlas.md").unlink()
            (fake_atlas / "site" / "companies.html").unlink()

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["company_communication_atlas"]["passed"])
            self.assertFalse(report["metrics"]["company_atlas_md_valid"])
            self.assertEqual(report["metrics"]["company_atlas_svgs_count"], 0)
            self.assertTrue(any("company-communication-atlas.json" in err for err in report["errors"]))
            self.assertTrue(any("company-communication-atlas.md" in err for err in report["errors"]))
            self.assertTrue(any("companies.html" in err for err in report["errors"]))

        # Case B: Tampered quote, promoted_jobs=1, forbidden charisma_score, <2 SVGs on companies.html, missing canonical md ref
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            co_path = fake_atlas / "analysis" / "company-communication-atlas.json"
            co = json.loads(co_path.read_text(encoding="utf-8"))
            co["promoted_jobs"] = 1
            co["companies"][0]["charisma_score"] = 0.94
            co["companies"][0]["verified_excerpts"][0]["quote"] = "Fabricated executive filing quote never written."
            co_path.write_text(json.dumps(co), encoding="utf-8")

            (fake_atlas / "analysis" / "company-communication-atlas.md").write_text(
                "# Company Atlas missing canonical link\n", encoding="utf-8"
            )
            (fake_atlas / "site" / "companies.html").write_text(
                "<!doctype html><html><body><p>Provisional (0/18)</p><svg id='only-one'></svg></body></html>",
                encoding="utf-8",
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["company_communication_atlas"]["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertEqual(report["promoted_jobs"], 1)
            self.assertEqual(report["metrics"]["company_atlas_quotes_failed"], 1)
            self.assertLess(report["metrics"]["company_atlas_verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["company_atlas_forbidden_score_keys_found"], 1)
            self.assertFalse(report["metrics"]["company_atlas_md_valid"])
            self.assertEqual(report["metrics"]["company_atlas_svgs_count"], 1)
            self.assertTrue(any("company-communication-atlas.json" in err and "exact-literal verbatim" in err for err in report["errors"]))
            self.assertTrue(any("company-communication-atlas.json" in err and "charisma_score" in err for err in report["errors"]))
            self.assertTrue(any("site/companies.html expected >= 2 inline <svg> illustrations" in err for err in report["errors"]))

        # Case C: <10 companies fails closed
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
            co_path = fake_atlas / "analysis" / "company-communication-atlas.json"
            co = json.loads(co_path.read_text(encoding="utf-8"))
            co["companies"] = co["companies"][:5]
            co_path.write_text(json.dumps(co), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["company_communication_atlas"]["passed"])
            self.assertTrue(any("expected >= 10 companies" in err for err in report["errors"]))

    def test_studio_data_forbidden_acoustic_score_keys_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["prosody_timing_atlas"]["confidence_score"] = 0.92
            studio["teleprompter_coach"]["charisma_score"] = 95.0
            studio_json_text = json.dumps(studio)
            studio_path.write_text(studio_json_text, encoding="utf-8")
            (fake_atlas / "site" / "studio-data.js").write_text(
                f"window.STUDIO_DATA = {studio_json_text};\n", encoding="utf-8"
            )

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["cross_repo_contracts"]["passed"])
            self.assertFalse(report["gates"]["prosody_timing_atlas"]["passed"])
            self.assertEqual(report["metrics"]["prosody_forbidden_score_keys_found"], 2)
            self.assertTrue(
                any(
                    "studio-data.json contains forbidden pseudo-acoustic score keys" in err
                    and "confidence_score" in err
                    and "charisma_score" in err
                    for err in report["errors"]
                ),
                f"Expected studio-data.json forbidden acoustic keys error, got: {report['errors']}",
            )

    def test_boolean_false_promoted_jobs_and_promotion_ready_count_fail_closed(self):
        # Case A: speaker-archetypes.json, studio-data.json, promotion-status.json with promoted_jobs=False
        for label, rel_path, mutator in (
            (
                "studio_data",
                Path("site") / "studio-data.json",
                lambda d: d["counts"].__setitem__("promoted_jobs", False),
            ),
            (
                "promotion_status",
                Path("analysis") / "promotion-status.json",
                lambda d: d["summary"].__setitem__("promoted_jobs", False),
            ),
            (
                "speaker_archetypes",
                Path("analysis") / "speaker-archetypes.json",
                lambda d: d.__setitem__("promoted_jobs", False),
            ),
        ):
            with self.subTest(target=label):
                with tempfile.TemporaryDirectory() as tmp:
                    fake_atlas = Path(tmp) / "atlas"
                    _build_valid_benchmark_atlas(fake_atlas, self.job_ids)
                    target_path = fake_atlas / rel_path
                    data = json.loads(target_path.read_text(encoding="utf-8"))
                    mutator(data)
                    target_path.write_text(json.dumps(data), encoding="utf-8")

                    report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
                    self.assertFalse(report["passed"], f"Expected failure for {label}=False")
                    self.assertFalse(report["gates"]["cross_repo_contracts"]["passed"])
                    self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])

        # Case B: Repo 2 communication-job-promotion-readiness.json with promotion_ready_count=False
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo2 = Path(tmp) / "repo2"
            (fake_repo2 / "research").mkdir(parents=True, exist_ok=True)
            for fname in (
                "shared-lesson-cards.json",
                "communication-job-mobile-lessons.json",
            ):
                (fake_repo2 / "research" / fname).write_text(
                    (ROOT / "research" / fname).read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
            readiness = json.loads(
                (ROOT / "research" / "communication-job-promotion-readiness.json").read_text(
                    encoding="utf-8"
                )
            )
            readiness["promotion_ready_count"] = False
            (fake_repo2 / "research" / "communication-job-promotion-readiness.json").write_text(
                json.dumps(readiness), encoding="utf-8"
            )

            report = run_benchmark(fake_repo2, Path(tmp) / "nonexistent", require_sibling=False)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["repo2_self_contained"]["passed"])
            self.assertTrue(
                any("promotion_ready_count == 0" in err for err in report["errors"]),
                f"Expected promotion_ready_count bool error, got: {report['errors']}",
            )


if __name__ == "__main__":
    unittest.main()
