import meshio
import numpy as np
import pytest

from cadshiv.config import Material
from cadshiv.faces import face_manifest_path, load_face_manifest
from cadshiv.inp import (
    FixedSupport,
    NamedFixedSupport,
    NamedSurfacePressure,
    NodalForce,
    SurfacePressure,
    export_calculix_inp,
)
from cadshiv.mesh import mesh_step


@pytest.fixture
def steel():
    return Material(
        name="Test Steel",
        youngs_modulus_mpa=200000,
        poisson_ratio=0.3,
        density_kg_m3=7850,
        yield_strength_mpa=250,
    )


def tetra_mesh(path, cell_type="tetra", node_count=4):
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ] + [[0.5, 0.5, 0.5] for _ in range(node_count - 4)])
    cells = [(cell_type, np.arange(node_count).reshape(1, node_count))]
    meshio.write(path, meshio.Mesh(points, cells), file_format="gmsh")


def test_export_linear_tetra_mesh(tmp_path, steel):
    mesh_path = tmp_path / "test.msh"
    output_path = tmp_path / "test.inp"
    tetra_mesh(mesh_path)
    result = export_calculix_inp(mesh_path, output_path, steel)
    assert result == {"nodes": 4, "tetrahedra": 1}
    content = output_path.read_text()
    assert "*NODE" in content
    assert "*ELEMENT, TYPE=C3D4, ELSET=EALL" in content
    assert "*MATERIAL, NAME=Test_Steel" in content
    assert "200000, 0.3" in content
    assert "1, 1, 2, 3, 4" in content


def test_export_limits_node_coordinate_field_width(tmp_path, steel):
    mesh_path = tmp_path / "precision.msh"
    output_path = tmp_path / "precision.inp"
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, -8.480589967648076e-15],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ])
    meshio.write(
        mesh_path,
        meshio.Mesh(points, [("tetra", [[0, 1, 2, 3]])]),
        file_format="gmsh",
    )

    export_calculix_inp(mesh_path, output_path, steel)
    lines = output_path.read_text().splitlines()
    node_start = lines.index("*NODE") + 1
    node_end = lines.index("*ELEMENT, TYPE=C3D4, ELSET=EALL")
    node_rows = lines[node_start:node_end]

    assert len(node_rows) == 4
    assert all(len(field.strip()) <= 20 for row in node_rows for field in row.split(","))
    assert any("-8.48058996765e-15" in row for row in node_rows)


def test_export_rejects_quadratic_tetrahedra(tmp_path, steel):
    mesh_path = tmp_path / "quadratic.msh"
    tetra_mesh(mesh_path, "tetra10", 10)
    with pytest.raises(ValueError, match="Unsupported 3D element types"):
        export_calculix_inp(mesh_path, tmp_path / "test.inp", steel)


def test_export_rejects_missing_mesh(tmp_path, steel):
    with pytest.raises(FileNotFoundError):
        export_calculix_inp(tmp_path / "missing.msh", tmp_path / "test.inp", steel)


def test_export_rejects_degenerate_tetrahedron(tmp_path, steel):
    mesh_path = tmp_path / "degenerate.msh"
    points = np.array([
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0],
        [2.0, 0.0, 0.0], [0.0, 1.0, 0.0],
    ])
    meshio.write(mesh_path, meshio.Mesh(points, [("tetra", [[0, 1, 2, 3]])]), file_format="gmsh")
    with pytest.raises(ValueError, match="degenerate"):
        export_calculix_inp(mesh_path, tmp_path / "test.inp", steel)


def test_export_degeneracy_check_uses_local_element_scale(tmp_path, steel):
    mesh_path = tmp_path / "graded.msh"
    points = np.array([
        [0.0, 0.0, 0.0], [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0], [0.0, 0.0, 1.0],
        [1e6, 0.0, 0.0], [0.0, 1e6, 0.0],
        [0.0, 0.0, 1e6], [0.0, 0.0, 0.0],
    ])
    meshio.write(
        mesh_path,
        meshio.Mesh(points, [("tetra", [[0, 1, 2, 3], [7, 4, 5, 6]])]),
        file_format="gmsh",
    )

    result = export_calculix_inp(mesh_path, tmp_path / "graded.inp", steel)
    assert result["tetrahedra"] == 2


def test_export_normalizes_inverted_tetrahedron_before_pressure_face_numbering(tmp_path, steel):
    mesh_path = tmp_path / "inverted.msh"
    output_path = tmp_path / "inverted.inp"
    points = np.array([
        [0.0, 0.0, 0.0],
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ])
    # Swapping the first two nodes gives this tetrahedron negative signed volume.
    meshio.write(
        mesh_path,
        meshio.Mesh(points, [("tetra", [[1, 0, 2, 3]])]),
        file_format="gmsh",
    )

    export_calculix_inp(
        mesh_path,
        output_path,
        steel,
        supports=[FixedSupport(axis="z", position="max")],
        pressures=[SurfacePressure(axis="x", position="min", pressure_mpa=2.5)],
    )

    deck = output_path.read_text()
    assert "1, 1, 2, 3, 4" in deck
    assert "1, P4, 2.5" in deck


def test_export_rejects_input_output_collision(tmp_path, steel):
    mesh_path = tmp_path / "same.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="different files"):
        export_calculix_inp(mesh_path, mesh_path, steel)


def test_export_cantilever_load_case(tmp_path, steel):
    mesh_path = tmp_path / "cantilever.msh"
    output_path = tmp_path / "cantilever.inp"
    tetra_mesh(mesh_path)
    result = export_calculix_inp(mesh_path, output_path, steel, cantilever_load_n=1.0)
    assert result["fixed_face_nodes"] == 3
    assert result["loaded_face_nodes"] == 1
    deck = output_path.read_text()
    assert "*NSET, NSET=FIXED" in deck
    assert "*NSET, NSET=LOAD_FACE" in deck
    assert "*BOUNDARY" in deck
    assert "FIXED, 1, 3, 0." in deck
    assert "*CLOAD" in deck
    assert "2, 3, -1" in deck
    assert "*STATIC" in deck
    assert "0.1, 1., 1e-5, 0.1" in deck
    assert "*NODE FILE" in deck and "U" in deck
    assert "*EL FILE" in deck and "S" in deck


def test_export_rejects_nonpositive_cantilever_load(tmp_path, steel):
    mesh_path = tmp_path / "cantilever.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="finite positive"):
        export_calculix_inp(mesh_path, tmp_path / "cantilever.inp", steel, cantilever_load_n=0)


def test_generic_support_and_arbitrary_force(tmp_path, steel):
    mesh_path = tmp_path / "generic.msh"
    output_path = tmp_path / "generic.inp"
    tetra_mesh(mesh_path)
    result = export_calculix_inp(
        mesh_path, output_path, steel,
        supports=[FixedSupport(axis="x", position="min")],
        loads=[NodalForce(axis="x", position="max", direction=(1, 2, -2), total_force_n=3.0)],
    )
    deck = output_path.read_text()
    assert result["support_nodes"] == 3
    assert result["loaded_nodes"] == 1
    assert "*NSET, NSET=SUPPORT_1" in deck
    assert "*NSET, NSET=LOAD_1" in deck
    assert "SUPPORT_1, 1, 3, 0." in deck
    assert "2, 1, 1" in deck
    assert "2, 2, 2" in deck
    assert "2, 3, -2" in deck


def test_generic_selection_supports_all_axes(tmp_path, steel):
    mesh_path = tmp_path / "generic.msh"
    tetra_mesh(mesh_path)
    for axis in ("x", "y", "z"):
        result = export_calculix_inp(
            mesh_path, tmp_path / f"{axis}.inp", steel,
            supports=[FixedSupport(axis=axis, position="min")],
            loads=[NodalForce(axis=axis, position="max", direction=(0, 0, -1), total_force_n=1.0)],
        )
        assert result["support_nodes"] > 0
        assert result["loaded_nodes"] > 0


@pytest.mark.parametrize(
    "support, load, message",
    [
        (FixedSupport(axis="q", position="min"), NodalForce(axis="x", position="max", direction=(0, 0, -1), total_force_n=1), "axis"),
        (FixedSupport(axis="x", position="middle"), NodalForce(axis="x", position="max", direction=(0, 0, -1), total_force_n=1), "position"),
        (FixedSupport(axis="x", position="min", tolerance=0), NodalForce(axis="x", position="max", direction=(0, 0, -1), total_force_n=1), "tolerance"),
        (FixedSupport(axis="x", position="min"), NodalForce(axis="x", position="max", direction=(0, 0, 0), total_force_n=1), "nonzero"),
    ],
)
def test_generic_boundary_conditions_validate_inputs(tmp_path, steel, support, load, message):
    mesh_path = tmp_path / "generic.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match=message):
        export_calculix_inp(mesh_path, tmp_path / "generic.inp", steel, supports=[support], loads=[load])


def test_generic_boundary_conditions_reject_support_load_overlap(tmp_path, steel):
    mesh_path = tmp_path / "generic.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="overlaps"):
        export_calculix_inp(
            mesh_path, tmp_path / "generic.inp", steel,
            supports=[FixedSupport(axis="x", position="max")],
            loads=[NodalForce(axis="x", position="max", direction=(0, 0, -1), total_force_n=1)],
        )


def test_generic_boundary_conditions_reject_mixed_api(tmp_path, steel):
    mesh_path = tmp_path / "generic.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="either the legacy"):
        export_calculix_inp(
            mesh_path, tmp_path / "generic.inp", steel, cantilever_load_n=1,
            supports=[FixedSupport(axis="x", position="min")],
            loads=[NodalForce(axis="x", position="max", direction=(0, 0, -1), total_force_n=1)],
        )


def test_surface_pressure_exports_boundary_tetra_faces(tmp_path, steel):
    mesh_path = tmp_path / "pressure.msh"
    output_path = tmp_path / "pressure.inp"
    tetra_mesh(mesh_path)
    result = export_calculix_inp(
        mesh_path, output_path, steel,
        supports=[FixedSupport(axis="z", position="max")],
        pressures=[SurfacePressure(axis="x", position="min", pressure_mpa=2.5)],
    )
    deck = output_path.read_text()
    assert result["pressured_faces"] == 1
    assert "*ELSET, ELSET=PRESSURE_1" in deck
    assert "*DLOAD" in deck
    assert "*NODE PRINT, NSET=SUPPORT_1, TOTALS=ONLY\nRF\n" in deck
    # For the fixture tetrahedron, the x-min boundary triangle is C3D4 face 4.
    assert "1, P4, 2.5" in deck


@pytest.mark.parametrize("pressure", [0, -1, float("inf"), float("nan")])
def test_surface_pressure_rejects_invalid_magnitude(tmp_path, steel, pressure):
    mesh_path = tmp_path / "pressure.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="finite and positive"):
        export_calculix_inp(
            mesh_path, tmp_path / "pressure.inp", steel,
            supports=[FixedSupport(axis="z", position="max")],
            pressures=[SurfacePressure(axis="x", position="min", pressure_mpa=pressure)],
        )


def test_surface_pressure_rejects_non_boundary_plane(tmp_path, steel):
    mesh_path = tmp_path / "pressure.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="No exterior triangular faces"):
        export_calculix_inp(
            mesh_path, tmp_path / "pressure.inp", steel,
            supports=[FixedSupport(axis="z", position="max")],
            pressures=[SurfacePressure(axis="x", position="max", pressure_mpa=1)],
        )


def test_surface_pressure_rejects_support_overlap(tmp_path, steel):
    mesh_path = tmp_path / "pressure.msh"
    tetra_mesh(mesh_path)
    with pytest.raises(ValueError, match="fully constrained by"):
        export_calculix_inp(
            mesh_path, tmp_path / "pressure.inp", steel,
            supports=[FixedSupport(axis="x", position="min")],
            pressures=[SurfacePressure(axis="x", position="min", pressure_mpa=1)],
        )



def test_export_pressure_by_persistent_cad_face_id(tmp_path, steel):
    import gmsh

    step_path = tmp_path / "cube.step"
    mesh_path = tmp_path / "cube.msh"
    output_path = tmp_path / "cube.inp"

    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("named_pressure_cube")
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step_path))
    finally:
        gmsh.finalize()

    mesh_step(step_path, mesh_path, 3.0)
    manifest = load_face_manifest(face_manifest_path(mesh_path))
    xmax_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][0])
    result = export_calculix_inp(
        mesh_path,
        output_path,
        steel,
        supports=[FixedSupport(axis="x", position="min")],
        pressures=[NamedSurfacePressure((xmax_face["face_id"],), 1.25)],
    )

    deck = output_path.read_text()
    assert result["pressured_faces"] > 0
    assert "*DLOAD" in deck
    assert any(", P" in line and line.endswith(", 1.25") for line in deck.splitlines())


def test_named_surface_pressure_rejects_unknown_face_id(tmp_path, steel):
    import gmsh

    step_path = tmp_path / "cube.step"
    mesh_path = tmp_path / "cube.msh"
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add("named_pressure_cube_invalid")
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step_path))
    finally:
        gmsh.finalize()
    mesh_step(step_path, mesh_path, 3.0)

    with pytest.raises(ValueError, match="Unknown or stale CAD face ID"):
        export_calculix_inp(
            mesh_path,
            tmp_path / "invalid.inp",
            steel,
            supports=[FixedSupport(axis="x", position="min")],
            pressures=[NamedSurfacePressure(("not-a-real-face",), 1.0)],
        )



def _named_pressure_cube(tmp_path, name):
    import gmsh

    step_path = tmp_path / f"{name}.step"
    mesh_path = tmp_path / f"{name}.msh"
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.model.add(name)
        gmsh.model.occ.addBox(0, 0, 0, 10, 10, 10)
        gmsh.model.occ.synchronize()
        gmsh.write(str(step_path))
    finally:
        gmsh.finalize()
    mesh_step(step_path, mesh_path, 3.0)
    return mesh_path, load_face_manifest(face_manifest_path(mesh_path))


def test_named_surface_pressure_selects_multiple_cad_faces(tmp_path, steel):
    mesh_path, manifest = _named_pressure_cube(tmp_path, "multi_face_pressure_cube")
    top_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][2])
    xmax_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][0])
    result = export_calculix_inp(
        mesh_path,
        tmp_path / "multi_face.inp",
        steel,
        supports=[FixedSupport(axis="z", position="min")],
        pressures=[
            NamedSurfacePressure(
                (top_face["face_id"], xmax_face["face_id"]),
                1.25,
            )
        ],
    )
    assert result["pressured_faces"] > 0
    deck = (tmp_path / "multi_face.inp").read_text()
    assert "*ELSET, ELSET=PRESSURE_1" in deck
    pressure_cards = [
        line for line in deck.splitlines()
        if ", P" in line and line.endswith(", 1.25")
    ]
    assert len(pressure_cards) == result["pressured_faces"]


def test_named_surface_pressure_rejects_duplicate_face_ids(tmp_path, steel):
    mesh_path, manifest = _named_pressure_cube(tmp_path, "duplicate_face_pressure_cube")
    xmax_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][0])
    with pytest.raises(ValueError, match="unique"):
        export_calculix_inp(
            mesh_path,
            tmp_path / "duplicate_face.inp",
            steel,
            supports=[FixedSupport(axis="z", position="min")],
            pressures=[
                NamedSurfacePressure(
                    (xmax_face["face_id"], xmax_face["face_id"]),
                    1.0,
                )
            ],
        )


def test_named_surface_pressure_rejects_overlapping_pressure_assignments(tmp_path, steel):
    mesh_path, manifest = _named_pressure_cube(tmp_path, "overlap_face_pressure_cube")
    xmax_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][0])
    with pytest.raises(ValueError, match="duplicates .* already assigned"):
        export_calculix_inp(
            mesh_path,
            tmp_path / "overlap_face.inp",
            steel,
            supports=[FixedSupport(axis="z", position="min")],
            pressures=[
                NamedSurfacePressure((xmax_face["face_id"],), 1.0),
                NamedSurfacePressure((xmax_face["face_id"],), 2.0),
            ],
        )


def test_intersecting_support_faces_use_one_unique_reaction_set(tmp_path, steel):
    mesh_path, _ = _named_pressure_cube(tmp_path, "intersecting_supports")
    output_path = tmp_path / "intersecting_supports.inp"
    result = export_calculix_inp(
        mesh_path,
        output_path,
        steel,
        supports=[
            FixedSupport(axis="x", position="min"),
            FixedSupport(axis="z", position="min"),
        ],
        pressures=[SurfacePressure(axis="y", position="max", pressure_mpa=1.0)],
    )
    deck = output_path.read_text()
    assert result["support_nodes"] > 0
    assert deck.count("*NSET, NSET=SUPPORT_ALL") == 1
    assert "SUPPORT_1" not in deck
    assert "SUPPORT_2" not in deck
    assert deck.count("*NODE PRINT, NSET=SUPPORT_ALL, TOTALS=ONLY") == 1
    assert "SUPPORT_ALL, 1, 3, 0." in deck


def test_named_cad_face_support_exports_fixed_node_set(tmp_path, steel):
    mesh_path, manifest = _named_pressure_cube(tmp_path, "named_face_support")
    top_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][2])
    bottom_face = min(manifest["faces"], key=lambda face: face["centre_of_mass"][2])
    output_path = tmp_path / "named_support.inp"

    result = export_calculix_inp(
        mesh_path,
        output_path,
        steel,
        supports=[NamedFixedSupport((top_face["face_id"],))],
        pressures=[NamedSurfacePressure((bottom_face["face_id"],), 0.5)],
    )

    deck = output_path.read_text()
    assert result["support_nodes"] > 0
    assert "*NSET, NSET=SUPPORT_1" in deck
    assert "SUPPORT_1, 1, 3, 0." in deck
    assert "*DLOAD" in deck
    lines = deck.splitlines()
    for keyword in ("*NSET, NSET=SUPPORT_1", "*ELSET, ELSET=PRESSURE_1"):
        start = lines.index(keyword) + 1
        end = next(i for i in range(start, len(lines)) if lines[i].startswith("*"))
        assert all(len(line) <= 80 for line in lines[start:end])


def test_named_cad_face_support_rejects_unknown_face_id(tmp_path, steel):
    mesh_path, _ = _named_pressure_cube(tmp_path, "unknown_named_support")
    with pytest.raises(ValueError, match="Unknown or stale CAD face ID"):
        export_calculix_inp(
            mesh_path,
            tmp_path / "unknown_support.inp",
            steel,
            supports=[NamedFixedSupport(("not-a-real-face",))],
            pressures=[SurfacePressure(axis="z", position="max", pressure_mpa=1.0)],
        )


def test_named_cad_face_support_rejects_pressure_on_fully_fixed_face(tmp_path, steel):
    mesh_path, manifest = _named_pressure_cube(tmp_path, "overlap_named_support")
    top_face = max(manifest["faces"], key=lambda face: face["centre_of_mass"][2])
    with pytest.raises(ValueError, match="fully constrained by"):
        export_calculix_inp(
            mesh_path,
            tmp_path / "overlap_named_support.inp",
            steel,
            supports=[NamedFixedSupport((top_face["face_id"],))],
            pressures=[NamedSurfacePressure((top_face["face_id"],), 1.0)],
        )


def test_named_cad_face_support_rejects_empty_and_duplicate_ids(tmp_path, steel):
    mesh_path, manifest = _named_pressure_cube(tmp_path, "invalid_named_support")
    face_id = manifest["faces"][0]["face_id"]
    for face_ids, message in [((), "non-empty"), ((face_id, face_id), "unique")]:
        with pytest.raises(ValueError, match=message):
            export_calculix_inp(
                mesh_path,
                tmp_path / "invalid_named_support.inp",
                steel,
                supports=[NamedFixedSupport(face_ids)],
                pressures=[SurfacePressure(axis="z", position="max", pressure_mpa=1.0)],
            )
