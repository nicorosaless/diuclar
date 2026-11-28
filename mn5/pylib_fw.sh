#!/bin/sh
# Build $WORK/pylib-fw on MN5: faster-whisper (CTranslate2) and the CUDA 12 libraries it needs, which the vLLM
# container (CUDA 13) lacks. Only eval/voz/asr_server.py --backend faster-whisper uses it (mn5/carga.sbatch), so it
# stays apart from pylib and pylib-bench. MN5 has no internet: the wheels are downloaded here and sent over SSH.
# About 1 GB (cuDNN is most of it). The model goes to gpfs_projects with mn5/upload_models.sh:
#   MN5_DEST=/gpfs/projects/$MN5_ACCOUNT/$USER/models mn5/upload_models.sh BSC-LT/faster-whisper-large-v3-ca-punctuated-3370h
set -eu
MN5_USER=${MN5_USER:-$USER}
W=/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat
SSH="ssh -o BatchMode=yes ${MN5_SSH:-marenostrum-transfer}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
uvx pip download -q --only-binary=:all: --python-version 3.12 --implementation cp \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 \
  -d "$TMP/wheels" faster-whisper ctranslate2 av nvidia-cublas-cu12 'nvidia-cudnn-cu12==9.*' \
  --no-deps
# the wheels are deleted once unpacked: the group's scratch is near its quota (27/11)
(cd "$TMP/wheels" && tar cf - *.whl) | $SSH "mkdir -p $W/wheels-fw $W/pylib-fw && cd $W/wheels-fw && tar xf - && \
  for w in *.whl; do python3 -m zipfile -e \$w $W/pylib-fw/; done && cd $W && rm -rf $W/wheels-fw && \
  du -sh $W/pylib-fw && echo pylib-fw ready"
