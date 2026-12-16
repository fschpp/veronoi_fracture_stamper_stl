"""Hojas: un STL por hoja (piezas boca abajo), PDF de película vectorial y núcleo en dos mitades.
Uso: python3 export.py [largo_mm] [carpeta]"""
import sys, os
from regions import *
from scipy.signal import fftconvolve
from shapely.ops import unary_union
from shapely import affinity
from topo import components
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4

SHEET, BLEED, PX = (190.0, 220.0), 1.0, 0.5

def tm_of(man):
    m = man.to_mesh64()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts.astype(int), process=False)

def mat(R3, t=(0, 0, 0)):
    M = np.eye(4); M[:3, :3] = R3; M[:3, 3] = t; return M

def rz(a):
    a = np.radians(a); return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])

def footprint(tm):
    polys = [shapely.Polygon(tm.vertices[f][:, :2]) for f in tm.faces]
    return unary_union([p.buffer(0.01) for p in polys if p.area > 1e-5]).buffer(BLEED)

def mask_of(poly):
    x0, y0, x1, y1 = poly.bounds
    xs = np.arange(x0 + PX/2, x1 + PX/2, PX); ys = np.arange(y0 + PX/2, y1 + PX/2, PX)
    gx, gy = np.meshgrid(xs, ys)
    return shapely.contains_xy(poly.buffer(PX*0.7), gx, gy).astype(float)

def pack(items):
    W, H = int(SHEET[0]/PX), int(SHEET[1]/PX); sheets = []
    for it in sorted(items, key=lambda d: -d['fp'].area):
        cands = []
        for a in (0, 90, 180, 270):
            fp = affinity.rotate(it['fp'], a, origin=(0, 0)); m = mask_of(fp)
            if m.shape[0] <= H and m.shape[1] <= W: cands.append((a, fp, m))
        assert cands, f"la cara {it['id']} no entra en la hoja: partirla (Voronoi)"
        placed = False
        for s in sheets + [None]:
            if s is None: s = dict(occ=np.zeros((H, W)), items=[]); sheets.append(s)
            best = None
            for a, fp, m in cands:
                free = np.argwhere(fftconvolve(s['occ'], m[::-1, ::-1], mode='valid') < 0.5)
                if len(free):
                    y, x = free[0]
                    key = (y + m.shape[0], x)
                    if best is None or key < best[0]: best = (key, a, fp, m, y, x)
            if best:
                _, a, fp, m, y, x = best
                s['occ'][y:y+m.shape[0], x:x+m.shape[1]] += m
                it['place'] = (a, np.array([x*PX - fp.bounds[0], y*PX - fp.bounds[1]])); s['items'].append(it); placed = True
            if placed: break
    return sheets

def main(L=150.0, out='salida'):
    R = build(L); os.makedirs(out, exist_ok=True)
    V, F, C, faces = R['V'], R['F'], R['C'], R['faces']
    items = []
    for i, man in R['regs'].items():
        f = faces[i]; tm = tm_of(man)
        R1 = trimesh.geometry.align_vectors(f['n'], [0, 0, -1])[:3, :3]
        tm.apply_transform(mat(R1))
        q = (V[np.unique(F[f['tri']])] @ R1.T)
        box = np.array(shapely.MultiPoint(q[:, :2]).minimum_rotated_rectangle.exterior.coords)
        e = max((box[1]-box[0], box[2]-box[1]), key=np.linalg.norm)
        R2 = rz(-np.degrees(np.arctan2(e[1], e[0]))) @ R1
        tm = tm_of(man); tm.apply_transform(mat(R2))
        z0 = tm.vertices[:, 2].min(); tm.apply_translation([0, 0, -z0])
        items.append(dict(id=i, tm=tm, R=R2, z0=z0, fp=footprint(tm)))
    sheets = pack(items)
    W, H = A4; ox, oy = (W - SHEET[0]*mm)/2, (H - SHEET[1]*mm)/2
    pdf = canvas.Canvas(f'{out}/pelicula.pdf', pagesize=A4)
    stats = []
    for k, s in enumerate(sheets, 1):
        meshes = []
        pdf.setStrokeGray(0.6); pdf.setLineWidth(0.1*mm); pdf.rect(ox, oy, SHEET[0]*mm, SHEET[1]*mm)
        for cx, cy in ((0, 0), (SHEET[0], 0), (0, SHEET[1]), (SHEET[0], SHEET[1])):
            pdf.line(ox+(cx-4)*mm, oy+cy*mm, ox+(cx+4)*mm, oy+cy*mm); pdf.line(ox+cx*mm, oy+(cy-4)*mm, ox+cx*mm, oy+(cy+4)*mm)
        for it in s['items']:
            a, t = it['place']; tm = it['tm'].copy()
            tm.apply_transform(mat(rz(a), [t[0], t[1], 0])); meshes.append(tm)
            on = (np.abs(tm.triangles[:, :, 2]).max(1) < 1e-3)
            bed = unary_union([shapely.Polygon(tr[:, :2]).buffer(0.001) for tr in tm.triangles[on]])
            tris = []
            for ti in faces[it['id']]['tri']:
                p = V[F[ti]] @ it['R'].T; p = p @ rz(a).T + [t[0], t[1], 0]
                tris.append((p[:, :2], C[ti]))
            art = unary_union([shapely.Polygon(p).buffer(0.002) for p, _ in tris])
            stats.append(bed.difference(art.buffer(0.01)).area / bed.area)
            pdf.saveState(); path = pdf.beginPath()
            for g in getattr(bed.buffer(BLEED), 'geoms', [bed.buffer(BLEED)]):
                c = list(g.exterior.coords)
                path.moveTo(ox+c[0][0]*mm, oy+c[0][1]*mm)
                for x, y in c[1:]: path.lineTo(ox+x*mm, oy+y*mm)
                path.close()
            pdf.clipPath(path, stroke=0, fill=0)
            for pass_ in ('sangrado', 'relleno'):
                for p, col in tris:
                    pa = pdf.beginPath(); pa.moveTo(ox+p[0][0]*mm, oy+p[0][1]*mm)
                    for x, y in p[1:]: pa.lineTo(ox+x*mm, oy+y*mm)
                    pa.close(); pdf.setFillColorRGB(*col); pdf.setStrokeColorRGB(*col)
                    if pass_ == 'sangrado':
                        pdf.setLineWidth(2*BLEED*mm); pdf.setLineJoin(1); pdf.drawPath(pa, stroke=1, fill=0)
                    else:
                        pdf.setLineWidth(0.03*mm); pdf.drawPath(pa, stroke=1, fill=1)
            pdf.restoreState()
        pdf.showPage()
        trimesh.util.concatenate(meshes).export(f'{out}/hoja{k}.stl')
    pdf.save()
    # núcleo en dos mitades, apoyadas sobre el corte
    xm = (V[:, 0].max() + V[:, 0].min()) / 2
    over = []
    for name, half, d in zip(('der', 'izq'), R['core'].split_by_plane((1, 0, 0), xm), ((-1, 0, 0), (1, 0, 0))):
        tm = tm_of(half); comps, _ = components(tm.faces)
        tm = tm.submesh([comps[0]], append=True)
        tm.apply_transform(trimesh.geometry.align_vectors(d, [0, 0, -1])); tm.apply_translation(-tm.bounds[0])
        tm.export(f'{out}/nucleo_{name}.stl')
        bad = (tm.face_normals[:, 2] < -0.72) & (tm.triangles_center[:, 2] > 0.3)
        over.append((name, tm.extents.round(1).tolist(), round(float(tm.area_faces[bad].sum()), 1), tm.is_watertight, round(tm.volume/1000, 1)))
    print(f'L={L}: {len(items)} placas en {len(sheets)} hoja(s):', [[i["id"] for i in s["items"]] for s in sheets])
    print('superficie de placa sin dibujo (máx %):', round(100*max(stats), 3))
    print('mitades del núcleo (nombre, caja mm, voladizo >46° mm2, cerrada, cm3):', over)

if __name__ == '__main__':
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 150.0, sys.argv[2] if len(sys.argv) > 2 else 'salida')
