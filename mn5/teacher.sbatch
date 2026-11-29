#!/bin/bash
#SBATCH --job-name=gencat-teacher
#SBATCH --account=<compte>
#SBATCH --qos=acc_training
#SBATCH --nodes=1
#SBATCH --gres=gpu:4
#SBATCH --cpus-per-task=80
#SBATCH --time=02:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/teacher-%j.out
# Serve Nemotron-Super-49B (already on MN5) with vLLM and generate synthetic conversations (gencat.synth, the old
# single-turn SFT). The benchmark LoRAs (v1–v3) take their teacher trajectories from mn5/bench.sbatch with
# RUNNER="sh mn5/run_candidate.sh" on the train sets instead: docs/benchmark.md «LoRA v3».
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
run vllm serve $TEACHER --served-model-name teacher --tensor-parallel-size 4 --trust-remote-code \
  --max-model-len 8192 --gpu-memory-utilization 0.90 --port 8000 > $WORK/logs/teacher-vllm-$SLURM_JOB_ID.log 2>&1 &
wait_server 8000 $! || { echo "vLLM failed"; tail -50 $WORK/logs/teacher-vllm-$SLURM_JOB_ID.log; exit 1; }
run python3 -m gencat.synth --url http://localhost:8000/v1 --model teacher --workers 96 ${SYNTH_ARGS:-}
