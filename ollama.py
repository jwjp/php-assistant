"""Minimal client for a local Ollama server."""

import json
import urllib.error
import urllib.request

URL = "http://127.0.0.1:11434/api/"


class OllamaError(Exception):
    pass


def _open(path: str, body: dict):
    request = urllib.request.Request(
        URL + path, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    try:
        return urllib.request.urlopen(request, timeout=600)
    except urllib.error.HTTPError as error:
        try:
            message = json.load(error)["error"]
        except (ValueError, KeyError):
            message = str(error)
        raise OllamaError(message) from error
    except urllib.error.URLError as error:
        raise OllamaError("Ollama is not running. Start it and try again.") from error


def post(path: str, body: dict) -> dict:
    with _open(path, body) as response:
        return json.load(response)


def stream(path: str, body: dict):
    with _open(path, body) as response:
        for line in response:
            part = json.loads(line)
            if "error" in part:
                raise OllamaError(part["error"])
            yield part
