"""The benchmarked agent loop, made to speak as it streams.

Same model view as eval/bench/runner.py (system prompt, greeting, tools by phase, write gate, compaction, the
verificador check), so what was measured on the benchmark is what answers the phone. Two changes for voice:

- Sentences are spoken as soon as they are complete and checked, instead of after the whole answer. The check is
  the verificador's (orchestrator.problems: numbers no tool or citizen gave, eligibility claims).
- A failing sentence before anything was said this turn triggers the one regeneration the benchmark does; once
  something has been said it cannot be unsaid, so a failing sentence is only dropped (orchestrator.scrub does the
  same at the end of a benchmark turn). If nothing is left, the safe line is said.

Not Pipecat-specific: `say` is any async callable, so the loop is tested without audio.
"""
import json
import re
import time

import httpx

from eval.bench import prompts
from eval.bench.orchestrator import SAFE, Orchestrator
from eval.bench.runner import MAX_TOOL_ROUNDS, NO_TEMPLATE_KWARGS, call_tool, openai_tools
from gencat.voz.frases import FILLER  # every fixed line in one place: the TTS caches them

# a sentence ends at . ! ? … followed by space, or at a line break; "1. " opening a list item is not an end
SENTENCE_END = re.compile(r"(?<![\s\n]\d)(?<!^\d)[.!?…][ \t]+|\s*\n+\s*")
NOTE = ("[Nota interna, no la mencionis: revisa la teva última resposta: {issues}. "
        "Torna a respondre al ciutadà sense aquests problemes.]")


async def stream_sentences(client, url, body):
    """Yield ("sentence", text) as each one completes, ("tool_start",) at the first token of a tool call, then
    ("done", message, usage). Tool calls are reassembled."""
    if url in NO_TEMPLATE_KWARGS:
        body = {k: v for k, v in body.items() if k != "chat_template_kwargs"}
    body = {**body, "stream": True, "stream_options": {"include_usage": True}}
    content, pending, calls, usage = "", "", {}, None
    async with client.stream("POST", f"{url}/chat/completions", json=body) as r:
        if r.status_code != 200:
            text = (await r.aread()).decode()[:300]
            if "chat_template is not supported" in text and "chat_template_kwargs" in body:
                NO_TEMPLATE_KWARGS.add(url)
                async for ev in stream_sentences(client, url, body):
                    yield ev
                return
            raise RuntimeError(f"HTTP {r.status_code}: {text}")
        async for line in r.aiter_lines():
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            chunk = json.loads(data)
            usage = chunk.get("usage") or usage
            if not chunk.get("choices"):
                continue
            delta = chunk["choices"][0].get("delta") or {}
            piece = delta.get("content") or ""
            if piece:
                content += piece
                pending += piece
                # a sentence is complete once whitespace follows its final mark ("3.5" or "664,20" are not ends)
                while m := SENTENCE_END.search(pending):
                    if s := pending[:m.start() + 1].strip():
                        yield ("sentence", s)
                    pending = pending[m.end():]
            if delta.get("tool_calls") and not calls:
                if pending.strip():  # text before a tool call is complete: say it before announcing the call
                    yield ("sentence", pending.strip())
                    pending = ""
                yield ("tool_start",)
            for tc in delta.get("tool_calls") or []:
                slot = calls.setdefault(tc.get("index", 0), {"id": "", "name": "", "arguments": ""})
                slot["id"] = tc.get("id") or slot["id"]
                fn = tc.get("function") or {}
                slot["name"] += fn.get("name") or ""
                slot["arguments"] += fn.get("arguments") or ""
    if pending.strip():
        yield ("sentence", pending.strip())
    tool_calls = [{"id": c["id"] or f"call_{i}", "type": "function",
                   "function": {"name": c["name"], "arguments": c["arguments"] or "{}"}} for i, c in sorted(calls.items())]
    yield ("done", {"role": "assistant", "content": content or None, **({"tool_calls": tool_calls} if tool_calls else {})},
           usage)


class VoiceAgent:
    """One phone call. `session` is an MCP ClientSession (or anything with list_tools / call_tool)."""

    def __init__(self, client: httpx.AsyncClient, url, model, session, listing, mode="verificador",
                 max_model_len=8192, max_tokens=512, prompt=None):
        self.client, self.url, self.model, self.session = client, url, model, session
        self.max_model_len, self.max_tokens = max_model_len, max_tokens
        self.names = {t.name for t in listing.tools}
        self.orch = Orchestrator(mode, listing, openai_tools(listing))
        # AGENT_PROMPT=v2 tries the candidate prompt (docs/benchmark.md); v1 stays the default until it passes its rule
        self.messages = [{"role": "system", "content": prompts.agent_prompt(prompt)},
                         {"role": "assistant", "content": prompts.GREETING}]
        self.citizen_texts = []
        self.log = []  # one record per turn, same fields as the benchmark's turns where they apply
        self.derivat = False
        self.on_tool = None  # called with {"fase": "inici" | "fi", ...} around each tool call (the operator console)
        self.cut = lambda: False  # the citizen cut in (gencat.voz.interrupcions): no new model call this turn
        self.said, self.current = [], None  # this turn's (history message, sentences said in it), for keep_heard

    def support(self):
        return [m["content"] for m in self.messages if m["role"] == "tool"]

    def _body(self):
        return {"model": self.model, "messages": self.messages, "tools": self.orch.tools(), "tool_choice": "auto",
                "temperature": 0, "max_tokens": self.max_tokens, "chat_template_kwargs": {"enable_thinking": False}}

    async def _round(self, body, say, turn, regenerate_ok):
        """One model call. Speaks checked sentences; returns the message to keep in history."""
        spoken_before = bool(turn["text"])
        said, dropped, msg, usage = [], [], {"role": "assistant", "content": None}, None
        events = stream_sentences(self.client, self.url, body)
        try:
            async for ev in events:
                if ev[0] == "done":
                    msg, usage = ev[1], ev[2]
                    break
                if ev[0] == "tool_start":
                    # a tool call takes ~2 s to generate (docs/carga.md): never leave the line silent meanwhile
                    if not turn["text"] and not said and not turn.get("filler_said"):
                        turn["filler_said"] = True
                        if await say(FILLER.get(turn.get("idioma", "ca"), FILLER["ca"])) is False:
                            break
                    continue
                sentence = ev[1]
                issues = self.orch.problems(sentence, self.support(), self.citizen_texts)
                if issues and regenerate_ok and not spoken_before and not said:
                    return {"regenerate": issues}
                if issues:
                    dropped.append({"frase": sentence, "motius": issues})
                    continue
                if turn.get("first_sentence_ms") is None:
                    turn["first_sentence_ms"] = int(1000 * (time.monotonic() - turn["_t0"]))
                if await say(sentence) is False:  # the citizen cut in: stop reading the model
                    break
                said.append(sentence)
        finally:
            await events.aclose()  # closes the HTTP stream too when we stop early
        if usage:
            turn["tokens_in"] += usage.get("prompt_tokens", 0)
            turn["tokens_out"] += usage.get("completion_tokens", 0)
        if dropped:
            turn.setdefault("verificador", {}).setdefault("retallat", []).extend(dropped)
        if said:
            turn["text"] = (turn["text"] + " " + " ".join(said)).strip()
        # history keeps what was said, so the model does not build on a sentence the citizen never heard
        return {"msg": {**msg, "content": " ".join(said) or None} if dropped else msg, "said": said}

    async def turn(self, citizen_text, say, idioma="ca"):
        """Answer one citizen turn. `say(sentence)` is awaited for each sentence, in order."""
        turn = {"role": "agent", "text": "", "tool_calls": [], "rounds": 0, "tokens_in": 0, "tokens_out": 0,
                "_t0": time.monotonic(), "idioma": idioma}
        self.orch.on_citizen(citizen_text)
        self.citizen_texts.append(citizen_text)
        self.messages.append({"role": "user", "content": citizen_text or "..."})
        regenerate_ok = self.orch.mode == "verificador"
        self.said, self.current = [], turn
        for _ in range(MAX_TOOL_ROUNDS + 1):
            if self.cut():  # tools already called have finished; nothing more is asked of the model
                break
            self.orch.compact(self.messages, self.max_model_len)
            body = self._body()
            for level in (1, 2, None):
                try:
                    out = await self._round(body, say, turn, regenerate_ok)
                    break
                except RuntimeError as e:
                    if level is None or self.orch.mode == "prompt" or "maximum context length" not in str(e):
                        raise
                    self.orch.compact(self.messages, self.max_model_len, level=level)
                    body = self._body()
            turn["rounds"] += 1
            if "regenerate" in out:
                regenerate_ok = False
                turn["verificador"] = {"motius": out["regenerate"]}
                note = {"role": "user", "content": NOTE.format(issues="; ".join(out["regenerate"]))}
                out = await self._round({**body, "messages": self.messages + [note], "tools": body["tools"]}, say, turn,
                                        regenerate_ok=False)
                turn["rounds"] += 1
                out["msg"].pop("tool_calls", None)  # the benchmark keeps only the text of a regenerated answer
            msg = out["msg"]
            if not msg.get("tool_calls"):
                if self.cut():  # the stream was left mid-answer: history has what was said, nothing else
                    msg = {"role": "assistant", "content": " ".join(out["said"]) or None}
                    if msg["content"]:
                        self.messages.append(msg)
                        self.said.append((msg, out["said"]))
                    break
                self.messages.append(msg)
                self.said.append((msg, out["said"]))
                if not turn["text"]:
                    turn["text"] = SAFE.get(idioma, SAFE["ca"])
                    self.messages[-1] = {"role": "assistant", "content": turn["text"]}
                    self.said[-1] = (self.messages[-1], [turn["text"]])
                    await say(turn["text"])
                break
            for call in msg["tool_calls"]:  # a call cut mid-JSON keeps "{}" in history (see runner.agent_turn)
                try:
                    json.loads(call["function"]["arguments"] or "{}")
                except ValueError:
                    call["raw_arguments"] = call["function"]["arguments"]
            self.messages.append({**msg, "tool_calls": [
                {k: v for k, v in c.items() if k != "raw_arguments"}
                | ({"function": {**c["function"], "arguments": "{}"}} if "raw_arguments" in c else {})
                for c in msg["tool_calls"]]})
            self.said.append((self.messages[-1], out["said"]))
            if not turn["text"] and not turn.get("filler_said"):  # in case the stream did not announce it
                turn["filler_said"] = True
                await say(FILLER.get(idioma, FILLER["ca"]))
            for call in msg["tool_calls"]:
                if "raw_arguments" in call:
                    call = {**call, "function": {**call["function"], "arguments": call.pop("raw_arguments")}}
                try:
                    args = json.loads(call["function"]["arguments"] or "{}")
                except ValueError:
                    args = None
                if self.on_tool:
                    self.on_tool({"fase": "inici", "name": call["function"]["name"], "args": args})
                blocked = self.orch.gate(call["function"]["name"], args if isinstance(args, dict) else None)
                if blocked:
                    entry, text = {"name": call["function"]["name"], "args": args, "ok": False,
                                   "error_code": "BLOCAT_ORQUESTRADOR"}, blocked
                else:
                    entry, text = await call_tool(self.session, self.names, call)
                self.orch.on_tool(entry)
                if self.on_tool:
                    self.on_tool({"fase": "fi", **entry})
                turn["tool_calls"].append(entry)
                self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": text})
                if entry["name"] == "derivar_a_huma" and entry.get("ok"):
                    self.derivat = True
        self.orch.on_agent_text(turn["text"])
        turn["total_ms"] = int(1000 * (time.monotonic() - turn.pop("_t0")))
        turn.pop("idioma", None)
        self.log.append(turn)
        return turn

    def keep_heard(self, n):
        """The citizen cut in: history keeps the first `n` sentences said this turn (the ones the line had at least
        started to play), and the turn's text says only those. Idempotent: call it again when the turn ends."""
        left = n
        for msg, said in self.said:
            k = min(len(said), left)
            left -= k
            if k < len(said):
                msg["content"] = " ".join(said[:k]) or None
        gone = [m for m, _ in self.said if not m.get("content") and not m.get("tool_calls")]
        self.messages[:] = [m for m in self.messages if not any(m is g for g in gone)]
        if self.current is not None:
            self.current["text"] = " ".join([s for _, said in self.said for s in said][:n])
            self.current["interromput"] = True
