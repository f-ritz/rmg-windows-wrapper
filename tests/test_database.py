import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from rmg_desktop.database import Database, READER, records

SAMPLE = """name = "Example"
raise RuntimeError('must never run')
entry(
 label = "CH4",
 thermo = NASA(),
)
entry(
 label = 'H2',
)
"""


class ExplorerTests(unittest.TestCase):
    def test_entries(self):
        rows = records(SAMPLE,"lib.py")
        self.assertEqual([x[0] for x in rows[1:]],["CH4","H2"])
        self.assertEqual("".join(r[1] for r in rows), SAMPLE)

    def test_dictionary(self):
        rows = records("H\n1 H u1\n\nAr\n1 Ar u0","dictionary.txt")
        self.assertEqual([r[0] for r in rows],["H","Ar"])

    def test_guest(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)/"thermo"/"libraries"
            base.mkdir(parents=True)
            (base/"test.py").write_text(SAMPLE)
            (base.parent/"other.py").write_text("outside")
            cmd = [sys.executable,"-I","-c",READER,d,"thermo/libraries"]
            self.assertEqual(json.loads(subprocess.check_output(cmd+["@list"])),["test.py"])
            self.assertEqual(json.loads(subprocess.check_output(cmd+["test.py"])),SAMPLE)
            self.assertNotEqual(subprocess.run(cmd+["../other.py"],capture_output=True).returncode,0)

    @unittest.skipUnless(os.name=="nt" or os.environ.get("DISPLAY"),"Tk display")
    def test_search(self):
        import tkinter as tk
        root = tk.Tk()
        root.withdraw()
        try:
            view = Database(root,lambda:None)
            view.rows = records(SAMPLE,"lib.py")
            view.query.insert(0,"ch4")
            view.search()
            self.assertEqual(view.listing.size(),1)
            self.assertIn("NASA",view.text.get("1.0","end"))
            view.query.insert("end","x")
            view.search()
            self.assertFalse(view.text.get("1.0","end").strip())
        finally:
            root.destroy()
