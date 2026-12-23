"""Win32 client-area capture, identity checks and one reviewed pointer gesture."""

from __future__ import annotations

import ctypes as c
import os
import threading
from contextlib import ExitStack, contextmanager
from ctypes import wintypes as w
from pathlib import PureWindowsPath

from freefall._win32 import ensure_dpi_aware
from freefall.act.events import OSEvent
from freefall.act.windows import MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP, WindowsBackend, _mouse_input

from .session import ACTIONS, Rect, Shot, UserError, Window
from .sound import Sound

PTR = c.c_void_p
GET_WINDOW_ROOT = 2
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PW_CLIENTONLY = 1
PW_RENDERFULLCONTENT = 2
WM_HOTKEY = 0x312


class BitmapInfo(c.Structure):
    _fields_ = [
        ("size", w.DWORD),
        ("width", w.LONG),
        ("height", w.LONG),
        ("planes", w.WORD),
        ("bits", w.WORD),
        ("compression", w.DWORD),
        ("image_size", w.DWORD),
        ("x", w.LONG),
        ("y", w.LONG),
        ("used", w.DWORD),
        ("important", w.DWORD),
        ("rgb", w.DWORD),
    ]


def bind(lib, name, result, *args):
    f = getattr(lib, name)
    f.argtypes, f.restype = list(args), result
    return f


def check(ok):
    if not ok:
        raise UserError("Không thể truy cập cửa sổ này. Chọn một cửa sổ bình thường đang mở.")


def rgb_from_dib(pixels):
    rgb = bytearray(len(pixels) // 4 * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = pixels[2::4], pixels[1::4], pixels[::4]
    return bytes(rgb)


class Windows:
    def __init__(self):
        ensure_dpi_aware()
        self.input = WindowsBackend()
        self.sound = Sound()
        self.enum_type = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
        self.ui = u = c.WinDLL("user32", use_last_error=True)
        self.k = k = c.WinDLL("kernel32", use_last_error=True)
        self.g = g = c.WinDLL("gdi32", use_last_error=True)
        bind(k, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
        bind(k, "GetProcessTimes", w.BOOL, w.HANDLE, PTR, PTR, PTR, PTR)
        bind(k, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, PTR)
        bind(k, "CloseHandle", w.BOOL, w.HANDLE)
        bind(u, "EnumWindows", w.BOOL, self.enum_type, w.LPARAM)
        bind(u, "GetWindowTextW", c.c_int, w.HWND, w.LPWSTR, c.c_int)
        bind(u, "GetWindowThreadProcessId", w.DWORD, w.HWND, PTR)
        for name in ("IsWindowVisible", "IsIconic", "IsHungAppWindow", "SetForegroundWindow"):
            bind(u, name, w.BOOL, w.HWND)
        bind(u, "GetForegroundWindow", w.HWND)
        bind(u, "GetClientRect", w.BOOL, w.HWND, PTR)
        bind(u, "ClientToScreen", w.BOOL, w.HWND, PTR)
        bind(u, "GetCursorPos", w.BOOL, PTR)
        bind(u, "GetAsyncKeyState", c.c_short, c.c_int)
        bind(u, "WindowFromPoint", w.HWND, w.POINT)
        bind(u, "GetAncestor", w.HWND, w.HWND, w.UINT)
        bind(u, "GetDC", w.HDC, w.HWND)
        bind(u, "ReleaseDC", c.c_int, w.HWND, w.HDC)
        bind(u, "PrintWindow", w.BOOL, w.HWND, w.HDC, w.UINT)
        bind(u, "RegisterHotKey", w.BOOL, w.HWND, c.c_int, w.UINT, w.UINT)
        bind(u, "UnregisterHotKey", w.BOOL, w.HWND, c.c_int)
        bind(u, "PeekMessageW", w.BOOL, PTR, w.HWND, w.UINT, w.UINT, w.UINT)
        bind(g, "CreateCompatibleDC", w.HDC, w.HDC)
        bind(g, "CreateCompatibleBitmap", PTR, w.HDC, c.c_int, c.c_int)
        bind(g, "CreateDIBSection", PTR, w.HDC, PTR, w.UINT, PTR, w.HANDLE, w.DWORD)
        bind(g, "SelectObject", PTR, w.HDC, PTR)
        bind(g, "DeleteObject", w.BOOL, PTR)
        bind(g, "DeleteDC", w.BOOL, w.HDC)
        bind(g, "SetStretchBltMode", c.c_int, w.HDC, c.c_int)
        bind(g, "SetBrushOrgEx", w.BOOL, w.HDC, c.c_int, c.c_int, PTR)
        bind(g, "StretchBlt", w.BOOL, w.HDC, *([c.c_int] * 4), w.HDC, *([c.c_int] * 4), w.DWORD)
        bind(g, "PatBlt", w.BOOL, w.HDC, c.c_int, c.c_int, c.c_int, c.c_int, w.DWORD)
        self.cloaked = bind(c.WinDLL("dwmapi"), "DwmGetWindowAttribute", c.c_long, w.HWND, w.DWORD, PTR, w.DWORD)
        self.quit = threading.Event()

    def identify(self, hwnd):
        u, k = self.ui, self.k
        check(u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd) and not u.IsHungAppWindow(hwnd))
        pid = w.DWORD()
        check(u.GetWindowThreadProcessId(hwnd, c.byref(pid)) and pid.value != os.getpid())
        name = c.create_unicode_buffer(1024)
        check(u.GetWindowTextW(hwnd, name, len(name)))
        cloaked = w.DWORD()
        check(not (self.cloaked(hwnd, 14, c.byref(cloaked), 4) == 0 and cloaked.value))
        proc = k.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        check(proc)
        try:
            times = [c.c_uint64() for _ in range(4)]
            check(k.GetProcessTimes(proc, *(c.byref(t) for t in times)))
            path = c.create_unicode_buffer(32768)
            size = w.DWORD(len(path))
            check(k.QueryFullProcessImageNameW(proc, 0, path, c.byref(size)))
            win = Window(hwnd, pid.value, times[0].value, PureWindowsPath(path.value).name, name.value)
            check(win.allowed)
            return win
        finally:
            k.CloseHandle(proc)

    def windows(self):
        result = []

        @self.enum_type
        def visit(handle, unused):
            try:
                result.append(self.identify(handle))
            except (UserError, OSError, ValueError):
                pass
            return True

        check(self.ui.EnumWindows(visit, 0))
        return result

    def bounds(self, win):
        if self.identify(win.handle) != win:
            raise UserError("Cửa sổ đã thay đổi. Làm mới danh sách và chọn lại.")
        rect, point = w.RECT(), w.POINT()
        check(self.ui.GetClientRect(win.handle, c.byref(rect)))
        check(self.ui.ClientToScreen(win.handle, c.byref(point)))
        return Rect(point.x, point.y, rect.right - rect.left, rect.bottom - rect.top)

    @contextmanager
    def _surface(self, dc, bitmap):
        check(bitmap)
        mem = self.g.CreateCompatibleDC(dc)
        old = None
        try:
            check(mem)
            old = self.g.SelectObject(mem, bitmap)
            check(old and old != c.c_void_p(-1).value)
            yield mem
        finally:
            if old:
                self.g.SelectObject(mem, old)
            if mem:
                self.g.DeleteDC(mem)
            self.g.DeleteObject(bitmap)

    def capture(self, win):
        """Ask exactly this HWND to draw itself. Never fall back to a desktop grab."""
        u, g = self.ui, self.g
        area = self.bounds(win)
        width, height = area.fitted()
        with ExitStack() as cleanup:
            dc = u.GetDC(win.handle)
            check(dc)
            cleanup.callback(u.ReleaseDC, win.handle, dc)
            source = cleanup.enter_context(self._surface(dc, g.CreateCompatibleBitmap(dc, area.width, area.height)))
            check(g.PatBlt(source, 0, 0, area.width, area.height, 0x42))  # BLACKNESS
            check(u.PrintWindow(win.handle, source, PW_CLIENTONLY | PW_RENDERFULLCONTENT))
            info, pixels = BitmapInfo(40, width, -height, 1, 32), PTR()
            dib = g.CreateDIBSection(dc, c.byref(info), 0, c.byref(pixels), None, 0)
            dest = cleanup.enter_context(self._surface(dc, dib))
            check(pixels)
            g.SetStretchBltMode(dest, 4)  # HALFTONE
            g.SetBrushOrgEx(dest, 0, 0, None)
            check(g.StretchBlt(dest, 0, 0, width, height, source, 0, 0, area.width, area.height, 0xCC0020))
            check(g.GdiFlush())
            data = rgb_from_dib(c.string_at(pixels, width * height * 4))
        check(area == self.bounds(win))
        return Shot(win, area, data)

    def hotkey(self, notify):
        # A dedicated queue avoids intercepting Tk's keys or monitoring normal keystrokes.
        def listen():
            if not self.ui.RegisterHotKey(None, 1, 0x4003, 0x20):  # Ctrl+Alt+Space, MOD_NOREPEAT
                notify("unavailable")
                return
            try:
                # Room for the private trailing DWORD used by modern MSG, also on x86.
                msg = c.create_string_buffer(c.sizeof(w.MSG) + 4)
                while not self.quit.wait(0.04):
                    if self.ui.PeekMessageW(c.byref(msg), None, WM_HOTKEY, WM_HOTKEY, 1):
                        notify("mic")
            finally:
                self.ui.UnregisterHotKey(None, 1)

        threading.Thread(target=listen, daemon=True).start()

    def escape(self):
        return bool(self.ui.GetAsyncKeyState(0x1B) & 0x8000)

    def _cursor(self):
        p = w.POINT()
        check(self.ui.GetCursorPos(c.byref(p)))
        return p.x, p.y

    def activate(self, win):
        self.bounds(win)
        if not self.ui.SetForegroundWindow(win.handle):
            raise UserError("Windows chưa cho chuyển cửa sổ. Mở lại ứng dụng cần dùng rồi thử lại.")
        return self._cursor()

    def perform(self, review, current, cursor):
        """Only called synchronously by the UI after an explicit, single-use approval."""
        x, y = review.verify(current)
        window, action = current.window, review.suggestion.action
        u = self.ui

        def safe():
            if u.GetForegroundWindow() != window.handle or self.bounds(window) != current.rect:
                return False
            if self.escape() or any(u.GetAsyncKeyState(key) & 0x8000 for key in (1, 2, 4, 5, 6, 16, 17, 18, 91, 92)):
                return False
            at = u.WindowFromPoint(w.POINT(x, y))
            return bool(at and u.GetAncestor(at, GET_WINDOW_ROOT) == window.handle)

        if action not in ACTIONS or not safe() or self._cursor() != cursor:
            raise UserError("Đã dừng vì có thao tác khác hoặc vị trí bị che.")
        self.input.post(OSEvent("mouse_move", x, y))
        if not safe() or self._cursor() != (x, y):
            raise UserError("Không xác minh được vị trí con trỏ. Đã dừng.")
        if action == "click":
            # One SendInput batch, no interleaving between button down and up.
            try:
                self.input._dispatch([_mouse_input(MOUSEEVENTF_LEFTDOWN), _mouse_input(MOUSEEVENTF_LEFTUP)])
            except OSError:
                self.input.post(OSEvent("mouse_up"))
                raise
        elif action in ("up", "down"):
            self.input.post(OSEvent("scroll", dy=3 if action == "up" else -3))

    def close(self):
        self.quit.set()
        self.sound.quiet()
        self.sound.finish(discard=True)
