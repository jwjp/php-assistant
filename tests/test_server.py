import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

import ollama  # noqa: E402
import server  # noqa: E402

QUESTION = {"question": "라우트?", "framework": "ci4"}


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, path="/ask", body=None, headers=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.url + path, data, headers or {})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def test_page(self):
        status, body = self.call("/")
        self.assertEqual(status, 200)
        self.assertIn("php-assistant", body)

    def test_only_the_page_is_served(self):
        self.assertEqual(self.call("/server.py")[0], 404)
        self.assertEqual(self.call("/../server.py")[0], 404)

    def test_other_websites_are_refused(self):
        self.assertEqual(self.call("/", headers={"Host": "evil.example"})[0], 403)
        for headers in ({"Origin": "https://evil.example"}, {"Host": "evil.example"}):
            self.assertEqual(self.call(body=QUESTION, headers=headers)[0], 403)

    def test_invalid_requests(self):
        for body in (
            [],
            {},
            {**QUESTION, "question": " "},
            {**QUESTION, "question": "a" * 2001},
            {**QUESTION, "framework": "rails"},
            {**QUESTION, "framework": []},
            {**QUESTION, "history": [1]},
        ):
            self.assertEqual(self.call(body=body)[0], 400, body)

    def test_answer_is_streamed_with_history(self):
        docs = [{"source": "a/b.md", "heading": "Page > Part", "text": "text"}] * 2
        parts = [{"message": {"content": text}} for text in ("가", "", "나")]
        body = {**QUESTION, "history": [{"question": "first", "answer": "one"}]}
        with (
            patch.object(server, "load_index"),
            patch.object(server, "unclear", return_value="") as unclear,
            patch.object(server, "find", return_value=docs) as find,
            patch.object(ollama, "stream", return_value=iter(parts)) as stream,
        ):
            status, text = self.call(body=body)
        lines = [json.loads(line) for line in text.splitlines()]
        url = "https://codeigniter.com/user_guide/a/b.html"
        self.assertEqual(status, 200)
        self.assertEqual(lines[0], {"sources": [{"title": "Page", "url": url}]})
        self.assertEqual(lines[1:], [{"text": "가"}, {"text": "나"}, {"done": True}])
        self.assertEqual(find.call_args.kwargs["previous"], "first")
        roles = [m["role"] for m in stream.call_args.args[1]["messages"]]
        self.assertTrue(unclear.call_args.kwargs["follow_up"])
        self.assertEqual(roles, ["system", "user", "assistant", "user"])

    def test_unclear_message_is_asked_back(self):
        with patch.object(server, "find") as find, patch.object(ollama, "post") as post:
            _, text = self.call(body={**QUESTION, "question": "전체 코드와 설명"})
            post.assert_not_called()
            post.return_value = {"message": {"content": "OTHER"}}
            _, english = self.call(body={**QUESTION, "question": "good morning"})
        find.assert_not_called()
        self.assertIn("궁금한지", text)
        self.assertIn("What would you like", english)
        self.assertTrue(json.loads(text.splitlines()[0])["unclear"])

    def test_model_error_reaches_the_user(self):
        with patch.object(server, "unclear", side_effect=ollama.OllamaError("off")):
            _, text = self.call(body=QUESTION)
        self.assertEqual(json.loads(text), {"error": "off"})


if __name__ == "__main__":
    unittest.main()
