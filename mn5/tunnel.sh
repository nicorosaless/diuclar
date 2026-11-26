#!/bin/sh
# Wait for a serve job to start, then forward its model ports to localhost.
#   mn5/tunnel.sh <jobid>        (ports 8001.. in the order given to serve.sbatch)
set -eu
JOB=$1
MN5_USER=${MN5_USER:-$USER}
SSH="ssh -o ControlPath=$HOME/.ssh/cm/%r@%h $MN5_USER@alogin1.bsc.es"
LOG=/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat/logs/serve-$JOB.out
until $SSH "test -s $LOG" 2>/dev/null; do sleep 20; done
node=$($SSH "head -1 $LOG | sed 's/.*→ \([^:]*\):.*/\1/'" 2>/dev/null | tail -1)
ports=$($SSH "sed 's/.*:\([0-9]*\)$/\1/' $LOG" 2>/dev/null | grep -E '^[0-9]+$')
for p in $ports; do
  ssh -o ControlPath=$HOME/.ssh/cm/%r@%h -O cancel -L $p:localhost:$p $MN5_USER@alogin1.bsc.es 2>/dev/null || true
  ssh -o ControlPath=$HOME/.ssh/cm/%r@%h -O forward -L $p:$node:$p $MN5_USER@alogin1.bsc.es
done
for p in $ports; do
  until curl -sf "http://localhost:$p/v1/models" >/dev/null; do sleep 10; done
  echo "port $p ready: $(curl -s http://localhost:$p/v1/models | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"][0]["id"])')"
done
