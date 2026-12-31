import ast
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from rmg_desktop.model import GasCase, Species
from rmg_desktop import backend

class ModelTests(unittest.TestCase):
    def test_default(self):
        tree=ast.parse(GasCase().render())
        self.assertEqual([x.value.func.id for x in tree.body], ["database","species","simpleReactor","simulator","model","options"])
        reactor=tree.body[2].value
        self.assertEqual(ast.literal_eval(reactor.keywords[0].value), (1350,"K"))
        self.assertEqual(ast.literal_eval(reactor.keywords[2].value), {"ethane":1.0})

    def test_invalid(self):
        for case in [GasCase(pressure=0),GasCase(temperature=float("nan")),GasCase(species=(Species("x","C",0.5),)),GasCase(conversion_species="missing"),GasCase(tolerance=1.5)]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                case.render()

    def test_input_string_not_executed(self):
        src=GasCase(conversion_species="",species=(Species("x'); attack() #","C",1),)).render()
        self.assertEqual(len(ast.parse(src).body),6)

class BackendTests(unittest.TestCase):
    def setUp(self):
        self.engine=backend.Engine("4.0.0","sha256:"+"a"*64,"digest","rmg-commit","db-commit")

    def test_version(self):
        self.assertEqual(backend.version_tag("v4.0.0"),"4.0.0")
        for tag in ("latest","4.0.0-rc1","4.0.0; evil"):
            with self.assertRaises(ValueError): backend.version_tag(tag)

    @patch.object(backend,"WINDOWS",False)
    def test_run_isolation(self):
        with TemporaryDirectory() as d:
            folder=backend.prepare_run(d,GasCase().render(),self.engine)
            self.assertTrue((folder/"input.py").exists())
            data=json.loads((folder/"run.json").read_text())
            self.assertEqual(data["engine"]["image_id"],self.engine.image_id)
            cmd=backend.run_command(self.engine,folder,"test",2)
            self.assertIn(self.engine.image_id[7:],cmd)
            self.assertIn("none",cmd)
            self.assertIn("/work/input.py",cmd)
            self.assertNotIn("latest",cmd)
            backend.finish(folder,"completed",0)
            self.assertEqual(json.loads((folder/"run.json").read_text())["status"],"completed")
            self.assertNotEqual(folder,backend.prepare_run(d,GasCase().render(),self.engine))

    def test_registry_keeps_versions(self):
        with TemporaryDirectory() as d,patch.object(backend,"app_data",return_value=Path(d)):
            backend.save_engine(self.engine)
            second=backend.Engine("4.1.0","sha256:"+"b"*64,"digest","rmg-commit","db-commit")
            backend.save_engine(second)
            self.assertEqual(backend.installed(),[self.engine,second])

    def test_failed_build_does_not_register(self):
        with patch.object(backend,"WINDOWS",False),patch.object(backend,"stream",return_value=1),patch.object(backend,"verify_engine") as verify:
            with self.assertRaises(RuntimeError): backend.install("4.0.0",lambda _:None)
            verify.assert_not_called()

if __name__=="__main__":
    unittest.main()

class RuntimeTests(unittest.TestCase):
    @patch.object(backend,"WINDOWS",True)
    def test_wsl(self):
        self.assertEqual(backend.runtime("info"),["wsl.exe","-d",backend.DISTRO,"-u","root","--cd","/","--exec","podman","info"])
    @patch.object(backend,"WINDOWS",True)
    def test_existing_distribution(self):
        with TemporaryDirectory() as d, patch.object(backend,"app_data",return_value=Path(d)), patch.object(backend,"capture",return_value=backend.DISTRO) as call:
            with self.assertRaisesRegex(RuntimeError,"Unrecognized"):
                backend.provision(print)
            call.assert_called_once()

@patch.object(backend, "WINDOWS", False)
class SourceTests(unittest.TestCase):
    def test_install_and_run(self):
        with TemporaryDirectory() as d, patch.object(backend, "app_data", return_value=Path(d)), patch.object(
                backend, "stream", return_value=0) as stream, patch.object(
                backend, "capture", return_value="a"*40+"\n"+"b"*40+"\n"+"c"*64):
            engine = backend.install("v4.0.0", print)
            self.assertEqual(stream.call_args.args[0][-1], "4.0.0")
            self.assertEqual(backend.installed(), [engine])
            cmd = backend.run_command(engine, Path(d)/"a b", "job", 2)
            self.assertIn(str(Path(d).resolve()/"a b"), cmd)
            self.assertIn("job.stop", cmd)
            self.assertNotIn("podman", cmd)
            with patch.object(backend, "capture", return_value="d"*40+"\n"+"b"*40+"\n"+"c"*64):
                with self.assertRaises(RuntimeError):
                    backend.check(engine)

    def test_unverified_install(self):
        with patch.object(backend, "stream", return_value=0), patch.object(
                backend, "capture", side_effect=RuntimeError), patch.object(backend, "save_engine") as save:
            with self.assertRaises(RuntimeError):
                backend.install("4.0.0", print)
            save.assert_not_called()

class LockTests(unittest.TestCase):
    def test_linux_manifest(self):
        path = Path(backend.__file__).with_name("linux-64-4.0.0.lock")
        rows = [s for s in path.read_text().splitlines() if s and not s.startswith("#")]
        self.assertEqual(rows[0], "@EXPLICIT")
        self.assertGreater(len(rows), 100)
        for row in rows[1:]:
            self.assertRegex(row, r"^https://conda\.anaconda\.org/(conda-forge|rmg)/(linux-64|noarch)/[^/]+#[a-f0-9]{64}$")

    @patch.object(backend, "WINDOWS", False)
    def test_future_versions_use_upstream(self):
        with patch.object(backend, "stream", return_value=1) as run:
            with self.assertRaises(RuntimeError):
                backend.install("4.1.0", print)
            self.assertNotIn("stdin", run.call_args.kwargs)
