"""Zipapp entry point. Also usable directly with the source tree on PYTHONPATH."""

import sys


def run():
    args = sys.argv[1:]
    if args == ["--self-test"]:
        import os
        import tkinter as tk

        from freefall_vn import VERSION, app, setup
        from freefall_vn.api import DeepSeek
        from freefall_vn.native import Windows
        from freefall_vn.session import parse_reply

        if tk.TkVersion < 8.6 or not app.App or not setup.APP:
            raise RuntimeError("Tk 8.6+ required")
        probe = DeepSeek("offline-self-test")
        if probe.provider.model != "deepseek-flash":
            raise RuntimeError("Provider self-test failed")
        answer = parse_reply('{"action":"click","answer":"OK","x":250,"y":500}', True)
        if answer.spot(400, 200) != (100, 100):
            raise RuntimeError("Coordinate self-test failed")
        if os.name == "nt":
            win = Windows()
            win.close()
            root = tk.Tk()
            root.withdraw()
            root.update_idletasks()
            root.destroy()
        print(f"Freefall VN {VERSION} OK (offline)")
        return 0
    if args in (["--install"], ["--uninstall"]):
        from freefall_vn.setup import run as manage

        return manage(args[0])
    if sys.platform != "win32":
        print("Freefall VN requires Windows 10 or 11.")
        return 1
    from freefall_vn.app import main

    return main()


if __name__ == "__main__":
    sys.exit(run())
