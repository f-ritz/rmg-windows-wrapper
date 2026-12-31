import tempfile
import unittest
import os
from pathlib import Path
from unittest.mock import patch
from rmg_desktop import backend, jobs


class JobTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.engine = backend.Engine("4.0.0","sha256:"+"a"*64,"digest","commit","database")
        self.folder = backend.prepare_run(temp.name,"options()",self.engine)
        for name in jobs.SEED_FILES:
            p = self.folder/"seed"/name
            p.parent.mkdir(exist_ok=True,parents=True)
            p.write_text("saved")

    def test_recovery(self):
        text, seed = jobs.recover(self.folder,self.engine)
        self.assertTrue(text.startswith("restartFromSeed("))
        dest = jobs.prepare(self.folder.parent,self.engine,("copy",text,seed),2)
        self.assertNotEqual(dest,self.folder)
        self.assertEqual((dest/"desktop_restart"/jobs.SEED_FILES[0]).read_text(),"saved")
        self.assertEqual((self.folder/"input.py").read_text(),"options()")

    def test_incomplete(self):
        (self.folder/"seed"/jobs.SEED_FILES[-1]).unlink()
        with self.assertRaises(ValueError):
            jobs.recover(self.folder,self.engine)

    def test_engine(self):
        with self.assertRaises(ValueError):
            jobs.recover(self.folder,backend.Engine("4.1.0","sha256:"+"b"*64,"d","c","db"))

    def test_modified(self):
        (self.folder/"input.py").write_text("changed")
        with self.assertRaises(ValueError):
            jobs.recover(self.folder,self.engine)

    @unittest.skipUnless(os.name=="nt" or os.environ.get("DISPLAY"),"Tk display")
    def test_queue(self):
        from rmg_desktop.gui import App
        a = App()
        a.withdraw()
        try:
            a.root_dir.set(str(self.folder.parent))
            a.enqueue("one","options()")
            a.enqueue("two","options()")
            with patch.object(a,"selected",return_value=self.engine), patch.object(
                    a,"refresh"), patch.object(a,"view_results"), patch.object(
                    backend,"run") as run, patch("tkinter.messagebox.askyesno",return_value=True):
                a.run_queue()
                for i in range(100):
                    if not a.busy:
                        break
                    import time
                    time.sleep(.01)
                    a.poll()
                self.assertEqual(run.call_count,2)
                self.assertFalse(a.pending)
                self.assertEqual([a.table.set(r,"status") for r in a.table.get_children()],["Completed"]*2)
        finally:
            a.destroy()
