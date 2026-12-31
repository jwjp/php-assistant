"""Ask a local Ollama model every question and grade the answers.

    python -m eval.evaluate qwen3.5:4b [another-model ...]
"""

import argparse
import json
import urllib.request
from pathlib import Path

from eval.grading import FRAMEWORKS, is_correct, is_foreign, load

URL = "http://127.0.0.1:11434/api/chat"
ANSWERS = Path(__file__).parent / "answers"
SYSTEM = (
    "You are an expert in {name}. Answer only for {name}, never for another "
    "framework or version. Reply in Korean with only the final answer: the name, "
    "the command or the shortest code that does it. No explanations or alternatives."
)


def ask(model: str, framework: str, question: str) -> dict:
    body = {
        "model": model,
        "stream": False,
        "think": False,
        "options": {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": 400},
        "messages": [
            {"role": "system", "content": SYSTEM.format(name=FRAMEWORKS[framework])},
            {"role": "user", "content": question},
        ],
    }
    request = urllib.request.Request(
        URL, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.load(response)


def run(model: str, framework: str, limit: int | None) -> str:
    rows = []
    tokens = generating = waiting = 0
    for question in load(framework)[:limit]:
        reply = ask(model, framework, question["question"])
        answer = reply["message"]["content"]
        rows.append(
            {
                "id": question["id"],
                "correct": is_correct(framework, question, answer),
                "foreign": is_foreign(framework, answer),
                "cut_off": reply.get("done_reason") == "length",
                "answer": answer,
            }
        )
        tokens += reply["eval_count"]
        generating += reply["eval_duration"] / 1e9
        waiting += (reply["total_duration"] - reply.get("load_duration", 0)) / 1e9
        print("O" if rows[-1]["correct"] else "x", end="", flush=True)
    print()

    ANSWERS.mkdir(exist_ok=True)
    path = ANSWERS / f"{model.replace(':', '_').replace('/', '_')}-{framework}.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    correct = sum(r["correct"] for r in rows)
    foreign = sum(r["foreign"] for r in rows)
    cut_off = sum(r["cut_off"] for r in rows)
    return (
        f"| {model} | {framework} | {correct}/{len(rows)} | {foreign} | {cut_off} "
        f"| {tokens / generating:.1f} | {waiting / len(rows):.1f} |"
    )


def regrade() -> None:
    """Grade the saved answers again after a change to the rules."""
    for path in sorted(ANSWERS.glob("*.json")):
        framework = path.stem.rsplit("-", 1)[1]
        questions = {q["id"]: q for q in load(framework)}
        rows = json.loads(path.read_text(encoding="utf-8"))
        for row in rows:
            correct = is_correct(framework, questions[row["id"]], row["answer"])
            if correct != row["correct"]:
                print(f"{path.stem} {row['id']}: now {'correct' if correct else 'wrong'}")
            row["correct"] = correct
            row["foreign"] = is_foreign(framework, row["answer"])
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{path.stem}: {sum(r['correct'] for r in rows)}/{len(rows)}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", nargs="*", help="leave out to grade the saved answers again")
    parser.add_argument("--framework", choices=FRAMEWORKS, action="append")
    parser.add_argument("--limit", type=int, help="only the first N questions")
    args = parser.parse_args()
    if not args.models:
        return regrade()
    results = [
        run(model, framework, args.limit)
        for model in args.models
        for framework in args.framework or FRAMEWORKS
    ]
    print("| model | framework | correct | foreign | cut off | tokens/s | s/answer |")
    print("|---|---|---|---|---|---|---|")
    print("\n".join(results))


if __name__ == "__main__":
    main()
