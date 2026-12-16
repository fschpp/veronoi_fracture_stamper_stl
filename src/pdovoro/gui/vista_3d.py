"""Vista previa 3D texturizada del modelo (arrastrar: girar; botón derecho o central: mover; rueda: zoom)."""
from gi.repository import Gtk

from ..render3d import Escena
from ..vista3d import Camara


class Vista3D(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=1)
        self.escena, self.cam, self._cam0 = None, Camara(), None
        self.area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.area.set_draw_func(self._dibujar)
        self.append(self.area)

        giro = Gtk.GestureDrag(button=1)
        giro.connect('drag-begin', lambda *_: self._guardar())
        giro.connect('drag-update', self._girar)
        self.area.add_controller(giro)
        for boton in (2, 3):
            mover = Gtk.GestureDrag(button=boton)
            mover.connect('drag-begin', lambda *_: self._guardar())
            mover.connect('drag-update', self._mover)
            self.area.add_controller(mover)
        rueda = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.VERTICAL)
        rueda.connect('scroll', self._zoom)
        self.area.add_controller(rueda)
        doble = Gtk.GestureClick(button=1)
        doble.connect('pressed', lambda _g, n, *_: n == 2 and self.restablecer())
        self.area.add_controller(doble)

        barra = Gtk.Box(spacing=8, margin_start=8, margin_end=8, margin_top=4, margin_bottom=4)
        self.etiqueta = Gtk.Label(label='Abrí un .pdo para ver el modelo', xalign=0, hexpand=True)
        barra.append(self.etiqueta)
        self.doble = Gtk.CheckButton(label='Ver ambas caras')
        self.doble.connect('toggled', self._doble)
        barra.append(self.doble)
        b = Gtk.Button(label='Restablecer vista')
        b.connect('clicked', lambda *_: self.restablecer())
        barra.append(b)
        self.append(barra)

    def mostrar(self, modelo):
        """modelo: pdovoro.tipos.Modelo, o None para vaciar la vista."""
        self.escena = None if modelo is None else Escena(modelo)
        if self.escena:
            self.escena.doble_cara = self.doble.get_active()
            n, t = len(modelo.F), int(self.escena.malla.con_tex.sum())
            self.etiqueta.set_text(f'{modelo.nombre or "modelo"}: {n} triángulos'
                                   + (f', {t} con textura' if t else ', solo colores de material (sin textura)')
                                   + '. Arrastrar: girar · derecho: mover · rueda: zoom · doble clic: restablecer')
        else:
            self.etiqueta.set_text('Abrí un .pdo para ver el modelo')
        self.cam = Camara()
        self.area.queue_draw()

    def restablecer(self):
        self.cam = Camara()
        self.area.queue_draw()

    def pintar(self, cr, ancho, alto):
        return self.escena.pintar(cr, ancho, alto, self.cam) if self.escena else 0

    # --- interacción ---
    def _guardar(self):
        self._cam0 = self.cam.copia()

    def _girar(self, _g, dx, dy):
        if self._cam0:
            self.cam = self._cam0.copia()
            self.cam.orbitar(dx, dy)
            self.area.queue_draw()

    def _mover(self, _g, dx, dy):
        if self._cam0:
            self.cam.pan = (self._cam0.pan[0] + dx, self._cam0.pan[1] + dy)
            self.area.queue_draw()

    def _zoom(self, _c, _dx, dy):
        self.cam.zoom = min(max(self.cam.zoom * (0.9 if dy > 0 else 1 / 0.9), 0.2), 20.0)
        self.area.queue_draw()
        return True

    def _doble(self, w):
        if self.escena:
            self.escena.doble_cara = w.get_active()
            self.area.queue_draw()

    def _dibujar(self, _area, cr, ancho, alto):
        self.pintar(cr, ancho, alto)
