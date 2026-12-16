import itertools

import pytest

from pdovoro.fractura import fracturar
from pdovoro.geom import tm_of
from pdovoro.parametros import Parametros
from pdovoro.tipos import Regiones


@pytest.fixture
def R(placa):
    cara, reg = placa
    return Regiones(1.0, None, [cara], {0: reg}, None)


def test_placa_por_defecto(R):
    fr = fracturar(R, Parametros())
    assert [f.id for f in fr] == ['0.1', '0.2', '0.3', '0.4', '0.5']
    assert sum(f.man.volume() for f in fr) == pytest.approx(7146.2, abs=0.1)
    assert all(tm_of(f.man).is_watertight for f in fr)
    assert all((a.man ^ b.man).volume() < 1e-4 for a, b in itertools.combinations(fr, 2))


@pytest.mark.parametrize('cambio', [{'fracturar': 'ninguna'}, {'radio_semilla': 100}])
def test_un_solo_fragmento(R, cambio):
    fr = fracturar(R, Parametros(**cambio))
    assert len(fr) == 1 and fr[0].man.volume() == pytest.approx(7200)


def test_reproducible(R):
    a, b = ([f.man.volume() for f in fracturar(R, Parametros())] for _ in range(2))
    assert a == b
