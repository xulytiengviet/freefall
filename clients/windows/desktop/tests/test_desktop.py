"""No microphone, desktop, paid endpoint, or persistent key is needed by these tests."""

from __future__ import annotations

import base64
import ctypes as c
import io
import json
import os
import tempfile
import time
import unittest
import wave
import zipfile
import zlib
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

import build
from freefall_vn import api, setup
from freefall_vn.native import Windows, rgb_from_dib
from freefall_vn.session import MAX_AGE, Rect, Review, Shot, Suggestion, UserError, Window, parse_reply
from freefall_vn.sound import Sound

WINDOW = Window(23, 31, 42, "notepad.exe", "Tài liệu mẫu")
AREA = Rect(-640, 10, 300, 180)
DATA = bytes([100, 100, 110]) * (300 * 180 - 1) + bytes(3)
POINT = Suggestion("click", "Bấm vào ô tìm kiếm.", 500, 500)


def frame():
    return Shot(WINDOW, AREA, DATA)


class GuardTests(unittest.TestCase):
    def test_clean_answer_and_allowed_actions(self):
        self.assertEqual(parse_reply('{"action":"answer","answer":"Đang mở."}', False).answer, "Đang mở.")
        for action in ("move", "up", "down", "click"):
            obj = dict(action=action, answer="OK", x=300, y=400)
            self.assertEqual(parse_reply(json.dumps(obj), True).spot(400, 300), (120, 120))

    def test_reject_untrusted_plans(self):
        good = dict(action="click", answer="OK", x=0, y=0)
        variants = [
            dict(good, action="type"),
            dict(good, action="open"),
            dict(good, action="double"),
            dict(good, command="extra"),
            dict(good, action="answer"),
            dict(good, x=True),
            dict(good, y=-1),
            dict(good, x=1001),
            dict(good, y=0.2),
            dict(good, x=None),
            dict(good, answer="\u202estr"),
            dict(good, answer=""),
            [good, good],
            [],
            "click 0 0",
        ]
        for item in variants:
            with self.subTest(item=item), self.assertRaises(UserError):
                parse_reply(json.dumps(item), True)
        with self.assertRaises(UserError):
            parse_reply(json.dumps(good), False)
        with self.assertRaises(UserError):
            parse_reply('{"action":"answer","answer":"a","answer":"b"}', True)

    def test_physical_position_secondary_display(self):
        self.assertEqual(Review(frame(), POINT).verify(frame()), (-490, 100))
        self.assertEqual(Rect(0, 0, 3840, 2160).fitted(), (1600, 900))

    def test_aged_stale_occluded_reordered(self):
        original = frame()
        review = Review(original, POINT)
        for other in (
            replace(original, window=replace(WINDOW, birth=43)),
            replace(original, window=replace(WINDOW, title="New tab")),
            replace(original, rect=replace(AREA, top=0)),
            replace(original, rgb=DATA[::-1]),
        ):
            with self.assertRaises(UserError):
                review.verify(other)
        with self.assertRaises(UserError):
            Review(replace(original, taken=time.monotonic() - MAX_AGE - 1), POINT).verify(frame())

    def test_blinking_caret_allowed_only_away_from_target(self):
        review = Review(frame(), POINT)
        for index in (0, (90 * 300 + 149) * 3):
            data = bytearray(DATA)
            data[index] ^= 255
            changed = replace(frame(), rgb=bytes(data))
            if index:
                with self.assertRaises(UserError):
                    review.verify(changed)
            else:
                self.assertEqual(review.verify(changed), (-490, 100))

    def test_exclusions_and_blank_frames(self):
        for exe in ("KeePassXC.exe", "powershell.EXE", "1Password.exe", "CredentialUIBroker.exe", "consent.exe"):
            with self.assertRaises(UserError):
                replace(frame(), window=replace(WINDOW, exe=exe))
        with self.assertRaises(UserError):
            replace(frame(), rgb=bytes(len(DATA)))
        with self.assertRaises(UserError):
            Rect(0, 0, 12000, 9000).fitted()

    def test_dib_and_png_pixels(self):
        self.assertEqual(rgb_from_dib(b"\x40\x20\x10\xff"), b"\x10\x20\x40")
        data = base64.b64decode(frame().data_url().split(",")[1])
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(data[37:41], b"IDAT")
        size = int.from_bytes(data[33:37], "big")
        rows = zlib.decompress(data[41 : 41 + size])
        self.assertEqual(b"".join(rows[i + 1 : i + 901] for i in range(0, len(rows), 901)), DATA)

    def fake_win(self):
        win = Windows.__new__(Windows)
        win.ui = Mock()
        win.input = Mock()
        win.ui.GetForegroundWindow.return_value = WINDOW.handle
        win.ui.GetAncestor.return_value = WINDOW.handle
        win.ui.GetAsyncKeyState.return_value = 0
        win.bounds = Mock(return_value=AREA)
        win._cursor = Mock(side_effect=[(0, 0), (-490, 100)])
        return win

    def test_checked_single_click_and_scroll(self):
        for action in ("click", "move", "down", "up"):
            win = self.fake_win()
            win.perform(Review(frame(), replace(POINT, action=action)), frame(), (0, 0))
            self.assertEqual(win.input._dispatch.call_count, int(action == "click"))
            self.assertEqual(win.input.post.call_count, 2 if action in ("up", "down") else 1)

    def test_focus_change_mouse_move_or_held_key_veto(self):
        for method, values in (
            ("GetForegroundWindow", [77]),
            ("GetForegroundWindow", [23, 77]),
            ("GetAncestor", [5]),
            ("GetAsyncKeyState", [0x8000]),
        ):
            win = self.fake_win()
            getattr(win.ui, method).side_effect = values
            with self.assertRaises(UserError):
                win.perform(Review(frame(), POINT), frame(), (0, 0))
            win.input._dispatch.assert_not_called()
        win = self.fake_win()
        with self.assertRaises(UserError):
            win.perform(Review(frame(), POINT), frame(), (100, 100))
        win.input.post.assert_not_called()


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.api = api.DeepSeek("non-secret-test-value")
        mock = patch("freefall_vn.api.http.client.HTTPSConnection")
        self.host = mock.start()
        self.addCleanup(mock.stop)
        self.conn = self.host.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def body(self, obj):
        self.response.read.return_value = json.dumps(obj).encode()

    def model(self, obj):
        self.body({"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(obj)}}]})

    def request(self):
        call = self.conn.request.call_args
        self.assertEqual(self.host.call_args.args[0], "api.deepseek.com")
        self.assertEqual(call.kwargs["headers"]["authorization"], "Bearer non-secret-test-value")
        self.conn.close.assert_called()
        return call.args[1], call.kwargs["body"]

    def test_key_ping_has_no_payload(self):
        self.body({"data": [{"id": "deepseek-flash"}]})
        self.assertIn("hợp lệ", self.api.check())
        self.assertEqual(self.request(), ("/models", None))

    def test_asr_wav_upload(self):
        pcm = bytes(32000)
        self.body({"text": "  Trỏ vào đây. "})
        self.assertEqual(self.api.transcribe(pcm), "Trỏ vào đây.")
        path, body = self.request()
        self.assertEqual(path, "/v1/tools/asr")
        self.assertIn(b'name="file"; filename="voice.wav"', body)
        with wave.open(io.BytesIO(body[body.index(b"RIFF") :])) as audio:
            self.assertEqual((audio.getframerate(), audio.getnchannels(), audio.getsampwidth()), (16000, 1, 2))
            self.assertEqual(audio.readframes(16000), pcm)

    def test_limits_no_network(self):
        for raw in (b"", bytes(7998), bytes(90001), bytes(25 * 32000 + 2)):
            with self.assertRaises(UserError):
                self.api.transcribe(raw)
        with self.assertRaises(UserError):
            self.api.ask(" ", None)
        with self.assertRaises(UserError):
            self.api.ask("Hỏi", replace(frame(), taken=time.monotonic() - MAX_AGE - 1))
        with self.assertRaises(UserError):
            api.DeepSeek("invalid\r\nheader")
        self.host.assert_not_called()

    def test_image_payload_uses_freefall_grid_and_explicit_task(self):
        self.model(vars(POINT))
        photo = frame()
        self.assertEqual(self.api.ask("Bấm vào ô tìm kiếm", photo), POINT)
        path, raw = self.request()
        req = json.loads(raw)
        self.assertEqual(path, "/chat/completions")
        self.assertNotIn(WINDOW.title, raw.decode())
        self.assertEqual(req["model"], "deepseek-flash")
        self.assertEqual(req["thinking"], {"type": "disabled"})
        self.assertEqual(req["response_format"], {"type": "json_object"})
        self.assertFalse(req["stream"])
        self.assertNotIn("stream_options", req)
        parts = req["messages"][-1]["content"]
        self.assertEqual(parts[0]["image_url"]["url"], photo.data_url())
        self.assertEqual(parts[1]["text"], "Bấm vào ô tìm kiếm")

    def test_no_image_no_action(self):
        self.model(vars(POINT))
        with self.assertRaises(UserError):
            self.api.ask("Chỉ hỏi", None)
        self.assertNotIn(b"image_url", self.request()[1])

    def test_vietnamese_voice_and_pcm(self):
        self.response.read.return_value = bytes(5200)
        self.response.getheader.return_value = "audio/pcm"
        with wave.open(io.BytesIO(self.api.speak("Xin chào", "tide"))) as audio:
            self.assertEqual(audio.getframerate(), 24000)
        path, body = self.request()
        self.assertEqual(path, "/v1/tools/tts")
        self.assertEqual(json.loads(body), {"voice_id": "tide", "text": "Xin chào", "format": "pcm"})

    def test_http_errors_and_redirect_never_echo(self):
        for status in (302, 401, 402, 429, 503):
            self.response.status = status
            self.response.read.return_value = b"non-secret-test-value"
            with self.assertRaises(UserError) as err:
                self.api.check()
            self.assertNotIn("non-secret-test-value", str(err.exception))
        self.assertEqual(self.host.call_count, 5)
        self.response.read.assert_not_called()

    def test_bad_reply_and_socket_failure(self):
        self.response.read.return_value = b"not-json"
        with self.assertRaises(UserError):
            self.api.ask("hi", None)
        self.body({"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]})
        with self.assertRaises(UserError):
            self.api.ask("hi", None)
        self.conn.request.side_effect = TimeoutError()
        with self.assertRaises(UserError):
            self.api.check()
        self.conn.close.assert_called()


class RuntimeTests(unittest.TestCase):
    def test_sound_failure_returns_buffer(self):
        sound = Sound.__new__(Sound)
        sound.handle = c.c_void_p(13)
        sound.header = Mock()
        sound.prepared = False
        sound.buffer = b""
        sound.mm = Mock()
        sound.mm.waveInReset.return_value = 0
        self.assertEqual(sound.finish(discard=True), b"")
        self.assertIsNone(sound.handle.value)
        sound.mm.waveInReset.assert_called_once()
        sound.mm.waveInClose.assert_called_once()

    def test_package_round_trip_and_user_files_survive_uninstall(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            first = build.build(folder).read_bytes()
            package = build.build(folder)
            self.assertEqual(first, package.read_bytes())
            with zipfile.ZipFile(package) as z:
                self.assertEqual(set(z.namelist()), {"Cai-dat.cmd", "FreefallVN.pyz", "Huong-dan.txt", "LICENSE.txt"})
                self.assertNotIn(b"\n", z.read("Cai-dat.cmd").replace(b"\r\n", b""))
                self.assertEqual(z.read(setup.APP), (folder / setup.APP).read_bytes())
            dest = folder / "User Space" / "Freefall VN"
            with patch.object(setup, "shortcuts") as shortcuts, patch.object(setup.credentials, "save") as forget:
                setup.install(folder / setup.APP, dest, Path(os.sys.executable), launch=False)
                self.assertEqual((dest / setup.APP).read_bytes(), (folder / setup.APP).read_bytes())
                user_file = dest / "mine"
                user_file.write_text("unrelated")
                setup.uninstall(dest, Path(os.sys.executable))
                self.assertEqual(user_file.read_text(), "unrelated")
                self.assertFalse((dest / setup.APP).exists())
                forget.assert_called_once_with("")
                self.assertEqual(shortcuts.call_count, 2)
