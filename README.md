# RMG Desktop 0.2.0

Independent Windows x64 development preview. Install the EXE from GitHub Releases and approve first-launch setup. Requires current WSL2 with named distribution support, virtualization, internet access and several GB of disk space. Use WSL setup to enable WSL, restart if prompted, and reopen. Update older WSL installations with wsl --update.

The wrapper provisions Ubuntu 24.04 under RMG-Desktop-Engine and installs Podman inside it. No Docker installation or daemon is needed. The official versioned image still comes from Docker Hub. The wrapper never patches upstream RMG-Py or its database. Previous Docker images and registries remain separate. Removing the Windows app leaves WSL data and projects intact.

Only run trusted inputs. Use Gas reactor → Generate input or open an input.py, then Run current input. The editor checks syntax only. Custom assets must be supplied separately. Runs preserve inputs, logs and version information. Use the engine selector for previous installed versions.

Windows CI tests window construction and packaging. Linux CI compares the official 4.0.0 ethane example with generated input, normalized CHEMKIN and species dictionaries via Podman. Neither verifies interactive WSL provisioning or other chemistry. See [RMG-Py](https://github.com/ReactionMechanismGenerator/RMG-Py) for citations and upstream licensing.
