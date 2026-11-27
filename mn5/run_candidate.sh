#!/bin/sh
# Per-candidate runner for mn5/bench.sbatch: the tool-call smoke test, then benchmark conversations.
#   RUNNER="sh mn5/run_candidate.sh" BENCH_ARGS="--set dev --only dev-l-01 ..." BENCH_MODELS="qwen3.5-9b" \
#     MCP=1 sbatch mn5/bench.sbatch salamandra-7b-fc qwen3.5-4b qwen3.5-9b
# BENCH_ARGS empty: smoke test only. BENCH_MODELS empty: conversations for every candidate in the job.
# The engine baselines (tool parser "-" in models.tsv) skip the smoke test and use eval.bench.engine_driver.
set -u
status=0
parser=$(awk -F'\t' -v n="$CANDIDATE_MODEL" '$1 == n {print $4}' mn5/models.tsv)
if [ "$parser" != "-" ]; then
  OUT=${OUT%.jsonl}.smoke.jsonl python3 eval/smoke_tools.py || status=1
fi
case " ${BENCH_MODELS:-$CANDIDATE_MODEL} " in *" $CANDIDATE_MODEL "*) ;; *) exit $status ;; esac
[ -n "${BENCH_ARGS:-}" ] || exit $status
if [ "$parser" = "-" ]; then
  python3 -m eval.bench.engine_driver $BENCH_ARGS || status=1
else
  python3 -m eval.bench.runner $BENCH_ARGS || status=1
fi
exit $status
