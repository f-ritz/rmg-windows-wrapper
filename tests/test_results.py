from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from rmg_desktop.results import latest_run, parse_chemkin, preview_text, read_run


CHEMKIN = """ELEMENTS C H
END
SPECIES A(1) B(2)
C(3)
END
THERM ALL
   300.0 1000.0 5000.0
A(1)                   C  1H  4 G 100.0 5000.0 1000.0 1
 1.0 2.0 3.0 4.0 5.0 2
 1.0 2.0 3.0 4.0 5.0 3
 1.0 2.0 3.0 4
END
REACTIONS KCAL/MOLE MOLES
! Reaction index: Chemkin #1
! family: H_Abstraction
A(1)+B(2)<=>C(3) 1.0D+12 0.0 2.5
LOW / 1.0E+20 -1.0 0.0 /
TROE / 0.5 1.0 100.0 /
A(1)/2.0/
DUPLICATE
! Reaction index: Chemkin #2
! Library reaction: test library
A(1)+B(2)<=>C(3) 2.0E+11 0.0 1.5
PLOG / 1.0 2.0E+11 0.0 1.5 /
DUPLICATE
END
"""


def make_run(folder, completed=True):
    folder.mkdir(parents=True, exist_ok=True)
    chemkin = folder / "chemkin"
    chemkin.mkdir()
    (chemkin / "chem.inp").write_text(CHEMKIN, encoding="utf-8")
    (chemkin / "chem_annotated.inp").write_text(CHEMKIN, encoding="utf-8")
    (chemkin / "species_dictionary.txt").write_text(
        "A(1)\n1 C u0 p0 c0\n\nB(2)\n1 H u1 p0 c0\n", encoding="utf-8")
    (folder / "species").mkdir()
    (folder / "species" / "different-label(1).png").touch()
    (folder / "species" / "B(2).png").touch()
    (folder / "solver").mkdir()
    for n in (2, 10):
        (folder / "solver" / f"simulation_1_{n}.csv").write_text("Time (s),Volume (m^3),A(1)\n0,1,1\n")
    (folder / "solver" / "simulation_2_20.csv").write_text("Time (s),Volume (m^3),A(1)\n0,1,1\n")
    (folder / "run.json").write_text(json.dumps(
        {"status": "completed" if completed else "failed_or_stopped", "engine": {"version": "4.0.0"}}))
    (folder / "input.py").write_text("raise RuntimeError('must never execute input')")
    return folder


class ResultsTests(unittest.TestCase):
    def test_mechanism_and_raw_details(self):
        with TemporaryDirectory() as d:
            p = make_run(Path(d) / "run with spaces")
            result = read_run(p)
            self.assertEqual(result.mechanism.species, ["A(1)", "B(2)", "C(3)"])
            self.assertEqual(len(result.mechanism.reactions), 2)
            a, b = result.mechanism.reactions
            self.assertEqual(a.source, "H_Abstraction")
            self.assertEqual(a.A, "1.0D+12")
            self.assertIn("LOW /", "\n".join(a.lines))
            self.assertIn("DUPLICATE", a.lines)
            self.assertEqual(b.source, "test library")
            self.assertIn("PLOG /", "\n".join(b.lines))
            self.assertEqual(result.mechanism.reaction_units, "KCAL/MOLE MOLES")
            self.assertIn("1 C", result.adjacency["A(1)"])
            self.assertIn("1000.0 1", result.mechanism.thermo["A(1)"])
            self.assertEqual(result.images["A(1)"].name, "different-label(1).png")
            self.assertEqual(result.images["B(2)"].name, "B(2).png")
            self.assertEqual(result.profiles[0].species_count, 10)
            self.assertEqual(result.profiles[2].reactor, 2)
            self.assertEqual(result.warnings, [])

    def test_plain_mechanism_fallback(self):
        with TemporaryDirectory() as d:
            p = make_run(Path(d) / "run")
            (p / "chemkin/chem_annotated.inp").unlink()
            self.assertEqual(read_run(p).mechanism.source_file.name, "chem.inp")

    def test_partial_output_and_missing_files(self):
        with TemporaryDirectory() as d:
            p = make_run(Path(d) / "run", False)
            for name in ("chem.inp", "chem_annotated.inp"):
                (p / "chemkin" / name).unlink()
            result = read_run(p)
            self.assertIsNone(result.mechanism.source_file)
            self.assertTrue(any("partial" in w for w in result.warnings))
            self.assertTrue(any("CHEMKIN" in w for w in result.warnings))

    def test_unfinished_mechanism_warns(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "chem.inp"
            p.write_text("SPECIES\nA\nEND\nREACTIONS\nA=B 1e2 0 0\n")
            self.assertTrue(parse_chemkin(p).warnings)

    def test_latest_and_bounded_preview(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            p = make_run(root / "run")
            self.assertEqual(latest_run(root), p)
            self.assertIn("truncated", preview_text(p / "input.py", limit=5))
            with self.assertRaises(ValueError):
                read_run(root)

    def test_ambiguous_structure_image_not_guessed(self):
        with TemporaryDirectory() as d:
            p = make_run(Path(d) / "run")
            (p / "species" / "second-label(1).png").touch()
            self.assertNotIn("A(1)", read_run(p).images)


if __name__ == "__main__":
    unittest.main()
