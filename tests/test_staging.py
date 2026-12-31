"""Exercise the real guest supervisor without an RMG installation."""
import os
import pathlib
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from rmg_desktop import source


# Fake engine uses the same file-metadata copy operation as the upstream error.
FAKE_ENGINE = r"""
import os, pathlib, shutil, sys
here = pathlib.Path.cwd()
assert here == pathlib.Path(sys.argv[-2])
assert pathlib.Path(sys.argv[-1]) == here / "input.py"
assert (here / "input.py").read_text() == "original input"
assert (here / "data" / "asset.txt").read_text() == "asset"
assert not (here / "desktop.log").exists()
assert not (here / "run.json").exists()
(here / "chemkin").mkdir()
(here / "chemkin" / "chem.inp").write_text("mechanism")
shutil.copy2(here / "chemkin" / "chem.inp", here / "chemkin" / "chem001.inp")
(here / "output.html").write_text("<html>report</html>")
(here / "actual-workspace.txt").write_text(str(here))
(here / "input.py").write_text("engine-changed input")
(here / "run.json").write_text("engine-generated metadata")
(here / "desktop.log").write_text("engine-generated log")
sys.exit(int(sys.argv[1]))
"""


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.home = self.root / "simulated Linux home"
        self.project = self.root / "Windows project with spaces"
        self.data_root = self.home / ".local/share/rmg-desktop"
        self.data_root.mkdir(parents=True)
        self.project.mkdir()
        (self.project / "input.py").write_text("original input")
        (self.project / "run.json").write_text("original provenance")
        (self.project / "desktop.log").write_text("original log")
        (self.project / "data").mkdir()
        (self.project / "data" / "asset.txt").write_text("asset")
        self.guest = {"__name__": "guest_under_test"}
        exec(compile(source.SUPERVISOR, "<guest supervisor>", "exec"), self.guest)

    def run_guest(self, code=0):
        # Simulate DrvFS rejecting every copy of filesystem metadata. The
        # separate fake engine still exercises copy2 on the staged filesystem.
        with patch.object(pathlib.Path, "home", return_value=self.home), patch.object(
            shutil, "copystat", side_effect=PermissionError(1, "Operation not permitted"),
        ):
            return self.guest["main"](["job.stop", str(self.project), sys.executable, "-c", FAKE_ENGINE, str(code)])

    def test_success_uses_native_workspace_and_exports_without_metadata(self):
        self.assertEqual(self.run_guest(), 0)
        workspace = pathlib.Path((self.project / "actual-workspace.txt").read_text())
        self.assertEqual(workspace.parent, self.data_root / "runs")
        self.assertNotEqual(workspace, self.project)
        self.assertFalse(workspace.exists())
        self.assertEqual((self.project / "chemkin" / "chem001.inp").read_text(), "mechanism")
        self.assertTrue((self.project / "output.html").is_file())
        self.assertEqual((self.project / "input.py").read_text(), "original input")
        self.assertEqual((self.project / "run.json").read_text(), "original provenance")
        self.assertEqual((self.project / "desktop.log").read_text(), "original log")

    def test_failed_calculation_exports_partial_results(self):
        self.assertEqual(self.run_guest(7), 7)
        self.assertTrue((self.project / "chemkin" / "chem.inp").is_file())
        self.assertEqual(list((self.data_root / "runs").iterdir()), [])

    def test_export_failure_keeps_staged_results(self):
        real_copyfile = shutil.copyfile

        def copyfile(src, dst):
            if pathlib.Path(dst) == self.project / "output.html":
                raise PermissionError("destination unavailable")
            return real_copyfile(src, dst)

        with patch.object(shutil, "copyfile", side_effect=copyfile):
            self.assertEqual(self.run_guest(), 1)
        retained = list((self.data_root / "runs").iterdir())
        self.assertEqual(len(retained), 1)
        self.assertTrue((retained[0] / "output.html").is_file())
        self.assertEqual((self.project / "run.json").read_text(), "original provenance")

    def test_stop_before_launch(self):
        flag = self.data_root / "job.stop"
        flag.touch()
        self.assertEqual(self.run_guest(), 130)
        self.assertFalse(flag.exists())
        self.assertFalse((self.project / "chemkin").exists())

    @unittest.skipUnless(os.name == "posix", "Linux process groups")
    def test_stop_during_calculation_exports_partial_files(self):
        import threading
        ready = self.root / "ready"
        flag = self.data_root / "job.stop"
        fake = "import pathlib, sys, time; pathlib.Path('partial.txt').write_text('partial'); pathlib.Path(sys.argv[1]).touch(); time.sleep(30)"
        def request_stop():
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not ready.exists():
                time.sleep(.02)
            flag.touch()
        thread = threading.Thread(target=request_stop, daemon=True)
        thread.start()
        with patch.object(pathlib.Path, "home", return_value=self.home):
            result = self.guest["main"](["job.stop", str(self.project), sys.executable, "-c", fake, str(ready)])
        thread.join()
        self.assertNotEqual(result, 0)
        self.assertEqual((self.project / "partial.txt").read_text(), "partial")
        self.assertFalse(flag.exists())


if __name__ == "__main__":
    unittest.main()
