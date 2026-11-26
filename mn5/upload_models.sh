#!/bin/sh
# Stream Hugging Face weights straight to MN5 scratch (MN5 has no internet; nothing is stored on the laptop).
# Usage: mn5/upload_models.sh   (needs an open SSH master to transfer1.bsc.es, see mn5/README.md)
set -eu
MN5_USER=${MN5_USER:-$USER}
DEST=${MN5_DEST:-/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat/models}
SSH="ssh -o ControlPath=$HOME/.ssh/cm/%r@%h $MN5_USER@transfer1.bsc.es"
for repo in BSC-LT/salamandra-2b-instruct BSC-LT/salamandra-7b-instruct-2606; do
  name=${repo#*/}
  $SSH "mkdir -p $DEST/$name"
  files=$(curl -s "https://huggingface.co/api/models/$repo/tree/main" | python3 -c 'import json,sys; [print(f["path"], f.get("size", 0)) for f in json.load(sys.stdin) if f["type"] == "file" and not f["path"].endswith((".bin", ".md", ".gitattributes"))]')
  echo "$files" | while read -r path size; do
    have=$($SSH "stat -c %s $DEST/$name/$path 2>/dev/null || echo 0" </dev/null)
    if [ "$have" = "$size" ]; then echo "ok   $name/$path"; continue; fi
    echo "send $name/$path ($size bytes)"
    curl -sfL "https://huggingface.co/$repo/resolve/main/$path" | $SSH "cat > $DEST/$name/$path.part && mv $DEST/$name/$path.part $DEST/$name/$path"
  done
done
echo done
