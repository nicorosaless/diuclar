"""Replay the hand-labelled conversations through the engine and score each turn.

  python eval/run.py --name base-7b-mac                       # local Ollama
  GENCAT_LLM='openai:http://localhost:8000/v1|gencat-7b' python eval/run.py --name ft-7b-h100
  python eval/run.py --retrieval-only                         # no LLM: search quality only

The conversation state is the model's own (a wrong first turn can derail the follow-up), as in a call.
"""
import argparse
import json
import pathlib
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gencat.engine import Engine, Session  # noqa: E402
from gencat.retrieve import Retriever  # noqa: E402


def pct(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))] if values else None


def score(turn, r):
    gold_f = turn.get("fitxa")
    out = {"accio": r["accio"] in turn["accio"]}
    if turn.get("crisi"):
        out["fitxa"] = r.get("motiu") == "crisi"
    elif gold_f is not None:
        out["fitxa"] = r["fitxa"] in gold_f
    if turn.get("pas") and r["accio"] == "respondre":
        out["pas"] = r["pas"] in turn["pas"]
    if turn.get("modalitat") and r["accio"] == "respondre" and out.get("fitxa"):
        out["modalitat"] = r["modalitat"] in turn["modalitat"]
    out["ok"] = all(out.values())
    out["confident_wrong"] = r["accio"] == "respondre" and out.get("fitxa") is False
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--name", default="run")
    ap.add_argument("--file", default=str(ROOT / "eval" / "conversations.jsonl"))
    ap.add_argument("--retrieval-only", action="store_true")
    ap.add_argument("--embedder", default=None, help="e5-small | bge-m3 | none …")
    ap.add_argument("--no-queries", action="store_true", help="ignore synthetic doc2query expansions")
    args = ap.parse_args()
    convs = [json.loads(line) for line in open(args.file) if line.strip()]
    emb = None if args.embedder == "none" else (args.embedder or None)
    retriever = Retriever(**({"embedder": emb} if args.embedder else {}), use_queries=not args.no_queries)

    if args.retrieval_only:
        hits1 = hits5 = n = 0
        for c in convs:
            history = []
            for t in c["turns"]:
                gold = [g for g in (t.get("fitxa") or []) if g]
                q = t["user"] if not history or len(t["user"].split()) >= 12 else f"{history[-1]} {t['user']}"
                history.append(t["user"])
                if not gold:
                    continue
                ids = [h["id"] for h in retriever.search(q, 5)]
                n += 1
                hits1 += ids[0] in gold if ids else 0
                hits5 += any(g in ids for g in gold)
        print(f"retrieval ({args.embedder or 'default'}): R@1 {hits1 / n:.0%}  R@5 {hits5 / n:.0%}  (n={n})")
        return

    engine = Engine(retriever=retriever)
    engine.llm.warm()
    rows = []
    for c in convs:
        session = Session()
        for i, t in enumerate(c["turns"]):
            r = engine.turn(session, t["user"])
            s = score(t, r)
            gold = [g for g in (t.get("fitxa") or []) if g]
            s["retrieved"] = (not gold) or any(g in r.get("retrieval", r.get("candidates", [])) or g in (r.get("candidates") or []) for g in gold)
            rows.append({"conv": c["id"], "turn": i, "user": t["user"], "text": r["text"], "pred": {
                k: r.get(k) for k in ("accio", "fitxa", "modalitat", "pas", "verified")}, "score": s,
                "timings": r["timings"]})
            mark = "✓" if s["ok"] else "✗"
            print(f"{mark} {c['id']}#{i} {r['accio']:<9} {str(r['fitxa']):<8} m{r['modalitat']} {r['pas']:<12}"
                  f" {r['timings'].get('first_sentence_ms', 0):>6} ms │ {r['text'][:90]}", flush=True)

    n = len(rows)
    agg = lambda key: sum(1 for r in rows if r["score"].get(key)) / max(1, sum(1 for r in rows if key in r["score"]))
    lat_first = [r["timings"]["first_sentence_ms"] for r in rows if r["timings"].get("total_ms")]
    lat_total = [r["timings"]["total_ms"] for r in rows if r["timings"].get("total_ms")]
    summary = {
        "name": args.name, "llm": engine.llm.name, "turns": n, "date": time.strftime("%Y-%m-%d %H:%M"),
        "turn_success": agg("ok"), "fitxa": agg("fitxa"), "accio": agg("accio"), "pas": agg("pas"),
        "modalitat": agg("modalitat"), "retrieved": agg("retrieved"),
        "confident_wrong": sum(r["score"]["confident_wrong"] for r in rows) / n,
        "unverified_answers": sum(1 for r in rows if r["pred"]["verified"] is False) / n,
        "first_sentence_ms_p50": statistics.median(lat_first), "first_sentence_ms_p95": pct(lat_first, 0.95),
        "total_ms_p50": statistics.median(lat_total), "total_ms_p95": pct(lat_total, 0.95),
    }
    out = ROOT / "eval" / "results"
    out.mkdir(exist_ok=True)
    (out / f"{args.name}.json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1))
    print("\n" + "\n".join(f"{k:>24}: {v:.0%}" if isinstance(v, float) and v <= 1 else f"{k:>24}: {v}"
                           for k, v in summary.items()))


if __name__ == "__main__":
    main()
