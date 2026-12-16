import numpy as np, shapely, shapely.geometry, trimesh
import manifold3d as m3

def to_man(V, F):
    return m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, np.float64), tri_verts=np.asarray(F, np.uint64)))

def tm_of(man):
    m = man.to_mesh64()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts.astype(int), process=False)

def extrude(poly, o, u, v, n, z0, z1):
    # polígono en coordenadas (u,v) extruido a lo largo de n entre z0 y z1, con origen en o
    poly = shapely.geometry.polygon.orient(poly, 1.0)
    rings = [np.array(poly.exterior.coords)[:-1]] + [np.array(r.coords)[:-1] for r in poly.interiors]
    cs = m3.CrossSection([r.tolist() for r in rings])
    s = m3.Manifold.extrude(cs, z1 - z0).translate((0, 0, z0))
    return s.transform(np.column_stack([u, v, n, o]).tolist())

def mat(R3, t=(0, 0, 0)):
    M = np.eye(4); M[:3, :3] = R3; M[:3, 3] = t
    return M

def rz(a):                                   # a en grados
    a = np.radians(a)
    return np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
