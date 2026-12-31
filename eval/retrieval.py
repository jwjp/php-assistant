"""Check whether the search finds the chunk that holds the evidence.

    python -m eval.retrieval ci4
"""

import sys

from assistant import MODEL, find
from eval.grading import framework_of, load
from search import Index, clean

TOPS = (1, 3, 4, 6, 8)


def main(name: str) -> None:
    framework = framework_of(name)
    index = Index(framework)
    questions = load(name)
    ranks = []
    for question in questions:
        evidence = clean(question["evidence"])
        hits = find(index, MODEL, framework, question["question"], max(TOPS))
        found = [
            i
            for i, hit in enumerate(hits)
            if evidence in hit["text"] or evidence in hit["heading"]
        ]
        ranks.append(found[0] if found else None)
        if not found:
            print(f"missing: {question['id']} -> {[h['source'] for h in hits[:3]]}")
    for top in TOPS:
        hits = sum(rank is not None and rank < top for rank in ranks)
        print(f"top {top}: {hits}/{len(questions)}")


if __name__ == "__main__":
    main(sys.argv[1])
