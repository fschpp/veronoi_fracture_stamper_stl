"""T16: une las partes del modelo que se atraviesan o se tocan, antes de cortar.

manifold3d conserva de qué triángulo de entrada sale cada triángulo de la unión
(face_id): de ahí se toman el color, el material y las UV.
"""
import dataclasses

import manifold3d as m3
import numpy as np

from .malla import contar_componentes, reparar


def _uv_en(tri, uv, q):
    """UV de los puntos q (3,3) según la transformación afín del triángulo de origen."""
    E = np.c_[tri[1] - tri[0], tri[2] - tri[0]]                  # (3,2)
    w = (q - tri[0]) @ np.linalg.pinv(E).T                       # coordenadas en el triángulo
    return uv[0] + w @ np.array([uv[1] - uv[0], uv[2] - uv[0]])


def _partes(V, F):
    """Índices de triángulo de cada componente conexa."""
    par = np.arange(len(V))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    for a, b, c in F:
        par[find(b)] = find(a)
        par[find(c)] = find(a)
    raiz = np.array([find(t[0]) for t in F])
    return [np.flatnonzero(raiz == r) for r in np.unique(raiz)]


def unir_partes(m):
    """Devuelve (modelo, aviso o None). El modelo de entrada debe estar reparado y cerrado."""
    grupos = _partes(m.V, m.F)
    if len(grupos) < 2:
        return m, None
    solidos = []
    for g in grupos:
        t = m.V[m.F[g]]
        if np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() <= 0:
            return m, None                                       # hay cavidades interiores: no tocar
        usados, F = np.unique(m.F[g], return_inverse=True)
        s = m3.Manifold(m3.Mesh64(vert_properties=m.V[usados], tri_verts=F.reshape(-1, 3).astype(np.uint64),
                                  face_id=g.astype(np.uint64)))
        if s.status() != m3.Error.NoError or s.is_empty():
            return m, 'no se pudieron unir las partes del modelo: alguna no es un sólido válido'
        solidos.append(s)
    union = m3.Manifold.batch_boolean(solidos, m3.OpType.Add)
    quedan = len(union.decompose())
    if quedan >= len(grupos):                                    # ninguna se toca
        return m, None

    malla = union.to_mesh64()
    V = np.array(malla.vert_properties[:, :3])
    F = np.array(malla.tri_verts, np.int64)
    src = np.array(malla.face_id, np.int64)
    uv = None
    if m.uv is not None:
        uv = np.array([_uv_en(m.V[m.F[s]], m.uv[s], V[t]) if m.mat[s] in m.texturas else np.full((3, 2), np.nan)
                       for t, s in zip(F, src)])
    nuevo = dataclasses.replace(m, V=V, F=F, color=m.color[src], mat=m.mat[src], uv=uv)
    nuevo, inf = reparar(nuevo)
    if not inf['cerrada']:
        return m, 'no se pudieron unir las partes del modelo: la unión no quedó cerrada'
    return nuevo, f'se unieron partes que se atraviesan o se tocan: de {len(grupos)} a {contar_componentes(nuevo.F)}'
