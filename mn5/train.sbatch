#!/bin/bash
#SBATCH --job-name=gencat-train
#SBATCH --account=<compte>
#SBATCH --qos=acc_training
#SBATCH --nodes=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=20
#SBATCH --time=08:00:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/train-%x-%j.out
# LoRA SFT. Usage: sbatch --job-name=ft-7b mn5/train.sbatch salamandra-7b-instruct-2606 [extra train args]
#   Multi-turn tool calls (benchmark teacher trajectories):
#   OUT_ROOT=/gpfs/projects/$MN5_ACCOUNT/$USER/out sbatch --job-name=fc-lora --time=01:30:00 mn5/train.sbatch \
#     salamandra-7b-fc-2607 --format conv --data data/build/sft-conv --max-len 8192 --max-minutes 70
# OUT_ROOT: where out/<job name>/{adapter,merged} goes (scratch's group quota is nearly full; a merged 7B is 15 GB).
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
MODEL=$1; shift
case $MODEL in /*) ;; *) MODEL=$WORK/models/$MODEL ;; esac
run python3 -m gencat.train_lora --model $MODEL --out ${OUT_ROOT:-$WORK/out}/$SLURM_JOB_NAME "$@"
