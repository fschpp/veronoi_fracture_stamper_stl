"""T08: código de referencia del plan."""
import numpy as np, shapely
from shapely.ops import unary_union
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from .hojas import colocar, arte_xy
from .arte import dibujar_arte

def escribir_pelicula(hojas, m, R, caras, p, ruta):
    W, H = A4
    ox, oy = (W - p.hoja[0]*mm) / 2, (H - p.hoja[1]*mm) / 2
    c = canvas.Canvas(ruta, pagesize=A4)
    peor, avisos = 0.0, []
    for h in hojas:
        c.setStrokeGray(0.6); c.setLineWidth(0.1*mm); c.rect(ox, oy, p.hoja[0]*mm, p.hoja[1]*mm)
        for cx, cy in ((0, 0), (p.hoja[0], 0), (0, p.hoja[1]), (p.hoja[0], p.hoja[1])):   # cruces de registro
            c.line(ox + (cx-4)*mm, oy + cy*mm, ox + (cx+4)*mm, oy + cy*mm)
            c.line(ox + cx*mm, oy + (cy-4)*mm, ox + cx*mm, oy + (cy+4)*mm)
        for pz in h.piezas:
            tm = colocar(pz)
            en_base = np.abs(tm.triangles[:, :, 2]).max(1) < 1e-3
            base = unary_union([shapely.Polygon(t[:, :2]).buffer(0.001) for t in tm.triangles[en_base]])
            tri = caras[pz.cara].tri
            tris = arte_xy(pz, R.V, m.F, tri)
            arte = unary_union([shapely.Polygon(t).buffer(0.002) for t in tris])
            if base.is_empty or base.area == 0:      # pieza tapada por otra parte del modelo
                avisos.append(f'la pieza {pz.id} no tiene superficie en la cama: queda sin dibujo')
                sin = 0.0
            else:
                sin = base.difference(arte.buffer(0.01)).area / base.area
            peor = max(peor, sin)
            if sin > 0.001:
                avisos.append(f'la pieza {pz.id} tiene {100*sin:.2f} % de base sin dibujo')
            uv = None if m.uv is None else m.uv[tri]
            dibujar_arte(c, ox, oy, base.buffer(p.sangrado), tris, m.color[tri], m.mat[tri], uv, m.texturas, p.sangrado, p.ppp)
            ca, sa = np.cos(np.radians(pz.giro)), np.sin(np.radians(pz.giro))
            P = np.array(pz.rotulo_xy) @ np.array([[ca, sa], [-sa, ca]]) + np.array(pz.t)
            c.saveState(); c.translate(ox + P[0]*mm, oy + P[1]*mm); c.rotate(pz.giro)
            c.setFillGray(0); c.setFont('Helvetica', 5); c.drawString(0, 0, pz.id); c.restoreState()
        c.setFont('Helvetica', 6)
        c.drawString(ox, oy - 6*mm, f'Hoja {h.numero} de {len(hojas)} - imprimir al 100 %, sin ajustar a la página')
        c.showPage()
    c.save()
    return {'sin_dibujo_max': peor, 'avisos': avisos}
