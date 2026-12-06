#!/usr/bin/env python3
"""Aggregate paired before/after blinded listener pilot cohorts (pure Python 3.12 stdlib).

Supports three input shapes:
1. Canonical paired bundle (`record_type == "paired_blinded_listener_bundle"`)
2. Repo 1 `pilot-kit.html` exports (`record_type == "blinded_listener_outcome"`)
   joined with a `horizon3_pilot_cohort_packet` / `coordinator_only_blinding_key`
3. Repo 2 listener protocol exports (`record_type == "communication_job_listener_outcome_observation"`)

Fail-closed blinding, consent, and synthetic checks are enforced. All 18 canonical
communication jobs remain strictly provisional (0/18 promoted, promotion_eligible=False).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random
import re
import statistics
import sys
from typing import Any

SCHEMA_VERSION = "1.0"
RECORD_TYPE = "paired_pilot_cohort_aggregation_report"
TOTAL_CANONICAL_JOBS = 18
PROMOTED_JOBS = 0
EPISTEMIC_STATUS = "provisional"
PROMOTION_ELIGIBLE = False

CLAIM_BOUNDARY = (
    "This report aggregates paired before/after blinded listener observations for local "
    "diagnostic and human gate review only. All 18 canonical communication jobs remain "
    "strictly provisional (0/18 promoted); statistical significance here never auto-promotes "
    "any job or establishes general causal effectiveness."
)

BEFORE_CONDITIONS = frozenset(
    {"before", "baseline", "control", "condition_b_control_baseline", "pre"}
)
AFTER_CONDITIONS = frozenset(
    {"after", "treatment", "pattern_informed", "condition_a_lesson_scaffold", "post"}
)
BLINDED_CONDITION_MARKERS = frozenset({"", "unknown_or_blinded", "blinded", "unknown"})

CLARITY_ALIGNMENT_SCORES: dict[str, float] = {
    "missed": 0.0,
    "partial": 1.0,
    "matched": 2.0,
}

# Detect condition-revealing tokens in blinded stimulus codes (handles both '-' and '_' delimiters)
STIMULUS_LEAKAGE_RE = re.compile(
    r"(?i)(?:^|[^a-z0-9])(before|after|control|baseline|treatment|scaffold|pattern_informed|pre|post)(?:$|[^a-z0-9])"
)

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROTOCOL_PATH = ROOT / "research" / "communication-job-listener-outcome-protocol.json"


@dataclass
class NormalizedObservation:
    """Internal normalized representation of one listener observation."""

    source_format: str
    canonical_job: str
    pair_id: str
    listener_id: str
    condition: str  # "before" or "after"
    stimulus_code: str | None
    composite_score: float
    task_scores: dict[str, float] = field(default_factory=dict)
    accessibility_issue: bool = False
    synthetic: bool = False
    presentation_order: list[str] | None = None


def _round_opt(value: float | None, digits: int = 6) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def normalize_condition(raw: Any) -> str | None:
    """Map raw condition labels to 'before', 'after', or None if unmapped/blinded."""
    if raw is None:
        return None
    token = str(raw).strip().lower()
    if token in BEFORE_CONDITIONS:
        return "before"
    if token in AFTER_CONDITIONS:
        return "after"
    return None


def _load_protocol_stimulus_map(protocol_path: Path | None = None) -> dict[str, str]:
    path = protocol_path or DEFAULT_PROTOCOL_PATH
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    mapping: dict[str, str] = {}
    for pattern in data.get("patterns", []):
        stim = pattern.get("draft_stimulus_id")
        job = pattern.get("canonical_job")
        if stim and job:
            mapping[str(stim)] = str(job)
    return mapping


def _parse_blinding_key_entries(
    raw_key: Any,
    stimulus_to_condition: dict[str, str],
    stimulus_to_job: dict[str, str],
    violations: list[dict[str, Any]],
    source_label: str,
) -> None:
    """Validate and merge blinding key entries into lookup maps (fail closed)."""
    if raw_key is None:
        return

    if isinstance(raw_key, dict):
        if "coordinator_only_blinding_key" in raw_key:
            _parse_blinding_key_entries(
                raw_key["coordinator_only_blinding_key"],
                stimulus_to_condition,
                stimulus_to_job,
                violations,
                source_label,
            )
            return
        if "blinding_key" in raw_key:
            _parse_blinding_key_entries(
                raw_key["blinding_key"],
                stimulus_to_condition,
                stimulus_to_job,
                violations,
                source_label,
            )
            return
        # Flat mapping: {stimulus_code: condition}
        for code, cond_raw in raw_key.items():
            cond = normalize_condition(cond_raw)
            if cond is None:
                violations.append(
                    {
                        "type": "invalid_blinding_key_entry",
                        "source": source_label,
                        "stimulus_code": str(code),
                        "detail": f"Unrecognized condition '{cond_raw}' for stimulus '{code}'.",
                    }
                )
                continue
            code_str = str(code).strip()
            if code_str in stimulus_to_condition and stimulus_to_condition[code_str] != cond:
                violations.append(
                    {
                        "type": "conflicting_blinding_key",
                        "source": source_label,
                        "stimulus_code": code_str,
                        "detail": (
                            f"Stimulus '{code_str}' mapped to conflicting conditions "
                            f"'{stimulus_to_condition[code_str]}' vs '{cond}'."
                        ),
                    }
                )
                continue
            stimulus_to_condition[code_str] = cond
        return

    if not isinstance(raw_key, list):
        violations.append(
            {
                "type": "invalid_blinding_key_format",
                "source": source_label,
                "detail": "Blinding key must be a list of pair objects or a mapping.",
            }
        )
        return

    for idx, entry in enumerate(raw_key):
        if not isinstance(entry, dict):
            violations.append(
                {
                    "type": "invalid_blinding_key_entry",
                    "source": source_label,
                    "index": idx,
                    "detail": "Blinding key entry is not a JSON object.",
                }
            )
            continue

        job = str(entry.get("canonical_job", "")).strip() or None
        x_code = str(entry.get("stimulus_x_code", "")).strip()
        y_code = str(entry.get("stimulus_y_code", "")).strip()
        x_cond = normalize_condition(entry.get("stimulus_x_condition"))
        y_cond = normalize_condition(entry.get("stimulus_y_condition"))

        if not x_code or not y_code or x_cond is None or y_cond is None:
            violations.append(
                {
                    "type": "invalid_blinding_key_pair",
                    "source": source_label,
                    "canonical_job": job,
                    "index": idx,
                    "detail": "Blinding key pair must define non-empty X/Y codes and valid conditions.",
                }
            )
            continue

        if x_code == y_code or x_cond == y_cond:
            violations.append(
                {
                    "type": "invalid_blinding_key_pair",
                    "source": source_label,
                    "canonical_job": job,
                    "stimulus_x_code": x_code,
                    "stimulus_y_code": y_code,
                    "detail": (
                        f"Blinding key pair must map distinct stimulus codes to opposite conditions "
                        f"(got {x_code}->{x_cond}, {y_code}->{y_cond})."
                    ),
                }
            )
            continue

        conflict = False
        for code, cond in ((x_code, x_cond), (y_code, y_cond)):
            if code in stimulus_to_condition and stimulus_to_condition[code] != cond:
                violations.append(
                    {
                        "type": "conflicting_blinding_key",
                        "source": source_label,
                        "stimulus_code": code,
                        "detail": (
                            f"Stimulus '{code}' mapped to conflicting conditions "
                            f"'{stimulus_to_condition[code]}' vs '{cond}'."
                        ),
                    }
                )
                conflict = True
        if conflict:
            continue

        stimulus_to_condition[x_code] = x_cond
        stimulus_to_condition[y_code] = y_cond
        if job:
            stimulus_to_job[x_code] = job
            stimulus_to_job[y_code] = job


def _extract_assignments(
    raw_assignments: Any,
    assignment_orders: dict[tuple[str, str], list[str]],
) -> None:
    if not isinstance(raw_assignments, list):
        return
    for item in raw_assignments:
        if not isinstance(item, dict):
            continue
        listener_id = str(item.get("listener_id", "")).strip()
        job = str(item.get("canonical_job", "")).strip()
        order = item.get("presentation_order")
        if listener_id and job and isinstance(order, list) and len(order) >= 2:
            assignment_orders[(job, listener_id)] = [str(x).strip() for x in order]


def _iter_input_files(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"Input path does not exist: {path}")
        if path.is_dir():
            found = sorted(
                p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in {".json", ".jsonl"}
            )
            files.extend(found)
        else:
            files.append(path)
    return files


def _load_json_or_jsonl(path: Path) -> list[Any]:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".jsonl":
        items: list[Any] = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                items.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{lineno}: {exc}") from exc
        return items
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {path}: {exc}") from exc
    return [parsed]


def _extract_score_fields(
    obs: dict[str, Any],
) -> tuple[float | None, dict[str, float], str | None]:
    """Return (composite_score, task_scores, error_reason).

    error_reason is None on success, 'missing_score' if score fields exist but are all null,
    or 'malformed_record' if no score or clarity_alignment is present or values are out of [0, 2].
    """
    raw_scores: dict[str, Any] = {}
    has_score_container = False

    if isinstance(obs.get("scores"), dict):
        has_score_container = True
        raw_scores.update(obs["scores"])

    # Also support Repo 2 responses.score_* keys
    for key, value in obs.items():
        if key.startswith("score_"):
            has_score_container = True
            raw_scores[key[6:]] = value

    if has_score_container:
        valid_scores: dict[str, float] = {}
        for task_id, value in raw_scores.items():
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None, {}, "malformed_record"
            fval = float(value)
            if not (0.0 <= fval <= 2.0):
                return None, {}, "malformed_record"
            valid_scores[str(task_id)] = fval
        if not valid_scores:
            return None, {}, "missing_score"
        composite = sum(valid_scores.values()) / len(valid_scores)
        return composite, valid_scores, None

    if "clarity_alignment" in obs:
        alignment = obs.get("clarity_alignment")
        if alignment is None:
            return None, {}, "missing_score"
        token = str(alignment).strip().lower()
        if token not in CLARITY_ALIGNMENT_SCORES:
            return None, {}, "malformed_record"
        score = CLARITY_ALIGNMENT_SCORES[token]
        return score, {"clarity_alignment": score}, None

    return None, {}, "malformed_record"


def compute_sign_test_p(wins: int, losses: int) -> float:
    """Exact two-sided binomial Sign Test p-value using math.comb."""
    n_nz = wins + losses
    if n_nz == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n_nz, i) for i in range(k + 1)) / (2**n_nz)
    return min(1.0, 2.0 * tail)


def compute_wilcoxon_signed_rank(deltas: list[float]) -> tuple[float, float, str]:
    """Compute Wilcoxon signed-rank statistic W and two-sided p-value (pure stdlib).

    Uses exact enumeration over all 2**n_nz sign assignments for 1 <= n_nz <= 12,
    and tie-corrected normal approximation with continuity correction for n_nz > 12.
    """
    nz = [d for d in deltas if abs(d) > 1e-12]
    n_nz = len(nz)
    if n_nz == 0:
        return 0.0, 1.0, "degenerate_all_ties"

    # Sort by absolute value and assign average ranks for ties
    indexed = sorted(enumerate(nz), key=lambda item: abs(item[1]))
    ranks = [0.0] * n_nz
    tie_sizes: list[int] = []

    i = 0
    while i < n_nz:
        j = i + 1
        while j < n_nz and abs(abs(indexed[j][1]) - abs(indexed[i][1])) <= 1e-12:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg_rank
        group_size = j - i
        if group_size > 1:
            tie_sizes.append(group_size)
        i = j

    w_plus = sum(ranks[idx] for idx, d in enumerate(nz) if d > 0)
    w_minus = sum(ranks[idx] for idx, d in enumerate(nz) if d < 0)
    w_obs = min(w_plus, w_minus)
    total_rank_sum = sum(ranks)

    if n_nz <= 12:
        extreme = 0
        total_states = 1 << n_nz
        for mask in range(total_states):
            wp = 0.0
            for bit in range(n_nz):
                if mask & (1 << bit):
                    wp += ranks[bit]
            wm = total_rank_sum - wp
            if min(wp, wm) <= w_obs + 1e-12:
                extreme += 1
        p_val = min(1.0, extreme / total_states)
        return w_obs, p_val, "exact"

    mean_w = n_nz * (n_nz + 1) / 4.0
    tie_correction = sum(t * t * t - t for t in tie_sizes) / 48.0
    var_w = (n_nz * (n_nz + 1) * (2 * n_nz + 1) / 24.0) - tie_correction
    if var_w <= 1e-12:
        return w_obs, 1.0, "normal_approx_degenerate"

    z = max(0.0, abs(w_obs - mean_w) - 0.5) / math.sqrt(var_w)
    p_val = min(1.0, math.erfc(z / math.sqrt(2.0)))
    return w_obs, p_val, "normal_approx_tie_corrected"


def _percentile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        raise ValueError("Cannot compute percentile of empty list")
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = q * (len(sorted_values) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_values[lo]
    frac = pos - lo
    return sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac


def compute_bootstrap_ci(
    deltas: list[float],
    *,
    alpha: float = 0.05,
    resamples: int = 2000,
    seed: int = 20260401,
) -> dict[str, Any] | None:
    """Deterministic seeded percentile bootstrap CI for mean_delta."""
    n = len(deltas)
    if n < 2 or resamples < 1:
        return None
    rng = random.Random(seed)
    means: list[float] = []
    for _ in range(resamples):
        sample = rng.choices(deltas, k=n)
        means.append(sum(sample) / n)
    means.sort()
    low = _percentile(means, alpha / 2.0)
    high = _percentile(means, 1.0 - alpha / 2.0)
    return {
        "low": round(low, 6),
        "high": round(high, 6),
        "alpha": alpha,
        "confidence_level": round(1.0 - alpha, 6),
        "resamples": resamples,
        "seed": seed,
    }


def _direction_label(delta: float) -> str:
    if delta > 1e-12:
        return "win"
    if delta < -1e-12:
        return "loss"
    return "tie"


def _cohens_kappa(labels_a: list[str], labels_b: list[str]) -> tuple[float, float]:
    """Return (percent_agreement, unweighted_cohens_kappa) for two equal-length label lists."""
    m = len(labels_a)
    if m == 0:
        return 0.0, 0.0
    categories = ("win", "tie", "loss")
    agree = sum(1 for a, b in zip(labels_a, labels_b) if a == b)
    p_o = agree / m
    p_e = sum((labels_a.count(c) / m) * (labels_b.count(c) / m) for c in categories)
    if abs(1.0 - p_e) <= 1e-12:
        kappa = 1.0 if abs(1.0 - p_o) <= 1e-12 else 0.0
    else:
        kappa = (p_o - p_e) / (1.0 - p_e)
    return p_o, kappa


def _fleiss_kappa(item_label_lists: list[list[str]]) -> float | None:
    """Compute Fleiss' kappa across N >= 2 items each rated by constant k >= 2 raters."""
    if len(item_label_lists) < 2:
        return None
    k = len(item_label_lists[0])
    if k < 2 or any(len(row) != k for row in item_label_lists):
        return None
    n_items = len(item_label_lists)
    categories = ("win", "tie", "loss")
    p_items: list[float] = []
    cat_totals = {c: 0 for c in categories}
    for row in item_label_lists:
        counts = {c: row.count(c) for c in categories}
        for c in categories:
            cat_totals[c] += counts[c]
        p_i = (sum(cnt * cnt for cnt in counts.values()) - k) / (k * (k - 1))
        p_items.append(p_i)
    p_bar = sum(p_items) / n_items
    total_ratings = n_items * k
    p_e = sum((cat_totals[c] / total_ratings) ** 2 for c in categories)
    if abs(1.0 - p_e) <= 1e-12:
        return 1.0 if abs(1.0 - p_bar) <= 1e-12 else 0.0
    return (p_bar - p_e) / (1.0 - p_e)


def _icc_2_1(matrix: list[list[float]]) -> float | None:
    """Compute two-way random, single-measure absolute agreement ICC(2,1) via ANOVA."""
    n = len(matrix)
    if n < 2:
        return None
    k = len(matrix[0])
    if k < 2 or any(len(row) != k for row in matrix):
        return None

    grand_mean = sum(sum(row) for row in matrix) / (n * k)
    row_means = [sum(row) / k for row in matrix]
    col_means = [sum(matrix[i][j] for i in range(n)) / n for j in range(k)]

    ss_r = k * sum((rm - grand_mean) ** 2 for rm in row_means)
    ss_c = n * sum((cm - grand_mean) ** 2 for cm in col_means)
    ss_t = sum((matrix[i][j] - grand_mean) ** 2 for i in range(n) for j in range(k))
    ss_e = max(0.0, ss_t - ss_r - ss_c)

    ms_r = ss_r / (n - 1)
    ms_c = ss_c / (k - 1)
    ms_e = ss_e / ((n - 1) * (k - 1))

    denom = ms_r + (k - 1) * ms_e + (k / n) * (ms_c - ms_e)
    if abs(denom) <= 1e-12:
        return 1.0 if (ss_e <= 1e-12 and ss_c <= 1e-12) else 0.0
    return (ms_r - ms_e) / denom


def compute_inter_rater_agreement(
    paired_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute Cohen's kappa / Fleiss' kappa / ICC(2,1) across multi-rater items."""
    by_item: dict[tuple[str, str], dict[str, float]] = defaultdict(dict)
    all_raters: set[str] = set()
    for rec in paired_records:
        item_key = (rec["canonical_job"], rec["pair_id"])
        rater = rec["listener_id"]
        by_item[item_key][rater] = rec["delta"]
        all_raters.add(rater)

    multi_items = {k: v for k, v in by_item.items() if len(v) >= 2}
    if len(multi_items) < 2 or len(all_raters) < 2:
        return {
            "available": False,
            "reason": "single_rater_or_insufficient_overlap",
            "overlapping_items": len(multi_items),
            "distinct_raters": len(all_raters),
        }

    # Pairwise Cohen's kappa across rater pairs sharing >= 2 items
    sorted_raters = sorted(all_raters)
    pair_kappas: list[float] = []
    pair_agreements: list[float] = []
    for i in range(len(sorted_raters)):
        for j in range(i + 1, len(sorted_raters)):
            r1, r2 = sorted_raters[i], sorted_raters[j]
            shared = sorted(item for item, rmap in multi_items.items() if r1 in rmap and r2 in rmap)
            if len(shared) >= 2:
                labels_1 = [_direction_label(multi_items[item][r1]) for item in shared]
                labels_2 = [_direction_label(multi_items[item][r2]) for item in shared]
                po, kap = _cohens_kappa(labels_1, labels_2)
                pair_agreements.append(po)
                pair_kappas.append(kap)

    if not pair_kappas:
        return {
            "available": False,
            "reason": "single_rater_or_insufficient_overlap",
            "overlapping_items": len(multi_items),
            "distinct_raters": len(all_raters),
        }

    # Check if a balanced matrix exists across all raters present in multi_items
    multi_raters = sorted({r for rmap in multi_items.values() for r in rmap})
    balanced_items = sorted(
        item for item, rmap in multi_items.items() if all(r in rmap for r in multi_raters)
    )
    fleiss_k: float | None = None
    icc_val: float | None = None
    if len(balanced_items) >= 2 and len(multi_raters) >= 2:
        label_matrix = [
            [_direction_label(multi_items[item][r]) for r in multi_raters]
            for item in balanced_items
        ]
        delta_matrix = [
            [multi_items[item][r] for r in multi_raters]
            for item in balanced_items
        ]
        fleiss_k = _fleiss_kappa(label_matrix)
        icc_val = _icc_2_1(delta_matrix)

    mean_agreement = sum(pair_agreements) / len(pair_agreements)
    mean_kappa = sum(pair_kappas) / len(pair_kappas)

    result: dict[str, Any] = {
        "available": True,
        "overlapping_items": len(multi_items),
        "balanced_items": len(balanced_items),
        "distinct_raters": len(multi_raters),
        "percent_agreement": round(mean_agreement, 6),
        "cohens_kappa": round(pair_kappas[0], 6) if len(multi_raters) == 2 else None,
        "mean_pairwise_cohens_kappa": round(mean_kappa, 6),
        "fleiss_kappa": _round_opt(fleiss_k),
        "icc_2_1": _round_opt(icc_val),
    }
    primary = (
        result["cohens_kappa"]
        if result["cohens_kappa"] is not None
        else (result["fleiss_kappa"] if result["fleiss_kappa"] is not None else result["mean_pairwise_cohens_kappa"])
    )
    result["primary_kappa"] = primary
    return result


def _summarize_paired_group(
    paired_records: list[dict[str, Any]],
    *,
    alpha: float,
    bootstrap_resamples: int,
    seed: int,
    min_pairs: int,
    blinding_violations_count: int,
    rejected_consent_count: int,
    synthetic_included_count: int,
) -> dict[str, Any]:
    n_pairs = len(paired_records)
    if n_pairs == 0:
        gate = {
            "min_pairs_required": min_pairs,
            "min_pairs_met": False,
            "blinding_integrity_ok": blinding_violations_count == 0,
            "zero_synthetic_records": synthetic_included_count == 0,
            "zero_unconsented_records": rejected_consent_count == 0,
            "accessibility_within_limit": True,
            "positive_delta_significant": False,
            "inter_rater_ok": True,
            "gate_status": (
                "blocked_synthetic_only"
                if synthetic_included_count > 0
                else (
                    "blocked_blinding_violation"
                    if blinding_violations_count > 0 or rejected_consent_count > 0
                    else "blocked_insufficient_n"
                )
            ),
        }
        return {
            "n_pairs": 0,
            "mean_before": None,
            "mean_after": None,
            "mean_delta": None,
            "median_before": None,
            "median_after": None,
            "median_delta": None,
            "sd_delta": None,
            "min_delta": None,
            "max_delta": None,
            "wins": 0,
            "losses": 0,
            "ties": 0,
            "win_rate": None,
            "loss_rate": None,
            "tie_rate": None,
            "non_tie_win_rate": None,
            "sign_test_p": 1.0,
            "wilcoxon_w": 0.0,
            "wilcoxon_p": 1.0,
            "wilcoxon_method": "degenerate_all_ties",
            "bootstrap_ci_95": None,
            "accessibility_issue_count": 0,
            "accessibility_issue_rate": 0.0,
            "per_task_mean_deltas": {},
            "inter_rater_agreement": {
                "available": False,
                "reason": "single_rater_or_insufficient_overlap",
                "overlapping_items": 0,
                "distinct_raters": 0,
            },
            "gate_evaluation": gate,
        }

    befores = [r["before_score"] for r in paired_records]
    afters = [r["after_score"] for r in paired_records]
    deltas = [r["delta"] for r in paired_records]

    mean_before = sum(befores) / n_pairs
    mean_after = sum(afters) / n_pairs
    mean_delta = sum(deltas) / n_pairs
    median_before = statistics.median(befores)
    median_after = statistics.median(afters)
    median_delta = statistics.median(deltas)
    sd_delta = statistics.stdev(deltas) if n_pairs >= 2 else None

    wins = sum(1 for d in deltas if d > 1e-12)
    losses = sum(1 for d in deltas if d < -1e-12)
    ties = n_pairs - wins - losses
    n_nz = wins + losses
    non_tie_win_rate = (wins / n_nz) if n_nz > 0 else None

    sign_p = compute_sign_test_p(wins, losses)
    wilcoxon_w, wilcoxon_p, wilcoxon_method = compute_wilcoxon_signed_rank(deltas)
    ci = compute_bootstrap_ci(
        deltas,
        alpha=alpha,
        resamples=bootstrap_resamples,
        seed=seed,
    )

    acc_count = sum(1 for r in paired_records if r["accessibility_issue"])
    acc_rate = acc_count / n_pairs

    # Per-task mean deltas where both before and after contain the task
    task_deltas: dict[str, list[float]] = defaultdict(list)
    for rec in paired_records:
        b_tasks = rec.get("before_task_scores", {})
        a_tasks = rec.get("after_task_scores", {})
        for task_id in set(b_tasks).intersection(a_tasks):
            task_deltas[task_id].append(a_tasks[task_id] - b_tasks[task_id])
    per_task_mean_deltas = {
        task_id: round(sum(vals) / len(vals), 6)
        for task_id, vals in sorted(task_deltas.items())
        if vals
    }

    ira = compute_inter_rater_agreement(paired_records)

    ci_low = ci["low"] if ci is not None else None
    min_pairs_met = n_pairs >= min_pairs
    blinding_ok = blinding_violations_count == 0
    zero_synthetic = synthetic_included_count == 0
    zero_unconsented = rejected_consent_count == 0
    acc_ok = acc_rate <= 0.10
    positive_sig = (
        mean_delta > 0.0
        and sign_p < alpha
        and ci_low is not None
        and ci_low > 0.0
    )
    inter_rater_ok = (not ira["available"]) or (
        ira.get("primary_kappa") is not None and ira["primary_kappa"] >= 0.60
    )

    if not zero_synthetic:
        gate_status = "blocked_synthetic_only"
    elif not blinding_ok or not zero_unconsented:
        gate_status = "blocked_blinding_violation"
    elif not min_pairs_met:
        gate_status = "blocked_insufficient_n"
    elif not (positive_sig and acc_ok and inter_rater_ok):
        gate_status = "blocked_not_significant"
    else:
        gate_status = "candidate_for_human_gate_review"

    return {
        "n_pairs": n_pairs,
        "mean_before": round(mean_before, 6),
        "mean_after": round(mean_after, 6),
        "mean_delta": round(mean_delta, 6),
        "median_before": round(median_before, 6),
        "median_after": round(median_after, 6),
        "median_delta": round(median_delta, 6),
        "sd_delta": _round_opt(sd_delta),
        "min_delta": round(min(deltas), 6),
        "max_delta": round(max(deltas), 6),
        "wins": wins,
        "losses": losses,
        "ties": ties,
        "win_rate": round(wins / n_pairs, 6),
        "loss_rate": round(losses / n_pairs, 6),
        "tie_rate": round(ties / n_pairs, 6),
        "non_tie_win_rate": _round_opt(non_tie_win_rate),
        "sign_test_p": round(sign_p, 6),
        "wilcoxon_w": round(wilcoxon_w, 6),
        "wilcoxon_p": round(wilcoxon_p, 6),
        "wilcoxon_method": wilcoxon_method,
        "bootstrap_ci_95": ci,
        "accessibility_issue_count": acc_count,
        "accessibility_issue_rate": round(acc_rate, 6),
        "per_task_mean_deltas": per_task_mean_deltas,
        "inter_rater_agreement": ira,
        "gate_evaluation": {
            "min_pairs_required": min_pairs,
            "min_pairs_met": min_pairs_met,
            "blinding_integrity_ok": blinding_ok,
            "zero_synthetic_records": zero_synthetic,
            "zero_unconsented_records": zero_unconsented,
            "accessibility_within_limit": acc_ok,
            "positive_delta_significant": positive_sig,
            "inter_rater_ok": inter_rater_ok,
            "gate_status": gate_status,
        },
    }


def aggregate_pilot_cohort(
    input_payloads: list[tuple[str, Any]],
    *,
    blinding_key_payload: Any | None = None,
    allow_synthetic: bool = False,
    min_pairs: int = 10,
    alpha: float = 0.05,
    bootstrap_resamples: int = 2000,
    seed: int = 20260401,
    protocol_path: Path | None = None,
) -> dict[str, Any]:
    """Aggregate normalized before/after blinded listener observations into a report dict."""
    stimulus_to_condition: dict[str, str] = {}
    stimulus_to_job: dict[str, str] = {}
    assignment_orders: dict[tuple[str, str], list[str]] = {}
    blinding_violations: list[dict[str, Any]] = []

    if blinding_key_payload is not None:
        _parse_blinding_key_entries(
            blinding_key_payload,
            stimulus_to_condition,
            stimulus_to_job,
            blinding_violations,
            "external_blinding_key",
        )
        if isinstance(blinding_key_payload, dict):
            _extract_assignments(
                blinding_key_payload.get("stimulus_assignments"),
                assignment_orders,
            )

    protocol_stim_to_job = _load_protocol_stimulus_map(protocol_path)

    # Flatten all input payloads into raw observation tuples (source_label, default_format, obs_dict)
    raw_observations: list[tuple[str, str, dict[str, Any]]] = []
    cohort_ids: list[str] = []
    malformed_count = 0

    for source_label, payload in input_payloads:
        if isinstance(payload, dict):
            rtype = payload.get("record_type")
            ptype = payload.get("packet_type")
            if ptype == "horizon3_pilot_cohort_packet":
                _parse_blinding_key_entries(
                    payload.get("coordinator_only_blinding_key"),
                    stimulus_to_condition,
                    stimulus_to_job,
                    blinding_violations,
                    source_label,
                )
                _extract_assignments(payload.get("stimulus_assignments"), assignment_orders)
                continue
            if rtype == "paired_blinded_listener_bundle":
                if payload.get("cohort_id"):
                    cohort_ids.append(str(payload["cohort_id"]))
                if "blinding_key" in payload:
                    _parse_blinding_key_entries(
                        payload.get("blinding_key"),
                        stimulus_to_condition,
                        stimulus_to_job,
                        blinding_violations,
                        source_label,
                    )
                if "stimulus_assignments" in payload:
                    _extract_assignments(payload.get("stimulus_assignments"), assignment_orders)
                obs_list = payload.get("observations")
                if not isinstance(obs_list, list):
                    malformed_count += 1
                    continue
                for item in obs_list:
                    if isinstance(item, dict):
                        raw_observations.append((source_label, "paired_blinded_listener_bundle", item))
                    else:
                        malformed_count += 1
                continue
            if rtype in {"blinded_listener_outcome", "communication_job_listener_outcome_observation"}:
                raw_observations.append((source_label, str(rtype), payload))
                continue
            # Fallback single observation object
            raw_observations.append((source_label, "unknown_record", payload))
        elif isinstance(payload, list):
            for item in payload:
                if isinstance(item, dict):
                    fmt = str(item.get("record_type") or "list_observation")
                    raw_observations.append((source_label, fmt, item))
                else:
                    malformed_count += 1
        else:
            malformed_count += 1

    # Validate & normalize observations
    rejected_consent_count = 0
    rejected_synthetic_count = 0
    synthetic_included_count = 0
    missing_score_count = 0
    duplicate_count = 0

    # Track observations by (canonical_job, pair_id, listener_id, condition) to detect duplicates
    grouped_by_slot: dict[tuple[str, str, str, str], list[NormalizedObservation]] = defaultdict(list)

    for idx, (source_label, fmt, raw) in enumerate(raw_observations):
        is_repo2 = fmt == "communication_job_listener_outcome_observation" or (
            raw.get("record_type") == "communication_job_listener_outcome_observation"
        )
        responses = raw.get("responses") if (is_repo2 and isinstance(raw.get("responses"), dict)) else raw

        # 1. Explicit blinding break check (top-level or responses)
        if (
            raw.get("blinding_broken") is True
            or raw.get("unblinded") is True
            or responses.get("blinding_broken") is True
            or responses.get("unblinded") is True
        ):
            blinding_violations.append(
                {
                    "type": "blinding_broken",
                    "source": source_label,
                    "record_index": idx,
                    "detail": "Observation explicitly flagged with blinding_broken=true or unblinded=true.",
                }
            )
            continue

        # 2. Consent check (fail closed)
        if is_repo2:
            consent_ok = responses.get("consent") is True
        else:
            consent_val = raw.get("consent_confirmed")
            if consent_val is None and "consent" in raw:
                consent_val = raw.get("consent")
            consent_ok = consent_val is True

        if not consent_ok:
            rejected_consent_count += 1
            continue

        # 3. Synthetic check (fail closed unless --allow-synthetic)
        is_synthetic = bool(raw.get("synthetic") is True or responses.get("synthetic") is True)
        if is_synthetic and not allow_synthetic:
            rejected_synthetic_count += 1
            continue

        # 4. Extract identifiers
        if is_repo2:
            listener_id = str(responses.get("participant_code", "")).strip()
            stimulus_code = str(responses.get("stimulus_id", "")).strip() or None
            canonical_job = (
                str(raw.get("canonical_job") or responses.get("canonical_job") or "").strip()
                or (protocol_stim_to_job.get(stimulus_code, "") if stimulus_code else "")
                or (stimulus_to_job.get(stimulus_code, "") if stimulus_code else "")
            )
            if not canonical_job and stimulus_code and stimulus_code.startswith("draft-"):
                # e.g. draft-opening-01 -> opening
                parts = stimulus_code.split("-")
                if len(parts) >= 3:
                    canonical_job = "-".join(parts[1:-1])
            pair_id = str(
                raw.get("pair_id")
                or responses.get("pair_id")
                or (f"{canonical_job}:{listener_id}" if canonical_job and listener_id else "")
            ).strip()
            raw_condition = responses.get("condition")
            acc_raw = responses.get("accessibility_issue", "no")
        else:
            listener_id = str(raw.get("listener_id") or raw.get("participant_code") or "").strip()
            stimulus_code = str(raw.get("stimulus_code") or raw.get("stimulus_id") or "").strip() or None
            canonical_job = (
                str(raw.get("canonical_job", "")).strip()
                or (stimulus_to_job.get(stimulus_code, "") if stimulus_code else "")
            )
            pair_id = str(
                raw.get("pair_id")
                or (f"{canonical_job}:{listener_id}" if canonical_job and listener_id else "")
            ).strip()
            raw_condition = raw.get("condition")
            acc_raw = raw.get("accessibility_issue", "no")

        if not listener_id or not canonical_job or not pair_id:
            malformed_count += 1
            continue

        # 5. Condition resolution & blinding integrity checks
        raw_cond_token = "" if raw_condition is None else str(raw_condition).strip().lower()
        needs_unblinding = raw_cond_token in BLINDED_CONDITION_MARKERS

        # Stimulus code leakage check on blinded records (or whenever unblinding via key)
        if stimulus_code and (
            needs_unblinding
            or fmt in {"paired_blinded_listener_bundle", "blinded_listener_outcome"}
            or bool(stimulus_to_condition)
        ):
            leak_match = STIMULUS_LEAKAGE_RE.search(stimulus_code)
            if leak_match:
                blinding_violations.append(
                    {
                        "type": "stimulus_code_leakage",
                        "source": source_label,
                        "record_index": idx,
                        "listener_id": listener_id,
                        "stimulus_code": stimulus_code,
                        "leaked_token": leak_match.group(1),
                        "detail": (
                            f"Stimulus code '{stimulus_code}' leaks condition token "
                            f"'{leak_match.group(1)}'."
                        ),
                    }
                )
                continue

        if needs_unblinding:
            if not stimulus_code or stimulus_code not in stimulus_to_condition:
                blinding_violations.append(
                    {
                        "type": "unmapped_stimulus_code",
                        "source": source_label,
                        "record_index": idx,
                        "listener_id": listener_id,
                        "stimulus_code": stimulus_code,
                        "detail": (
                            f"Blinded observation stimulus_code '{stimulus_code}' "
                            "is missing from blinding key."
                        ),
                    }
                )
                continue
            resolved_condition = stimulus_to_condition[stimulus_code]
        else:
            resolved_condition = normalize_condition(raw_condition)
            if resolved_condition is None:
                malformed_count += 1
                continue
            # Cross-check against blinding key if stimulus_code is in key
            if stimulus_code and stimulus_code in stimulus_to_condition:
                key_cond = stimulus_to_condition[stimulus_code]
                if key_cond != resolved_condition:
                    blinding_violations.append(
                        {
                            "type": "blinding_key_mismatch",
                            "source": source_label,
                            "record_index": idx,
                            "listener_id": listener_id,
                            "stimulus_code": stimulus_code,
                            "detail": (
                                f"Condition '{resolved_condition}' conflicts with blinding key "
                                f"condition '{key_cond}' for stimulus '{stimulus_code}'."
                            ),
                        }
                    )
                    continue

        # 6. Score extraction
        composite_score, task_scores, score_err = _extract_score_fields(responses)
        if score_err == "missing_score":
            missing_score_count += 1
            continue
        if score_err is not None or composite_score is None:
            malformed_count += 1
            continue

        # 7. Presentation order (record-level or cohort packet assignment)
        pres_order_raw = raw.get("presentation_order") or responses.get("presentation_order")
        pres_order: list[str] | None = None
        if isinstance(pres_order_raw, list) and len(pres_order_raw) >= 2:
            pres_order = [str(x).strip() for x in pres_order_raw]
        elif (canonical_job, listener_id) in assignment_orders:
            pres_order = assignment_orders[(canonical_job, listener_id)]

        acc_issue = str(acc_raw).strip().lower() in {"yes", "true", "1"}

        obs = NormalizedObservation(
            source_format=fmt,
            canonical_job=canonical_job,
            pair_id=pair_id,
            listener_id=listener_id,
            condition=resolved_condition,
            stimulus_code=stimulus_code,
            composite_score=composite_score,
            task_scores=task_scores,
            accessibility_issue=acc_issue,
            synthetic=is_synthetic,
            presentation_order=pres_order,
        )
        slot_key = (canonical_job, pair_id, listener_id, resolved_condition)
        grouped_by_slot[slot_key].append(obs)

    # Reject duplicate (canonical_job, pair_id, listener_id, condition) slots fail-closed
    valid_by_pair: dict[tuple[str, str, str], dict[str, NormalizedObservation]] = defaultdict(dict)
    for (job, pair_id, listener_id, condition), slot_obs in sorted(grouped_by_slot.items()):
        if len(slot_obs) > 1:
            duplicate_count += len(slot_obs) - 1
            blinding_violations.append(
                {
                    "type": "duplicate_observation",
                    "canonical_job": job,
                    "pair_id": pair_id,
                    "listener_id": listener_id,
                    "condition": condition,
                    "count": len(slot_obs),
                    "detail": (
                        f"Duplicate observations ({len(slot_obs)}) for "
                        f"({listener_id}, {pair_id}, {job}, {condition}); excluded fail-closed."
                    ),
                }
            )
            continue
        obs = slot_obs[0]
        if obs.synthetic:
            synthetic_included_count += 1
        valid_by_pair[(job, pair_id, listener_id)][condition] = obs

    # Pair before/after records & track unpaired entries + order counterbalancing
    paired_records: list[dict[str, Any]] = []
    unpaired_before_only: list[dict[str, str]] = []
    unpaired_after_only: list[dict[str, str]] = []

    before_first_count = 0
    after_first_count = 0

    for (job, pair_id, listener_id), pair_map in sorted(valid_by_pair.items()):
        has_before = "before" in pair_map
        has_after = "after" in pair_map
        if has_before and not has_after:
            unpaired_before_only.append(
                {"canonical_job": job, "pair_id": pair_id, "listener_id": listener_id}
            )
            continue
        if has_after and not has_before:
            unpaired_after_only.append(
                {"canonical_job": job, "pair_id": pair_id, "listener_id": listener_id}
            )
            continue

        obs_b = pair_map["before"]
        obs_a = pair_map["after"]
        delta = obs_a.composite_score - obs_b.composite_score

        # Order counterbalancing audit
        pres_order = obs_b.presentation_order or obs_a.presentation_order
        if pres_order and len(pres_order) >= 2:
            first_code = pres_order[0]
            first_cond = stimulus_to_condition.get(first_code) or normalize_condition(first_code)
            if first_cond == "before":
                before_first_count += 1
            elif first_cond == "after":
                after_first_count += 1

        paired_records.append(
            {
                "canonical_job": job,
                "pair_id": pair_id,
                "listener_id": listener_id,
                "before_score": obs_b.composite_score,
                "after_score": obs_a.composite_score,
                "delta": delta,
                "before_task_scores": obs_b.task_scores,
                "after_task_scores": obs_a.task_scores,
                "accessibility_issue": obs_b.accessibility_issue or obs_a.accessibility_issue,
                "synthetic": obs_b.synthetic or obs_a.synthetic,
            }
        )

    total_with_order = before_first_count + after_first_count
    order_balance_ratio = (
        round(min(before_first_count, after_first_count) / total_with_order, 6)
        if total_with_order > 0
        else None
    )

    # Aggregate per canonical_job and overall_cohort
    by_job_records: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in paired_records:
        by_job_records[rec["canonical_job"]].append(rec)

    by_job: dict[str, Any] = {}
    for job in sorted(by_job_records):
        job_recs = by_job_records[job]
        job_synth = sum(1 for r in job_recs if r["synthetic"])
        by_job[job] = _summarize_paired_group(
            job_recs,
            alpha=alpha,
            bootstrap_resamples=bootstrap_resamples,
            seed=seed,
            min_pairs=min_pairs,
            blinding_violations_count=len(blinding_violations),
            rejected_consent_count=rejected_consent_count,
            synthetic_included_count=job_synth,
        )

    overall_cohort = _summarize_paired_group(
        paired_records,
        alpha=alpha,
        bootstrap_resamples=bootstrap_resamples,
        seed=seed,
        min_pairs=min_pairs,
        blinding_violations_count=len(blinding_violations),
        rejected_consent_count=rejected_consent_count,
        synthetic_included_count=synthetic_included_count,
    )

    mode = (
        "synthetic_dry_run"
        if (allow_synthetic and synthetic_included_count > 0)
        else "real_pilot_evaluation"
    )

    return {
        "schema_version": SCHEMA_VERSION,
        "record_type": RECORD_TYPE,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": mode,
        "cohort_ids": sorted(set(cohort_ids)),
        # HARD epistemic invariants (never mutated by statistical significance)
        "epistemic_status": EPISTEMIC_STATUS,
        "promoted_jobs": PROMOTED_JOBS,
        "total_jobs": TOTAL_CANONICAL_JOBS,
        "promotion_eligible": PROMOTION_ELIGIBLE,
        "claim_boundary": CLAIM_BOUNDARY,
        "parameters": {
            "allow_synthetic": allow_synthetic,
            "min_pairs": min_pairs,
            "alpha": alpha,
            "bootstrap_resamples": bootstrap_resamples,
            "seed": seed,
        },
        "ingestion_summary": {
            "raw_observations": len(raw_observations),
            "valid_complete_pairs": len(paired_records),
            "distinct_jobs_observed": len(by_job),
            "rejected_consent_count": rejected_consent_count,
            "rejected_synthetic_count": rejected_synthetic_count,
            "synthetic_included_count": synthetic_included_count,
            "missing_score_count": missing_score_count,
            "malformed_count": malformed_count,
            "duplicate_count": duplicate_count,
        },
        "blinding_integrity": {
            "passed": len(blinding_violations) == 0,
            "violation_count": len(blinding_violations),
            "violations": blinding_violations,
            "order_counterbalancing": {
                "before_first_count": before_first_count,
                "after_first_count": after_first_count,
                "total_with_order": total_with_order,
                "order_balance_ratio": order_balance_ratio,
            },
        },
        "unpaired_entries": {
            "unpaired_before_only_count": len(unpaired_before_only),
            "unpaired_after_only_count": len(unpaired_after_only),
            "unpaired_before_only": unpaired_before_only,
            "unpaired_after_only": unpaired_after_only,
        },
        "overall_cohort": overall_cohort,
        "by_job": by_job,
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a concise human-readable Markdown summary of the cohort aggregation report."""
    overall = report["overall_cohort"]
    ing = report["ingestion_summary"]
    blind = report["blinding_integrity"]
    unpaired = report["unpaired_entries"]
    gate = overall["gate_evaluation"]
    ci = overall.get("bootstrap_ci_95")
    ira = overall.get("inter_rater_agreement", {})

    def _fmt(val: Any, digits: int = 4) -> str:
        if val is None:
            return "N/A"
        if isinstance(val, float):
            return f"{val:.{digits}f}"
        return str(val)

    ci_str = f"[{ci['low']:.4f}, {ci['high']:.4f}]" if ci else "N/A"
    ira_str = (
        f"kappa={_fmt(ira.get('primary_kappa'))}, agreement={_fmt(ira.get('percent_agreement'))}, "
        f"ICC(2,1)={_fmt(ira.get('icc_2_1'))}"
        if ira.get("available")
        else f"N/A ({ira.get('reason', 'unavailable')})"
    )

    lines = [
        "# Paired Blinded Listener Pilot Cohort Report",
        "",
        f"- **Epistemic Status:** `{report['epistemic_status']}` ({report['promoted_jobs']}/{report['total_jobs']} promoted; `promotion_eligible={report['promotion_eligible']}`)",
        f"- **Mode:** `{report['mode']}`",
        f"- **Overall Gate Status:** `{gate['gate_status']}`",
        f"- **Claim Boundary:** {report['claim_boundary']}",
        "",
        "## Ingestion & Blinding Integrity",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Raw observations | {ing['raw_observations']} |",
        f"| Complete paired records | {ing['valid_complete_pairs']} |",
        f"| Distinct canonical jobs | {ing['distinct_jobs_observed']} |",
        f"| Blinding integrity passed | `{blind['passed']}` ({blind['violation_count']} violations) |",
        f"| Rejected unconsented | {ing['rejected_consent_count']} |",
        f"| Rejected synthetic | {ing['rejected_synthetic_count']} |",
        f"| Unpaired (before only / after only) | {unpaired['unpaired_before_only_count']} / {unpaired['unpaired_after_only_count']} |",
        f"| Missing scores / Malformed | {ing['missing_score_count']} / {ing['malformed_count']} |",
        f"| Order balance ratio | {_fmt(blind['order_counterbalancing']['order_balance_ratio'])} |",
        "",
        "## Overall Cohort Paired Statistics",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Pairs (n) | {overall['n_pairs']} |",
        f"| Mean Before / After / Delta | {_fmt(overall['mean_before'])} / {_fmt(overall['mean_after'])} / {_fmt(overall['mean_delta'])} |",
        f"| Median Before / After / Delta | {_fmt(overall['median_before'])} / {_fmt(overall['median_after'])} / {_fmt(overall['median_delta'])} |",
        f"| SD Delta | {_fmt(overall['sd_delta'])} |",
        f"| Wins / Losses / Ties | {overall['wins']} / {overall['losses']} / {overall['ties']} |",
        f"| Non-tie Win Rate | {_fmt(overall['non_tie_win_rate'])} |",
        f"| Sign Test (exact 2-sided p) | {_fmt(overall['sign_test_p'])} |",
        f"| Wilcoxon Signed-Rank (W / p / method) | {_fmt(overall['wilcoxon_w'])} / {_fmt(overall['wilcoxon_p'])} ({overall['wilcoxon_method']}) |",
        f"| Bootstrap 95% CI (mean delta) | {ci_str} |",
        f"| Inter-Rater Agreement | {ira_str} |",
        "",
    ]

    if report["by_job"]:
        lines.extend(
            [
                "## Per-Job Paired Summary",
                "",
                "| Canonical Job | n | Mean Delta | Wins/Losses/Ties | Sign p | Wilcoxon p | Gate Status |",
                "|---|---:|---:|---|---:|---:|---|",
            ]
        )
        for job, stats in report["by_job"].items():
            wlt = f"{stats['wins']}/{stats['losses']}/{stats['ties']}"
            lines.append(
                f"| `{job}` | {stats['n_pairs']} | {_fmt(stats['mean_delta'])} | {wlt} | "
                f"{_fmt(stats['sign_test_p'])} | {_fmt(stats['wilcoxon_p'])} | `{stats['gate_evaluation']['gate_status']}` |"
            )
        lines.append("")

    if blind["violations"]:
        lines.extend(["## Blinding & Integrity Violations", ""])
        for v in blind["violations"]:
            lines.append(f"- `{v.get('type')}`: {v.get('detail')}")
        lines.append("")

    return "\n".join(lines) + "\n"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Aggregate paired before/after blinded listener pilot cohort bundles (pure stdlib)."
    )
    parser.add_argument(
        "--input",
        type=Path,
        nargs="+",
        required=True,
        help="One or more JSON/JSONL files or directories containing listener observations.",
    )
    parser.add_argument(
        "--blinding-key",
        type=Path,
        default=None,
        help="Optional external coordinator_only_blinding_key JSON or Horizon 3 cohort packet JSON.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write structured JSON report (read-only if omitted).",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=None,
        help="Optional path to write Markdown report (read-only if omitted).",
    )
    parser.add_argument(
        "--allow-synthetic",
        action="store_true",
        help="Allow synthetic:true records in dry-run mode (locks promotion_eligible=False).",
    )
    parser.add_argument(
        "--min-pairs",
        type=int,
        default=10,
        help="Minimum complete pairs per job for gate check (default: 10).",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Two-sided significance level for sign/Wilcoxon/CI (default: 0.05).",
    )
    parser.add_argument(
        "--bootstrap-resamples",
        type=int,
        default=2000,
        help="Deterministic bootstrap resamples (default: 2000).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20260401,
        help="RNG seed for deterministic bootstrap CI (default: 20260401).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit code 1 if any blinding, consent, synthetic, missing-score, or malformed violation occurs.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.min_pairs < 1 or not (0.0 < args.alpha < 1.0) or args.bootstrap_resamples < 1:
        print(
            "Error: invalid numeric arguments (--min-pairs >= 1, 0 < --alpha < 1, --bootstrap-resamples >= 1).",
            file=sys.stderr,
        )
        return 2

    try:
        input_files = _iter_input_files(args.input)
        if not input_files:
            print("Error: no JSON or JSONL input files found.", file=sys.stderr)
            return 2
        payloads: list[tuple[str, Any]] = []
        for path in input_files:
            for item in _load_json_or_jsonl(path):
                payloads.append((str(path), item))

        blinding_key_payload: Any | None = None
        if args.blinding_key is not None:
            if not args.blinding_key.is_file():
                raise FileNotFoundError(f"Blinding key file not found: {args.blinding_key}")
            blinding_key_payload = json.loads(args.blinding_key.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error loading input: {exc}", file=sys.stderr)
        return 2

    report = aggregate_pilot_cohort(
        payloads,
        blinding_key_payload=blinding_key_payload,
        allow_synthetic=args.allow_synthetic,
        min_pairs=args.min_pairs,
        alpha=args.alpha,
        bootstrap_resamples=args.bootstrap_resamples,
        seed=args.seed,
    )

    if args.json_out is not None:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.md_out is not None:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(render_markdown_report(report), encoding="utf-8")

    overall = report["overall_cohort"]
    gate_status = overall["gate_evaluation"]["gate_status"]
    blind = report["blinding_integrity"]
    ing = report["ingestion_summary"]

    print(
        f"pilot cohort aggregation: n_pairs={overall['n_pairs']}, "
        f"mean_delta={overall['mean_delta']}, "
        f"sign_p={overall['sign_test_p']}, "
        f"wilcoxon_p={overall['wilcoxon_p']}, "
        f"blinding_violations={blind['violation_count']}, "
        f"gate_status={gate_status}, "
        f"epistemic_status={report['epistemic_status']} "
        f"({report['promoted_jobs']}/{report['total_jobs']} promoted)"
    )

    if blind["violation_count"] > 0:
        return 1
    if args.strict and (
        ing["rejected_consent_count"] > 0
        or ing["rejected_synthetic_count"] > 0
        or ing["missing_score_count"] > 0
        or ing["malformed_count"] > 0
    ):
        return 1
    if overall["n_pairs"] == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
