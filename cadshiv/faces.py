"""CAD-face identity and mesh provenance for STEP-derived tetrahedral meshes."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import gmsh


SCHEMA_VERSION = 1


def face_manifest_path(mesh_path: str | Path) -> Path:
    """Return the sidecar path associated with a Gmsh mesh."""
    return Path(mesh_path).with_suffix(".faces.json")


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalise(values: list[float], lower: list[float], scale: float) -> list[float]:
    return [round((value - origin) / scale, 9) for value, origin in zip(values, lower)]


def collect_face_manifest(step_path: str | Path, mesh_path: str | Path) -> dict[str, Any]:
    """Describe every imported CAD surface and bind it to its Gmsh entity tag.

    IDs are deterministic for an unchanged STEP file and import. Geometry
    fingerprints are kept separately so a later import can attempt an
    unambiguous match without pretending that STEP contains modeling history.
    """
    step = Path(step_path)
    mesh = Path(mesh_path)
    source_hash = sha256_file(step)
    bounds = list(map(float, gmsh.model.getBoundingBox(-1, -1)))
    lower = bounds[:3]
    diagonal = math.sqrt(sum((bounds[i + 3] - bounds[i]) ** 2 for i in range(3)))
    if not math.isfinite(diagonal) or diagonal <= 0:
        raise ValueError("Cannot identify CAD faces in a zero-size model.")

    faces = []
    for dim, tag in gmsh.model.getEntities(2):
        surface_type = str(gmsh.model.getType(dim, tag))
        area = float(gmsh.model.occ.getMass(dim, tag))
        centre = list(map(float, gmsh.model.occ.getCenterOfMass(dim, tag)))
        face_bounds = list(map(float, gmsh.model.getBoundingBox(dim, tag)))
        upward, _ = gmsh.model.getAdjacencies(dim, tag)
        descriptor = {
            "surface_type": surface_type,
            "area_ratio": round(area / (diagonal * diagonal), 9),
            "centre_normalised": _normalise(centre, lower, diagonal),
            "bounds_normalised": [
                round((value - lower[i % 3]) / diagonal, 9)
                for i, value in enumerate(face_bounds)
            ],
            "adjacent_volume_count": len(upward),
        }
        fingerprint = hashlib.sha256(
            json.dumps(descriptor, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        face_id = hashlib.sha256(
            f"cadshiv:{source_hash}:{int(tag)}:{fingerprint}".encode()
        ).hexdigest()[:32]
        faces.append({
            "face_id": face_id,
            "entity_tag": int(tag),
            "surface_type": surface_type,
            "area": area,
            "centre_of_mass": centre,
            "bounds": face_bounds,
            "adjacent_volume_tags": sorted(int(value) for value in upward),
            "fingerprint": fingerprint,
        })

    if not faces:
        raise ValueError("STEP import contains no CAD surface entities.")

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "source_step_sha256": source_hash,
        "mesh_sha256": sha256_file(mesh),
        "mesh_file": mesh.name,
        "model_bounds": bounds,
        "faces": faces,
    }
    target = face_manifest_path(mesh)
    target.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def load_face_manifest(path: str | Path) -> dict[str, Any]:
    """Load and validate a face manifest sidecar."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(source)
    data = json.loads(source.read_text(encoding="utf-8"))
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("Unsupported CAD face manifest schema version.")
    faces = data.get("faces")
    if not isinstance(faces, list) or not faces:
        raise ValueError("CAD face manifest contains no face records.")
    ids = [face.get("face_id") for face in faces]
    tags = [face.get("entity_tag") for face in faces]
    if any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("CAD face manifest contains invalid or duplicate face IDs.")
    if any(not isinstance(value, int) or value <= 0 for value in tags):
        raise ValueError("CAD face manifest contains invalid Gmsh entity tags.")
    return data


def reconcile_face_manifests(
    previous: dict[str, Any], current: dict[str, Any]
) -> dict[str, Any]:
    """Carry IDs across re-import only when a geometry fingerprint is unique.

    Ambiguous and missing matches remain explicitly unresolved. This is a
    geometric correspondence aid, not a replacement for OCAF topology history.
    """
    old_by_fp: dict[str, list[dict[str, Any]]] = {}
    new_by_fp: dict[str, list[dict[str, Any]]] = {}
    for face in previous.get("faces", []):
        old_by_fp.setdefault(face["fingerprint"], []).append(face)

    result = dict(current)
    result["faces"] = [dict(face) for face in current.get("faces", [])]
    for face in result["faces"]:
        new_by_fp.setdefault(face["fingerprint"], []).append(face)
    outcomes = {"matched": 0, "ambiguous": 0, "unmatched": 0}
    for fingerprint, new_faces in new_by_fp.items():
        old_faces = old_by_fp.get(fingerprint, [])
        if len(new_faces) == 1 and len(old_faces) == 1:
            new_faces[0]["face_id"] = old_faces[0]["face_id"]
            new_faces[0]["identity_status"] = "matched_by_unique_geometry"
            outcomes["matched"] += 1
        elif new_faces and old_faces:
            for face in new_faces:
                face["identity_status"] = "ambiguous"
            outcomes["ambiguous"] += len(new_faces)
        else:
            for face in new_faces:
                face["identity_status"] = "new_unmatched"
            outcomes["unmatched"] += len(new_faces)
    result["reconciliation"] = outcomes
    return result


def selected_surface_tags(
    manifest: dict[str, Any], face_ids: tuple[str, ...]
) -> set[int]:
    """Resolve user-facing CAD face IDs to Gmsh geometric entity tags."""
    if (
        not isinstance(face_ids, tuple)
        or not face_ids
        or any(not isinstance(value, str) or not value.strip() for value in face_ids)
    ):
        raise ValueError("CAD face IDs must be a non-empty tuple of non-empty strings.")
    if len(set(face_ids)) != len(face_ids):
        raise ValueError("CAD face IDs must be unique; duplicate selection is not allowed.")
    by_id = {face["face_id"]: face for face in manifest["faces"]}
    missing = sorted(set(face_ids) - set(by_id))
    if missing:
        raise ValueError("Unknown or stale CAD face ID(s): " + ", ".join(missing))
    return {int(by_id[face_id]["entity_tag"]) for face_id in face_ids}
