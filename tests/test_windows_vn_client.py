"""Include the optional desktop client in the existing Windows CI job."""

import os
import subprocess
import sys
import unittest
from pathlib import Path


@unittest.skipUnless(sys.platform == "win32", "Windows desktop client")
def test_windows_vn_desktop():
    repo = Path(__file__).resolve().parents[1]
    folder = repo / "clients" / "windows" / "desktop"
    env = dict(os.environ, PYTHONPATH=str(repo / "src"), PYTHONUTF8="1")
    subprocess.run(
        [sys.executable, "-B", "-S", "-m", "unittest", "discover", "-s", "tests", "-v"],
        env=env,
        cwd=folder,
        timeout=100,
        check=True,
    )
