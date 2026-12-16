import sys, numpy as np, pytest
sys.path.insert(0, 'referencia/files/p2705_prueba_voronoi/scripts')
from pdovoro.tipos import Modelo, Cara

def cubo_modelo(L=40.0):
    V = np.array([[x, y, z] for z in (0, L) for y in (0, L) for x in (0, L)], float)
    # índice = x + 2y + 4z; cuadriláteros antihorarios vistos desde fuera: abajo, arriba, frente(-Y), fondo(+Y), izq(-X), der(+X)
    Q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    cols = [(.8, .2, .2), (.2, .8, .2), (.2, .2, .8), (.9, .9, .2), (.8, .2, .8), (.2, .8, .8)]
    F, C = [], []
    for q, c in zip(Q, cols):
        F += [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]; C += [c, c]
    return Modelo(V, np.array(F), np.array(C), np.arange(6).repeat(2), None, {}, 1.0, 'cubo')

def modelo_p2705_normalizado():
    from pdo_reader import read_pdo              # el de referencia
    p = read_pdo('tests/fixtures/P2705.pdo'); o = p.objects[0]
    V = np.array(o.vertices)[:, [0, 2, 1]] * [1, -1, 1]
    F = np.array([[v[0] for v in f.verts] for f in o.faces])
    C = np.array([p.materials[f.mat].color2d[1:4] for f in o.faces])
    k = 500.0 / np.ptp(V, axis=0).max()
    return Modelo(V * k, F, C, np.array([f.mat for f in o.faces]), None, {}, k, 'P2705')

def placa(ancho=60.0, alto=40.0, t=3.0):
    # cara plana horizontal con normal +Z en z=0 y su región (caja de espesor t por debajo)
    import shapely.geometry as sg, manifold3d as m3
    poly = sg.box(0, 0, ancho, alto)
    cara = Cara(0, [], np.array([0., 0, 1]), np.zeros(3), np.array([1., 0, 0]), np.array([0., 1, 0]), poly, poly.area, min(ancho, alto))
    reg = m3.Manifold.cube((ancho, alto, t)).translate((0, 0, -t))
    return cara, reg


@pytest.fixture(name='cubo')
def _fx_cubo():
    return cubo_modelo()

@pytest.fixture(name='p2705')
def _fx_p2705():
    pytest.importorskip('pdo_reader', reason='falta referencia/files (archivo.7z)')
    return modelo_p2705_normalizado()

@pytest.fixture(name='placa')
def _fx_placa():
    return placa()
