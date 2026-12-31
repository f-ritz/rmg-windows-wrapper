import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from rmg_desktop import backend


class SetupTests(unittest.TestCase):
    def test_resume_after_failed_useradd(self):
        with TemporaryDirectory() as d, patch.object(backend, "WINDOWS", True), patch.object(
                backend, "app_data", return_value=Path(d)), patch.object(
                backend.time, "sleep"), patch.object(backend, "capture") as capture, patch.object(
                backend, "stream", return_value=0) as stream:
            (Path(d) / "managed-wsl").write_text(backend.DISTRO)
            capture.side_effect = [backend.DISTRO, RuntimeError("starting"), "WSL2", "x86_64", ""]
            backend.provision(lambda _: None)
            cmd = stream.call_args.args[0]
            self.assertEqual(cmd[-3:-1], ["/bin/bash", "-ec"])
            self.assertIn("/usr/sbin/useradd -m", cmd[-1])
            self.assertIn("rmgdesktop", capture.call_args.args[0])
            for call in capture.call_args_list:
                self.assertNotIn("--install", call.args[0])
