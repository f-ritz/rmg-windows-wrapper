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

    # Two ideal-gas isomers with identical thermochemistry and A -> B at 2/s.
    species = []
    for label in ("A","B"):
        item = ct.Species(label,{"H":1})
        item.thermo = ct.ConstantCp(200,4000,ct.one_atm,[298.15,0,0,21000])
        species.append(item)
    rxn = ct.Reaction(equation="A => B", rate=ct.ArrheniusRate(2.0,0,0))
    reference = ct.Solution(thermo="ideal-gas",kinetics="gas",species=species,reactions=[rxn])
    reference.name = "reference"
    reference.write_yaml(str(root/"model.yaml"))
    run(dict(mode=0,**settings(["800","1","A:1","2","40"],False,False)))
    with (root/"profile.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows)==41
    error = max(abs(float(row["X A"])-math.exp(-2*float(row["Time (s)"]))) for row in rows)
    print("Maximum analytic mole fraction error",error)
    assert error < 1e-6
