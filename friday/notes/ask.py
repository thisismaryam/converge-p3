"""POST /ask: answers from the notes, with a receipt for every sentence, or exactly "Not in my notes."
(friday-w12 m3, decks s3-w12-d3 and s3-w12-d5).

The model gets only the top chunks and replies in JSON, one sentence at a time, each with the chunk it came from
and the exact words it quotes:

    {"answerable": true, "sentences": [{"text": "The test moved to Friday.", "chunk_id": "school-2", "quote": "moved to Friday, room 4"}]}

Code then checks every receipt before anything is returned. The model is passed in, so tests/test_ask.py can use a
fake one: no network, no key. Free models often wrap their JSON in a ```json code fence, or add a sentence before
it, so read_reply keeps only the part from the first { to the last }, as week 10's judge.read_verdict does.
"""
import json
import time

from friday.notes.search import search

NOT_IN_NOTES = "Not in my notes."
TOP_K = 5

PROMPT = """Answer the question from these notes only. Each note chunk starts with its id in square brackets.
Reply with JSON only, like {{"answerable": true, "sentences": [{{"text": "...", "chunk_id": "...", "quote": "..."}}]}}.
Every sentence names the chunk it came from and quotes at least 12 characters of that chunk, word for word.
If the notes do not answer the question, reply {{"answerable": false, "sentences": []}}.

{chunks}

Question: {question}"""


def check_citations(sentences, sent):
    """True only when every sentence has a receipt: a chunk_id that was sent, and a quote of at least 12 characters
    that appears in that chunk's text exactly, word for word (our checker compares them exactly too)."""
    if not sentences:
        return False

    for s in sentences:
        cid = s.get("chunk_id")
        quote = s.get("quote", "")

        if cid not in sent:
            return False

        if len(quote) < 12:
            return False

        if quote not in sent[cid]["text"]:
            return False

    return True


def read_reply(text):
    """The model's JSON reply as a dict, done for you. A reply like ```json {...} ``` or "Sure! {...}" still counts:
    only the part from the first { to the last } is read. ValueError when there is no JSON object in it."""
    text = str(text)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in the model's reply")
    reply = json.loads(text[start:end + 1])
    if not isinstance(reply, dict):
        raise ValueError("the model's reply is not a JSON object")
    return reply


def abstain(chunks_read, started):
    return {"answer": NOT_IN_NOTES, "answerable": False, "citations": [], "chunks_read": chunks_read,
            "latency_ms": round((time.perf_counter() - started) * 1000)}


def ask(question, chunks, model):
    """chunks: every chunk by id. model: a function, prompt in, the model's text out."""
    started = time.perf_counter()
    found = search(question, chunks, TOP_K)
    sent = {c["chunk_id"]: c for c in found}
    chunks_read = list(sent)
    text = "\n\n".join(f"[{cid}] {c['text']}" for cid, c in sent.items())
    try:
        reply = read_reply(
            model(PROMPT.format(chunks=text, question=question)))
    except (ValueError, TypeError):
        # a reply we can't read is never shown
        return abstain(chunks_read, started)
    sentences = reply.get("sentences") or []
    if not isinstance(sentences, list) or not all(isinstance(s, dict) for s in sentences):
        # sentences must be a list of {"text", "chunk_id", "quote"}
        return abstain(chunks_read, started)

    if reply.get("answerable") is False or not check_citations(sentences, sent):
        return abstain(chunks_read, started)

    return {
        "answer": " ".join(str(s.get("text", "")) for s in sentences),
        "answerable": True,
        "citations": [{"chunk_id": s.get("chunk_id"), "quote": s.get("quote")} for s in sentences],
        "chunks_read": chunks_read,
        "latency_ms": round((time.perf_counter() - started) * 1000),
    }
