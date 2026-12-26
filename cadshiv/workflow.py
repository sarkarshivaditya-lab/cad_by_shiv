"""Solver-backed static analysis workflow for named CAD-face loads."""
from __future__ import annotations

import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

from cadshiv.calculix import run_calculix
from cadshiv.config import Material
from cadshiv.inp import NamedFixedSupport, NamedSurfacePressure, export_calculix_inp
from cadshiv.results import max_displacement, parse_frd


@dataclass(frozen=True)
class StaticAnalysisSummary:
    deck_path: Path
    frd_path: Path
    node_count: int
    element_count: int
    support_node_count: int
    pressure_facet_count: int
    max_displacement: float
    max_von_mises_stress_mpa: float | None


def run_named_face_static_analysis(
    mesh_path: str | Path,
    manifest_path: str | Path,
    output_dir: str | Path,
    material: Material,
    support_face_ids: Sequence[str],
    pressure_face_ids: Sequence[str],
    pressure_mpa: float,
    timeout_seconds: int = 900,
) -> StaticAnalysisSummary:
    """Export and solve a named-face pressure case, preserving solver outputs."""
    mesh = Path(mesh_path).resolve()
    manifest = Path(manifest_path).resolve()
    destination = Path(output_dir).resolve()
    if not mesh.is_file() or not manifest.is_file():
        raise FileNotFoundError("Mesh and CAD-face manifest must both exist.")
    if not support_face_ids or not pressure_face_ids:
        raise ValueError("At least one support face and one pressure face are required.")
    if not math.isfinite(pressure_mpa) or pressure_mpa <= 0:
        raise ValueError("Pressure must be finite and positive in MPa.")
    if len(set(support_face_ids)) != len(support_face_ids):
        raise ValueError("Support face IDs must be unique.")
    if len(set(pressure_face_ids)) != len(pressure_face_ids):
        raise ValueError("Pressure face IDs must be unique.")

    destination.mkdir(parents=True, exist_ok=True)
    working_mesh = destination / "component.msh"
    working_manifest = destination / "component.faces.json"
    deck = destination / "component.inp"
    if mesh != working_mesh.resolve():
        shutil.copy2(mesh, working_mesh)
    if manifest != working_manifest.resolve():
        shutil.copy2(manifest, working_manifest)

    exported = export_calculix_inp(
        working_mesh,
        deck,
        material,
        supports=[NamedFixedSupport(tuple(support_face_ids))],
        pressures=[NamedSurfacePressure(tuple(pressure_face_ids), pressure_mpa)],
    )
    run_calculix(deck, timeout_seconds=timeout_seconds)
    frd = destination / "component.frd"
    fields = parse_frd(frd)
    displacement = fields.get("DISP")
    if displacement is None:
        raise ValueError("CalculiX FRD output does not contain a DISP field.")

    maximum_stress = None
    stress = fields.get("STRESS")
    if stress is not None and stress.values.ndim == 2 and stress.values.shape[1] >= 6:
        sx, sy, sz, txy, tyz, tzx = stress.values[:, :6].T
        von_mises = np.sqrt(
            0.5 * ((sx - sy) ** 2 + (sy - sz) ** 2 + (sz - sx) ** 2)
            + 3.0 * (txy**2 + tyz**2 + tzx**2)
        )
        maximum_stress = float(np.max(von_mises))

    return StaticAnalysisSummary(
        deck_path=deck,
        frd_path=frd,
        node_count=exported["nodes"],
        element_count=exported["tetrahedra"],
        support_node_count=exported["support_nodes"],
        pressure_facet_count=exported["pressured_faces"],
        max_displacement=max_displacement(displacement.values),
        max_von_mises_stress_mpa=maximum_stress,
    )
