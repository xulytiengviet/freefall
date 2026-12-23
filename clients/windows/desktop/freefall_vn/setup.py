"""Install one isolated zipapp and user shortcuts. No service, PATH change or elevation."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from tkinter import messagebox

from . import credentials
from .session import UserError

APP = "FreefallVN.pyz"
# All variable paths are data in the child environment, never PowerShell program text.
LINKS = r"""
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
$bin = $env:FFVN_PY
$dir = $env:FFVN_HOME
$bundle = Join-Path $dir 'FreefallVN.pyz'
$quotedBundle = [string][char]34 + $bundle + [char]34
foreach ($pair in @(
    @{folder='Desktop'; label='Freefall VN'; suffix=''},
    @{folder='Programs'; label='Freefall VN'; suffix=''},
    @{folder='Programs'; label='Go cai dat Freefall VN'; suffix=' --uninstall'}
)) {
    $base = $shell.SpecialFolders.Item($pair.folder)
    $path = Join-Path $base ($pair.label + '.lnk')
    $link = $shell.CreateShortcut($path)
    if ((Test-Path -LiteralPath $path) -and (-not $link.Arguments.Contains($quotedBundle))) {
        continue
    }
    if ($env:FFVN_OP -eq 'remove') {
        if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path }
    } else {
        $link.TargetPath = $bin
        $link.Arguments = '-I -S -B ' + $quotedBundle + $pair.suffix
        $link.WorkingDirectory = $dir
        $link.Description = 'Freefall VN - DeepSeek'
        $link.IconLocation = (Join-Path $dir 'FreefallVN.ico') + ',0'
        $link.Save()
    }
}
"""


def shortcuts(dest, pythonw, op):
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    env = {k: v for k, v in os.environ.items() if "KEY" not in k.upper() and "TOKEN" not in k.upper()}
    env.update(FFVN_PY=str(pythonw), FFVN_HOME=str(dest), FFVN_OP=op)
    subprocess.run(
        [str(shell), "-NoProfile", "-NonInteractive", "-Command", LINKS],
        env=env,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=30,
    )


def install(source, dest, pythonw, launch=True):
    if not pythonw.is_file():
        raise UserError("Bản Python này thiếu pythonw.exe. Hãy dùng bộ cài Windows đầy đủ của Python.")
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / APP
    if source.resolve() != target.resolve():
        # Validate the copied archive in isolated mode before replacing an older copy.
        with tempfile.TemporaryDirectory(dir=dest) as staging:
            tmp = Path(staging) / APP
            shutil.copyfile(source, tmp)
            subprocess.run([sys.executable, "-I", "-S", "-B", str(tmp), "--self-test"], check=True, timeout=25)
            with zipfile.ZipFile(tmp) as archive:
                icon = Path(staging) / "FreefallVN.ico"
                icon.write_bytes(archive.read("FreefallVN.ico"))
            os.replace(icon, dest / icon.name)
            os.replace(tmp, target)
    shortcuts(dest, pythonw, "install")
    if launch:
        subprocess.Popen([str(pythonw), "-I", "-S", "-B", str(target)], cwd=dest)


def uninstall(dest, pythonw):
    credentials.save("")
    shortcuts(dest, pythonw, "remove")
    (dest / APP).unlink(missing_ok=True)
    (dest / "FreefallVN.ico").unlink(missing_ok=True)
    try:
        dest.rmdir()  # Never recursively delete a folder containing user files.
    except OSError:
        pass


def run(mode):
    if os.name != "nt":
        print("Freefall VN requires Windows 10 or 11.")
        return 1
    source = Path(sys.argv[0]).resolve()
    dest = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "FreefallVN"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    try:
        if mode == "--install":
            install(source, dest, pythonw)
        elif messagebox.askyesno("Freefall VN", "Gỡ Freefall VN và xóa khóa đã ghi nhớ trên máy này?"):
            os.chdir(dest.parent)
            uninstall(dest, pythonw)
            messagebox.showinfo("Freefall VN", "Đã gỡ Freefall VN. Python được giữ lại.")
    except (UserError, OSError, subprocess.SubprocessError) as exc:
        msg = (
            str(exc)
            if isinstance(exc, UserError)
            else (
                "Không thể cập nhật ứng dụng hoặc lối tắt. Đóng Freefall và kiểm tra quyền ghi, "
                "Windows PowerShell và Python có Tk. Có thể mở FreefallVN.pyz trực tiếp bằng Python."
            )
        )
        messagebox.showerror("Freefall VN", msg)
        return 1
    return 0
