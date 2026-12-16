"""Pruebas propias de T08 (película), T09 (3MF) y T10 (mapa)."""
import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from conftest import cubo_modelo
from pdovoro.calibracion import modelo_prueba_F
from pdovoro.parametros import Parametros
from pdovoro.pipeline import analizar_modelo, generar
from pdovoro.tmf import guardar_3mf, limpiar, verificar_3mf

poppler = pytest.mark.skipif(not (shutil.which('pdftoppm') and shutil.which('pdftotext')),
                             reason='falta poppler-utils')


@pytest.fixture(scope='module')
def salida(tmp_path_factory):
    d = tmp_path_factory.mktemp('F')
    p = Parametros(tamano_mm=40)
    return d, generar(analizar_modelo(modelo_prueba_F(40), p), p, d)


def texto(pdf):
    return subprocess.run(['pdftotext', '-layout', str(pdf), '-'], check=True, capture_output=True, text=True).stdout


@poppler
def test_pelicula_hojas_cruces_y_rotulos(salida):
    d, r = salida
    t = texto(d / 'pelicula.pdf')
    assert t.count('imprimir al 100 %') == len(r.hojas)
    for pz in (x for h in r.hojas for x in h.piezas):
        assert pz.id in t
    subprocess.run(['pdftoppm', '-r', '100', '-png', '-singlefile', str(d / 'pelicula.pdf'), str(d / 'pag')], check=True)
    img = np.asarray(Image.open(d / 'pag.png').convert('L'))
    px = 100 / 25.4
    for x in (10, 200):                  # cruces de la hoja de 190 x 220 centrada en A4
        for y in (38.5, 258.5):
            zona = img[int((y - 1) * px):int((y + 1) * px), int((x - 3) * px):int((x - 1) * px)]
            assert zona.min() < 220, (x, y)


def test_3mf_piezas_apoyadas(salida):
    d, r = salida
    for h in r.hojas:
        v = verificar_3mf(d / f'hoja{h.numero}.3mf')
        assert v['objetos'] == len(h.piezas) and not v['malas']


def test_3mf_recorta_z_y_detecta_abiertas(tmp_path, cubo):
    V, F, tol = limpiar(cubo.V - [0, 0, 1e-7], cubo.F)
    assert tol is not None and V[:, 2].min() == 0
    guardar_3mf(tmp_path / 'a.3mf', [('abierto', cubo.V, cubo.F[1:])])
    assert verificar_3mf(tmp_path / 'a.3mf')['malas'] == ['abierto']


@poppler
def test_mapa_lista_caras_y_fragmentos(salida):
    d, r = salida
    t = texto(d / 'mapa_armado.pdf')
    assert 'fragmentos (hoja)' in t
    for h in r.hojas:
        for pz in h.piezas:
            assert f'{pz.id} (h{h.numero})' in t


def test_pieza_sin_superficie_en_la_cama(tmp_path):
    """Dos cubos solapados: el tapado no debe romper la película."""
    a = cubo_modelo(40)
    V = np.vstack([a.V, a.V * [0.5, 0.5, 0.5] + [10, 10, 19]])
    m = a.__class__(V, np.vstack([a.F, a.F + len(a.V)]), np.vstack([a.color, a.color]), np.r_[a.mat, a.mat])
    p = Parametros(tamano_mm=40)
    r = generar(analizar_modelo(m, p), p, tmp_path)
    assert (tmp_path / 'pelicula.pdf').exists()
