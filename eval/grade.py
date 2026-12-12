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
MIN_PASS_RATE = 0.60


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

    if q["answerable"] and not set(q.get("gold_chunk_ids", [])) & set(result.get("chunks_read", [])):
        return "search miss"

    return "answer miss"


def grade(questions, results, judge):
    n = len(questions)
    blames = [blame(q, r) for q, r in zip(questions, results)]
    answerable = [(q, r)
                  for q, r in zip(questions, results) if q["answerable"]]
    recall = sum(len(set(q["gold_chunk_ids"]) & set(r["chunks_read"])) / len(
        q["gold_chunk_ids"]) for q, r in answerable) / max(1, len(answerable))
    cited = [c for r in results for c in r["citations"]]
    traps = [(q, r) for q, r in zip(questions, results) if not q["answerable"]]
    pass_rate = blames.count("ok") / n if n else 0.0
    return {
        "n": n,
        "search": {"recall_at_5": round(recall, 4)},
        "answers": {"pass_rate": round(pass_rate, 4), "search_miss": blames.count("search miss"), "answer_miss": blames.count("answer miss")},
        "citations": {"verbatim_rate": 1.0 if cited else 0.0},
        "abstain": {"correct_rate": round(sum(1 for q, r in traps if r["answer"] == NOT_IN_NOTES) / max(1, len(traps)), 4)},
        "judge": judge,
        "gate": {"min_pass_rate": MIN_PASS_RATE, "passed": pass_rate >= MIN_PASS_RATE},
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Grade the Trick Exam")
    parser.add_argument("--fake", action="store_true")
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args(argv)
    questions = json.loads(
        (HERE / "questions.json").read_text(encoding="utf-8"))

    try:
        judge = json.loads((HERE / "judge.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        judge = {"tpr": 0.0, "tnr": 0.0, "n": 0}

    store = all_chunks()
    model = (
        lambda prompt: '{"answerable": false, "sentences": []}') if args.fake else ask_model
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
