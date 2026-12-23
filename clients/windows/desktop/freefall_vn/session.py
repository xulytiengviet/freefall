"""Pure decisions for a single, reviewed action against one window."""

from __future__ import annotations

import base64
import json
import struct
import time
import unicodedata
import zlib
from dataclasses import dataclass, field

from freefall.commands import grid_to_px

MAX_EDGE = 1600
MAX_AGE = 90
ACTIONS = {"click": "Bấm chuột trái", "move": "Trỏ chuột", "up": "Cuộn lên", "down": "Cuộn xuống"}
DENIED = {
    "1password",
    "bitwarden",
    "keepass",
    "keepassxc",
    "dashlane",
    "lastpass",
    "protonpass",
    "proton pass",
    "credentialuibroker",
    "consent",
    "logonui",
    "lockapp",
    "winlogon",
    "windowssecurity",
    "securityhealthsystray",
    "cmd",
    "conhost",
    "powershell",
    "powershell_ise",
    "windowsterminal",
    "pwsh",
    "runas",
    "mintty",
    "wsl",
    "openconsole",
    "taskmgr",
    "regedit",
}


class UserError(Exception):
    """A message safe to display, without a server reply, key or stack trace."""


@dataclass(frozen=True)
class Window:
    handle: int
    pid: int
    birth: int
    exe: str
    title: str

    @property
    def allowed(self):
        name = self.exe.lower().removesuffix(".exe")
        return bool(
            name
            and self.title
            and name not in DENIED
            and not any(
                x in self.title.casefold()
                for x in (
                    "credential manager",
                    "trình quản lý thông tin xác thực",
                    "windows security",
                    "windows powershell",
                    "password manager",
                    "trình quản lý mật khẩu",
                )
            )
        )


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    width: int
    height: int

    def fitted(self):
        if min(self.width, self.height) < 32 or self.width * self.height > 36_000_000:
            raise UserError("Hãy chỉnh lại kích thước cửa sổ trước khi chụp.")
        k = min(1, MAX_EDGE / max(self.width, self.height))
        return max(1, round(self.width * k)), max(1, round(self.height * k))


def png(rgb: bytes, w: int, h: int) -> bytes:
    """Bounded RGB8 PNG. Tk and DeepSeek receive the same pixels."""

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    if len(rgb) != w * h * 3 or not 0 < max(w, h) <= MAX_EDGE or min(w, h) < 1:
        raise ValueError("Invalid RGB buffer")
    stride = w * 3
    rows = b"".join(b"\x00" + rgb[i : i + stride] for i in range(0, len(rgb), stride))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows, 3))
        + chunk(b"IEND", b"")
    )


@dataclass(frozen=True)
class Shot:
    window: Window
    rect: Rect
    rgb: bytes = field(repr=False)
    taken: float = field(default_factory=time.monotonic)

    def __post_init__(self):
        w, h = self.rect.fitted()
        if len(self.rgb) != 3 * w * h or not self.window.allowed:
            raise UserError("Không thể đọc cửa sổ này.")
        if self.rgb == self.rgb[:3] * (w * h):
            raise UserError("Ảnh trống hoặc bị chặn. Chọn cửa sổ khác, hoặc dùng chế độ chỉ hỏi.")

    def data_url(self):
        return "data:image/png;base64," + base64.b64encode(png(self.rgb, *self.rect.fitted())).decode("ascii")

    def check_age(self):
        if time.monotonic() - self.taken > MAX_AGE:
            raise UserError("Ảnh đã cũ. Chọn Chụp lại và thử lần nữa.")


@dataclass(frozen=True)
class Suggestion:
    action: str
    answer: str
    x: int | None = None
    y: int | None = None

    def spot(self, w, h):
        if self.action not in ACTIONS or self.x is None or self.y is None:
            raise UserError("Không có vị trí được đề xuất.")
        return grid_to_px(self.x, w), grid_to_px(self.y, h)


def _unique(pairs):
    out = dict(pairs)
    if len(pairs) != len(out):
        raise ValueError("Repeated field")
    return out


def parse_reply(raw: str, has_image: bool) -> Suggestion:
    """Reject extra fields, ambiguous coordinates, executable strings and multi-step plans."""
    try:
        obj = json.loads(raw, object_pairs_hook=_unique)
        if not isinstance(obj, dict) or not isinstance(obj.get("answer"), str):
            raise ValueError
        answer = " ".join(obj["answer"].split())
        if not 0 < len(answer) <= 1500 or any(unicodedata.category(c) in ("Cf", "Cs", "Cc") for c in answer):
            raise ValueError
        action = obj["action"]
        if action == "answer" and set(obj) == {"answer", "action"}:
            return Suggestion("answer", answer)
        if has_image and action in ACTIONS and set(obj) == {"action", "answer", "x", "y"}:
            if all(type(obj[k]) is int and 0 <= obj[k] <= 1000 for k in ("x", "y")):
                return Suggestion(action, answer, obj["x"], obj["y"])
    except (KeyError, TypeError, ValueError, RecursionError):
        pass
    raise UserError("Đề xuất không hợp lệ. Freefall đã bỏ qua. Hãy nói rõ một thao tác.")


@dataclass(frozen=True)
class Review:
    shot: Shot
    suggestion: Suggestion

    def verify(self, current: Shot) -> tuple[int, int]:
        """Fail closed on a switched app, navigation, resize, stale image or changed target."""
        old = self.shot
        old.check_age()
        if old.window != current.window or old.rect != current.rect:
            raise UserError("Cửa sổ đã đổi. Hãy chụp lại trước khi thao tác.")
        w, h = old.rect.fitted()
        x, y = self.suggestion.spot(w, h)
        if old.rgb != current.rgb:
            # A blinking caret elsewhere is fine. No changed pixel near the target.
            start = max(x - 38, 0)
            end = min(x + 39, w)
            for row in range(max(y - 38, 0), min(y + 39, h)):
                region = slice(3 * (row * w + start), 3 * (row * w + end))
                if old.rgb[region] != current.rgb[region]:
                    raise UserError("Vùng cần bấm đã thay đổi. Hãy chụp lại.")
            if sum(a != b for a, b in zip(old.rgb[::53], current.rgb[::53])) > len(old.rgb) / 53 * 0.04:
                raise UserError("Nội dung cửa sổ đã thay đổi. Hãy chụp lại.")
        x, y = self.suggestion.spot(old.rect.width, old.rect.height)
        return old.rect.left + x, old.rect.top + y
