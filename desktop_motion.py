"""Animated previews and playback controls built with native Tk widgets."""
from math import ceil
from time import monotonic
import tkinter as tk
from tkinter import ttk

from desktop_widgets import BLUE, BORDER, FIELD, FONT, INK, MONO, MUTED, PANEL, WHITE
from desktop_widgets import blend, button, format_value, label


class StudioPreview(tk.Canvas):
    """Show the current method's worked example, independent of user-entered values."""

    def __init__(self, parent):
        super().__init__(parent, bg=PANEL, width=210, height=125, highlightthickness=0,
                         cursor="hand2", takefocus=True)
        self.data = None
        self.locations = ()
        self.accent = BLUE
        self.progress = 0.0
        self.paused = False
        self.timer = None
        self.on_pause = None
        self.bind("<Configure>", self.draw_background)
        self.bind("<Button-1>", self.seek)
        self.bind("<B1-Motion>", self.seek)
        self.bind("<Left>", lambda _: self.nudge(-.06))
        self.bind("<Right>", lambda _: self.nudge(.06))
        self.bind("<space>", lambda _: self.toggle())
        self.bind("<Destroy>", self.cleanup, add="+")

    def set_example(self, data, accent):
        self.data, self.accent = data, accent
        self.progress = 0.0
        self.draw_background()
        if not self.paused and self.timer is None:
            self.last_tick = monotonic()
            self.timer = self.after(45, self.tick)

    def toggle(self):
        self.set_paused(not self.paused)

    def set_paused(self, paused):
        self.paused = paused
        if paused and self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None
        elif not paused and self.timer is None:
            self.last_tick = monotonic()
            self.timer = self.after(45, self.tick)
        if self.on_pause:
            self.on_pause(paused)

    def seek(self, event):
        self.focus_set()
        self.set_paused(True)
        self.progress = max(0, min(1, (event.x - 26) / max(1, self.winfo_width() - 52)))
        self.draw_motion()

    def nudge(self, delta):
        self.set_paused(True)
        self.progress = max(0, min(1, self.progress + delta))
        self.draw_motion()
        return "break"

    def tick(self):
        self.timer = None
        now = monotonic()
        if self.winfo_viewable():
            self.progress = (self.progress + min(.15, now - self.last_tick) / 5.8) % 1.0
            self.draw_motion()
        self.last_tick = now
        self.timer = self.after(45, self.tick)

    def cleanup(self, _):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None

    def draw_background(self, _=None):
        self.delete("all")
        self.locations = ()
        w, h = self.winfo_width(), self.winfo_height()
        if self.data is None or w < 106 or h < 70:
            return
        tone = self.accent
        for i in range(20):
            self.create_rectangle(i*w/20, 0, (i+1)*w/20 + 1, h, outline="",
                                  fill=blend(PANEL, tone, .07 + .23*i/19))
        self.create_text(18, 11, text="Example preview", anchor="nw", fill=INK, font=(FONT, 9, "bold"))
        x0, y0, x1, y1 = 27, 35, w-26, h-25
        if self.data.get("plot"):
            self.draw_preview_plot((x0, y0, x1, y1))
        elif self.data.get("frames"):
            self.create_text(18, h-8, text="Row operations", anchor="sw", fill=MUTED, font=(FONT, 8))
        else:
            self.create_text(18, h-8, text="Exact value and estimate", anchor="sw",
                             fill=MUTED, font=(FONT, 8))
        self.draw_motion()

    def draw_preview_plot(self, bounds):
        x0, y0, x1, y1 = bounds
        plot = self.data["plot"]
        xs, ys = zip(*plot["points"])
        low_x, high_x = min(xs), max(xs)
        low_y, high_y = min(ys), max(ys)
        self.locations = tuple((
            x0 + (x1-x0) * ((x-low_x)/(high_x-low_x) if high_x != low_x else .5),
            y1 - (y1-y0) * ((y-low_y)/(high_y-low_y) if high_y != low_y else .5),
        ) for x, y in plot["points"])
        for i in range(7):
            x = x0 + (x1-x0)*i/6
            self.create_line(x, y0, x, y1, fill=blend(PANEL, self.accent, .32), dash=(1, 4))
        for i in range(4):
            y = y0 + (y1-y0)*i/3
            self.create_line(x0, y, x1, y, fill=blend(PANEL, self.accent, .32), dash=(1, 4))
        if len(self.locations) > 1:
            coords = [value for pair in self.locations for value in pair]
            self.create_polygon(*coords, self.locations[-1][0], y1, self.locations[0][0], y1,
                                outline="", fill=blend(PANEL, self.accent, .19))
            self.create_line(*coords, fill=blend(PANEL, self.accent, .62), width=2)
        self.create_text(18, self.winfo_height()-8, text=plot["title"], anchor="sw", fill=MUTED, font=(FONT, 8))

    def draw_motion(self):
        self.delete("motion")
        if self.data is None or self.winfo_width() < 106 or self.winfo_height() < 70:
            return
        if self.locations:
            index = min(int(self.progress*len(self.locations)), len(self.locations)-1)
            used = self.locations[:index+1]
            if len(used) > 1:
                self.create_line(*(value for pair in used for value in pair),
                                 fill=self.accent, width=3, capstyle="round", tags="motion")
            x, y = used[-1]
            self.marker(x, y, self.accent)
        elif self.data.get("frames"):
            self.draw_matrix_frame()
        elif not self.data.get("plot"):
            self.draw_error_preview()

    def marker(self, x, y, tone):
        self.create_oval(x-8, y-8, x+8, y+8, outline=blend(WHITE, tone, .51), width=1, tags="motion")
        self.create_oval(x-5, y-5, x+5, y+5, fill=tone, outline=WHITE, width=2, tags="motion")

    def draw_matrix_frame(self):
        frames = self.data["frames"]
        index = min(int(self.progress*len(frames)), len(frames)-1)
        matrix = frames[index]["matrix"]
        previous = frames[max(0, index-1)]["matrix"]
        rows, cols = len(matrix), len(matrix[0])
        cell_w = min(56, (self.winfo_width()-50)/cols)
        cell_h = min(21, (self.winfo_height()-57)/rows)
        x0 = (self.winfo_width()-cols*cell_w)/2
        for i, row in enumerate(matrix):
            changed = row != previous[i]
            for j, value in enumerate(row):
                x, y = x0+j*cell_w, 30+i*cell_h
                color = self.accent if changed else blend(PANEL, self.accent, .22 if j == cols-1 else .1)
                self.create_rectangle(x+2, y+1, x+cell_w-2, y+cell_h-2, fill=color,
                                      outline="", tags="motion")
                self.create_text(x+cell_w/2, y+cell_h/2, text=f"{value:.3g}", fill=WHITE if changed else INK,
                                 font=(MONO, 9), tags="motion")
        self.create_text(self.winfo_width()-16, self.winfo_height()-8, anchor="se", fill=MUTED,
                         text=f"{index+1}/{len(frames)}", font=(MONO, 8), tags="motion")

    def draw_error_preview(self):
        exact, estimate = (self.data["rows"][i][1] for i in (0, 1))
        w, h = self.winfo_width(), self.winfo_height()
        left, right, y = w*.23, w*.77, h*.52
        if estimate < exact:
            left, right = right, left
        if estimate == exact:
            left = right = w*.5
        self.create_line(20, y, w-20, y, fill=blend(PANEL, self.accent, .45), width=2, tags="motion")
        self.create_line(left, y, right, y, fill=self.accent, width=4, tags="motion")
        self.marker(left, y, self.accent)
        self.marker(right, y, self.accent)
        self.create_text(left, y-13, anchor="s", text="Exact", font=(FONT, 8), fill=INK, tags="motion")
        self.create_text(right, y+13, anchor="n", text="Estimate", font=(FONT, 8), fill=INK, tags="motion")
        cursor = left + (right-left)*self.progress
        self.create_oval(cursor-3, y-3, cursor+3, y+3, fill=WHITE, outline="", tags="motion")


class TracePlayer(tk.Frame):
    """Drive a plot cursor or a sequence of matrix operations."""

    def __init__(self, parent, count, position, redraw, accent):
        super().__init__(parent, bg=FIELD, padx=7, pady=5, highlightbackground=BORDER, highlightthickness=1)
        self.count, self.position, self.redraw = count, position, redraw
        self.timer = None
        self.play_button = button(self, "Play", self.toggle, width=6)
        self.play_button.configure(bg=accent, fg=WHITE, activebackground=INK, activeforeground=WHITE)
        self.play_button.pack(side="left", padx=(0, 5))
        button(self, "‹", lambda: self.seek(self.index-1)).pack(side="left", padx=(0, 2))
        button(self, "›", lambda: self.seek(self.index+1)).pack(side="left", padx=(0, 4))
        self.counter = label(self, bg=FIELD, fg=MUTED, size=9, width=9)
        self.counter.pack(side="right")
        self.slider = ttk.Scale(self, from_=0, to=count-1, variable=position)
        self.slider.pack(side="left", expand=True, fill="x", padx=4)
        self.slider.bind("<ButtonPress-1>", lambda _: self.pause())
        self.slider.bind("<KeyPress>", lambda _: self.pause())
        self.listener = position.trace_add("write", self.refresh)
        self.bind("<Destroy>", self.cleanup, add="+")
        self.refresh()

    @property
    def index(self):
        return round(self.position.get())

    def refresh(self, *_):
        self.counter.configure(text=f"{self.index+1} / {self.count}")
        self.redraw()

    def seek(self, index):
        self.pause()
        self.position.set(max(0, min(self.count-1, index)))

    def toggle(self):
        if self.timer is not None:
            self.pause()
            return
        if self.index >= self.count-1:
            self.position.set(0)
        self.play_button.configure(text="Pause")
        self.timer = self.after(self.interval, self.advance)

    @property
    def interval(self):
        return 320 if self.count < 20 else 85

    def advance(self):
        self.timer = None
        stride = max(1, ceil((self.count-1)/85))
        self.position.set(min(self.index+stride, self.count-1))
        if self.index >= self.count-1:
            self.play_button.configure(text="Replay")
        else:
            self.timer = self.after(self.interval, self.advance)

    def pause(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None
        self.play_button.configure(text="Replay" if self.index >= self.count-1 else "Play")

    def cleanup(self, event):
        if event.widget is self:
            if self.timer is not None:
                self.after_cancel(self.timer)
            self.position.trace_remove("write", self.listener)
