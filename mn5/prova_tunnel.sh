#!/bin/sh
# Forward a prova job's model and ASR ports to the box (127.0.0.1 only), once its PROVA line is printed.
#   mn5/prova_tunnel.sh <jobid> [llm_local_port] [asr_local_port]       (defaults 18001 and 18002)
# Runs in the foreground: start it in the background and stop it by PID. Then, on the box:
#   LLM_URL=http://127.0.0.1:18001/v1 ASR_URL=http://127.0.0.1:18002 uv run --extra voz python -m gencat.voz.pipeline
set -eu
JOB=$1; LLM_LOCAL=${2:-18001}; ASR_LOCAL=${3:-18002}
LOG=/gpfs/scratch/$MN5_ACCOUNT/${MN5_USER:-$USER}/gencat/logs/prova-$JOB.out
SSH="ssh -o BatchMode=yes marenostrum"
line=""
while [ -z "$line" ]; do
  line=$($SSH "grep -m1 'PROVA node=' $LOG 2>/dev/null; grep -m1 FAIL $LOG 2>/dev/null" 2>/dev/null | grep -v '^load' || true)
  case "$line" in *FAIL*) echo "$line"; exit 1;; esac
  [ -n "$line" ] || sleep 20
done
node=$(echo "$line" | sed 's/.*node=\([^ ]*\).*/\1/')
llm=$(echo "$line" | sed 's/.*llm=\([0-9]*\).*/\1/')
asr=$(echo "$line" | sed 's/.*asr=\([0-9]*\).*/\1/')
echo "$line"
echo "forwarding 127.0.0.1:$LLM_LOCAL -> $node:$llm and 127.0.0.1:$ASR_LOCAL -> $node:$asr"
exec ssh -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -N \
  -L 127.0.0.1:$LLM_LOCAL:$node:$llm -L 127.0.0.1:$ASR_LOCAL:$node:$asr marenostrum
