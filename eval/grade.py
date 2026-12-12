"""The Trick Exam, graded (friday-w12 m4, deck s3-w12-d5, lab-s3v2-grade-the-answer):

    python -m eval.grade                 your real FRIDAY (needs the model key), writes eval/report.json
    python -m eval.grade --fake          a pretend model that always abstains, no network
    python -m eval.grade --gate          the same, then exits 1 when the pass rate is under your minimum (CI)

Search and answers are graded separately, and every wrong answer goes in one pile: a search miss (the gold
chunk never reached FRIDAY) or an answer miss (FRIDAY had it and still got it wrong).
"""
import argparse
import json
import sys
from pathlib import Path

from friday.notes.api import ask_model
from friday.notes.ask import NOT_IN_NOTES, ask
from friday.notes.chunks import all_chunks

HERE = Path(__file__).resolve().parent
MIN_PASS_RATE = 0.0   # TODO 4 (friday-w12 m1): the minimum pass rate from your PLAN.md, a fraction from 0.60 to 1,
#   like 0.8. Our checker refuses a minimum under 0.60, so the bar can never be set to almost nothing.


def correct(q, result):
    """A trap passes only with exactly "Not in my notes."; an answerable question needs an answer with receipts,
    and, when the question has "expected" words, those words in the answer."""
    if not q["answerable"]:
        return result["answerable"] is False and result["answer"] == NOT_IN_NOTES
    if not result["answerable"] or not result["citations"]:
        return False
    return str(q.get("expected", "")).lower() in result["answer"].lower()


def blame(q, result):
    """ "ok", "search miss" or "answer miss" for one question."""
    if correct(q, result):
        return "ok"
    # TODO 5 (deck s3-w12-d5, fill "blame-fill"): a search miss when the question is answerable and none of its
    #   gold_chunk_ids is in result["chunks_read"]; every other wrong answer is an answer miss.
    return "answer miss"


def grade(questions, results, judge):
    n = len(questions)
    blames = [blame(q, r) for q, r in zip(questions, results)]
    answerable = [(q, r) for q, r in zip(questions, results) if q["answerable"]]
    recall = sum(len(set(q["gold_chunk_ids"]) & set(r["chunks_read"])) / len(q["gold_chunk_ids"]) for q, r in answerable) / max(1, len(answerable))
    cited = [c for r in results for c in r["citations"]]
    traps = [(q, r) for q, r in zip(questions, results) if not q["answerable"]]
    pass_rate = blames.count("ok") / n if n else 0.0
    return {
        "n": n,
        "search": {"recall_at_5": round(recall, 4)},
        "answers": {"pass_rate": round(pass_rate, 4), "search_miss": blames.count("search miss"), "answer_miss": blames.count("answer miss")},
        "citations": {"verbatim_rate": 1.0 if cited else 0.0},   # ask() returns only receipts that checked out
        "abstain": {"correct_rate": round(sum(1 for q, r in traps if r["answer"] == NOT_IN_NOTES) / max(1, len(traps)), 4)},
        "judge": judge,
        "gate": {"min_pass_rate": MIN_PASS_RATE, "passed": pass_rate >= MIN_PASS_RATE},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Grade the Trick Exam")
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args(argv)
    questions = json.loads((HERE / "questions.json").read_text(encoding="utf-8"))
    # TODO 6 (friday-w12 m4; decks s3-w10-d1 and s3-w10-d2, and s3-w12-d5 recall "why-validate"): eval/judge.json holds
    #   your answer judge's numbers. Add a judge named "faithful" to friday/evals/judge.py from Project 2 ("does the
    #   answer say what the chunk says?", PASS or FAIL, built like the dates judge), run it on 30 answers you labelled
    #   yourself, and write its TPR, TNR and n (30 or more) in eval/judge.json with stats.rates.
    judge = json.loads((HERE / "judge.json").read_text(encoding="utf-8"))
    store = all_chunks()
    model = (lambda prompt: '{"answerable": false, "sentences": []}') if args.fake else ask_model
    results = [ask(q["question"], store, model) for q in questions]
    report = grade(questions, results, judge)
    (HERE / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    a = report["answers"]
    print(f"pass rate {a['pass_rate']} (minimum {MIN_PASS_RATE}), recall@5 {report['search']['recall_at_5']}, "
          f"search misses {a['search_miss']}, answer misses {a['answer_miss']}")
    if args.gate and not report["gate"]["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
