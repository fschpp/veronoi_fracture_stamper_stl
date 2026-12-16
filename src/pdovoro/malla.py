"""T02: reparación y validación de la malla (de repair.py y topo.py de la referencia)."""
import collections
import dataclasses

import mapbox_earcut as earcut
import numpy as np

GRIS = 0.34


def soldar(V, F, tol=1e-4):
    key = np.round(V / tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return V[first], inv.ravel()[F]


def aristas(F):
    E = collections.defaultdict(list)
    for i, f in enumerate(F):
        for k in range(3):
            E[tuple(sorted((int(f[k]), int(f[(k + 1) % 3]))))].append(i)
    return E


def contar_componentes(F):
    par = list(range(len(F)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a

    for l in aristas(F).values():
        for j in l[1:]:
            par[find(j)] = find(l[0])
    return len({find(i) for i in range(len(F))})


def borde(F):
    d = {(f[k], f[(k + 1) % 3]): i for i, f in enumerate(F) for k in range(3)}
    return {(a, b): i for (a, b), i in d.items() if (b, a) not in d}


def dividir_uniones_T(V, F, color, mat, uv, tol=0.05):
    F, color, mat = [list(map(int, f)) for f in F], list(color), list(mat)
    uv = None if uv is None else [np.array(x) for x in uv]
    n = 0
    while True:
        bd = borde(F)
        bv = sorted({v for e in bd for v in e})
        hecho = True
        for (a, b), i in bd.items():
            ab = V[b] - V[a]
            L2 = ab @ ab
            for w in bv:
                if w in F[i]:
                    continue
                t = (V[w] - V[a]) @ ab / L2
                if 1e-3 < t < 1 - 1e-3 and np.linalg.norm(V[w] - V[a] - t * ab) < tol:
                    c = next(v for v in F[i] if v not in (a, b))
                    if uv is not None:
                        ua, ub, uc = (uv[i][F[i].index(v)] for v in (a, b, c))
                        uw = ua + t * (ub - ua)
                        uv[i] = np.array([ua, uw, uc])
                        uv.append(np.array([uw, ub, uc]))
                    F[i] = [a, w, c]
                    F.append([w, b, c])
                    color.append(color[i])
                    mat.append(mat[i])
                    n += 1
                    hecho = False
                    break
            if not hecho:
                break
        if hecho:
            return F, color, mat, uv, n


def bucles(F):
    out = collections.defaultdict(list)
    for a, b in borde(F):
        out[b].append(a)                  # recorrido invertido: orientación de la tapa
    res = []
    while any(out.values()):
        s = next(k for k, v in out.items() if v)
        camino = [s]
        while out[camino[-1]]:
            sig = out[camino[-1]].pop()
            if sig in camino:
                j = camino.index(sig)
                res.append(camino[j:])
                camino = camino[:j + 1]
                if len(camino) == 1 and not out[camino[0]]:
                    break
            else:
                camino.append(sig)
    return res


def tapa(V, loop):
    """Devuelve (triángulos, tipo, vértice_nuevo_o_None)."""
    P = V[loop]
    c = P.mean(0)
    _, s, vt = np.linalg.svd(P - c)
    n = len(loop)
    if n == 3 or s[-1] < 0.05:                                   # hueco plano
        Q = (P - c) @ vt[:2].T
        t = earcut.triangulate_float64(Q, np.array([n], np.uint32)).reshape(-1, 3)
        area = lambda q: 0.5 * np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1])
        sg = np.sign(area(Q))
        return [[loop[i] for i in (tri if np.sign(area(Q[tri])) == sg else tri[::-1])] for tri in t], 'plano', None
    for ax in range(3):                                          # banda entre dos arcos paralelos
        x = P[:, ax]
        lo, hi = x.min(), x.max()
        abajo, arriba = np.abs(x - lo) <= 1e-3, np.abs(x - hi) <= 1e-3
        if hi - lo <= 2e-3 or not (abajo | arriba).all() or abajo.sum() != arriba.sum():
            continue
        xm = (lo + hi) / 2
        ini = next(i for i in range(n) if x[i] < xm and x[i - 1] >= xm)
        orden = [loop[(ini + i) % n] for i in range(n)]
        L = [v for v in orden if V[v][ax] < xm]
        R = [v for v in orden if V[v][ax] >= xm][::-1]
        tris = []
        for i in range(len(L) - 1):
            tris += [[L[i], L[i + 1], R[i + 1]], [L[i], R[i + 1], R[i]]]
        return tris, 'banda', None
    nuevo = len(V)                                               # abanico desde el centroide
    return [[loop[k], loop[(k + 1) % n], nuevo] for k in range(n)], 'abanico', c


def reparar(m):
    informe = {'vertices_antes': len(m.V), 'avisos': []}
    V, F = soldar(m.V, m.F)
    cr = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2]) & (np.linalg.norm(cr, axis=1) / 2 >= 1e-9)
    uv = None if m.uv is None else m.uv[ok]
    F, color, mat, uv, informe['t_uniones'] = dividir_uniones_T(V, F[ok], m.color[ok], m.mat[ok], uv)

    informe['tapas'] = []
    for loop in bucles(F):
        if len(loop) < 3:
            continue
        tris, tipo, centro = tapa(V, loop)
        if centro is not None:
            V = np.vstack([V, centro])
            informe['avisos'].append(f'tapa_aproximada: hueco de {len(loop)} lados cerrado en abanico')
        informe['tapas'].append((tipo, len(loop), len(tris)))
        F += [[int(v) for v in t] for t in tris]
        color += [np.full(3, GRIS)] * len(tris)
        mat += [-1] * len(tris)
        if uv is not None:
            uv += [np.full((3, 2), np.nan)] * len(tris)

    F = np.array(F, np.int64)
    uv = None if uv is None else np.array(uv)
    vol = np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6
    informe['invertida'] = bool(vol < 0)
    if vol < 0:
        F = F[:, [0, 2, 1]]
        uv = None if uv is None else uv[:, [0, 2, 1]]

    E = aristas(F)
    informe['vertices_despues'] = len(V)
    informe['aristas_abiertas'] = sum(len(l) == 1 for l in E.values())
    informe['aristas_no_variedad'] = sum(len(l) > 2 for l in E.values())
    informe['componentes'] = contar_componentes(F)
    informe['cerrada'] = informe['aristas_abiertas'] == 0 and informe['aristas_no_variedad'] == 0
    return dataclasses.replace(m, V=V, F=F, color=np.array(color), mat=np.array(mat, np.int64), uv=uv), informe
