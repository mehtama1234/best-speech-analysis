import unittest

from scripts.check_plain_words import facts, long_sentences, prose


class CheckPlainWordsTests(unittest.TestCase):
    def test_prose_skips_code_scripts_and_menus(self):
        page = ('<nav><a>Home 1</a></nav><main><p>We read 395 transcripts.</p><pre>x = 7</pre>'
                '<script>var n = 9;</script><li>Seven <code>8</code> chapters.</li></main>')
        self.assertEqual(prose(page), "We read 395 transcripts.\nSeven chapters.")

    def test_facts_count_digits_and_number_words(self):
        got = facts("480 videos, 1,000 tokens, 13.6% and seven chapters.")
        self.assertEqual(set(got), {"480", "1000", "13.6%", "(word) seven"})

    def test_long_sentences_are_over_26_words(self):
        short = " ".join(["word"] * 26) + "."
        long_ = " ".join(["word"] * 27) + "."
        self.assertEqual(long_sentences(short), [])
        self.assertEqual(long_sentences(short + " " + long_.capitalize()), [long_.capitalize()])


if __name__ == "__main__":
    unittest.main()
