"""An optional, user-scoped generic credential, separate from the upstream CLI."""

import ctypes as c
from ctypes import wintypes as w

from .session import UserError

TARGET = "Freefall.VN/DeepSeek"
GENERIC = 1
LOCAL_MACHINE = 2  # Same user, same machine. Never roam to another computer.
NOT_FOUND = 1168


class Credential(c.Structure):
    _fields_ = [
        ("flags", w.DWORD),
        ("type", w.DWORD),
        ("target", w.LPWSTR),
        ("comment", w.LPWSTR),
        ("modified", w.FILETIME),
        ("size", w.DWORD),
        ("blob", c.c_void_p),
        ("persist", w.DWORD),
        ("count", w.DWORD),
        ("attributes", c.c_void_p),
        ("alias", w.LPWSTR),
        ("user", w.LPWSTR),
    ]


def vault():
    api = c.WinDLL("advapi32", use_last_error=True)
    api.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.POINTER(c.POINTER(Credential))]
    api.CredFree.argtypes = [c.c_void_p]
    api.CredFree.restype = None
    api.CredWriteW.argtypes = [c.POINTER(Credential), w.DWORD]
    api.CredDeleteW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD]
    return api


def read():
    api = vault()
    ref = c.POINTER(Credential)()
    if not api.CredReadW(TARGET, GENERIC, 0, c.byref(ref)):
        if c.get_last_error() == NOT_FOUND:
            return ""
        raise UserError("Không đọc được kho thông tin xác thực Windows.")
    try:
        entry = ref.contents
        return c.string_at(entry.blob, entry.size).decode("utf-16-le")
    finally:
        api.CredFree(ref)


def save(key: str):
    if not key:
        if not vault().CredDeleteW(TARGET, GENERIC, 0) and c.get_last_error() != NOT_FOUND:
            raise UserError("Chưa xóa được khóa trong Windows Credential Manager.")
        return
    data = key.encode("utf-16-le")
    blob = c.create_string_buffer(data)
    entry = Credential(
        type=GENERIC, target=TARGET, size=len(data), blob=c.addressof(blob), persist=LOCAL_MACHINE, user="DeepSeek"
    )
    if not vault().CredWriteW(c.byref(entry), 0):
        raise UserError("Không lưu được khóa. Hãy bỏ chọn ghi nhớ để dùng cho phiên này.")
