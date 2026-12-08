"""Blue-gray desktop components and numerical visualizations."""
import tkinter as tk
from tkinter import ttk

BACKGROUND = "#aebfd6"
PANEL = "#cfddef"
FIELD = "#dde8f5"
BORDER = "#99afcb"
HERO = "#c3d6ee"
INK = "#142f44"
BLUE = "#205b7a"
MUTED = "#334f63"
MIST = "#8caec4"
RAIL = "#bacde4"
WHITE = "#ffffff"
FONT = "Segoe UI"
MONO = "Consolas"
FAMILY_ACCENTS = ("#3456ad", "#694596", "#16736b", "#8b500e", "#416b20", "#176785", "#993b36")
INPUT_ACCENTS = {"text": "#3456ad", "image": "#16736b", "voice": "#694596"}


def blend(base, accent, weight):
    channels = (round(int(base[i:i+2], 16)*(1-weight) + int(accent[i:i+2], 16)*weight)
                for i in (1, 3, 5))
    return "#" + "".join(f"{value:02x}" for value in channels)


def label(parent, text="", size=10, *, fg=INK, bg=None, bold=False, **options):
    return tk.Label(parent, text=text, bg=bg or parent.cget("bg"), fg=fg,
                    font=(FONT, size, "bold" if bold else "normal"), **options)


def button(parent, text, action, *, primary=False, quiet=False, **options):
    if primary:
        bg, fg, active = BLUE, WHITE, "#1d3849"
    else:
        bg, fg, active = (PANEL if quiet else FIELD), BLUE, HERO
    return tk.Button(parent, text=text, command=action, bg=bg, fg=fg,
                     activebackground=active, activeforeground=fg, disabledforeground=MUTED,
                     borderwidth=0, highlightthickness=1, highlightcolor=BLUE,
                     highlightbackground=BORDER if not primary else BLUE,
                     padx=11, pady=7, font=(FONT, 10, "bold"), cursor="hand2", **options)


def selected_button(control, selected, accent=BLUE):
    base = accent if selected else blend(PANEL, accent, .09)
    control.configure(bg=base, fg=WHITE if selected else accent, highlightbackground=base,
                      highlightcolor=accent, activebackground=blend(PANEL, accent, .28), activeforeground=INK)


def setup_styles(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=(FONT, 10), foreground=INK)
    style.configure("TCombobox", foreground=INK, fieldbackground=FIELD, background=FIELD,
                    bordercolor=BORDER, arrowcolor=BLUE, padding=6)
    style.map("TCombobox", fieldbackground=[("readonly", FIELD)],
              foreground=[("readonly", INK)], selectbackground=[("readonly", FIELD)],
              selectforeground=[("readonly", INK)])
    root.option_add("*TCombobox*Listbox.background", PANEL)
    root.option_add("*TCombobox*Listbox.foreground", INK)
    root.option_add("*TCombobox*Listbox.selectBackground", HERO)
    root.option_add("*TCombobox*Listbox.selectForeground", INK)
    style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=INK,
                    bordercolor=BORDER, rowheight=30, font=(MONO, 10))
    style.configure("Treeview.Heading", background=HERO, foreground=INK, padding=6)
    style.map("Treeview", background=[("selected", HERO)], foreground=[("selected", INK)])
    style.configure("TScrollbar", background=HERO, troughcolor=FIELD, bordercolor=PANEL,
                    arrowcolor=BLUE, lightcolor=HERO, darkcolor=HERO)
    style.configure("Horizontal.TScale", background=BLUE, troughcolor=HERO, bordercolor=BORDER)
    style.configure("Audio.Horizontal.TProgressbar", background=BLUE, troughcolor=HERO, bordercolor=BORDER)


class ScrollPanel(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=PANEL)
        self.canvas = tk.Canvas(self, bg=PANEL, highlightthickness=0, borderwidth=0)
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scroll.set)
        self.scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = tk.Frame(self.canvas, bg=PANEL)
        self.window = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.window, width=e.width))
        self.body.bind("<Configure>", lambda _: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.bind("<Enter>", self.bind_scroll)
        self.bind("<Leave>", self.unbind_scroll)

    def bind_scroll(self, _):
        self.bind_all("<MouseWheel>", self.scroll_wheel)

    def unbind_scroll(self, _):
        self.unbind_all("<MouseWheel>")

    def scroll_wheel(self, event):
        self.canvas.yview_scroll(-int(event.delta / 120), "units")


def format_value(value):
    if value is None:
        return "—"
    return f"{value:.10g}" if isinstance(value, float) else str(value)


class ResultPlot(tk.Canvas):
    def __init__(self, parent, plot, caption, selected, accent=BLUE):
        super().__init__(parent, bg=PANEL, highlightbackground=BORDER, highlightthickness=1, height=200)
        self.plot, self.caption, self.selected = plot, caption, selected
        self.accent = accent
        self.on_seek = None
        self.bind("<Configure>", self.redraw)
        self.bind("<Motion>", self.move_point)

    def move_point(self, event):
        if not hasattr(self, "x_for"):
            return
        points = self.plot["points"]
        index = min(range(len(points)), key=lambda i: abs(self.x_for(points[i][0]) - event.x))
        if self.on_seek:
            if index != round(self.selected.get()):
                self.on_seek(index)
        else:
            self.selected.set(index)
            self.redraw()

    def redraw(self, _=None):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 160 or h < 100:
            return
        plot, points = self.plot, self.plot["points"]
        markers = plot.get("markers") or []
        xs, ys = zip(*points, *markers)
        xlo, xhi, ylo, yhi = min(xs), max(xs), min(ys), max(ys)
        if xlo == xhi:
            xlo, xhi = xlo - 1, xhi + 1
        if ylo == yhi:
            ylo, yhi = ylo - 1, yhi + 1
        left, right, top, bottom = 65, w - 26, 27, h - 36

        def xf(x):
            return left + (right - left) * ((x - xlo) / (xhi - xlo))

        def yf(y):
            return bottom - (bottom - top) * ((y - ylo) / (yhi - ylo))

        self.x_for = xf
        index = round(self.selected.get())
        coords = [coordinate for x, y in points for coordinate in (xf(x), yf(y))]
        if len(coords) > 2:
            self.create_polygon(*coords, coords[-2], bottom, coords[0], bottom,
                                fill=blend(PANEL, self.accent, .1), outline="")
        for i in range(5):
            ratio = i / 4
            x, y = left + (right - left) * ratio, top + (bottom - top) * ratio
            self.create_line(left, y, right, y, fill=BORDER)
            self.create_line(x, top, x, bottom, fill=BORDER, dash=(2, 4))
            self.create_text(left-7, y, text=f"{(1-ratio)*yhi+ratio*ylo:.3g}", anchor="e",
                             fill=MUTED, font=(MONO, 8))
            self.create_text(x, bottom+12, text=f"{(1-ratio)*xlo+ratio*xhi:.3g}", fill=MUTED, font=(MONO, 8))
        self.create_text(10, 11, text=plot["y"], anchor="w", fill=INK, font=(FONT, 9, "bold"))
        self.create_text(right, h-8, text=plot["x"], anchor="e", fill=INK, font=(FONT, 9, "bold"))
        if len(coords) > 2:
            self.create_line(*coords, fill=blend(PANEL, self.accent, .55), width=2)
            if index > 0:
                self.create_line(*coords[:2*(index+1)], fill=self.accent, width=3, capstyle="round")
        for x, y in markers:
            px, py = xf(x), yf(y)
            self.create_oval(px-3, py-3, px+3, py+3, fill=self.accent, outline="")
        x, y = points[index]
        px, py = xf(x), yf(y)
        self.create_line(px, top, px, bottom, dash=(3,4), fill=self.accent)
        self.create_oval(px-8, py-8, px+8, py+8, outline=blend(WHITE, self.accent, .55), width=1)
        self.create_oval(px-5, py-5, px+5, py+5, fill=self.accent, outline=WHITE, width=2)
        self.caption.set(f'{plot["x"]} = {format_value(x)}   ·   {plot["y"]} = {format_value(y)}')
