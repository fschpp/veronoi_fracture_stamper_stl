import os
"""Prueba A: visibilidad automática de caras + fractura Voronoi 2.5D sobre las regiones reales del sedán."""
import sys, time, os
sys.path.insert(0, os.environ.get('SCRIPTS', 'referencia/files/p2705_prueba_voronoi/scripts'))
os.environ.setdefault('PDO', 'P2705.pdo')
from regions import *
from shapely.geometry import MultiPoint, Point
from shapely.ops import voronoi_diagram, unary_union, polylabel

def visible_faces(V, F, faces, ndir=40, nsamp=6, cone=70, seed=1):
    """Una cara es visible si algún rayo que sale de ella dentro de un cono de 'cone' grados sobre su normal escapa del modelo."""
    rng = np.random.default_rng(seed)
    A, B, Cc = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    E1, E2 = B - A, Cc - A
    def hit_any(o, d):
        # Möller–Trumbore vectorizado: un origen y varias direcciones contra todos los triángulos
        h = np.cross(d[:, None, :], E2[None]); a = np.einsum('tk,dtk->dt', E1, h)
        ok = np.abs(a) > 1e-12
        f = np.where(ok, 1/np.where(ok, a, 1), 0); s = o - A
        u = f * np.einsum('tk,dtk->dt', s, h)
        q = np.cross(s, E1)[None]; v = f * np.einsum('dk,dtk->dt', d, q[0][None].repeat(len(d), 0)) if False else f * np.einsum('dk,tk->dt', d, np.cross(s, E1))
        t = f * np.einsum('tk,tk->t', E2, np.cross(s, E1))[None]
        return ((u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (t > 1e-4) & ok).any(1)
    out = {}
    for i, f in enumerate(faces):
        n = f['n']; u_, v_ = f['u'], f['v']; poly = f['poly']
        # puntos de muestra dentro del polígono
        x0, y0, x1, y1 = poly.bounds; pts = []
        for _ in range(400):
            p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
            if poly.contains(Point(p)): pts.append(p)
            if len(pts) == nsamp: break
        if not pts: out[i] = False; continue
        # direcciones en el cono
        dirs = rng.normal(size=(ndir, 3)); dirs /= np.linalg.norm(dirs, axis=1)[:, None]
        dirs = np.where((dirs @ n)[:, None] < 0, -dirs, dirs)
        dirs = dirs[(dirs @ n) > np.cos(np.radians(cone))]
        dirs = np.vstack([dirs, n])
        vis = False
        for p in pts:
            o = f['o'] + p[0]*u_ + p[1]*v_ + n*0.05
            if (~hit_any(o, dirs)).any(): vis = True; break
        out[i] = vis
    return out

if __name__ == '__main__':
    V, F, C, nt, log = repair()
    faces, lab = planar_faces(V, F)
    print('caras planas', len(faces))
    t0 = time.time(); vis = visible_faces(V, F, faces); print('visibilidad: %.1f s' % (time.time()-t0))
    auto = sorted(i for i, v in vis.items() if v)
    print('automatico:', auto); print('manual   :', sorted(VISIBLE))
    print('sobran', sorted(set(auto)-set(VISIBLE)), 'faltan', sorted(set(VISIBLE)-set(auto)))
