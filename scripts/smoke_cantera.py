"""Exercise the actual guest code in an isolated CI environment."""
import csv
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import cantera as ct
from cantera import yaml2ck
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rmg_desktop.tools_view import GUEST,settings

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    def run(cfg):
        (root/"settings.json").write_text(json.dumps(cfg))
        subprocess.run([sys.executable,"-c",GUEST],cwd=root,check=True)
    gas = ct.Solution("h2o2.yaml")
    yaml2ck.convert(gas,mechanism_path=root/"model.inp",thermo_path=root/"thermo.dat")
    run(dict(mode=1))
    converted = ct.Solution(str(root/"model.yaml"))
    assert (gas.n_species,gas.n_reactions)==(converted.n_species,converted.n_reactions)
    for cp in (False,True):
        for energy in (False,True):
            cfg = settings(["900","1","H2:2,O2:1,N2:3.76","0.00001","10"],cp,energy)
            run(dict(mode=0,**cfg))
            with (root/"profile.csv").open() as f:
                rows = list(csv.reader(f))[1:]
            assert len(rows)==11 and math.isclose(float(rows[-1][0]),cfg["duration"])
            for row in rows:
                t,T,P,V,*X = map(float,row)
                assert math.isclose(sum(X),1,abs_tol=1e-7)
                assert math.isclose(P,1e5,rel_tol=1e-6) if cp else math.isclose(V,1)
                if not energy:
                    assert math.isclose(T,900)
    print("Cantera conversion and four reactor configurations passed")
