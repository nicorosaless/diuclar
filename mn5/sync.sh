#!/bin/sh
# Push code + built catalogue to MN5, or pull generated data/adapters back.
#   mn5/sync.sh push | pull
set -eu
MN5_USER=${MN5_USER:-$USER}
WORK=/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat
RSH="ssh -o ControlPath=$HOME/.ssh/cm/%r@%h"
cd "$(dirname "$0")/.."
case "${1:-push}" in
  push)
    $RSH $MN5_USER@${MN5_HOST:-alogin1.bsc.es} "mkdir -p $WORK/repo/data/build $WORK/logs $WORK/pylib $WORK/out" 2>/dev/null
    rsync -az -e "$RSH" --exclude .venv --exclude .git --exclude 'data/snapshot-*' --exclude 'data/build/emb-*' --exclude 'data/build/synth*.jsonl' \
      ./ $MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/repo/ ;;
  pull)
    rsync -az -e "$RSH" "$MN5_USER@${MN5_HOST:-alogin1.bsc.es}:$WORK/repo/data/build/synth*.jsonl" data/build/ 2>/dev/null || true
esac
