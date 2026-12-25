"""Parser and utilities for CalculiX result data."""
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
    """Parse fixed-width FRD result blocks containing -1 records.

    FRD records use a 10-character identifier followed by 12-character
    numeric fields. Splitting on whitespace is unsafe because adjacent
    negative values may have no separating whitespace.
    """
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)

    fields: dict[str, NodalField] = {}
    name: str | None = None
    node_values: dict[int, list[float]] = {}
    in_data = False

    def save() -> None:
        nonlocal node_values
        if name and node_values:
            ids = np.array(sorted(node_values), dtype=int)
            values = np.array([node_values[node_id] for node_id in ids], dtype=float)
            fields[name] = NodalField(name, ids, values)
        node_values = {}

    for line_number, line in enumerate(source.read_text(errors="replace").splitlines(), 1):
        if line.startswith(" -4"):
            save()
            header_parts = line[4:].split()
            name = header_parts[0] if header_parts else None
            in_data = False
        elif line.startswith(" -5"):
            in_data = True
        elif line.startswith(" -3"):
            in_data = False
        elif in_data and line.startswith(" -1"):
            try:
                node_id = int(line[3:13])
                value_text = line[13:]
                values = [
                    float(value_text[index:index + 12].replace("D", "E"))
                    for index in range(0, len(value_text), 12)
                    if value_text[index:index + 12].strip()
                ]
                if not values:
                    raise ValueError("record contains no values")
                node_values[node_id] = values
            except ValueError as exc:
                raise ValueError(
                    f"Malformed FRD result record on line {line_number}: {line!r}"
                ) from exc

    save()
    if not fields:
        raise ValueError("No supported FRD result blocks found in file.")
    return fields


def max_displacement(values: np.ndarray) -> float:
    data = np.asarray(values, dtype=float)
    if data.ndim != 2 or data.shape[1] < 3:
        raise ValueError("Displacement data must have at least three columns.")
    if data.shape[0] == 0 or not np.isfinite(data[:, :3]).all():
        raise ValueError("Displacement data must contain finite values.")
    return float(np.linalg.norm(data[:, :3], axis=1).max())


def reconcile_support_reaction(
    reported_reaction_n: np.ndarray | list[float] | tuple[float, float, float],
    applied_load_on_constrained_nodes_n: np.ndarray | list[float] | tuple[float, float, float],
) -> np.ndarray:
    """Account for applied nodal loads located on fully constrained nodes.

    In the observed CalculiX TOTALS=ONLY benchmark, the printed support RF
    total omitted the applied-load contribution at nodes that were both
    loaded and fully constrained. Under that convention, the complete
    support reaction is RF minus the applied load on those constrained nodes.

    Inputs and output are global XYZ force vectors in newtons. This helper
    performs force accounting only; it does not validate the FE solution.
    """
    reaction = np.asarray(reported_reaction_n, dtype=float)
    constrained_load = np.asarray(applied_load_on_constrained_nodes_n, dtype=float)
    if reaction.shape != (3,) or constrained_load.shape != (3,):
        raise ValueError("Reaction and constrained-node load must be XYZ vectors.")
    if not np.isfinite(reaction).all() or not np.isfinite(constrained_load).all():
        raise ValueError("Reaction and constrained-node load must be finite.")
    return reaction - constrained_load
