#!/bin/bash
#SBATCH --job-name=gencat-bench
#SBATCH --account=<compte>
#SBATCH --qos=acc_debug
#SBATCH --nodes=1
#SBATCH --gres=gpu:2
#SBATCH --cpus-per-task=40
#SBATCH --time=01:30:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/bench-%j.out
# Benchmark job: the simulated citizen on GPU 0 and the candidates one after another on the remaining GPUs.
# The job ends when the last runner ends, so no GPU sits idle until the time limit (budget: docs/benchmark.md).
#
# Usage: sbatch [--gres=gpu:3 --cpus-per-task=60] mn5/bench.sbatch model [model ...]
#   Ask 20 CPUs per GPU (MN5 sets memory from the CPUs and rejects --mem): 80 CPUs for 2 GPUs made Slurm hand
#   over the whole 4-GPU node and bill all 4 (pilot job 49450230).
#   models are names from mn5/models.tsv; ask for 3 GPUs when a 2-GPU model (alia-40b-fc) is in the list.
# Environment:
#   RUNNER  command run once per candidate (default: the tool-call smoke test). It gets
#           CANDIDATE_URL, CANDIDATE_MODEL, SIM_URL, SIM_MODEL and OUT (a JSONL path) in its environment.
#   SIM=0   do not start the simulator (for jobs that do not need it).
#   CAND_GPU_UTIL  vLLM memory share for the candidate (default 0.90); layer C uses 0.70 to fit Whisper beside it.
#           These H100s have 64 GB: GPU 0 (simulator at 0.85 + bge-m3) has no room for Whisper (job 49473718).
#   MCP=1   also start gencat.telefon_mcp on a free port (CPU process, embeddings on GPU 0) and export MCP_URL.
#           The MCP and the runner use $WORK/pylib-bench (mn5/pylib_bench.sh); vLLM keeps the container's packages.
#   Full dev pass: MCP=1 RUNNER="python3 -m eval.bench.runner --set dev" sbatch mn5/bench.sbatch qwen3.5-9b ...
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
RUNNER=${RUNNER:-python3 eval/smoke_tools.py}
export GENCAT_EMBED_PATH=$WORK/models/bge-m3  # the MCP and the engine baselines load bge-m3 from here (offline)
export GENCAT_OFFLINE=1  # no internet on compute nodes: the engine baselines skip their web lookup
LOGS=$WORK/logs; RESULTS=$WORK/results/$SLURM_JOB_ID; mkdir -p $LOGS $RESULTS
ngpu=$(echo "${CUDA_VISIBLE_DEVICES:-0}" | tr , '\n' | wc -l)
free_port() { python3 -c 'import socket; s=socket.socket(); s.bind(("", 0)); print(s.getsockname()[1])'; }
SIM_PORT=$(free_port); CAND_PORT=$(free_port); MCP_PORT=$(free_port)  # shared nodes: never assume a port is free
first=0; pids=()
trap 'kill ${pids[@]} 2>/dev/null' EXIT
# stop_server <pid> <name>: stop a candidate and make sure its GPUs are free before the next one loads.
stop_server() {
  kill $1 2>/dev/null
  for i in $(seq 1 30); do kill -0 $1 2>/dev/null || break; sleep 2; done
  pkill -u $USER -f -- "--served-model-name $2 " 2>/dev/null; wait $1 2>/dev/null
  for i in $(seq 1 30); do [ -z "$(nvidia-smi --query-compute-apps=pid --format=csv,noheader -i ${devs})" ] && return; sleep 2; done
  echo "WARN GPU $devs still busy after stopping $2"
}

# Simulated citizen: NVIDIA's official FP8 checkpoint of the same Nemotron-Super-49B v1 that is installed in
# /apps (bf16, 93 GB, would not fit one H100; vLLM's online --quantization fp8 loads bf16 first).
SIM_PATH=${SIM_PATH:-/gpfs/projects/$MN5_ACCOUNT/$USER/models/Llama-3_3-Nemotron-Super-49B-v1-FP8}
if [ "${SIM:-1}" = 1 ]; then
  [ -f $SIM_PATH/config.json ] || { echo "FAIL simulator weights missing at $SIM_PATH"; exit 1; }
  # The FP8 repo's auto_map points at the bf16 repo's code ("nvidia/...-v1--configuration_decilm"), which offline
  # transformers cannot fetch: use the DeciLM code that ships with the installed bf16 copy instead (idempotent).
  cp -n $TEACHER/*.py $SIM_PATH/ 2>/dev/null
  run python3 -c 'import json, sys; p = sys.argv[1] + "/config.json"; c = json.load(open(p)); m = c.get("auto_map", {}); f = {k: v.split("--")[-1] for k, v in m.items()}; f != m and json.dump({**c, "auto_map": f}, open(p, "w"), indent=2)' $SIM_PATH
  CUDA_VISIBLE_DEVICES=0 run vllm serve $SIM_PATH --served-model-name sim --trust-remote-code \
    --max-model-len 16384 --gpu-memory-utilization 0.85 --enable-prefix-caching --port $SIM_PORT \
    > $LOGS/bench-$SLURM_JOB_ID-sim.log 2>&1 &
  sim_pid=$!; pids+=($sim_pid); first=1
  export SIM_URL=http://localhost:$SIM_PORT/v1 SIM_MODEL=sim
fi

if [ "${MCP:-0}" = 1 ]; then
  CUDA_VISIBLE_DEVICES=0 GENCAT_EMBED_DEVICE=cuda GENCAT_EMBED_PATH=$WORK/models/bge-m3 PYTHONPATH=$WORK/repo:$WORK/pylib-bench \
    run python3 -m gencat.telefon_mcp --port $MCP_PORT > $LOGS/bench-$SLURM_JOB_ID-mcp.log 2>&1 &
  mcp_pid=$!; pids+=($mcp_pid)
  wait_server $MCP_PORT $mcp_pid || { echo "FAIL telefon_mcp did not start"; tail -30 $LOGS/bench-$SLURM_JOB_ID-mcp.log; exit 1; }
  export MCP_URL=http://localhost:$MCP_PORT
fi

# HOLD_MIN=N: keep only the simulator up for N minutes (or until $WORK/hold-<job>.stop exists), for the frontier
# models, which run as T3 subagents on the laptop side and reach the simulator through an SSH tunnel:
#   ssh -N -L 127.0.0.1:18000:<node>:<port> marenostrum     (node and port are printed below)
if [ -n "${HOLD_MIN:-}" ]; then
  wait_server $SIM_PORT $sim_pid || { echo "FAIL simulator did not start"; tail -30 $LOGS/bench-$SLURM_JOB_ID-sim.log; exit 1; }
  echo "$(date +%T) HOLD node=$(hostname) port=$SIM_PORT simulator up for at most $HOLD_MIN min"
  end=$(( $(date +%s) + 60 * HOLD_MIN ))
  while [ "$(date +%s)" -lt "$end" ] && [ ! -f $WORK/hold-$SLURM_JOB_ID.stop ]; do
    kill -0 $sim_pid 2>/dev/null || { echo "$(date +%T) FAIL simulator died during HOLD"; exit 1; }
    sleep 20
  done
  echo "$(date +%T) HOLD over"
  exit 0
fi

status=0
for name in "$@"; do
  line=$(awk -F'\t' -v n="$name" '$1 == n' mn5/models.tsv)
  [ -n "$line" ] || { echo "SKIP $name: not in mn5/models.tsv"; status=1; continue; }
  IFS=$'\t' read -r _ path gpus parser maxlen extra <<< "$line"
  if [ $((first + gpus)) -gt "$ngpu" ]; then echo "SKIP $name: needs $gpus GPUs, job has $((ngpu - first)) free"; status=1; continue; fi
  devs=$(seq -s, $first $((first + gpus - 1)))
  echo "$(date +%T) START $name on GPU $devs"
  case $path in /*) ;; *) path=$WORK/$path ;; esac
  CUDA_VISIBLE_DEVICES=$devs run vllm serve $path --served-model-name $name --port $CAND_PORT \
    --tensor-parallel-size $gpus --max-model-len $maxlen --gpu-memory-utilization ${CAND_GPU_UTIL:-0.90} --enable-prefix-caching \
    $( [ "$parser" = - ] || echo --enable-auto-tool-choice --tool-call-parser $parser ) $extra \
    > $LOGS/bench-$SLURM_JOB_ID-$name.log 2>&1 &
  pid=$!; pids+=($pid)
  if ! wait_server $CAND_PORT $pid; then
    echo "$(date +%T) FAIL $name: vLLM did not start"; tail -30 $LOGS/bench-$SLURM_JOB_ID-$name.log; status=1
    stop_server $pid $name; continue
  fi
  if [ -n "${sim_pid:-}" ] && ! wait_server $SIM_PORT $sim_pid; then
    echo "$(date +%T) FAIL simulator did not start"; tail -30 $LOGS/bench-$SLURM_JOB_ID-sim.log; exit 1
  fi
  CANDIDATE_URL=http://localhost:$CAND_PORT/v1 CANDIDATE_MODEL=$name OUT=$RESULTS/$name.jsonl MAX_MODEL_LEN=$maxlen \
    PYTHONPATH=$WORK/repo:$WORK/pylib-bench run $RUNNER || status=1
  echo "$(date +%T) END $name"
  stop_server $pid $name
done
echo "results in $RESULTS"
exit $status
