"""The phone call as a Pipecat pipeline, served on a Twilio Media Streams websocket.

  phone (μ-law 8 kHz) → Silero VAD + turn detection → Whisper (3370h) → crisis rules → VoiceAgent
  (salamandra-7b-fc + LoRA v2, verificador, telefon_mcp tools) → normaliser → OmniVoice (or Matxa) → phone

Pipecat does the audio, VAD, turns and interruptions; the agent loop is the benchmarked one (gencat.voz.agent), not
Pipecat's LLM service, so the phone runs what was measured.

    uv run --extra voz python -m gencat.voz.pipeline --port 8765     # binds 127.0.0.1 only

The voice (TTS_ENGINE): OmniVoice on a GPU, local or the TTS server on MN5 (TTS_URL, eval/voz/tts_server.py,
through the tunnel as ASR_URL is), with Matxa on the CPU as the backup for any sentence it fails; or Matxa alone. The
fixed lines (gencat.voz.frases) are synthesised once when the server starts and said from memory.

Configuration is by environment (see Config). Twilio needs a public wss:// URL for /ws; this server never binds
outside localhost, so exposing it (a tunnel, a proxy) is a separate, explicit decision.
"""
import argparse
import asyncio
import os
import time
from dataclasses import dataclass, field

import httpx
from loguru import logger

from gencat.voz import consola, crisi, interrupcions, teclat
from gencat.voz.agent import FILLER, VoiceAgent
from gencat.voz.frases import FALLBACK_SYSTEM, HANDOVER, KEYS_AGAIN, NOT_UNDERSTOOD
from gencat.voz.itn import to_digits
from gencat.voz.normalitzador import dir_en_veu
from gencat.voz.politica import Idioma, Silences, detect_lang
from eval.bench import prompts


@dataclass
class Config:
    llm_url: str = field(default_factory=lambda: os.environ.get("LLM_URL", "http://127.0.0.1:8000/v1"))
    llm_model: str = field(default_factory=lambda: os.environ.get("LLM_MODEL", "salamandra-7b-fc-lora2"))
    agent_mode: str = field(default_factory=lambda: os.environ.get("AGENT_MODE", "verificador"))
    # the agent's system prompt (eval/bench/prompts.py): v1 is the one measured in test; v2 is the out-of-scope
    # candidate and becomes the default only if it passes its rule (docs/benchmark.md)
    agent_prompt: str = field(default_factory=lambda: os.environ.get("AGENT_PROMPT") or "v1")
    max_model_len: int = field(default_factory=lambda: int(os.environ.get("MAX_MODEL_LEN", "8192")))
    mcp_url: str = field(default_factory=lambda: os.environ.get("MCP_URL", "http://127.0.0.1:8010"))
    mcp_fixture: str = field(default_factory=lambda: os.environ.get("MCP_FIXTURE", "buit"))
    stt_model: str = field(default_factory=lambda: os.environ.get(
        "STT_MODEL", "BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h"))  # capa B: best WER at 8 kHz
    stt_device: str = field(default_factory=lambda: os.environ.get("STT_DEVICE", "auto"))
    stt_compute: str = field(default_factory=lambda: os.environ.get("STT_COMPUTE", "default"))
    stt_language: str = field(default_factory=lambda: os.environ.get("STT_LANGUAGE", "ca"))
    asr_url: str = field(default_factory=lambda: os.environ.get("ASR_URL", ""))  # remote Whisper (mn5/prova.sbatch)
    # end of speech to final transcript, p99: how long a turn waits for Whisper (GPU ~0.5 s; CPU tests need more)
    # Pipecat drops Whisper segments at or above this no-speech probability; its 0.4 lost whole turns of 8 kHz
    # speech in the local test. VAD already gates silence, so be permissive.
    stt_no_speech: float = field(default_factory=lambda: float(os.environ.get("STT_NO_SPEECH", "0.8")))
    stt_ttfs: float = field(default_factory=lambda: float(os.environ.get("STT_TTFS", "1.0")))
    turn_stop_timeout: float = field(default_factory=lambda: float(os.environ.get("USER_TURN_STOP_TIMEOUT", "5.0")))
    # faster-whisper's beam: 1, what layer B and the load study measured (Pipecat's default, 5, is slower:
    # docs/carga.md); transcriptions at once from the calls sharing the model
    stt_beam: int = field(default_factory=lambda: int(os.environ.get("STT_BEAM", "1")))
    stt_workers: int = field(default_factory=lambda: int(os.environ.get("STT_WORKERS", "4")))
    # omnivoice (default when TTS_URL is set) or matxa (default otherwise: never load OmniVoice by surprise)
    tts_url: str = field(default_factory=lambda: os.environ.get("TTS_URL", ""))  # remote TTS (mn5/prova.sbatch)
    tts_engine: str = field(default_factory=lambda: os.environ.get(
        "TTS_ENGINE", "omnivoice" if os.environ.get("TTS_URL") else "matxa"))
    tts_fallback: bool = field(default_factory=lambda: os.environ.get("TTS_FALLBACK", "1") == "1")  # Matxa backup
    tts_speaker: str = field(default_factory=lambda: os.environ.get("TTS_SPEAKER", "elia"))  # Matxa's voice
    tts_cuda: bool = field(default_factory=lambda: os.environ.get("TTS_CUDA", "0") == "1")
    # Pipecat's wait for a sentence's first audio; Matxa on CPU takes over 3 s for a long sentence, and three silent
    # contexts in a row mark the TTS unusable (prova on the box, 27/11)
    tts_timeout: float = field(default_factory=lambda: float(os.environ.get("TTS_TIMEOUT", "8.0")))
    log_dir: str = field(default_factory=lambda: os.environ.get("CALL_LOG_DIR", "out/trucades"))
    # barge-in (gencat.voz.interrupcions): words the citizen must say over Digui to cut it (VAD alone never does;
    # 1 or less: any speech cuts, Pipecat's default), and how often their speech so far is transcribed meanwhile
    interrupt_min_words: int = field(default_factory=lambda: int(os.environ.get("INTERRUPT_MIN_WORDS", "2")))
    interrupt_every: float = field(default_factory=lambda: float(os.environ.get("INTERRUPT_PARTIAL_S", "0.3")))


class McpConnection:
    """One telefon_mcp session for the whole call, owned by its own task (anyio scopes must exit where they began)."""

    def __init__(self, url, sid, fixture):
        self.url, self.sid, self.fixture = url, sid, fixture
        self.ready, self.stop = asyncio.Event(), asyncio.Event()
        self.session = self.listing = self.error = None
        self.task = None

    async def _own(self):
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                (await c.post(f"{self.url}/admin/{self.sid}/reset", json={"fixture": self.fixture})).raise_for_status()
            async with streamable_http_client(f"{self.url}/mcp/{self.sid}") as (read, write, _):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    self.listing, self.session = await session.list_tools(), session
                    self.ready.set()
                    await self.stop.wait()
        except Exception as e:  # noqa: BLE001 - reported to the call, which then hands over to the 012
            self.error = e
            self.ready.set()

    async def open(self):
        self.task = asyncio.create_task(self._own())
        await self.ready.wait()
        if self.error:
            raise RuntimeError(f"telefon_mcp: {self.error}")
        return self.session, self.listing

    async def close(self):
        self.stop.set()
        if self.task:
            await asyncio.wait([self.task], timeout=5)


def make_call_processor(cfg: Config, call_id: str):
    """The FrameProcessor that runs one call. Built lazily so tests of the pure modules do not import Pipecat."""
    from pipecat.frames.frames import (BotStartedSpeakingFrame, BotStoppedSpeakingFrame, CancelFrame, EndFrame,
                                       EndWorkerFrame, InputDTMFFrame, InterruptionFrame, LLMContextFrame, StartFrame,
                                       TTSSpeakFrame, UserStartedSpeakingFrame, UserStoppedSpeakingFrame)
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

    class CallProcessor(FrameProcessor):
        def __init__(self):
            super().__init__(name="call")
            self.http = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=5))
            self.mcp = McpConnection(cfg.mcp_url, f"call-{call_id}"[:64], cfg.mcp_fixture)
            self.agent = None
            self.idioma, self.silences = Idioma(), Silences()
            self.lock = asyncio.Lock()
            self.busy = self.user_speaking = self.bot_speaking = self.ending = False
            self.bot_stopped_at = 0.0  # an echo transcript lands while Digui speaks or just after (interrupcions)
            self.interrupted = False
            self.last_activity = time.monotonic()
            self.ticker = None
            self.seen_user = 0
            self.keypad_offered, self.keys, self.keys_timer = False, "", None  # gencat.voz.teclat
            self.keypad_said = None  # (history message, invite line) of the last keypad invite
            self.events = EventLog(call_id)  # call log: what was heard, said, and decided (also fed to /prova)
            # the turn in progress, to merge it with the next one if the citizen was only pausing ("Bon dia." ...)
            self.current, self.current_text, self.current_spoke, self.current_mark = None, "", False, None
            # the operator console took the call: None, "pendent" (the handover line is being said) or "en_linia"
            self.operator, self.handover_heard, self.live_timer = None, False, None
            # what the line has played (interrupcions.Heard), the answer in progress, and how many of its sentences
            # the citizen heard when they cut in (None: no cut)
            self.heard, self.answer_no, self.heard_n = interrupcions.Heard(), 0, None

        # ---------------------------------------------------------------- speech out
        async def say(self, text, force=False, agent=False, teclat=False):
            """Queue a line for the TTS. False if it was not said: the citizen cut in, so the rest of this answer
            is not said (`force`: a fixed line that is said anyway)."""
            if self.interrupted and not force:
                return False
            spoken = dir_en_veu(text, self.idioma.actual)
            if text not in FILLER.values():
                self.current_spoke = True
            self.heard.queued(text, agent and text not in FILLER.values(), self.answer_no, teclat)
            self.events.append({"t": round(time.monotonic(), 3), "agent": text, "tts": spoken})
            await self.push_frame(TTSSpeakFrame(spoken))
            return True

        async def say_answer(self, text):
            """What the agent says: its sentences are the ones a cut can take out of its history."""
            return await self.say(text, agent=True)

        def more_coming(self):
            """More of the answer is on its way: the agent is still answering, or sentences wait for the line."""
            return self.busy or any(e["estat"] == "cua" for e in self.heard.line)

        def short_answer(self, text, accio):
            """A short transcript over Digui (interrupcions.turn_strategies): dropped as noise, held until Digui
            stops, or delivered as the citizen's turn."""
            self.events.append({"t": round(time.monotonic(), 3), "curta": {"text": text, "accio": accio}})

        def cut_in(self):
            """An interruption reached the call: what was still queued for the line is not said. If the citizen
            spoke over Digui or a sentence of the answer was dropped, the agent's history keeps only what was heard
            and the call log (and the console) record the cut."""
            was_speaking, self.interrupted = self.bot_speaking, True
            heard, unheard = self.heard.cut()
            mine = lambda e: e["agent"] and e["torn"] == self.answer_no  # noqa: E731
            lost = [e["text"] for e in unheard if mine(e)]
            invite = next((e for e in heard + unheard if e["teclat"] and e["torn"] == self.answer_no
                           and e["estat"] != "dit"), None)
            if invite and self.keypad_said:  # the invite was not heard whole: out of history, offered again later
                self.keypad_offered, self.keypad_said = False, None
            if not (lost or was_speaking) or self.operator:
                return
            n = sum(1 for e in heard if mine(e))
            if self.agent and lost:
                self.heard_n = n
                self.agent.keep_heard(n)
            playing = next((e["text"] for e in reversed(heard) if e["estat"] == "sona"), None)
            self.events.append({"t": round(time.monotonic(), 3), "interrupcio": {
                "dites": n, "no_dites": lost, "tallada": playing, "parlava": was_speaking}})

        async def hang_up(self, reason):
            self.ending = True
            self.events.append({"t": round(time.monotonic(), 3), "fi": reason})
            await self.push_frame(EndWorkerFrame(reason=reason))  # downstream: queued speech is said first

        # ---------------------------------------------------------------- turns
        async def start_turn(self, text):
            """A new citizen turn. If the previous one is still being answered and nothing but the filler was said,
            the citizen was only pausing: drop that answer and its history, and answer both parts together."""
            if self.operator:  # the operator answers now: the turn is only shown on the console
                self.events.append({"t": round(time.monotonic(), 3), "ciutada": text, "operador": True})
                return
            recent = self.bot_speaking or time.monotonic() - self.bot_stopped_at < ECHO_AFTER_S
            if recent and interrupcions.is_echo(text, self.heard.said(1 if not self.bot_speaking else 2)):  # Digui's voice back through the phone
                self.events.append({"t": round(time.monotonic(), 3), "eco": text})
                return
            if self.current and not self.current.done() and not self.current_spoke and self.current_mark:
                mark = self.current_mark
                await self.cancel_task(self.current)
                if self.agent:
                    del self.agent.messages[mark[0]:]
                    del self.agent.citizen_texts[mark[1]:]
                    del self.agent.log[mark[2]:]
                text = f"{self.current_text} {text}".strip()
                self.events.append({"t": round(time.monotonic(), 3), "fusio": text})
                self.busy, self.current_mark = False, None
            self.current_text = text
            self.current = self.create_task(self.citizen_turn(text), "turn")

        async def citizen_turn(self, text):
            async with self.lock:
                self.busy, self.interrupted, self.current_spoke = True, False, False
                self.answer_no, self.heard_n = self.answer_no + 1, None
                if self.agent:
                    self.current_mark = (len(self.agent.messages), len(self.agent.citizen_texts), len(self.agent.log))
                try:
                    self.events.append({"t": round(time.monotonic(), 3), "ciutada": text})
                    self.idioma.turn(detect_lang(text))
                    hit = crisi.detect(text)
                    if hit["categoria"]:
                        self.events.append({"t": round(time.monotonic(), 3), "crisi": hit["categoria"]})
                        await self.say(crisi.answer(hit["categoria"], self.idioma.actual))
                        await self._derive("crisi", f"Detector de crisi ({hit['categoria']}): {text[:300]}")
                        return await self.hang_up(f"crisi:{hit['categoria']}")
                    if self.agent is None:
                        await self.say(FALLBACK_SYSTEM[self.idioma.actual])
                        return await self.hang_up("sense_agent")
                    try:
                        self.agent.cut = lambda: self.interrupted  # the agent stops where the citizen cut in
                        turn = await self.agent.turn(text, self.say_answer, idioma=self.idioma.actual)
                    except Exception as e:  # noqa: BLE001 - the LLM or MCP failed: never leave the line dead
                        logger.exception(f"agent turn failed: {e}")
                        await self.say(FALLBACK_SYSTEM[self.idioma.actual])
                        return await self.hang_up("error_agent")
                    if self.heard_n is not None:  # cut while the turn was still running: what came after too
                        self.agent.keep_heard(self.heard_n)
                    self.events.append({"t": round(time.monotonic(), 3), "torn": {k: v for k, v in turn.items()
                                                                                  if k != "text"}})
                    if self.agent.derivat:
                        if consola.HUB.consoles and consola.HUB.call_id == call_id:  # an operator is watching
                            return await self.hand_over("agent")
                        return await self.hang_up("derivat")
                    kp = None if self.keypad_offered or self.interrupted else teclat.offer(turn["text"])
                    if kp:  # once per call: invite the keypad for the DNI/NIE, postal code and IBAN
                        self.keypad_offered, line = True, kp[1]
                        await self.say(line, force=True, teclat=True)
                        # said, not put in the agent's history: the model never saw it in training (export_sft
                        # strips it) and in the live call of 29/11 it read it out again instead of asking the fields
                        self.keypad_said = (None, line)
                finally:
                    self.busy, self.last_activity, self.current_mark = False, time.monotonic(), None

        async def _derive(self, motiu, resum):
            if self.agent is None:
                return
            try:
                await self.agent.session.call_tool("derivar_a_huma", {"motiu": motiu, "resum": resum})
            except Exception as e:  # noqa: BLE001
                logger.error(f"derivar_a_huma failed: {e}")

        # ---------------------------------------------------------------- the operator takes the call
        def request_operator(self, origen):
            """From the console's button (another task): hand over without waiting for the turn in progress."""
            if not self.operator and not self.ending:
                self.create_task(self.hand_over(origen), "operator")

        async def hand_over(self, origen):
            """Digui says the handover line and stops answering; then the console's microphone is the line."""
            if self.operator or self.ending:
                return
            self.operator = "pendent"
            self.events.append({"t": round(time.monotonic(), 3), "operador": "demanat", "origen": origen})
            if self.ticker:
                await self.cancel_task(self.ticker)
                self.ticker = None
            if self.keys_timer:
                self.keys_timer.cancel()
                self.keys_timer = None
            if origen != "agent" and self.current and not self.current.done():
                await self.cancel_task(self.current)  # the answer in progress is not said
                self.busy = False
            if self.bot_speaking:
                await self.broadcast_interruption()  # nor what was queued of it
                self.heard.cut()
            self.handover_heard = False
            await self.say(HANDOVER[self.idioma.actual], force=True)
            self.live_timer = self.create_task(self._live_after(HANDOVER_MAX_S), "operator-live")
            if self.agent and origen != "agent":
                self.create_task(self._derive("peticio_usuari", "L'operador de la consola agafa la trucada."),
                                 "operator-derive")

        async def _live_after(self, seconds):
            await asyncio.sleep(seconds)  # the line's audio never started or stopped: go live anyway
            self.go_live()

        def go_live(self):
            if self.operator != "pendent":
                return
            self.operator = "en_linia"
            consola.HUB.set_live(call_id)
            self.events.append({"t": round(time.monotonic(), 3), "operador": "en_linia"})

        async def keys_done(self):
            keys, field = self.keys, teclat.guess_field(self.keys)  # keys are welcome at any point of the call
            self.keys = ""
            if self.keys_timer:
                self.keys_timer.cancel()
                self.keys_timer = None
            text = teclat.compose(field, keys) if field else None
            self.events.append({"t": round(time.monotonic(), 3), "teclat": keys, "camp": field, "ok": bool(text)})
            if self.operator:  # the operator hears the tones; nobody else answers
                return
            if text:
                self.create_task(self.citizen_turn(text), "turn-keypad")
            else:
                await self.say(KEYS_AGAIN, force=True)

        async def keys_wait(self):
            await asyncio.sleep(KEYS_TIMEOUT_S)  # no hash key: take what was typed
            self.keys_timer = None
            await self.keys_done()

        async def watch_silence(self):
            while not self.ending and not self.operator:
                await asyncio.sleep(1)
                if self.busy or self.user_speaking or self.bot_speaking:
                    self.last_activity = time.monotonic()
                    continue
                hit = self.silences.tick(time.monotonic() - self.last_activity, self.idioma.actual)
                if hit:
                    text, action = hit
                    await self.say(text, force=True)
                    if action == "penja":
                        await self.hang_up("silenci")

        # ---------------------------------------------------------------- frames
        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if isinstance(frame, StartFrame):
                await self.push_frame(frame, direction)
                try:
                    session, listing = await self.mcp.open()
                    self.agent = VoiceAgent(self.http, cfg.llm_url, cfg.llm_model, session, listing, mode=cfg.agent_mode,
                                            max_model_len=cfg.max_model_len, prompt=cfg.agent_prompt)
                    self.agent.on_tool = self.on_tool
                except Exception as e:  # noqa: BLE001
                    logger.error(f"no MCP for this call: {e}")
                await self.say(prompts.GREETING, force=True)  # after StartFrame, so downstream is running
                self.last_activity = time.monotonic()
                self.ticker = self.create_task(self.watch_silence(), "silences")
                return
            if isinstance(frame, (EndFrame, CancelFrame)):
                await self.shutdown()
                await self.push_frame(frame, direction)
                return
            if isinstance(frame, LLMContextFrame):  # the user aggregator closed a citizen turn
                if frame.speculation or self.ending:
                    return
                messages = frame.context.get_messages()
                n_user = sum(1 for m in messages if isinstance(m, dict) and m.get("role") == "user")
                if n_user > self.seen_user:  # a new citizen turn (never re-answer an old one)
                    self.seen_user = n_user
                    text = to_digits(last_user_text(messages))  # Whisper writes numbers as words
                    if text:
                        await self.start_turn(text)
                        return
                if self.operator:
                    return
                # speech without a transcript: say so instead of going quiet
                self.create_task(self.say(NOT_UNDERSTOOD[self.idioma.actual], force=True), "not-understood")
                return  # consumed: there is no Pipecat LLM after this processor
            if isinstance(frame, InputDTMFFrame):
                key = frame.button.value
                self.silences.reset()
                self.last_activity = time.monotonic()
                if key == "#":
                    await self.keys_done()
                else:
                    self.keys += key
                    if self.keys_timer:
                        self.keys_timer.cancel()
                    self.keys_timer = asyncio.ensure_future(self.keys_wait())
                return
            if isinstance(frame, InterruptionFrame):
                self.cut_in()  # the rest of this answer is not said; tools already called still finish
            elif isinstance(frame, UserStartedSpeakingFrame):
                self.user_speaking = True
                self.silences.reset()
            elif isinstance(frame, UserStoppedSpeakingFrame):
                self.user_speaking, self.last_activity = False, time.monotonic()
            elif isinstance(frame, BotStartedSpeakingFrame):
                self.bot_speaking = True
                self.handover_heard = self.operator == "pendent"
            elif isinstance(frame, BotStoppedSpeakingFrame):
                self.bot_speaking, self.last_activity = False, time.monotonic()
                self.bot_stopped_at = self.last_activity
                if self.operator == "pendent" and self.handover_heard:
                    self.go_live()
            await self.push_frame(frame, direction)

        def on_tool(self, entry):
            self.events.append({"t": round(time.monotonic(), 3), "eina": entry})
            if entry.get("fase") == "fi" and consola.HUB.consoles and consola.HUB.call_id == call_id:
                self.create_task(self.refresh_file(), "file-state")

        async def refresh_file(self):
            """The MCP session state after a tool call, for the console's file panel."""
            token = os.environ.get("MCP_ADMIN_TOKEN")
            try:
                r = await self.http.get(f"{cfg.mcp_url}/admin/{self.mcp.sid}/state",
                                        headers={"Authorization": f"Bearer {token}"} if token else {}, timeout=5)
                r.raise_for_status()
                self.events.append({"t": round(time.monotonic(), 3), "expedient": consola.file_summary(r.json())})
            except Exception as e:  # noqa: BLE001 - the panel just stays as it was
                logger.warning(f"MCP state for the console: {e}")

        async def shutdown(self):
            self.ending = True
            if self.live_timer:
                await self.cancel_task(self.live_timer)
                self.live_timer = None
            if self.ticker:
                await self.cancel_task(self.ticker)
                self.ticker = None
            await self.mcp.close()
            await self.http.aclose()
            save_log(cfg, call_id, self)

    return CallProcessor()


ECHO_AFTER_S = 2.5  # a transcript of Digui's own words this soon after it stopped is the phone's echo
KEYS_TIMEOUT_S = 5
HANDOVER_MAX_S = 12  # if the line's audio never starts or stops, never leave the operator waiting longer
SUBSCRIBERS = {}  # call id -> queues of the /prova pages watching that call


class EventLog(list):
    """The call log, also streamed to any test page watching the call."""

    def __init__(self, call_id):
        super().__init__()
        self.call_id = call_id

    def append(self, event):
        super().append(event)
        for q in SUBSCRIBERS.get(self.call_id, []):
            q.put_nowait(event)
        consola.HUB.publish(self.call_id, event)  # masked there; only the active call reaches the console




def last_user_text(messages):
    for m in reversed(messages):
        if (m.get("role") if isinstance(m, dict) else None) == "user":
            c = m.get("content")
            if isinstance(c, list):
                c = " ".join(p.get("text", "") for p in c if isinstance(p, dict))
            return (c or "").strip()
    return ""


def save_log(cfg, call_id, proc):
    import json
    import pathlib
    try:
        out = pathlib.Path(cfg.log_dir)
        out.mkdir(parents=True, exist_ok=True)
        record = {"call_id": call_id, "events": proc.events,
                  "turns": proc.agent.log if proc.agent else [], "messages": proc.agent.messages if proc.agent else []}
        (out / f"{call_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1))
    except Exception as e:  # noqa: BLE001
        logger.error(f"call log not saved: {e}")


# -------------------------------------------------------------------------------------------------- the call


async def run_call(websocket, cfg: Config, stt=None, tts=None):
    """Serve one Twilio Media Streams websocket until the call ends."""
    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.workers.runner import WorkerRunner
    from pipecat.pipeline.worker import PipelineParams, PipelineWorker
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.aggregators.llm_response_universal import LLMUserAggregator, LLMUserAggregatorParams
    from pipecat.runner.utils import parse_telephony_websocket
    from pipecat.serializers.twilio import TwilioFrameSerializer
    from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

    raw, websocket = websocket, consola.TapWebSocket(websocket)  # copies both legs' audio to the console
    kind, call = await parse_telephony_websocket(websocket)
    if kind != "twilio":
        raise ValueError(f"only Twilio Media Streams is wired, got {kind}")
    call_id = call["call_id"] or call["stream_id"]
    websocket.call_id = call_id
    sid, token = os.environ.get("TWILIO_ACCOUNT_SID"), os.environ.get("TWILIO_AUTH_TOKEN")
    # Without Twilio credentials (/prova, /telefon from the browser) there is no Twilio call to hang up
    serializer = TwilioFrameSerializer(stream_sid=call["stream_id"], call_sid=call["call_id"],
                                       account_sid=sid, auth_token=token,
                                       params=TwilioFrameSerializer.InputParams(auto_hang_up=bool(sid and token)))
    transport = FastAPIWebsocketTransport(websocket=websocket, params=FastAPIWebsocketParams(
        audio_in_enabled=True, audio_out_enabled=True, add_wav_header=False, serializer=serializer))
    call_proc = make_call_processor(cfg, call_id)
    more = call_proc.more_coming  # a gap between sentences of the answer, not its end (interrupcions)
    stt = stt or (make_remote_stt(cfg, more) if cfg.asr_url else make_stt(cfg, more))
    tts = tts or make_tts(cfg)
    user = LLMUserAggregator(LLMContext(), params=LLMUserAggregatorParams(
        vad_analyzer=SileroVADAnalyzer(), user_turn_stop_timeout=cfg.turn_stop_timeout,
        user_turn_strategies=interrupcions.turn_strategies(cfg.interrupt_min_words, on_short=call_proc.short_answer,
                                                           more_coming=more, said=call_proc.heard.said)))
    logger.info(f"call {call_id}: llm {cfg.llm_url} ({cfg.llm_model}, {cfg.agent_mode}, prompt {cfg.agent_prompt}), "
                f"mcp {cfg.mcp_url}")
    line = consola.Line(raw, call["stream_id"], lambda: call_proc.request_operator("boto"))
    pipeline = Pipeline([transport.input(), stt, user, call_proc, tts, transport.output(),
                         interrupcions.heard_processor(call_proc.heard)])
    worker = PipelineWorker(pipeline, params=PipelineParams(audio_in_sample_rate=8000, audio_out_sample_rate=8000,
                                                            enable_metrics=True))

    runner = WorkerRunner(handle_sigint=False)

    @transport.event_handler("on_client_disconnected")
    async def _disconnected(_transport, _ws):
        await runner.cancel()

    consola.HUB.open_call(call_id, line)
    try:
        await runner.add_workers(worker)
        await runner.run()
    finally:
        consola.HUB.close_call(call_id)


_SHARED = {}


def with_early_words(cls, cfg, more_coming=None):
    """The STT class that also transcribes speech over Digui as it goes, when words decide the cut."""
    if cfg.interrupt_min_words <= 1:
        return cls
    return interrupcions.early_words(cls, every_s=cfg.interrupt_every, more_coming=more_coming)


def make_remote_stt(cfg, more_coming=None):
    """Whisper on another machine (eval/voz/asr_server.py on MN5, through the tunnel): the box has no usable GPU."""
    from pipecat.frames.frames import ErrorFrame, TranscriptionFrame
    from pipecat.services.stt_service import SegmentedSTTService
    from pipecat.utils.time import time_now_iso8601

    class RemoteWhisperSTTService(SegmentedSTTService):
        def __init__(self, **kw):
            from pipecat.services.settings import STTSettings
            super().__init__(ttfs_p99_latency=cfg.stt_ttfs,
                             settings=STTSettings(model="whisper-3370h-remote", language=cfg.stt_language or None), **kw)
            self._http = httpx.AsyncClient(timeout=httpx.Timeout(30, connect=5))

        @property
        def wants_wav_segments(self):
            return False

        @property
        def segment_sample_rate(self):
            return 16000

        def can_generate_metrics(self):
            return True

        async def run_stt(self, audio: bytes):
            await self.start_processing_metrics()
            try:
                r = await self._http.post(f"{cfg.asr_url}/transcribe", params={"language": cfg.stt_language or "auto"},
                                          content=audio)
                r.raise_for_status()
                text = r.json().get("text", "")
            except Exception as e:  # noqa: BLE001 - one lost turn, not a dead call
                logger.error(f"remote ASR failed: {e}")
                yield ErrorFrame(error=f"remote ASR failed: {e}")
                return
            finally:
                await self.stop_processing_metrics()
            if text:
                yield TranscriptionFrame(text, self._user_id, time_now_iso8601(), None)

    return with_early_words(RemoteWhisperSTTService, cfg, more_coming)()


class BeamWhisper:
    """A faster-whisper model whose transcribe() uses a fixed beam (Pipecat's service does not expose it)."""

    def __init__(self, model, beam):
        self.model, self.beam = model, beam

    def transcribe(self, audio, **kw):
        return self.model.transcribe(audio, beam_size=self.beam, **kw)

    def __getattr__(self, name):
        return getattr(self.model, name)


def make_stt(cfg, more_coming=None):
    """Whisper, with one loaded model shared by every call (loading large-v3 takes seconds and 3 GB), beam 1 and
    up to STT_WORKERS transcriptions at once (each call's runs in its own thread)."""
    from pipecat.services.whisper.stt import WhisperSTTService

    class SharedWhisperSTTService(WhisperSTTService):
        def _load(self):
            key = (cfg.stt_model, cfg.stt_device, cfg.stt_compute, cfg.stt_beam, cfg.stt_workers)
            if key not in _SHARED:
                from faster_whisper import WhisperModel
                model = WhisperModel(self._settings.model, device=self._device, compute_type=self._compute_type,
                                     num_workers=max(1, cfg.stt_workers))
                _SHARED[key] = BeamWhisper(model, cfg.stt_beam)
            self._model = _SHARED[key]
            unsupported = self._unsupported_language()
            if unsupported:
                raise ValueError(unsupported)

    return with_early_words(SharedWhisperSTTService, cfg, more_coming)(
        device=cfg.stt_device, compute_type=cfg.stt_compute, ttfs_p99_latency=cfg.stt_ttfs,
        settings=WhisperSTTService.Settings(model=cfg.stt_model, language=cfg.stt_language or None,
                                            no_speech_prob=cfg.stt_no_speech))


def tts_voice(cfg):
    """(voice, cache) shared by every call, built once. The cache starts warming the fixed lines in the background
    at once, so the server takes calls while it fills (a line not cached yet is synthesised when said)."""
    if "tts" in _SHARED:
        return _SHARED["tts"]
    from gencat.voz import frases
    from gencat.voz.tts import FallbackVoice, PhraseCache, RemoteVoice

    def matxa():
        from gencat.voz.matxa import MatxaVoice
        return MatxaVoice(speaker=cfg.tts_speaker, use_cuda=cfg.tts_cuda)

    if cfg.tts_engine == "matxa":
        voice = matxa()
    elif cfg.tts_engine == "omnivoice":
        if cfg.tts_url:
            primary = RemoteVoice(cfg.tts_url, timeout=float(os.environ.get("TTS_REMOTE_TIMEOUT", "4")))
        else:  # on this machine's GPU (never on the box: it has no GPU to spare)
            from gencat.voz.omnivoice import OmniVoiceVoice
            primary = OmniVoiceVoice.from_env()
        backup = None
        if cfg.tts_fallback:
            try:
                backup = matxa()
            except Exception as e:  # noqa: BLE001 - no backup is not a reason to refuse calls
                logger.warning(f"no Matxa backup for OmniVoice: {e}")
        voice = FallbackVoice(primary, backup, on_fallback=lambda e: logger.error(f"OmniVoice failed, Matxa says it: {e}"))
    else:
        raise ValueError(f"TTS_ENGINE must be omnivoice or matxa, not {cfg.tts_engine!r}")
    cache = PhraseCache()
    cache.warm_in_background(voice, frases.spoken())
    _SHARED["tts"] = (voice, cache)
    logger.info(f"TTS: {cfg.tts_engine}{' at ' + cfg.tts_url if cfg.tts_url else ''}, warming "
                f"{len(frases.spoken())} fixed lines")
    return _SHARED["tts"]


def make_tts(cfg):
    from gencat.voz.tts import make_service
    voice, cache = tts_voice(cfg)
    return make_service(voice, cache=cache, model=cfg.tts_engine, stop_frame_timeout_s=cfg.tts_timeout)


TEXT_SESSIONS = {}  # sid -> (McpConnection, VoiceAgent, last use)


async def text_session(cfg, sid, reset=False):
    """A text chat's agent and MCP session, kept for 30 minutes of inactivity."""
    now = time.monotonic()
    for old in [k for k, (_, _, t) in TEXT_SESSIONS.items() if now - t > 1800 or (reset and k == sid)]:
        conn, agent, _ = TEXT_SESSIONS.pop(old)
        await conn.close()
        await agent.client.aclose()
    if sid not in TEXT_SESSIONS:
        conn = McpConnection(cfg.mcp_url, f"text-{sid}", cfg.mcp_fixture)
        session, listing = await conn.open()
        client = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=5))
        TEXT_SESSIONS[sid] = (conn, VoiceAgent(client, cfg.llm_url, cfg.llm_model, session, listing,
                                               mode=cfg.agent_mode, max_model_len=cfg.max_model_len,
                                               prompt=cfg.agent_prompt), now)
    conn, agent, _ = TEXT_SESSIONS[sid]
    TEXT_SESSIONS[sid] = (conn, agent, now)
    return agent


def app(cfg: Config | None = None):
    import json
    import pathlib
    import re

    from fastapi import FastAPI, Request, WebSocket
    from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
    cfg = cfg or Config()
    prompts.agent_prompt(cfg.agent_prompt)  # a typo in AGENT_PROMPT fails at start, not on the first call
    api = FastAPI()

    @api.on_event("startup")
    async def _warm_tts():  # the fixed lines are ready before the first call, not during it
        try:
            await asyncio.to_thread(tts_voice, cfg)
        except Exception as e:  # noqa: BLE001 - each call retries, and says why it cannot speak
            logger.error(f"TTS not ready at start: {e}")

    @api.get("/health")
    async def health():
        return PlainTextResponse("ok")

    @api.get("/health/tts")
    async def health_tts():
        voice, cache = _SHARED.get("tts", (None, None))
        if voice is None:
            return JSONResponse({"ready": False}, status_code=503)
        return JSONResponse({"engine": cfg.tts_engine, "url": cfg.tts_url or None, "sample_rate": voice.sample_rate,
                             "fixed_ready": cache.ready.is_set(), "fixed_sentences": len(cache), "hits": cache.hits,
                             "misses": cache.misses, "warm_s": cache.warm_s, "errors": cache.errors[:5],
                             "fallbacks": getattr(voice, "fallbacks", 0)})

    @api.post("/twiml")
    async def twiml(request: Request):
        """What Twilio fetches when the number rings: open a Media Stream to /ws on PUBLIC_HOST."""
        host = os.environ.get("PUBLIC_HOST") or request.headers.get("host", "")
        return Response(f'<?xml version="1.0" encoding="UTF-8"?><Response><Connect><Stream url="wss://{host}/ws"/>'
                        f'</Connect><Pause length="40"/></Response>', media_type="application/xml")

    @api.get("/prova", response_class=HTMLResponse)
    async def prova():
        """Test page: a phone in the browser (same Twilio protocol on /ws) and a text chat. Tailnet only."""
        return (pathlib.Path(__file__).parent / "web" / "prova.html").read_text(encoding="utf-8")

    @api.get("/prova/events/{call_id}")
    async def prova_events(call_id: str):
        q = asyncio.Queue()
        SUBSCRIBERS.setdefault(call_id, []).append(q)

        async def stream():
            try:
                yield "retry: 2000\n\n"
                while True:
                    try:
                        ev = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"data: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
            finally:
                SUBSCRIBERS.get(call_id, []).remove(q)

        return StreamingResponse(stream(), media_type="text/event-stream")

    @api.post("/prova/chat")
    async def prova_chat(body: dict):
        """One text turn with the same agent, tools and crisis rules as the phone (no audio, no keypad)."""
        sid = re.sub(r"[^A-Za-z0-9_-]", "", str(body.get("sid", "")))[:40] or "prova"
        text = str(body.get("text", ""))[:2000]
        chat = await text_session(cfg, sid, reset=bool(body.get("reset")))

        async def stream():
            q = asyncio.Queue()

            async def say(sentence):
                await q.put({"agent": sentence})

            async def work():
                try:
                    hit = crisi.detect(text)
                    if hit["categoria"]:
                        await say(crisi.answer(hit["categoria"]))
                        await chat.session.call_tool("derivar_a_huma", {"motiu": "crisi", "resum": text[:300]})
                        await q.put({"fi": f"crisi:{hit['categoria']}"})
                    elif text:
                        turn = await chat.turn(text, say)
                        await q.put({"torn": {k: v for k, v in turn.items() if k != "text"}})
                    else:
                        await say(prompts.GREETING)
                except Exception as e:  # noqa: BLE001
                    logger.exception("prova chat failed")
                    await q.put({"error": f"{type(e).__name__}: {e}"[:300]})
                await q.put(None)

            task = asyncio.create_task(work())
            while (ev := await q.get()) is not None:
                yield f"data: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
            await task

        return StreamingResponse(stream(), media_type="text/event-stream")

    web = pathlib.Path(__file__).parent / "web"
    static_types = {".js": "text/javascript", ".png": "image/png", ".svg": "image/svg+xml", ".css": "text/css"}

    def page(name):  # no caching: the demo pages change until the last minute
        return HTMLResponse((web / name).read_text(encoding="utf-8"), headers={"Cache-Control": "no-cache"})

    @api.get("/telefon", response_class=HTMLResponse)
    async def telefon():
        """The call as the iPhone's Phone app (a PWA for the demo phone): same /ws as Twilio, with the keypad."""
        return page("telefon.html")

    @api.get("/telefon.webmanifest")
    async def telefon_manifest():
        return Response((web / "telefon.webmanifest").read_bytes(), media_type="application/manifest+json",
                        headers={"Cache-Control": "no-cache"})

    @api.get("/web/{name}")
    async def web_file(name: str):
        path = web / name
        kind = static_types.get(path.suffix)
        if not kind or not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", name) or not path.is_file():
            return PlainTextResponse("not found", status_code=404)
        return Response(path.read_bytes(), media_type=kind, headers={"Cache-Control": "no-cache"})

    @api.get("/consola", response_class=HTMLResponse)
    async def consola_page():
        """The operator console: the active call live (also inside the pitch deck's iframe: no frame headers)."""
        return page("consola.html")

    @api.get("/consola/events")
    async def consola_events():
        q = consola.HUB.subscribe()

        async def stream():
            try:
                yield "retry: 1000\n\n"
                while True:
                    try:
                        ev = await asyncio.wait_for(q.get(), timeout=15)
                        yield f"data: {json.dumps(ev, ensure_ascii=False, default=str)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": ping\n\n"
            finally:
                consola.HUB.unsubscribe(q)

        return StreamingResponse(stream(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @api.post("/consola/operador")
    async def consola_operador():
        """«Passa a una persona»: Digui says the handover line and the console's microphone takes the call."""
        ok = consola.HUB.take_over()
        return JSONResponse({"ok": ok} if ok else {"ok": False, "error": "No hi ha cap trucada activa."},
                            status_code=200 if ok else 409)

    @api.websocket("/consola/audio")
    async def consola_audio(websocket: WebSocket):
        """Both legs of the active call to the room (tag byte + μ-law 8 kHz); the operator's microphone back."""
        await websocket.accept()
        q = consola.HUB.listen()

        async def pump():
            while True:
                await websocket.send_bytes(await q.get())

        task = asyncio.create_task(pump())
        try:
            while True:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if message.get("bytes"):
                    await consola.HUB.operator_audio(message["bytes"])
        except Exception:  # noqa: BLE001 - the console closed
            pass
        finally:
            consola.HUB.unlisten(q)
            task.cancel()

    @api.websocket("/ws")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        try:
            await run_call(websocket, cfg)
        except Exception as e:  # noqa: BLE001
            logger.exception(f"call failed: {e}")

    return api


def main(argv=None):
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    uvicorn.run(app(), host="127.0.0.1", port=args.port)  # localhost only; see the module docstring


if __name__ == "__main__":
    main()
