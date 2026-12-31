"""Native, read-only browser for saved RMG mechanisms and profiles."""
import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, ttk
import webbrowser

from .results import latest_run, preview_text, read_run


def text_panel(parent):
    frame = ttk.Frame(parent)
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    text = tk.Text(frame, wrap="none", state="disabled", font=("Consolas", 10),
                   background="#ffffff", foreground="#24364a", relief="flat")
    sy = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
    sx = ttk.Scrollbar(frame, orient="horizontal", command=text.xview)
    text.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    text.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")
    return frame, text


def set_text(widget, value):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", value)
    widget.configure(state="disabled")


class PagedTable(ttk.Frame):
    PAGE_SIZE = 200

    def __init__(self, parent, columns, on_select):
        super().__init__(parent)
        self.rows = []
        self.filtered = []
        self.page = 0
        self.on_select = on_select
        self.search = tk.StringVar()
        tools = ttk.Frame(self)
        tools.pack(fill="x", pady=(0, 5))
        ttk.Label(tools, text="Search").pack(side="left")
        ttk.Entry(tools, textvariable=self.search, width=25).pack(side="left", padx=6, fill="x", expand=True)
        table = ttk.Frame(self)
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=[c[0] for c in columns], show="headings",
                                 selectmode="browse")
        for name, title, width in columns:
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, minwidth=45, stretch=name in ("species", "reaction"))
        sy = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        sx = ttk.Scrollbar(table, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        table.rowconfigure(0, weight=1)
        table.columnconfigure(0, weight=1)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        foot = ttk.Frame(self)
        foot.pack(fill="x", pady=(4, 0))
        self.prev = ttk.Button(foot, text="‹ Previous", command=lambda: self.turn(-1))
        self.prev.pack(side="left")
        self.next = ttk.Button(foot, text="Next ›", command=lambda: self.turn(1))
        self.next.pack(side="right")
        self.info = ttk.Label(foot, text="")
        self.info.pack(side="left", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.selected)
        self.search.trace_add("write", lambda *_: self.filter())
        self.render()

    def set_rows(self, rows):
        self.rows = rows
        self.search.set("")

    def filter(self):
        query = self.search.get().casefold().strip()
        self.filtered = [i for i, row in enumerate(self.rows)
                         if not query or any(query in str(cell).casefold() for cell in row)]
        self.page = 0
        self.render()

    def turn(self, delta):
        self.page += delta
        self.render()

    def render(self):
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)
        self.on_select(None)
        start = self.page * self.PAGE_SIZE
        end = min(len(self.filtered), start + self.PAGE_SIZE)
        for i in self.filtered[start:end]:
            self.tree.insert("", "end", iid=str(i), values=self.rows[i])
        self.info.configure(text=f"{start + 1 if end else 0}–{end} of {len(self.filtered):,}")
        self.prev.configure(state="normal" if self.page else "disabled")
        self.next.configure(state="normal" if end < len(self.filtered) else "disabled")
        if self.filtered[start:end]:
            iid = str(self.filtered[start])
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.on_select(self.filtered[start])

    def selected(self, _=None):
        ids = self.tree.selection()
        self.on_select(int(ids[0]) if ids else None)


class ImagePane(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, background="white")
        sy = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        sx = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.image = None

    def show(self, path=None, empty="No image was generated.", enlarge=False):
        self.canvas.delete("all")
        self.image = None
        try:
            if path:
                image = tk.PhotoImage(master=self.canvas, file=str(path))
                if enlarge and image.width() < 240 and image.height() < 100:
                    image = image.zoom(2)
                self.image = image
                self.canvas.create_image(10, 10, anchor="nw", image=image)
                self.canvas.configure(scrollregion=(0, 0, image.width()+20, image.height()+20))
                self.canvas.xview_moveto(0)
                self.canvas.yview_moveto(0)
                return
        except (tk.TclError, OSError) as exc:
            empty = f"Image could not be loaded: {exc}"
        self.canvas.create_text(12, 15, text=empty, anchor="nw", fill="#58697b", width=400)
        self.canvas.configure(scrollregion=(0, 0, 420, 80))


class ResultsView(ttk.Frame):
    def __init__(self, parent, project_root):
        super().__init__(parent, padding=10)
        self.project_root = project_root
        self.data = None
        self.request = 0
        self.events = queue.Queue()
        tools = ttk.Frame(self)
        tools.pack(fill="x")
        ttk.Button(tools, text="Latest run", command=self.open_latest).pack(side="left")
        ttk.Button(tools, text="Open saved run…", command=self.browse).pack(side="left", padx=5)
        self.folder_btn = ttk.Button(tools, text="Open folder", command=self.open_folder, state="disabled")
        self.folder_btn.pack(side="right")
        self.html_btn = ttk.Button(tools, text="Official HTML report", command=self.open_html, state="disabled")
        self.html_btn.pack(side="right", padx=5)

        self.title = ttk.Label(self, text="No results loaded", font=("Segoe UI", 15, "bold"))
        self.title.pack(anchor="w", pady=(11, 2))
        self.path_label = ttk.Label(self, text="Run a case or open a saved run folder.")
        self.path_label.pack(anchor="w", fill="x")
        cards = ttk.Frame(self)
        cards.pack(fill="x", pady=9)
        self.values = {}
        for caption in ("Core species", "Core reactions", "RMG version", "Run status"):
            box = tk.Frame(cards, background="#e5edf4", padx=12, pady=8)
            box.pack(side="left", fill="both", expand=True, padx=(0, 5))
            tk.Label(box, text=caption, background="#e5edf4", foreground="#465d70",
                     font=("Segoe UI", 9)).pack(anchor="w")
            label = tk.Label(box, text="—", background="#e5edf4", foreground="#16334b",
                             font=("Segoe UI", 14, "bold"))
            label.pack(anchor="w")
            self.values[caption] = label
        self.notice = ttk.Label(self, foreground="#785620", wraplength=790)
        self.notice.pack(anchor="w", fill="x", pady=(0, 4))
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        self._build_species()
        self._build_reactions()
        self._build_profiles()
        from .analysis import Analysis
        self.analysis = Analysis(self.tabs)
        self.tabs.add(self.analysis, text="Analysis")
        self._build_files()
        self.after(100, self.poll)

    def _build_species(self):
        tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(tab, text="Species")
        pane = ttk.Panedwindow(tab, orient="horizontal")
        pane.pack(fill="both", expand=True)
        self.species_table = PagedTable(pane, [("species", "Core species", 250)], self.show_species)
        right = ttk.Frame(pane, padding=(8, 0))
        self.species_heading = ttk.Label(right, text="Select a species", font=("Segoe UI", 12, "bold"))
        self.species_heading.pack(anchor="w", pady=(0, 5))
        image_frame = ttk.Frame(right, height=125)
        image_frame.pack(fill="x", pady=(0, 5))
        image_frame.pack_propagate(False)
        self.species_image = ImagePane(image_frame)
        self.species_image.pack(fill="both", expand=True)
        detail, self.species_detail = text_panel(right)
        detail.pack(fill="both", expand=True)
        pane.add(self.species_table, weight=1)
        pane.add(right, weight=2)

    def _build_reactions(self):
        tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(tab, text="Reactions")
        self.units = ttk.Label(tab, text="Arrhenius fields are displayed in their original CHEMKIN units.")
        self.units.pack(anchor="w", pady=(0, 5))
        pane = ttk.Panedwindow(tab, orient="vertical")
        pane.pack(fill="both", expand=True)
        self.reaction_table = PagedTable(pane, [
            ("index", "#", 48), ("reaction", "Reaction equation", 310),
            ("source", "Family / source", 160), ("a", "A", 100), ("n", "n", 70), ("ea", "Ea", 80)
        ], self.show_reaction)
        detail, self.reaction_detail = text_panel(pane)
        pane.add(self.reaction_table, weight=3)
        pane.add(detail, weight=2)

    def _build_profiles(self):
        tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(tab, text="Simulation profiles")
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="Saved profile").pack(side="left")
        self.profile_box = ttk.Combobox(top, state="readonly", width=32)
        self.profile_box.pack(side="left", padx=6)
        self.profile_box.bind("<<ComboboxSelected>>", self.show_profile)
        ttk.Label(top, text="Latest saved iteration first for each reactor").pack(side="left")
        sub = ttk.Notebook(tab)
        sub.pack(fill="both", expand=True)
        self.profile_image = ImagePane(sub)
        sub.add(self.profile_image, text="RMG plot")
        data, self.profile_text = text_panel(sub)
        sub.add(data, text="CSV data")
        self.profile_image.show(empty="No simulation profiles loaded.")

    def _build_files(self):
        tab = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(tab, text="Output files")
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=(0, 5))
        ttk.Label(row, text="File").pack(side="left")
        self.file_box = ttk.Combobox(row, state="readonly")
        self.file_box.pack(side="left", fill="x", expand=True, padx=6)
        self.file_box.bind("<<ComboboxSelected>>", self.show_file)
        frame, self.file_text = text_panel(tab)
        frame.pack(fill="both", expand=True)

    def load(self, path):
        self.request += 1
        token = self.request
        self.title.configure(text="Loading run results…")
        self.notice.configure(text="")
        def worker():
            try:
                self.events.put((token, read_run(path), None))
            except Exception as exc:
                self.events.put((token, None, str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def poll(self):
        try:
            while True:
                token, data, error = self.events.get_nowait()
                if token != self.request:
                    continue
                if error:
                    self.title.configure(text=self.data.folder.name if self.data else "Could not load results")
                    self.notice.configure(text=error + (" Previous run remains displayed." if self.data else ""))
                else:
                    self.show(data)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def show(self, data):
        self.data = data
        mech = data.mechanism
        self.title.configure(text=data.folder.name)
        self.path_label.configure(text=str(data.folder))
        engine = data.metadata.get("engine")
        version = engine.get("version", "Unknown") if isinstance(engine, dict) else "Unknown"
        for key, value in (("Core species", f"{len(mech.species):,}" if mech.source_file else "—"),
                           ("Core reactions", f"{len(mech.reactions):,}" if mech.source_file else "—"),
                           ("RMG version", str(version)),
                           ("Run status", str(data.metadata.get("status", "Unknown")).replace("_", " ").title())):
            self.values[key].configure(text=value)
        self.notice.configure(text=" • ".join(dict.fromkeys(data.warnings)))
        self.folder_btn.configure(state="normal")
        self.html_btn.configure(state="normal" if (data.folder / "output.html").is_file() else "disabled")
        self.species_table.set_rows([(label,) for label in mech.species])
        self.reaction_table.set_rows([(i+1, r.equation, r.source or "—", r.A, r.n, r.Ea)
                                      for i, r in enumerate(mech.reactions)])
        filename = mech.source_file.name if mech.source_file else "No core mechanism"
        self.units.configure(text=f"{filename} · REACTIONS {mech.reaction_units or '(units not declared)'} · Raw CHEMKIN coefficients")
        self.profile_box.configure(values=[p.label for p in data.profiles])
        if data.profiles:
            self.profile_box.current(0)
        else:
            self.profile_box.set("")
        self.show_profile()
        self.file_box.configure(values=[str(p.relative_to(data.folder)) for p in data.files])
        if data.files:
            self.file_box.current(0)
        else:
            self.file_box.set("")
        self.show_file()
        self.analysis.reset(data)

    def show_species(self, index):
        # PagedTable invokes this during construction, before details exist.
        if not hasattr(self, "species_detail"):
            return
        if self.data is None or index is None:
            self.species_heading.configure(text="Select a core species")
            self.species_image.show()
            set_text(self.species_detail, "")
            return
        label = self.data.mechanism.species[index]
        self.species_heading.configure(text=label)
        self.species_image.show(self.data.images.get(label), empty="No exported structure image for this species.", enlarge=True)
        adjacency = self.data.adjacency.get(label, "Adjacency list unavailable.")
        thermo = self.data.mechanism.thermo.get(label, "NASA7 record unavailable.")
        set_text(self.species_detail, f"Adjacency list\n\n{adjacency}\n\nCHEMKIN thermochemistry (original NASA record)\n\n{thermo}")

    def show_reaction(self, index):
        if not hasattr(self, "reaction_detail"):
            return
        value = "" if self.data is None or index is None else "\n".join(self.data.mechanism.reactions[index].lines)
        set_text(self.reaction_detail, value)

    def show_profile(self, _=None):
        i = self.profile_box.current()
        profile = self.data.profiles[i] if self.data and i >= 0 else None
        self.profile_image.show(profile.png if profile else None,
                                empty="No upstream plot for this profile. Select CSV data if available.")
        self._show_preview(self.profile_text, profile.csv if profile else None)

    def show_file(self, _=None):
        i = self.file_box.current()
        self._show_preview(self.file_text, self.data.files[i] if self.data and i >= 0 else None)

    @staticmethod
    def _show_preview(widget, path):
        try:
            set_text(widget, preview_text(path) if path else "No file available.")
        except OSError as exc:
            set_text(widget, f"Could not read file: {exc}")

    def browse(self):
        folder = filedialog.askdirectory(initialdir=self.project_root(), title="Select an individual RMG run folder")
        if folder:
            self.load(folder)

    def open_latest(self):
        try:
            self.load(latest_run(self.project_root()))
        except (ValueError, OSError) as exc:
            self.notice.configure(text=str(exc))

    def open_folder(self):
        if self.data:
            if os.name == "nt":
                os.startfile(self.data.folder)
            else:
                webbrowser.open(self.data.folder.as_uri())

    def open_html(self):
        if self.data and (self.data.folder / "output.html").is_file():
            webbrowser.open((self.data.folder / "output.html").as_uri())
