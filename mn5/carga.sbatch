#!/bin/bash
#SBATCH --job-name=gencat-carga
#SBATCH --account=<compte>
#SBATCH --qos=acc_debug
#SBATCH --nodes=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=20
#SBATCH --time=01:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/carga-%j.out
# Load study on one H100 (docs/carga.md): Whisper, Matxa and the agent's model (vLLM) on the same GPU, and N synthetic
# calls replaying the layer C traces (eval/carga/servir.py and gen.py). Ends when the ladders end; no idle GPU.
#
# Before: mn5/sync.sh push, and the inputs built on the box (eval/carga/clips.py, perfil --export):
#   rsync eval/results/carga/inputs/{profiles.jsonl.gz,clips.npz} marenostrum-transfer:/gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/carga-inputs/
# Usage: sbatch mn5/carga.sbatch                                   ladders: base, then fp8 and ngram from base's half
#        CONFIGS=base LADDER=<capacity> SOAK=600 TTS_MODES=none sbatch --time=00:20:00 mn5/carga.sbatch   10-min soak
#        CONFIGS=base TTS_MODES=omnivoice,none SOAK=600 SOAK_CONFIG=base-omnivoice sbatch mn5/carga.sbatch
#                                                                  with OmniVoice on the same GPU (docs/carga.md)
# Environment: CONFIGS (base,fp8,ngram), LADDER (1,2,4,8,16,24,32,48,64), WINDOW (90 s per step), SOAK (0: none),
#   GPU_UTIL (0.80 of the 64 GB for vLLM; Whisper and Matxa's sessions use the rest; 0.75 with OmniVoice, which
#   takes ~4 GB more), MODEL (from models.tsv), TTS_MODES (matxa,none; or omnivoice and/or none),
#   OMNI_STEPS (32), OMNI_VOICE (M), OMNI_BATCH (8).
#   ASR_BACKEND (faster-whisper, as gencat/voz/pipeline.py; or transformers, what layer C ran here).
# faster-whisper needs mn5/pylib_fw.sh run once from the box, and its model in gpfs_projects (see that script).
# Matxa runs on the CPU (on CUDA it is slower: docs/carga.md). OmniVoice runs on the GPU (eval/voz/tts_server.py)
# with its wheels in $WORK/pylib-omnivoice (mn5/pylib_omnivoice.sh) and its weights in gpfs_projects
# (mn5/upload_models.sh). Results: $WORK/results/carga-<job>/.
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
name=${MODEL:-salamandra-7b-fc-lora2}
line=$(awk -F'\t' -v n="$name" '$1 == n' mn5/models.tsv)
[ -n "$line" ] || { echo "FAIL $name not in mn5/models.tsv"; exit 1; }
IFS=$'\t' read -r _ path _ _ _ _ <<< "$line"
case $path in /*) ;; *) path=$WORK/$path ;; esac
IN=${CARGA_IN:-$WORK/carga-inputs}
OUT=$WORK/results/carga-$SLURM_JOB_ID
for f in $IN/profiles.jsonl.gz $IN/clips.npz; do [ -f $f ] || { echo "FAIL missing $f"; exit 1; }; done
SOAK=${SOAK:-0}
ASR_BACKEND=${ASR_BACKEND:-faster-whisper}
if [ "$ASR_BACKEND" = faster-whisper ]; then
  ASR_MODEL=${ASR_MODEL:-/gpfs/projects/$MN5_ACCOUNT/$USER/models/faster-whisper-large-v3-ca-punctuated-3370h}
  FW=$WORK/pylib-fw
  [ -d $FW/faster_whisper ] || { echo "FAIL $FW missing: run mn5/pylib_fw.sh from the box"; exit 1; }
  ASR_ARGS="--asr-backend faster-whisper --asr-beam ${ASR_BEAM:-1} --asr-workers ${ASR_WORKERS:-4} --asr-ld-library-path $FW/nvidia/cublas/lib:$FW/nvidia/cudnn/lib"
else
  ASR_MODEL=${ASR_MODEL:-/gpfs/projects/$MN5_ACCOUNT/$USER/models/whisper-large-v3-ca-punctuated-3370h-fp16}
  FW=; ASR_ARGS="--asr-backend transformers"
fi
[ -e $ASR_MODEL ] || { echo "FAIL ASR model missing at $ASR_MODEL"; exit 1; }
TTS_MODES=${TTS_MODES:-matxa,none}
OMNI_ARGS=
case ",$TTS_MODES," in *,omnivoice,*)
  OMNI_MODEL=${OMNI_MODEL:-/gpfs/projects/$MN5_ACCOUNT/$USER/models/OmniVoice}
  OV=$WORK/pylib-omnivoice
  [ -d $OV/omnivoice ] || { echo "FAIL $OV missing: run mn5/pylib_omnivoice.sh from the box"; exit 1; }
  [ -f $OMNI_MODEL/model.safetensors ] && [ -f $OMNI_MODEL/audio_tokenizer/model.safetensors ] \
    || { echo "FAIL OmniVoice weights missing at $OMNI_MODEL"; exit 1; }
  GPU_UTIL=${GPU_UTIL:-0.75}
  OMNI_ARGS="--omni-model $OMNI_MODEL --omni-steps ${OMNI_STEPS:-32} --omni-voice ${OMNI_VOICE:-M} --omni-batch ${OMNI_BATCH:-8} --omni-pythonpath $WORK/repo:$OV:$WORK/pylib-bench" ;;
esac
echo "$(date +%T) CARGA node=$(hostname) model=$name configs=${CONFIGS:-base,fp8,ngram} tts=$TTS_MODES out=$OUT"
# the driver and the generator need pylib-bench (mcp 1.x for gencat.voz.agent); vllm serve must not see it
PYTHONPATH=$WORK/repo:$WORK/pylib-bench${FW:+:$FW} run python3 -m eval.carga.servir --gpu h100 --model $path \
  --asr-model $ASR_MODEL $ASR_ARGS \
  --tts-model /gpfs/projects/$MN5_ACCOUNT/$USER/models/matxa-tts-v2/matxa_v2_multiaccent_graphemes_20_steps_wavenext.onnx \
  --tts-sessions 4 --tts-threads 3 --configs ${CONFIGS:-base,fp8,ngram} --skip-low \
  --ladder ${LADDER:-1,2,4,8,16,24,32,48,64} --window ${WINDOW:-90} --soak $SOAK --soak-config ${SOAK_CONFIG:-base-sintts} \
  --tts-modes $TTS_MODES $OMNI_ARGS --gpu-util ${GPU_UTIL:-0.80} --vllm-pythonpath $WORK/repo:$WORK/pylib \
  --profiles $IN/profiles.jsonl.gz --clips $IN/clips.npz --out $OUT --note "MN5 job $SLURM_JOB_ID"
status=$?
cat $OUT/status.json
exit $status
