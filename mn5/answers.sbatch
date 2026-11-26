#!/bin/bash
#SBATCH --job-name=gencat-answers
#SBATCH --account=<compte>
#SBATCH --qos=acc_training
#SBATCH --nodes=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=20
#SBATCH --time=01:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/answers-%j.out
# Stage 2: Salamandra 7B (one H100 is plenty for ~11k short answers) writes the grounded answers → data/build/synth_answers.jsonl
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
run vllm serve $WORK/models/${ANSWER_MODEL:-salamandra-7b-instruct-2606} --served-model-name salamandra \
  --data-parallel-size ${SLURM_GPUS_ON_NODE:-1} --max-model-len 4096 --port 8000 > $WORK/logs/answers-vllm-$SLURM_JOB_ID.log 2>&1 &
wait_server 8000 $! || { echo "vLLM failed"; tail -50 $WORK/logs/answers-vllm-$SLURM_JOB_ID.log; exit 1; }
run python3 -m gencat.synth --answers --url http://localhost:8000/v1 --model salamandra --workers 256
