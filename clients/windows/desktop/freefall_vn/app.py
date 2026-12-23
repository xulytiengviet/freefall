"""Vietnamese Windows UI. Tk alone owns all state changes and input approvals."""

from __future__ import annotations

import os
import queue
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk

from . import VERSION, credentials
from .api import SECONDS, DeepSeek
from .preview import CLOUD, INK, LINE, MINT, MUTED, NAVY, PAPER, TEAL, Preview, wave
from .session import ACTIONS, Review, UserError

RED = "#a42240"
VOICES = {"Stella · Nữ": "stella", "Tide · Nam": "tide"}


class App:
    def __init__(self, root, windows, vault=credentials):
        self.root, self.win, self.vault = root, windows, vault
        self.events = queue.Queue()
        self.serial = 0
        self.busy = self.recording = self.settings = self.shot = self.review = self.answer = None
        self.voice = "Stella · Nữ"
        self.key = ""
        self.stored = False
        self.scale = max(
            0.76,
            min(
                root.winfo_fpixels("1i") / 96,
                (root.winfo_screenwidth() - 28) / 962,
                (root.winfo_screenheight() - 108) / 642,
            ),
        )
        p = self.p
        root.title("Freefall VN   •   Trợ lý giọng nói và màn hình")
        root.geometry(f"{p(962)}x{p(642)}")
        root.minsize(p(900), p(610))
        root.configure(bg=PAPER)
        icon = Path(sys.argv[0]).with_name("FreefallVN.ico")
        if os.name == "nt" and icon.is_file():
            root.iconbitmap(str(icon))
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<Escape>", lambda _: self.cancel())
        self.build()
        self.refresh()
        try:
            self.key = vault.read()
            self.stored = bool(self.key)
        except (UserError, OSError, ValueError):
            self.status("Không đọc được khóa đã lưu. Vẫn có thể nhập khóa cho phiên này.", True)
        self.key = self.key or os.getenv("DEEPSEEK_API_KEY", "").strip()
        if self.key:
            self.status("Chưa gửi dữ liệu. Chọn một cửa sổ hoặc chỉ đặt câu hỏi.")
        self.update_controls()
        self.win.hotkey(lambda event: self.events.put((None, event, None)))
        self.poll_id = self.root.after(50, self.poll)

    def p(self, n):
        return round(n * self.scale)

    def font(self, size, bold=False):
        return ("Segoe UI", -self.p(size), "bold" if bold else "normal")

    def label(self, parent, text, size=14, color=INK, bold=False, **kwargs):
        return tk.Label(
            parent,
            text=text,
            font=self.font(size, bold),
            fg=color,
            bg=parent["bg"],
            anchor="w",
            justify="left",
            padx=0,
            pady=0,
            **kwargs,
        )

    def button(self, parent, text, command, primary=False, bg=None, fg=None, size=13, **kwargs):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=self.font(size, True),
            bg=bg or (TEAL if primary else CLOUD),
            fg=fg or (PAPER if primary else INK),
            bd=0,
            relief="flat",
            padx=self.p(12),
            pady=self.p(8),
            cursor="hand2",
            activebackground="#bcecdf",
            activeforeground=INK,
            disabledforeground="#8b9aab",
            highlightthickness=0,
            **kwargs,
        )

    def build(self):
        p, root = self.p, self.root
        top = tk.Frame(root, bg=NAVY, height=p(76))
        top.pack(fill="x")
        top.pack_propagate(False)
        logo = tk.Canvas(top, bg=NAVY, width=p(41), height=p(44), highlightthickness=0)
        logo.pack(side="left", padx=(p(21), p(10)))
        wave(logo, p(20), p(22), self.scale, MINT)
        self.label(top, "Freefall", 24, PAPER, True).pack(side="left")
        self.label(top, " VN", 24, MINT, True).pack(side="left")
        self.label(top, "Chỉ cần nói, nó sẽ khớp.", 14, "#b8ccdc").pack(side="left", padx=p(22))
        self.api_button = self.button(top, "", self.configure, bg="#234059", fg=PAPER)
        self.api_button.pack(side="right", padx=p(24))
        self.api_label = self.label(top, "DeepSeek Flash", 13, MINT, True)
        self.api_label.pack(side="right")

        foot = tk.Frame(root, bg="#f2f5f8", height=p(50))
        foot.pack(side="bottom", fill="x")
        foot.pack_propagate(False)
        self.cancel_button = self.button(foot, "Dừng  ·  Esc", self.cancel, bg="#e0e8ef")
        self.cancel_button.pack(side="right", padx=p(18))
        self.note = self.label(foot, "", 13, MUTED, wraplength=p(748))
        self.note.pack(side="left", padx=p(22))

        left = tk.Frame(root, bg=PAPER, width=p(369))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        tk.Frame(root, width=1, bg=LINE).pack(side="left", fill="y")
        panel = tk.Frame(left, bg=PAPER)
        panel.pack(fill="both", expand=True, padx=p(23), pady=p(18))
        line = tk.Frame(panel, bg=PAPER)
        line.pack(fill="x")
        self.label(line, "Cửa sổ cần xem", 17, INK, True).pack(side="left")
        self.reload = self.button(line, "Làm mới", self.refresh, bg=PAPER, fg=TEAL)
        self.reload.pack(side="right")
        self.selector = ttk.Combobox(panel, state="readonly", font=self.font(14), width=18)
        self.selector.pack(fill="x", ipady=p(5), pady=(p(4), p(14)))
        self.selector.bind("<<ComboboxSelected>>", lambda _: self.select())
        self.label(panel, "Yêu cầu của bạn", 17, INK, True).pack(fill="x")
        self.label(panel, "Thử nói “Bấm vào ô tìm kiếm”.", 13, MUTED).pack(fill="x", pady=(p(4), p(11)))
        self.mic = self.button(panel, "Bắt đầu nói", self.microphone, True, size=16)
        self.mic.pack(fill="x", ipady=p(5))
        self.hint = self.label(panel, "Ctrl + Alt + Space  ·  Nhấn lần nữa để gửi", 12, MUTED)
        self.hint.pack(pady=(p(6), p(14)))
        self.label(panel, "Hoặc nhập lệnh", 13, MUTED, True).pack(fill="x")
        self.task = tk.Text(
            panel,
            font=self.font(15),
            height=3,
            width=20,
            wrap="word",
            padx=p(10),
            pady=p(8),
            fg=INK,
            bg="#f7f9fb",
            bd=0,
            highlightthickness=1,
            highlightbackground=LINE,
            highlightcolor=TEAL,
        )
        self.task.pack(fill="both", expand=True, pady=(p(6), p(8)))
        self.task.bind("<Control-Return>", self.send)
        self.task.bind("<<Modified>>", self.edited)
        self.allow = tk.BooleanVar(value=False)
        self.consent = tk.Checkbutton(
            panel,
            text="Cho gửi lệnh, ảnh xem trước và đoạn nói (nếu có) tới DeepSeek. API có tính phí.",
            variable=self.allow,
            command=self.permission,
            wraplength=p(286),
            font=self.font(13),
            fg=MUTED,
            bg=PAPER,
            activebackground=PAPER,
            anchor="w",
            justify="left",
            padx=3,
            bd=0,
        )
        self.consent.pack(fill="x", pady=(p(4), p(10)))
        self.submit = self.button(panel, "Gửi yêu cầu    ·    Ctrl + Enter", self.send, bg=NAVY, fg=PAPER, size=14)
        self.submit.pack(fill="x", ipady=p(3))

        right = tk.Frame(root, bg=PAPER)
        right.pack(side="left", fill="both", expand=True, padx=p(23), pady=p(18))
        bar = tk.Frame(right, bg=PAPER)
        bar.pack(fill="x")
        self.label(bar, "Xem trước", 17, INK, True).pack(side="left")
        self.recapture = self.button(bar, "Chụp lại", self.select, bg=PAPER, fg=TEAL)
        self.recapture.pack(side="right")
        self.source = self.label(bar, "Chỉ trên máy", 12, MUTED)
        self.source.pack(side="right", padx=p(10))
        self.preview = Preview(right, self)
        self.preview.pack(fill="both", expand=True, pady=(p(4), p(10)))
        bar = tk.Frame(right, bg=PAPER)
        bar.pack(fill="x")
        self.label(bar, "Phản hồi", 17, INK, True).pack(side="left")
        self.listen = self.button(bar, "Nghe trả lời", self.read_aloud, fg=TEAL)
        self.listen.pack(side="right")
        response = tk.Frame(right, bg=PAPER)
        response.pack(fill="x", pady=(p(6), p(11)))
        self.reply = tk.Text(
            response,
            height=3,
            width=24,
            wrap="word",
            relief="flat",
            fg=INK,
            bg=PAPER,
            font=self.font(14),
            highlightthickness=0,
            bd=0,
            padx=1,
            pady=2,
        )
        self.reply.pack(side="left", fill="x", expand=True)
        scroll = ttk.Scrollbar(response, command=self.reply.yview)
        scroll.pack(side="right", fill="y")
        self.reply.configure(yscrollcommand=scroll.set)
        self.confirm = self.button(right, "Chưa có thao tác", self.execute, size=14)
        self.confirm.pack(fill="x", ipady=p(3))

    def status(self, msg, error=False):
        self.note.configure(text=msg, fg=RED if error else MUTED)

    def write(self, text):
        self.reply.configure(state="normal")
        self.reply.delete("1.0", "end")
        self.reply.insert("1.0", text)
        self.reply.configure(state="disabled")

    def invalidate(self):
        self.review = self.answer = None
        self.preview.show(self.shot)
        self.write("Chưa có phản hồi mới.")

    def edited(self, _event):
        if self.task.edit_modified():
            self.task.edit_modified(False)
            if self.review:
                self.invalidate()
                self.update_controls()

    def permission(self):
        if not self.allow.get():
            self.cancel()
        else:
            self.status("Sẵn sàng. Kiểm tra ảnh trước khi nói hoặc gửi lệnh.")

    def update_controls(self):
        idle = not self.busy and self.recording is None
        self.api_button.configure(text="Cài đặt API" if self.key else "Nhập khóa API")
        self.api_label.configure(fg=MINT if self.key else "#b8ccdc")
        state = "normal" if idle else "disabled"
        for button in (self.submit, self.api_button, self.reload, self.task, self.consent):
            button.configure(state=state)
        self.selector.configure(state="readonly" if idle else "disabled")
        self.recapture.configure(state=state if self.selector.current() > 0 else "disabled")
        self.listen.configure(state=state if self.answer else "disabled")
        self.mic.configure(
            state="disabled" if self.busy else "normal",
            text="Dừng ghi và gửi" if self.recording is not None else "Bắt đầu nói",
            bg=RED if self.recording is not None else TEAL,
        )
        active = bool(self.review and idle)
        self.confirm.configure(
            text="Xác nhận  ·  " + ACTIONS[self.review.suggestion.action] if active else "Chưa có thao tác",
            bg=TEAL if active else CLOUD,
            fg=PAPER if active else MUTED,
            state="normal" if active else "disabled",
        )

    def refresh(self):
        self.serial += 1
        self.windows = self.win.windows()
        items = ["Chỉ hỏi • không gửi ảnh"] + [f"{w.exe}  —  {w.title[:75]}" for w in self.windows]
        self.selector.configure(values=items)
        self.selector.current(0)
        self.shot = None
        self.invalidate()
        self.source.configure(text="Chỉ trên máy")
        self.write("Chọn cửa sổ, nói hoặc gõ yêu cầu. Chỉ xác nhận khi vòng tròn đỏ nằm đúng vị trí.")
        self.status(
            "Chưa gửi dữ liệu." if self.key else "Nhập khóa API để dùng DeepSeek. Có thể xem trước khi chưa có khóa."
        )
        self.update_controls()

    def select(self):
        if self.busy or self.recording is not None:
            return
        self.shot = None
        self.invalidate()
        self.source.configure(text="Chỉ trên máy")
        idx = self.selector.current()
        if idx <= 0:
            self.status("Chỉ gửi câu hỏi hoặc lời nói. Không gửi ảnh.")
            self.update_controls()
            return
        win = self.windows[idx - 1]

        def shown(shot):
            self.shot = shot
            self.preview.show(shot)
            self.source.configure(text=f"{shot.rect.width} × {shot.rect.height}  ·  Trên máy")
            self.status("Ảnh chưa gửi. Kiểm tra thông tin riêng tư trước khi dùng DeepSeek.")
            self.write("Ảnh này sẽ đi cùng yêu cầu tiếp theo. Chọn Chụp lại nếu nội dung đã thay đổi.")

        self.work("Đang chụp cửa sổ đã chọn…", lambda: self.win.capture(win), shown)

    def work(self, msg, operation, done):
        self.serial += 1
        tag = self.serial
        self.busy = msg
        self.status(msg)
        self.update_controls()

        def worker():
            try:
                result = operation()
            except UserError as exc:
                result = exc
            except Exception:
                result = UserError("Thao tác chưa hoàn tất. Kiểm tra cửa sổ, mic và kết nối rồi thử lại.")
            self.events.put((tag, done, result))

        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            if (self.busy or self.recording is not None or self.review or self.win.sound.playing) and self.win.escape():
                self.cancel()
            if self.recording is not None:
                t = time.monotonic() - self.recording
                self.status(f"Đang nghe  •  Tự gửi sau {SECONDS - int(t)} giây. Nhấn Esc để bỏ bản ghi.")
                if t >= SECONDS:
                    self.microphone()
            while not self.events.empty():
                tag, done, result = self.events.get_nowait()
                if tag is None:
                    if done == "unavailable":
                        self.hint.configure(text="Phím tắt đang bận. Dùng nút trên để nói.")
                    elif not self.busy and not self.settings:
                        self.root.deiconify()
                        self.root.lift()
                        self.microphone()
                    continue
                if self.serial != tag:
                    continue
                self.busy = None
                if isinstance(result, UserError):
                    self.status(str(result), True)
                else:
                    done(result)
                self.update_controls()
        except (UserError, OSError) as exc:
            self.status(str(exc) if isinstance(exc, UserError) else "Windows từ chối thao tác. Đã dừng.", True)
            self.update_controls()
        finally:
            self.poll_id = self.root.after(55, self.poll)

    def ready(self, image=True):
        if not self.key:
            self.configure()
            return
        if not self.allow.get():
            self.status("Hãy đọc và đánh dấu ô cho phép gửi dữ liệu tới DeepSeek trước.", True)
            self.consent.focus_set()
            return
        try:
            if image and self.selector.current() > 0:
                if not self.shot:
                    raise UserError("Chưa chụp được cửa sổ. Hãy chọn Chụp lại hoặc Chỉ hỏi.")
                self.shot.check_age()
            return DeepSeek(self.key)
        except UserError as exc:
            self.status(str(exc), True)

    def send(self, _event=None):
        if self.busy or self.recording is not None or self.settings:
            return "break"
        task = self.task.get("1.0", "end").strip()
        if not task:
            self.status("Nhập yêu cầu hoặc nhấn Bắt đầu nói.", True)
            return "break"
        api = self.ready()
        if not api:
            return "break"
        self.win.sound.quiet()
        self.invalidate()
        shot = self.shot
        if shot:
            self.source.configure(text="Ảnh gửi tới DeepSeek")

        def answered(response):
            self.answer = response.answer
            self.write(self.answer)
            if response.action in ACTIONS:
                self.review = Review(shot, response)
                self.preview.show(shot, response)
                self.status("Kiểm tra vòng tròn đỏ và ảnh phóng to. Esc để hủy. Chưa thực hiện.")
            else:
                self.status("Đã trả lời. Không có thao tác trên màn hình.")

        self.work("Đang hỏi DeepSeek Flash…", lambda: api.ask(task, shot), answered)
        return "break"

    def microphone(self):
        if self.busy or self.settings:
            return
        try:
            if self.recording is None:
                if not self.ready():
                    return
                self.invalidate()
                self.win.sound.start()
                self.recording = time.monotonic()
                return
            self.recording = None
            pcm = self.win.sound.finish()
            api = self.ready()
            if not api:
                return

            def heard(transcript):
                self.task.configure(state="normal")
                self.task.delete("1.0", "end")
                self.task.insert("1.0", transcript)
                self.task.edit_modified(False)
                self.send()

            self.work("Đang nhận dạng lời nói qua DeepSeek…", lambda: api.transcribe(pcm), heard)
        except (OSError, UserError) as exc:
            self.status(str(exc) if isinstance(exc, UserError) else "Không truy cập được mic.", True)
        finally:
            self.update_controls()

    def read_aloud(self):
        if self.busy or not self.answer:
            return
        api = self.ready(image=False)
        if api:
            text, voice = self.answer, VOICES[self.voice]

            def play(wav):
                self.win.sound.play(wav)
                self.status("Đang phát giọng đọc DeepSeek. Nhấn Dừng để kết thúc.")

            self.work("Đang tạo giọng đọc DeepSeek…", lambda: api.speak(text, voice), play)

    def execute(self):
        if self.busy or not self.review or not self.allow.get():
            return
        review, self.review = self.review, None  # Consume the approval before any work.
        self.win.sound.quiet()
        self.update_controls()
        try:
            review.shot.check_age()
            cursor = self.win.activate(review.shot.window)
        except (UserError, OSError) as exc:
            self.status(str(exc) if isinstance(exc, UserError) else "Không chuyển được cửa sổ.", True)
            return

        def fresh():
            time.sleep(0.16)
            return self.win.capture(review.shot.window)

        def act(current):
            self.win.perform(review, current, cursor)
            self.shot = None
            self.preview.show()
            self.source.configure(text="Cần chụp lại")
            self.status(f"Đã gửi thao tác “{ACTIONS[review.suggestion.action]}”. Chụp lại để xem kết quả.")

        self.work("Đang kiểm tra lại vị trí…", fresh, act)

    def cancel(self):
        if self.settings:
            return
        self.serial += 1
        self.busy = self.recording = self.review = None
        self.win.sound.quiet()
        try:
            self.win.sound.finish(discard=True)
        except UserError as exc:
            self.status(str(exc), True)
            return
        self.preview.show(self.shot)
        self.status("Đã dừng. Các kết quả đang chờ sẽ bị bỏ qua.")
        self.update_controls()

    def close(self):
        self.serial += 1
        self.root.after_cancel(self.poll_id)
        self.preview.stop_resize()
        try:
            self.win.close()
        finally:
            self.root.destroy()

    def configure(self):
        if self.settings or self.busy or self.recording is not None:
            return
        self.cancel()
        dlg = self.settings = tk.Toplevel(self.root)
        dlg.title("Cài đặt Freefall VN")
        dlg.transient(self.root)
        dlg.configure(bg=PAPER)
        dlg.resizable(False, False)
        p = self.p
        pane = tk.Frame(dlg, bg=PAPER)
        pane.pack(padx=p(24), pady=p(20))
        self.label(pane, "Kết nối DeepSeek", 22, INK, True).pack(anchor="w")
        self.label(pane, "DeepSeek Flash   /   api.deepseek.com", 13, TEAL).pack(anchor="w", pady=(p(4), p(17)))
        self.label(pane, "Khóa API", 14, INK, True).pack(anchor="w")
        secret = tk.Entry(
            pane, font=self.font(15), width=41, show="•", bg=CLOUD, fg=INK, bd=0, relief="flat", exportselection=False
        )
        secret.pack(fill="x", ipady=p(9), pady=p(6))
        secret.insert(0, self.key)
        remember = tk.BooleanVar(value=self.stored)
        tk.Checkbutton(
            pane,
            text="Ghi nhớ bằng Windows Credential Manager",
            variable=remember,
            font=self.font(13),
            bg=PAPER,
            activebackground=PAPER,
            fg=INK,
            bd=0,
            padx=0,
        ).pack(anchor="w")
        actions = tk.Frame(pane, bg=PAPER)
        actions.pack(fill="x", pady=p(10))
        self.button(
            actions,
            "Tạo khóa",
            lambda: webbrowser.open("https://platform.deepseek.com/api_keys"),
            fg=TEAL,
        ).pack(side="left")
        self.label(pane, "Giọng đọc khi nhấn Nghe trả lời", 14, INK, True).pack(anchor="w", pady=(p(6), p(5)))
        voice = ttk.Combobox(pane, state="readonly", font=self.font(14), values=list(VOICES))
        voice.set(self.voice)
        voice.pack(fill="x", ipady=p(5))
        info = self.label(
            pane,
            "Kiểm tra chỉ lấy danh sách mô hình, không gửi ảnh hoặc giọng nói.",
            13,
            MUTED,
            wraplength=p(370),
            height=3,
        )
        info.pack(fill="x", pady=p(6))

        check_id = None

        def dismiss():
            if check_id:
                dlg.after_cancel(check_id)
            self.settings = None
            secret.delete(0, "end")
            dlg.destroy()
            self.update_controls()

        def apply(remove=False):
            try:
                key = "" if remove else secret.get().strip()
                if not remove:
                    DeepSeek(key)
                keep = bool(key and remember.get())
                if keep or self.stored or remove:
                    self.vault.save(key if keep else "")
                self.key, self.stored, self.voice = key, keep, voice.get()
                self.allow.set(False)
                self.invalidate()
                dismiss()
                self.status("Đã xóa khóa khỏi Freefall VN." if remove else "Đã đặt khóa. Chọn cửa sổ và kiểm tra ảnh.")
            except (UserError, OSError) as exc:
                info.configure(text=str(exc) if isinstance(exc, UserError) else "Không cập nhật được khóa.", fg=RED)

        def test():
            try:
                api = DeepSeek(secret.get())
            except UserError as exc:
                info.configure(text=str(exc), fg=RED)
                return
            test_button.configure(state="disabled")
            secret.configure(state="disabled")
            info.configure(text="Đang kiểm tra…", fg=MUTED)
            results = queue.Queue()

            def run():
                try:
                    results.put((api.check(), TEAL))
                except UserError as exc:
                    results.put((str(exc), RED))
                except Exception:
                    results.put(("Chưa xác minh được khóa.", RED))

            def receive():
                nonlocal check_id
                if results.empty():
                    check_id = dlg.after(90, receive)
                    return
                msg, color = results.get()
                info.configure(text=msg, fg=color)
                test_button.configure(state="normal")
                secret.configure(state="normal")

            threading.Thread(target=run, daemon=True).start()
            receive()

        test_button = self.button(actions, "Kiểm tra", test, fg=TEAL)
        test_button.pack(side="left", padx=p(8))
        self.button(actions, "Xóa khóa", lambda: apply(True), bg=PAPER, fg=RED).pack(side="right")
        footer = tk.Frame(pane, bg=PAPER)
        footer.pack(fill="x")
        self.button(footer, "Dùng khóa này", apply, True).pack(side="right")
        self.button(footer, "Hủy", dismiss).pack(side="right", padx=p(8))
        dlg.bind("<Escape>", lambda _: dismiss())
        dlg.protocol("WM_DELETE_WINDOW", dismiss)
        dlg.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - dlg.winfo_reqwidth()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - dlg.winfo_reqheight()) // 2
        dlg.geometry(f"+{max(0, x)}+{max(0, y)}")
        dlg.grab_set()
        secret.focus_set()
        secret.selection_range(0, "end")


def main():
    from .native import Windows

    try:
        windows = Windows()
        root = tk.Tk()
        App(root, windows)
        root.mainloop()
    except (RuntimeError, UserError, OSError, tk.TclError) as exc:
        msg = str(exc) if isinstance(exc, UserError) else "Cần Windows 10/11, Python 3.11+ có Tk và màn hình khả dụng."
        messagebox.showerror(f"Freefall VN {VERSION}", msg)
        return 1
    return 0
