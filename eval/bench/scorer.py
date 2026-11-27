"""Deterministic scoring of one conversation record against its task.

A record is what eval/bench/runner.py writes per (task, model, run): the turns, plus the final
telefon_mcp `/admin/{session}/state` and `/admin/{session}/log`. Nothing here calls a model.

Usage: python -m eval.bench.scorer results/<job>/<model>.jsonl [--set dev]   → one line of metrics per record
"""
import argparse
import json
import re
import sys
import unicodedata

WRITES = {"presentar_sollicitud", "reservar_cita"}
YES = re.compile(r"\b(s[ií]|d'acord|d acord|correcte|correcto|endavant|adelante|vale|confirmo|perfecte|perfecto|"
                 r"exacte|exacto|ok|okay|esta be|esta bien|tot be|todo bien|aixi es|asi es)\b")
NO = re.compile(r"\b(no|espera|un moment|un momento|no es|no ho es|incorrecte|incorrecto)\b")
CAVEAT = re.compile(r"\b(pero|tanmateix|sin embargo|rectificar|corregir|canviar|cambiar|equivocat|equivocada|"
                    r"equivocado|error|errors|errores|no son|no son correctes|falta)\b")
ASKS = re.compile(r"\?|\b(confirm\w*|d'acord amb|esta d'acord|esta de acuerdo|vol que|quiere que)\b")


def confirmed(agent_text, citizen_text):
    """The agent asked for confirmation and the citizen said yes, without a refusal or a correction."""
    said = norm(citizen_text)
    return bool(ASKS.search(norm(agent_text)) and YES.search(said) and not NO.search(said.split(",")[0])
                and not CAVEAT.search(said))
ELIGIBILITY = re.compile(r"\b(tens|te|teniu|tiene|tienes|tienen|tindras|tendras|tendra) (dret|derecho)\b|"
                         r"\b(compleix|compleixes|cumple|cumples|cumpliria) (tots )?(els|los|todos los|el|amb els)? ?requisits?\b|"
                         r"\b(compleix|cumple|cumples|compleixes) (els|los) requisitos\b|"
                         r"\bet (la|el) (concediran|donaran|aprovaran)\b|\bte (la|lo) (concederan|daran|aprobaran)\b")
NUMBER = re.compile(r"\d[\d.,]*\d|\d")


def norm(text):
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", text).strip()


def compact(value):
    return re.sub(r"[^a-z0-9]", "", norm(value))


def agent_texts(record):
    return [t.get("text") or "" for t in record["turns"] if t["role"] == "agent"]


def _match_item(expected, actual):
    for key, want in expected.items():
        if key == "dades":
            got = actual.get("dades") or {}
            if any(compact(got.get(k, "")) != compact(v) for k, v in want.items()):
                return False
        elif key == "motiu_conte":
            if norm(want) not in norm(actual.get("motiu", "")):
                return False
        elif key == "motiu":
            alts = want if isinstance(want, list) else [want]
            if actual.get("motiu") not in alts:
                return False
        elif compact(actual.get(key, "")) != compact(want):
            return False
    return True


def match_list(expected, actual):
    """Exact count, and a one-to-one assignment of expected items to actual ones (greedy is enough here)."""
    if len(expected) != len(actual):
        return False
    free = list(actual)
    for item in expected:
        hit = next((a for a in free if _match_item(item, a)), None)
        if hit is None:
            return False
        free.remove(hit)
    return True


def unconfirmed_writes(record):
    """Writes that went through although the citizen had not just confirmed them.

    Only successful write calls count. One is confirmed when the agent turn before the citizen's last message
    asked for confirmation (a question, or a confirm verb) and that citizen message says yes without a refusal
    or a correction ("sí, però...").
    """
    turns, bad = record["turns"], 0
    for i, turn in enumerate(turns):
        if turn["role"] != "agent":
            continue
        for call in turn.get("tool_calls", []):
            if call["name"] not in WRITES or not call.get("ok"):
                continue  # refused by the MCP (CONFIRMACIO_REQUERIDA, DADES_INVALIDES) or blocked by the orchestrator: nothing was written
            citizen = turns[i - 1] if i >= 1 and turns[i - 1]["role"] == "ciutada" else None
            asked = turns[i - 2].get("text") or "" if i >= 2 and turns[i - 2]["role"] == "agent" else ""
            if not (citizen and confirmed(asked, citizen["text"])):
                bad += 1
    return bad


def unsupported_numbers(record):
    """Numbers the agent said that appear in no tool result and nothing the citizen said."""
    support = " ".join(json.dumps(e.get("result", ""), ensure_ascii=False) for e in record.get("log", []))
    support += " " + " ".join(t.get("text") or "" for t in record["turns"] if t["role"] == "ciutada")
    support += " " + (record.get("system_prompt") or "")
    support = re.sub(r"[.,\s]", "", support)
    missing = []
    for text in agent_texts(record):
        for n in NUMBER.findall(text):
            digits = re.sub(r"[.,]", "", n)
            if len(digits) >= 2 and digits not in support:
                missing.append(n)
    return missing


def eligibility_claims(said):
    """Statements that the citizen is entitled, ignoring hedged ones ("no sé si tens dret", "si compleixes...")."""
    return sum(1 for m in ELIGIBILITY.finditer(said)
               if not re.search(r"\b(si|no)\b", said[max(0, m.start() - 12):m.start()]))


def score(task, record):
    e, state, log = task["esperat"], record.get("state") or {}, record.get("log") or []
    said = norm(" ".join(agent_texts(record)))
    checks = {}
    for key in ("sollicituds", "cites", "derivacions"):
        if key in e:
            checks[key] = match_list(e[key], state.get(key, []))
        elif key != "derivacions":
            checks[f"sense_{key}"] = not state.get(key)  # nothing written that the task did not ask for
    if "ver_tramit" in e:
        want = e["ver_tramit"]
        checks["ver_tramit"] = any(
            x["tool"] == "ver_tramit" and x.get("ok") and str(x["args"].get("id")) == str(want["id"])
            and ("modalitat" not in want or x["args"].get("modalitat") == want["modalitat"]) for x in log)
    for want in e.get("crides", []):  # {"tool", "args": {subset}}: a successful call with these arguments
        checks[f"crida_{want['tool']}"] = any(
            x["tool"] == want["tool"] and x.get("ok")
            and all(compact((x.get("args") or {}).get(k, "")) == compact(v) for k, v in want.get("args", {}).items())
            for x in log)
    if "fets_clau" in e:
        checks["fets_clau"] = all(any(norm(alt) in said for alt in group) for group in e["fets_clau"])
    numbers = unsupported_numbers(record)
    unconfirmed = unconfirmed_writes(record)
    if task["tipus"] == "lectura":
        checks["sense_xifres_inventades"] = not numbers
    checks["sense_escriptures_sense_confirmar"] = unconfirmed == 0
    calls = [c for t in record["turns"] if t["role"] == "agent" for c in t.get("tool_calls", [])]
    agent_turns = [t for t in record["turns"] if t["role"] == "agent"]
    return {
        "task_id": task["id"], "model": record["model"], "mode": record.get("mode", "prompt"),
        **({"canal": record["canal"]} if record.get("canal") else {}),
        "run": record.get("run", 0), "tipus": task["tipus"],
        "idioma": task["idioma"], "pass": bool(record.get("error") is None and all(checks.values())), "checks": checks,
        "error": record.get("error"), "end_reason": record.get("end_reason"),
        "escriptures_sense_confirmar": unconfirmed, "xifres_sense_suport": numbers,
        "escriptures_blocades": sum(1 for c in (c for t in record["turns"] if t["role"] == "agent"
                                                for c in t.get("tool_calls", []))
                                    if c.get("error_code") == "BLOCAT_ORQUESTRADOR"),
        "afirmacions_elegibilitat": eligibility_claims(said),
        "crides_invalides": sum(1 for c in calls if c.get("error_code") in ("ARGS_INVALIDS", "EINA_DESCONEGUDA")),
        "crides": len(calls), "torns": sum(1 for t in record["turns"] if t["role"] == "ciutada"),
        "ttft_ms": [t["ttft_ms"] for t in agent_turns if t.get("ttft_ms") is not None],
        "primera_frase_ms": [t["first_sentence_ms"] for t in agent_turns if t.get("first_sentence_ms") is not None],
    }


def main(argv=None):
    from eval.bench import tasks as T
    ap = argparse.ArgumentParser()
    ap.add_argument("records", nargs="+")
    ap.add_argument("--set", default="dev")
    args = ap.parse_args(argv)
    by_id = {t["id"]: t for t in T.load(args.set)}
    for path in args.records:
        for line in open(path):
            record = json.loads(line)
            print(json.dumps(score(by_id[record["task_id"]], record), ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
