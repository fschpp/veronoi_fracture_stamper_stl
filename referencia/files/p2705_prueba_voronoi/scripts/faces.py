from repair import *
import shapely
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union, polylabel
from topo import components

def planar_faces(V, F, ang=1.0, dist=0.05):
    N = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]])
    A = np.linalg.norm(N, axis=1)/2
    N = N/np.maximum(2*A, 1e-12)[:, None]
    _, E = components(F)
    nb = collections.defaultdict(set)
    for l in E.values():
        for i in l:
            nb[i] |= set(l)-{i}
    lab = -np.ones(len(F), int); faces = []
    for s in np.argsort(-A):
        if lab[s] >= 0: continue
        n, o = N[s], V[F[s][0]]
        lab[s] = len(faces); st = [s]; tri = [s]
        while st:
            u = st.pop()
            for w in nb[u]:
                if lab[w] < 0 and (A[w] < 1e-6 or N[w] @ n > np.cos(np.radians(ang))) and np.abs((V[F[w]]-o) @ n).max() < max(dist, 0.3):
                    lab[w] = len(faces); st.append(w); tri.append(w)
        faces.append(dict(tri=tri, n=n, o=o))
    faces = [f for f in faces if sum(np.linalg.norm(np.cross(V[F[i][1]]-V[F[i][0]], V[F[i][2]]-V[F[i][0]])) for i in f['tri']) > 2.0]
    for f in faces:
        n = f['n']
        u = np.cross(n, [0, 0, 1] if abs(n[2]) < .9 else [1, 0, 0]); u /= np.linalg.norm(u); v = np.cross(n, u)
        f['u'], f['v'] = u, v
        polys = [Polygon(np.c_[(V[F[i]]-f['o']) @ u, (V[F[i]]-f['o']) @ v]) for i in f['tri']]
        g = unary_union([q.buffer(2e-3, join_style='mitre') for q in polys]).buffer(-2e-3, join_style='mitre')
        if g.geom_type == 'MultiPolygon': g = max(g.geoms, key=lambda q: q.area)
        f['poly'] = g.simplify(1e-2)
    return faces, lab

def inscribed(poly):
    c = polylabel(poly, 0.01)
    return 2*poly.exterior.distance(c) if not poly.interiors else 2*poly.boundary.distance(c)
