#!/bin/bash
#SBATCH --job-name=gencat-serve
#SBATCH --account=<compte>
#SBATCH --qos=acc_training
#SBATCH --nodes=1
#SBATCH --gres=gpu:4
#SBATCH --cpus-per-task=80
#SBATCH --time=02:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/serve-%j.out
# Serve up to 4 models (one per H100) with an OpenAI API, for evaluation from the laptop through an SSH tunnel.
# Usage: sbatch mn5/serve.sbatch name=path [name=path ...]   (path relative to $WORK)
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
gpu=0; port=8001
for spec in "$@"; do
  name=${spec%%=*}; path=$WORK/${spec#*=}
  CUDA_VISIBLE_DEVICES=$gpu run vllm serve $path --served-model-name $name --port $port --host 0.0.0.0 \
    --max-model-len 4096 --gpu-memory-utilization 0.85 --enable-prefix-caching \
    > $WORK/logs/serve-$SLURM_JOB_ID-$name.log 2>&1 &
  echo "$name → $(hostname):$port"
  gpu=$((gpu+1)); port=$((port+1))
done
wait
