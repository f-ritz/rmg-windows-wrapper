"""Read-only source database explorer. Database text is never evaluated."""
import json
import queue
import re
import threading
import tkinter as tk
from tkinter import ttk
from . import backend, source
from .results_view import text_panel, set_text

CATEGORIES = {"Thermochemistry":"thermo/libraries", "Thermo groups":"thermo/groups",
              "Kinetics libraries":"kinetics/libraries", "Reaction families":"kinetics/families"}

# Run with the managed guest interpreter. Validate the requested path in the guest.
READER = r"""
import json, sys
from pathlib import Path
root = Path(sys.argv[1]).resolve(strict=True)
category, filename = sys.argv[2:]
if filename == "@list": filename = ""
if category not in ('thermo/libraries','thermo/groups','kinetics/libraries','kinetics/families'):
    raise ValueError('Unknown database category')
base = (root / category).resolve(strict=True)
base.relative_to(root)
def valid(p):
    return (p.is_file() and (p.suffix == '.py' or p.name == 'dictionary.txt')
            and p.name != '__init__.py' and p.resolve().is_relative_to(base))
if not filename:
    print(json.dumps(sorted(str(p.relative_to(base)) for p in base.rglob('*') if valid(p))))
else:
    path = base / filename
    if not valid(path) or path.stat().st_size > 64*1024*1024:
        raise ValueError('Unsupported, missing or oversized database file (64 MiB maximum)')
    print(json.dumps(path.read_text(encoding='utf-8-sig',errors='replace'),ensure_ascii=False))
"""


def read(engine, category, filename=""):
    if not isinstance(engine,source.SourceEngine):
        raise ValueError("Choose an installed source engine to browse its database.")
    backend.check(engine)
    script = source.COMMON + '\nexec /usr/bin/python3 -I -c "$2" "$base/RMG-database/input" "$3" "$4"'
    return json.loads(backend.capture(backend.shell(script,engine.build,READER,category,filename or "@list"),timeout=120))


def records(text, filename):
    if filename.endswith("dictionary.txt"):
        return [(block.splitlines()[0],block) for block in re.split(r"\n\s*\n",text.strip()) if block.strip()]
    parts = re.split(r"(?m)(?=^entry\s*\()",text)
    rows = []
    for part in parts:
        if not part.strip():
            continue
        label = re.search(r"""(?m)^\s*label\s*=\s*[ur]*['"](.+?)['"]\s*,?\s*$""",part)
        title = label.group(1) if label else "File description / definitions"
        rows.append((title,part))
    return rows


class Database(ttk.Frame):
    def __init__(self,parent,selected):
        super().__init__(parent,padding=10)
        self.selected = selected
        self.responses = queue.Queue()
        self.serial = 0
        self.files,self.rows = [],[]
        self.engine = None
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.category = ttk.Combobox(bar,state="readonly",values=list(CATEGORIES),width=21)
        self.category.pack(side="left")
        self.category.current(0)
        self.category.bind("<<ComboboxSelected>>",self.refresh)
        ttk.Button(bar,text="Load database",command=self.refresh).pack(side="left",padx=6)
        ttk.Label(bar,text="Filter files").pack(side="left")
        self.filter = ttk.Entry(bar,width=18)
        self.filter.pack(side="left",padx=5)
        self.filter.bind("<KeyRelease>",self.list_files)
        self.file = ttk.Combobox(bar,state="readonly")
        self.file.pack(side="left",fill="x",expand=True)
        self.file.bind("<<ComboboxSelected>>",self.open_file)
        self.status = ttk.Label(self,text="Select an engine and load its database.",wraplength=820)
        self.status.pack(anchor="w",pady=6)
        search = ttk.Frame(self)
        search.pack(fill="x")
        ttk.Label(search,text="Search species, reactions or source text").pack(side="left")
        self.query = ttk.Entry(search)
        self.query.pack(side="left",fill="x",expand=True,padx=6)
        self.query.bind("<Return>",self.search)
        ttk.Button(search,text="Search file",command=self.search).pack(side="left")
        self.count = ttk.Label(search)
        self.count.pack(side="left",padx=5)
        pane = ttk.Panedwindow(self,orient="horizontal")
        pane.pack(fill="both",expand=True,pady=6)
        left = ttk.Frame(pane)
        self.listing = tk.Listbox(left,exportselection=False,width=32)
        scroll = ttk.Scrollbar(left,command=self.listing.yview)
        self.listing.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        self.listing.pack(fill="both",expand=True)
        self.listing.bind("<<ListboxSelect>>",self.detail)
        right,self.text = text_panel(pane)
        pane.add(left,weight=1)
        pane.add(right,weight=3)
        self.after(100,self.poll)

    def start(self,filename=""):
        self.serial += 1
        token = self.serial
        engine,category = self.engine,CATEGORIES[self.category.get()]
        self.rows = []
        self.search()
        self.status.configure(text="Reading installed database…")
        def worker():
            try:
                value = read(engine,category,filename)
                if filename:
                    value = records(value,filename)
                self.responses.put((token,filename,value,None))
            except Exception as e:
                self.responses.put((token,filename,None,str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def refresh(self,event=None):
        self.filter.delete(0,"end")
        self.query.delete(0,"end")
        self.files = []
        self.list_files()
        try:
            self.engine = self.selected()
        except ValueError as exc:
            self.status.configure(text=str(exc))
            return
        self.start()

    def list_files(self,event=None):
        if event and not self.files:
            return
        self.serial += 1
        self.file.set("")
        values = [f for f in self.files if self.filter.get().casefold() in f.casefold()]
        self.file.configure(values=values)
        self.rows = []
        self.search()
        self.status.configure(text=f"{len(values)} files • Choose a file to inspect its records.")

    def open_file(self,event=None):
        if self.file.get():
            self.query.delete(0,"end")
            self.start(self.file.get())

    def poll(self):
        try:
            while True:
                token,name,value,error = self.responses.get_nowait()
                if token != self.serial:
                    continue
                if error:
                    self.status.configure(text=error[:400])
                    continue
                if not name:
                    self.files = value
                    self.list_files()
                else:
                    self.rows = value
                    self.search()
                self.status.configure(text=f"RMG {self.engine.version} • Database {self.engine.database_commit[:12]} • "
                                      + (name or f"{len(value)} files • Choose a file"))
        except queue.Empty:
            pass
        self.after(100,self.poll)

    def search(self,event=None):
        term = self.query.get().casefold().strip()
        self.matches = [r for r in self.rows if not term or term in r[1].casefold()]
        self.listing.delete(0,"end")
        for i in range(0,len(self.matches),500):
            self.listing.insert("end",*[r[0] for r in self.matches[i:i+500]])
        self.count.configure(text=f"{len(self.matches)} records")
        if self.matches:
            self.listing.selection_set(0)
        self.detail()

    def detail(self,event=None):
        indices = self.listing.curselection()
        set_text(self.text,self.matches[indices[0]][1] if indices else "")
