# RMG Desktop — User Guide

**Version 0.9.0 · Windows x64 · Development preview**

[Project overview](../README.md) · [Download](https://github.com/f-ritz/rmg-windows-wrapper/releases) · [Upstream RMG documentation](https://reactionmechanismgenerator.github.io/RMG-Py/)

RMG Desktop manages the installation and execution of the official Reaction Mechanism Generator (RMG-Py). RMG constructs chemical kinetic models using thermochemistry, chemical kinetics and the upstream RMG database. The desktop interface provides a convenient way to prepare inputs, run the engine and inspect generated mechanisms.

## Contents

1. [Installation and first launch](#installation-and-first-launch)
2. [Application interface](#application-interface)
3. [Your first calculation](#your-first-calculation)
4. [Gas reactor builder](#gas-reactor-builder)
5. [Input file editor](#input-file-editor)
6. [Execution and stopping a run](#execution-and-stopping-a-run)
7. [Run files and results](#run-files-and-results) and [viewing results](#viewing-results-in-rmg-desktop)
8. [Engine management and updates](#engine-management-and-updates)
9. [Troubleshooting](#troubleshooting)
10. [Data storage and removal](#data-storage-and-removal)
11. [Validation and scientific use](#validation-and-scientific-use)

## Installation and first launch

### Before installing

You need a modern x86-64 Windows computer with hardware virtualization enabled, a current version of Windows Subsystem for Linux 2 (WSL2) supporting named distributions, internet access and several GB of free disk space. Additional space is needed for large mechanisms and multiple installed engine versions.

The installer includes the Windows application. Setup downloads and compiles the official RMG engine in a managed Linux environment. For new installations, Docker and Podman are unnecessary.

### Install the desktop application

1. Open the [v0.9.0 release](https://github.com/f-ritz/rmg-windows-wrapper/releases/tag/v0.9.0).
2. Download and run `RMG-Desktop-Setup-0.9.0.exe`.
3. Follow the installer prompts and launch the application from the Windows Start menu or desktop shortcut, if selected.

A `SHA256SUMS.txt` file is provided alongside the installer for checksum verification.

### Set up WSL and install RMG

If WSL is unavailable, click **WSL setup** once the application is idle and approve the Windows administrator prompt. Restart Windows if requested, then reopen RMG Desktop. If your installed WSL version is outdated, update WSL using Windows' normal update mechanisms. See [Microsoft's WSL documentation](https://learn.microsoft.com/windows/wsl/) for platform requirements.

On first launch, approve the dedicated Ubuntu and RMG setup. The application will attempt to perform the following steps automatically:

| Phase | What happens |
| --- | --- |
| Ubuntu setup | Install or access the dedicated `RMG-Desktop-Engine` Ubuntu 24.04 WSL distribution. |
| Checking Ubuntu startup | Wait for the distribution to start and check its kernel and processor architecture. |
| Ubuntu dependencies | Install required Ubuntu tools and create or reuse the unprivileged Linux account `rmgdesktop`. |
| Release discovery | Query GitHub for the newest stable RMG-Py release. |
| Download | Fetch Micromamba and the matching tagged RMG-Py and RMG-database sources. |
| Environment setup | Install RMG 4.0.0's pinned dependency manifest or resolve dependencies using another release's upstream environment specification. |
| Compilation | Compile and install RMG using its upstream build process. |
| Verification | Import the engine, check the RMG version and database path, verify installation files and record the source identities. |

### What does “Checking environment…” mean?

The message in the upper-right corner is a general setup status. It can remain visible while Ubuntu starts, the application checks system packages, or the Linux account is prepared. It does not necessarily mean that nothing is happening.

**Open the Execution & output tab to see the current activity.** The log is more informative than the brief status text. It may be quiet during certain WSL startup, package installation or download operations.

The first installation may take many minutes, with duration depending on your connection, processor, package availability and WSL startup. The **Check / install RMG** button and engine selector are disabled during background work. Leave the application open and allow the process to finish.

Once RMG has been verified, its version appears in the **Engine** selector and the status reports RMG ready or available. If setup fails, an error dialog and the execution log provide details. Refer to [Troubleshooting](#troubleshooting) before reinstalling anything.

## Application interface

The top toolbar controls engine installation, engine selection and WSL setup. The application has eight main tabs:

| Tab | Purpose |
| --- | --- |
| **Gas reactor** | Enter a single homogeneous gas-phase reactor case and generate an RMG input file. |
| **Advanced** | [Additional reactors, solver controls, projects and comparisons](development.md) |
| **Jobs** | Queue inputs, reopen results and restart from an exported seed. |
| **Database** | Browse installed library records, family definitions and species dictionaries. |
| **Tools** | Run Cantera, convert mechanisms and launch Arkane. |
| **Input file** | Edit the current RMG Python input, open or save files, or load the official example. |
| **Execution & output** | Set the project folder and process count, start or stop RMG and inspect logs and output. |
| **Results** | Browse saved core species, reactions, molecular structures, thermochemistry, simulation profiles and output files. |

The visual builder writes its generated input to the editor. The editor is the authoritative source for a calculation. Changing values in the gas reactor form does not change the editor until **Generate input →** is used and the replacement is confirmed.

## Your first calculation

Start with the official minimal ethane example to become familiar with installation, execution and output.

1. Wait for the engine to become available and select it in the **Engine** menu.
2. Go to **Input file**.
3. Click **Load official ethane example** and confirm the replacement of the current input.
4. Inspect the input. The application loads it from the installed upstream release.
5. Select **Execution & output**.
6. Use **Browse** to choose a project folder. For this tutorial, the default **RMG Projects** folder is also suitable.
7. Set **Processes** to `1`.
8. Click **Run current input**. Follow the execution log while RMG loads its database and builds the mechanism.
9. When the status reports **Run completed**, the application opens **Results**. Inspect the tables and profiles, or open the original HTML report when available.

This example has been used for the project's automated RMG 4.0.0 acceptance test. Matching the validated example depends on using the same engine, database and settings.

### Alternative tutorial: Generate the default case

The application opens with the gas reactor form populated for the minimal ethane example:

| Input | Default |
| --- | --- |
| Temperature | 1350 K |
| Pressure | 1 bar |
| Termination time | 1,000,000 s |
| Conversion species | ethane |
| Target conversion | 0.9 (90%) |
| Core tolerance | 0.1 |
| Thermo libraries | primaryThermoLibrary |
| Reaction libraries | Empty |
| Seed mechanisms | Empty |
| Initial composition | Pure ethane, SMILES `CC`, reactive |

The termination time is simulated reaction time, not a wall-clock limit for the software. The conversion criterion and other RMG settings can terminate the simulation before that time.

Click **Generate input →**, approve the replacement, and review the generated input. Then execute it using the procedure above.

## Gas reactor builder

The builder is intended for basic gas-phase mechanism generation with a single `simpleReactor` block. Its fields correspond to upstream RMG input settings.

| Field | Description |
| --- | --- |
| Temperature (K) | Reactor temperature. Enter a positive value in kelvin. |
| Pressure (bar) | Reactor pressure. Enter a positive value in bar. |
| Termination time (s) | Maximum simulated reaction time in seconds. |
| Conversion species (optional) | Label of a reactive species whose fractional consumption provides an additional termination criterion. Leave blank to omit the conversion criterion. |
| Target conversion (fraction) | Fractional conversion, greater than 0 and at most 1 when conversion termination is enabled. |
| Core tolerance | Threshold used for moving species into the core and interrupting the simulation. Enter a positive value no greater than 1. |
| Thermo libraries | Comma-separated upstream thermochemistry library names. |
| Reaction libraries | Comma-separated upstream reaction library names. |
| Seed mechanisms | Comma-separated upstream seed mechanism names. |

Core tolerance controls model growth. It is distinct from numerical integration tolerances. Smaller values can increase the mechanism size and computational cost. Select a tolerance appropriate to the scientific objective and evaluate convergence.

### Species composition

Enter one species per line in the following format:

```text
label, SMILES, mole fraction, reactive true/false
```

For example, a methane/nitrogen mixture can be entered as:

```text
methane, C, 0.2, true
nitrogen, N#N, 0.8, false
```

Each species must have a unique label and nonempty SMILES representation. Mole fractions must be nonnegative and sum to 1. The final field is either `true` or `false`. If conversion termination is enabled, the selected species must be present, reactive and have a positive initial mole fraction.

The builder validates basic input structure and numeric ranges. RMG performs chemistry-specific interpretation and checks during execution.

### Libraries and advanced options

Library and seed mechanism names are case-sensitive identifiers from the selected RMG-database release. Confirm that the names are available for the engine being used.

The builder generates simulator tolerances, kinetic family settings and output options using its built-in defaults. For multiple reactors, liquid-phase systems, advanced termination criteria, restart inputs, solvent settings or other upstream input features, configure the appropriate RMG statements in the **Input file** tab. See the [official RMG user's guide](https://reactionmechanismgenerator.github.io/RMG-Py/users/rmg/) for the syntax supported by your installed engine.

The application does not currently provision Julia or ReactionMechanismSimulator (RMS) automatically. Inputs requiring optional runtimes or external packages may need additional setup.

## Input file editor

The editor displays the exact input that will be passed to RMG when a run is started.

- **Open input.py** loads an existing Python input file.
- **Save as…** exports the current editor contents to a chosen file.
- **Load official ethane example** retrieves the minimal example from the selected installed engine.
- **Generate input →** in the gas reactor tab replaces the editor with a newly generated input after confirmation.

Save any custom edits before loading an example or generating a new input.

The application checks Python syntax before starting a run. That check cannot establish that a chemical model, database selection or Python program is scientifically valid.

> **Security:** RMG input files are executable Python. Only open and run inputs from sources you trust. Source-engine runs have network access and can access mounted Windows files through WSL.

Imported input files are read into the editor rather than copied together with their original directory. Each source-engine run executes in an isolated Linux workspace and exports results to a newly created project run folder. External assets referenced by relative paths must be supplied separately and paths adjusted as necessary. The application does not automatically collect or transfer those dependencies.

## Execution and stopping a run

### Configure the calculation

Use the **Engine** selector to choose the installed version that should execute the current input.

In **Execution & output**, choose a **Project folder** and specify **Processes**. This setting is passed to the upstream RMG command line. For the minimal example, use one process. For other cases, choose a process count appropriate to available memory and CPU resources.

Running a larger model can place significant demand on RAM, CPU and disk. Increasing the process count does not guarantee proportional speedup. Begin with a modest process count and increase it only when appropriate.

### Start and monitor

Click **Run current input**. RMG Desktop creates a unique run directory, saves the current input and starts RMG. Source engines run in a temporary workspace on the native Linux filesystem to support upstream file operations that may fail on Windows-mounted drives. The application displays stdout and stderr in its execution log, then copies results to the Windows run folder after execution. Allow space for both the temporary workspace and exported files.

The calculation is reported as complete when the upstream process exits successfully and the expected `chemkin/chem.inp` file exists. Review the upstream messages and termination criteria to interpret the scientific result.

### Stop a calculation

Click **Stop** while a calculation is active. The application requests termination of the running RMG process and its worker processes. Wait for the job to finish stopping before closing the interface.

A stopped source-engine run exports the available partial outputs after the process stops. A stopped run may contain partial outputs. Treat them as incomplete unless independently verified. RMG Desktop retains the run folder and records the outcome rather than deleting previous results.

During engine installation the Stop control is unavailable. The application also prevents normal closure while background work is active. Allow installation to finish or report an error before attempting another setup.

## Run files and results

By default, runs are placed under `%USERPROFILE%\Documents\RMG Projects`, unless you choose a different project folder. Each run gets a unique directory named using its date, time and a short identifier.

Typical files are listed below. Additional outputs depend on the RMG input options and upstream version.

| File | Purpose |
| --- | --- |
| `input.py` | Copy of the exact input used for that run. |
| `desktop.log` | Captured console output from RMG and its execution wrapper. |
| `run.json` | Wrapper version, engine identity, input SHA-256 hash, UTC timestamps, completion status and exit code. |
| `chemkin/chem.inp` | Generated CHEMKIN mechanism, when successfully produced. |
| `chemkin/species_dictionary.txt` | Species labels and chemical structures in RMG adjacency-list format, when generated. |
| `output.html` | Native RMG HTML mechanism report, if enabled and generated. |

Use **Open run folder** to browse the latest run directly in Windows File Explorer. The desktop log is available while RMG runs, but mechanism files may not be available until the export stage completes. If the export fails, the execution log identifies the retained Linux workspace. **Official HTML** opens the native report in your default browser if that file exists.

When documenting a calculation, retain the entire run folder. The engine record in `run.json` identifies the RMG and database commits and, for source installations, a SHA-256 hash of the installed package manifest. Inspect the corresponding engine installation to retrieve its package list. These records help reproduce a calculation and diagnose differences between versions.

RMG Desktop does not post-process reaction mechanisms into engineering design conclusions. Use appropriate kinetic modeling tools and independent validation to analyze the generated model.

## Viewing results in RMG Desktop

The Results tab opens automatically after successful completion. To view an existing calculation without running it again, open **Results → Latest run** to load the most recently modified run metadata in the selected project folder, or choose **Open saved run…** and select an individual run directory. The viewer works with saved results from earlier RMG Desktop versions and does not require a running RMG engine.

The summary displays the number of records in the final core CHEMKIN mechanism, the engine version and the status recorded in the run metadata. An incomplete or external run may display a warning. The species and reaction tables contain core records; the edge mechanism, if available, is accessible as a raw file.

| View | Content |
| --- | --- |
| **Species** | Search and page through CHEMKIN species labels. Select a species to inspect its original exported molecular image, adjacency list and NASA thermochemistry record when available. |
| **Reactions** | Search reaction equations and family or library annotations. Select a record to inspect its original CHEMKIN line, kinetic coefficients and continuation lines. The REACTIONS header identifies the declared units. No rate constants are recalculated or converted by the viewer. |
| **Simulation profiles** | Choose a saved reactor and model size. The original RMG plot and CSV file are available in separate subtabs when generated. The most recent saved model size for each reactor is listed first. |
| **Output files** | Browse read-only previews of input, metadata, logs, CHEMKIN, species dictionary, Cantera YAML and profile CSV files when present. Larger files have a bounded preview. Open the run folder for their complete contents. |

Use **Official HTML report** to open the original upstream report in your browser, if it exists. The in-app viewer does not render HTML or execute code from saved result files. Only inspect files from trusted calculations.

## Engine management and updates

### Select an engine

The engine selector lists installed versions and abbreviated build identities. Multiple installations of the same RMG version may have different build identifiers.

Use the same installed engine when comparing runs. An identical RMG version number alone does not establish that the package environment is identical.

### Check for an update

The application checks the upstream release endpoint on launch. You can also use **Check / install RMG** when the interface is idle.

If the newest stable release is already installed and verified, it remains available. If an additional release is offered, confirm the update to create a separate installation. Older verified installations remain selectable.

RMG 4.0.0 uses a version-specific dependency manifest. Other releases resolve their upstream environment and may require compatibility work. RMG-Py and RMG-database must both provide suitable matching release tags for an automatic installation to succeed.

If the release check fails because the internet connection is unavailable, the application can retain previously registered engines, provided their runtime is accessible.

Legacy Podman engines installed by earlier RMG Desktop releases remain usable if their existing Podman runtime and images are still present.

### Update RMG Desktop itself

Download the new Windows installer from the [releases page](https://github.com/f-ritz/rmg-windows-wrapper/releases). Close the current application and install the new version over the existing frontend. Keep the managed WSL distribution and your existing project folders.

For upgrades from v0.3.0, v0.3.1 improves Ubuntu account tool detection and installation recovery. It is intended to reuse the existing managed Ubuntu distribution.

The frontend version and the upstream RMG engine version are independent.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| **Checking environment…** appears for an extended time | Open **Execution & output**. Look for Ubuntu startup or package activity. Allow the current task to finish. |
| WSL is missing or Windows requests a restart | Use **WSL setup** when idle. Approve the system prompt, restart if requested and reopen the application. |
| `useradd` cannot be found | Use v0.3.1 or newer. It checks the system account tools and can reinstall the missing Ubuntu `passwd` package. Retry with the existing managed distribution. |
| Ubuntu setup or package installation fails | Check the log, network and free disk space. Once the task ends, reopen RMG Desktop or try **Check / install RMG** again. |
| The managed distribution name is reported as unrecognized | Stop and report the error. The application deliberately refuses to modify an existing distribution without its ownership marker. Do not unregister the distribution or recreate the marker manually. |
| Release download or dependency resolution fails | Check internet access and the error log. If the latest version lacks compatible tags or packages, keep using a previously verified engine if available. |
| Compilation fails | Check the build log and available disk space and memory. Send the relevant output to the project issue tracker if the problem persists. |
| Engine selector is empty | No verified engine is currently registered. Finish setup using **Check / install RMG** before running an input. |
| Invalid reactor input | Check units, numeric ranges, unique species labels, mole fraction totals and conversion species selection. |
| A library or species cannot be loaded | Verify identifiers and structures against the selected RMG database and input syntax. Review RMG's own error messages. |
| Run ends without a mechanism | Inspect `desktop.log` and `run.json`. The engine must exit successfully and produce the expected CHEMKIN file for completion. |
| `PermissionError: [Errno 1] Operation not permitted` while saving CHEMKIN files | Upgrade to v0.3.2 or newer. The source engine runs in native Linux storage and copies file contents back to the project folder without preserving Linux filesystem metadata. Keep the installed engine and rerun the input. |
| Export fails after the calculation | Check the destination folder and free disk space. The log contains the retained Linux workspace path. Recover it through File Explorer under `\\wsl.localhost\RMG-Desktop-Engine` when the distribution is running. |
| HTML report is unavailable | Check whether `output.html` exists and whether HTML generation is enabled in the input. **Open run folder** may still expose other output files. |
| Run is very slow or memory-intensive | Consider a smaller test case, suitable tolerance settings or a lower process count. Investigate model convergence and resource usage before attempting a larger calculation. |

### Reporting a problem

Open an issue at [RMG Desktop Issues](https://github.com/f-ritz/rmg-windows-wrapper/issues) with:

- The RMG Desktop version and Windows version.
- The selected RMG engine version, if installation has completed.
- The action that triggered the error.
- The exact error message or relevant execution log.
- For a calculation problem, the input and run metadata needed to reproduce it, if you are authorized to share them.

Screenshots can help establish what the application was doing. Remove private paths, proprietary chemical inputs and other sensitive information before posting logs or files publicly.

## Data storage and removal

Engine installation data and run results are kept separately from the Windows program.

| Location | Contents |
| --- | --- |
| `%LOCALAPPDATA%\Programs\RMG Desktop` | Default frontend installation directory. |
| `%LOCALAPPDATA%\RMG Desktop` | Managed WSL ownership marker and engine registry. |
| `/home/rmgdesktop/.local/share/rmg-desktop/` inside `RMG-Desktop-Engine` | Source engine builds, databases, Micromamba environments and package manifests. |
| `/home/rmgdesktop/.local/share/rmg-desktop/runs/` inside WSL | Temporary source-engine workspaces. Successfully exported workspaces are removed; workspaces with export failures are retained. |
| `%USERPROFILE%\Documents\RMG Projects` or chosen project folder | User calculation inputs, outputs and metadata. |

Uninstalling the Windows frontend using Windows' application settings leaves the engine and project data in place. Reinstalling the frontend can reuse registered installations.

Removing a WSL distribution would delete its installed Linux engines, environments and any other data stored inside it. Back up anything important before undertaking separate WSL cleanup.

## Validation and scientific use

RMG Desktop v0.3.2 has passed its unit tests, the Windows packaging and GUI construction tests, and the [Linux RMG 4.0.0 acceptance benchmark](https://github.com/f-ritz/rmg-windows-wrapper/actions/runs/52891478125). The benchmark compares the official minimal ethane example with the identical case generated by the graphical builder. The parsed inputs, normalized final CHEMKIN output and normalized species dictionaries are compared.

The updated benchmark exercises the native Linux workspace and result export. RMG 4.0.0 has been installed and started on Windows using v0.3.1. A successful v0.3.2 example calculation has been reported on Windows. The v0.9.0 viewer reads the saved results without changing the engine or calculation path. Other RMG versions, optional runtimes and chemical systems have not been established as equivalent by this one benchmark.

For research, document the actual engine and database provenance, review the generated model and perform the relevant convergence and experimental comparisons. Cite the [upstream RMG publications](https://github.com/ReactionMechanismGenerator/RMG-Py#how-to-cite) in scientific work using RMG. Refer to the upstream manuals for the physical meaning, applicability and limitations of each modeling option.

## Jobs and recovery in 0.6.0

Select the engine, project folder and processes in Execution & output. Open Jobs and add snapshots of the editor or select multiple trusted, self-contained Python inputs. Review the order and click Run queue. Each input gets its own run directory. A failure or Stop leaves the remaining jobs pending. Use Run queue to continue. Inputs added during a batch wait for the next batch. Double-click a completed row to browse results. Remove clears rows without deleting results. Pending jobs and the list are session-only.

Restart saved run starts immediately after confirmation. Choose a trusted desktop run with unmodified input.py, run.json and complete RMG seed output. Select its original engine first. The application copies core, edge and filter files into a new run and adds restartFromSeed to the input. This restarts mechanism generation using exported chemistry. It cannot restore solver memory or recover a missing seed after a crash. Custom restart inputs require manual review.

For source engines, Execution & output shows elapsed seconds, estimated CPU and summed resident memory every three seconds during execution. CPU may exceed 100% across cores. Short-lived processes can be missed and shared memory counted twice. Legacy container runs have no resource samples.

## Analysis in 0.9.0

Open a saved run, then choose **Results → Analysis**. Pick an output and a column. Hover over the chart to inspect the nearest time or temperature. Export CSV writes the selected series or connection table, protecting spreadsheet formula prefixes in text fields.

- Simulation profile displays the original column values and labels. RMG species mole fractions are dimensionless. The app does not infer conversion from a mole fraction change.
- Sensitivity CSV reads existing solver/sensitivity*.csv files. Open CSV accepts another time-first numeric file. Coefficients retain their original sign and normalization. No sensitivity calculations are launched.
- NASA7 properties calculates standard-state heat capacity, enthalpy and entropy at 201 temperatures within the exported record bounds. The upper polynomial applies at the midpoint. Only fixed-width NASA7 records are supported.
- Reaction pathways lists direct equation matches for a species, including duplicate records. Left and right refer to the printed equation. This is a connectivity table, with no net flux, rate ranking or multistep inference. Unusual stoichiometry or charged labels may not match correctly.

Large files are read in memory. Check completion status before interpreting partial runs.

## Database explorer

Select a source engine and open **Database → Load database**. Switch categories to browse thermochemistry, thermo groups, kinetics libraries or reaction families. Filter filenames by a library or family name and select a file. For example, choose Thermochemistry, filter for primaryThermoLibrary, open its Python file and search for H2. Press Enter to search the selected file, including descriptions, structure text, parameters and references. Clear the query and press Enter to restore the list.

Select dictionary.txt for adjacency lists, reactions.py for kinetic entries, or family groups and rules for estimation data. The displayed database commit identifies the loaded version. Reload after changing engines. Browsing does not change input settings or write to the database.

This read-only preview groups source text by entry declarations and blank-separated dictionary blocks. It does not execute database code, calculate estimates, resolve aliases or perform molecular structure matching. Unusual formatting may group records together. Individual files are limited to 64 MiB. Legacy Podman engines are unsupported.

## Companion tools

Choose a managed source engine (RMG 4.0.0 includes Cantera 3.2) and set the project folder in Execution & output. Each Tools run writes a new tool folder with settings, copied inputs, engine identity and log. Follow progress and stop the active calculation under Execution & output. After success use Tools → Open last output.

- **CHEMKIN to YAML** accepts a gas mechanism such as chemkin/chem.inp, optionally with separate thermochemistry. The converter checks that Cantera can load model.yaml before selecting it for simulation. Transport files and surface mechanisms are outside this preview.
- **Cantera reactor** uses the first phase of a self-contained ideal-gas YAML file. Enter exact species names and relative mole amounts, temperature in kelvin, pressure in bar, duration in seconds and output interval count. Choose constant pressure or volume and fixed temperature or adiabatic operation. The closed reactor starts at 1 cubic metre. The plot and profile.csv show solver time, temperature, pressure, volume and mole fractions. Intervals specify reporting times, independent of adaptive internal integration. Reopen profile.csv via Analysis → Open CSV.
- **Arkane** runs trusted Python with the installed upstream Arkane script. Choose a dedicated input directory containing only the input and supporting files. The whole directory is copied. Avoid links and use relative references. Set the output project root outside that directory. Inspect generated files under output. This preview has no graphical Arkane input builder. Inputs can access mounted Windows files and the network.
