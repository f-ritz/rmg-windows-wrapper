"""Run official RMG releases without changing upstream code or database files."""
import ast
import time
import hashlib
import json
import os
import re
from . import source
import subprocess
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import __version__

RELEASES = "https://api.github.com/repos/ReactionMechanismGenerator/RMG-Py/releases/latest"
UPSTREAM = "/rmg/RMG-Py"
EXAMPLE = UPSTREAM + "/examples/rmg/minimal/input.py"
VERSION_RE = re.compile(r"v?(\d+\.\d+\.\d+)")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def app_data():
    return Path(os.getenv("LOCALAPPDATA", str(Path.home() / ".local" / "share"))) / "RMG Desktop"

def now():
    return datetime.now(timezone.utc).isoformat()

def version_tag(value):
    match = VERSION_RE.fullmatch(value)
    if not match:
        raise ValueError(f"Unsupported stable release tag: {value!r}")
    return match.group(1)

def latest_release():
    request = urllib.request.Request(RELEASES, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "RMG-Desktop/" + __version__})
    with urllib.request.urlopen(request, timeout=20) as response:
        data = json.load(response)
    if data.get("draft") or data.get("prerelease"):
        raise RuntimeError("The upstream release is not stable.")
    return version_tag(data["tag_name"])

DISTRO = "RMG-Desktop-Engine"
WINDOWS = os.name == "nt"

def capture(args, timeout=60):
    result = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    def decode(data):
        return data.decode("utf-16-le" if b"\0" in data else "utf-8", "replace").strip()
    if result.returncode:
        raise RuntimeError(decode(result.stderr) or decode(result.stdout) or "Command failed: " + args[0])
    return decode(result.stdout)

def guest(*args):
    if WINDOWS:
        return ["wsl.exe", "-d", DISTRO, "-u", "root", "--cd", "/", "--exec", *args]
    return list(args)

def runtime(*args):
    return guest("podman", *(a.removeprefix("sha256:") if re.fullmatch("sha256:[a-f0-9]{64}", a) else a for a in args))

def inspect_engine(*args, timeout=60):
    return capture(runtime(*args), timeout)

def provision(emit):
    if not WINDOWS:
        return
    home = app_data()
    home.mkdir(parents=True, exist_ok=True)
    try:
        names = capture(["wsl.exe", "--list", "--quiet"]).splitlines()
    except (OSError, RuntimeError):
        names = []
    if DISTRO not in names:
        emit("Installing dedicated Ubuntu 24.04 environment. Approve Windows prompts if needed.\n")
        try:
            emit(capture(["wsl.exe", "--install", "Ubuntu-24.04", "--name", DISTRO,
                          "--no-launch"], 3600))
        except (OSError, RuntimeError) as exc:
            raise RuntimeError(f"{exc}\nEnable or update WSL using Setup, restart Windows if requested and retry.") from exc
        if DISTRO not in capture(["wsl.exe","--list","--quiet"]).splitlines():
            raise RuntimeError("Restart Windows to finish WSL setup, then retry.")
        (home / "managed-wsl").write_text(DISTRO)
    owned()
    emit("Checking Ubuntu startup…\n")
    for attempt in range(6):
        try:
            kernel = capture(guest("/usr/bin/uname", "-r"), timeout=15)
            break
        except (RuntimeError, subprocess.TimeoutExpired) as exc:
            if attempt == 5:
                raise RuntimeError(f"Ubuntu did not start. Reopen RMG Desktop to retry. {exc}") from exc
            time.sleep(2)
    if "wsl2" not in kernel.lower():
        capture(["wsl.exe", "--set-version", DISTRO, "2"], 1800)
    if capture(guest("/usr/bin/uname", "-m")) != "x86_64":
        raise RuntimeError("This preview requires x64 Windows.")
    emit("Checking Ubuntu packages and the RMG account…\n")
    if stream(guest("/bin/bash", "-ec", SETUP), emit):
        raise RuntimeError("Ubuntu setup failed. See the Execution log, then reopen to retry.")
    try:
        capture(shell('test "$(id -u)" != 0 && test -d "$HOME" && test -w "$HOME"'))
    except RuntimeError as exc:
        raise RuntimeError(f"Cannot access the RMG account home directory. {exc}") from exc


SETUP = r"""
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export DEBIAN_FRONTEND=noninteractive
packages=(passwd build-essential git curl bzip2 libxrender1 ca-certificates python3)
for package in "${packages[@]}"; do
    if [[ $(dpkg-query -W -f='${Status}' "$package" 2>/dev/null) != "install ok installed" ]]; then
        echo "Installing Ubuntu dependencies"
        apt-get update
        apt-get install -y "${packages[@]}"
        break
    fi
done
if ! /usr/bin/id -u rmgdesktop >/dev/null 2>&1; then
    if [[ ! -x /usr/sbin/useradd ]]; then
        echo "Restoring Ubuntu account tools"
        apt-get update
        apt-get install -y --reinstall passwd
    fi
    echo "Creating the RMG account"
    /usr/sbin/useradd -m -s /bin/bash rmgdesktop
fi
/usr/bin/id rmgdesktop
"""


def owned():
    if WINDOWS and not (app_data() / "managed-wsl").is_file():
        raise RuntimeError("Unrecognized WSL distribution name. Refusing to change an existing distribution.")

def stream(args, emit, *, timeout=None, stdin=None):
    # Popen is used by the caller for long-running simulations; no shell interpolation.
    process = subprocess.Popen(args, stdin=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=NO_WINDOW)
    try:
        for line in process.stdout:
            emit(line)
        return process.wait(timeout=timeout)
    finally:
        process.stdout.close()
        if process.poll() is None:
            process.kill()
            process.wait()

def available():
    owned()
    inspect_engine("info", timeout=90)

@dataclass(frozen=True)
class Engine:
    version: str
    image_id: str
    digest: str
    rmg_commit: str
    database_commit: str

    def __post_init__(self):
        version_tag(self.version)
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", self.image_id):
            raise ValueError("Invalid OCI image ID.")

def installed():
    engines = []
    for filename, cls in (("podman-engines.json", Engine), ("source-engines.json", source.SourceEngine)):
        path = app_data() / filename
        if path.exists():
            engines.extend(cls(**item) for item in json.loads(path.read_text(encoding="utf-8")))
    return engines


def save_engine(engine):
    native = isinstance(engine, source.SourceEngine)
    path = app_data() / ("source-engines.json" if native else "podman-engines.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = [asdict(e) for e in installed() if type(e) is type(engine) and e != engine]
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data + [asdict(engine)], indent=2), encoding="utf-8")
    tmp.replace(path)


def shell(script, *args):
    owned()
    cmd = ["/bin/bash", "-c", script, "rmg-desktop", *args]
    if WINDOWS:
        return ["wsl.exe", "-d", DISTRO, "-u", "rmgdesktop", "--cd", "/", "--exec", *cmd]
    return cmd


def verify_engine(version, build):
    fields = capture(shell(source.IDENTITY, build)).splitlines()
    return source.SourceEngine(version, build, *fields)


def check(engine):
    if verify_engine(engine.version, engine.build) != engine:
        raise RuntimeError("Source installation identity changed. Reinstall this version.")


def install(version, emit):
    tag = version_tag(version)
    build = uuid.uuid4().hex
    command = shell(source.INSTALL, build, tag)
    if tag == "4.0.0":
        lock = Path(__file__).with_name("linux-64-4.0.0.lock")
        with lock.open("rb") as manifest:
            result = stream(command, emit, stdin=manifest)
    else:
        result = stream(command, emit)
    if result:
        raise RuntimeError("Source installation failed. Check the build log and matching release tags.")
    engine = verify_engine(tag, build)
    save_engine(engine)
    return engine


def example(engine):
    if isinstance(engine, source.SourceEngine):
        check(engine)
        return capture(shell(source.COMMON + 'cat "$base/RMG-Py/examples/rmg/minimal/input.py"', engine.build)) + "\n"
    return inspect_engine("run", "--rm", "--network", "none", "--entrypoint", "cat",
                  engine.image_id, EXAMPLE) + "\n"

def mount_args(folder):
    folder = Path(folder).resolve()
    if "," in str(folder):
        raise ValueError("Choose a project folder without commas (volume mount syntax).")
    if WINDOWS:
        folder = capture(guest("wslpath", "-a", "-u", str(folder)))
    return ["--mount", "type=bind,source=" + str(folder) + ",target=/work"]

def prepare_run(root, source, engine, *, name="run"):
    # Parse syntax only. Do not execute imported Python on the Windows host.
    ast.parse(source)
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    folder = root / (name + "-" + datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:8])
    folder.mkdir()
    (folder / "input.py").write_text(source, encoding="utf-8")
    info = {"wrapper_version": __version__, "engine": asdict(engine),
            "input_sha256": hashlib.sha256((folder / "input.py").read_bytes()).hexdigest(),
            "started_utc": now(), "status": "prepared"}
    (folder / "run.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return folder

def run_command(engine, folder, name, cpus=1):
    if not isinstance(cpus, int) or cpus < 1:
        raise ValueError("Process count must be a positive integer.")
    if isinstance(engine, source.SourceEngine):
        check(engine)
        path = str(Path(folder).resolve())
        if WINDOWS:
            path = capture(guest("wslpath", "-a", "-u", path))
        return shell(source.RUN, engine.build, path, stop_flag(name), str(cpus), source.SUPERVISOR)
    return runtime("run", "--rm", "--name", name, "--network", "none",
            *mount_args(folder), "--workdir", "/work", "--entrypoint", "conda",
            engine.image_id, "run", "--no-capture-output", "-n", "rmg_env",
            "python", UPSTREAM + "/rmg.py", "-n", str(cpus), "-o", "/work", "/work/input.py")

def finish(folder, status, code):
    path = Path(folder) / "run.json"
    info = json.loads(path.read_text(encoding="utf-8"))
    info.update(status=status, returncode=code, finished_utc=now())
    path.write_text(json.dumps(info, indent=2), encoding="utf-8")

def run(engine, folder, name, cpus, emit):
    with (Path(folder) / "desktop.log").open("w", encoding="utf-8") as log:
        def output(line):
            log.write(line)
            log.flush()
            emit(line)
        try:
            code = stream(run_command(engine, folder, name, cpus), output)
        except Exception:
            finish(folder, "failed", None)
            raise
    complete = code == 0 and (Path(folder) / "chemkin" / "chem.inp").is_file()
    finish(folder, "completed" if complete else "failed_or_stopped", code)
    if not complete:
        raise RuntimeError(f"Run was stopped or failed (exit {code}); check the log and output folder.")

def stop_flag(name):
    if not re.fullmatch("[a-zA-Z0-9-]+", name):
        raise ValueError("Invalid job name")
    return name + ".stop"


def stop(name, engine):
    if isinstance(engine, source.SourceEngine):
        return capture(shell('touch "$HOME/.local/share/rmg-desktop/$1"', stop_flag(name)))
    return inspect_engine("stop", "--time", "5", name, timeout=30)
