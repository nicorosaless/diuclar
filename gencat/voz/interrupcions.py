"""Barge-in: the citizen cuts Digui off by saying INTERRUPT_MIN_WORDS words (2) over it. VAD alone never does: a
cough, an "mm" or line noise while Digui speaks is not a turn.

- Turn start (turn_strategies): with Digui quiet, VAD starts a turn at once, as before; while Digui speaks, only a
  transcript of at least `min_words` words does (Pipecat's MinWordsUserTurnStartStrategy), and that turn's
  interruption stops the TTS, drops the line's queued audio and sends Twilio's "clear" on /ws.
- Words while the citizen is still speaking (early_words): the Whisper here is segmented, one transcript at the end
  of speech, too late to cut anything. While Digui speaks, the speech so far is transcribed every `every_s` and sent
  as an interim transcript, so the cut lands within about every_s + one transcription of the second word.
- What was heard (Heard, heard_processor): the line's playback order, seen after the output transport, says which
  queued sentences the citizen heard (at least started) when the cut came; the rest leave the agent's history.

Pipecat is imported inside the functions, like the rest of gencat.voz.
"""
import asyncio
import time


def turn_strategies(min_words):
    """The user aggregator's turn strategies for a call; Pipecat's defaults (VAD cuts) if min_words is 1 or less."""
    from pipecat.frames.frames import BotStartedSpeakingFrame, BotStoppedSpeakingFrame, VADUserStartedSpeakingFrame
    from pipecat.turns.user_start import MinWordsUserTurnStartStrategy, VADUserTurnStartStrategy
    from pipecat.turns.user_turn_strategies import UserTurnStrategies

    if min_words <= 1:
        return None

    class QuietVADUserTurnStartStrategy(VADUserTurnStartStrategy):
        """VAD starts a turn only while Digui is quiet; over Digui the words decide."""

        def __init__(self, **kw):
            super().__init__(**kw)
            self._bot_speaking = False

        async def process_frame(self, frame):
            if isinstance(frame, BotStartedSpeakingFrame):
                self._bot_speaking = True
            elif isinstance(frame, BotStoppedSpeakingFrame):
                self._bot_speaking = False
            elif isinstance(frame, VADUserStartedSpeakingFrame) and not self._bot_speaking:
                await self.report_user_turn_started()

    # MinWords counts 1 word with Digui quiet (the end-of-speech transcript of a turn VAD missed), min_words over it
    return UserTurnStrategies(start=[QuietVADUserTurnStartStrategy(),
                                     MinWordsUserTurnStartStrategy(min_words=min_words, use_interim=True)])


def early_words(base, every_s=0.3, first_s=0.5):
    """`base` (a SegmentedSTTService) that, while Digui speaks over the citizen, transcribes the citizen's speech so
    far every `every_s` (the first look `first_s` after VAD start) and pushes it as an InterimTranscriptionFrame.
    It stops at the end of speech (the final transcript follows as always), when the turn starts or Digui stops."""
    from pipecat.frames.frames import (BotStartedSpeakingFrame, BotStoppedSpeakingFrame, InterimTranscriptionFrame,
                                       InterruptionFrame, TranscriptionFrame, UserStartedSpeakingFrame,
                                       VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
    from pipecat.utils.time import time_now_iso8601

    class EarlyWords(base):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            self._bot_speaking, self._citizen_speaking, self._early = False, False, None

        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if isinstance(frame, BotStartedSpeakingFrame):
                self._bot_speaking = True
                self._look()
            elif isinstance(frame, BotStoppedSpeakingFrame):
                self._bot_speaking = False
            elif isinstance(frame, VADUserStartedSpeakingFrame):
                self._citizen_speaking = True
                self._look()
            elif isinstance(frame, VADUserStoppedSpeakingFrame):
                self._citizen_speaking = False
            elif isinstance(frame, (UserStartedSpeakingFrame, InterruptionFrame)):
                self._citizen_speaking = False  # the turn started: its words come at the end of speech

        def _look(self):
            if self._bot_speaking and self._citizen_speaking and (self._early is None or self._early.done()):
                self._early = self.create_task(self._early_words(self._segment_count), "early-words")

        def _live(self, segment):
            return self._bot_speaking and self._citizen_speaking and self._segment_count == segment

        async def _early_words(self, segment):
            await asyncio.sleep(first_s)
            while self._live(segment):
                t0 = time.monotonic()
                text = await self._transcribe_so_far()
                if text and self._live(segment):
                    await self.push_frame(InterimTranscriptionFrame(text, self._user_id, time_now_iso8601(),
                                                                    self._settings.language))
                await asyncio.sleep(max(0.0, every_s - (time.monotonic() - t0)))

        async def _transcribe_so_far(self):
            from pipecat.audio.utils import pcm_to_wav
            # the open segment as _handle_user_stopped_speaking would cut it now (pipecat 1.17's buffer)
            pcm = bytes(self._speech_buffer._buffer) + self._trailing_silence()
            pcm = await self._segment_resampler.resample(pcm, self.sample_rate, self.segment_sample_rate)
            audio = pcm_to_wav(pcm, self.segment_sample_rate) if self.wants_wav_segments else pcm
            text = ""
            try:
                async for frame in self.run_stt(audio):
                    if isinstance(frame, TranscriptionFrame):
                        text += f" {frame.text}"
            except Exception:  # noqa: BLE001 - a lost look only delays the cut; the final transcript still comes
                return ""
            return text.strip()

    EarlyWords.__name__ = f"EarlyWords{base.__name__}"
    return EarlyWords


class Heard:
    """What Digui queued for the line, in order, and how far the line has played it: "cua" (queued), "sona" (its
    audio started) or "dit" (all played). The line plays in order, so position is enough to follow it."""

    def __init__(self):
        self.line = []  # {"text", "agent" (a sentence of the agent's answer), "torn" (answer number), "estat"}

    def queued(self, text, agent, torn):
        self.line.append({"text": text, "agent": agent, "torn": torn, "estat": "cua"})

    def started(self):
        for e in self.line:
            if e["estat"] == "cua":
                e["estat"] = "sona"
                return

    def finished(self):
        for e in self.line:
            if e["estat"] == "sona":
                e["estat"] = "dit"
                break
        while self.line and self.line[0]["estat"] == "dit":
            self.line.pop(0)

    def cut(self):
        """An interruption: what was still queued is dropped. Returns (heard, unheard) and forgets the line."""
        heard = [e for e in self.line if e["estat"] != "cua"]
        unheard = [e for e in self.line if e["estat"] == "cua"]
        self.line = []
        return heard, unheard


def heard_processor(heard):
    """Goes after transport.output(): frames come out of it as the line plays them."""
    from pipecat.frames.frames import TTSStartedFrame, TTSStoppedFrame
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

    class HeardProcessor(FrameProcessor):
        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if direction == FrameDirection.DOWNSTREAM:
                if isinstance(frame, TTSStartedFrame):
                    heard.started()
                elif isinstance(frame, TTSStoppedFrame):
                    heard.finished()
            await self.push_frame(frame, direction)

    return HeardProcessor(name="heard")
