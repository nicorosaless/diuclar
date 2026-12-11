"""The operator console's side of the voice server: what the consoles see and hear of the calls.

- `mask`: DNI/NIE and IBAN never leave the server unmasked (`12345678Z` → `****5678Z`), in values and in free text,
  including the keys typed on the keypad. The call log on disk keeps the raw values; only the console feed is masked.
- `Hub` (one per server, `HUB`): every call on the line, each with its masked events and a backlog for a console that
  opens mid-call, the alerts and the procedure derived from them, its audio, and what the dashboard shows of it:
  en curs (grey), needs a person (red: a crisis or Digui handing it over), with the operator, or resolved (green).
- `mount`: the console's routes (dashboard, one call's page, their feeds, «Atén la trucada», the audio), shared by the
  voice server and the scripted demo.
- Audio: `TapWebSocket` wraps the Twilio websocket Pipecat reads and writes, and copies the citizen's frames (inbound)
  and the agent's (outbound, already paced in real time by Pipecat) to every console on `/consola/audio`. Each binary
  message is one tag byte and μ-law 8 kHz bytes: the console plays the two legs on their own timelines, which mixes
  them in the room without a server clock.
- Operator mode: once the agent has said the handover line and an operator has attended the call, the console's
  microphone (μ-law frames on the same websocket) is sent to the citizen as Twilio media, and the outbound leg is no
  longer copied to the room (it would be the operator's own voice through the PA, an echo loop).

No Pipecat import here, so this is tested without audio.
"""
import asyncio
import base64
import json
import re
import time

LEG_CLEAR, LEG_CITIZEN, LEG_AGENT = 0, 1, 2  # first byte of each /consola/audio message
AUDIO_QUEUE = 250  # 5 s of 20 ms frames per console; a slow console drops audio instead of slowing the call

# a DNI/NIE with its letter, digits possibly grouped ("12 345 678 Z", "12.345.678-Z"); without the letter only the
# 8 digits as one block (keypad, ITN), so dates, amounts and phone numbers are left alone
DNI_LETTER = re.compile(r"(?<![A-Za-z0-9])(?<!\d[ .])([XYZxyz][ .\-]?)?((?:\d[ .]?){6,7}\d)[ .\-]?([A-Za-z])(?![A-Za-z0-9])")
DNI_DIGITS = re.compile(r"(?<![A-Za-z0-9*])(?<!\d[ .])(\*[012]\d{7}|[XYZxyz]\d{7}|\d{8})(?![A-Za-z0-9])(?![ .]\d)")
IBAN = re.compile(r"(?<![A-Za-z0-9])([A-Z]{2}\d{2})((?:[ ]?[A-Z0-9]){11,30})(?![A-Za-z0-9])")
DNI_KEYS = {"dni", "nie", "dni_nie", "document"}
IBAN_KEYS = {"iban"}
PLAIN_KEYS = {"franja_id", "codi_cita", "numero_registre", "oficina_id", "tramit_id"}  # ids, never personal data:
# a slot «20261215-0930» has eight digits in a row and would read as a DNI
DROP_KEYS = {"tts"}  # the spoken form spells the DNI out in words; the console shows the written one


def _tail(digits, letter=""):
    return "****" + digits[-4:] + letter.upper()


def mask_text(text):
    def letter(m):
        digits = re.sub(r"\D", "", m.group(2))
        if len(digits) + (1 if m.group(1) else 0) not in (8, 9) or (m.group(1) and len(digits) != 7):
            return m.group(0)
        return _tail(digits, m.group(3))

    text = DNI_LETTER.sub(letter, text)
    text = DNI_DIGITS.sub(lambda m: _tail(re.sub(r"\D", "", m.group(1))), text)
    return IBAN.sub(lambda m: m.group(1) + " **** " + re.sub(r"\s", "", m.group(2))[-4:], text)


def mask(obj, key=None):
    """A copy of an event with every DNI/NIE and IBAN masked."""
    if isinstance(obj, dict):
        return {k: mask(v, k) for k, v in obj.items() if k not in DROP_KEYS}
    if isinstance(obj, (list, tuple)):
        return [mask(v) for v in obj]
    if isinstance(obj, str):
        if key in PLAIN_KEYS:
            return obj
        if re.fullmatch(r"\*{4}\d{0,4}[A-Za-z]?|[A-Z]{2}\d{2} \*{4} [A-Z0-9]{4}", obj):
            return obj  # already masked: the file summary is masked again when the hub publishes it
        if key in DNI_KEYS and obj.strip():
            v = re.sub(r"[\s.\-]", "", obj)
            m = re.fullmatch(r"\*?[XYZxyz0-2]?(\d*?)(\d{1,4})([A-Za-z]?)", v)
            return _tail(m.group(1) + m.group(2), m.group(3)) if m else "****"
        if key == "teclat" and len(re.sub(r"\D", "", obj)) >= 7:  # whatever was typed, even a malformed DNI
            return "****" + re.sub(r"\D", "", obj)[-4:]
        if key in IBAN_KEYS and obj.strip():
            v = re.sub(r"\s", "", obj)
            return v[:4] + " **** " + v[-4:]
        return mask_text(obj)
    return obj


# ---------------------------------------------------------------------------------------------- alerts

FIELD_NAMES = {"dni": "DNI/NIE", "cp": "codi postal", "iban": "IBAN", "tel": "telèfon"}
DERIVE_REASONS = {"peticio_usuari": "ho demana el ciutadà", "fora_abast": "fora de l'àmbit", "crisi": "crisi",
                  "errors_reconeixement": "no s'entén la veu", "dades_invalides": "dades no vàlides",
                  "verificador": "el verificador no deixa respondre", "altre": "altre motiu"}
CRISIS = {"suicidi": "risc de suïcidi", "violencia": "violència", "emergencia": "emergència"}
DNI_ERROR = re.compile(r'"camp":\s*"(dni|nie|dni_nie)[^"]*"')


def alerts(ev):
    """The console alerts an event raises: [{"tipus", "titol", "detall"}] (event already masked)."""
    out = []
    if "teclat" in ev:
        field, keys = ev.get("camp"), ev.get("teclat") or ""
        name = FIELD_NAMES.get(field, "dades")
        out.append({"tipus": "teclat", "titol": "Entrada per teclat",
                    "detall": f"{name}: {keys}" + ("" if ev.get("ok") else " · no s'ha pogut llegir")})
        if field == "dni" and not ev.get("ok"):
            out.append({"tipus": "dni", "titol": "DNI no vàlid", "detall": f"Teclejat: {keys}"})
    if "fusio" in ev:
        out.append({"tipus": "fusio", "titol": "Torns fusionats",
                    "detall": "El ciutadà només feia una pausa: s'ha respost tot junt."})
    if "interrupcio" in ev:
        lost = len((ev["interrupcio"] or {}).get("no_dites") or [])
        out.append({"tipus": "interrupcio", "titol": "El ciutadà interromp",
                    "detall": "Diuclar calla" + (f"; no diu {lost} frase{'s' if lost != 1 else ''} de la resposta"
                                               if lost else "")})
    if "crisi" in ev:
        out.append({"tipus": "crisi", "titol": "Crisi detectada",
                    "detall": f"{CRISIS.get(ev['crisi'], ev['crisi'])}: resposta fixa amb el 112 i el 024"})
    if ev.get("operador") == "demanat":
        who = "L'operador ha agafat la trucada" if ev.get("origen") == "boto" else "L'agent passa la trucada"
        out.append({"tipus": "derivacio", "titol": "Passa a una persona", "detall": who})
    torn = ev.get("torn") or {}
    ver = torn.get("verificador") or {}
    if ver.get("motius"):
        out.append({"tipus": "verificador", "titol": "Verificador: frase regenerada",
                    "detall": "; ".join(ver["motius"])[:200]})
    for cut in ver.get("retallat") or []:
        out.append({"tipus": "verificador", "titol": "Verificador: frase retallada",
                    "detall": f"«{cut.get('frase', '')[:120]}» · {'; '.join(cut.get('motius') or [])[:120]}"})
    tool = ev.get("eina") or {}
    if tool.get("fase") == "fi":
        name, code, excerpt = tool.get("name"), tool.get("error_code"), tool.get("result_excerpt") or ""
        if name in ("validar_formulari", "presentar_sollicitud") and DNI_ERROR.search(excerpt) and (
                not tool.get("ok") or re.search(r'"errors":\s*\[\s*\{', excerpt)):
            out.append({"tipus": "dni", "titol": "DNI no vàlid", "detall": "La lletra o el número no quadren"})
        if code == "FORA_ABAST":
            out.append({"tipus": "fora_abast", "titol": "Fora d'àmbit", "detall": "Tràmit no curat per l'agent"})
        if name == "buscar_tramit" and '"altra_administracio"' in excerpt:
            m = re.search(r'"altra_administracio":\s*\{\s*"titol":\s*"([^"]*)', excerpt)
            out.append({"tipus": "fora_abast", "titol": "Fora d'àmbit",
                        "detall": f"És d'una altra administració{': ' + m.group(1) if m else ''}"})
        if name == "derivar_a_huma" and tool.get("ok"):
            motiu = (tool.get("args") or {}).get("motiu", "")
            out.append({"tipus": "derivacio", "titol": "Derivació a una persona",
                        "detall": DERIVE_REASONS.get(motiu, motiu or "sense motiu")})
            if motiu == "fora_abast":
                out.append({"tipus": "fora_abast", "titol": "Fora d'àmbit", "detall": "L'agent ho deriva"})
    return out


def procedure(tool, current):
    """The procedure in progress after a finished tool call: {"id", "titol"} or the current one."""
    if tool.get("fase") != "fi" or not tool.get("ok"):
        return current
    args, excerpt = tool.get("args") or {}, tool.get("result_excerpt") or ""
    title = re.search(r'"titol":\s*"([^"]+)"', excerpt)
    if tool.get("name") == "ver_tramit" or (args.get("id") and tool.get("name") in (
            "validar_formulari", "presentar_sollicitud")):
        tid = str(args.get("id") or "")
        same = current and current.get("id") == tid
        return {"id": tid, "titol": title.group(1) if title else (current or {}).get("titol", "") if same else ""}
    if tool.get("name") == "buscar_tramit" and not current and title:
        tid = re.search(r'"id":\s*"([^"]+)"', excerpt)
        return {"id": tid.group(1) if tid else "", "titol": title.group(1), "candidat": True}
    return current


def file_summary(state):
    """What the console shows of the MCP session state (GET /admin/{session}/state), masked."""
    state = state or {}
    val = (state.get("validacions") or [None])[-1]
    out = {"validacio": None, "sollicituds": [], "cites": [], "derivacions": [], "expedients": []}
    if val:
        res = val.get("resultat") or val
        out["validacio"] = {"tramit_id": val.get("tramit_id") or val.get("id"), "ok": res.get("ok"),
                            "falten": res.get("falten") or [], "errors": res.get("errors") or [],
                            "dades": val.get("dades") or {}}
    for s in state.get("sollicituds") or []:
        out["sollicituds"].append({"numero_registre": s.get("numero_registre"), "tramit_id": s.get("tramit_id"),
                                   "data": s.get("data")})
    for c in state.get("cites") or []:
        out["cites"].append({"codi_cita": c.get("codi_cita"), "oficina_id": c.get("oficina_id"),
                             "franja_id": c.get("franja_id"), "motiu": c.get("motiu")})
    for d in state.get("derivacions") or []:
        out["derivacions"].append({"motiu": d.get("motiu"), "resum": d.get("resum")})
    for e in state.get("expedients") or []:
        if e.get("origen") != "fixture":
            out["expedients"].append({"numero_registre": e.get("numero_registre"), "estat": e.get("estat")})
    return mask(out)


# ---------------------------------------------------------------------------------------------- the hub

TOPICS = {"oficines_properes": "Cita prèvia", "disponibilitat_cita": "Cita prèvia", "reservar_cita": "Cita prèvia",
          "estat_expedient": "Estat d'un expedient"}  # what a call is about when it is not a procedure
KEEP_ENDED = 40  # ended calls kept for a detail page opened late
DONE_ON_BOARD = 6  # the last calls that ended (resolved or reviewed) stay at the bottom of the dashboard


class Call:
    """One call as the consoles see it: its masked events and what the dashboard shows of it."""

    def __init__(self, call_id, line=None):
        self.id, self.line, self.started, self.ended = call_id, line, time.monotonic(), None
        self.live = False          # the console's microphone is the line
        self.attended = False      # an operator took it: «Atén la trucada» or «Passa a una persona»
        self.reviewed = False      # ended needing attention, and an operator has looked at it
        self.attention = None      # why it needs a person: "crisi" / "derivacio"
        self.flagged = None        # when it started to need a person (monotonic)
        self.reason, self.result, self.last, self.topic = "", "", None, ""
        self.alerts, self.tramit, self.backlog = 0, None, []

    @property
    def state(self):
        """en_curs (grey) · atencio (red: needs a person) · operador (with the operator) · resolta (green)."""
        if self.attended and not self.ended:
            return "operador"
        if self.attention and not self.reviewed and not (self.attended and self.ended):
            return "atencio"
        return "resolta" if self.ended else "en_curs"

    def summary(self):
        now = self.ended or time.monotonic()
        waiting = round(now - self.flagged, 1) if self.flagged and self.state == "atencio" else None
        return {"id": self.id, "estat": self.state, "en_curs": self.ended is None, "s": round(now - self.started, 1),
                "espera": waiting,  # seconds it has been waiting for a person (red calls only; frozen once it ends)
                "motiu": self.reason, "tramit": (self.tramit or {}).get("titol") or self.topic, "ultima": self.last,
                "avisos": self.alerts, "resultat": self.result, "revisada": self.reviewed}


class Hub:
    """Every call the consoles can see. The dashboard follows all of them; a call's page follows one (or, without an
    id, the last one that started, as the single-call console did). Every method runs on the server's event loop."""

    def __init__(self):
        self.calls = {}                    # call id -> Call, in order of arrival
        self.current = None                # the last call that started
        self.subscribers = {}              # event queue -> call id it follows (None: the current call)
        self.listeners = {}                # audio queue -> call id it follows (None: the current call)
        self.watchers = set()              # dashboard queues
        self.on_air = None                 # the call the console's microphone goes to
        self.resolved = 0                  # calls that ended without needing a person, since the server started

    # ------------------------------------------------------------------ compatibility with the single-call console
    @property
    def call_id(self):
        return self.current

    @property
    def live(self):
        call = self.calls.get(self.current)
        return bool(call and call.live)

    def is_live(self, call_id):
        call = self.calls.get(call_id)
        return bool(call and call.live)

    # ------------------------------------------------------------------ calls
    def open_call(self, call_id, line=None):
        """A call started: on the dashboard at once, and the current one for a console without a call id.
        `line` sends media to the citizen, takes the call over (`take_over`) and lets the operator in (`attend`)."""
        self.calls.pop(call_id, None)
        call = self.calls[call_id] = Call(call_id, line)
        self.current = call_id
        self._send(call, {"tipus": "trucada", "call_id": call_id})
        self._dash(call)
        ended = [c for c in self.calls.values() if c.ended]
        for old in ended[:max(0, len(ended) - KEEP_ENDED)]:
            del self.calls[old.id]

    def close_call(self, call_id):
        call = self.calls.get(call_id)
        if call is None or call.ended:
            return
        call.line, call.live, call.ended = None, False, time.monotonic()
        if call.state == "resolta":
            self.resolved += 1
        if self.on_air == call_id:
            self.on_air = None
        self._send(call, {"tipus": "penjada"})
        self._dash(call)

    @property
    def consoles(self):
        """Somebody is watching: the agent's own handovers go to the operator instead of ending the call."""
        return bool(self.subscribers or self.watchers)

    def publish(self, call_id, event):
        call = self.calls.get(call_id)
        if call is None or call.ended:
            return
        ev = mask({k: v for k, v in event.items() if k != "t"})
        if not ev:
            return
        self._send(call, ev)
        for alert in alerts(ev):
            self._send(call, {"avis": alert})
            self._note_alert(call, alert)
        if "eina" in ev:
            tramit = procedure(ev["eina"], call.tramit)
            if tramit != call.tramit:
                call.tramit = tramit
                self._send(call, {"tramit": tramit})
        self._note(call, ev)
        if call.attention and call.flagged is None:
            call.flagged = time.monotonic()
        self._dash(call)

    def _note_alert(self, call, alert):
        call.alerts += 1
        if alert["tipus"] == "crisi":
            call.attention, call.reason = "crisi", f"Crisi: {alert['detall'].split(':')[0]}"
        elif alert["tipus"] == "derivacio" and alert["titol"].startswith("Derivació") and call.attention != "crisi":
            call.attention = "derivacio"
            call.reason = f"Derivada: {alert['detall']}"

    def _note(self, call, ev):
        for who, key in (("Ciutadà", "ciutada"), ("Digui", "agent")):
            if ev.get(key):
                call.last = {"qui": who, "text": ev[key]}
        tool = ev.get("eina") or {}
        if tool.get("fase") == "fi" and tool.get("ok") and tool.get("name") in TOPICS:
            call.topic = TOPICS[tool["name"]]
        if ev.get("operador") == "demanat":
            if ev.get("origen") == "agent":
                call.attention = call.attention or "derivacio"
                call.reason = call.reason or "Diuclar la passa a una persona"
            else:
                call.attended = True
        if "expedient" in ev:
            f = ev["expedient"] or {}
            if f.get("sollicituds"):
                call.result = f"Sol·licitud {f['sollicituds'][-1].get('numero_registre') or ''}".strip()
            elif f.get("cites"):
                call.result = f"Cita {f['cites'][-1].get('codi_cita') or ''}".strip()

    def _send(self, call, ev):
        ev = {"s": round(time.monotonic() - call.started, 1), **ev}
        if ev.get("tipus") == "trucada":
            call.backlog = [ev]
        else:
            call.backlog.append(ev)
        for q, follows in list(self.subscribers.items()):
            if follows == call.id or (follows is None and call.id == self.current):
                try:
                    q.put_nowait(ev)
                except asyncio.QueueFull:
                    pass

    def _dash(self, call):
        summary = call.summary()
        for q in list(self.watchers):
            try:
                q.put_nowait({"trucada": summary})
            except asyncio.QueueFull:
                pass

    def subscribe(self, call_id=None):
        """A console's event queue for one call (None: the current one), starting with the call so far."""
        q = asyncio.Queue(maxsize=2000)
        call = self.calls.get(call_id or self.current)
        # the call's clock now, so a console opened mid-call shows the right duration; then the call so far
        q.put_nowait({"rellotge": round((call.ended or time.monotonic()) - call.started, 1) if call else None,
                      "en_curs": bool(call and not call.ended), "operador": "en_linia" if call and call.live else None,
                      "atesa": bool(call and call.attended), "call_id": call.id if call else None})
        for ev in (call.backlog[-1500:] if call else []):
            q.put_nowait(ev)
        self.subscribers[q] = call_id
        return q

    def unsubscribe(self, q):
        self.subscribers.pop(q, None)

    def watch(self):
        """The dashboard's queue: every call that is on or needs a person, the last DONE_ON_BOARD that ended (oldest
        first), then each change."""
        q = asyncio.Queue(maxsize=2000)
        done = sorted((c for c in self.calls.values() if c.ended and c.state != "atencio"), key=lambda c: c.ended)
        q.put_nowait({"trucades": [c.summary() for c in self.calls.values() if not c.ended or c.state == "atencio"]
                      + [c.summary() for c in done[-DONE_ON_BOARD:]], "resoltes": self.resolved})
        self.watchers.add(q)
        return q

    def unwatch(self, q):
        self.watchers.discard(q)

    def reset(self):
        """Start the board from zero: forget every call that has ended and the resolved count. Calls still on the line
        stay. The dashboards get the new board at once."""
        self.calls = {k: c for k, c in self.calls.items() if not c.ended}
        if self.current not in self.calls:
            self.current = None
        if self.on_air not in self.calls:
            self.on_air = None
        self.resolved = 0
        snapshot = {"trucades": [c.summary() for c in self.calls.values()], "resoltes": 0}
        for q in list(self.watchers):
            try:
                q.put_nowait(snapshot)
            except asyncio.QueueFull:
                pass

    # ------------------------------------------------------------------ operator
    def take_over(self, call_id=None):
        """The console's «Passa a una persona». False when there is no call to take."""
        call = self.calls.get(call_id or self.current)
        if call is None or call.line is None:
            return False
        call.attended = True
        self.on_air = call.id
        call.line.take_over()
        self._send(call, {"operador": "atesa"})
        self._dash(call)
        return True

    def attend(self, call_id):
        """The dashboard's «Atén la trucada»: the operator joins a call Digui is handing over (it goes live once the
        handover line has been said), or reviews one that needed a person and has already ended."""
        call = self.calls.get(call_id)
        if call is None:
            return False
        if call.ended:
            call.reviewed = True
        else:
            call.attended = True
            self.on_air = call.id
            if call.line is not None:
                (getattr(call.line, "attend", None) or call.line.take_over)()
            self._send(call, {"operador": "atesa"})
        self._dash(call)
        return True

    def set_live(self, call_id):
        """The handover line was said: from now on the console's microphone is what the citizen hears."""
        call = self.calls.get(call_id)
        if call is not None and call.line is not None:
            call.live = True
            call.attended = True
            self.on_air = call_id
            self._dash(call)

    async def operator_audio(self, ulaw, call_id=None):
        call = self.calls.get(call_id or self.on_air or self.current)
        if call is not None and call.live and call.line is not None and ulaw:
            await call.line.send_media(ulaw)

    # ------------------------------------------------------------------ audio
    def listen(self, call_id=None):
        q = asyncio.Queue(maxsize=AUDIO_QUEUE)
        self.listeners[q] = call_id
        return q

    def unlisten(self, q):
        self.listeners.pop(q, None)

    def audio(self, call_id, leg, ulaw=b""):
        call = self.calls.get(call_id)
        if call is None or not self.listeners:
            return
        if call.live and leg in (LEG_AGENT, LEG_CLEAR):  # only the operator's own voice goes out now
            return
        message = bytes([leg]) + ulaw
        for q, follows in list(self.listeners.items()):
            if follows == call_id or (follows is None and call_id == self.current):
                try:
                    q.put_nowait(message)
                except asyncio.QueueFull:
                    pass


HUB = Hub()


class TapWebSocket:
    """The Twilio websocket as Pipecat sees it, copying the audio of both legs to the hub."""

    def __init__(self, websocket, hub=HUB):
        self._ws, self._hub = websocket, hub
        self.call_id = None

    def __getattr__(self, name):
        return getattr(self._ws, name)

    def _tap(self, text, leg):
        if self.call_id is None or not self._hub.listeners or '"event"' not in text:
            return
        try:
            msg = json.loads(text)
        except ValueError:
            return
        event = msg.get("event")
        if event == "media":
            self._hub.audio(self.call_id, leg, base64.b64decode(msg["media"]["payload"]))
        elif event == "clear" and leg == LEG_AGENT:
            self._hub.audio(self.call_id, LEG_CLEAR)

    async def receive(self):
        message = await self._ws.receive()
        if message.get("text"):
            self._tap(message["text"], LEG_CITIZEN)
        return message

    async def send_text(self, data):
        if self._hub.is_live(self.call_id) and '"clear"' in data:
            return  # the citizen spoke over the operator: nothing of the agent's is queued to clear
        self._tap(data, LEG_AGENT)
        await self._ws.send_text(data)


class Line:
    """What the hub can do to one call: send the operator's audio, hand the call over and let the operator in."""

    def __init__(self, websocket, stream_sid, take_over, attend=None):
        self.websocket, self.stream_sid, self._take_over, self._attend = websocket, stream_sid, take_over, attend
        self.lock = asyncio.Lock()

    def take_over(self):
        self._take_over()  # schedules the handover on the call's own tasks

    def attend(self):
        (self._attend or self._take_over)()

    async def send_media(self, ulaw):
        message = json.dumps({"event": "media", "streamSid": self.stream_sid,
                              "media": {"payload": base64.b64encode(ulaw).decode()}})
        async with self.lock:
            try:
                await self.websocket.send_text(message)
            except Exception:  # noqa: BLE001 - the call is ending
                pass


# ---------------------------------------------------------------------------------------------- routes


def _sse(q, release):
    from fastapi.responses import StreamingResponse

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
            release(q)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def mount(api, page):
    """The console's routes on `api`; `page(name)` serves an HTML file of gencat/voz/web. No frame headers: the pitch
    deck shows the console in an iframe. The hub is looked up on every request (tests swap `HUB`)."""
    from fastapi import WebSocket
    from fastapi.responses import JSONResponse

    @api.get("/consola")
    async def consola_page(trucada: str = None):
        """The operator's dashboard (every call, the ones that need a person first) or, with ?trucada=<id>, that call
        live (?trucada=ultima: the last call that started). Same path, so both pages share relative URLs."""
        return page("consola.html" if trucada else "trucades.html")

    @api.get("/consola/trucades/events")
    async def consola_calls_events():
        return _sse(HUB.watch(), HUB.unwatch)

    @api.get("/consola/events")
    async def consola_events(trucada: str = None):
        return _sse(HUB.subscribe(None if trucada in (None, "", "ultima") else trucada), HUB.unsubscribe)

    @api.post("/consola/operador")
    async def consola_operador(trucada: str = None):
        """«Passa a una persona»: Digui says the handover line and the console's microphone takes the call."""
        ok = HUB.take_over(None if trucada in (None, "", "ultima") else trucada)
        return JSONResponse({"ok": ok} if ok else {"ok": False, "error": "No hi ha cap trucada activa."},
                            status_code=200 if ok else 409)

    @api.post("/consola/aten")
    async def consola_aten(trucada: str):
        """«Atén la trucada» (or «Revisa la trucada» once it has ended)."""
        ok = HUB.attend(trucada)
        return JSONResponse({"ok": ok} if ok else {"ok": False, "error": "Aquesta trucada ja no hi és."},
                            status_code=200 if ok else 404)

    @api.websocket("/consola/audio")
    async def consola_audio(websocket: WebSocket, trucada: str = None):
        """Both legs of the call to the room (tag byte + μ-law 8 kHz); the operator's microphone back."""
        await websocket.accept()
        trucada = None if trucada in (None, "", "ultima") else trucada
        q = HUB.listen(trucada)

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
                    await HUB.operator_audio(message["bytes"], trucada)
        except Exception:  # noqa: BLE001 - the console closed
            pass
        finally:
            HUB.unlisten(q)
            task.cancel()
