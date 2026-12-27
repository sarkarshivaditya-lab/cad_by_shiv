from pathlib import Path

import pytest

from cadshiv.config import Material, load_materials


def test_load_material_library():
    data = load_materials(Path(__file__).parents[1] / "config" / "materials.json")
    assert "Aluminium 6061-T6 (nominal reference)" in data

def test_invalid_poisson_ratio():
    with pytest.raises(ValueError): Material("bad", 1000, 0.5, 1000, 100).validate()


@pytest.mark.parametrize("field", [
    "youngs_modulus_mpa",
    "poisson_ratio",
    "density_kg_m3",
    "yield_strength_mpa",
])
@pytest.mark.parametrize("bad_value", [float("nan"), float("inf")])
def test_material_rejects_non_finite_properties(field, bad_value):
    values = {
        "name": "bad",
        "youngs_modulus_mpa": 1000,
        "poisson_ratio": 0.3,
        "density_kg_m3": 1000,
        "yield_strength_mpa": 100,
    }
    values[field] = bad_value
    with pytest.raises(ValueError, match="finite"):
        Material(**values).validate()
