"""Aplicación; --autotest ARCHIVO.pdo abre, genera y sale."""
import sys
import tempfile
import time
from pathlib import Path

import cairo
import gi

gi.require_version('Gtk', '4.0')
from gi.repository import Gio, GLib, Gtk  # noqa: E402

from .estado import Estado  # noqa: E402
from .ventana import Ventana  # noqa: E402


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    prueba = None
    if '--autotest' in args:
        i = args.index('--autotest')
        prueba = args[i + 1] if len(args) > i + 1 else 'tests/fixtures/P2705.pdo'
    codigo = [0]
    app = Gtk.Application(application_id='io.github.fschpp.pdovoro', flags=Gio.ApplicationFlags.NON_UNIQUE)

    def activar(app):
        if prueba:
            tmp = tempfile.mkdtemp()
            estado = Estado(Path(tmp) / 'config.json')
            estado.carpeta = str(Path(tmp) / 'salida')
        else:
            estado = Estado(Path(GLib.get_user_config_dir()) / 'pdovoro' / 'config.json')
        v = Ventana(app, estado)
        v.present()
        if not prueba:
            return
        inicio, pedido = time.monotonic(), [False]
        v.abrir(prueba)

        def paso():
            if v.ultimo_error or time.monotonic() - inicio > 90:
                codigo[0] = 1
            elif v.ocupado:
                return True
            elif not pedido[0]:
                pedido[0] = True
                v.generar()
                return True
            else:
                i = v.resultado.informe
                print(f"autotest: {i['caras_total']} caras, {i['fragmentos']} piezas, {i['hojas']} hojas")
                lienzo = cairo.ImageSurface(cairo.FORMAT_ARGB32, 640, 480)
                visibles = v.vista3d.pintar(cairo.Context(lienzo), 640, 480)
                print(f'autotest: vista 3D con {visibles} triángulos visibles')
                if not visibles:
                    codigo[0] = 1
            app.quit()
            return False

        GLib.timeout_add(200, paso)

    app.connect('activate', activar)
    app.run([])
    return codigo[0]
