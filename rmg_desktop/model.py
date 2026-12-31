"""A narrow, validated input builder. Raw mode covers other RMG input blocks."""
from dataclasses import dataclass
from math import isfinite
import ast

@dataclass(frozen=True)
class Species:
    label: str
    smiles: str
    amount: float
    reactive: bool = True

@dataclass(frozen=True)
class GasCase:
    temperature: float = 1350
    pressure: float = 1.0
    termination_time: float = 1e6
    conversion_species: str = "ethane"
    conversion: float = 0.9
    tolerance: float = 0.1
    species: tuple[Species, ...] = (Species("ethane", "CC", 1.0),)
    thermo: tuple[str, ...] = ("primaryThermoLibrary",)
    reaction: tuple[str, ...] = ()
    seeds: tuple[str, ...] = ()

    extra_conditions: tuple[tuple[float, float], ...] = ()
    families: tuple[str, ...] = ()
    atol: float = 1e-16
    rtol: float = 1e-8
    edge_limit: int = 100000
    filtering: bool = True
    interrupt: float | None = None

    def render(self) -> str:
        def positive(value, label):
            if not isfinite(value) or value <= 0:
                raise ValueError(f"{label} must be finite and positive.")
        for v, name in [(self.temperature, "Temperature"), (self.pressure, "Pressure"),
                        (self.termination_time, "Termination time"), (self.tolerance, "Tolerance")]:
            positive(v, name)
        if self.tolerance > 1:
            raise ValueError("Tolerance must not exceed 1.")
        labels = [s.label for s in self.species]
        if not labels or len(set(labels)) != len(labels):
            raise ValueError("Species labels must be unique and nonempty.")
        for s in self.species:
            if not s.label.strip() or not s.smiles.strip():
                raise ValueError("Every species requires a label and SMILES.")
            if not isfinite(s.amount) or s.amount < 0:
                raise ValueError("Mole fractions must be finite and nonnegative.")
        total = sum(s.amount for s in self.species)
        if abs(total - 1) > 1e-8:
            raise ValueError(f"Mole fractions must sum to 1 (currently {total:g}).")
        if self.conversion_species:
            if self.conversion_species not in labels or not (0 < self.conversion <= 1):
                raise ValueError("Conversion requires a listed species and fraction in (0, 1].")
            target = next(s for s in self.species if s.label == self.conversion_species)
            if target.amount <= 0 or not target.reactive:
                raise ValueError("Conversion species must be reactive with a positive initial mole fraction.")
        positive(self.atol, "Absolute tolerance")
        positive(self.rtol, "Relative tolerance")
        interrupt = self.tolerance if self.interrupt is None else self.interrupt
        positive(interrupt, "Interrupt tolerance")
        if type(self.edge_limit) is not int or self.edge_limit < 1:
            raise ValueError("Edge limit must be a positive integer.")
        families = list(self.families) or "default"
        blocks = [f"""database(
    thermoLibraries={list(self.thermo)!r},
    reactionLibraries={list(self.reaction)!r},
    seedMechanisms={list(self.seeds)!r},
    kineticsDepositories=['training'],
    kineticsFamilies={families!r},
    kineticsEstimator='rate rules',
)"""]
        for s in self.species:
            blocks.append(f"species(label={s.label!r}, reactive={s.reactive!r}, structure=SMILES({s.smiles!r}))")
        conv = f"    terminationConversion={{{self.conversion_species!r}: {self.conversion!r}}},\n" if self.conversion_species else ""
        for temperature, pressure in ((self.temperature, self.pressure), *self.extra_conditions):
            positive(temperature, "Reactor temperature")
            positive(pressure, "Reactor pressure")
            blocks.append(f"""simpleReactor(
    temperature=({temperature!r}, 'K'),
    pressure=({pressure!r}, 'bar'),
    initialMoleFractions={dict(zip(labels, (s.amount for s in self.species)))!r},
{conv}    terminationTime=({self.termination_time!r}, 's'),
)""")
        blocks.extend([f"simulator(atol={self.atol!r}, rtol={self.rtol!r})".replace("e-0", "e-"),
          f"""model(
    toleranceKeepInEdge=0.0,
    toleranceMoveToCore={self.tolerance!r},
    toleranceInterruptSimulation={interrupt!r},
    maximumEdgeSpecies={self.edge_limit!r},
    filterReactions={self.filtering!r},
)""",
          """options(
    units='si',
    generateOutputHTML=True,
    generatePlots=False,
    saveEdgeSpecies=True,
    saveSimulationProfiles=True,
)"""])
        result = "\n\n".join(blocks) + "\n"
        ast.parse(result)
        return result
