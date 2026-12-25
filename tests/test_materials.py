from pathlib import Path
import pytest
from cadshiv.config import Material, load_materials

def test_load_material_library():
    data = load_materials(Path(__file__).parents[1] / "config" / "materials.json")
    assert "Aluminium 6061-T6 (nominal reference)" in data

def test_invalid_poisson_ratio():
    with pytest.raises(ValueError): Material("bad", 1000, 0.5, 1000, 100).validate()
