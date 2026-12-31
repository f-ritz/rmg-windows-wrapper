"""Guest programs for source installs. Only fixed scripts are passed to bash -c."""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class SourceEngine:
    version: str
    build: str
    rmg_commit: str
    database_commit: str
    packages_sha256: str

    def __post_init__(self):
        for value, pattern in ((self.version, r"[0-9]+\.[0-9]+\.[0-9]+"),
                               (self.build, "[a-f0-9]{32}"),
                               (self.rmg_commit, "[a-f0-9]{40}"),
                               (self.database_commit, "[a-f0-9]{40}"),
                               (self.packages_sha256, "[a-f0-9]{64}")):
            if not re.fullmatch(pattern, value):
                raise ValueError("Invalid source engine record")


COMMON = r"""
set -euo pipefail
export MAMBA_ROOT_PREFIX="$HOME/.local/share/rmg-desktop/mamba"
base="$HOME/.local/share/rmg-desktop/$1"
mm="$base/bin/micromamba"
envdir="$base/env"
export PYTHONNOUSERSITE=1
"""

INSTALL = COMMON + r"""
mkdir -p "$(dirname "$base")"
mkdir "$base"
cd "$base"
trap 'if [[ ! -f ready ]]; then rm -rf -- "$base"; fi' EXIT
if [[ "$2" == 4.0.0 ]]; then
    tr -d '\r' > "$base/dependencies.txt"
    grep -qx '@EXPLICIT' "$base/dependencies.txt"
fi
echo "Downloading Micromamba for Linux x64"
curl --retry 3 -fsSL https://micro.mamba.pm/api/micromamba/linux-64/2.3.3 |
    tar -xj bin/micromamba
for repo in RMG-Py RMG-database; do
    url="https://github.com/ReactionMechanismGenerator/$repo.git"
    tag="$2"
    if ! git ls-remote --exit-code --tags "$url" "refs/tags/$tag" >/dev/null; then
        tag="v$2"
    fi
    echo "Fetching $repo release $tag"
    git init -q "$repo"
    git -C "$repo" fetch --depth=1 "$url" "refs/tags/$tag"
    git -C "$repo" checkout --detach FETCH_HEAD
done
cd RMG-Py
if [[ "$2" == 4.0.0 ]]; then
    echo "Installing pinned upstream dependencies"
    "$mm" create -y -p "$envdir" -f "$base/dependencies.txt"
else
    echo "Resolving upstream environment"
    "$mm" create -y -p "$envdir" -f environment.yml
fi
echo "Compiling RMG"
"$mm" run -p "$envdir" make
cd "$base"
"$mm" list -p "$envdir" --explicit > packages.txt
"$mm" run -p "$envdir" python - "$2" <<'VERIFY'
import pathlib, sys, rmgpy
from rmgpy.rmg.main import RMG
db = pathlib.Path("RMG-database/input").resolve()
if (rmgpy.__version__.lstrip("v") != sys.argv[1] or
        pathlib.Path(rmgpy.settings["database.directory"]).resolve() != db or
        not (db / "kinetics").is_dir() or not (db / "thermo").is_dir()):
    raise RuntimeError("Unexpected installed version or database")
VERIFY
test -s RMG-Py/examples/rmg/minimal/input.py
git -C RMG-Py diff --exit-code --quiet HEAD
git -C RMG-database diff --exit-code --quiet HEAD
touch ready
"""

IDENTITY = COMMON + r"""
cd "$base"
test -f ready && test -x "$envdir/bin/python" && test -x "$mm" || exit 1
git -C RMG-Py rev-parse HEAD
git -C RMG-database rev-parse HEAD
sha256sum packages.txt | cut -d' ' -f1
"""

# Run on Linux storage; copying file contents to the project folder avoids
# DrvFS failures when upstream uses shutil.copy2 to preserve timestamps.
SUPERVISOR = r"""
import os, pathlib, shutil, signal, subprocess, sys, tempfile

# The Windows frontend owns these files. Never overwrite them with staged output.
RESERVED = {"input.py", "desktop.log", "run.json"}


def copy_tree(src, dst, exclude=()):
    # Copy file bytes and directory structure without copying filesystem metadata.
    if dst.is_symlink():
        raise OSError(f"Refusing to write through a symbolic link: {dst}")
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in exclude:
            continue
        target = dst / item.name
        if item.is_symlink() or target.is_symlink():
            raise OSError(f"Cannot copy symbolic link: {item}")
        if item.is_dir():
            copy_tree(item, target)
        elif item.is_file():
            shutil.copyfile(item, target)
        else:
            raise OSError(f"Cannot copy non-regular file: {item}")


def wait_for_job(child, flag):
    # Stop reaches the engine and its child processes, not the export task.
    import time
    start = previous = time.monotonic()
    last_ticks = 0
    while child.poll() is None:
        now = time.monotonic()
        if sys.platform.startswith("linux") and now - previous >= 3:
            try:
                ticks = rss = 0
                for stat in pathlib.Path("/proc").glob("[0-9]*/stat"):
                    try:
                        fields = stat.read_text().rsplit(")", 1)[1].split()
                        if int(fields[2]) == child.pid:
                            ticks += int(fields[11]) + int(fields[12])
                            rss += int(fields[21])
                    except (OSError, ValueError, IndexError):
                        continue
                cpu = max(0, ticks-last_ticks)*100/os.sysconf("SC_CLK_TCK")/(now-previous)
                memory = rss*os.sysconf("SC_PAGE_SIZE")/1048576
                print(f"[resources] Elapsed {now-start:.0f} s | CPU {cpu:.0f}% | RSS {memory:.0f} MiB", flush=True)
                last_ticks = ticks
            except OSError:
                pass
            previous = now
        if flag.exists():
            try:
                os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            break
        try:
            child.wait(timeout=.25)
        except subprocess.TimeoutExpired:
            pass
    return child.wait()


def main(args):
    flag_name, project_arg, *command = args
    root = pathlib.Path.home() / ".local/share/rmg-desktop"
    flag = root / flag_name
    project = pathlib.Path(project_arg)
    staging = root / "runs"
    stage = None
    try:
        staging.mkdir(parents=True, exist_ok=True)
        stage = pathlib.Path(tempfile.mkdtemp(prefix=flag.stem + "-", dir=staging))
        print(f"Linux run workspace: {stage}", flush=True)
        copy_tree(project, stage, exclude={"desktop.log", "run.json"})
        code = 1
        try:
            if flag.exists():
                code = 130
            else:
                child = subprocess.Popen(
                    command + ["-o", str(stage), str(stage / "input.py")],
                    cwd=stage, start_new_session=True,
                )
                code = wait_for_job(child, flag)
        except Exception as exc:
            print(f"RMG execution failed: {exc}", flush=True)
        print("Copying run results to the project folder...", flush=True)
        copy_tree(stage, project, exclude=RESERVED)
    except Exception as exc:
        print(f"Could not prepare or export the Linux run workspace: {exc}", flush=True)
        if stage is not None:
            print(f"Staged run files retained at: {stage}", flush=True)
        return 1
    else:
        try:
            shutil.rmtree(stage)
        except OSError as exc:
            print(f"Results exported. Temporary workspace retained at {stage}: {exc}", flush=True)
        print("Run results exported.", flush=True)
        return code
    finally:
        flag.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
"""

RUN = COMMON + r"""
exec /usr/bin/python3 -u -c "$5" "$3" "$2" "$mm" run -p "$envdir" python -u "$base/RMG-Py/rmg.py" -n "$4"
"""
