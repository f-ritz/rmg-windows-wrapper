"""Compare official website example run directly vs wrapper-generated input.

Requires Linux build dependencies and internet access.
"""
import argparse
import ast
import json
from pathlib import Path
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rmg_desktop import backend
from rmg_desktop.model import GasCase

def normalized_chemkin(path):
    # Ignore whitespace and comment differences, never ignore numeric parameters.
    return "".join("".join(line.split("!", 1)[0].split()) for line in path.read_text().splitlines())

def normalized_dictionary(path):
    return sorted(" ".join(block.split()) for block in path.read_text().strip().split("\n\n") if block.strip())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", default="4.0.0")
    parser.add_argument("--output", type=Path, default=Path("benchmark-results"))
    args = parser.parse_args()
    engine = backend.install(args.version, lambda s: print(s, end="", flush=True))
    official = backend.example(engine)
    generated = GasCase().render()
    # Keyword order and literal types must match (formatting is immaterial).
    if ast.dump(ast.parse(official)) != ast.dump(ast.parse(generated)):
        raise SystemExit("Official example and generated input differ. Review compatibility before claiming equivalence.")
    ref = backend.prepare_run(args.output, official, engine, name="reference")
    candidate = backend.prepare_run(args.output, generated, engine, name="wrapper")
    # Independent command-line reference using upstream documented CLI.
    base = Path.home() / ".local/share/rmg-desktop" / engine.build
    direct = [str(base / "bin/micromamba"), "run", "-p", str(base / "env"),
              "python", str(base / "RMG-Py/rmg.py"), "-n", "1",
              "-o", str(ref), str(ref / "input.py")]
    code = backend.stream(direct, lambda s: print(s, end="", flush=True))
    backend.finish(ref, "completed" if code == 0 else "failed", code)
    if code:
        raise SystemExit("Reference failed.")
    backend.run(engine, candidate, "rmg-benchmark-"+uuid.uuid4().hex, 1, lambda s: print(s,end="",flush=True))
    checks = {
        "input_ast_equivalent": True,
        "chemkin_species_thermo_and_kinetics_identical": normalized_chemkin(ref/"chemkin/chem.inp") == normalized_chemkin(candidate/"chemkin/chem.inp"),
        "species_dictionary_identical": normalized_dictionary(ref/"chemkin/species_dictionary.txt") == normalized_dictionary(candidate/"chemkin/species_dictionary.txt"),
    }
    report = {"checks":checks,"passed":all(checks.values()),"reference":str(ref),"wrapper":str(candidate),"engine":engine.__dict__}
    path = args.output/"comparison.json"
    path.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    if not report["passed"]: raise SystemExit(1)

if __name__ == "__main__":
    main()
