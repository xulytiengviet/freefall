"""Real Windows APIs, limited to our own synthetic window and a random test credential."""

import ctypes as c
import os
import subprocess
import sys
import time
import unittest
import uuid
from ctypes import wintypes as w
from unittest.mock import patch

from freefall_vn import credentials
from freefall_vn.native import Windows, bind
from freefall_vn.sound import WaveFormat, WaveHeader


@unittest.skipUnless(os.name == "nt", "Windows device APIs")
class DeviceTests(unittest.TestCase):
    def test_capture_only_child_window(self):
        service = Windows()
        self.addCleanup(service.close)
        find = bind(service.ui, "FindWindowW", w.HWND, w.LPCWSTR, w.LPCWSTR)
        title = "Freefall-vn-" + uuid.uuid4().hex
        child_code = """
import sys, tkinter as tk
root = tk.Tk()
root.title(sys.argv[1])
root.geometry("380x204+60+60")
tk.Label(root, text="Freefall test", bg="#118877", fg="white").pack(fill="both", expand=True)
root.after(12000, root.destroy)
root.mainloop()
"""
        with subprocess.Popen([sys.executable, "-I", "-S", "-c", child_code, title]) as child:
            try:
                for _ in range(80):
                    hwnd = find(None, title)
                    if hwnd and service.ui.IsWindowVisible(hwnd):
                        break
                    time.sleep(0.1)
                self.assertTrue(hwnd)
                time.sleep(0.3)
                win = service.identify(hwnd)
                self.assertEqual(win.pid, child.pid)
                shot = service.capture(win)
                self.assertTrue(shot.data_url().startswith("data:image/png;base64,"))
                self.assertEqual(len(shot.rgb), shot.rect.width * shot.rect.height * 3)
            finally:
                child.terminate()

    def test_wave_layout(self):
        self.assertEqual(c.sizeof(WaveFormat), 18)
        self.assertEqual(c.sizeof(WaveHeader), 48 if c.sizeof(c.c_void_p) == 8 else 32)

    def test_disposable_credential_roundtrip(self):
        target = "Freefall.VN/CI-" + uuid.uuid4().hex
        with patch.object(credentials, "TARGET", target):
            self.assertEqual(credentials.read(), "")
            try:
                credentials.save("offline-fixture")
                self.assertEqual(credentials.read(), "offline-fixture")
            finally:
                credentials.save("")
            self.assertEqual(credentials.read(), "")
