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
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
MODEL=$1; shift
run python3 -m gencat.train_lora --model $WORK/models/$MODEL --out $WORK/out/$SLURM_JOB_NAME "$@"
