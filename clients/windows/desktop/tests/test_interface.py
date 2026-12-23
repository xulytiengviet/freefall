"""Exercise a real Tk event loop with fake audio, window and provider objects."""

from __future__ import annotations

import os
import threading
import time
import tkinter as tk
import unittest
from dataclasses import replace
from unittest.mock import Mock, patch

from freefall_vn.app import App
from freefall_vn.session import Rect, Shot, Suggestion, Window


@unittest.skipUnless(os.name == "nt" or os.getenv("DISPLAY"), "needs Tk display")
class GuiTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.win, self.api, self.vault = Mock(), Mock(), Mock()
        self.window = Window(123, 808, 42, "notepad.exe", "Tài liệu mẫu")
        self.image = Shot(self.window, Rect(2, 2, 240, 150), b"\x10\x20\x30" * 18000 + b"\xff" * 54000)
        self.win.windows.return_value = [self.window]
        self.win.escape.return_value = False
        self.win.sound.finish.return_value = bytes(16000)
        self.win.capture.return_value = self.image
        self.vault.read.return_value = "offline-only"
        self.api.transcribe.return_value = "Bấm vào ô tìm kiếm."
        self.api.ask.return_value = Suggestion("click", "Ô tìm kiếm.", 350, 900)
        self.api.speak.return_value = b"wav"
        mock = patch("freefall_vn.app.DeepSeek", return_value=self.api)
        mock.start()
        self.addCleanup(mock.stop)
        self.errors = []
        self.root.report_callback_exception = lambda kind, exc, tb: self.errors.append(exc)
        self.app = App(self.root, self.win, self.vault)
        self.root.update()

    def tearDown(self):
        self.app.close()
        self.assertEqual(self.errors, [])

    def flush(self):
        deadline = time.monotonic() + 3
        while self.app.busy and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.007)
        self.root.update()
        self.assertFalse(self.app.busy, self.errors)

    def choose(self):
        self.app.selector.current(1)
        self.app.select()
        self.flush()
        self.app.consent.invoke()

    def propose(self):
        self.choose()
        self.app.mic.invoke()
        self.app.mic.invoke()
        self.flush()
        self.assertIsNotNone(self.app.review)
        self.win.perform.assert_not_called()

    def test_audio_to_single_confirmed_action(self):
        self.propose()
        self.api.transcribe.assert_called_once()
        self.api.ask.assert_called_once_with("Bấm vào ô tìm kiếm.", self.image)
        self.assertIsNotNone(self.app.preview.zoom)
        self.app.listen.invoke()
        self.flush()
        self.api.speak.assert_called_once_with("Ô tìm kiếm.", "stella")
        self.win.sound.play.assert_called_once_with(b"wav")
        self.app.confirm.invoke()
        self.app.confirm.invoke()
        self.flush()
        self.win.perform.assert_called_once()
        self.assertIsNone(self.app.shot)
        self.assertIsNone(self.app.review)

    def test_consent_precedes_voice_and_network(self):
        self.app.task.insert("1.0", "Câu hỏi")
        self.app.send()
        self.app.microphone()
        self.win.sound.start.assert_not_called()
        self.api.ask.assert_not_called()
        self.win.capture.assert_not_called()
        self.app.consent.invoke()
        self.api.ask.return_value = Suggestion("answer", "Đã hiểu.")
        self.app.send()
        self.flush()
        self.api.ask.assert_called_once_with("Câu hỏi", None)
        self.assertIsNone(self.app.review)

    def test_escape_during_transcription_stops_followup(self):
        self.choose()
        release = threading.Event()
        self.api.transcribe.side_effect = lambda _: release.wait(2) and "Không gửi"
        self.app.microphone()
        self.app.microphone()
        self.app.cancel()
        release.set()
        self.root.after(160, self.root.quit)
        self.root.mainloop()
        self.api.ask.assert_not_called()
        self.win.perform.assert_not_called()

    def test_no_use_of_older_image_when_capture_fails(self):
        self.choose()
        self.win.capture.side_effect = OSError()
        self.app.select()
        self.flush()
        self.assertIsNone(self.app.shot)
        self.app.task.insert("1.0", "Bấm vào ô tìm kiếm.")
        self.app.send()
        self.api.ask.assert_not_called()

    def test_cancel_during_recheck(self):
        self.propose()
        self.app.confirm.invoke()
        self.app.cancel()
        self.root.after(330, self.root.quit)
        self.root.mainloop()
        self.win.perform.assert_not_called()
        self.assertIsNone(self.app.review)

    def test_edit_task_invalidates_review(self):
        self.propose()
        self.app.task.insert("end", " Đợi đã.")
        self.root.update()
        self.assertIsNone(self.app.review)
        self.app.confirm.invoke()
        self.win.perform.assert_not_called()

    def test_expired_image_requires_new_local_preview(self):
        self.choose()
        self.app.shot = replace(self.image, taken=time.monotonic() - 100)
        self.app.microphone()
        self.win.sound.start.assert_not_called()

    def test_api_dialog_masks_key_and_closes(self):
        self.app.configure()
        top = self.app.settings
        children = top.winfo_children()[0].winfo_children()
        key = next(c for c in children if isinstance(c, tk.Entry))
        self.assertTrue(key.cget("show"))
        self.assertEqual(key.get(), "offline-only")
        top.event_generate("<Escape>")
        self.root.update()
        self.assertIsNone(self.app.settings)
        self.vault.save.assert_not_called()
