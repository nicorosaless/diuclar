"""The operator console's side of the voice server: what the console sees and hears of the active call.

- `mask`: DNI/NIE and IBAN never leave the server unmasked (`12345678Z` → `****5678Z`), in values and in free text,
  including the keys typed on the keypad. The call log on disk keeps the raw values; only the console feed is masked.
- `Hub` (one per server, `HUB`): the active call (the last one that started), its masked events with a backlog for a
  console that opens mid-call, the alerts and the current procedure derived from them, and the call audio.
- Audio: `TapWebSocket` wraps the Twilio websocket Pipecat reads and writes, and copies the citizen's frames (inbound)
  and the agent's (outbound, already paced in real time by Pipecat) to every console on `/consola/audio`. Each binary
  message is one tag byte and μ-law 8 kHz bytes: the console plays the two legs on their own timelines, which mixes
  them in the room without a server clock.
- Operator mode: once the agent has said the handover line, the console's microphone (μ-law frames on the same
  websocket) is sent to the citizen as Twilio media, and the outbound leg is no longer copied to the room (it would be
  the operator's own voice through the PA, an echo loop).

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
                    "detall": "Digui calla" + (f"; no diu {lost} frase{'s' if lost != 1 else ''} de la resposta"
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


class Hub:
    """The active call as the consoles see it. Every method runs on the server's event loop."""

    def __init__(self):
        self.call_id, self.started, self.line, self.live = None, None, None, False
        self.backlog, self.subscribers, self.listeners = [], set(), set()
        self.tramit = None

    # ------------------------------------------------------------------ calls
    def open_call(self, call_id, line=None):
        """A call started: it becomes the active one. `line` sends media to the citizen and takes the call over."""
        self.call_id, self.started, self.line, self.live = call_id, time.monotonic(), line, False
        self.backlog, self.tramit = [], None
        self._send({"tipus": "trucada", "call_id": call_id})

    def close_call(self, call_id):
        if call_id != self.call_id or self.line is None:
            return
        self.line, self.live = None, False
        self._send({"tipus": "penjada"})

    @property
    def consoles(self):
        """Somebody is watching: the agent's own handovers go to the operator instead of ending the call."""
        return bool(self.subscribers)

    def publish(self, call_id, event):
        if call_id != self.call_id:
            return
        ev = mask({k: v for k, v in event.items() if k != "t"})
        if not ev:
            return
        self._send(ev)
        for alert in alerts(ev):
            self._send({"avis": alert})
        if "eina" in ev:
            tramit = procedure(ev["eina"], self.tramit)
            if tramit != self.tramit:
                self.tramit = tramit
                self._send({"tramit": tramit})

    def _send(self, ev):
        ev = {"s": round(time.monotonic() - self.started, 1) if self.started else 0, **ev}
        if ev.get("tipus") != "trucada":
            self.backlog.append(ev)
        else:
            self.backlog = [ev]
        for q in list(self.subscribers):
            try:
                q.put_nowait(ev)
            except asyncio.QueueFull:
                pass

    def subscribe(self):
        """A console's event queue, starting with the whole active call so far."""
        q = asyncio.Queue(maxsize=2000)
        # the call's clock now, so a console opened mid-call shows the right duration; then the call so far
        q.put_nowait({"rellotge": round(time.monotonic() - self.started, 1) if self.started else None,
                      "en_curs": self.line is not None, "operador": "en_linia" if self.live else None})
        for ev in self.backlog[-1500:]:
            q.put_nowait(ev)
        self.subscribers.add(q)
        return q

    def unsubscribe(self, q):
        self.subscribers.discard(q)

    # ------------------------------------------------------------------ operator
    def take_over(self):
        """The console's «Passa a una persona». False when there is no call to take."""
        if self.line is None:
            return False
        self.line.take_over()
        return True

    def set_live(self, call_id):
        """The handover line was said: from now on the console's microphone is what the citizen hears."""
        if call_id == self.call_id and self.line is not None:
            self.live = True

    async def operator_audio(self, ulaw):
        if self.live and self.line is not None and ulaw:
            await self.line.send_media(ulaw)

    # ------------------------------------------------------------------ audio
    def listen(self):
        q = asyncio.Queue(maxsize=AUDIO_QUEUE)
        self.listeners.add(q)
        return q

    def unlisten(self, q):
        self.listeners.discard(q)

    def audio(self, call_id, leg, ulaw=b""):
        if call_id != self.call_id or not self.listeners:
            return
        if self.live and leg in (LEG_AGENT, LEG_CLEAR):  # only the operator's own voice goes out now
            return
        message = bytes([leg]) + ulaw
        for q in list(self.listeners):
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
        if self._hub.live and self.call_id == self._hub.call_id and '"clear"' in data:
            return  # the citizen spoke over the operator: nothing of the agent's is queued to clear
        self._tap(data, LEG_AGENT)
        await self._ws.send_text(data)


class Line:
    """What the hub can do to one call: send the operator's audio and hand the call over."""

    def __init__(self, websocket, stream_sid, take_over):
        self.websocket, self.stream_sid, self._take_over = websocket, stream_sid, take_over
        self.lock = asyncio.Lock()

    def take_over(self):
        self._take_over()  # schedules the handover on the call's own tasks

    async def send_media(self, ulaw):
        message = json.dumps({"event": "media", "streamSid": self.stream_sid,
                              "media": {"payload": base64.b64encode(ulaw).decode()}})
        async with self.lock:
            try:
                await self.websocket.send_text(message)
            except Exception:  # noqa: BLE001 - the call is ending
                pass
