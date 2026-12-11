"""The operator console with a scripted call, without GPU, MCP, Whisper or a phone: for rehearsing the pitch.

Serves the real console (gencat/voz/web/consola.html, unchanged except a small «DEMO» badge) and feeds it through
the real `consola.Hub`, so masking, alerts, the procedure and the file panel are computed exactly as in a live call.
The call is scripted: the events are the ones the pipeline logs (`agent`, `ciutada`, `eina`, `torn`, `teclat`,
`interrupcio`, `expedient`, `operador`…), with the call's fixed lines taken from gencat/voz/frases.py.

Two scripts: `tramit` (família nombrosa from search to a registered application, the keypad, an orchestrator block,
the verifier, an interruption, an out-of-scope question and the handover to a person) and `crisi`. The console's
«Passa a una persona» works: the scripted call jumps to the handover. Calls repeat on their own.

    uv run --extra voz python -m eval.voz.consola_demo --port 8078      # then http://127.0.0.1:8078/consola
"""
import argparse
import asyncio
import contextlib
import json
import pathlib

from fastapi import FastAPI, WebSocket
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, \
    StreamingResponse

from gencat.voz import consola, crisi, teclat
from gencat.voz.frases import FILLER, GREETING, HANDOVER, KEYS_AGAIN

WEB = pathlib.Path(__file__).resolve().parents[2] / "gencat" / "voz" / "web"
FONT = {"dataset": "mpt8-vn6c", "data_snapshot": "2026-11-26", "llicencia": "Llicència oberta d'ús d'informació - Catalunya"}
TITOL = "Títol de família nombrosa"
DADES = {"nom": "Marta", "cognoms": "Puig Soler", "dni_nie": "12345678Z", "telefon": "612345678",
         "adreca": "Carrer Major, 14, 2n 1a", "codi_postal": "17001", "municipi": "Girona", "nombre_fills": 3,
         "situacio_familiar": "general"}
REGISTRE = "FN-2026-000412"
AVUI = "2026-12-11"


def j(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


class Stop(Exception):
    """The operator pressed «Passa a una persona»."""


class DemoLine:
    """What the hub can do to the scripted call: «Passa a una persona». The operator's audio goes nowhere."""

    def __init__(self, call):
        self.call = call

    def take_over(self):
        self.call.takeover.set()

    async def send_media(self, ulaw):
        pass


class Call:
    def __init__(self, call_id, speed):
        self.id, self.speed = call_id, speed
        self.takeover = asyncio.Event()
        self.state = {"validacions": [], "sollicituds": [], "cites": [], "derivacions": [], "expedients": []}
        self.handed_over = False

    # ------------------------------------------------------------------ pacing
    async def wait(self, seconds, interruptible=True):
        if not interruptible or self.handed_over:  # after the handover the event stays set: plain pauses
            await asyncio.sleep(seconds / self.speed)
            return
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(self.takeover.wait(), seconds / self.speed)
        if self.takeover.is_set() and not self.handed_over:
            raise Stop

    def emit(self, event):
        consola.HUB.publish(self.id, event)

    # ------------------------------------------------------------------ the pieces of a call
    async def citizen(self, text, before=4.0, **extra):
        await self.wait(before)
        self.emit({"ciutada": text, **extra})

    async def digui(self, *lines, first_ms=650, tools=(), verificador=None, interruptible=True):
        """One agent turn, sentence by sentence at speaking pace, then its `torn` event (latency, verifier)."""
        for i, line in enumerate(lines):
            if i:
                await self.wait(max(0.9, len(lines[i - 1]) / 15), interruptible)
            self.emit({"agent": line})
        await self.wait(max(0.8, len(lines[-1]) / 15), interruptible)
        turn = {"role": "agent", "tool_calls": list(tools), "rounds": 1 + bool(tools), "first_sentence_ms": first_ms,
                "total_ms": first_ms + 300 * len(lines)}
        if verificador:
            turn["verificador"] = verificador
        self.emit({"torn": turn})

    async def filler(self):
        await self.wait(0.3)
        self.emit({"agent": FILLER["ca"]})

    async def tool(self, name, args, result=None, error=None, took=0.5):
        self.emit({"eina": {"fase": "inici", "name": name, "args": args}})
        await self.wait(took, interruptible=False)  # a tool already called always finishes, as in the pipeline
        entry = {"fase": "fi", "name": name, "args": args, "ok": error is None, "error_code": error}
        if result is not None:
            entry["result_excerpt"] = (result if isinstance(result, str) else j(result))[:300]
        self.emit({"eina": entry})
        if error is None and name in ("validar_formulari", "presentar_sollicitud", "derivar_a_huma"):
            await self.wait(0.2)
            self.emit({"expedient": consola.file_summary(self.state)})
        return {k: v for k, v in entry.items() if k != "fase"}

    async def keys(self, keys, field, ok, before=3.0):
        await self.wait(before)
        self.emit({"teclat": keys, "camp": field, "ok": ok})

    async def hand_over(self, origen, resum):
        """Digui says the handover line, derivar_a_huma is logged and the console's microphone takes the line."""
        self.handed_over = True
        self.emit({"operador": "demanat", "origen": origen})
        await self.wait(0.4)
        self.emit({"agent": HANDOVER["ca"]})
        if origen != "agent":
            self.state["derivacions"].append({"motiu": "peticio_usuari", "resum": resum})
            await self.tool("derivar_a_huma", {"motiu": "peticio_usuari", "resum": resum},
                            {"ok": True, "simulat": True, "canal_real": "012"})
        await self.wait(5)
        consola.HUB.set_live(self.id)
        self.emit({"operador": "en_linia"})
        await self.citizen("Hola? Sí, bon dia.", before=5, operador=True)
        await self.citizen("Era per la beca menjador del meu fill, que me l'han denegat i no sé per què.", before=6,
                           operador=True)
        await self.citizen("D'acord, doncs truco al consell comarcal. Moltes gràcies.", before=14, operador=True)
        await self.wait(5)

    # ------------------------------------------------------------------ scripts
    async def tramit(self):
        self.emit({"agent": GREETING})
        await self.wait(4)
        self.emit({"torn": {"role": "agent", "tool_calls": [], "rounds": 0, "first_sentence_ms": 0, "total_ms": 0}})
        await self.citizen("Hola, bon dia. Tinc tres fills i voldria demanar el carnet de família nombrosa.", 3)

        await self.filler()
        found = await self.tool("buscar_tramit", {"q": "títol família nombrosa", "idioma": "ca"}, {"resultats": [
            {"id": "8624", "titol": TITOL, "que_es": "El document oficial que reconeix la família com a nombrosa i "
             "que dona accés a avantatges i beneficis.", "organisme": "Direcció General de Prestacions Socials",
             "per_internet": True, "puntuacio": 0.94, "curat": True}], "font": FONT})
        await self.digui("El tràmit és el Títol de família nombrosa.",
                         "És el document que reconeix la família com a nombrosa i dona accés a descomptes i ajuts.",
                         "El vols demanar per primera vegada o el vols renovar?", first_ms=612, tools=[found])

        await self.citizen("Per primera vegada.", 5)
        await self.filler()
        seen = await self.tool("ver_tramit", {"id": "8624", "modalitat": 1, "camps": ["requisits", "formulari"],
                                              "idioma": "ca"},
                               {"id": "8624", "titol": TITOL, "curat": True, "modalitat": {
                                   "n": 1, "titol": "Demanar el títol per primera vegada"}, "requisits": [
                                   {"text": "Residir a Catalunya", "font_camp": "modalitat_requisits"},
                                   {"text": "Tenir dos fills o més, segons la situació familiar"}],
                                   "formulari": ["nom", "cognoms", "dni_nie", "telefon", "adreca", "codi_postal",
                                                 "municipi", "nombre_fills", "situacio_familiar",
                                                 "autoritza_consulta"]}, took=0.6)
        await self.digui("Per demanar-lo per primera vegada, la família ha de viure a Catalunya.",
                         "Normalment cal tenir tres fills, o dos en algunes situacions, com una discapacitat.",
                         "Si vols, te'l presento ara mateix per telèfon. Necessito el teu nom, el DNI, el telèfon i "
                         "l'adreça.", first_ms=702, tools=[seen],
                         verificador={"motius": ["la xifra 600 no surt de cap eina"]})
        await self.wait(1)
        self.emit({"agent": teclat.OFFER_ONCE})
        await self.wait(len(teclat.OFFER_ONCE) / 15)

        await self.citizen("D'acord. Em dic Marta Puig Soler.", 3)
        await self.digui("Gràcies, Marta. Ara tecleja el DNI, sense la lletra, i acaba amb el coixinet.",
                         first_ms=540)
        await self.keys("4567812", "dni", False, 6)
        self.emit({"agent": KEYS_AGAIN})
        await self.wait(len(KEYS_AGAIN) / 15)
        await self.keys("12345678", "dni", True, 6)
        await self.digui(f"Perfecte, tinc el DNI 12345678{teclat.dni_letter('12345678')}.",
                         "Quin és el teu telèfon i la teva adreça?", first_ms=498)

        await self.citizen("El telèfon és el 612 34 56 78 i visc al carrer Major, 14, segon primera, de Girona.", 5)
        await self.digui("Molt bé. I el codi postal?", first_ms=455)
        await self.keys("17001", "cp", True, 4)
        await self.digui("Codi postal 17001.", "Quants fills teniu i quina és la situació de la família?",
                         first_ms=520)
        await self.citizen("Tres fills. Som una parella casada, els tres són nostres.", 5)

        await self.filler()
        dades = dict(DADES)
        first = {"ok": False, "falten": ["autoritza_consulta"], "errors": [], "avisos": []}
        self.state["validacions"].append({"tramit_id": "8624", "dades": dades, "resultat": first})
        checked = await self.tool("validar_formulari", {"id": "8624", "dades": dades}, first)
        await self.digui("Ja gairebé ho tenim. Falta una cosa.",
                         "Autoritzes la Generalitat a consultar les dades de la família en altres administracions, "
                         "com el padró, perquè no hagis de portar certificats?",
                         "Si no ho autoritzes, hauràs d'aportar tu mateixa el certificat de convivència i el llibre "
                         "de família.", first_ms=680, tools=[checked])
        # the citizen answers over the last sentence: two words cut Digui
        self.emit({"interrupcio": {"dites": 2, "no_dites": [], "parlava": True,
                                   "tallada": "Si no ho autoritzes, hauràs d'aportar tu mateixa el certificat de "
                                              "convivència i el llibre de família."}})
        self.emit({"ciutada": "Sí, sí, ho autoritzo."})

        await self.filler()
        dades["autoritza_consulta"] = "si"
        blocked = await self.tool("presentar_sollicitud", {"id": "8624", "dades": dades, "confirmat": True},
                                  "BLOCAT_ORQUESTRADOR: abans d'aquesta escriptura has de resumir les dades i "
                                  "preguntar explícitament si les confirma, i esperar un sí clar.",
                                  error="BLOCAT_ORQUESTRADOR", took=0.1)
        ok = {"ok": True, "falten": [], "errors": [], "avisos": []}
        self.state["validacions"].append({"tramit_id": "8624", "dades": dades, "resultat": ok})
        valid = await self.tool("validar_formulari", {"id": "8624", "dades": dades}, ok)
        await self.digui("Abans d'enviar-la, t'ho resumeixo.",
                         "Títol de família nombrosa, primera vegada, a nom de Marta Puig Soler, DNI 12345678Z, "
                         "a Girona, amb tres fills.",
                         "Vols que presenti la sol·licitud ara?", first_ms=731, tools=[blocked, valid])

        await self.citizen("Sí, endavant.", 4)
        await self.filler()
        self.state["sollicituds"].append({"numero_registre": REGISTRE, "tramit_id": "8624", "data": AVUI})
        self.state["expedients"].append({"numero_registre": REGISTRE, "estat": "presentada", "origen": "sessio"})
        sent = await self.tool("presentar_sollicitud", {"id": "8624", "dades": dades, "confirmat": True},
                               {"numero_registre": REGISTRE, "data": AVUI, "simulat": True,
                                "canal_real": "idCAT a tramits.gencat.cat", "termini_resolucio": "2027-03-11"},
                               took=0.7)
        await self.digui("Fet. La sol·licitud ha quedat registrada amb el número FN 2026 000412.",
                         "La resolució ha d'arribar com a molt tard l'11 de març.",
                         "Necessites res més?", first_ms=588, tools=[sent])

        await self.citizen("Sí, una altra cosa. Al meu fill li han denegat la beca menjador i no entenc per què.", 5)
        await self.filler()
        other = await self.tool("buscar_tramit", {"q": "beca menjador denegada", "idioma": "ca"}, {
            "resultats": [], "altra_administracio": {"titol": "Ajuts de menjador escolar del consell comarcal",
                                                      "url": "https://www.girones.cat"}, "font": FONT})
        await self.digui("Els ajuts de menjador els gestiona el consell comarcal, no la Generalitat.",
                         "No et puc dir per què l'han denegat.",
                         "Vols que et passi amb una persona del 012 perquè t'ho miri?", first_ms=640, tools=[other])
        await self.citizen("Sí, si us plau. M'estimo més parlar amb algú.", 4)

        resum = (f"Marta Puig Soler. Ha presentat el {TITOL} (registre {REGISTRE}). Ara pregunta per una beca "
                 "menjador denegada del seu fill: és del consell comarcal.")
        await self.filler()
        self.state["derivacions"].append({"motiu": "peticio_usuari", "resum": resum})
        await self.tool("derivar_a_huma", {"motiu": "peticio_usuari", "resum": resum},
                        {"ok": True, "simulat": True, "canal_real": "012"})
        await self.hand_over("agent", resum)

    async def crisi(self):
        self.emit({"agent": GREETING})
        await self.citizen("Ja no puc més. No vull viure.", 6)
        await self.wait(0.3)
        self.emit({"crisi": "suicidi"})
        self.emit({"agent": crisi.answer("suicidi", "ca")})
        resum = "Detector de crisi (suicidi): Ja no puc més. No vull viure."
        self.state["derivacions"].append({"motiu": "crisi", "resum": resum})
        await self.tool("derivar_a_huma", {"motiu": "crisi", "resum": resum},
                        {"ok": True, "simulat": True, "canal_real": "112 / 024"})
        await self.wait(9)
        self.emit({"fi": "crisi:suicidi"})


class Demo:
    def __init__(self, speed, pause):
        self.speed, self.pause = speed, pause
        self.task, self.n, self.next_script = None, 0, "tramit"

    def start(self, script=None):
        if self.task:
            self.task.cancel()
        self.next_script = script or self.next_script
        self.task = asyncio.create_task(self.loop())

    async def loop(self):
        while True:
            self.n += 1
            script, self.next_script = self.next_script, "tramit"
            call = Call(f"CAdemo{self.n:04d}", self.speed)
            consola.HUB.open_call(call.id, DemoLine(call))
            try:
                await getattr(call, script)()
            except Stop:
                await call.hand_over("boto", "L'operador de la consola agafa la trucada.")
            finally:
                consola.HUB.close_call(call.id)
            await asyncio.sleep(self.pause)


BADGE = """
<div id="demo-badge" style="position:fixed;left:1.2rem;bottom:1.2rem;z-index:50;display:flex;gap:.6rem;align-items:center;
  padding:.5rem .6rem .5rem .8rem;border-radius:.75rem;background:#fff;border:1px solid #ddd;
  font:400 1rem/1 var(--font);color:#333;box-shadow:0 .25rem 1.875rem rgba(51,51,51,.18)">
  <span style="padding:.3rem .55rem;border-radius:.25rem;background:#fbe4bc;font-weight:700;letter-spacing:.04em">DEMO</span><span>Trucada guionitzada</span>
  <button class="btn" style="min-height:0;padding:.45rem .8rem;font-size:1rem" onclick="fetch('demo/reinicia?guio=tramit',{method:'POST'})">Tràmit</button>
  <button class="btn" style="min-height:0;padding:.45rem .8rem;font-size:1rem" onclick="fetch('demo/reinicia?guio=crisi',{method:'POST'})">Crisi</button>
</div>
</body>"""


def build(speed=1.0, pause=12.0):
    demo = Demo(speed, pause)

    @contextlib.asynccontextmanager
    async def lifespan(_):
        demo.start()
        yield

    api = FastAPI(title="Digui · consola (demo)", lifespan=lifespan)

    @api.get("/")
    async def root():
        return RedirectResponse("/consola")

    @api.get("/consola", response_class=HTMLResponse)
    async def page():
        html = (WEB / "consola.html").read_text(encoding="utf-8").replace("</body>", BADGE, 1)
        return HTMLResponse(html, headers={"Cache-Control": "no-cache"})

    @api.get("/web/{name}")
    async def web_file(name: str):
        kinds = {".js": "text/javascript", ".png": "image/png", ".svg": "image/svg+xml", ".css": "text/css"}
        path = WEB / name
        if path.suffix not in kinds or "/" in name or not path.is_file():
            return PlainTextResponse("not found", status_code=404)
        return Response(path.read_bytes(), media_type=kinds[path.suffix], headers={"Cache-Control": "no-cache"})

    @api.get("/consola/events")
    async def events():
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
    async def operador():
        ok = consola.HUB.take_over()
        return JSONResponse({"ok": ok} if ok else {"ok": False, "error": "No hi ha cap trucada activa."},
                            status_code=200 if ok else 409)

    @api.websocket("/consola/audio")
    async def audio(websocket: WebSocket):  # no audio in the demo: the console's room button just stays quiet
        await websocket.accept()
        with contextlib.suppress(Exception):
            while (await websocket.receive())["type"] != "websocket.disconnect":
                pass

    @api.post("/demo/reinicia")
    async def reinicia(guio: str = "tramit"):
        if guio not in ("tramit", "crisi"):
            return JSONResponse({"ok": False}, status_code=400)
        demo.start(guio)
        return {"ok": True, "guio": guio}

    return api


def main(argv=None):
    import uvicorn
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8078)
    ap.add_argument("--speed", type=float, default=1.0, help="2 = twice as fast")
    ap.add_argument("--pause", type=float, default=12.0, help="seconds between calls")
    args = ap.parse_args(argv)
    uvicorn.run(build(args.speed, args.pause), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
