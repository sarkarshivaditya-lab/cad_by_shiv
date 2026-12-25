import numpy as np
import pytest

from cadshiv.results import (
    max_displacement,
    parse_frd,
    reconcile_support_reaction,
)


def frd_record(node_id, values):
    return f" -1{node_id:10d}" + "".join(f"{value:12.5E}" for value in values)


def test_parse_frd_fixed_width_negative_values(tmp_path):
    path = tmp_path / "sample.frd"
    path.write_text("\n".join([
        " -4  DISP        4    1",
        " -5  D1          1    2    1    0",
        " -5  D2          1    2    2    0",
        " -5  D3          1    2    3    0",
        " -5  ALL         1    2    0    0    1ALL",
        frd_record(1, [0.0, 0.0, 0.0]),
        frd_record(2, [-1.15198e-4, 2.34139e-6, -1.56088e-3]),
        " -3",
        " -4  STRESS      6    1",
        " -5  SXX         1    4    1    1",
        " -5  SYY         1    4    2    2",
        " -5  SZZ         1    4    3    3",
        " -5  SXY         1    4    1    2",
        " -5  SYZ         1    4    2    3",
        " -5  SZX         1    4    3    1",
        frd_record(10, [-0.510471, -0.168029, -0.140886, -0.0609338, -0.0114422, -0.0267944]),
        " -3",
    ]))

    fields = parse_frd(path)

    assert set(fields) == {"DISP", "STRESS"}
    assert fields["DISP"].node_ids.tolist() == [1, 2]
    assert fields["DISP"].values.shape == (2, 3)
    assert np.isclose(fields["DISP"].values[1, 0], -1.15198e-4)
    assert np.isclose(fields["DISP"].values[1, 2], -1.56088e-3)
    assert fields["STRESS"].values.shape == (1, 6)
    assert np.isclose(max_displacement(fields["DISP"].values), np.linalg.norm(
        [-1.15198e-4, 2.34139e-6, -1.56088e-3]
    ))


def test_reconcile_support_reaction_includes_constrained_node_load():
    reported = np.array([0.0, 0.0, 0.099697430631])
    constrained_load = np.array([0.0, 0.0, -0.000302569369])

    result = reconcile_support_reaction(reported, constrained_load)

    assert result == pytest.approx([0.0, 0.0, 0.1])


@pytest.mark.parametrize(
    "reaction, load",
    [
        ([1.0, 2.0], [0.0, 0.0, 0.0]),
        ([1.0, 2.0, 3.0], [0.0, float("nan"), 0.0]),
    ],
)
def test_reconcile_support_reaction_rejects_invalid_vectors(reaction, load):
    with pytest.raises(ValueError):
        reconcile_support_reaction(reaction, load)
