import itertools

import manifold3d as m3
import numpy as np
import pytest

from pdovoro.errores import ErrorHoja
from pdovoro.geom import tm_of
from pdovoro.hojas import acomodar, huella_colocada, orientar_fragmentos
from pdovoro.parametros import Parametros
from pdovoro.tipos import Cara, Fragmento, Regiones


def prisma(dim, n):
    man = m3.Manifold.cube(dim)
    tm = tm_of(man)
    n = np.array(n, float)
    tri = [int(i) for i in np.flatnonzero(tm.face_normals @ n > 0.99)]
    cara = Cara(0, tri, n, None, None, None, None, 0, 0)
    return Regiones(1.0, tm.vertices, [cara], {}, None), tm.faces, [Fragmento('0.1', 0, man)]


@pytest.mark.parametrize('n,area', [((0, 0, 1), 200), ((1, 0, 0), 30)])
def test_orientar(n, area):
    pz = orientar_fragmentos(*prisma((20, 10, 3), n), Parametros())[0]
    z = pz.tm.vertices[:, 2]
    abajo = np.abs(pz.tm.triangles[:, :, 2]).max(1) < 1e-6
    assert z.min() == 0 and pz.tm.area_faces[abajo].sum() == pytest.approx(area)
    assert np.linalg.det(pz.R) == pytest.approx(1)
    ext = np.ptp(pz.tm.vertices, axis=0)
    assert ext[0] >= ext[1]


def test_acomodo():
    p = Parametros()
    piezas = [orientar_fragmentos(*prisma((20, 10, 3), (0, 0, 1)), p)[0] for _ in range(30)]
    for hoja in acomodar(piezas, p):
        fps = [huella_colocada(x) for x in hoja.piezas]
        assert all(a.intersection(b).area < 1e-6 for a, b in itertools.combinations(fps, 2))
        for x0, y0, x1, y1 in (f.bounds for f in fps):
            assert x0 >= 0 and y0 >= 0 and x1 <= 190 and y1 <= 220


def test_no_entra():
    p = Parametros()
    with pytest.raises(ErrorHoja):
        acomodar(orientar_fragmentos(*prisma((250, 10, 3), (0, 0, 1)), p), p)
