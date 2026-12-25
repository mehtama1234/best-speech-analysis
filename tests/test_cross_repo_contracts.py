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

from scripts.validate_cross_repo_contracts import (  # noqa: E402
    default_atlas_repo,
    validate_contracts,
)


def _build_minimal_valid_atlas(target: Path, job_ids: list[str]) -> None:
    """Create a minimal valid Repo 1 Campaign 10 fixture directory for isolated mutation tests."""
    (target / "site").mkdir(parents=True, exist_ok=True)
    (target / "analysis").mkdir(parents=True, exist_ok=True)

    everyday_domains_pack = {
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
        "domains": [
            {"id": f"domain_{i}", "epistemic_status": "provisional", "promoted_jobs": 0}
            for i in range(4)
        ],
    }

    applied_domains_pack = {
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
        "domains": [
            {"id": f"applied_domain_{i}", "epistemic_status": "provisional", "promoted_jobs": 0}
            for i in range(4)
        ],
    }

    company_communication_atlas = {
        "schema_version": "1.0",
        "pack_id": "company-communication-atlas",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "totals": {
            "companies": 10,
            "documents": 20,
            "themes": 2,
            "subthemes": 4,
            "verified_excerpts": 20,
            "disk_verified_count": 20,
            "disk_verified_ratio": 1.0,
        },
        "cross_company_trends": {
            "sector_benchmarks": [{"sector": "Tech", "companies": 10}],
            "engine_averages": {"frame_reality_control": 50.0},
            "key_takeaways": ["Observable lexical benchmark only."],
        },
        "themes": [
            {
                "id": "theme_1",
                "name": "Risk Boundary Framing",
                "subthemes": [{"id": "sub_1", "name": "Regulatory Disclosure"}],
            }
        ],
        "companies": [
            {
                "ticker": f"CO{i}",
                "company": f"Company {i}",
                "epistemic_status": "provisional",
                "promoted_jobs": 0,
            }
            for i in range(10)
        ],
    }

    studio_data = {
        "schema_version": "2.6",
        "counts": {
            "primary_adversarial_transcripts": 105,
            "speaker_archetypes": 8,
            "masterclasses": 8,
            "masterclass_case_studies": 8,
            "evidence_search_excerpts": 335,
            "everyday_domains": 4,
            "applied_domains": 4,
            "company_atlas_companies": 10,
            "workbook_flashcards": 63,
            "sparring_personas": 13,
            "flight_simulator_arenas": 14,
            "promoted_jobs": 0,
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
        "everyday_domains_pack": everyday_domains_pack,
        "applied_domains_pack": applied_domains_pack,
        "company_communication_atlas": company_communication_atlas,
        "communication_jobs": [
            {"canonical_job": jid, "status": "provisional_not_validated"}
            for jid in job_ids
        ],
    }
    (target / "site" / "studio-data.json").write_text(
        json.dumps(studio_data), encoding="utf-8"
    )

    promo_status = {
        "summary": {"total_jobs": 18, "promoted_jobs": 0},
        "jobs": [
            {"canonical_job": jid, "promotion_tier": "provisional"}
            for jid in job_ids
        ],
    }
    (target / "analysis" / "promotion-status.json").write_text(
        json.dumps(promo_status), encoding="utf-8"
    )

    archetypes = {
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "totals": {"primary_transcripts": 105, "total_transcripts": 585},
        "archetypes": [
            {"id": f"arch_{i}", "status": "provisional"} for i in range(8)
        ],
    }
    (target / "analysis" / "speaker-archetypes.json").write_text(
        json.dumps(archetypes), encoding="utf-8"
    )

    masterclasses = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "masterclasses": [
            {"id": f"mc_{i}", "epistemic_status": "provisional"} for i in range(8)
        ],
    }
    (target / "analysis" / "masterclass-case-studies.json").write_text(
        json.dumps(masterclasses), encoding="utf-8"
    )

    prosody_atlas = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "totals": {
            "oyez_transcripts": 25,
            "youtube_transcripts": 480,
            "timestamped_transcripts": 505,
        },
        "arena_target_bands": [
            {
                "arena_id": "courtroom_cross_exam",
                "wpm_band": {"p25": 156.4, "p50": 186.0, "p75": 214.9},
                "turn_duration_sec_band": {"p25": 1.17, "p50": 5.88, "p75": 19.87},
                "epistemic_status": "provisional",
            },
            {
                "arena_id": "motivational_keynote",
                "wpm_band": {"p25": 123.2, "p50": 147.7, "p75": 170.1},
                "pause_rate_per_min_band": {"p25": 2.07, "p50": 4.29, "p75": 8.71},
                "pause_duration_sec_band": {"p25": 1.04, "p50": 1.28, "p75": 1.76},
                "epistemic_status": "provisional",
            },
            {
                "arena_id": "executive_qa",
                "wpm_band": {"p25": 176.6, "p50": 186.3, "p75": 198.3},
                "pause_rate_per_min_band": {"p25": 1.2, "p50": 6.03, "p75": 9.79},
                "pause_duration_sec_band": {"p25": 1.04, "p50": 1.28, "p75": 1.68},
                "epistemic_status": "provisional",
            },
            {
                "arena_id": "standup_storytelling",
                "wpm_band": {"p25": 115.4, "p50": 134.9, "p75": 158.8},
                "pause_rate_per_min_band": {"p25": 9.42, "p50": 11.67, "p75": 13.53},
                "pause_duration_sec_band": {"p25": 1.24, "p50": 1.84, "p75": 2.88},
                "epistemic_status": "provisional",
            },
        ],
    }
    (target / "analysis" / "prosody-timing-atlas.json").write_text(
        json.dumps(prosody_atlas), encoding="utf-8"
    )

    transition_atlas = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "totals": {
            "transcripts_scanned": 585,
            "arenas_covered": 6,
            "corpora_covered": 18,
            "total_transitions": 4002,
            "disk_verified_ratio": 1.0,
        },
        "global_matrix": {
            "opening_orientation": {
                "outgoing_total": 100,
                "transitions": {
                    "question_hook": {"count": 60, "prob": 0.6, "lift": 1.2},
                    "contrast_reframe": {"count": 40, "prob": 0.4, "lift": 1.1},
                },
            }
        },
        "verified_examples": [
            {
                "id": "tr-001",
                "from_move": "opening_orientation",
                "to_move": "question_hook",
                "epistemic_status": "provisional",
            }
        ],
    }
    (target / "analysis" / "transition-escalation-atlas.json").write_text(
        json.dumps(transition_atlas), encoding="utf-8"
    )
    (target / "analysis" / "transition-escalation-atlas.md").write_text(
        "# Transition Atlas\n\nGrounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

    (target / "analysis" / "everyday-domains-pack.json").write_text(
        json.dumps(everyday_domains_pack), encoding="utf-8"
    )
    (target / "analysis" / "everyday-domains-pack.md").write_text(
        "# Everyday High-Stakes Domains Pack\n\nGrounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

    (target / "analysis" / "applied-domains-pack.json").write_text(
        json.dumps(applied_domains_pack), encoding="utf-8"
    )
    (target / "analysis" / "applied-domains-pack.md").write_text(
        "# Applied High-Stakes Domains Pack\n\nGrounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

    (target / "analysis" / "company-communication-atlas.json").write_text(
        json.dumps(company_communication_atlas), encoding="utf-8"
    )
    (target / "analysis" / "company-communication-atlas.md").write_text(
        "# Company & Executive Communication Atlas\n\nGrounded in `analysis/transcript-backed-concrete-speaking-approaches.md`.\n",
        encoding="utf-8",
    )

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
        "window.RedTeamCoach = {};\n",
        encoding="utf-8",
    )
    (target / "site" / "mastery-tracker.js").write_text(
        "window.MasteryTracker = {};\n",
        encoding="utf-8",
    )
    (target / "site" / "teleprompter-coach.js").write_text(
        "window.TeleprompterCoach = {};\n",
        encoding="utf-8",
    )
    (target / "site" / "sw.js").write_text(
        'const CACHE_NAME = "speaking-practice-studio-v18";\n'
        'const PRECACHE_URLS = ["./studio.html", "./workbook.html", "./domains.html", "./roleplay.html", "./companies.html", '
        '"./red-team-coach.js", "./mastery-tracker.js", "./teleprompter-coach.js"];\n',
        encoding="utf-8",
    )


class CrossRepoContractsTests(unittest.TestCase):
    def setUp(self):
        shared = json.loads(
            (ROOT / "research" / "shared-lesson-cards.json").read_text(encoding="utf-8")
        )
        self.job_ids = [c["canonical_job"] for c in shared["cards"]]
        self.assertEqual(len(self.job_ids), 18)

    def test_live_validation_passes(self):
        atlas_root = default_atlas_repo(ROOT)
        errors, skipped = validate_contracts(ROOT, atlas_root)
        self.assertEqual(errors, [], f"Live cross-repo validation errors: {errors}")
        if atlas_root.is_dir():
            self.assertFalse(skipped)

    def test_missing_sibling_repo_gracefully_passes_self_contained_mode(self):
        missing_path = ROOT / "__nonexistent_sibling_atlas_repo__"
        errors, skipped = validate_contracts(ROOT, missing_path)
        self.assertEqual(errors, [])
        self.assertTrue(skipped)

        env = os.environ.copy()
        env["SPEAKING_ATLAS_REPO"] = str(missing_path)
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate_cross_repo_contracts.py")],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("skipped", proc.stdout.lower())

    def test_tampered_promoted_jobs_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            # Baseline fixture passes
            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertEqual(errors, [])
            self.assertFalse(skipped)

            # Tamper promoted_jobs to 1 in studio-data.json and promotion-status.json
            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["counts"]["promoted_jobs"] = 1
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            promo_path = fake_atlas / "analysis" / "promotion-status.json"
            promo = json.loads(promo_path.read_text(encoding="utf-8"))
            promo["summary"]["promoted_jobs"] = 1
            promo_path.write_text(json.dumps(promo), encoding="utf-8")

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("promoted_jobs == 0" in e for e in errors),
                f"Expected promoted_jobs failure, got: {errors}",
            )

    def test_mismatched_canonical_job_ids_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            tampered_ids = ["tampered_job_id"] + self.job_ids[1:]
            _build_minimal_valid_atlas(fake_atlas, tampered_ids)

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("canonical_job IDs mismatch" in e for e in errors),
                f"Expected canonical_job mismatch failure, got: {errors}",
            )

    def test_schema_22_or_sw_v13_drift_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["schema_version"] = "2.2"
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v13";\n'
                'const PRECACHE_URLS = ["./studio.html", "./workbook.html", "./red-team-coach.js", '
                '"./mastery-tracker.js", "./teleprompter-coach.js"];\n',
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("schema_version '2.6'" in e for e in errors),
                f"Expected schema_version 2.6 failure, got: {errors}",
            )
            self.assertTrue(
                any("speaking-practice-studio-v18" in e for e in errors),
                f"Expected SW v18 failure, got: {errors}",
            )

    def test_missing_studio_modules_workbook_and_precache_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            (fake_atlas / "site" / "red-team-coach.js").unlink()
            (fake_atlas / "site" / "teleprompter-coach.js").unlink()
            (fake_atlas / "site" / "workbook.html").unlink()
            (fake_atlas / "site" / "studio.html").write_text(
                '<a href="./index.html"></a><a href="./pilot-kit.html"></a>'
                '<script src="./red-team-coach.js"></script>',
                encoding="utf-8",
            )
            (fake_atlas / "site" / "index.html").write_text(
                '<a href="./studio.html"></a><a href="./pilot-kit.html"></a><a href="./speaking-practice.html"></a>',
                encoding="utf-8",
            )
            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v18";\n'
                'const PRECACHE_URLS = ["./studio.html"];\n',
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("missing Repo 1 Studio module on disk" in e and "red-team-coach.js" in e for e in errors),
                f"Expected missing red-team-coach.js on disk, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 Studio module on disk" in e and "teleprompter-coach.js" in e for e in errors),
                f"Expected missing teleprompter-coach.js on disk, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 offline field workbook" in e for e in errors),
                f"Expected missing workbook.html on disk, got: {errors}",
            )
            self.assertTrue(
                any("mastery-tracker.js" in e and "studio.html" in e for e in errors),
                f"Expected missing mastery-tracker.js in studio.html, got: {errors}",
            )
            self.assertTrue(
                any("teleprompter-coach.js" in e and "studio.html" in e for e in errors),
                f"Expected missing teleprompter-coach.js in studio.html, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing Studio module './teleprompter-coach.js'" in e for e in errors),
                f"Expected missing precache entry for teleprompter-coach.js, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing workbook page './workbook.html'" in e for e in errors),
                f"Expected missing precache entry for workbook.html, got: {errors}",
            )
            self.assertTrue(
                any("workbook.html" in e and "index.html" in e for e in errors),
                f"Expected missing workbook.html link in index.html, got: {errors}",
            )

    def test_workbook_missing_print_or_provisional_notice_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "site" / "workbook.html").write_text(
                "<!doctype html><html><body><main>Field manual</main></body></html>",
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("@media print" in e for e in errors),
                f"Expected missing @media print error, got: {errors}",
            )
            self.assertTrue(
                any("provisional epistemic notice" in e for e in errors),
                f"Expected missing provisional notice error, got: {errors}",
            )

    def test_transition_atlas_and_campaign6_blocks_drift_fails(self):
        # Case A: Missing transition-escalation-atlas.{json,md}
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "transition-escalation-atlas.json").unlink()
            (fake_atlas / "analysis" / "transition-escalation-atlas.md").unlink()

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("missing Repo 1 transition-escalation-atlas.json" in e for e in errors),
                f"Expected missing transition json error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 transition-escalation-atlas.md" in e for e in errors),
                f"Expected missing transition md error, got: {errors}",
            )

        # Case B: Bad Markov row sum, non-provisional example, non-zero promoted_jobs, bad md ref, drifted C6 blocks
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            tr_path = fake_atlas / "analysis" / "transition-escalation-atlas.json"
            tr = json.loads(tr_path.read_text(encoding="utf-8"))
            tr["promoted_jobs"] = 1
            tr["totals"]["transcripts_scanned"] = 500
            tr["global_matrix"]["opening_orientation"]["transitions"]["question_hook"]["prob"] = 0.9
            tr["verified_examples"][0]["epistemic_status"] = "validated"
            tr_path.write_text(json.dumps(tr), encoding="utf-8")

            (fake_atlas / "analysis" / "transition-escalation-atlas.md").write_text(
                "# Missing canonical approaches link\n",
                encoding="utf-8",
            )

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["teleprompter_coach"]["promoted_jobs"] = False
            studio["field_workbook"]["epistemic_status"] = "validated"
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("transition-escalation-atlas.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected transition promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("Markov row 'opening_orientation'" in e for e in errors),
                f"Expected bad Markov row sum error, got: {errors}",
            )
            self.assertTrue(
                any("verified_examples must keep all entries" in e for e in errors),
                f"Expected non-provisional verified_examples error, got: {errors}",
            )
            self.assertTrue(
                any("transcript-backed-concrete-speaking-approaches.md" in e for e in errors),
                f"Expected missing md reference error, got: {errors}",
            )
            self.assertTrue(
                any("teleprompter_coach.promoted_jobs" in e for e in errors),
                f"Expected teleprompter_coach promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("field_workbook.epistemic_status" in e for e in errors),
                f"Expected field_workbook epistemic_status error, got: {errors}",
            )

    def test_prosody_atlas_missing_or_non_provisional_fails(self):
        # Case A: Missing prosody-timing-atlas.json
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "prosody-timing-atlas.json").unlink()

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("missing Repo 1 prosody-timing-atlas.json" in e for e in errors),
                f"Expected missing prosody atlas error, got: {errors}",
            )

        # Case B: Non-provisional, bool promoted_jobs, missing arena, and forbidden fake score key
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            prosody_path = fake_atlas / "analysis" / "prosody-timing-atlas.json"
            prosody = json.loads(prosody_path.read_text(encoding="utf-8"))
            prosody["epistemic_status"] = "validated"
            prosody["promoted_jobs"] = False
            prosody["arena_target_bands"] = prosody["arena_target_bands"][:-1]
            prosody["arena_target_bands"][0]["confidence_score"] = 0.92
            prosody["arena_target_bands"][1]["charisma_score"] = 88
            prosody_path.write_text(json.dumps(prosody), encoding="utf-8")

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("prosody-timing-atlas.json expected epistemic_status == 'provisional'" in e for e in errors),
                f"Expected non-provisional prosody error, got: {errors}",
            )
            self.assertTrue(
                any("prosody-timing-atlas.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected bool promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("standup_storytelling" in e for e in errors),
                f"Expected missing timestamped arena error, got: {errors}",
            )
            self.assertTrue(
                any("forbidden pseudo-acoustic score keys" in e and "confidence_score" in e and "charisma_score" in e for e in errors),
                f"Expected forbidden score keys error, got: {errors}",
            )

    def test_masterclass_contract_drift_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            mc_path = fake_atlas / "analysis" / "masterclass-case-studies.json"
            mc_data = json.loads(mc_path.read_text(encoding="utf-8"))
            mc_data["promoted_jobs"] = 1
            mc_data["masterclasses"][0]["epistemic_status"] = "validated"
            mc_path.write_text(json.dumps(mc_data), encoding="utf-8")

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("masterclass-case-studies.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected masterclass promoted_jobs failure, got: {errors}",
            )
            self.assertTrue(
                any("non-provisional" in e for e in errors),
                f"Expected non-provisional masterclass failure, got: {errors}",
            )

    def test_studio_data_forbidden_acoustic_score_keys_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["prosody_timing_atlas"]["confidence_score"] = 0.92
            studio["teleprompter_coach"]["charisma_score"] = 95.0
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any(
                    "studio-data.json contains forbidden pseudo-acoustic score keys" in e
                    and "confidence_score" in e
                    and "charisma_score" in e
                    for e in errors
                ),
                f"Expected studio-data.json forbidden acoustic keys error, got: {errors}",
            )

    def test_boolean_false_promoted_jobs_and_promotion_ready_count_fail_closed(self):
        # Case A: Repo 1 studio-data.json, promotion-status.json, speaker-archetypes.json with promoted_jobs=False
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["counts"]["promoted_jobs"] = False
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            promo_path = fake_atlas / "analysis" / "promotion-status.json"
            promo = json.loads(promo_path.read_text(encoding="utf-8"))
            promo["summary"]["promoted_jobs"] = False
            promo_path.write_text(json.dumps(promo), encoding="utf-8")

            arch_path = fake_atlas / "analysis" / "speaker-archetypes.json"
            arch = json.loads(arch_path.read_text(encoding="utf-8"))
            arch["promoted_jobs"] = False
            arch_path.write_text(json.dumps(arch), encoding="utf-8")

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("studio-data.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected studio-data.json bool promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("promotion-status.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected promotion-status.json bool promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("speaker-archetypes.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected speaker-archetypes.json bool promoted_jobs error, got: {errors}",
            )

        # Case B: Repo 2 communication-job-promotion-readiness.json with promotion_ready_count=False
        with tempfile.TemporaryDirectory() as tmp:
            fake_repo2 = Path(tmp) / "repo2"
            (fake_repo2 / "research").mkdir(parents=True, exist_ok=True)
            (fake_repo2 / "research" / "shared-lesson-cards.json").write_text(
                (ROOT / "research" / "shared-lesson-cards.json").read_text(encoding="utf-8"),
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

            errors, skipped = validate_contracts(fake_repo2, Path(tmp) / "nonexistent")
            self.assertTrue(skipped)
            self.assertTrue(
                any("promotion_ready_count == 0" in e for e in errors),
                f"Expected promotion_ready_count bool error, got: {errors}",
            )

    def test_everyday_domains_pack_and_domains_html_drift_fails(self):
        # Case A: Missing everyday-domains-pack.{json,md} and site/domains.html
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "everyday-domains-pack.json").unlink()
            (fake_atlas / "analysis" / "everyday-domains-pack.md").unlink()
            (fake_atlas / "site" / "domains.html").unlink()

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("missing Repo 1 everyday-domains-pack.json" in e for e in errors),
                f"Expected missing everyday-domains-pack.json error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 everyday-domains-pack.md" in e for e in errors),
                f"Expected missing everyday-domains-pack.md error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 domains showcase page" in e for e in errors),
                f"Expected missing site/domains.html error, got: {errors}",
            )

        # Case B: promoted_jobs=1, forbidden confidence_score, <4 SVGs, missing canonical md ref, missing ./domains.html precache
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            ed_path = fake_atlas / "analysis" / "everyday-domains-pack.json"
            ed = json.loads(ed_path.read_text(encoding="utf-8"))
            ed["promoted_jobs"] = 1
            ed["domains"][0]["confidence_score"] = 0.94
            ed_path.write_text(json.dumps(ed), encoding="utf-8")

            (fake_atlas / "analysis" / "everyday-domains-pack.md").write_text(
                "# Everyday Pack missing canonical ref\n",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "domains.html").write_text(
                "<!doctype html><html><body><p>Provisional (0/18)</p><svg></svg><svg></svg></body></html>",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v18";\n'
                'const PRECACHE_URLS = ["./studio.html", "./workbook.html", "./roleplay.html", "./companies.html", "./red-team-coach.js", '
                '"./mastery-tracker.js", "./teleprompter-coach.js"];\n',
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("everyday-domains-pack.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected everyday-domains-pack promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("everyday-domains-pack.json contains forbidden pseudo-acoustic score keys" in e and "confidence_score" in e for e in errors),
                f"Expected everyday-domains-pack forbidden score key error, got: {errors}",
            )
            self.assertTrue(
                any("everyday-domains-pack.md must reference" in e for e in errors),
                f"Expected everyday-domains-pack.md canonical ref error, got: {errors}",
            )
            self.assertTrue(
                any("inline <svg> illustrations" in e for e in errors),
                f"Expected domains.html <8 SVGs error, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing domains page './domains.html'" in e for e in errors),
                f"Expected missing ./domains.html precache error, got: {errors}",
            )

    def test_applied_domains_pack_and_roleplay_html_drift_fails(self):
        # Case A: Missing applied-domains-pack.{json,md} and site/roleplay.html
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "applied-domains-pack.json").unlink()
            (fake_atlas / "analysis" / "applied-domains-pack.md").unlink()
            (fake_atlas / "site" / "roleplay.html").unlink()

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("missing Repo 1 applied-domains-pack.json" in e for e in errors),
                f"Expected missing applied-domains-pack.json error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 applied-domains-pack.md" in e for e in errors),
                f"Expected missing applied-domains-pack.md error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 partner roleplay page" in e for e in errors),
                f"Expected missing site/roleplay.html error, got: {errors}",
            )

        # Case B: promoted_jobs=1, forbidden confidence_score, <8 SVGs (6 SVGs), missing canonical md ref,
        # missing roleplay markers, missing ./roleplay.html precache & links
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            ap_path = fake_atlas / "analysis" / "applied-domains-pack.json"
            ap = json.loads(ap_path.read_text(encoding="utf-8"))
            ap["promoted_jobs"] = 1
            ap["domains"][0]["confidence_score"] = 0.91
            ap_path.write_text(json.dumps(ap), encoding="utf-8")

            (fake_atlas / "analysis" / "applied-domains-pack.md").write_text(
                "# Applied Pack missing canonical ref\n",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "domains.html").write_text(
                "<!doctype html><html><body><p>Provisional (0/18)</p>"
                + "".join(f"<svg id='s{i}'></svg>" for i in range(6))
                + "</body></html>",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "roleplay.html").write_text(
                "<!doctype html><html><body><main>Empty room</main></body></html>",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v18";\n'
                'const PRECACHE_URLS = ["./studio.html", "./workbook.html", "./domains.html", "./companies.html", "./red-team-coach.js", '
                '"./mastery-tracker.js", "./teleprompter-coach.js"];\n',
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("applied-domains-pack.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected applied-domains-pack promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("applied-domains-pack.json contains forbidden pseudo-acoustic score keys" in e and "confidence_score" in e for e in errors),
                f"Expected applied-domains-pack forbidden score key error, got: {errors}",
            )
            self.assertTrue(
                any("applied-domains-pack.md must reference" in e for e in errors),
                f"Expected applied-domains-pack.md canonical ref error, got: {errors}",
            )
            self.assertTrue(
                any("expected >= 8 inline <svg> illustrations" in e for e in errors),
                f"Expected domains.html <8 SVGs error, got: {errors}",
            )
            self.assertTrue(
                any("site/roleplay.html missing provisional epistemic notice" in e for e in errors),
                f"Expected roleplay.html provisional notice error, got: {errors}",
            )
            self.assertTrue(
                any("site/roleplay.html missing observer scorecard markers" in e for e in errors),
                f"Expected roleplay.html observer scorecard error, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing roleplay page './roleplay.html'" in e for e in errors),
                f"Expected missing ./roleplay.html precache error, got: {errors}",
            )

    def test_company_communication_atlas_and_companies_html_drift_fails(self):
        # Case A: Missing company-communication-atlas.{json,md} and site/companies.html
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)
            (fake_atlas / "analysis" / "company-communication-atlas.json").unlink()
            (fake_atlas / "analysis" / "company-communication-atlas.md").unlink()
            (fake_atlas / "site" / "companies.html").unlink()

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("missing Repo 1 company-communication-atlas.json" in e for e in errors),
                f"Expected missing company-communication-atlas.json error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 company-communication-atlas.md" in e for e in errors),
                f"Expected missing company-communication-atlas.md error, got: {errors}",
            )
            self.assertTrue(
                any("missing Repo 1 company communication atlas page" in e for e in errors),
                f"Expected missing site/companies.html error, got: {errors}",
            )

        # Case B: <10 companies, promoted_jobs=1, forbidden confidence_score, <2 SVGs on companies.html,
        # missing canonical md ref, missing ./companies.html in sw.js PRECACHE_URLS
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            co_path = fake_atlas / "analysis" / "company-communication-atlas.json"
            co = json.loads(co_path.read_text(encoding="utf-8"))
            co["promoted_jobs"] = 1
            co["companies"] = co["companies"][:5]
            co["companies"][0]["confidence_score"] = 0.88
            co_path.write_text(json.dumps(co), encoding="utf-8")

            (fake_atlas / "analysis" / "company-communication-atlas.md").write_text(
                "# Company Atlas missing canonical ref\n",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "companies.html").write_text(
                "<!doctype html><html><body><main><svg id='only-one'></svg></main></body></html>",
                encoding="utf-8",
            )
            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v18";\n'
                'const PRECACHE_URLS = ["./studio.html", "./workbook.html", "./domains.html", "./roleplay.html", '
                '"./red-team-coach.js", "./mastery-tracker.js", "./teleprompter-coach.js"];\n',
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("company-communication-atlas.json expected promoted_jobs == 0" in e for e in errors),
                f"Expected company-communication-atlas promoted_jobs error, got: {errors}",
            )
            self.assertTrue(
                any("company-communication-atlas.json expected >= 10 companies" in e for e in errors),
                f"Expected company-communication-atlas <10 companies error, got: {errors}",
            )
            self.assertTrue(
                any("company-communication-atlas.json contains forbidden pseudo-acoustic score keys" in e and "confidence_score" in e for e in errors),
                f"Expected company-communication-atlas forbidden score key error, got: {errors}",
            )
            self.assertTrue(
                any("company-communication-atlas.md must reference" in e for e in errors),
                f"Expected company-communication-atlas.md canonical ref error, got: {errors}",
            )
            self.assertTrue(
                any("site/companies.html missing provisional epistemic notice" in e for e in errors),
                f"Expected companies.html provisional notice error, got: {errors}",
            )
            self.assertTrue(
                any("site/companies.html expected >= 2 inline <svg> illustrations" in e for e in errors),
                f"Expected companies.html <2 SVGs error, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing companies page './companies.html'" in e for e in errors),
                f"Expected missing ./companies.html precache error, got: {errors}",
            )


if __name__ == "__main__":
    unittest.main()
