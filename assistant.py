"""Answer PHP framework questions from the official documentation.

    python assistant.py "라우트 그룹은 어떻게 만들어?"
"""

import argparse
import re

import ollama
from search import Index

MODEL = "gemma4:e2b-it-qat"
TOP = 6
FRAMEWORKS = {"ci4": "CodeIgniter 4.7", "laravel": "Laravel 13"}
SYSTEM = (
    "You are an expert in {name}. Answer only for {name}, never for another "
    "framework or version. Reply in Korean with only the final answer: the name, "
    "the command or the shortest code that does it. No explanations or alternatives."
)
DOCS = "Use this documentation. Ignore parts that do not fit the question.\n\n{docs}\n\n"
TRANSLATE = (
    "Translate this question about a PHP framework into one short English sentence "
    "for a documentation search. Keep code and names as they are. "
    "Reply with the sentence only.\n\n{question}"
)
# The name is on every page, so it only pulls in introductions.
NAMES = {
    "ci4": r"(?i)\bcode\s?igniter\s*4?(\.\d+)?(의|에서|를|을)?|\bCI4(의|에서|를|을)?",
    "laravel": r"(?i)\blaravel(\s*\d+)?(의|에서|를|을)?",
}


def chat(model: str, messages: list[dict], length: int) -> dict:
    options = {"temperature": 0, "seed": 1, "num_ctx": 8192, "num_predict": length}
    body = {"model": model, "stream": False, "think": False}
    return ollama.post("chat", {**body, "options": options, "messages": messages})


def find(index: Index, model: str, framework: str, question: str, top: int) -> list[dict]:
    """Search in English, because the documentation is English."""
    query = re.sub(NAMES[framework], "", question).strip()
    message = {"role": "user", "content": TRANSLATE.format(question=query)}
    reply = chat(model, [message], 80)["message"]["content"]
    english = re.sub(NAMES[framework], "", reply).strip()
    return index.search(f"{query} {english}", english or query, top)


def answer(model: str, framework: str, question: str, docs: list[dict]) -> dict:
    prompt = question
    if docs:
        pages = "\n\n---\n\n".join(f"{d['heading']}\n\n{d['text']}" for d in docs)
        prompt = DOCS.format(docs=pages) + question
    system = SYSTEM.format(name=FRAMEWORKS[framework])
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": prompt},
    ]
    return chat(model, messages, 400)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--framework", choices=FRAMEWORKS, default="ci4")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    index = Index(args.framework)
    docs = find(index, args.model, args.framework, args.question, TOP)
    reply = answer(args.model, args.framework, args.question, docs)
    print(reply["message"]["content"], "\n\n찾아본 문서:")
    for page in dict.fromkeys(f"{d['source']} | {d['heading']}" for d in docs):
        print("-", page)


if __name__ == "__main__":
    main()
