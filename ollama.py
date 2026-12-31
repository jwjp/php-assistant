"""Minimal client for a local Ollama server."""

import json
import urllib.request

URL = "http://127.0.0.1:11434/api/"


def post(path: str, body: dict) -> dict:
    request = urllib.request.Request(
        URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.load(response)
