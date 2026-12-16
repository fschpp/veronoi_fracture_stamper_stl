"""Cadena T01 a T07 sobre el sedán, con las cifras del plan."""
import itertools
import os

import pytest

from pdovoro.caras import detectar_caras
from pdovoro.fractura import fracturar
from pdovoro.hojas import acomodar, huella_colocada, orientar_fragmentos
from pdovoro.malla import reparar
from pdovoro.parametros import Parametros
from pdovoro.pdo_io import cargar_modelo
from pdovoro.regiones import construir_regiones, metricas_regiones

RUTA = 'tests/fixtures/P2705.pdo'
pytestmark = pytest.mark.skipif(not os.path.exists(RUTA), reason='falta P2705.pdo')


@pytest.fixture(scope='module')
def cadena():
    p = Parametros()
    m, _ = reparar(cargar_modelo(RUTA))
    caras, lab = detectar_caras(m, p)
    R = construir_regiones(m, caras, lab, p)
    return p, m, R, fracturar(R, p)


def test_regiones(cadena):
    _, _, R, _ = cadena
    placas = sum(r.volume() for r in R.regs.values())
    assert len(R.regs) == 17 and len(R.nucleo.decompose()) == 1
    assert R.modelo.volume() / 1000 == pytest.approx(450.7, abs=0.1)
    assert placas / 1000 == pytest.approx(77.5, abs=0.1)
    assert R.nucleo.volume() / 1000 == pytest.approx(369.6, abs=0.1)
    assert (R.modelo.volume() - placas - R.nucleo.volume()) / 1000 == pytest.approx(3.54, abs=0.05)
    assert sum((a ^ b).volume() for a, b in itertools.combinations(R.regs.values(), 2)) < 1e-3
    assert sum((a ^ R.nucleo).volume() for a in R.regs.values()) < 1e-3
    met = metricas_regiones(R)
    assert max(x['perdida'] for x in met) < 0.022
    assert max(x['voladizo'] for x in met) == pytest.approx(34, abs=1)


def test_fractura(cadena):
    _, _, _, fr = cadena
    assert len(fr) == 63 and sum(f.cara == 36 for f in fr) == 1
    assert sum(f.man.volume() for f in fr) == pytest.approx(76324, abs=20)


def test_hojas(cadena):
    p, m, R, fr = cadena
    hojas = acomodar(orientar_fragmentos(R, m.F, fr, p), p)
    # El plan dice [41, 22]: se midió sin normalizar la malla. Con la normalización a 500
    # (la que pide el plan) los volúmenes coinciden, pero el acomodo cambia a [43, 20].
    assert [len(h.piezas) for h in hojas] == [43, 20]
    for pz in (x for h in hojas for x in h.piezas):
        x0, y0, x1, y1 = huella_colocada(pz).bounds
        assert x0 >= 0 and y0 >= 0 and x1 <= 190 and y1 <= 220
