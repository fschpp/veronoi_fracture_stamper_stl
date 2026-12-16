"""T05: fractura Voronoi 2.5D por cara."""
import numpy as np, shapely
from shapely.geometry import MultiPoint, Point
from shapely.ops import voronoi_diagram, unary_union, polylabel
from .geom import extrude
from .tipos import Fragmento

def poisson(poly, r, rng, intentos=6000):
    x0, y0, x1, y1 = poly.bounds
    P = np.c_[rng.uniform(x0, x1, intentos), rng.uniform(y0, y1, intentos)]
    P = P[shapely.contains_xy(poly, P[:, 0], P[:, 1])]
    out = []
    for p in P:
        if all((p[0]-q[0])**2 + (p[1]-q[1])**2 >= r*r for q in out):
            out.append(p)
    return np.array(out)

def inscrito(p):
    return 2 * polylabel(p, 0.05).distance(p.boundary) if p.area > 1e-6 else 0.0

def celdas(semillas, poly, pad):
    if len(semillas) == 1:
        return [poly]
    vd = voronoi_diagram(MultiPoint([tuple(s) for s in semillas]), envelope=poly.buffer(pad))
    out = []
    for s in semillas:                      # voronoi_diagram no conserva el orden
        pt = Point(s)
        g = next((g for g in vd.geoms if g.contains(pt)), None) or min(vd.geoms, key=lambda g: g.distance(pt))
        out.append(g.intersection(poly))
    return out

def fracturar_poligono(poly, r, wmin, rng, lloyd=2):
    semillas = poisson(poly, r, rng)
    if len(semillas) <= 1 or inscrito(poly) < wmin:
        return [poly]
    for _ in range(lloyd):
        cs = celdas(semillas, poly, r)
        semillas = np.array([c.centroid.coords[0] if c.geom_type == 'Polygon' and c.contains(c.centroid) else c.representative_point().coords[0] for c in cs])
    while len(semillas) > 1:
        cs = celdas(semillas, poly, r)
        w = [min((inscrito(g) for g in getattr(c, 'geoms', [c]) if g.area > 1e-6), default=0.0) for c in cs]
        k = int(np.argmin(w))
        if w[k] >= wmin:
            break
        semillas = np.delete(semillas, k, 0)
    return celdas(semillas, poly, r)

def polis_fragmento(poly, cs, holgura):
    if len(cs) == 1:
        return [poly]
    internas = unary_union([c.boundary for c in cs]).difference(poly.boundary.buffer(0.02))
    hueco = internas.buffer(holgura / 2, cap_style='flat')
    out = []
    for c in cs:
        g = c.difference(hueco)
        for q in getattr(g, 'geoms', [g]):
            if q.geom_type == 'Polygon' and q.area > 0.5:
                out.append(q)
    return out

def fracturar(R, p):
    rng = np.random.default_rng(p.semilla_azar)
    por_id = {c.id: c for c in R.caras}
    sol = []
    for cid, reg in R.regs.items():          # orden de R.regs: reproducible
        cara = por_id[cid]
        if p.fracturar == 'ninguna' or (p.fracturar == 'solo_grandes' and cara.area < p.area_solo_grandes):
            partes = reg.decompose()
        else:
            cs = fracturar_poligono(cara.poly, p.radio_semilla, p.ancho_min, rng, p.lloyd)
            partes = []
            for q in polis_fragmento(cara.poly, cs, p.holgura):
                partes += (reg ^ extrude(q, cara.o, cara.u, cara.v, cara.n, -p.espesor - 1, 1.0)).decompose()
        k = 0
        for part in partes:
            if part.volume() > 1.0:          # descarta astillas de menos de 1 mm3
                k += 1
                sol.append(Fragmento(f'{cid}.{k}', cid, part.simplify(1e-4)))   # simplify: ver T09
    return sol
