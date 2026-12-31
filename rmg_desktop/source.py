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

# A separate process group lets Stop reach worker processes as well as Python.
SUPERVISOR = r"""
import os, pathlib, signal, subprocess, sys
flag = pathlib.Path.home() / ".local/share/rmg-desktop" / sys.argv[1]
child = subprocess.Popen(sys.argv[2:], start_new_session=True)
try:
    while child.poll() is None:
        if flag.exists():
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
            break
        try:
            child.wait(timeout=.25)
        except subprocess.TimeoutExpired:
            pass
    sys.exit(child.wait())
finally:
    flag.unlink(missing_ok=True)
"""

RUN = COMMON + r"""
cd "$2"
exec /usr/bin/python3 -c "$5" "$3" "$mm" run -p "$envdir" python -u "$base/RMG-Py/rmg.py" -n "$4" -o "$PWD" "$PWD/input.py"
"""
