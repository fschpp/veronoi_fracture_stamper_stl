import numpy as np
import trimesh

import pdovoro
from pdovoro import geom
from pdovoro.parametros import Parametros


def test_parametros():
    assert Parametros().a_dict()['tamano_mm'] == 150.0


def test_cubo(cubo):
    tm = trimesh.Trimesh(cubo.V, cubo.F, process=False)
    assert tm.is_watertight and abs(tm.volume - 64000) < 1e-6
    fuera = np.einsum('ij,ij->i', tm.face_normals, tm.triangles_center - 20)
    assert (fuera > 0).all()


def test_extrude():
    import shapely
    I = np.eye(3)
    s = geom.extrude(shapely.box(0, 0, 10, 5), np.array([0., 0, 7]), I[0], I[1], I[2], 0, 2)
    z = geom.tm_of(s).vertices[:, 2]
    assert abs(s.volume() - 100) < 1e-6 and (z.min(), z.max()) == (7, 9)


def test_p2705(p2705):
    assert len(p2705.V) == 998 and len(p2705.F) == 1948
    np.testing.assert_allclose(np.ptp(p2705.V, axis=0), [243.0, 500.0, 234.5], atol=0.1)


def test_placa(placa):
    assert abs(placa[1].volume() - 7200) < 1e-6
