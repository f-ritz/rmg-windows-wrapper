"""Run the official RMG image without changing upstream code or database files."""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from . import __version__

RELEASES = "https://api.github.com/repos/ReactionMechanismGenerator/RMG-Py/releases/latest"
IMAGE = "docker.io/reactionmechanismgenerator/rmg"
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
        available()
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
    if "wsl2" not in capture(guest("uname","-r")).lower():
        capture(["wsl.exe","--set-version",DISTRO,"2"], 1800)
    if capture(guest("uname","-m")) != "x86_64":
        raise RuntimeError("This preview requires x64 Windows.")
    try:
        available()
    except (OSError, RuntimeError):
        for args in (["apt-get","update"], ["env","DEBIAN_FRONTEND=noninteractive","apt-get","install","-y","podman","ca-certificates"]):
            if stream(guest(*args), emit):
                raise RuntimeError("Ubuntu package setup failed. Check the log and retry.")
        available()

def owned():
    if WINDOWS and not (app_data() / "managed-wsl").is_file():
        raise RuntimeError("Unrecognized WSL distribution name. Refusing to change an existing distribution.")

def stream(args, emit, *, timeout=None):
    # Popen is used by the caller for long-running simulations; no shell interpolation.
    process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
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
    path = app_data() / "podman-engines.json"
    if not path.exists():
        return []
    return [Engine(**item) for item in json.loads(path.read_text(encoding="utf-8"))]

def save_engine(engine):
    data = [e for e in installed() if e.image_id != engine.image_id] + [engine]
    directory = app_data()
    directory.mkdir(parents=True, exist_ok=True)
    tmp = directory / "podman-engines.tmp"
    tmp.write_text(json.dumps([asdict(e) for e in data], indent=2), encoding="utf-8")
    tmp.replace(directory / "podman-engines.json")

def verify_engine(version, ref):
    details = json.loads(inspect_engine("image", "inspect", ref))[0]
    image_id = "sha256:" + details["Id"].removeprefix("sha256:")
    digest = next((x for x in details.get("RepoDigests", []) if x.startswith(IMAGE + "@")), "")
    actual = inspect_engine("run", "--rm", "--network", "none", "--entrypoint", "conda", image_id,
        "run", "--no-capture-output", "-n", "rmg_env", "python", "-c",
        "import os, rmgpy; assert os.path.isdir(rmgpy.settings['database.directory']); print(rmgpy.__version__)",
        timeout=180).splitlines()[-1].strip()
    if version_tag(actual) != version:
        raise RuntimeError(f"Release tag {version} does not match installed RMG version {actual}.")
    def commit(path):
        return inspect_engine("run", "--rm", "--network", "none", "--entrypoint", "git", image_id, "-C", path, "rev-parse", "HEAD")
    engine = Engine(version, image_id, digest, commit(UPSTREAM), commit("/rmg/RMG-database"))
    save_engine(engine)
    return engine

def install(version, emit):
    available()
    tag = version_tag(version)
    ref = IMAGE + ":" + tag
    emit(f"Downloading official image {ref} …\n")
    if stream(runtime("pull", ref), emit):
        raise RuntimeError("Image download failed. The release's OCI image may not be published yet.")
    emit("Verifying engine, database and image identity …\n")
    return verify_engine(tag, ref)

def example(engine):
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

def stop(name):
    return inspect_engine("stop", "--time", "5", name, timeout=30)
