"""T11: línea de comandos."""
import argparse
import sys

from .errores import ErrorEntrada
from .parametros import Parametros
from .pipeline import Cancelado, ejecutar


def main(argv=None):
    d = Parametros()
    ap = argparse.ArgumentParser(prog='pdovoro-cli')
    ap.add_argument('modelo')
    ap.add_argument('-o', '--salida', default='salida')
    for op, campo in (('tamano', 'tamano_mm'), ('espesor', 'espesor'), ('holgura', 'holgura'),
                      ('sangrado', 'sangrado'), ('radio', 'radio_semilla'), ('ancho-min', 'ancho_min')):
        ap.add_argument(f'--{op}', dest=campo, type=float, default=getattr(d, campo))
    ap.add_argument('--semilla', dest='semilla_azar', type=int, default=d.semilla_azar)
    ap.add_argument('--fracturar', choices=['todas', 'solo_grandes', 'ninguna'], default=d.fracturar)
    ap.add_argument('--arriba', choices=['+Y', '+Z'], default=d.arriba)
    ap.add_argument('--sin-nucleo', dest='nucleo', action='store_false')
    ap.add_argument('--excluir', default='', help='ids de cara separados por coma')
    args = vars(ap.parse_args(argv))
    modelo, salida, excluir = args.pop('modelo'), args.pop('salida'), args.pop('excluir')
    try:
        r = ejecutar(modelo, Parametros(**args), salida,
                     lambda f, m: print(f'{100 * f:3.0f} % {m}', file=sys.stderr),
                     excluir={int(x) for x in excluir.split(',') if x})
    except ErrorEntrada as e:
        print(f'error: {e}', file=sys.stderr)
        return 2
    except (Cancelado, KeyboardInterrupt):
        return 3
    except (ValueError, OSError) as e:
        print(f'error: {e}', file=sys.stderr)
        return 1
    for k, v in r.informe.items():
        if k != 'tiempos_s':
            print(f'{k}: {v}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
