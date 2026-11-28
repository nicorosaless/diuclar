#!/bin/sh
# Build $WORK/pylib-omnivoice on MN5: OmniVoice (eval/voz/tts_server.py) and the two packages it imports that the vLLM
# container lacks. The container already has the rest: torch 2.13 (CUDA 13), torchaudio 2.11,
# transformers 5.15 (HiggsAudioV2TokenizerModel) and accelerate 1.14, so no dependency is downloaded (--no-deps)
# and nothing here can shadow them. librosa, gradio, webdataset and tensorboardX are only for MP3 input, the demo
# UI and training. MN5 has no internet: the wheels are downloaded here and sent over SSH, then deleted there once
# unpacked (the group's scratch is near its quota). About 5 MB.
# Kept apart from $WORK/pylib, which env.sh puts on every job's PYTHONPATH; only the TTS server uses it:
#   PYTHONPATH=$WORK/repo:$WORK/pylib-omnivoice:$WORK/pylib-bench   (pylib-bench: num2words, for the normaliser)
# The weights go to gpfs_projects, at the revision docs/tts.md measured:
#   MN5_DEST=/gpfs/projects/$MN5_ACCOUNT/$USER/models HF_REVISION=3fc979d1cd72492cd679c5ac2611e0d7ac047ba1 \
#     mn5/upload_models.sh k2-fsa/OmniVoice
set -eu
MN5_USER=${MN5_USER:-$USER}
W=/gpfs/scratch/$MN5_ACCOUNT/$MN5_USER/gencat
SSH="ssh -o BatchMode=yes ${MN5_SSH:-marenostrum-transfer}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
# omnivoice 0.2.1: the version on PyPI when the comparison ran (28/11); soundfile as in uv.lock
uvx pip download -q --no-deps --only-binary=:all: --python-version 3.12 --implementation cp \
  --platform manylinux_2_28_x86_64 --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 \
  -d "$TMP/wheels" omnivoice==0.2.1 soundfile==0.13.1 pydub==0.25.1
(cd "$TMP/wheels" && tar cf - *.whl) | $SSH "rm -rf $W/pylib-omnivoice && mkdir -p $W/wheels-omnivoice $W/pylib-omnivoice && \
  cd $W/wheels-omnivoice && tar xf - && for w in *.whl; do python3 -m zipfile -e \$w $W/pylib-omnivoice/; done && \
  cd $W && rm -rf $W/wheels-omnivoice && du -sh $W/pylib-omnivoice && echo pylib-omnivoice ready"
