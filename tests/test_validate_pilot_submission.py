import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_pilot_cycle import (  # noqa: E402
    generate_synthetic_pilot_bundle,
    load_canonical_jobs,
)
from scripts.validate_pilot_submission import (  # noqa: E402
    build_self_check_fixture,
    render_markdown_report,
    validate_pilot_submissions,
)


def _clean_blinding_key(job: str = "opening") -> list[dict]:
    return [
        {
            "canonical_job": job,
            "stimulus_x_code": "STIM-T01-X",
            "stimulus_x_condition": "condition_b_control_baseline",
            "stimulus_y_code": "STIM-T01-Y",
            "stimulus_y_condition": "condition_a_lesson_scaffold",
        }
    ]


def _clean_pair_observations(
    *,
    job: str = "opening",
    pair_id: str = "P-01",
    listener_id: str = "BLD-01",
    stim_b: str = "STIM-T01-X",
    stim_a: str = "STIM-T01-Y",
    before_first: bool = True,
    synthetic: bool = False,
    consent_confirmed: bool = True,
    accessibility_issue: str = "no",
    notes: str = "Clear transition between opening hook and thesis.",
) -> list[dict]:
    order = [stim_b, stim_a] if before_first else [stim_a, stim_b]
    return [
        {
            "pair_id": pair_id,
            "listener_id": listener_id,
            "canonical_job": job,
            "stimulus_code": stim_b,
            "condition": "unknown_or_blinded",
            "presentation_order": order,
            "recorded_at": "2026-12-06T19:00:00Z",
            "scores": {"main_point_recall": 1.0, "clarity_rating": 1.0},
            "accessibility_issue": accessibility_issue,
            "consent_confirmed": consent_confirmed,
            "synthetic": synthetic,
            "blinding_broken": False,
            "notes": notes,
        },
        {
            "pair_id": pair_id,
            "listener_id": listener_id,
            "canonical_job": job,
            "stimulus_code": stim_a,
            "condition": "unknown_or_blinded",
            "presentation_order": order,
            "recorded_at": "2026-12-06T19:05:00Z",
            "scores": {"main_point_recall": 1.5, "clarity_rating": 2.0},
            "accessibility_issue": accessibility_issue,
            "consent_confirmed": consent_confirmed,
            "synthetic": synthetic,
            "blinding_broken": False,
            "notes": notes,
        },
    ]


def _clean_bundle(
    *,
    job: str = "opening",
    observations: list[dict] | None = None,
    blinding_key: object | None = None,
    synthetic: bool = False,
) -> dict:
    return {
        "schema_version": "1.0",
        "record_type": "paired_blinded_listener_bundle",
        "cohort_id": "cohort-2026-clean",
        "synthetic": synthetic,
        "blinding_key": _clean_blinding_key(job) if blinding_key is None else blinding_key,
        "observations": (
            _clean_pair_observations(job=job, synthetic=synthetic)
            if observations is None
            else observations
        ),
    }


class TestValidatePilotSubmissionFormats(unittest.TestCase):
    def _assert_epistemic_locks(self, report: dict) -> None:
        self.assertEqual(report["epistemic_status"], "provisional")
        self.assertEqual(report["promoted_jobs"], 0)
        self.assertNotIsInstance(report["promoted_jobs"], bool)
        self.assertEqual(report["total_jobs"], 18)
        self.assertIs(report["promotion_eligible"], False)

    def test_format_1_paired_blinded_listener_bundle_clean_pass(self) -> None:
        obs = _clean_pair_observations(
            pair_id="P-01", listener_id="BLD-01", before_first=True
        ) + _clean_pair_observations(
            pair_id="P-02", listener_id="BLD-02", before_first=False
        )
        bundle = _clean_bundle(observations=obs)
        report = validate_pilot_submissions([("bundle.json", bundle)])

        self.assertTrue(report["passed"], report)
        self.assertEqual(report["mode"], "real_submission")
        self.assertEqual(report["summary"]["complete_pairs"], 2)
        self.assertEqual(report["summary"]["incomplete_pairs"], 0)
        self.assertEqual(report["counterbalancing"]["before_first_count"], 1)
        self.assertEqual(report["counterbalancing"]["after_first_count"], 1)
        self.assertEqual(report["counterbalancing"]["order_balance_ratio"], 1.0)
        self._assert_epistemic_locks(report)

    def test_format_2_blinded_listener_outcome_with_cohort_packet(self) -> None:
        packet = {
            "schema_version": "1.0",
            "packet_type": "horizon3_pilot_cohort_packet",
            "coordinator_only_blinding_key": _clean_blinding_key("opening"),
            "stimulus_assignments": [
                {
                    "canonical_job": "opening",
                    "listener_id": "C4TEST-BLD-01",
                    "presentation_order": ["STIM-T01-X", "STIM-T01-Y"],
                }
            ],
        }
        rec_b = {
            "schema_version": "1.0",
            "record_type": "blinded_listener_outcome",
            "recorded_at": "2026-12-06T18:00:00Z",
            "listener_id": "C4TEST-BLD-01",
            "stimulus_id": "STIM-T01-X",
            "canonical_job": "opening",
            "clarity_alignment": "partial",
            "main_point_recalled": "Opening establishes stakes.",
            "consent_confirmed": True,
            "synthetic": False,
        }
        rec_a = {
            "schema_version": "1.0",
            "record_type": "blinded_listener_outcome",
            "recorded_at": "2026-12-06T18:04:00Z",
            "listener_id": "C4TEST-BLD-01",
            "stimulus_id": "STIM-T01-Y",
            "canonical_job": "opening",
            "clarity_alignment": "matched",
            "main_point_recalled": "Opening states thesis and concrete contrast.",
            "consent_confirmed": True,
            "synthetic": False,
        }
        report = validate_pilot_submissions(
            [("packet.json", packet), ("rec_b.json", rec_b), ("rec_a.json", rec_a)]
        )
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["summary"]["complete_pairs"], 1)
        self.assertEqual(report["counterbalancing"]["before_first_count"], 1)
        self._assert_epistemic_locks(report)

    def test_format_3_learner_pilot_record_clean_pass(self) -> None:
        record = {
            "schema_version": "1.0",
            "record_type": "learner_pilot_record",
            "recorded_at": "2026-12-06T18:10:00Z",
            "participant_id": "LRN-01",
            "canonical_job": "correction_or_reframe",
            "transfer_example": "Reframed quarterly delay around customer impact.",
            "non_fit_identified": "Skipped reframe during urgent safety alert.",
            "consent_confirmed": True,
            "synthetic": False,
        }
        report = validate_pilot_submissions([("learner.json", record)])
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["summary"]["records_scanned"], 1)
        self._assert_epistemic_locks(report)

    def test_format_4_independent_review_record_clean_pass(self) -> None:
        record = {
            "schema_version": "1.0",
            "record_type": "independent_review_record",
            "recorded_at": "2026-12-06T18:15:00Z",
            "reviewer_id": "EXT-R01",
            "canonical_job": "contrast_or_disagreement",
            "decision": "revise_minor",
            "notes": "Add one boundary condition for hostile Q&A.",
            "synthetic": False,
        }
        report = validate_pilot_submissions([("review.json", record)])
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["summary"]["records_scanned"], 1)
        self._assert_epistemic_locks(report)

    def test_format_5_repo2_listener_outcome_observation_clean_pass(self) -> None:
        rec_b = {
            "record_type": "communication_job_listener_outcome_observation",
            "protocol_id": "comm-job-listener-v1",
            "canonical_job": "opening",
            "responses": {
                "participant_code": "P-01",
                "date": "2026-12-06",
                "protocol_version": "1.0",
                "modality": "audio",
                "stimulus_id": "STIM-R2-X",
                "condition": "condition_b_control_baseline",
                "scorer_id_or_blind_code": "SCR-01",
                "consent": True,
                "score_main_point": 1.0,
                "accessibility_issue": "no",
            },
        }
        rec_a = {
            "record_type": "communication_job_listener_outcome_observation",
            "protocol_id": "comm-job-listener-v1",
            "canonical_job": "opening",
            "responses": {
                "participant_code": "P-01",
                "date": "2026-12-06",
                "protocol_version": "1.0",
                "modality": "audio",
                "stimulus_id": "STIM-R2-Y",
                "condition": "condition_a_lesson_scaffold",
                "scorer_id_or_blind_code": "SCR-01",
                "consent": True,
                "score_main_point": 2.0,
                "accessibility_issue": "no",
            },
        }
        report = validate_pilot_submissions([("r2_b.json", rec_b), ("r2_a.json", rec_a)])
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["summary"]["complete_pairs"], 1)
        self._assert_epistemic_locks(report)

    def test_format_6_repo2_learner_observation_clean_pass(self) -> None:
        record = {
            "record_type": "communication_job_learner_observation",
            "protocol_id": "comm-job-learner-check-v1",
            "claim_boundary": "Local teachability check only; provisional.",
            "task_bank_ids": ["opening_task_1"],
            "responses": {
                "participant_code": "P-01",
                "date": "2026-12-06",
                "lesson_version": "1.0",
                "facilitator_code": "FAC-01",
                "facilitator_role": "peer coach",
                "scoring_disagreement_or_uncertainty": "none",
                "consent": True,
                "opening_score_clarity": "2",
                "opening_safety_issue": "no",
            },
        }
        report = validate_pilot_submissions([("r2_learner.json", record)])
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["summary"]["records_scanned"], 1)
        self._assert_epistemic_locks(report)

    def test_json_array_of_observations_clean_pass(self) -> None:
        obs_array = _clean_pair_observations(listener_id="L1", pair_id="SYN-J01-P01")
        report = validate_pilot_submissions(
            [("array.json", obs_array)],
            blinding_key_payload=_clean_blinding_key("opening"),
        )
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["summary"]["complete_pairs"], 1)

    def test_unknown_and_malformed_top_level_shapes_rejected_fail_closed(self) -> None:
        report_unknown = validate_pilot_submissions(
            [("weird.json", {"record_type": "mystery_format", "foo": "bar"})]
        )
        self.assertFalse(report_unknown["passed"])
        self.assertIn(
            "unknown_record_type",
            {v["type"] for v in report_unknown["schema_violations"]},
        )

        report_scalar = validate_pilot_submissions([("scalar.json", "just a string")])
        self.assertFalse(report_scalar["passed"])
        self.assertIn(
            "malformed_top_level_payload",
            {v["type"] for v in report_scalar["schema_violations"]},
        )

        report_empty = validate_pilot_submissions([("empty.json", [])])
        self.assertFalse(report_empty["passed"])
        self.assertIn(
            "empty_submission_array",
            {v["type"] for v in report_empty["schema_violations"]},
        )


class TestValidatePilotSubmissionPII(unittest.TestCase):
    def _assert_pii_caught_and_redacted(
        self,
        payload: dict,
        raw_secret: str,
        expected_type: str,
    ) -> dict:
        report = validate_pilot_submissions([("leaky.json", payload)])
        self.assertFalse(report["passed"], f"Expected PII failure for {expected_type}")
        types = {v["type"] for v in report["pii_violations"]}
        self.assertIn(expected_type, types, report["pii_violations"])
        serialized_json = json.dumps(report)
        rendered_md = render_markdown_report(report)
        self.assertNotIn(raw_secret, serialized_json, "Raw PII leaked into JSON report!")
        self.assertNotIn(raw_secret, rendered_md, "Raw PII leaked into Markdown report!")
        for v in report["pii_violations"]:
            self.assertIn("[REDACTED:", v["redacted_snippet"])
        return report

    def test_pii_email_caught_and_redacted(self) -> None:
        secret = "alice.smith@university.edu"
        bundle = _clean_bundle(
            observations=_clean_pair_observations(notes=f"Send follow-up to {secret} please.")
        )
        self._assert_pii_caught_and_redacted(bundle, secret, "email_address")

    def test_pii_us_and_international_phone_caught_and_redacted(self) -> None:
        for secret in ("(555) 234-5678", "555-867-5309", "+44 20 7946 0958", "+91 98765 43210"):
            with self.subTest(phone=secret):
                bundle = _clean_bundle(
                    observations=_clean_pair_observations(notes=f"Speaker reachable on {secret}.")
                )
                self._assert_pii_caught_and_redacted(bundle, secret, "phone_number")

    def test_pii_ssn_and_labeled_tax_id_caught_and_redacted(self) -> None:
        for secret in ("123-45-6789", "SSN: 987654321"):
            with self.subTest(ssn=secret):
                bundle = _clean_bundle(
                    observations=_clean_pair_observations(notes=f"ID on form {secret}.")
                )
                self._assert_pii_caught_and_redacted(bundle, secret, "ssn_or_tax_id")

    def test_pii_urls_and_mailto_caught_and_redacted(self) -> None:
        for secret in (
            "https://example.org/speakers/jdoe",
            "http://intranet.local/recording",
            "www.linkedin.com/in/janedoe",
            "mailto:jdoe@example.org",
        ):
            with self.subTest(url=secret):
                bundle = _clean_bundle(
                    observations=_clean_pair_observations(notes=f"See {secret} for bio.")
                )
                self._assert_pii_caught_and_redacted(bundle, secret, "url_leak")

    def test_pii_social_handle_caught_and_redacted(self) -> None:
        secret = "@janedoe_talks"
        bundle = _clean_bundle(
            observations=_clean_pair_observations(notes=f"Clip posted by {secret} yesterday.")
        )
        self._assert_pii_caught_and_redacted(bundle, secret, "social_handle")

    def test_pii_ipv4_caught_and_redacted(self) -> None:
        secret = "192.168.10.42"
        bundle = _clean_bundle(
            observations=_clean_pair_observations(notes=f"Submitted from host {secret}.")
        )
        self._assert_pii_caught_and_redacted(bundle, secret, "ipv4_address")

    def test_pii_forbidden_metadata_keys_caught_and_redacted(self) -> None:
        forbidden_samples = [
            ("email", "person@example.com"),
            ("phone", "555-010-9999"),
            ("ssn", "123-45-6789"),
            ("full_name", "Jane Doe"),
            ("first_name", "Jane"),
            ("last_name", "Doe"),
            ("real_name", "John Smith"),
            ("participant_name", "Alice Brown"),
            ("listener_name", "Bob Green"),
            ("reviewer_name", "Carol White"),
            ("speaker_name", "Dave Black"),
            ("address", "742 Evergreen Terrace"),
            ("ip_address", "10.0.0.99"),
            ("dob", "1990-05-12"),
            ("linkedin", "in/janedoe"),
            ("twitter", "janedoe"),
            ("instagram", "janedoe"),
            ("github_handle", "janedoe"),
        ]
        for key, secret in forbidden_samples:
            with self.subTest(key=key):
                record = {
                    "schema_version": "1.0",
                    "record_type": "independent_review_record",
                    "reviewer_id": "EXT-R01",
                    "canonical_job": "opening",
                    "decision": "approve",
                    key: secret,
                }
                self._assert_pii_caught_and_redacted(record, secret, "forbidden_pii_key")

    def test_empty_forbidden_key_does_not_false_positive(self) -> None:
        record = {
            "schema_version": "1.0",
            "record_type": "independent_review_record",
            "reviewer_id": "EXT-R01",
            "canonical_job": "opening",
            "decision": "approve",
            "email": "",
            "full_name": None,
        }
        report = validate_pilot_submissions([("clean_empty.json", record)])
        self.assertTrue(report["passed"], report)

    def test_pii_real_name_and_non_pseudonymous_ids_caught_and_redacted(self) -> None:
        bad_ids = [
            "Jane Doe",
            "John_Smith",
            "Alice-Johnson",
            "Dr. Smith",
            "JaneDoe",
            "Dr_Smith_01",
        ]
        for bad_id in bad_ids:
            with self.subTest(bad_id=bad_id):
                record = {
                    "schema_version": "1.0",
                    "record_type": "independent_review_record",
                    "reviewer_id": bad_id,
                    "canonical_job": "opening",
                    "decision": "approve",
                }
                self._assert_pii_caught_and_redacted(
                    record, bad_id, "real_name_or_non_pseudonymous_id"
                )

    def test_pii_free_text_self_identification_caught_and_redacted(self) -> None:
        phrases = [
            ("My name is Alice Brown and I liked take 2.", "Alice Brown"),
            ("I am John Smith reviewing this clip.", "John Smith"),
            ("Please contact me at desk-42 for details.", "contact me at desk-42"),
            ("You can call me at ext-9001.", "call me at ext-9001"),
            ("Reviewed with Dr. Williams after session.", "Dr. Williams"),
        ]
        for text, secret in phrases:
            with self.subTest(text=text):
                record = {
                    "schema_version": "1.0",
                    "record_type": "independent_review_record",
                    "reviewer_id": "EXT-R01",
                    "canonical_job": "opening",
                    "decision": "approve",
                    "notes": text,
                }
                self._assert_pii_caught_and_redacted(
                    record, secret, "self_identification_phrase"
                )

    def test_false_positive_guards_on_clean_ids_dates_uuids_and_floats(self) -> None:
        valid_ids = ("BLD-01", "C4TEST-BLD-01", "SYN-J01-P01", "EXT-R01", "L1", "P-01")
        for pid in valid_ids:
            with self.subTest(pid=pid):
                record = {
                    "schema_version": "2.3",
                    "record_type": "learner_pilot_record",
                    "recorded_at": "2026-12-06T23:23:50Z",
                    "submission_uuid": "550e8400-e29b-41d4-a716-446655440000",
                    "participant_id": pid,
                    "canonical_job": "opening",
                    "transfer_example": "Score improved from 1.0 to 1.5 on 2026-12-06 under v2.3.",
                    "consent_confirmed": True,
                    "synthetic": False,
                }
                report = validate_pilot_submissions([("clean.json", record)])
                self.assertTrue(report["passed"], report)
                self.assertEqual(report["summary"]["pii_violations_count"], 0)

    def test_run_pilot_cycle_synthetic_bundle_has_zero_false_positives(self) -> None:
        jobs = load_canonical_jobs()
        syn_bundle = generate_synthetic_pilot_bundle(jobs, pairs_per_job=12, seed=20260401)

        # Rejected by default in real-submission mode (synthetic_not_allowed), still 0 PII & 0 blinding
        report_strict = validate_pilot_submissions([("syn.json", syn_bundle)])
        self.assertFalse(report_strict["passed"])
        self.assertEqual(report_strict["summary"]["pii_violations_count"], 0)
        self.assertEqual(report_strict["summary"]["blinding_violations_count"], 0)
        self.assertIn(
            "synthetic_not_allowed",
            {v["type"] for v in report_strict["schema_violations"]},
        )

        # Clean pass with allow_synthetic=True
        report_allow = validate_pilot_submissions(
            [("syn.json", syn_bundle)], allow_synthetic=True
        )
        self.assertTrue(report_allow["passed"], report_allow)
        self.assertEqual(report_allow["mode"], "synthetic_dry_run")
        self.assertEqual(report_allow["summary"]["complete_pairs"], 216)
        self.assertEqual(report_allow["summary"]["incomplete_pairs"], 0)
        self.assertEqual(report_allow["counterbalancing"]["order_balance_ratio"], 1.0)
        self.assertEqual(report_allow["epistemic_status"], "provisional")
        self.assertEqual(report_allow["promoted_jobs"], 0)
        self.assertIs(report_allow["promotion_eligible"], False)


class TestValidatePilotSubmissionBlindingAndSchema(unittest.TestCase):
    def test_blinding_broken_and_unblinded_fail_closed(self) -> None:
        obs = _clean_pair_observations()
        obs[0]["blinding_broken"] = True
        obs[1]["unblinded"] = True
        report = validate_pilot_submissions([("broken.json", _clean_bundle(observations=obs))])
        self.assertFalse(report["passed"])
        types = [v["type"] for v in report["blinding_violations"]]
        self.assertEqual(types.count("blinding_broken"), 2)

    def test_stimulus_code_leakage_fail_closed(self) -> None:
        bad_key = [
            {
                "canonical_job": "opening",
                "stimulus_x_code": "STIM-opening-control",
                "stimulus_x_condition": "condition_b_control_baseline",
                "stimulus_y_code": "STIM-opening-Y",
                "stimulus_y_condition": "condition_a_lesson_scaffold",
            }
        ]
        obs = _clean_pair_observations(stim_b="STIM-opening-control", stim_a="STIM-opening-Y")
        report = validate_pilot_submissions(
            [("leak.json", _clean_bundle(observations=obs, blinding_key=bad_key))]
        )
        self.assertFalse(report["passed"])
        self.assertIn(
            "stimulus_code_leakage",
            {v["type"] for v in report["blinding_violations"]},
        )

    def test_conflicting_and_incomplete_blinding_key_fail_closed(self) -> None:
        bad_key = [
            {
                "canonical_job": "opening",
                "stimulus_x_code": "STIM-T01-X",
                "stimulus_x_condition": "before",
                "stimulus_y_code": "STIM-T01-Y",
                "stimulus_y_condition": "after",
            },
            {
                "canonical_job": "opening",
                "stimulus_x_code": "STIM-T01-X",
                "stimulus_x_condition": "after",
                "stimulus_y_code": "STIM-T01-Z",
                "stimulus_y_condition": "before",
            },
            {
                "canonical_job": "opening",
                "stimulus_x_code": "",
                "stimulus_x_condition": "before",
                "stimulus_y_code": "STIM-T01-W",
                "stimulus_y_condition": "after",
            },
        ]
        report = validate_pilot_submissions(
            [("conflict.json", _clean_bundle(blinding_key=bad_key))]
        )
        self.assertFalse(report["passed"])
        types = {v["type"] for v in report["blinding_violations"]}
        self.assertIn("conflicting_blinding_key", types)
        self.assertIn("invalid_blinding_key_pair", types)

    def test_unmapped_blinded_observation_fail_closed(self) -> None:
        obs = _clean_pair_observations(stim_b="STIM-UNMAPPED-X", stim_a="STIM-T01-Y")
        report = validate_pilot_submissions([("unmapped.json", _clean_bundle(observations=obs))])
        self.assertFalse(report["passed"])
        self.assertIn(
            "unmapped_stimulus_code",
            {v["type"] for v in report["blinding_violations"]},
        )

    def test_explicit_condition_contradicting_blinding_key_fail_closed(self) -> None:
        obs = _clean_pair_observations()
        obs[0]["condition"] = "after"  # STIM-T01-X is mapped to before in blinding_key
        report = validate_pilot_submissions([("mismatch.json", _clean_bundle(observations=obs))])
        self.assertFalse(report["passed"])
        self.assertIn(
            "blinding_key_mismatch",
            {v["type"] for v in report["blinding_violations"]},
        )

    def test_duplicate_slot_fail_closed(self) -> None:
        obs = _clean_pair_observations()
        obs.append(dict(obs[0]))  # Duplicate before observation for same slot
        report = validate_pilot_submissions([("dup.json", _clean_bundle(observations=obs))])
        self.assertFalse(report["passed"])
        self.assertIn(
            "duplicate_observation",
            {v["type"] for v in report["blinding_violations"]},
        )

    def test_orphan_half_pair_fail_closed_by_default_and_configurable(self) -> None:
        obs = _clean_pair_observations()[:1]  # Only before observation
        bundle = _clean_bundle(observations=obs)

        report_strict = validate_pilot_submissions([("orphan.json", bundle)])
        self.assertFalse(report_strict["passed"])
        self.assertEqual(report_strict["summary"]["incomplete_pairs"], 1)
        self.assertIn(
            "incomplete_pair",
            {v["type"] for v in report_strict["blinding_violations"]},
        )

        report_allowed = validate_pilot_submissions(
            [("orphan.json", bundle)], allow_unpaired=True
        )
        self.assertTrue(report_allowed["passed"], report_allowed)
        self.assertEqual(report_allowed["summary"]["incomplete_pairs"], 1)

    def test_coordinator_key_embedded_in_single_listener_outcome_fail_closed(self) -> None:
        rec = {
            "schema_version": "1.0",
            "record_type": "blinded_listener_outcome",
            "listener_id": "BLD-01",
            "stimulus_id": "STIM-T01-X",
            "canonical_job": "opening",
            "clarity_alignment": "matched",
            "consent_confirmed": True,
            "coordinator_only_blinding_key": _clean_blinding_key("opening"),
        }
        report = validate_pilot_submissions(
            [("leaked_key.json", rec)],
            blinding_key_payload=_clean_blinding_key("opening"),
            allow_unpaired=True,
        )
        self.assertFalse(report["passed"])
        self.assertIn(
            "coordinator_key_embedded_in_listener_record",
            {v["type"] for v in report["blinding_violations"]},
        )

    def test_schema_unknown_job_missing_consent_and_invalid_scores(self) -> None:
        # Unknown canonical_job
        obs_job = _clean_pair_observations(job="not-a-real-job")
        bad_key = _clean_blinding_key("not-a-real-job")
        report_job = validate_pilot_submissions(
            [("bad_job.json", _clean_bundle(job="not-a-real-job", observations=obs_job, blinding_key=bad_key))]
        )
        self.assertFalse(report_job["passed"])
        self.assertIn(
            "invalid_canonical_job",
            {v["type"] for v in report_job["schema_violations"]},
        )

        # Missing consent
        obs_consent = _clean_pair_observations(consent_confirmed=False)
        report_consent = validate_pilot_submissions(
            [("no_consent.json", _clean_bundle(observations=obs_consent))]
        )
        self.assertFalse(report_consent["passed"])
        self.assertIn(
            "missing_consent",
            {v["type"] for v in report_consent["schema_violations"]},
        )

        # Out-of-range, bool, NaN, Inf scores
        for bad_score in (2.5, -0.1, True, False, float("nan"), float("inf")):
            with self.subTest(bad_score=bad_score):
                obs_s = _clean_pair_observations()
                obs_s[0]["scores"] = {"main_point_recall": bad_score}
                report_s = validate_pilot_submissions(
                    [("bad_score.json", _clean_bundle(observations=obs_s))]
                )
                self.assertFalse(report_s["passed"])
                self.assertIn(
                    "invalid_score",
                    {v["type"] for v in report_s["schema_violations"]},
                )

        # Invalid clarity_alignment & accessibility_issue
        obs_acc = _clean_pair_observations(accessibility_issue="maybe")
        obs_acc[0].pop("scores")
        obs_acc[0]["clarity_alignment"] = "superb"
        report_acc = validate_pilot_submissions(
            [("bad_acc.json", _clean_bundle(observations=obs_acc))]
        )
        self.assertFalse(report_acc["passed"])
        s_types = {v["type"] for v in report_acc["schema_violations"]}
        self.assertIn("invalid_accessibility_issue", s_types)
        self.assertIn("invalid_clarity_alignment", s_types)


class TestValidatePilotSubmissionCLI(unittest.TestCase):
    SCRIPT = ROOT / "scripts" / "validate_pilot_submission.py"

    def _run_cli(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(self.SCRIPT), *args],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_cli_self_check_passes_and_is_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            proc = subprocess.run(
                [sys.executable, str(self.SCRIPT), "--self-check"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("PASSED (self_check)", proc.stdout)
            self.assertIn("0/18 promoted", proc.stdout)
            self.assertEqual(list(Path(tmpdir).iterdir()), [])

    def test_cli_exit_codes_0_1_2_and_optional_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            clean_path = tmp / "clean.json"
            clean_path.write_text(json.dumps(build_self_check_fixture()), encoding="utf-8")

            json_out = tmp / "out" / "report.json"
            md_out = tmp / "out" / "report.md"

            # Exit 0 + writes reports only when flags provided
            proc_ok = self._run_cli(
                "--input",
                str(clean_path),
                "--json-out",
                str(json_out),
                "--md-out",
                str(md_out),
            )
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
            self.assertTrue(json_out.is_file())
            self.assertTrue(md_out.is_file())
            report_data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(report_data["passed"])
            self.assertEqual(report_data["promoted_jobs"], 0)
            self.assertIs(report_data["promotion_eligible"], False)

            # Exit 1 on PII violation (JSONL input)
            leaky_path = tmp / "leaky.jsonl"
            leaky_rec = {
                "schema_version": "1.0",
                "record_type": "independent_review_record",
                "reviewer_id": "Jane Doe",
                "canonical_job": "opening",
                "decision": "approve",
                "notes": "Email me at jane.doe@example.com",
            }
            leaky_path.write_text(json.dumps(leaky_rec) + "\n", encoding="utf-8")
            proc_fail = self._run_cli("--input", str(leaky_path))
            self.assertEqual(proc_fail.returncode, 1)
            self.assertIn("FAILED", proc_fail.stdout)
            self.assertNotIn("jane.doe@example.com", proc_fail.stdout)
            self.assertNotIn("Jane Doe", proc_fail.stdout)

            # Exit 2 on missing file
            proc_missing = self._run_cli("--input", str(tmp / "does_not_exist.json"))
            self.assertEqual(proc_missing.returncode, 2)

            # Exit 2 on invalid JSON
            bad_json = tmp / "corrupt.json"
            bad_json.write_text("{not valid json", encoding="utf-8")
            proc_corrupt = self._run_cli("--input", str(bad_json))
            self.assertEqual(proc_corrupt.returncode, 2)

            # Exit 2 when neither --input nor --self-check is given
            proc_no_args = self._run_cli()
            self.assertEqual(proc_no_args.returncode, 2)

    def test_cli_no_pii_releakage_across_all_six_vectors(self) -> None:
        """Regression test for all 6 PII re-leakage vectors across JSON, Markdown, stdout, stderr."""
        vectors: list[tuple[str, dict, tuple[str, ...]]] = [
            (
                "orphan_half_pair_real_name",
                {
                    "schema_version": "1.0",
                    "record_type": "blinded_listener_outcome",
                    "listener_id": "Jane Doe",
                    "canonical_job": "opening",
                    "stimulus_code": "STIM-T01-X",
                    "condition": "before",
                    "consent_confirmed": True,
                    "scores": {"clarity": 1.5},
                },
                ("Jane Doe",),
            ),
            (
                "email_in_canonical_job",
                {
                    "schema_version": "1.0",
                    "record_type": "paired_blinded_listener_bundle",
                    "blinding_key": [
                        {
                            "canonical_job": "alice.smith@example.com",
                            "stimulus_x_code": "STIM-A01-X",
                            "stimulus_x_condition": "before",
                            "stimulus_y_code": "STIM-A01-Y",
                            "stimulus_y_condition": "after",
                        }
                    ],
                    "observations": [
                        {
                            "listener_id": "BLD-01",
                            "canonical_job": "alice.smith@example.com",
                            "stimulus_code": "STIM-A01-X",
                            "condition": "unknown_or_blinded",
                            "consent_confirmed": True,
                            "scores": {"clarity": 1.5},
                        }
                    ],
                },
                ("alice.smith@example.com",),
            ),
            (
                "email_in_clarity_alignment",
                {
                    "schema_version": "1.0",
                    "record_type": "blinded_listener_outcome",
                    "listener_id": "BLD-01",
                    "canonical_job": "opening",
                    "stimulus_code": "STIM-T01-X",
                    "condition": "before",
                    "consent_confirmed": True,
                    "clarity_alignment": "bob.jones@example.com",
                },
                ("bob.jones@example.com",),
            ),
            (
                "email_and_intl_phone_in_blinding_key_and_stimulus_code",
                {
                    "schema_version": "1.0",
                    "record_type": "paired_blinded_listener_bundle",
                    "blinding_key": [
                        {
                            "canonical_job": "opening",
                            "stimulus_x_code": "BEFORE_alice@example.com",
                            "stimulus_x_condition": "before",
                            "stimulus_y_code": "+44 20 7946 0958",
                            "stimulus_y_condition": "after",
                        }
                    ],
                    "observations": [
                        {
                            "listener_id": "BLD-01",
                            "canonical_job": "opening",
                            "stimulus_code": "+44 20 7946 0958",
                            "condition": "unknown_or_blinded",
                            "consent_confirmed": True,
                            "scores": {"clarity": 1.5},
                        },
                        {
                            "listener_id": "BLD-02",
                            "canonical_job": "opening",
                            "stimulus_code": "@janedoe_talks",
                            "condition": "unknown_or_blinded",
                            "consent_confirmed": True,
                            "scores": {"clarity": 1.5},
                        },
                    ],
                },
                ("alice@example.com", "+44 20 7946 0958", "@janedoe_talks"),
            ),
            (
                "email_in_record_type",
                {
                    "record_type": "carol.white@example.com",
                    "packet_type": "dave.black@example.com",
                },
                ("carol.white@example.com", "dave.black@example.com"),
            ),
            (
                "conflicting_blinding_key_with_pii",
                {
                    "schema_version": "1.0",
                    "record_type": "paired_blinded_listener_bundle",
                    "blinding_key": [
                        {
                            "canonical_job": "opening",
                            "stimulus_x_code": "STIM_eve@example.com",
                            "stimulus_x_condition": "before",
                            "stimulus_y_code": "STIM-T01-Y",
                            "stimulus_y_condition": "after",
                        },
                        {
                            "canonical_job": "opening",
                            "stimulus_x_code": "STIM_eve@example.com",
                            "stimulus_x_condition": "after",
                            "stimulus_y_code": "STIM-T01-Z",
                            "stimulus_y_condition": "before",
                        },
                    ],
                    "observations": [
                        {
                            "pair_id": "P-01",
                            "listener_id": "BLD-01",
                            "canonical_job": "opening",
                            "stimulus_code": "STIM-T01-Y",
                            "condition": "unknown_or_blinded",
                            "consent_confirmed": True,
                            "scores": {"clarity": 1.5},
                        }
                    ],
                },
                ("eve@example.com",),
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            for name, payload, secrets in vectors:
                with self.subTest(vector=name):
                    in_path = tmp / f"{name}.json"
                    json_out = tmp / f"{name}.report.json"
                    md_out = tmp / f"{name}.report.md"
                    in_path.write_text(json.dumps(payload), encoding="utf-8")

                    proc = self._run_cli(
                        "--input",
                        str(in_path),
                        "--json-out",
                        str(json_out),
                        "--md-out",
                        str(md_out),
                    )
                    self.assertEqual(proc.returncode, 1, f"{name}: {proc.stdout} {proc.stderr}")
                    json_text = json_out.read_text(encoding="utf-8")
                    md_text = md_out.read_text(encoding="utf-8")
                    report = json.loads(json_text)
                    self.assertFalse(report["passed"])
                    for secret in secrets:
                        self.assertNotIn(secret, json_text, f"JSON leaked {secret!r} in {name}")
                        self.assertNotIn(secret, md_text, f"Markdown leaked {secret!r} in {name}")
                        self.assertNotIn(secret, proc.stdout, f"stdout leaked {secret!r} in {name}")
                        self.assertNotIn(secret, proc.stderr, f"stderr leaked {secret!r} in {name}")

    def test_cli_m6_i3_pii_dict_keys_learner_id_flat_bkey_and_compound_handle(self) -> None:
        """Regression tests for M6-I3 bugs: dict keys, learner_id, flat blinding key, compound @handle."""
        obs_dict_keys = _clean_pair_observations()
        obs_dict_keys[0]["scores"] = {
            "Dr. Robert Vance": 1.0,
            "alice@example.com": 1.0,
            "123-45-6789": 1.0,
            "192.168.1.42": 1.0,
            "https://evil.example/alice": 1.0,
            "@alice_dev": 1.0,
            "Jane Doe": 1.0,
        }

        obs_learner_id = _clean_pair_observations()
        obs_learner_id[0]["learner_id"] = "Jane Doe"

        obs_compound_handle = _clean_pair_observations(
            stim_b="BEFORE_@alice_dev",
            stim_a="STIM-T01-Y",
        )
        bkey_compound_handle = [
            {
                "canonical_job": "opening",
                "stimulus_x_code": "BEFORE_@alice_dev",
                "stimulus_x_condition": "condition_b_control_baseline",
                "stimulus_y_code": "STIM-T01-Y",
                "stimulus_y_condition": "condition_a_lesson_scaffold",
            }
        ]

        obs_colon_handle = _clean_pair_observations(
            stim_b="opening:@alice_dev",
            stim_a="STIM-T01-Y",
        )
        bkey_colon_handle = [
            {
                "canonical_job": "opening",
                "stimulus_x_code": "opening:@alice_dev",
                "stimulus_x_condition": "condition_b_control_baseline",
                "stimulus_y_code": "STIM-T01-Y",
                "stimulus_y_condition": "condition_a_lesson_scaffold",
            }
        ]

        cases: list[tuple[str, dict, int, tuple[str, ...]]] = [
            (
                "all_pii_types_in_scores_dict_keys",
                _clean_bundle(observations=obs_dict_keys),
                7,
                (
                    "Dr. Robert Vance",
                    "alice@example.com",
                    "123-45-6789",
                    "192.168.1.42",
                    "https://evil.example/alice",
                    "@alice_dev",
                    "alice_dev",
                    "Jane Doe",
                ),
            ),
            (
                "learner_id_real_name",
                _clean_bundle(observations=obs_learner_id),
                1,
                ("Jane Doe",),
            ),
            (
                "flat_blinding_key_real_name_condition",
                _clean_bundle(blinding_key={"STIM-A01-X": "Jane Doe"}),
                0,
                ("Jane Doe",),
            ),
            (
                "compound_underscore_social_handle",
                _clean_bundle(
                    observations=obs_compound_handle,
                    blinding_key=bkey_compound_handle,
                ),
                1,
                ("@alice_dev", "alice_dev"),
            ),
            (
                "compound_colon_social_handle",
                _clean_bundle(
                    observations=obs_colon_handle,
                    blinding_key=bkey_colon_handle,
                ),
                1,
                ("@alice_dev", "alice_dev"),
            ),
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            for name, payload, min_pii, secrets in cases:
                with self.subTest(case=name):
                    in_path = tmp / f"{name}.json"
                    json_out = tmp / f"{name}.report.json"
                    md_out = tmp / f"{name}.report.md"
                    in_path.write_text(json.dumps(payload), encoding="utf-8")

                    proc = self._run_cli(
                        "--input",
                        str(in_path),
                        "--json-out",
                        str(json_out),
                        "--md-out",
                        str(md_out),
                    )
                    self.assertEqual(proc.returncode, 1, f"{name}: {proc.stdout} {proc.stderr}")
                    json_text = json_out.read_text(encoding="utf-8")
                    md_text = md_out.read_text(encoding="utf-8")
                    report = json.loads(json_text)
                    self.assertFalse(report["passed"])
                    self.assertGreaterEqual(
                        report["summary"]["pii_violations_count"],
                        min_pii,
                        f"{name}: expected pii_violations_count >= {min_pii}, got {report['summary']}",
                    )
                    for secret in secrets:
                        self.assertNotIn(secret, json_text, f"JSON leaked {secret!r} in {name}")
                        self.assertNotIn(secret, md_text, f"Markdown leaked {secret!r} in {name}")
                        self.assertNotIn(secret, proc.stdout, f"stdout leaked {secret!r} in {name}")
                        self.assertNotIn(secret, proc.stderr, f"stderr leaked {secret!r} in {name}")


if __name__ == "__main__":
    unittest.main()
