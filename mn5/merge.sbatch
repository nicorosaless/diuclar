#!/bin/bash
#SBATCH --job-name=gencat-merge
#SBATCH --account=<compte>
#SBATCH --qos=acc_debug
#SBATCH --nodes=1
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=20
#SBATCH --time=00:20:00
#SBATCH --output=/gpfs/scratch/$MN5_ACCOUNT/%u/gencat/logs/merge-%j.out
# Merge a LoRA adapter into its base model. Usage: sbatch mn5/merge.sbatch <base model dir> <adapter dir> <out dir>
source /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat/repo/mn5/env.sh
cd $WORK/repo
run python3 -m gencat.merge_lora --model "$1" --adapter "$2" --out "$3"
