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
IMAGE = "reactionmechanismgenerator/rmg"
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

def docker(*args, timeout=60):
    try:
        result = subprocess.run(["docker", *args], capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    except FileNotFoundError:
        raise RuntimeError("Docker Desktop is not installed or docker.exe is not on PATH.") from None
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or f"Docker exited {result.returncode}.")
    return result.stdout.strip()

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
    if not shutil.which("docker"):
        raise RuntimeError("Install Docker Desktop, enable its WSL 2 backend and start it. Then retry.")
    if docker("info", "--format", "{{.OSType}}", timeout=25) != "linux":
        raise RuntimeError("Switch Docker Desktop to Linux containers.")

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
            raise ValueError("Invalid Docker image ID.")

def installed():
    path = app_data() / "engines.json"
    if not path.exists():
        return []
    return [Engine(**item) for item in json.loads(path.read_text(encoding="utf-8"))]

def save_engine(engine):
    data = [e for e in installed() if e.image_id != engine.image_id] + [engine]
    directory = app_data()
    directory.mkdir(parents=True, exist_ok=True)
    tmp = directory / "engines.tmp"
    tmp.write_text(json.dumps([asdict(e) for e in data], indent=2), encoding="utf-8")
    tmp.replace(directory / "engines.json")

def verify_engine(version, ref):
    details = json.loads(docker("image", "inspect", ref))[0]
    image_id = details["Id"]
    digest = next((x for x in details.get("RepoDigests", []) if x.startswith(IMAGE + "@")), "")
    actual = docker("run", "--rm", "--network", "none", "--entrypoint", "conda", image_id,
        "run", "--no-capture-output", "-n", "rmg_env", "python", "-c",
        "import os, rmgpy; assert os.path.isdir(rmgpy.settings['database.directory']); print(rmgpy.__version__)",
        timeout=180).splitlines()[-1].strip()
    if version_tag(actual) != version:
        raise RuntimeError(f"Release tag {version} does not match installed RMG version {actual}.")
    def commit(path):
        return docker("run", "--rm", "--network", "none", "--entrypoint", "git", image_id, "-C", path, "rev-parse", "HEAD")
    engine = Engine(version, image_id, digest, commit(UPSTREAM), commit("/rmg/RMG-database"))
    save_engine(engine)
    return engine

def install(version, emit):
    available()
    tag = version_tag(version)
    ref = IMAGE + ":" + tag
    emit(f"Downloading official image {ref} …\n")
    if stream(["docker", "pull", ref], emit):
        raise RuntimeError("Image download failed. The release's Docker image may not be published yet.")
    emit("Verifying engine, database and image identity …\n")
    return verify_engine(tag, ref)

def example(engine):
    return docker("run", "--rm", "--network", "none", "--entrypoint", "cat",
                  engine.image_id, EXAMPLE) + "\n"

def mount_args(folder):
    folder = Path(folder).resolve()
    if "," in str(folder):
        raise ValueError("Choose a project folder without commas (Docker mount syntax).")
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
    return ["docker", "run", "--rm", "--name", name, "--network", "none",
            *mount_args(folder), "--workdir", "/work", "--entrypoint", "conda",
            engine.image_id, "run", "--no-capture-output", "-n", "rmg_env",
            "python", UPSTREAM + "/rmg.py", "-n", str(cpus), "-o", "/work", "/work/input.py"]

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
    return docker("stop", "--time", "5", name, timeout=30)
