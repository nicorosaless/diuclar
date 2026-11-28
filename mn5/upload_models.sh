#!/bin/sh
# Stream Hugging Face weights straight to MN5 scratch (MN5 has no internet; nothing is stored locally).
# Usage: mn5/upload_models.sh org/repo [org/repo ...]
#   default repos: salamandra-2b-instruct and salamandra-7b-instruct-2606
# Skips duplicate formats (original/, consolidated*.safetensors, onnx/, and .bin when safetensors exist). Gated repos use the local Hugging Face login (hf auth login); the token is never printed.
# UPLOAD_ONLY="a b" uploads just those paths (e.g. Mistral's consolidated.safetensors, which vLLM needs for Mistral-Small-3.2).
# Resumes partial files (.part) with HTTP Range and retries each file 5 times; rerun the script to finish anything that still failed.
# MN5_SSH is the SSH destination (default: the "marenostrum-transfer" alias in ~/.ssh/config).
# HF_REVISION pins a commit (default main), e.g. OmniVoice's, so MN5 serves what was measured (docs/tts.md).
# Run it detached so it survives the shell that launched it, for example:
#   systemd-run --user --unit=mn5-upload --working-directory="$PWD" sh mn5/upload_models.sh org/repo ...
set -u
MN5_USER=${MN5_USER:-$USER}
DEST=${MN5_DEST:-/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat/models}
REV=${HF_REVISION:-main}
SSH="ssh -o BatchMode=yes -o ServerAliveInterval=30 ${MN5_SSH:-marenostrum-transfer}"
HF_TOKEN=${HF_TOKEN:-$(python3 -c 'from huggingface_hub import get_token; print(get_token() or "")' 2>/dev/null \
  || uvx --from huggingface_hub python -c 'from huggingface_hub import get_token; print(get_token() or "")' 2>/dev/null || true)}
# The token goes in a 0600 header file read by curl (-H @file), never on a command line where ps would show it.
HDR=$(mktemp); chmod 600 "$HDR"; trap 'rm -f "$HDR"' EXIT
AUTH=""; if [ -n "$HF_TOKEN" ]; then printf 'Authorization: Bearer %s\n' "$HF_TOKEN" > "$HDR"; AUTH="@$HDR"; fi
unset HF_TOKEN
[ $# -gt 0 ] || set -- BSC-LT/salamandra-2b-instruct BSC-LT/salamandra-7b-instruct-2606

# remote_size FILE: size in bytes on MN5, 0 if missing, empty if SSH failed.
remote_size() { $SSH "stat -c %s $1 2>/dev/null || echo 0" </dev/null 2>/dev/null; }

failed=0
for repo in "$@"; do
  name=${repo#*/}
  files=$(curl -sf --retry 3 ${AUTH:+-H "$AUTH"} "https://huggingface.co/api/models/$repo/tree/$REV?recursive=true" | python3 -c 'import json,sys
fs = [f for f in json.load(sys.stdin) if f["type"] == "file"]
st = any(f["path"].endswith(".safetensors") for f in fs)  # keep .bin weights only when there is no safetensors copy
skip = (".pth", ".gguf", ".md", ".gitattributes", ".jpg", ".png", ".onnx", ".onnx_data") + ((".bin",) if st else ())
only = [x for x in sys.argv[1:] if x]  # UPLOAD_ONLY: exact paths, bypassing the skip rules
[print(f["path"], f.get("size", 0)) for f in fs if ((f["path"] in only) if only else (not f["path"].endswith(skip) and not f["path"].startswith(("original/", "consolidated", "onnx/", "imgs/"))))]' ${UPLOAD_ONLY:-}) \
    || { echo "FAIL $repo: no access (gated?)" >&2; failed=1; continue; }
  $SSH "mkdir -p $DEST/$name" </dev/null 2>/dev/null
  while read -r path size; do
    dst=$DEST/$name/$path; part=$dst.part
    for try in 1 2 3 4 5; do
      have=$(remote_size "$dst")
      if [ "$have" = "$size" ]; then echo "ok   $name/$path"; break; fi
      off=$(remote_size "$part"); [ -n "$off" ] || off=0
      if [ "$off" -gt "$size" ]; then $SSH "rm -f $part" </dev/null 2>/dev/null; off=0; fi
      echo "send $name/$path ($size bytes, from $off, try $try)"
      if [ "$off" -lt "$size" ]; then
        $SSH "mkdir -p \$(dirname $dst)" </dev/null 2>/dev/null
        curl -sfL --retry 3 -r "$off-" ${AUTH:+-H "$AUTH"} "https://huggingface.co/$repo/resolve/$REV/$path" \
          | $SSH "cat >> $part" 2>/dev/null
      fi
      $SSH "[ \$(stat -c %s $part 2>/dev/null || echo 0) = $size ] && mv $part $dst" </dev/null 2>/dev/null
    done
    [ "$(remote_size "$dst")" = "$size" ] || { echo "FAIL $name/$path after 5 tries; rerun to resume" >&2; failed=1; }
  done <<EOF
$files
EOF
  echo "done $repo"
done
exit $failed
