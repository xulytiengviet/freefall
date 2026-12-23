"""Small in-memory WinMM recorder and player, no audio files or background listener."""

import ctypes as c
from ctypes import wintypes as w

from .api import RATE, SECONDS
from .session import UserError


class WaveFormat(c.Structure):
    _pack_ = 1
    _fields_ = [
        ("format", w.WORD),
        ("channels", w.WORD),
        ("sample_rate", w.DWORD),
        ("byte_rate", w.DWORD),
        ("align", w.WORD),
        ("bits", w.WORD),
        ("extra", w.WORD),
    ]


class WaveHeader(c.Structure):
    _fields_ = [
        ("data", c.c_void_p),
        ("length", w.DWORD),
        ("recorded", w.DWORD),
        ("user", c.c_size_t),
        ("flags", w.DWORD),
        ("loops", w.DWORD),
        ("next", c.c_void_p),
        ("reserved", c.c_size_t),
    ]


class Sound:
    def __init__(self):
        self.mm = mm = c.WinDLL("winmm", use_last_error=True)
        mm.waveInOpen.argtypes = [
            c.POINTER(w.HANDLE),
            w.UINT,
            c.POINTER(WaveFormat),
            c.c_size_t,
            c.c_size_t,
            w.DWORD,
        ]
        for name in ("waveInReset", "waveInClose", "waveInStart", "waveInStop"):
            getattr(mm, name).argtypes = [w.HANDLE]
        for name in ("waveInPrepareHeader", "waveInAddBuffer", "waveInUnprepareHeader"):
            getattr(mm, name).argtypes = [w.HANDLE, c.POINTER(WaveHeader), w.UINT]
        mm.PlaySoundW.argtypes = [c.c_void_p, w.HMODULE, w.DWORD]
        self.handle = w.HANDLE()
        self.prepared = False
        self.playing = None

    def play(self, wav):
        self.quiet()
        self.playing = c.create_string_buffer(wav)
        # SND_MEMORY | SND_ASYNC | SND_NODEFAULT. Keep the buffer until stopped.
        if not self.mm.PlaySoundW(self.playing, None, 7):
            raise UserError("Không phát được âm thanh. Kiểm tra thiết bị đầu ra.")

    def quiet(self):
        if self.playing is not None:
            self.mm.PlaySoundW(None, None, 0)
            self.playing = None

    def start(self):
        self.quiet()
        if self.handle.value:
            raise UserError("Mic đang được dùng.")
        fmt = WaveFormat(1, 1, RATE, RATE * 2, 2, 16, 0)
        device = w.HANDLE()
        if self.mm.waveInOpen(c.byref(device), 0xFFFFFFFF, c.byref(fmt), 0, 0, 0):
            raise UserError("Không mở được mic. Chọn mic mặc định và cấp quyền cho ứng dụng máy tính trong Windows.")
        self.handle = device
        self.buffer = c.create_string_buffer(RATE * SECONDS * 2)
        self.header = WaveHeader(c.addressof(self.buffer), len(self.buffer))
        args = (device, c.byref(self.header), c.sizeof(self.header))
        self.prepared = self.mm.waveInPrepareHeader(*args) == 0
        if not self.prepared or self.mm.waveInAddBuffer(*args) or self.mm.waveInStart(device):
            self.finish(discard=True)
            raise UserError("Không ghi được âm thanh. Kiểm tra lại mic mặc định.")

    def finish(self, discard=False):
        if not self.handle.value:
            return b""
        mm, device = self.mm, self.handle
        mm.waveInStop(device)
        result = mm.waveInReset(device)
        if self.prepared and mm.waveInUnprepareHeader(device, c.byref(self.header), c.sizeof(self.header)):
            # Keep the native buffer alive even on a faulty driver.
            raise UserError("Mic chưa dừng được. Đóng Freefall và kiểm tra lại thiết bị.")
        self.prepared = False
        mm.waveInClose(device)
        self.handle = w.HANDLE()
        pcm = b"" if discard or result else self.buffer[: self.header.recorded]
        self.header = self.buffer = None
        return pcm
