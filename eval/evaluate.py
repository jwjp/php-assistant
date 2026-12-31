"""Ask a local Ollama model every question and grade the answers.

    python -m eval.evaluate qwen3.5:4b [another-model ...]
"""

import argparse
import json
import time
from pathlib import Path

import ollama
from assistant import find, prepare
from eval.grading import SETS, framework_of, is_correct, is_foreign, load
from search import Index

ANSWERS = Path(__file__).parent / "answers"

def ask(model: str, framework: str, question: str, docs: list[dict], explain=False) -> dict:
    return ollama.post("chat", prepare(model, framework, question, docs, explain))


def run(model: str, questions: str, limit: int | None, top: int) -> str:
    framework = framework_of(questions)
    index = Index(framework) if top else None
    rows = []
    tokens = generating = waiting = 0
    ask(model, framework, "hi", [])  # load the model before timing
    for question in load(questions)[:limit]:
        start = time.perf_counter()
        docs = find(index, model, framework, question["question"], top) if index else []
        reply = ask(model, framework, question["question"], docs, questions.endswith("_tasks"))
        waiting += time.perf_counter() - start
        answer = reply["message"]["content"]
        rows.append(
            {
                "id": question["id"],
                "correct": is_correct(framework, question, answer),
                "foreign": is_foreign(framework, answer),
                "cut_off": reply.get("done_reason") == "length",
                "answer": answer,
                "docs": [f"{d['source']} | {d['heading']}" for d in docs],
            }
        )
        tokens += reply["eval_count"]
        generating += reply["eval_duration"] / 1e9
        print("O" if rows[-1]["correct"] else "x", end="", flush=True)
    print()

    ANSWERS.mkdir(exist_ok=True)
    label = f"{model}+docs{top}" if top else model
    path = ANSWERS / f"{label.replace(':', '_').replace('/', '_')}-{questions}.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    correct = sum(r["correct"] for r in rows)
    foreign = sum(r["foreign"] for r in rows)
    cut_off = sum(r["cut_off"] for r in rows)
    return (
        f"| {label} | {questions} | {correct}/{len(rows)} | {foreign} | {cut_off} "
        f"| {tokens / generating:.1f} | {waiting / len(rows):.1f} |"
    )


def regrade() -> None:
    """Grade the saved answers again after a change to the rules."""
    for path in sorted(ANSWERS.glob("*.json")):
        name = path.stem.rsplit("-", 1)[1]
        framework = framework_of(name)
        questions = {q["id"]: q for q in load(name)}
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
    parser.add_argument("--questions", choices=SETS, action="append")
    parser.add_argument("--limit", type=int, help="only the first N questions")
    parser.add_argument(
        "--docs", type=int, default=0, metavar="N", help="add the N best matching chunks"
    )
    args = parser.parse_args()
    if not args.models:
        return regrade()
    results = [
        run(model, questions, args.limit, args.docs)
        for model in args.models
        for questions in args.questions or SETS
    ]
    print("| model | questions | correct | foreign | cut off | tokens/s | s/answer |")
    print("|---|---|---|---|---|---|---|")
    print("\n".join(results))


if __name__ == "__main__":
    main()
