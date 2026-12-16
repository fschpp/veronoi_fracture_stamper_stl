"""Paso 3 del plan: un sólido por cara visible, con ingletes locales por arista, más el núcleo."""
from faces import *
import manifold3d as m3, trimesh

VISIBLE = [1,2,3,4,5,6,7,8,10,11,12,13,14,15,18,19,36]   # las otras 20 son la parte de abajo

def to_man(V, F):
    return m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, np.float64), tri_verts=np.asarray(F, np.uint64)))

def extrude(poly, o, u, v, n, z0, z1):
    """polígono (en coordenadas u,v) extruido entre z0 y z1 a lo largo de n"""
    poly = shapely.geometry.polygon.orient(poly, 1.0)
    rings = [np.array(poly.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in poly.interiors]
    cs = m3.CrossSection([r.tolist() for r in rings])
    s = m3.Manifold.extrude(cs, z1 - z0).translate((0, 0, z0))
    return s.transform(np.column_stack([u, v, n, o]).tolist())

def build(L=150.0, t=3.0, clear=0.15):
    V, F, C, nt, log = repair()
    faces, lab = planar_faces(V, F)
    s = L / np.ptp(V[:, 1])
    Vm = (V - V.min(0)) * s
    off = V.min(0)
    for f in faces:                      # las caras se calculan una sola vez y se escalan
        f['o'] = (f['o'] - off) * s
        f['poly'] = shapely.transform(f['poly'], lambda q: q * s)
    model = to_man(Vm, F)
    owner = {(int(f[k]), int(f[(k+1) % 3])): i for i, f in enumerate(F) for k in range(3)}

    def region(i, t_, top=0.0):
        f = faces[i]; n, o, u, v = f['n'], f['o'], f['u'], f['v']
        body = extrude(f['poly'], o, u, v, n, -t_, top)
        cuts, adds = [], []
        for ti in f['tri']:
            for k in range(3):
                a, b = int(F[ti][k]), int(F[ti][(k+1) % 3])
                tj = owner[(b, a)]; j = lab[tj]
                if j == i or j < 0 or j >= len(faces): continue
                nj = faces[j]['n']
                e = Vm[b] - Vm[a]; le = np.linalg.norm(e)
                if le < 1e-4: continue
                e /= le
                d = np.cross(n, e); d /= np.linalg.norm(d)          # hacia adentro de la cara
                phi = np.arccos(np.clip(n @ nj, -1, 1))
                if phi < np.radians(0.5): continue
                concave = d @ nj > 0
                tan = np.tan(phi/2); c = clear/2/np.cos(phi/2); w = t_*tan
                z = t_ + 0.5
                if not concave:
                    sec = [(-z*tan-2, 0.5), (c - 0.5*tan, 0.5), (c + z*tan, -z), (-z*tan-2, -z)]
                else:
                    sec = [(c, 0.0), (c - z*tan, -z), (c, -z)]        # banda que la cara gana
                    sec = [(c, 0.0), (c, -t_), (c - w, -t_)]
                ext = min(w, 3*t_)
                p0 = Vm[a] - e*ext*0.0; ln = le
                pts = [p0 + d*x + n*y + e*q for x, y in sec for q in (-0.02, ln + 0.02)]
                wedge = m3.Manifold.hull_points(np.array(pts))
                (adds if concave else cuts).append(wedge)
        for w_ in adds: body += w_
        for w_ in cuts: body -= w_
        # el hueco del núcleo sobresale de la superficie para no restar caras coincidentes
        return body ^ model if top == 0.0 else body

    regs, raw = {}, {}
    taken = m3.Manifold()
    order = sorted(VISIBLE, key=lambda i: -faces[i]['poly'].area)
    for i in order:
        r = region(i, t)
        r = r - taken
        parts = sorted(r.decompose(), key=lambda q: -q.volume())
        regs[i] = parts[0]
        raw[i] = dict(sueltos=[q.volume() for q in parts[1:]])
        taken += parts[0]
    hole = m3.Manifold()
    for i in order:
        hole += region(i, t + clear, top=0.5)
    core = model - hole
    return dict(V=Vm, F=F, C=C, faces=faces, lab=lab, model=model, regs=regs, core=core, raw=raw, t=t, clear=clear, s=s)
