#!/usr/bin/env python3
"""Validate Campaign 10 cross-repo contracts between best-speech-analysis and speaking-humor-and-communication-concepts-research."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_STUDIO_SCHEMA_VERSION = "2.6"
EXPECTED_SW_CACHE_NAME = "speaking-practice-studio-v18"
REQUIRED_STUDIO_MODULES: tuple[str, ...] = (
    "red-team-coach.js",
    "mastery-tracker.js",
    "teleprompter-coach.js",
)
REQUIRED_WORKBOOK_PAGE = "workbook.html"
REQUIRED_DOMAINS_PAGE = "domains.html"
REQUIRED_ROLEPLAY_PAGE = "roleplay.html"
REQUIRED_COMPANIES_PAGE = "companies.html"
EXPECTED_EVERYDAY_DOMAINS = 4
EXPECTED_APPLIED_DOMAINS = 4
EXPECTED_MIN_DOMAINS_SVGS = 8
EXPECTED_MIN_COMPANIES = 10
EXPECTED_MIN_COMPANIES_SVGS = 2
EXPECTED_MIN_COMPANY_QUOTES_PER_COMPANY = 2
CAMPAIGN6_STUDIO_BLOCKS: tuple[str, ...] = (
    "transition_escalation_atlas",
    "teleprompter_coach",
    "field_workbook",
)
CAMPAIGN8_STUDIO_BLOCKS: tuple[str, ...] = (
    "everyday_domains_pack",
)
CAMPAIGN9_STUDIO_BLOCKS: tuple[str, ...] = (
    "applied_domains_pack",
)
CAMPAIGN10_STUDIO_BLOCKS: tuple[str, ...] = (
    "company_communication_atlas",
)
REQUIRED_TIMESTAMPED_ARENAS: tuple[str, ...] = (
    "courtroom_cross_exam",
    "motivational_keynote",
    "executive_qa",
    "standup_storytelling",
)
FORBIDDEN_ACOUSTIC_SCORE_KEYS: tuple[str, ...] = (
    "confidence_score",
    "charisma_score",
    "persuasion_score",
    "authority_score",
    "warmth_score",
)
EXPECTED_MIN_OYEZ_TRANSCRIPTS = 25
EXPECTED_MIN_YOUTUBE_TRANSCRIPTS = 480
EXPECTED_MIN_TIMESTAMPED_TRANSCRIPTS = 505
EXPECTED_TRANSITION_ATLAS_TRANSCRIPTS = 585
EXPECTED_TRANSITION_ATLAS_ARENAS = 6
EXPECTED_TRANSITION_ATLAS_CORPORA = 18
MARKOV_ROW_SUM_TOLERANCE = 1e-2

SW_CACHE_NAME_RE = re.compile(r'CACHE_NAME\s*=\s*["\']([^"\']+)["\']')
SW_PRECACHE_BLOCK_RE = re.compile(r"PRECACHE_URLS\s*=\s*\[(.*?)\]", re.DOTALL)
SW_STRING_LITERAL_RE = re.compile(r'["\']([^"\']+)["\']')


def default_atlas_repo(repo2_root: Path = ROOT) -> Path:
    return Path(
        os.environ.get(
            "SPEAKING_ATLAS_REPO",
            str(repo2_root.parent / "speaking-humor-and-communication-concepts-research"),
        )
    )


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def extract_sw_precache_urls(sw_text: str) -> set[str] | None:
    """Extract string literals from PRECACHE_URLS in site/sw.js, or None if missing."""
    match = SW_PRECACHE_BLOCK_RE.search(sw_text)
    if not match:
        return None
    return set(SW_STRING_LITERAL_RE.findall(match.group(1)))


def find_forbidden_acoustic_keys(obj: Any, prefix: str = "") -> list[str]:
    """Recursively scan JSON-like structures for forbidden pseudo-acoustic score keys."""
    found: list[str] = []
    forbidden = set(FORBIDDEN_ACOUSTIC_SCORE_KEYS)
    if isinstance(obj, dict):
        for key, value in obj.items():
            key_str = str(key)
            path = f"{prefix}.{key_str}" if prefix else key_str
            if key_str.lower() in forbidden:
                found.append(path)
            found.extend(find_forbidden_acoustic_keys(value, path))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            found.extend(find_forbidden_acoustic_keys(item, f"{prefix}[{idx}]"))
    return found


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
        promo_ready_count = readiness.get("promotion_ready_count")
        if isinstance(promo_ready_count, bool) or promo_ready_count != 0:
            errors.append(
                f"communication-job-promotion-readiness.json expected promotion_ready_count == 0, found {promo_ready_count!r}"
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
        studio_promoted = counts.get("promoted_jobs")
        if isinstance(studio_promoted, bool) or studio_promoted != 0:
            errors.append(
                f"Repo 1 studio-data.json expected promoted_jobs == 0, found {studio_promoted!r}"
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
        for c6_key in CAMPAIGN6_STUDIO_BLOCKS:
            c6_obj = studio.get(c6_key)
            if not isinstance(c6_obj, dict):
                errors.append(
                    f"Repo 1 studio-data.json missing required Campaign 6 block '{c6_key}'"
                )
            else:
                if c6_obj.get("epistemic_status") != "provisional":
                    errors.append(
                        f"Repo 1 studio-data.json {c6_key}.epistemic_status expected 'provisional', "
                        f"found {c6_obj.get('epistemic_status')!r}"
                    )
                c6_promoted = c6_obj.get("promoted_jobs")
                if isinstance(c6_promoted, bool) or c6_promoted != 0:
                    errors.append(
                        f"Repo 1 studio-data.json {c6_key}.promoted_jobs expected 0, found {c6_promoted!r}"
                    )
                c6_total = c6_obj.get("total_jobs")
                if isinstance(c6_total, bool) or c6_total != 18:
                    errors.append(
                        f"Repo 1 studio-data.json {c6_key}.total_jobs expected 18, found {c6_total!r}"
                    )
        for c8_key in CAMPAIGN8_STUDIO_BLOCKS:
            c8_obj = studio.get(c8_key)
            if not isinstance(c8_obj, dict):
                errors.append(
                    f"Repo 1 studio-data.json missing required Campaign 8 block '{c8_key}'"
                )
            else:
                if c8_obj.get("epistemic_status") != "provisional":
                    errors.append(
                        f"Repo 1 studio-data.json {c8_key}.epistemic_status expected 'provisional', "
                        f"found {c8_obj.get('epistemic_status')!r}"
                    )
                c8_promoted = c8_obj.get("promoted_jobs")
                if isinstance(c8_promoted, bool) or c8_promoted != 0:
                    errors.append(
                        f"Repo 1 studio-data.json {c8_key}.promoted_jobs expected 0, found {c8_promoted!r}"
                    )
                c8_total = c8_obj.get("total_jobs")
                if isinstance(c8_total, bool) or c8_total != 18:
                    errors.append(
                        f"Repo 1 studio-data.json {c8_key}.total_jobs expected 18, found {c8_total!r}"
                    )
                c8_domains = c8_obj.get("domains")
                if not isinstance(c8_domains, list) or len(c8_domains) != EXPECTED_EVERYDAY_DOMAINS:
                    errors.append(
                        f"Repo 1 studio-data.json {c8_key}.domains expected {EXPECTED_EVERYDAY_DOMAINS} domains, "
                        f"found {len(c8_domains) if isinstance(c8_domains, list) else type(c8_domains).__name__}"
                    )
                c8_ratio = (c8_obj.get("totals") or {}).get("disk_verified_ratio") if isinstance(c8_obj.get("totals"), dict) else None
                if isinstance(c8_ratio, bool) or not isinstance(c8_ratio, (int, float)) or float(c8_ratio) != 1.0:
                    errors.append(
                        f"Repo 1 studio-data.json {c8_key}.totals.disk_verified_ratio expected 1.0, found {c8_ratio!r}"
                    )
        for c9_key in CAMPAIGN9_STUDIO_BLOCKS:
            c9_obj = studio.get(c9_key)
            if not isinstance(c9_obj, dict):
                errors.append(
                    f"Repo 1 studio-data.json missing required Campaign 9 block '{c9_key}'"
                )
            else:
                if c9_obj.get("epistemic_status") != "provisional":
                    errors.append(
                        f"Repo 1 studio-data.json {c9_key}.epistemic_status expected 'provisional', "
                        f"found {c9_obj.get('epistemic_status')!r}"
                    )
                c9_promoted = c9_obj.get("promoted_jobs")
                if isinstance(c9_promoted, bool) or c9_promoted != 0:
                    errors.append(
                        f"Repo 1 studio-data.json {c9_key}.promoted_jobs expected 0, found {c9_promoted!r}"
                    )
                c9_total = c9_obj.get("total_jobs")
                if isinstance(c9_total, bool) or c9_total != 18:
                    errors.append(
                        f"Repo 1 studio-data.json {c9_key}.total_jobs expected 18, found {c9_total!r}"
                    )
                c9_domains = c9_obj.get("domains")
                if not isinstance(c9_domains, list) or len(c9_domains) != EXPECTED_APPLIED_DOMAINS:
                    errors.append(
                        f"Repo 1 studio-data.json {c9_key}.domains expected {EXPECTED_APPLIED_DOMAINS} domains, "
                        f"found {len(c9_domains) if isinstance(c9_domains, list) else type(c9_domains).__name__}"
                    )
                c9_ratio = (c9_obj.get("totals") or {}).get("disk_verified_ratio") if isinstance(c9_obj.get("totals"), dict) else None
                if isinstance(c9_ratio, bool) or not isinstance(c9_ratio, (int, float)) or float(c9_ratio) != 1.0:
                    errors.append(
                        f"Repo 1 studio-data.json {c9_key}.totals.disk_verified_ratio expected 1.0, found {c9_ratio!r}"
                    )
        for c10_key in CAMPAIGN10_STUDIO_BLOCKS:
            c10_obj = studio.get(c10_key)
            if not isinstance(c10_obj, dict):
                errors.append(
                    f"Repo 1 studio-data.json missing required Campaign 10 block '{c10_key}'"
                )
            else:
                if c10_obj.get("epistemic_status") != "provisional":
                    errors.append(
                        f"Repo 1 studio-data.json {c10_key}.epistemic_status expected 'provisional', "
                        f"found {c10_obj.get('epistemic_status')!r}"
                    )
                c10_promoted = c10_obj.get("promoted_jobs")
                if isinstance(c10_promoted, bool) or c10_promoted != 0:
                    errors.append(
                        f"Repo 1 studio-data.json {c10_key}.promoted_jobs expected 0, found {c10_promoted!r}"
                    )
                c10_total = c10_obj.get("total_jobs")
                if isinstance(c10_total, bool) or c10_total != 18:
                    errors.append(
                        f"Repo 1 studio-data.json {c10_key}.total_jobs expected 18, found {c10_total!r}"
                    )
                c10_companies = c10_obj.get("companies")
                if not isinstance(c10_companies, list) or len(c10_companies) < EXPECTED_MIN_COMPANIES:
                    errors.append(
                        f"Repo 1 studio-data.json {c10_key}.companies expected >= {EXPECTED_MIN_COMPANIES} companies, "
                        f"found {len(c10_companies) if isinstance(c10_companies, list) else type(c10_companies).__name__}"
                    )
                c10_ratio = (c10_obj.get("totals") or {}).get("disk_verified_ratio") if isinstance(c10_obj.get("totals"), dict) else None
                if isinstance(c10_ratio, bool) or not isinstance(c10_ratio, (int, float)) or float(c10_ratio) != 1.0:
                    errors.append(
                        f"Repo 1 studio-data.json {c10_key}.totals.disk_verified_ratio expected 1.0, found {c10_ratio!r}"
                    )
        studio_forbidden_hits = find_forbidden_acoustic_keys(studio)
        if studio_forbidden_hits:
            errors.append(
                "Repo 1 studio-data.json contains forbidden pseudo-acoustic score keys: "
                f"{studio_forbidden_hits}"
            )

    if not promo_status_path.is_file():
        errors.append(f"missing Repo 1 promotion-status.json: {promo_status_path}")
    else:
        promo = _load_json(promo_status_path)
        summary = promo.get("summary", {})
        promo_total = summary.get("total_jobs")
        if isinstance(promo_total, bool) or promo_total != 18:
            errors.append(
                f"Repo 1 promotion-status.json expected total_jobs == 18, found {promo_total!r}"
            )
        promo_promoted = summary.get("promoted_jobs")
        if isinstance(promo_promoted, bool) or promo_promoted != 0:
            errors.append(
                f"Repo 1 promotion-status.json expected promoted_jobs == 0, found {promo_promoted!r}"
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
        arch_promoted = arch.get("promoted_jobs")
        if isinstance(arch_promoted, bool) or arch_promoted != 0:
            errors.append(
                f"Repo 1 speaker-archetypes.json expected promoted_jobs == 0, found {arch_promoted!r}"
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
        (
            atlas_root / "site" / "index.html",
            ("studio.html", "pilot-kit.html", "speaking-practice.html", REQUIRED_WORKBOOK_PAGE, REQUIRED_DOMAINS_PAGE, REQUIRED_ROLEPLAY_PAGE, REQUIRED_COMPANIES_PAGE),
        ),
        (
            atlas_root / "site" / "studio.html",
            ("index.html", "pilot-kit.html", REQUIRED_WORKBOOK_PAGE, REQUIRED_DOMAINS_PAGE, REQUIRED_ROLEPLAY_PAGE, REQUIRED_COMPANIES_PAGE),
        ),
        (atlas_root / "site" / "pilot-kit.html", ("index.html", "studio.html")),
    ]
    studio_html_text: str | None = None
    for page_path, required_hrefs in funnel_pages:
        if not page_path.is_file():
            errors.append(f"missing Repo 1 onboarding funnel page: {page_path}")
        else:
            html_text = page_path.read_text(encoding="utf-8")
            if page_path.name == "studio.html":
                studio_html_text = html_text
            for href in required_hrefs:
                if href not in html_text:
                    errors.append(f"Repo 1 onboarding link '{href}' missing in {page_path.name}")

    # Validate Campaign 6 standalone Offline Field Workbook (site/workbook.html)
    workbook_path = atlas_root / "site" / REQUIRED_WORKBOOK_PAGE
    if not workbook_path.is_file():
        errors.append(f"missing Repo 1 offline field workbook: {workbook_path}")
    else:
        workbook_html = workbook_path.read_text(encoding="utf-8")
        if "@media print" not in workbook_html:
            errors.append(
                f"Repo 1 site/{REQUIRED_WORKBOOK_PAGE} missing '@media print' print-ready layout"
            )
        if "provisional" not in workbook_html.lower():
            errors.append(
                f"Repo 1 site/{REQUIRED_WORKBOOK_PAGE} missing provisional epistemic notice"
            )

    # Validate Campaign 8 & 9 standalone Illustrated Domains Showcase (site/domains.html)
    domains_page_path = atlas_root / "site" / REQUIRED_DOMAINS_PAGE
    if not domains_page_path.is_file():
        errors.append(f"missing Repo 1 domains showcase page: {domains_page_path}")
    else:
        domains_html = domains_page_path.read_text(encoding="utf-8")
        if "provisional" not in domains_html.lower():
            errors.append(
                f"Repo 1 site/{REQUIRED_DOMAINS_PAGE} missing provisional epistemic notice"
            )
        svg_count = domains_html.lower().count("<svg")
        if svg_count < EXPECTED_MIN_DOMAINS_SVGS:
            errors.append(
                f"Repo 1 site/{REQUIRED_DOMAINS_PAGE} expected >= {EXPECTED_MIN_DOMAINS_SVGS} inline <svg> illustrations, found {svg_count}"
            )

    # Validate Campaign 9 standalone Live 2-Person Partner Roleplay Mode (site/roleplay.html)
    roleplay_page_path = atlas_root / "site" / REQUIRED_ROLEPLAY_PAGE
    if not roleplay_page_path.is_file():
        errors.append(f"missing Repo 1 partner roleplay page: {roleplay_page_path}")
    else:
        roleplay_html = roleplay_page_path.read_text(encoding="utf-8")
        roleplay_lower = roleplay_html.lower()
        if "provisional" not in roleplay_lower:
            errors.append(
                f"Repo 1 site/{REQUIRED_ROLEPLAY_PAGE} missing provisional epistemic notice"
            )
        if "roleplay" not in roleplay_lower:
            errors.append(
                f"Repo 1 site/{REQUIRED_ROLEPLAY_PAGE} missing roleplay mode markers"
            )
        if "observer" not in roleplay_lower or "scorecard" not in roleplay_lower:
            errors.append(
                f"Repo 1 site/{REQUIRED_ROLEPLAY_PAGE} missing observer scorecard markers"
            )

    # Validate Campaign 10 standalone Company & Executive Communication Atlas (site/companies.html)
    companies_page_path = atlas_root / "site" / REQUIRED_COMPANIES_PAGE
    if not companies_page_path.is_file():
        errors.append(f"missing Repo 1 company communication atlas page: {companies_page_path}")
    else:
        companies_html = companies_page_path.read_text(encoding="utf-8")
        if "provisional" not in companies_html.lower():
            errors.append(
                f"Repo 1 site/{REQUIRED_COMPANIES_PAGE} missing provisional epistemic notice"
            )
        companies_svg_count = companies_html.lower().count("<svg")
        if companies_svg_count < EXPECTED_MIN_COMPANIES_SVGS:
            errors.append(
                f"Repo 1 site/{REQUIRED_COMPANIES_PAGE} expected >= {EXPECTED_MIN_COMPANIES_SVGS} inline <svg> illustrations, found {companies_svg_count}"
            )

    # Validate Campaign 5 & 6 Studio modules on disk and referenced in site/studio.html
    for module_name in REQUIRED_STUDIO_MODULES:
        module_path = atlas_root / "site" / module_name
        if not module_path.is_file():
            errors.append(f"missing Repo 1 Studio module on disk: {module_path}")
        if studio_html_text is not None and module_name not in studio_html_text:
            errors.append(f"Repo 1 Studio module '{module_name}' not referenced in site/studio.html")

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
        precache_urls = extract_sw_precache_urls(sw_text)
        if precache_urls is None:
            errors.append("Repo 1 site/sw.js missing PRECACHE_URLS array")
        else:
            for module_name in REQUIRED_STUDIO_MODULES:
                if f"./{module_name}" not in precache_urls and module_name not in precache_urls:
                    errors.append(
                        f"Repo 1 site/sw.js PRECACHE_URLS missing Studio module './{module_name}'"
                    )
            if (
                f"./{REQUIRED_WORKBOOK_PAGE}" not in precache_urls
                and REQUIRED_WORKBOOK_PAGE not in precache_urls
            ):
                errors.append(
                    f"Repo 1 site/sw.js PRECACHE_URLS missing workbook page './{REQUIRED_WORKBOOK_PAGE}'"
                )
            if (
                f"./{REQUIRED_DOMAINS_PAGE}" not in precache_urls
                and REQUIRED_DOMAINS_PAGE not in precache_urls
            ):
                errors.append(
                    f"Repo 1 site/sw.js PRECACHE_URLS missing domains page './{REQUIRED_DOMAINS_PAGE}'"
                )
            if (
                f"./{REQUIRED_ROLEPLAY_PAGE}" not in precache_urls
                and REQUIRED_ROLEPLAY_PAGE not in precache_urls
            ):
                errors.append(
                    f"Repo 1 site/sw.js PRECACHE_URLS missing roleplay page './{REQUIRED_ROLEPLAY_PAGE}'"
                )
            if (
                f"./{REQUIRED_COMPANIES_PAGE}" not in precache_urls
                and REQUIRED_COMPANIES_PAGE not in precache_urls
            ):
                errors.append(
                    f"Repo 1 site/sw.js PRECACHE_URLS missing companies page './{REQUIRED_COMPANIES_PAGE}'"
                )

    # Validate Campaign 5 analysis/prosody-timing-atlas.json
    prosody_path = atlas_root / "analysis" / "prosody-timing-atlas.json"
    if not prosody_path.is_file():
        errors.append(f"missing Repo 1 prosody-timing-atlas.json: {prosody_path}")
    else:
        try:
            prosody = _load_json(prosody_path)
        except json.JSONDecodeError as exc:
            errors.append(f"Repo 1 prosody-timing-atlas.json invalid JSON: {exc}")
            prosody = None

        if prosody is not None and not isinstance(prosody, dict):
            errors.append("Repo 1 prosody-timing-atlas.json top-level JSON must be an object")
        elif isinstance(prosody, dict):
            if prosody.get("epistemic_status") != "provisional":
                errors.append(
                    "Repo 1 prosody-timing-atlas.json expected epistemic_status == 'provisional', "
                    f"found {prosody.get('epistemic_status')!r}"
                )
            p_promoted = prosody.get("promoted_jobs")
            if isinstance(p_promoted, bool) or p_promoted != 0:
                errors.append(
                    f"Repo 1 prosody-timing-atlas.json expected promoted_jobs == 0, found {p_promoted!r}"
                )
            p_total_jobs = prosody.get("total_jobs")
            if isinstance(p_total_jobs, bool) or p_total_jobs != 18:
                errors.append(
                    f"Repo 1 prosody-timing-atlas.json expected total_jobs == 18, found {p_total_jobs!r}"
                )

            p_totals = prosody.get("totals")
            if not isinstance(p_totals, dict):
                errors.append("Repo 1 prosody-timing-atlas.json missing 'totals' object")
            else:
                oyez_n = p_totals.get("oyez_transcripts")
                if isinstance(oyez_n, bool) or not isinstance(oyez_n, int) or oyez_n < EXPECTED_MIN_OYEZ_TRANSCRIPTS:
                    errors.append(
                        f"Repo 1 prosody-timing-atlas.json expected totals.oyez_transcripts >= "
                        f"{EXPECTED_MIN_OYEZ_TRANSCRIPTS}, found {oyez_n!r}"
                    )
                yt_n = p_totals.get("youtube_transcripts")
                if isinstance(yt_n, bool) or not isinstance(yt_n, int) or yt_n < EXPECTED_MIN_YOUTUBE_TRANSCRIPTS:
                    errors.append(
                        f"Repo 1 prosody-timing-atlas.json expected totals.youtube_transcripts >= "
                        f"{EXPECTED_MIN_YOUTUBE_TRANSCRIPTS}, found {yt_n!r}"
                    )
                ts_n = p_totals.get("timestamped_transcripts")
                if isinstance(ts_n, bool) or not isinstance(ts_n, int) or ts_n < EXPECTED_MIN_TIMESTAMPED_TRANSCRIPTS:
                    errors.append(
                        f"Repo 1 prosody-timing-atlas.json expected totals.timestamped_transcripts >= "
                        f"{EXPECTED_MIN_TIMESTAMPED_TRANSCRIPTS}, found {ts_n!r}"
                    )

            bands = prosody.get("arena_target_bands")
            if not isinstance(bands, list):
                errors.append("Repo 1 prosody-timing-atlas.json expected 'arena_target_bands' list")
            else:
                seen_arenas: set[str] = set()
                non_prov_arenas: list[str] = []
                for idx, band in enumerate(bands):
                    if not isinstance(band, dict):
                        errors.append(
                            f"Repo 1 prosody-timing-atlas.json arena_target_bands[{idx}] must be an object"
                        )
                        continue
                    aid = band.get("arena_id")
                    if isinstance(aid, str) and aid:
                        seen_arenas.add(aid)
                    status = (
                        band.get("epistemic_status")
                        if band.get("epistemic_status") is not None
                        else band.get("status")
                    )
                    if status != "provisional":
                        non_prov_arenas.append(f"{aid or f'index_{idx}'}={status!r}")
                missing_ts_arenas = [a for a in REQUIRED_TIMESTAMPED_ARENAS if a not in seen_arenas]
                if missing_ts_arenas:
                    errors.append(
                        "Repo 1 prosody-timing-atlas.json arena_target_bands missing required "
                        f"timestamped arenas: {missing_ts_arenas}"
                    )
                if non_prov_arenas:
                    errors.append(
                        "Repo 1 prosody-timing-atlas.json arena_target_bands must keep all arenas "
                        f"provisional; found non-provisional: {non_prov_arenas}"
                    )

            forbidden_hits = find_forbidden_acoustic_keys(prosody)
            if forbidden_hits:
                errors.append(
                    "Repo 1 prosody-timing-atlas.json contains forbidden pseudo-acoustic score keys: "
                    f"{forbidden_hits}"
                )

    # Validate Campaign 6 analysis/transition-escalation-atlas.{json,md}
    transition_md_path = atlas_root / "analysis" / "transition-escalation-atlas.md"
    if not transition_md_path.is_file():
        errors.append(f"missing Repo 1 transition-escalation-atlas.md: {transition_md_path}")
    else:
        tr_md_text = transition_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in tr_md_text:
            errors.append(
                "Repo 1 analysis/transition-escalation-atlas.md must reference "
                "'transcript-backed-concrete-speaking-approaches.md'"
            )

    transition_json_path = atlas_root / "analysis" / "transition-escalation-atlas.json"
    if not transition_json_path.is_file():
        errors.append(f"missing Repo 1 transition-escalation-atlas.json: {transition_json_path}")
    else:
        try:
            transition = _load_json(transition_json_path)
        except json.JSONDecodeError as exc:
            errors.append(f"Repo 1 transition-escalation-atlas.json invalid JSON: {exc}")
            transition = None

        if transition is not None and not isinstance(transition, dict):
            errors.append("Repo 1 transition-escalation-atlas.json top-level JSON must be an object")
        elif isinstance(transition, dict):
            if transition.get("epistemic_status") != "provisional":
                errors.append(
                    "Repo 1 transition-escalation-atlas.json expected epistemic_status == 'provisional', "
                    f"found {transition.get('epistemic_status')!r}"
                )
            t_promoted = transition.get("promoted_jobs")
            if isinstance(t_promoted, bool) or t_promoted != 0:
                errors.append(
                    f"Repo 1 transition-escalation-atlas.json expected promoted_jobs == 0, found {t_promoted!r}"
                )
            t_total_jobs = transition.get("total_jobs")
            if isinstance(t_total_jobs, bool) or t_total_jobs != 18:
                errors.append(
                    f"Repo 1 transition-escalation-atlas.json expected total_jobs == 18, found {t_total_jobs!r}"
                )

            t_totals = transition.get("totals")
            if not isinstance(t_totals, dict):
                errors.append("Repo 1 transition-escalation-atlas.json missing 'totals' object")
            else:
                t_scanned = t_totals.get("transcripts_scanned")
                if (
                    isinstance(t_scanned, bool)
                    or not isinstance(t_scanned, int)
                    or t_scanned != EXPECTED_TRANSITION_ATLAS_TRANSCRIPTS
                ):
                    errors.append(
                        f"Repo 1 transition-escalation-atlas.json expected totals.transcripts_scanned == "
                        f"{EXPECTED_TRANSITION_ATLAS_TRANSCRIPTS}, found {t_scanned!r}"
                    )
                t_arenas = t_totals.get("arenas_covered")
                if (
                    isinstance(t_arenas, bool)
                    or not isinstance(t_arenas, int)
                    or t_arenas != EXPECTED_TRANSITION_ATLAS_ARENAS
                ):
                    errors.append(
                        f"Repo 1 transition-escalation-atlas.json expected totals.arenas_covered == "
                        f"{EXPECTED_TRANSITION_ATLAS_ARENAS}, found {t_arenas!r}"
                    )
                t_corpora = t_totals.get("corpora_covered")
                if (
                    isinstance(t_corpora, bool)
                    or not isinstance(t_corpora, int)
                    or t_corpora != EXPECTED_TRANSITION_ATLAS_CORPORA
                ):
                    errors.append(
                        f"Repo 1 transition-escalation-atlas.json expected totals.corpora_covered == "
                        f"{EXPECTED_TRANSITION_ATLAS_CORPORA}, found {t_corpora!r}"
                    )
                t_ratio = t_totals.get("disk_verified_ratio")
                if (
                    isinstance(t_ratio, bool)
                    or not isinstance(t_ratio, (int, float))
                    or float(t_ratio) != 1.0
                ):
                    errors.append(
                        "Repo 1 transition-escalation-atlas.json expected totals.disk_verified_ratio == 1.0, "
                        f"found {t_ratio!r}"
                    )

            g_matrix = transition.get("global_matrix")
            if not isinstance(g_matrix, dict) or not g_matrix:
                errors.append(
                    "Repo 1 transition-escalation-atlas.json missing non-empty 'global_matrix' object"
                )
            else:
                for from_move, row in g_matrix.items():
                    if not isinstance(row, dict):
                        errors.append(
                            f"Repo 1 transition-escalation-atlas.json global_matrix[{from_move!r}] must be an object"
                        )
                        continue
                    outgoing_total = row.get("outgoing_total")
                    transitions_map = row.get("transitions")
                    if (
                        isinstance(outgoing_total, bool)
                        or not isinstance(outgoing_total, int)
                        or outgoing_total < 0
                    ):
                        errors.append(
                            f"Repo 1 transition-escalation-atlas.json global_matrix[{from_move!r}].outgoing_total "
                            f"must be a non-negative int, found {outgoing_total!r}"
                        )
                        continue
                    if not isinstance(transitions_map, dict):
                        errors.append(
                            f"Repo 1 transition-escalation-atlas.json global_matrix[{from_move!r}].transitions "
                            "must be an object"
                        )
                        continue
                    row_prob_sum = 0.0
                    row_valid = True
                    for to_move, cell in transitions_map.items():
                        if not isinstance(cell, dict):
                            errors.append(
                                f"Repo 1 transition-escalation-atlas.json global_matrix[{from_move!r}][{to_move!r}] "
                                "must be an object"
                            )
                            row_valid = False
                            continue
                        prob = cell.get("prob")
                        if (
                            isinstance(prob, bool)
                            or not isinstance(prob, (int, float))
                            or not (0.0 <= float(prob) <= 1.0)
                        ):
                            errors.append(
                                f"Repo 1 transition-escalation-atlas.json Markov prob out of [0, 1] for "
                                f"{from_move} -> {to_move}: {prob!r}"
                            )
                            row_valid = False
                        else:
                            row_prob_sum += float(prob)
                    if row_valid and outgoing_total > 0 and abs(row_prob_sum - 1.0) > MARKOV_ROW_SUM_TOLERANCE:
                        errors.append(
                            f"Repo 1 transition-escalation-atlas.json Markov row '{from_move}' probabilities "
                            f"sum to {row_prob_sum:.4f} (expected 1.0 +/- {MARKOV_ROW_SUM_TOLERANCE})"
                        )

            v_examples = transition.get("verified_examples")
            if not isinstance(v_examples, list) or not v_examples:
                errors.append(
                    "Repo 1 transition-escalation-atlas.json expected non-empty 'verified_examples' list"
                )
            else:
                non_prov_examples = [
                    ex.get("id") or f"index_{idx}"
                    for idx, ex in enumerate(v_examples)
                    if not isinstance(ex, dict)
                    or (
                        ex.get("epistemic_status")
                        if ex.get("epistemic_status") is not None
                        else ex.get("status")
                    )
                    != "provisional"
                ]
                if non_prov_examples:
                    errors.append(
                        "Repo 1 transition-escalation-atlas.json verified_examples must keep all entries "
                        f"strictly provisional; found non-provisional: {non_prov_examples[:10]}"
                    )

    # Validate Campaign 8 analysis/everyday-domains-pack.{json,md}
    everyday_md_path = atlas_root / "analysis" / "everyday-domains-pack.md"
    if not everyday_md_path.is_file():
        errors.append(f"missing Repo 1 everyday-domains-pack.md: {everyday_md_path}")
    else:
        ed_md_text = everyday_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in ed_md_text:
            errors.append(
                "Repo 1 analysis/everyday-domains-pack.md must reference "
                "'transcript-backed-concrete-speaking-approaches.md'"
            )

    everyday_json_path = atlas_root / "analysis" / "everyday-domains-pack.json"
    if not everyday_json_path.is_file():
        errors.append(f"missing Repo 1 everyday-domains-pack.json: {everyday_json_path}")
    else:
        try:
            everyday = _load_json(everyday_json_path)
        except json.JSONDecodeError as exc:
            errors.append(f"Repo 1 everyday-domains-pack.json invalid JSON: {exc}")
            everyday = None

        if everyday is not None and not isinstance(everyday, dict):
            errors.append("Repo 1 everyday-domains-pack.json top-level JSON must be an object")
        elif isinstance(everyday, dict):
            if everyday.get("epistemic_status") != "provisional":
                errors.append(
                    "Repo 1 everyday-domains-pack.json expected epistemic_status == 'provisional', "
                    f"found {everyday.get('epistemic_status')!r}"
                )
            ed_promoted = everyday.get("promoted_jobs")
            if isinstance(ed_promoted, bool) or ed_promoted != 0:
                errors.append(
                    f"Repo 1 everyday-domains-pack.json expected promoted_jobs == 0, found {ed_promoted!r}"
                )
            ed_total_jobs = everyday.get("total_jobs")
            if isinstance(ed_total_jobs, bool) or ed_total_jobs != 18:
                errors.append(
                    f"Repo 1 everyday-domains-pack.json expected total_jobs == 18, found {ed_total_jobs!r}"
                )
            ed_totals = everyday.get("totals")
            if not isinstance(ed_totals, dict):
                errors.append("Repo 1 everyday-domains-pack.json missing 'totals' object")
            else:
                ed_ratio = ed_totals.get("disk_verified_ratio")
                if isinstance(ed_ratio, bool) or not isinstance(ed_ratio, (int, float)) or float(ed_ratio) != 1.0:
                    errors.append(
                        "Repo 1 everyday-domains-pack.json expected totals.disk_verified_ratio == 1.0, "
                        f"found {ed_ratio!r}"
                    )
            ed_domains = everyday.get("domains")
            if not isinstance(ed_domains, list) or len(ed_domains) != EXPECTED_EVERYDAY_DOMAINS:
                errors.append(
                    f"Repo 1 everyday-domains-pack.json expected {EXPECTED_EVERYDAY_DOMAINS} domains, "
                    f"found {len(ed_domains) if isinstance(ed_domains, list) else type(ed_domains).__name__}"
                )
            else:
                non_prov_domains = [
                    d.get("id") or f"index_{idx}"
                    for idx, d in enumerate(ed_domains)
                    if not isinstance(d, dict)
                    or d.get("epistemic_status") != "provisional"
                    or isinstance(d.get("promoted_jobs"), bool)
                    or d.get("promoted_jobs") != 0
                ]
                if non_prov_domains:
                    errors.append(
                        "Repo 1 everyday-domains-pack.json must keep all 4 domains strictly provisional "
                        f"with promoted_jobs == 0; found violations: {non_prov_domains}"
                    )
            ed_forbidden_hits = find_forbidden_acoustic_keys(everyday)
            if ed_forbidden_hits:
                errors.append(
                    "Repo 1 everyday-domains-pack.json contains forbidden pseudo-acoustic score keys: "
                    f"{ed_forbidden_hits}"
                )

    # Validate Campaign 9 analysis/applied-domains-pack.{json,md}
    applied_md_path = atlas_root / "analysis" / "applied-domains-pack.md"
    if not applied_md_path.is_file():
        errors.append(f"missing Repo 1 applied-domains-pack.md: {applied_md_path}")
    else:
        ap_md_text = applied_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in ap_md_text:
            errors.append(
                "Repo 1 analysis/applied-domains-pack.md must reference "
                "'transcript-backed-concrete-speaking-approaches.md'"
            )

    applied_json_path = atlas_root / "analysis" / "applied-domains-pack.json"
    if not applied_json_path.is_file():
        errors.append(f"missing Repo 1 applied-domains-pack.json: {applied_json_path}")
    else:
        try:
            applied = _load_json(applied_json_path)
        except json.JSONDecodeError as exc:
            errors.append(f"Repo 1 applied-domains-pack.json invalid JSON: {exc}")
            applied = None

        if applied is not None and not isinstance(applied, dict):
            errors.append("Repo 1 applied-domains-pack.json top-level JSON must be an object")
        elif isinstance(applied, dict):
            if applied.get("epistemic_status") != "provisional":
                errors.append(
                    "Repo 1 applied-domains-pack.json expected epistemic_status == 'provisional', "
                    f"found {applied.get('epistemic_status')!r}"
                )
            ap_promoted = applied.get("promoted_jobs")
            if isinstance(ap_promoted, bool) or ap_promoted != 0:
                errors.append(
                    f"Repo 1 applied-domains-pack.json expected promoted_jobs == 0, found {ap_promoted!r}"
                )
            ap_total_jobs = applied.get("total_jobs")
            if isinstance(ap_total_jobs, bool) or ap_total_jobs != 18:
                errors.append(
                    f"Repo 1 applied-domains-pack.json expected total_jobs == 18, found {ap_total_jobs!r}"
                )
            ap_totals = applied.get("totals")
            if not isinstance(ap_totals, dict):
                errors.append("Repo 1 applied-domains-pack.json missing 'totals' object")
            else:
                ap_ratio = ap_totals.get("disk_verified_ratio")
                if isinstance(ap_ratio, bool) or not isinstance(ap_ratio, (int, float)) or float(ap_ratio) != 1.0:
                    errors.append(
                        "Repo 1 applied-domains-pack.json expected totals.disk_verified_ratio == 1.0, "
                        f"found {ap_ratio!r}"
                    )
            ap_domains = applied.get("domains")
            if not isinstance(ap_domains, list) or len(ap_domains) != EXPECTED_APPLIED_DOMAINS:
                errors.append(
                    f"Repo 1 applied-domains-pack.json expected {EXPECTED_APPLIED_DOMAINS} domains, "
                    f"found {len(ap_domains) if isinstance(ap_domains, list) else type(ap_domains).__name__}"
                )
            else:
                non_prov_applied = [
                    d.get("id") or f"index_{idx}"
                    for idx, d in enumerate(ap_domains)
                    if not isinstance(d, dict)
                    or d.get("epistemic_status") != "provisional"
                    or isinstance(d.get("promoted_jobs"), bool)
                    or d.get("promoted_jobs") != 0
                ]
                if non_prov_applied:
                    errors.append(
                        "Repo 1 applied-domains-pack.json must keep all 4 domains strictly provisional "
                        f"with promoted_jobs == 0; found violations: {non_prov_applied}"
                    )
            ap_forbidden_hits = find_forbidden_acoustic_keys(applied)
            if ap_forbidden_hits:
                errors.append(
                    "Repo 1 applied-domains-pack.json contains forbidden pseudo-acoustic score keys: "
                    f"{ap_forbidden_hits}"
                )

    # Validate Campaign 10 analysis/company-communication-atlas.{json,md}
    company_md_path = atlas_root / "analysis" / "company-communication-atlas.md"
    if not company_md_path.is_file():
        errors.append(f"missing Repo 1 company-communication-atlas.md: {company_md_path}")
    else:
        co_md_text = company_md_path.read_text(encoding="utf-8")
        if "transcript-backed-concrete-speaking-approaches.md" not in co_md_text:
            errors.append(
                "Repo 1 analysis/company-communication-atlas.md must reference "
                "'transcript-backed-concrete-speaking-approaches.md'"
            )

    company_json_path = atlas_root / "analysis" / "company-communication-atlas.json"
    if not company_json_path.is_file():
        errors.append(f"missing Repo 1 company-communication-atlas.json: {company_json_path}")
    else:
        try:
            company_atlas = _load_json(company_json_path)
        except json.JSONDecodeError as exc:
            errors.append(f"Repo 1 company-communication-atlas.json invalid JSON: {exc}")
            company_atlas = None

        if company_atlas is not None and not isinstance(company_atlas, dict):
            errors.append("Repo 1 company-communication-atlas.json top-level JSON must be an object")
        elif isinstance(company_atlas, dict):
            if company_atlas.get("epistemic_status") != "provisional":
                errors.append(
                    "Repo 1 company-communication-atlas.json expected epistemic_status == 'provisional', "
                    f"found {company_atlas.get('epistemic_status')!r}"
                )
            co_promoted = company_atlas.get("promoted_jobs")
            if isinstance(co_promoted, bool) or co_promoted != 0:
                errors.append(
                    f"Repo 1 company-communication-atlas.json expected promoted_jobs == 0, found {co_promoted!r}"
                )
            co_total_jobs = company_atlas.get("total_jobs")
            if isinstance(co_total_jobs, bool) or co_total_jobs != 18:
                errors.append(
                    f"Repo 1 company-communication-atlas.json expected total_jobs == 18, found {co_total_jobs!r}"
                )
            co_totals = company_atlas.get("totals")
            if not isinstance(co_totals, dict):
                errors.append("Repo 1 company-communication-atlas.json missing 'totals' object")
            else:
                co_ratio = co_totals.get("disk_verified_ratio")
                if isinstance(co_ratio, bool) or not isinstance(co_ratio, (int, float)) or float(co_ratio) != 1.0:
                    errors.append(
                        "Repo 1 company-communication-atlas.json expected totals.disk_verified_ratio == 1.0, "
                        f"found {co_ratio!r}"
                    )
            co_companies = company_atlas.get("companies")
            if not isinstance(co_companies, list) or len(co_companies) < EXPECTED_MIN_COMPANIES:
                errors.append(
                    f"Repo 1 company-communication-atlas.json expected >= {EXPECTED_MIN_COMPANIES} companies, "
                    f"found {len(co_companies) if isinstance(co_companies, list) else type(co_companies).__name__}"
                )
            else:
                non_prov_companies = [
                    c.get("ticker") or c.get("company") or f"index_{idx}"
                    for idx, c in enumerate(co_companies)
                    if not isinstance(c, dict)
                    or c.get("epistemic_status") != "provisional"
                    or isinstance(c.get("promoted_jobs"), bool)
                    or c.get("promoted_jobs") != 0
                ]
                if non_prov_companies:
                    errors.append(
                        "Repo 1 company-communication-atlas.json must keep all companies strictly provisional "
                        f"with promoted_jobs == 0; found violations: {non_prov_companies}"
                    )
            co_forbidden_hits = find_forbidden_acoustic_keys(company_atlas)
            if co_forbidden_hits:
                errors.append(
                    "Repo 1 company-communication-atlas.json contains forbidden pseudo-acoustic score keys: "
                    f"{co_forbidden_hits}"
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
            "cross-repo contracts valid: 18 canonical jobs (0/18 promoted), schema 2.6, SW v18, "
            "Studio modules (red-team-coach.js, mastery-tracker.js, teleprompter-coach.js), "
            "workbook.html, domains.html (>=8 inline SVGs), roleplay.html, companies.html (>=2 inline SVGs), "
            "everyday-domains-pack.json (4 provisional domains, 100% disk-verified, zero fake score keys), "
            "applied-domains-pack.json (4 provisional domains, 100% disk-verified, zero fake score keys), "
            "company-communication-atlas.json (>=10 provisional companies, 100% disk-verified, zero fake score keys), "
            "prosody-timing-atlas.json (>=505 timestamped transcripts, 4 provisional arenas, zero fake score keys), "
            "transition-escalation-atlas.json (585 transcripts, 18 corpora, 6 arenas, 100% disk-verified provisional examples), "
            ">=100 primary transcripts, >=300 evidence search excerpts, 8 provisional speaker archetypes, "
            "8 provisional masterclasses, and onboarding funnel links verified across both repos"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
