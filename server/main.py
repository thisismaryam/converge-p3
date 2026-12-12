"""FRIDAY's server: /health, /chat, and the new task and chat routes, all backed by friday.db."""
from friday.notes.api import router as notes_router
import os
from contextlib import contextmanager
from pathlib import Path
import friday_db
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from friday.evals import score, trace
from friday.evals.api import router as evals_router

# --- Database: opened once at start to run migrations, then closed. Each route opens its own. ---
# On Vercel only /tmp can be written, so set FRIDAY_DB=/tmp/friday.db and TRACE_FILE=/tmp/traces.jsonl there.
PATH = os.environ.get("FRIDAY_DB", "friday.db")
TRACE_FILE = os.environ.get("TRACE_FILE", "traces.jsonl")
ROOT = Path(__file__).resolve().parent.parent

_db = friday_db.connect(PATH)
friday_db.migrate(_db)
_db.close()


app = FastAPI()
app.include_router(evals_router)

# Add the notes routes here, AFTER app is defined:
app.include_router(notes_router)

# --- Schemas ---


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    chat_id: int | None = None    # None when the Week 5 page leaves it out


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)


# --- Existing route ---
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/.well-known/converge", response_class=PlainTextResponse)
def converge_code_word():
    word = (ROOT / ".converge").read_bytes()
    encoding = "utf-16" if word.startswith(
        (b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return word.decode(encoding).strip()


# --- Tasks ---
@app.get("/tasks")
def get_tasks():
    db = friday_db.connect(PATH)
    try:
        return {"tasks": friday_db.list_tasks(db)}
    finally:
        db.close()


@app.post("/tasks")
def post_task(body: TaskIn):
    db = friday_db.connect(PATH)
    try:
        task_id = friday_db.add_task(db, body.title)
    finally:
        db.close()
    return {"id": task_id, "title": body.title, "done": False}


# --- Chats ---
@app.post("/chats")
def post_chat():
    db = friday_db.connect(PATH)
    try:
        chat_id = friday_db.add_chat(db)
    finally:
        db.close()
    return {"id": chat_id}


@app.get("/chats/{chat_id}/messages")
def get_messages(chat_id: int):
    db = friday_db.connect(PATH)
    try:
        return {"messages": friday_db.last_messages(db, chat_id)}
    finally:
        db.close()


# --- Chat with memory ---
@app.post("/chat")
def chat(body: ChatIn):
    t = trace.new_trace(body.message)
    reply, error = "", None
    db = friday_db.connect(PATH)
    try:
        with step(t, "save message", body.message) as span:
            if body.chat_id is None:
                chat_id = friday_db.start_chat(db, "me", body.message)
            else:
                chat_id = body.chat_id
                friday_db.add_message(db, chat_id, "me", body.message)
            span["result"] = f"chat {chat_id}"

        with step(t, "prompt", body.message) as span:
            messages = build_messages(db, chat_id)
            span["result"] = messages[0]["content"]

        with step(t, "model call", body.message) as span:
            reply = score.call_model(messages)
            span["result"] = reply

        with step(t, "save reply", reply) as span:
            friday_db.add_message(db, chat_id, "friday", reply)
            span["result"] = "saved"
    except Exception as e:
        error = type(e).__name__
        raise
    finally:
        db.close()
        trace.end_trace(t, reply, error)
        trace.save_trace(t, TRACE_FILE)
    return {"reply": reply, "chat_id": chat_id}


@contextmanager
def step(t, name, summary_in):
    """One span around a block of code. It is closed even when the block fails."""
    span = trace.start_span(t, name, summary_in)
    result = {"result": ""}
    try:
        yield result
    except Exception as e:
        trace.end_span(span, "", type(e).__name__)
        raise
    trace.end_span(span, result["result"])


def build_messages(db, chat_id):
    """BARBIE's instructions, the saved tasks, then this chat's last messages (the newest one included)."""
    tasks = friday_db.list_tasks(db)
    lines = [
        f"- {x['title']} ({'done' if x['done'] else 'not done'})" for x in tasks]
    notes = "\n".join(lines) or "(no tasks)"
    system = score.friday_system() + \
        "\n\nYou can read the list but not change it.\nThe person's tasks:\n" + notes
    history = [{"role": "assistant" if m["who"] == "friday" else "user", "content": m["text"]}
               for m in friday_db.last_messages(db, chat_id)]
    return [{"role": "system", "content": system}] + history
