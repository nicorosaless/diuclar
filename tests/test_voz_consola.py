"""Operator console: DNI masking, the live feed and alerts, the call audio channel and the operator taking the call."""
import asyncio
import base64
import json
import unittest

from gencat.voz import consola
from gencat.voz.consola import LEG_AGENT, LEG_CITIZEN, LEG_CLEAR, Hub, TapWebSocket, alerts, mask, mask_text


class MaskTests(unittest.TestCase):
    def test_dni_and_nie_in_free_text(self):
        self.assertEqual(mask_text("El meu DNI és 12345678Z."), "El meu DNI és ****5678Z.")
        self.assertEqual(mask_text("DNI 12 345 678 z"), "DNI ****5678Z")
        self.assertEqual(mask_text("dni 12.345.678-Z, gràcies"), "dni ****5678Z, gràcies")
        self.assertEqual(mask_text("NIE X1234567L"), "NIE ****4567L")
        self.assertEqual(mask_text("El meu NIE és Y-1234567-X (ho he teclejat)."),
                         "El meu NIE és ****4567X (ho he teclejat).")

    def test_keypad_digits_without_letter(self):
        self.assertEqual(mask_text("12345678"), "****5678")
        self.assertEqual(mask_text("*01234567"), "****4567")
        self.assertEqual(mask_text("He apuntat el document 12345678."), "He apuntat el document ****5678.")

    def test_other_numbers_are_left_alone(self):
        for text in ("Truca al 612345678.", "El 2026-12-03 a les 9:40.", "Són 664,20 €.", "RGC-2026-000123",
                     "Codi postal 08001.", "Truqui al 012 o al 612 34 56 78.", "1.200 habitants"):
            self.assertEqual(mask_text(text), text)

    def test_ids_are_not_personal_data(self):  # a slot id has eight digits in a row, like a DNI without its letter
        cita = {"codi_cita": "OAC-7Q3K", "franja_id": "20261215-0930", "oficina_id": "oac-lleida"}
        self.assertEqual(mask({"expedient": {"cites": [cita]}}), {"expedient": {"cites": [cita]}})
        self.assertEqual(mask({"args": {"franja_id": "20261215-0930"}}), {"args": {"franja_id": "20261215-0930"}})

    def test_iban(self):
        self.assertEqual(mask_text("IBAN ES9121000418450200051332"), "IBAN ES91 **** 1332")

    def test_events_keys_and_spoken_form(self):
        ev = mask({"agent": "El teu DNI és 12345678Z.", "tts": "u dos tres quatre", "teclat": "12345678",
                   "eina": {"name": "validar_formulari", "args": {"id": "x", "dades": {"dni": "12345678Z",
                                                                                         "iban": "ES9121000418450200051332"}}}})
        self.assertNotIn("tts", ev)
        self.assertEqual(ev["agent"], "El teu DNI és ****5678Z.")
        self.assertEqual(ev["teclat"], "****5678")
        self.assertEqual(ev["eina"]["args"]["dades"], {"dni": "****5678Z", "iban": "ES91 **** 1332"})
        self.assertNotIn("1234", json.dumps(ev))


class AlertTests(unittest.TestCase):
    def kinds(self, ev):
        return [a["tipus"] for a in alerts(mask(ev))]

    def test_keypad_and_invalid_dni(self):
        self.assertEqual(self.kinds({"teclat": "12345678", "camp": "dni", "ok": True}), ["teclat"])
        self.assertEqual(self.kinds({"teclat": "1234", "camp": None, "ok": False}), ["teclat"])
        self.assertEqual(self.kinds({"teclat": "*91234567", "camp": "dni", "ok": False}), ["teclat", "dni"])
        self.assertNotIn("1234", json.dumps(alerts(mask({"teclat": "*91234567", "camp": "dni", "ok": False}))))
        self.assertEqual(mask({"teclat": "*91234567"})["teclat"], "****4567")  # malformed, still personal
        self.assertEqual(mask({"teclat": "08001"})["teclat"], "08001")  # a postal code is not
        bad = {"eina": {"fase": "fi", "name": "validar_formulari", "ok": True, "args": {"id": "x"},
                        "result_excerpt": '{"ok": false, "falten": [], "errors": [{"camp": "dni", "motiu": "lletra"}]}'}}
        self.assertEqual(self.kinds(bad), ["dni"])

    def test_verifier_crisis_merge_and_handover(self):
        torn = {"torn": {"verificador": {"motius": ["xifra sense font"],
                                         "retallat": [{"frase": "Són 300 €.", "motius": ["xifra"]}]}}}
        self.assertEqual(self.kinds(torn), ["verificador", "verificador"])
        self.assertEqual(self.kinds({"crisi": "suicidi"}), ["crisi"])
        self.assertEqual(self.kinds({"fusio": "Bon dia. Vull..."}), ["fusio"])
        derive = {"eina": {"fase": "fi", "name": "derivar_a_huma", "ok": True, "args": {"motiu": "fora_abast"}}}
        self.assertEqual(self.kinds(derive), ["derivacio", "fora_abast"])
        other = {"eina": {"fase": "fi", "name": "buscar_tramit", "ok": True, "args": {"q": "dni"},
                          "result_excerpt": '{"resultats": [], "altra_administracio": {"titol": "DNI", "url": "x"}}'}}
        self.assertEqual(self.kinds(other), ["fora_abast"])

    def test_procedure_follows_the_tools(self):
        found = {"fase": "fi", "name": "buscar_tramit", "ok": True, "args": {"q": "llibres"},
                 "result_excerpt": '{"resultats": [{"id": "ajut-llibres", "titol": "Ajut per a llibres"}]}'}
        cur = consola.procedure(found, None)
        self.assertEqual((cur["id"], cur["titol"], cur["candidat"]), ("ajut-llibres", "Ajut per a llibres", True))
        seen = {"fase": "fi", "name": "ver_tramit", "ok": True, "args": {"id": "ajut-llibres"},
                "result_excerpt": '{"titol": "Ajuts per a llibres de text"}'}
        self.assertEqual(consola.procedure(seen, cur), {"id": "ajut-llibres", "titol": "Ajuts per a llibres de text"})

    def test_file_summary_is_masked(self):
        state = {"validacions": [{"tramit_id": "t", "ok": False, "falten": ["nom"], "errors": [],
                                  "dades": {"dni": "12345678Z"}}],
                 "sollicituds": [{"numero_registre": "RGC-2026-000001", "tramit_id": "t", "dades": {"dni": "12345678Z"},
                                  "data": "2026-12-11"}],
                 "expedients": [{"numero_registre": "RGC-2026-000001", "estat": "presentada", "origen": "sessio"},
                                {"numero_registre": "FIX", "estat": "en_tramit", "origen": "fixture"}]}
        out = consola.file_summary(state)
        self.assertEqual(out["validacio"]["dades"], {"dni": "****5678Z"})
        self.assertEqual(out["sollicituds"][0]["numero_registre"], "RGC-2026-000001")
        self.assertEqual([e["numero_registre"] for e in out["expedients"]], ["RGC-2026-000001"])
        self.assertNotIn("12345678", json.dumps(out))
        # the hub masks every event again when it publishes it: a masked value stays as it is
        self.assertEqual(mask({"expedient": out})["expedient"], out)


class FakeLine:
    def __init__(self):
        self.sent, self.taken = [], 0

    def take_over(self):
        self.taken += 1

    async def send_media(self, ulaw):
        self.sent.append(ulaw)


class FakeSocket:
    def __init__(self, incoming=()):
        self.incoming, self.sent = list(incoming), []
        self.client_state = "CONNECTED"

    async def receive(self):
        return self.incoming.pop(0)

    async def send_text(self, data):
        self.sent.append(data)


def media(payload, event="media"):
    return json.dumps({"event": event, "streamSid": "MZ1", "media": {"payload": base64.b64encode(payload).decode()}})


class HubTests(unittest.TestCase):
    def test_only_the_active_call_and_a_backlog_for_late_consoles(self):
        async def go():
            hub = Hub()
            hub.open_call("A", FakeLine())
            hub.publish("A", {"t": 1, "ciutada": "El meu DNI és 12345678Z."})
            hub.publish("B", {"ciutada": "una altra trucada"})
            q = hub.subscribe()  # opened mid-call
            hub.publish("A", {"teclat": "1234", "camp": None, "ok": False})
            return [q.get_nowait() for _ in range(q.qsize())]
        evs = asyncio.run(go())
        self.assertEqual(evs[0]["en_curs"], True)  # the console's clock and state first
        self.assertEqual(evs[1]["tipus"], "trucada")
        self.assertEqual(evs[2]["ciutada"], "El meu DNI és ****5678Z.")
        self.assertNotIn("t", evs[2])
        self.assertFalse(any(e.get("ciutada") == "una altra trucada" for e in evs))
        self.assertEqual(evs[-1]["avis"]["tipus"], "teclat")

    def test_audio_of_both_legs_and_the_operator_mode(self):
        async def go():
            hub, line = Hub(), FakeLine()
            hub.open_call("A", line)
            q = hub.listen()
            tap = TapWebSocket(FakeSocket([{"type": "websocket.receive", "text": media(b"\x01\x02")}]), hub)
            tap.call_id = "A"
            await tap.receive()                                   # citizen → room
            await tap.send_text(media(b"\x03"))                   # agent → citizen and room
            await tap.send_text(json.dumps({"event": "clear", "streamSid": "MZ1"}))
            before = [q.get_nowait() for _ in range(q.qsize())]
            self.assertTrue(hub.take_over())
            hub.set_live("A")
            await tap.send_text(media(b"\x04"))                   # still going to the citizen, not to the room
            await tap.send_text(json.dumps({"event": "clear", "streamSid": "MZ1"}))  # not sent
            await hub.operator_audio(b"\x05\x06")
            after = [q.get_nowait() for _ in range(q.qsize())]
            hub.close_call("A")
            return before, after, tap._ws.sent, line
        before, after, sent, line = asyncio.run(go())
        self.assertEqual(before, [bytes([LEG_CITIZEN, 1, 2]), bytes([LEG_AGENT, 3]), bytes([LEG_CLEAR])])
        self.assertEqual(after, [])
        self.assertEqual(sum('"clear"' in s for s in sent), 1)
        self.assertEqual(line.taken, 1)
        self.assertEqual(line.sent, [b"\x05\x06"])

    def test_no_call_no_take_over(self):
        hub = Hub()
        self.assertFalse(hub.take_over())
        asyncio.run(hub.operator_audio(b"\x00"))  # nothing to send it to: ignored


class DashboardTests(unittest.TestCase):
    """Every call on the board: grey while Digui handles it, red when it needs a person, green when it ends well."""

    def board(self, hub, q):
        out = {}
        while not q.empty():
            ev = q.get_nowait()
            for d in ev.get("trucades", []) + ([ev["trucada"]] if "trucada" in ev else []):
                out[d["id"]] = d
        return out

    def test_states_of_concurrent_calls(self):
        async def go():
            hub = Hub()
            hub.open_call("A", FakeLine())
            q = hub.watch()
            hub.open_call("B", FakeLine())
            hub.open_call("C", FakeLine())
            hub.publish("A", {"ciutada": "Necessito cita, el meu DNI és 12345678Z."})
            hub.publish("A", {"expedient": {"cites": [{"codi_cita": "OAC-7Q3K"}], "sollicituds": []}})
            hub.close_call("A")                                           # ended well: green
            hub.publish("B", {"eina": {"fase": "fi", "name": "derivar_a_huma", "ok": True,
                                       "args": {"motiu": "peticio_usuari"}}})
            hub.publish("B", {"operador": "demanat", "origen": "agent"})  # Digui hands it over: red
            hub.publish("C", {"crisi": "suicidi"})
            hub.close_call("C")                                           # crisis, hung up: red until reviewed
            return hub, self.board(hub, q)
        hub, board = asyncio.run(go())
        self.assertEqual({k: v["estat"] for k, v in board.items()}, {"A": "resolta", "B": "atencio", "C": "atencio"})
        self.assertEqual(board["A"]["resultat"], "Cita OAC-7Q3K")
        self.assertEqual(board["A"]["ultima"], {"qui": "Ciutadà", "text": "Necessito cita, el meu DNI és ****5678Z."})
        self.assertEqual(board["B"]["motiu"], "Derivada: ho demana el ciutadà")
        self.assertIsNotNone(board["B"]["espera"])                        # red: how long it has waited for a person
        self.assertIsNone(board["A"]["espera"])
        self.assertTrue(board["B"]["en_curs"])
        self.assertEqual(board["C"]["motiu"], "Crisi: risc de suïcidi")
        self.assertFalse(board["C"]["en_curs"])
        # a dashboard opened now gets what is on or needs a person, and at the end the calls that already ended
        self.assertEqual([d["id"] for d in hub.watch().get_nowait()["trucades"]], ["B", "C", "A"])

    def test_reset_starts_from_zero(self):
        async def go():
            hub = Hub()
            for call_id in "ABC":
                hub.open_call(call_id, FakeLine())
            hub.close_call("A")                                           # resolved
            hub.publish("B", {"crisi": "suicidi"})
            hub.close_call("B")                                           # red until reviewed
            q = hub.watch()
            q.get_nowait()
            hub.reset()                                                   # «Torna a començar»
            return hub, q.get_nowait()
        hub, snapshot = asyncio.run(go())
        self.assertEqual(([d["id"] for d in snapshot["trucades"]], snapshot["resoltes"]), (["C"], 0))
        self.assertEqual(list(hub.calls), ["C"])                          # the call still on the line stays
        self.assertEqual(hub.current, "C")

    def test_attend_and_review(self):
        async def go():
            hub, lb = Hub(), FakeLine()
            hub.open_call("B", lb)
            hub.publish("B", {"operador": "demanat", "origen": "agent"})
            q = hub.subscribe("B")
            self.assertTrue(hub.attend("B"))                              # «Atén la trucada»
            hub.set_live("B")
            hub.open_call("C", FakeLine())
            hub.publish("C", {"crisi": "suicidi"})
            hub.close_call("C")
            self.assertTrue(hub.attend("C"))                              # «Revisa la trucada»
            await hub.operator_audio(b"\x07")                            # to the call the operator attends
            return hub, lb, [q.get_nowait() for _ in range(q.qsize())]
        hub, lb, evs = asyncio.run(go())
        self.assertEqual(lb.taken, 1)                                     # FakeLine has no attend: take_over
        self.assertEqual(lb.sent, [b"\x07"])
        self.assertIn({"operador": "atesa"}, [{k: v for k, v in e.items() if k != "s"} for e in evs])
        self.assertEqual(hub.calls["B"].state, "operador")
        self.assertEqual(hub.calls["C"].summary()["revisada"], True)
        board = {d["id"]: d for d in hub.watch().get_nowait()["trucades"]}
        self.assertEqual((board["C"]["estat"], board["C"]["revisada"]), ("resolta", True))  # reviewed: down with the ended
        self.assertFalse(hub.attend("nobody"))

    def test_a_call_page_follows_its_own_call(self):
        async def go():
            hub = Hub()
            hub.open_call("A", FakeLine())
            qa, latest = hub.subscribe("A"), hub.subscribe()
            hub.open_call("B", FakeLine())
            hub.publish("A", {"ciutada": "de la A"})
            hub.publish("B", {"ciutada": "de la B"})
            return [e.get("ciutada") for e in [qa.get_nowait() for _ in range(qa.qsize())]], \
                [e.get("ciutada") for e in [latest.get_nowait() for _ in range(latest.qsize())]]
        a, latest = asyncio.run(go())
        self.assertIn("de la A", a)
        self.assertNotIn("de la B", a)
        self.assertIn("de la B", latest)  # without an id, the console follows the last call that started


class OperatorModeTests(unittest.TestCase):
    def setUp(self):
        self.hub = consola.HUB = Hub()
        import gencat.voz.pipeline as p
        self.p = p
        p.consola.HUB = self.hub
        from gencat.voz.normalitzador import dir_en_veu
        self.line = dir_en_veu(p.HANDOVER["ca"], "ca")  # what reaches the TTS

    def processor(self, derive=False):
        from tests.test_voz_torns import FakeAgent, processor
        proc, said = processor()
        agent = proc.agent

        class Session:
            async def call_tool(self, name, args):
                agent.tools.append((name, args))
        agent.session, agent.tools = Session(), []

        async def turn(text, say, idioma="ca"):
            agent.calls.append(text)
            await say("D'acord, et passo amb una persona.")
            agent.derivat = derive
            if not derive:
                await agent.release.wait()
            return {"text": "...", "tool_calls": []}
        agent.turn = turn
        proc.hang_ups = []

        async def hang_up(reason):
            proc.hang_ups.append(reason)
        proc.hang_up = hang_up
        self.hub.open_call("test", FakeLine())
        return proc, said

    def test_agent_handover_with_a_console_watching(self):
        async def go():
            q = self.hub.subscribe()
            proc, said = self.processor(derive=True)
            await proc.start_turn("Vull parlar amb una persona.")
            await proc.current
            self.assertEqual(proc.operator, "pendent")
            proc.handover_heard = True
            proc.go_live()  # the handover line finished playing: the call waits in red for an operator
            self.assertFalse(self.hub.live)
            self.assertEqual(self.hub.calls["test"].state, "atencio")
            proc.attend()  # «Atén la trucada»
            await proc.start_turn("Hola?")  # heard by the operator, not answered
            await asyncio.sleep(0.01)
            proc.live_timer.cancel()
            return proc, said, [q.get_nowait() for _ in range(q.qsize())]
        proc, said, evs = asyncio.run(go())
        self.assertEqual(proc.hang_ups, [])
        self.assertIn(self.line, said)
        self.assertTrue(self.hub.live)
        self.assertEqual([e["operador"] for e in evs if e.get("operador") and e.get("operador") is not True],
                         ["demanat", "en_linia"])
        self.assertEqual(self.hub.calls["test"].state, "operador")
        self.assertEqual(said[-1], self.line)  # nothing said after the handover

    def test_agent_handover_without_console_hangs_up(self):
        async def go():
            proc, said = self.processor(derive=True)
            await proc.start_turn("Vull parlar amb una persona.")
            await proc.current
            return proc
        proc = asyncio.run(go())
        self.assertEqual(proc.hang_ups, ["derivat"])
        self.assertIsNone(proc.operator)

    def test_button_cuts_the_answer_in_progress(self):
        async def go():
            self.hub.subscribe()
            proc, said = self.processor(derive=False)
            await proc.start_turn("Una pregunta llarga.")
            await asyncio.sleep(0.01)
            proc.request_operator("boto")
            await asyncio.sleep(0.05)
            proc.live_timer.cancel()
            return proc, said
        proc, said = asyncio.run(go())
        self.assertTrue(proc.current.cancelled())
        self.assertEqual(proc.operator, "pendent")
        self.assertEqual(said[-1], self.line)


if __name__ == "__main__":
    unittest.main()
