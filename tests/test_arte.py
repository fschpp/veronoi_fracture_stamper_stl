import io
import shutil
import subprocess
import time

import numpy as np
import pytest
import shapely
from PIL import Image
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from pdovoro.arte import dibujar_arte, raster_cara


def cuadrado(L):
    """Dos triángulos que forman un cuadrado de lado L."""
    return np.array([[[0, 0], [L, 0], [L, L]], [[0, 0], [L, L], [0, L]]], float)


def degrade(n):
    g = np.tile(np.linspace(0, 255, n).astype(np.uint8), (n, 1))
    return Image.fromarray(np.dstack([g, g, g]))


@pytest.mark.skipif(not shutil.which('pdftoppm'), reason='falta poppler-utils')
def test_colores_sangrado_y_recorte(tmp_path):
    pdf = str(tmp_path / 'a.pdf')
    c = canvas.Canvas(pdf, pagesize=(40 * mm, 40 * mm))
    clip = shapely.box(0, 0, 20, 20).buffer(1.0)
    dibujar_arte(c, 10 * mm, 10 * mm, clip, cuadrado(20), [(1, 0, 0), (0, 0, 1)], [0, 1], None, {})
    c.save()
    subprocess.run(['pdftoppm', '-r', '100', '-png', '-singlefile', pdf, str(tmp_path / 'a')], check=True)
    img = Image.open(tmp_path / 'a.png').convert('RGB')

    def px(x, y):   # mm en coordenadas de la hoja
        return np.array(img.getpixel((int((x + 10) * 100 / 25.4), int((30 - y) * 100 / 25.4))))

    rojo, azul, blanco = (255, 0, 0), (0, 0, 255), (255, 255, 255)
    for punto, color in [((14, 6), rojo), ((6, 14), azul), ((20.6, 6), rojo), ((21.6, 6), blanco)]:
        assert np.abs(px(*punto) - color).max() < 40, punto


def test_textura():
    tris = list(cuadrado(30))
    uvs = [t / 30 for t in tris]
    img, x0, y1 = raster_cara(tris, uvs, degrade(64), 300 / 25.4)
    assert img.size[0] == img.size[1] == int(np.ceil((30 + 2 * 1.5) * 300 / 25.4))
    a = np.asarray(img).astype(int)
    centro = a[a.shape[0] // 2, a.shape[1] // 2]
    assert abs(centro[0] - 127) <= 3
    fila = a.shape[0] // 2
    assert a[fila, 0, 0] <= 3 and a[fila, -1, 0] >= 252


def test_rendimiento():
    tris = [t * [5, 4 / 3] for t in cuadrado(30)]
    uvs = [t / 30 for t in cuadrado(30)]
    t0 = time.time()
    raster_cara(tris, uvs, degrade(512), 300 / 25.4)
    assert time.time() - t0 < 1.0
