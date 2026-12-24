import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from phone_fit import MARK, fit  # noqa: E402


class PhoneFitTests(unittest.TestCase):
    def test_adds_block_and_viewport_once(self):
        page = "<!doctype html><meta charset='utf-8'><title>t</title><style>body{margin:0}</style><p>x</p>"
        once = fit(page)
        self.assertIn(MARK, once)
        self.assertIn('name="viewport"', once)
        self.assertEqual(fit(once), once)
        self.assertLess(once.index(MARK), once.index("</style>"))

    def test_keeps_existing_viewport(self):
        page = '<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style></style>'
        self.assertEqual(fit(page).count("viewport"), 1)

    def test_built_tool_pages_carry_the_block(self):
        for name in ("external-review-gate-index", "communication-job-cross-comparison", "corpus-learner-card-inventory"):
            self.assertIn(MARK, (ROOT / "writeups" / f"{name}.html").read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
