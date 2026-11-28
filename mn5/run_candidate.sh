#!/bin/sh
# Per-candidate runner for mn5/bench.sbatch: the tool-call smoke test, then benchmark conversations.
#   RUNNER="sh mn5/run_candidate.sh" BENCH_ARGS="--set dev --only dev-l-01 ..." BENCH_MODELS="qwen3.5-9b" \
#     MCP=1 sbatch mn5/bench.sbatch salamandra-7b-fc qwen3.5-4b qwen3.5-9b
# BENCH_ARGS empty: smoke test only. BENCH_MODELS empty: conversations for every candidate in the job.
# BENCH_MODES: runner modes to run in turn (default prompt); BENCH_ARGS must not contain --mode then.
# BENCH_PROMPTS: agent system prompts to run in turn (default v1, eval/bench/prompts.py); v1 keeps the file names
#   of every earlier job, another prompt adds its name (salamandra-7b-fc-lora2.verificador.v2.jsonl).
# VOZ_ASR (+ VOZ_MATXA, VOZ_LANGS): layer C, the agent hears the citizen through Matxa, a phone line and Whisper.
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
  # BENCH_MODES="prompt orquestador": several ablation modes on the same loaded model (loading is the cost)
  base=${OUT%.jsonl}
  for agent_prompt in ${BENCH_PROMPTS:-v1}; do
    export AGENT_PROMPT=$agent_prompt
    for mode in ${BENCH_MODES:-prompt}; do
      out=$base.jsonl; [ "$mode" = prompt ] || out=$base.$mode.jsonl
      [ "$agent_prompt" = v1 ] || out=${out%.jsonl}.$agent_prompt.jsonl
      if [ -n "${VOZ_ASR:-}" ]; then
        # layer C: VOZ_LANGS="ca auto" runs the citizen through the phone line once per ASR language setting
        # VOZ_TECLATS="0 1": also with the keypad for the DNI/NIE, postal code and IBAN (gencat.voz.teclat)
        for lang in ${VOZ_LANGS:-ca}; do
          for kp in ${VOZ_TECLATS:-0}; do
            sfx=voz-$lang; [ "$kp" = 1 ] && sfx=$sfx-teclat
            OUT=${out%.jsonl}.$sfx.jsonl VOZ_LANG=$lang VOZ_TECLAT=$kp python3 -m eval.bench.runner $BENCH_ARGS --mode $mode || status=1
          done
        done
      else
        OUT=$out python3 -m eval.bench.runner $BENCH_ARGS --mode $mode || status=1
      fi
    done
  done
fi
exit $status
