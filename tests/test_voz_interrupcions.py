"""Barge-in: the citizen cuts Digui off with INTERRUPT_MIN_WORDS (2) words over it; VAD alone (a cough, "mm") never
does. The cut clears the line (Twilio "clear" on /ws) and history keeps only what the citizen heard."""
import asyncio
import json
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


def line_events(frames):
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
    user = LLMUserAggregator(LLMContext(), params=LLMUserAggregatorParams(user_turn_strategies=turn_strategies(2)))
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



class LinePlaybackTests(unittest.TestCase):
    def test_the_line_reports_each_sentence_as_it_plays(self):
        """Through the real TTS service and /ws output, Heard follows the sentences in order."""
        from pipecat.frames.frames import TTSSpeakFrame
        from pipecat.pipeline.pipeline import Pipeline
        from pipecat.pipeline.worker import PipelineParams
        from pipecat.serializers.twilio import TwilioFrameSerializer
        from pipecat.tests.utils import SleepFrame, run_test
        from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
        from gencat.voz.interrupcions import Heard, heard_processor
        from gencat.voz.tts import make_service

        class Voice:
            sample_rate = 8000

            def say_pcm16(self, text, language=None):
                return b"\x00\x01" * 800  # 0.1 s

        heard, seen = Heard(), []
        for t in ("Una.", "Dues."):
            heard.queued(t, True, 1)
        original = heard.started
        heard.started = lambda: (original(), seen.append([e["estat"] for e in heard.line]))
        transport = FastAPIWebsocketTransport(websocket=FakeSocket(), params=FastAPIWebsocketParams(
            audio_out_enabled=True, add_wav_header=False, serializer=TwilioFrameSerializer(
                stream_sid="MZ1", params=TwilioFrameSerializer.InputParams(auto_hang_up=False))))
        pipeline = Pipeline([make_service(Voice()), transport.output(), heard_processor(heard)])
        asyncio.run(run_test(pipeline, frames_to_send=[TTSSpeakFrame("Una."), TTSSpeakFrame("Dues."), SleepFrame(0.6)],
                             pipeline_params=PipelineParams(audio_out_sample_rate=8000)))
        self.assertEqual(seen, [["sona", "cua"], ["sona"]])  # "Una." started, played (dropped), then "Dues."
        self.assertEqual(heard.line, [])


if __name__ == "__main__":
    unittest.main()
