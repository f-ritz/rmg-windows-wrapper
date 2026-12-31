import ast
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from rmg_desktop.model import GasCase
from rmg_desktop.results import Mechanism, Reaction
from rmg_desktop.studies import advanced, DEFAULTS, compare, validate_document


class Studies(unittest.TestCase):
    def test_baseline(self):
        text = GasCase(**advanced(DEFAULTS.values(), True)).render()
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(),
                         "d1b39fa16db81cc3c6838c826ec256d061caa9d78820baa8b04e96b89d5d4aa8")

    def test_multiple(self):
        case = GasCase(**advanced(["900, 2\n1000,3", "H_Abstraction", "1e-15",
                                   "1e-7", "2000", "0.3"], False))
        calls = [n.value for n in ast.parse(case.render()).body]
        reactors = [c for c in calls if c.func.id == "simpleReactor"]
        self.assertEqual(len(reactors), 3)
        self.assertEqual(ast.literal_eval(reactors[2].keywords[1].value), (3, "bar"))
        model = {k.arg: ast.literal_eval(k.value) for k in calls[-2].keywords}
        self.assertEqual(model["toleranceInterruptSimulation"], 0.3)
        self.assertFalse(model["filterReactions"])

    def test_bad_values(self):
        for kwargs in [dict(extra_conditions=((0, 1),)), dict(atol=float("nan")),
                       dict(edge_limit=0), dict(interrupt=-1)]:
            with self.assertRaises(ValueError):
                GasCase(**kwargs).render()
        with self.assertRaises(ValueError):
            validate_document({"format":"rmg-desktop-1"}, ["Temperature"])

    def test_duplicate_equations(self):
        r = Reaction("A=B", "1", "2", "3")
        report = compare(Mechanism(["A"], [r, r]), Mechanism(["B"], [r]))
        self.assertIn("1 × A=B", report)
        self.assertIn("Shared 1", report)

    @unittest.skipUnless(os.name == "nt" or os.environ.get("DISPLAY"), "Requires Tk display")
    def test_project(self):
        from rmg_desktop.gui import App
        app = App()
        app.withdraw()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = str(Path(tmp)/"test.rmgproj")
                app.replace_source("# hand edit\n")
                widget = next(iter(app.advanced_fields.values()))
                widget.insert("1.0", "1200, 2")
                with patch("tkinter.filedialog.asksaveasfilename", return_value=path):
                    app.save_project()
                app.replace_source("changed")
                widget.delete("1.0", "end")
                with patch("tkinter.filedialog.askopenfilename", return_value=path), patch(
                        "tkinter.messagebox.askyesno", return_value=True):
                    app.open_project()
                    self.assertEqual(app.source.get("1.0", "end-1c"), "# hand edit\n")
                    app.generate()
                    self.assertEqual(app.source.get("1.0","end-1c").count("simpleReactor("), 2)
        finally:
            app.destroy()
