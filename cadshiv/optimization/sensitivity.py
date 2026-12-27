"""BESO sensitivity filtering and deterministic element selection."""
from __future__ import annotations

import math

from cadshiv.optimization.mesh_data import OptimizationMesh


_MAX_NEIGHBOR_PAIRS = 2_000_000


def sensitivity_neighborhoods(
    mesh: OptimizationMesh, physical_radius: float | None = None
) -> dict[int, tuple[tuple[int, float], ...]]:
    """Build adjacency or physical-radius filter neighborhoods."""
    if physical_radius is None:
        return {
            element: tuple((neighbor, 1.0) for neighbor in (*mesh.adjacency[element], element))
            for element in mesh.tetrahedra
        }
    if not math.isfinite(physical_radius) or physical_radius <= 0:
        raise ValueError("Sensitivity filter radius must be finite and positive.")

    centroids = {
        element: tuple(
            sum(mesh.nodes[node][axis] for node in connectivity) / 4.0
            for axis in range(3)
        )
        for element, connectivity in mesh.tetrahedra.items()
    }
    buckets: dict[tuple[int, int, int], list[int]] = {}
    for element, point in centroids.items():
        cell = tuple(math.floor(value / physical_radius) for value in point)
        buckets.setdefault(cell, []).append(element)

    result: dict[int, tuple[tuple[int, float], ...]] = {}
    pair_count = 0
    for element in sorted(mesh.tetrahedra):
        point = centroids[element]
        cell = tuple(math.floor(value / physical_radius) for value in point)
        candidates: list[tuple[int, float]] = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for neighbor in buckets.get((cell[0] + dx, cell[1] + dy, cell[2] + dz), ()):
                        distance = math.sqrt(sum(
                            (point[axis] - centroids[neighbor][axis]) ** 2
                            for axis in range(3)
                        ))
                        if distance < physical_radius:
                            pair_count += 1
                            if pair_count > _MAX_NEIGHBOR_PAIRS:
                                raise ValueError("Sensitivity filter creates too many neighbor pairs.")
                            candidates.append((neighbor, physical_radius - distance))
        result[element] = tuple(sorted(candidates))
    return result


def filtered_sensitivities(
    mesh: OptimizationMesh,
    element_strain_energy: dict[int, float],
    active_elements: set[int],
    previous: dict[int, float] | None = None,
    neighborhoods: dict[int, tuple[tuple[int, float], ...]] | None = None,
) -> dict[int, float]:
    """Filter element strain-energy density and average with prior iteration."""
    if not active_elements or not active_elements.issubset(mesh.all_elements):
        raise ValueError("Active element set is empty or contains unknown elements.")
    if set(element_strain_energy) != set(mesh.all_elements):
        raise ValueError("Strain-energy data must contain every mesh element.")
    if any(not math.isfinite(value) or value < 0 for value in element_strain_energy.values()):
        raise ValueError("Element strain energies must be finite and non-negative.")
    if neighborhoods is None:
        neighborhoods = sensitivity_neighborhoods(mesh)

    raw = {
        element: element_strain_energy[element] / mesh.volumes[element]
        for element in active_elements
    }
    filtered: dict[int, float] = {}
    for element in sorted(mesh.tetrahedra):
        available = [
            (raw[neighbor], weight)
            for neighbor, weight in neighborhoods[element]
            if neighbor in raw and weight > 0
        ]
        if not available:
            current = previous.get(element, 0.0) if previous else 0.0
        else:
            weight_sum = sum(weight for _, weight in available)
            current = sum(value * weight for value, weight in available) / weight_sum
        value = current if previous is None else 0.5 * current + 0.5 * previous.get(element, current)
        if not math.isfinite(value) or value < 0:
            raise ValueError("Filtered element sensitivity is invalid.")
        filtered[element] = value
    return filtered


def active_volume_fraction(mesh: OptimizationMesh, active: set[int]) -> float:
    if not active or not active.issubset(mesh.all_elements):
        raise ValueError("Active element set is empty or contains unknown elements.")
    return sum(mesh.volumes[element] for element in active) / mesh.total_volume


def choose_active_elements(
    mesh: OptimizationMesh,
    sensitivity: dict[int, float],
    target_fraction: float,
    *,
    protected_elements: set[int] | frozenset[int] | None = None,
) -> set[int]:
    """Keep the highest-sensitivity elements while preserving protected regions."""
    if not math.isfinite(target_fraction) or not 0 < target_fraction <= 1:
        raise ValueError("Target volume fraction must be greater than zero and at most one.")
    if set(sensitivity) != set(mesh.all_elements):
        raise ValueError("Sensitivity data must contain every mesh element.")
    if any(not math.isfinite(value) or value < 0 for value in sensitivity.values()):
        raise ValueError("Sensitivity values must be finite and non-negative.")
    protected = set(mesh.protected_elements if protected_elements is None else protected_elements)
    if not protected.issubset(mesh.all_elements):
        raise ValueError("Protected element set contains unknown elements.")
    target_volume = target_fraction * mesh.total_volume
    protected_volume = sum(mesh.volumes[element] for element in protected)
    if protected_volume > target_volume + mesh.total_volume * 1e-12:
        raise ValueError("Protected regions exceed the requested target volume fraction.")

    chosen = set(protected)
    chosen_volume = protected_volume
    candidates = sorted(
        (element for element in mesh.tetrahedra if element not in chosen),
        key=lambda element: (-sensitivity[element], element),
    )
    for element in candidates:
        if chosen_volume >= target_volume:
            break
        chosen.add(element)
        chosen_volume += mesh.volumes[element]
    return chosen
