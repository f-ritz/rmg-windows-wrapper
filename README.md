# RMG Desktop

An independent Windows desktop frontend for [Reaction Mechanism Generator (RMG-Py)](https://github.com/ReactionMechanismGenerator/RMG-Py). The application manages the official engine and provides a graphical workflow; it does not fork, patch, or redistribute the RMG source or database.

**Status: 0.1.0 development preview.** The Windows installer build, desktop-window smoke test, and [official RMG 4.0.0 ethane acceptance benchmark](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/50550575798) passed. Full interactive Windows verification remains pending.

## Getting started

1. Install and start [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/) with Linux containers (WSL 2). Review Docker's terms and any hardware requirements first. Docker installation and elevation are separate from the wrapper.
2. Install RMG Desktop using the Windows installer available on [GitHub Releases](https://github.com/f-ritz/rmg-windows-wrapper/releases), or use Python 3.12 with Tkinter and run `python launch.py`.
3. On first launch, the application requests the latest stable GitHub release and downloads the matching official Docker image (`reactionmechanismgenerator/rmg:<version>`). The version, image ID and RMG/database Git commits must pass verification before the engine is registered. This download may be large.
4. Use the gas reactor form, load the official ethane pyrolysis example directly from the installed image, or open your own RMG input file. Review the generated input before launching.
5. Select an engine and a project directory, choose the process count, then run. Each run gets its own directory, complete input, log and provenance record. Stop a running container from the Execution tab. Open its output directory or RMG's native HTML mechanism report.

The update check runs on launch; subsequent releases are installed alongside existing verified images with user approval. Existing engines remain selectable offline, as long as Docker and the stored image are available. No automatic pruning or upgrades of existing images. Updates depend on upstream continuing to publish compatible, version-tagged images; if a new release is not yet available on Docker Hub, the existing engine is retained.

## Project layout

- `rmg_desktop/backend.py` — official release lookup, image installation, verification, persistent engine registry, isolated run and cancellation.
- `rmg_desktop/model.py` — basic gas reactor input generator and validation (not a chemical solver).
- `rmg_desktop/gui.py` — native Tk desktop interface and asynchronous job management.
- `scripts/benchmark.py` — first independent command-line vs wrapper acceptance test.
- `installer.iss` — Windows installer configuration.
- `.github/workflows/` — Windows build and scientific benchmark workflow.

## Scientific verification

The canonical first test is the [minimal ethane pyrolysis example in the official RMG user's guide](https://reactionmechanismgenerator.github.io/RMG-Py/users/rmg/examples.html). The example uses ethane at 1350 K and 1 bar, with a target conversion of 0.9. The test retrieves the reference from the same pinned official image, independently generates the corresponding GUI input, compares their Python syntax trees, runs both with the same engine and one process, and strictly compares normalized final CHEMKIN and species dictionary contents. The pinned RMG 4.0.0 benchmark passed for this development preview: the normalized CHEMKIN mechanisms and species dictionaries were identical. This validates this one case, not all possible RMG models. Scientific comparison of profiles and tolerant order-independent numeric comparison are future work.

Run the unit tests locally:

```sh
python -m unittest discover -s tests -v
```

Run the scientific benchmark with Docker:

```sh
python scripts/benchmark.py --version 4.0.0
```

The benchmark writes results (including both run directories) under `benchmark-results/`. GitHub Actions also runs the pinned 4.0.0 benchmark when core execution or model-generation files change; it can be manually dispatched for other versions. RMG runs may require substantial disk, memory and time.

## Limitations

The graphical builder currently covers a single gas-phase reactor, SMILES species, basic library choices and model tolerances. Other RMG features are accessible via the input editor but not yet modeled by the form. Imported inputs are syntax-checked, not scientifically validated. Only run inputs you trust; a container can write to its mounted run directory. Custom external libraries and input-relative assets are not automatically copied. Docker installation is guided rather than silently performed. The wrapper is not affiliated with or endorsed by the RMG project.

## Upstream resources

- [RMG installation guide](https://reactionmechanismgenerator.github.io/RMG-Py/users/rmg/installation/index.html)
- [RMG-Py](https://github.com/ReactionMechanismGenerator/RMG-Py)
- [RMG-database](https://github.com/ReactionMechanismGenerator/RMG-database)
- [Official Docker images](https://hub.docker.com/r/reactionmechanismgenerator/rmg/tags)
- [RMG citations and upstream license](https://github.com/ReactionMechanismGenerator/RMG-Py#how-to-cite)

Please cite the appropriate upstream RMG publications in any research that uses RMG. Upstream software remains governed by its respective licenses.
