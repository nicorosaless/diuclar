"""Barge-in: the citizen cuts Digui off by saying INTERRUPT_MIN_WORDS words (2) over it. VAD alone never does: a
cough, an "mm" or line noise while Digui speaks is not a turn.

- Turn start (turn_strategies): with Digui quiet, VAD starts a turn at once, as before; while Digui speaks, only a
  transcript of at least `min_words` words does (Pipecat's MinWordsUserTurnStartStrategy), and that turn's
  interruption stops the TTS, drops the line's queued audio and sends Twilio's "clear" on /ws. A shorter final
  transcript over Digui ("Sí.", "Vale.") does not cut it but is answered once Digui stops; noise ("mm") is dropped.
- Words while the citizen is still speaking (early_words): the Whisper here is segmented, one transcript at the end
  of speech, too late to cut anything. While Digui speaks, the last seconds of speech are transcribed every `every_s`
  and sent as an interim transcript, so the cut lands within about every_s + one transcription of the second word.
- What was heard (Heard, heard_processor): the line's playback order, seen after the output transport, says which
  queued sentences of the answer the citizen heard (at least started) when the cut came; the rest leave the
  agent's history.

Pipecat is imported inside the functions, like the rest of gencat.voz.
"""
import asyncio
import re
import time

# what a short transcript over Digui is when it is only a sound, not an answer (repeated letters folded: "mmm" → "m")
NOISE = {"m", "mh", "mhm", "hm", "eh", "ehm", "em", "ah", "oh", "uh", "um", "uhm", "ehem", "ejem", "aham"}


def only_noise(text):
    words = re.findall(r"\w+", text.lower())
    return all(re.sub(r"(.)\1+", r"\1", w) in NOISE for w in words)


def turn_strategies(min_words, on_short=None, settle_s=0.8):
    """The user aggregator's turn strategies for a call; Pipecat's defaults (VAD cuts) if min_words is 1 or less.
    `on_short(text, accio)` hears about short transcripts over Digui: "descartada" (noise), "ajornada" (held until
    Digui stops) and "lliurada" (that turn started).

    Digui counts as quiet `settle_s` after BotStoppedSpeakingFrame: the output transport sends one after every
    sentence (each is its own TTS context), and the gap before the next must not let VAD or one word cut it."""
    from pipecat.frames.frames import (BotStartedSpeakingFrame, BotStoppedSpeakingFrame, TranscriptionFrame,
                                       VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
    from pipecat.turns.user_start import MinWordsUserTurnStartStrategy, VADUserTurnStartStrategy
    from pipecat.turns.user_turn_strategies import UserTurnStrategies
    from pipecat.utils.text.word_count import count_spoken_words

    if min_words <= 1:
        return None
    note = on_short or (lambda text, accio: None)

    class Settled:
        """Mixin: `_digui` is True from BotStartedSpeaking until `settle_s` after BotStoppedSpeaking, when
        `_digui_quiet()` runs."""

        def _init_settled(self):
            self._digui, self._settle = False, None

        async def _digui_started(self):
            self._digui = True
            if self._settle:
                await self.cancel_task(self._settle)
                self._settle = None

        def _digui_stopped(self):
            if self._digui and self._settle is None:
                self._settle = self.create_task(self._settle_after(), "digui-settle")

        async def _settle_after(self):
            await asyncio.sleep(settle_s)
            self._settle, self._digui = None, False
            await self._digui_quiet()

        async def _digui_quiet(self):
            pass

        async def cleanup(self):
            if self._settle:
                await self.cancel_task(self._settle)
                self._settle = None
            await super().cleanup()

    class QuietVADUserTurnStartStrategy(Settled, VADUserTurnStartStrategy):
        """VAD starts a turn only while Digui is quiet; over Digui the words decide. Speech that began over Digui
        and is still going when Digui settles starts the turn then."""

        def __init__(self, **kw):
            super().__init__(**kw)
            self._init_settled()
            self._vad = False

        async def process_frame(self, frame):
            if isinstance(frame, BotStartedSpeakingFrame):
                await self._digui_started()
            elif isinstance(frame, BotStoppedSpeakingFrame):
                self._digui_stopped()
            elif isinstance(frame, VADUserStartedSpeakingFrame):
                self._vad = True
                if not self._digui:
                    await self.report_user_turn_started()
            elif isinstance(frame, VADUserStoppedSpeakingFrame):
                self._vad = False

        async def _digui_quiet(self):
            if self._vad:
                await self.report_user_turn_started()

    class ShortAnswersMinWordsStrategy(Settled, MinWordsUserTurnStartStrategy):
        """MinWords (1 word with Digui quiet, min_words over it), keeping a short final answer over Digui for when
        it settles instead of dropping it."""

        def __init__(self, **kw):
            super().__init__(**kw)
            self._init_settled()
            self._held = []

        async def handle_user_turn_started(self):
            await super().handle_user_turn_started()
            self._held = []  # another turn started: the held answer was part of it or is moot

        async def _handle_bot_started_speaking(self, frame):
            await self._digui_started()
            self._bot_speaking = True

        async def _handle_bot_stopped_speaking(self, frame):
            self._digui_stopped()  # _bot_speaking stays True until Digui settles

        async def _digui_quiet(self):
            self._bot_speaking = False
            if self._held:
                held, self._held = self._held, []
                note(" ".join(f.text for f in held), "lliurada")
                await self.report_user_turn_started()
                for f in held:  # through the aggregator again, now inside the turn
                    await self.push_frame(f)

        async def _handle_transcription(self, frame):
            if (self._bot_speaking and isinstance(frame, TranscriptionFrame)
                    and count_spoken_words(frame.text) < self._min_words):
                await self.trigger_reset_aggregation()
                if only_noise(frame.text):
                    note(frame.text, "descartada")
                else:
                    self._held.append(frame)
                    note(frame.text, "ajornada")
                return
            await super()._handle_transcription(frame)

    return UserTurnStrategies(start=[QuietVADUserTurnStartStrategy(),
                                     ShortAnswersMinWordsStrategy(min_words=min_words, use_interim=True)])


def early_words(base, every_s=0.3, first_s=0.5, window_s=5.0, max_s=8.0, look_timeout_s=2.0):
    """`base` (a SegmentedSTTService) that, while Digui speaks over the citizen, transcribes the last `window_s` of
    the citizen's speech every `every_s` (the first look `first_s` after VAD start) and pushes it as an
    InterimTranscriptionFrame. A look gets `look_timeout_s` (the final transcript keeps its own timeout); after a
    slow look the next waits a whole `every_s`. Looks stop at the end of speech (the final transcript follows as
    always), when the turn starts, Digui stops, `max_s` into the speech, or the call ends."""
    from pipecat.frames.frames import (BotStartedSpeakingFrame, BotStoppedSpeakingFrame, InterimTranscriptionFrame,
                                       InterruptionFrame, TranscriptionFrame, UserStartedSpeakingFrame,
                                       VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
    from pipecat.utils.time import time_now_iso8601

    max_looks = int(max_s / every_s) + 1

    class EarlyWords(base):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            self._bot_speaking = self._citizen_speaking = self._ended = False
            self._early = None

        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if isinstance(frame, BotStartedSpeakingFrame):
                self._bot_speaking = True
                await self._look(restart=False)
            elif isinstance(frame, BotStoppedSpeakingFrame):
                self._bot_speaking = False
            elif isinstance(frame, VADUserStartedSpeakingFrame):
                self._citizen_speaking = True
                await self._look(restart=True)  # a new stretch of speech: its own looks, from its start
            elif isinstance(frame, VADUserStoppedSpeakingFrame):
                self._citizen_speaking = False
            elif isinstance(frame, (UserStartedSpeakingFrame, InterruptionFrame)):
                self._citizen_speaking = False  # the turn started: its words come at the end of speech

        async def stop(self, frame):
            await self._end()
            await super().stop(frame)

        async def cancel(self, frame):
            await self._end()
            await super().cancel(frame)

        async def cleanup(self):
            await self._end()
            await super().cleanup()

        async def _end(self):
            self._ended, self._bot_speaking, self._citizen_speaking = True, False, False
            task, self._early = self._early, None
            if task and not task.done():
                await self.cancel_task(task)

        async def _look(self, restart):
            if self._ended or not (self._bot_speaking and self._citizen_speaking):
                return
            if self._early and not self._early.done():
                if not restart:
                    return
                await self.cancel_task(self._early)
            self._early = self.create_task(self._early_words(self._segment_count), "early-words")

        def _live(self, segment, since, looks):
            return (not self._ended and self._bot_speaking and self._citizen_speaking
                    and self._segment_count == segment and looks < max_looks and time.monotonic() - since < max_s)

        async def _early_words(self, segment):
            since, looks = time.monotonic(), 0
            await asyncio.sleep(first_s)
            while self._live(segment, since, looks):
                t0, looks = time.monotonic(), looks + 1
                try:
                    text = await asyncio.wait_for(self._transcribe_so_far(), look_timeout_s)
                except asyncio.TimeoutError:
                    text = ""
                if text and self._live(segment, since, looks - 1):
                    await self.push_frame(InterimTranscriptionFrame(text, self._user_id, time_now_iso8601(),
                                                                    self._settings.language))
                spent = time.monotonic() - t0
                await asyncio.sleep(every_s - spent if spent < every_s else every_s)  # never back to back

        async def _transcribe_so_far(self):
            from pipecat.audio.utils import pcm_to_wav
            # the open segment's last window_s, as _handle_user_stopped_speaking would cut it (pipecat 1.17's buffer)
            pcm = bytes(self._speech_buffer._buffer)[-int(self.sample_rate * window_s) * 2:] + self._trailing_silence()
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
    audio started) or "dit" (all played). The line plays in order, so position is enough to follow it. The current
    answer's lines stay until the next answer queues its first, so a cut can count everything heard of it."""

    def __init__(self):
        # {"text", "agent" (a sentence of the agent's answer), "torn" (answer number), "teclat" (keypad invite),
        #  "estat"}
        self.line = []

    def queued(self, text, agent, torn, teclat=False):
        self.line = [e for e in self.line if e["torn"] == torn or e["estat"] != "dit"]
        self.line.append({"text": text, "agent": agent, "torn": torn, "teclat": teclat, "estat": "cua"})

    def started(self):
        for e in self.line:
            if e["estat"] == "cua":
                e["estat"] = "sona"
                return

    def finished(self):
        for e in self.line:
            if e["estat"] == "sona":
                e["estat"] = "dit"
                return

    def cut(self):
        """An interruption: what was still queued is dropped. Returns (heard, unheard); the heard stay."""
        heard = [e for e in self.line if e["estat"] != "cua"]
        unheard = [e for e in self.line if e["estat"] == "cua"]
        self.line = heard
        return heard, unheard


def heard_processor(heard):
    """Goes after transport.output(): frames come out of it as the line plays them. A sentence has started when
    its first audio has played (its TTSStartedFrame comes out before, while it may still be synthesised)."""
    from pipecat.frames.frames import OutputAudioRawFrame, TTSStartedFrame, TTSStoppedFrame
    from pipecat.processors.frame_processor import FrameDirection, FrameProcessor

    class HeardProcessor(FrameProcessor):
        def __init__(self, **kw):
            super().__init__(**kw)
            self.opened = False  # a sentence's TTSStartedFrame came out, its audio not yet

        async def process_frame(self, frame, direction):
            await super().process_frame(frame, direction)
            if direction == FrameDirection.DOWNSTREAM:
                if isinstance(frame, TTSStartedFrame):
                    self.opened = True
                elif isinstance(frame, OutputAudioRawFrame) and self.opened:
                    self.opened = False
                    heard.started()
                elif isinstance(frame, TTSStoppedFrame):
                    if self.opened:  # no audio at all: keep the positions in step
                        self.opened = False
                        heard.started()
                    heard.finished()
            await self.push_frame(frame, direction)

    return HeardProcessor(name="heard")
