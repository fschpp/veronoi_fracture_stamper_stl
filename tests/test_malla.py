import dataclasses

import numpy as np
import pytest

from pdovoro.malla import reparar
from pdovoro.tipos import Modelo


def volumen(m):
    return np.einsum('ij,ij->i', m.V[m.F[:, 0]], np.cross(m.V[m.F[:, 1]], m.V[m.F[:, 2]])).sum() / 6


def recortar(m, idx, **kw):
    return dataclasses.replace(m, F=m.F[idx], color=m.color[idx], mat=m.mat[idx], **kw)


def test_cubo(cubo):
    m, inf = reparar(cubo)
    assert inf['cerrada'] and inf['tapas'] == [] and volumen(m) == pytest.approx(64000)


def test_sin_tapa(cubo):
    m, inf = reparar(recortar(cubo, [i for i in range(12) if i not in (2, 3)]))
    assert inf['tapas'] == [('plano', 4, 2)] and inf['cerrada'] and volumen(m) == pytest.approx(64000)


def test_invertido(cubo):
    m, inf = reparar(dataclasses.replace(cubo, F=cubo.F[:, [0, 2, 1]]))
    assert inf['invertida'] and volumen(m) == pytest.approx(64000)


def test_abanico():
    V = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], float) * 10
    F = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    F = np.array([f for k, f in enumerate(F) if k not in (0, 4)])
    m, inf = reparar(Modelo(V, F, np.ones((6, 3)), np.zeros(6, np.int64)))
    assert inf['tapas'][0][0] == 'abanico' and inf['cerrada']
    assert any('tapa_aproximada' in a for a in inf['avisos'])


def test_p2705(p2705):
    m, inf = reparar(p2705)
    assert inf['cerrada'] and volumen(m) > 0
    assert inf['t_uniones'] == 12 and inf['tapas'] == [('banda', 18, 16)] * 2 and len(m.F) == 1992
