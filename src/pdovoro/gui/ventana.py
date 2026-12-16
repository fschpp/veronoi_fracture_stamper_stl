"""Ventana principal."""
import random
import threading

from gi.repository import Gio, GLib, Gtk

from ..pdo_io import cargar_modelo
from ..pipeline import Cancelado, analizar_modelo, generar
from .estado import validar
from .vista_3d import Vista3D
from .vista_hojas import VistaHojas

GRUPOS = {   # campo: (etiqueta, mínimo, máximo, paso, decimales) o lista de opciones
    'Modelo': {'tamano_mm': ('Tamaño (mm)', 20, 400, 1, 0), 'arriba': ['+Y', '+Z']},
    'Piezas': {'espesor': ('Espesor', .4, 10, .1, 2), 'holgura': ('Holgura', 0, 1, .01, 2),
               'sangrado': ('Sangrado', 0, 5, .1, 1)},
    'Fractura': {'fracturar': ['todas', 'solo_grandes', 'ninguna'], 'radio_semilla': ('Radio', 5, 100, 1, 0),
                 'ancho_min': ('Ancho mínimo', 1, 50, 1, 0), 'semilla_azar': ('Semilla', 0, 9999, 1, 0)},
}


class Ventana(Gtk.ApplicationWindow):
    def __init__(self, app, estado):
        super().__init__(application=app, title='pdovoro', default_width=1100, default_height=720)
        self.estado, self.analisis, self.resultado = estado, None, None
        self.cancel, self.ocupado, self.ultimo_error = threading.Event(), False, None

        barra = Gtk.HeaderBar()
        self.set_titlebar(barra)
        self.b_abrir = self._boton('Abrir .pdo', self._abrir, barra.pack_start)
        self.b_generar = self._boton('Generar', self.generar, barra.pack_start)
        self.b_cancelar = self._boton('Cancelar', lambda *_: self.cancel.set(), barra.pack_end)

        self.controles = {}
        panel = Gtk.Box(orientation=1, spacing=8, margin_start=8, margin_end=8, margin_top=8, margin_bottom=8)
        for titulo, campos in GRUPOS.items():
            caja = self._grupo(panel, titulo)
            for campo, d in campos.items():
                valor = getattr(estado.p, campo)
                if isinstance(d, list):
                    w = Gtk.DropDown.new_from_strings(d)
                    w.set_selected(d.index(valor) if valor in d else 0)
                    self._fila(caja, campo.capitalize(), w)
                    self.controles[campo] = lambda w=w, d=d: d[w.get_selected()]
                else:
                    w = self._spin(valor, *d[1:])
                    self._fila(caja, d[0], w)
                    tipo = type(valor)
                    self.controles[campo] = lambda w=w, t=tipo: t(round(w.get_value(), 3))
                    if campo == 'semilla_azar':
                        self._boton('🎲 Otra semilla', lambda _b, w=w: w.set_value(random.randrange(10000)), caja.append)
        caja = self._grupo(panel, 'Hoja')
        self.hoja_ancho = self._spin(estado.p.hoja[0], 50, 190, 1, 0)
        self.hoja_alto = self._spin(estado.p.hoja[1], 50, 220, 1, 0)
        self._fila(caja, 'Ancho', self.hoja_ancho)
        self._fila(caja, 'Alto', self.hoja_alto)
        caja = self._grupo(panel, 'Salida')
        self.nucleo = Gtk.Switch(active=estado.p.nucleo, halign=Gtk.Align.END)
        self._fila(caja, 'Núcleo', self.nucleo)
        self.b_carpeta = self._boton('Carpeta…', self._elegir_carpeta, caja.append)
        self.b_carpeta.set_tooltip_text(estado.carpeta)

        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.vista = VistaHojas()
        self.num_hoja = self._spin(1, 1, 1, 1, 0)
        self.num_hoja.connect('value-changed', lambda *_: self._ver_hoja())
        pag = Gtk.Box(orientation=1)
        pag.append(self.num_hoja)
        pag.append(self.vista)
        self.vista3d = Vista3D()
        stack = Gtk.Stack(hexpand=True, vexpand=True)
        stack.add_titled(self.vista3d, 'vista3d', 'Vista 3D')
        stack.add_titled(Gtk.ScrolledWindow(child=self.lista), 'caras', 'Caras')
        stack.add_titled(pag, 'hojas', 'Hojas')
        self.stack = stack
        barra.set_title_widget(Gtk.StackSwitcher(stack=stack))

        arriba = Gtk.Box()
        arriba.append(Gtk.ScrolledWindow(child=panel, min_content_width=270, hscrollbar_policy=Gtk.PolicyType.NEVER))
        arriba.append(stack)
        self.progreso = Gtk.ProgressBar(show_text=True)
        self.log = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD)
        todo = Gtk.Box(orientation=1)
        todo.append(arriba)
        todo.append(self.progreso)
        todo.append(Gtk.ScrolledWindow(child=self.log, min_content_height=100))
        self.set_child(todo)
        self.connect('close-request', self._cerrar)
        self._botones()

    # --- widgets ---
    def _boton(self, texto, accion, agregar):
        b = Gtk.Button(label=texto)
        b.connect('clicked', accion)
        agregar(b)
        return b

    def _grupo(self, panel, titulo):
        marco, caja = Gtk.Frame(label=titulo), Gtk.Box(orientation=1, spacing=4)
        marco.set_child(caja)
        panel.append(marco)
        return caja

    def _fila(self, caja, texto, w):
        f = Gtk.Box(spacing=6)
        f.append(Gtk.Label(label=texto, xalign=0, hexpand=True))
        f.append(w)
        caja.append(f)

    def _spin(self, valor, lo, hi, paso, dec):
        w = Gtk.SpinButton.new_with_range(lo, hi, paso)
        w.set_digits(dec)
        w.set_value(valor)
        return w

    # --- estado ---
    def parametros(self):
        p = self.estado.p
        for campo, leer in self.controles.items():
            setattr(p, campo, leer())
        p.hoja = (self.hoja_ancho.get_value(), self.hoja_alto.get_value())
        p.nucleo = self.nucleo.get_active()
        return p

    def _botones(self):
        self.b_abrir.set_sensitive(not self.ocupado)
        self.b_generar.set_sensitive(not self.ocupado and self.analisis is not None)
        self.b_cancelar.set_sensitive(self.ocupado)

    def _log(self, texto):
        b = self.log.get_buffer()
        b.insert(b.get_end_iter(), texto + '\n')

    def _error(self, texto):
        self.ultimo_error = texto
        self._log('Error: ' + texto)
        d = Gtk.MessageDialog(transient_for=self, modal=True, message_type=Gtk.MessageType.ERROR,
                              buttons=Gtk.ButtonsType.CLOSE, text=texto)
        d.connect('response', lambda d, _r: d.destroy())
        d.present()

    def _correr(self, trabajo, listo):
        self.ocupado, self.ultimo_error = True, None
        self.cancel.clear()
        self._botones()

        def fin(funcion, valor):
            self.ocupado = False
            funcion(valor)
            self._botones()

        def hilo():
            try:
                r = trabajo()
            except Cancelado:
                GLib.idle_add(fin, self._log, 'Cancelado')
            except Exception as e:
                GLib.idle_add(fin, self._error, str(e))
            else:
                GLib.idle_add(fin, listo, r)

        threading.Thread(target=hilo, daemon=True).start()

    # --- acciones ---
    def _elegir(self, titulo, accion, listo, filtro=None):
        d = Gtk.FileChooserNative.new(titulo, self, accion, 'Aceptar', 'Cancelar')
        if filtro:
            f = Gtk.FileFilter(name=filtro)
            f.add_pattern(filtro)
            d.add_filter(f)

        def respuesta(d, r):
            if r == Gtk.ResponseType.ACCEPT:
                listo(d.get_file().get_path())

        d.connect('response', respuesta)
        d.show()
        self._dlg = d                              # guardar la referencia

    def _abrir(self, *_):
        self._elegir('Abrir modelo Pepakura', Gtk.FileChooserAction.OPEN, self.abrir, '*.pdo')

    def _elegir_carpeta(self, *_):
        def listo(ruta):
            self.estado.carpeta = ruta
            self.b_carpeta.set_tooltip_text(ruta)
        self._elegir('Carpeta de salida', Gtk.FileChooserAction.SELECT_FOLDER, listo)

    def abrir(self, ruta):
        p = self.parametros()
        self.analisis = None
        self.lista.remove_all()
        self.vista.mostrar(None, p.hoja, {})
        self.vista3d.mostrar(None)

        def trabajo():
            m = cargar_modelo(ruta, p.arriba)
            GLib.idle_add(self._previsualizar, m)      # se ve aunque luego falle el análisis
            return analizar_modelo(m, p)

        self._correr(trabajo, self._analizado)

    def _previsualizar(self, modelo):
        self.vista3d.mostrar(modelo)
        self.stack.set_visible_child_name('vista3d')
        return False

    def _analizado(self, a):
        self.analisis = a
        s = self.parametros().tamano_mm / 500
        for c in sorted(a.caras, key=lambda c: c.id):
            w = Gtk.CheckButton(active=c.incluida,
                                label=f'cara {c.id}: {c.area * s * s / 100:.1f} cm², ancho {c.ancho * s:.1f} mm')
            w.connect('toggled', lambda w, c=c: setattr(c, 'incluida', w.get_active()))
            self.lista.append(w)
        self._log(f'{a.modelo.nombre}: {len(a.caras)} caras, {sum(c.incluida for c in a.caras)} incluidas')
        for aviso in a.avisos:
            self._log('Aviso: ' + aviso)

    def generar(self, *_):
        p = self.parametros()
        errores = validar(p)
        if errores:
            return self._error('; '.join(errores))
        a, carpeta = self.analisis, self.estado.carpeta
        prog = lambda f, m: GLib.idle_add(lambda: (self.progreso.set_fraction(f), self.progreso.set_text(m)) and False)
        self._correr(lambda: generar(a, p, carpeta, prog, self.cancel.is_set), self._generado)

    def _generado(self, r):
        self.resultado = r
        i = r.informe
        self._log(f"{i['fragmentos']} piezas en {i['hojas']} hojas. Archivos en {self.estado.carpeta}")
        for aviso in i['avisos']:
            self._log('Aviso: ' + aviso)
        self.num_hoja.set_range(1, len(r.hojas))
        self.num_hoja.set_value(1)
        self._ver_hoja()
        self.stack.set_visible_child_name('hojas')

    def _ver_hoja(self):
        if self.resultado:
            colores = {c.id: tuple(self.analisis.modelo.color[c.tri].mean(0)) for c in self.analisis.caras}
            self.vista.mostrar(self.resultado.hojas[int(self.num_hoja.get_value()) - 1], self.estado.p.hoja, colores)

    def _cerrar(self, *_):
        self.cancel.set()
        self.parametros()
        try:
            self.estado.guardar()
        except OSError as e:
            print(f'no se pudo guardar la configuración: {e}')
        return False
