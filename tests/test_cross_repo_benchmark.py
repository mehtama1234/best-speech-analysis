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

from scripts.run_cross_repo_benchmark import (  # noqa: E402
    CANONICAL_ARENAS,
    CANONICAL_PORTAL_CORPORA,
    CANONICAL_YOUTUBE_CORPORA,
    main as benchmark_main,
    run_benchmark,
)
from scripts.validate_cross_repo_contracts import default_atlas_repo  # noqa: E402

YOUTUBE_DISK_COUNTS: dict[str, int] = {
    "alexander-lyon-wave-1": 23,
    "ali-siddiq-wave-2": 202,
    "andrew-tarvin-wave-1": 20,
    "chad-littlefield-wave-1": 32,
    "charisma-on-command-wave-1": 16,
    "dry-bar-comedy-wave-2-starter": 37,
    "jefferson-fisher-wave-1": 20,
    "matthew-dicks-wave-1": 14,
    "stand-up-studios-wave-3-starter": 1,
    "ted-wave-2-starter": 38,
    "think-fast-talk-smart-wave-1": 17,
    "toastmasters-wave-1": 20,
    "ultraspeaking-wave-1": 20,
    "vinh-giang-wave-1": 20,
}

PORTAL_DISK_COUNTS: dict[str, int] = {
    "oyez-scotus": 25,
    "govinfo-congress": 30,
    "millercenter-speeches": 30,
    "cpd-debates": 20,
}

# Balanced 300-excerpt allocation: 50 per arena across all 6 arenas, all 18 corpora >= 1,
# 170 primary + 130 YouTube.
SYNTHETIC_EXCERPT_PLAN: list[tuple[str, str, str, int]] = [
    ("oyez-scotus", "courtroom_cross_exam", "primary", 50),
    ("govinfo-congress", "congressional_hearing", "primary", 50),
    ("cpd-debates", "formal_debate", "primary", 50),
    ("millercenter-speeches", "motivational_keynote", "primary", 20),
    ("ted-wave-2-starter", "motivational_keynote", "youtube", 15),
    ("toastmasters-wave-1", "motivational_keynote", "youtube", 15),
    ("alexander-lyon-wave-1", "executive_qa", "youtube", 8),
    ("jefferson-fisher-wave-1", "executive_qa", "youtube", 7),
    ("think-fast-talk-smart-wave-1", "executive_qa", "youtube", 7),
    ("ultraspeaking-wave-1", "executive_qa", "youtube", 7),
    ("vinh-giang-wave-1", "executive_qa", "youtube", 7),
    ("chad-littlefield-wave-1", "executive_qa", "youtube", 7),
    ("charisma-on-command-wave-1", "executive_qa", "youtube", 7),
    ("ali-siddiq-wave-2", "standup_storytelling", "youtube", 20),
    ("dry-bar-comedy-wave-2-starter", "standup_storytelling", "youtube", 15),
    ("stand-up-studios-wave-3-starter", "standup_storytelling", "youtube", 5),
    ("andrew-tarvin-wave-1", "standup_storytelling", "youtube", 5),
    ("matthew-dicks-wave-1", "standup_storytelling", "youtube", 5),
]


def _build_valid_benchmark_atlas(target: Path, job_ids: list[str]) -> None:
    """Create a complete synthetic Repo 1 fixture with 585 disk transcripts and 300 verbatim excerpts."""
    (target / "site").mkdir(parents=True, exist_ok=True)
    (target / "analysis").mkdir(parents=True, exist_ok=True)

    # 1. Studio data (schema 2.0, 0/18 promoted)
    studio_data = {
        "schema_version": "2.0",
        "counts": {
            "primary_adversarial_transcripts": 105,
            "speaker_archetypes": 8,
            "evidence_search_excerpts": 300,
            "promoted_jobs": 0,
        },
        "communication_jobs": [
            {"canonical_job": jid, "status": "provisional_not_validated"}
            for jid in job_ids
        ],
    }
    (target / "site" / "studio-data.json").write_text(json.dumps(studio_data), encoding="utf-8")

    # 2. Promotion status & speaker archetypes
    promo_status = {
        "summary": {"total_jobs": 18, "promoted_jobs": 0},
        "jobs": [{"canonical_job": jid, "promotion_tier": "provisional"} for jid in job_ids],
    }
    (target / "analysis" / "promotion-status.json").write_text(
        json.dumps(promo_status), encoding="utf-8"
    )

    archetypes = {
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "totals": {"primary_transcripts": 105, "total_transcripts": 585},
        "archetypes": [{"id": f"arch_{i}", "status": "provisional"} for i in range(8)],
    }
    (target / "analysis" / "speaker-archetypes.json").write_text(
        json.dumps(archetypes), encoding="utf-8"
    )

    # 3. Onboarding funnel HTML pages
    (target / "site" / "index.html").write_text(
        '<a href="./studio.html"></a><a href="./pilot-kit.html"></a><a href="./speaking-practice.html"></a>',
        encoding="utf-8",
    )
    (target / "site" / "studio.html").write_text(
        '<a href="./index.html"></a><a href="./pilot-kit.html"></a>',
        encoding="utf-8",
    )
    (target / "site" / "pilot-kit.html").write_text(
        '<a href="./index.html"></a><a href="./studio.html"></a>',
        encoding="utf-8",
    )

    # 4. Create 480 YouTube clean/*.txt files across 14 corpora
    yt_sample_rel: dict[str, str] = {}
    for corpus in CANONICAL_YOUTUBE_CORPORA:
        clean_dir = target / "raw-material" / "youtube" / "transcripts" / corpus / "clean"
        clean_dir.mkdir(parents=True, exist_ok=True)
        count = YOUTUBE_DISK_COUNTS[corpus]
        for i in range(count):
            fname = f"{corpus}-{i:03d}.txt"
            fpath = clean_dir / fname
            if i == 0:
                # Line-wrapped text to exercise whitespace-normalized matching
                fpath.write_text(
                    f"Opening context for {corpus}.\n"
                    f"Let me pause and frame the concrete\n"
                    f"question clearly for every listener in {corpus} right now.\n",
                    encoding="utf-8",
                )
                yt_sample_rel[corpus] = f"raw-material/youtube/transcripts/{corpus}/clean/{fname}"
            else:
                fpath.write_text(f"Transcript placeholder {i} for {corpus}.\n", encoding="utf-8")

    # 5. Create 105 portal turns/*.json (+ clean/*.txt for primary exact_literal) across 4 portals
    portal_txt_rel: dict[str, str] = {}
    portal_json_rel: dict[str, str] = {}
    for portal in CANONICAL_PORTAL_CORPORA:
        turns_dir = target / "raw-material" / "portals" / portal / "turns"
        clean_dir = target / "raw-material" / "portals" / portal / "clean"
        turns_dir.mkdir(parents=True, exist_ok=True)
        clean_dir.mkdir(parents=True, exist_ok=True)
        count = PORTAL_DISK_COUNTS[portal]
        for i in range(count):
            tpath = turns_dir / f"{portal}-{i:03d}.json"
            if i == 0:
                quote_json = f"Counsel, the statutory text in {portal} requires a clear boundary before we weigh policy."
                tpath.write_text(
                    json.dumps([{"turn_index": 0, "speaker": "Speaker", "text": quote_json}]),
                    encoding="utf-8",
                )
                portal_json_rel[portal] = f"raw-material/portals/{portal}/turns/{portal}-{i:03d}.json"

                quote_txt = f"We need to separate the direct factual record in {portal} from speculation before deciding."
                cpath = clean_dir / f"{portal}-{i:03d}.txt"
                cpath.write_text(f"Speaker: {quote_txt}\n", encoding="utf-8")
                portal_txt_rel[portal] = f"raw-material/portals/{portal}/clean/{portal}-{i:03d}.txt"
            else:
                tpath.write_text("[]", encoding="utf-8")

    # 6. Build 300 verbatim excerpts balanced across 18 corpora & 6 arenas
    excerpts = []
    idx_num = 1
    for corpus, arena, source_type, count in SYNTHETIC_EXCERPT_PLAN:
        for k in range(count):
            if source_type == "primary":
                # Mix portal clean/*.txt (exact_literal) and portal turns/*.json
                if k % 2 == 0:
                    source_file = portal_txt_rel[corpus]
                    quote = f"We need to separate the direct factual record in {corpus} from speculation before deciding."
                    vmode = "exact_literal"
                else:
                    source_file = portal_json_rel[corpus]
                    quote = f"Counsel, the statutory text in {corpus} requires a clear boundary before we weigh policy."
                    vmode = "exact_slice_ws_collapsed"
            else:
                source_file = yt_sample_rel[corpus]
                quote = f"Let me pause and frame the concrete question clearly for every listener in {corpus} right now."
                vmode = "exact_slice_ws_collapsed"

            excerpts.append(
                {
                    "id": f"ev-{idx_num:03d}",
                    "corpus": corpus,
                    "arena": arena,
                    "source_type": source_type,
                    "source_file": source_file,
                    "verification_mode": vmode,
                    "quote": quote,
                    "epistemic_status": "provisional",
                }
            )
            idx_num += 1

    evidence_index = {
        "schema_version": "1.0",
        "epistemic_status": "provisional",
        "promoted_jobs": 0,
        "total_jobs": 18,
        "claim_boundary": "Provisional synthetic benchmark fixture; 0/18 jobs promoted.",
        "excerpts": excerpts,
    }
    (target / "analysis" / "evidence-search-index.json").write_text(
        json.dumps(evidence_index), encoding="utf-8"
    )


class CrossRepoBenchmarkTests(unittest.TestCase):
    def setUp(self):
        shared = json.loads(
            (ROOT / "research" / "shared-lesson-cards.json").read_text(encoding="utf-8")
        )
        self.job_ids = [c["canonical_job"] for c in shared["cards"]]
        self.assertEqual(len(self.job_ids), 18)

    def test_synthetic_valid_benchmark_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertTrue(report["passed"], f"Unexpected benchmark errors: {report['errors']}")
            self.assertEqual(report["errors"], [])
            self.assertFalse(report["skipped_sibling"])
            self.assertEqual(report["metrics"]["verbatim_integrity_rate"], 1.0)
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 0)
            self.assertEqual(report["metrics"]["corpora_covered"], 18)
            self.assertEqual(report["metrics"]["arenas_covered"], 6)
            self.assertEqual(report["metrics"]["promoted_jobs"], 0)

            # Verify --write-report writes valid JSON & MD to TemporaryDirectory
            json_out = Path(tmp) / "out" / "benchmark.json"
            md_out = Path(tmp) / "out" / "benchmark.md"
            rc = benchmark_main(
                [
                    "--atlas-repo",
                    str(fake_atlas),
                    "--require-sibling",
                    "--write-report",
                    "--json-out",
                    str(json_out),
                    "--md-out",
                    str(md_out),
                ]
            )
            self.assertEqual(rc, 0)
            self.assertTrue(json_out.is_file())
            self.assertTrue(md_out.is_file())
            written = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertTrue(written["passed"])
            self.assertEqual(written["metrics"]["verbatim_integrity_rate"], 1.0)
            md_text = md_out.read_text(encoding="utf-8")
            self.assertIn("Cross-Repo Benchmark", md_text)
            self.assertIn("100.00%", md_text)

    def test_tampered_quote_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"][0]["quote"] = data["excerpts"][0]["quote"].replace(
                "direct factual record", "fabricated synthetic record"
            )
            tampered_id = data["excerpts"][0]["id"]
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 1)
            self.assertLess(report["metrics"]["verbatim_integrity_rate"], 1.0)
            self.assertTrue(any(tampered_id in err for err in report["errors"]))
            self.assertEqual(benchmark_main(["--atlas-repo", str(fake_atlas), "--require-sibling"]), 1)

    def test_missing_source_file_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"][5]["source_file"] = "raw-material/portals/oyez-scotus/clean/nonexistent.txt"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 1)
            self.assertTrue(any("does not exist on disk" in err for err in report["errors"]))

    def test_path_traversal_source_path_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"][2]["source_file"] = "../../etc/passwd"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["verbatim_failed_count"], 1)
            self.assertTrue(any("path traversal rejected" in err for err in report["errors"]))

    def test_below_300_excerpts_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["excerpts"] = data["excerpts"][:299]
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertEqual(report["metrics"]["total_excerpts"], 299)
            self.assertTrue(any(">= 300 excerpts" in err for err in report["errors"]))

    def test_missing_corpus_and_arena_imbalance_fails_closed(self):
        # Case A: Remove all excerpts for 1 corpus (17/18 corpora) while keeping >= 300 total
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            for ex in data["excerpts"]:
                if ex["corpus"] == "stand-up-studios-wave-3-starter":
                    ex["corpus"] = "ali-siddiq-wave-2"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report_missing = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report_missing["passed"])
            self.assertEqual(report_missing["metrics"]["corpora_covered"], 17)
            self.assertIn("stand-up-studios-wave-3-starter", report_missing["metrics"]["missing_corpora"])

        # Case B: Arena dominance (>50% share in a single arena)
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            dominant_sample = dict(data["excerpts"][0])
            # Append 200 extra courtroom_cross_exam excerpts -> 250/500 = 50%, add 210 -> 260/510 = 50.98%
            for k in range(210):
                clone = dict(dominant_sample)
                clone["id"] = f"ev-extra-{k:03d}"
                data["excerpts"].append(clone)
            index_path.write_text(json.dumps(data), encoding="utf-8")

            report_dom = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report_dom["passed"])
            self.assertGreater(report_dom["metrics"]["max_arena_share_observed"], 0.50)
            self.assertTrue(any("exceeds max_arena_share" in err for err in report_dom["errors"]))

    def test_premature_promotion_and_epistemic_drift_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_atlas = Path(tmp) / "atlas"
            _build_valid_benchmark_atlas(fake_atlas, self.job_ids)

            index_path = fake_atlas / "analysis" / "evidence-search-index.json"
            data = json.loads(index_path.read_text(encoding="utf-8"))
            data["promoted_jobs"] = 1
            data["excerpts"][0]["epistemic_status"] = "validated"
            index_path.write_text(json.dumps(data), encoding="utf-8")

            promo_path = fake_atlas / "analysis" / "promotion-status.json"
            promo = json.loads(promo_path.read_text(encoding="utf-8"))
            promo["summary"]["promoted_jobs"] = 1
            promo_path.write_text(json.dumps(promo), encoding="utf-8")

            report = run_benchmark(ROOT, fake_atlas, require_sibling=True)
            self.assertFalse(report["passed"])
            self.assertFalse(report["gates"]["epistemic_guardrail"]["passed"])
            self.assertTrue(any("promoted_jobs == 0" in err for err in report["errors"]))
            self.assertTrue(any("non-provisional excerpts" in err for err in report["errors"]))

    def test_solo_ci_skip_and_require_sibling_flag(self):
        missing_path = ROOT / "__nonexistent_sibling_atlas_repo__"
        report_skip = run_benchmark(ROOT, missing_path, require_sibling=False)
        self.assertTrue(report_skip["passed"])
        self.assertTrue(report_skip["skipped_sibling"])

        report_req = run_benchmark(ROOT, missing_path, require_sibling=True)
        self.assertFalse(report_req["passed"])
        self.assertTrue(report_req["skipped_sibling"])

        # CLI subprocess checks
        env = os.environ.copy()
        env["SPEAKING_ATLAS_REPO"] = str(missing_path)
        proc_skip = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "run_cross_repo_benchmark.py")],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_skip.returncode, 0, proc_skip.stderr or proc_skip.stdout)
        self.assertIn("skipped", proc_skip.stdout.lower())

        proc_req = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts" / "run_cross_repo_benchmark.py"),
                "--require-sibling",
            ],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_req.returncode, 1)

    def test_live_cross_repo_benchmark_passes(self):
        atlas_root = default_atlas_repo(ROOT)
        index_path = atlas_root / "analysis" / "evidence-search-index.json"
        if not atlas_root.is_dir() or not index_path.is_file():
            self.skipTest(f"Sibling Repo 1 evidence index not present at {index_path}")

        report = run_benchmark(ROOT, atlas_root, require_sibling=True)
        self.assertEqual(report["errors"], [], f"Live benchmark errors: {report['errors']}")
        self.assertTrue(report["passed"])
        self.assertEqual(report["metrics"]["verbatim_integrity_rate"], 1.0)
        self.assertEqual(report["metrics"]["corpora_covered"], 18)
        self.assertEqual(report["metrics"]["arenas_covered"], len(CANONICAL_ARENAS))
        self.assertEqual(report["metrics"]["promoted_jobs"], 0)


if __name__ == "__main__":
    unittest.main()
