#!/bin/sh
# Push code + built catalogue to MN5, or pull generated data/adapters back.
#   mn5/sync.sh push | push-data | push-sft <dir> | pull | pull-results
#   push-data also sends the snapshot, the embedding cache and the curated data telefon_mcp reads (symlinks resolved).
#   push-sft sends one eval.bench.export_sft directory (data/build/sft-conv-v3): push skips data/build when it is a
#   symlink to another worktree (push uses --no-links).
set -eu
MN5_USER=${MN5_USER:-$USER}
WORK=/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat
RSH="ssh -o ControlPath=$HOME/.ssh/cm/%r@%h"
cd "$(dirname "$0")/.."
case "${1:-push}" in
  push)
    $RSH $MN5_USER@${MN5_HOST:-alogin1.bsc.es} "mkdir -p $WORK/repo/data/build $WORK/logs $WORK/pylib $WORK/out" 2>/dev/null
    # The phone MCP (gencat.telefon_mcp) needs the snapshot manifest, 8gmd and 9p3b and the bge-m3 cache.
    # --no-links: a local symlink (e.g. data/ shared from another worktree) must never replace a real file on MN5
    rsync -az --no-links -e "$RSH" --exclude .venv --exclude .git \
      --include 'data/snapshot-*/manifest.json' --include 'data/snapshot-*/8gmd-gz7i.json' \
      --include 'data/snapshot-*/9p3b-4s2k.json' --exclude 'data/snapshot-*/*' \
      --include 'data/build/emb-bge-m3-*' --exclude 'data/build/emb-*' --exclude 'data/build/synth*.jsonl' \
      ./ $MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/repo/ ;;
  push-data)
    rsync -azL -e "$RSH" --include 'snapshot-*/***' --include 'build/' --include 'build/catalog.json' --include 'build/emb-*' \
      --include 'curat/***' --include 'fixtures/***' --exclude '*' data/ $MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/repo/data/ ;;
  push-sft)
    d=${2:?usage: mn5/sync.sh push-sft data/build/<dir>}
    case $d in data/build/*) ;; *) echo "push-sft: expected a directory under data/build" >&2; exit 2 ;; esac
    [ -f "$d/train.jsonl" ] && [ -f "$d/dev.jsonl" ] || { echo "push-sft: no train.jsonl and dev.jsonl in $d" >&2; exit 2; }
    rsync -azL -e "$RSH" "$d/" "$MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/repo/$d/" ;;
  pull-results)
    mkdir -p eval/results/mn5
    rsync -az -e "$RSH" "$MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/results/" eval/results/mn5/ ;;
  pull)
    rsync -az -e "$RSH" "$MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/repo/data/build/synth*.jsonl" data/build/ 2>/dev/null || true
esac
