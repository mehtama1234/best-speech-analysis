import json
import math
import statistics
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_pilot_cycle import (  # noqa: E402
    DEFAULT_JSON_OUT,
    DEFAULT_MD_OUT,
    compute_paired_power_analysis,
    generate_synthetic_pilot_bundle,
    load_canonical_jobs,
    run_pilot_cycle,
)


def _build_external_real_bundle(
    *,
    job: str = "opening",
    leaking_code: bool = False,
    blinding_broken: bool = False,
) -> dict:
    stim_b = "STIM-before-01" if leaking_code else "STIM-EXT-X1"
    stim_a = "STIM-after-01" if leaking_code else "STIM-EXT-Y1"
    blinding_key = [
        {
            "canonical_job": job,
            "stimulus_x_code": stim_b,
            "stimulus_x_condition": "condition_b_control_baseline",
            "stimulus_y_code": stim_a,
            "stimulus_y_condition": "condition_a_lesson_scaffold",
        }
    ]
    # 6 items x 2 raters = 12 pairs with non-zero variance and strong positive lift
    item_specs = [
        ("EXT-P01", 0.5, 1.5, 0.5, 1.5),
        ("EXT-P02", 0.5, 2.0, 0.5, 2.0),
        ("EXT-P03", 1.0, 1.5, 1.0, 1.5),
        ("EXT-P04", 0.5, 1.5, 0.5, 1.5),
        ("EXT-P05", 1.0, 2.0, 1.0, 2.0),
        ("EXT-P06", 0.5, 1.0, 0.5, 1.0),
    ]
    observations: list[dict] = []
    for idx, (pid, b1, a1, b2, a2) in enumerate(item_specs):
        for rater_idx, (lid, b_score, a_score) in enumerate(
            (("EXT-R01", b1, a1), ("EXT-R02", b2, a2))
        ):
            before_first = ((idx + rater_idx) % 2) == 0
            order = [stim_b, stim_a] if before_first else [stim_a, stim_b]
            for stim_code, score in ((stim_b, b_score), (stim_a, a_score)):
                observations.append(
                    {
                        "pair_id": pid,
                        "listener_id": lid,
                        "canonical_job": job,
                        "stimulus_code": stim_code,
                        "condition": "unknown_or_blinded",
                        "presentation_order": order,
                        "scores": {"main_point_recall": score},
                        "accessibility_issue": "no",
                        "consent_confirmed": True,
                        "synthetic": False,
                        "blinding_broken": blinding_broken and (idx == 0 and rater_idx == 0),
                    }
                )
    return {
        "schema_version": "1.0",
        "record_type": "paired_blinded_listener_bundle",
        "cohort_id": "external-real-test-cohort",
        "blinding_key": blinding_key,
        "observations": observations,
    }


class TestRunPilotCycle(unittest.TestCase):
    def test_power_analysis_analytical_values_and_observed_diagnostics(self) -> None:
        res = compute_paired_power_analysis(
            mde=0.5,
            sd_delta=0.5,
            alpha=0.05,
            target_power=0.80,
            attrition_rate=0.20,
            observed_n=25,
            num_jobs_multiplicity=18,
            sd_source="assumed",
        )
        norm = statistics.NormalDist()
        z_a = norm.inv_cdf(0.975)
        z_b = norm.inv_cdf(0.80)

        self.assertAlmostEqual(res["critical_values"]["z_alpha_two_sided"], z_a, places=5)
        self.assertAlmostEqual(res["critical_values"]["z_beta"], z_b, places=5)
        self.assertAlmostEqual(res["critical_values"]["cohens_dz"], 1.0, places=6)

        req = res["required_n"]
        self.assertEqual(req["n_paired_normal"], 8)
        self.assertEqual(req["n_paired_t_approx"], 10)
        self.assertEqual(req["n_wilcoxon_pitman"], 11)
        self.assertEqual(req["n_wilcoxon_conservative"], 12)
        self.assertEqual(req["n_recruit_attrition_adjusted"], 14)

        expected_power = norm.cdf(1.0 * math.sqrt(25) - z_a) + norm.cdf(-1.0 * math.sqrt(25) - z_a)
        expected_mde = (z_a + z_b) * 0.5 / math.sqrt(25)
        obs_diag = res["observed_n_diagnostics"]
        self.assertAlmostEqual(obs_diag["achieved_power_at_observed_n"], expected_power, places=5)
        self.assertAlmostEqual(obs_diag["mde_at_observed_n"], expected_mde, places=5)

        # Edge case: observed_n < 2
        res_small_n = compute_paired_power_analysis(mde=0.5, sd_delta=0.5, observed_n=1)
        self.assertEqual(res_small_n["observed_n_diagnostics"]["achieved_power_at_observed_n"], 0.0)
        self.assertIsNone(res_small_n["observed_n_diagnostics"]["mde_at_observed_n"])

    def test_power_analysis_monotonicity_and_bonferroni_exceeds_unadjusted(self) -> None:
        base = compute_paired_power_analysis(
            mde=0.35, sd_delta=0.65, alpha=0.05, target_power=0.80, attrition_rate=0.20
        )
        smaller_mde = compute_paired_power_analysis(
            mde=0.20, sd_delta=0.65, alpha=0.05, target_power=0.80, attrition_rate=0.20
        )
        higher_power = compute_paired_power_analysis(
            mde=0.35, sd_delta=0.65, alpha=0.05, target_power=0.90, attrition_rate=0.20
        )
        higher_attrition = compute_paired_power_analysis(
            mde=0.35, sd_delta=0.65, alpha=0.05, target_power=0.80, attrition_rate=0.35
        )
        larger_sd = compute_paired_power_analysis(
            mde=0.35, sd_delta=1.00, alpha=0.05, target_power=0.80, attrition_rate=0.20
        )

        self.assertGreater(
            smaller_mde["required_n"]["n_paired_t_approx"],
            base["required_n"]["n_paired_t_approx"],
        )
        self.assertGreater(
            higher_power["required_n"]["n_paired_t_approx"],
            base["required_n"]["n_paired_t_approx"],
        )
        self.assertGreater(
            higher_attrition["required_n"]["n_recruit_attrition_adjusted"],
            base["required_n"]["n_recruit_attrition_adjusted"],
        )
        self.assertGreater(
            larger_sd["required_n"]["n_paired_t_approx"],
            base["required_n"]["n_paired_t_approx"],
        )

        # 18-job Bonferroni must strictly exceed unadjusted across all sample-size tiers
        bonf = base["bonferroni_multiplicity"]
        for key in (
            "n_paired_normal",
            "n_paired_t_approx",
            "n_wilcoxon_pitman",
            "n_wilcoxon_conservative",
            "n_recruit_attrition_adjusted",
        ):
            self.assertGreater(bonf[key], base["required_n"][key], msg=f"Bonferroni <= unadjusted for {key}")

        # Sensitivity grid must be monotonically non-increasing as MDE increases
        grid = base["sensitivity_grid"]
        self.assertGreaterEqual(len(grid), 5)
        for prev, curr in zip(grid, grid[1:]):
            self.assertLess(prev["mde"], curr["mde"])
            self.assertGreaterEqual(prev["n_paired_t_approx"], curr["n_paired_t_approx"])
            self.assertGreaterEqual(
                prev["n_recruit_attrition_adjusted"], curr["n_recruit_attrition_adjusted"]
            )

    def test_end_to_end_18_job_synthetic_dry_run_determinism_and_provisional_invariants(self) -> None:
        r1 = run_pilot_cycle(pairs_per_job=12, bootstrap_resamples=200, seed=20260401)
        r2 = run_pilot_cycle(pairs_per_job=12, bootstrap_resamples=200, seed=20260401)

        # Strip timestamps before determinism check
        r1_cmp = json.loads(json.dumps(r1))
        r2_cmp = json.loads(json.dumps(r2))
        r1_cmp["generated_at"] = r2_cmp["generated_at"] = "FIXED"
        r1_cmp["cohort_aggregation"]["generated_at"] = "FIXED"
        r2_cmp["cohort_aggregation"]["generated_at"] = "FIXED"
        self.assertEqual(r1_cmp, r2_cmp)

        # Epistemic invariants
        self.assertEqual(r1["mode"], "synthetic_dry_run")
        self.assertTrue(r1["is_synthetic_dry_run"])
        self.assertEqual(r1["epistemic_status"], "provisional")
        self.assertEqual(r1["promoted_jobs"], 0)
        self.assertEqual(r1["total_jobs"], 18)
        self.assertIs(r1["promotion_eligible"], False)
        self.assertTrue(r1["invariant_checks"]["passed"])

        cohort = r1["cohort_aggregation"]
        self.assertEqual(cohort["mode"], "synthetic_dry_run")
        self.assertEqual(cohort["ingestion_summary"]["distinct_jobs_observed"], 18)
        self.assertEqual(cohort["overall_cohort"]["n_pairs"], 18 * 12)
        self.assertTrue(cohort["blinding_integrity"]["passed"])
        self.assertEqual(cohort["blinding_integrity"]["violation_count"], 0)
        self.assertAlmostEqual(
            cohort["blinding_integrity"]["order_counterbalancing"]["order_balance_ratio"],
            0.5,
            places=6,
        )

        # Multi-rater agreement (Cohen's kappa & ICC(2,1)) must be exercised
        ira = cohort["overall_cohort"]["inter_rater_agreement"]
        self.assertTrue(ira["available"])
        self.assertIsNotNone(ira["cohens_kappa"])
        self.assertIsNotNone(ira["icc_2_1"])

        # Every one of the 18 canonical jobs must be present and blocked_synthetic_only
        canonical_jobs = load_canonical_jobs()
        self.assertEqual(len(canonical_jobs), 18)
        self.assertEqual(set(cohort["by_job"].keys()), set(canonical_jobs))
        self.assertEqual(set(r1["power_analysis"]["by_job"].keys()), set(canonical_jobs))
        for job, stats in cohort["by_job"].items():
            self.assertEqual(stats["n_pairs"], 12, msg=f"Unexpected pair count for {job}")
            self.assertEqual(
                stats["gate_evaluation"]["gate_status"],
                "blocked_synthetic_only",
                msg=f"Job {job} was not blocked_synthetic_only",
            )

        # Synthetic bundle itself has clean non-leaking codes
        bundle = generate_synthetic_pilot_bundle(canonical_jobs, pairs_per_job=4, seed=42)
        self.assertEqual(len(bundle["blinding_key"]), 18)
        self.assertEqual(len(bundle["observations"]), 18 * 4 * 2)

    def test_external_input_mode_uses_observed_sd_and_locks_provisional(self) -> None:
        bundle = _build_external_real_bundle(job="opening")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_path = tmp / "real_cohort.json"
            json_out = tmp / "out.json"
            in_path.write_text(json.dumps(bundle), encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "run_pilot_cycle.py"),
                    "--input",
                    str(in_path),
                    "--json-out",
                    str(json_out),
                    "--bootstrap-resamples",
                    "200",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
            report = json.loads(json_out.read_text(encoding="utf-8"))

            self.assertEqual(report["mode"], "real_pilot_evaluation")
            self.assertFalse(report["is_synthetic_dry_run"])
            self.assertEqual(report["epistemic_status"], "provisional")
            self.assertEqual(report["promoted_jobs"], 0)
            self.assertEqual(report["total_jobs"], 18)
            self.assertIs(report["promotion_eligible"], False)
            self.assertTrue(report["invariant_checks"]["passed"])

            overall_cohort = report["cohort_aggregation"]["overall_cohort"]
            self.assertEqual(overall_cohort["n_pairs"], 12)
            self.assertEqual(
                overall_cohort["gate_evaluation"]["gate_status"],
                "candidate_for_human_gate_review",
            )

            overall_power = report["power_analysis"]["overall"]
            self.assertEqual(overall_power["inputs"]["sd_source"], "observed")
            self.assertAlmostEqual(
                overall_power["inputs"]["sd_delta"],
                overall_cohort["sd_delta"],
                places=5,
            )
            self.assertEqual(overall_power["observed_n_diagnostics"]["observed_n"], 12)

    def test_fail_closed_invalid_numeric_arguments_exit_2(self) -> None:
        bad_arg_sets = [
            ["--attrition", "1.0"],
            ["--attrition", "-0.05"],
            ["--mde", "0"],
            ["--mde", "-0.2"],
            ["--assumed-sd", "0"],
            ["--power", "1.0"],
            ["--power", "0.0"],
            ["--alpha", "0.0"],
            ["--alpha", "1.0"],
            ["--pairs-per-job", "0"],
            ["--jobs", "nonexistent_canonical_job"],
        ]
        for extra_args in bad_arg_sets:
            proc = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "run_pilot_cycle.py"), *extra_args],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                2,
                msg=f"Expected exit 2 for {extra_args}, got {proc.returncode}: {proc.stderr}",
            )

    def test_fail_closed_blinding_violation_exits_1(self) -> None:
        for label, bundle in (
            ("leaking_code", _build_external_real_bundle(leaking_code=True)),
            ("blinding_broken", _build_external_real_bundle(blinding_broken=True)),
        ):
            with tempfile.TemporaryDirectory() as tmpdir:
                in_path = Path(tmpdir) / f"{label}.json"
                in_path.write_text(json.dumps(bundle), encoding="utf-8")
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "scripts" / "run_pilot_cycle.py"),
                        "--input",
                        str(in_path),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(
                    proc.returncode,
                    1,
                    msg=f"Expected exit 1 for {label}, got {proc.returncode}: {proc.stdout} {proc.stderr}",
                )

    def test_write_report_to_temp_dir_and_default_cli_is_read_only(self) -> None:
        # 1. Default CLI invocation must be read-only
        pre_json_exists = DEFAULT_JSON_OUT.exists()
        pre_md_exists = DEFAULT_MD_OUT.exists()
        proc_ro = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "run_pilot_cycle.py"),
                "--bootstrap-resamples",
                "100",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_ro.returncode, 0, msg=proc_ro.stderr + proc_ro.stdout)
        self.assertIn("epistemic_status=provisional (0/18 promoted", proc_ro.stdout)
        self.assertEqual(DEFAULT_JSON_OUT.exists(), pre_json_exists)
        self.assertEqual(DEFAULT_MD_OUT.exists(), pre_md_exists)

        # 2. --write-report with explicit temp paths writes valid JSON + Markdown
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            json_path = tmp / "pilot-cycle.json"
            md_path = tmp / "pilot-cycle.md"
            proc_wr = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "run_pilot_cycle.py"),
                    "--write-report",
                    "--json-out",
                    str(json_path),
                    "--md-out",
                    str(md_path),
                    "--bootstrap-resamples",
                    "100",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_wr.returncode, 0, msg=proc_wr.stderr + proc_wr.stdout)
            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())

            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["epistemic_status"], "provisional")
            self.assertEqual(payload["promoted_jobs"], 0)
            self.assertEqual(payload["total_jobs"], 18)
            self.assertIs(payload["promotion_eligible"], False)
            self.assertEqual(len(payload["power_analysis"]["overall"]["sensitivity_grid"]), 5)

            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("# Pilot Cycle Dry-Run & Statistical Power Analysis Report", md_text)
            self.assertIn("MDE Sensitivity Grid", md_text)
            self.assertIn("0/18 promoted", md_text)


if __name__ == "__main__":
    unittest.main()
