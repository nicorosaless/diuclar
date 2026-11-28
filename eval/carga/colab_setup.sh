#!/bin/bash
# Colab VM setup for the load study (docs/carga.md): packages, public weights, and the LoRA v2 merge.
# Expects in /content: code.tar (git archive of the repo), adapter/ (LoRA v2 from MN5), and the Hugging Face token
# for the gated base model already in ~/.cache/huggingface/token (deleted at the end). Nothing is uploaded anywhere.
# Writes /content/setup.done, or /content/setup.failed with the failing line in setup.log.
set -euo pipefail
trap 'echo "FAILED at line $LINENO" > /content/setup.failed' ERR
cd /content
t0=$(date +%s)
mkdir -p repo models && tar xf code.tar -C repo
pip install -q uv
uv pip install --system -q vllm peft onnxruntime-gpu mcp num2words fastapi uvicorn httpx scipy
python -c 'import vllm, torch, transformers, onnxruntime as o; print("vllm", vllm.__version__, "torch", torch.__version__, "cuda", torch.version.cuda, "transformers", transformers.__version__, "ort", o.__version__, o.get_available_providers())'
echo "packages $(( $(date +%s) - t0 )) s"
python - <<'EOF'
from huggingface_hub import hf_hub_download, snapshot_download
snapshot_download("BSC-LT/salamandra-7b-fc-2607", local_dir="/content/models/base",
                  allow_patterns=["*.safetensors", "*.json", "*.jinja", "tokenizer*"])
snapshot_download("BSC-LT/whisper-large-v3-ca-punctuated-3370h", local_dir="/content/models/whisper",
                  ignore_patterns=["*.md", "*.msgpack", "*.h5"])
print(hf_hub_download("BSC-LT/matxa-tts-v2-ca-multiaccent-graphemes",
                      "matxa_v2_multiaccent_graphemes_20_steps_wavenext.onnx", local_dir="/content/models/matxa"))
EOF
rm -f ~/.cache/huggingface/token
echo "weights $(( $(date +%s) - t0 )) s"
cd repo && python -m gencat.merge_lora --model /content/models/base --adapter /content/adapter --out /content/merged
rm -rf /content/models/base
echo "merged $(( $(date +%s) - t0 )) s"
nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv
nproc; free -g | head -2
touch /content/setup.done
