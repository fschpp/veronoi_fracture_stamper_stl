"""T06: arte de la película (colores planos y texturas UV)."""
import numpy as np
import shapely.geometry
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, distance_transform_edt
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader

def raster_cara(tris, uvs, tex, ppmm, sangrado=1.0):
    # tris: lista de (3,2) en mm de hoja; uvs: lista de (3,2) con v medido desde arriba; devuelve (imagen, x0, y1)
    P = np.vstack(tris)
    x0, y0 = P.min(0) - sangrado - .5
    x1, y1 = P.max(0) + sangrado + .5
    W, H = int(np.ceil((x1 - x0) * ppmm)), int(np.ceil((y1 - y0) * ppmm))
    can = Image.new('RGB', (W, H)); valido = np.zeros((H, W), bool); tw, th = tex.size
    for tri, uv in zip(tris, uvs):
        dst = np.c_[(tri[:, 0] - x0) * ppmm, (y1 - tri[:, 1]) * ppmm]
        src = np.c_[uv[:, 0] * tw, uv[:, 1] * th]
        bx0, by0 = np.maximum(np.floor(dst.min(0)).astype(int) - 1, 0)
        bx1, by1 = min(int(np.ceil(dst[:, 0].max())) + 2, W), min(int(np.ceil(dst[:, 1].max())) + 2, H)
        if bx1 <= bx0 or by1 <= by0:
            continue
        G = np.linalg.solve(np.c_[dst, np.ones(3)], src)          # src = [x y 1] @ G
        a, d = G[0]; b, e = G[1]; c0, f = G[2]
        coef = (a, b, a*bx0 + b*by0 + c0, d, e, d*bx0 + e*by0 + f)
        parche = tex.transform((bx1 - bx0, by1 - by0), Image.AFFINE, coef, resample=Image.BICUBIC)
        m = Image.new('L', (bx1 - bx0, by1 - by0), 0)
        ImageDraw.Draw(m).polygon([(x - bx0, y - by0) for x, y in dst], fill=255)
        can.paste(parche, (bx0, by0), m); valido[by0:by1, bx0:bx1] |= np.asarray(m) > 0
    arr = np.asarray(can)
    # los píxeles del contorno pueden muestrear fuera de la textura (negro): no usarlos como fuente
    nucleo = binary_erosion(valido, np.ones((3, 3)))
    if nucleo.any():
        valido = nucleo
    idx = distance_transform_edt(~valido, return_distances=False, return_indices=True)
    return Image.fromarray(arr[idx[0], idx[1]]), x0, y1

def _ruta(c, ox, oy, geom):
    path = c.beginPath()
    for g in getattr(geom, 'geoms', [geom]):
        pts = list(g.exterior.coords)
        path.moveTo(ox + pts[0][0]*mm, oy + pts[0][1]*mm)
        for x, y in pts[1:]:
            path.lineTo(ox + x*mm, oy + y*mm)
        path.close()
    return path

def dibujar_arte(c, ox, oy, clip, tris, color, mat, uv, texturas, sangrado=1.0, ppp=300):
    # c: canvas de reportlab; ox, oy: esquina inferior izquierda de la hoja, en puntos
    # clip: shapely en mm de hoja (base de la pieza + sangrado); tris: (k,3,2) mm de hoja, TODA la cara
    con_tex = {i for i in range(len(tris)) if uv is not None and int(mat[i]) in texturas}
    planos = [i for i in range(len(tris)) if i not in con_tex]
    if clip.is_empty:                  # pieza sin superficie en la cama: nada que dibujar
        return
    c.saveState(); c.clipPath(_ruta(c, ox, oy, clip), stroke=0, fill=0)
    for i in planos:                                     # 1) sangrado de los planos
        c.setStrokeColorRGB(*color[i]); c.setLineWidth(2*sangrado*mm); c.setLineJoin(1)
        c.drawPath(_ruta(c, ox, oy, shapely.geometry.Polygon(tris[i])), stroke=1, fill=0)
    ppmm = ppp / 25.4
    for m_ in sorted({int(mat[i]) for i in con_tex}):    # 2) texturas con su sangrado
        idx = [i for i in sorted(con_tex) if int(mat[i]) == m_]
        img, x0, y1 = raster_cara([tris[i] for i in idx], [uv[i] for i in idx], texturas[m_], ppmm, sangrado)
        W, H = img.size
        c.drawImage(ImageReader(img), ox + x0*mm, oy + (y1 - H/ppmm)*mm, W/ppmm*mm, H/ppmm*mm)
    for i in planos:                                     # 3) relleno de los planos
        c.setFillColorRGB(*color[i]); c.setStrokeColorRGB(*color[i]); c.setLineWidth(0.03*mm)
        c.drawPath(_ruta(c, ox, oy, shapely.geometry.Polygon(tris[i])), stroke=1, fill=1)
    c.restoreState()
