# MN5 workflow

MareNostrum 5 is used for batch work only: generating training data, LoRA fine-tuning, and serving models on H100s for evaluation. It has no internet access, so everything is pushed from the laptop.

## Access

Account `$MN5_ACCOUNT`. The QoS options used here are `acc_training` (≤ 2 days, several jobs at once; used by all scripts) and `acc_debug` (≤ 2 h, only one job per user). Open one SSH master per host, then reuse it:

```sh
ssh -f -N -o ControlMaster=yes -o ControlPath=~/.ssh/cm/%r@%h -o ControlPersist=12h $USER@alogin1.bsc.es
ssh -f -N -o ControlMaster=yes -o ControlPath=~/.ssh/cm/%r@%h -o ControlPersist=12h $USER@transfer1.bsc.es
```

## Layout on MN5 (`$WORK = /gpfs/scratch/$MN5_ACCOUNT/$USER/gencat`)

| Path | What |
|---|---|
| `repo/` | This repo (`mn5/sync.sh push`) |
| `models/` | Salamandra 2B / 7B-2606 weights (`mn5/upload_models.sh` streams them from Hugging Face) |
| `pylib/` | Extra Python packages for the vLLM container (`peft`) |
| `out/<job>/` | LoRA adapters and merged models |
| `logs/` | Slurm and vLLM logs |

- **Container:** `/apps/ACC/VLLM/EXAMPLES/SINGULARITY/IMAGES/vllm-v0.27.0.sif`, with torch 2.13, transformers 5.15 and vLLM 0.27.
- **Teacher:** Nemotron-Super-49B. MN5 already has it under `/apps/ACC/NIM/LLAMA-3.3-NEMOTRON-SUPER-49B-V1/models-repo`.

## Pipeline

```sh
python -m gencat.snapshot && python -m gencat.catalog   # laptop: data
mn5/sync.sh push
sbatch mn5/teacher.sbatch                               # MN5: synthetic conversations → data/build/synth.jsonl
mn5/sync.sh pull
python -m gencat.build_sft                              # laptop: prompts with the real retriever → data/build/sft/
mn5/sync.sh push
sbatch --job-name=ft-7b mn5/train.sbatch salamandra-7b-instruct-2606
sbatch --job-name=ft-2b mn5/train.sbatch salamandra-2b-instruct
sbatch mn5/serve.sbatch base-7b=models/salamandra-7b-instruct-2606 ft-7b=out/ft-7b/merged \
                        base-2b=models/salamandra-2b-instruct ft-2b=out/ft-2b/merged
# laptop: tunnel to the node printed in logs/serve-<job>.out, then evaluate
ssh -N -L 8001:<node>:8001 -L 8002:<node>:8002 -L 8003:<node>:8003 -L 8004:<node>:8004 $USER@alogin1.bsc.es
GENCAT_LLM='openai:http://localhost:8002/v1|ft-7b' python eval/run.py --name ft-7b-h100
```

Latency measured through the tunnel includes the laptop → BSC network hop, so it's an upper bound on what a phone pipeline running next to the GPU would see.

## Benchmark jobs (`mn5/bench.sbatch`)

`serve.sbatch` holds its GPUs until the 2 h limit, even when nobody is using them. For the benchmark use `bench.sbatch`: it starts the simulated citizen (Nemotron-49B in FP8) on GPU 0, serves each candidate from `mn5/models.tsv` in turn on the other GPUs with its tool parser, runs `$RUNNER` against it and exits when the last candidate is done. The GPU budget is in `docs/benchmark.md`.

```sh
mn5/upload_models.sh BSC-LT/salamandra-7b-fc-2607 Qwen/Qwen3.5-9B   # laptop: weights → $WORK/models
mn5/sync.sh push
# tool-call smoke test: results/<job>/<model>.jsonl and results/<job>/sim.jsonl
sbatch mn5/bench.sbatch salamandra-7b-fc qwen3.5-4b qwen3.5-9b qwen3.5-35b-a3b mistral-small-3.2
sbatch --gres=gpu:3 --cpus-per-task=120 mn5/bench.sbatch alia-40b-fc
sacct -j <job> -X --format=JobID,Elapsed,AllocTRES%50   # log the GPU-h in docs/cifras.md
```
