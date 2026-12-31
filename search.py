"""Search the documentation by meaning (embeddings) and by word (BM25).

    python search.py ci4    # build the index
"""

import hashlib
import json
import math
import re
import sys
from array import array
from collections import Counter
from pathlib import Path

import ollama

DATA = Path(__file__).parent / "data"
EMBED_MODEL = "bge-m3"
VECTOR_SIZE = 1024
# Embedding is slow on a CPU, so only the start of a chunk is embedded.
# The word search covers the full text.
EMBED_CHARS = 600
MIN_CHARS, MAX_CHARS = 600, 1500
# Old versions and release notes contradict the current documentation.
SKIP = re.compile(
    r"^(changelogs/|installation/upgrad|license|.*(^|/)index\.md$"
    r"|releases\.md|upgrade\.md|documentation\.md|contributions\.md|readme\.md)",
    re.I,
)


def clean(text: str) -> str:
    # Anchors and tables of contents.
    text = re.sub(r"^<a name=.*</a>\n|^ *- \[.*\]\(#.*\)\n", "", text, flags=re.M)
    text = re.sub(r"(?<!!)\[([^\]\n]+)\]\([^)\s]+\)", r"\1", text)
    return re.sub(r"^(\s*)<\?php\n\n?", r"\1", text, flags=re.M)


def blocks(text: str):
    """Yield headings, paragraphs and whole code blocks."""
    current, fence = [], None
    for line in text.splitlines():
        mark = re.match(r"\s*(`{3,}|~{3,})", line)
        if mark and fence is None:
            fence = mark[1]
        elif mark and mark[1].startswith(fence):
            fence = None
        elif fence is None and (not line.strip() or re.match(r"#{1,6} ", line)):
            if current:
                yield "\n".join(current)
            current = []
            if line.strip():
                yield line
            continue
        current.append(line)
    if current:
        yield "\n".join(current)


def split(text: str) -> list[dict]:
    """Pack blocks into chunks, starting new ones at headings when possible."""
    chunks, path, body, start = [], [], [], []

    def flush():
        # Headings at the end belong to the next chunk.
        rest = []
        while body and re.match(r"#{1,6} ", body[-1]):
            rest.insert(0, body.pop())
        if body:
            chunks.append({"heading": " > ".join(start), "text": "\n\n".join(body)})
        body[:] = rest

    for block in blocks(clean(text)):
        size = sum(map(len, body))
        heading = re.match(r"(#{1,6}) (.*)", block)
        if heading:
            if size >= MIN_CHARS:
                flush()
            path = path[: len(heading[1]) - 1] + [heading[2].strip("` ")]
        elif size and size + len(block) > MAX_CHARS:
            flush()
        if all(re.match(r"#{1,6} ", b) for b in body):
            start = path
        body.append(block)
    flush()
    return chunks


def words(text: str) -> list[str]:
    """Identifiers, whole and split: getPost -> getpost, get, post."""
    found = []
    for word in re.findall(r"[A-Za-z][A-Za-z0-9_]*|\d+(?:\.\d+)+", text):
        parts = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", word)
        found.append(word.lower())
        if len(parts) > 1 and word[0].isalpha():
            found += [part.lower() for part in parts]
    return found


def embed(texts: list[str]) -> list[array]:
    reply = ollama.post("embed", {"model": EMBED_MODEL, "input": texts})
    return [array("f", vector) for vector in reply["embeddings"]]


def paths(name: str) -> tuple[Path, Path]:
    return DATA / "index" / f"{name}.json", DATA / "index" / f"{name}.f32"


def build(name: str) -> None:
    chunks = []
    for page in sorted((DATA / name).rglob("*.md")):
        source = page.relative_to(DATA / name).as_posix()
        if SKIP.match(source):
            continue
        for chunk in split(page.read_text(encoding="utf-8")):
            chunks.append({"source": source, **chunk})

    inputs = [f"{c['heading']}\n{c['text'][:EMBED_CHARS]}" for c in chunks]
    keys = [hashlib.sha256(text.encode()).hexdigest() for text in inputs]
    # One file per vector, so an interrupted build continues where it stopped.
    cache = DATA / "index" / "vectors"
    cache.mkdir(parents=True, exist_ok=True)
    missing = [i for i, key in enumerate(keys) if not (cache / key).exists()]
    print(f"{len(chunks)} chunks, {len(missing)} to embed", flush=True)
    for at in range(0, len(missing), 16):
        batch = missing[at : at + 16]
        for i, vector in zip(batch, embed([inputs[i] for i in batch])):
            (cache / keys[i]).write_bytes(vector.tobytes())
        print(f"{at + len(batch)}/{len(missing)}", flush=True)

    index, vectors = paths(name)
    vectors.write_bytes(b"".join((cache / key).read_bytes() for key in keys))
    index.write_text(json.dumps(chunks, ensure_ascii=False), encoding="utf-8")


class Index:
    def __init__(self, name: str):
        index, vectors = paths(name)
        if not index.exists():
            raise FileNotFoundError(f"No search index. Run: python search.py {name}")
        self.chunks = json.loads(index.read_text(encoding="utf-8"))
        flat = array("f", vectors.read_bytes())
        self.vectors = [
            flat[i : i + VECTOR_SIZE] for i in range(0, len(flat), VECTOR_SIZE)
        ]
        self.counts = [Counter(words(f"{c['heading']}\n{c['text']}")) for c in self.chunks]
        self.lengths = [sum(count.values()) for count in self.counts]
        self.average = sum(self.lengths) / len(self.lengths)
        self.seen_in = Counter(word for count in self.counts for word in count)

    def by_word(self, query: str) -> list[float]:
        total = len(self.chunks)
        scores = [0.0] * total
        for word in set(words(query)):
            seen = self.seen_in[word]
            weight = math.log(1 + (total - seen + 0.5) / (seen + 0.5))
            for i, count in enumerate(self.counts):
                if n := count[word]:
                    norm = 0.25 + 0.75 * self.lengths[i] / self.average
                    scores[i] += weight * n * 2.2 / (n + 1.2 * norm)
        return scores

    def by_meaning(self, query: str) -> list[float]:
        vector = embed([query])[0]
        return [math.sumprod(vector, other) for other in self.vectors]

    def search(self, query: str, meaning: str, top: int) -> list[dict]:
        rankings = [self.by_word(query), self.by_meaning(meaning)]
        fused = Counter()
        for scores in rankings:
            best = sorted(range(len(scores)), key=lambda i: -scores[i])[:50]
            for rank, i in enumerate(best):
                if scores[i] > 0:
                    fused[i] += 1 / (60 + rank)
        return [self.chunks[i] for i, _ in fused.most_common(top)]


if __name__ == "__main__":
    build(sys.argv[1])
