#!/usr/bin/env python3
"""Lector de archivos Pepakura (.pdo, formatos 4, 5 y 6) y exportador a OBJ/MTL/PNG.

Port a Python 3 del importador de https://github.com/rodrigorc/papercraft
(GPL-3.0-or-later), basado a su vez en la especificación de dpethes/pdo-tools.
Uso:  python3 pdo_reader.py archivo.pdo carpeta_salida
Dependencias: Pillow.
"""
import io
import os
import struct
import sys
import zlib
from dataclasses import dataclass, field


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
    if r.u32() != 9999:
        raise ValueError("no se encontró la marca de fin: el archivo no se leyó bien")
    if r.f.read(1):
        raise ValueError("quedaron datos sin leer al final")
    return p


def export_obj(p, outdir):
    from PIL import Image

    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, "modelo.mtl"), "w") as mtl:
        for i, m in enumerate(p.materials):
            mtl.write(f"newmtl mat{i}\nKd {m.color2d[1]:.4f} {m.color2d[2]:.4f} {m.color2d[3]:.4f}\n")  # color2d = (brillo, R, G, B)
            if m.rgb:
                Image.frombytes("RGB", m.size, m.rgb).save(os.path.join(outdir, f"tex{i}.png"))
                mtl.write(f"map_Kd tex{i}.png\n")
    with open(os.path.join(outdir, "modelo.obj"), "w") as obj:
        obj.write("mtllib modelo.mtl\n")
        nv = nt = 0
        for o in p.objects:
            obj.write(f"o {o.name or 'objeto'}\n")
            for v in o.vertices:
                obj.write("v {:.9f} {:.9f} {:.9f}\n".format(*v))
            for f in o.faces:
                for _, _, (u, v), _ in f.verts:
                    obj.write(f"vt {u:.9f} {1 - v:.9f}\n")  # OBJ: v hacia arriba
                if f.mat < len(p.materials):
                    obj.write(f"usemtl mat{f.mat}\n")
                obj.write("f " + " ".join(f"{nv + vert[0] + 1}/{nt + k + 1}"
                                          for k, vert in enumerate(f.verts)) + "\n")
                nt += len(f.verts)
            nv += len(o.vertices)


if __name__ == "__main__":
    pdo = read_pdo(sys.argv[1])
    export_obj(pdo, sys.argv[2])
    print(f"formato {pdo.version} · {sum(len(o.faces) for o in pdo.objects)} caras · "
          f"{len(pdo.parts)} piezas de papel · {len(pdo.materials)} materiales")
