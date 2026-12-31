import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from rmg_desktop.tools_view import GUEST,stage,settings


class Companion(unittest.TestCase):
    def test_settings(self):
        cfg = settings(["800","1","CH4(1):1, Ar:3","0.1","100"],True,False)
        self.assertEqual(cfg["mix"]["CH4(1)"],1)
        self.assertEqual(cfg["n"],100)

    def test_invalid(self):
        for mix in ("A:-1","A:nan","A:1,A:2","A:0","A"):
            with self.assertRaises(ValueError):
                settings(["900","1",mix,"1","5"],True,True)

    def test_arkane(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root/"input folder"
            project.mkdir()
            path = project/"job.py"
            path.write_text("source")
            (project/"support.dat").write_text("support")
            with self.assertRaises(ValueError):
                stage(project/"nested",path,None,dict(mode=2))
            folder = root/"work"
            folder.mkdir()
            stage(folder,path,None,dict(mode=2,file=path.name))
            stub = root/"stub.py"
            stub.write_text("""import sys
from pathlib import Path
assert Path(sys.argv[1]).read_text()=='source'
assert sys.argv[2]=='-o'
(Path(sys.argv[3])/'result').write_text(Path('support.dat').read_text())
""")
            subprocess.run([sys.executable,"-c",GUEST,str(stub)],cwd=folder,check=True)
            self.assertEqual((folder/"output/result").read_text(),"support")
            self.assertFalse((project/"output").exists())

    def test_stage_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"chem.yaml"
            path.write_text("example")
            stage(path.parent,path,None,dict(mode=0))
            self.assertEqual((path.parent/"model.yaml").read_text(),"example")
