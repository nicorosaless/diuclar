"""HTTP endpoint for the conversation engine (what the phone agent or a web UI calls).

  uvicorn gencat.server:app --port 8080
  POST /chat         {"session": "abc", "message": "..."}  → full turn JSON
  POST /chat/stream  same body → Server-Sent Events: {"type":"text","delta":…} … {"type":"turn",…}
  POST /reset        {"session": "abc"}
"""
import json
import queue
import threading
import time

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .engine import Engine, Session

app = FastAPI(title="Gencat assistant")
engine: Engine | None = None
sessions: dict[str, tuple[Session, float]] = {}
lock = threading.Lock()
TTL = 2 * 3600


class Turn(BaseModel):
    session: str
    message: str = ""


def get_engine():
    global engine
    if engine is None:
        engine = Engine()
        engine.llm.warm()
    return engine


def get_session(sid):
    now = time.time()
    with lock:
        for k in [k for k, (_, t) in sessions.items() if now - t > TTL]:
            del sessions[k]
        session = sessions.get(sid, (Session(), now))[0]
        sessions[sid] = (session, now)
    return session


@app.on_event("startup")
def startup():
    get_engine()


@app.get("/health")
def health():
    return {"ok": True, "llm": get_engine().llm.name, "snapshot": get_engine().retriever.snapshot}


@app.post("/reset")
def reset(t: Turn):
    with lock:
        sessions.pop(t.session, None)
    return {"ok": True}


@app.post("/chat")
def chat(t: Turn):
    return get_engine().turn(get_session(t.session), t.message)


@app.post("/chat/stream")
def chat_stream(t: Turn):
    q: queue.Queue = queue.Queue()

    def work():
        try:
            result = get_engine().turn(get_session(t.session), t.message,
                                       on_text=lambda d: q.put({"type": "text", "delta": d}))
            q.put({"type": "turn", **result})
        except Exception as e:  # noqa: BLE001 - surface the error to the client as an event
            q.put({"type": "error", "message": str(e)})
        q.put(None)

    threading.Thread(target=work, daemon=True).start()

    def events():
        while (item := q.get()) is not None:
            yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
