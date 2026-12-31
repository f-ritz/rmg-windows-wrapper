"""Desktop project documents and study controls. Never evaluate project text."""
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import Counter
from .results import read_run

DEFAULTS = {
    "Additional reactors (K, bar per line)": "",
    "Kinetics families (comma separated, blank for default)": "",
    "Absolute solver tolerance": "1e-16",
    "Relative solver tolerance": "1e-8",
    "Maximum edge species": "100000",
    "Interrupt tolerance (blank follows core)": "",
}


def advanced(values, filtering):
    rows, families, atol, rtol, edge, interrupt = values
    conditions = []
    for i, line in enumerate(rows.splitlines(), 1):
        if not line.strip():
            continue
        try:
            temperature, pressure = map(float, line.split(","))
        except ValueError:
            raise ValueError(f"Additional reactor line {i} requires temperature, pressure.") from None
        conditions.append((temperature, pressure))
    return dict(extra_conditions=tuple(conditions),
                families=tuple(x.strip() for x in families.split(",") if x.strip()),
                atol=float(atol), rtol=float(rtol), edge_limit=int(edge),
                interrupt=float(interrupt) if interrupt.strip() else None, filtering=filtering)


def validate_document(data, labels):
    if not isinstance(data, dict) or data.get("format") != "rmg-desktop-1":
        raise ValueError("Unsupported project format.")
    for name, keys in (("form", labels), ("advanced", DEFAULTS)):
        fields = data.get(name)
        if not isinstance(fields, dict) or set(fields) != set(keys) or not all(
                isinstance(v, str) for v in fields.values()):
            raise ValueError(f"Invalid {name} fields.")
    if type(data.get("filtering")) is not bool or not all(
            isinstance(data.get(k), str) for k in ("species", "input")):
        raise ValueError("Missing project text or filtering setting.")
    return data


def compare(first, second):
    lines = ["Exact text comparison. Species indices may differ across runs.",
             "Kinetic parameters and molecular identity are not compared."]
    for title, a, b in [
        ("Species labels", first.species, second.species),
        ("Reaction equations", [r.equation for r in first.reactions],
         [r.equation for r in second.reactions])]:
        left, right = Counter(a), Counter(b)
        lines.append(f"\n{title}    A {len(a)}    B {len(b)}    Shared {(left & right).total()}")
        for name, diff in (("A only", left-right), ("B only", right-left)):
            lines.append(f"{name} ({diff.total()})")
            lines.extend(f"{count} × {key}" for key, count in sorted(diff.items()))
    return "\n".join(lines)


class StudyControls:
    def add_studies(self, tabs):
        page = ttk.Frame(tabs, padding=16)
        tabs.insert(self.editor, page, text="Advanced")
        page.columnconfigure(1, weight=1)
        self.advanced_fields = {}
        for i, (name, default) in enumerate(DEFAULTS.items()):
            ttk.Label(page, text=name).grid(row=i, column=0, sticky="nw", padx=6, pady=6)
            if i == 0:
                widget = tk.Text(page, height=5, width=30, undo=True)
            else:
                widget = ttk.Entry(page)
                widget.insert(0, default)
            widget.grid(row=i, column=1, sticky="ew", pady=5)
            self.advanced_fields[name] = widget
        self.filtering = tk.BooleanVar(value=True)
        ttk.Checkbutton(page, text="Filter reactions", variable=self.filtering).grid(row=6, column=1, sticky="w")
        ttk.Label(page, text="Additional reactors share the gas form composition and termination criteria.\nAll reactors contribute to one mechanism.").grid(row=7, columnspan=2, sticky="w", pady=12)
        bar = ttk.Frame(page)
        bar.grid(row=8, columnspan=2, sticky="ew")
        for title, callback in [("Open project", self.open_project), ("Save project", self.save_project),
                                ("Compare runs", self.compare_runs), ("Generate input →", self.generate)]:
            ttk.Button(bar, text=title, command=callback).pack(side="left", padx=4)

    def settings(self):
        return {k: w.get("1.0", "end-1c") if isinstance(w, tk.Text) else w.get()
                for k, w in self.advanced_fields.items()}

    def save_project(self):
        path = filedialog.asksaveasfilename(defaultextension=".rmgproj", filetypes=[("RMG project", "*.rmgproj")])
        if not path:
            return
        data = dict(format="rmg-desktop-1", form={k:v.get() for k,v in self.fields.items()},
                    advanced=self.settings(), filtering=self.filtering.get(),
                    species=self.species.get("1.0","end-1c"), input=self.source.get("1.0","end-1c"))
        try:
            Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Save project", str(exc))

    def open_project(self):
        path = filedialog.askopenfilename(filetypes=[("RMG project", "*.rmgproj")])
        if not path:
            return
        try:
            data = validate_document(json.loads(Path(path).read_text(encoding="utf-8")), self.fields)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Open project", str(exc))
            return
        if not messagebox.askyesno("Replace project", "Replace both forms and the current input? Only run trusted projects."):
            return
        for k,v in self.fields.items():
            v.set(data["form"][k])
        for k,w in self.advanced_fields.items():
            start = "1.0" if isinstance(w, tk.Text) else 0
            w.delete(start, "end")
            w.insert(start, data["advanced"][k])
        self.filtering.set(data["filtering"])
        self.species.delete("1.0","end")
        self.species.insert("1.0", data["species"])
        self.replace_source(data["input"])

    def compare_runs(self):
        folders = []
        for name in ("A", "B"):
            folder = filedialog.askdirectory(title=f"Choose saved run {name}", initialdir=self.root_dir.get())
            if not folder:
                return
            folders.append(folder)
        try:
            runs = [read_run(f).mechanism for f in folders]
            if any(not m.species or m.warnings for m in runs):
                raise ValueError("Choose two readable CHEMKIN mechanisms without parser warnings.")
            report = compare(*runs)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Compare runs", str(exc))
            return
        window = tk.Toplevel(self)
        window.title("Compare saved mechanisms")
        from tkinter.scrolledtext import ScrolledText
        box = ScrolledText(window, width=95, height=32)
        box.pack(fill="both", expand=True)
        box.insert("1.0", f"A  {folders[0]}\nB  {folders[1]}\n\n{report}")
        box.configure(state="disabled")
        def save_report():
            path = filedialog.asksaveasfilename(parent=window, defaultextension=".txt",
                                                filetypes=[("Comparison report", "*.txt")])
            if path:
                try:
                    Path(path).write_text(box.get("1.0", "end-1c"), encoding="utf-8")
                except OSError as exc:
                    messagebox.showerror("Export report", str(exc), parent=window)
        ttk.Button(window, text="Save comparison report…", command=save_report).pack(pady=6)
