"""Windows desktop smoke test of the in-app viewer, independent of WSL."""
import argparse
from pathlib import Path
import sys
import tempfile
import tkinter as tk

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
from test_results import make_run
from rmg_desktop.results import read_run
from rmg_desktop.results_view import ResultsView


def smoke(folder, expected=None):
    root = tk.Tk()
    root.withdraw()
    try:
        if expected is None:
            # Supply genuine PNG files to the synthetic output fixture.
            img = tk.PhotoImage(master=root, width=50, height=25)
            img.put("#125b92", to=(0, 0, 50, 25))
            img.write(str(folder / "species/different-label(1).png"), format="png")
            img.write(str(folder / "solver/simulation_1_10.png"), format="png")
        data = read_run(folder)
        view = ResultsView(root, lambda: str(folder.parent))
        view.pack(fill="both", expand=True)
        view.show(data)
        root.update_idletasks()
        analysis = view.analysis
        view.tabs.select(analysis)
        root.update_idletasks()
        assert analysis.points, analysis.note.cget("text")
        analysis.series.current(1)
        analysis.plot()
        assert analysis.points
        if expected:
            analysis.mode.current(2)
            analysis.sources()
            assert len(analysis.points) == 201, analysis.note.cget("text")
        analysis.mode.current(3)
        analysis.sources()
        analysis.source.set("ethane(1)" if expected else "A(1)")
        analysis.select()
        assert analysis.rows
        counts = (len(data.mechanism.species), len(data.mechanism.reactions))
        assert counts == (expected or (3, 2)), counts
        assert view.values["Core species"].cget("text") == str(counts[0])
        assert view.values["Core reactions"].cget("text") == str(counts[1])
        # The selected species exposes the raw adjacency list and original image.
        image_label = next(label for label in data.mechanism.species if label in data.images)
        view.show_species(data.mechanism.species.index(image_label))
        assert view.species_image.image is not None
        assert "Adjacency list" in view.species_detail.get("1.0", "end")
        view.show_reaction(0)
        assert data.mechanism.reactions[0].equation in view.reaction_detail.get("1.0", "end")
        assert view.profile_image.image is not None
        assert "Time (s)" in view.profile_text.get("1.0", "end")
        view.reaction_table.search.set("no-such-reaction")
        assert not view.reaction_table.tree.get_children()
        view.reaction_table.search.set("")
        assert view.reaction_table.tree.get_children()
        root.update_idletasks()
        print(f"Results window rendered successfully: {counts[0]} species, {counts[1]} reactions.")
    finally:
        root.destroy()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run-folder", type=Path)
    args = p.parse_args()
    if args.run_folder:
        smoke(args.run_folder, expected=(26, 66))
    else:
        with tempfile.TemporaryDirectory() as d:
            smoke(make_run(Path(d) / "saved run"))
