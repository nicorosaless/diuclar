"""Statistics over scored records: pass^k, paired bootstrap and exact McNemar.

Usage: python -m eval.bench.stats scores.jsonl [--baseline salamandra-7b-fc]
  scores.jsonl is the output of eval.bench.scorer (one line per task × model × run).
"""
import argparse
import collections
import json
import math
import random
import sys


def by_model(rows):
    """{model: {task_id: [pass of each run]}}"""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        mode = r.get("mode", "prompt")
        key = r["model"] if mode in ("prompt", "engine", "frontier") else f"{r['model']}+{mode}"
        if r.get("canal"):  # layer C: the same model heard through a phone line is another row
            key += f"@{r['canal']}"
        out[key][r["task_id"]].append(bool(r["pass"]))
    return out


def pass_hat_k(runs, k):
    """pass^k per task (all of the first k runs pass); tasks with fewer than k runs are skipped."""
    return {t: all(v[:k]) for t, v in runs.items() if len(v) >= k}


def paired_bootstrap(a, b, iters=10000, seed=0):
    """a, b: {task: bool} on the same tasks. Returns (diff in points, 95% CI low, high) for a − b."""
    tasks = sorted(set(a) & set(b))
    if not tasks:
        return None
    d = [int(a[t]) - int(b[t]) for t in tasks]
    rng, n = random.Random(seed), len(d)
    boots = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return (100 * sum(d) / n, 100 * boots[int(0.025 * iters)], 100 * boots[int(0.975 * iters) - 1])


def mcnemar_exact(a, b):
    """Two-sided exact McNemar p-value on discordant pairs."""
    tasks = set(a) & set(b)
    n01 = sum(1 for t in tasks if a[t] and not b[t])
    n10 = sum(1 for t in tasks if b[t] and not a[t])
    n = n01 + n10
    if n == 0:
        return 1.0
    k = min(n01, n10)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def summary(rows, baseline=None, k=1):
    models = by_model(rows)
    table = []
    for m, runs in sorted(models.items()):
        ph = pass_hat_k(runs, k)
        row = {"model": m, "tasks": len(ph), f"pass^{k}": round(100 * sum(ph.values()) / max(1, len(ph)), 1)}
        if baseline and baseline in models and m != baseline:
            base = pass_hat_k(models[baseline], k)
            bs = paired_bootstrap(ph, base)
            if bs:
                row["vs_" + baseline] = {"diff": round(bs[0], 1), "ci95": [round(bs[1], 1), round(bs[2], 1)],
                                         "p_mcnemar": round(mcnemar_exact(ph, base), 4)}
        table.append(row)
    return table


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("scores")
    ap.add_argument("--baseline")
    ap.add_argument("-k", type=int, default=1)
    args = ap.parse_args(argv)
    rows = [json.loads(l) for l in open(args.scores) if l.strip()]
    for row in summary(rows, args.baseline, args.k):
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
