import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.aggregate_pilot_cohort import (  # noqa: E402
    aggregate_pilot_cohort,
    compute_sign_test_p,
    compute_wilcoxon_signed_rank,
)


def _canonical_blinding_key(job: str = "opening") -> list[dict]:
    return [
        {
            "canonical_job": job,
            "stimulus_x_code": f"STIM-{job}-X",
            "stimulus_x_condition": "condition_b_control_baseline",
            "stimulus_y_code": f"STIM-{job}-Y",
            "stimulus_y_condition": "condition_a_lesson_scaffold",
        }
    ]


def _make_pair_obs(
    *,
    job: str,
    pair_id: str,
    listener_id: str,
    before_score: float,
    after_score: float,
    before_first: bool = True,
    synthetic: bool = False,
    consent_confirmed: bool = True,
    accessibility_issue: str = "no",
) -> list[dict]:
    stim_b = f"STIM-{job}-X"
    stim_a = f"STIM-{job}-Y"
    order = [stim_b, stim_a] if before_first else [stim_a, stim_b]
    return [
        {
            "pair_id": pair_id,
            "listener_id": listener_id,
            "canonical_job": job,
            "stimulus_code": stim_b,
            "presentation_order": order,
            "scores": {"main_point_recall": before_score},
            "accessibility_issue": accessibility_issue,
            "consent_confirmed": consent_confirmed,
            "synthetic": synthetic,
            "blinding_broken": False,
        },
        {
            "pair_id": pair_id,
            "listener_id": listener_id,
            "canonical_job": job,
            "stimulus_code": stim_a,
            "presentation_order": order,
            "scores": {"main_point_recall": after_score},
            "accessibility_issue": accessibility_issue,
            "consent_confirmed": consent_confirmed,
            "synthetic": synthetic,
            "blinding_broken": False,
        },
    ]


class TestAggregatePilotCohort(unittest.TestCase):
    def test_happy_path_paired_cohort_stats_and_deterministic_bootstrap(self) -> None:
        # 6 items x 2 raters = 12 paired observations with known exact statistics:
        # Items 1-4: both raters score before=0.5, after=1.5 -> delta=+1.0 (8 wins)
        # Item 5: both raters score before=1.0, after=1.0 -> delta=0.0 (2 ties)
        # Item 6: rater1 before=0.5->1.5 (+1.0), rater2 before=1.5->0.5 (-1.0) (1 win, 1 loss)
        # Totals: n=12, wins=9, losses=1, ties=2, n_nz=10
        observations: list[dict] = []
        spec = [
            ("pair-01", 0.5, 1.5, 0.5, 1.5),
            ("pair-02", 0.5, 1.5, 0.5, 1.5),
            ("pair-03", 0.5, 1.5, 0.5, 1.5),
            ("pair-04", 0.5, 1.5, 0.5, 1.5),
            ("pair-05", 1.0, 1.0, 1.0, 1.0),
            ("pair-06", 0.5, 1.5, 1.5, 0.5),
        ]
        for idx, (pid, b1, a1, b2, a2) in enumerate(spec):
            observations.extend(
                _make_pair_obs(
                    job="opening",
                    pair_id=pid,
                    listener_id="BLD-01",
                    before_score=b1,
                    after_score=a1,
                    before_first=(idx % 2 == 0),
                )
            )
            observations.extend(
                _make_pair_obs(
                    job="opening",
                    pair_id=pid,
                    listener_id="BLD-02",
                    before_score=b2,
                    after_score=a2,
                    before_first=(idx % 2 == 1),
                )
            )

        bundle = {
            "schema_version": "1.0",
            "record_type": "paired_blinded_listener_bundle",
            "cohort_id": "cohort-2026-test",
            "blinding_key": _canonical_blinding_key("opening"),
            "observations": observations,
        }

        report_a = aggregate_pilot_cohort(
            [("bundle.json", bundle)],
            min_pairs=10,
            alpha=0.05,
            bootstrap_resamples=500,
            seed=20260401,
        )
        report_b = aggregate_pilot_cohort(
            [("bundle.json", bundle)],
            min_pairs=10,
            alpha=0.05,
            bootstrap_resamples=500,
            seed=20260401,
        )

        overall = report_a["overall_cohort"]
        self.assertEqual(overall["n_pairs"], 12)
        self.assertAlmostEqual(overall["mean_before"], 8.0 / 12.0, places=5)
        self.assertAlmostEqual(overall["mean_after"], 16.0 / 12.0, places=5)
        self.assertAlmostEqual(overall["mean_delta"], 8.0 / 12.0, places=5)
        self.assertAlmostEqual(overall["median_delta"], 1.0, places=5)
        self.assertEqual(overall["wins"], 9)
        self.assertEqual(overall["losses"], 1)
        self.assertEqual(overall["ties"], 2)
        self.assertAlmostEqual(overall["non_tie_win_rate"], 0.9, places=6)

        # Exact two-sided sign test for 9 wins, 1 loss (n_nz=10): 2 * (1 + 10) / 1024 = 22/1024
        expected_sign_p = 2.0 * (math.comb(10, 0) + math.comb(10, 1)) / (2**10)
        self.assertAlmostEqual(overall["sign_test_p"], expected_sign_p, places=5)
        self.assertEqual(overall["wilcoxon_method"], "exact")
        self.assertLess(overall["wilcoxon_p"], 0.05)

        # Deterministic bootstrap CI matches bit-for-bit across runs with same seed
        self.assertEqual(overall["bootstrap_ci_95"], report_b["overall_cohort"]["bootstrap_ci_95"])
        self.assertGreater(overall["bootstrap_ci_95"]["low"], 0.0)

        # Inter-rater agreement: 5/6 exact direction matches -> percent_agreement = 5/6
        ira = overall["inter_rater_agreement"]
        self.assertTrue(ira["available"])
        self.assertEqual(ira["distinct_raters"], 2)
        self.assertAlmostEqual(ira["percent_agreement"], 5.0 / 6.0, places=5)
        self.assertIsNotNone(ira["cohens_kappa"])
        self.assertIsNotNone(ira["icc_2_1"])

        # Order counterbalancing: 6 before-first, 6 after-first -> ratio 0.5
        cb = report_a["blinding_integrity"]["order_counterbalancing"]
        self.assertEqual(cb["before_first_count"], 6)
        self.assertEqual(cb["after_first_count"], 6)
        self.assertAlmostEqual(cb["order_balance_ratio"], 0.5, places=6)

    def test_epistemic_guardrail_always_provisional(self) -> None:
        # 12 real non-synthetic pairs, all strong wins (+1.5 delta), 2 perfectly agreeing raters
        observations: list[dict] = []
        for idx in range(1, 7):
            pid = f"pair-{idx:02d}"
            for rater in ("BLD-01", "BLD-02"):
                observations.extend(
                    _make_pair_obs(
                        job="closing",
                        pair_id=pid,
                        listener_id=rater,
                        before_score=0.5,
                        after_score=2.0,
                        synthetic=False,
                    )
                )

        bundle = {
            "schema_version": "1.0",
            "record_type": "paired_blinded_listener_bundle",
            "blinding_key": _canonical_blinding_key("closing"),
            "observations": observations,
        }
        report = aggregate_pilot_cohort([("real.json", bundle)], min_pairs=10, alpha=0.05)

        # HARD epistemic invariants MUST hold even when statistical gates pass
        self.assertEqual(report["epistemic_status"], "provisional")
        self.assertEqual(report["promoted_jobs"], 0)
        self.assertEqual(report["total_jobs"], 18)
        self.assertIs(report["promotion_eligible"], False)
        self.assertIn("provisional", report["claim_boundary"].lower())
        self.assertEqual(
            report["overall_cohort"]["gate_evaluation"]["gate_status"],
            "candidate_for_human_gate_review",
        )
        self.assertEqual(
            report["by_job"]["closing"]["gate_evaluation"]["gate_status"],
            "candidate_for_human_gate_review",
        )

    def test_synthetic_records_rejected_by_default_and_flagged_with_allow_synthetic(self) -> None:
        observations: list[dict] = []
        for idx in range(1, 13):
            observations.extend(
                _make_pair_obs(
                    job="opening",
                    pair_id=f"pair-{idx:02d}",
                    listener_id=f"BLD-{idx:02d}",
                    before_score=0.0,
                    after_score=2.0,
                    synthetic=True,
                )
            )
        bundle = {
            "schema_version": "1.0",
            "record_type": "paired_blinded_listener_bundle",
            "blinding_key": _canonical_blinding_key("opening"),
            "observations": observations,
        }

        # Without --allow-synthetic: all 24 synthetic observations rejected
        rejected_report = aggregate_pilot_cohort([("synth.json", bundle)], allow_synthetic=False)
        self.assertEqual(rejected_report["ingestion_summary"]["rejected_synthetic_count"], 24)
        self.assertEqual(rejected_report["overall_cohort"]["n_pairs"], 0)
        self.assertIs(rejected_report["promotion_eligible"], False)

        # With --allow-synthetic: dry-run allowed, but blocked_synthetic_only and never promotable
        dry_run_report = aggregate_pilot_cohort([("synth.json", bundle)], allow_synthetic=True)
        self.assertEqual(dry_run_report["mode"], "synthetic_dry_run")
        self.assertEqual(dry_run_report["overall_cohort"]["n_pairs"], 12)
        self.assertEqual(
            dry_run_report["overall_cohort"]["gate_evaluation"]["gate_status"],
            "blocked_synthetic_only",
        )
        self.assertEqual(dry_run_report["epistemic_status"], "provisional")
        self.assertEqual(dry_run_report["promoted_jobs"], 0)
        self.assertIs(dry_run_report["promotion_eligible"], False)

    def test_blinding_violations_fail_closed(self) -> None:
        # (a) blinding_broken: true
        # (b) stimulus_code leakage: STIM-opening-control
        # (c) unmapped stimulus_code: STIM-opening-Z
        # (d) invalid blinding key pair mapping both X and Y to before
        # (e) duplicate (listener_id, pair_id, canonical_job, condition)
        bad_key = [
            {
                "canonical_job": "opening",
                "stimulus_x_code": "STIM-opening-X",
                "stimulus_x_condition": "condition_b_control_baseline",
                "stimulus_y_code": "STIM-opening-Y",
                "stimulus_y_condition": "condition_a_lesson_scaffold",
            },
            {
                "canonical_job": "closing",
                "stimulus_x_code": "STIM-closing-X",
                "stimulus_x_condition": "before",
                "stimulus_y_code": "STIM-closing-Y",
                "stimulus_y_condition": "before",
            },
        ]
        observations = [
            # (a) explicit blinding break
            {
                "pair_id": "p-broken",
                "listener_id": "L1",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-X",
                "scores": {"main_point_recall": 1},
                "consent_confirmed": True,
                "synthetic": False,
                "blinding_broken": True,
            },
            # (b) stimulus code leakage
            {
                "pair_id": "p-leak",
                "listener_id": "L2",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-control",
                "scores": {"main_point_recall": 1},
                "consent_confirmed": True,
                "synthetic": False,
            },
            # (c) unmapped stimulus code
            {
                "pair_id": "p-unmapped",
                "listener_id": "L3",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-Z",
                "scores": {"main_point_recall": 1},
                "consent_confirmed": True,
                "synthetic": False,
            },
            # (e) duplicate submission for same (L4, p-dup, opening, before)
            {
                "pair_id": "p-dup",
                "listener_id": "L4",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-X",
                "scores": {"main_point_recall": 0},
                "consent_confirmed": True,
                "synthetic": False,
            },
            {
                "pair_id": "p-dup",
                "listener_id": "L4",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-X",
                "scores": {"main_point_recall": 2},
                "consent_confirmed": True,
                "synthetic": False,
            },
            {
                "pair_id": "p-dup",
                "listener_id": "L4",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-Y",
                "scores": {"main_point_recall": 2},
                "consent_confirmed": True,
                "synthetic": False,
            },
        ]

        bundle = {
            "schema_version": "1.0",
            "record_type": "paired_blinded_listener_bundle",
            "blinding_key": bad_key,
            "observations": observations,
        }
        report = aggregate_pilot_cohort([("bad.json", bundle)])

        self.assertFalse(report["blinding_integrity"]["passed"])
        violation_types = {v["type"] for v in report["blinding_integrity"]["violations"]}
        self.assertIn("invalid_blinding_key_pair", violation_types)
        self.assertIn("blinding_broken", violation_types)
        self.assertIn("stimulus_code_leakage", violation_types)
        self.assertIn("unmapped_stimulus_code", violation_types)
        self.assertIn("duplicate_observation", violation_types)
        self.assertEqual(report["overall_cohort"]["n_pairs"], 0)
        self.assertEqual(
            report["overall_cohort"]["gate_evaluation"]["gate_status"],
            "blocked_blinding_violation",
        )

    def test_unpaired_missing_ties_and_unconsented_handling(self) -> None:
        observations = [
            # Before-only unpaired
            {
                "pair_id": "p-before-only",
                "listener_id": "L1",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-X",
                "scores": {"main_point_recall": 1},
                "consent_confirmed": True,
                "synthetic": False,
            },
            # After-only unpaired
            {
                "pair_id": "p-after-only",
                "listener_id": "L2",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-Y",
                "scores": {"main_point_recall": 2},
                "consent_confirmed": True,
                "synthetic": False,
            },
            # Unconsented record
            {
                "pair_id": "p-noconsent",
                "listener_id": "L3",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-X",
                "scores": {"main_point_recall": 1},
                "consent_confirmed": False,
                "synthetic": False,
            },
            # All-null missing scores
            {
                "pair_id": "p-missing",
                "listener_id": "L4",
                "canonical_job": "opening",
                "stimulus_code": "STIM-opening-X",
                "scores": {"main_point_recall": None, "delayed_recall": None},
                "consent_confirmed": True,
                "synthetic": False,
            },
        ]
        # Add 3 all-tie complete pairs (delta == 0)
        for idx in range(1, 4):
            observations.extend(
                _make_pair_obs(
                    job="opening",
                    pair_id=f"p-tie-{idx}",
                    listener_id=f"LT-{idx}",
                    before_score=1.0,
                    after_score=1.0,
                )
            )

        bundle = {
            "schema_version": "1.0",
            "record_type": "paired_blinded_listener_bundle",
            "blinding_key": _canonical_blinding_key("opening"),
            "observations": observations,
        }
        report = aggregate_pilot_cohort([("edge.json", bundle)])

        self.assertEqual(report["unpaired_entries"]["unpaired_before_only_count"], 1)
        self.assertEqual(report["unpaired_entries"]["unpaired_after_only_count"], 1)
        self.assertEqual(report["ingestion_summary"]["rejected_consent_count"], 1)
        self.assertEqual(report["ingestion_summary"]["missing_score_count"], 1)

        overall = report["overall_cohort"]
        self.assertEqual(overall["n_pairs"], 3)
        self.assertEqual(overall["ties"], 3)
        self.assertIsNone(overall["non_tie_win_rate"])
        self.assertEqual(overall["sign_test_p"], 1.0)
        self.assertEqual(overall["wilcoxon_p"], 1.0)
        self.assertEqual(overall["wilcoxon_w"], 0.0)
        self.assertFalse(overall["inter_rater_agreement"]["available"])

    def test_repo1_pilot_kit_and_repo2_protocol_format_ingestion(self) -> None:
        # Repo 1 horizon3_pilot_cohort_packet blinding key + blinded_listener_outcome records
        pilot_packet = {
            "schema_version": "1.1",
            "packet_type": "horizon3_pilot_cohort_packet",
            "cohort_prefix": "C4TEST",
            "coordinator_only_blinding_key": [
                {
                    "canonical_job": "opening",
                    "stimulus_x_code": "STIM-opening-X",
                    "stimulus_x_condition": "condition_b_control_baseline",
                    "stimulus_y_code": "STIM-opening-Y",
                    "stimulus_y_condition": "condition_a_lesson_scaffold",
                    "distribution_rule": "COORDINATOR_ONLY_DO_NOT_SHARE_WITH_LISTENERS",
                }
            ],
            "stimulus_assignments": [
                {
                    "listener_id": "C4TEST-BLD-01",
                    "canonical_job": "opening",
                    "presentation_order": ["STIM-opening-X", "STIM-opening-Y"],
                },
                {
                    "listener_id": "C4TEST-BLD-02",
                    "canonical_job": "opening",
                    "presentation_order": ["STIM-opening-Y", "STIM-opening-X"],
                },
            ],
        }
        repo1_records = [
            {
                "schema_version": "1.0",
                "record_type": "blinded_listener_outcome",
                "listener_id": "C4TEST-BLD-01",
                "stimulus_id": "STIM-opening-X",
                "canonical_job": "opening",
                "clarity_alignment": "partial",  # 1.0
                "main_point_recalled": "Partial takeaway",
                "consent_confirmed": True,
                "synthetic": False,
            },
            {
                "schema_version": "1.0",
                "record_type": "blinded_listener_outcome",
                "listener_id": "C4TEST-BLD-01",
                "stimulus_id": "STIM-opening-Y",
                "canonical_job": "opening",
                "clarity_alignment": "matched",  # 2.0 -> delta +1.0
                "main_point_recalled": "Full takeaway",
                "consent_confirmed": True,
                "synthetic": False,
            },
            {
                "schema_version": "1.0",
                "record_type": "blinded_listener_outcome",
                "listener_id": "C4TEST-BLD-02",
                "stimulus_id": "STIM-opening-X",
                "canonical_job": "opening",
                "clarity_alignment": "missed",  # 0.0
                "main_point_recalled": "Missed",
                "consent_confirmed": True,
                "synthetic": False,
            },
            {
                "schema_version": "1.0",
                "record_type": "blinded_listener_outcome",
                "listener_id": "C4TEST-BLD-02",
                "stimulus_id": "STIM-opening-Y",
                "canonical_job": "opening",
                "clarity_alignment": "matched",  # 2.0 -> delta +2.0
                "main_point_recalled": "Matched",
                "consent_confirmed": True,
                "synthetic": False,
            },
        ]

        # Repo 2 communication_job_listener_outcome_observation records (for job "closing")
        repo2_records = [
            {
                "schema_version": "1.0",
                "record_type": "communication_job_listener_outcome_observation",
                "protocol_id": "communication-job-listener-outcome-protocol",
                "responses": {
                    "participant_code": "P-01",
                    "date": "2026-12-06",
                    "protocol_version": "1.0",
                    "consent": True,
                    "modality": "audio_captioned",
                    "stimulus_id": "draft-closing-01",
                    "condition": "control",
                    "scorer_id_or_blind_code": "SCR-01",
                    "accessibility_issue": "no",
                    "score_main_point_recall": 0,
                    "score_evidence_or_example_identification": 1,
                },
            },
            {
                "schema_version": "1.0",
                "record_type": "communication_job_listener_outcome_observation",
                "protocol_id": "communication-job-listener-outcome-protocol",
                "responses": {
                    "participant_code": "P-01",
                    "date": "2026-12-06",
                    "protocol_version": "1.0",
                    "consent": True,
                    "modality": "audio_captioned",
                    "stimulus_id": "draft-closing-01",
                    "condition": "pattern_informed",
                    "scorer_id_or_blind_code": "SCR-01",
                    "accessibility_issue": "no",
                    "score_main_point_recall": 2,
                    "score_evidence_or_example_identification": 2,
                },
            },
        ]

        report = aggregate_pilot_cohort(
            [("repo1.json", repo1_records), ("repo2.json", repo2_records)],
            blinding_key_payload=pilot_packet,
        )

        self.assertTrue(report["blinding_integrity"]["passed"])
        self.assertEqual(report["overall_cohort"]["n_pairs"], 3)
        self.assertIn("opening", report["by_job"])
        self.assertIn("closing", report["by_job"])
        self.assertAlmostEqual(report["by_job"]["opening"]["mean_delta"], 1.5, places=5)
        self.assertAlmostEqual(report["by_job"]["closing"]["mean_delta"], 1.5, places=5)
        self.assertEqual(
            report["blinding_integrity"]["order_counterbalancing"]["order_balance_ratio"], 0.5
        )
        self.assertEqual(report["epistemic_status"], "provisional")
        self.assertEqual(report["promoted_jobs"], 0)

    def test_wilcoxon_normal_approximation_large_n_and_sign_test_helpers(self) -> None:
        # Exercise n_nz > 12 path with ties in |delta|
        deltas = [1.0] * 14 + [-0.5, 0.0]
        w, p, method = compute_wilcoxon_signed_rank(deltas)
        self.assertEqual(method, "normal_approx_tie_corrected")
        self.assertGreater(w, 0.0)
        self.assertLess(p, 0.01)

        # Degenerate all-zero helper checks
        self.assertEqual(compute_sign_test_p(0, 0), 1.0)
        w0, p0, m0 = compute_wilcoxon_signed_rank([0.0, 0.0])
        self.assertEqual((w0, p0, m0), (0.0, 1.0, "degenerate_all_ties"))

    def test_cli_json_and_markdown_output(self) -> None:
        observations: list[dict] = []
        for idx in range(1, 13):
            observations.extend(
                _make_pair_obs(
                    job="opening",
                    pair_id=f"cli-pair-{idx:02d}",
                    listener_id=f"CLI-BLD-{idx:02d}",
                    before_score=0.5,
                    after_score=1.5,
                    before_first=(idx % 2 == 0),
                )
            )
        bundle = {
            "schema_version": "1.0",
            "record_type": "paired_blinded_listener_bundle",
            "cohort_id": "cli-test-cohort",
            "blinding_key": _canonical_blinding_key("opening"),
            "observations": observations,
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            in_path = tmp / "cohort.json"
            json_out = tmp / "report.json"
            md_out = tmp / "report.md"
            in_path.write_text(json.dumps(bundle), encoding="utf-8")

            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "aggregate_pilot_cohort.py"),
                    "--input",
                    str(in_path),
                    "--json-out",
                    str(json_out),
                    "--md-out",
                    str(md_out),
                    "--seed",
                    "20260401",
                    "--strict",
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
            self.assertTrue(json_out.is_file())
            self.assertTrue(md_out.is_file())

            parsed = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(parsed["overall_cohort"]["n_pairs"], 12)
            self.assertEqual(parsed["epistemic_status"], "provisional")
            self.assertEqual(parsed["promoted_jobs"], 0)
            self.assertEqual(parsed["total_jobs"], 18)
            self.assertIs(parsed["promotion_eligible"], False)

            md_text = md_out.read_text(encoding="utf-8")
            self.assertIn("Paired Blinded Listener Pilot Cohort Report", md_text)
            self.assertIn("provisional", md_text)
            self.assertIn("0/18 promoted", md_text)

            # Verify CLI fails closed (exit code 1) on blinding violation
            bad_bundle = dict(bundle)
            bad_bundle["observations"] = [
                {
                    "pair_id": "leak-1",
                    "listener_id": "L1",
                    "canonical_job": "opening",
                    "stimulus_code": "STIM-opening-baseline",
                    "scores": {"main_point_recall": 1},
                    "consent_confirmed": True,
                    "synthetic": False,
                }
            ]
            bad_in = tmp / "bad.json"
            bad_in.write_text(json.dumps(bad_bundle), encoding="utf-8")
            bad_proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "aggregate_pilot_cohort.py"),
                    "--input",
                    str(bad_in),
                ],
                cwd=str(ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad_proc.returncode, 1)


if __name__ == "__main__":
    unittest.main()
