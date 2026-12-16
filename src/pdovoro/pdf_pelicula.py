"""T08: código de referencia del plan."""
import numpy as np, shapely
from shapely.ops import unary_union
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.lib.pagesizes import A4
from .hojas import colocar, arte_xy
from .arte import dibujar_arte
from .registro import CORTE, EN_PELICULA, cruces_en_pelicula

def escribir_pelicula(hojas, m, R, caras, p, ruta):
    W = A4[0]
    ox, oy = EN_PELICULA[0]*mm, EN_PELICULA[1]*mm
    c = canvas.Canvas(ruta, pagesize=A4)
    peor, avisos = 0.0, []
    for h in hojas:
        c.setStrokeGray(0); c.setLineWidth(0.25*mm)
        c.setDash(3*mm, 3*mm); c.line(0, CORTE*mm, W, CORTE*mm); c.setDash()      # línea de corte
        for cx, cy in cruces_en_pelicula():
            c.line((cx-5)*mm, cy*mm, (cx+5)*mm, cy*mm)
            c.line(cx*mm, (cy-5)*mm, cx*mm, (cy+5)*mm)
        c.setFillGray(0); c.setFont('Helvetica', 8)
        c.drawCentredString(W/2, (CORTE - 5)*mm, 'ARRIBA (tóner hacia el filamento)')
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
        c.drawString(ox, 4*mm, f'Hoja {h.numero} de {len(hojas)} - imprimir al 100 %, sin ajustar a la página')
        c.showPage()
    c.save()
    return {'sin_dibujo_max': peor, 'avisos': avisos}
