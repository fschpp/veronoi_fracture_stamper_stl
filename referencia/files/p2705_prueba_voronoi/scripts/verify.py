from regions import *
import itertools, sys
for L in [float(a) for a in sys.argv[1:]]:
    R = build(L)
    model, regs, core = R['model'], R['regs'], R['core']
    ov = sum((regs[a] ^ regs[b]).volume() for a, b in itertools.combinations(regs, 2))
    ovc = sum((regs[a] ^ core).volume() for a in regs)
    out = sum((r - model).volume() for r in regs.values())
    plates = sum(r.volume() for r in regs.values())
    print(f"L={L}: modelo {model.volume()/1000:.1f} cm3, placas {plates/1000:.1f}, núcleo {core.volume()/1000:.1f}, hueco sin llenar {(model.volume()-plates-core.volume())/1000:.2f} cm3")
    print(f"   solape placa-placa {ov:.3f} mm3, placa-núcleo {ovc:.3f}, fuera del modelo {out:.3f}")
    for i, r in regs.items():
        f = R['faces'][i]
        m = r.to_mesh64(); tm = trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts, process=False)
        on = np.abs((tm.triangles_center - f['o']) @ f['n']) < 1e-3
        area = tm.area_faces[on & (tm.face_normals @ f['n'] > .999)].sum()
        over = (tm.face_normals @ f['n'])                 # +1 = cara en la cama
        nb = (~on) & (tm.area_faces > 0.5)
        # orientada con n -> -Z, voladizo = pared que mira hacia la cama
        ang = np.degrees(np.arcsin(np.clip(over[nb], 0, 0.999))).max() if nb.any() else 0
        b = f['poly'].bounds
        lost = 1 - area/f['poly'].area
        print(f"   cara {i:2d}: {b[2]-b[0]:6.1f} x {b[3]-b[1]:5.1f} mm  vol {r.volume():8.0f}  cara exterior perdida {100*lost:5.1f}%  voladizo máx {ang:4.0f}°  trozos sueltos {[round(x,1) for x in R['raw'][i]['sueltos'] if x > 0.05]}")
    m = core.to_mesh64(); Vc = m.vert_properties[:, :3]; Fc = m.tri_verts.astype(int)
    from topo import components
    comps, _ = components(Fc)
    print('   trozos del núcleo (volumen mm3):', sorted([round(float(sum(np.dot(Vc[f[0]], np.cross(Vc[f[1]], Vc[f[2]])) for f in Fc[c])/6), 1) for c in comps], reverse=True)[:8], 'de', len(comps))
