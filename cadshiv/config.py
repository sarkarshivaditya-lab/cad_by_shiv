"""Material data loading and validation."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Material:
    name: str
    youngs_modulus_mpa: float
    poisson_ratio: float
    density_kg_m3: float
    yield_strength_mpa: float
    description: str = ""

    def validate(self) -> None:
        numeric_values = (
            self.youngs_modulus_mpa,
            self.poisson_ratio,
            self.density_kg_m3,
            self.yield_strength_mpa,
        )
        if not all(math.isfinite(value) for value in numeric_values):
            raise ValueError("Material properties must all be finite.")
        if self.youngs_modulus_mpa <= 0:
            raise ValueError("Young's modulus must be positive.")
        if not 0.0 < self.poisson_ratio < 0.5:
            raise ValueError("Poisson's ratio must be between 0 and 0.5.")
        if self.density_kg_m3 <= 0 or self.yield_strength_mpa <= 0:
            raise ValueError("Density and yield strength must be positive.")

def load_materials(path: str | Path) -> dict[str, Material]:
    with Path(path).open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    result = {}
    for name, values in raw.items():
        material = Material(name=name, **values)
        material.validate()
        result[name] = material
    return result
