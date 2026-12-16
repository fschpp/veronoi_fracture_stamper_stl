"""T11: línea de comandos."""
import argparse
import sys

from .calibracion import cubo_modelo, modelo_prueba_F
from .errores import ErrorEntrada
from .parametros import Parametros
from .pipeline import Cancelado, analizar_modelo, ejecutar, generar


def main(argv=None):
    d = Parametros()
    ap = argparse.ArgumentParser(prog='pdovoro-cli')
    ap.add_argument('modelo', nargs='?')
    ap.add_argument('--cubo', type=float, metavar='L', help='cubo de calibración de L mm')
    ap.add_argument('--prueba-F', dest='prueba_f', type=float, metavar='L', help='cubo con F de L mm')
    ap.add_argument('-o', '--salida', default='salida')
    for op, campo in (('tamano', 'tamano_mm'), ('espesor', 'espesor'), ('holgura', 'holgura'),
                      ('sangrado', 'sangrado'), ('radio', 'radio_semilla'), ('ancho-min', 'ancho_min')):
        ap.add_argument(f'--{op}', dest=campo, type=float, default=getattr(d, campo))
    ap.add_argument('--semilla', dest='semilla_azar', type=int, default=d.semilla_azar)
    ap.add_argument('--fracturar', choices=['todas', 'solo_grandes', 'ninguna'], default=d.fracturar)
    ap.add_argument('--arriba', choices=['+Y', '+Z'], default=d.arriba)
    ap.add_argument('--sin-nucleo', dest='nucleo', action='store_false')
    ap.add_argument('--sin-unir', dest='unir_partes', action='store_false')
    ap.add_argument('--excluir', default='', help='ids de cara separados por coma')
    args = vars(ap.parse_args(argv))
    modelo, salida, excluir = args.pop('modelo'), args.pop('salida'), args.pop('excluir')
    cubo, prueba_f = args.pop('cubo'), args.pop('prueba_f')
    if sum(x is not None for x in (modelo, cubo, prueba_f)) != 1:
        ap.error('indicar un .pdo, --cubo L o --prueba-F L (solo uno)')
    lado = cubo if cubo is not None else prueba_f
    if lado is not None:
        args['tamano_mm'] = lado
    try:
        p = Parametros(**args)
        prog = lambda f, m: print(f'{100 * f:3.0f} % {m}', file=sys.stderr)
        fuera = {int(x) for x in excluir.split(',') if x}
        if modelo:
            r = ejecutar(modelo, p, salida, prog, excluir=fuera)
        else:
            crear = modelo_prueba_F if prueba_f is not None else cubo_modelo
            a = analizar_modelo(crear(lado), p)
            for c in a.caras:
                c.incluida = c.incluida and c.id not in fuera
            r = generar(a, p, salida, prog)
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
