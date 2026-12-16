from dataclasses import dataclass, field
import numpy as np

@dataclass
class Modelo:
    V: np.ndarray              # (n,3) float64, Z arriba, unidades de trabajo (UT): mayor dimensión = 500
    F: np.ndarray              # (m,3) int64, antihorario visto desde fuera
    color: np.ndarray          # (m,3) float64 en 0..1 (Kd del material)
    mat: np.ndarray            # (m,) int64, índice de material (-1 = sin material, p. ej. tapas)
    uv: object = None          # None o (m,3,2) float64; v medido desde ARRIBA de la imagen
    texturas: dict = field(default_factory=dict)   # {material: PIL.Image RGB}
    escala_trabajo: float = 1.0                    # UT = original * escala_trabajo
    nombre: str = ''
    avisos: list = field(default_factory=list)

@dataclass
class Cara:
    id: int
    tri: list                  # índices de triángulo en Modelo.F
    n: np.ndarray              # (3,) normal exterior
    o: np.ndarray              # (3,) un punto del plano
    u: np.ndarray              # (3,) base del plano
    v: np.ndarray              # (3,) base del plano, u x v = n
    poly: object               # shapely Polygon en coordenadas (u,v)
    area: float
    ancho: float               # diámetro del círculo inscrito
    incluida: bool = True      # False = cara de la base: no se colorea ni se imprime
    convexa: bool = True

@dataclass
class Regiones:
    s: float                   # factor UT -> mm
    V: np.ndarray              # vértices en mm: (V - V.min(0)) * s
    caras: list                # copias de Cara con o y poly ya en mm
    regs: dict                 # {id de cara: manifold3d.Manifold}, en orden de área decreciente
    modelo: object             # Manifold del modelo completo
    nucleo: object = None      # Manifold o None

@dataclass
class Fragmento:
    id: str                    # 'cara.k' con k desde 1, p. ej. '11.3'
    cara: int
    man: object                # Manifold ya simplificado

@dataclass
class Pieza:
    id: str
    cara: int
    tm: object                 # trimesh.Trimesh boca abajo: cara exterior en z=0, z >= 0, sin colocar
    R: np.ndarray              # (3,3) rotación modelo (mm) -> cama
    fp: object                 # shapely: huella + sangrado + zona de rótulo, sin colocar
    rotulo_xy: tuple           # (x, y) del rótulo, sin colocar
    giro: float = 0.0          # grados; lo fija el acomodo
    t: tuple = (0.0, 0.0)      # traslación en la hoja (mm); la fija el acomodo

@dataclass
class Hoja:
    numero: int
    piezas: list
