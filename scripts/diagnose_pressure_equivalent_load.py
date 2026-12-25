"""Compare CalculiX surface pressure with equivalent consistent nodal loads.

This is a diagnostic script, not part of the production exporter. It creates
two decks from the same mesh, material, support, and top-face load footprint:
one using the production *DLOAD pressure exporter and one replacing that
pressure with the equivalent triangular-face nodal forces.
"""
from collections import Counter
from itertools import combinations
from pathlib import Path
import re

import meshio
import numpy as np

from cadshiv.config import load_materials
from cadshiv.inp import FixedSupport, SurfacePressure, export_calculix_inp

MESH = Path("runs/benchmark_075mm.msh")
PRESSURE_DECK = Path("runs/benchmark_pressure_equiv_pressure.inp")
NODAL_DECK = Path("runs/benchmark_consistent_nodal.inp")
PRESSURE_MPA = 0.0001
EXPECTED_FORCE_N = 0.1


def main() -> None:
    materials = load_materials("config/materials.json")
    steel = materials["Structural steel (generic illustrative)"]

    result = export_calculix_inp(
        MESH,
        PRESSURE_DECK,
        steel,
        supports=[FixedSupport(axis="x", position="min")],
        pressures=[
            SurfacePressure(
                axis="z",
                position="max",
                pressure_mpa=PRESSURE_MPA,
            )
        ],
    )
    print("Pressure deck:", result)

    mesh = meshio.read(MESH)
    points = np.asarray(mesh.points, dtype=float)[:, :3]
    tetra_blocks = [
        np.asarray(block.data, dtype=int)
        for block in mesh.cells
        if block.type == "tetra"
    ]
    if not tetra_blocks:
        raise ValueError("Mesh contains no linear tetrahedral elements.")
    tetrahedra = np.vstack(tetra_blocks)

    z = points[:, 2]
    z_max = float(z.max())
    tolerance = max(float(np.ptp(z)) * 1e-9, 1e-8)

    # A face appearing once is an exterior tetrahedral face.
    face_counts: Counter[tuple[int, int, int]] = Counter()
    for tetra in tetrahedra:
        for face in combinations((int(node) for node in tetra), 3):
            face_counts[tuple(sorted(face))] += 1

    nodal_forces: dict[int, float] = {}
    selected_faces = 0
    total_area = 0.0

    for face, owner_count in face_counts.items():
        if owner_count != 1:
            continue
        if not np.all(np.abs(z[list(face)] - z_max) <= tolerance):
            continue

        a, b, c = points[list(face)]
        area = 0.5 * float(np.linalg.norm(np.cross(b - a, c - a)))
        if not np.isfinite(area) or area <= 0:
            raise ValueError("Found an invalid top boundary triangle.")

        # Uniform pressure on a linear triangle gives p*A/3 to each vertex.
        # Positive pressure on the top face acts in the negative Z direction.
        force_per_node = -PRESSURE_MPA * area / 3.0
        for node_index in face:
            node_id = node_index + 1
            nodal_forces[node_id] = (
                nodal_forces.get(node_id, 0.0) + force_per_node
            )

        selected_faces += 1
        total_area += area

    total_force = sum(nodal_forces.values())
    expected_force = -PRESSURE_MPA * total_area

    # Loads on the fixed x=min edge are especially important to inspect:
    # these nodes are both on the pressure surface and fully constrained.
    support_node_ids = set(
        (np.flatnonzero(np.abs(points[:, 0] - points[:, 0].min()) <=
                        max(float(np.ptp(points[:, 0])) * 1e-9, 1e-8)) + 1).tolist()
    )
    constrained_edge_force = sum(
        force for node_id, force in nodal_forces.items()
        if node_id in support_node_ids
    )
    free_surface_force = total_force - constrained_edge_force
    if not np.isclose(total_force, expected_force, rtol=1e-10, atol=1e-12):
        raise AssertionError(
            f"Equivalent nodal resultant is {total_force:.12g} N; "
            f"pressure-area resultant is {expected_force:.12g} N."
        )
    if not np.isclose(abs(total_force), EXPECTED_FORCE_N, rtol=1e-8, atol=1e-10):
        raise AssertionError(
            f"Expected a {EXPECTED_FORCE_N:g} N resultant for this benchmark, "
            f"got {abs(total_force):.12g} N. Check the mesh dimensions and pressure."
        )

    deck_text = PRESSURE_DECK.read_text(encoding="utf-8")
    replacement = "*CLOAD\n"
    for node_id, force_z in sorted(nodal_forces.items()):
        replacement += f"{node_id}, 3, {force_z:.16g}\n"

    updated_text, replacements = re.subn(
        r"(?ims)^\*DLOAD\s*\n.*?(?=^\*|\Z)",
        replacement,
        deck_text,
    )
    if replacements != 1:
        raise RuntimeError(
            f"Expected to replace exactly one *DLOAD section; replaced {replacements}."
        )

    NODAL_DECK.write_text(updated_text, encoding="utf-8")

    print(f"Selected top boundary triangles: {selected_faces}")
    print(f"Reconstructed top area: {total_area:.9f} mm^2")
    print(f"Equivalent loaded nodes: {len(nodal_forces)}")
    print(f"Equivalent total force: {total_force:.12f} N")
    print(f"Loaded nodes also on fixed x=min support: {len(support_node_ids.intersection(nodal_forces))}")
    print(f"Load assigned to constrained support edge: {constrained_edge_force:.12f} N")
    print(f"Load assigned to unconstrained part of top surface: {free_surface_force:.12f} N")
    print(f"Expected support reaction: {abs(total_force):.12f} N")
    print("Created:", NODAL_DECK)


if __name__ == "__main__":
    main()
