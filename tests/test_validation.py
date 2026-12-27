import pytest

from cadshiv.validation import (
    cantilever_max_bending_stress,
    cantilever_tip_deflection,
    relative_error,
    yield_factor_of_safety,
)


def test_cantilever_tip_deflection():
    assert cantilever_tip_deflection(100, 100, 200000, 10000) == pytest.approx(1 / 60)

def test_cantilever_bending_stress():
    assert cantilever_max_bending_stress(100, 100, 5, 10000) == pytest.approx(5.0)

def test_factor_of_safety():
    assert yield_factor_of_safety(250, 125) == pytest.approx(2.0)

def test_relative_error():
    assert relative_error(10.5, 10.0) == pytest.approx(0.05)

@pytest.mark.parametrize("args", [(0, 10, 1, 1), (1, -1, 1, 1), (1, 1, 0, 1)])
def test_invalid_deflection_inputs(args):
    with pytest.raises(ValueError): cantilever_tip_deflection(*args)
