"""Ask my notes: the endpoints (friday-w12 contract). Add them to your FRIDAY app from Project 2:

    from friday.notes.api import router as notes_router
    app.include_router(notes_router)

Every route here needs the X-Test-Key header (your public GET /health stays as it is). The key is FRIDAY_TEST_KEY,
set on your host (the project page shows it). The model is the same OpenAI-style endpoint as week 10's judge, with
your Season 2 FRIDAY's three settings: MODEL_BASE_URL (without /chat/completions), MODEL_API_KEY and FRIDAY_MODEL,
set on your host, and as an Actions secret (the key) and two variables for the CI gate.
"""
import hmac
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from friday.notes import ask as asker
from friday.notes.chunks import all_chunks, load_notes
from friday.notes.search import search

ROOT = Path(__file__).resolve().parents[2]


def require_test_key(x_test_key: str = Header("")):
    """Only someone with your test key gets in: FastAPI reads the X-Test-Key header into x_test_key.
    compare_digest compares in constant time, like the password check in Season 2 week 8."""
    expected = os.environ.get("FRIDAY_TEST_KEY", "")
    if not expected or not hmac.compare_digest(x_test_key, expected):
        raise HTTPException(
            status_code=401, detail="a valid X-Test-Key is needed")


router = APIRouter(dependencies=[Depends(require_test_key)])
_chunks = None


def chunks():
    """The chunk store, built on the first call (never at import time), then kept."""
    global _chunks
    if _chunks is None:
        _chunks = all_chunks()
    return _chunks


TRIES = 5


def ask_model(prompt):
    """One call to the answer model, done for you: the prompt in, the text of its reply out. The same call as week
    10's judge.call_model: temperature 0, and a 429, a 5xx or a dropped connection waits (Retry-After, else 1, 2, 4,
    8 seconds plus a little randomness: deck s2-w6-d4, fill "backoff-fill") and tries again."""
    base = os.environ.get("MODEL_BASE_URL", "").rstrip("/")
    model = os.environ.get("FRIDAY_MODEL", "")
    if not base or not model:
        raise RuntimeError("MODEL_BASE_URL and FRIDAY_MODEL must be set (on GitHub: Actions variables). "
                           "The CI key guide shows where: /tools/friday-ci-key.html")
    body = json.dumps({"model": model, "temperature": 0, "messages": [
                      {"role": "user", "content": prompt}]}).encode()
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + os.environ.get("MODEL_API_KEY", ""),
        "User-Agent": "Mozilla/5.0 (compatible; FRIDAY/1.0)"  # Add this line
    }
    for attempt in range(TRIES):
        req = urllib.request.Request(
            base + "/chat/completions", data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())["choices"][0]["message"]["content"] or ""
        except urllib.error.HTTPError as e:
            if (e.code != 429 and e.code < 500) or attempt == TRIES - 1:
                # a wrong key (401) or a wrong model name (404) never passes with time: fix the setting
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(float(wait) if wait.isdigit() else min(
                30, 2 ** attempt) + random.uniform(0, 1))
        except (urllib.error.URLError, TimeoutError):
            if attempt == TRIES - 1:
                raise
            time.sleep(min(30, 2 ** attempt) + random.uniform(0, 1))


class Query(BaseModel):
    query: str
    k: int = Field(5, ge=1, le=20)


class Question(BaseModel):
    question: str


@router.get("/notes")
def notes():
    cs = chunks()
    return {"files": len(load_notes()), "chunks": len(cs), "labelled": bool(cs) and all(c["file"] and c["heading"] and c["text"].startswith(c["file"] + " > ") for c in cs.values())}


@router.post("/search")
def search_route(q: Query):
    return {"results": search(q.query, chunks(), q.k)}


@router.get("/chunks/{chunk_id}")
def chunk(chunk_id: str):
    c = chunks().get(chunk_id)
    if c is None:
        raise HTTPException(status_code=404, detail="no chunk with that id")
    return {k: c[k] for k in ("chunk_id", "file", "heading", "text")}


@router.post("/ask")
def ask_route(q: Question):
    return asker.ask(q.question, chunks(), ask_model)


@router.get("/eval/questions")
def questions():
    with open(ROOT / "eval" / "questions.json", encoding="utf-8") as f:
        return {"questions": json.load(f)}


@router.get("/eval/report")
def report():
    path = ROOT / "eval" / "report.json"
    if not path.exists():
        raise HTTPException(
            status_code=404, detail="no report yet: run python -m eval.grade and commit eval/report.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)
