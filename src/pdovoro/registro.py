"""T15: ubicación de la película en la cama (método de puzzle_transfer.py).

Coordenadas, en mm:
- hoja: x a la derecha, y hacia el fondo, origen en la esquina del área útil de 190 x 220.
- película: la página A4 del PDF, origen abajo a la izquierda.
- cama: la de la impresora (256 x 256 en la A1).

La película se corta por la línea punteada y se apoya con el tóner hacia arriba.
"""
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import box
from shapely.ops import unary_union

AREA = (190.0, 220.0)                 # mayor hoja que entra entre las marcas y la banda
EN_PELICULA = (10.0, 11.0)            # origen de la hoja en la página A4
EN_CAMA = (33.0, 19.25)               # origen de la hoja en la cama
CORTE = 240.75                        # altura de la línea de corte en la página
CRUCES_X, CRUCES_Y = (30.0, 226.0), (15.5, 242.0)          # centros de las marcas en la cama


def pelicula_a_cama(x, y):
    return x + EN_CAMA[0] - EN_PELICULA[0], y + EN_CAMA[1] - EN_PELICULA[1]


def cruces_en_pelicula():
    dx, dy = EN_CAMA[0] - EN_PELICULA[0], EN_CAMA[1] - EN_PELICULA[1]
    return [(x - dx, y - dy) for x in CRUCES_X for y in CRUCES_Y]


def solidos_marcas():
    """[(polígono, z0, z1)] en coordenadas de cama."""
    return [(unary_union([box(x - 5, y - .6, x + 5, y + .6), box(x - .6, y - 5, x + .6, y + 5)]), 0.0, 0.2)
            for x in CRUCES_X for y in CRUCES_Y]


def solidos_banda():
    marco = box(17, 2.5, 239, 255).difference(box(29, 14.5, 227, 243))
    for x in CRUCES_X:                                     # dejar libres las cruces
        for y in CRUCES_Y:
            marco = marco.difference(box(x - 6, y - 6, x + 6, y + 6))
    partes = [(g, 0.1, 0.4) for g in getattr(marco, 'geoms', [marco])]
    partes.append((box(14.25, 127.75, 16.25, 129.75), 0.0, 0.4))   # ancla fuera de la película
    return partes


def malla(solidos):
    """Une los prismas en un solo objeto (vértices, triángulos)."""
    mallas = []
    for poly, z0, z1 in solidos:
        m = trimesh.creation.extrude_polygon(poly, z1 - z0)
        m.apply_translation((0, 0, z0))
        mallas.append(m)
    m = trimesh.util.concatenate(mallas)
    return np.asarray(m.vertices), np.asarray(m.faces)


def centro(V):
    return (V.min(0) + V.max(0))[:2] / 2


def escribir_posiciones(ruta, posiciones):
    lineas = ['Centro X, Y de cada objeto en la placa de Bambu Studio.',
              'Imprimir en este orden: marcas.3mf, apoyar la película, banda.3mf, hojas.', '']
    lineas += [f'{nombre}: X={x:.2f}  Y={y:.2f}' for nombre, (x, y) in posiciones.items()]
    Path(ruta).write_text('\n'.join(lineas) + '\n', encoding='utf-8')
