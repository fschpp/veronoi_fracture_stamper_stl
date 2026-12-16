import dataclasses

import numpy as np
import pytest

from pdovoro.calibracion import cubo_modelo, modelo_prueba_F
from pdovoro.vista3d import Camara, matrices_textura, preparar, proyectar

FRENTE = Camara(az=-90, el=0)          # cámara en -Y mirando hacia +Y: se ve la cara frontal del cubo


def test_ejes_ortonormales():
    for az, el in ((0, 0), (-55, 25), (200, -60), (10, 89)):
        r, arriba, d = Camara(az=az, el=el).ejes()
        assert np.allclose([r @ r, arriba @ arriba, d @ d], 1)
        assert abs(r @ arriba) < 1e-12 and abs(r @ d) < 1e-12 and abs(arriba @ d) < 1e-12
        assert np.cross(r, arriba) @ d > 0                      # terna derecha: x cruz y apunta a la cámara


def test_culling_del_cubo():
    m = preparar(cubo_modelo())
    assert len(proyectar(m, FRENTE, 400, 300).idx) == 2          # una cara de frente
    assert len(proyectar(m, Camara(az=-35, el=30), 400, 300).idx) == 6      # tres caras en diagonal
    assert len(proyectar(m, Camara(az=-35, el=30), 400, 300, doble_cara=True).idx) == 12


def test_orientacion_global_invertida():
    mod = cubo_modelo()
    mal = dataclasses.replace(mod, F=mod.F[:, [0, 2, 1]])
    m = preparar(mal)
    assert m.invertida and not preparar(mod).invertida
    assert len(proyectar(m, FRENTE, 400, 300).idx) == 2


def test_orden_de_atras_hacia_adelante():
    m = preparar(cubo_modelo())
    cam = Camara(az=-35, el=30)
    p = proyectar(m, cam, 400, 300, doble_cara=True)
    prof = ((m.V - m.centro) @ cam.ejes()[2])[m.F[p.idx]].mean(1)
    assert np.all(np.diff(prof) >= -1e-12)


def test_cabe_en_la_ventana():
    m = preparar(cubo_modelo())
    for cam in (Camara(), Camara(az=80, el=-40), FRENTE):
        P = proyectar(m, cam, 400, 300, doble_cara=True).P
        assert P[..., 0].min() >= 0 and P[..., 0].max() <= 400 and P[..., 1].min() >= 0 and P[..., 1].max() <= 300


def test_textura_afin_y_sin_espejo():
    mod = modelo_prueba_F()
    m = preparar(mod)
    tam = {k: img.size for k, img in mod.texturas.items()}
    for cam in (FRENTE, Camara(az=-35, el=30), Camara(az=150, el=-20)):
        p = proyectar(m, cam, 640, 480)
        ok, G = matrices_textura(m, p, tam)
        assert ok.all()
        for j, i in enumerate(p.idx):                           # cada vértice cae en su píxel de textura
            px = np.c_[p.P[j], np.ones(3)] @ G[j]
            esperado = m.uv[i] * tam[int(m.mat[i])]
            assert np.allclose(px, esperado, atol=1e-6)
    # de frente: u crece hacia la derecha y v (desde arriba) hacia abajo => la F se lee normal
    p = proyectar(m, FRENTE, 640, 480)
    _, G = matrices_textura(m, p, tam)
    assert (G[:, 0, 0] > 0).all() and (G[:, 1, 1] > 0).all()
    assert np.allclose(G[:, 1, 0], 0, atol=1e-9) and np.allclose(G[:, 0, 1], 0, atol=1e-9)


def test_sin_textura_si_no_hay_uv_o_es_nan():
    assert not preparar(cubo_modelo()).con_tex.any()
    mod = modelo_prueba_F()
    mod.uv = mod.uv.copy()
    mod.uv[0] = np.nan
    assert preparar(mod).con_tex.sum() == len(mod.F) - 1


def _pixel(sup, x, y):
    sup.flush()
    d, w = sup.get_data(), sup.get_stride()
    b, g, r, _a = d[int(y) * w + int(x) * 4: int(y) * w + int(x) * 4 + 4]
    return r, g, b


def test_pintado_colores_planos():
    cairo = pytest.importorskip('cairo')
    from pdovoro.render3d import Escena
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 300)
    n = Escena(cubo_modelo()).pintar(cairo.Context(sup), 400, 300, FRENTE)
    assert n == 2
    r, g, b = _pixel(sup, 200, 150)                             # cara -Y: (.2, .2, .8) con sombra 1
    assert (abs(r - 51) <= 1, abs(g - 51) <= 1, abs(b - 204) <= 1) == (True, True, True)


def test_pintado_textura():
    cairo = pytest.importorskip('cairo')
    from pdovoro.render3d import Escena
    mod = modelo_prueba_F()
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 640, 480)
    Escena(mod).pintar(cairo.Context(sup), 640, 480, FRENTE)
    m = preparar(mod)
    r, _arriba, _d = FRENTE.ejes()
    k = 0.9 * 480 / m.diag

    def en(u, v):                                               # punto de la cara -Y con coordenadas de textura (u, v)
        q = np.array([u * 40, 0, (1 - v) * 40]) - m.centro
        return 320 + k * (q @ r), 240 - k * q[2]

    assert _pixel(sup, *en(0.50, 0.50)) == (0, 0, 0)                      # barra central de la F
    assert _pixel(sup, *en(0.90, 0.50)) == (245, 235, 200)               # fondo de la textura
    assert _pixel(sup, *en(0.20, 0.70)) == (245, 235, 200)               # a la izquierda del palo: la F no está espejada
    assert _pixel(sup, *en(0.34, 0.75)) == (0, 0, 0)                      # palo vertical, en la mitad izquierda


def test_uv_degenerados_no_cortan_el_cuadro():
    cairo = pytest.importorskip('cairo')
    from pdovoro.render3d import Escena
    for uv_malo in (np.full((3, 2), .3), np.array([[.2, .2], [.4, .4], [.6, .6]])):    # punto y colineales
        mod = modelo_prueba_F()
        mod.uv = mod.uv.copy()
        mod.uv[4] = uv_malo                                      # un triángulo de la cara frontal
        m = preparar(mod)
        p = proyectar(m, FRENTE, 640, 480)
        ok, _ = matrices_textura(m, p, {k: img.size for k, img in mod.texturas.items()})
        assert ok.sum() == len(p.idx) - 1                        # ese triángulo pasa a pintarse plano
        sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 640, 480)
        Escena(mod).pintar(cairo.Context(sup), 640, 480, FRENTE)  # antes: cairo.Error y el resto sin pintar
        assert _pixel(sup, 320, 240) != _pixel(sup, 5, 5)


def test_un_error_de_cairo_no_corta_el_resto(monkeypatch):
    cairo = pytest.importorskip('cairo')
    from pdovoro import render3d
    e = render3d.Escena(cubo_modelo())
    original, llamadas = e._triangulo, []

    def roto(cr, m, proy, ok, G, j, i):
        llamadas.append(j)
        if j == 0:
            raise cairo.Error('prueba')
        return original(cr, m, proy, ok, G, j, i)

    monkeypatch.setattr(e, '_triangulo', roto)
    sup = cairo.ImageSurface(cairo.FORMAT_ARGB32, 400, 300)
    e.pintar(cairo.Context(sup), 400, 300, Camara(az=-35, el=30))
    assert llamadas == list(range(6))

