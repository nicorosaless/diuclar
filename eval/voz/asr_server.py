"""Whisper behind HTTP, for test calls: the pipeline runs on the box and the GPU is on MN5 (mn5/prova.sbatch).

faster-whisper needs CUDA 12 and the MN5 container has CUDA 13, so this is the transformers model that layer C
measured (BSC-LT/whisper-large-v3-ca-punctuated-3370h in fp16).

    POST /transcribe?language=ca   body: 16 kHz mono PCM16 (little endian)   →   {"text": ..., "ms": ...}

    python -m eval.voz.asr_server --model <path> --port <port>
"""
import argparse
import threading
import time

import numpy as np


def app(model_path, device="cuda:0"):
    import torch
    from fastapi import FastAPI, Request
    from transformers import pipeline
    dtype = torch.float16 if device.startswith("cuda") else torch.float32
    asr = pipeline("automatic-speech-recognition", model=model_path, dtype=dtype, device=device)
    lock = threading.Lock()  # one transcription at a time on the GPU
    api = FastAPI()

    @api.get("/health")
    def health():
        return {"ok": True, "model": model_path}

    @api.post("/transcribe")
    async def transcribe(request: Request, language: str = "ca"):
        audio = np.frombuffer(await request.body(), dtype="<i2").astype(np.float32) / 32768
        t0 = time.monotonic()
        kw = {"task": "transcribe", **({"language": language} if language not in ("", "auto") else {})}
        extra = {"chunk_length_s": 30, "stride_length_s": 5} if len(audio) > 30 * 16000 else {}
        with lock:
            out = asr({"raw": audio, "sampling_rate": 16000}, generate_kwargs=kw, **extra)
        return {"text": (out.get("text") or "").strip(), "ms": int(1000 * (time.monotonic() - t0))}

    return api


def main(argv=None):
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--device", default="cuda:0")
    # default: bound on the node so the login node can forward it (as vLLM in the benchmark jobs); MN5's internal
    # network only. The load study (eval/carga/servir.py) passes 127.0.0.1.
    ap.add_argument("--host", default="0.0.0.0")
    args = ap.parse_args(argv)
    uvicorn.run(app(args.model, args.device), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
