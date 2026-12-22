import unittest
from types import SimpleNamespace
from unittest.mock import patch

from controller import audio
from controller import precision as p


class ScrollTests(unittest.TestCase):
    def setUp(self):
        sleep = patch.object(p.time, "sleep")
        sleep.start()
        self.addCleanup(sleep.stop)
        self.steps = []

    def drive(self, command, views, success=True):
        seq = iter(views)

        def act(command):
            self.steps.append(command)
            return success

        return p.precision("sample", p.parse_scroll(command), act, lambda *args: next(seq))

    def test_down_stops_first_visible(self):
        self.assertTrue(
            self.drive(
                "move down until line fifteen is visible",
                [("w", i, i + 5, 80) for i in (1, 4, 7, 10)],
            )
        )
        self.assertEqual(self.steps, ["scroll down 1"] * 3)

    def test_up(self):
        self.drive("scroll up to line 15", [("w", 16, 21, 80), ("w", 13, 18, 80)])
        self.assertEqual(self.steps, ["scroll up 1"])

    def test_visible(self):
        self.drive("scroll to line 15", [("w", 10, 15, 80)])
        self.assertFalse(self.steps)

    def test_stalled(self):
        with self.assertRaisesRegex(RuntimeError, "progress"):
            self.drive("scroll to line 15", [("w", 1, 6, 80)] * 2)
        self.assertEqual(len(self.steps), 1)

    def test_changed_window(self):
        with self.assertRaisesRegex(RuntimeError, "changed"):
            self.drive("scroll to line 15", [("a", 1, 6, 80), ("b", 4, 9, 80)])

    def test_invalid_or_missing_line(self):
        for view in [("w", 1, 6, 7), ("w", 4, 1, 40)]:
            with self.assertRaises(RuntimeError):
                self.drive("scroll to line 15", [view])
        self.assertFalse(self.steps)

    def test_refusal(self):
        with self.assertRaisesRegex(RuntimeError, "stopped"):
            self.drive("scroll down", [], False)

    def test_named_target(self):
        self.drive("scroll until Summary is visible", [("w", 0, 0, 0), ("w", 10, 1, 0)])
        self.assertEqual(self.steps, ["scroll down 1"])

    def test_repeated_phrase(self):
        self.assertEqual(p.repeated_line("Scroll to line 15, scroll to line fifteen").target, "15")
        for text in [
            "Stop, scroll to line 15, scroll to line 15",
            "scroll to line 2, scroll to line 15",
        ]:
            self.assertIsNone(p.repeated_line(text))

    def test_no_command(self):
        for text in ["", "[BLANK_AUDIO]", "scroll to line 0", "scroll down 500 times", "send mail"]:
            self.assertIsNone(p.parse_scroll(text))

    def test_limit(self):
        with self.assertRaisesRegex(RuntimeError, "limit"):
            self.drive("scroll to line 500", [("w", i, i + 5, 600) for i in range(1, 32)])
        self.assertEqual(len(self.steps), 30)


class BufferTests(unittest.TestCase):
    def test_delayed_delivery(self):
        class Stream:
            active = True

            def __init__(self, **options):
                self.cb = options["callback"]

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def deliver(self, _):
                try:
                    self.cb(bytes(next(sizes)), 0, None, False)
                except StopIteration:
                    self.active = False

        stream = Stream(callback=None)
        device = SimpleNamespace(CallbackStop=StopIteration)
        for complete in (False, True):
            stream.active = True
            sizes = iter([19200 * 84] + ([19200 * 116] if complete else []))
            with (
                patch.object(audio, "ctypes"),
                patch.object(audio, "threading"),
                patch.object(audio, "prep", len),
                patch.object(audio.time, "monotonic", side_effect=[0, 12, 21]),
                patch.object(audio.time, "sleep", stream.deliver),
            ):

                def open_stream(**options):
                    stream.cb = options["callback"]
                    return stream

                device.RawInputStream = open_stream
                if complete:
                    self.assertEqual(audio.capture(device, 0), 3840000)
                else:
                    with self.assertRaisesRegex(RuntimeError, "Incomplete microphone"):
                        audio.capture(device, 0)

    def test_twenty_seconds(self):
        class Stop(Exception):
            pass

        class Stream:
            active = False

            def __init__(self, **options):
                self.options = options

            def __enter__(self):
                for i in range(201):
                    try:
                        self.options["callback"](bytes(19200), 4800, None, False)
                    except Stop:
                        self.blocks = i + 1
                        return self
                raise AssertionError("buffer did not stop")

            def __exit__(self, *args):
                pass

        device = SimpleNamespace(RawInputStream=Stream, CallbackStop=Stop)
        with (
            patch.object(audio, "ctypes"),
            patch.object(audio, "threading"),
            patch.object(audio, "prep", len),
        ):
            self.assertEqual(audio.capture(device, 0), 48000 * 2 * 2 * 20)

    def test_invalid_stereo_data(self):
        with self.assertRaises(ValueError):
            audio.prep(b"123")


class SpeechTests(unittest.TestCase):
    def test_duplicate(self):
        for text in [
            "Scroll to line 15 scroll to line 15",
            "Scroll to line fifteen. Scroll to line 15 scroll to line fifteen",
        ]:
            self.assertEqual(p.repeated_line(text), p.Request("line", "15"))
        for text in [
            "scroll to line 15 scroll to line 16",
            "stop scroll to line 15 scroll to line 15",
            "scroll to line 15 scroll to line 15 cancel",
        ]:
            self.assertIsNone(p.repeated_line(text))

    def test_silence_and_click(self):
        self.assertIsNone(audio.speech_bounds([-80] * 100 + [-8] + [-80] * 100))
        self.assertIsNone(audio.speech_bounds([-45] * 600))

    def test_speech_padding_and_pause(self):
        quiet = [-80] * 100
        speech = [-20] * 20
        self.assertEqual(audio.speech_bounds(quiet + speech + quiet + speech + quiet), (89, 251))
