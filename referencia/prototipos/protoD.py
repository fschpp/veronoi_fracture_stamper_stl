import os
"""Prueba D: muestreo de textura UV a 300 dpi por cara (triángulo a triángulo) + sangrado por 'pixel válido más cercano' + dibujo en el PDF con recorte."""
import sys, time
from protoB import *
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt
from reportlab.pdfgen import canvas as rl
from reportlab.lib.utils import ImageReader
from reportlab.lib.units import mm

PPMM = 300/25.4
os.makedirs('salida_prueba', exist_ok=True)

def raster_face(tris, uvs, tex, ppmm=PPMM, bleed=1.0, resample=Image.BICUBIC):
    """tris: [(3,2) mm]; uvs: [(3,2) u,v con v medido desde ARRIBA de la imagen (convención del PDO)]; devuelve (imagen RGB, x0, y1) con y1 = borde superior en mm."""
    allp = np.vstack(tris); x0, y0 = allp.min(0) - bleed - .5; x1, y1 = allp.max(0) + bleed + .5
    W, H = int(np.ceil((x1-x0)*ppmm)), int(np.ceil((y1-y0)*ppmm))
    can = Image.new('RGB', (W, H)); valid = np.zeros((H, W), bool); tw, th = tex.size
    for tri, uv in zip(tris, uvs):
        dst = np.c_[(tri[:, 0]-x0)*ppmm, (y1-tri[:, 1])*ppmm]; src = np.c_[uv[:, 0]*tw, uv[:, 1]*th]
        bx0, by0 = np.floor(dst.min(0)).astype(int) - 1; bx1, by1 = np.ceil(dst.max(0)).astype(int) + 2
        bx0, by0 = max(bx0, 0), max(by0, 0); bx1, by1 = min(bx1, W), min(by1, H)
        if bx1 <= bx0 or by1 <= by0: continue
        G = np.linalg.solve(np.c_[dst, np.ones(3)], src)                    # src = [x y 1] @ G
        a, d = G[0]; b, e = G[1]; c, f = G[2]
        coef = (a, b, a*bx0 + b*by0 + c, d, e, d*bx0 + e*by0 + f)
        patch = tex.transform((bx1-bx0, by1-by0), Image.AFFINE, coef, resample=resample)
        m = Image.new('L', (bx1-bx0, by1-by0), 0); ImageDraw.Draw(m).polygon([(x-bx0, y-by0) for x, y in dst], fill=255)
        can.paste(patch, (bx0, by0), m); valid[by0:by1, bx0:bx1] |= np.asarray(m) > 0
    arr = np.asarray(can)
    idx = distance_transform_edt(~valid, return_distances=False, return_indices=True)   # color del píxel válido más cercano = sangrado
    return Image.fromarray(arr[idx[0], idx[1]]), x0, y1

if __name__ == '__main__':
    V, F, C, nt, log = repair(); faces, lab = planar_faces(V, F); s = 150/np.ptp(V[:, 1])
    f = faces[11]
    # textura sintética con detalle fino y una 'F' asimétrica para ver orientación y espejado
    tex = Image.new('RGB', (512, 512)); d = ImageDraw.Draw(tex)
    for y in range(512):
        for x in range(0, 512, 8): d.rectangle([x, y, x+7, y], fill=(int(255*x/512), int(255*y/512), 120))
    d.rectangle([60, 60, 440, 440], outline=(0, 0, 0), width=6); d.line([0, 0, 512, 512], fill=(255, 255, 255), width=3)
    try: fnt = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 300)
    except Exception: fnt = ImageFont.load_default()
    d.text((140, 80), 'F', fill=(0, 0, 0), font=fnt)
    # UV sintéticas: proyección plana de la cara sobre la textura (v desde arriba)
    tris, uvs = [], []
    X = np.vstack([ (V[F[t]]-f['o']) @ np.c_[f['u'], f['v']] for t in f['tri']]) * s
    mn, mx = X.min(0), X.max(0)
    for t in f['tri']:
        p = (V[F[t]]-f['o']) @ np.c_[f['u'], f['v']] * s; tris.append(p)
        uvs.append(np.c_[(p[:, 0]-mn[0])/(mx[0]-mn[0]), 1-(p[:, 1]-mn[1])/(mx[1]-mn[1])])
    t0 = time.time(); img, x0, y1 = raster_face(tris, uvs, tex); print('raster cara 11: %.2fs, %dx%d px' % (time.time()-t0, *img.size))
    img.save('salida_prueba/cara11_raster.png')
    # PDF: imagen recortada a un fragmento (mitad izquierda de la cara + sangrado 1 mm)
    poly = shapely.Polygon(np.vstack([q for q in [np.array(f['poly'].exterior.coords)*s]]))
    frag = shapely.box(mn[0], mn[1], (mn[0]+mx[0])/2, mx[1])
    pdf = rl.Canvas('salida_prueba/textura_test.pdf', pagesize=(200*mm, 60*mm))
    pdf.saveState(); path = pdf.beginPath(); g = frag.buffer(1.0).exterior.coords
    path.moveTo(10*mm + (g[0][0]-mn[0])*mm, 10*mm + (g[0][1]-mn[1])*mm)
    for x, y in list(g)[1:]: path.lineTo(10*mm + (x-mn[0])*mm, 10*mm + (y-mn[1])*mm)
    path.close(); pdf.clipPath(path, stroke=0, fill=0)
    W, H = img.size; pdf.drawImage(ImageReader(img), 10*mm + (x0-mn[0])*mm, 10*mm + (y1 - H/PPMM - mn[1])*mm, W/PPMM*mm, H/PPMM*mm)
    pdf.restoreState(); pdf.showPage(); pdf.save()
    import os; print('PDF textura: %d KB' % (os.path.getsize('salida_prueba/textura_test.pdf')//1024))
