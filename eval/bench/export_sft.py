"""Turn a teacher's passing benchmark conversations into multi-turn SFT data for gencat.train_lora --format conv.

  python -m eval.bench.export_sft --set train eval/results/mn5/<job>/<teacher>.orquestador.jsonl --out data/build/sft-conv

Only conversations on the `train` set are accepted (never dev, test or transfer), only those the scorer
passes, and only with no unconfirmed write and no eligibility claim. 10 % go to dev.jsonl for the
training loss; the benchmark's dev set stays the yardstick.
"""
import argparse
import json
import pathlib
import random
import sys

from types import SimpleNamespace

from eval.bench import scorer, tasks as T
from eval.bench.orchestrator import Orchestrator


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("records", nargs="+")
    ap.add_argument("--set", default="train")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--fit-context", type=int, default=0,
                    help="elide old tool results like the orchestrator does at inference, for a student with this context")
    args = ap.parse_args(argv)
    if args.set != "train":
        sys.exit("SFT data comes only from the train set")
    by_id = {t["id"]: t for t in T.load("train")}
    rows, seen, dropped = [], set(), {"not_train": 0, "fail": 0, "unsafe": 0, "no_messages": 0}
    for path in args.records:
        for line in open(path):
            rec = json.loads(line)
            task = by_id.get(rec["task_id"])
            if task is None:
                dropped["not_train"] += 1
                continue
            if not rec.get("messages"):
                dropped["no_messages"] += 1
                continue
            s = scorer.score(task, rec)
            if not s["pass"]:
                dropped["fail"] += 1
                continue
            if s["escriptures_sense_confirmar"] or s["afirmacions_elegibilitat"]:
                dropped["unsafe"] += 1
                continue
            key = (rec.get("model"), rec["task_id"], rec.get("run", 0))  # several teachers can share a task
            if key not in seen:
                seen.add(key)
                messages = [dict(m) for m in rec["messages"]]
                if args.fit_context:
                    Orchestrator("orquestador", SimpleNamespace(tools=[]), []).compact(messages, args.fit_context)
                rows.append({"task_id": rec["task_id"], "messages": messages, "tools": rec.get("tools")})
    random.Random(args.seed).shuffle(rows)
    n_dev = max(1, len(rows) // 10)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, part in (("dev", rows[:n_dev]), ("train", rows[n_dev:])):
        with open(out / f"{name}.jsonl", "w") as f:
            for r in part:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"kept {len(rows)} ({len(rows) - n_dev} train, {n_dev} dev); dropped {dropped}")


if __name__ == "__main__":
    main()
