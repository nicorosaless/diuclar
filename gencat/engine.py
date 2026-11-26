"""Conversation engine: retrieve → one constrained Salamandra call → verified, speakable answer + card.

One model call per ordinary turn. The model only chooses among retrieved fitxes (closed enums) and
writes a short spoken answer; links, deadlines, fees and document lists come from the record.
"""
import json
import re
import time
from dataclasses import dataclass, field

from .llm import LLM
from .local_gov import _names as _local_names
from .local_gov import find_municipal_procedure, find_municipal_service, snapshot as _local_snapshot
from .municipal_index import search_municipal_index
from .retrieve import Retriever
from .deeplinks import direct, entry
from .text import clip, fold

_MUNI_INDEX = None


def _find_local_authority(text):
    """Find a Catalan municipality mentioned in text using the Municat register."""
    global _MUNI_INDEX
    if _MUNI_INDEX is None:
        pairs = []
        for row in _local_snapshot().get("ens", []):
            if row.get("tipus") != "ajuntament":
                continue
            for name in _local_names(row.get("municipi") or row.get("nom_complert", "")):
                if len(name) >= 4:
                    pairs.append((name, row))
        pairs.sort(key=lambda pair: -len(pair[0]))
        _MUNI_INDEX = pairs
    folded = f" {fold(text)} "
    for name, row in _MUNI_INDEX:
        if re.search(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", folded):
            return row
    return None

STEPS = ["sollicitar", "estat", "documentacio", "requisits", "terminis", "pagament", "aportar",
         "recurs", "resposta", "informacio"]
ACTIONS = ["respondre", "preguntar", "derivar"]

SYSTEM = """Ets l'assistent d'atenció ciutadana de la Generalitat de Catalunya, com el 012. Ajudes la persona a trobar el tràmit que necessita i el pas següent que ha de fer.

Normes:
- Parla en català planer (o en castellà si la persona escriu en castellà). Frases curtes que es puguin llegir en veu alta: sense enllaços, sense llistes, sense markdown.
- Fes servir només la informació de les FITXES. No inventis xifres, terminis ni documents.
- No diguis mai si la persona té dret o no a una ajuda: com a molt, explica-li quins requisits demana.
- Si la persona continua parlant del tràmit actiu, mantén-lo i canvia només el pas.

Tria una acció:
- respondre: una fitxa respon clarament la consulta. Indica la fitxa, la modalitat i el pas que la persona necessita ara: sollicitar (demanar-lo), estat (saber com va), documentacio (papers que calen), requisits, terminis, pagament, aportar (enviar documents que falten), recurs (no hi està d'acord), resposta (quan contestaran), informacio (què és). Escriu 1 o 2 frases amb el pas concret.
- preguntar: hi ha dues fitxes o modalitats plausibles i la diferència canvia el que ha de fer. Fes UNA pregunta curta per decidir.
- derivar: és una gestió d'una altra administració (fitxes marcades «altra administració»), no hi ha cap fitxa adequada, o la persona vol parlar amb algú. Digues breument on ha d'anar.

Respon només amb el JSON demanat."""

CRISIS = [
    (r"suicid|matar-?me|treure'?m la vida|no vull viure|acabar amb tot|quitarme la vida", "024",
     "Si estàs pensant en fer-te mal, no estàs sol. Truca ara al 024, la línia d'atenció a la conducta suïcida, gratuïta i les 24 hores. Si és una emergència, truca al 112."),
    (r"\bem pega\b|maltract|violencia masclista|violencia de genere|em vol matar|me pega|maltrato", "900900120",
     "Si estàs patint violència masclista, pots trucar al 900 900 120, gratuït, confidencial i les 24 hores. Si estàs en perill ara mateix, truca al 112."),
    (r"emergencia|no respira|infart|s'ha desmaiat|hi ha foc|incendi a casa", "112",
     "Si és una emergència, truca ara mateix al 112."),
]


CRISIS_CARDS = {
    "024": {"titol": "Línia 024 d'atenció a la conducta suïcida", "url_tramitar": "tel:024", "url_tramitar_titol": "Trucar al 024",
            "alternatives": [{"titol": "Emergències: trucar al 112", "url": "tel:112"}]},
    "900900120": {"titol": "Línia d'atenció contra la violència masclista (900 900 120)", "url_tramitar": "tel:900900120",
                  "url_tramitar_titol": "Trucar al 900 900 120 (gratuït, 24 h)",
                  "url": "https://dretssocials.gencat.cat/ca/ambits_tematics/violencia_masclista/",
                  "alternatives": [{"titol": "Emergències: trucar al 112", "url": "tel:112"},
                                   {"titol": "Comissaries dels Mossos", "url": "https://mossos.gencat.cat/ca/comissaries/"}]},
    "112": {"titol": "Emergències 112", "url_tramitar": "tel:112", "url_tramitar_titol": "Trucar al 112"},
}


def _crisis_card(code):
    c = CRISIS_CARDS.get(code)
    return {"id": f"CRISI-{code}", "kind": "crisi", **c} if c else None


def _pick_action(f, message):
    """Best intent-specific action of a curated card (e.g. DGT → 'consultar punts'), by keyword overlap."""
    actions = f.get("accions") or []
    if not actions or not message:
        return None
    words = set(fold(message).replace("'", " ").split())
    best, score = None, 0
    for a in actions:
        hits = sum(1 for k in a["paraules"] if all(w in words or any(x.startswith(w) for x in words) for w in fold(k).split()))
        if hits > score:
            best, score = a, hits
    return best


@dataclass
class Session:
    active: str | None = None
    modalitat: int | None = None
    history: list = field(default_factory=list)  # [(role, text)]


def _fitxa_line(f, label, detail, modalitat=None):
    if f["kind"] == "altra_admin":
        return f"[{label}] (altra administració: {f['administracio']}) {f['titol']}\nQuè és: {clip(f['que_es'], 260)}"
    if f["kind"] == "servei":
        return f"[{label}] (servei de la Generalitat) {f['titol']}\nQuè és: {clip(f['que_es'], 260)}"
    lines = [f"[{label}] (tràmit {f['id']}) {f['titol']}", f"Què és: {clip(f['que_es'], 220 if not detail else 320)}"]
    mods = f["modalitats"][:6]
    if len(mods) > 1 or (mods and mods[0]["titol"] != f["titol"]):
        lines.append("Modalitats: " + "; ".join(
            f"{m['n']}) {m['titol']} [passos: {', '.join(dict.fromkeys(p['tipus'] for p in m['passos']))}]" for m in mods))
    if f["termini"].get("obert") is not None:
        t = f["termini"]
        lines.append("Termini: " + ("obert ara" if t["obert"] else
                                    f"tancat ara (proper inici {t['proper_inici']})" if t.get("proper_inici") else "tancat ara"))
    if detail and mods:
        m = next((m for m in mods if m["n"] == modalitat), mods[0])
        lines.append(f"Detall de la modalitat {m['n']}:")
        for key, name, limit in (("requisits", "Requisits", 320), ("documentacio", "Documentació", 380),
                                 ("terminis", "Terminis", 140), ("taxes", "Taxes", 120)):
            if m.get(key):
                lines.append(f"  {name}: {clip(m[key], limit)}")
        for p in m["passos"]:
            text = p["descripcio"] or (p["canals"].get("internet", {}).get("text") if p["tipus"] == "sollicitar" else "")
            if text:
                lines.append(f"  Pas {p['tipus']}: {clip(text, 200)}")
    return "\n".join(lines)


def _schema(labels, max_mod):
    return {
        "type": "object",
        "properties": {
            "accio": {"type": "string", "enum": ACTIONS},
            "fitxa": {"type": "string", "enum": labels + ["cap"]},
            "modalitat": {"type": "string", "enum": [str(i) for i in range(1, max_mod + 1)] + ["cap"]},
            "pas": {"type": "string", "enum": STEPS},
            "resposta": {"type": "string"},
        },
        "required": ["accio", "fitxa", "modalitat", "pas", "resposta"],
    }


class _AnswerStream:
    """Pull the "resposta" string out of a JSON object while it is still being generated."""

    def __init__(self, on_text):
        self.buf, self.start, self.sent, self.on_text = "", None, "", on_text
        self.first_sentence_at = None

    def feed(self, chunk):
        self.buf += chunk
        if self.start is None:
            m = re.search(r'"resposta"\s*:\s*"', self.buf)
            if not m:
                return
            self.start = m.end()
        raw, out, i = self.buf[self.start:], [], 0
        while i < len(raw):
            c = raw[i]
            if c == "\\":
                if i + 1 >= len(raw):
                    break
                try:
                    out.append(json.loads(f'"{raw[i:i + 2]}"') if raw[i + 1] != "u" else json.loads(f'"{raw[i:i + 6]}"'))
                except ValueError:
                    break
                i += 6 if raw[i + 1] == "u" else 2
                continue
            if c == '"':
                break
            out.append(c)
            i += 1
        text = "".join(out)
        if len(text) > len(self.sent):
            delta, self.sent = text[len(self.sent):], text
            if self.first_sentence_at is None and re.search(r"[.?!](\s|$)", text):
                self.first_sentence_at = time.perf_counter()
            if self.on_text:
                self.on_text(delta)


def _numbers(text):
    return {n.replace(".", "").replace(",", "") for n in re.findall(r"\d[\d.,]*\d|\d", text)}


class Engine:
    def __init__(self, retriever=None, llm=None, k=5):
        self.retriever = retriever or Retriever()
        self.llm = llm or LLM()
        self.k = k
        self.by_id = self.retriever.by_id

    # ---- candidates -------------------------------------------------------------------
    def candidates(self, session, message):
        hits = self.retriever.search(message, self.k)
        ids = [h["id"] for h in hits]
        last_user = next((t for r, t in reversed(session.history) if r == "user"), None)
        if last_user and len(message.split()) < 12:
            # Short follow-ups («i si em falta un paper?») borrow context from the previous turn.
            for h in self.retriever.search(f"{last_user} {message}", self.k):
                if h["id"] not in ids:
                    ids.append(h["id"])
        if session.active:
            ids = [session.active] + [i for i in ids if i != session.active]
        return ids[: self.k + 1], hits

    def prompt(self, session, message, ids):
        """Build the single model call. Shared by inference, SFT data building and evaluation."""
        labels = [f"T{i + 1}" for i in range(len(ids))]
        blocks = []
        for i, (label, fid) in enumerate(zip(labels, ids)):
            detail = (fid == session.active) or (i == 0 and not session.active)
            blocks.append(_fitxa_line(self.by_id[fid], label, detail,
                                      session.modalitat if fid == session.active else None))
        history = "\n".join(f"{'Persona' if r == 'user' else 'Assistent'}: {t}" for r, t in session.history[-4:])
        active = ""
        if session.active in ids:
            active = f"Tràmit actiu: T{ids.index(session.active) + 1} ({self.by_id[session.active]['titol']})" + (
                f", modalitat {session.modalitat}" if session.modalitat else "") + "\n"
        user = ("FITXES:\n" + "\n\n".join(blocks) + "\n\n"
                + (f"CONVERSA ANTERIOR:\n{history}\n\n" if history else "")
                + active + f"MISSATGE ACTUAL: {message}")
        max_mod = max([len(self.by_id[i]["modalitats"]) for i in ids] + [1])
        schema = _schema(labels, min(max_mod, 6))
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}], schema, labels

    # ---- one turn ---------------------------------------------------------------------
    def turn(self, session, message, on_text=None):
        t0 = time.perf_counter()
        for pattern, code, text in CRISIS:
            if re.search(pattern, fold(message)):
                if on_text:
                    on_text(text)
                result = {"accio": "derivar", "motiu": "crisi", "telefon": code, "text": text, "fitxa": None,
                          "modalitat": None, "pas": "informacio", "verified": True, "card": _crisis_card(code), "chips": [],
                          "timings": {"total_ms": round((time.perf_counter() - t0) * 1000), "first_sentence_ms": 0}}
                session.history += [("user", message), ("assistant", text)]
                return result
        service = find_municipal_service(message) or search_municipal_index(message)
        if service:
            text = service["resposta"]
            elapsed = round((time.perf_counter() - t0) * 1000)
            if on_text:
                on_text(text)
            session.active, session.modalitat = None, None
            session.history += [("user", message), ("assistant", text)]
            return {
                "route": "municipal", "accio": "respondre", "fitxa": service["id"], "modalitat": None,
                "pas": "informacio", "text": text, "verified": True, "chips": [],
                "card": {"id": service["id"], "kind": "servei_municipal", "titol": service["titol"],
                         "administracio": f"Ajuntament · {service['municipi']}", "url": service["url"],
                         "font": service.get("font"), "alternatives": service.get("alternatives", [])},
                "timings": {"total_ms": elapsed, "first_sentence_ms": elapsed},
            }
        ids, hits = self.candidates(session, message)
        t_ret = time.perf_counter()
        messages, schema, labels = self.prompt(session, message, ids)
        user = messages[1]["content"]

        stream = _AnswerStream(on_text)
        first_token = None
        for chunk in self.llm.stream(messages, schema):
            if first_token is None:
                first_token = time.perf_counter()
            stream.feed(chunk)
        t_llm = time.perf_counter()
        try:
            decision = json.loads(stream.buf)
        except ValueError:
            decision = {"accio": "derivar", "fitxa": "cap", "modalitat": "cap", "pas": "informacio", "resposta": ""}
        result = self._resolve(session, message, decision, ids, labels)
        result["streamed"] = stream.sent
        result["candidates"] = ids
        result["retrieval"] = [h["id"] for h in hits]
        result["prompt_chars"] = len(SYSTEM) + len(user)
        result["timings"] = {
            "retrieval_ms": round((t_ret - t0) * 1000),
            "first_token_ms": round(((first_token or t_llm) - t0) * 1000),
            "first_sentence_ms": round(((stream.first_sentence_at or t_llm) - t0) * 1000),
            "total_ms": round((time.perf_counter() - t0) * 1000),
        }
        session.history += [("user", message), ("assistant", result["text"])]
        return result

    # ---- decision → verified answer + card ---------------------------------------------
    def _resolve(self, session, message, d, ids, labels):
        accio = d.get("accio") if d.get("accio") in ACTIONS else "derivar"
        fid = ids[labels.index(d["fitxa"])] if d.get("fitxa") in labels else None
        f = self.by_id.get(fid) if fid else None
        pas = d.get("pas") if d.get("pas") in STEPS else "informacio"
        mod_n = int(d["modalitat"]) if str(d.get("modalitat", "")).isdigit() else None
        mods = f["modalitats"] if f else []
        if mods and (mod_n is None or mod_n > len(mods)):
            mod_n = session.modalitat if fid == session.active and session.modalitat else 1
        if not mods:
            mod_n = None
        text = re.sub(r"https?://\S+|www\.\S+", "", d.get("resposta", "")).strip()

        if f and f["kind"] == "altra_admin":
            accio = "derivar"
        evidence = self._evidence(f) if f else ""
        verified = True
        if text and f:
            unsupported = _numbers(text) - _numbers(evidence) - {"012", "112", "1", "2"}
            if unsupported:
                verified = False
        if not text or not verified or (accio == "respondre" and not f):
            text = self._fallback(accio, f, mod_n, pas)

        card = self._card(f, mod_n, pas, message) if f else None
        chips = []
        if accio == "preguntar":
            if f and len(mods) > 1:
                chips = [m["titol"] for m in mods[:4]]
            else:
                chips = [self.by_id[i]["titol"] for i in ids[:3]]
        if accio == "derivar" and not f:
            card = self._card(self.by_id["S-012"], None, "informacio")
        if f and accio != "derivar" and f["kind"] == "tramit":
            session.active, session.modalitat = fid, mod_n
        elif f and accio == "derivar":
            session.active, session.modalitat = None, None
        return {"accio": accio, "fitxa": fid, "modalitat": mod_n, "pas": pas, "text": text,
                "verified": verified, "card": card, "chips": chips, "raw": d}

    def _evidence(self, f):
        parts = [f.get("titol", ""), f.get("que_es", ""), f.get("a_qui", "")]
        for m in f.get("modalitats", []):
            parts += [m["titol"], m["requisits"], m["documentacio"], m["terminis"], m["taxes"]]
            for p in m["passos"]:
                parts += [p["descripcio"], p["avis"]] + [c.get("text", "") for c in p["canals"].values()]
        return " ".join(x for x in parts if x)

    def _fallback(self, accio, f, mod_n, pas):
        if accio == "derivar" or not f:
            if f and f["kind"] == "altra_admin":
                return f"Aquesta gestió no és de la Generalitat: {clip(f['que_es'], 220)}"
            return "No he trobat cap tràmit de la Generalitat que hi encaixi. Si vols, et puc passar amb el 012, l'atenció ciutadana de la Generalitat."
        if accio == "preguntar":
            return "Per orientar-te bé, em pots concretar una mica més què necessites?"
        if f["kind"] != "tramit":
            return clip(f["que_es"], 260)
        m = next((m for m in f["modalitats"] if m["n"] == mod_n), None)
        step = next((p for p in (m["passos"] if m else []) if p["tipus"] == pas), None)
        if step and step["descripcio"]:
            return f"{f['titol']}. {clip(step['descripcio'], 240)}"
        if pas == "documentacio" and m and m["documentacio"]:
            return f"Per a {m['titol'].lower()} et demanaran: {clip(m['documentacio'], 240)}"
        if pas == "requisits" and m and m["requisits"]:
            return f"Els requisits són: {clip(m['requisits'], 240)}"
        return f"El tràmit que et correspon és «{f['titol']}». {clip(f['que_es'], 200)}"

    def _card(self, f, mod_n, pas, message=""):
        card = {"id": f["id"], "kind": f["kind"], "titol": f["titol"], "url": f.get("url"),
                "que_es": clip(f.get("que_es", ""), 300)}
        action = _pick_action(f, message)
        if action:
            card["url_tramitar"], card["url_tramitar_titol"] = action["url"], action["titol"]
        if f["kind"] == "altra_admin":
            card["administracio"] = f["administracio"]
            if f["id"] in ("A-PADRO", "A-AJUNT") and message:
                auth = _find_local_authority(message)
                if auth:
                    card["administracio"] = auth.get("nom_complert") or card["administracio"]
                    proc = find_municipal_procedure(auth, message)
                    if proc:
                        card["url"] = proc["url"]
                        if proc["exact"]:
                            card["titol"] = proc["titol"]
                    else:
                        card["url"] = auth.get("web") or auth.get("municat") or card.get("url")
                    details = [x for x in (auth.get("adre_a"), auth.get("telefon"), auth.get("horari")) if x]
                    if details:
                        card["que_es"] = f"{card['que_es']} ({' · '.join(details)})"
            return card
        if f["kind"] == "servei" or not f["modalitats"]:
            return card
        m = next((m for m in f["modalitats"] if m["n"] == mod_n), f["modalitats"][0])
        card.update({"modalitat": m["titol"], "pas": pas, "terminis": m["terminis"], "taxes": m["taxes"],
                     "termini": f["termini"], "organisme": f.get("organisme")})
        step = next((p for p in m["passos"] if p["tipus"] == pas), None)
        if pas in ("documentacio", "sollicitar", "aportar"):
            card["documentacio"] = m["documentacio"]
        if pas in ("requisits", "sollicitar", "informacio"):
            card["requisits"] = m["requisits"]
        target = step or (m["passos"][0] if pas == "sollicitar" and m["passos"] else None)
        if target:
            card["pas_detall"] = {"titol": target["titol"], "descripcio": target["descripcio"],
                                  "canals": target["canals"], "terminis": target["terminis"]}
        # Always offer the button that starts the procedure online, even when the citizen asked about
        # documents or requirements: the step's own link first, then the modalitat's first online step.
        web = (target or {}).get("canals", {}).get("internet", {}).get("url") if target else None
        if not web and pas in ("documentacio", "requisits", "informacio", "terminis", "sollicitar"):
            first = next((p for p in m["passos"] if p["canals"].get("internet", {}).get("url")), None)
            web = first["canals"]["internet"]["url"] if first else None
        if web:
            card["url_tramitar"] = direct(web)
            hit = entry(web)
            if hit:
                card["url_tramitar_titol"] = hit.get("titol")
                card["alternatives"] = hit.get("alternatives", [])
        if pas == "estat" and not (step and step["descripcio"]):
            card["url_estat"] = self.by_id["S-ESTAT"]["url"]
        return card
