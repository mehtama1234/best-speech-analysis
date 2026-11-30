import json
import unittest
from pathlib import Path

from scripts.build_full_corpus_media_recovery_queue import main


ROOT = Path(__file__).resolve().parents[1]


class FullCorpusMediaRecoveryQueueTests(unittest.TestCase):
    def test_queue_routes_every_non_raw_fixed_corpus_video(self):
        tracked = [
            ROOT / "research/full-corpus-media-recovery-queue.json",
            ROOT / "writeups/full-corpus-media-recovery-queue.md",
        ]
        backups = {p: p.read_bytes() for p in tracked if p.exists()}
        try:
            main()
            report = json.loads((ROOT / "research/full-corpus-media-recovery-queue.json").read_text())
            coverage = json.loads((ROOT / "research/full-corpus-media-coverage.json").read_text())
            non_raw_count = sum(
                count
                for state, count in coverage["counts"].items()
                if state != "raw_audio_video_present"
            )
            self.assertEqual(report["item_count"], non_raw_count)
            self.assertEqual(sum(report["counts"]["by_priority"].values()), report["item_count"])
            self.assertIn("does not prove", report["claim_boundary"])
        finally:
            for p, data in backups.items():
                p.write_bytes(data)


if __name__ == "__main__":
    unittest.main()
