# RMG Desktop 0.3.1

Independent Windows x64 development preview. Interactive Windows setup remains unverified. Results from earlier container builds do not validate this backend.

## Setup

Use a current WSL2 installation with named distribution support and virtualization enabled. Run the Windows installer or launch with Python 3.12 and Tk using `python launch.py`. Approve first-launch setup and restart Windows if prompted. Allow several GB for downloads and additional disk space for compilation.

RMG Desktop provisions Ubuntu 24.04 in RMG-Desktop-Engine. Ubuntu package setup uses root. A separate unprivileged account builds and runs RMG. No Docker or Podman installation is required. Previously registered Podman engines remain selectable with their existing runtime.

The app checks the [latest official RMG-Py release](https://github.com/ReactionMechanismGenerator/RMG-Py/releases/latest) on startup. It fetches matching numeric or v-prefixed release tags for RMG-Py and RMG-database, creates an isolated Micromamba environment and runs make. Missing tags or failed checks prevent registration. Additional installations require confirmation. Each build retains its own sources, database, environment and explicit package list under ~/.local/share/rmg-desktop in Linux. Uninstalling the GUI leaves these and your projects intact.

## Running a case

**Only open and run trusted inputs.** Source runs have network access and can access mounted Windows files. The editor checks Python syntax only. Use Gas reactor → Generate input, load the official example or open an input.py. Supply custom assets separately. Select the engine, output directory and process count, then run. Each job saves the input, log and run.json with upstream commits and package-list checksum. Optional Julia/RMS setup is outside this preview.

## Verification

Run `python -m unittest discover -s tests -v`. Linux CI runs `python scripts/benchmark.py --version 4.0.0` to compare the official minimal ethane example against generated input, normalized CHEMKIN and species dictionaries. Windows CI builds the installer and smoke-tests window construction. Neither exercises interactive WSL setup. See [RMG-Py](https://github.com/ReactionMechanismGenerator/RMG-Py) for citations and licensing.

### Linux dependency manifest

For 4.0.0 the installer skips solving and uses the explicit package URLs and SHA-256 hashes exported from reactionmechanismgenerator/rmg@sha256:30ef9094a74b090cd6623747dfff85bf9d763429544f75f26515d4d61804fde8 by the [export workflow](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/52875903897). Docker is used only for this maintainer export. The manifest targets modern x86-64 CPUs. Other versions use upstream environment.yml and require separate testing.
