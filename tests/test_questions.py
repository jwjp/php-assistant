"""Check the questions themselves: python -m unittest discover tests"""

import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from eval.grading import SETS, framework_of, is_correct, is_foreign, load, syntax_error  # noqa: E402


class QuestionTest(unittest.TestCase):
    def each(self):
        for name in SETS:
            for question in load(name):
                if "reference" in question:
                    yield framework_of(name), question

    def test_reference_is_correct_and_empty_answer_is_not(self):
        for framework, question in self.each():
            self.assertTrue(is_correct(framework, question, question["reference"]), question["id"])
            self.assertFalse(is_foreign(framework, question["reference"]), question["id"])
            self.assertFalse(is_correct(framework, question, ""), question["id"])

    def test_question_does_not_give_the_answer_away(self):
        for framework, question in self.each():
            self.assertFalse(is_correct(framework, question, question["question"]), question["id"])

    def test_answers_that_were_once_misgraded(self):
        cases = [
            ("ci4", "php-version", "PHP 8.1 이상, 추천은 8.2", False),
            ("ci4", "route-list", "php spark routes:list", False),
            ("ci4", "upload-store", "$img->move($upload);", False),
            ("ci4", "escape-output", "<?= htmlspecialchars($title) ?>", True),
            ("ci4", "session-redis", "CodeIgniter\\Handlers\\RedisHandler", False),
            ("ci4", "session-redis", "`RedisHandler::class`", True),
            ("laravel", "chunk", "Flight::table('f')->chunk(200, $f);", False),
        ]
        for framework, name, answer, expected in cases:
            question = next(q for q in load(framework) if q["id"] == name)
            self.assertEqual(is_correct(framework, question, answer), expected, name)

    @unittest.skipUnless(shutil.which("php"), "needs PHP")
    def test_syntax_error(self):
        self.assertEqual(syntax_error("```php\n$a = 1;\n```"), "")
        self.assertEqual(syntax_error("```php\n<?= $a ?>\n```"), "")
        method = "```php\n// Model\nprotected $a = 1;\n```"
        self.assertEqual(syntax_error(method), "")
        self.assertIn("syntax error", syntax_error("ok\n```php\n$a = ;\n```"))

    def test_ids_are_unique(self):
        for name in SETS:
            ids = [question["id"] for question in load(name)]
            self.assertEqual(len(ids), len(set(ids)))

    def test_evidence_is_in_the_documentation(self):
        if not (ROOT / "data" / "laravel").exists():
            self.skipTest("run fetch_docs.py first")
        for framework, question in self.each():
            if "evidence" not in question:
                continue
            page = ROOT / "data" / framework / question["source"]
            self.assertIn(question["evidence"], page.read_text(encoding="utf-8"), question["id"])


if __name__ == "__main__":
    unittest.main()
