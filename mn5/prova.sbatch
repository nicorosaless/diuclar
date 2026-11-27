#!/bin/bash
#SBATCH --job-name=gencat-prova
#SBATCH --account=<compte>
#SBATCH --qos=acc_debug
#SBATCH --nodes=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=20
#SBATCH --time=01:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/prova-%j.out
# Test calls from the box: the agent's model (vLLM) and Whisper (eval/voz/asr_server.py) on one GPU, held until
# $WORK/prova-<job>.stop exists or the time runs out. The pipeline, the MCP and Matxa run on the box.
#
# Usage: sbatch [--time=00:30:00] mn5/prova.sbatch [model]      (default salamandra-7b-fc-lora2, from models.tsv)
# The log prints:  PROVA node=<node> llm=<port> asr=<port>    and mn5/prova_tunnel.sh forwards both to the box.
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
name=${1:-salamandra-7b-fc-lora2}
LOGS=$WORK/logs; mkdir -p $LOGS
free_port() { python3 -c 'import socket; s=socket.socket(); s.bind(("", 0)); print(s.getsockname()[1])'; }
LLM_PORT=$(free_port); ASR_PORT=$(free_port)
ASR_MODEL=${ASR_MODEL:-/gpfs/projects/$MN5_ACCOUNT/$USER/models/whisper-large-v3-ca-punctuated-3370h-fp16}
pids=(); trap 'kill ${pids[@]} 2>/dev/null' EXIT

line=$(awk -F'\t' -v n="$name" '$1 == n' mn5/models.tsv)
[ -n "$line" ] || { echo "FAIL $name not in mn5/models.tsv"; exit 1; }
IFS=$'\t' read -r _ path gpus parser maxlen extra <<< "$line"
case $path in /*) ;; *) path=$WORK/$path ;; esac
# 64 GB H100: the 7B model at 0.70 leaves ~19 GB for Whisper (job 49473718 ran out of memory at 0.85 + Whisper)
CUDA_VISIBLE_DEVICES=0 run vllm serve $path --served-model-name $name --port $LLM_PORT --max-model-len $maxlen \
  --gpu-memory-utilization 0.70 --enable-prefix-caching --enable-auto-tool-choice --tool-call-parser $parser $extra \
  > $LOGS/prova-$SLURM_JOB_ID-llm.log 2>&1 &
pids+=($!)
CUDA_VISIBLE_DEVICES=0 PYTHONPATH=$WORK/repo:$WORK/pylib-bench run python3 -m eval.voz.asr_server \
  --model $ASR_MODEL --port $ASR_PORT > $LOGS/prova-$SLURM_JOB_ID-asr.log 2>&1 &
pids+=($!)
wait_server $LLM_PORT ${pids[0]} || { echo "FAIL vLLM did not start"; tail -20 $LOGS/prova-$SLURM_JOB_ID-llm.log; exit 1; }
for i in $(seq 1 60); do curl -sf localhost:$ASR_PORT/health >/dev/null && break; sleep 5; done
curl -sf localhost:$ASR_PORT/health >/dev/null || { echo "FAIL ASR did not start"; tail -20 $LOGS/prova-$SLURM_JOB_ID-asr.log; exit 1; }
echo "$(date +%T) PROVA node=$(hostname) llm=$LLM_PORT asr=$ASR_PORT model=$name"
while [ ! -f $WORK/prova-$SLURM_JOB_ID.stop ]; do
  for p in ${pids[@]}; do kill -0 $p 2>/dev/null || { echo "$(date +%T) FAIL a server died"; exit 1; }; done
  sleep 20
done
echo "$(date +%T) PROVA over"
