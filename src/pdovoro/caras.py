"""T03: caras planas (de faces.py de la referencia) y regla de caras incluidas."""
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import polylabel, unary_union

from .malla import aristas
from .tipos import Cara


def inscrito(poly):
    return 2 * polylabel(poly, 0.01).distance(poly.boundary)


def detectar_caras(m, p, ang=1.0, dist=0.05):
    V, F = m.V, m.F
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    A = np.linalg.norm(N, axis=1) / 2
    N = N / np.maximum(2 * A, 1e-12)[:, None]
    vecinos = [set() for _ in F]
    for l in aristas(F).values():
        for i in l:
            vecinos[i] |= set(l) - {i}

    lab = -np.ones(len(F), int)
    grupos = []
    for s in np.argsort(-A):
        if lab[s] >= 0:
            continue
        n, o = N[s], V[F[s][0]]
        lab[s] = len(grupos)
        pila, tri = [s], [s]
        while pila:
            u = pila.pop()
            for w in vecinos[u]:
                if (lab[w] < 0 and (A[w] < 1e-6 or N[w] @ n > np.cos(np.radians(ang)))
                        and np.abs((V[F[w]] - o) @ n).max() < max(dist, 0.3)):
                    lab[w] = len(grupos)
                    pila.append(w)
                    tri.append(w)
        grupos.append((tri, n, o))

    caras, nuevo = [], -np.ones(len(grupos), int)
    for g, (tri, n, o) in enumerate(grupos):
        if 2 * A[tri].sum() <= 2.0:
            continue
        u = np.cross(n, [0, 0, 1] if abs(n[2]) < .9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        v = np.cross(n, u)
        polys = [Polygon((V[F[i]] - o) @ np.c_[u, v]) for i in tri]
        forma = unary_union([q.buffer(2e-3, join_style='mitre') for q in polys]).buffer(-2e-3, join_style='mitre')
        if forma.geom_type == 'MultiPolygon':
            forma = max(forma.geoms, key=lambda q: q.area)
        poly = forma.simplify(1e-2)
        nuevo[g] = len(caras)
        caras.append(Cara(len(caras), [int(i) for i in tri], n.copy(), o.copy(), u, v, poly, poly.area,
                          inscrito(poly), bool(n[2] >= p.base_nz),
                          bool(poly.convex_hull.area / poly.area < 1.001)))
    return caras, nuevo[lab]
