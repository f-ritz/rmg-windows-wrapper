"""Companion jobs use the selected source engine and isolated Linux staging."""
import json
import math
import os
from pathlib import Path
import shutil
import uuid
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from dataclasses import asdict
from . import backend, source, __version__
from .analysis import Analysis

MODES = ("Cantera reactor", "CHEMKIN to YAML", "Arkane")
FIELDS = ("Temperature (K)", "Pressure (bar)", "Mole ratios", "Duration (s)", "Output intervals")


def settings(values, constant_pressure, adiabatic):
    t,p,mix,duration,n = values
    t,p,duration,n = float(t),float(p),float(duration),int(n)
    if not all(math.isfinite(x) and x>0 for x in (t,p,duration)) or not 1<=n<=10000:
        raise ValueError("Use positive finite conditions and 1–10000 intervals.")
    ratios = {}
    for pair in mix.split(","):
        label,sep,amount = pair.strip().rpartition(":")
        label = label.strip()
        if not sep or not label or label in ratios:
            raise ValueError("Enter unique species:amount pairs separated by commas.")
        value = float(amount)
        if not math.isfinite(value) or value<0:
            raise ValueError("Invalid mole ratio.")
        ratios[label] = value
    if not any(ratios.values()):
        raise ValueError("At least one mole ratio must be positive.")
    return dict(t=t,p=p,mix=ratios,duration=duration,n=n,constant_pressure=constant_pressure,adiabatic=adiabatic)


GUEST = r"""
import csv,json,sys,subprocess
from pathlib import Path
cfg = json.loads(Path("settings.json").read_text(encoding="utf-8"))
mode = cfg["mode"]
if mode == 2:
    out = Path("output").resolve()
    out.mkdir()
    subprocess.run([sys.executable,sys.argv[1],str((Path("project") / cfg["file"]).resolve()),"-o",str(out)],cwd="project",check=True)
else:
    import cantera as ct
    print("Cantera",ct.__version__,flush=True)
    if mode == 1:
        from cantera import ck2yaml
        ck2yaml.convert("model.inp",thermo_file="thermo.dat" if Path("thermo.dat").exists() else None,
                        out_name="model.yaml")
        gas = ct.Solution("model.yaml")
        print("Loaded converted model", gas.n_species, "species",gas.n_reactions,"reactions")
    else:
        gas = ct.Solution("model.yaml")
        gas.TPX = cfg["t"],cfg["p"]*1e5,cfg["mix"]
        cls = ct.IdealGasConstPressureReactor if cfg["constant_pressure"] else ct.IdealGasReactor
        reactor = cls(gas,energy="on" if cfg["adiabatic"] else "off",clone=True)
        network = ct.ReactorNet([reactor])
        with open("profile.csv","w",newline="",encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Time (s)","Temperature (K)","Pressure (Pa)","Volume (m^3)"]+["X "+s for s in gas.species_names])
            for i in range(cfg["n"]+1):
                if i:
                    network.advance(cfg["duration"]*i/cfg["n"])
                writer.writerow([network.time,reactor.T,reactor.phase.P,reactor.volume,*reactor.phase.X])
        print("Wrote profile.csv")
"""

COMMAND = source.COMMON + r"""
exec /usr/bin/python3 -u -c "$4" "$3" "$2" "$mm" run -p "$envdir" python -u -c "$5" "$base/RMG-Py/Arkane.py"
"""


def stage(folder,path,extra,cfg):
    if cfg["mode"]==2:
        if folder.resolve().is_relative_to(path.parent.resolve()):
            raise ValueError("Choose a project output folder outside the Arkane input directory.")
        def guard(directory, names):
            for name in names:
                item = Path(directory)/name
                if item.is_symlink() or getattr(item,"is_junction",lambda:False)():
                    raise ValueError("Arkane project links are unsupported.")
            return []
        shutil.copytree(path.parent,folder/"project",ignore=guard)
    elif cfg["mode"]==1:
        shutil.copyfile(path,folder/"model.inp")
        if extra:
            shutil.copyfile(extra,folder/"thermo.dat")
    else:
        shutil.copyfile(path,folder/"model.yaml")
    (folder/"settings.json").write_text(json.dumps(cfg,indent=2),encoding="utf-8")


def execute(engine,folder,path,extra,cfg,job,emit):
    backend.check(engine)
    folder.mkdir(parents=True)
    meta = dict(engine=asdict(engine),wrapper_version=__version__,started_utc=backend.now(),
                status="running",tool=MODES[cfg["mode"]],input=str(path))
    (folder/"run.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    code = None
    try:
        stage(folder,path,extra,cfg)
        target = str(folder)
        if backend.WINDOWS:
            target = backend.capture(backend.guest("wslpath","-a","-u",target))
        args = backend.shell(COMMAND,engine.build,target,backend.stop_flag(job),source.SUPERVISOR,GUEST)
        with (folder/"desktop.log").open("w",encoding="utf-8") as log:
            def output(line):
                log.write(line)
                log.flush()
                emit(line)
            code = backend.stream(args,output)
        result = folder/("profile.csv","model.yaml","output")[cfg["mode"]]
        if code or not result.exists():
            raise RuntimeError(f"Companion job stopped or failed (exit {code}). See {folder}")
    except Exception:
        backend.finish(folder,"failed_or_stopped",code)
        raise
    backend.finish(folder,"completed",code)
    return result


class ToolsView(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,padding=12)
        self.app = app
        self.folder = None
        self.columnconfigure(1,weight=1)
        self.mode = ttk.Combobox(self,values=MODES,state="readonly")
        self.mode.grid(row=0,column=1,sticky="ew")
        self.mode.current(0)
        self.mode.bind("<<ComboboxSelected>>",self.change)
        ttk.Label(self,text="Calculation").grid(row=0,column=0,sticky="w")
        self.paths = [tk.StringVar(),tk.StringVar()]
        self.labels = []
        self.buttons = []
        for i,v in enumerate(self.paths):
            label = ttk.Label(self)
            label.grid(row=i+1,column=0,sticky="w")
            self.labels.append(label)
            entry = ttk.Entry(self,textvariable=v)
            entry.grid(row=i+1,column=1,sticky="ew",pady=3)
            btn = ttk.Button(self,text="Browse…",command=lambda i=i:self.pick(i))
            btn.grid(row=i+1,column=2)
            self.buttons.append((entry,btn))
        self.vars = []
        self.controls = []
        for i,(key,val) in enumerate(zip(FIELDS,("1000","1","","1","200")),3):
            ttk.Label(self,text=key).grid(row=i,column=0,sticky="w")
            var = tk.StringVar(value=val)
            box = ttk.Entry(self,textvariable=var)
            box.grid(row=i,column=1,sticky="ew",pady=3)
            self.vars.append(var)
            self.controls.append(box)
        self.cp,self.energy = tk.BooleanVar(value=True),tk.BooleanVar(value=False)
        for i,(label,v) in enumerate([("Constant pressure (clear for constant volume)",self.cp),
                                      ("Adiabatic (clear for fixed temperature)",self.energy)],8):
            box = ttk.Checkbutton(self,text=label,variable=v)
            box.grid(row=i,column=1,sticky="w")
            self.controls.append(box)
        self.help = ttk.Label(self,wraplength=760)
        self.help.grid(row=10,columnspan=3,sticky="w",pady=8)
        bar = ttk.Frame(self)
        bar.grid(row=11,columnspan=3,sticky="w")
        ttk.Button(bar,text="Run tool",command=self.run).pack(side="left")
        self.open = ttk.Button(bar,text="Open last output",state="disabled",command=lambda:os.startfile(self.folder))
        self.open.pack(side="left",padx=6)
        self.change()

    def change(self,event=None):
        m = self.mode.current()
        for v in self.paths:
            v.set("")
        self.labels[0].configure(text=("Cantera YAML","CHEMKIN file","Arkane input")[m])
        self.labels[1].configure(text="Separate thermo (optional)" if m==1 else "")
        for widget in self.buttons[1]:
            widget.grid() if m==1 else widget.grid_remove()
        for widget in self.controls:
            widget.configure(state="disabled" if m else "normal")
        self.help.configure(text=("Use exact YAML species names, for example H2:2, O2:1, N2:3.76. Standalone ideal-gas YAML only.",
            "Converts a gas mechanism and checks that Cantera can load the YAML.",
            "Choose a trusted Python input in a dedicated project folder. Its entire folder will be copied.")[m])

    def pick(self,i):
        path = filedialog.askopenfilename()
        if path:
            self.paths[i].set(path)

    def run(self):
        app = self.app
        if app.busy:
            messagebox.showinfo("Tools","Wait for the active task to finish.")
            return
        try:
            engine = app.selected()
            if not isinstance(engine,source.SourceEngine):
                raise ValueError("Select an installed source engine.")
            m = self.mode.current()
            path = Path(self.paths[0].get()).resolve()
            if not path.is_file():
                raise ValueError("Choose an input file.")
            extra = self.paths[1].get() if m==1 else ""
            cfg = settings([v.get() for v in self.vars],self.cp.get(),self.energy.get()) if m==0 else {}
            cfg.update(mode=m,file=path.name)
            folder = Path(app.root_dir.get()).resolve()/("tool-"+uuid.uuid4().hex[:12])
            if m==2 and not messagebox.askyesno("Trusted Arkane project",
                    f"Copy all files under {path.parent} and run {path.name} as trusted Python in WSL?"):
                return
        except (ValueError,OSError) as exc:
            messagebox.showerror("Tools",str(exc))
            return
        app.running_engine = engine
        app.job = name = "rmg-desktop-"+uuid.uuid4().hex
        app.halt.clear()
        app.stop_button.configure(state="normal")
        app.tabs.select(app.execution)
        app.status.set("Running "+MODES[m])
        app.metrics.set("")
        app.event("log",f"\n{MODES[m]} → {folder}\n")
        def action():
            result = execute(engine,folder,path,extra,cfg,name,
                             lambda s:app.event("metrics" if s.startswith("[resources] ") else "log",s))
            app.event("tool_result",(m,result))
        app.work(action)

    def finished(self,m,result):
        self.folder = result.parent
        self.open.configure(state="normal")
        self.app.status.set("Tool completed")
        self.app.tabs.select(self)
        if m==0:
            window = tk.Toplevel(self)
            window.title("Cantera profile · "+self.folder.name)
            window.geometry("900x540")
            plot = Analysis(window)
            plot.pack(fill="both",expand=True)
            plot.mode.configure(values=["Simulation profile"])
            plot.mode.current(0)
            plot.files = [result]
            plot.set_names([result.name])
        elif m==1:
            self.mode.current(0)
            self.change()
            self.paths[0].set(str(result))
            messagebox.showinfo("Conversion complete",f"Loaded YAML for simulation.\n{result}")
        else:
            messagebox.showinfo("Arkane complete",str(result))
