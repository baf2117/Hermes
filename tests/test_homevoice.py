import unittest
from unittest import mock
from array import array
from types import SimpleNamespace

from hermes.homevoice import (
    FRAME_SAMPLES,
    WAKE_CONFIRM_FRAMES,
    HomeVoice,
    WakeWordDetector,
    RecordSettings,
    record_utterance,
    rms,
    speakable,
    after_wake_word,
    mentions_wake_word,
    strip_wake_word,
    wait_while_paused,
    wake_grammar,
)
import threading

from hermes.status import VoiceStatus
from hermes.voice import is_hallucination

SILENCE = array("h", [0] * FRAME_SAMPLES).tobytes()
SPEECH = array("h", [3000, -3000] * (FRAME_SAMPLES // 2)).tobytes()


def reader(frames):
    iterator = iter(frames)

    def read():
        return next(iterator, SILENCE)

    return read


class HallucinationTests(unittest.TestCase):
    def test_typical_inventions_are_detected(self):
        for text in ("¡Suscríbete!", "Suscríbete al canal.", "Gracias por ver el video.", "Subtítulos realizados por la comunidad"):
            self.assertTrue(is_hallucination(text), text)

    def test_real_orders_are_kept(self):
        for text in ("Recuérdame suscribirme a Netflix", "Suscríbete a Netflix mañana", "Gracias por avisarme", ""):
            self.assertFalse(is_hallucination(text), text)


class SpeakableTests(unittest.TestCase):
    def test_removes_emoji_numbers_and_correction_note(self):
        text = "Listo, la anoté:\n🟡 #12 Pagar la luz\n     finanzas · viernes 13 nov, 09:00\n\nSi algo está mal, dímelo y lo corrijo."
        spoken = speakable(text)
        self.assertEqual(spoken, "Listo, la anoté: Pagar la luz. finanzas , viernes 13 nov, 09:00")

    def test_keeps_accents_and_question_marks(self):
        self.assertEqual(speakable("¿Cómo estás, señor?"), "¿Cómo estás, señor?")

    def test_long_text_is_cut_on_a_word(self):
        spoken = speakable("palabra " * 200)
        self.assertLess(len(spoken), 560)
        self.assertTrue(spoken.endswith("El resto te lo dejo en Telegram."))


class RecordingTests(unittest.TestCase):
    def test_rms(self):
        self.assertEqual(rms(SILENCE), 0)
        self.assertEqual(rms(SPEECH), 3000)

    def test_stops_after_silence_and_starts_with_speech(self):
        settings = RecordSettings(end_silence_frames=3)
        pcm = record_utterance(reader([SILENCE] * 4 + [SPEECH] * 5 + [SILENCE] * 10), 100, settings)
        self.assertEqual(len(pcm), (5 + 3) * len(SPEECH))

    def test_nothing_said_returns_none(self):
        self.assertIsNone(record_utterance(reader([]), 100, RecordSettings(start_timeout_frames=5)))

    def test_short_click_is_not_speech(self):
        settings = RecordSettings(end_silence_frames=3, min_speech_frames=3)
        self.assertIsNone(record_utterance(reader([SPEECH]), 100, settings))

    def test_maximum_length(self):
        pcm = record_utterance(reader([SPEECH] * 500), 100, RecordSettings(max_frames=10))
        self.assertEqual(len(pcm), 10 * len(SPEECH))

    def test_threshold_follows_room_noise(self):
        # Con ruido alto, este nivel no cuenta como voz.
        self.assertIsNone(record_utterance(reader([SPEECH] * 20), 2000, RecordSettings(start_timeout_frames=5)))


class FakeDetector:
    def __init__(self, fires):
        self.fires = list(fires)
        self.resets = 0

    def feed(self, frame):
        return self.fires.pop(0) if self.fires else False

    def reset(self):
        self.resets += 1


class FakeSpeaker:
    def __init__(self):
        self.said = []
        self.chimes = 0

    def chime(self):
        self.chimes += 1

    def speak(self, text):
        self.said.append(text)


class FakeTranscriber:
    def __init__(self, text="", error=None):
        self.text, self.error = text, error
        self.calls = 0
        self.audio = []

    def transcribe_pcm(self, pcm):
        self.calls += 1
        self.audio.append(pcm)
        if self.error:
            raise self.error
        return self.text


class FakeAssistant:
    def __init__(self, replies=()):
        self.heard = []
        self.channels = []
        self.replies = list(replies)

    def handle_text(self, text, spoken=False, channel="telegram"):
        self.heard.append(text)
        self.channels.append(channel)
        if self.replies:
            return self.replies.pop(0)
        return SimpleNamespace(text="🟡 Listo", buttons=[])


class ConversationTests(unittest.TestCase):
    def build(self, fires, transcriber, frames, verify=False):
        self.speaker, self.assistant, self.flushes = FakeSpeaker(), FakeAssistant(), []
        self.detector = FakeDetector(fires)
        return HomeVoice(
            self.detector, transcriber, self.assistant, self.speaker, reader(frames),
            lambda: self.flushes.append(1), verify_wake=verify,
        )

    def spoken_frames(self):
        return [SILENCE] + [SPEECH] * 5 + [SILENCE] * 20

    def test_full_conversation(self):
        voice = self.build([True], FakeTranscriber("pagar la luz"), self.spoken_frames())
        voice.step()
        self.assertEqual(self.speaker.chimes, 1)
        self.assertEqual(self.assistant.heard, ["pagar la luz"])
        self.assertEqual(self.speaker.said, ["Listo"])
        self.assertEqual(self.detector.resets, 1)
        self.assertEqual(len(self.flushes), 2)  # tras el aviso sonoro y tras responder

    def test_no_transcription_before_wake_word(self):
        transcriber = FakeTranscriber("x")
        voice = self.build([False, False], transcriber, [SPEECH] * 5)
        voice.step()
        voice.step()
        self.assertEqual(transcriber.calls, 0)
        self.assertEqual(self.speaker.chimes, 0)

    def test_false_activation_stays_silent(self):
        transcriber = FakeTranscriber("x")
        voice = self.build([True], transcriber, [SILENCE] * 100)
        voice.step()
        self.assertEqual(transcriber.calls, 0)
        self.assertEqual(self.assistant.heard, [])
        self.assertEqual(self.speaker.said, [])
        self.assertEqual(self.detector.resets, 1)

    def test_empty_transcription_stays_silent(self):
        voice = self.build([True], FakeTranscriber(""), self.spoken_frames())
        voice.step()
        self.assertEqual(self.assistant.heard, [])
        self.assertEqual(self.speaker.said, [])

    def test_error_apologizes_and_recovers(self):
        voice = self.build([True], FakeTranscriber(error=RuntimeError("x")), self.spoken_frames())
        with self.assertLogs("hermes.homevoice", level="ERROR"):
            voice.step()
        self.assertIn("Perdón", self.speaker.said[0])
        self.assertEqual(self.detector.resets, 1)

    def test_speaker_failure_does_not_escape(self):
        voice = self.build([True], FakeTranscriber("hola"), self.spoken_frames())

        def broken(_):
            raise OSError("sin bocinas")

        self.speaker.speak = broken
        with self.assertLogs("hermes.homevoice", level="ERROR"):
            voice.step()

    def test_wake_word_in_transcript_is_removed_from_the_order(self):
        voice = self.build([True], FakeTranscriber("Hermes, sacar la basura"), self.spoken_frames())
        voice.step()
        self.assertEqual(self.assistant.heard, ["sacar la basura"])

    def test_only_the_name_does_not_reach_the_assistant(self):
        voice = self.build([True], FakeTranscriber("Hermes."), self.spoken_frames())
        voice.step()
        self.assertEqual(self.assistant.heard, [])
        self.assertEqual(self.speaker.said, [])
        self.assertEqual(voice.status.snapshot()["events"][0]["outcome"], "solo_nombre")

    def test_word_containing_the_name_is_kept(self):
        self.assertEqual(strip_wake_word("Hermesito ven", "hermes"), "Hermesito ven")

    def test_status_records_a_full_conversation(self):
        voice = self.build([True], FakeTranscriber("pagar la luz"), self.spoken_frames())
        voice.step()
        snapshot = voice.status.snapshot()
        event = snapshot["events"][0]
        self.assertEqual(snapshot["state"], "escuchando")
        self.assertEqual(event["outcome"], "ok")
        self.assertEqual((event["heard"], event["reply"]), ("pagar la luz", "Listo"))
        self.assertEqual(set(event["timings"]), {"grabar", "transcribir", "pensar", "hablar", "total"})
        self.assertEqual(event["peak"], 3000)

    def test_status_explains_no_voice_detected(self):
        voice = self.build([True], FakeTranscriber("x"), [SILENCE] * 100)
        voice.step()
        event = voice.status.snapshot()["events"][0]
        self.assertEqual(event["outcome"], "sin_voz")
        self.assertEqual(event["peak"], 0)

    def test_status_records_errors(self):
        voice = self.build([True], FakeTranscriber(error=RuntimeError("x")), self.spoken_frames())
        with self.assertLogs("hermes.homevoice", level="ERROR"):
            voice.step()
        snapshot = voice.status.snapshot()
        self.assertEqual(snapshot["events"][0]["outcome"], "error")
        self.assertEqual(snapshot["state"], "escuchando")

    def test_noise_floor_adapts_only_when_listening(self):
        voice = self.build([False] * 400, FakeTranscriber(), [SPEECH] * 400)
        start = voice.noise
        for _ in range(400):
            voice.step()
        self.assertGreater(voice.noise, start)


class SequenceTranscriber:
    def __init__(self, *texts):
        self.texts = list(texts)

    def transcribe_pcm(self, pcm):
        return self.texts.pop(0) if self.texts else ""


class UnansweredQuestionTests(unittest.TestCase):
    """RF-36, RF-39, RF-65: tras una pregunta sin botones se escucha la respuesta sin palabra de activación."""

    def build(self, replies, texts, expire=None):
        self.speaker, self.flushes = FakeSpeaker(), []
        self.assistant = FakeAssistant(replies)
        self.detector = FakeDetector([True])
        self.expired = []

        def expire_question(channel):
            self.expired.append(channel)
            return expire

        frames = ([SILENCE] + [SPEECH] * 5 + [SILENCE] * 20) * 2
        return HomeVoice(
            self.detector, SequenceTranscriber(*texts), self.assistant, self.speaker, reader(frames),
            lambda: self.flushes.append(1), expire_question=expire_question,
        )

    @staticmethod
    def asking(text="¿Solo esta vez o para siempre?"):
        return SimpleNamespace(text=text, buttons=[], awaits_answer=True)

    def test_next_phrase_is_heard_without_beep_or_wake_word(self):
        voice = self.build([self.asking()], ["cancela la tarea", "solo esta vez"])
        with mock.patch("hermes.homevoice.record_utterance", wraps=record_utterance) as record:
            voice.step()
        self.assertEqual(self.speaker.chimes, 1)  # solo el de la activación
        self.assertEqual(self.assistant.heard, ["cancela la tarea", "solo esta vez"])
        self.assertEqual(self.assistant.channels, ["home", "home"])
        self.assertEqual(record.call_count, 2)
        self.assertEqual(record.call_args.args[2].start_timeout_frames, 1200)  # 120 s
        self.assertEqual(self.speaker.said, ["¿Solo esta vez o para siempre?", "Listo"])
        self.assertEqual(self.expired, [])

    def test_silence_says_the_expiry_text(self):
        voice = self.build([self.asking()], ["cancela la tarea"], expire="No cancelé nada.")
        voice.step()
        self.assertEqual(self.assistant.heard, ["cancela la tarea"])
        self.assertEqual(self.expired, ["home"])
        self.assertEqual(self.speaker.said[-1], "No cancelé nada.")

    def test_silence_without_pending_question_says_nothing(self):
        voice = self.build([self.asking()], ["cancela la tarea"], expire=None)
        voice.step()
        self.assertEqual(self.speaker.said, ["¿Solo esta vez o para siempre?"])

    def test_empty_transcription_counts_as_no_answer(self):
        voice = self.build([self.asking()], ["cancela la tarea", ""], expire="No creé la recurrente.")
        voice.step()
        self.assertEqual(self.speaker.said[-1], "No creé la recurrente.")

    def test_answer_that_asks_again_keeps_listening(self):
        voice = self.build([self.asking("¿Qué días?"), self.asking("¿Solo esta vez?")], ["a", "b"], expire="Nada.")
        voice.step()
        self.assertEqual(self.assistant.heard, ["a", "b"])
        self.assertEqual(self.expired, ["home"])

    def test_without_question_nothing_changes_and_no_expiry(self):
        voice = self.build([], ["pagar la luz"], expire="No debería decirse")
        voice.step()
        self.assertEqual(self.speaker.said, ["Listo"])
        self.assertEqual(self.expired, [])

    def test_without_expiry_hook_voice_works_as_before(self):
        voice = self.build([self.asking()], ["a"])
        voice.expire_question = None
        voice.step()
        self.assertEqual(self.speaker.said, ["¿Solo esta vez o para siempre?"])


class DetectorTests(unittest.TestCase):
    def detector(self):
        detector = WakeWordDetector.__new__(WakeWordDetector)  # Sin cargar el modelo de Vosk.
        detector.word, detector._streak = "hermes", 0
        detector._recognizer = SimpleNamespace(Reset=lambda: None)
        return detector

    def test_partial_guess_must_hold(self):
        detector = self.detector()
        results = [detector.observe(True, False) for _ in range(WAKE_CONFIRM_FRAMES)]
        self.assertEqual(results, [False] * (WAKE_CONFIRM_FRAMES - 1) + [True])

    def test_flicker_is_ignored(self):
        detector = self.detector()
        pattern = [True, False, True, True, False, True, False] * 3
        self.assertFalse(any(detector.observe(heard, False) for heard in pattern))

    def test_final_result_with_the_name_fires_at_once(self):
        self.assertTrue(self.detector().observe(True, True))

    def test_final_result_clears_the_streak(self):
        detector = self.detector()
        detector.observe(True, False)
        detector.observe(False, True)
        self.assertFalse(detector.observe(True, False))

    def test_grammar_keeps_accents_unescaped(self):
        import json
        grammar = wake_grammar("hermes")
        self.assertNotIn("\\u00", grammar)
        words = json.loads(grammar)
        self.assertEqual((words[0], words[-1]), ("hermes", "[unk]"))
        self.assertEqual(words.count("hermes"), 1)
        self.assertIn("mañana", words)
        self.assertEqual(len(words), len(set(words)))
        self.assertNotIn("ernesto", words)  # Hacía perder el nombre real.


class WakeVerificationTests(unittest.TestCase):
    build = ConversationTests.build
    spoken_frames = ConversationTests.spoken_frames

    def test_name_variants_are_accepted(self):
        for text in ("Hermes", "Hermes, apunta algo", "ermes", "Hermés.", "oye Herme", "Odilermes"):
            self.assertTrue(mentions_wake_word(text, "hermes"), text)

    def test_similar_words_are_rejected(self):
        for text in ("eres muy amable", "este mes no", "hermosa mañana", "mi hermano", "permiso", "termes",
                     "Ernesto me llamó", "las termas", ""):
            self.assertFalse(mentions_wake_word(text, "hermes"), text)

    def test_order_is_what_follows_the_name(self):
        self.assertEqual(after_wake_word("bueno, oye Hermes, ¿qué hora es?", "hermes"), "¿qué hora es?")
        self.assertEqual(after_wake_word("Hermés. Apunta pagar la luz", "hermes"), "Apunta pagar la luz")
        self.assertEqual(after_wake_word("Hermes.", "hermes"), "")
        self.assertIsNone(after_wake_word("y entonces le dije que sí", "hermes"))

    def run_voice(self, heard, fires=(False, False, True)):
        transcriber = FakeTranscriber(heard)
        voice = self.build(list(fires), transcriber, [SPEECH] * 2 + [SILENCE] + self.spoken_frames(), verify=True)
        for _ in fires:
            voice.step()
        return voice, transcriber

    def test_conversation_without_the_name_gets_no_reply(self):
        with self.assertLogs("hermes.homevoice", level="INFO"):
            voice, _ = self.run_voice("y entonces le dije que mañana pagamos la luz")
        self.assertEqual(self.assistant.heard, [])
        self.assertEqual(self.speaker.said, [])
        event = voice.status.snapshot()["events"][0]
        self.assertEqual(event["outcome"], "descartada")
        self.assertEqual(voice.status.snapshot()["state"], "escuchando")

    def test_name_before_the_beep_is_heard_with_the_order(self):
        _, transcriber = self.run_voice("Hermes. Pagar la luz")
        self.assertEqual(self.assistant.heard, ["Pagar la luz"])
        self.assertEqual(self.speaker.said, ["Listo"])
        lead = 2 * len(SPEECH) + len(SILENCE)
        self.assertEqual(transcriber.audio[0][:lead], b"".join([SPEECH, SPEECH, SILENCE]))  # Audio previo primero.

    def test_only_the_name_is_reported(self):
        voice, _ = self.run_voice("Hermes.")
        self.assertEqual(self.assistant.heard, [])
        self.assertEqual(voice.status.snapshot()["events"][0]["outcome"], "solo_nombre")

    def test_lead_window_is_limited(self):
        transcriber = FakeTranscriber("Hermes, hola")
        quiet = array("h", [400, -400] * (FRAME_SAMPLES // 2)).tobytes()  # Charla de fondo: no sube tanto el umbral.
        voice = self.build([False] * 40 + [True], transcriber, [quiet] * 41 + self.spoken_frames(), verify=True)
        for _ in range(41):
            voice.step()
        self.assertEqual(len(transcriber.audio[0]), 20 * len(quiet) + 5 * len(SPEECH) + 8 * len(SILENCE))

    def test_without_verification_only_the_order_is_transcribed(self):
        transcriber = FakeTranscriber("hola")
        voice = self.build([False, True], transcriber, [SPEECH] * 2 + self.spoken_frames())
        voice.step()
        voice.step()
        self.assertEqual(self.assistant.heard, ["hola"])
        self.assertEqual(len(transcriber.audio[0]), 5 * len(SPEECH) + 8 * len(SILENCE))


class PauseLoopTests(unittest.TestCase):
    def test_waits_while_paused_and_resumes_listening(self):
        status, stop = VoiceStatus(), threading.Event()
        status.set_paused(True)
        states = []
        stop.wait = lambda _seconds: (states.append(status.snapshot()["state"]), status.set_paused(False))
        wait_while_paused(status, stop)
        self.assertEqual(states, ["pausada"])
        self.assertEqual(status.snapshot()["state"], "escuchando")

    def test_returns_at_once_when_not_paused(self):
        status = VoiceStatus()
        status.set_state("escuchando")
        wait_while_paused(status, threading.Event())
        self.assertEqual(status.snapshot()["state"], "escuchando")

    def test_stop_ends_the_pause(self):
        status, stop = VoiceStatus(), threading.Event()
        status.set_paused(True)
        stop.set()
        wait_while_paused(status, stop)
        self.assertTrue(status.paused)


if __name__ == "__main__":
    unittest.main()
