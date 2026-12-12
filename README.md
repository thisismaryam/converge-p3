# Ask my notes (Project 3, week 12)

The starter for Project 3, friday-w12. Copy these files into your new repo, a copy of your Project 2 repo, and add
the endpoints to your app:

```python
from friday.notes.api import router as notes_router
app.include_router(notes_router)
```

(Rewrite this page in your own words when you are done.)

## What is here

- `friday/notes/chunks.py`: your notes cut at the seams, each chunk labelled `note > heading`.
- `friday/notes/search.py`: BM25 over the chunks, done for you (or use your week 11 search).
- `friday/notes/ask.py`: the answer step, with every receipt checked in code, and the abstain rule.
- `friday/notes/api.py`: the endpoints, with the `X-Test-Key` check done for you.
- `eval/grade.py`: the Trick Exam's grader; it writes `eval/report.json`, which `GET /eval/report` serves.
- `eval/questions.json`, `eval/judge.json`: your 50+ questions, and your answer judge's numbers on 30 labels (TODO 6
  in `eval/grade.py` says where the judge goes).
- `.github/workflows/evals.yml`: week 10's gate with the Trick Exam added.
- `tests/test_ask.py`: ready tests with a fake model, red until the TODOs are filled in.

## Your notes go live with the code

Your host and your CI gate build from this repo, so they only see the notes you commit in `notes/`. Commit notes
you are happy to publish, or a sample set, and write your questions about those. Private notes stay on your
laptop. The test key keeps strangers from spending your model quota; it does not hide a public repo.

## Run it

```
python -m pip install -r requirements.txt      # with uv: uv pip install -r requirements.txt
python -m pytest
python -m eval.grade --fake
```

The answer step and the CI gate need the same free-tier model key as week 10, set again for this repo (secrets
don't copy with the code): [the CI key guide](https://learn.crovenai.com/tools/friday-ci-key.html). They read your
Season 2 FRIDAY's three settings: `MODEL_BASE_URL` (without `/chat/completions`), `MODEL_API_KEY` and
`FRIDAY_MODEL`. Set `MIN_PASS_RATE` in `eval/grade.py` to 0.60 or more: our checker refuses a lower minimum.
