"""Local preview with a labelled marker and a magnified target."""

import tkinter as tk

from .session import ACTIONS, png

INK = "#142339"
MUTED = "#56667b"
TEAL = "#006e65"
MINT = "#67eed0"
NAVY = "#102236"
PAPER = "#ffffff"
CLOUD = "#edf2f6"
LINE = "#dce4ed"
DIM = "#40556e"


def fit(rgb, width, height, w, h):
    if width == w and height == h:
        return rgb
    offsets = [3 * min(width - 1, int((x + 0.5) * width / w)) for x in range(w)]
    rows = bytearray()
    for y in range(h):
        i = 3 * width * min(height - 1, int((y + 0.5) * height / h))
        row = rgb[i : i + 3 * width]
        rows.extend(b"".join(row[j : j + 3] for j in offsets))
    return bytes(rows)


def wave(canvas, x, y, scale, color):
    for n, height in enumerate([3, 8, 14, 8, 11, 5, 3]):
        dx = (n - 3) * 5 * scale
        canvas.create_line(
            x + dx,
            y - height * scale,
            x + dx,
            y + height * scale,
            fill=color,
            width=max(2, round(3 * scale)),
            capstyle="round",
        )


class Preview(tk.Canvas):
    def __init__(self, parent, app):
        super().__init__(parent, width=1, height=1, bd=0, highlightthickness=0, bg=CLOUD)
        self.app = app
        self.shot = self.suggestion = self.photo = self.zoom = self.timer = None
        self.bind("<Configure>", self.resize)

    def stop_resize(self):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None

    def resize(self, _event):
        self.stop_resize()
        self.timer = self.after(65, self.draw)

    def show(self, shot=None, suggestion=None):
        self.stop_resize()
        self.shot, self.suggestion = shot, suggestion
        self.draw()

    def draw(self):
        self.timer = None
        self.delete("all")
        self.photo = self.zoom = None
        w, h = self.winfo_width(), self.winfo_height()
        if min(w, h) < 30:
            return
        cx, cy = w // 2, h // 2
        p, font = self.app.p, self.app.font
        if self.shot is None:
            self.configure(bg=CLOUD)
            cy -= p(30)
            self.create_rectangle(cx - p(42), cy - p(27), cx + p(42), cy + p(27), outline=DIM, width=2)
            self.create_line(cx, cy + p(27), cx, cy + p(36), fill=DIM, width=2)
            self.create_line(cx - p(18), cy + p(36), cx + p(18), cy + p(36), fill=DIM, width=2)
            wave(self, cx, cy, self.app.scale, TEAL)
            self.create_text(cx, cy + p(63), fill=INK, font=font(16, True), text="Chưa chia sẻ cửa sổ")
            self.create_text(cx, cy + p(91), fill=MUTED, font=font(13), text="Chọn một cửa sổ để xem trước trên máy.")
            return
        self.configure(bg="#1d3249")
        sw, sh = self.shot.rect.fitted()
        k = min((w - 8) / sw, (h - 8) / sh, 1)
        dw, dh = max(1, round(sw * k)), max(1, round(sh * k))
        left, top = (w - dw) // 2, (h - dh) // 2
        rgb = fit(self.shot.rgb, sw, sh, dw, dh)
        self.photo = tk.PhotoImage(master=self, data=png(rgb, dw, dh))
        self.create_image(left, top, anchor="nw", image=self.photo)
        if not self.suggestion or self.suggestion.action not in ACTIONS:
            return
        x, y = self.suggestion.spot(dw, dh)
        self.marker(left + x, top + y)
        if min(w, h) < 156 or min(sw, sh) < 76:
            return
        # Keep the inset away from the actual point, even for targets near the edges.
        x1, y1 = self.suggestion.spot(sw, sh)
        a, b = max(0, min(x1 - 42, sw - 84)), max(0, min(y1 - 24, sh - 48))
        width = min(sw, 84)
        crop = b"".join(self.shot.rgb[3 * (i * sw + a) : 3 * (i * sw + a + width)] for i in range(b, b + 48))
        self.zoom = tk.PhotoImage(master=self, data=png(crop, width, 48)).zoom(2)
        ix, iy = (w - 2 * width - 10 if left + x < cx else 10), (h - 106 if top + y < cy else 10)
        self.create_rectangle(ix - 2, iy - 2, ix + width * 2 + 2, iy + 98, fill=TEAL, outline=MINT, width=2)
        self.create_image(ix, iy, anchor="nw", image=self.zoom)
        self.marker(ix + 2 * (x1 - a), iy + 2 * (y1 - b))

    def marker(self, x, y):
        r = self.app.p(11)
        for color, size in [("white", 5), ("#de3453", 3)]:
            self.create_oval(x - r, y - r, x + r, y + r, outline=color, width=size)
        self.create_oval(x - 2, y - 2, x + 2, y + 2, fill="#de3453", outline="white")
