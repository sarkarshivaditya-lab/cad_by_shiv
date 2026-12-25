"""Parser for supported fixed-width nodal records in CalculiX FRD files."""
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
    return float(np.linalg.norm(data[:, :3], axis=1).max())
