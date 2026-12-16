"""T11: une T01 a T10."""
import itertools
import json
import shutil
import time
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from .caras import detectar_caras
from .errores import ErrorEntrada, ErrorMalla
from .fractura import fracturar
from .hojas import acomodar, orientar_fragmentos
from .malla import reparar
from .mapa import escribir_mapa
from .pdf_pelicula import escribir_pelicula
from .pdo_io import cargar_modelo
from .registro import AREA, escribir_posiciones
from .regiones import construir_regiones, metricas_regiones
from .unir import unir_partes
from .tmf import exportar_hojas, exportar_nucleo, exportar_registro


class Cancelado(Exception):
    pass


@dataclass
class Analisis:
    modelo: object
    caras: list
    lab: object
    informe_malla: dict
    avisos: list


@dataclass
class Resultado:
    informe: dict
    archivos: list
    hojas: list


def analizar_modelo(m, p):
    m, inf = reparar(m)
    if not inf['cerrada']:
        raise ErrorMalla(f"la malla no quedó cerrada: {inf['aristas_abiertas']} aristas abiertas, "
                         f"{inf['aristas_no_variedad']} no variedad")
    aviso_union = None
    if p.unir_partes:
        m, aviso_union = unir_partes(m)
    caras, lab = detectar_caras(m, p)
    avisos = m.avisos + inf['avisos'] + ([aviso_union] if aviso_union else [])
    escala = p.tamano_mm / np.ptp(m.V, axis=0).max()     # unidades de trabajo -> mm
    for c in caras:
        if c.incluida and not c.convexa:
            avisos.append(f'cara {c.id} no convexa')
        if c.incluida and c.ancho * escala < p.ancho_min:
            avisos.append(f'cara {c.id} más angosta que {p.ancho_min:g} mm: puede costar pegarla')
    return Analisis(m, caras, lab, inf, avisos)


def analizar(ruta_pdo, p):
    return analizar_modelo(cargar_modelo(ruta_pdo, p.arriba), p)


def generar(a, p, carpeta, progreso=lambda f, msg: None, cancelar=lambda: False):
    tiempos, previo = {}, [time.perf_counter(), None]

    def etapa(f, msg):
        if cancelar():
            raise Cancelado()
        ahora = time.perf_counter()
        if previo[1]:
            tiempos[previo[1]] = round(ahora - previo[0], 2)
        previo[:] = [ahora, msg]
        progreso(f, msg)

    etapa(0.02, 'comprobando')
    incluidas = [c for c in a.caras if c.incluida]
    if not incluidas or len(incluidas) > p.max_caras:
        raise ErrorEntrada(f'{len(incluidas)} caras incluidas (se admiten de 1 a {p.max_caras}). '
                           'Con cientos de caras diminutas este método no sirve.')
    if p.hoja[0] > AREA[0] or p.hoja[1] > AREA[1]:
        raise ErrorEntrada(f'la hoja no puede superar {AREA[0]:g} x {AREA[1]:g} mm (marcas y banda en la cama)')
    carpeta = Path(carpeta)
    tmp = carpeta / '.tmp'
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        etapa(0.10, 'regiones')
        R = construir_regiones(a.modelo, a.caras, a.lab, p)
        metricas = metricas_regiones(R)
        etapa(0.45, 'fractura')
        frags = fracturar(R, p)
        if not frags or len(frags) > p.max_piezas:
            raise ErrorEntrada(f'{len(frags)} piezas (se admiten de 1 a {p.max_piezas})')
        solape = sum((x.man ^ y.man).volume() for x, y in itertools.combinations(frags, 2) if x.cara == y.cara)
        etapa(0.60, 'acomodo')
        hojas = acomodar(orientar_fragmentos(R, a.modelo.F, frags, p), p)
        caras = {c.id: c for c in R.caras}
        etapa(0.70, 'película')
        pelicula = escribir_pelicula(hojas, a.modelo, R, caras, p, str(tmp / 'pelicula.pdf'))
        etapa(0.85, '3MF')
        _, av1, posiciones = exportar_hojas(hojas, str(tmp))
        posiciones = {**exportar_registro(str(tmp)), **posiciones}
        escribir_posiciones(tmp / 'posiciones.txt', posiciones)
        _, av2 = exportar_nucleo(R, str(tmp))
        etapa(0.95, 'mapa')
        escribir_mapa(hojas, caras, a.modelo, R, p, str(tmp / 'mapa_armado.pdf'))

        avisos = a.avisos + pelicula['avisos'] + av1 + av2
        perdida = max((x['perdida'] for x in metricas), default=0)
        voladizo = max((x['voladizo'] for x in metricas), default=0)
        if perdida > 0.03:
            avisos.append(f'cara exterior perdida: {100 * perdida:.1f} %')
        if voladizo > 45:
            avisos.append(f'voladizo de {voladizo:.0f} grados')
        if solape > 1e-3:
            avisos.append(f'fragmentos solapados: {solape:.3f} mm3')
        v_placas = sum(r.volume() for r in R.regs.values())
        v_frags = sum(f.man.volume() for f in frags)
        nombres = sorted(f.name for f in tmp.iterdir()) + ['informe.json', 'parametros.json']
        etapa(1.0, 'listo')
        informe = {
            'modelo': a.modelo.nombre, 'tamano_mm': p.tamano_mm, 'caras_total': len(a.caras),
            'caras_incluidas': len(incluidas), 'fragmentos': len(frags), 'hojas': len(hojas),
            'piezas_por_hoja': [len(h.piezas) for h in hojas],
            'volumen_modelo_cm3': round(R.modelo.volume() / 1000, 1),
            'volumen_placas_cm3': round(v_placas / 1000, 1),
            'volumen_fragmentos_cm3': round(v_frags / 1000, 1),
            'holgura_pct': round(100 * (1 - v_frags / v_placas), 2),
            'solape_fragmentos_mm3': round(solape, 4),
            'perdida_cara_max_pct': round(100 * perdida, 1), 'voladizo_max_grados': round(voladizo),
            'sin_dibujo_max_pct': round(100 * pelicula['sin_dibujo_max'], 2),
            'archivos': nombres, 'avisos': avisos, 'tiempos_s': tiempos,
        }
        for nombre, datos in (('informe.json', informe), ('parametros.json', p.a_dict())):
            (tmp / nombre).write_text(json.dumps(datos, indent=1, ensure_ascii=False), encoding='utf-8')
        for nombre in nombres:
            (tmp / nombre).replace(carpeta / nombre)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return Resultado(informe, [str(carpeta / n) for n in nombres], hojas)


def ejecutar(ruta_pdo, p, carpeta, progreso=lambda f, msg: None, cancelar=lambda: False, excluir=()):
    a = analizar(ruta_pdo, p)
    a.caras = [replace(c, incluida=c.incluida and c.id not in excluir) for c in a.caras]
    return generar(a, p, carpeta, progreso, cancelar)
