"""Ask a local Ollama model every question and grade the answers.

    python -m eval.evaluate qwen3.5:4b [another-model ...]
"""

import argparse
import json
import time
from pathlib import Path

import ollama
from assistant import find, prepare, unclear
from eval.grading import SETS, framework_of, is_correct, is_foreign, load
from search import Index

ANSWERS = Path(__file__).parent / "answers"

def ask(model: str, framework: str, question: str, docs: list[dict], explain=False) -> dict:
    return ollama.post("chat", prepare(model, framework, question, docs, explain))


def summary(label: str, questions: str, rows: list[dict]) -> str:
    def count(key: str) -> int:
        return sum(row[key] for row in rows)

    return (
        f"| {label} | {questions} | {count('correct')}/{len(rows)} | {count('foreign')} "
        f"| {count('cut_off')} | {count('seconds') / len(rows):.1f} |"
    )


def run(model: str, questions: str, limit: int | None, top: int, resume: bool) -> str:
    framework = framework_of(questions)
    index = Index(framework) if top else None
    label = f"{model}+docs{top}" if top else model
    ANSWERS.mkdir(exist_ok=True)
    path = ANSWERS / f"{label.replace(':', '_').replace('/', '_')}-{questions}.json"
    rows = json.loads(path.read_text(encoding="utf-8")) if resume and path.exists() else []
    done = {row["id"] for row in rows}
    todo = [q for q in load(questions)[:limit] if q["id"] not in done]
    if todo:
        ask(model, framework, "hi", [])  # load the model before timing
    for question in todo:
        start = time.perf_counter()
        text = question["question"]
        docs, reply = [], {}
        answer = unclear(model, framework, text) if index else ""
        if not answer:
            docs = find(index, model, framework, text, top) if index else []
            reply = ask(model, framework, text, docs, questions.endswith("_tasks"))
            answer = reply["message"]["content"]
        rows.append(
            {
                "id": question["id"],
                "correct": is_correct(framework, question, answer),
                "foreign": is_foreign(framework, answer),
                "cut_off": reply.get("done_reason") == "length",
                "seconds": round(time.perf_counter() - start, 1),
                "answer": answer,
                "docs": [f"{d['source']} | {d['heading']}" for d in docs],
            }
        )
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
        print("O" if rows[-1]["correct"] else "x", end="", flush=True)
    print()
    return summary(label, questions, rows)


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
    parser.add_argument("--resume", action="store_true", help="keep the saved answers")
    args = parser.parse_args()
    if not args.models:
        return regrade()
    results = [
        run(model, questions, args.limit, args.docs, args.resume)
        for model in args.models
        for questions in args.questions or SETS
    ]
    print("| model | questions | correct | foreign | cut off | s/answer |")
    print("|---|---|---|---|---|---|")
    print("\n".join(results))


if __name__ == "__main__":
    main()
