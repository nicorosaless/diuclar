"""Layer C, text against voice: the citizen's words reach the agent through a phone line.

    simulator text → spoken form (normalitzador) → Matxa (one voice per task) → phone channel (8 kHz, 300–3400 Hz,
    15 dB SNR, μ-law; eval/asr/capa_b.py) → Whisper 3370h → what the agent hears

Everything else is the text benchmark: same simulator, tools, scorer. The scorer judges the citizen's real words
(a write confirmed by a misheard "sí" is unconfirmed); the agent and its verifier only see what was heard. The agent's
own words reach the citizen as text: a person on the phone hears far better than the ASR does.
"""
import asyncio
import hashlib
import time

import numpy as np

from eval.asr.capa_b import phone_channel
from gencat.voz.matxa import SAMPLE_RATE, SPEAKERS, MatxaVoice
from gencat.voz.normalitzador import dir_en_veu

CITIZEN_VOICES = [s for s in SPEAKERS if s != "elia"]  # elia is the agent's voice in the pipeline


def voice_for(task_id):
    return CITIZEN_VOICES[int(hashlib.sha256(task_id.encode()).hexdigest(), 16) % len(CITIZEN_VOICES)]


class PhoneLine:
    def __init__(self, asr_path, matxa_path=None, language="ca", device="cuda:0"):
        import torch
        from transformers import pipeline
        self.language = None if language in (None, "", "auto") else language
        dtype = torch.float16 if str(device).startswith("cuda") else torch.float32  # fp16 is for the GPU only
        self.asr = pipeline("automatic-speech-recognition", model=asr_path, dtype=dtype, device=device)
        self.voices = {}
        self.matxa_path = matxa_path
        self.tts_lock, self.asr_lock = asyncio.Lock(), asyncio.Lock()

    def _voice(self, name):
        if name not in self.voices:
            first = next(iter(self.voices.values()), None)
            v = MatxaVoice(self.matxa_path, speaker=name) if first is None else _same_session(first, name)
            self.voices[name] = v
        return self.voices[name]

    def _transcribe(self, audio16):
        kw = {"task": "transcribe", **({"language": self.language} if self.language else {})}
        out = self.asr({"raw": audio16, "sampling_rate": 16000}, generate_kwargs=kw)
        return (out.get("text") or "").strip()

    async def hear(self, text, task, turn):
        """(heard text, info) for one citizen turn."""
        if not text.strip():
            return text, {}
        spoken = dir_en_veu(text, task.get("idioma", "ca"))
        t0 = time.monotonic()
        async with self.tts_lock:
            wav = await asyncio.to_thread(self._voice(voice_for(task["id"])).say, spoken)
        t1 = time.monotonic()
        if wav.size == 0:
            return "", {"tts_ms": int(1000 * (t1 - t0)), "veu": voice_for(task["id"])}
        line = phone_channel(wav, SAMPLE_RATE, seed=turn)
        async with self.asr_lock:
            heard = await asyncio.to_thread(self._transcribe, line.astype(np.float32))
        return heard, {"tts_ms": int(1000 * (t1 - t0)), "asr_ms": int(1000 * (time.monotonic() - t1)),
                       "veu": voice_for(task["id"]), "audio_s": round(wav.size / SAMPLE_RATE, 2)}


def _same_session(voice, name):
    """Another speaker on the already loaded ONNX session (the speaker is an input, not part of the model)."""
    v = object.__new__(MatxaVoice)
    v.__dict__.update(voice.__dict__)
    v.speaker = SPEAKERS[name]
    return v
