#!/bin/sh
# Stream Hugging Face weights straight to MN5 scratch (MN5 has no internet; nothing is stored locally).
# Usage: mn5/upload_models.sh org/repo [org/repo ...]
#   default repos: salamandra-2b-instruct and salamandra-7b-instruct-2606
# Skips duplicate formats (original/, consolidated*.safetensors). Gated repos use the local Hugging Face login (hf auth login); the token is never printed.
# MN5_SSH is the SSH destination (default: the "marenostrum-transfer" alias in ~/.ssh/config).
set -eu
MN5_USER=${MN5_USER:-$USER}
DEST=${MN5_DEST:-/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat/models}
SSH="ssh -o BatchMode=yes ${MN5_SSH:-marenostrum-transfer}"
HF_TOKEN=${HF_TOKEN:-$(python3 -c 'from huggingface_hub import get_token; print(get_token() or "")' 2>/dev/null \
  || uvx --from huggingface_hub python -c 'from huggingface_hub import get_token; print(get_token() or "")' 2>/dev/null || true)}
AUTH=""; [ -n "$HF_TOKEN" ] && AUTH="Authorization: Bearer $HF_TOKEN"
[ $# -gt 0 ] || set -- BSC-LT/salamandra-2b-instruct BSC-LT/salamandra-7b-instruct-2606
for repo in "$@"; do
  name=${repo#*/}
  $SSH "mkdir -p $DEST/$name" </dev/null
  files=$(curl -sf ${AUTH:+-H "$AUTH"} "https://huggingface.co/api/models/$repo/tree/main?recursive=true" | python3 -c 'import json,sys; [print(f["path"], f.get("size", 0)) for f in json.load(sys.stdin) if f["type"] == "file" and not f["path"].endswith((".bin", ".pth", ".gguf", ".md", ".gitattributes")) and not f["path"].startswith(("original/", "consolidated"))]') \
    || { echo "FAIL $repo: no access (gated?)" >&2; continue; }
  echo "$files" | while read -r path size; do
    have=$($SSH "stat -c %s $DEST/$name/$path 2>/dev/null || echo 0" </dev/null)
    if [ "$have" = "$size" ]; then echo "ok   $name/$path"; continue; fi
    echo "send $name/$path ($size bytes)"
    $SSH "mkdir -p \$(dirname $DEST/$name/$path)" </dev/null
    curl -sfL ${AUTH:+-H "$AUTH"} "https://huggingface.co/$repo/resolve/main/$path" \
      | $SSH "cat > $DEST/$name/$path.part && [ \$(stat -c %s $DEST/$name/$path.part) = $size ] && mv $DEST/$name/$path.part $DEST/$name/$path" \
      || echo "FAIL $name/$path (size mismatch or transfer error; rerun to resume)" >&2
  done
  echo "done $repo"
done
