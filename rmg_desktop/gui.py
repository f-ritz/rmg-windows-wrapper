"""Windows-first GUI. No RMG Python modules are imported on the host."""
import os
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import uuid
import webbrowser

from . import __version__
from . import backend
from .model import GasCase, Species
from .results_view import ResultsView

from .studies import StudyControls, advanced

from .jobs import Jobs

class App(Jobs, StudyControls, tk.Tk):
    def __init__(self):
        if os.name == "nt":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RMGDesktop.FritzWolfram")
        super().__init__()
        self.mark = tk.PhotoImage(file=str(Path(__file__).with_name("mark.png")))
        if os.name == "nt":
            self.iconbitmap(default=str(Path(__file__).with_name("rmg.ico")))
        else:
            self.iconphoto(True,self.mark)
        self.title("RMG Desktop · " + __version__)
        self.geometry("1080x760")
        self.minsize(880, 620)
        self.configure(bg="#f4f6f8")
        self.events = queue.Queue()
        self.busy = False
        self.job = None
        self.folder = None
        self.engines = []
        self.engine_var = tk.StringVar()
        self.status = tk.StringVar(value="Checking environment…")
        self.root_dir = tk.StringVar(value=str(Path.home() / "Documents" / "RMG Projects"))
        self.cpus = tk.StringVar(value="1")
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        self.style.configure("TFrame", background="#f4f6f8")
        self.style.configure("TLabel", background="#f4f6f8", foreground="#1d3043", font=("Segoe UI", 10))
        self.style.configure("TButton", font=("Segoe UI", 10), padding=(12, 7))
        self.style.configure("Accent.TButton", background="#125b92", foreground="white")
        self.style.map("Accent.TButton", background=[("active", "#1d73aa"), ("disabled", "#8697a5")])
        self.style.configure("TNotebook.Tab", padding=(10, 8), font=("Segoe UI", 10))
        self.style.map("TNotebook.Tab", background=[("selected","#125b92"),("active","#d4e7f5")],
                       foreground=[("selected","white")])
        self.style.configure("Treeview",rowheight=26,background="white",fieldbackground="white")
        self.style.configure("Treeview.Heading",font=("Segoe UI",10,"bold"))
        header = tk.Frame(self, bg="#16334b", padx=20, pady=15)
        header.pack(fill="x")
        tk.Label(header,image=self.mark,bg="#16334b").pack(side="left",padx=(0,12))
        tk.Label(header, text="RMG Desktop", bg="#16334b", fg="white", font=("Segoe UI", 21, "bold")).pack(side="left")
        tk.Label(header, text="Version "+__version__, bg="#16334b", fg="#c8dbe9", font=("Segoe UI", 10)).pack(side="right")
        top = ttk.Frame(self, padding=12)
        top.pack(fill="x")
        ttk.Label(top, text="Engine").pack(side="left")
        self.eng = ttk.Combobox(top, textvariable=self.engine_var, state="readonly", width=33)
        self.eng.pack(side="left", padx=8)
        self.check_button = ttk.Button(top, text="Check / install RMG", command=lambda: self.check(False))
        self.check_button.pack(side="left")
        ttk.Button(top, text="WSL setup", command=self.setup_wsl).pack(side="left", padx=5)
        ttk.Label(top, textvariable=self.status, wraplength=340).pack(side="right")
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=12, pady=(0,8))
        self.builder = ttk.Frame(tabs, padding=15)
        self.editor = ttk.Frame(tabs, padding=10)
        self.execution = ttk.Frame(tabs, padding=10)
        tabs.add(self.builder, text="Gas reactor")
        tabs.add(self.editor, text="Input file")
        tabs.add(self.execution, text="Execution & output")
        self.results = ResultsView(tabs, lambda: self.root_dir.get())
        tabs.add(self.results, text="Results")
        self.tabs = tabs
        self.fields = {}
        fields = [("Temperature (K)", "1350"), ("Pressure (bar)", "1.0"), ("Termination time (s)", "1000000"),
                  ("Conversion species (optional)", "ethane"), ("Target conversion (fraction)", "0.9"),
                  ("Core tolerance", "0.1"), ("Thermo libraries (comma separated)", "primaryThermoLibrary"),
                  ("Reaction libraries (comma separated)", ""), ("Seed mechanisms (comma separated)", "")]
        for i, (label, value) in enumerate(fields):
            ttk.Label(self.builder, text=label).grid(row=i, column=0, sticky="w", padx=(0,16), pady=3)
            var = tk.StringVar(value=value)
            self.fields[label] = var
            ttk.Entry(self.builder, textvariable=var, width=36).grid(row=i, column=1, sticky="ew", pady=3)
        ttk.Label(self.builder, text="Species (one per line: label, SMILES, mole fraction, reactive true/false)").grid(row=9, column=0, columnspan=2, sticky="w", pady=(13,4))
        self.species = tk.Text(self.builder, height=4, font=("Consolas",11), undo=True)
        self.species.grid(row=10, column=0, columnspan=2, sticky="nsew")
        self.species.insert("1.0","ethane, CC, 1.0, true")
        self.builder.columnconfigure(1, weight=1)
        self.builder.rowconfigure(10, weight=1)
        ttk.Button(self.builder, text="Generate input →", style="Accent.TButton", command=self.generate).grid(row=11,column=1,sticky="e",pady=10)
        buttons = ttk.Frame(self.editor)
        buttons.pack(fill="x", pady=(0,8))
        ttk.Button(buttons, text="Open input.py", command=self.open_input).pack(side="left")
        ttk.Button(buttons, text="Save as…", command=self.save_input).pack(side="left", padx=4)
        self.example_button = ttk.Button(buttons, text="Load official ethane example", command=self.load_example)
        self.example_button.pack(side="left", padx=4)
        ttk.Label(buttons, text="Advanced RMG syntax supported in raw editor").pack(side="right")
        self.source = tk.Text(self.editor, font=("Consolas", 11), wrap="none", undo=True, bg="#ffffff", fg="#24364a")
        sy = ttk.Scrollbar(self.editor, orient="vertical", command=self.source.yview)
        sy.pack(side="right", fill="y")
        self.source.configure(yscrollcommand=sy.set)
        self.source.pack(fill="both", expand=True)
        self.source.insert("1.0",GasCase().render())
        bar = ttk.Frame(self.execution)
        bar.pack(fill="x")
        ttk.Label(bar, text="Project folder").pack(side="left")
        ttk.Entry(bar, textvariable=self.root_dir).pack(side="left",fill="x",expand=True,padx=5)
        ttk.Button(bar,text="Browse",command=self.browse).pack(side="left")
        ttk.Label(bar,text="Processes").pack(side="left",padx=(10,4))
        ttk.Spinbox(bar,from_=1,to=max(os.cpu_count() or 1,1),textvariable=self.cpus,width=5).pack(side="left")
        bar2 = ttk.Frame(self.execution)
        bar2.pack(fill="x", pady=8)
        self.run_button = ttk.Button(bar2, text="Run current input", style="Accent.TButton", command=self.start)
        self.run_button.pack(side="left")
        self.stop_button = ttk.Button(bar2, text="Stop", command=self.cancel, state="disabled")
        self.stop_button.pack(side="left", padx=6)
        ttk.Button(bar2, text="Open run folder", command=lambda:self.open_result(False)).pack(side="left")
        ttk.Button(bar2, text="View results", command=self.view_results).pack(side="left", padx=6)
        ttk.Button(bar2, text="Official HTML", command=lambda:self.open_result(True)).pack(side="left")
        self.metrics = tk.StringVar()
        ttk.Label(self.execution,textvariable=self.metrics,wraplength=800).pack(anchor="w")
        self.add_jobs(tabs)
        from .database import Database
        self.database = Database(tabs,self.selected)
        tabs.add(self.database,text="Database")
        from .tools_view import ToolsView
        self.tools_view = ToolsView(tabs,self)
        tabs.add(self.tools_view,text="Tools")
        self.continuation = None
        self.log = tk.Text(self.execution, bg="#142637", fg="#d6e7f4", font=("Consolas",10), wrap="word", state="disabled")
        scroll = ttk.Scrollbar(self.execution, orient="vertical", command=self.log.yview)
        scroll.pack(side="right",fill="y")
        self.log.configure(yscrollcommand=scroll.set)
        self.log.pack(fill="both",expand=True)
        ttk.Label(self, text="Run trusted inputs only • Source engines can access Windows files and the network", padding=(14,4)).pack(anchor="w")
        self.add_studies(tabs)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(100, self.poll)
        self.after(250, lambda:self.check(True))

    def setup_wsl(self):
        import ctypes
        if self.busy:
            return
        if messagebox.askyesno("Windows setup", "Enable WSL without a default Linux distribution? Approve the Windows prompt, restart if requested, then reopen RMG Desktop. If WSL is already installed, use Windows Update to keep it current."):
            if ctypes.windll.shell32.ShellExecuteW(None, "runas", "wsl.exe", "--install --no-distribution", None, 1) <= 32:
                messagebox.showerror("Windows setup", "WSL setup could not start.")

    def refresh(self):
        self.engines = backend.installed()
        labels = [(f"{e.version} · source {e.build[:8]}" if isinstance(e, backend.source.SourceEngine) else f"{e.version} · Podman {e.image_id[7:15]}") for e in self.engines]
        self.eng.configure(values=labels)
        if labels and self.engine_var.get() not in labels:
            self.engine_var.set(labels[-1])
        return labels

    def selected(self):
        i = self.eng.current()
        if i < 0:
            raise ValueError("Install an RMG engine first.")
        return self.engines[i]

    def event(self, kind, data):
        self.events.put((kind,data))

    def set_busy(self, value):
        self.busy = value
        state = "disabled" if value else "normal"
        for button in (self.check_button,self.example_button,self.run_button):
            button.configure(state=state)
        self.eng.configure(state="disabled" if value else "readonly")

    def work(self, action):
        if self.busy:
            return
        self.set_busy(True)
        def worker():
            try:
                action()
            except Exception as e:
                self.event("error", str(e))
            finally:
                self.event("done",None)
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        while True:
            try: kind,data = self.events.get_nowait()
            except queue.Empty: break
            if kind == "log":
                self.log.configure(state="normal"); self.log.insert("end",data); self.log.see("end"); self.log.configure(state="disabled")
            elif kind == "status":
                self.status.set(data)
            elif kind == "error":
                self.status.set("Action needs attention")
                self.event("log", "\nERROR: "+data+"\n")
                messagebox.showerror("RMG Desktop",data)
            elif kind == "tool_result":
                self.tools_view.finished(*data)
            elif kind == "metrics":
                self.metrics.set(data.strip())
            elif kind == "job_finished":
                row,state = data
                if row:
                    self.table.set(row,"status",state)
            elif kind == "continue_batch":
                self.continuation = data
            elif kind == "done":
                self.set_busy(False); self.job=None; self.stop_button.configure(state="disabled")
                try: self.refresh()
                except Exception as e: messagebox.showerror("Engine registry",str(e))
                if self.continuation:
                    args,self.continuation = self.continuation,None
                    self.continue_batch(*args)
            elif kind == "new_release":
                self.after(150,lambda v=data:self.offer_update(v))
            elif kind == "source":
                self.replace_source(data)
            elif kind == "installed":
                labels=self.refresh()
                if labels: self.engine_var.set(labels[-1])
                self.status.set("RMG "+data+" ready")
            elif kind == "results":
                self.results.load(data)
                self.tabs.select(self.results)
            elif kind == "folder":
                self.folder=Path(data)
        self.after(100,self.poll)

    def check(self, first):
        if backend.WINDOWS and not (backend.app_data() / "managed-wsl").exists():
            if not messagebox.askyesno("Set up RMG", "Install a dedicated Ubuntu environment in WSL2, Micromamba and official RMG sources? This downloads several GB. Windows may require approval and a restart."):
                self.status.set("Setup deferred")
                return
            self.tabs.select(self.execution)
        def action():
            backend.provision(lambda s:self.event("log",s))
            engines=backend.installed()
            try: version=backend.latest_release()
            except Exception as e:
                if engines:
                    self.event("status","Offline • existing engines available")
                    self.event("log",f"Update check failed: {e}\n"); return
                raise
            matches=[e for e in engines if isinstance(e, backend.source.SourceEngine) and e.version==version]
            if matches:
                try:
                    backend.check(matches[-1])
                    self.event("status","RMG "+version+" available"); return
                except RuntimeError: pass
            if not engines:
                self.event("status","Installing RMG "+version+"…")
                engine=backend.install(version,lambda s:self.event("log",s))
                self.event("installed",engine.version)
            else:
                self.event("status","Update available: "+version)
                self.event("new_release",version)
        self.work(action)

    def offer_update(self,version):
        if self.busy:
            self.after(250,lambda:self.offer_update(version)); return
        if messagebox.askyesno("New RMG release",f"Install RMG {version} alongside existing versions?"):
            self.tabs.select(self.execution)
            def action():
                e=backend.install(version,lambda s:self.event("log",s))
                self.event("installed",e.version)
            self.work(action)

    def replace_source(self,s):
        self.source.delete("1.0","end"); self.source.insert("1.0",s); self.tabs.select(self.editor)

    def generate(self):
        try:
            values=[v.get().strip() for v in self.fields.values()]
            rows=[]
            for line in self.species.get("1.0","end").splitlines():
                if not line.strip(): continue
                label,smiles,amount,reactive=(x.strip() for x in line.split(","))
                if reactive.lower() not in ("true","false"): raise ValueError("Reactive must be true or false.")
                rows.append(Species(label,smiles,float(amount),reactive.lower()=="true"))
            libs=lambda s:tuple(x.strip() for x in s.split(",") if x.strip())
            case=GasCase(float(values[0]),float(values[1]),float(values[2]),values[3],float(values[4] or "0"),float(values[5]),tuple(rows),libs(values[6]),libs(values[7]),libs(values[8]), **advanced(self.settings().values(), self.filtering.get()))
            if messagebox.askyesno("Generate input","Replace the current input editor contents?"):
                self.replace_source(case.render())
        except Exception as e: messagebox.showerror("Invalid reactor input",str(e))

    def open_input(self):
        path=filedialog.askopenfilename(filetypes=[("RMG input","*.py"),("All files","*.*")])
        if path:
            try: self.replace_source(Path(path).read_text(encoding="utf-8-sig"))
            except Exception as e: messagebox.showerror("Open input",str(e))

    def save_input(self):
        path=filedialog.asksaveasfilename(defaultextension=".py",initialfile="input.py",filetypes=[("RMG input","*.py")])
        if path:
            try: Path(path).write_text(self.source.get("1.0","end-1c"),encoding="utf-8")
            except Exception as e: messagebox.showerror("Save input",str(e))

    def load_example(self):
        try: engine=self.selected()
        except ValueError as e: messagebox.showerror("RMG Desktop",str(e)); return
        if messagebox.askyesno("Official example","Replace the current editor with the upstream ethane example?"):
            self.work(lambda:self.event("source",backend.example(engine)))

    def browse(self):
        path=filedialog.askdirectory()
        if path: self.root_dir.set(path)

    def start(self):
        self.launch_jobs([("", ("Current input", self.source.get("1.0","end-1c"), None))])

    def cancel(self):
        self.halt.set()
        name=self.job
        if name:
            def stop():
                try: backend.stop(name, self.running_engine); self.event("status","Stopping…")
                except Exception as e: self.event("log",f"Stop request: {e}\n")
            threading.Thread(target=stop,daemon=True).start()

    def view_results(self):
        self.tabs.select(self.results)
        if self.folder:
            self.results.load(self.folder)
        else:
            self.results.open_latest()

    def open_result(self,html):
        if not self.folder: messagebox.showinfo("Output","Run a project first."); return
        path=self.folder / "output.html" if html else self.folder
        if not path.exists(): messagebox.showinfo("Output","Output is not available yet."); return
        if html: webbrowser.open(path.resolve().as_uri())
        elif os.name=="nt": os.startfile(path)
        else: webbrowser.open(path.resolve().as_uri())

    def close(self):
        if self.busy:
            messagebox.showinfo("Please wait","A task is active. Stop any running job and wait for it to finish before closing.")
            return
        self.destroy()

def main():
    App().mainloop()

if __name__=="__main__":
    main()
