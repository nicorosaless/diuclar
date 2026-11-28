"""Matxa-TTS v2 (BSC, Catalan, multi-accent, graphemes) as a local voice, and as a Pipecat TTS service.

End-to-end ONNX (acoustic model + alVoCat vocoder), 22.05 kHz, 16 speakers. No phonemizer: the input is the
grapheme table of the `v2-graphemes` branch of langtech-bsc/Matcha-TTS, copied here so we do not clone the repo.
Text must already be speakable (gencat.voz.normalitzador.dir_en_veu): numbers in words, no markup.
"""
import asyncio
import re
from collections.abc import AsyncGenerator

import numpy as np

REPO = "BSC-LT/matxa-tts-v2-ca-multiaccent-graphemes"
ONNX = "matxa_v2_multiaccent_graphemes_20_steps_wavenext.onnx"
SAMPLE_RATE = 22050
SPEAKERS = {"olga": 0, "quim": 1, "elia": 2, "grau": 3, "emma": 4, "pere": 5, "gina": 6, "lluc": 7, "arnau": 8,
            "berta": 9, "bm": 10, "cf": 11, "cm": 12, "estel": 13, "laura": 14, "jordi": 15}
DEFAULT_SPEAKER = "elia"  # central accent
SENTENCES = re.compile(r"(?<=[.!?…])\s+")

# matcha/text/symbols.py, branch v2-graphemes: pad, punctuation, letters, IPA, accented letters
_PUNCT = ';:,.!?¡¿—…"«»“”()- '
_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_IPA = ("ɑɐɒæɓʙβɔɕçɗɖðʤəɘɚɛɜɝɞɟʄɡɠɢʛɦɧħɥʜɨɪʝɭɬɫɮʟɱɯɰŋɳɲɴøɵɸθœɶʘɹɺɾɻʀʁɽʂʃʈʧʉʊʋⱱʌɣɤʍχʎʏʑʐʒʔʡʕʢǀǁǂǃˈˌːˑʼʴʰʱʲʷˠˤ˞↓↑→↗↘'̩'ᵻ")
_ACCENTED = "àáèéìíòóùú·üïöñ’#´"
SYMBOLS = ["_"] + list(_PUNCT) + list(_LETTERS) + list(_IPA) + list(_ACCENTED)
_ID = {s: i for i, s in enumerate(SYMBOLS)}


def to_ids(text):
    """basic_cleaners (lowercase, collapse spaces) then symbol ids with blank 0 interspersed, as Matcha's cli.py.

    Characters outside the table are dropped rather than raising: one odd character must not silence a sentence.
    """
    t = re.sub(r"\s+", " ", (text or "").lower()).strip()
    ids = [_ID[c] for c in t if c in _ID]
    return [x for s in ids for x in (0, s)] + [0]


class MatxaVoice:
    """The ONNX model on CPU or GPU. `say()` is blocking (about 0.1 to 0.3 s per sentence on CPU)."""

    def __init__(self, model_path=None, speaker=DEFAULT_SPEAKER, length_scale=1.0, temperature=0.667, use_cuda=False,
                 threads=0, cuda_mem_limit=None):
        import onnxruntime as ort
        if model_path is None:
            from huggingface_hub import hf_hub_download
            model_path = hf_hub_download(REPO, ONNX)
        # cuda_mem_limit (bytes): cap the CUDA arena, so Matxa can share the GPU with vLLM and Whisper
        cuda = ("CUDAExecutionProvider", {"gpu_mem_limit": int(cuda_mem_limit), "arena_extend_strategy":
                                          "kSameAsRequested"}) if cuda_mem_limit else "CUDAExecutionProvider"
        providers = ([cuda] if use_cuda else []) + ["CPUExecutionProvider"]
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads  # 0: all cores; a pool of sessions sets fewer each
        self.sess = ort.InferenceSession(str(model_path), sess_options=opts, providers=providers)
        self.inputs = {i.name for i in self.sess.get_inputs()}
        self.outputs = [o.name for o in self.sess.get_outputs()]
        self.speaker = SPEAKERS.get(str(speaker).lower(), speaker if isinstance(speaker, int) else SPEAKERS[DEFAULT_SPEAKER])
        self.length_scale, self.temperature = length_scale, temperature

    def say(self, text, speaker=None):
        """float32 waveform at SAMPLE_RATE, or an empty array if nothing in the text is speakable."""
        ids = to_ids(text)
        if len(ids) <= 1:
            return np.zeros(0, dtype=np.float32)
        x = np.array([ids], dtype=np.int64)
        feed = {"x": x, "x_lengths": np.array([x.shape[1]], dtype=np.int64),
                "scales": np.array([self.temperature, self.length_scale], dtype=np.float32),
                "spks": np.array([SPEAKERS[speaker] if speaker else self.speaker], dtype=np.int64)}
        outs = self.sess.run(None, {k: v for k, v in feed.items() if k in self.inputs})
        wav = outs[self.outputs.index("hfwaveform")] if "hfwaveform" in self.outputs else max(outs, key=np.size)
        return np.asarray(wav, dtype=np.float32).reshape(-1)

    def say_pcm16(self, text):
        wav = self.say(text)
        peak = float(np.max(np.abs(wav))) if wav.size else 0.0
        if peak > 1.0:  # the vocoder can overshoot; normalise instead of clipping
            wav = wav / peak
        return (np.clip(wav, -1.0, 1.0) * 32767).astype("<i2").tobytes()


def make_service(voice=None, **kwargs):
    """MatxaTTSService, imported lazily so the rest of gencat.voz does not need Pipecat installed."""
    from loguru import logger
    from pipecat.frames.frames import ErrorFrame, Frame
    from pipecat.services.settings import TTSSettings
    from pipecat.services.tts_service import TTSService

    class MatxaTTSService(TTSService):
        """Local Catalan TTS. One sentence in, PCM out, resampled by Pipecat to the transport rate (8 kHz on a phone)."""

        def __init__(self, voice: MatxaVoice, **kw):
            super().__init__(push_start_frame=True, push_stop_frames=True,
                             settings=TTSSettings(model="matxa-v2", voice=str(voice.speaker), language="ca"), **kw)
            self._voice = voice

        def can_generate_metrics(self) -> bool:
            return True

        async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
            async def chunks():
                # sentence by sentence, so the first one plays while the next is synthesised
                for piece in SENTENCES.split(text):
                    if not piece.strip():
                        continue
                    pcm = await asyncio.to_thread(self._voice.say_pcm16, piece)
                    step = SAMPLE_RATE // 5 * 2  # 200 ms of 16-bit audio, so an interruption can cut in early
                    for i in range(0, len(pcm), step):
                        yield pcm[i:i + step]
            try:
                await self.start_tts_usage_metrics(text)
                async for frame in self._stream_audio_frames_from_iterator(chunks(), in_sample_rate=SAMPLE_RATE,
                                                                           context_id=context_id):
                    await self.stop_ttfb_metrics()
                    yield frame
            except Exception as e:  # noqa: BLE001 - a TTS failure must not end the call
                logger.error(f"{self} exception: {e}")
                yield ErrorFrame(error=f"Matxa TTS error: {e}")
            finally:
                await self.stop_ttfb_metrics()

    return MatxaTTSService(voice or MatxaVoice(), **kwargs)
