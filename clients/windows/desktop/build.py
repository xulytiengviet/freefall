"""Build a reproducible Windows setup ZIP from a checkout. Python 3.11+, no pip."""

from __future__ import annotations

import hashlib
import io
import subprocess
import sys
import zipfile
from pathlib import Path

from freefall_vn import VERSION

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
CORE = (
    "__init__ _win32 commands config draw open_links pcm redact tlds typed_text types "
    "act/__init__ act/events act/keys act/mapping act/windows providers/__init__ "
    "providers/base providers/deepseek providers/openai_compatible"
).split()
NAME = f"Freefall-VN-{VERSION}-Windows.zip"


def pack(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(entries.items()):
            item = zipfile.ZipInfo(name, date_time=(2026, 12, 23, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return buffer.getvalue()


def source(path):
    return path.read_text(encoding="utf-8").encode("utf-8")


def build(output):
    files = {f"freefall/{name}.py": source(REPO / "src/freefall" / f"{name}.py") for name in CORE}
    files.update({f"freefall_vn/{p.name}": source(p) for p in sorted((HERE / "freefall_vn").glob("*.py"))})
    files["__main__.py"] = source(HERE / "entry.py")
    files["LICENSE"] = source(REPO / "LICENSE")
    files["FreefallVN.ico"] = (HERE / "FreefallVN.ico").read_bytes()
    output.mkdir(exist_ok=True, parents=True)
    app = output / "FreefallVN.pyz"
    app.write_bytes(pack(files))
    subprocess.run([sys.executable, "-I", "-S", "-B", str(app), "--self-test"], check=True, timeout=30)
    package = output / NAME
    package.write_bytes(
        pack(
            {
                "FreefallVN.pyz": app.read_bytes(),
                "Cai-dat.cmd": source(HERE / "Cai-dat.cmd").replace(b"\n", b"\r\n"),
                "Huong-dan.txt": b"\xef\xbb\xbf" + source(HERE / "Huong-dan.txt").replace(b"\n", b"\r\n"),
                "LICENSE.txt": files["LICENSE"],
            }
        )
    )
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    (output / "SHA256SUMS").write_bytes(f"{digest}  {NAME}\n".encode())
    print(package.name, package.stat().st_size, digest)
    return package


if __name__ == "__main__":
    build(HERE / "dist")
