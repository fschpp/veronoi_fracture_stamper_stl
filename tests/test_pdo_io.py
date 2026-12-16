import os

import numpy as np
import pytest

from pdovoro.pdo_io import ErrorPDO, Face, Material, Obj, Pdo, _a_modelo, cargar_modelo, leer_pdo

RUTA = 'tests/fixtures/P2705.pdo'
con_p2705 = pytest.mark.skipif(not os.path.exists(RUTA), reason='falta P2705.pdo')


@con_p2705
def test_p2705():
    pdo = leer_pdo(RUTA)
    assert pdo.version == 6 and len(pdo.objects) == 1 and len(pdo.materials) == 138
    m = cargar_modelo(RUTA)
    assert len(m.V) == 998 and len(m.F) == 1948 and not m.texturas and m.uv is None
    np.testing.assert_allclose(np.ptp(m.V, axis=0), [243.0, 500.0, 234.5], atol=0.1)
    assert len(np.unique((m.color * 255).round(), axis=0)) == 9


def test_basura(tmp_path):
    (tmp_path / 'a.pdo').write_bytes(b'esto no es un pdo' * 10)
    with pytest.raises(ErrorPDO):
        leer_pdo(tmp_path / 'a.pdo')


@con_p2705
@pytest.mark.parametrize('romper', [lambda d: d[:len(d) // 2], lambda d: d[:-4] + b'\0\0\0\0'])
def test_archivo_danado(tmp_path, romper):
    (tmp_path / 'a.pdo').write_bytes(romper(open(RUTA, 'rb').read()))
    with pytest.raises(ErrorPDO):
        leer_pdo(tmp_path / 'a.pdo')


def pdo_de_prueba(n, material):
    verts = [(i, (0, 0), uv, False) for i, uv in zip(range(n), [(0, 0), (1, 0), (1, 1), (0, 1)])]
    obj = Obj('o', True, [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 1)][:4], [Face(0, 0, (0, 0, 1), verts)], [])
    return Pdo(version=6, objects=[obj], materials=[material])


def test_textura():
    m = _a_modelo(pdo_de_prueba(3, Material('t', (1, 1, 1, 1), (4, 4), bytes(48))))
    assert m.uv.shape == (1, 3, 2) and m.texturas[0].size == (4, 4)


def test_abanico():
    assert len(_a_modelo(pdo_de_prueba(4, Material('c', (1, 1, 0, 0)))).F) == 2
