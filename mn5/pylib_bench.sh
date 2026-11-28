#!/bin/sh
# Build $WORK/pylib-bench on MN5: the packages telefon_mcp and eval/bench need that the vLLM container lacks,
# pinned to the versions in uv.lock. MN5 has no internet, so the wheels are downloaded here and sent over SSH.
# Kept apart from $WORK/pylib, which env.sh puts on every job's PYTHONPATH: mcp 1.30 here would shadow the
# container's mcp 2.0 inside vllm serve. Only the MCP server and the runner use pylib-bench.
set -eu
MN5_USER=${MN5_USER:-$USER}
W=/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat
SSH="ssh -o BatchMode=yes ${MN5_SSH:-marenostrum-transfer}"
LOCK=$(dirname "$0")/../uv.lock
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
for p in mcp httpx-sse sentence-transformers beautifulsoup4 soupsieve pypdf pyproj fonttools xlrd \
         gtfs-realtime-bindings scipy scikit-learn joblib threadpoolctl narwhals \
         onnxruntime flatbuffers num2words; do  # the last three: Matxa and the normaliser, for layer C
  v=$(awk -v n="$p" '$0 == "name = \"" n "\"" {getline; gsub(/version = |"/, ""); print; exit}' "$LOCK")
  echo "$p${v:+==$v}"
done > "$TMP/reqs.txt"
uvx pip download -q --no-deps --only-binary=:all: --python-version 3.12 --implementation cp \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 \
  -d "$TMP/wheels" -r "$TMP/reqs.txt"
(cd "$TMP/wheels" && tar cf - *.whl) | $SSH "mkdir -p $W/wheels $W/pylib-bench && cd $W/wheels && tar xf - && \
  for w in *.whl; do python3 -m zipfile -e \$w $W/pylib-bench/; done && echo pylib-bench ready"
