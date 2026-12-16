"""Vista previa de una hoja."""
from gi.repository import Gtk

from ..hojas import huella_colocada


class VistaHojas(Gtk.DrawingArea):
    def __init__(self):
        super().__init__(hexpand=True, vexpand=True)
        self.hoja, self.medida, self.colores = None, (190, 220), {}
        self.set_draw_func(self._dibujar)

    def mostrar(self, hoja, medida, colores):
        self.hoja, self.medida, self.colores = hoja, medida, colores
        self.queue_draw()

    def _dibujar(self, _area, cr, ancho, alto):
        if not self.hoja:
            return
        W, H = self.medida
        k = min((ancho - 20) / W, (alto - 20) / H)
        cr.translate((ancho - W * k) / 2, (alto + H * k) / 2)
        cr.scale(k, -k)                              # mm, con Y hacia arriba
        cr.rectangle(0, 0, W, H)
        cr.set_source_rgb(1, 1, 1)
        cr.fill()
        for pz in self.hoja.piezas:
            h = huella_colocada(pz)
            for g in getattr(h, 'geoms', [h]):
                for x, y in g.exterior.coords:
                    cr.line_to(x, y)
                cr.close_path()
            cr.set_source_rgb(*self.colores[pz.cara])
            cr.fill_preserve()
            cr.set_source_rgb(0, 0, 0)
            cr.set_line_width(0.3)
            cr.stroke()
            c = h.representative_point()
            cr.save()
            cr.translate(c.x, c.y)
            cr.scale(1, -1)
            cr.set_font_size(4)
            cr.move_to(-4, 1.5)
            cr.show_text(pz.id)
            cr.restore()
