"""Chat in the browser: python server.py, then open http://127.0.0.1:8080"""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import ollama
from assistant import FRAMEWORKS, MODEL, find, prepare, sources, unclear
from search import Index

PAGE = Path(__file__).parent / "web" / "index.html"
MAX_BODY = 100_000
MAX_QUESTION = 2000

indexes: dict[str, Index] = {}
# The model answers one question at a time; more would only slow each other down.
busy = threading.Lock()


def load_index(framework: str) -> Index:
    if framework not in indexes:
        indexes[framework] = Index(framework)
    return indexes[framework]


def parse(body: bytes) -> dict:
    """Check a request. Raises ValueError with a message for the user."""
    try:
        data = json.loads(body)
        question = data["question"].strip()
        framework = data["framework"]
        history = [
            {"role": role, "content": str(turn[key])[:MAX_QUESTION]}
            for turn in data.get("history", [])[-2:]
            for role, key in (("user", "question"), ("assistant", "answer"))
        ]
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError("Invalid request") from error
    if not question or len(question) > MAX_QUESTION:
        raise ValueError(f"A question needs 1 to {MAX_QUESTION} characters")
    if not isinstance(framework, str) or framework not in FRAMEWORKS:
        raise ValueError("Unknown framework")
    return {
        "question": question,
        "framework": framework,
        "explain": data.get("explain") is True,
        "history": history,
    }


def reply(model: str, ask: dict):
    """Yield the sources, then the answer piece by piece."""
    history = ask["history"]
    framework, question = ask["framework"], ask["question"]
    previous = history[-2]["content"] if history else ""
    if text := unclear(model, framework, question, follow_up=bool(history)):
        yield {"text": text, "unclear": True}
        yield {"done": True}
        return
    docs = find(load_index(framework), model, framework, question, previous=previous)
    yield {"sources": sources(framework, docs)}
    body = prepare(model, framework, question, docs, ask["explain"], history, stream=True)
    for part in ollama.stream("chat", body):
        if text := part["message"]["content"]:
            yield {"text": text}
    yield {"done": True}


class Handler(BaseHTTPRequestHandler):
    model = MODEL

    def is_local(self) -> bool:
        """Refuse other websites, including names that were rebound to this PC."""
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (
            origin is None or origin.removeprefix("http://") in hosts
        )

    def send(self, status: int, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; "
            "frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def fail(self, status: int, message: str) -> None:
        self.send(status, "application/json", json.dumps({"error": message}).encode())

    def do_GET(self) -> None:
        if not self.is_local():
            self.fail(403, "Forbidden")
        elif self.path == "/":
            self.send(200, "text/html; charset=utf-8", PAGE.read_bytes())
        else:
            self.fail(404, "Not found")

    def do_POST(self) -> None:
        if not self.is_local():
            return self.fail(403, "Forbidden")
        if self.path != "/ask":
            return self.fail(404, "Not found")
        length = self.headers.get("Content-Length", "")
        if not length.isdigit() or int(length) > MAX_BODY:
            return self.fail(413, "Request too large")
        try:
            ask = parse(self.rfile.read(int(length)))
        except ValueError as error:
            return self.fail(400, str(error))

        # One JSON object per line, until the connection closes.
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            with busy:
                for part in reply(self.model, ask):
                    self.write(part)
        except (ollama.OllamaError, FileNotFoundError) as error:
            self.write({"error": str(error)})
        except ConnectionError:
            pass  # The browser stopped listening.

    def write(self, part: dict) -> None:
        self.wfile.write(json.dumps(part, ensure_ascii=False).encode() + b"\n")
        self.wfile.flush()

    def log_message(self, *args) -> None:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    Handler.model = args.model
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    print(f"Open http://127.0.0.1:{args.port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
