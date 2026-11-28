"""Barge-in: the citizen cuts Digui off with INTERRUPT_MIN_WORDS (2) words over it; VAD alone (a cough, "mm") never
does. The cut clears the line (Twilio "clear" on /ws) and history keeps only what the citizen heard."""
import asyncio
import json
import pathlib
import unittest
from types import SimpleNamespace

import httpx

from gencat.voz import consola
from gencat.voz.agent import FILLER, VoiceAgent
from tests.test_voz_agent import TOOLS, FakeLLM, FakeSession, sse


class FakeSocket:
    """The /ws websocket as the output transport sees it."""

    def __init__(self):
        from starlette.websockets import WebSocketState
        self.client_state = self.application_state = WebSocketState.CONNECTED
        self.sent = []

    async def send_text(self, data):
        self.sent.append(json.loads(data))

    async def send_bytes(self, data):
        self.sent.append(data)

    async def close(self, *args, **kw):
        from starlette.websockets import WebSocketState
        self.client_state = self.application_state = WebSocketState.DISCONNECTED


def line_events(frames, on_short=None):
    """Run the user aggregator (with the call's turn strategies) into the Twilio output: what /ws receives."""
    from pipecat.pipeline.pipeline import Pipeline
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.aggregators.llm_response_universal import LLMUserAggregator, LLMUserAggregatorParams
    from pipecat.serializers.twilio import TwilioFrameSerializer
    from pipecat.tests.utils import run_test
    from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
    from gencat.voz.interrupcions import turn_strategies

    ws = FakeSocket()
    transport = FastAPIWebsocketTransport(websocket=ws, params=FastAPIWebsocketParams(
        audio_out_enabled=True, add_wav_header=False, serializer=TwilioFrameSerializer(
        stream_sid="MZ1", params=TwilioFrameSerializer.InputParams(auto_hang_up=False))))
    user = LLMUserAggregator(LLMContext(), params=LLMUserAggregatorParams(user_turn_strategies=turn_strategies(2, on_short=on_short, settle_s=0.1)))
    down, _ = asyncio.run(run_test(Pipeline([user, transport.output()]), frames_to_send=frames))
    return [m.get("event") for m in ws.sent if isinstance(m, dict)], down


class CutTests(unittest.TestCase):
    def frames(self, *rest):
        from pipecat.frames.frames import BotStartedSpeakingFrame, VADUserStartedSpeakingFrame
        from pipecat.tests.utils import SleepFrame
        return [BotStartedSpeakingFrame(), SleepFrame(0.05), VADUserStartedSpeakingFrame(), SleepFrame(0.05),
                *rest, SleepFrame(0.1)]

    def test_vad_and_one_word_over_digui_do_not_cut(self):
        from pipecat.frames.frames import InterimTranscriptionFrame, InterruptionFrame
        events, down = line_events(self.frames(InterimTranscriptionFrame("Mm.", "", "now")))
        self.assertNotIn("clear", events)
        self.assertFalse(any(isinstance(f, InterruptionFrame) for f in down))

    def test_two_words_over_digui_cut_and_clear_the_line(self):
        from pipecat.frames.frames import InterimTranscriptionFrame, InterruptionFrame
        events, down = line_events(self.frames(InterimTranscriptionFrame("Espera, un", "", "now")))
        self.assertIn("clear", events)
        self.assertTrue(any(isinstance(f, InterruptionFrame) for f in down))

    def test_with_digui_quiet_speech_starts_a_turn_at_once(self):
        from pipecat.frames.frames import UserStartedSpeakingFrame, VADUserStartedSpeakingFrame
        from pipecat.tests.utils import SleepFrame
        _, down = line_events([VADUserStartedSpeakingFrame(), SleepFrame(0.1)])
        self.assertTrue(any(isinstance(f, UserStartedSpeakingFrame) for f in down))


class EarlyWordsTests(unittest.TestCase):
    """The segmented Whisper only transcribes at the end of speech: over Digui it also transcribes as it goes."""

    def run_stt(self, bot_speaking):
        from pipecat.frames.frames import (BotStartedSpeakingFrame, InputAudioRawFrame, InterimTranscriptionFrame,
                                           TranscriptionFrame, VADUserStartedSpeakingFrame)
        from pipecat.services.settings import STTSettings
        from pipecat.services.stt_service import SegmentedSTTService
        from pipecat.tests.utils import SleepFrame
        from gencat.voz.interrupcions import early_words
        heard = []

        class Fake(SegmentedSTTService):
            def __init__(self, **kw):
                super().__init__(settings=STTSettings(model="fake", language="ca"), **kw)

            async def run_stt(self, audio):
                heard.append(len(audio))
                yield TranscriptionFrame("Espera un moment", "", "now")

        from pipecat.tests.utils import run_test
        stt = early_words(Fake, every_s=0.05, first_s=0.05)(sample_rate=8000)
        chunk = InputAudioRawFrame(audio=b"\x00\x10" * 160, sample_rate=8000, num_channels=1)
        frames = ([BotStartedSpeakingFrame()] if bot_speaking else []) + [VADUserStartedSpeakingFrame()]
        for _ in range(20):
            frames += [InputAudioRawFrame(audio=chunk.audio, sample_rate=8000, num_channels=1), SleepFrame(0.02)]
        down, _ = asyncio.run(run_test(stt, frames_to_send=frames))
        return [f.text for f in down if isinstance(f, InterimTranscriptionFrame)], heard

    def test_over_digui_words_arrive_while_the_citizen_speaks(self):
        interims, heard = self.run_stt(bot_speaking=True)
        self.assertTrue(interims)
        self.assertEqual(interims[0], "Espera un moment")
        self.assertLess(heard[0], heard[-1])  # each look covers more of the speech so far

    def test_with_digui_quiet_nothing_extra_is_transcribed(self):
        interims, heard = self.run_stt(bot_speaking=False)
        self.assertEqual((interims, heard), ([], []))


class HeardTests(unittest.TestCase):
    """History keeps what the citizen heard: the sentence playing at the cut, not the ones still queued."""

    def call(self, replies, cut_after_started):
        import gencat.voz.pipeline as p

        async def go():
            llm, session = FakeLLM(replies), FakeSession({})
            async with httpx.AsyncClient(transport=httpx.MockTransport(llm)) as client:
                proc = p.make_call_processor(p.Config(), "test-cut")
                proc.agent = VoiceAgent(client, "http://llm/v1", "m", session, SimpleNamespace(tools=TOOLS))
                said = []

                async def push_frame(frame, direction=None):
                    said.append(getattr(frame, "text", None))

                proc.push_frame = push_frame
                proc.create_task = lambda coro, name=None: asyncio.ensure_future(coro)
                await proc.citizen_turn("Quins papers necessito?")  # the whole answer is queued for the line
                proc.bot_speaking = True  # BotStartedSpeakingFrame
                for _ in range(cut_after_started):  # what the line has started to play (seen after the output)
                    proc.heard.started()
                proc.cut_in()  # what an InterruptionFrame reaching the call does
                return proc, said
        return asyncio.run(go())

    def test_the_unsaid_rest_of_the_answer_is_not_in_history(self):
        answer = "Necessites el llibre de família. També un certificat d'empadronament. I una foto."
        proc, said = self.call([sse(answer)], cut_after_started=1)
        self.assertEqual(len([s for s in said if s]), 3)  # all three were queued
        last = proc.agent.messages[-1]
        self.assertEqual((last["role"], last["content"]), ("assistant", "Necessites el llibre de família."))
        self.assertEqual(proc.agent.log[-1]["text"], "Necessites el llibre de família.")
        cut = next(e["interrupcio"] for e in proc.events if "interrupcio" in e)
        self.assertEqual(cut["dites"], 1)
        self.assertEqual(len(cut["no_dites"]), 2)
        self.assertEqual([a["tipus"] for a in consola.alerts(consola.mask({"interrupcio": cut}))], ["interrupcio"])

    def test_after_the_cut_digui_says_nothing_more_of_that_answer(self):
        async def go():
            import gencat.voz.pipeline as p
            said = []
            llm, session = FakeLLM([sse("Primera frase. Segona frase. Tercera frase.")]), FakeSession({})
            async with httpx.AsyncClient(transport=httpx.MockTransport(llm)) as client:
                proc = p.make_call_processor(p.Config(), "test-cut-2")
                proc.agent = VoiceAgent(client, "http://llm/v1", "m", session, SimpleNamespace(tools=TOOLS))

                async def push_frame(frame, direction=None):
                    said.append(frame.text)
                    if len(said) == 1:  # the citizen cuts in while the first sentence plays
                        proc.bot_speaking = True
                        proc.heard.started()
                        proc.cut_in()
                proc.push_frame = push_frame
                await proc.citizen_turn("Hola")
                return proc, said
        proc, said = asyncio.run(go())
        self.assertEqual(said, ["Primera frase."])
        self.assertEqual(proc.agent.messages[-1]["content"], "Primera frase.")

    def test_a_cut_with_nothing_heard_leaves_no_empty_answer(self):
        proc, said = self.call([sse(None, [("buscar_tramit", {"q": "x"})]), sse("Ho he trobat. Et dic com.")],
                               cut_after_started=1)  # only the filler had started
        self.assertIn(FILLER["ca"], said)
        roles = [m["role"] for m in proc.agent.messages]
        self.assertEqual(roles[-2:], ["assistant", "tool"])  # the tool still ran; no answer the citizen never heard



def fake_stt(looks, text="Espera un moment", delay=0.0):
    """A SegmentedSTTService that records each look (audio bytes, segment) and answers `text`."""
    from pipecat.frames.frames import TranscriptionFrame
    from pipecat.services.settings import STTSettings
    from pipecat.services.stt_service import SegmentedSTTService

    class Fake(SegmentedSTTService):
        def __init__(self, **kw):
            super().__init__(settings=STTSettings(model="fake", language="ca"), **kw)

        async def run_stt(self, audio):
            looks.append((len(audio), self._segment_count))
            if delay:
                await asyncio.sleep(delay)
            yield TranscriptionFrame(text, "", "now")
    return Fake


def speech(n, frames=None):
    from pipecat.frames.frames import InputAudioRawFrame
    from pipecat.tests.utils import SleepFrame
    frames = frames if frames is not None else []
    for _ in range(n):
        frames += [InputAudioRawFrame(audio=b"\x00\x10" * 160, sample_rate=8000, num_channels=1), SleepFrame(0.02)]
    return frames


class EarlyWordsLimitsTests(unittest.TestCase):
    def test_the_looks_end_with_the_call(self):
        """As run_call does: a worker and a runner cancelled while the citizen still 'speaks' over Digui."""
        from pipecat.frames.frames import BotStartedSpeakingFrame, VADUserStartedSpeakingFrame
        from pipecat.pipeline.pipeline import Pipeline
        from pipecat.pipeline.worker import PipelineParams, PipelineWorker
        from pipecat.workers.runner import WorkerRunner
        from gencat.voz.interrupcions import early_words
        looks = []

        async def go():
            stt = early_words(fake_stt(looks, "Mm."), every_s=0.05, first_s=0.05)(sample_rate=8000)
            worker = PipelineWorker(Pipeline([stt]), params=PipelineParams(audio_in_sample_rate=8000))
            runner = WorkerRunner(handle_sigint=False)
            await runner.add_workers(worker)
            run = asyncio.create_task(runner.run())
            await asyncio.sleep(0.2)
            await worker.queue_frames([BotStartedSpeakingFrame(), VADUserStartedSpeakingFrame()] + speech(5, []))
            await asyncio.sleep(0.4)
            during = len(looks)
            await runner.cancel()
            await asyncio.wait_for(run, 5)
            ended = len(looks)
            await asyncio.sleep(0.3)
            return during, ended, len(looks), stt._early
        during, ended, later, task = asyncio.run(go())
        self.assertGreater(during, 0)
        self.assertEqual(later, ended)  # no look after the call ended
        self.assertTrue(task is None or task.done())

    def test_looks_are_bounded_in_audio_time_and_wait(self):
        from pipecat.frames.frames import BotStartedSpeakingFrame, InterimTranscriptionFrame, VADUserStartedSpeakingFrame
        from pipecat.tests.utils import run_test
        from gencat.voz.interrupcions import early_words
        looks = []
        stt = early_words(fake_stt(looks, delay=0.5), every_s=0.05, first_s=0.05, window_s=0.1, max_s=0.6,
                          look_timeout_s=0.1)(sample_rate=8000)
        down, _ = asyncio.run(run_test(stt, frames_to_send=speech(50, [BotStartedSpeakingFrame(),
                                                                       VADUserStartedSpeakingFrame()])))
        self.assertTrue(looks)
        self.assertLessEqual(len(looks), 6)  # stopped at max_s, each slow look given up after look_timeout_s
        self.assertTrue(all(n <= 1600 + 8000 + 44 for n, _ in looks))  # last window_s, trailing silence, WAV header
        self.assertFalse(any(isinstance(f, InterimTranscriptionFrame) for f in down))  # timed-out looks say nothing

    def test_a_new_segment_gets_its_own_looks(self):
        from pipecat.frames.frames import (BotStartedSpeakingFrame, VADUserStartedSpeakingFrame,
                                           VADUserStoppedSpeakingFrame)
        from pipecat.tests.utils import SleepFrame, run_test
        from gencat.voz.interrupcions import early_words
        looks = []
        stt = early_words(fake_stt(looks, delay=0.08), every_s=0.05, first_s=0.05)(sample_rate=8000)
        frames = speech(5, [BotStartedSpeakingFrame(), VADUserStartedSpeakingFrame()])
        frames += [VADUserStoppedSpeakingFrame(), SleepFrame(0.05), VADUserStartedSpeakingFrame()]
        asyncio.run(run_test(stt, frames_to_send=speech(10, frames)))
        segments = {seg for _, seg in looks}
        self.assertIn(2, segments)  # the second stretch of speech was looked at too


class ShortAnswerTests(unittest.TestCase):
    """A short answer over Digui ("Sí.") does not cut it, but it is answered once Digui stops; "mm" is not."""

    def run_line(self, text):
        from pipecat.frames.frames import (BotStartedSpeakingFrame, BotStoppedSpeakingFrame, TranscriptionFrame,
                                           VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
        from pipecat.tests.utils import SleepFrame
        notes = []
        frames = [BotStartedSpeakingFrame(), SleepFrame(0.05), VADUserStartedSpeakingFrame(), SleepFrame(0.05),
                  VADUserStoppedSpeakingFrame(), TranscriptionFrame(text, "", "now", finalized=True), SleepFrame(0.1),
                  BotStoppedSpeakingFrame(), SleepFrame(0.4)]
        events, down = line_events(frames, on_short=lambda t, a: notes.append((t, a)))
        kinds = [type(f).__name__ for f in down]
        started = kinds.index("UserStartedSpeakingFrame") if "UserStartedSpeakingFrame" in kinds else None
        return events, kinds, started, notes

    def test_a_short_answer_waits_for_digui_to_stop(self):
        events, kinds, started, notes = self.run_line("Sí.")
        self.assertIsNotNone(started)  # the citizen's turn came, and only once Digui had stopped: nothing was cut
        self.assertLess(kinds.index("BotStoppedSpeakingFrame"), kinds.index("InterruptionFrame"))
        self.assertEqual([a for _, a in notes], ["ajornada", "lliurada"])

    def test_noise_over_digui_is_dropped(self):
        events, kinds, started, notes = self.run_line("Mm.")
        self.assertNotIn("clear", events)
        self.assertIsNone(started)
        self.assertEqual(notes, [("Mm.", "descartada")])


class CallLineTests(unittest.TestCase):
    """The call as run_call builds it, minus the microphone: aggregator → CallProcessor → TTS → /ws output →
    heard_processor. BotStarted/StoppedSpeaking come upstream from the real output transport."""

    ANSWER = "Primera frase. Segona frase. Tercera frase. Quarta frase. Cinquena frase."

    def call(self, when, then, replies=None, slow=None):
        """`when(proc)` is polled; once true, the citizen frames `then` are pushed into the aggregator."""
        import tempfile
        import gencat.voz.pipeline as p
        from pipecat.frames.frames import (BotStoppedSpeakingFrame, StartFrame, TranscriptionFrame,
                                           VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame)
        from pipecat.pipeline.pipeline import Pipeline
        from pipecat.pipeline.worker import PipelineParams
        from pipecat.processors.aggregators.llm_context import LLMContext
        from pipecat.processors.aggregators.llm_response_universal import LLMUserAggregator, LLMUserAggregatorParams
        from pipecat.processors.frame_processor import FrameDirection, FrameProcessor
        from pipecat.serializers.twilio import TwilioFrameSerializer
        from pipecat.tests.utils import SleepFrame, run_test
        from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
        from gencat.voz import interrupcions
        from gencat.voz.tts import make_service
        import time as _time

        class Voice:
            sample_rate = 8000

            def say_pcm16(self, text, language=None):
                if slow and slow in text:
                    _time.sleep(1.5)  # slower than the two before it take to play: a gap on the line
                return b"\x00\x01" * 2400  # 0.3 s

        tmp = tempfile.mkdtemp()
        proc = p.make_call_processor(p.Config(log_dir=tmp), "test-line")
        llm = FakeLLM(replies or [sse(self.ANSWER), sse("D'acord.")])
        proc.http = httpx.AsyncClient(transport=httpx.MockTransport(llm))

        async def open_mcp():
            return FakeSession({}), SimpleNamespace(tools=TOOLS)
        proc.mcp.open = open_mcp

        class Citizen(FrameProcessor):
            """First the question once the greeting is over, then `then` once `when` holds."""

            def __init__(self):
                super().__init__(name="citizen")
                self.greeted = False

            async def process_frame(self, frame, direction):
                await super().process_frame(frame, direction)
                if isinstance(frame, StartFrame):
                    self.create_task(self.script(), "script")
                if isinstance(frame, BotStoppedSpeakingFrame) and direction == FrameDirection.UPSTREAM:
                    self.greeted = True
                await self.push_frame(frame, direction)

            async def script(self):
                while not self.greeted:
                    await asyncio.sleep(0.01)
                for f in (VADUserStartedSpeakingFrame(), TranscriptionFrame("Quins papers necessito?", "", "now",
                                                                            finalized=True),
                          VADUserStoppedSpeakingFrame()):
                    await self.push_frame(f)
                while not when(proc):
                    await asyncio.sleep(0.01)
                for f in then:
                    if isinstance(f, (int, float)):
                        await asyncio.sleep(f)
                    else:
                        await self.push_frame(f)

        ws = FakeSocket()
        transport = FastAPIWebsocketTransport(websocket=ws, params=FastAPIWebsocketParams(
            audio_out_enabled=True, add_wav_header=False, serializer=TwilioFrameSerializer(
                stream_sid="MZ1", params=TwilioFrameSerializer.InputParams(auto_hang_up=False))))
        user = LLMUserAggregator(LLMContext(), params=LLMUserAggregatorParams(
            user_turn_stop_timeout=0.4,
            user_turn_strategies=interrupcions.turn_strategies(2, on_short=proc.short_answer)))
        pipeline = Pipeline([Citizen(), user, proc, make_service(Voice()), transport.output(),
                             interrupcions.heard_processor(proc.heard)])
        asyncio.run(run_test(pipeline, frames_to_send=[SleepFrame(4.5)],
                             pipeline_params=PipelineParams(audio_out_sample_rate=8000)))
        record = json.loads(next(pathlib.Path(tmp).glob("*.json")).read_text())
        return proc, record, [m.get("event") for m in ws.sent if isinstance(m, dict)]

    @staticmethod
    def playing(n):
        """The n-th sentence of the answer has started on the line (seen after the output transport)."""
        return lambda proc: sum(1 for e in proc.heard.line if e["agent"] and e["estat"] != "cua") >= n

    def answers(self, record):
        return [m["content"] for m in record["messages"] if m["role"] == "assistant"][1:]  # after the greeting

    def test_a_cut_during_the_fourth_sentence_keeps_the_four(self):
        from pipecat.frames.frames import InterimTranscriptionFrame, VADUserStartedSpeakingFrame
        proc, record, events = self.call(self.playing(4), [VADUserStartedSpeakingFrame(), 0.1,
                                                           InterimTranscriptionFrame("Espera un moment", "", "now")])
        self.assertIn("clear", events)
        self.assertEqual(self.answers(record), ["Primera frase. Segona frase. Tercera frase. Quarta frase."])
        cut = next(e["interrupcio"] for e in record["events"] if "interrupcio" in e)
        self.assertEqual((cut["dites"], cut["no_dites"]), (4, ["Cinquena frase."]))

    def test_a_cut_in_a_gap_keeps_what_was_played(self):
        from pipecat.frames.frames import InterimTranscriptionFrame, VADUserStartedSpeakingFrame
        done_two = lambda proc: sum(1 for e in proc.heard.line if e["agent"] and e["estat"] == "dit") >= 2  # noqa
        proc, record, events = self.call(done_two, [0.15, VADUserStartedSpeakingFrame(), 0.1,
                                                    InterimTranscriptionFrame("Espera un moment", "", "now")],
                                         slow="Tercera")
        self.assertEqual(self.answers(record), ["Primera frase. Segona frase."])
        self.assertEqual([m["role"] for m in record["messages"]][-2:], ["user", "assistant"])

    def test_a_short_answer_over_digui_is_answered_after(self):
        from pipecat.frames.frames import TranscriptionFrame, VADUserStartedSpeakingFrame, VADUserStoppedSpeakingFrame
        proc, record, events = self.call(self.playing(2), [VADUserStartedSpeakingFrame(), 0.1,
                                                           VADUserStoppedSpeakingFrame(),
                                                           TranscriptionFrame("Sí.", "", "now", finalized=True)])
        self.assertEqual(self.answers(record), [self.ANSWER, "D'acord."])  # nothing cut; then "Sí." answered  # the whole answer, then "Sí." answered
        self.assertEqual([m["content"] for m in record["messages"] if m["role"] == "user"],
                         ["Quins papers necessito?", "Sí."])
        self.assertTrue(any(e.get("curta", {}).get("accio") == "ajornada" for e in record["events"]))


class KeypadCutTests(unittest.TestCase):
    def test_a_cut_during_the_keypad_invite_takes_it_out(self):
        import gencat.voz.pipeline as p

        async def go():
            llm, session = FakeLLM([sse("Per continuar, necessito el teu DNI.")]), FakeSession({})
            async with httpx.AsyncClient(transport=httpx.MockTransport(llm)) as client:
                proc = p.make_call_processor(p.Config(), "test-kp")
                proc.agent = VoiceAgent(client, "http://llm/v1", "m", session, SimpleNamespace(tools=TOOLS))

                async def push_frame(frame, direction=None):
                    pass
                proc.push_frame = push_frame
                await proc.citizen_turn("Vull demanar l'ajut.")
                invited = proc.keypad_offered
                proc.bot_speaking = True
                proc.heard.started(), proc.heard.finished(), proc.heard.started()  # the answer played; the invite plays
                proc.cut_in()
                return proc, invited
        proc, invited = asyncio.run(go())
        self.assertTrue(invited)
        self.assertEqual(proc.agent.messages[-1]["content"], "Per continuar, necessito el teu DNI.")
        self.assertFalse(proc.keypad_offered)  # it can be offered again


if __name__ == "__main__":
    unittest.main()
