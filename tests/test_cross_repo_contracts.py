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
    """Create a minimal valid Repo 1 Campaign 5 fixture directory for isolated mutation tests."""
    (target / "site").mkdir(parents=True, exist_ok=True)
    (target / "analysis").mkdir(parents=True, exist_ok=True)

    studio_data = {
        "schema_version": "2.2",
        "counts": {
            "primary_adversarial_transcripts": 105,
            "speaker_archetypes": 8,
            "masterclasses": 8,
            "masterclass_case_studies": 8,
            "evidence_search_excerpts": 335,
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

    (target / "site" / "index.html").write_text(
        '<a href="./studio.html"></a><a href="./pilot-kit.html"></a><a href="./speaking-practice.html"></a>',
        encoding="utf-8",
    )
    (target / "site" / "studio.html").write_text(
        '<a href="./index.html"></a><a href="./pilot-kit.html"></a>'
        '<script src="./red-team-coach.js"></script>'
        '<script src="./mastery-tracker.js"></script>',
        encoding="utf-8",
    )
    (target / "site" / "pilot-kit.html").write_text(
        '<a href="./index.html"></a><a href="./studio.html"></a>',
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
    (target / "site" / "sw.js").write_text(
        'const CACHE_NAME = "speaking-practice-studio-v13";\n'
        'const PRECACHE_URLS = ["./studio.html", "./red-team-coach.js", "./mastery-tracker.js"];\n',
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

    def test_schema_21_or_sw_v12_drift_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            studio_path = fake_atlas / "site" / "studio-data.json"
            studio = json.loads(studio_path.read_text(encoding="utf-8"))
            studio["schema_version"] = "2.1"
            studio_path.write_text(json.dumps(studio), encoding="utf-8")

            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v12";\n'
                'const PRECACHE_URLS = ["./studio.html", "./red-team-coach.js", "./mastery-tracker.js"];\n',
                encoding="utf-8",
            )

            errors, skipped = validate_contracts(ROOT, fake_atlas)
            self.assertFalse(skipped)
            self.assertTrue(
                any("schema_version '2.2'" in e for e in errors),
                f"Expected schema_version 2.2 failure, got: {errors}",
            )
            self.assertTrue(
                any("speaking-practice-studio-v13" in e for e in errors),
                f"Expected SW v13 failure, got: {errors}",
            )

    def test_missing_studio_modules_and_precache_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_minimal_valid_atlas(fake_atlas, self.job_ids)

            (fake_atlas / "site" / "red-team-coach.js").unlink()
            (fake_atlas / "site" / "studio.html").write_text(
                '<a href="./index.html"></a><a href="./pilot-kit.html"></a>'
                '<script src="./red-team-coach.js"></script>',
                encoding="utf-8",
            )
            (fake_atlas / "site" / "sw.js").write_text(
                'const CACHE_NAME = "speaking-practice-studio-v13";\n'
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
                any("mastery-tracker.js" in e and "studio.html" in e for e in errors),
                f"Expected missing mastery-tracker.js in studio.html, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing Studio module './red-team-coach.js'" in e for e in errors),
                f"Expected missing precache entry for red-team-coach.js, got: {errors}",
            )
            self.assertTrue(
                any("PRECACHE_URLS missing Studio module './mastery-tracker.js'" in e for e in errors),
                f"Expected missing precache entry for mastery-tracker.js, got: {errors}",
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


if __name__ == "__main__":
    unittest.main()
