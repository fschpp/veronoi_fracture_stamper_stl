import dataclasses

import numpy as np
import pytest

from pdovoro.caras import detectar_caras
from pdovoro.malla import reparar
from pdovoro.parametros import Parametros

INCLUIDAS = [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15, 18, 19, 36]


def test_cubo(cubo):
    caras, lab = detectar_caras(cubo, Parametros())
    assert len(caras) == 6 and sum(c.incluida for c in caras) == 5 and all(c.convexa for c in caras)
    assert all(c.ancho == pytest.approx(40, abs=0.05) for c in caras)
    assert len(lab) == 12 and (lab >= 0).all()


def test_cara_partida(cubo):
    V = np.vstack([cubo.V, [20, 20, 40]])
    q = [4, 5, 7, 6]
    F = [f for k, f in enumerate(cubo.F.tolist()) if k not in (2, 3)] + [[q[k], q[(k + 1) % 4], 8] for k in range(4)]
    m = dataclasses.replace(cubo, V=V, F=np.array(F))
    assert len(detectar_caras(m, Parametros())[0]) == 6


@pytest.mark.parametrize('tam', [100, 500, 1000])
def test_p2705(p2705, tam):
    m, _ = reparar(p2705)
    caras, lab = detectar_caras(dataclasses.replace(m, V=m.V * tam / 500), Parametros())
    assert len(caras) == 37
    assert [c.id for c in caras if c.incluida] == INCLUIDAS
    assert [c.id for c in caras if c.incluida and not c.convexa] == [11, 13]
    incluidas = [c for c in caras if c.incluida]     # la cara 0 (base) es la mayor de todas
    assert sorted(c.id for c in sorted(incluidas, key=lambda c: -c.area)[:2]) == [11, 13]
