"""Pintado de la vista previa 3D con cairo (algoritmo del pintor, proyección ortográfica)."""
import cairo
import numpy as np
from PIL import Image

from .vista3d import matrices_textura, preparar, proyectar


NIVELES = 12            # niveles de sombra (las texturas oscurecidas se calculan al usarlas)
SOMBRA_MIN = 0.35
LADO_MAX = 1024         # la vista previa usa texturas reducidas a este lado máximo


def superficie(rgba):
    """Array (alto, ancho, 4) uint8 RGBA -> (cairo.ImageSurface, datos). Conservar los datos mientras viva la superficie."""
    datos = bytearray(np.ascontiguousarray(rgba[..., [2, 1, 0, 3]]).tobytes())   # ARGB32 little-endian = BGRA
    alto, ancho = rgba.shape[:2]
    return cairo.ImageSurface.create_for_data(datos, cairo.FORMAT_ARGB32, ancho, alto, ancho * 4), datos


def _reducir(img):
    img = img.convert('RGB')
    if max(img.size) > LADO_MAX:
        k = LADO_MAX / max(img.size)
        img = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
    return img


class Escena:
    """Modelo listo para pintar: malla, texturas como superficies de cairo y opciones."""

    def __init__(self, modelo):
        self.malla = preparar(modelo)
        reducidas = {m: _reducir(img) for m, img in self.malla.texturas.items()}
        self.tam_tex = {m: img.size for m, img in reducidas.items()}
        self._base = {m: np.asarray(img.convert('RGBA')) for m, img in reducidas.items()}
        self._superf = {}
        self.doble_cara = False

    def _textura(self, mat, nivel):
        clave = (mat, nivel)
        if clave not in self._superf:
            rgba = self._base[mat].copy()
            f = SOMBRA_MIN + (1 - SOMBRA_MIN) * nivel / (NIVELES - 1)
            rgba[..., :3] = (rgba[..., :3] * f + .5).astype(np.uint8)
            self._superf[clave] = superficie(rgba)
        return self._superf[clave][0]

    def pintar(self, cr, ancho, alto, cam):
        fondo = cairo.LinearGradient(0, 0, 0, alto)
        fondo.add_color_stop_rgb(0, .93, .94, .96)
        fondo.add_color_stop_rgb(1, .72, .74, .78)
        cr.set_source(fondo)
        cr.paint()
        m = self.malla
        proy = proyectar(m, cam, ancho, alto, self.doble_cara)
        ok, G = matrices_textura(m, proy, self.tam_tex)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_width(0.8)                            # el trazo del mismo color tapa las costuras
        for j, i in enumerate(proy.idx):
            try:
                self._triangulo(cr, m, proy, ok, G, j, int(i))
            except cairo.Error:        # defensa extra; los errores que dejan el contexto en error se evitan antes
                cr.new_path()
        return len(proy.idx)

    def _triangulo(self, cr, m, proy, ok, G, j, i):
        (x0, y0), (x1, y1), (x2, y2) = proy.P[j]
        cr.new_path()
        cr.move_to(x0, y0)
        cr.line_to(x1, y1)
        cr.line_to(x2, y2)
        cr.close_path()
        s = float(proy.sombra[j])
        mat = None
        if ok[j]:
            g = G[j]
            mat = cairo.Matrix(g[0, 0], g[0, 1], g[1, 0], g[1, 1], g[2, 0], g[2, 1])
            try:
                cairo.Matrix(*mat).invert()               # invert() actúa en el lugar: probar sobre una copia.
            except (cairo.Error, ValueError):             # Si no es invertible, set_source deja el contexto
                mat = None                                # en error para siempre y se pierde el resto del cuadro
        if mat is not None:
            nivel = int(round((s - SOMBRA_MIN) / (1 - SOMBRA_MIN) * (NIVELES - 1)))
            pat = cairo.SurfacePattern(self._textura(int(m.mat[i]), min(max(nivel, 0), NIVELES - 1)))
            pat.set_extend(cairo.EXTEND_PAD)
            pat.set_filter(cairo.FILTER_GOOD)
            pat.set_matrix(mat)
            cr.set_source(pat)
            cr.fill_preserve()
            cr.stroke()
        else:
            cr.set_source_rgb(*(np.clip(m.color[i], 0, 1) * s))
            cr.fill_preserve()
            cr.stroke()
