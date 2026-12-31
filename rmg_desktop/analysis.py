"""Read-only analysis of exported data. No engine imports or input execution."""
import csv
import math
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path

R = 8.31446261815324


def number(value):
    x = float(value.replace("D","E").replace("d","e"))
    if not math.isfinite(x):
        raise ValueError("Nonfinite sample")
    return x


def columns(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        labels = next(csv.reader(f), [])
    if len(labels)<2 or not labels[0].strip().lower().startswith("time"):
        raise ValueError("Expected time in the first column.")
    return labels


def samples(path, index):
    points = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        next(rows,None)
        for i,row in enumerate(rows,2):
            if not row:
                continue
            try:
                points.append((number(row[0]),number(row[index])))
            except (ValueError,IndexError):
                raise ValueError(f"Invalid sample on row {i}") from None
    if not points:
        raise ValueError("No numeric samples.")
    return points


def thermo(record, prop):
    lines = [s.partition("!")[0] for s in record.splitlines() if s.partition("!")[0].strip()]
    if len(lines)!=4:
        raise ValueError("Requires a complete fixed-width NASA7 record.")
    low,high,mid = [number(lines[0][a:b]) for a,b in [(45,55),(55,65),(65,73)]]
    if not 0 < low < mid < high:
        raise ValueError("Invalid NASA7 bounds.")
    coeff = [number(line[j*15:j*15+15]) for line,n in zip(lines[1:],(5,5,4)) for j in range(n)]
    points = []
    for i in range(201):
        t = low+(high-low)*i/200
        a,b,c,d,e,f,g = coeff[7:] if t<mid else coeff[:7]
        cp = R*(a+b*t+c*t**2+d*t**3+e*t**4)
        h = R*(a*t+b*t**2/2+c*t**3/3+d*t**4/4+e*t**5/5+f)/1000
        s = R*(a*math.log(t)+b*t+c*t**2/2+d*t**3/3+e*t**4/4+g)
        points.append((t,(cp,h,s)[prop]))
    return points


def connections(mechanism,label):
    for i,r in enumerate(mechanism.reactions,1):
        sides = re.split(r"<=>|=>|=",r.equation)
        if len(sides)!=2:
            continue
        for k,side in enumerate(sides):
            terms = re.sub(r"\(\+[Mm]\)", "", side.replace(" ","")).split("+")
            if any(term==label or re.sub(r"^\d+","",term)==label for term in terms):
                yield (i,"Left" if k==0 else "Right",r.equation,r.source)


def write_csv(path,rows):
    with Path(path).open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.writer(f)
        for row in rows:
            writer.writerow(["'"+x if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@")) else x for x in row])


class Analysis(ttk.Frame):
    def __init__(self,parent):
        super().__init__(parent,padding=6)
        self.files = []
        self.points = []
        self.rows = []
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.mode = ttk.Combobox(bar,state="readonly",width=23,values=[
            "Simulation profile","Sensitivity CSV","NASA7 properties","Reaction pathways"])
        self.mode.current(0)
        self.mode.pack(side="left")
        self.mode.bind("<<ComboboxSelected>>",self.sources)
        self.source = ttk.Combobox(bar,state="readonly")
        self.source.pack(side="left",fill="x",expand=True,padx=6)
        self.source.bind("<<ComboboxSelected>>",self.select)
        ttk.Button(bar,text="Open CSV…",command=self.open_csv).pack(side="left")
        self.export = ttk.Button(bar,text="Export CSV…",command=self.save,state="disabled")
        self.export.pack(side="left",padx=4)
        self.series = ttk.Combobox(self,state="readonly")
        self.series.pack(fill="x",pady=5)
        self.series.bind("<<ComboboxSelected>>",self.plot)
        self.note = ttk.Label(self,wraplength=800)
        self.note.pack(fill="x")
        self.canvas = tk.Canvas(self,bg="white",height=180,highlightthickness=0)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",self.draw)
        self.canvas.bind("<Motion>",self.hover)
        self.links = ttk.Treeview(self,columns=("id","side","equation","source"),show="headings")
        for key,width in zip(self.links["columns"],(55,80,420,160)):
            self.links.heading(key,text=key.title())
            self.links.column(key,width=width,stretch=key=="equation")
        self.scroll = ttk.Scrollbar(self,command=self.links.yview)
        self.links.configure(yscrollcommand=self.scroll.set)
        self.data = None

    def reset(self,data):
        self.data = data
        self.sources()

    def clear(self,msg=""):
        self.points,self.rows = [],[]
        self.links.delete(*self.links.get_children())
        self.export.configure(state="disabled")
        self.note.configure(text=msg)
        self.canvas.delete("all")

    def sources(self,event=None):
        m = self.mode.current()
        self.files = []
        if not self.data:
            return
        if m==0:
            self.files = [p.csv for p in self.data.profiles if p.csv]
        elif m==1:
            self.files = sorted((self.data.folder/"solver").glob("sensitivity*.csv"))
        names = [p.name for p in self.files] if m<2 else list(
            self.data.mechanism.thermo if m==2 else self.data.mechanism.species)
        self.set_names(names)

    def set_names(self,names):
        self.source.set("")
        self.source.configure(values=names)
        if names:
            self.source.current(0)
        self.select()

    def open_csv(self):
        path = filedialog.askopenfilename(filetypes=[("Time series","*.csv")])
        if path:
            if self.mode.current()>1:
                self.mode.current(0)
            self.files = [Path(path)]
            self.set_names([path])

    def select(self,event=None):
        self.clear()
        self.series.set("")
        self.series.configure(values=(),state="disabled")
        self.canvas.pack_forget()
        self.links.pack_forget()
        self.scroll.pack_forget()
        m = self.mode.current()
        if self.source.current()<0:
            self.note.configure(text="No matching output. Sensitivities require upstream sensitivity data." if m==1 else "No matching output.")
            return
        if m==3:
            self.note.configure(text="Direct connections only • Side refers to the written equation. No flux or rate weighting.")
            self.scroll.pack(side="right",fill="y")
            self.links.pack(fill="both",expand=True)
            self.rows = list(connections(self.data.mechanism,self.source.get()))
            self.header = ("Record","Side","Equation","Source")
            for row in self.rows:
                self.links.insert("", "end",values=row)
            self.export.configure(state="normal" if self.rows else "disabled")
            return
        self.canvas.pack(fill="both",expand=True)
        try:
            if m<2:
                self.path = self.files[self.source.current()]
                self.labels = columns(self.path)
            else:
                self.labels = ["Temperature (K)","Cp (J/mol/K)","H (kJ/mol)","S (J/mol/K)"]
            self.series.configure(values=[f"{i}   {v}" for i,v in enumerate(self.labels[1:],1)],state="readonly")
            self.series.current(0)
            self.plot()
        except (ValueError,OSError,csv.Error) as exc:
            self.clear(str(exc))

    def plot(self,event=None):
        self.clear()
        i = self.series.current()+1
        try:
            self.points = thermo(self.data.mechanism.thermo[self.source.get()],i-1) if self.mode.current()==2 else samples(self.path,i)
            self.header = self.labels[0], self.labels[i]
            self.rows = self.points
            self.export.configure(state="normal")
            self.note.configure(text=f"{len(self.points)} samples • Move over the plot to inspect values.")
            self.draw()
        except (ValueError,OSError,ArithmeticError,csv.Error) as exc:
            self.clear(str(exc))

    def draw(self,event=None):
        c = self.canvas
        c.delete("all")
        if not self.points:
            return
        w,h = c.winfo_width()-45,c.winfo_height()-44
        if w<150 or h<50:
            return
        xs,ys = zip(*self.points)
        x,y = min(xs),min(ys)
        dx,dy = max(xs)-x or 1,max(ys)-y or 1
        for i in range(5):
            u,v = 85+(w-85)*i/4,h-(h-16)*i/4
            c.create_line(85,v,w,v,fill="#d6e1ea")
            c.create_text(78,v,text=f"{y+dy*i/4:.4g}",anchor="e")
            c.create_text(u,h+12,text=f"{x+dx*i/4:.4g}")
        c.create_text((85+w)/2,h+31,text=self.header[0])
        self.coords = [(85+(w-85)*(a-x)/dx,h-(h-16)*(b-y)/dy) for a,b in self.points]
        if len(xs)>1:
            c.create_line(*self.coords,fill="#125b92",width=2)
        else:
            c.create_oval(82,h-3,88,h+3,fill="#125b92")

    def hover(self,event):
        if not self.points or len(getattr(self,"coords",[]))!=len(self.points):
            return
        i = min(range(len(self.coords)),key=lambda j:abs(self.coords[j][0]-event.x))
        u,v = self.coords[i]
        self.canvas.delete("cursor")
        self.canvas.create_oval(u-4,v-4,u+4,v+4,fill="#d16f25",tags="cursor")
        self.note.configure(text="    ".join(f"{k} = {v:.7g}" for k,v in zip(self.header,self.points[i])))

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",filetypes=[("CSV","*.csv")])
        if path:
            try:
                write_csv(path,[self.header,*self.rows])
            except OSError as exc:
                messagebox.showerror("Export",str(exc))
