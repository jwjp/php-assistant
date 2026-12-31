import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from search import MAX_CHARS, clean, split, words  # noqa: E402


class SearchTest(unittest.TestCase):
    def test_words_splits_identifiers(self):
        self.assertEqual(words("getPost 함수"), ["getpost", "get", "post"])
        self.assertEqual(words("PHP 8.2"), ["php", "8.2"])

    def test_clean_keeps_link_text(self):
        self.assertEqual(clean("see [the page](a.md#b)."), "see the page.")

    def test_code_block_is_not_split(self):
        code = "```php\n# not a heading\n\n" + "$a = 1;\n" * 300 + "```"
        chunks = split(f"# Title\n\n{'text ' * 200}\n\n{code}\n\n## Next\n\nend")
        self.assertEqual(sum("# not a heading" in c["text"] for c in chunks), 1)
        self.assertTrue(any(c["text"].count("```") == 2 for c in chunks))

    def test_chunk_keeps_heading_path(self):
        filler = "\n\n".join(["word " * 100] * 5)
        chunks = split(f"# Page\n\n{filler}\n\n## Part\n\n{filler}")
        self.assertEqual(chunks[-1]["heading"], "Page > Part")
        self.assertTrue(all(len(c["text"]) < MAX_CHARS + 600 for c in chunks))

    def test_nothing_is_lost(self):
        text = "# A\n\none\n\n## B\n\ntwo\n\n### C\n\nthree\n\n## D"
        joined = " ".join(c["text"] for c in split(text))
        for word in ("one", "two", "three"):
            self.assertIn(word, joined)


if __name__ == "__main__":
    unittest.main()
