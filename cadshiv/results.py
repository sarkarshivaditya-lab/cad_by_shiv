"""Defensive FRD nodal result parser (initial supported record subset)."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import numpy as np

@dataclass(frozen=True)
class NodalField:
    name: str
    node_ids: np.ndarray
    values: np.ndarray

def parse_frd(path: str | Path) -> dict[str, NodalField]:
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    lines = source.read_text(errors="replace").splitlines()
    fields: dict[str, NodalField] = {}
    name = None
    node_values: dict[int, list[float]] = {}
    in_data = False
    def save() -> None:
        nonlocal node_values
        if name and node_values:
            ids = np.array(sorted(node_values), dtype=int)
            fields[name] = NodalField(name, ids, np.array([node_values[i] for i in ids], dtype=float))
        node_values = {}
    for line in lines:
        if line.startswith(" -4"):
            save(); name = line[3:].strip(); in_data = False
        elif line.startswith(" -5"):
            in_data = True
        elif line.startswith(" -3"):
            in_data = False
        elif in_data and line.startswith(" -1"):
            parts = line.split()
            if len(parts) >= 3:
                try:
                    node_values[int(parts[1])] = [float(v.replace("D", "E")) for v in parts[2:]]
                except ValueError:
                    continue
    save()
    if not fields:
        raise ValueError("No supported nodal result blocks found in FRD file.")
    return fields

def max_displacement(values: np.ndarray) -> float:
    data = np.asarray(values, dtype=float)
    if data.ndim != 2 or data.shape[1] < 3:
        raise ValueError("Displacement data must have at least three columns.")
    return float(np.linalg.norm(data[:, :3], axis=1).max())
