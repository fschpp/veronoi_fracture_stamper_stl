import os
"""Prueba C: fragmentos -> orientación -> acomodo en hojas -> PDF de película + 3MF por hoja (escritor propio) + verificación."""
import sys, time, os, zipfile, io, itertools
sys.path.insert(0, os.environ.get('SCRIPTS', 'referencia/files/p2705_prueba_voronoi/scripts'))
from protoB import *
import export as ex
from export import tm_of, mat, rz, footprint, mask_of, SHEET, BLEED
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4

LABEL_H = 4.0   # alto de la zona de rótulo bajo cada pieza (mm)

def save_3mf(path, objs):
    """objs: lista de (nombre, vértices Nx3, triángulos Mx3). 3MF mínimo, unidades mm, un <item> por objeto."""
    ns = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
    out = [f'<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="es" xmlns="{ns}"><metadata name="Application">pepakura-voronoi</metadata><resources>']
    for k, (name, V, F) in enumerate(objs, 1):
        out.append(f'<object id="{k}" type="model" name="{name}"><mesh><vertices>')
        out += [f'<vertex x="{x:.9g}" y="{y:.9g}" z="{z:.9g}"/>' for x, y, z in V]
        out.append('</vertices><triangles>')
        out += [f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in F]
        out.append('</triangles></mesh></object>')
    out.append('</resources><build>' + ''.join(f'<item objectid="{k}"/>' for k in range(1, len(objs)+1)) + '</build></model>')
    ct = '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>'
    rels = '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', ct); z.writestr('_rels/.rels', rels); z.writestr('3D/3dmodel.model', ''.join(out))

def load_3mf(path):
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(path); root = ET.fromstring(z.read('3D/3dmodel.model')); ns = {'m': root.tag.split('}')[0][1:]}
    res = []
    for o in root.iter('{%s}object' % ns['m']):
        V = np.array([[float(v.get(k)) for k in 'xyz'] for v in o.iter('{%s}vertex' % ns['m'])])
        F = np.array([[int(t.get(k)) for k in ('v1', 'v2', 'v3')] for t in o.iter('{%s}triangle' % ns['m'])])
        res.append((o.get('name'), V, F))
    return res

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'salida_prueba'; os.makedirs(out, exist_ok=True)
    V0, F0, C0, nt, log = repair(); faces0, _ = planar_faces(V0, F0)
    regions.VISIBLE = [i for i, f in enumerate(faces0) if f['n'][2] > -0.3]
    R = regions.build(150.0); V, F, C, faces = R['V'], R['F'], R['C'], R['faces']
    rng = np.random.default_rng(7); items = []; t0 = time.time()
    for i, reg in R['regs'].items():
        f = faces[i]; n, o, u, v = f['n'], f['o'], f['u'], f['v']
        cells, seeds = fracture_polygon(f['poly'], 25, 12, rng); fps = fragment_polys(f['poly'], cells, R['clear'])
        R1 = trimesh.geometry.align_vectors(n, [0, 0, -1])[:3, :3]
        q = V[np.unique(F[f['tri']])] @ R1.T
        box = np.array(shapely.MultiPoint(q[:, :2]).minimum_rotated_rectangle.exterior.coords)
        e = max((box[1]-box[0], box[2]-box[1]), key=np.linalg.norm)
        R2 = rz(-np.degrees(np.arctan2(e[1], e[0]))) @ R1
        k = 0
        for qpoly in fps:
            for part in (reg ^ extrude(qpoly, o, u, v, n, -R['t']-1, 1.0)).decompose():
                if part.volume() <= 1.0: continue
                k += 1; part = part.simplify(1e-4); tm = tm_of(part); tm.apply_transform(mat(R2)); tm.apply_translation([0, 0, -tm.vertices[:, 2].min()])
                fp = footprint(tm); x0, y0, x1, y1 = fp.bounds
                fpl = unary_union([fp, shapely.box(x0, y0 - LABEL_H, x0 + 14, y0)])   # zona de rótulo (queda fuera de la pieza)
                items.append(dict(id=f'{i}.{k}', face=i, tm=tm, R=R2, fp=fpl, label_xy=(x0, y0 - LABEL_H + 1)))
    print('fragmentos', len(items), '%.1fs' % (time.time()-t0))
    t0 = time.time(); sheets = ex.pack(items); print('acomodo %.1fs -> %d hojas' % (time.time()-t0, len(sheets)), [len(s['items']) for s in sheets])
    W, H = A4; ox, oy = (W - SHEET[0]*mm)/2, (H - SHEET[1]*mm)/2
    pdf = canvas.Canvas(f'{out}/pelicula.pdf', pagesize=A4); worst = 0
    for k, s in enumerate(sheets, 1):
        pdf.setStrokeGray(0.6); pdf.setLineWidth(0.1*mm); pdf.rect(ox, oy, SHEET[0]*mm, SHEET[1]*mm)
        for cx, cy in ((0, 0), (SHEET[0], 0), (0, SHEET[1]), (SHEET[0], SHEET[1])):
            pdf.line(ox+(cx-4)*mm, oy+cy*mm, ox+(cx+4)*mm, oy+cy*mm); pdf.line(ox+cx*mm, oy+(cy-4)*mm, ox+cx*mm, oy+(cy+4)*mm)
        objs = []
        for it in s['items']:
            a, t = it['place']; tm = it['tm'].copy(); tm.apply_transform(mat(rz(a), [t[0], t[1], 0]))
            objs.append((f"pieza_{it['id']}", tm.vertices, tm.faces))
            on = (np.abs(tm.triangles[:, :, 2]).max(1) < 1e-3)
            bed = unary_union([shapely.Polygon(tr[:, :2]).buffer(0.001) for tr in tm.triangles[on]])
            tris = []
            for ti in faces[it['face']]['tri']:
                p = V[F[ti]] @ it['R'].T; p = p @ rz(a).T + [t[0], t[1], 0]; tris.append((p[:, :2], C[ti]))
            art = unary_union([shapely.Polygon(p).buffer(0.002) for p, _ in tris])
            worst = max(worst, bed.difference(art.buffer(0.01)).area / bed.area)
            pdf.saveState(); path = pdf.beginPath()
            for g in getattr(bed.buffer(BLEED), 'geoms', [bed.buffer(BLEED)]):
                c = list(g.exterior.coords); path.moveTo(ox+c[0][0]*mm, oy+c[0][1]*mm)
                for x, y in c[1:]: path.lineTo(ox+x*mm, oy+y*mm)
                path.close()
            pdf.clipPath(path, stroke=0, fill=0)
            for pass_ in ('sangrado', 'relleno'):
                for p, col in tris:
                    pa = pdf.beginPath(); pa.moveTo(ox+p[0][0]*mm, oy+p[0][1]*mm)
                    for x, y in p[1:]: pa.lineTo(ox+x*mm, oy+y*mm)
                    pa.close(); pdf.setFillColorRGB(*col); pdf.setStrokeColorRGB(*col)
                    if pass_ == 'sangrado': pdf.setLineWidth(2*BLEED*mm); pdf.setLineJoin(1); pdf.drawPath(pa, stroke=1, fill=0)
                    else: pdf.setLineWidth(0.03*mm); pdf.drawPath(pa, stroke=1, fill=1)
            pdf.restoreState()
            lx, ly = it['label_xy']; ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
            # el rótulo se acomoda con la misma rotación 'a' del fragmento
            pdf.setFillGray(0); pdf.setFont('Helvetica', 5)
            P = np.array([lx, ly]) @ np.array([[ca, sa], [-sa, ca]]) + t   # rotación del punto
            pdf.saveState(); pdf.translate(ox+P[0]*mm, oy+P[1]*mm); pdf.rotate(a); pdf.drawString(0, 0, it['id']); pdf.restoreState()
        pdf.showPage()
        save_3mf(f'{out}/hoja{k}.3mf', objs)
    pdf.save()
    print('superficie de base sin dibujo (máx):', round(100*worst, 4), '%')
    # verificación independiente de los 3MF
    for k, s in enumerate(sheets, 1):
        objs = load_3mf(f'{out}/hoja{k}.3mf'); tms = [trimesh.Trimesh(V_, F_, process=False) for _, V_, F_ in objs]
        allv = np.vstack([t.vertices for t in tms])
        print(f'hoja{k}.3mf: {len(objs)} objetos, todos cerrados: {all(t.is_watertight for t in tms)}, volumen {sum(t.volume for t in tms)/1000:.1f} cm3, caja x {allv[:,0].min():.1f}..{allv[:,0].max():.1f} y {allv[:,1].min():.1f}..{allv[:,1].max():.1f} z {allv[:,2].min():.2f}..{allv[:,2].max():.1f} mm, {os.path.getsize(f"{out}/hoja{k}.3mf")//1024} KB')
