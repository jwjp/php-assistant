"""Answer PHP framework questions from the official documentation.

    python assistant.py "How do I group routes?"
    python assistant.py --framework laravel --explain "How do queues work?"
"""

import argparse
import re
import sys

import ollama
from search import Index

MODEL = "gemma4:e2b-it-qat"
TOP = 6
FRAMEWORKS = {"ci4": "CodeIgniter 4.7", "laravel": "Laravel 13"}
SYSTEM = (
    "You are an expert in {name}. Answer only for {name}, never for another "
    "framework or version. {style} Reply in the language of the question."
)
SHORT = (
    "Reply with only the final answer: the name, the command or the shortest code "
    "that does it. No explanations or alternatives."
)
EXPLAIN = (
    "Give a complete, working answer: the code with file paths, then a short "
    "explanation. Use only classes, methods and commands from the documentation. "
    "If the documentation does not answer the question, say so."
)
DOCS = "Use this documentation. Ignore parts that do not fit the question.\n\n{docs}\n\n"
TRANSLATE = (
    "Translate this question about a PHP framework into one short English sentence "
    "for a documentation search. Keep code and names as they are. "
    "Reply with the sentence only.\n\n{question}"
)
FOLLOW_UP = (
    "A user asked about a PHP framework and then asked a follow-up question. Write "
    "the follow-up as one short, complete English sentence for a documentation "
    "search. Keep code and names as they are. Reply with the sentence only.\n\n"
    "First question: {previous}\nFollow-up: {question}"
)
SORT = (
    "Sort a message sent to an assistant for {name} developers.\n\n"
    "TECH: it mentions anything about programming, web development, databases or "
    "servers, even a single term.\n"
    "OTHER: greetings, thanks, random letters, everyday subjects, or no subject at "
    "all.\n\nMessage: {question}\n\nReply with only TECH or OTHER."
)
# After a question, "why?" or "show me the code" is clear as well.
SORT_FOLLOW_UP = (
    "Sort a message sent to an assistant for {name} developers.\n\n"
    "MORE: a question, a request, a complaint, or a technical term, even if it is "
    "short or vague.\n"
    "OTHER: greetings, thanks, random letters, everyday subjects.\n\n"
    "Message: {question}\n\nReply with only MORE or OTHER."
)
# Words that name no subject. The model takes "full code" for a technical question.
VAGUE = re.compile(
    r"(전체|코드|설명|예시|예제|방법|이거|이게|그거|왜|안|돼요?|되나요|해|줘|주세요|알려|보여|써|도와|자세히|좀"
    r"|와|과|를|을|도|the|full|code|example|explain|explanation|show|me|help|this|why|and|please"
    r"|[\s.,!?~])+",
    re.I,
)
UNCLEAR = (
    "What would you like to know about {name}? For example: How do I validate a form?",
    "{name}에 대해 무엇이 궁금한지 조금 더 자세히 적어 주세요. 예: 폼을 검증하는 방법은?",
)
# The name is on every page, so it only pulls in introductions.
NAMES = {
    "ci4": r"(?i)\bcode\s?igniter\s*4?(\.\d+)?(의|에서|를|을)?|\bCI4(의|에서|를|을)?",
    "laravel": r"(?i)\blaravel(\s*\d+)?(의|에서|를|을)?",
}
PAGES = {
    "ci4": "https://codeigniter.com/user_guide/{page}.html",
    "laravel": "https://laravel.com/docs/13.x/{page}",
}


def request(model: str, messages: list[dict], length: int, stream: bool = False) -> dict:
    return {
        "model": model,
        "stream": stream,
        "think": False,
        "options": {"temperature": 0, "seed": 1, "num_ctx": 8192, "num_predict": length},
        "messages": messages,
    }


def unclear(model: str, framework: str, question: str, follow_up: bool = False) -> str:
    """What to reply when there is nothing to look up, or an empty string.

    Given documentation, a small model answers from it whatever the message says,
    so this is decided before the search.
    """
    name = FRAMEWORKS[framework]
    if follow_up or not VAGUE.fullmatch(question):
        prompt = SORT_FOLLOW_UP if follow_up else SORT
        message = {"role": "user", "content": prompt.format(name=name, question=question)}
        reply = ollama.post("chat", request(model, [message], 4))["message"]["content"]
        if not reply.strip().upper().startswith("OTHER"):
            return ""
    return UNCLEAR[bool(re.search("[ㄱ-ㅎ가-힣]", question))].format(name=name)


def find(
    index: Index, model: str, framework: str, question: str, top: int = TOP, previous: str = ""
) -> list[dict]:
    """Search in English, because the documentation is English."""
    query = re.sub(NAMES[framework], "", question).strip()
    english = query
    if previous or not query.isascii():
        prompt = FOLLOW_UP if previous else TRANSLATE
        message = {"role": "user", "content": prompt.format(question=query, previous=previous)}
        reply = ollama.post("chat", request(model, [message], 80))["message"]["content"]
        english = re.sub(NAMES[framework], "", reply).strip() or query
    return index.search(f"{query} {english}", english, top)


def prepare(
    model: str,
    framework: str,
    question: str,
    docs: list[dict],
    explain: bool = False,
    history: list[dict] = (),
    stream: bool = False,
) -> dict:
    prompt = question
    if docs:
        pages = "\n\n---\n\n".join(f"{d['heading']}\n\n{d['text']}" for d in docs)
        prompt = DOCS.format(docs=pages) + question
    style = EXPLAIN if explain else SHORT
    messages = [
        {"role": "system", "content": SYSTEM.format(name=FRAMEWORKS[framework], style=style)},
        *history,
        {"role": "user", "content": prompt},
    ]
    return request(model, messages, 1800 if explain else 400, stream)


def sources(framework: str, docs: list[dict]) -> list[dict]:
    """The pages behind the chunks, without duplicates."""
    found = {}
    for doc in docs:
        page = doc["source"].removesuffix(".md")
        title = doc["heading"].split(" > ")[0]
        found.setdefault(page, {"title": title, "url": PAGES[framework].format(page=page)})
    return list(found.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question")
    parser.add_argument("--framework", choices=FRAMEWORKS, default="ci4")
    parser.add_argument("--explain", action="store_true", help="full code and explanation")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        if reply := unclear(args.model, args.framework, args.question):
            return print(reply)
        docs = find(Index(args.framework), args.model, args.framework, args.question)
        body = prepare(
            args.model, args.framework, args.question, docs, args.explain, stream=True
        )
        for part in ollama.stream("chat", body):
            print(part["message"]["content"], end="", flush=True)
    except (ollama.OllamaError, FileNotFoundError) as error:
        sys.exit(f"Error: {error}")
    print("\n\nSources:")
    for source in sources(args.framework, docs):
        print(f"- {source['title']}: {source['url']}")


if __name__ == "__main__":
    main()
