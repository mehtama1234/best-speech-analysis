#!/usr/bin/env python3
"""Validate Campaign 4 cross-repo contracts between best-speech-analysis and speaking-humor-and-communication-concepts-research."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_STUDIO_SCHEMA_VERSION = "2.1"
EXPECTED_SW_CACHE_NAME = "speaking-practice-studio-v12"
SW_CACHE_NAME_RE = re.compile(r'CACHE_NAME\s*=\s*["\']([^"\']+)["\']')


def default_atlas_repo(repo2_root: Path = ROOT) -> Path:
    return Path(
        os.environ.get(
            "SPEAKING_ATLAS_REPO",
            str(repo2_root.parent / "speaking-humor-and-communication-concepts-research"),
        )
    )


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_repo2(repo2_root: Path = ROOT) -> tuple[list[str], set[str]]:
    """Validate self-contained Repo 2 invariants (18 provisional canonical jobs, 0/18 promoted)."""
    errors: list[str] = []
    shared_path = repo2_root / "research" / "shared-lesson-cards.json"
    readiness_path = repo2_root / "research" / "communication-job-promotion-readiness.json"

    shared_ids: set[str] = set()
    if not shared_path.is_file():
        errors.append(f"missing Repo 2 shared lesson cards: {shared_path}")
    else:
        shared = _load_json(shared_path)
        cards = shared.get("cards", [])
        shared_ids = {c.get("canonical_job") for c in cards if c.get("canonical_job")}
        if len(cards) != 18 or len(shared_ids) != 18:
            errors.append(
                f"shared-lesson-cards.json expected 18 unique canonical_job IDs, found {len(shared_ids)} across {len(cards)} cards"
            )
        non_provisional = [
            c.get("canonical_job")
            for c in cards
            if c.get("status") != "provisional_not_validated"
        ]
        if non_provisional:
            errors.append(
                f"shared-lesson-cards.json must keep all 18 jobs at status == 'provisional_not_validated'; found non-provisional: {non_provisional}"
            )

    if not readiness_path.is_file():
        errors.append(f"missing Repo 2 promotion readiness: {readiness_path}")
    else:
        readiness = _load_json(readiness_path)
        if readiness.get("promotion_ready_count") != 0:
            errors.append(
                f"communication-job-promotion-readiness.json expected promotion_ready_count == 0, found {readiness.get('promotion_ready_count')}"
            )
        readiness_cards = readiness.get("cards", [])
        readiness_ids = {c.get("canonical_job") for c in readiness_cards if c.get("canonical_job")}
        if len(readiness_ids) != 18:
            errors.append(
                f"communication-job-promotion-readiness.json expected 18 unique canonical_job IDs, found {len(readiness_ids)}"
            )
        if shared_ids and readiness_ids and shared_ids != readiness_ids:
            errors.append(
                "canonical_job IDs mismatch between shared-lesson-cards.json and communication-job-promotion-readiness.json"
            )

    return errors, shared_ids


def validate_sibling_atlas(atlas_root: Path, repo2_job_ids: set[str]) -> list[str]:
    """Validate full cross-repo parity against sibling speaking-humor-and-communication-concepts-research."""
    errors: list[str] = []

    studio_data_path = atlas_root / "site" / "studio-data.json"
    promo_status_path = atlas_root / "analysis" / "promotion-status.json"
    archetypes_path = atlas_root / "analysis" / "speaker-archetypes.json"
    masterclasses_path = atlas_root / "analysis" / "masterclass-case-studies.json"
    sw_path = atlas_root / "site" / "sw.js"

    studio_job_ids: set[str] = set()
    if not studio_data_path.is_file():
        errors.append(f"missing Repo 1 studio-data.json: {studio_data_path}")
    else:
        studio = _load_json(studio_data_path)
        if studio.get("schema_version") != EXPECTED_STUDIO_SCHEMA_VERSION:
            errors.append(
                f"Repo 1 studio-data.json expected schema_version '{EXPECTED_STUDIO_SCHEMA_VERSION}', "
                f"found {studio.get('schema_version')!r}"
            )
        counts = studio.get("counts", {})
        if (counts.get("primary_adversarial_transcripts") or 0) < 100:
            errors.append(
                f"Repo 1 studio-data.json expected primary_adversarial_transcripts >= 100, found {counts.get('primary_adversarial_transcripts')}"
            )
        if counts.get("speaker_archetypes") != 8:
            errors.append(
                f"Repo 1 studio-data.json expected speaker_archetypes == 8, found {counts.get('speaker_archetypes')}"
            )
        has_mc = "masterclasses" in counts
        has_mc_cs = "masterclass_case_studies" in counts
        if not has_mc and not has_mc_cs:
            errors.append(
                "Repo 1 studio-data.json expected counts.masterclasses == 8 "
                "(or counts.masterclass_case_studies == 8), found neither key"
            )
        else:
            if has_mc and counts.get("masterclasses") != 8:
                errors.append(
                    f"Repo 1 studio-data.json expected counts.masterclasses == 8, found {counts.get('masterclasses')!r}"
                )
            if has_mc_cs and counts.get("masterclass_case_studies") != 8:
                errors.append(
                    f"Repo 1 studio-data.json expected counts.masterclass_case_studies == 8, "
                    f"found {counts.get('masterclass_case_studies')!r}"
                )
        if (counts.get("evidence_search_excerpts") or 0) < 300:
            errors.append(
                f"Repo 1 studio-data.json expected evidence_search_excerpts >= 300, found {counts.get('evidence_search_excerpts')}"
            )
        if counts.get("promoted_jobs") != 0:
            errors.append(
                f"Repo 1 studio-data.json expected promoted_jobs == 0, found {counts.get('promoted_jobs')}"
            )
        studio_jobs = studio.get("communication_jobs", [])
        studio_job_ids = {j.get("canonical_job") for j in studio_jobs if j.get("canonical_job")}
        if len(studio_job_ids) != 18:
            errors.append(
                f"Repo 1 studio-data.json expected 18 unique canonical_job IDs, found {len(studio_job_ids)}"
            )
        if any(j.get("status") != "provisional_not_validated" for j in studio_jobs):
            errors.append(
                "Repo 1 studio-data.json must keep all 18 communication_jobs at status == 'provisional_not_validated'"
            )
        if repo2_job_ids and studio_job_ids and studio_job_ids != repo2_job_ids:
            errors.append(
                "canonical_job IDs mismatch between Repo 2 shared-lesson-cards.json and Repo 1 studio-data.json"
            )

    if not promo_status_path.is_file():
        errors.append(f"missing Repo 1 promotion-status.json: {promo_status_path}")
    else:
        promo = _load_json(promo_status_path)
        summary = promo.get("summary", {})
        if summary.get("total_jobs") != 18:
            errors.append(
                f"Repo 1 promotion-status.json expected total_jobs == 18, found {summary.get('total_jobs')}"
            )
        if summary.get("promoted_jobs") != 0:
            errors.append(
                f"Repo 1 promotion-status.json expected promoted_jobs == 0, found {summary.get('promoted_jobs')}"
            )
        promo_jobs = promo.get("jobs", [])
        promo_ids = {j.get("canonical_job") for j in promo_jobs if j.get("canonical_job")}
        if len(promo_ids) != 18:
            errors.append(
                f"Repo 1 promotion-status.json expected 18 unique canonical_job IDs, found {len(promo_ids)}"
            )
        if any(j.get("promotion_tier") != "provisional" for j in promo_jobs):
            errors.append(
                "Repo 1 promotion-status.json must keep all 18 jobs at promotion_tier == 'provisional'"
            )
        if repo2_job_ids and promo_ids and promo_ids != repo2_job_ids:
            errors.append(
                "canonical_job IDs mismatch between Repo 2 shared-lesson-cards.json and Repo 1 promotion-status.json"
            )

    if not archetypes_path.is_file():
        errors.append(f"missing Repo 1 speaker-archetypes.json: {archetypes_path}")
    else:
        arch = _load_json(archetypes_path)
        if arch.get("epistemic_status") != "provisional":
            errors.append(
                f"Repo 1 speaker-archetypes.json expected epistemic_status == 'provisional', found {arch.get('epistemic_status')!r}"
            )
        if arch.get("promoted_jobs") != 0:
            errors.append(
                f"Repo 1 speaker-archetypes.json expected promoted_jobs == 0, found {arch.get('promoted_jobs')}"
            )
        totals = arch.get("totals", {})
        if (totals.get("primary_transcripts") or 0) < 100:
            errors.append(
                f"Repo 1 speaker-archetypes.json expected primary_transcripts >= 100, found {totals.get('primary_transcripts')}"
            )
        if (totals.get("total_transcripts") or 0) < 580:
            errors.append(
                f"Repo 1 speaker-archetypes.json expected total_transcripts >= 580, found {totals.get('total_transcripts')}"
            )
        archetypes = arch.get("archetypes", [])
        if len(archetypes) != 8:
            errors.append(
                f"Repo 1 speaker-archetypes.json expected 8 archetypes, found {len(archetypes)}"
            )
        if any(a.get("status") != "provisional" for a in archetypes):
            errors.append(
                "Repo 1 speaker-archetypes.json must keep all 8 archetypes at status == 'provisional'"
            )

    if not masterclasses_path.is_file():
        errors.append(f"missing Repo 1 masterclass-case-studies.json: {masterclasses_path}")
    else:
        mc_data = _load_json(masterclasses_path)
        if mc_data.get("epistemic_status") != "provisional":
            errors.append(
                "Repo 1 masterclass-case-studies.json expected epistemic_status == 'provisional', "
                f"found {mc_data.get('epistemic_status')!r}"
            )
        mc_promoted = mc_data.get("promoted_jobs")
        if isinstance(mc_promoted, bool) or mc_promoted != 0:
            errors.append(
                f"Repo 1 masterclass-case-studies.json expected promoted_jobs == 0, found {mc_promoted!r}"
            )
        mc_list = mc_data.get("masterclasses")
        if mc_list is None:
            mc_list = mc_data.get("case_studies")
        if not isinstance(mc_list, list) or len(mc_list) != 8:
            found_len = len(mc_list) if isinstance(mc_list, list) else type(mc_list).__name__
            errors.append(
                f"Repo 1 masterclass-case-studies.json expected 8 masterclasses, found {found_len}"
            )
        else:
            non_prov_mc = [
                mc.get("id") or mc.get("case_study_id") or f"index_{idx}"
                for idx, mc in enumerate(mc_list)
                if not isinstance(mc, dict)
                or (
                    mc.get("epistemic_status")
                    if mc.get("epistemic_status") is not None
                    else mc.get("status")
                )
                != "provisional"
            ]
            if non_prov_mc:
                errors.append(
                    "Repo 1 masterclass-case-studies.json must keep all 8 masterclasses explicitly "
                    f"provisional; found non-provisional: {non_prov_mc}"
                )

    funnel_pages = [
        (atlas_root / "site" / "index.html", ("studio.html", "pilot-kit.html", "speaking-practice.html")),
        (atlas_root / "site" / "studio.html", ("index.html", "pilot-kit.html")),
        (atlas_root / "site" / "pilot-kit.html", ("index.html", "studio.html")),
    ]
    for page_path, required_hrefs in funnel_pages:
        if not page_path.is_file():
            errors.append(f"missing Repo 1 onboarding funnel page: {page_path}")
        else:
            html_text = page_path.read_text(encoding="utf-8")
            for href in required_hrefs:
                if href not in html_text:
                    errors.append(f"Repo 1 onboarding link '{href}' missing in {page_path.name}")

    if not sw_path.is_file():
        errors.append(f"missing Repo 1 service worker: {sw_path}")
    else:
        sw_text = sw_path.read_text(encoding="utf-8")
        sw_match = SW_CACHE_NAME_RE.search(sw_text)
        sw_cache_name = sw_match.group(1) if sw_match else None
        if sw_cache_name != EXPECTED_SW_CACHE_NAME:
            errors.append(
                f"Repo 1 site/sw.js expected CACHE_NAME '{EXPECTED_SW_CACHE_NAME}', found {sw_cache_name!r}"
            )

    return errors


def validate_contracts(
    repo2_root: Path = ROOT,
    atlas_root: Path | None = None,
) -> tuple[list[str], bool]:
    """Run Repo 2 validation and, if sibling Repo 1 exists, full cross-repo parity checks.

    Returns (errors, skipped_sibling).
    """
    errors, repo2_job_ids = validate_repo2(repo2_root)
    resolved_atlas = atlas_root if atlas_root is not None else default_atlas_repo(repo2_root)
    if not resolved_atlas.is_dir():
        return errors, True
    errors.extend(validate_sibling_atlas(resolved_atlas, repo2_job_ids))
    return errors, False


def main() -> int:
    atlas_root = default_atlas_repo(ROOT)
    errors, skipped_sibling = validate_contracts(ROOT, atlas_root)
    if errors:
        for error in errors:
            print(f"ERROR: {error}")
        return 1
    if skipped_sibling:
        print(
            f"cross-repo contracts valid (self-contained Repo 2 mode: 18 provisional jobs, 0/18 promoted; "
            f"sibling Repo 1 not present at {atlas_root}, sibling parity checks skipped)"
        )
    else:
        print(
            "cross-repo contracts valid: 18 canonical jobs (0/18 promoted), schema 2.1, SW v12, "
            ">=100 primary transcripts, >=300 evidence search excerpts, 8 provisional speaker archetypes, "
            "8 provisional masterclasses, and onboarding funnel links verified across both repos"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
