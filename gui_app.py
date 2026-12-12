"""Launch the native Python MathToolbox desktop studio."""
import csv
import os
from pathlib import Path
from queue import Empty, Queue
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4
from threading import Thread


def configure_windows_tk():
    if os.name != "nt":
        return
    directory = Path(sys.base_prefix) / "tcl"
    for variable, kind, startup in (("TCL_LIBRARY", "tcl", "init.tcl"),
                                    ("TK_LIBRARY", "tk", "tk.tcl")):
        if variable in os.environ:
            continue
        library = next((candidate for candidate in sorted(directory.glob(kind+"[0-9]*"), reverse=True)
                        if (candidate / startup).is_file()), None)
        if library is not None:
            try:
                os.environ[variable] = Path(os.path.relpath(library)).as_posix()
            except ValueError:
                os.environ[variable] = library.as_posix()


configure_windows_tk()

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from ai_input import interpret, media_format, prepare_exercise_update, recognize
from desktop_audio import MAX_SECONDS, WAVE_MAPPER, Recorder, input_devices, synthesize_practice_audio, wav_duration
from desktop_motion import StudioPreview, TracePlayer
from desktop_widgets import BACKGROUND, PANEL, FIELD, BORDER, INK, BLUE, MUTED, WHITE, FONT, MONO
from desktop_widgets import FAMILY_ACCENTS, INPUT_ACCENTS, RAIL, ScrollPanel, ResultPlot, blend, button, format_value, label
from desktop_widgets import selected_button, setup_styles
from gemini_input import configured_key, recognize_with_gemini
from method_catalog import FAMILIES, METHODS, FIELD_LABELS
from numerics import solve
from sample_catalog import IMAGE_PRACTICE, VOICE_PRACTICE, format_text_example, text_examples

BASE = Path(__file__).resolve().parent
SAMPLES = BASE / "samples"
MEDIA_LIMIT = 12_000_000


class MathToolbox(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("MathToolbox AI  |  Numerical Methods Studio")
        self.configure(bg=BACKGROUND)
        width, height = min(1300, self.winfo_screenwidth() - 55), min(815, self.winfo_screenheight() - 90)
        self.geometry(f"{width}x{height}")
        self.minsize(940, 610)
        setup_styles(self)
        self.protocol("WM_DELETE_WINDOW", self.close_app)
        self.status = tk.StringVar()
        self.ready_to_solve = tk.BooleanVar()
        self.mode = "text"
        self.method = None
        self.accent = FAMILY_ACCENTS[0]
        self.preview_examples = {}
        self.fields = {}
        self.drafts = {}
        self.text_sample_positions = {}
        self.result = None
        self.media = None
        self.applied_transcript = None
        self.preview = None
        self.revision = 0
        self.jobs = Queue()
        self.recording = Recorder()
        self.record_timer = None
        self.record_started = None
        self.temporary = TemporaryDirectory(prefix="mathtoolbox-")
        self.build()
        self.show_method("bisection")
        self.change_mode("text")
        self.poll_job_timer = self.after(80, self.poll_jobs)


    def build(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        rail = tk.Frame(self, bg=RAIL, width=211, highlightbackground=BORDER, highlightthickness=1)
        rail.grid(row=0, column=0, sticky="ns")
        rail.pack_propagate(False)
        brand = tk.Frame(rail, bg=RAIL)
        brand.pack(fill="x", padx=15, pady=(23, 24))
        label(brand, "∿", 23, fg=WHITE, bg=BLUE, bold=True, width=2).pack(side="left", padx=(0, 9))
        label(brand, "MathToolbox", 14, bold=True).pack(anchor="w")
        label(brand, "AI NUMERICAL STUDIO", 8, fg=MUTED, bold=True).pack(anchor="w")
        label(rail, "METHODS", 9, fg=MUTED, bold=True, anchor="w").pack(fill="x", padx=19, pady=(0, 7))
        self.family_buttons = []
        for i, (name, symbol, _, methods) in enumerate(FAMILIES):
            row = tk.Frame(rail, bg=RAIL)
            row.pack(fill="x", padx=10, pady=3)
            tk.Frame(row, width=4, bg=FAMILY_ACCENTS[i]).pack(side="left", fill="y", padx=(1, 3), pady=4)
            nav = button(row, f"{symbol}   {name}", lambda key=methods[0][0]: self.show_method(key),
                         quiet=True, anchor="w")
            nav.pack(side="left", fill="x", expand=True)
            self.family_buttons.append(nav)
        connection = tk.Frame(rail, bg=FIELD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=7)
        connection.pack(side="bottom", fill="x", padx=12, pady=14)
        try:
            configured_key(None)
            api_status = "Gemini configured"
        except ValueError:
            api_status = "Windows recognition"
        label(connection, "●  " + api_status, 9, fg=BLUE, bold=True, anchor="w").pack(fill="x")
        label(connection, "Media is sent only with approval.", 8, fg=MUTED, anchor="w",
              wraplength=165, justify="left").pack(fill="x")

        work = tk.Frame(self, bg=BACKGROUND)
        work.grid(row=0, column=1, sticky="nsew", padx=17, pady=15)
        work.rowconfigure(1, weight=1)
        work.columnconfigure(0, weight=4, minsize=329)
        work.columnconfigure(1, weight=5, minsize=352)

        self.hero = tk.Frame(work, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        self.hero.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 13))
        self.hero_heading = tk.Frame(self.hero, bg=PANEL)
        self.hero_heading.pack(side="left", padx=(18, 10), pady=9)
        self.hero_kicker = label(self.hero_heading, "CS301  /  NUMERICAL METHODS", 8, fg=BLUE, bold=True)
        self.hero_kicker.pack(anchor="w")
        self.title_label = label(self.hero_heading, size=25, bold=True)
        self.title_label.pack(anchor="w")
        self.subtitle = label(self.hero_heading, size=9, fg=MUTED, wraplength=365, justify="left")
        self.subtitle.pack(anchor="w", pady=(0, 4))
        self.preview_scene = StudioPreview(self.hero)
        self.preview_scene.pack(side="right", fill="both", expand=True)
        self.motion_button = button(self.hero_heading, "Pause preview", self.preview_scene.toggle, quiet=True)
        self.motion_button.pack(anchor="w")
        self.preview_scene.on_pause = lambda paused: self.motion_button.configure(
            text="Resume preview" if paused else "Pause preview")

        editor = tk.Frame(work, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        editor.grid(row=1, column=0, sticky="nsew", padx=(0, 7))
        bar = tk.Frame(editor, bg=PANEL)
        bar.pack(fill="x", padx=15, pady=(13, 9))
        label(bar, "Exercise setup", 16, bold=True).pack(side="left")
        self.sample_button = button(bar, "Generate sample", self.generate_sample, primary=True)
        self.sample_button.pack(side="right")
        scroll = ScrollPanel(editor)
        scroll.pack(fill="both", expand=True, padx=(13, 8), pady=(0, 7))
        self.editor_scroll = scroll.canvas
        inner = scroll.body
        modes = tk.Frame(inner, bg=FIELD, highlightbackground=BORDER, highlightthickness=1)
        modes.pack(fill="x", pady=(0, 9))
        self.mode_buttons = {}
        for mode, name in (("text", "Text"), ("image", "Image"), ("voice", "Voice")):
            control = button(modes, name, lambda key=mode: self.change_mode(key), quiet=True)
            control.pack(side="left", fill="x", expand=True, padx=3, pady=3)
            self.mode_buttons[mode] = control
        self.source = tk.Frame(inner, bg=PANEL)
        self.source.pack(fill="x", padx=2, pady=(0, 9))
        label(inner, "Numerical method", 10, bold=True).pack(anchor="w", padx=2)
        self.method_picker = ttk.Combobox(inner, state="readonly")
        self.method_picker.pack(fill="x", padx=2, pady=4)
        self.method_picker.bind("<<ComboboxSelected>>", self.pick_method)
        self.hint = label(inner, size=9, fg=MUTED, wraplength=300, justify="left")
        self.hint.pack(anchor="w", padx=2, pady=(0, 8))
        self.form = tk.Frame(inner, bg=PANEL)
        self.form.pack(fill="x")
        self.form.columnconfigure((0, 1), weight=1)

        actions = tk.Frame(editor, bg=FIELD, padx=12, pady=7, highlightbackground=BORDER, highlightthickness=1)
        actions.pack(fill="x", padx=12, pady=(0, 11))
        self.actions = actions
        message = label(actions, textvariable=self.status, size=9, fg=BLUE, wraplength=300, justify="left", anchor="w")
        self.status_label = message
        self.status.trace_add("write", self.show_status)
        self.confirm = tk.Checkbutton(actions, text="I reviewed the expression and parameters.",
                                 variable=self.ready_to_solve, command=self.update_solve_button,
                                 bg=FIELD, fg=INK, activebackground=FIELD, activeforeground=INK,
                                 selectcolor=FIELD, highlightthickness=1, highlightbackground=FIELD,
                                 highlightcolor=BLUE, font=(FONT, 9))
        self.confirm.pack(anchor="w", pady=(0, 3))
        self.solve_button = button(actions, "Solve exercise   →", self.run_solver, primary=True)
        self.solve_button.pack(fill="x")

        self.output = tk.Frame(work, bg=PANEL, highlightbackground=BORDER, highlightthickness=1)
        self.output.grid(row=1, column=1, sticky="nsew", padx=(7, 0))
        result_bar = tk.Frame(self.output, bg=PANEL)
        result_bar.pack(fill="x", padx=15, pady=(13, 10))
        label(result_bar, "Solution workspace", 16, bold=True).pack(side="left")
        self.export_button = button(result_bar, "Export CSV", self.export_csv, state="disabled")
        self.export_button.pack(side="right")
        self.answer = tk.Frame(self.output, bg=PANEL)
        self.answer.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.clear_result()

    def show_status(self, *_):
        if self.status.get():
            if not self.status_label.winfo_manager():
                first = self.status_label.master.pack_slaves()[0]
                self.status_label.pack(before=first, fill="x", pady=(0, 5))
        else:
            self.status_label.pack_forget()


    def clear_result(self):
        self.result = None
        self.export_button.configure(state="disabled")
        for child in self.answer.winfo_children():
            child.destroy()
        empty = tk.Frame(self.answer, bg=FIELD, highlightbackground=BORDER, highlightthickness=1)
        empty.pack(fill="both", expand=True)
        content = tk.Frame(empty, bg=FIELD)
        content.place(relx=.5, rely=.48, anchor="center")
        artwork = tk.Canvas(content, width=174, height=86, bg=FIELD, highlightthickness=0)
        artwork.pack(pady=(0, 7))
        for y in (12, 31, 50, 69):
            artwork.create_line(10, y, 165, y, fill=BORDER)
        for x in range(10, 165, 19):
            artwork.create_line(x, 12, x, 69, fill=BORDER)
        points = (15, 63, 42, 50, 67, 57, 94, 29, 116, 40, 149, 18)
        artwork.create_line(*points, fill=self.accent, width=3, smooth=True)
        artwork.create_oval(140, 9, 158, 27, outline=blend(FIELD, self.accent, .52), width=1)
        artwork.create_oval(144, 13, 154, 23, fill=self.accent, outline=WHITE, width=2)
        label(content, "Ready to solve", 17, bold=True).pack()
        label(content, "Verify the exercise and select Solve to see the answer, plot, and calculation steps.",
              size=9, fg=MUTED, wraplength=255, justify="center").pack(pady=(5, 0))

    def values(self):
        return {key: value.get("1.0", "end-1c") if isinstance(value, tk.Text) else value.get()
                for key, value in self.fields.items()}

    def invalidate(self, *_):
        self.ready_to_solve.set(False)
        self.update_solve_button()
        if self.result is not None:
            self.clear_result()

    def transcript_text(self):
        widget = getattr(self, "transcript", None)
        if widget is not None and widget.winfo_exists():
            return widget.get("1.0", "end-1c").strip()
        return ""

    def has_unapplied_transcript(self):
        text = self.transcript_text()
        return text != (self.applied_transcript or "")

    def can_solve(self):
        return (self.ready_to_solve.get() and not self.has_unapplied_transcript()
                and all(str(value).strip() for value in self.values().values()))

    def update_solve_button(self):
        ready = self.can_solve()
        self.solve_button.configure(state="normal" if ready else "disabled",
                                    bg=self.accent if ready else blend(FIELD, self.accent, .12),
                                    highlightbackground=self.accent if ready else BORDER)

    def transcript_changed(self, event):
        widget = event.widget
        if widget.edit_modified():
            widget.edit_modified(False)
            if self.has_unapplied_transcript():
                self.invalidate()

    def apply_method_theme(self, family, method, parameters):
        self.accent = FAMILY_ACCENTS[family]
        wash = blend(PANEL, self.accent, .13)
        self.hero.configure(bg=wash, highlightbackground=blend(PANEL, self.accent, .38))
        for item in (self.hero_heading, self.hero_kicker, self.title_label, self.subtitle):
            item.configure(bg=wash)
        self.hero_kicker.configure(fg=self.accent)
        self.motion_button.configure(bg=wash, fg=self.accent, highlightbackground=wash)
        self.sample_button.configure(bg=self.accent, highlightbackground=self.accent, activebackground=INK)
        action_bg = blend(FIELD, self.accent, .08)
        self.actions.configure(bg=action_bg, highlightbackground=blend(PANEL, self.accent, .3))
        self.status_label.configure(bg=action_bg, fg=self.accent)
        self.confirm.configure(bg=action_bg, activebackground=action_bg, highlightbackground=action_bg)
        if method not in self.preview_examples:
            self.preview_examples[method] = solve(method, parameters)
        self.preview_scene.set_example(self.preview_examples[method], self.accent)

    def show_method(self, method, parameters=None):
        if self.method:
            self.drafts[self.method] = self.values()
        self.method = method
        family, name, example, hint = METHODS[method]
        title, _, description, options = FAMILIES[family]
        self.apply_method_theme(family, method, example)
        self.title_label.configure(text=title)
        self.subtitle.configure(text=description)
        self.family_index = {item[1]:item[0] for item in options}
        self.method_picker.configure(values=list(self.family_index))
        self.method_picker.set(name)
        self.hint.configure(text=hint)
        for i, item in enumerate(self.family_buttons):
            selected_button(item, i == family, FAMILY_ACCENTS[i])
        for child in self.form.winfo_children():
            child.destroy()
        self.fields = {}
        given = self.drafts.get(method, example) if parameters is None else parameters
        row, column = 0, 0
        for field in example:
            wide = field in {"matrix", "data", "f"}
            if wide and column:
                row, column = row + 1, 0
            wrapper = tk.Frame(self.form, bg=PANEL)
            wrapper.grid(row=row, column=column, columnspan=2 if wide else 1, sticky="ew", padx=3, pady=3)
            text = FIELD_LABELS[field]
            if family == 5:
                text = {"f":"Slope f(x, y)", "n":"Number of steps"}.get(field,text)
            label(wrapper, text, 9, fg=MUTED).pack(anchor="w")
            value = str(given.get(field, ""))
            if field in {"matrix", "data"}:
                control = self.textbox(wrapper, 4)
                control.insert("1.0", value)
                control.edit_modified(False)
                control.bind("<<Modified>>", self.matrix_changed)
                self.fields[field] = control
            else:
                variable = tk.StringVar(value=value)
                control = tk.Entry(wrapper, textvariable=variable, bg=FIELD, fg=INK, insertbackground=INK,
                                   font=(MONO,10), relief="flat", highlightthickness=1,
                                   highlightbackground=BORDER, highlightcolor=BLUE)
                control.pack(fill="x", ipady=5)
                variable.trace_add("write", self.invalidate)
                self.fields[field] = variable
            if wide or column:
                row, column = row + 1, 0
            else:
                column = 1
        self.status.set("")
        self.invalidate()

    def matrix_changed(self, event):
        if event.widget.edit_modified():
            event.widget.edit_modified(False)
            self.invalidate()

    def pick_method(self, _):
        self.show_method(self.family_index[self.method_picker.get()])

    def generate_sample(self):
        if self.mode != "text":
            self.load_media_example()
            return
        method = self.method
        examples = text_examples(method)
        index = self.text_sample_positions.get(method, 0)
        title, parameters = examples[index]
        self.text_sample_positions[method] = (index + 1) % len(examples)
        self.show_method(method, parameters)
        text = format_text_example(method, parameters)
        self.display_transcript(text)
        self.applied_transcript = text
        self.status.set(f"Loaded {title.lower()}. Review the fields before solving.")

    @staticmethod
    def textbox(parent, height):
        control = tk.Text(parent, height=height, wrap="word", bg=FIELD, fg=INK, insertbackground=INK,
                          font=(MONO,10), relief="flat", padx=6, pady=4, highlightthickness=1,
                          highlightbackground=BORDER, highlightcolor=BLUE)
        control.pack(fill="x", pady=(3, 0))
        return control


    def change_mode(self, mode):
        if self.recording.active:
            self.end_recording(save=False)
        self.mode = mode
        self.revision += 1
        self.media = None
        self.applied_transcript = None
        self.preview = None
        self.status.set("")
        self.invalidate()
        self.editor_scroll.yview_moveto(0)
        for child in self.source.winfo_children():
            child.destroy()
        for name, control in self.mode_buttons.items():
            selected_button(control, name == mode, INPUT_ACCENTS[name])

        if mode == "text":
            row = tk.Frame(self.source, bg=PANEL)
            row.pack(fill="x")
            button(row, "Interpret typed exercise", self.toggle_text).pack(side="left")
            self.text_area = tk.Frame(self.source, bg=PANEL)
            self.transcript = self.textbox(self.text_area, 3)
            self.transcript.bind("<<Modified>>", self.transcript_changed)
            button(self.text_area, "Apply text", self.apply_text).pack(anchor="w", pady=(4, 1))
            return

        source_card = tk.Frame(self.source, bg=FIELD, padx=7, pady=6,
                               highlightbackground=BORDER, highlightthickness=1)
        source_card.pack(fill="x")
        row = tk.Frame(source_card, bg=FIELD)
        row.pack(fill="x")
        self.choose_button = button(row, "Choose image" if mode == "image" else "Upload WAV", self.choose_media)
        if mode == "voice":
            self.record_button = button(row, "Record voice", self.start_recording, primary=True)
            self.record_button.pack(side="left", padx=(0, 4))
        self.choose_button.pack(side="left")
        if mode == "voice":
            self.build_audio_controls(source_card)
        self.media_caption = label(source_card, "JPG or PNG" if mode == "image" else "Record up to 30 seconds.",
                                   fg=MUTED, size=9, anchor="w", wraplength=300, justify="left")
        self.media_caption.pack(fill="x", pady=(5, 1))
        self.preview_row = tk.Frame(source_card, bg=FIELD)
        self.preview_label = label(self.preview_row, fg=MUTED, size=8, anchor="w")
        self.preview_label.pack(side="left")
        self.preview_button = button(self.preview_row, "Open image" if mode == "image" else "Play audio",
                                     self.open_source)
        self.preview_button.pack(side="right")
        self.recognition_controls = tk.Frame(source_card, bg=FIELD)
        self.gemini_button = button(self.recognition_controls, "Read with Gemini" if mode == "image" else "Transcribe with Gemini",
                                    lambda: self.run_recognition(True), primary=True, state="disabled")
        self.gemini_button.pack(side="left")
        self.windows_button = button(self.recognition_controls, "Windows offline", lambda: self.run_recognition(False),
                                     state="disabled")
        self.windows_button.pack(side="left", padx=4)
        self.text_area = tk.Frame(self.source, bg=PANEL)
        label(self.text_area, "Review or edit the transcript" if mode == "voice" else "Review or edit the extracted text",
              fg=BLUE, size=9, bold=True).pack(anchor="w")
        self.transcript = self.textbox(self.text_area, 3)
        self.transcript.bind("<<Modified>>", self.transcript_changed)
        button(self.text_area, "Apply to exercise", self.apply_text, primary=True).pack(anchor="w", pady=(4, 1))

    def build_audio_controls(self, parent):
        self.microphones = {"Windows default": WAVE_MAPPER}
        try:
            self.microphones.update(input_devices())
        except OSError:
            pass
        label(parent, "Microphone input", 8, fg=MUTED, anchor="w").pack(fill="x", pady=(6, 0))
        self.mic_picker = ttk.Combobox(parent, state="readonly", values=list(self.microphones))
        self.mic_picker.set("Windows default")
        self.mic_picker.pack(fill="x", pady=(2, 3))
        self.meter = ttk.Progressbar(parent, maximum=100, style="Audio.Horizontal.TProgressbar")
        self.meter.pack(fill="x", pady=(2, 0))

    def toggle_text(self):
        if self.text_area.winfo_manager():
            self.text_area.pack_forget()
        else:
            self.text_area.pack(fill="x", pady=(5, 0))
            self.transcript.focus_set()

    def apply_text(self):
        text = self.transcript_text()
        if not text:
            self.invalidate()
            self.status.set("Enter exercise text first.")
            return
        try:
            result = prepare_exercise_update(text, self.applied_transcript, self.method, self.values())
        except ValueError as exc:
            self.invalidate()
            self.status.set(str(exc))
            return
        self.applied_transcript = text
        self.show_method(result["method"], result["params"])
        missing = [FIELD_LABELS[name] for name in METHODS[self.method][2]
                   if not str(result["params"].get(name, "")).strip()]
        if missing:
            self.status.set("Fill in the missing fields before solving: " + ", ".join(missing) + ".")
        else:
            self.status.set("Exercise applied. Review the method and values before solving.")
        self.reveal_parameters()

    def reveal_parameters(self):
        self.update_idletasks()
        bounds = self.editor_scroll.bbox("all")
        if bounds and bounds[3] > 0:
            self.editor_scroll.yview_moveto(max(0, self.method_picker.winfo_y() - 20) / bounds[3])

    def handle_interpretation(self, data):
        method = data.get("method") or self.method
        allowed = METHODS[method][2]
        parameters = {key: value for key, value in data["params"].items() if key in allowed}
        if "max_iter" in allowed and "max_iter" not in parameters:
            parameters["max_iter"] = allowed["max_iter"]
        self.show_method(method, parameters)
        self.status.set(data["message"])

    def choose_media(self):
        allowed = [("Images", "*.png *.jpg *.jpeg")] if self.mode == "image" else [("WAV audio", "*.wav")]
        chosen = filedialog.askopenfilename(parent=self, title="Choose exercise source", filetypes=allowed)
        if chosen:
            self.stage_media(Path(chosen))

    def load_media_example(self, method=None):
        method = method or self.method
        if self.mode == "image":
            self.stage_media(SAMPLES / IMAGE_PRACTICE[method])
            return
        filename, transcript = VOICE_PRACTICE[method]
        clip = SAMPLES / filename
        if clip.is_file():
            self.stage_media(clip)
            return
        self.revision += 1
        self.media = None
        self.preview_row.pack_forget()
        self.recognition_controls.pack_forget()
        self.clear_media_exercise()
        self.media_caption.configure(text="Preparing sample audio.")
        self.status.set("Preparing the voice sample. Transcription starts when you choose a recognizer.")
        text = (SAMPLES / transcript).read_text(encoding="utf-8").strip()
        Thread(target=self.practice_audio_worker, args=(self.revision, filename, text), daemon=True).start()

    def practice_audio_worker(self, ticket, filename, text):
        audio = synthesize_practice_audio(text)
        self.jobs.put((ticket, {"sample_audio": audio, "filename": filename}, None))

    def clear_media_exercise(self):
        self.applied_transcript = None
        self.transcript.delete("1.0", "end")
        self.text_area.pack_forget()
        # A new file must not leave the previous exercise ready to confirm.
        self.show_method(self.method, {})

    def stage_media(self, path):
        try:
            with path.open("rb") as source:
                content = source.read(MEDIA_LIMIT + 1)
            if len(content) > MEDIA_LIMIT:
                raise ValueError("Choose a file smaller than 12 MB.")
            media_format(self.mode, content)
            duration = wav_duration(content) if self.mode == "voice" else None
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))
            return
        self.revision += 1
        self.clear_media_exercise()
        self.media = (path, content)
        name = f"{path.name}  ·  {duration:.1f}s" if duration is not None else path.name
        self.media_caption.configure(text=name)
        self.preview_row.pack(fill="x", pady=(3, 0))
        self.preview_button.configure(state="normal" if os.name=="nt" else "disabled")
        self.recognition_controls.pack(fill="x", pady=(4, 0))
        self.gemini_button.configure(state="normal")
        self.windows_button.configure(state="normal" if os.name=="nt" else "disabled")
        self.preview_label.configure(image="", text="")
        self.preview = None
        if self.mode == "image" and content.startswith(b"\x89PNG") and len(content) >= 24:
            width = int.from_bytes(content[16:20],"big")
            height = int.from_bytes(content[20:24],"big")
            if 0 < width <= 4096 and 0 < height <= 4096:
                try:
                    image = tk.PhotoImage(data=content, master=self)
                    reduction = max(1, (max(width,height)+95)//96)
                    self.preview = image.subsample(reduction,reduction)
                    self.preview_label.configure(image=self.preview)
                except tk.TclError:
                    pass
        self.status.set("Audio ready. Play it back or transcribe it." if duration is not None else "Image ready for recognition.")

    def open_source(self):
        if self.media:
            try:
                if self.mode == "voice":
                    import winsound
                    winsound.PlaySound(str(self.media[0]), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                else:
                    os.startfile(self.media[0])
            except (OSError, RuntimeError) as exc:
                self.status.set(str(exc))


    def start_recording(self):
        try:
            if os.name == "nt":
                import winsound
                winsound.PlaySound(None, 0)
            self.recording.start(self.microphones[self.mic_picker.get()])
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))
            return
        self.revision += 1
        self.media = None
        self.applied_transcript = None
        self.preview_row.pack_forget()
        self.recognition_controls.pack_forget()
        self.text_area.pack_forget()
        self.invalidate()
        self.record_started = monotonic()
        self.record_button.configure(text="Stop recording", command=self.end_recording)
        self.mic_picker.configure(state="disabled")
        self.choose_button.configure(state="disabled")
        self.sample_button.configure(state="disabled")
        self.status.set("Speak into the selected microphone.")
        self.update_recording_meter()

    def update_recording_meter(self):
        elapsed = monotonic() - self.record_started
        try:
            self.meter["value"] = self.recording.poll() * 100
        except (OSError, ValueError) as exc:
            self.end_recording(save=False)
            self.status.set(str(exc))
            return
        self.media_caption.configure(text=f"Recording   {elapsed:04.1f} / {MAX_SECONDS}s")
        if elapsed >= MAX_SECONDS:
            self.end_recording()
        else:
            self.record_timer = self.after(80, self.update_recording_meter)

    def end_recording(self, save=True):
        if self.record_timer is not None:
            self.after_cancel(self.record_timer)
            self.record_timer = None
        self.record_button.configure(text="Record voice", command=self.start_recording)
        self.mic_picker.configure(state="readonly")
        self.choose_button.configure(state="normal")
        self.sample_button.configure(state="normal")
        self.meter["value"] = 0
        self.media_caption.configure(text="Record up to 30 seconds.")
        if not save:
            self.recording.close()
            return
        path = Path(self.temporary.name) / f"Voice-{uuid4().hex[:5]}.wav"
        try:
            self.recording.stop(path)
            self.stage_media(path)
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))

    def run_recognition(self, use_gemini):
        if not self.media:
            return
        mode, (path, content) = self.mode, self.media
        if use_gemini:
            try:
                key = configured_key(None)
            except ValueError as exc:
                self.status.set(str(exc))
                return
            if not messagebox.askyesno("Send exercise to Gemini",
                                       f"Send {path.name} to Google Gemini for recognition?\n\n"
                                       "Google may use free-tier requests to improve its services.",
                                       parent=self):
                return
            engine = lambda: recognize_with_gemini(mode, content, key, True)
        else:
            engine = lambda: recognize(mode, content)
        self.revision += 1
        ticket = self.revision
        self.invalidate()
        self.gemini_button.configure(state="disabled")
        self.windows_button.configure(state="disabled")
        if use_gemini and mode == "voice":
            self.status.set("Gemini is transcribing the selected audio.")
        else:
            self.status.set("Recognizing exercise…")
        Thread(target=self.recognition_worker, args=(ticket, engine), daemon=True).start()

    def recognition_worker(self, ticket, engine):
        try:
            self.jobs.put((ticket, engine(), None))
        except (OSError, ValueError) as exc:
            self.jobs.put((ticket, None, str(exc)))

    def poll_jobs(self):
        try:
            while True:
                ticket, data, error = self.jobs.get_nowait()
                if ticket != self.revision:
                    continue
                if data is not None and "sample_audio" in data:
                    if data["sample_audio"] is None:
                        self.media_caption.configure(text="Sample audio unavailable.")
                        self.status.set("Windows could not create this voice sample. Record your voice or upload a WAV.")
                        continue
                    path = Path(self.temporary.name) / data["filename"]
                    try:
                        path.write_bytes(data["sample_audio"])
                    except OSError:
                        self.media_caption.configure(text="Sample audio unavailable.")
                        self.status.set("The voice sample could not be saved. Record your voice or upload a WAV.")
                    else:
                        self.stage_media(path)
                    continue
                self.gemini_button.configure(state="normal")
                self.windows_button.configure(state="normal" if os.name=="nt" else "disabled")
                if error:
                    self.status.set(error)
                else:
                    self.display_transcript(data["source"])
                    self.handle_interpretation(data)
                    self.applied_transcript = data["source"].strip()
        except Empty:
            pass
        self.poll_job_timer = self.after(80, self.poll_jobs)

    def display_transcript(self, text):
        self.text_area.pack(fill="x", pady=(5, 0))
        self.transcript.delete("1.0", "end")
        self.transcript.insert("1.0", text)

    def run_solver(self):
        if not self.can_solve():
            self.status.set("Apply any transcript edits, fill in missing fields, and review the exercise first.")
            return
        try:
            data = solve(self.method, self.values())
        except (ValueError, ArithmeticError) as exc:
            self.status.set(str(exc))
            return
        self.status.set("")
        self.show_result(data)

    def show_result(self, data):
        for child in self.answer.winfo_children():
            child.destroy()
        self.result = data
        self.export_button.configure(state="normal")
        tk.Frame(self.answer, bg=self.accent, height=4).pack(fill="x")
        card = tk.Frame(self.answer, bg=blend(PANEL, self.accent, .11), padx=12, pady=9,
                        highlightbackground=blend(PANEL, self.accent, .3), highlightthickness=1)
        card.pack(fill="x")
        label(card, data["label"].upper(), 8, fg=self.accent, bold=True).pack(anchor="w")
        value = data["value"]
        label(card, format_value(value), 15 if isinstance(value,str) else 27, fg=self.accent, bold=True,
              justify="left", wraplength=400).pack(anchor="w")
        label(card, data["detail"], 9, fg=MUTED, wraplength=395, justify="left").pack(anchor="w")
        measurements = tk.Frame(self.answer, bg=PANEL)
        measurements.pack(fill="x", pady=7)
        metrics = [data.get("metric"), {"label":"Runtime", "value":f'{data["runtime"]:.3g} ms'},
                   {"label":"Complexity", "value":data["complexity"]}]
        for item in filter(None, metrics):
            tile = tk.Frame(measurements,bg=blend(FIELD, self.accent, .06),padx=8,pady=6,
                            highlightbackground=blend(PANEL, self.accent, .25),highlightthickness=1)
            tile.pack(side="left",fill="both",expand=True,padx=(0,3))
            label(tile,item["label"],8,fg=MUTED).pack(anchor="w")
            label(tile,format_value(item["value"]),9,bold=True).pack(anchor="w")
        if data.get("warning"):
            label(self.answer,data["warning"],9,fg=MUTED,justify="left",wraplength=390).pack(anchor="w")
        options = tk.Frame(self.answer, bg=PANEL)
        options.pack(fill="x", pady=(0, 5))
        self.trace = tk.Frame(self.answer, bg=PANEL)
        self.trace.pack(fill="both",expand=True)
        self.trace_tabs = {}
        has_visual = self.method == "error" or data.get("plot") or data.get("frames")
        if has_visual:
            tab_label = "Compare values" if self.method == "error" else "Visualization"
            self.trace_tabs["visual"] = button(options, tab_label, self.show_visual)
            self.trace_tabs["visual"].pack(side="left", padx=(0,4))
        self.trace_tabs["table"] = button(options, "Calculation table", self.show_table)
        self.trace_tabs["table"].pack(side="left")
        if has_visual:
            self.show_visual()
        else:
            self.show_table()

    def show_table(self):
        for child in self.trace.winfo_children():
            child.destroy()
        for name, tab in self.trace_tabs.items():
            selected_button(tab, name == "table", self.accent)
        self.render_table(self.trace, self.result["columns"], self.result["rows"])

    @staticmethod
    def render_table(parent, columns, rows, highlighted=(), accent=BLUE):
        names = [str(i) for i in range(len(columns))]
        tree = ttk.Treeview(parent, show="headings", columns=names, height=5)
        tree.grid(row=0, column=0, sticky="nsew")
        parent.rowconfigure(0, weight=1)
        parent.columnconfigure(0, weight=1)
        for i, text in enumerate(columns):
            tree.heading(names[i], text=text)
            width = 260 if text=="Operation" else max(69,len(text)*8+12)
            tree.column(names[i], width=width, minwidth=width, anchor="w")
        ybar = ttk.Scrollbar(parent, orient="vertical", command=tree.yview)
        ybar.grid(row=0, column=1, sticky="ns")
        xbar = ttk.Scrollbar(parent, orient="horizontal", command=tree.xview)
        xbar.grid(row=1, column=0, sticky="ew")
        tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        tree.tag_configure("stripe", background=FIELD)
        tree.tag_configure("operation", background=blend(PANEL, accent, .23))
        for i, row in enumerate(rows):
            tags = ("operation",) if i in highlighted else ("stripe",) if i % 2 else ()
            tree.insert("", "end", values=[format_value(value) for value in row], tags=tags)

    def show_visual(self):
        for child in self.trace.winfo_children():
            child.destroy()
        for name, tab in self.trace_tabs.items():
            selected_button(tab, name == "visual", self.accent)
        if self.method == "error":
            self.show_error_comparison()
            return
        caption = tk.StringVar()
        label(self.trace, textvariable=caption, size=9, fg=MUTED, wraplength=390,
              justify="left").pack(anchor="w", pady=(0,4))
        step = tk.DoubleVar(value=0)
        chart = None
        if self.result.get("frames"):
            frames = self.result["frames"]
            count = len(frames)
            label(self.trace, "Row operations", size=10, fg=self.accent, bold=True).pack(
                anchor="w", before=self.trace.pack_slaves()[0])
            main = tk.Frame(self.trace, bg=PANEL)
            main.pack(fill="both",expand=True)
            last_index = -1

            def redraw(_=None):
                nonlocal last_index
                index = round(step.get())
                if index == last_index:
                    return
                last_index = index
                frame = frames[index]
                values = frame["matrix"]
                previous = frames[max(0, index - 1)]["matrix"]
                changed = {i for i, (a, b) in enumerate(zip(values, previous)) if a != b}
                caption.set(frame["title"])
                for child in main.winfo_children():
                    child.destroy()
                labels = [f"x{i+1}" for i in range(len(values[0])-1)] + ["RHS"]
                self.render_table(main, labels, values, changed, self.accent)
        else:
            plot = self.result["plot"]
            label(self.trace, plot["title"], size=10, fg=self.accent, bold=True).pack(anchor="w", before=self.trace.pack_slaves()[0])
            count = len(plot["points"])
            chart = ResultPlot(self.trace, plot, caption, step, self.accent)
            chart.pack(fill="both",expand=True)
            redraw = chart.redraw
        if count > 1:
            player = TracePlayer(self.trace, count, step, redraw, self.accent)
            player.pack(fill="x", pady=(6,1))
            if chart:
                chart.on_seek = player.seek
        else:
            redraw()

    def show_error_comparison(self):
        values = dict(self.result["rows"])
        exact, estimate = values["Exact value"], values["Approximation"]
        comparison = tk.Frame(self.trace, bg=PANEL)
        comparison.pack(fill="x", pady=(5, 0))
        comparison.columnconfigure((0, 1), weight=1, uniform="error-values")
        for i, (name, color) in enumerate((("Exact value", BLUE), ("Approximation", self.accent))):
            card = tk.Frame(comparison, bg=blend(FIELD, color, .10), padx=9, pady=8,
                            highlightbackground=blend(PANEL, color, .40), highlightthickness=1)
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 4) if i == 0 else (4, 0))
            label(card, name, 9, fg=color, bold=True).pack(anchor="w")
            label(card, format_value(values[name]), 16, fg=color, bold=True).pack(anchor="w")
        difference = estimate - exact
        if difference == 0:
            message = "The approximation matches the exact value."
        else:
            direction = "below" if difference < 0 else "above"
            message = f"The approximation is {format_value(abs(difference))} {direction} the exact value."
        label(self.trace, message, 10, fg=self.accent, wraplength=330, justify="left").pack(anchor="w", pady=(10, 3))
        relative = values["Percentage error"]
        if relative is not None:
            label(self.trace, f"Percentage error  {format_value(relative)}%", 9, fg=MUTED).pack(anchor="w")

    def export_csv(self):
        if not self.result:
            return
        destination = filedialog.asksaveasfilename(parent=self, defaultextension=".csv", initialfile=f"{self.method}.csv",
                                                   filetypes=[("CSV spreadsheet","*.csv")])
        if destination:
            try:
                with open(destination,"w",newline="",encoding="utf-8-sig") as output:
                    writer = csv.writer(output)
                    writer.writerow(self.result["columns"])
                    writer.writerows(self.result["rows"])
                self.status.set("Calculation table exported.")
            except OSError as exc:
                self.status.set(str(exc))

    def close_app(self):
        self.after_cancel(self.poll_job_timer)
        self.recording.close()
        if os.name == "nt":
            import winsound
            winsound.PlaySound(None,0)
        self.temporary.cleanup()
        self.destroy()


if __name__ == "__main__":
    MathToolbox().mainloop()
