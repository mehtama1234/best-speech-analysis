#!/usr/bin/env python3
"""End-to-end pilot cycle dry-run and statistical power analysis (pure Python 3.12 stdlib).

Orchestrates `scripts/aggregate_pilot_cohort.py` with:
1. Genuine paired statistical power & sample-size planning via `statistics.NormalDist`
   (paired normal N, Guenther paired-t small-sample N, Wilcoxon Pitman ARE `3/pi` and
   conservative `0.864` N, attrition-adjusted recruitment N, 18-job Bonferroni
   multiplicity-adjusted N, achieved power at observed N, MDE at observed N, and an
   MDE sensitivity grid on the 0-2 listener rubric scale).
2. Deterministic 18-job counterbalanced synthetic dry-run cohort generation exercising
   full blinding-key unblinding, non-leaking stimulus codes, multi-rater overlap
   (Cohen's kappa & ICC(2,1)), and exact 50/50 order counterbalancing.
3. Optional external `--input` cohort evaluation using observed `sd_delta` when available.

Read-only by default so CI (`git diff --exit-code`) stays clean; writes reports only
when `--write-report`, `--json-out`, or `--md-out` is explicitly requested.
Strictly enforces fail-closed epistemic invariants: all 18 canonical communication jobs
remain provisional (0/18 promoted, `promotion_eligible=False`).
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random
import statistics
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.aggregate_pilot_cohort import (  # noqa: E402
    _iter_input_files,
    _load_json_or_jsonl,
    aggregate_pilot_cohort,
)

SCHEMA_VERSION = "1.0"
RECORD_TYPE = "pilot_cycle_power_and_dry_run_report"
EPISTEMIC_STATUS = "provisional"
PROMOTED_JOBS = 0
TOTAL_CANONICAL_JOBS = 18
PROMOTION_ELIGIBLE = False

CLAIM_BOUNDARY = (
    "This pilot-cycle dry-run and statistical power report is for pipeline verification "
    "and sample-size planning only. All 18 canonical communication jobs remain strictly "
    "provisional (0/18 promoted, promotion_eligible=False); synthetic dry-runs, power "
    "calculations, and local pilot diagnostics never promote any job or establish causal "
    "effectiveness."
)

DEFAULT_SHARED_CARDS_PATH = ROOT / "research" / "shared-lesson-cards.json"
DEFAULT_READINESS_PATH = ROOT / "research" / "communication-job-promotion-readiness.json"
DEFAULT_JSON_OUT = ROOT / "research" / "pilot-cycle-dry-run.json"
DEFAULT_MD_OUT = ROOT / "writeups" / "pilot-cycle-dry-run.md"

WILCOXON_PITMAN_ARE = 3.0 / math.pi  # ~0.954929658551372 (normal parent)
WILCOXON_CONSERVATIVE_ARE = 0.864  # Hodges-Lehmann lower bound (continuous symmetric)
DEFAULT_SENSITIVITY_MDES: tuple[float, ...] = (0.20, 0.30, 0.40, 0.50, 0.75)

# Subset of the 6 listener tasks on the 0-2 blind rubric exercised in synthetic dry-runs
SYNTHETIC_RUBRIC_TASKS: tuple[str, ...] = (
    "main_point_recall",
    "evidence_or_example_identification",
    "limit_or_condition_identification",
)


def _round_opt(value: float | None, digits: int = 6) -> float | None:
    if value is None:
        return None
    return round(float(value), digits)


def _validate_finite_float(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number.")
    fval = float(value)
    if not math.isfinite(fval):
        raise ValueError(f"{name} must be finite (got {value}).")
    return fval


def _sample_sizes_for_z(
    cohens_dz: float,
    z_alpha: float,
    z_beta: float,
    attrition_rate: float,
) -> dict[str, int]:
    """Compute paired normal, Guenther paired-t, Wilcoxon ARE, and attrition-adjusted N."""
    base = ((z_alpha + z_beta) / cohens_dz) ** 2
    n_paired_normal = max(2, math.ceil(base))
    # Guenther (1981) small-sample paired-t approximation: n_normal + z_alpha^2 / 2
    n_paired_t_approx = max(2, math.ceil(base + (z_alpha ** 2) / 2.0))
    n_wilcoxon_pitman = max(2, math.ceil(n_paired_t_approx / WILCOXON_PITMAN_ARE))
    n_wilcoxon_conservative = max(2, math.ceil(n_paired_t_approx / WILCOXON_CONSERVATIVE_ARE))
    n_recruit_attrition_adjusted = max(
        2, math.ceil(n_wilcoxon_pitman / (1.0 - attrition_rate))
    )
    return {
        "n_paired_normal": n_paired_normal,
        "n_paired_t_approx": n_paired_t_approx,
        "n_wilcoxon_pitman": n_wilcoxon_pitman,
        "n_wilcoxon_conservative": n_wilcoxon_conservative,
        "n_recruit_attrition_adjusted": n_recruit_attrition_adjusted,
    }


def compute_paired_power_analysis(
    *,
    mde: float = 0.35,
    sd_delta: float = 0.65,
    alpha: float = 0.05,
    target_power: float = 0.80,
    attrition_rate: float = 0.20,
    observed_n: int = 0,
    num_jobs_multiplicity: int = TOTAL_CANONICAL_JOBS,
    sd_source: str = "assumed",
    sensitivity_mdes: tuple[float, ...] = DEFAULT_SENSITIVITY_MDES,
) -> dict[str, Any]:
    """Compute two-sided paired power and sample-size analysis using `statistics.NormalDist`."""
    mde_f = _validate_finite_float("mde", mde)
    sd_f = _validate_finite_float("sd_delta", sd_delta)
    alpha_f = _validate_finite_float("alpha", alpha)
    power_f = _validate_finite_float("target_power", target_power)
    attrition_f = _validate_finite_float("attrition_rate", attrition_rate)

    if mde_f <= 0.0:
        raise ValueError(f"mde must be > 0 (got {mde_f}).")
    if sd_f <= 0.0:
        raise ValueError(f"sd_delta must be > 0 (got {sd_f}).")
    if not (0.0 < alpha_f < 1.0):
        raise ValueError(f"alpha must be in (0, 1) (got {alpha_f}).")
    if not (0.0 < power_f < 1.0):
        raise ValueError(f"target_power must be in (0, 1) (got {power_f}).")
    if not (0.0 <= attrition_f < 1.0):
        raise ValueError(f"attrition_rate must be in [0, 1) (got {attrition_f}).")
    if isinstance(observed_n, bool) or not isinstance(observed_n, int) or observed_n < 0:
        raise ValueError(f"observed_n must be a non-negative integer (got {observed_n}).")
    if (
        isinstance(num_jobs_multiplicity, bool)
        or not isinstance(num_jobs_multiplicity, int)
        or num_jobs_multiplicity < 1
    ):
        raise ValueError(
            f"num_jobs_multiplicity must be an integer >= 1 (got {num_jobs_multiplicity})."
        )

    norm = statistics.NormalDist()
    z_alpha = norm.inv_cdf(1.0 - alpha_f / 2.0)
    z_beta = norm.inv_cdf(power_f)
    cohens_dz = mde_f / sd_f

    unadjusted = _sample_sizes_for_z(cohens_dz, z_alpha, z_beta, attrition_f)

    alpha_bonferroni = alpha_f / num_jobs_multiplicity
    z_alpha_bonf = norm.inv_cdf(1.0 - alpha_bonferroni / 2.0)
    bonferroni = _sample_sizes_for_z(cohens_dz, z_alpha_bonf, z_beta, attrition_f)

    if observed_n >= 2:
        ncp = cohens_dz * math.sqrt(observed_n)
        achieved_power = norm.cdf(ncp - z_alpha) + norm.cdf(-ncp - z_alpha)
        mde_at_observed_n: float | None = (z_alpha + z_beta) * sd_f / math.sqrt(observed_n)
    else:
        achieved_power = 0.0
        mde_at_observed_n = None

    sensitivity_grid: list[dict[str, Any]] = []
    for grid_mde in sensitivity_mdes:
        gm = _validate_finite_float("sensitivity_mde", grid_mde)
        if gm <= 0.0:
            raise ValueError(f"sensitivity_mde must be > 0 (got {gm}).")
        g_dz = gm / sd_f
        g_sizes = _sample_sizes_for_z(g_dz, z_alpha, z_beta, attrition_f)
        sensitivity_grid.append(
            {
                "mde": round(gm, 4),
                "cohens_dz": round(g_dz, 6),
                **g_sizes,
            }
        )

    return {
        "inputs": {
            "mde": round(mde_f, 6),
            "sd_delta": round(sd_f, 6),
            "sd_source": sd_source,
            "alpha": round(alpha_f, 6),
            "target_power": round(power_f, 6),
            "attrition_rate": round(attrition_f, 6),
            "observed_n": observed_n,
            "num_jobs_multiplicity": num_jobs_multiplicity,
        },
        "critical_values": {
            "z_alpha_two_sided": round(z_alpha, 6),
            "z_beta": round(z_beta, 6),
            "alpha_bonferroni": round(alpha_bonferroni, 8),
            "z_alpha_bonferroni_two_sided": round(z_alpha_bonf, 6),
            "cohens_dz": round(cohens_dz, 6),
            "wilcoxon_pitman_are": round(WILCOXON_PITMAN_ARE, 6),
            "wilcoxon_conservative_are": WILCOXON_CONSERVATIVE_ARE,
        },
        "required_n": unadjusted,
        "bonferroni_multiplicity": {
            "num_jobs": num_jobs_multiplicity,
            "alpha_adjusted": round(alpha_bonferroni, 8),
            "n_paired_normal": bonferroni["n_paired_normal"],
            "n_paired_t_approx": bonferroni["n_paired_t_approx"],
            "n_wilcoxon_pitman": bonferroni["n_wilcoxon_pitman"],
            "n_wilcoxon_conservative": bonferroni["n_wilcoxon_conservative"],
            "n_recruit_attrition_adjusted": bonferroni["n_recruit_attrition_adjusted"],
        },
        "observed_n_diagnostics": {
            "observed_n": observed_n,
            "achieved_power_at_observed_n": round(achieved_power, 6),
            "mde_at_observed_n": _round_opt(mde_at_observed_n),
        },
        "sensitivity_grid": sensitivity_grid,
    }


def load_canonical_jobs(cards_path: Path = DEFAULT_SHARED_CARDS_PATH) -> list[str]:
    """Load the 18 canonical communication job IDs from shared-lesson-cards.json."""
    data = json.loads(cards_path.read_text(encoding="utf-8"))
    cards = data.get("cards", [])
    jobs = [str(card["canonical_job"]).strip() for card in cards if card.get("canonical_job")]
    unique_jobs = list(dict.fromkeys(jobs))
    if len(unique_jobs) != TOTAL_CANONICAL_JOBS:
        raise ValueError(
            f"Expected {TOTAL_CANONICAL_JOBS} unique canonical jobs in {cards_path}, "
            f"found {len(unique_jobs)}."
        )
    return unique_jobs


def load_promotion_readiness(
    readiness_path: Path = DEFAULT_READINESS_PATH,
) -> dict[str, Any]:
    """Load per-job open blocker counts from communication-job-promotion-readiness.json."""
    if not readiness_path.is_file():
        return {"promotion_ready_count": 0, "by_job": {}}
    data = json.loads(readiness_path.read_text(encoding="utf-8"))
    by_job: dict[str, dict[str, Any]] = {}
    for card in data.get("cards", []):
        job = str(card.get("canonical_job", "")).strip()
        if not job:
            continue
        blockers = card.get("blockers", [])
        by_job[job] = {
            "status": card.get("status", "provisional_not_promotion_ready"),
            "open_blocker_count": len(blockers) if isinstance(blockers, list) else 0,
        }
    return {
        "promotion_ready_count": int(data.get("promotion_ready_count", 0)),
        "by_job": by_job,
    }


def _clamp_rubric_score(val: float) -> float:
    """Round to nearest 0.5 step within the [0.0, 2.0] blind listener rubric scale."""
    clamped = max(0.0, min(2.0, val))
    return round(clamped * 2.0) / 2.0


def generate_synthetic_pilot_bundle(
    canonical_jobs: list[str],
    *,
    pairs_per_job: int = 12,
    seed: int = 20260401,
) -> dict[str, Any]:
    """Generate a deterministic, counterbalanced 18-job synthetic dry-run bundle.

    Exercises:
    - Clean non-leaking stimulus codes (`STIM-J{idx:02d}-X`, `STIM-J{idx:02d}-Y`)
    - Blinded observations (`condition="unknown_or_blinded"`) unblinded via `blinding_key`
    - Multi-rater overlap (`BLD-R01`, `BLD-R02`) so Cohen's kappa, Fleiss' kappa, and
      ICC(2,1) are genuinely computed by `aggregate_pilot_cohort`
    - Exact 50/50 presentation order counterbalancing when `pairs_per_job` is even
    - `synthetic=True` on every observation so gate status locks to `blocked_synthetic_only`
    """
    if isinstance(pairs_per_job, bool) or not isinstance(pairs_per_job, int) or pairs_per_job < 1:
        raise ValueError(f"pairs_per_job must be an integer >= 1 (got {pairs_per_job}).")
    if not canonical_jobs:
        raise ValueError("canonical_jobs must be non-empty.")

    rng = random.Random(seed)
    blinding_key: list[dict[str, str]] = []
    stimulus_assignments: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []

    raters = ("BLD-R01", "BLD-R02")

    for job_idx, job in enumerate(canonical_jobs, start=1):
        stim_b = f"STIM-J{job_idx:02d}-X"
        stim_a = f"STIM-J{job_idx:02d}-Y"
        blinding_key.append(
            {
                "canonical_job": job,
                "stimulus_x_code": stim_b,
                "stimulus_x_condition": "condition_b_control_baseline",
                "stimulus_y_code": stim_a,
                "stimulus_y_condition": "condition_a_lesson_scaffold",
            }
        )
        stimulus_assignments.append(
            {
                "canonical_job": job,
                "listener_id": raters[0],
                "presentation_order": [stim_b, stim_a],
            }
        )
        stimulus_assignments.append(
            {
                "canonical_job": job,
                "listener_id": raters[1],
                "presentation_order": [stim_a, stim_b],
            }
        )

        # Pair items across 2 raters for overlap; handle odd pairs_per_job cleanly
        n_shared_items = pairs_per_job // 2
        has_extra_single = (pairs_per_job % 2) == 1
        total_items = n_shared_items + (1 if has_extra_single else 0)

        for item_idx in range(total_items):
            pair_id = f"SYN-J{job_idx:02d}-P{item_idx + 1:02d}"
            item_raters = raters if item_idx < n_shared_items else (raters[0],)

            # Shared latent item baseline + latent scaffold lift on the 0-2 rubric scale
            # Mix positive lifts, ties, and occasional negative deltas for realistic variance
            item_before_latent: dict[str, float] = {}
            item_after_latent: dict[str, float] = {}
            regime_roll = rng.random()
            if regime_roll < 0.65:
                latent_lift = rng.uniform(0.35, 0.90)
            elif regime_roll < 0.85:
                latent_lift = 0.0
            else:
                latent_lift = rng.uniform(-0.60, -0.25)

            for task in SYNTHETIC_RUBRIC_TASKS:
                b_lat = rng.choice((0.5, 1.0, 1.0, 1.5))
                item_before_latent[task] = b_lat
                item_after_latent[task] = b_lat + latent_lift

            for rater_idx, listener_id in enumerate(item_raters):
                # Exact 50/50 counterbalancing per shared item
                before_first = ((item_idx + rater_idx) % 2) == 0
                order = [stim_b, stim_a] if before_first else [stim_a, stim_b]

                before_scores: dict[str, float] = {}
                after_scores: dict[str, float] = {}
                for task in SYNTHETIC_RUBRIC_TASKS:
                    # Small rater noise keeps inter-rater agreement realistic & high
                    noise_b = rng.choice((-0.5, 0.0, 0.0, 0.0, 0.5))
                    noise_a = rng.choice((-0.5, 0.0, 0.0, 0.0, 0.5))
                    before_scores[task] = _clamp_rubric_score(item_before_latent[task] + noise_b)
                    after_scores[task] = _clamp_rubric_score(item_after_latent[task] + noise_a)

                for stim_code, scores in ((stim_b, before_scores), (stim_a, after_scores)):
                    observations.append(
                        {
                            "pair_id": pair_id,
                            "listener_id": listener_id,
                            "canonical_job": job,
                            "stimulus_code": stim_code,
                            "condition": "unknown_or_blinded",
                            "presentation_order": order,
                            "scores": scores,
                            "accessibility_issue": "no",
                            "consent_confirmed": True,
                            "synthetic": True,
                            "blinding_broken": False,
                        }
                    )

    return {
        "schema_version": "1.0",
        "record_type": "paired_blinded_listener_bundle",
        "cohort_id": f"synthetic-pilot-cycle-seed-{seed}",
        "synthetic": True,
        "blinding_key": blinding_key,
        "stimulus_assignments": stimulus_assignments,
        "observations": observations,
    }


def _select_sd_for_power(
    group_stats: dict[str, Any],
    assumed_sd: float,
) -> tuple[float, str]:
    n_pairs = int(group_stats.get("n_pairs", 0))
    obs_sd = group_stats.get("sd_delta")
    if n_pairs >= 2 and isinstance(obs_sd, (int, float)) and not isinstance(obs_sd, bool):
        if math.isfinite(obs_sd) and obs_sd > 0.0:
            return float(obs_sd), "observed"
    return assumed_sd, "assumed"


def run_pilot_cycle(
    *,
    input_payloads: list[tuple[str, Any]] | None = None,
    blinding_key_payload: Any | None = None,
    allow_synthetic: bool = False,
    jobs_filter: list[str] | None = None,
    pairs_per_job: int = 12,
    mde: float = 0.35,
    assumed_sd: float = 0.65,
    alpha: float = 0.05,
    target_power: float = 0.80,
    attrition_rate: float = 0.20,
    min_pairs: int = 10,
    bootstrap_resamples: int = 500,
    seed: int = 20260401,
    cards_path: Path = DEFAULT_SHARED_CARDS_PATH,
    readiness_path: Path = DEFAULT_READINESS_PATH,
) -> dict[str, Any]:
    """Run pilot cohort aggregation + paired power analysis with fail-closed epistemic checks."""
    all_canonical_jobs = load_canonical_jobs(cards_path)
    readiness = load_promotion_readiness(readiness_path)

    if jobs_filter is not None:
        unknown = [j for j in jobs_filter if j not in all_canonical_jobs]
        if unknown:
            raise ValueError(f"Unknown canonical job(s): {', '.join(unknown)}")
        selected_jobs = list(dict.fromkeys(jobs_filter))
    else:
        selected_jobs = list(all_canonical_jobs)

    is_synthetic_dry_run = input_payloads is None
    if is_synthetic_dry_run:
        bundle = generate_synthetic_pilot_bundle(
            selected_jobs,
            pairs_per_job=pairs_per_job,
            seed=seed,
        )
        effective_payloads: list[tuple[str, Any]] = [("synthetic_dry_run", bundle)]
        effective_allow_synthetic = True
    else:
        effective_payloads = input_payloads
        effective_allow_synthetic = allow_synthetic

    cohort_report = aggregate_pilot_cohort(
        effective_payloads,
        blinding_key_payload=blinding_key_payload,
        allow_synthetic=effective_allow_synthetic,
        min_pairs=min_pairs,
        alpha=alpha,
        bootstrap_resamples=bootstrap_resamples,
        seed=seed,
    )

    overall_stats = cohort_report["overall_cohort"]
    overall_sd, overall_sd_source = _select_sd_for_power(overall_stats, assumed_sd)
    overall_power = compute_paired_power_analysis(
        mde=mde,
        sd_delta=overall_sd,
        alpha=alpha,
        target_power=target_power,
        attrition_rate=attrition_rate,
        observed_n=int(overall_stats["n_pairs"]),
        num_jobs_multiplicity=TOTAL_CANONICAL_JOBS,
        sd_source=overall_sd_source,
    )

    per_job_power: dict[str, Any] = {}
    for job, job_stats in cohort_report["by_job"].items():
        job_sd, job_sd_source = _select_sd_for_power(job_stats, assumed_sd)
        per_job_power[job] = compute_paired_power_analysis(
            mde=mde,
            sd_delta=job_sd,
            alpha=alpha,
            target_power=target_power,
            attrition_rate=attrition_rate,
            observed_n=int(job_stats["n_pairs"]),
            num_jobs_multiplicity=TOTAL_CANONICAL_JOBS,
            sd_source=job_sd_source,
        )

    # 18-job cohort readiness table joining promotion readiness blockers
    readiness_by_job = readiness.get("by_job", {})
    cohort_readiness_summary: list[dict[str, Any]] = []
    for job in all_canonical_jobs:
        j_stats = cohort_report["by_job"].get(job)
        r_info = readiness_by_job.get(job, {})
        cohort_readiness_summary.append(
            {
                "canonical_job": job,
                "observed_pairs": int(j_stats["n_pairs"]) if j_stats else 0,
                "gate_status": (
                    j_stats["gate_evaluation"]["gate_status"]
                    if j_stats
                    else "not_observed_in_run"
                ),
                "open_blocker_count": int(r_info.get("open_blocker_count", 0)),
                "epistemic_status": EPISTEMIC_STATUS,
                "promotion_eligible": PROMOTION_ELIGIBLE,
            }
        )

    # Fail-closed epistemic and integrity invariant checks
    by_job_reports = cohort_report["by_job"]
    order_ratio = cohort_report["blinding_integrity"]["order_counterbalancing"][
        "order_balance_ratio"
    ]
    invariant_checks: dict[str, bool] = {
        "epistemic_status_is_provisional": cohort_report["epistemic_status"] == EPISTEMIC_STATUS,
        "promoted_jobs_is_zero": cohort_report["promoted_jobs"] == PROMOTED_JOBS,
        "total_jobs_is_18": cohort_report["total_jobs"] == TOTAL_CANONICAL_JOBS,
        "promotion_eligible_is_false": cohort_report["promotion_eligible"] is False,
        "readiness_promotion_ready_count_is_zero": readiness.get("promotion_ready_count", 0) == 0,
        "blinding_integrity_passed": cohort_report["blinding_integrity"]["passed"] is True,
    }
    if is_synthetic_dry_run:
        invariant_checks["mode_is_synthetic_dry_run"] = (
            cohort_report["mode"] == "synthetic_dry_run"
        )
        invariant_checks["overall_blocked_synthetic_only"] = (
            overall_stats["gate_evaluation"]["gate_status"] == "blocked_synthetic_only"
        )
        invariant_checks["all_jobs_blocked_synthetic_only"] = bool(by_job_reports) and all(
            stats["gate_evaluation"]["gate_status"] == "blocked_synthetic_only"
            for stats in by_job_reports.values()
        )
        invariant_checks["all_selected_jobs_present"] = set(by_job_reports.keys()) == set(
            selected_jobs
        )
        if pairs_per_job % 2 == 0:
            invariant_checks["exact_50_50_order_balance"] = (
                order_ratio is not None and abs(order_ratio - 0.5) <= 1e-9
            )

    invariants_passed = all(invariant_checks.values())

    return {
        "schema_version": SCHEMA_VERSION,
        "record_type": RECORD_TYPE,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "mode": cohort_report["mode"],
        "is_synthetic_dry_run": is_synthetic_dry_run,
        # HARD epistemic invariants (never mutated by statistical significance)
        "epistemic_status": EPISTEMIC_STATUS,
        "promoted_jobs": PROMOTED_JOBS,
        "total_jobs": TOTAL_CANONICAL_JOBS,
        "promotion_eligible": PROMOTION_ELIGIBLE,
        "claim_boundary": CLAIM_BOUNDARY,
        "parameters": {
            "jobs_requested": len(selected_jobs),
            "pairs_per_job": pairs_per_job if is_synthetic_dry_run else None,
            "mde": mde,
            "assumed_sd": assumed_sd,
            "alpha": alpha,
            "target_power": target_power,
            "attrition_rate": attrition_rate,
            "min_pairs": min_pairs,
            "bootstrap_resamples": bootstrap_resamples,
            "seed": seed,
            "allow_synthetic": effective_allow_synthetic,
        },
        "invariant_checks": {
            "passed": invariants_passed,
            "checks": invariant_checks,
        },
        "cohort_aggregation": cohort_report,
        "power_analysis": {
            "overall": overall_power,
            "by_job": per_job_power,
        },
        "readiness_summary": {
            "promotion_ready_count": readiness.get("promotion_ready_count", 0),
            "total_canonical_jobs": TOTAL_CANONICAL_JOBS,
            "jobs": cohort_readiness_summary,
        },
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    """Render a concise Markdown report combining cohort aggregation & power analysis."""
    cohort = report["cohort_aggregation"]
    overall = cohort["overall_cohort"]
    blind = cohort["blinding_integrity"]
    power = report["power_analysis"]["overall"]
    req = power["required_n"]
    bonf = power["bonferroni_multiplicity"]
    obs_diag = power["observed_n_diagnostics"]
    ira = overall.get("inter_rater_agreement", {})

    def _fmt(val: Any, digits: int = 4) -> str:
        if val is None:
            return "N/A"
        if isinstance(val, float):
            return f"{val:.{digits}f}"
        return str(val)

    ira_str = (
        f"kappa={_fmt(ira.get('primary_kappa'))}, agreement={_fmt(ira.get('percent_agreement'))}, "
        f"ICC(2,1)={_fmt(ira.get('icc_2_1'))}"
        if ira.get("available")
        else f"N/A ({ira.get('reason', 'unavailable')})"
    )

    lines = [
        "# Pilot Cycle Dry-Run & Statistical Power Analysis Report",
        "",
        f"- **Epistemic Status:** `{report['epistemic_status']}` ({report['promoted_jobs']}/{report['total_jobs']} promoted; `promotion_eligible={report['promotion_eligible']}`)",
        f"- **Mode:** `{report['mode']}`",
        f"- **Invariants Passed:** `{report['invariant_checks']['passed']}`",
        f"- **Overall Gate Status:** `{overall['gate_evaluation']['gate_status']}`",
        f"- **Claim Boundary:** {report['claim_boundary']}",
        "",
        "## Cohort Aggregation Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Complete paired records (n) | {overall['n_pairs']} |",
        f"| Distinct canonical jobs observed | {cohort['ingestion_summary']['distinct_jobs_observed']} / {report['total_jobs']} |",
        f"| Mean Before / After / Delta | {_fmt(overall['mean_before'])} / {_fmt(overall['mean_after'])} / {_fmt(overall['mean_delta'])} |",
        f"| SD Delta | {_fmt(overall['sd_delta'])} |",
        f"| Sign Test p / Wilcoxon p | {_fmt(overall['sign_test_p'])} / {_fmt(overall['wilcoxon_p'])} ({overall['wilcoxon_method']}) |",
        f"| Blinding Integrity | passed=`{blind['passed']}` ({blind['violation_count']} violations) |",
        f"| Order Balance Ratio | {_fmt(blind['order_counterbalancing']['order_balance_ratio'])} |",
        f"| Inter-Rater Agreement | {ira_str} |",
        "",
        "## Statistical Power & Sample-Size Planning (Overall)",
        "",
        "| Parameter / Estimate | Value |",
        "|---|---|",
        f"| Target MDE (0-2 rubric) / SD Delta ({power['inputs']['sd_source']}) | {_fmt(power['inputs']['mde'])} / {_fmt(power['inputs']['sd_delta'])} |",
        f"| Cohen's d_z | {_fmt(power['critical_values']['cohens_dz'])} |",
        f"| Two-sided alpha / Target power / Attrition | {_fmt(power['inputs']['alpha'])} / {_fmt(power['inputs']['target_power'])} / {_fmt(power['inputs']['attrition_rate'])} |",
        f"| Paired Normal N | {req['n_paired_normal']} |",
        f"| Guenther Paired-t Small-Sample N | {req['n_paired_t_approx']} |",
        f"| Wilcoxon Pitman ARE (3/pi) N | {req['n_wilcoxon_pitman']} |",
        f"| Wilcoxon Conservative (0.864) N | {req['n_wilcoxon_conservative']} |",
        f"| Attrition-Adjusted Recruitment N | {req['n_recruit_attrition_adjusted']} |",
        f"| 18-Job Bonferroni Paired-t / Wilcoxon / Recruit N | {bonf['n_paired_t_approx']} / {bonf['n_wilcoxon_pitman']} / {bonf['n_recruit_attrition_adjusted']} |",
        f"| Achieved Power at Observed N ({obs_diag['observed_n']}) | {_fmt(obs_diag['achieved_power_at_observed_n'])} |",
        f"| MDE at Observed N ({obs_diag['observed_n']}) | {_fmt(obs_diag['mde_at_observed_n'])} |",
        "",
        "## MDE Sensitivity Grid (0-2 Rubric Scale)",
        "",
        "| MDE | Cohen's d_z | Paired Normal N | Paired-t N | Wilcoxon Pitman N | Wilcoxon Conservative N | Attrition-Adjusted Recruit N |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for row in power["sensitivity_grid"]:
        lines.append(
            f"| {row['mde']:.2f} | {row['cohens_dz']:.4f} | {row['n_paired_normal']} | "
            f"{row['n_paired_t_approx']} | {row['n_wilcoxon_pitman']} | "
            f"{row['n_wilcoxon_conservative']} | {row['n_recruit_attrition_adjusted']} |"
        )
    lines.append("")

    if cohort["by_job"]:
        lines.extend(
            [
                "## Per-Job Summary",
                "",
                "| Canonical Job | n | Mean Delta | SD Delta | Required Recruit N | Gate Status |",
                "|---|---:|---:|---:|---:|---|",
            ]
        )
        by_job_power = report["power_analysis"]["by_job"]
        for job, stats in cohort["by_job"].items():
            jp = by_job_power[job]["required_n"]["n_recruit_attrition_adjusted"]
            lines.append(
                f"| `{job}` | {stats['n_pairs']} | {_fmt(stats['mean_delta'])} | "
                f"{_fmt(stats['sd_delta'])} | {jp} | `{stats['gate_evaluation']['gate_status']}` |"
            )
        lines.append("")

    return "\n".join(lines) + "\n"


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run end-to-end pilot cycle dry-run or external cohort evaluation with "
            "paired statistical power analysis (pure Python 3.12 stdlib, read-only by default)."
        )
    )
    parser.add_argument(
        "--input",
        type=Path,
        nargs="+",
        default=None,
        help="Optional JSON/JSONL files or directories for external cohort mode (omit for 18-job synthetic dry-run).",
    )
    parser.add_argument(
        "--blinding-key",
        type=Path,
        default=None,
        help="Optional external coordinator_only_blinding_key JSON or Horizon 3 cohort packet JSON.",
    )
    parser.add_argument(
        "--allow-synthetic",
        action="store_true",
        help="Allow synthetic:true records in external --input mode (locks promotion_eligible=False).",
    )
    parser.add_argument(
        "--jobs",
        type=str,
        default="all",
        help="Comma-separated canonical job IDs for synthetic dry-run, or 'all' (default: all 18).",
    )
    parser.add_argument(
        "--pairs-per-job",
        type=int,
        default=12,
        help="Paired observations per job in synthetic dry-run mode (default: 12).",
    )
    parser.add_argument(
        "--mde",
        type=float,
        default=0.35,
        help="Target minimum detectable effect on the 0-2 rubric scale (default: 0.35).",
    )
    parser.add_argument(
        "--assumed-sd",
        type=float,
        default=0.65,
        help="Fallback SD of paired deltas when observed SD is unavailable (default: 0.65).",
    )
    parser.add_argument(
        "--alpha",
        type=float,
        default=0.05,
        help="Two-sided significance level (default: 0.05).",
    )
    parser.add_argument(
        "--power",
        type=float,
        default=0.80,
        help="Target statistical power in (0, 1) (default: 0.80).",
    )
    parser.add_argument(
        "--attrition",
        type=float,
        default=0.20,
        help="Expected attrition rate in [0, 1) for recruitment N inflation (default: 0.20).",
    )
    parser.add_argument(
        "--min-pairs",
        type=int,
        default=10,
        help="Minimum complete pairs per job for cohort gate check (default: 10).",
    )
    parser.add_argument(
        "--bootstrap-resamples",
        type=int,
        default=500,
        help="Deterministic bootstrap resamples (default: 500).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=20260401,
        help="Deterministic RNG seed (default: 20260401).",
    )
    parser.add_argument(
        "--write-report",
        action="store_true",
        help="Opt-in: write JSON and Markdown reports (uses --json-out/--md-out or default paths).",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional explicit path to write JSON report.",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=None,
        help="Optional explicit path to write Markdown report.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    # Validate numeric arguments fail-closed (exit 2)
    try:
        mde_f = _validate_finite_float("--mde", args.mde)
        sd_f = _validate_finite_float("--assumed-sd", args.assumed_sd)
        alpha_f = _validate_finite_float("--alpha", args.alpha)
        power_f = _validate_finite_float("--power", args.power)
        attrition_f = _validate_finite_float("--attrition", args.attrition)
        if (
            args.pairs_per_job < 1
            or args.min_pairs < 1
            or args.bootstrap_resamples < 1
            or mde_f <= 0.0
            or sd_f <= 0.0
            or not (0.0 < alpha_f < 1.0)
            or not (0.0 < power_f < 1.0)
            or not (0.0 <= attrition_f < 1.0)
        ):
            raise ValueError(
                "Invalid numeric arguments (--pairs-per-job >= 1, --min-pairs >= 1, "
                "--bootstrap-resamples >= 1, --mde > 0, --assumed-sd > 0, "
                "0 < --alpha < 1, 0 < --power < 1, 0 <= --attrition < 1)."
            )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    jobs_filter: list[str] | None = None
    if args.jobs.strip().lower() != "all":
        jobs_filter = [j.strip() for j in args.jobs.split(",") if j.strip()]
        if not jobs_filter:
            print("Error: --jobs must be 'all' or a comma-separated list of job IDs.", file=sys.stderr)
            return 2

    input_payloads: list[tuple[str, Any]] | None = None
    blinding_key_payload: Any | None = None
    try:
        if args.input is not None:
            input_files = _iter_input_files(args.input)
            if not input_files:
                print("Error: no JSON or JSONL input files found.", file=sys.stderr)
                return 2
            input_payloads = []
            for path in input_files:
                for item in _load_json_or_jsonl(path):
                    input_payloads.append((str(path), item))
        if args.blinding_key is not None:
            if not args.blinding_key.is_file():
                raise FileNotFoundError(f"Blinding key file not found: {args.blinding_key}")
            blinding_key_payload = json.loads(args.blinding_key.read_text(encoding="utf-8"))
    except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error loading input: {exc}", file=sys.stderr)
        return 2

    try:
        report = run_pilot_cycle(
            input_payloads=input_payloads,
            blinding_key_payload=blinding_key_payload,
            allow_synthetic=args.allow_synthetic,
            jobs_filter=jobs_filter,
            pairs_per_job=args.pairs_per_job,
            mde=mde_f,
            assumed_sd=sd_f,
            alpha=alpha_f,
            target_power=power_f,
            attrition_rate=attrition_f,
            min_pairs=args.min_pairs,
            bootstrap_resamples=args.bootstrap_resamples,
            seed=args.seed,
        )
    except (FileNotFoundError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error running pilot cycle: {exc}", file=sys.stderr)
        return 2

    json_out = args.json_out
    md_out = args.md_out
    if args.write_report:
        if json_out is None:
            json_out = DEFAULT_JSON_OUT
        if md_out is None:
            md_out = DEFAULT_MD_OUT

    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if md_out is not None:
        md_out.parent.mkdir(parents=True, exist_ok=True)
        md_out.write_text(render_markdown_report(report), encoding="utf-8")

    cohort = report["cohort_aggregation"]
    overall = cohort["overall_cohort"]
    blind = cohort["blinding_integrity"]
    req = report["power_analysis"]["overall"]["required_n"]
    bonf = report["power_analysis"]["overall"]["bonferroni_multiplicity"]

    print(
        f"pilot cycle ({report['mode']}): "
        f"jobs={cohort['ingestion_summary']['distinct_jobs_observed']}/{report['total_jobs']}, "
        f"n_pairs={overall['n_pairs']}, "
        f"recruit_n={req['n_recruit_attrition_adjusted']} "
        f"(bonf_18={bonf['n_recruit_attrition_adjusted']}), "
        f"blinding_violations={blind['violation_count']}, "
        f"gate_status={overall['gate_evaluation']['gate_status']}, "
        f"epistemic_status={report['epistemic_status']} "
        f"({report['promoted_jobs']}/{report['total_jobs']} promoted, "
        f"promotion_eligible={report['promotion_eligible']})"
    )

    if blind["violation_count"] > 0:
        return 1
    if not report["invariant_checks"]["passed"]:
        return 1
    if overall["n_pairs"] == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
