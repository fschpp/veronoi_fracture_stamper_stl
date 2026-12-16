"""T01: lector de Pepakura (.pdo, formatos 4, 5 y 6) y conversión a Modelo.

Lector: port a Python 3 del importador de https://github.com/rodrigorc/papercraft
(GPL-3.0-or-later), basado a su vez en la especificación de dpethes/pdo-tools.
SPDX-License-Identifier: GPL-3.0-or-later
"""
import io
import os
import struct
import zlib
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from .tipos import Modelo


class ErrorPDO(ValueError):
    pass


@dataclass
class Face:
    mat: int
    part: int
    normal: tuple
    verts: list  # (índice de vértice, (x2d, y2d), (u, v), tiene_solapa)


@dataclass
class Obj:
    name: str
    visible: bool
    vertices: list
    faces: list
    edges: list  # (cara1, cara2 | None, v1, v2, unidas_en_el_despliegue)


@dataclass
class Material:
    name: str
    color2d: tuple
    size: tuple = None
    rgb: bytes = None


@dataclass
class Pdo:
    version: int = 0
    assembled_height: float = 0.0
    objects: list = field(default_factory=list)
    materials: list = field(default_factory=list)
    unfold_scale: float = 1.0
    parts: list = field(default_factory=list)  # (índice de objeto, caja, nombre, líneas)
    page: tuple = (210.0, 297.0)
    margins: tuple = (0, 0)
    author: str = ""
    comment: str = ""


class _Reader:
    def __init__(self, data):
        self.f = io.BytesIO(data)
        self.shift = 0

    def raw(self, n):
        b = self.f.read(n)
        if len(b) != n:
            raise ValueError(f"archivo truncado en el byte {self.f.tell()}")
        return b

    def get(self, fmt):
        v = struct.unpack("<" + fmt, self.raw(struct.calcsize("<" + fmt)))
        return v[0] if len(v) == 1 else v

    def u32(self):
        return self.get("I")

    def f64(self):
        return self.get("d")

    def flag(self):
        return self.get("B") != 0

    def string(self):
        data = self.raw(self.u32())[:-1]
        data = bytes((c - self.shift) & 0xFF for c in data)
        for enc in ("utf-8", "shift_jis"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                pass
        return data.decode("latin-1")

    def texture(self):
        w, h, size = self.u32(), self.u32(), self.u32()
        return (w, h), zlib.decompress(self.raw(size))

    def bbox(self):
        return self.get("4d")


def read_pdo(path):
    with open(path, "rb") as fh:
        r = _Reader(fh.read())
    if r.raw(10) != b"version 3\n":
        raise ValueError("no es un .pdo (firma incorrecta)")
    p = Pdo(version=r.u32() & 0xFF)
    r.u32()  # mbcs
    r.u32()
    if p.version >= 5:
        r.string()  # programa
        r.shift = r.u32()
    r.string()  # locale
    r.string()  # codepage
    r.u32()  # bloqueo de textura
    if p.version >= 6:
        r.flag(), r.flag()
    r.string()  # clave
    if p.version >= 6:
        for _ in range(r.u32()):
            r.raw(8)
    elif p.version == 5:
        r.flag(), r.flag()
    p.assembled_height = r.f64()
    r.get("3d")  # origen

    for _ in range(r.u32()):
        name, visible = r.string(), r.flag()
        vertices = [r.get("3d") for _ in range(r.u32())]
        faces = []
        for _ in range(r.u32()):
            mat, part = r.u32(), r.u32()
            normal = r.get("3d")
            r.f64()
            verts = []
            for _ in range(r.u32()):
                i_v = r.u32()
                pos2d, uv = r.get("2d"), r.get("2d")
                flap = r.flag()
                r.get("3d")
                r.raw(24)
                verts.append((i_v, pos2d, uv, flap))
            faces.append(Face(mat, part, normal, verts))
        edges = []
        for _ in range(r.u32()):
            f1, f2, v1, v2 = r.u32(), r.u32(), r.u32(), r.u32()
            connected = r.get("H") != 0
            r.u32()
            edges.append((f1, None if f2 == 0xFFFFFFFF else f2, v1, v2, connected))
        p.objects.append(Obj(name, visible, vertices, faces, edges))

    for _ in range(r.u32()):
        name = r.string()
        r.raw(16 * 4)
        color2d = r.get("4f")
        m = Material(name, color2d)
        if r.flag():
            m.size, m.rgb = r.texture()
        p.materials.append(m)

    if r.flag():  # hay despliegue
        p.unfold_scale = r.f64()
        r.flag()
        r.bbox()
        for _ in range(r.u32()):
            i_obj, bb = r.u32(), r.bbox()
            name = r.string() if p.version >= 5 else ""
            lines = []
            for _ in range(r.u32()):
                hidden, kind = r.flag(), r.u32()
                r.raw(1)
                first = (r.u32(), r.u32())
                second = (r.u32(), r.u32()) if r.flag() else None
                lines.append((hidden, kind, first, second))
            p.parts.append((i_obj, bb, name, lines))
        for _ in range(r.u32()):  # textos
            r.bbox(), r.f64(), r.u32(), r.u32(), r.string()
            for _ in range(r.u32()):
                r.string()
        for _ in range(2):  # imágenes sueltas
            for _ in range(r.u32()):
                r.bbox(), r.texture()
    if p.version >= 6 and p.parts:
        for _ in range(r.u32()):
            for _ in range(r.u32()):
                r.u32()

    r.raw(4)
    r.flag()  # ocultar casi planas
    r.u32()
    r.flag()
    r.get("4I")
    page_type = r.u32()
    sizes = [(210, 297), (297, 420), (420, 594), (594, 841), (176, 250), (250, 353),
             (353, 500), (500, 707), (707, 1000), (215.9, 279.4), (215.9, 355.6)]
    if page_type == 11:
        page = r.get("2d")
    else:
        page = sizes[page_type] if page_type < len(sizes) else sizes[0]
    if r.u32() and page[1] > page[0]:
        page = (page[1], page[0])
    p.page = page
    p.margins = (r.u32(), r.u32())
    r.get("12d")
    r.flag()
    r.f64()
    if p.version >= 5:
        p.author, p.comment = r.string(), r.string()
    fin = r.f.read()
    # Algunos archivos traen, en lugar de 9999: un byte 0, la marca 9998 y 10 dobles
    variante = len(fin) == 85 and fin[:5] == b"\0" + struct.pack("<I", 9998)
    if fin != struct.pack("<I", 9999) and not variante:
        raise ValueError("no se encontró la marca de fin: el archivo no se leyó bien")
    return p


def leer_pdo(ruta) -> Pdo:
    try:
        return read_pdo(ruta)
    except EOFError as e:
        raise ErrorPDO('archivo truncado') from e
    except (ValueError, struct.error, zlib.error) as e:
        raise ErrorPDO(str(e)) from e


def cargar_modelo(ruta, arriba='+Y') -> Modelo:
    m = _a_modelo(leer_pdo(ruta), arriba)
    m.nombre = os.path.splitext(os.path.basename(ruta))[0]
    return m


def _fuera_de_hoja(pdo, o):
    """True si todas las partes del objeto están a la izquierda o por encima de la primera hoja."""
    cajas = [pdo.parts[f.part][1] for f in o.faces if 0 <= f.part < len(pdo.parts)]
    return bool(cajas) and len(cajas) == len(o.faces) and all(x + w <= 0 or y + h <= 0 for x, y, w, h in cajas)


def _a_modelo(pdo, arriba='+Y') -> Modelo:
    if arriba not in ('+Y', '+Z'):
        raise ErrorPDO(f"eje vertical no admitido: {arriba!r} (usar '+Y' o '+Z')")
    V, F, color, mat, uv, base = [], [], [], [], [], 0
    visibles = [o for o in pdo.objects if o.visible]
    apartados = [o for o in visibles if _fuera_de_hoja(pdo, o)]
    avisos = []
    if apartados and len(apartados) < len(visibles):
        n = sum(len(o.faces) for o in apartados)
        avisos.append(f'se omiten {len(apartados)} objetos desplegados fuera de las hojas ({n} caras)')
        visibles = [o for o in visibles if o not in apartados]
    for o in visibles:
        V += o.vertices
        for f in o.faces:
            c = pdo.materials[f.mat].color2d[1:4] if f.mat < len(pdo.materials) else (0.5, 0.5, 0.5)
            for k in range(1, len(f.verts) - 1):
                esquinas = (f.verts[0], f.verts[k], f.verts[k + 1])
                F.append([base + e[0] for e in esquinas])
                uv.append([e[2] for e in esquinas])
                color.append(c)
                mat.append(f.mat)
        base += len(o.vertices)
    if not F:
        raise ErrorPDO('el archivo no tiene caras visibles')
    V = np.array(V, np.float64)
    if arriba == '+Y':
        V = V[:, [0, 2, 1]] * [1, -1, 1]
    k = 500.0 / np.ptp(V, axis=0).max()
    texturas = {i: Image.frombytes('RGB', m.size, m.rgb) for i, m in enumerate(pdo.materials) if m.rgb}
    return Modelo(V * k, np.array(F, np.int64), np.array(color, float), np.array(mat, np.int64),
                  np.array(uv, float) if texturas else None, texturas, k, avisos=avisos)
