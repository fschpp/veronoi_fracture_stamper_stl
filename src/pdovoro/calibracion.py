"""T13: modelos de calibración."""
import numpy as np
from PIL import Image, ImageDraw

from .tipos import Modelo

# cuadriláteros antihorarios vistos desde fuera: abajo, arriba, frente(-Y), fondo(+Y), izq(-X), der(+X)
Q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
COLORES = [(.8, .2, .2), (.2, .8, .2), (.2, .2, .8), (.9, .9, .2), (.8, .2, .8), (.2, .8, .8)]


def cubo_modelo(L=40.0):
    V = np.array([[x, y, z] for z in (0, L) for y in (0, L) for x in (0, L)], float)
    F, C = [], []
    for q, c in zip(Q, COLORES):
        F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]
        C += [c, c]
    return Modelo(V, np.array(F), np.array(C), np.arange(6).repeat(2), None, {}, 1.0, 'cubo')


def modelo_prueba_F(L=40.0):
    """Cubo con una F legible desde fuera en cada cara, para detectar el espejado."""
    img = Image.new('RGB', (256, 256), (245, 235, 200))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 255, 255), outline=(0, 0, 0), width=12)
    for caja in ((70, 45, 105, 215), (70, 45, 195, 80), (70, 115, 165, 148)):
        d.rectangle(caja, fill=(0, 0, 0))
    m = cubo_modelo(L)
    normales = np.array([(0, 0, -1), (0, 0, 1), (0, -1, 0), (0, 1, 0), (-1, 0, 0), (1, 0, 0)], float)
    uv = np.zeros((12, 3, 2))
    for i, tri in enumerate(m.F):
        n = normales[i // 2]
        arriba = np.array([0, n[2], 0]) if n[2] else np.array([0, 0, 1.0])
        derecha = np.cross(arriba, n)
        q = m.V[tri] - (L / 2 + n * L / 2)
        uv[i] = np.c_[q @ derecha / L + .5, .5 - q @ arriba / L]
    m.uv, m.texturas, m.nombre = uv, {k: img for k in range(6)}, 'prueba_F'
    return m
