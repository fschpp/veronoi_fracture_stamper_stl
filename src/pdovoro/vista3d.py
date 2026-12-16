"""Vista previa 3D del modelo (cámara ortográfica y orden de pintado), sin gi ni cairo."""
from dataclasses import dataclass

import numpy as np


@dataclass
class Camara:
    az: float = -55.0        # grados alrededor de Z
    el: float = 25.0         # grados sobre el horizonte
    zoom: float = 1.0
    pan: tuple = (0.0, 0.0)  # píxeles

    def copia(self):
        return Camara(self.az, self.el, self.zoom, tuple(self.pan))

    def ejes(self):
        """(derecha, arriba, hacia_la_camara) en coordenadas del modelo (Z arriba)."""
        a, e = np.radians(self.az), np.radians(self.el)
        d = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        r = np.cross(-d, [0.0, 0.0, 1.0])
        r /= np.linalg.norm(r)
        return r, np.cross(r, -d), d

    def orbitar(self, dx, dy):
        self.az -= dx * 0.4
        self.el = float(np.clip(self.el + dy * 0.4, -89.0, 89.0))


@dataclass
class Malla3D:
    V: np.ndarray            # (n,3)
    F: np.ndarray            # (m,3), antihorario visto desde fuera
    normales: np.ndarray     # (m,3) unitarias
    color: np.ndarray        # (m,3) 0..1
    mat: np.ndarray          # (m,)
    uv: object               # None o (m,3,2)
    con_tex: np.ndarray      # (m,) bool: se pinta con textura
    texturas: dict           # {material: PIL.Image}
    centro: np.ndarray
    diag: float
    invertida: bool = False


def preparar(modelo):
    """Copia ordenada del Modelo; corrige una orientación global invertida (volumen negativo)."""
    V, F = np.asarray(modelo.V, float), np.asarray(modelo.F, np.int64)
    uv = None if modelo.uv is None else np.asarray(modelo.uv, float)
    vol = np.einsum('ij,ij->i', V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]])).sum() / 6
    invertida = bool(vol < 0)
    if invertida:
        F = F[:, [0, 2, 1]]
        uv = None if uv is None else uv[:, [0, 2, 1]]
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    largo = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, largo, out=np.zeros_like(n), where=largo > 0)
    mat = np.asarray(modelo.mat, np.int64)
    if uv is None or not modelo.texturas:
        con_tex = np.zeros(len(F), bool)
    else:
        con_tex = np.isin(mat, list(modelo.texturas)) & np.isfinite(uv).all(axis=(1, 2))
    lo, hi = V.min(0), V.max(0)
    return Malla3D(V, F, n, np.asarray(modelo.color, float), mat, uv, con_tex, dict(modelo.texturas),
                   (lo + hi) / 2, float(max(np.linalg.norm(hi - lo), 1e-9)), invertida)


@dataclass
class Proyeccion:
    idx: np.ndarray          # triángulos visibles, de atrás hacia adelante
    P: np.ndarray            # (k,3,2) píxeles (Y hacia abajo), alineados con idx
    sombra: np.ndarray       # (k,) 0..1, alineado con idx


def proyectar(malla, cam, ancho, alto, doble_cara=False):
    r, arriba, d = cam.ejes()
    q = malla.V - malla.centro
    k = 0.9 * min(ancho, alto) / malla.diag * cam.zoom
    X = ancho / 2 + cam.pan[0] + k * (q @ r)
    Y = alto / 2 + cam.pan[1] - k * (q @ arriba)
    Z = q @ d                                           # mayor = más cerca de la cámara
    cos = malla.normales @ d
    visible = np.ones(len(malla.F), bool) if doble_cara else cos > 1e-6      # de canto no se ve
    idx = np.flatnonzero(visible)
    prof = Z[malla.F[idx]].mean(axis=1)
    idx = idx[np.argsort(prof, kind='stable')]
    P = np.stack([X[malla.F[idx]], Y[malla.F[idx]]], axis=-1)
    sombra = 0.35 + 0.65 * np.abs(cos[idx])
    return Proyeccion(idx, P, sombra)


def matrices_textura(malla, proy, tam_tex):
    """Afín pantalla -> píxel de textura por triángulo.

    Devuelve (ok, G): G[i] (3,2) con px = [x y 1] @ G[i]; ok marca los triángulos no degenerados.
    tam_tex: {material: (ancho, alto)}. La proyección es ortográfica, así que la afín es exacta.
    """
    k = len(proy.idx)
    ok, G = np.zeros(k, bool), np.zeros((k, 3, 2))
    sel = np.flatnonzero(malla.con_tex[proy.idx])
    if not len(sel):
        return ok, G
    uv = malla.uv[proy.idx[sel]].copy()
    tw = np.array([tam_tex[int(m)] for m in malla.mat[proy.idx[sel]]], float)   # (s,2)
    uv *= tw[:, None, :]                                                         # v medido desde arriba
    M = np.concatenate([proy.P[sel], np.ones((len(sel), 3, 1))], axis=2)
    bueno = np.abs(np.linalg.det(M)) > 1e-9
    G[sel[bueno]] = np.linalg.solve(M[bueno], uv[bueno])
    ok[sel[bueno]] = True
    lin = G[:, :2, :]                                   # parte lineal: cairo exige que sea invertible
    det = lin[:, 0, 0] * lin[:, 1, 1] - lin[:, 0, 1] * lin[:, 1, 0]
    ok &= np.isfinite(G).all(axis=(1, 2)) & (np.abs(det) > 1e-12)    # UV colapsados: se pintan planos
    return ok, G
