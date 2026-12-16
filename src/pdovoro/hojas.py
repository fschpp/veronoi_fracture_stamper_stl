"""T07: orientación de fragmentos y acomodo en hojas (de export.py de la referencia)."""
import numpy as np
import shapely
import trimesh
from scipy.signal import fftconvolve
from shapely import affinity
from shapely.ops import unary_union

from .errores import ErrorHoja
from .geom import mat, rz, tm_of
from .tipos import Hoja, Pieza

PX = 0.5            # resolución del acomodo, mm
ANCHO_ROTULO = 14


def _orientacion(V, F, cara):
    R1 = trimesh.geometry.align_vectors(cara.n, [0, 0, -1])[:3, :3]
    q = V[np.unique(F[cara.tri])] @ R1.T
    box = np.array(shapely.MultiPoint(q[:, :2]).minimum_rotated_rectangle.exterior.coords)
    e = max((box[1] - box[0], box[2] - box[1]), key=np.linalg.norm)
    return rz(-np.degrees(np.arctan2(e[1], e[0]))) @ R1


def orientar_fragmentos(R, F, fragmentos, p):
    por_id = {c.id: c for c in R.caras}
    giros, piezas = {}, []
    for fr in fragmentos:
        if fr.cara not in giros:
            giros[fr.cara] = _orientacion(R.V, F, por_id[fr.cara])
        R2 = giros[fr.cara]
        tm = tm_of(fr.man)
        tm.apply_transform(mat(R2))
        v = tm.vertices.copy()
        v[:, 2] = np.maximum(v[:, 2] - v[:, 2].min(), 0)
        tm.vertices = v
        caras2d = [shapely.Polygon(tm.vertices[f][:, :2]) for f in tm.faces]
        huella = unary_union([q.buffer(0.01) for q in caras2d if q.area > 1e-5]).buffer(p.sangrado)
        x0, y0 = huella.bounds[:2]
        fp = unary_union([huella, shapely.box(x0, y0 - p.zona_rotulo, x0 + ANCHO_ROTULO, y0)])
        piezas.append(Pieza(fr.id, fr.cara, tm, R2, fp, (x0, y0 - p.zona_rotulo + 1)))
    return piezas


def _mascara(poly):
    x0, y0, x1, y1 = poly.bounds
    xs = np.arange(x0 + PX / 2, x1 + PX / 2, PX)
    ys = np.arange(y0 + PX / 2, y1 + PX / 2, PX)
    gx, gy = np.meshgrid(xs, ys)
    return shapely.contains_xy(poly.buffer(PX * 0.7), gx, gy).astype(float)


def acomodar(piezas, p):
    W, H = int(p.hoja[0] / PX), int(p.hoja[1] / PX)
    hojas, ocupado = [], []
    for it in sorted(piezas, key=lambda d: -d.fp.area):
        cands = []
        for a in (0, 90, 180, 270):
            fp = affinity.rotate(it.fp, a, origin=(0, 0))
            m = _mascara(fp)
            if m.shape[0] <= H and m.shape[1] <= W:
                cands.append((a, fp, m))
        if not cands:
            raise ErrorHoja(f'la pieza {it.id} no entra en la hoja')
        for k in range(len(hojas) + 1):
            if k == len(hojas):
                hojas.append(Hoja(k + 1, []))
                ocupado.append(np.zeros((H, W)))
            mejor = None
            for a, fp, m in cands:
                libre = np.argwhere(fftconvolve(ocupado[k], m[::-1, ::-1], mode='valid') < 0.5)
                if len(libre):
                    y, x = libre[0]
                    clave = (y + m.shape[0], x)
                    if mejor is None or clave < mejor[0]:
                        mejor = (clave, a, fp, m, y, x)
            if mejor:
                _, a, fp, m, y, x = mejor
                ocupado[k][y:y + m.shape[0], x:x + m.shape[1]] += m
                it.giro = float(a)
                it.t = (float(x * PX - fp.bounds[0]), float(y * PX - fp.bounds[1]))
                hojas[k].piezas.append(it)
                break
    return hojas


def colocar(pieza):
    tm = pieza.tm.copy()
    tm.apply_transform(mat(rz(pieza.giro), [pieza.t[0], pieza.t[1], 0]))
    return tm


def huella_colocada(pieza):
    return affinity.translate(affinity.rotate(pieza.fp, pieza.giro, origin=(0, 0)), *pieza.t)


def arte_xy(pieza, V, F, tri):
    p3 = V[F[tri]] @ pieza.R.T
    return (p3 @ rz(pieza.giro).T + [pieza.t[0], pieza.t[1], 0])[..., :2]
