"""T10: mapa de armado (dos vistas isométricas y tabla de caras)."""
import datetime

import numpy as np
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from .geom import rz


def _vista(c, m, R, caras, giro, cx, cy, escala):
    e = np.radians(30)
    inclinar = np.array([[1, 0, 0], [0, np.cos(e), -np.sin(e)], [0, np.sin(e), np.cos(e)]])
    q = (R.V - (R.V.max(0) + R.V.min(0)) / 2) @ (inclinar @ rz(giro)).T   # x derecha, z arriba, -y al observador
    tris = sorted(((q[m.F[t]], cara) for cara in caras for t in cara.tri), key=lambda d: -d[0][:, 1].mean())
    color = {c_.id: m.color[c_.tri].mean(0) for c_ in caras}
    for t, cara in tris:
        path = c.beginPath()
        path.moveTo(cx + t[0, 0] * escala, cy + t[0, 2] * escala)
        for p in t[1:]:
            path.lineTo(cx + p[0] * escala, cy + p[2] * escala)
        path.close()
        rgb = color[cara.id] if cara.incluida else (0.8, 0.8, 0.8)
        c.setFillColorRGB(*rgb)
        c.setStrokeColorRGB(*rgb)
        c.drawPath(path, fill=1, stroke=1)
    c.setFillGray(0)
    c.setFont('Helvetica', 7)
    mira = (inclinar @ rz(giro))[1]
    for cara in caras:
        if cara.incluida and cara.n @ mira < 0:          # solo ids de caras que miran al observador
            p = q[np.unique(m.F[cara.tri])].mean(0)
            c.drawCentredString(cx + p[0] * escala, cy + p[2] * escala, str(cara.id))


def escribir_mapa(hojas, caras, m, R, p, ruta):
    W, H = A4
    c = canvas.Canvas(ruta, pagesize=A4)
    pie = (f'{m.nombre}: {p.tamano_mm:g} mm, espesor {p.espesor:g}, holgura {p.holgura:g}, '
           f'semilla {p.semilla_azar} - {datetime.date.today().isoformat()}')
    lista = list(caras.values())
    escala = 110 * mm / np.linalg.norm(np.ptp(R.V, axis=0))
    for giro, cy in ((35, H * 0.72), (215, H * 0.28)):
        _vista(c, m, R, lista, giro, W / 2, cy, escala)
    filas = []
    for cara in sorted((x for x in lista if x.incluida), key=lambda x: x.id):
        piezas = sorted(((pz.id, h.numero) for h in hojas for pz in h.piezas if pz.cara == cara.id),
                        key=lambda d: int(d[0].split('.')[1]))
        filas.append((cara, piezas))
    c.setFont('Helvetica', 7)
    c.drawString(15 * mm, 8 * mm, pie)
    c.showPage()
    y = 0
    for cara, piezas in filas:
        # una línea por cada 6 fragmentos, como "id (hN)"
        lineas = [', '.join(f'{i} (h{h})' for i, h in piezas[k:k + 6]) for k in range(0, len(piezas), 6)] or ['-']
        if y < (15 + 5 * len(lineas)) * mm:
            if y:
                c.showPage()
            y = H - 20 * mm
            c.setFont('Helvetica', 7)
            c.drawString(15 * mm, 8 * mm, pie)
            c.drawString(15 * mm, y + 6 * mm, 'Cara   área cm2   ancho mm   fragmentos (hoja)')
        c.drawString(15 * mm, y, f'{cara.id}')
        c.drawString(27 * mm, y, f'{cara.area / 100:.1f}')
        c.drawString(43 * mm, y, f'{cara.ancho:.1f}')
        for linea in lineas:
            c.drawString(60 * mm, y, linea)
            y -= 5 * mm
    c.save()
