import os
"""Prueba B: fractura Voronoi 2.5D por cara sobre las regiones reales + verificación de volúmenes y solapes."""
import sys, time, os, itertools
from protoA import *
import regions
from shapely.geometry import Polygon, MultiPolygon

def poisson(poly, r, rng, tries=6000):
    x0, y0, x1, y1 = poly.bounds
    P = np.c_[rng.uniform(x0, x1, tries), rng.uniform(y0, y1, tries)]
    P = P[shapely.contains_xy(poly, P[:, 0], P[:, 1])]
    out = []
    for p in P:
        if all((p[0]-q[0])**2 + (p[1]-q[1])**2 >= r*r for q in out): out.append(p)
    return np.array(out)

def cells_of(seeds, poly, pad):
    if len(seeds) == 1: return [poly]
    vd = voronoi_diagram(MultiPoint([tuple(s) for s in seeds]), envelope=poly.buffer(pad))
    # voronoi_diagram no conserva el orden: asignar celda a semilla por contención
    cells = []
    for s in seeds:
        c = next(g for g in vd.geoms if g.contains(Point(s)))
        cells.append(c.intersection(poly))
    return cells

def inscribed(p):
    return 2*polylabel(p, 0.05).distance(p.boundary) if p.area > 1e-6 else 0.0

def fracture_polygon(poly, r, wmin, rng, lloyd=2):
    seeds = poisson(poly, r, rng)
    if len(seeds) <= 1 or inscribed(poly) < wmin: return [poly], np.array([poly.representative_point().coords[0]])
    for _ in range(lloyd):
        cells = cells_of(seeds, poly, r)
        seeds = np.array([c.centroid.coords[0] if c.geom_type == 'Polygon' and c.contains(c.centroid) else c.representative_point().coords[0] for c in cells])
    # fusionar astillas: quitar la semilla de la celda más angosta hasta que todas cumplan wmin
    while len(seeds) > 1:
        cells = cells_of(seeds, poly, r)
        w = [min(inscribed(g) for g in getattr(c, 'geoms', [c]) if g.area > 1e-6) for c in cells]
        k = int(np.argmin(w))
        if w[k] >= wmin: break
        seeds = np.delete(seeds, k, 0)
    cells = cells_of(seeds, poly, r)
    return cells, seeds

def fragment_polys(poly, cells, clear):
    """celdas con holgura clear/2 a cada lado de las aristas INTERNAS (el borde de la cara no se toca)"""
    if len(cells) == 1: return [poly]
    inner = unary_union([c.boundary for c in cells]).difference(poly.boundary.buffer(0.02))
    gap = inner.buffer(clear/2, cap_style='flat')
    out = []
    for c in cells:
        g = c.difference(gap)
        for q in getattr(g, 'geoms', [g]):
            if q.geom_type == 'Polygon' and q.area > 0.5: out.append(q)
    return out

if __name__ == '__main__':
    r_seed = float(sys.argv[1]) if len(sys.argv) > 1 else 25; wmin = float(sys.argv[2]) if len(sys.argv) > 2 else 12
    V, F, C, nt, log = repair(); faces, lab = planar_faces(V, F)
    regions.VISIBLE = [i for i, f in enumerate(faces) if f['n'][2] > -0.3]
    t0 = time.time(); R = regions.build(150.0); print('build %.1fs' % (time.time()-t0))
    rng = np.random.default_rng(7)
    tot_frag = 0; tot_reg = 0; tot_ov = 0; allfr = {}
    t0 = time.time()
    for i, reg in R['regs'].items():
        f = R['faces'][i]; n, o, u, v = f['n'], f['o'], f['u'], f['v']
        cells, seeds = fracture_polygon(f['poly'], r_seed, wmin, rng)
        fps = fragment_polys(f['poly'], cells, R['clear'])
        frs = []
        for q in fps:
            sol = extrude(q, o, u, v, n, -R['t']-1, 1.0)
            piece = reg ^ sol
            for part in piece.decompose():
                if part.volume() > 1.0: frs.append(part)
        ov = sum((a ^ b).volume() for a, b in itertools.combinations(frs, 2))
        vsum = sum(p.volume() for p in frs)
        allfr[i] = frs; tot_frag += vsum; tot_reg += reg.volume(); tot_ov += ov
        ws = [round(inscribed(q), 1) for q in fps]
        print(f"cara {i:2d}: {len(seeds):2d} semillas -> {len(frs):2d} fragmentos, vol región {reg.volume():8.0f} fragmentos {vsum:8.0f} ({100*(1-vsum/reg.volume()):4.1f}% holgura), solape {ov:.3f}, ancho mín {min(ws) if ws else 0}")
    print('fractura total %.1fs' % (time.time()-t0))
    print(f'TOTAL fragmentos {sum(len(v) for v in allfr.values())}; vol región {tot_reg:.0f} fragmentos {tot_frag:.0f} ({100*(1-tot_frag/tot_reg):.2f}% de holgura); solape total {tot_ov:.4f} mm3')
