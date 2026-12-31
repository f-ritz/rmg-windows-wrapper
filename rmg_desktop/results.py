"""Read upstream results as data only. No RMG imports or input execution."""
from dataclasses import dataclass, field
import json
from pathlib import Path
import re


_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?")
_INDEX = re.compile(r"\((\d+)\)$")
_PROFILE = re.compile(r"simulation_(\d+)_(\d+)\.(csv|png)$", re.I)


@dataclass
class Reaction:
    equation: str
    A: str
    n: str
    Ea: str
    lines: list[str] = field(default_factory=list)

    @property
    def source(self):
        for pattern in (r"!\s*family:\s*(.+)", r"!\s*Library reaction:\s*(.+)",
                        r"!\s*Template reaction:\s*(.+)"):
            for line in self.lines:
                match = re.search(pattern, line, re.I)
                if match:
                    return match.group(1).strip()
        return ""


@dataclass
class Mechanism:
    species: list[str] = field(default_factory=list)
    reactions: list[Reaction] = field(default_factory=list)
    thermo: dict[str, str] = field(default_factory=dict)
    reaction_units: str = ""
    warnings: list[str] = field(default_factory=list)
    source_file: Path | None = None


@dataclass(frozen=True)
class Profile:
    reactor: int
    species_count: int
    csv: Path | None
    png: Path | None

    @property
    def label(self):
        return f"Reactor {self.reactor} · {self.species_count} species"


@dataclass
class RunResults:
    folder: Path
    metadata: dict
    mechanism: Mechanism
    adjacency: dict[str, str]
    images: dict[str, Path]
    profiles: list[Profile]
    files: list[Path]
    warnings: list[str]


def read_text(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def parse_chemkin(path):
    result = Mechanism(source_file=path)
    section = ""
    seen = set()
    pending = []
    current = None
    thermo_label = None
    thermo_lines = []
    species_names = set()

    def finish_thermo():
        if thermo_label:
            result.thermo[thermo_label] = "\n".join(thermo_lines)

    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for raw in stream:
            raw = raw.rstrip("\r\n")
            line = raw.partition("!")[0].strip()
            words = line.split()
            if words and words[0].upper() == "END":
                if section == "thermo":
                    finish_thermo()
                    thermo_label = None
                if section == "reactions" and current:
                    current.lines.extend(pending)
                pending = []
                section = ""
                continue
            if not section and words:
                key = words[0].upper()
                if key in ("SPECIES", "SPEC"):
                    section = "species"
                    seen.add(section)
                    for name in words[1:]:
                        if name.upper() == "END":
                            section = ""
                            break
                        result.species.append(name)
                    species_names.update(result.species)
                    continue
                if key in ("THERM", "THERMO"):
                    section = "thermo"
                    continue
                if key in ("REACTIONS", "REAC"):
                    section = "reactions"
                    seen.add(section)
                    result.reaction_units = " ".join(words[1:])
                    continue
                if key in ("ELEMENTS", "ELEM", "TRANSPORT", "TRAN"):
                    section = "other"
                    continue
            if section == "species" and words:
                for name in words:
                    if name.upper() == "END":
                        section = ""
                        break
                    result.species.append(name)
                    species_names.add(name)
            elif section == "thermo" and words:
                # NASA7 entries written by RMG have a species header ending in 1.
                label = words[0]
                if label in species_names and words[-1] == "1":
                    finish_thermo()
                    thermo_label, thermo_lines = label, [raw]
                elif thermo_label:
                    thermo_lines.append(raw)
            elif section == "reactions":
                if not line:
                    if raw.lstrip().startswith("!"):
                        pending.append(raw)
                    continue
                parts = line.rsplit(None, 3)
                if (len(parts) == 4 and "=" in parts[0]
                        and all(_NUMBER.fullmatch(v) for v in parts[1:])):
                    current = Reaction(*parts, lines=pending + [raw])
                    result.reactions.append(current)
                    pending = []
                elif current:
                    current.lines.extend(pending + [raw])
                    pending = []
                else:
                    result.warnings.append("Unrecognized line before the first reaction record.")
    if section == "thermo":
        finish_thermo()
    if section:
        result.warnings.append("The mechanism appears to have an unfinished section.")
    if "species" not in seen or "reactions" not in seen:
        result.warnings.append("One or more expected CHEMKIN sections are missing.")
    return result


def read_adjacency(path):
    entries = {}
    for block in re.split(r"\n\s*\n", read_text(path).strip()):
        lines = block.strip().splitlines()
        if len(lines) > 1:
            entries[lines[0].strip()] = "\n".join(lines[1:])
    return entries


def species_images(folder, labels):
    exact = {}
    by_index = {}
    for path in (folder / "species").glob("*.png"):
        exact[path.stem] = path
        match = _INDEX.search(path.stem)
        if match:
            by_index.setdefault(match.group(1), []).append(path)
    result = {}
    for label in labels:
        if label in exact:
            result[label] = exact[label]
        else:
            match = _INDEX.search(label)
            candidates = by_index.get(match.group(1), []) if match else []
            if len(candidates) == 1:
                result[label] = candidates[0]
    return result


def find_profiles(folder):
    pairs = {}
    for path in (folder / "solver").glob("simulation_*"):
        match = _PROFILE.fullmatch(path.name)
        if match and path.is_file():
            key = tuple(map(int, match.group(1, 2)))
            pairs.setdefault(key, {})[match.group(3).lower()] = path
    return [Profile(*key, files.get("csv"), files.get("png"))
            for key, files in sorted(pairs.items(), key=lambda item: (item[0][0], -item[0][1]))]


def read_run(folder):
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise ValueError("Choose a saved RMG run directory.")
    warnings = []
    metadata = {}
    meta = folder / "run.json"
    if meta.is_file():
        try:
            metadata = json.loads(read_text(meta))
            if not isinstance(metadata, dict):
                raise ValueError("Metadata is not an object.")
        except (ValueError, OSError) as exc:
            warnings.append(f"Could not read run metadata: {exc}")
            metadata = {}
    chemkin = folder / "chemkin"
    plain = chemkin / "chem.inp"
    annotated = chemkin / "chem_annotated.inp"
    if annotated.is_file():
        mechanism = parse_chemkin(annotated)
    elif plain.is_file():
        mechanism = parse_chemkin(plain)
    else:
        mechanism = Mechanism(warnings=["No final core CHEMKIN file is available."])
    # The upstream annotated file is the same mechanism with additional
    # provenance comments. Use its original text; never calculate rates here.
    adjacency = {}
    dictionary = chemkin / "species_dictionary.txt"
    if dictionary.is_file():
        adjacency = read_adjacency(dictionary)
    profiles = find_profiles(folder)
    files = []
    for relative in ("input.py", "run.json", "desktop.log", "RMG.log",
                     "chemkin/chem.inp", "chemkin/chem_annotated.inp",
                     "chemkin/species_dictionary.txt", "chemkin/chem_edge.inp",
                     "chemkin/chem_edge_annotated.inp",
                     "cantera_from_ck/chem.yaml", "cantera_from_ck/chem_annotated.yaml"):
        path = folder / relative
        if path.is_file():
            files.append(path)
    files.extend(p.csv for p in profiles if p.csv is not None)
    if not files and not profiles and not (folder / "output.html").is_file():
        raise ValueError("This folder contains no recognized RMG outputs. Select an individual run folder.")
    if metadata.get("status") != "completed":
        warnings.append("Completion is not confirmed. Results may be partial or from an external run.")
    return RunResults(folder, metadata, mechanism, adjacency,
                      species_images(folder, mechanism.species), profiles,
                      files, warnings + mechanism.warnings)


def latest_run(root):
    root = Path(root)
    if not root.is_dir():
        raise ValueError("Project folder does not exist yet.")
    candidates = [path for path in root.iterdir()
                  if path.is_dir() and (path / "run.json").is_file()]
    if not candidates:
        raise ValueError("No saved RMG runs found in this project folder. Use Open run to browse elsewhere.")
    return max(candidates, key=lambda path: (path / "run.json").stat().st_mtime)


def preview_text(path, limit=1_000_000):
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    result = data[:limit].decode("utf-8-sig", errors="replace")
    if len(data) > limit:
        result += "\n\n[Preview truncated. Open the run folder for the full file.]"
    return result
