#!/usr/bin/env python3
"""Fail-closed Cross-Repo Benchmark & Validation Readiness gate for Campaign 10 (Track 4B).

Verifies 12 fail-closed gates:
1. Repo 2 self-contained invariants (18 provisional canonical jobs, 0/18 promoted, mobile lessons).
2. Cross-repo contract alignment against sibling speaking-humor-and-communication-concepts-research.
3. 100% verbatim quote integrity of all 300+ excerpts in analysis/evidence-search-index.json against disk transcripts.
4. 18-corpus & 6-arena balance plus Repo 1 585-transcript disk inventory (480 YouTube + 105 primary portals).
5. Strict 0/18 provisional epistemic guardrail across both repositories (jobs, excerpts, masterclasses, war-room briefs, prosody atlas, red-team coach, mastery tracker, transition atlas, teleprompter coach, field workbook, everyday domains pack, applied domains pack, company communication atlas).
6. 100% verbatim integrity and exact 4-portal balance (2 each, Senate shrg check) on all 8 primary-source masterclasses.
7. Schema 2.6 + Service Worker v18 lockstep across studio-data.json, studio-data.js, sw.js (including precache), Studio modules (red-team-coach.js, mastery-tracker.js, teleprompter-coach.js), site/workbook.html, site/domains.html (>=8 SVGs), site/roleplay.html, and site/companies.html (>=2 SVGs).
8. Prosody & Turn-Timing Atlas integrity (analysis/prosody-timing-atlas.{json,md}: provisional, 0/18 promoted, 25 Oyez + 480 YouTube = 505 timestamped, 4 timestamped canonical arenas with numeric bands, explicit untimed_portals, zero forbidden fake score keys).
9. Cross-Arena Move-Transition & Escalation Atlas integrity (analysis/transition-escalation-atlas.{json,md}: provisional, 0/18 promoted, 585 transcripts / 18 corpora / 6 arenas, valid Markov row probabilities summing to 1.0, 100% disk-verified quote_from and quote_to verbatim examples).
10. Everyday High-Stakes Domains Pack integrity (analysis/everyday-domains-pack.{json,md} & site/domains.html: provisional, 0/18 promoted, 4 domains, 100% disk-verified verbatim transcript quotes, zero forbidden fake acoustic score keys, >=8 inline SVGs on site/domains.html).
11. Applied High-Stakes Domains Pack & Partner Roleplay integrity (analysis/applied-domains-pack.{json,md}, site/domains.html, & site/roleplay.html: provisional, 0/18 promoted, 4 domains, 5-layer deep_why_chain, 4 techniques, 4 playbook_4_beats, drill_90s, 16/16 disk-verified verbatim transcript quotes, zero forbidden fake acoustic score keys, >=8 inline SVGs on site/domains.html, roleplay.html present & provisional).
12. Company & Executive Communication Atlas integrity (analysis/company-communication-atlas.{json,md} & site/companies.html: provisional, 0/18 promoted, >=10 companies, non-empty cross_company_trends & themes/subthemes, 100% exact-literal disk-verified verbatim excerpts with source_url & filing_date, zero forbidden fake acoustic score keys, >=2 inline SVGs on site/companies.html).

Read-only by default (CI-safe under `git diff --exit-code`). Pass `--write-report` to write
`research/cross-repo-benchmark.json` and `writeups/cross-repo-benchmark.md`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.validate_cross_repo_contracts import (  # noqa: E402
    CAMPAIGN6_STUDIO_BLOCKS,
    CAMPAIGN8_STUDIO_BLOCKS,
    CAMPAIGN9_STUDIO_BLOCKS,
    CAMPAIGN10_STUDIO_BLOCKS,
    EXPECTED_APPLIED_DOMAINS,
    EXPECTED_EVERYDAY_DOMAINS,
    EXPECTED_MIN_COMPANIES,
    EXPECTED_MIN_COMPANIES_SVGS,
    EXPECTED_MIN_COMPANY_QUOTES_PER_COMPANY,
    EXPECTED_MIN_DOMAINS_SVGS,
    EXPECTED_MIN_OYEZ_TRANSCRIPTS,
    EXPECTED_MIN_TIMESTAMPED_TRANSCRIPTS,
    EXPECTED_MIN_YOUTUBE_TRANSCRIPTS,
    EXPECTED_STUDIO_SCHEMA_VERSION,
    EXPECTED_SW_CACHE_NAME,
    EXPECTED_TRANSITION_ATLAS_ARENAS,
    EXPECTED_TRANSITION_ATLAS_CORPORA,
    EXPECTED_TRANSITION_ATLAS_TRANSCRIPTS,
    MARKOV_ROW_SUM_TOLERANCE,
    REQUIRED_COMPANIES_PAGE,
    REQUIRED_DOMAINS_PAGE,
    REQUIRED_ROLEPLAY_PAGE,
    REQUIRED_STUDIO_MODULES,
    REQUIRED_TIMESTAMPED_ARENAS,
    REQUIRED_WORKBOOK_PAGE,
    SW_CACHE_NAME_RE,
    default_atlas_repo,
    extract_sw_precache_urls,
    find_forbidden_acoustic_keys,
    validate_repo2,
    validate_sibling_atlas,
)

CANONICAL_YOUTUBE_CORPORA: tuple[str, ...] = (
    "alexander-lyon-wave-1",
    "ali-siddiq-wave-2",
    "andrew-tarvin-wave-1",
    "chad-littlefield-wave-1",
    "charisma-on-command-wave-1",
    "dry-bar-comedy-wave-2-starter",
    "jefferson-fisher-wave-1",
    "matthew-dicks-wave-1",
    "stand-up-studios-wave-3-starter",
    "ted-wave-2-starter",
    "think-fast-talk-smart-wave-1",
    "toastmasters-wave-1",
    "ultraspeaking-wave-1",
    "vinh-giang-wave-1",
)

CANONICAL_PORTAL_CORPORA: tuple[str, ...] = (
    "oyez-scotus",
    "govinfo-congress",
    "millercenter-speeches",
    "cpd-debates",
)

EXPECTED_UNTIMED_PORTALS: tuple[str, ...] = (
    "govinfo-congress",
    "cpd-debates",
    "millercenter-speeches",
)

CANONICAL_CORPORA: tuple[str, ...] = CANONICAL_PORTAL_CORPORA + CANONICAL_YOUTUBE_CORPORA

CANONICAL_ARENAS: tuple[str, ...] = (
    "courtroom_cross_exam",
    "congressional_hearing",
    "formal_debate",
    "motivational_keynote",
    "executive_qa",
    "standup_storytelling",
)

EXPECTED_YOUTUBE_TRANSCRIPTS = 480
EXPECTED_PORTAL_TRANSCRIPTS = 105
EXPECTED_TOTAL_TRANSCRIPTS = EXPECTED_YOUTUBE_TRANSCRIPTS + EXPECTED_PORTAL_TRANSCRIPTS
EXPECTED_MASTERCLASSES = 8
EXPECTED_MASTERCLASSES_PER_PORTAL = 2
EXPECTED_MIN_MASTERCLASS_BEATS = 3
STUDIO_JS_SCHEMA_RE = re.compile(
    rf'"schema_version"\s*:\s*"{re.escape(EXPECTED_STUDIO_SCHEMA_VERSION)}"'
)

DEFAULT_JSON_OUT = ROOT / "research" / "cross-repo-benchmark.json"
DEFAULT_MD_OUT = ROOT / "writeups" / "cross-repo-benchmark.md"

CLAIM_BOUNDARY = (
    "Provisional 12-gate cross-repo benchmark verifying 100% verbatim quote integrity across evidence excerpts, "
    "8 primary-source masterclasses, cross-arena move-transition examples (585 transcripts, 18 corpora, "
    "6 arenas, valid Markov matrices), the 4-domain everyday high-stakes pack (analysis/everyday-domains-pack.json), "
    "the 4-domain applied high-stakes pack (analysis/applied-domains-pack.json, site/domains.html with 8 inline SVGs, "
    "and site/roleplay.html), and the Company & Executive Communication Atlas (analysis/company-communication-atlas.json "
    "with >=10 provisional companies & 100% exact-literal disk-verified quotes, site/companies.html with >=2 inline SVGs), "
    "18-corpus / 6-arena balance, schema 2.6 / SW v18 + Studio modules "
    "(red-team-coach.js, mastery-tracker.js, teleprompter-coach.js) + offline workbook.html + domains.html + roleplay.html + companies.html lockstep, "
    "prosody-timing-atlas.json (505 timestamped transcripts, 4 provisional arenas, zero fake confidence/charisma "
    "scores), and 0/18 promoted communication jobs across best-speech-analysis and "
    "speaking-humor-and-communication-concepts-research. Descriptive readiness gate only until human "
    "reviewer, learner pilot, and blinded listener outcome gates close."
)


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("&nbsp;", " ")).strip()


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _resolve_safe_path(atlas_root: Path, rel_path: Any) -> tuple[Path | None, str | None]:
    """Resolve a relative path strictly inside atlas_root; reject absolute paths and traversal."""
    if not isinstance(rel_path, str) or not rel_path.strip():
        return None, "missing or empty source path"
    raw_path = Path(rel_path)
    if raw_path.is_absolute():
        return None, f"absolute source path rejected: {rel_path!r}"
    resolved_root = atlas_root.resolve()
    resolved_target = (resolved_root / raw_path).resolve()
    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        return None, f"path traversal rejected (escapes atlas root): {rel_path!r}"
    return resolved_target, None


def verify_verbatim_quote(
    quote: str,
    disk_path: Path,
    cache: dict[Path, str],
    *,
    verification_mode: str | None = None,
    raw_cache: dict[Path, str] | None = None,
) -> bool:
    """Verify that quote appears verbatim in disk_path (.txt or .json turns/cues)."""
    if not isinstance(quote, str) or not quote.strip():
        return False
    if not disk_path.is_file():
        return False

    suffix = disk_path.suffix.lower()
    if suffix == ".json":
        if disk_path not in cache:
            data = _load_json(disk_path)
            if isinstance(data, list):
                joined = " ".join(
                    str(item.get("text", ""))
                    for item in data
                    if isinstance(item, dict) and item.get("text") is not None
                )
            elif isinstance(data, dict) and isinstance(data.get("turns"), list):
                joined = " ".join(
                    str(item.get("text", ""))
                    for item in data["turns"]
                    if isinstance(item, dict) and item.get("text") is not None
                )
            else:
                return False
            cache[disk_path] = _normalize_ws(joined)
        return _normalize_ws(quote) in cache[disk_path]

    # Plain-text transcript (.txt)
    if raw_cache is not None and disk_path in raw_cache:
        raw_text = raw_cache[disk_path]
    else:
        raw_text = disk_path.read_text(encoding="utf-8")
        if raw_cache is not None:
            raw_cache[disk_path] = raw_text

    if verification_mode == "exact_literal":
        return quote in raw_text

    if disk_path not in cache:
        cache[disk_path] = _normalize_ws(raw_text)
    return _normalize_ws(quote) in cache[disk_path]


def _validate_repo2_gate(repo2_root: Path) -> tuple[list[str], set[str]]:
    """Gate 1: Repo 2 self-contained invariants including mobile lessons claim boundaries."""
    errors, repo2_job_ids = validate_repo2(repo2_root)
    mobile_path = repo2_root / "research" / "communication-job-mobile-lessons.json"
    if not mobile_path.is_file():
        errors.append(f"missing Repo 2 mobile lessons payload: {mobile_path}")
    else:
        mobile = _load_json(mobile_path)
        if mobile.get("status") != "mobile_payload_provisional_not_validated":
            errors.append(
                "communication-job-mobile-lessons.json expected status == "
                f"'mobile_payload_provisional_not_validated', found {mobile.get('status')!r}"
            )
        lessons = mobile.get("lessons", [])
        mobile_ids = {
            lesson.get("canonical_job")
            for lesson in lessons
            if isinstance(lesson, dict) and lesson.get("canonical_job")
        }
        if len(lessons) != 18 or len(mobile_ids) != 18:
            errors.append(
                "communication-job-mobile-lessons.json expected 18 unique canonical_job IDs, "
                f"found {len(mobile_ids)} across {len(lessons)} lessons"
            )
        if repo2_job_ids and mobile_ids and mobile_ids != repo2_job_ids:
            errors.append(
                "canonical_job IDs mismatch between shared-lesson-cards.json and "
                "communication-job-mobile-lessons.json"
            )
        bad_status = [
            lesson.get("canonical_job")
            for lesson in lessons
            if isinstance(lesson, dict) and lesson.get("status") != "provisional_not_validated"
        ]
        if bad_status:
            errors.append(
                "communication-job-mobile-lessons.json must keep all 18 lessons at "
                f"status == 'provisional_not_validated'; found: {bad_status}"
            )
        bad_claim_level = [
            lesson.get("canonical_job")
            for lesson in lessons
            if isinstance(lesson, dict) and lesson.get("claim_level") != "practice_hypothesis"
        ]
        if bad_claim_level:
            errors.append(
                "communication-job-mobile-lessons.json must keep all 18 lessons at "
                f"claim_level == 'practice_hypothesis'; found: {bad_claim_level}"
            )
    return errors, repo2_job_ids


def _inspect_disk_inventory(atlas_root: Path) -> dict[str, Any]:
    """Count Repo 1 transcripts on disk across all 14 YouTube corpora and 4 primary portals."""
    youtube_counts: dict[str, int] = {}
    for corpus in CANONICAL_YOUTUBE_CORPORA:
        clean_dir = atlas_root / "raw-material" / "youtube" / "transcripts" / corpus / "clean"
        youtube_counts[corpus] = len(list(clean_dir.glob("*.txt"))) if clean_dir.is_dir() else 0

    portal_counts: dict[str, int] = {}
    for portal in CANONICAL_PORTAL_CORPORA:
        turns_dir = atlas_root / "raw-material" / "portals" / portal / "turns"
        portal_counts[portal] = len(list(turns_dir.glob("*.json"))) if turns_dir.is_dir() else 0

    youtube_total = sum(youtube_counts.values())
    portal_total = sum(portal_counts.values())
    return {
        "youtube_corpora_expected": len(CANONICAL_YOUTUBE_CORPORA),
        "youtube_corpora_present": sum(1 for c in youtube_counts.values() if c > 0),
        "youtube_transcripts": youtube_total,
        "youtube_transcripts_expected": EXPECTED_YOUTUBE_TRANSCRIPTS,
        "portal_corpora_expected": len(CANONICAL_PORTAL_CORPORA),
        "portal_corpora_present": sum(1 for c in portal_counts.values() if c > 0),
        "portal_transcripts": portal_total,
        "portal_transcripts_expected": EXPECTED_PORTAL_TRANSCRIPTS,
        "total_transcripts": youtube_total + portal_total,
        "total_transcripts_expected": EXPECTED_TOTAL_TRANSCRIPTS,
        "by_youtube_corpus": youtube_counts,
        "by_portal_corpus": portal_counts,
    }


def _validate_masterclasses_gate(
    resolved_atlas: Path,
    norm_cache: dict[Path, str],
    raw_cache: dict[Path, str],
) -> tuple[list[str], list[str], int, dict[str, Any]]:
    """Gate 6: Verify 8 primary-source masterclasses (2 per portal, Senate shrg check, 100% verbatim beats)."""
    gate6_errors: list[str] = []
    epistemic_errors: list[str] = []
    max_promoted = 0

    mc_path = resolved_atlas / "analysis" / "masterclass-case-studies.json"
    portal_counts: Counter[str] = Counter()
    beats_total = 0
    beats_verified = 0
    beats_failed = 0
    masterclasses_count = 0
    resolved_root = resolved_atlas.resolve()

    if not mc_path.is_file():
        gate6_errors.append(f"missing Repo 1 masterclass-case-studies.json: {mc_path}")
        return (
            gate6_errors,
            epistemic_errors,
            max_promoted,
            {
                "masterclasses_count": 0,
                "masterclasses_by_portal": {p: 0 for p in CANONICAL_PORTAL_CORPORA},
                "masterclass_beats_total": 0,
                "masterclass_beats_verified": 0,
                "masterclass_beats_failed": 0,
                "masterclass_verbatim_integrity_rate": 0.0,
            },
        )

    raw_mc = _load_json(mc_path)
    if not isinstance(raw_mc, dict):
        gate6_errors.append("masterclass-case-studies.json top-level JSON must be an object")
        return (
            gate6_errors,
            epistemic_errors,
            max_promoted,
            {
                "masterclasses_count": 0,
                "masterclasses_by_portal": {p: 0 for p in CANONICAL_PORTAL_CORPORA},
                "masterclass_beats_total": 0,
                "masterclass_beats_verified": 0,
                "masterclass_beats_failed": 0,
                "masterclass_verbatim_integrity_rate": 0.0,
            },
        )

    if raw_mc.get("epistemic_status") != "provisional":
        epistemic_errors.append(
            "masterclass-case-studies.json expected epistemic_status == 'provisional', "
            f"found {raw_mc.get('epistemic_status')!r}"
        )
    mc_promoted = raw_mc.get("promoted_jobs")
    if isinstance(mc_promoted, bool) or mc_promoted != 0:
        epistemic_errors.append(
            f"masterclass-case-studies.json expected promoted_jobs == 0, found {mc_promoted!r}"
        )
        if isinstance(mc_promoted, int) and not isinstance(mc_promoted, bool):
            max_promoted = max(max_promoted, mc_promoted)

    mc_list = raw_mc.get("masterclasses")
    if mc_list is None:
        mc_list = raw_mc.get("case_studies")
    if not isinstance(mc_list, list):
        gate6_errors.append("masterclass-case-studies.json 'masterclasses' must be a list")
        mc_list = []

    masterclasses_count = len(mc_list)
    if masterclasses_count != EXPECTED_MASTERCLASSES:
        gate6_errors.append(
            f"masterclass-case-studies.json expected {EXPECTED_MASTERCLASSES} masterclasses, "
            f"found {masterclasses_count}"
        )

    seen_mc_ids: set[str] = set()
    non_provisional_mcs: list[str] = []
    non_provisional_beats: list[str] = []
    json_turns_cache: dict[Path, list[dict[str, Any]]] = {}

    for idx, mc in enumerate(mc_list):
        if not isinstance(mc, dict):
            gate6_errors.append(f"masterclass[{idx}] is not a JSON object")
            continue

        mc_id = mc.get("id") or mc.get("case_study_id") or mc.get("masterclass_id")
        if not isinstance(mc_id, str) or not mc_id.strip():
            mc_label = f"masterclass[{idx}]"
            gate6_errors.append(f"{mc_label}: missing or empty masterclass id")
        else:
            mc_label = mc_id
            if mc_id in seen_mc_ids:
                gate6_errors.append(f"{mc_label}: duplicate masterclass id")
            seen_mc_ids.add(mc_id)

        mc_status = (
            mc.get("epistemic_status")
            if mc.get("epistemic_status") is not None
            else mc.get("status")
        )
        if mc_status != "provisional":
            non_provisional_mcs.append(f"{mc_label}={mc_status!r}")

        portal = mc.get("portal") or mc.get("corpus") or mc.get("corpus_id")
        if isinstance(portal, str) and portal.strip():
            portal_counts[portal] += 1
        else:
            gate6_errors.append(f"{mc_label}: missing or empty portal identifier")

        mc_source_rel = (
            mc.get("source_file") if mc.get("source_file") is not None else mc.get("source_path")
        )
        mc_disk_path, mc_path_err = _resolve_safe_path(resolved_atlas, mc_source_rel)
        if mc_path_err is not None or mc_disk_path is None:
            gate6_errors.append(f"{mc_label} ({mc_source_rel!r}): {mc_path_err}")
            mc_disk_path = None
        else:
            rel_posix = mc_disk_path.relative_to(resolved_root).as_posix()
            if not rel_posix.startswith("raw-material/portals/"):
                gate6_errors.append(
                    f"{mc_label} ({mc_source_rel}): source_file must resolve under raw-material/portals/"
                )
                mc_disk_path = None
            elif not mc_disk_path.is_file():
                gate6_errors.append(
                    f"{mc_label} ({mc_source_rel}): masterclass source transcript does not exist on disk"
                )
                mc_disk_path = None

        if portal == "govinfo-congress":
            shrg_probe = f"{mc_label} {mc_source_rel or ''} {mc.get('transcript_id') or ''}".lower()
            if "shrg" not in shrg_probe:
                gate6_errors.append(
                    f"{mc_label}: govinfo-congress masterclass must reference a Senate hearing ('shrg')"
                )

        beats = mc.get("beats")
        if beats is None:
            beats = mc.get("turns") if mc.get("turns") is not None else mc.get("exchanges")
        if not isinstance(beats, list) or len(beats) < EXPECTED_MIN_MASTERCLASS_BEATS:
            found_beats = len(beats) if isinstance(beats, list) else 0
            gate6_errors.append(
                f"{mc_label}: expected >= {EXPECTED_MIN_MASTERCLASS_BEATS} multi-turn beats, "
                f"found {found_beats}"
            )
            if not isinstance(beats, list):
                continue

        for b_idx, beat in enumerate(beats):
            beats_total += 1
            if not isinstance(beat, dict):
                beats_failed += 1
                gate6_errors.append(f"{mc_label}.beat[{b_idx}]: beat is not a JSON object")
                continue

            beat_id = beat.get("beat_id") or f"beat[{b_idx}]"
            beat_label = f"{mc_label}.{beat_id}"

            beat_status = (
                beat.get("epistemic_status")
                if beat.get("epistemic_status") is not None
                else beat.get("status")
            )
            if beat_status != "provisional":
                non_provisional_beats.append(f"{beat_label}={beat_status!r}")

            beat_source_rel = (
                beat.get("source_file")
                if beat.get("source_file") is not None
                else beat.get("source_path")
            )
            if beat_source_rel is not None:
                beat_disk_path, beat_path_err = _resolve_safe_path(resolved_atlas, beat_source_rel)
                if beat_path_err is not None or beat_disk_path is None:
                    beats_failed += 1
                    gate6_errors.append(f"{beat_label} ({beat_source_rel!r}): {beat_path_err}")
                    continue
                if not beat_disk_path.relative_to(resolved_root).as_posix().startswith(
                    "raw-material/portals/"
                ):
                    beats_failed += 1
                    gate6_errors.append(
                        f"{beat_label} ({beat_source_rel}): source_file must resolve under raw-material/portals/"
                    )
                    continue
                if not beat_disk_path.is_file():
                    beats_failed += 1
                    gate6_errors.append(
                        f"{beat_label} ({beat_source_rel}): beat source transcript does not exist on disk"
                    )
                    continue
            else:
                beat_disk_path = mc_disk_path
                beat_source_rel = mc_source_rel
                if beat_disk_path is None:
                    beats_failed += 1
                    gate6_errors.append(f"{beat_label}: missing valid masterclass source file on disk")
                    continue

            quote = beat.get("quote")
            if quote is None:
                quote = beat.get("text") if beat.get("text") is not None else beat.get("excerpt")
            if not isinstance(quote, str) or not quote.strip():
                beats_failed += 1
                gate6_errors.append(f"{beat_label}: missing or empty beat quote")
                continue

            vmode = beat.get("verification_mode")
            matched = verify_verbatim_quote(
                quote,
                beat_disk_path,
                norm_cache,
                verification_mode=vmode if isinstance(vmode, str) else None,
                raw_cache=raw_cache,
            )
            if not matched:
                beats_failed += 1
                gate6_errors.append(
                    f"{beat_label} ({beat_source_rel}): beat quote failed verbatim verification on disk"
                )
                continue

            # If char_start/char_end offsets are provided, verify exact character slice match
            char_start = beat.get("char_start")
            char_end = beat.get("char_end")
            if char_start is not None or char_end is not None:
                if (
                    isinstance(char_start, bool)
                    or isinstance(char_end, bool)
                    or not isinstance(char_start, int)
                    or not isinstance(char_end, int)
                    or char_start < 0
                    or char_end <= char_start
                ):
                    beats_failed += 1
                    gate6_errors.append(
                        f"{beat_label}: invalid char_start/char_end offsets ({char_start!r}, {char_end!r})"
                    )
                    continue

                if beat_disk_path not in raw_cache:
                    raw_cache[beat_disk_path] = beat_disk_path.read_text(encoding="utf-8")
                raw_text = raw_cache[beat_disk_path]

                slice_ok = char_end <= len(raw_text) and raw_text[char_start:char_end] == quote
                if not slice_ok and beat_disk_path.suffix.lower() == ".json":
                    if beat_disk_path not in json_turns_cache:
                        parsed = _load_json(beat_disk_path)
                        if isinstance(parsed, list):
                            json_turns_cache[beat_disk_path] = parsed
                        elif isinstance(parsed, dict) and isinstance(parsed.get("turns"), list):
                            json_turns_cache[beat_disk_path] = parsed["turns"]
                        else:
                            json_turns_cache[beat_disk_path] = []
                    turn_idx = beat.get("turn_index")
                    turns_list = json_turns_cache[beat_disk_path]
                    if (
                        isinstance(turn_idx, int)
                        and not isinstance(turn_idx, bool)
                        and 0 <= turn_idx < len(turns_list)
                        and isinstance(turns_list[turn_idx], dict)
                    ):
                        turn_text = str(turns_list[turn_idx].get("text", ""))
                        slice_ok = char_end <= len(turn_text) and turn_text[char_start:char_end] == quote

                if not slice_ok:
                    beats_failed += 1
                    gate6_errors.append(
                        f"{beat_label} ({beat_source_rel}): raw_text[{char_start}:{char_end}] != quote"
                    )
                    continue

            beats_verified += 1

    if non_provisional_mcs:
        epistemic_errors.append(
            "masterclass-case-studies.json has non-provisional masterclasses: "
            f"{non_provisional_mcs}"
        )
    if non_provisional_beats:
        epistemic_errors.append(
            f"masterclass-case-studies.json has {len(non_provisional_beats)} non-provisional beats "
            f"(sample: {non_provisional_beats[:10]})"
        )

    unknown_portals = sorted(p for p in portal_counts if p not in CANONICAL_PORTAL_CORPORA)
    if unknown_portals:
        gate6_errors.append(
            f"masterclass-case-studies.json has unknown portal IDs: {unknown_portals}"
        )
    imbalanced_portals = [
        f"{p}={portal_counts.get(p, 0)}"
        for p in CANONICAL_PORTAL_CORPORA
        if portal_counts.get(p, 0) != EXPECTED_MASTERCLASSES_PER_PORTAL
    ]
    if imbalanced_portals:
        gate6_errors.append(
            f"masterclass-case-studies.json expected {EXPECTED_MASTERCLASSES_PER_PORTAL} masterclasses "
            f"per canonical portal; imbalanced: {imbalanced_portals}"
        )

    mc_rate = (beats_verified / beats_total) if beats_total > 0 else 0.0
    if beats_total == 0 or beats_failed > 0 or mc_rate != 1.0:
        gate6_errors.append(
            f"masterclass_verbatim_integrity_rate must be 1.0 (100%); observed "
            f"{beats_verified}/{beats_total} ({mc_rate:.4f}), failed={beats_failed}"
        )

    return (
        gate6_errors,
        epistemic_errors,
        max_promoted,
        {
            "masterclasses_count": masterclasses_count,
            "masterclasses_by_portal": {p: portal_counts.get(p, 0) for p in CANONICAL_PORTAL_CORPORA},
            "masterclass_beats_total": beats_total,
            "masterclass_beats_verified": beats_verified,
            "masterclass_beats_failed": beats_failed,
            "masterclass_verbatim_integrity_rate": round(mc_rate, 6),
        },
    )


def _validate_schema_and_sw_lockstep(resolved_atlas: Path) -> tuple[list[str], dict[str, Any]]:
    """Gate 7: Verify Studio schema 2.6, SW v18 (+ precache), Studio modules, workbook.html, domains.html (>=8 SVGs), roleplay.html, and companies.html (>=2 SVGs) lockstep."""
    gate7_errors: list[str] = []
    studio_schema_version: Any = None
    sw_cache_name: str | None = None
    studio_modules_present: list[str] = []
    workbook_html_present = False
    domains_html_present = False
    roleplay_html_present = False
    companies_html_present = False
    domains_svg_count = 0
    companies_svg_count = 0

    studio_json_path = resolved_atlas / "site" / "studio-data.json"
    if not studio_json_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/studio-data.json: {studio_json_path}")
    else:
        studio_data = _load_json(studio_json_path)
        studio_schema_version = studio_data.get("schema_version")
        if studio_schema_version != EXPECTED_STUDIO_SCHEMA_VERSION:
            gate7_errors.append(
                f"site/studio-data.json expected schema_version '{EXPECTED_STUDIO_SCHEMA_VERSION}', "
                f"found {studio_schema_version!r}"
            )
        if not isinstance(studio_data.get("everyday_domains_pack"), dict):
            gate7_errors.append("site/studio-data.json missing 'everyday_domains_pack' object")
        if not isinstance(studio_data.get("applied_domains_pack"), dict):
            gate7_errors.append("site/studio-data.json missing 'applied_domains_pack' object")
        if not isinstance(studio_data.get("company_communication_atlas"), dict):
            gate7_errors.append("site/studio-data.json missing 'company_communication_atlas' object")

    studio_js_path = resolved_atlas / "site" / "studio-data.js"
    if not studio_js_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/studio-data.js: {studio_js_path}")
    else:
        studio_js_text = studio_js_path.read_text(encoding="utf-8")
        if not STUDIO_JS_SCHEMA_RE.search(studio_js_text):
            gate7_errors.append(
                f"site/studio-data.js missing '\"schema_version\": \"{EXPECTED_STUDIO_SCHEMA_VERSION}\"'"
            )

    studio_html_path = resolved_atlas / "site" / "studio.html"
    studio_html_text = studio_html_path.read_text(encoding="utf-8") if studio_html_path.is_file() else None
    index_html_path = resolved_atlas / "site" / "index.html"
    index_html_text = index_html_path.read_text(encoding="utf-8") if index_html_path.is_file() else None

    for module_name in REQUIRED_STUDIO_MODULES:
        module_path = resolved_atlas / "site" / module_name
        if module_path.is_file():
            studio_modules_present.append(module_name)
        else:
            gate7_errors.append(f"missing Repo 1 Studio module on disk: {module_path}")
        if studio_html_text is not None and module_name not in studio_html_text:
            gate7_errors.append(f"site/studio.html missing reference to Studio module '{module_name}'")

    workbook_path = resolved_atlas / "site" / REQUIRED_WORKBOOK_PAGE
    if not workbook_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/{REQUIRED_WORKBOOK_PAGE}: {workbook_path}")
    else:
        workbook_html_present = True
        workbook_text = workbook_path.read_text(encoding="utf-8")
        if "@media print" not in workbook_text:
            gate7_errors.append(f"site/{REQUIRED_WORKBOOK_PAGE} missing '@media print' layout")
        if "provisional" not in workbook_text.lower():
            gate7_errors.append(f"site/{REQUIRED_WORKBOOK_PAGE} missing provisional epistemic notice")

    domains_path = resolved_atlas / "site" / REQUIRED_DOMAINS_PAGE
    if not domains_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/{REQUIRED_DOMAINS_PAGE}: {domains_path}")
    else:
        domains_html_present = True
        domains_text = domains_path.read_text(encoding="utf-8")
        if "provisional" not in domains_text.lower():
            gate7_errors.append(f"site/{REQUIRED_DOMAINS_PAGE} missing provisional epistemic notice")
        domains_svg_count = domains_text.lower().count("<svg")
        if domains_svg_count < EXPECTED_MIN_DOMAINS_SVGS:
            gate7_errors.append(
                f"site/{REQUIRED_DOMAINS_PAGE} expected >= {EXPECTED_MIN_DOMAINS_SVGS} inline <svg> illustrations, found {domains_svg_count}"
            )

    roleplay_path = resolved_atlas / "site" / REQUIRED_ROLEPLAY_PAGE
    if not roleplay_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/{REQUIRED_ROLEPLAY_PAGE}: {roleplay_path}")
    else:
        roleplay_html_present = True
        roleplay_text = roleplay_path.read_text(encoding="utf-8")
        if "provisional" not in roleplay_text.lower():
            gate7_errors.append(f"site/{REQUIRED_ROLEPLAY_PAGE} missing provisional epistemic notice")

    companies_path = resolved_atlas / "site" / REQUIRED_COMPANIES_PAGE
    if not companies_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/{REQUIRED_COMPANIES_PAGE}: {companies_path}")
    else:
        companies_html_present = True
        companies_text = companies_path.read_text(encoding="utf-8")
        if "provisional" not in companies_text.lower():
            gate7_errors.append(f"site/{REQUIRED_COMPANIES_PAGE} missing provisional epistemic notice")
        companies_svg_count = companies_text.lower().count("<svg")
        if companies_svg_count < EXPECTED_MIN_COMPANIES_SVGS:
            gate7_errors.append(
                f"site/{REQUIRED_COMPANIES_PAGE} expected >= {EXPECTED_MIN_COMPANIES_SVGS} inline <svg> illustrations, found {companies_svg_count}"
            )

    if studio_html_text is not None and REQUIRED_WORKBOOK_PAGE not in studio_html_text:
        gate7_errors.append(f"site/studio.html missing link to '{REQUIRED_WORKBOOK_PAGE}'")
    if index_html_text is not None and REQUIRED_WORKBOOK_PAGE not in index_html_text:
        gate7_errors.append(f"site/index.html missing link to '{REQUIRED_WORKBOOK_PAGE}'")
    if studio_html_text is not None and REQUIRED_DOMAINS_PAGE not in studio_html_text:
        gate7_errors.append(f"site/studio.html missing link to '{REQUIRED_DOMAINS_PAGE}'")
    if index_html_text is not None and REQUIRED_DOMAINS_PAGE not in index_html_text:
        gate7_errors.append(f"site/index.html missing link to '{REQUIRED_DOMAINS_PAGE}'")
    if studio_html_text is not None and REQUIRED_ROLEPLAY_PAGE not in studio_html_text:
        gate7_errors.append(f"site/studio.html missing link to '{REQUIRED_ROLEPLAY_PAGE}'")
    if index_html_text is not None and REQUIRED_ROLEPLAY_PAGE not in index_html_text:
        gate7_errors.append(f"site/index.html missing link to '{REQUIRED_ROLEPLAY_PAGE}'")
    if studio_html_text is not None and REQUIRED_COMPANIES_PAGE not in studio_html_text:
        gate7_errors.append(f"site/studio.html missing link to '{REQUIRED_COMPANIES_PAGE}'")
    if index_html_text is not None and REQUIRED_COMPANIES_PAGE not in index_html_text:
        gate7_errors.append(f"site/index.html missing link to '{REQUIRED_COMPANIES_PAGE}'")

    sw_path = resolved_atlas / "site" / "sw.js"
    if not sw_path.is_file():
        gate7_errors.append(f"missing Repo 1 site/sw.js: {sw_path}")
    else:
        sw_text = sw_path.read_text(encoding="utf-8")
        sw_match = SW_CACHE_NAME_RE.search(sw_text)
        sw_cache_name = sw_match.group(1) if sw_match else None
        if sw_cache_name != EXPECTED_SW_CACHE_NAME:
            gate7_errors.append(
                f"site/sw.js expected CACHE_NAME '{EXPECTED_SW_CACHE_NAME}', found {sw_cache_name!r}"
            )
        precache_urls = extract_sw_precache_urls(sw_text)
        if precache_urls is None:
            gate7_errors.append("site/sw.js missing PRECACHE_URLS array")
        else:
            for module_name in REQUIRED_STUDIO_MODULES:
                if f"./{module_name}" not in precache_urls and module_name not in precache_urls:
                    gate7_errors.append(
                        f"site/sw.js PRECACHE_URLS missing Studio module './{module_name}'"
                    )
            if (
                f"./{REQUIRED_WORKBOOK_PAGE}" not in precache_urls
                and REQUIRED_WORKBOOK_PAGE not in precache_urls
            ):
                gate7_errors.append(
                    f"site/sw.js PRECACHE_URLS missing workbook page './{REQUIRED_WORKBOOK_PAGE}'"
                )
            if (
                f"./{REQUIRED_DOMAINS_PAGE}" not in precache_urls
                and REQUIRED_DOMAINS_PAGE not in precache_urls
            ):
                gate7_errors.append(
                    f"site/sw.js PRECACHE_URLS missing domains page './{REQUIRED_DOMAINS_PAGE}'"
                )
            if (
                f"./{REQUIRED_ROLEPLAY_PAGE}" not in precache_urls
                and REQUIRED_ROLEPLAY_PAGE not in precache_urls
            ):
                gate7_errors.append(
                    f"site/sw.js PRECACHE_URLS missing roleplay page './{REQUIRED_ROLEPLAY_PAGE}'"
                )
            if (
                f"./{REQUIRED_COMPANIES_PAGE}" not in precache_urls
                and REQUIRED_COMPANIES_PAGE not in precache_urls
            ):
                gate7_errors.append(
                    f"site/sw.js PRECACHE_URLS missing companies page './{REQUIRED_COMPANIES_PAGE}'"
                )

    return (
        gate7_errors,
        {
            "studio_schema_version": studio_schema_version,
            "sw_cache_name": sw_cache_name,
            "studio_modules_present": studio_modules_present,
            "workbook_html_present": workbook_html_present,
            "domains_html_present": domains_html_present,
            "roleplay_html_present": roleplay_html_present,
            "companies_html_present": companies_html_present,
            "domains_svg_count": domains_svg_count,
            "companies_svg_count": companies_svg_count,
            "schema_26_sw_v18_lockstep": len(gate7_errors) == 0,
        },
    )


def _validate_numeric_band(
    band_obj: Any,
    label: str,
    *,
    allow_zero_min: bool = False,
) -> str | None:
    """Validate that a percentile band dict contains numeric p25 <= p50 <= p75."""
    if not isinstance(band_obj, dict):
        return f"{label}: expected numeric percentile band object, found {type(band_obj).__name__}"
    vals: list[float] = []
    for key in ("p25", "p50", "p75"):
        val = band_obj.get(key)
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return f"{label}: expected numeric '{key}', found {val!r}"
        vals.append(float(val))
    p25, p50, p75 = vals
    if allow_zero_min:
        if p25 < 0:
            return f"{label}: expected p25 >= 0, found {p25}"
    else:
        if p25 <= 0:
            return f"{label}: expected p25 > 0, found {p25}"
    if not (p25 <= p50 <= p75):
        return f"{label}: expected monotonic p25 <= p50 <= p75, found ({p25}, {p50}, {p75})"
    return None


def _validate_prosody_timing_atlas_gate(
    resolved_atlas: Path,
) -> tuple[list[str], list[str], int, dict[str, Any]]:
    """Gate 8: Verify analysis/prosody-timing-atlas.{json,md} integrity, bands, untimed portals, and acoustic boundary."""
    gate8_errors: list[str] = []
    epistemic_errors: list[str] = []
    max_promoted = 0

    prosody_json_path = resolved_atlas / "analysis" / "prosody-timing-atlas.json"
    prosody_md_path = resolved_atlas / "analysis" / "prosody-timing-atlas.md"

    oyez_count = 0
    youtube_count = 0
    timestamped_count = 0
    arenas_covered = 0
    untimed_portals_count = 0
    forbidden_hits: list[str] = []
    md_valid = False

    if not prosody_md_path.is_file():
        gate8_errors.append(f"missing Repo 1 prosody-timing-atlas.md: {prosody_md_path}")
    else:
        md_text = prosody_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in md_text:
            gate8_errors.append(
                "analysis/prosody-timing-atlas.md must reference "
                "'transcript-backed-concrete-speaking-approaches.md'"
            )
        else:
            md_valid = True

    if not prosody_json_path.is_file():
        gate8_errors.append(f"missing Repo 1 prosody-timing-atlas.json: {prosody_json_path}")
        return (
            gate8_errors,
            epistemic_errors,
            max_promoted,
            {
                "prosody_oyez_transcripts": oyez_count,
                "prosody_youtube_transcripts": youtube_count,
                "prosody_timestamped_transcripts": timestamped_count,
                "prosody_arenas_covered": arenas_covered,
                "prosody_untimed_portals_count": untimed_portals_count,
                "prosody_forbidden_score_keys_found": 0,
                "prosody_atlas_md_valid": md_valid,
            },
        )

    raw_prosody = _load_json(prosody_json_path)
    if not isinstance(raw_prosody, dict):
        gate8_errors.append("prosody-timing-atlas.json top-level JSON must be an object")
        return (
            gate8_errors,
            epistemic_errors,
            max_promoted,
            {
                "prosody_oyez_transcripts": oyez_count,
                "prosody_youtube_transcripts": youtube_count,
                "prosody_timestamped_transcripts": timestamped_count,
                "prosody_arenas_covered": arenas_covered,
                "prosody_untimed_portals_count": untimed_portals_count,
                "prosody_forbidden_score_keys_found": 0,
                "prosody_atlas_md_valid": md_valid,
            },
        )

    if raw_prosody.get("epistemic_status") != "provisional":
        err = (
            "prosody-timing-atlas.json expected epistemic_status == 'provisional', "
            f"found {raw_prosody.get('epistemic_status')!r}"
        )
        gate8_errors.append(err)
        epistemic_errors.append(err)

    p_promoted = raw_prosody.get("promoted_jobs")
    if isinstance(p_promoted, bool) or p_promoted != 0:
        err = f"prosody-timing-atlas.json expected promoted_jobs == 0, found {p_promoted!r}"
        gate8_errors.append(err)
        epistemic_errors.append(err)
        if isinstance(p_promoted, int) and not isinstance(p_promoted, bool):
            max_promoted = max(max_promoted, p_promoted)

    p_total_jobs = raw_prosody.get("total_jobs")
    if isinstance(p_total_jobs, bool) or p_total_jobs != 18:
        gate8_errors.append(
            f"prosody-timing-atlas.json expected total_jobs == 18, found {p_total_jobs!r}"
        )

    totals = raw_prosody.get("totals")
    if not isinstance(totals, dict):
        gate8_errors.append("prosody-timing-atlas.json missing 'totals' object")
    else:
        raw_oyez = totals.get("oyez_transcripts")
        raw_yt = totals.get("youtube_transcripts")
        raw_ts = totals.get("timestamped_transcripts")
        if isinstance(raw_oyez, bool) or not isinstance(raw_oyez, int) or raw_oyez < EXPECTED_MIN_OYEZ_TRANSCRIPTS:
            gate8_errors.append(
                f"prosody-timing-atlas.json expected totals.oyez_transcripts >= "
                f"{EXPECTED_MIN_OYEZ_TRANSCRIPTS}, found {raw_oyez!r}"
            )
        else:
            oyez_count = raw_oyez

        if isinstance(raw_yt, bool) or not isinstance(raw_yt, int) or raw_yt < EXPECTED_MIN_YOUTUBE_TRANSCRIPTS:
            gate8_errors.append(
                f"prosody-timing-atlas.json expected totals.youtube_transcripts >= "
                f"{EXPECTED_MIN_YOUTUBE_TRANSCRIPTS}, found {raw_yt!r}"
            )
        else:
            youtube_count = raw_yt

        if isinstance(raw_ts, bool) or not isinstance(raw_ts, int) or raw_ts < EXPECTED_MIN_TIMESTAMPED_TRANSCRIPTS:
            gate8_errors.append(
                f"prosody-timing-atlas.json expected totals.timestamped_transcripts >= "
                f"{EXPECTED_MIN_TIMESTAMPED_TRANSCRIPTS}, found {raw_ts!r}"
            )
        else:
            timestamped_count = raw_ts

        if (
            not isinstance(raw_oyez, bool)
            and isinstance(raw_oyez, int)
            and not isinstance(raw_yt, bool)
            and isinstance(raw_yt, int)
            and not isinstance(raw_ts, bool)
            and isinstance(raw_ts, int)
            and raw_oyez + raw_yt != raw_ts
        ):
            gate8_errors.append(
                f"prosody-timing-atlas.json totals mismatch: oyez ({raw_oyez}) + youtube ({raw_yt}) "
                f"!= timestamped ({raw_ts})"
            )

    bands = raw_prosody.get("arena_target_bands")
    if not isinstance(bands, list):
        gate8_errors.append("prosody-timing-atlas.json expected 'arena_target_bands' list")
    else:
        seen_arenas: dict[str, dict[str, Any]] = {}
        non_prov_arenas: list[str] = []
        for idx, band in enumerate(bands):
            if not isinstance(band, dict):
                gate8_errors.append(f"prosody-timing-atlas.json arena_target_bands[{idx}] is not an object")
                continue
            aid = band.get("arena_id")
            if not isinstance(aid, str) or not aid.strip():
                gate8_errors.append(f"prosody-timing-atlas.json arena_target_bands[{idx}] missing arena_id")
                continue
            seen_arenas[aid] = band
            status = (
                band.get("epistemic_status")
                if band.get("epistemic_status") is not None
                else band.get("status")
            )
            if status != "provisional":
                non_prov_arenas.append(f"{aid}={status!r}")

            wpm_err = _validate_numeric_band(band.get("wpm_band"), f"prosody.{aid}.wpm_band")
            if wpm_err:
                gate8_errors.append(wpm_err)

            if aid == "courtroom_cross_exam":
                turn_err = _validate_numeric_band(
                    band.get("turn_duration_sec_band"),
                    f"prosody.{aid}.turn_duration_sec_band",
                )
                if turn_err:
                    gate8_errors.append(turn_err)
            elif aid in REQUIRED_TIMESTAMPED_ARENAS:
                pr_err = _validate_numeric_band(
                    band.get("pause_rate_per_min_band"),
                    f"prosody.{aid}.pause_rate_per_min_band",
                    allow_zero_min=True,
                )
                if pr_err:
                    gate8_errors.append(pr_err)
                pd_err = _validate_numeric_band(
                    band.get("pause_duration_sec_band"),
                    f"prosody.{aid}.pause_duration_sec_band",
                )
                if pd_err:
                    gate8_errors.append(pd_err)

        covered = [a for a in REQUIRED_TIMESTAMPED_ARENAS if a in seen_arenas]
        arenas_covered = len(covered)
        missing_arenas = [a for a in REQUIRED_TIMESTAMPED_ARENAS if a not in seen_arenas]
        if missing_arenas:
            gate8_errors.append(
                f"prosody-timing-atlas.json arena_target_bands missing required timestamped arenas: {missing_arenas}"
            )
        if non_prov_arenas:
            err = (
                "prosody-timing-atlas.json arena_target_bands has non-provisional entries: "
                f"{non_prov_arenas}"
            )
            gate8_errors.append(err)
            epistemic_errors.append(err)

    untimed = raw_prosody.get("untimed_portals")
    seen_untimed: set[str] = set()
    if isinstance(untimed, list) and untimed:
        untimed_portals_count = len(untimed)
        for idx, entry in enumerate(untimed):
            if not isinstance(entry, dict):
                gate8_errors.append(f"prosody-timing-atlas.json untimed_portals[{idx}] must be an object")
                continue
            portal_name = entry.get("portal")
            if isinstance(portal_name, str) and portal_name:
                seen_untimed.add(portal_name)
            if entry.get("timestamped") is not False:
                gate8_errors.append(
                    f"prosody-timing-atlas.json untimed_portals[{idx}] ({portal_name!r}) "
                    f"expected timestamped == false, found {entry.get('timestamped')!r}"
                )
    elif isinstance(untimed, dict) and untimed:
        untimed_portals_count = len(untimed)
        for portal_name, entry in untimed.items():
            seen_untimed.add(str(portal_name))
            if isinstance(entry, dict) and entry.get("timestamped") is not False:
                gate8_errors.append(
                    f"prosody-timing-atlas.json untimed_portals[{portal_name!r}] "
                    f"expected timestamped == false, found {entry.get('timestamped')!r}"
                )
    else:
        gate8_errors.append("prosody-timing-atlas.json missing non-empty 'untimed_portals'")

    missing_untimed = [p for p in EXPECTED_UNTIMED_PORTALS if p not in seen_untimed]
    if missing_untimed:
        gate8_errors.append(
            f"prosody-timing-atlas.json untimed_portals missing expected portals: {missing_untimed}"
        )

    forbidden_hits = find_forbidden_acoustic_keys(raw_prosody)
    if forbidden_hits:
        gate8_errors.append(
            f"prosody-timing-atlas.json contains forbidden pseudo-acoustic score keys: {forbidden_hits}"
        )

    studio_json_path = resolved_atlas / "site" / "studio-data.json"
    studio_forbidden_hits: list[str] = []
    if studio_json_path.is_file():
        raw_studio = _load_json(studio_json_path)
        studio_forbidden_hits = find_forbidden_acoustic_keys(raw_studio)
        if studio_forbidden_hits:
            gate8_errors.append(
                f"site/studio-data.json contains forbidden pseudo-acoustic score keys: {studio_forbidden_hits}"
            )

    return (
        gate8_errors,
        epistemic_errors,
        max_promoted,
        {
            "prosody_oyez_transcripts": oyez_count,
            "prosody_youtube_transcripts": youtube_count,
            "prosody_timestamped_transcripts": timestamped_count,
            "prosody_arenas_covered": arenas_covered,
            "prosody_untimed_portals_count": untimed_portals_count,
            "prosody_forbidden_score_keys_found": len(forbidden_hits) + len(studio_forbidden_hits),
            "prosody_atlas_md_valid": md_valid,
        },
    )


def _validate_transition_escalation_atlas_gate(
    resolved_atlas: Path,
    norm_cache: dict[Path, str],
    raw_cache: dict[Path, str],
) -> tuple[list[str], list[str], int, dict[str, Any]]:
    """Gate 9: Verify analysis/transition-escalation-atlas.{json,md} coverage, Markov matrix, and 100% disk-verified examples."""
    gate9_errors: list[str] = []
    epistemic_errors: list[str] = []
    max_promoted = 0

    tr_json_path = resolved_atlas / "analysis" / "transition-escalation-atlas.json"
    tr_md_path = resolved_atlas / "analysis" / "transition-escalation-atlas.md"

    transcripts_scanned = 0
    corpora_covered = 0
    arenas_covered = 0
    total_transitions = 0
    markov_rows_checked = 0
    markov_rows_valid = 0
    examples_total = 0
    examples_verified = 0
    examples_failed = 0
    md_valid = False

    if not tr_md_path.is_file():
        gate9_errors.append(f"missing Repo 1 transition-escalation-atlas.md: {tr_md_path}")
    else:
        md_text = tr_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in md_text:
            gate9_errors.append(
                "analysis/transition-escalation-atlas.md must reference "
                "'transcript-backed-concrete-speaking-approaches.md'"
            )
        else:
            md_valid = True

    def _build_metrics() -> dict[str, Any]:
        rate = (examples_verified / examples_total) if examples_total > 0 else 0.0
        return {
            "transition_transcripts_scanned": transcripts_scanned,
            "transition_corpora_covered": corpora_covered,
            "transition_arenas_covered": arenas_covered,
            "transition_total_transitions": total_transitions,
            "transition_markov_rows_checked": markov_rows_checked,
            "transition_markov_rows_valid": markov_rows_valid,
            "transition_examples_total": examples_total,
            "transition_examples_verified": examples_verified,
            "transition_examples_failed": examples_failed,
            "transition_examples_integrity_rate": round(rate, 6),
            "transition_atlas_md_valid": md_valid,
        }

    if not tr_json_path.is_file():
        gate9_errors.append(f"missing Repo 1 transition-escalation-atlas.json: {tr_json_path}")
        return gate9_errors, epistemic_errors, max_promoted, _build_metrics()

    raw_tr = _load_json(tr_json_path)
    if not isinstance(raw_tr, dict):
        gate9_errors.append("transition-escalation-atlas.json top-level JSON must be an object")
        return gate9_errors, epistemic_errors, max_promoted, _build_metrics()

    if raw_tr.get("epistemic_status") != "provisional":
        err = (
            "transition-escalation-atlas.json expected epistemic_status == 'provisional', "
            f"found {raw_tr.get('epistemic_status')!r}"
        )
        gate9_errors.append(err)
        epistemic_errors.append(err)

    t_promoted = raw_tr.get("promoted_jobs")
    if isinstance(t_promoted, bool) or t_promoted != 0:
        err = f"transition-escalation-atlas.json expected promoted_jobs == 0, found {t_promoted!r}"
        gate9_errors.append(err)
        epistemic_errors.append(err)
        if isinstance(t_promoted, int) and not isinstance(t_promoted, bool):
            max_promoted = max(max_promoted, t_promoted)

    t_total_jobs = raw_tr.get("total_jobs")
    if isinstance(t_total_jobs, bool) or t_total_jobs != 18:
        gate9_errors.append(
            f"transition-escalation-atlas.json expected total_jobs == 18, found {t_total_jobs!r}"
        )

    totals = raw_tr.get("totals")
    if not isinstance(totals, dict):
        gate9_errors.append("transition-escalation-atlas.json missing 'totals' object")
    else:
        raw_scanned = totals.get("transcripts_scanned")
        if (
            isinstance(raw_scanned, bool)
            or not isinstance(raw_scanned, int)
            or raw_scanned != EXPECTED_TRANSITION_ATLAS_TRANSCRIPTS
        ):
            gate9_errors.append(
                f"transition-escalation-atlas.json expected totals.transcripts_scanned == "
                f"{EXPECTED_TRANSITION_ATLAS_TRANSCRIPTS}, found {raw_scanned!r}"
            )
        else:
            transcripts_scanned = raw_scanned

        raw_corpora = totals.get("corpora_covered")
        if (
            isinstance(raw_corpora, bool)
            or not isinstance(raw_corpora, int)
            or raw_corpora != EXPECTED_TRANSITION_ATLAS_CORPORA
        ):
            gate9_errors.append(
                f"transition-escalation-atlas.json expected totals.corpora_covered == "
                f"{EXPECTED_TRANSITION_ATLAS_CORPORA}, found {raw_corpora!r}"
            )
        else:
            corpora_covered = raw_corpora

        raw_arenas = totals.get("arenas_covered")
        if (
            isinstance(raw_arenas, bool)
            or not isinstance(raw_arenas, int)
            or raw_arenas != EXPECTED_TRANSITION_ATLAS_ARENAS
        ):
            gate9_errors.append(
                f"transition-escalation-atlas.json expected totals.arenas_covered == "
                f"{EXPECTED_TRANSITION_ATLAS_ARENAS}, found {raw_arenas!r}"
            )
        else:
            arenas_covered = raw_arenas

        raw_total_tr = totals.get("total_transitions")
        if isinstance(raw_total_tr, int) and not isinstance(raw_total_tr, bool) and raw_total_tr > 0:
            total_transitions = raw_total_tr
        else:
            gate9_errors.append(
                f"transition-escalation-atlas.json expected totals.total_transitions > 0, found {raw_total_tr!r}"
            )

        raw_ratio = totals.get("disk_verified_ratio")
        if isinstance(raw_ratio, bool) or not isinstance(raw_ratio, (int, float)) or float(raw_ratio) != 1.0:
            gate9_errors.append(
                f"transition-escalation-atlas.json expected totals.disk_verified_ratio == 1.0, found {raw_ratio!r}"
            )

    by_arena = raw_tr.get("by_arena")
    if not isinstance(by_arena, dict):
        gate9_errors.append("transition-escalation-atlas.json missing 'by_arena' object")
    else:
        missing_tr_arenas = [a for a in CANONICAL_ARENAS if a not in by_arena]
        if missing_tr_arenas:
            gate9_errors.append(
                f"transition-escalation-atlas.json by_arena missing canonical arenas: {missing_tr_arenas}"
            )
        non_prov_tr_arenas: list[str] = []
        for arena_key, arena_obj in by_arena.items():
            if not isinstance(arena_obj, dict):
                gate9_errors.append(f"transition-escalation-atlas.json by_arena[{arena_key!r}] must be an object")
                continue
            a_status = (
                arena_obj.get("epistemic_status")
                if arena_obj.get("epistemic_status") is not None
                else arena_obj.get("status")
            )
            if a_status != "provisional":
                non_prov_tr_arenas.append(f"{arena_key}={a_status!r}")
        if non_prov_tr_arenas:
            err = (
                "transition-escalation-atlas.json by_arena has non-provisional entries: "
                f"{non_prov_tr_arenas}"
            )
            gate9_errors.append(err)
            epistemic_errors.append(err)

    g_matrix = raw_tr.get("global_matrix")
    if not isinstance(g_matrix, dict) or not g_matrix:
        gate9_errors.append("transition-escalation-atlas.json missing non-empty 'global_matrix' object")
    else:
        for from_move, row in g_matrix.items():
            markov_rows_checked += 1
            if not isinstance(row, dict):
                gate9_errors.append(f"transition-escalation-atlas.json global_matrix[{from_move!r}] is not an object")
                continue
            outgoing_total = row.get("outgoing_total")
            transitions_map = row.get("transitions")
            if isinstance(outgoing_total, bool) or not isinstance(outgoing_total, int) or outgoing_total < 0:
                gate9_errors.append(
                    f"transition-escalation-atlas.json global_matrix[{from_move!r}].outgoing_total "
                    f"must be non-negative int, found {outgoing_total!r}"
                )
                continue
            if not isinstance(transitions_map, dict):
                gate9_errors.append(
                    f"transition-escalation-atlas.json global_matrix[{from_move!r}].transitions must be an object"
                )
                continue
            row_prob_sum = 0.0
            row_ok = True
            for to_move, cell in transitions_map.items():
                if not isinstance(cell, dict):
                    gate9_errors.append(
                        f"transition-escalation-atlas.json global_matrix[{from_move!r}][{to_move!r}] must be an object"
                    )
                    row_ok = False
                    continue
                prob = cell.get("prob")
                if isinstance(prob, bool) or not isinstance(prob, (int, float)) or not (0.0 <= float(prob) <= 1.0):
                    gate9_errors.append(
                        f"transition-escalation-atlas.json Markov prob out of [0, 1] for "
                        f"{from_move} -> {to_move}: {prob!r}"
                    )
                    row_ok = False
                else:
                    row_prob_sum += float(prob)
            if row_ok and outgoing_total > 0 and abs(row_prob_sum - 1.0) > MARKOV_ROW_SUM_TOLERANCE:
                gate9_errors.append(
                    f"transition-escalation-atlas.json Markov row '{from_move}' probabilities sum to "
                    f"{row_prob_sum:.4f} (expected 1.0 +/- {MARKOV_ROW_SUM_TOLERANCE})"
                )
                row_ok = False
            if row_ok:
                markov_rows_valid += 1

    v_examples = raw_tr.get("verified_examples")
    non_prov_examples: list[str] = []
    if not isinstance(v_examples, list) or not v_examples:
        gate9_errors.append("transition-escalation-atlas.json expected non-empty 'verified_examples' list")
    else:
        for idx, ex in enumerate(v_examples):
            examples_total += 1
            if not isinstance(ex, dict):
                examples_failed += 1
                gate9_errors.append(f"transition-escalation-atlas.json verified_examples[{idx}] is not an object")
                continue

            ex_label = ex.get("id") if isinstance(ex.get("id"), str) and ex.get("id").strip() else f"example[{idx}]"
            ex_status = (
                ex.get("epistemic_status")
                if ex.get("epistemic_status") is not None
                else ex.get("status")
            )
            if ex_status != "provisional":
                non_prov_examples.append(f"{ex_label}={ex_status!r}")

            source_rel = ex.get("source_file") if ex.get("source_file") is not None else ex.get("source_path")
            disk_path, path_err = _resolve_safe_path(resolved_atlas, source_rel)
            if path_err is not None or disk_path is None:
                examples_failed += 1
                gate9_errors.append(f"{ex_label} ({source_rel!r}): {path_err}")
                continue
            if not disk_path.is_file():
                examples_failed += 1
                gate9_errors.append(
                    f"{ex_label} ({source_rel}): transition example source transcript does not exist on disk"
                )
                continue

            quote_from = ex.get("quote_from")
            quote_to = ex.get("quote_to")
            vmode = ex.get("verification_mode")
            vmode_str = vmode if isinstance(vmode, str) else None

            from_ok = isinstance(quote_from, str) and bool(quote_from.strip()) and verify_verbatim_quote(
                quote_from,
                disk_path,
                norm_cache,
                verification_mode=vmode_str,
                raw_cache=raw_cache,
            )
            to_ok = isinstance(quote_to, str) and bool(quote_to.strip()) and verify_verbatim_quote(
                quote_to,
                disk_path,
                norm_cache,
                verification_mode=vmode_str,
                raw_cache=raw_cache,
            )
            if not from_ok:
                gate9_errors.append(
                    f"{ex_label} ({source_rel}): quote_from failed verbatim verification on disk"
                )
            if not to_ok:
                gate9_errors.append(
                    f"{ex_label} ({source_rel}): quote_to failed verbatim verification on disk"
                )
            if from_ok and to_ok:
                examples_verified += 1
            else:
                examples_failed += 1

    if non_prov_examples:
        err = (
            f"transition-escalation-atlas.json has {len(non_prov_examples)} non-provisional verified_examples "
            f"(sample: {non_prov_examples[:10]})"
        )
        gate9_errors.append(err)
        epistemic_errors.append(err)

    rate = (examples_verified / examples_total) if examples_total > 0 else 0.0
    if examples_total == 0 or examples_failed > 0 or rate != 1.0:
        gate9_errors.append(
            f"transition_examples_integrity_rate must be 1.0 (100%); observed "
            f"{examples_verified}/{examples_total} ({rate:.4f}), failed={examples_failed}"
        )

    return gate9_errors, epistemic_errors, max_promoted, _build_metrics()


def _validate_everyday_domains_pack_gate(
    resolved_atlas: Path,
    norm_cache: dict[Path, str],
    raw_cache: dict[Path, str],
) -> tuple[list[str], list[str], int, dict[str, Any]]:
    """Gate 10: Verify analysis/everyday-domains-pack.{json,md} & site/domains.html (4 SVGs, 100% verbatim, 0/18 provisional)."""
    gate10_errors: list[str] = []
    epistemic_errors: list[str] = []
    max_promoted = 0

    ed_md_valid = False
    domains_count = 0
    techniques_count = 0
    links_total = 0
    links_verified = 0
    links_failed = 0
    forbidden_count = 0
    domains_svgs_count = 0

    ed_md_path = resolved_atlas / "analysis" / "everyday-domains-pack.md"
    if not ed_md_path.is_file():
        gate10_errors.append(f"missing Repo 1 analysis/everyday-domains-pack.md: {ed_md_path}")
    else:
        md_text = ed_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in md_text:
            gate10_errors.append(
                "analysis/everyday-domains-pack.md must reference 'transcript-backed-concrete-speaking-approaches.md'"
            )
        else:
            ed_md_valid = True

    domains_html_path = resolved_atlas / "site" / REQUIRED_DOMAINS_PAGE
    if not domains_html_path.is_file():
        gate10_errors.append(f"missing Repo 1 site/{REQUIRED_DOMAINS_PAGE}: {domains_html_path}")
    else:
        domains_html_text = domains_html_path.read_text(encoding="utf-8")
        domains_svgs_count = domains_html_text.lower().count("<svg")
        if domains_svgs_count < EXPECTED_MIN_DOMAINS_SVGS:
            gate10_errors.append(
                f"site/{REQUIRED_DOMAINS_PAGE} expected >= {EXPECTED_MIN_DOMAINS_SVGS} inline <svg> illustrations, found {domains_svgs_count}"
            )
        if "provisional" not in domains_html_text.lower():
            msg = f"site/{REQUIRED_DOMAINS_PAGE} missing provisional epistemic notice"
            gate10_errors.append(msg)
            epistemic_errors.append(msg)

    ed_json_path = resolved_atlas / "analysis" / "everyday-domains-pack.json"
    if not ed_json_path.is_file():
        gate10_errors.append(f"missing Repo 1 analysis/everyday-domains-pack.json: {ed_json_path}")
    else:
        try:
            ed_data = _load_json(ed_json_path)
        except json.JSONDecodeError as exc:
            gate10_errors.append(f"analysis/everyday-domains-pack.json invalid JSON: {exc}")
            ed_data = None

        if ed_data is not None and not isinstance(ed_data, dict):
            gate10_errors.append("analysis/everyday-domains-pack.json top-level JSON must be an object")
        elif isinstance(ed_data, dict):
            if ed_data.get("epistemic_status") != "provisional":
                msg = (
                    "everyday-domains-pack.json expected epistemic_status == 'provisional', "
                    f"found {ed_data.get('epistemic_status')!r}"
                )
                gate10_errors.append(msg)
                epistemic_errors.append(msg)
            ed_promoted = ed_data.get("promoted_jobs")
            if isinstance(ed_promoted, bool) or ed_promoted != 0:
                msg = f"everyday-domains-pack.json expected promoted_jobs == 0, found {ed_promoted!r}"
                gate10_errors.append(msg)
                epistemic_errors.append(msg)
                if isinstance(ed_promoted, int) and not isinstance(ed_promoted, bool):
                    max_promoted = max(max_promoted, ed_promoted)
            ed_total_jobs = ed_data.get("total_jobs")
            if isinstance(ed_total_jobs, bool) or ed_total_jobs != 18:
                msg = f"everyday-domains-pack.json expected total_jobs == 18, found {ed_total_jobs!r}"
                gate10_errors.append(msg)
                epistemic_errors.append(msg)

            forbidden_hits = find_forbidden_acoustic_keys(ed_data)
            forbidden_count = len(forbidden_hits)
            if forbidden_hits:
                gate10_errors.append(
                    "everyday-domains-pack.json contains forbidden pseudo-acoustic score keys: "
                    f"{forbidden_hits}"
                )

            domains = ed_data.get("domains")
            if not isinstance(domains, list) or len(domains) != EXPECTED_EVERYDAY_DOMAINS:
                gate10_errors.append(
                    f"everyday-domains-pack.json expected {EXPECTED_EVERYDAY_DOMAINS} domains, "
                    f"found {len(domains) if isinstance(domains, list) else type(domains).__name__}"
                )
            else:
                domains_count = len(domains)
                for idx, dom in enumerate(domains):
                    if not isinstance(dom, dict):
                        gate10_errors.append(f"everyday-domains-pack.json domains[{idx}] must be an object")
                        continue
                    dom_id = str(dom.get("id") or f"domain_{idx}")
                    if dom.get("epistemic_status") != "provisional":
                        msg = f"everyday-domains-pack.json domain '{dom_id}' must be provisional"
                        gate10_errors.append(msg)
                        epistemic_errors.append(msg)
                    dom_promoted = dom.get("promoted_jobs")
                    if isinstance(dom_promoted, bool) or dom_promoted != 0:
                        msg = f"everyday-domains-pack.json domain '{dom_id}' expected promoted_jobs == 0, found {dom_promoted!r}"
                        gate10_errors.append(msg)
                        epistemic_errors.append(msg)
                        if isinstance(dom_promoted, int) and not isinstance(dom_promoted, bool):
                            max_promoted = max(max_promoted, dom_promoted)

                    why_chain = dom.get("deep_why_chain")
                    if not isinstance(why_chain, list) or len(why_chain) < 4:
                        gate10_errors.append(
                            f"everyday-domains-pack.json domain '{dom_id}' expected >= 4 deep_why_chain layers"
                        )
                    techs = dom.get("techniques")
                    if not isinstance(techs, list) or len(techs) != 4:
                        gate10_errors.append(
                            f"everyday-domains-pack.json domain '{dom_id}' expected 4 techniques"
                        )
                    else:
                        techniques_count += len(techs)
                    beats = dom.get("playbook_4_beats")
                    if not isinstance(beats, list) or len(beats) != 4:
                        gate10_errors.append(
                            f"everyday-domains-pack.json domain '{dom_id}' expected 4 playbook_4_beats"
                        )
                    if not isinstance(dom.get("drill_90s"), dict):
                        gate10_errors.append(
                            f"everyday-domains-pack.json domain '{dom_id}' missing drill_90s object"
                        )

                    v_links = dom.get("verified_transcript_links")
                    if not isinstance(v_links, list) or len(v_links) < 4:
                        gate10_errors.append(
                            f"everyday-domains-pack.json domain '{dom_id}' expected >= 4 verified_transcript_links"
                        )
                        continue
                    for l_idx, link in enumerate(v_links):
                        links_total += 1
                        if not isinstance(link, dict):
                            links_failed += 1
                            gate10_errors.append(
                                f"everyday-domains-pack.json domain '{dom_id}' link[{l_idx}] must be an object"
                            )
                            continue
                        link_id = str(link.get("id") or f"{dom_id}[{l_idx}]")
                        if link.get("epistemic_status") != "provisional":
                            msg = f"everyday-domains-pack.json link '{link_id}' must be provisional"
                            gate10_errors.append(msg)
                            epistemic_errors.append(msg)
                        disk_path, path_err = _resolve_safe_path(resolved_atlas, link.get("source_file"))
                        if path_err is not None or disk_path is None:
                            links_failed += 1
                            gate10_errors.append(
                                f"everyday-domains-pack.json link '{link_id}' invalid source_file: {path_err}"
                            )
                            continue
                        quote = link.get("quote")
                        if not isinstance(quote, str) or not quote.strip():
                            links_failed += 1
                            gate10_errors.append(
                                f"everyday-domains-pack.json link '{link_id}' missing quote"
                            )
                            continue
                        if verify_verbatim_quote(quote, disk_path, norm_cache, raw_cache=raw_cache):
                            links_verified += 1
                        else:
                            links_failed += 1
                            gate10_errors.append(
                                f"everyday-domains-pack.json link '{link_id}' failed verbatim disk verification "
                                f"against {link.get('source_file')!r}"
                            )

    integrity_rate = (links_verified / links_total) if links_total > 0 else 0.0
    if links_total == 0:
        gate10_errors.append("everyday-domains-pack.json has 0 verified_transcript_links")
    elif links_failed > 0:
        gate10_errors.append(
            f"everyday-domains-pack.json verbatim integrity {integrity_rate * 100:.2f}% "
            f"({links_verified}/{links_total}) < 100.00%"
        )

    return (
        gate10_errors,
        epistemic_errors,
        max_promoted,
        {
            "everyday_domains_count": domains_count,
            "everyday_domains_techniques_count": techniques_count,
            "everyday_domains_links_total": links_total,
            "everyday_domains_links_verified": links_verified,
            "everyday_domains_links_failed": links_failed,
            "everyday_domains_verbatim_integrity_rate": round(integrity_rate, 6),
            "everyday_domains_forbidden_score_keys_found": forbidden_count,
            "everyday_domains_md_valid": ed_md_valid,
            "everyday_domains_svgs_count": domains_svgs_count,
        },
    )


def _validate_applied_domains_pack_gate(
    resolved_atlas: Path,
    norm_cache: dict[Path, str],
    raw_cache: dict[Path, str],
) -> tuple[list[str], list[str], int, dict[str, Any]]:
    """Gate 11: Verify analysis/applied-domains-pack.{json,md}, site/domains.html (>=8 SVGs), & site/roleplay.html (16/16 verbatim, 0/18 provisional)."""
    gate11_errors: list[str] = []
    epistemic_errors: list[str] = []
    max_promoted = 0

    ap_md_valid = False
    domains_count = 0
    techniques_count = 0
    links_total = 0
    links_verified = 0
    links_failed = 0
    forbidden_count = 0
    domains_svgs_count = 0
    roleplay_valid = False

    ap_md_path = resolved_atlas / "analysis" / "applied-domains-pack.md"
    if not ap_md_path.is_file():
        gate11_errors.append(f"missing Repo 1 analysis/applied-domains-pack.md: {ap_md_path}")
    else:
        md_text = ap_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in md_text:
            gate11_errors.append(
                "analysis/applied-domains-pack.md must reference 'transcript-backed-concrete-speaking-approaches.md'"
            )
        else:
            ap_md_valid = True

    domains_html_path = resolved_atlas / "site" / REQUIRED_DOMAINS_PAGE
    if not domains_html_path.is_file():
        gate11_errors.append(f"missing Repo 1 site/{REQUIRED_DOMAINS_PAGE}: {domains_html_path}")
    else:
        domains_html_text = domains_html_path.read_text(encoding="utf-8")
        domains_svgs_count = domains_html_text.lower().count("<svg")
        if domains_svgs_count < EXPECTED_MIN_DOMAINS_SVGS:
            gate11_errors.append(
                f"site/{REQUIRED_DOMAINS_PAGE} expected >= {EXPECTED_MIN_DOMAINS_SVGS} inline <svg> illustrations, found {domains_svgs_count}"
            )
        if "provisional" not in domains_html_text.lower():
            msg = f"site/{REQUIRED_DOMAINS_PAGE} missing provisional epistemic notice"
            gate11_errors.append(msg)
            epistemic_errors.append(msg)

    roleplay_html_path = resolved_atlas / "site" / REQUIRED_ROLEPLAY_PAGE
    if not roleplay_html_path.is_file():
        gate11_errors.append(f"missing Repo 1 site/{REQUIRED_ROLEPLAY_PAGE}: {roleplay_html_path}")
    else:
        roleplay_html_text = roleplay_html_path.read_text(encoding="utf-8")
        roleplay_lower = roleplay_html_text.lower()
        roleplay_ok = True
        if "provisional" not in roleplay_lower:
            msg = f"site/{REQUIRED_ROLEPLAY_PAGE} missing provisional epistemic notice"
            gate11_errors.append(msg)
            epistemic_errors.append(msg)
            roleplay_ok = False
        if "roleplay" not in roleplay_lower or "observer" not in roleplay_lower or "scorecard" not in roleplay_lower:
            gate11_errors.append(
                f"site/{REQUIRED_ROLEPLAY_PAGE} missing required roleplay / observer scorecard markers"
            )
            roleplay_ok = False
        roleplay_valid = roleplay_ok

    ap_json_path = resolved_atlas / "analysis" / "applied-domains-pack.json"
    if not ap_json_path.is_file():
        gate11_errors.append(f"missing Repo 1 analysis/applied-domains-pack.json: {ap_json_path}")
    else:
        try:
            ap_data = _load_json(ap_json_path)
        except json.JSONDecodeError as exc:
            gate11_errors.append(f"analysis/applied-domains-pack.json invalid JSON: {exc}")
            ap_data = None

        if ap_data is not None and not isinstance(ap_data, dict):
            gate11_errors.append("analysis/applied-domains-pack.json top-level JSON must be an object")
        elif isinstance(ap_data, dict):
            if ap_data.get("epistemic_status") != "provisional":
                msg = (
                    "applied-domains-pack.json expected epistemic_status == 'provisional', "
                    f"found {ap_data.get('epistemic_status')!r}"
                )
                gate11_errors.append(msg)
                epistemic_errors.append(msg)
            ap_promoted = ap_data.get("promoted_jobs")
            if isinstance(ap_promoted, bool) or ap_promoted != 0:
                msg = f"applied-domains-pack.json expected promoted_jobs == 0, found {ap_promoted!r}"
                gate11_errors.append(msg)
                epistemic_errors.append(msg)
                if isinstance(ap_promoted, int) and not isinstance(ap_promoted, bool):
                    max_promoted = max(max_promoted, ap_promoted)
            ap_total_jobs = ap_data.get("total_jobs")
            if isinstance(ap_total_jobs, bool) or ap_total_jobs != 18:
                msg = f"applied-domains-pack.json expected total_jobs == 18, found {ap_total_jobs!r}"
                gate11_errors.append(msg)
                epistemic_errors.append(msg)

            forbidden_hits = find_forbidden_acoustic_keys(ap_data)
            forbidden_count = len(forbidden_hits)
            if forbidden_hits:
                gate11_errors.append(
                    "applied-domains-pack.json contains forbidden pseudo-acoustic score keys: "
                    f"{forbidden_hits}"
                )

            domains = ap_data.get("domains")
            if not isinstance(domains, list) or len(domains) != EXPECTED_APPLIED_DOMAINS:
                gate11_errors.append(
                    f"applied-domains-pack.json expected {EXPECTED_APPLIED_DOMAINS} domains, "
                    f"found {len(domains) if isinstance(domains, list) else type(domains).__name__}"
                )
            else:
                domains_count = len(domains)
                for idx, dom in enumerate(domains):
                    if not isinstance(dom, dict):
                        gate11_errors.append(f"applied-domains-pack.json domains[{idx}] must be an object")
                        continue
                    dom_id = str(dom.get("id") or f"domain_{idx}")
                    if dom.get("epistemic_status") != "provisional":
                        msg = f"applied-domains-pack.json domain '{dom_id}' must be provisional"
                        gate11_errors.append(msg)
                        epistemic_errors.append(msg)
                    dom_promoted = dom.get("promoted_jobs")
                    if isinstance(dom_promoted, bool) or dom_promoted != 0:
                        msg = f"applied-domains-pack.json domain '{dom_id}' expected promoted_jobs == 0, found {dom_promoted!r}"
                        gate11_errors.append(msg)
                        epistemic_errors.append(msg)
                        if isinstance(dom_promoted, int) and not isinstance(dom_promoted, bool):
                            max_promoted = max(max_promoted, dom_promoted)

                    why_chain = dom.get("deep_why_chain")
                    if not isinstance(why_chain, list) or len(why_chain) < 5:
                        gate11_errors.append(
                            f"applied-domains-pack.json domain '{dom_id}' expected >= 5 deep_why_chain layers"
                        )
                    techs = dom.get("techniques")
                    if not isinstance(techs, list) or len(techs) != 4:
                        gate11_errors.append(
                            f"applied-domains-pack.json domain '{dom_id}' expected 4 techniques"
                        )
                    else:
                        techniques_count += len(techs)
                    beats = dom.get("playbook_4_beats")
                    if not isinstance(beats, list) or len(beats) != 4:
                        gate11_errors.append(
                            f"applied-domains-pack.json domain '{dom_id}' expected 4 playbook_4_beats"
                        )
                    if not isinstance(dom.get("drill_90s"), dict):
                        gate11_errors.append(
                            f"applied-domains-pack.json domain '{dom_id}' missing drill_90s object"
                        )

                    v_links = dom.get("verified_transcript_links")
                    if not isinstance(v_links, list) or len(v_links) < 4:
                        gate11_errors.append(
                            f"applied-domains-pack.json domain '{dom_id}' expected >= 4 verified_transcript_links"
                        )
                        continue
                    for l_idx, link in enumerate(v_links):
                        links_total += 1
                        if not isinstance(link, dict):
                            links_failed += 1
                            gate11_errors.append(
                                f"applied-domains-pack.json domain '{dom_id}' link[{l_idx}] must be an object"
                            )
                            continue
                        link_id = str(link.get("id") or f"{dom_id}[{l_idx}]")
                        if link.get("epistemic_status") != "provisional":
                            msg = f"applied-domains-pack.json link '{link_id}' must be provisional"
                            gate11_errors.append(msg)
                            epistemic_errors.append(msg)
                        disk_path, path_err = _resolve_safe_path(resolved_atlas, link.get("source_file"))
                        if path_err is not None or disk_path is None:
                            links_failed += 1
                            gate11_errors.append(
                                f"applied-domains-pack.json link '{link_id}' invalid source_file: {path_err}"
                            )
                            continue
                        quote = link.get("quote")
                        if not isinstance(quote, str) or not quote.strip():
                            links_failed += 1
                            gate11_errors.append(
                                f"applied-domains-pack.json link '{link_id}' missing quote"
                            )
                            continue
                        if verify_verbatim_quote(quote, disk_path, norm_cache, raw_cache=raw_cache):
                            links_verified += 1
                        else:
                            links_failed += 1
                            gate11_errors.append(
                                f"applied-domains-pack.json link '{link_id}' failed verbatim disk verification "
                                f"against {link.get('source_file')!r}"
                            )

    integrity_rate = (links_verified / links_total) if links_total > 0 else 0.0
    if links_total == 0:
        gate11_errors.append("applied-domains-pack.json has 0 verified_transcript_links")
    elif links_failed > 0:
        gate11_errors.append(
            f"applied-domains-pack.json verbatim integrity {integrity_rate * 100:.2f}% "
            f"({links_verified}/{links_total}) < 100.00%"
        )

    return (
        gate11_errors,
        epistemic_errors,
        max_promoted,
        {
            "applied_domains_count": domains_count,
            "applied_domains_techniques_count": techniques_count,
            "applied_domains_links_total": links_total,
            "applied_domains_links_verified": links_verified,
            "applied_domains_links_failed": links_failed,
            "applied_domains_verbatim_integrity_rate": round(integrity_rate, 6),
            "applied_domains_forbidden_score_keys_found": forbidden_count,
            "applied_domains_md_valid": ap_md_valid,
            "applied_domains_svgs_count": domains_svgs_count,
            "applied_domains_roleplay_valid": roleplay_valid,
        },
    )


def _validate_company_communication_atlas_gate(
    resolved_atlas: Path,
    norm_cache: dict[Path, str],
    raw_cache: dict[Path, str],
) -> tuple[list[str], list[str], int, dict[str, Any]]:
    """Gate 12: Verify analysis/company-communication-atlas.{json,md} & site/companies.html (100% exact-literal disk-verified quotes, >=10 provisional companies, >=2 SVGs, 0/18 promoted)."""
    gate12_errors: list[str] = []
    epistemic_errors: list[str] = []
    max_promoted = 0

    co_md_valid = False
    companies_count = 0
    themes_count = 0
    quotes_total = 0
    quotes_verified = 0
    quotes_failed = 0
    forbidden_count = 0
    companies_svgs_count = 0

    co_md_path = resolved_atlas / "analysis" / "company-communication-atlas.md"
    if not co_md_path.is_file():
        gate12_errors.append(f"missing Repo 1 analysis/company-communication-atlas.md: {co_md_path}")
    else:
        md_text = co_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in md_text:
            gate12_errors.append(
                "analysis/company-communication-atlas.md must reference 'transcript-backed-concrete-speaking-approaches.md'"
            )
        else:
            co_md_valid = True

    companies_html_path = resolved_atlas / "site" / REQUIRED_COMPANIES_PAGE
    if not companies_html_path.is_file():
        gate12_errors.append(f"missing Repo 1 site/{REQUIRED_COMPANIES_PAGE}: {companies_html_path}")
    else:
        companies_html_text = companies_html_path.read_text(encoding="utf-8")
        companies_svgs_count = companies_html_text.lower().count("<svg")
        if companies_svgs_count < EXPECTED_MIN_COMPANIES_SVGS:
            gate12_errors.append(
                f"site/{REQUIRED_COMPANIES_PAGE} expected >= {EXPECTED_MIN_COMPANIES_SVGS} inline <svg> illustrations, found {companies_svgs_count}"
            )
        if "provisional" not in companies_html_text.lower():
            msg = f"site/{REQUIRED_COMPANIES_PAGE} missing provisional epistemic notice"
            gate12_errors.append(msg)
            epistemic_errors.append(msg)

    co_json_path = resolved_atlas / "analysis" / "company-communication-atlas.json"
    if not co_json_path.is_file():
        gate12_errors.append(f"missing Repo 1 analysis/company-communication-atlas.json: {co_json_path}")
    else:
        try:
            co_data = _load_json(co_json_path)
        except json.JSONDecodeError as exc:
            gate12_errors.append(f"analysis/company-communication-atlas.json invalid JSON: {exc}")
            co_data = None

        if co_data is not None and not isinstance(co_data, dict):
            gate12_errors.append("analysis/company-communication-atlas.json top-level JSON must be an object")
        elif isinstance(co_data, dict):
            if co_data.get("epistemic_status") != "provisional":
                msg = (
                    "company-communication-atlas.json expected epistemic_status == 'provisional', "
                    f"found {co_data.get('epistemic_status')!r}"
                )
                gate12_errors.append(msg)
                epistemic_errors.append(msg)
            co_promoted = co_data.get("promoted_jobs")
            if isinstance(co_promoted, bool) or co_promoted != 0:
                msg = f"company-communication-atlas.json expected promoted_jobs == 0, found {co_promoted!r}"
                gate12_errors.append(msg)
                epistemic_errors.append(msg)
                if isinstance(co_promoted, int) and not isinstance(co_promoted, bool):
                    max_promoted = max(max_promoted, co_promoted)
            co_total_jobs = co_data.get("total_jobs")
            if isinstance(co_total_jobs, bool) or co_total_jobs != 18:
                msg = f"company-communication-atlas.json expected total_jobs == 18, found {co_total_jobs!r}"
                gate12_errors.append(msg)
                epistemic_errors.append(msg)

            forbidden_hits = find_forbidden_acoustic_keys(co_data)
            forbidden_count = len(forbidden_hits)
            if forbidden_hits:
                gate12_errors.append(
                    "company-communication-atlas.json contains forbidden pseudo-acoustic score keys: "
                    f"{forbidden_hits}"
                )

            trends = co_data.get("cross_company_trends")
            if not isinstance(trends, dict) or not trends:
                gate12_errors.append(
                    "company-communication-atlas.json missing non-empty 'cross_company_trends' object"
                )

            themes = co_data.get("themes")
            if not isinstance(themes, list) or not themes:
                gate12_errors.append(
                    "company-communication-atlas.json missing non-empty 'themes' list"
                )
            else:
                themes_count = len(themes)
                for t_idx, theme in enumerate(themes):
                    if not isinstance(theme, dict):
                        gate12_errors.append(
                            f"company-communication-atlas.json themes[{t_idx}] must be an object"
                        )
                        continue
                    subthemes = theme.get("subthemes")
                    if not isinstance(subthemes, list) or not subthemes:
                        t_id = str(theme.get("id") or f"theme_{t_idx}")
                        gate12_errors.append(
                            f"company-communication-atlas.json theme '{t_id}' missing non-empty 'subthemes' list"
                        )

            companies = co_data.get("companies")
            if not isinstance(companies, list) or len(companies) < EXPECTED_MIN_COMPANIES:
                gate12_errors.append(
                    f"company-communication-atlas.json expected >= {EXPECTED_MIN_COMPANIES} companies, "
                    f"found {len(companies) if isinstance(companies, list) else type(companies).__name__}"
                )
            else:
                companies_count = len(companies)
                for idx, comp in enumerate(companies):
                    if not isinstance(comp, dict):
                        gate12_errors.append(
                            f"company-communication-atlas.json companies[{idx}] must be an object"
                        )
                        continue
                    comp_id = str(comp.get("ticker") or comp.get("company") or f"company_{idx}")
                    if comp.get("epistemic_status") != "provisional":
                        msg = f"company-communication-atlas.json company '{comp_id}' must be provisional"
                        gate12_errors.append(msg)
                        epistemic_errors.append(msg)
                    comp_promoted = comp.get("promoted_jobs")
                    if isinstance(comp_promoted, bool) or comp_promoted != 0:
                        msg = (
                            f"company-communication-atlas.json company '{comp_id}' expected promoted_jobs == 0, "
                            f"found {comp_promoted!r}"
                        )
                        gate12_errors.append(msg)
                        epistemic_errors.append(msg)
                        if isinstance(comp_promoted, int) and not isinstance(comp_promoted, bool):
                            max_promoted = max(max_promoted, comp_promoted)

                    v_excerpts = comp.get("verified_excerpts")
                    if not isinstance(v_excerpts, list) or len(v_excerpts) < EXPECTED_MIN_COMPANY_QUOTES_PER_COMPANY:
                        gate12_errors.append(
                            f"company-communication-atlas.json company '{comp_id}' expected >= "
                            f"{EXPECTED_MIN_COMPANY_QUOTES_PER_COMPANY} verified_excerpts"
                        )
                        continue
                    for e_idx, ex in enumerate(v_excerpts):
                        quotes_total += 1
                        if not isinstance(ex, dict):
                            quotes_failed += 1
                            gate12_errors.append(
                                f"company-communication-atlas.json company '{comp_id}' verified_excerpts[{e_idx}] must be an object"
                            )
                            continue
                        ex_id = str(ex.get("id") or f"{comp_id}[{e_idx}]")
                        if ex.get("epistemic_status") != "provisional":
                            msg = f"company-communication-atlas.json excerpt '{ex_id}' must be provisional"
                            gate12_errors.append(msg)
                            epistemic_errors.append(msg)
                        source_url = ex.get("source_url")
                        if not isinstance(source_url, str) or not source_url.strip():
                            gate12_errors.append(
                                f"company-communication-atlas.json excerpt '{ex_id}' missing source_url"
                            )
                        filing_date = ex.get("filing_date")
                        if not isinstance(filing_date, str) or not filing_date.strip():
                            gate12_errors.append(
                                f"company-communication-atlas.json excerpt '{ex_id}' missing filing_date"
                            )
                        disk_path, path_err = _resolve_safe_path(resolved_atlas, ex.get("source_file"))
                        if path_err is not None or disk_path is None:
                            quotes_failed += 1
                            gate12_errors.append(
                                f"company-communication-atlas.json excerpt '{ex_id}' invalid source_file: {path_err}"
                            )
                            continue
                        quote = ex.get("quote")
                        if not isinstance(quote, str) or not quote.strip():
                            quotes_failed += 1
                            gate12_errors.append(
                                f"company-communication-atlas.json excerpt '{ex_id}' missing quote"
                            )
                            continue
                        if verify_verbatim_quote(
                            quote,
                            disk_path,
                            norm_cache,
                            verification_mode="exact_literal",
                            raw_cache=raw_cache,
                        ):
                            quotes_verified += 1
                        else:
                            quotes_failed += 1
                            gate12_errors.append(
                                f"company-communication-atlas.json excerpt '{ex_id}' failed exact-literal verbatim "
                                f"disk verification against {ex.get('source_file')!r}"
                            )

    integrity_rate = (quotes_verified / quotes_total) if quotes_total > 0 else 0.0
    if quotes_total == 0:
        gate12_errors.append("company-communication-atlas.json has 0 verified_excerpts")
    elif quotes_failed > 0:
        gate12_errors.append(
            f"company-communication-atlas.json verbatim integrity {integrity_rate * 100:.2f}% "
            f"({quotes_verified}/{quotes_total}) < 100.00%"
        )

    return (
        gate12_errors,
        epistemic_errors,
        max_promoted,
        {
            "company_atlas_companies_count": companies_count,
            "company_atlas_themes_count": themes_count,
            "company_atlas_quotes_total": quotes_total,
            "company_atlas_quotes_verified": quotes_verified,
            "company_atlas_quotes_failed": quotes_failed,
            "company_atlas_verbatim_integrity_rate": round(integrity_rate, 6),
            "company_atlas_forbidden_score_keys_found": forbidden_count,
            "company_atlas_md_valid": co_md_valid,
            "company_atlas_svgs_count": companies_svgs_count,
        },
    )


def run_benchmark(
    repo2_root: Path = ROOT,
    atlas_root: Path | None = None,
    *,
    require_sibling: bool = False,
    min_excerpts: int = 300,
    min_per_arena: int = 10,
    max_arena_share: float = 0.50,
    min_primary_excerpts: int = 60,
    min_youtube_excerpts: int = 100,
) -> dict[str, Any]:
    """Run all 12 fail-closed cross-repo benchmark gates and return a structured report."""
    resolved_atlas = atlas_root if atlas_root is not None else default_atlas_repo(repo2_root)
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    gate1_errors, repo2_job_ids = _validate_repo2_gate(repo2_root)

    # Graceful solo-CI skip when sibling Repo 1 is absent (unless --require-sibling)
    if not resolved_atlas.is_dir():
        sibling_errors: list[str] = []
        if require_sibling:
            sibling_errors.append(
                f"required sibling Repo 1 not found at {resolved_atlas} (--require-sibling enabled)"
            )
        all_errors = gate1_errors + sibling_errors
        passed = len(all_errors) == 0
        return {
            "schema_version": "1.0",
            "generated_at": timestamp,
            "epistemic_status": "provisional",
            "promoted_jobs": 0,
            "total_jobs": 18,
            "claim_boundary": CLAIM_BOUNDARY,
            "status": "passed_self_contained_only" if passed else "failed",
            "passed": passed,
            "skipped_sibling": True,
            "require_sibling": require_sibling,
            "repo2_root": str(repo2_root),
            "atlas_root": str(resolved_atlas),
            "gates": {
                "repo2_self_contained": {"passed": len(gate1_errors) == 0, "error_count": len(gate1_errors)},
                "cross_repo_contracts": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": len(sibling_errors)},
                "verbatim_quote_integrity": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "arena_and_corpus_balance": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "epistemic_guardrail": {"passed": len(gate1_errors) == 0 and not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "masterclass_verbatim_integrity": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "schema_26_sw_v18_lockstep": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "prosody_timing_atlas": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "transition_escalation_atlas": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "everyday_domains_pack": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "applied_domains_pack": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
                "company_communication_atlas": {"passed": not require_sibling, "skipped": not require_sibling, "error_count": 0},
            },
            "metrics": {
                "total_excerpts": 0,
                "verbatim_verified_count": 0,
                "verbatim_failed_count": 0,
                "verbatim_integrity_rate": None,
                "corpora_covered": 0,
                "missing_corpora": list(CANONICAL_CORPORA),
                "arenas_covered": 0,
                "missing_arenas": list(CANONICAL_ARENAS),
                "max_arena_share_observed": None,
                "primary_excerpts": 0,
                "youtube_excerpts": 0,
                "by_corpus": {},
                "by_arena": {},
                "disk_inventory": None,
                "promoted_jobs": 0,
                "masterclasses_count": 0,
                "masterclasses_by_portal": {},
                "masterclass_beats_total": 0,
                "masterclass_beats_verified": 0,
                "masterclass_beats_failed": 0,
                "masterclass_verbatim_integrity_rate": None,
                "studio_schema_version": None,
                "sw_cache_name": None,
                "studio_modules_present": [],
                "workbook_html_present": None,
                "domains_html_present": None,
                "roleplay_html_present": None,
                "companies_html_present": None,
                "domains_svg_count": 0,
                "companies_svg_count": 0,
                "schema_26_sw_v18_lockstep": None,
                "prosody_oyez_transcripts": 0,
                "prosody_youtube_transcripts": 0,
                "prosody_timestamped_transcripts": 0,
                "prosody_arenas_covered": 0,
                "prosody_untimed_portals_count": 0,
                "prosody_forbidden_score_keys_found": 0,
                "prosody_atlas_md_valid": None,
                "transition_transcripts_scanned": 0,
                "transition_corpora_covered": 0,
                "transition_arenas_covered": 0,
                "transition_total_transitions": 0,
                "transition_markov_rows_checked": 0,
                "transition_markov_rows_valid": 0,
                "transition_examples_total": 0,
                "transition_examples_verified": 0,
                "transition_examples_failed": 0,
                "transition_examples_integrity_rate": None,
                "transition_atlas_md_valid": None,
                "everyday_domains_count": 0,
                "everyday_domains_techniques_count": 0,
                "everyday_domains_links_total": 0,
                "everyday_domains_links_verified": 0,
                "everyday_domains_links_failed": 0,
                "everyday_domains_verbatim_integrity_rate": None,
                "everyday_domains_forbidden_score_keys_found": 0,
                "everyday_domains_md_valid": None,
                "everyday_domains_svgs_count": 0,
                "applied_domains_count": 0,
                "applied_domains_techniques_count": 0,
                "applied_domains_links_total": 0,
                "applied_domains_links_verified": 0,
                "applied_domains_links_failed": 0,
                "applied_domains_verbatim_integrity_rate": None,
                "applied_domains_forbidden_score_keys_found": 0,
                "applied_domains_md_valid": None,
                "applied_domains_svgs_count": 0,
                "applied_domains_roleplay_valid": None,
                "company_atlas_companies_count": 0,
                "company_atlas_themes_count": 0,
                "company_atlas_quotes_total": 0,
                "company_atlas_quotes_verified": 0,
                "company_atlas_quotes_failed": 0,
                "company_atlas_verbatim_integrity_rate": None,
                "company_atlas_forbidden_score_keys_found": 0,
                "company_atlas_md_valid": None,
                "company_atlas_svgs_count": 0,
            },
            "errors": all_errors,
        }

    # Gate 2: Cross-repo contract parity
    gate2_errors = validate_sibling_atlas(resolved_atlas, repo2_job_ids)

    # Gate 3, 4, 5: Verbatim quote integrity, Arena & Corpus balance, Epistemic guardrails
    gate3_errors: list[str] = []
    gate4_errors: list[str] = []
    gate5_errors: list[str] = []

    index_path = resolved_atlas / "analysis" / "evidence-search-index.json"
    excerpts: list[dict[str, Any]] = []
    index_data: dict[str, Any] = {}
    if not index_path.is_file():
        gate3_errors.append(f"missing Repo 1 evidence-search-index.json: {index_path}")
    else:
        raw_index = _load_json(index_path)
        if not isinstance(raw_index, dict):
            gate3_errors.append("evidence-search-index.json top-level JSON must be an object")
        else:
            index_data = raw_index
            raw_excerpts = index_data.get("excerpts")
            if not isinstance(raw_excerpts, list):
                gate3_errors.append("evidence-search-index.json 'excerpts' must be a list")
            else:
                excerpts = raw_excerpts

    total_excerpts = len(excerpts)
    if index_path.is_file() and total_excerpts < min_excerpts:
        gate3_errors.append(
            f"evidence-search-index.json expected >= {min_excerpts} excerpts, found {total_excerpts}"
        )

    seen_ids: set[str] = set()
    verbatim_verified = 0
    verbatim_failed = 0
    norm_cache: dict[Path, str] = {}
    raw_cache: dict[Path, str] = {}

    corpus_counts: Counter[str] = Counter()
    arena_counts: Counter[str] = Counter()
    source_type_counts: Counter[str] = Counter()
    non_provisional_excerpts: list[str] = []

    for idx, item in enumerate(excerpts):
        if not isinstance(item, dict):
            verbatim_failed += 1
            gate3_errors.append(f"excerpt[{idx}] is not a JSON object")
            continue

        ex_id = item.get("id")
        if not isinstance(ex_id, str) or not ex_id.strip():
            ex_id_label = f"excerpt[{idx}]"
            gate3_errors.append(f"{ex_id_label}: missing or empty excerpt id")
        else:
            ex_id_label = ex_id
            if ex_id in seen_ids:
                gate3_errors.append(f"{ex_id_label}: duplicate excerpt id")
            seen_ids.add(ex_id)

        quote = item.get("quote") if item.get("quote") is not None else item.get("excerpt")
        source_rel = item.get("source_file") if item.get("source_file") is not None else item.get("source_path")
        verification_mode = item.get("verification_mode")

        quote_ok = True
        if not isinstance(quote, str) or not quote.strip():
            quote_ok = False
            gate3_errors.append(f"{ex_id_label}: missing or empty quote")
        else:
            norm_quote = _normalize_ws(quote)
            if len(norm_quote) < 20 or len(norm_quote.split()) < 5:
                quote_ok = False
                gate3_errors.append(
                    f"{ex_id_label}: quote too short ({len(norm_quote)} chars, {len(norm_quote.split())} words; "
                    "require >= 20 chars and >= 5 words)"
                )

        disk_path, path_err = _resolve_safe_path(resolved_atlas, source_rel)
        if path_err is not None or disk_path is None:
            quote_ok = False
            gate3_errors.append(f"{ex_id_label} ({source_rel!r}): {path_err}")
        elif not disk_path.is_file():
            quote_ok = False
            gate3_errors.append(f"{ex_id_label} ({source_rel}): source transcript file does not exist on disk")
        elif quote_ok:
            matched = verify_verbatim_quote(
                quote,
                disk_path,
                norm_cache,
                verification_mode=verification_mode if isinstance(verification_mode, str) else None,
                raw_cache=raw_cache,
            )
            if not matched:
                quote_ok = False
                gate3_errors.append(
                    f"{ex_id_label} ({source_rel}): quote failed verbatim verification on disk"
                )

        if quote_ok:
            verbatim_verified += 1
        else:
            verbatim_failed += 1

        # Gate 4 tallies
        corpus_val = item.get("corpus") if item.get("corpus") is not None else item.get("corpus_id")
        arena_val = item.get("arena") if item.get("arena") is not None else item.get("arena_id")
        source_type_val = item.get("source_type")

        if isinstance(corpus_val, str) and corpus_val:
            corpus_counts[corpus_val] += 1
        if isinstance(arena_val, str) and arena_val:
            arena_counts[arena_val] += 1
        if isinstance(source_type_val, str) and source_type_val:
            source_type_counts[source_type_val] += 1

        # Gate 5 per-excerpt epistemic status
        ex_status = (
            item.get("epistemic_status")
            if item.get("epistemic_status") is not None
            else item.get("status")
        )
        if ex_status != "provisional":
            non_provisional_excerpts.append(f"{ex_id_label}={ex_status!r}")

    verbatim_integrity_rate = (verbatim_verified / total_excerpts) if total_excerpts > 0 else 0.0
    if total_excerpts > 0 and (verbatim_failed > 0 or verbatim_integrity_rate != 1.0):
        gate3_errors.append(
            f"verbatim_integrity_rate must be 1.0 (100%); observed {verbatim_verified}/{total_excerpts} "
            f"({verbatim_integrity_rate:.4f}), failed={verbatim_failed}"
        )

    # Gate 4: Arena & Corpus Balance + Repo 1 Disk Inventory
    missing_corpora = [c for c in CANONICAL_CORPORA if corpus_counts.get(c, 0) < 1]
    unknown_corpora = sorted(c for c in corpus_counts if c not in CANONICAL_CORPORA)
    corpora_covered = len(CANONICAL_CORPORA) - len(missing_corpora)
    if missing_corpora:
        gate4_errors.append(
            f"missing excerpts for {len(missing_corpora)} canonical corpora: {missing_corpora}"
        )
    if unknown_corpora:
        gate4_errors.append(f"unknown non-canonical corpus IDs in evidence index: {unknown_corpora}")

    missing_arenas = [a for a in CANONICAL_ARENAS if arena_counts.get(a, 0) < 1]
    under_floor_arenas = [
        f"{a}={arena_counts.get(a, 0)}"
        for a in CANONICAL_ARENAS
        if arena_counts.get(a, 0) < min_per_arena
    ]
    arenas_covered = len(CANONICAL_ARENAS) - len(missing_arenas)
    if missing_arenas:
        gate4_errors.append(f"missing canonical arenas: {missing_arenas}")
    if under_floor_arenas:
        gate4_errors.append(
            f"arenas below minimum {min_per_arena} excerpts: {under_floor_arenas}"
        )

    max_arena_share_observed = 0.0
    if total_excerpts > 0:
        for arena in CANONICAL_ARENAS:
            share = arena_counts.get(arena, 0) / total_excerpts
            if share > max_arena_share_observed:
                max_arena_share_observed = share
            if share > max_arena_share:
                gate4_errors.append(
                    f"arena '{arena}' share {share:.3f} exceeds max_arena_share {max_arena_share:.2f} "
                    f"({arena_counts.get(arena, 0)}/{total_excerpts})"
                )

    primary_excerpts = source_type_counts.get("primary", 0)
    youtube_excerpts = source_type_counts.get("youtube", 0)
    if primary_excerpts < min_primary_excerpts:
        gate4_errors.append(
            f"primary excerpts expected >= {min_primary_excerpts}, found {primary_excerpts}"
        )
    if youtube_excerpts < min_youtube_excerpts:
        gate4_errors.append(
            f"youtube excerpts expected >= {min_youtube_excerpts}, found {youtube_excerpts}"
        )

    disk_inventory = _inspect_disk_inventory(resolved_atlas)
    if disk_inventory["youtube_transcripts"] != EXPECTED_YOUTUBE_TRANSCRIPTS:
        gate4_errors.append(
            f"Repo 1 disk inventory expected {EXPECTED_YOUTUBE_TRANSCRIPTS} YouTube clean/*.txt transcripts "
            f"across {len(CANONICAL_YOUTUBE_CORPORA)} corpora, found {disk_inventory['youtube_transcripts']}"
        )
    if disk_inventory["youtube_corpora_present"] != len(CANONICAL_YOUTUBE_CORPORA):
        empty_yt = [c for c, n in disk_inventory["by_youtube_corpus"].items() if n == 0]
        gate4_errors.append(f"Repo 1 YouTube corpora missing clean/*.txt files on disk: {empty_yt}")
    if disk_inventory["portal_transcripts"] != EXPECTED_PORTAL_TRANSCRIPTS:
        gate4_errors.append(
            f"Repo 1 disk inventory expected {EXPECTED_PORTAL_TRANSCRIPTS} portal turns/*.json transcripts "
            f"across {len(CANONICAL_PORTAL_CORPORA)} portals, found {disk_inventory['portal_transcripts']}"
        )
    if disk_inventory["portal_corpora_present"] != len(CANONICAL_PORTAL_CORPORA):
        empty_portals = [p for p, n in disk_inventory["by_portal_corpus"].items() if n == 0]
        gate4_errors.append(f"Repo 1 portal corpora missing turns/*.json files on disk: {empty_portals}")

    # Gate 6: Primary-Source Masterclasses (8 masterclasses, 2/portal, Senate shrg, 100% verbatim)
    gate6_errors, mc_epistemic_errors, mc_max_promoted, mc_metrics = _validate_masterclasses_gate(
        resolved_atlas,
        norm_cache,
        raw_cache,
    )

    # Gate 7: Schema 2.5 + Service Worker v17 + Studio modules + workbook.html + domains.html (>=8 SVGs) + roleplay.html lockstep
    gate7_errors, lockstep_metrics = _validate_schema_and_sw_lockstep(resolved_atlas)

    # Gate 8: Prosody & Turn-Timing Atlas (analysis/prosody-timing-atlas.{json,md})
    (
        gate8_errors,
        prosody_epistemic_errors,
        prosody_max_promoted,
        prosody_metrics,
    ) = _validate_prosody_timing_atlas_gate(resolved_atlas)

    # Gate 9: Cross-Arena Move-Transition & Escalation Atlas (analysis/transition-escalation-atlas.{json,md})
    (
        gate9_errors,
        transition_epistemic_errors,
        transition_max_promoted,
        transition_metrics,
    ) = _validate_transition_escalation_atlas_gate(
        resolved_atlas,
        norm_cache,
        raw_cache,
    )

    # Gate 10: Everyday High-Stakes Domains Pack (analysis/everyday-domains-pack.{json,md} & site/domains.html)
    (
        gate10_errors,
        everyday_epistemic_errors,
        everyday_max_promoted,
        everyday_metrics,
    ) = _validate_everyday_domains_pack_gate(
        resolved_atlas,
        norm_cache,
        raw_cache,
    )

    # Gate 11: Applied High-Stakes Domains Pack & Partner Roleplay (analysis/applied-domains-pack.{json,md}, site/domains.html, site/roleplay.html)
    (
        gate11_errors,
        applied_epistemic_errors,
        applied_max_promoted,
        applied_metrics,
    ) = _validate_applied_domains_pack_gate(
        resolved_atlas,
        norm_cache,
        raw_cache,
    )

    # Gate 12: Company & Executive Communication Atlas (analysis/company-communication-atlas.{json,md}, site/companies.html)
    (
        gate12_errors,
        company_epistemic_errors,
        company_max_promoted,
        company_metrics,
    ) = _validate_company_communication_atlas_gate(
        resolved_atlas,
        norm_cache,
        raw_cache,
    )

    # Gate 5: Strict Epistemic Guardrail Gate (0/18 promoted, all provisional)
    observed_promoted_jobs = max(
        mc_max_promoted,
        prosody_max_promoted,
        transition_max_promoted,
        everyday_max_promoted,
        applied_max_promoted,
        company_max_promoted,
    )
    gate5_errors.extend(mc_epistemic_errors)
    gate5_errors.extend(prosody_epistemic_errors)
    gate5_errors.extend(transition_epistemic_errors)
    gate5_errors.extend(everyday_epistemic_errors)
    gate5_errors.extend(applied_epistemic_errors)
    gate5_errors.extend(company_epistemic_errors)
    if index_data:
        if index_data.get("epistemic_status") != "provisional":
            gate5_errors.append(
                "evidence-search-index.json expected epistemic_status == 'provisional', "
                f"found {index_data.get('epistemic_status')!r}"
            )
        idx_promoted = index_data.get("promoted_jobs")
        if isinstance(idx_promoted, bool) or idx_promoted != 0:
            gate5_errors.append(
                f"evidence-search-index.json expected promoted_jobs == 0, found {idx_promoted!r}"
            )
            if isinstance(idx_promoted, int) and not isinstance(idx_promoted, bool):
                observed_promoted_jobs = max(observed_promoted_jobs, idx_promoted)
        if "total_jobs" in index_data:
            idx_total_jobs = index_data.get("total_jobs")
            if isinstance(idx_total_jobs, bool) or idx_total_jobs != 18:
                gate5_errors.append(
                    f"evidence-search-index.json expected total_jobs == 18, found {idx_total_jobs!r}"
                )
    if non_provisional_excerpts:
        sample = non_provisional_excerpts[:10]
        gate5_errors.append(
            f"evidence-search-index.json has {len(non_provisional_excerpts)} non-provisional excerpts "
            f"(sample: {sample})"
        )

    studio_data_path = resolved_atlas / "site" / "studio-data.json"
    if studio_data_path.is_file():
        studio_data = _load_json(studio_data_path)
        studio_promoted = studio_data.get("counts", {}).get("promoted_jobs")
        if isinstance(studio_promoted, bool) or studio_promoted != 0:
            gate5_errors.append(
                f"studio-data.json expected counts.promoted_jobs == 0, found {studio_promoted!r}"
            )
            if isinstance(studio_promoted, int) and not isinstance(studio_promoted, bool):
                observed_promoted_jobs = max(observed_promoted_jobs, studio_promoted)
        studio_jobs = studio_data.get("communication_jobs", [])
        if isinstance(studio_jobs, list):
            bad_studio_jobs = [
                j.get("canonical_job")
                for j in studio_jobs
                if isinstance(j, dict) and j.get("status") != "provisional_not_validated"
            ]
            if bad_studio_jobs:
                gate5_errors.append(
                    "studio-data.json must keep all 18 communication_jobs at "
                    f"status == 'provisional_not_validated'; found: {bad_studio_jobs}"
                )
        campaign5_required_blocks = (
            "prosody_timing_atlas",
            "red_team_coach",
            "mastery_tracker",
        )
        for c5_key in campaign5_required_blocks:
            c5_obj = studio_data.get(c5_key)
            if not isinstance(c5_obj, dict):
                gate5_errors.append(
                    f"studio-data.json missing required Campaign 5 provisional block '{c5_key}'"
                )
            else:
                if c5_obj.get("epistemic_status") != "provisional":
                    gate5_errors.append(
                        f"studio-data.json {c5_key}.epistemic_status expected 'provisional', "
                        f"found {c5_obj.get('epistemic_status')!r}"
                    )
                c5_promoted = c5_obj.get("promoted_jobs")
                if isinstance(c5_promoted, bool) or c5_promoted != 0:
                    gate5_errors.append(
                        f"studio-data.json {c5_key}.promoted_jobs expected 0, found {c5_promoted!r}"
                    )
                    if isinstance(c5_promoted, int) and not isinstance(c5_promoted, bool):
                        observed_promoted_jobs = max(observed_promoted_jobs, c5_promoted)

        for c6_key in CAMPAIGN6_STUDIO_BLOCKS:
            c6_obj = studio_data.get(c6_key)
            if not isinstance(c6_obj, dict):
                gate5_errors.append(
                    f"studio-data.json missing required Campaign 6 provisional block '{c6_key}'"
                )
            else:
                if c6_obj.get("epistemic_status") != "provisional":
                    gate5_errors.append(
                        f"studio-data.json {c6_key}.epistemic_status expected 'provisional', "
                        f"found {c6_obj.get('epistemic_status')!r}"
                    )
                c6_promoted = c6_obj.get("promoted_jobs")
                if isinstance(c6_promoted, bool) or c6_promoted != 0:
                    gate5_errors.append(
                        f"studio-data.json {c6_key}.promoted_jobs expected 0, found {c6_promoted!r}"
                    )
                    if isinstance(c6_promoted, int) and not isinstance(c6_promoted, bool):
                        observed_promoted_jobs = max(observed_promoted_jobs, c6_promoted)
                c6_total = c6_obj.get("total_jobs")
                if isinstance(c6_total, bool) or c6_total != 18:
                    gate5_errors.append(
                        f"studio-data.json {c6_key}.total_jobs expected 18, found {c6_total!r}"
                    )

        for c8_key in CAMPAIGN8_STUDIO_BLOCKS:
            c8_obj = studio_data.get(c8_key)
            if not isinstance(c8_obj, dict):
                gate5_errors.append(
                    f"studio-data.json missing required Campaign 8 provisional block '{c8_key}'"
                )
            else:
                if c8_obj.get("epistemic_status") != "provisional":
                    gate5_errors.append(
                        f"studio-data.json {c8_key}.epistemic_status expected 'provisional', "
                        f"found {c8_obj.get('epistemic_status')!r}"
                    )
                c8_promoted = c8_obj.get("promoted_jobs")
                if isinstance(c8_promoted, bool) or c8_promoted != 0:
                    gate5_errors.append(
                        f"studio-data.json {c8_key}.promoted_jobs expected 0, found {c8_promoted!r}"
                    )
                    if isinstance(c8_promoted, int) and not isinstance(c8_promoted, bool):
                        observed_promoted_jobs = max(observed_promoted_jobs, c8_promoted)
                c8_total = c8_obj.get("total_jobs")
                if isinstance(c8_total, bool) or c8_total != 18:
                    gate5_errors.append(
                        f"studio-data.json {c8_key}.total_jobs expected 18, found {c8_total!r}"
                    )

        for c9_key in CAMPAIGN9_STUDIO_BLOCKS:
            c9_obj = studio_data.get(c9_key)
            if not isinstance(c9_obj, dict):
                gate5_errors.append(
                    f"studio-data.json missing required Campaign 9 provisional block '{c9_key}'"
                )
            else:
                if c9_obj.get("epistemic_status") != "provisional":
                    gate5_errors.append(
                        f"studio-data.json {c9_key}.epistemic_status expected 'provisional', "
                        f"found {c9_obj.get('epistemic_status')!r}"
                    )
                c9_promoted = c9_obj.get("promoted_jobs")
                if isinstance(c9_promoted, bool) or c9_promoted != 0:
                    gate5_errors.append(
                        f"studio-data.json {c9_key}.promoted_jobs expected 0, found {c9_promoted!r}"
                    )
                    if isinstance(c9_promoted, int) and not isinstance(c9_promoted, bool):
                        observed_promoted_jobs = max(observed_promoted_jobs, c9_promoted)
                c9_total = c9_obj.get("total_jobs")
                if isinstance(c9_total, bool) or c9_total != 18:
                    gate5_errors.append(
                        f"studio-data.json {c9_key}.total_jobs expected 18, found {c9_total!r}"
                    )

        for c10_key in CAMPAIGN10_STUDIO_BLOCKS:
            c10_obj = studio_data.get(c10_key)
            if not isinstance(c10_obj, dict):
                gate5_errors.append(
                    f"studio-data.json missing required Campaign 10 provisional block '{c10_key}'"
                )
            else:
                if c10_obj.get("epistemic_status") != "provisional":
                    gate5_errors.append(
                        f"studio-data.json {c10_key}.epistemic_status expected 'provisional', "
                        f"found {c10_obj.get('epistemic_status')!r}"
                    )
                c10_promoted = c10_obj.get("promoted_jobs")
                if isinstance(c10_promoted, bool) or c10_promoted != 0:
                    gate5_errors.append(
                        f"studio-data.json {c10_key}.promoted_jobs expected 0, found {c10_promoted!r}"
                    )
                    if isinstance(c10_promoted, int) and not isinstance(c10_promoted, bool):
                        observed_promoted_jobs = max(observed_promoted_jobs, c10_promoted)
                c10_total = c10_obj.get("total_jobs")
                if isinstance(c10_total, bool) or c10_total != 18:
                    gate5_errors.append(
                        f"studio-data.json {c10_key}.total_jobs expected 18, found {c10_total!r}"
                    )

        for meta_key in (
            "diagnostic_config",
            "speech_diagnostic",
            "evidence_search",
            "evidence_index",
            "evidence_search_index",
            "masterclasses",
            "masterclass_case_studies",
            "war_room",
            "war_room_brief",
            "war_room_briefs",
            "war_room_generator",
        ):
            meta_obj = studio_data.get(meta_key)
            if isinstance(meta_obj, dict):
                require_epistemic = meta_key.startswith(("masterclass", "war_room"))
                if "epistemic_status" in meta_obj or require_epistemic:
                    if meta_obj.get("epistemic_status") != "provisional":
                        gate5_errors.append(
                            f"studio-data.json {meta_key}.epistemic_status expected 'provisional', "
                            f"found {meta_obj.get('epistemic_status')!r}"
                        )
                if "promoted_jobs" in meta_obj:
                    meta_promoted = meta_obj.get("promoted_jobs")
                    if isinstance(meta_promoted, bool) or meta_promoted != 0:
                        gate5_errors.append(
                            f"studio-data.json {meta_key}.promoted_jobs expected 0, found {meta_promoted!r}"
                        )
                        if isinstance(meta_promoted, int) and not isinstance(meta_promoted, bool):
                            observed_promoted_jobs = max(observed_promoted_jobs, meta_promoted)
                for nested_key in ("masterclasses", "case_studies", "briefs"):
                    nested_list = meta_obj.get(nested_key)
                    if isinstance(nested_list, list):
                        bad_nested = [
                            item.get("id") or f"{nested_key}[{i}]"
                            for i, item in enumerate(nested_list)
                            if isinstance(item, dict)
                            and (
                                item.get("epistemic_status")
                                if item.get("epistemic_status") is not None
                                else item.get("status")
                            )
                            != "provisional"
                        ]
                        if bad_nested:
                            gate5_errors.append(
                                f"studio-data.json {meta_key}.{nested_key} has non-provisional entries: {bad_nested}"
                            )
            elif isinstance(meta_obj, list):
                bad_items = [
                    item.get("id") or f"{meta_key}[{i}]"
                    for i, item in enumerate(meta_obj)
                    if isinstance(item, dict)
                    and (
                        item.get("epistemic_status")
                        if item.get("epistemic_status") is not None
                        else item.get("status")
                    )
                    != "provisional"
                ]
                if bad_items:
                    gate5_errors.append(
                        f"studio-data.json {meta_key} has non-provisional entries: {bad_items}"
                    )

    promo_status_path = resolved_atlas / "analysis" / "promotion-status.json"
    if promo_status_path.is_file():
        promo_data = _load_json(promo_status_path)
        promo_promoted = promo_data.get("summary", {}).get("promoted_jobs")
        if isinstance(promo_promoted, bool) or promo_promoted != 0:
            gate5_errors.append(
                f"promotion-status.json expected summary.promoted_jobs == 0, found {promo_promoted!r}"
            )
            if isinstance(promo_promoted, int) and not isinstance(promo_promoted, bool):
                observed_promoted_jobs = max(observed_promoted_jobs, promo_promoted)
        promo_jobs = promo_data.get("jobs", [])
        if isinstance(promo_jobs, list):
            bad_promo_jobs = [
                j.get("canonical_job")
                for j in promo_jobs
                if isinstance(j, dict) and j.get("promotion_tier") != "provisional"
            ]
            if bad_promo_jobs:
                gate5_errors.append(
                    "promotion-status.json must keep all 18 jobs at promotion_tier == 'provisional'; "
                    f"found: {bad_promo_jobs}"
                )

    archetypes_path = resolved_atlas / "analysis" / "speaker-archetypes.json"
    if archetypes_path.is_file():
        arch_data = _load_json(archetypes_path)
        if isinstance(arch_data, dict):
            if arch_data.get("epistemic_status") != "provisional":
                gate5_errors.append(
                    "speaker-archetypes.json expected epistemic_status == 'provisional', "
                    f"found {arch_data.get('epistemic_status')!r}"
                )
            arch_promoted = arch_data.get("promoted_jobs")
            if isinstance(arch_promoted, bool) or arch_promoted != 0:
                gate5_errors.append(
                    f"speaker-archetypes.json expected promoted_jobs == 0, found {arch_promoted!r}"
                )
                if isinstance(arch_promoted, int) and not isinstance(arch_promoted, bool):
                    observed_promoted_jobs = max(observed_promoted_jobs, arch_promoted)

    all_errors = list(
        dict.fromkeys(
            gate1_errors
            + gate2_errors
            + gate3_errors
            + gate4_errors
            + gate5_errors
            + gate6_errors
            + gate7_errors
            + gate8_errors
            + gate9_errors
            + gate10_errors
            + gate11_errors
            + gate12_errors
        )
    )
    passed = len(all_errors) == 0

    return {
        "schema_version": "1.0",
        "generated_at": timestamp,
        "epistemic_status": "provisional",
        "promoted_jobs": observed_promoted_jobs,
        "total_jobs": 18,
        "claim_boundary": CLAIM_BOUNDARY,
        "status": "passed" if passed else "failed",
        "passed": passed,
        "skipped_sibling": False,
        "require_sibling": require_sibling,
        "repo2_root": str(repo2_root),
        "atlas_root": str(resolved_atlas),
        "gates": {
            "repo2_self_contained": {"passed": len(gate1_errors) == 0, "error_count": len(gate1_errors)},
            "cross_repo_contracts": {"passed": len(gate2_errors) == 0, "error_count": len(gate2_errors)},
            "verbatim_quote_integrity": {"passed": len(gate3_errors) == 0, "error_count": len(gate3_errors)},
            "arena_and_corpus_balance": {"passed": len(gate4_errors) == 0, "error_count": len(gate4_errors)},
            "epistemic_guardrail": {"passed": len(gate5_errors) == 0, "error_count": len(gate5_errors)},
            "masterclass_verbatim_integrity": {"passed": len(gate6_errors) == 0, "error_count": len(gate6_errors)},
            "schema_26_sw_v18_lockstep": {"passed": len(gate7_errors) == 0, "error_count": len(gate7_errors)},
            "prosody_timing_atlas": {"passed": len(gate8_errors) == 0, "error_count": len(gate8_errors)},
            "transition_escalation_atlas": {"passed": len(gate9_errors) == 0, "error_count": len(gate9_errors)},
            "everyday_domains_pack": {"passed": len(gate10_errors) == 0, "error_count": len(gate10_errors)},
            "applied_domains_pack": {"passed": len(gate11_errors) == 0, "error_count": len(gate11_errors)},
            "company_communication_atlas": {"passed": len(gate12_errors) == 0, "error_count": len(gate12_errors)},
        },
        "metrics": {
            "total_excerpts": total_excerpts,
            "verbatim_verified_count": verbatim_verified,
            "verbatim_failed_count": verbatim_failed,
            "verbatim_integrity_rate": round(verbatim_integrity_rate, 6),
            "corpora_covered": corpora_covered,
            "missing_corpora": missing_corpora,
            "arenas_covered": arenas_covered,
            "missing_arenas": missing_arenas,
            "max_arena_share_observed": round(max_arena_share_observed, 6),
            "primary_excerpts": primary_excerpts,
            "youtube_excerpts": youtube_excerpts,
            "by_corpus": {c: corpus_counts.get(c, 0) for c in CANONICAL_CORPORA},
            "by_arena": {a: arena_counts.get(a, 0) for a in CANONICAL_ARENAS},
            "disk_inventory": disk_inventory,
            "promoted_jobs": observed_promoted_jobs,
            **mc_metrics,
            **lockstep_metrics,
            **prosody_metrics,
            **transition_metrics,
            **everyday_metrics,
            **applied_metrics,
            **company_metrics,
        },
        "errors": all_errors,
    }


def _render_markdown_report(report: dict[str, Any]) -> str:
    metrics = report["metrics"]
    gates = report["gates"]
    disk = metrics.get("disk_inventory") or {}
    total_excerpts = metrics["total_excerpts"]

    lines = [
        "# Cross-Repo Benchmark & Validation Readiness Report",
        "",
        f"- **Generated at (UTC):** `{report['generated_at']}`",
        f"- **Overall status:** `{report['status']}` (`passed={report['passed']}`)",
        f"- **Epistemic status:** `{report['epistemic_status']}` (`{report['promoted_jobs']}/{report['total_jobs']}` communication jobs promoted)",
        f"- **Claim boundary:** {report['claim_boundary']}",
        "",
        "## 12 Fail-Closed Benchmark Gates",
        "",
        "| Gate | Status | Errors |",
        "|---|---|---|",
    ]
    for gate_name, gate_info in gates.items():
        if gate_info.get("skipped"):
            gate_status = "SKIPPED (solo-CI)"
        else:
            gate_status = "PASS" if gate_info["passed"] else "FAIL"
        lines.append(f"| `{gate_name}` | {gate_status} | {gate_info['error_count']} |")

    rate = metrics["verbatim_integrity_rate"]
    rate_display = f"{rate * 100:.2f}%" if isinstance(rate, (int, float)) else "N/A"
    mc_rate = metrics.get("masterclass_verbatim_integrity_rate")
    mc_rate_display = f"{mc_rate * 100:.2f}%" if isinstance(mc_rate, (int, float)) else "N/A"
    tr_rate = metrics.get("transition_examples_integrity_rate")
    tr_rate_display = f"{tr_rate * 100:.2f}%" if isinstance(tr_rate, (int, float)) else "N/A"
    ed_rate = metrics.get("everyday_domains_verbatim_integrity_rate")
    ed_rate_display = f"{ed_rate * 100:.2f}%" if isinstance(ed_rate, (int, float)) else "N/A"
    ap_rate = metrics.get("applied_domains_verbatim_integrity_rate")
    ap_rate_display = f"{ap_rate * 100:.2f}%" if isinstance(ap_rate, (int, float)) else "N/A"
    co_rate = metrics.get("company_atlas_verbatim_integrity_rate")
    co_rate_display = f"{co_rate * 100:.2f}%" if isinstance(co_rate, (int, float)) else "N/A"
    max_share = metrics["max_arena_share_observed"]
    max_share_display = f"{max_share * 100:.2f}%" if isinstance(max_share, (int, float)) else "N/A"
    schema_display = metrics.get("studio_schema_version") or "N/A"
    sw_display = metrics.get("sw_cache_name") or "N/A"
    studio_mods = metrics.get("studio_modules_present") or []
    studio_mods_display = ", ".join(f"`{m}`" for m in studio_mods) if studio_mods else "N/A"
    workbook_display = "present" if metrics.get("workbook_html_present") else "missing/N/A"
    domains_display = "present" if metrics.get("domains_html_present") else "missing/N/A"
    roleplay_display = "present" if metrics.get("roleplay_html_present") else "missing/N/A"
    companies_display = "present" if metrics.get("companies_html_present") else "missing/N/A"
    domains_svgs = metrics.get("domains_svg_count", 0)
    companies_svgs = metrics.get("companies_svg_count", 0)
    prosody_ts = metrics.get("prosody_timestamped_transcripts", 0)
    prosody_oyez = metrics.get("prosody_oyez_transcripts", 0)
    prosody_yt = metrics.get("prosody_youtube_transcripts", 0)
    prosody_arenas = metrics.get("prosody_arenas_covered", 0)
    prosody_forbidden = metrics.get("prosody_forbidden_score_keys_found", 0)
    tr_scanned = metrics.get("transition_transcripts_scanned", 0)
    tr_corpora = metrics.get("transition_corpora_covered", 0)
    tr_arenas = metrics.get("transition_arenas_covered", 0)
    tr_ex_ver = metrics.get("transition_examples_verified", 0)
    tr_ex_tot = metrics.get("transition_examples_total", 0)
    tr_rows_val = metrics.get("transition_markov_rows_valid", 0)
    tr_rows_chk = metrics.get("transition_markov_rows_checked", 0)
    ed_doms = metrics.get("everyday_domains_count", 0)
    ed_techs = metrics.get("everyday_domains_techniques_count", 0)
    ed_links_ver = metrics.get("everyday_domains_links_verified", 0)
    ed_links_tot = metrics.get("everyday_domains_links_total", 0)
    ed_forbidden = metrics.get("everyday_domains_forbidden_score_keys_found", 0)
    ap_doms = metrics.get("applied_domains_count", 0)
    ap_techs = metrics.get("applied_domains_techniques_count", 0)
    ap_links_ver = metrics.get("applied_domains_links_verified", 0)
    ap_links_tot = metrics.get("applied_domains_links_total", 0)
    ap_forbidden = metrics.get("applied_domains_forbidden_score_keys_found", 0)
    co_companies = metrics.get("company_atlas_companies_count", 0)
    co_themes = metrics.get("company_atlas_themes_count", 0)
    co_quotes_ver = metrics.get("company_atlas_quotes_verified", 0)
    co_quotes_tot = metrics.get("company_atlas_quotes_total", 0)
    co_forbidden = metrics.get("company_atlas_forbidden_score_keys_found", 0)

    lines.extend(
        [
            "",
            "## Key Metrics",
            "",
            "| Metric | Observed | Threshold / Target |",
            "|---|---|---|",
            f"| Total indexed excerpts | {total_excerpts} | >= 300 |",
            f"| Disk-verified verbatim excerpts | {metrics['verbatim_verified_count']}/{total_excerpts} ({rate_display}) | 100.00% (1.0) |",
            f"| Primary-source masterclasses | {metrics.get('masterclasses_count', 0)}/8 | 8 (2 per portal, Senate `shrg`) |",
            f"| Disk-verified masterclass beats | {metrics.get('masterclass_beats_verified', 0)}/{metrics.get('masterclass_beats_total', 0)} ({mc_rate_display}) | 100.00% (1.0) |",
            f"| Studio schema & SW lockstep | schema `{schema_display}` / `{sw_display}` ({studio_mods_display}; `workbook.html` {workbook_display}; `domains.html` {domains_display}, {domains_svgs} SVGs; `roleplay.html` {roleplay_display}; `companies.html` {companies_display}, {companies_svgs} SVGs) | schema `{EXPECTED_STUDIO_SCHEMA_VERSION}` / `{EXPECTED_SW_CACHE_NAME}` |",
            f"| Prosody & turn-timing atlas | {prosody_ts} ({prosody_oyez} Oyez + {prosody_yt} YouTube), {prosody_arenas}/4 arenas, {prosody_forbidden} fake score keys | >= 505 (25 + 480), 4/4 arenas, 0 fake keys |",
            f"| Move-transition & escalation atlas | {tr_scanned} transcripts, {tr_corpora}/18 corpora, {tr_arenas}/6 arenas, {tr_rows_val}/{tr_rows_chk} Markov rows, {tr_ex_ver}/{tr_ex_tot} verified examples ({tr_rate_display}) | 585 transcripts, 18/18 corpora, 6/6 arenas, 100.00% verified |",
            f"| Everyday high-stakes domains pack | {ed_doms}/4 domains, {ed_techs} techniques, {ed_links_ver}/{ed_links_tot} verified quotes ({ed_rate_display}), {domains_svgs} SVGs, {ed_forbidden} fake score keys | 4 domains, 16 techniques, 100.00% verified, >=8 SVGs, 0 fake keys |",
            f"| Applied high-stakes domains pack & roleplay | {ap_doms}/4 domains, {ap_techs} techniques, {ap_links_ver}/{ap_links_tot} verified quotes ({ap_rate_display}), {domains_svgs} SVGs, `roleplay.html` {roleplay_display}, {ap_forbidden} fake score keys | 4 domains, 16 techniques, 100.00% verified, >=8 SVGs, roleplay.html present, 0 fake keys |",
            f"| Company & executive communication atlas | {co_companies} companies, {co_themes} themes, {co_quotes_ver}/{co_quotes_tot} exact-literal verified quotes ({co_rate_display}), `companies.html` {companies_display} ({companies_svgs} SVGs), {co_forbidden} fake score keys | >=10 companies, 100.00% exact-literal verified, >=2 SVGs, 0 fake keys |",
            f"| Primary portal excerpts | {metrics['primary_excerpts']} | >= 60 |",
            f"| YouTube excerpts | {metrics['youtube_excerpts']} | >= 100 |",
            f"| Canonical corpora covered | {metrics['corpora_covered']}/18 | 18/18 |",
            f"| Canonical arenas covered | {metrics['arenas_covered']}/6 | 6/6 (each >= 10) |",
            f"| Maximum single-arena share | {max_share_display} | <= 50.00% |",
            f"| Repo 1 disk inventory | {disk.get('total_transcripts', 'N/A')} ({disk.get('youtube_transcripts', 'N/A')} YouTube + {disk.get('portal_transcripts', 'N/A')} primary) | 585 (480 + 105) |",
            f"| Promoted communication jobs | {metrics['promoted_jobs']}/18 | 0/18 (strict provisional) |",
            "",
            "## Arena Distribution",
            "",
            "| Arena | Excerpts | Share |",
            "|---|---|---|",
        ]
    )
    for arena in CANONICAL_ARENAS:
        count = metrics["by_arena"].get(arena, 0)
        share = (count / total_excerpts * 100.0) if total_excerpts > 0 else 0.0
        lines.append(f"| `{arena}` | {count} | {share:.2f}% |")

    lines.extend(
        [
            "",
            "## Corpus Distribution (18 Canonical Corpora)",
            "",
            "| Corpus | Excerpts |",
            "|---|---|",
        ]
    )
    for corpus in CANONICAL_CORPORA:
        count = metrics["by_corpus"].get(corpus, 0)
        lines.append(f"| `{corpus}` | {count} |")

    if report["errors"]:
        lines.extend(["", "## Errors", ""])
        for err in report["errors"]:
            lines.append(f"- {err}")

    lines.extend(
        [
            "",
            "## Verification Commands",
            "",
            "```bash",
            "python3 scripts/run_cross_repo_benchmark.py --require-sibling",
            "SPEAKING_ATLAS_REPO=/nonexistent python3 scripts/run_cross_repo_benchmark.py",
            "python3 scripts/validate_cross_repo_contracts.py",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def write_benchmark_reports(report: dict[str, Any], json_out: Path, md_out: Path) -> None:
    """Write structured JSON and Markdown benchmark reports to disk."""
    json_out.parent.mkdir(parents=True, exist_ok=True)
    md_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_out.write_text(_render_markdown_report(report), encoding="utf-8")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run the fail-closed Cross-Repo Benchmark & Validation Readiness suite "
            "(read-only by default; use --write-report to save JSON/MD reports)."
        )
    )
    parser.add_argument(
        "--atlas-repo",
        type=Path,
        default=None,
        help="Optional override path to speaking-humor-and-communication-concepts-research.",
    )
    parser.add_argument(
        "--require-sibling",
        action="store_true",
        help="Fail with exit code 1 if sibling speaking-humor-and-communication-concepts-research is absent.",
    )
    parser.add_argument(
        "--write-report",
        action="store_true",
        help="Write benchmark JSON and Markdown reports to --json-out and --md-out.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=DEFAULT_JSON_OUT,
        help=f"Output path for JSON benchmark report (default: {DEFAULT_JSON_OUT}).",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=DEFAULT_MD_OUT,
        help=f"Output path for Markdown benchmark report (default: {DEFAULT_MD_OUT}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        report = run_benchmark(
            ROOT,
            args.atlas_repo,
            require_sibling=args.require_sibling,
        )
    except json.JSONDecodeError as exc:
        print(f"ERROR: invalid JSON input during cross-repo benchmark: {exc}", file=sys.stderr)
        return 2

    if args.write_report:
        write_benchmark_reports(report, args.json_out, args.md_out)

    if not report["passed"]:
        for error in report["errors"]:
            print(f"ERROR: {error}")
        return 1

    if report["skipped_sibling"]:
        print(
            "cross-repo benchmark passed (self-contained Repo 2 mode: 18 provisional jobs, 0/18 promoted; "
            f"sibling Repo 1 not present at {report['atlas_root']}, sibling benchmark checks skipped)"
        )
    else:
        m = report["metrics"]
        disk = m["disk_inventory"]
        print(
            f"cross-repo benchmark PASSED (12/12 gates): {m['verbatim_verified_count']}/{m['total_excerpts']} "
            f"verbatim excerpts ({m['verbatim_integrity_rate'] * 100:.1f}%), "
            f"{m['masterclasses_count']}/8 masterclasses "
            f"({m['masterclass_beats_verified']}/{m['masterclass_beats_total']} beats, "
            f"{m['masterclass_verbatim_integrity_rate'] * 100:.1f}%), "
            f"schema {m['studio_schema_version']} / {m['sw_cache_name']} (+ workbook.html + domains.html + roleplay.html + companies.html), "
            f"everyday domains {m['everyday_domains_count']}/4 "
            f"({m['everyday_domains_links_verified']}/{m['everyday_domains_links_total']} verified quotes, "
            f"{m['everyday_domains_verbatim_integrity_rate'] * 100:.1f}%, {m['domains_svg_count']} SVGs), "
            f"applied domains {m['applied_domains_count']}/4 "
            f"({m['applied_domains_links_verified']}/{m['applied_domains_links_total']} verified quotes, "
            f"{m['applied_domains_verbatim_integrity_rate'] * 100:.1f}%, {m['domains_svg_count']} SVGs), "
            f"company atlas {m['company_atlas_companies_count']} companies / {m['company_atlas_themes_count']} themes "
            f"({m['company_atlas_quotes_verified']}/{m['company_atlas_quotes_total']} exact-literal verified quotes, "
            f"{m['company_atlas_verbatim_integrity_rate'] * 100:.1f}%, {m['companies_svg_count']} SVGs), "
            f"prosody atlas {m['prosody_timestamped_transcripts']} timestamped "
            f"({m['prosody_oyez_transcripts']} Oyez + {m['prosody_youtube_transcripts']} YouTube, "
            f"{m['prosody_arenas_covered']}/4 arenas), "
            f"transition atlas {m['transition_transcripts_scanned']} transcripts "
            f"({m['transition_examples_verified']}/{m['transition_examples_total']} verified examples, "
            f"{m['transition_examples_integrity_rate'] * 100:.1f}%), "
            f"{m['corpora_covered']}/18 corpora, {m['arenas_covered']}/6 arenas "
            f"(max share {m['max_arena_share_observed'] * 100:.1f}%), "
            f"{m['primary_excerpts']} primary + {m['youtube_excerpts']} YouTube, "
            f"{disk['total_transcripts']} disk transcripts ({disk['youtube_transcripts']} YouTube + "
            f"{disk['portal_transcripts']} primary), {m['promoted_jobs']}/18 jobs promoted (strict provisional)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
