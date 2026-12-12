"""Answers with receipts, tested with a fake model (friday-w12 m3). Run from the folder that holds friday/:

    python -m pip install -r requirements.txt
    python -m pytest

The fake model answers whatever each test tells it to, so these run with no network and no key. Each message names
the TODO to look at. m3's done line asks for exactly these: an honest answer passes, an invented chunk id, a fake
quote and an uncited sentence are all blocked, and a trap question returns "Not in my notes."
"""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from eval import grade
from friday.notes import api
from friday.notes.ask import NOT_IN_NOTES, ask
from friday.notes.chunks import chunk_note

NOTE = "# History\n\nThe history test moved to Friday, room 4. Bring a pen.\n\n# Biology\n\nPlant cells have a cell wall.\n"


@pytest.fixture
def store():
    cs = {c["chunk_id"]: c for c in chunk_note("school.md", NOTE)}
    assert cs, "TODO 1 in chunks.py: chunk_note should cut this note into chunks"
    return cs


def says(reply):
    """A fake model that always gives this reply."""
    return lambda prompt: json.dumps(reply)


def test_chunks_are_cut_at_headings_and_labelled(store):
    assert set(store) == {"school-1", "school-2"}, f"TODO 1: two headings make two chunks, school-1 and school-2, got {sorted(store)}"
    c = store["school-1"]
    assert c["file"] == "school.md" and c["heading"] == "History", f"TODO 1: each chunk keeps its file and heading, got {c}"
    assert c["text"].startswith("school.md > History\n"), f"TODO 1: the text starts with the label 'school.md > History', got {c['text'][:40]!r}"
    assert "Plant" not in c["text"], "TODO 1: never mix two headings in one chunk"


def test_an_honest_answer_passes(store):
    r = ask("Which room is the test in?", store, says({"answerable": True, "sentences": [{"text": "It is in room 4.", "chunk_id": "school-1", "quote": "moved to Friday, room 4"}]}))
    assert r["answerable"] is True and r["citations"] == [{"chunk_id": "school-1", "quote": "moved to Friday, room 4"}], f"an honest, cited answer should pass, got {r}"
    assert "school-1" in r["chunks_read"]


@pytest.mark.parametrize("why, sentence", [
    ("an invented chunk id", {"text": "It is in room 4.", "chunk_id": "school-9", "quote": "moved to Friday, room 4"}),
    ("a fake quote", {"text": "It is in room 14.", "chunk_id": "school-1", "quote": "moved to Friday, room 14"}),
    ("an uncited sentence", {"text": "It is in room 4."}),
    ("a quote too short to check", {"text": "Room 4.", "chunk_id": "school-1", "quote": "room 4"}),
])
def test_a_bad_receipt_is_blocked(store, why, sentence):
    r = ask("Which room is the test in?", store, says({"answerable": True, "sentences": [sentence]}))
    assert r["answerable"] is False and r["answer"] == NOT_IN_NOTES and r["citations"] == [], f"TODO 2 and 3 in ask.py: {why} must be blocked, got {r}"


def test_a_trap_returns_not_in_my_notes(store):
    r = ask("What did I write about Mars?", store, says({"answerable": False, "sentences": []}))
    assert r == {**r, "answer": NOT_IN_NOTES, "answerable": False, "citations": []}, f"TODO 3 in ask.py: a trap gets exactly {NOT_IN_NOTES!r}, got {r}"


def test_grading_sorts_search_misses_from_answer_misses():
    q = {"answerable": True, "gold_chunk_ids": ["school-1"], "question": "Which room?"}
    missed = {"answerable": False, "answer": NOT_IN_NOTES, "citations": [], "chunks_read": ["school-2"]}
    had_it = {**missed, "chunks_read": ["school-1"]}
    assert grade.blame(q, missed) == "search miss", "TODO 5 in eval/grade.py: the gold chunk never reached FRIDAY, so it's a search miss"
    assert grade.blame(q, had_it) == "answer miss", "TODO 5: FRIDAY had the gold chunk, so it's an answer miss"


def test_your_minimum_pass_rate_is_set():
    assert 0.6 <= grade.MIN_PASS_RATE <= 1, "TODO 4 in eval/grade.py: set MIN_PASS_RATE to the minimum from your PLAN.md, from 0.60 to 1, like 0.8 (our checker refuses a minimum under 0.60)"


@pytest.mark.parametrize("wrapped", [
    "```json\n{reply}\n```",
    "Sure! Here is the answer:\n{reply}",
])
def test_a_reply_wrapped_in_a_code_fence_still_counts(store, wrapped):
    reply = json.dumps({"answerable": True, "sentences": [{"text": "It is in room 4.", "chunk_id": "school-1", "quote": "moved to Friday, room 4"}]})
    r = ask("Which room is the test in?", store, lambda prompt: wrapped.format(reply=reply))
    assert r["answerable"] is True and r["citations"] == [{"chunk_id": "school-1", "quote": "moved to Friday, room 4"}], f"m3, ask.py read_reply: a fenced or chatty reply with honest JSON inside should pass, got {r}"


def test_a_reply_with_no_json_abstains(store):
    r = ask("Which room is the test in?", store, lambda prompt: "Room 4, I think.")
    assert r["answerable"] is False and r["answer"] == NOT_IN_NOTES, f"m3, ask.py: a reply with no JSON in it is never shown, got {r}"


def test_every_route_needs_the_test_key(monkeypatch, store):
    monkeypatch.setenv("FRIDAY_TEST_KEY", "test-key")
    monkeypatch.setattr(api, "_chunks", store)
    app = FastAPI()
    app.include_router(api.router)
    client = TestClient(app)
    assert client.get("/notes").status_code == 401
    assert client.get("/notes", headers={"X-Test-Key": "wrong"}).status_code == 401
    ok = client.get("/notes", headers={"X-Test-Key": "test-key"})
    assert ok.status_code == 200 and ok.json()["labelled"] is True, f"TODO 1: /notes should report labelled chunks, got {ok.json()}"
    found = client.post("/search", json={"query": "history test room", "k": 2}, headers={"X-Test-Key": "test-key"}).json()["results"]
    assert len(found) == 2 and found[0]["chunk_id"] == "school-1" and found[0]["score"] >= found[1]["score"]
    assert client.get("/chunks/nope", headers={"X-Test-Key": "test-key"}).status_code == 404
