"""Serial jobs and recovery from an exported RMG seed."""
import ast
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil
import threading
import uuid
from tkinter import ttk, filedialog, messagebox
from . import backend

SEED_FILES = ("seed/reactions.py", "seed/dictionary.txt", "seed_edge/reactions.py",
              "seed_edge/dictionary.txt", "filters/filters.h5", "filters/species_map.yml")


def recover(folder, engine):
    folder = Path(folder)
    info = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    if info["engine"] != asdict(engine):
        raise ValueError("Select the original engine before restarting.")
    data = (folder / "input.py").read_bytes()
    if hashlib.sha256(data).hexdigest() != info["input_sha256"]:
        raise ValueError("The original input has changed.")
    seed = folder / "seed"
    for item in SEED_FILES:
        path = seed / item
        if seed.is_symlink() or path.parent.is_symlink() or path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or unsafe seed file: {item}")
    source = data.decode("utf-8-sig")
    prefix = "restartFromSeed(path='desktop_restart')\n"
    if source.startswith(prefix):
        source = source[len(prefix):]
    if any(isinstance(node, ast.Name) and node.id == "restartFromSeed" for node in ast.walk(ast.parse(source))):
        raise ValueError("Custom restart instructions require manual review.")
    return prefix + source, seed


def prepare(root, engine, job, cpus):
    label, source, seed = job
    folder = backend.prepare_run(root, source, engine)
    meta = folder / "run.json"
    info = json.loads(meta.read_text(encoding="utf-8"))
    info.update(job_label=label, processes=cpus)
    if seed:
        info["restart_source"] = str(seed)
        for name in SEED_FILES:
            target = folder / "desktop_restart" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(seed / name, target)
    meta.write_text(json.dumps(info, indent=2), encoding="utf-8")
    return folder


class Jobs:
    def add_jobs(self, tabs):
        tab = ttk.Frame(tabs, padding=12)
        tabs.add(tab, text="Jobs")
        self.pending = []
        self.halt = threading.Event()
        bar = ttk.Frame(tab)
        bar.pack(fill="x")
        for title, action in [("Add editor input", self.queue_editor), ("Add files…", self.queue_files),
                              ("Restart saved run…", self.restart_run), ("Remove", self.remove_jobs),
                              ("Run queue", self.run_queue)]:
            ttk.Button(bar, text=title, command=action).pack(side="left", padx=3)
        ttk.Label(tab, text="Run trusted, self-contained inputs only. Jobs use the selected engine, project folder and process count.").pack(anchor="w", pady=10)
        self.table = ttk.Treeview(tab, columns=("name","status","folder"), show="headings")
        for key,title in zip(self.table["columns"], ("Input","State","Run folder")):
            self.table.heading(key,text=title)
        self.table.column("status",width=100,stretch=False)
        scroll = ttk.Scrollbar(tab,command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y")
        self.table.pack(fill="both",expand=True)
        self.table.bind("<Double-1>",self.open_job)

    def open_job(self,event):
        row = self.table.identify_row(event.y)
        if row and self.table.set(row,"folder"):
            self.results.load(Path(self.table.set(row,"folder")))
            self.tabs.select(self.results)

    def enqueue(self,label,source):
        ast.parse(source)
        if not source.strip():
            raise ValueError("Input is empty.")
        row = self.table.insert("", "end", values=(label,"Pending",""))
        self.pending.append((row,(label,source,None)))

    def queue_editor(self):
        try:
            self.enqueue(f"Editor {len(self.table.get_children())+1}",self.source.get("1.0","end-1c"))
        except (ValueError,SyntaxError) as exc:
            messagebox.showerror("Queue input",str(exc))

    def queue_files(self):
        for path in filedialog.askopenfilenames(filetypes=[("RMG inputs","*.py")]):
            try:
                self.enqueue(path,Path(path).read_text(encoding="utf-8-sig"))
            except (ValueError,OSError,SyntaxError) as exc:
                messagebox.showerror("Queue input",f"{path}\n{exc}")

    def remove_jobs(self):
        for row in self.table.selection():
            if self.table.set(row,"status") != "Running":
                self.table.delete(row)
        self.pending[:] = [entry for entry in self.pending if self.table.exists(entry[0])]

    def restart_run(self):
        if self.busy:
            return
        path = filedialog.askdirectory(title="Choose trusted run containing seed and run.json")
        if path and messagebox.askyesno("Restart", "Run the saved input with its latest exported seed in a new folder? Use trusted runs only."):
            try:
                source,seed = recover(path,self.selected())
                self.launch_jobs([("",("Restart "+path,source,seed))])
            except (ValueError, OSError, KeyError, TypeError, SyntaxError) as exc:
                messagebox.showerror("Restart unavailable",str(exc))

    def run_queue(self):
        if self.pending and not self.busy and messagebox.askyesno("Run queue",f"Run {len(self.pending)} trusted inputs sequentially? Stop or failure pauses the queue."):
            self.launch_jobs(list(self.pending))

    def launch_jobs(self, entries):
        if self.busy:
            return
        try:
            engine = self.selected()
            cpus = int(self.cpus.get())
            if cpus < 1:
                raise ValueError("Choose a positive process count.")
            folder = prepare(self.root_dir.get(),engine,entries[0][1],cpus)
        except (ValueError,OSError,SyntaxError) as exc:
            messagebox.showerror("Cannot run",str(exc))
            return
        root = folder.parent
        self.running_engine = engine
        self.halt.clear()
        self.tabs.select(self.execution)
        self.stop_button.configure(state="normal")
        self.status.set("Running RMG…")
        self.batch = entries
        self.next_job(folder,root,engine,cpus)

    def next_job(self,folder,root,engine,cpus):
        row,job = self.batch.pop(0)
        if row:
            self.pending.remove((row,job))
            self.table.set(row,"status","Running")
            self.table.set(row,"folder",str(folder))
        self.folder = folder
        self.job = name = "rmg-desktop-"+uuid.uuid4().hex
        self.metrics.set("Starting "+job[0])
        self.event("log",f"\nRunning {job[0]} in {folder}\n")
        def action():
            try:
                backend.run(engine,folder,name,cpus,lambda s:self.event("metrics" if s.startswith("[resources] ") else "log",s))
            except Exception:
                self.event("job_finished",(row,"Stopped" if self.halt.is_set() else "Failed"))
                raise
            self.event("job_finished",(row,"Completed"))
            self.event("continue_batch",(root,engine,cpus))
        self.work(action)

    def continue_batch(self,root,engine,cpus):
        remaining = [entry for entry in self.batch if entry in self.pending]
        if self.halt.is_set() or not remaining:
            self.status.set("Queue stopped" if self.halt.is_set() else "Run completed")
            self.view_results()
            return
        try:
            folder = prepare(root,engine,remaining[0][1],cpus)
        except (ValueError,OSError,SyntaxError) as exc:
            self.status.set("Queue paused")
            messagebox.showerror("Cannot run",str(exc))
            return
        self.batch = remaining
        self.stop_button.configure(state="normal")
        self.next_job(folder,root,engine,cpus)
