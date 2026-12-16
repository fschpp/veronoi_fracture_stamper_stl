import numpy as np
import pytest
from PIL import Image

from conftest import cubo_modelo
from pdovoro.parametros import Parametros
from pdovoro.pipeline import analizar_modelo, generar
from pdovoro.tipos import Modelo
from pdovoro.unir import unir_partes


def dos_cubos(desplazado, escala=1.0):
    a = cubo_modelo(40)
    V = np.vstack([a.V, a.V * escala + desplazado])
    color = np.vstack([np.tile([1.0, 0, 0], (12, 1)), np.tile([0, 0, 1.0], (12, 1))])
    return Modelo(V, np.vstack([a.F, a.F + 8]), color, np.r_[np.zeros(12, int), np.ones(12, int)])


def volumen(m):
    return np.einsum('ij,ij->i', m.V[m.F[:, 0]], np.cross(m.V[m.F[:, 1]], m.V[m.F[:, 2]])).sum() / 6


@pytest.mark.parametrize('desplazado,vol', [((20, 20, 20), 120000), ((40, 0, 0), 128000)])
def test_une_y_conserva_colores(desplazado, vol):
    m, aviso = unir_partes(dos_cubos(desplazado))
    assert volumen(m) == pytest.approx(vol) and 'de 2 a 1' in aviso
    centro = m.V[m.F].mean(1)
    rojo = m.color[:, 0] == 1
    assert rojo.any() and (~rojo).any()
    assert (centro[rojo] <= 40 + 1e-6).all()                  # lo rojo sigue sobre el primer cubo


def test_partes_separadas_no_se_tocan():
    original = dos_cubos((100, 0, 0))
    m, aviso = unir_partes(original)
    assert m is original and aviso is None


def test_conserva_uv():
    original = dos_cubos((20, 20, 20))
    plano = lambda P: P[..., :2] / 100                         # uv = función afín de la posición
    original.uv, original.texturas = plano(original.V[original.F]), {0: Image.new('RGB', (4, 4))}
    lados = np.abs(np.ptp(original.V[original.F], axis=1))[:, 2] < 1e-9
    original.mat = np.zeros(24, int)
    m, _ = unir_partes(original)
    horizontales = np.ptp(m.V[m.F][:, :, 2], axis=1) < 1e-9
    assert lados.any() and horizontales.any()
    np.testing.assert_allclose(m.uv[horizontales], plano(m.V[m.F])[horizontales], atol=1e-9)


def test_pipeline_sin_piezas_ocultas(tmp_path):
    p = Parametros(tamano_mm=60)
    a = analizar_modelo(dos_cubos((10, 10, 19), 0.5), p)
    assert any('se unieron' in x for x in a.avisos)
    r = generar(a, p, tmp_path)
    assert r.informe['perdida_cara_max_pct'] < 5 and r.informe['sin_dibujo_max_pct'] == 0
    assert not any('sin superficie' in x for x in r.informe['avisos'])
