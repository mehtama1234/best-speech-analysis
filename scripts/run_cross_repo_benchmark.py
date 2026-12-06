#!/usr/bin/env python3
"""Fail-closed Cross-Repo Benchmark & Validation Readiness gate for Campaign 3 (Track 4).

Verifies:
1. Repo 2 self-contained invariants (18 provisional canonical jobs, 0/18 promoted, mobile lessons).
2. Cross-repo contract alignment against sibling speaking-humor-and-communication-concepts-research.
3. 100% verbatim quote integrity of all 300+ excerpts in analysis/evidence-search-index.json against disk transcripts.
4. 18-corpus & 6-arena balance plus Repo 1 585-transcript disk inventory (480 YouTube + 105 primary portals).
5. Strict 0/18 provisional epistemic guardrail across both repositories.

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
    default_atlas_repo,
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

DEFAULT_JSON_OUT = ROOT / "research" / "cross-repo-benchmark.json"
DEFAULT_MD_OUT = ROOT / "writeups" / "cross-repo-benchmark.md"

CLAIM_BOUNDARY = (
    "Provisional cross-repo benchmark verifying 100% verbatim quote integrity, 18-corpus / 6-arena balance, "
    "and 0/18 promoted communication jobs across best-speech-analysis and "
    "speaking-humor-and-communication-concepts-research. Descriptive readiness gate only until human "
    "reviewer, learner pilot, and blinded listener outcome gates close."
)


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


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
    """Run all 5 fail-closed cross-repo benchmark gates and return a structured report."""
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

    # Gate 5: Strict Epistemic Guardrail Gate (0/18 promoted, all provisional)
    observed_promoted_jobs = 0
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
        if "total_jobs" in index_data and index_data.get("total_jobs") != 18:
            gate5_errors.append(
                f"evidence-search-index.json expected total_jobs == 18, found {index_data.get('total_jobs')!r}"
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
        for meta_key in (
            "diagnostic_config",
            "speech_diagnostic",
            "evidence_search",
            "evidence_index",
            "evidence_search_index",
        ):
            meta_obj = studio_data.get(meta_key)
            if isinstance(meta_obj, dict) and "epistemic_status" in meta_obj:
                if meta_obj.get("epistemic_status") != "provisional":
                    gate5_errors.append(
                        f"studio-data.json {meta_key}.epistemic_status expected 'provisional', "
                        f"found {meta_obj.get('epistemic_status')!r}"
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

    all_errors = gate1_errors + gate2_errors + gate3_errors + gate4_errors + gate5_errors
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
        "## 5 Fail-Closed Benchmark Gates",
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
    max_share = metrics["max_arena_share_observed"]
    max_share_display = f"{max_share * 100:.2f}%" if isinstance(max_share, (int, float)) else "N/A"

    lines.extend(
        [
            "",
            "## Key Metrics",
            "",
            "| Metric | Observed | Threshold / Target |",
            "|---|---|---|",
            f"| Total indexed excerpts | {total_excerpts} | >= 300 |",
            f"| Disk-verified verbatim excerpts | {metrics['verbatim_verified_count']}/{total_excerpts} ({rate_display}) | 100.00% (1.0) |",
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
            f"cross-repo benchmark PASSED: {m['verbatim_verified_count']}/{m['total_excerpts']} "
            f"verbatim excerpts verified on disk ({m['verbatim_integrity_rate'] * 100:.1f}%), "
            f"{m['corpora_covered']}/18 corpora, {m['arenas_covered']}/6 arenas "
            f"(max share {m['max_arena_share_observed'] * 100:.1f}%), "
            f"{m['primary_excerpts']} primary + {m['youtube_excerpts']} YouTube, "
            f"{disk['total_transcripts']} disk transcripts ({disk['youtube_transcripts']} YouTube + "
            f"{disk['portal_transcripts']} primary), {m['promoted_jobs']}/18 jobs promoted (strict provisional)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
