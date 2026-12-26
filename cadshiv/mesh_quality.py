"""Quality checks for first-order tetrahedral meshes.

Units are inherited from the mesh coordinates. Mean-ratio quality is
scale-independent and ranges from 0 (degenerate) to 1 (regular tetrahedron).
"""
from __future__ import annotations

import numpy as np

WARNING_QUALITY = 0.05
FAILURE_QUALITY = 0.01
RELATIVE_VOLUME_TOLERANCE = 1e-14


def assess_tetrahedral_mesh(
    points: np.ndarray,
    tetrahedra: np.ndarray,
    *,
    warning_quality: float = WARNING_QUALITY,
    failure_quality: float = FAILURE_QUALITY,
) -> dict[str, int | float | str]:
    """Assess C3D4 geometry and return counts, quality range and status.

    A negative signed volume indicates reversed/inverted connectivity under
    the Gmsh/meshio tetrahedron node-order convention. Near-zero volume is
    degenerate. The mean-ratio metric uses absolute volume so orientation and
    shape quality remain separately reported.
    """
    xyz = np.asarray(points, dtype=float)
    raw_tets = np.asarray(tetrahedra)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or len(xyz) < 4:
        raise ValueError("points must have shape (n, 3) with at least four nodes.")
    if not np.isfinite(xyz).all():
        raise ValueError("Mesh coordinates must all be finite.")
    if raw_tets.ndim != 2 or raw_tets.shape[1] != 4 or len(raw_tets) == 0:
        raise ValueError("tetrahedra must have shape (m, 4) and contain elements.")
    if (
        not np.issubdtype(raw_tets.dtype, np.integer)
        and (
            not np.isfinite(raw_tets).all()
            or not np.equal(raw_tets, np.floor(raw_tets)).all()
        )
    ):
        raise ValueError("Tetrahedron connectivity must contain integer node indices.")
    tets = raw_tets.astype(np.int64, copy=False)
    if tets.min() < 0 or tets.max() >= len(xyz):
        raise ValueError("Tetrahedron connectivity contains an out-of-range node index.")
    if not np.isfinite(warning_quality) or not np.isfinite(failure_quality):
        raise ValueError("Quality thresholds must be finite.")
    if not 0.0 < failure_quality < warning_quality <= 1.0:
        raise ValueError("Require 0 < failure_quality < warning_quality <= 1.")

    element_points = xyz[tets]
    edges = element_points[:, [1, 2, 3, 2, 3, 3]] - element_points[:, [0, 0, 0, 1, 1, 2]]
    edge_length_squared_sum = np.einsum("ijk,ijk->i", edges, edges)
    vectors = element_points[:, 1:] - element_points[:, :1]
    determinants = np.linalg.det(vectors)
    signed_volumes = determinants / 6.0

    diagonal = float(np.linalg.norm(np.ptp(xyz, axis=0)))
    volume_tolerance = max(diagonal**3 * RELATIVE_VOLUME_TOLERANCE, np.finfo(float).tiny)
    degenerate = np.abs(signed_volumes) <= volume_tolerance
    inverted = signed_volumes < -volume_tolerance
    usable = (~degenerate) & (edge_length_squared_sum > 0.0)

    qualities = np.zeros(len(tets), dtype=float)
    qualities[usable] = (
        12.0 * (3.0 * np.abs(signed_volumes[usable])) ** (2.0 / 3.0)
        / edge_length_squared_sum[usable]
    )
    qualities = np.clip(qualities, 0.0, 1.0)
    below_warning = qualities < warning_quality
    below_failure = qualities < failure_quality

    if np.any(degenerate) or np.any(inverted) or np.any(below_failure):
        status = "fail"
    elif np.any(below_warning):
        status = "warning"
    else:
        status = "pass"

    return {
        "elements": len(tets),
        "degenerate_elements": int(degenerate.sum()),
        "inverted_elements": int(inverted.sum()),
        "warning_quality": float(warning_quality),
        "failure_quality": float(failure_quality),
        "below_warning_elements": int(below_warning.sum()),
        "below_failure_elements": int(below_failure.sum()),
        "minimum_quality": float(qualities.min()),
        "mean_quality": float(qualities.mean()),
        "status": status,
    }
