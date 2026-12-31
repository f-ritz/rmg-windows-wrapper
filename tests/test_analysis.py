import csv
import math
from pathlib import Path
import tempfile
import unittest

from rmg_desktop.analysis import columns, samples, thermo, connections, write_csv, R
from rmg_desktop.results import Mechanism, Reaction


class AnalysisTests(unittest.TestCase):
    def test_nasa(self):
        header = "Ar".ljust(45)+f"{200:10.3f}{3000:10.3f}{1000:8.2f}      1"
        coeff = [3,0,0,0,0,0,0,2,0,0,0,0,0,0]
        record = header+"\n"+"\n".join("".join(f"{v:15.8E}" for v in coeff[i:i+5]) for i in (0,5,10))
        self.assertAlmostEqual(thermo(record,0)[0][1],2*R)
        self.assertAlmostEqual(thermo(record,0)[-1][1],3*R)
        self.assertAlmostEqual(thermo(record,1)[0][1],.4*R)
        self.assertAlmostEqual(thermo(record,2)[0][1],2*R*math.log(200))
        with self.assertRaises(ValueError):
            thermo("incomplete",0)

    def test_sensitivity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"sensitivity_1.csv"
            path.write_text('Time (s),"dln[C]/dln[k,1]"\n0,0\n1,-2D-3\n')
            self.assertEqual(len(columns(path)),2)
            self.assertEqual(samples(path,1)[1],(1,-.002))
            path.write_text("Time,x\n0,nan")
            with self.assertRaises(ValueError):
                samples(path,1)

    def test_path(self):
        mech = Mechanism(reactions=[Reaction("2A(1)(+M)<=>B(2)(+M)","1","2","3")])
        self.assertEqual(next(connections(mech,"A(1)"))[1],"Left")
        self.assertFalse(list(connections(mech,"A")))

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"out.csv"
            write_csv(path,[("=formula",-5)])
            with path.open(encoding="utf-8-sig") as f:
                self.assertEqual(next(csv.reader(f)),["'=formula","-5"])
