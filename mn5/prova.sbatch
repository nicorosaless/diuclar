#!/bin/bash
#SBATCH --job-name=gencat-prova
#SBATCH --account=<compte>
#SBATCH --qos=acc_debug
#SBATCH --nodes=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=20
#SBATCH --time=01:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/prova-%j.out
# Test calls from the box: the agent's model (vLLM), Whisper (eval/voz/asr_server.py) and OmniVoice
# (eval/voz/tts_server.py) on one GPU, held until $WORK/prova-<job>.stop exists or the time runs out. The pipeline
# and the MCP run on the box, with Matxa on its CPU as the backup voice.
#
# Usage: sbatch [--time=00:30:00] mn5/prova.sbatch [model]      (default salamandra-7b-fc-lora2, from models.tsv)
# Environment: TTS (omnivoice; none: no TTS server, the box's Matxa speaks), OMNI_STEPS (32), OMNI_VOICE (F),
#   ASR_BACKEND (faster-whisper with beam 1 when mn5/pylib_fw.sh and its model are in place; else transformers),
#   FW_MODEL or ASR_MODEL (the faster-whisper or the transformers weights).
# The log prints:  PROVA node=<node> llm=<port> asr=<port> tts=<port>   and mn5/prova_tunnel.sh forwards them.
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
name=${1:-salamandra-7b-fc-lora2}
LOGS=$WORK/logs; mkdir -p $LOGS
free_port() { python3 -c 'import socket; s=socket.socket(); s.bind(("", 0)); print(s.getsockname()[1])'; }
LLM_PORT=$(free_port); ASR_PORT=$(free_port); TTS_PORT=$(free_port)
M=/gpfs/projects/$MN5_ACCOUNT/$USER/models
FW=$WORK/pylib-fw; FW_MODEL=${FW_MODEL:-$M/faster-whisper-large-v3-ca-punctuated-3370h}
if [ -z "${ASR_BACKEND:-}" ]; then
  [ -d $FW/faster_whisper ] && [ -f $FW_MODEL/model.bin ] && ASR_BACKEND=faster-whisper || ASR_BACKEND=transformers
elif [ "$ASR_BACKEND" = faster-whisper ]; then
  [ -d $FW/faster_whisper ] || { echo "FAIL $FW missing: run mn5/pylib_fw.sh from the box"; exit 1; }
  [ -f $FW_MODEL/model.bin ] || { echo "FAIL faster-whisper model missing at $FW_MODEL"; exit 1; }
fi
TTS=${TTS:-omnivoice}
OV=$WORK/pylib-omnivoice; OMNI_MODEL=${OMNI_MODEL:-$M/OmniVoice}
if [ "$TTS" = omnivoice ]; then
  [ -d $OV/omnivoice ] || { echo "FAIL $OV missing: run mn5/pylib_omnivoice.sh from the box (or TTS=none)"; exit 1; }
  [ -f $OMNI_MODEL/model.safetensors ] && [ -f $OMNI_MODEL/audio_tokenizer/model.safetensors ] \
    || { echo "FAIL OmniVoice weights missing at $OMNI_MODEL"; exit 1; }
fi
pids=(); trap 'kill ${pids[@]} 2>/dev/null' EXIT

line=$(awk -F'\t' -v n="$name" '$1 == n' mn5/models.tsv)
[ -n "$line" ] || { echo "FAIL $name not in mn5/models.tsv"; exit 1; }
IFS=$'\t' read -r _ path gpus parser maxlen extra <<< "$line"
case $path in /*) ;; *) path=$WORK/$path ;; esac
# 64 GB H100: the 7B model at 0.70 leaves ~19 GB for Whisper (~4 GB) and OmniVoice (~4 GB); job 49473718 ran out of
# memory at 0.85 + Whisper. vLLM sizes its KV cache from its own share, so the side servers can load at the same time.
CUDA_VISIBLE_DEVICES=0 run vllm serve $path --served-model-name $name --port $LLM_PORT --max-model-len $maxlen \
  --gpu-memory-utilization 0.70 --enable-prefix-caching --enable-auto-tool-choice --tool-call-parser $parser $extra \
  > $LOGS/prova-$SLURM_JOB_ID-llm.log 2>&1 &
pids+=($!)
if [ "$ASR_BACKEND" = faster-whisper ]; then  # beam 1 (layer B, docs/carga.md), 4 transcriptions at once
  # CTranslate2 needs CUDA 12's cuBLAS and cuDNN next to the container's CUDA 13: set inside the container
  CUDA_VISIBLE_DEVICES=0 PYTHONPATH=$WORK/repo:$WORK/pylib-bench:$FW run sh -c \
    "LD_LIBRARY_PATH=$FW/nvidia/cublas/lib:$FW/nvidia/cudnn/lib:\$LD_LIBRARY_PATH exec python3 -m eval.voz.asr_server \
     --model $FW_MODEL --backend faster-whisper --beam 1 --workers 4 --port $ASR_PORT" \
    > $LOGS/prova-$SLURM_JOB_ID-asr.log 2>&1 &
else  # transformers decodes greedily (the model's generation config): beam 1 as well
  CUDA_VISIBLE_DEVICES=0 PYTHONPATH=$WORK/repo:$WORK/pylib-bench run python3 -m eval.voz.asr_server \
    --model ${ASR_MODEL:-$M/whisper-large-v3-ca-punctuated-3370h-fp16} --port $ASR_PORT \
    > $LOGS/prova-$SLURM_JOB_ID-asr.log 2>&1 &
fi
pids+=($!); ASR_PID=$!
if [ "$TTS" = omnivoice ]; then  # loads, clones the voice once, caches the fixed lines, then answers /health
  CUDA_VISIBLE_DEVICES=0 PYTHONPATH=$WORK/repo:$OV:$WORK/pylib-bench run python3 -m eval.voz.tts_server \
    --backend omnivoice --model $OMNI_MODEL --steps ${OMNI_STEPS:-32} --voice ${OMNI_VOICE:-F} --port $TTS_PORT \
    > $LOGS/prova-$SLURM_JOB_ID-tts.log 2>&1 &
  pids+=($!); TTS_PID=$!
fi
side_up() {  # side_up <port> <pid>: until /health answers (5 min), or fail at once if the server died
  for i in $(seq 1 60); do
    curl -sf localhost:$1/health >/dev/null && return 0
    kill -0 $2 2>/dev/null || return 1
    sleep 5
  done
  return 1
}
wait_server $LLM_PORT ${pids[0]} || { echo "FAIL vLLM did not start"; tail -20 $LOGS/prova-$SLURM_JOB_ID-llm.log; exit 1; }
side_up $ASR_PORT $ASR_PID || { echo "FAIL ASR ($ASR_BACKEND) did not start"; tail -20 $LOGS/prova-$SLURM_JOB_ID-asr.log; exit 1; }
if [ "$TTS" = omnivoice ]; then
  side_up $TTS_PORT $TTS_PID || { echo "FAIL TTS did not start"; tail -20 $LOGS/prova-$SLURM_JOB_ID-tts.log; exit 1; }
  curl -sf localhost:$TTS_PORT/health; echo
fi
echo "$(date +%T) PROVA node=$(hostname) llm=$LLM_PORT asr=$ASR_PORT tts=$([ "$TTS" = omnivoice ] && echo $TTS_PORT || echo none) model=$name asr_backend=$ASR_BACKEND"
while [ ! -f $WORK/prova-$SLURM_JOB_ID.stop ]; do
  for p in ${pids[@]}; do kill -0 $p 2>/dev/null || { echo "$(date +%T) FAIL a server died"; exit 1; }; done
  sleep 20
done
echo "$(date +%T) PROVA over"
