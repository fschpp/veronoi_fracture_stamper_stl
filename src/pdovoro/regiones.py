"""T04: regiones por cara (con inglete entre caras vecinas) y núcleo interior.

De scripts/regions.py y scripts/verify.py de la referencia; las cifras de P2705 coinciden.
"""
import dataclasses
import warnings

import manifold3d as m3
import numpy as np
import shapely

from .errores import ErrorMalla
from .geom import extrude, tm_of, to_man
from .tipos import Regiones


def _se_tocan(a, b):
    x, y = a.bounding_box(), b.bounding_box()
    return all(x[k] <= y[k + 3] and y[k] <= x[k + 3] for k in range(3))


def construir_regiones(m, caras, lab, p):
    s = p.tamano_mm / np.ptp(m.V, axis=0).max()
    off = m.V.min(0)
    V = (m.V - off) * s
    todas = {c.id: dataclasses.replace(c, o=(c.o - off) * s, area=c.area * s * s, ancho=c.ancho * s,
                                       poly=shapely.transform(c.poly, lambda q: q * s))
             for c in caras}
    modelo = to_man(V, m.F)
    if modelo.status() != m3.Error.NoError or modelo.is_empty():
        raise ErrorMalla(f'la malla no es un sólido válido: {modelo.status()}')

    owner = {(int(t[k]), int(t[(k + 1) % 3])): i for i, t in enumerate(m.F) for k in range(3)}

    def cunia(cara, vecina, a, b, t_):
        """Cuña de inglete sobre la arista a-b: (sólido, es_concava) o None."""
        n, nj = cara.n, vecina.n
        phi = np.arccos(np.clip(n @ nj, -1, 1))
        if phi < np.radians(0.5):
            return None
        largo = np.linalg.norm(V[b] - V[a])
        if largo < 1e-9:
            return None
        e = (V[b] - V[a]) / largo
        d = np.cross(n, e)
        d /= np.linalg.norm(d)                       # hacia adentro de la cara
        concava = d @ nj > 0
        tan, c = np.tan(phi / 2), p.holgura / 2 / np.cos(phi / 2)
        w, z = t_ * tan, t_ + 0.5
        if concava:
            sec = [(c, 0), (c, -t_), (c - w, -t_)]
        else:
            sec = [(-z * tan - 2, 0.5), (c - 0.5 * tan, 0.5), (c + z * tan, -z), (-z * tan - 2, -z)]
        pts = [V[a] + d * x + n * y + e * q for x, y in sec for q in (-0.02, largo + 0.02)]
        return m3.Manifold.hull_points(pts), concava

    def region(i, t_, top=0.0):
        cara = todas[i]
        cuerpo = extrude(cara.poly, cara.o, cara.u, cara.v, cara.n, -t_, top)
        for ti in cara.tri:
            tri = [int(x) for x in m.F[ti]]
            for k in range(3):
                a, b = tri[k], tri[(k + 1) % 3]
                vecino = owner.get((b, a))
                j = -1 if vecino is None else int(lab[vecino])
                if j == i or j not in todas:
                    continue
                r = cunia(cara, todas[j], a, b, t_)
                if r:
                    cuerpo = cuerpo + r[0] if r[1] else cuerpo - r[0]
        return cuerpo ^ modelo if top == 0 else cuerpo

    orden = sorted((c.id for c in caras if c.incluida), key=lambda i: -todas[i].area)
    regs = {}
    for i in orden:
        # restar de a una: restar la unión acumulada agota la memoria con algunos modelos (manifold3d 4.0.0)
        libre = region(i, p.espesor)
        for otra in regs.values():
            if _se_tocan(libre, otra):
                libre = libre - otra
        partes = sorted(libre.decompose(), key=lambda x: -x.volume())
        if not partes:
            warnings.warn(f'cara {i}: la región quedó vacía')
            continue
        sueltos = sum(x.volume() for x in partes[1:])
        if sueltos > 0.05:
            warnings.warn(f'cara {i}: se descartan {sueltos:.2f} mm3 en trozos sueltos')
        regs[i] = partes[0]

    nucleo = None
    if p.nucleo:
        nucleo = modelo
        for i in orden:
            nucleo = nucleo - region(i, p.espesor + p.holgura, top=0.5)
    return Regiones(s, V, [todas[i] for i in orden], regs, modelo, nucleo)


def metricas_regiones(R):
    """Por región: fracción de cara exterior perdida y voladizo máximo (grados)."""
    por_id = {c.id: c for c in R.caras}
    out = []
    for i, reg in R.regs.items():
        c, tm = por_id[i], tm_of(reg)
        cos = tm.face_normals @ c.n
        dist = np.abs((tm.triangles - c.o) @ c.n).max(axis=1)
        exterior = (cos > 0.999) & (dist < 1e-3)
        pared = (cos <= 0.999) & (tm.area_faces > 0.5)
        vol = np.degrees(np.arcsin(np.clip(cos[pared], 0, 0.999))).max() if pared.any() else 0.0
        out.append({'cara': i, 'perdida': float(1 - tm.area_faces[exterior].sum() / c.poly.area),
                    'voladizo': float(vol)})
    return out
