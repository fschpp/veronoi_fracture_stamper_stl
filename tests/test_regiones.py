import itertools

import numpy as np
import pytest
import shapely

from pdovoro.parametros import Parametros
from pdovoro.regiones import construir_regiones, metricas_regiones
from pdovoro.tipos import Cara


def caras_cubo(m):
    caras = []
    for i in range(6):
        P = m.V[np.unique(m.F[2 * i:2 * i + 2])]
        a, b, c = m.V[m.F[2 * i]]
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n)
        u = np.cross(n, [0, 0, 1] if abs(n[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        o = P[0]
        poly = shapely.MultiPoint((P - o) @ np.c_[u, v]).convex_hull
        caras.append(Cara(i, [2 * i, 2 * i + 1], n, o, u, v, poly, poly.area, 40.0, incluida=n[2] > -0.3))
    return caras


@pytest.fixture
def R(cubo):
    return construir_regiones(cubo, caras_cubo(cubo), np.arange(6).repeat(2), Parametros(tamano_mm=40))


def test_invariantes(R):
    regs = list(R.regs.values())
    assert len(regs) == 5 and all(r.volume() > 0 for r in regs)
    for a, b in itertools.combinations(regs, 2):
        assert (a ^ b).volume() < 1e-6
    for r in regs:
        assert (r - R.modelo).volume() < 1e-6
        assert (r ^ R.nucleo).volume() < 1e-6


def test_metricas(R):
    for m in metricas_regiones(R):
        assert 0 <= m['perdida'] < 0.05
        assert m['voladizo'] <= 46
