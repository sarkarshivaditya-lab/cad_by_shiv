"""CalculiX deck adaptation for BESO while retaining CAD by Shiv BCs."""
from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Sequence

from cadshiv.config import Material
from cadshiv.inp import (
    FixedSupport,
    NamedFixedSupport,
    NamedSurfacePressure,
    NodalForce,
    SurfacePressure,
    export_calculix_inp,
)


def _elset_lines(name: str, values: set[int]) -> list[str]:
    lines = [f"*ELSET, ELSET={name}"]
    ordered = sorted(values)
    lines.extend(
        ", ".join(str(value) for value in ordered[index:index + 8])
        for index in range(0, len(ordered), 8)
    )
    return lines


def export_topology_calculix_inp(
    mesh_path: str | Path,
    output_path: str | Path,
    material: Material,
    *,
    active_elements: set[int],
    supports: Sequence[FixedSupport | NamedFixedSupport],
    loads: Sequence[NodalForce] | None = None,
    pressures: Sequence[SurfacePressure | NamedSurfacePressure] | None = None,
    void_stiffness_ratio: float = 1.0e-6,
) -> dict[str, int]:
    """Export a BESO state using the existing CAD by Shiv boundary-condition path.

    The normal exporter remains responsible for face identity, C3D4 face
    numbering, support sets, nodal forces and pressure cards. This adapter only
    replaces the all-solid section with active and soft-void material sections.
    """
    material.validate()
    if not math.isfinite(void_stiffness_ratio) or not 0 < void_stiffness_ratio < 1:
        raise ValueError("Void stiffness ratio must be finite and between zero and one.")

    result = export_calculix_inp(
        mesh_path,
        output_path,
        material,
        supports=supports,
        loads=loads,
        pressures=pressures,
    )
    element_count = result["tetrahedra"]
    all_elements = set(range(1, element_count + 1))
    if not active_elements or not active_elements.issubset(all_elements):
        raise ValueError("Active element set is empty or contains unknown element IDs.")
    inactive_elements = all_elements - active_elements

    destination = Path(output_path)
    lines = destination.read_text(encoding="utf-8").splitlines()
    section_index = next(
        (
            index
            for index, line in enumerate(lines)
            if line.upper().startswith("*SOLID SECTION, ELSET=EALL, MATERIAL=")
        ),
        None,
    )
    if section_index is None:
        raise ValueError("Base CalculiX deck has no expected EALL solid section.")
    section = lines[section_index]
    match = re.search(r"MATERIAL=([^,\s]+)", section, flags=re.IGNORECASE)
    if match is None:
        raise ValueError("Could not identify the solid material in the base deck.")
    material_name = match.group(1)

    insertion = section_index
    lines[insertion:insertion] = _elset_lines("ACTIVE_ELEMENTS", active_elements)
    insertion += len(_elset_lines("ACTIVE_ELEMENTS", active_elements))
    if inactive_elements:
        inactive_lines = _elset_lines("INACTIVE_ELEMENTS", inactive_elements)
        lines[insertion:insertion] = inactive_lines
        insertion += len(inactive_lines)

    section_index = next(
        index for index, line in enumerate(lines)
        if line.upper().startswith("*SOLID SECTION, ELSET=EALL, MATERIAL=")
    )
    lines[section_index] = f"*SOLID SECTION, ELSET=ACTIVE_ELEMENTS, MATERIAL={material_name}"
    if inactive_elements:
        void_material = [
            "*MATERIAL, NAME=TOPOLOGY_VOID",
            "*ELASTIC",
            f"{material.youngs_modulus_mpa * void_stiffness_ratio:.16g}, {material.poisson_ratio:.16g}",
            "*SOLID SECTION, ELSET=INACTIVE_ELEMENTS, MATERIAL=TOPOLOGY_VOID",
        ]
        lines[section_index + 1:section_index + 1] = void_material

    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {**result, "active_elements": len(active_elements), "inactive_elements": len(inactive_elements)}
