"""T09: código de referencia del plan."""
import os, zipfile, numpy as np, trimesh
import manifold3d as m3
from xml.sax.saxutils import quoteattr
from .geom import tm_of, mat, rz
from .registro import EN_CAMA, centro, malla, solidos_banda, solidos_marcas

NS = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
CT = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
      '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')

def repasar(V, F, tol=1e-4):
    g = m3.Manifold(m3.Mesh64(vert_properties=np.asarray(V, np.float64), tri_verts=np.asarray(F, np.uint64))).simplify(tol)
    m = g.to_mesh64()
    return m.vert_properties[:, :3].copy(), m.tri_verts.astype(int)

def estricta(V, F):
    t = trimesh.Trimesh(V, F, process=True)       # lo que haría un lector estricto
    return bool(t.is_watertight and t.is_winding_consistent and t.volume > 0)

def soldar(V, F, paso=1e-6):
    # colapsa aristas casi nulas que simplify no quita y que un lector funde al recargar
    _, i, inv = np.unique(np.round(V / paso), axis=0, return_index=True, return_inverse=True)
    F = inv.ravel()[F]
    return V[i], F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0])]

def separar(V, F, d=1e-5):
    # aristas pellizcadas: vértices distintos en el mismo punto; cada uno se corre hacia sus triángulos
    _, inv, n = np.unique(np.round(V / 1e-6), axis=0, return_inverse=True, return_counts=True)
    V = V.copy()
    for i in np.flatnonzero(n[inv.ravel()] > 1):
        dif = V[F[(F == i).any(1)]].reshape(-1, 3).mean(0) - V[i]
        V[i] += d * dif / (np.linalg.norm(dif) or 1)
    return V, F

def limpiar(V, F, tols=(1e-4, 1e-3, 1e-2)):
    # devuelve (V, F, tolerancia usada o None si ninguna dejó la malla cerrada)
    V = np.asarray(V, np.float64).copy(); V[:, 2] = np.clip(V[:, 2], 0, None)       # recortar z ANTES de limpiar
    for tol in tols:
        V2, F2 = repasar(V, F, tol)
        if estricta(V2, F2):
            return V2, F2, tol
    for tol in tols:
        V3, F3 = soldar(*repasar(V, F, tol))
        if estricta(V3, F3):
            return V3, F3, tol
    V3, F3 = separar(*repasar(V, F, tols[0]))
    if estricta(V3, F3):
        return V3, F3, tols[0]
    return V2, F2, None

def guardar_3mf(ruta, objetos):
    # objetos: lista de (nombre, vértices (n,3), triángulos (m,3)); unidades en mm
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<model unit="millimeter" xml:lang="es" xmlns="' + NS + '"><metadata name="Application">pdovoro</metadata><resources>']
    for k, (nombre, V, F) in enumerate(objetos, 1):
        out.append(f'<object id="{k}" type="model" name={quoteattr(nombre)}><mesh><vertices>')
        out += [f'<vertex x="{x:.17g}" y="{y:.17g}" z="{z:.17g}"/>' for x, y, z in V]
        out.append('</vertices><triangles>')
        out += [f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in F]
        out.append('</triangles></mesh></object>')
    out.append('</resources><build>' + ''.join(f'<item objectid="{k}"/>' for k in range(1, len(objetos) + 1)) + '</build></model>')
    with zipfile.ZipFile(ruta, 'w', zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in (('[Content_Types].xml', CT), ('_rels/.rels', RELS), ('3D/3dmodel.model', ''.join(out))):
            zi = zipfile.ZipInfo(nombre, date_time=(2026, 1, 1, 0, 0, 0)); zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, datos)

def verificar_3mf(ruta):
    g = trimesh.load(ruta, file_type='3mf').geometry
    malas = [n for n, m in g.items() if not (m.is_watertight and m.is_winding_consistent and m.volume > 0)]
    return {'objetos': len(g), 'malas': malas, 'volumen_cm3': float(sum(m.volume for m in g.values())) / 1000}

def _colocada(pz):
    tm = pz.tm.copy(); tm.apply_transform(mat(rz(pz.giro), [pz.t[0], pz.t[1], 0]))
    return tm

def exportar_hojas(hojas, carpeta):
    """Un 3MF por hoja, con todas las piezas en un solo objeto para moverlo de una vez."""
    rutas, avisos, posiciones = [], [], {}
    for h in hojas:
        Vs, Fs, base = [], [], 0
        for pz in h.piezas:
            tm = _colocada(pz)
            try:
                V, F, tol = limpiar(tm.vertices, tm.faces)
                if tol is None:
                    avisos.append(f'pieza {pz.id}: no quedó cerrada tras limpiar')
            except Exception:
                V, F = tm.vertices, tm.faces; avisos.append(f'pieza {pz.id}: manifold rechazó la malla')
            Vs.append(np.asarray(V) + [*EN_CAMA, 0]); Fs.append(np.asarray(F) + base); base += len(V)
        V, F = np.vstack(Vs), np.vstack(Fs)
        nombre = f'hoja{h.numero}.3mf'
        ruta = os.path.join(carpeta, nombre); guardar_3mf(ruta, [(f'hoja{h.numero}', V, F)])
        if verificar_3mf(ruta)['malas']:
            avisos.append(f'{nombre}: la malla tiene problemas')
        posiciones[nombre] = centro(V)
        rutas.append(ruta)
    return rutas, avisos, posiciones

def exportar_registro(carpeta):
    posiciones = {}
    for nombre, solidos in (('marcas.3mf', solidos_marcas()), ('banda.3mf', solidos_banda())):
        V, F = malla(solidos)
        guardar_3mf(os.path.join(carpeta, nombre), [(nombre[:-4], V, F)])
        posiciones[nombre] = centro(V)
    return posiciones

def exportar_nucleo(R, carpeta):
    if R.nucleo is None:
        return [], []
    xm = (R.V[:, 0].max() + R.V[:, 0].min()) / 2
    rutas, avisos = [], []
    for nombre, mitad, d in zip(('a', 'b'), R.nucleo.split_by_plane((1, 0, 0), xm), ((-1, 0, 0), (1, 0, 0))):
        mayor = sorted(mitad.decompose(), key=lambda q: -q.volume())[0]
        tm = tm_of(mayor); tm.apply_transform(trimesh.geometry.align_vectors(d, [0, 0, -1])); tm.apply_translation(-tm.bounds[0])
        V, F, tol = limpiar(tm.vertices, tm.faces)
        if tol is None:
            avisos.append(f'nucleo_{nombre}: no quedó cerrado tras limpiar')
        ruta = os.path.join(carpeta, f'nucleo_{nombre}.3mf'); guardar_3mf(ruta, [(f'nucleo_{nombre}', V, F)])
        if verificar_3mf(ruta)['malas']:
            avisos.append(f'nucleo_{nombre}.3mf con problemas')
        rutas.append(ruta)
    return rutas, avisos
