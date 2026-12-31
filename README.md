# ![RMG icon](rmg_desktop/mark.png) RMG Desktop

**A Windows desktop interface for the Reaction Mechanism Generator (RMG-Py).**
> [!WARNING]
> **Defender may flag this as a Trojan.** Microsoft Defender quarantined the v0.4.0 installer as `Trojan:Win32/Wacatac.B!ml` on one Windows system. The cause remains unresolved. This installer is unsigned. If flagged, leave the file quarantined and keep protection enabled. Please report the version and detection name without personal paths.

[![Release](https://img.shields.io/github/v/release/f-ritz/rmg-windows-wrapper?include_prereleases&label=release)](https://github.com/f-ritz/rmg-windows-wrapper/releases)
[![Windows build](https://github.com/f-ritz/rmg-windows-wrapper/actions/workflows/build.yml/badge.svg)](https://github.com/f-ritz/rmg-windows-wrapper/actions/workflows/build.yml)
[![RMG acceptance benchmark](https://github.com/f-ritz/rmg-windows-wrapper/actions/workflows/benchmark.yml/badge.svg)](https://github.com/f-ritz/rmg-windows-wrapper/actions/workflows/benchmark.yml)

[Download for Windows](https://github.com/f-ritz/rmg-windows-wrapper/releases) · [User guide](docs/user-guide.md) · [Report an issue](https://github.com/f-ritz/rmg-windows-wrapper/issues) · [RMG documentation](https://reactionmechanismgenerator.github.io/RMG-Py/)

RMG Desktop provides a graphical workflow for installing the official RMG-Py engine, preparing simulation inputs, generating chemical kinetic mechanisms and reviewing results on Windows. It manages RMG's Linux environment through WSL2, so routine installation and execution can be performed from the desktop application.

The project is an independent frontend for [RMG-Py](https://github.com/ReactionMechanismGenerator/RMG-Py) and [RMG-database](https://github.com/ReactionMechanismGenerator/RMG-database). It downloads official upstream releases and uses their original source code and database.

> **Windows release 1.0.1.** The application and installer use the RMG website logo. This independent project is not an official upstream distribution. The Windows build checks saved ethane results and Cantera reactor behavior. Full Windows setup, seed restart and real Arkane calculations have not been verified end to end on this release.

## Features

- **Tools.** Run Cantera gas reactors, convert CHEMKIN files to YAML and launch trusted Arkane projects. [Tools guide](docs/user-guide.md#companion-tools).

- **Database explorer.** Browse the selected source engine’s thermo and kinetics files, filter libraries and search within records. [Database guide](docs/user-guide.md#database-explorer).

- **Analysis.** Explore time series, saved sensitivities, NASA7 properties and direct reaction connections. Export the selected data to CSV.

- **Jobs.** Queue independent inputs, restart from exported seeds and track Linux CPU and memory usage. See the [job guide](docs/user-guide.md#jobs-and-recovery-in-060).

- **Managed installation.** Automatically provision a dedicated Ubuntu 24.04 environment, fetch stable RMG releases and install their dependencies with Micromamba.
- **Version management.** Install new releases alongside existing engines and select an engine for each run.
- **Gas reactor builder.** Configure temperature, pressure, composition, termination criteria and library selections using form fields.
- **Input editor.** Open, edit and save existing RMG Python input files or load the official ethane example.
- **Execution control.** Choose a project folder and process count, monitor live output and stop an active calculation. Source engines run in native Linux storage and export the results to Windows.
- **Results viewer.** Browse core species, molecular images, adjacency lists, NASA thermochemistry, annotated reaction records, saved upstream simulation plots and raw output files directly in the application. Reopen older runs without executing RMG again.
- **Reproducibility.** Retain each run's input, log, CHEMKIN outputs and engine provenance in an individual run directory.

New source installations require **no Docker or Podman**.

## Installation

### System requirements

| Requirement | Details |
| --- | --- |
| Operating system | Windows x64 with a current WSL2 installation |
| Processor | Modern x86-64 CPU with hardware virtualization enabled |
| Storage | Several GB for Ubuntu, RMG, its database and dependencies, plus space for compilation, temporary workspaces and exported results |
| Internet | Required for first-time setup and release downloads |
| Software | WSL2 with named distribution support. Ubuntu and Micromamba are provisioned by the application. |

The Windows installer includes the graphical frontend. A separate Python installation on Windows is unnecessary.

### Getting started

1. Download [RMG-Desktop-Setup-1.0.1.exe](https://github.com/f-ritz/rmg-windows-wrapper/releases/download/v1.0.1/RMG-Desktop-Setup-1.0.1.exe) and run the installer.
2. Launch **RMG Desktop**. If WSL is unavailable, use **WSL setup**, approve the Windows prompt and restart if requested.
3. Approve first-launch setup when prompted. The application installs a managed Ubuntu distribution named `RMG-Desktop-Engine` and prepares the official RMG engine.
4. Open **Execution & output** to follow the installation log. First-time setup can take substantially longer than subsequent launches.
5. Wait until an engine is listed in the selector and the application reports that RMG is ready or available.

For detailed setup, upgrade and recovery instructions, see the [user guide](docs/user-guide.md#installation-and-first-launch).

### Run the official example

1. Select an installed RMG engine.
2. Open **Input file** and click **Load official ethane example**. Confirm that it may replace the current editor contents.
3. Open **Execution & output**, choose a project folder and set **Processes** to `1`.
4. Click **Run current input**.
5. When the calculation finishes, the **Results** tab opens automatically. Inspect species, reactions and simulation profiles, or use **Official HTML report** for the native browser report.

The example is retrieved directly from the installed upstream release. The graphical gas reactor form also starts with the corresponding ethane case.

**Run trusted inputs only.** RMG input files are executable Python. The source engine runs under WSL and can access the network and mounted Windows files.

## Documentation

| Topic | Reference |
| --- | --- |
| First launch, updates and WSL setup | [Installation and setup](docs/user-guide.md#installation-and-first-launch) |
| Guided example | [Your first calculation](docs/user-guide.md#your-first-calculation) |
| Reactor inputs and custom cases | [Gas reactor builder](docs/user-guide.md#gas-reactor-builder) and [Input file editor](docs/user-guide.md#input-file-editor) |
| In-app mechanism browser | [Viewing results](docs/user-guide.md#viewing-results-in-rmg-desktop) |
| Output formats and provenance | [Run files and results](docs/user-guide.md#run-files-and-results) |
| Error recovery | [Troubleshooting](docs/user-guide.md#troubleshooting) |
| Advanced RMG input syntax and chemistry | [Official RMG user's guide](https://reactionmechanismgenerator.github.io/RMG-Py/users/rmg/) |

## Engine installation and versioning

RMG Desktop checks the [latest stable upstream RMG-Py release](https://github.com/ReactionMechanismGenerator/RMG-Py/releases/latest), fetches matching release tags of RMG-Py and RMG-database, creates an isolated Micromamba environment and compiles RMG using its upstream build process.

Each successful source installation retains its own engine, database, environment and package manifest. Installing an additional version does not remove previous installations. Existing Podman-based engines from earlier versions remain selectable when their original runtime is available.

RMG 4.0.0 uses a bundled [Linux dependency manifest](rmg_desktop/linux-64-4.0.0.lock) with explicit package URLs and SHA-256 hashes exported from the official upstream image. Later versions use their upstream `environment.yml` and require separate compatibility testing.

## Verification

| Validation | Status |
| --- | --- |
| Unit and simulated setup recovery tests | Passed |
| Windows installer build and GUI smoke test | [Passed](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/52891478099) |
| RMG 4.0.0 source installation on Linux | [Passed](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/52891478125) |
| Official minimal ethane input and mechanism comparison | [Passed](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/52891478125) |
| Interactive Windows setup and execution | Successful v0.3.2 ethane run reported on Windows |
| Viewer | Read-only parser verified against the exported v0.3.2 benchmark (26 core species, 66 reaction records) |

The v0.3.2 acceptance benchmark independently runs the upstream minimal ethane example and the input generated by RMG Desktop. It compares their parsed Python input structure, normalized CHEMKIN mechanism and species dictionary. This is a validation of the documented example using RMG 4.0.0. Other reaction systems, reactor configurations and future engine releases require their own validation.

Optional Julia/ReactionMechanismSimulator (RMS) setup is outside the current release.

## Development

The source frontend uses Python 3.12 and Tkinter. From a checkout, launch the interface or run its unit tests:

```sh
python launch.py
python -m unittest discover -s tests -v
```

The scientific acceptance benchmark requires Linux, build dependencies, internet access and adequate disk space:

```sh
python scripts/benchmark.py --version 4.0.0
```

The benchmark records both runs and their comparison under `benchmark-results/`. The Windows installer is built with PyInstaller and Inno Setup through [GitHub Actions](.github/workflows/build.yml).

| Path | Purpose |
| --- | --- |
| `rmg_desktop/gui.py` | Desktop interface |
| `rmg_desktop/backend.py` | WSL provisioning, engine discovery, run management and provenance |
| `rmg_desktop/source.py` | Upstream source installation and execution scripts |
| `rmg_desktop/model.py` | Gas reactor input generation |
| `rmg_desktop/results.py` | Read-only output parsing and profile discovery |
| `rmg_desktop/results_view.py` | In-app result browser |
| `tests/` | Unit and setup recovery tests |
| `scripts/benchmark.py` | Upstream example acceptance benchmark |
| `installer.iss` | Windows installer configuration |

### Dependency manifest provenance

The Linux 4.0.0 manifest was exported by the [dependency extraction workflow](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/52875903897) from the official image identified by:

```text
reactionmechanismgenerator/rmg@sha256:30ef9094a74b090cd6623747dfff85bf9d763429544f75f26515d4d61804fde8
```

Container tooling is used for this maintainer-side export only. The Windows source installer reads the bundled manifest directly.

## Attribution

Developed by Fritz Wolfram as an independent Windows frontend.

The scientific engine and chemical database are provided by the RMG project. For publications using RMG, follow the [upstream citation guidance](https://github.com/ReactionMechanismGenerator/RMG-Py#how-to-cite) and report the engine and database versions used. RMG-Py and RMG-database retain their respective upstream licenses.

See [RMG-Py](https://github.com/ReactionMechanismGenerator/RMG-Py) and [RMG-database](https://github.com/ReactionMechanismGenerator/RMG-database) for their source code, documentation and licensing information.
