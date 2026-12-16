from common import *
import trimesh

def weld(V, F, tol=1e-4):
    key = np.round(V/tol).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return V[first], inv.ravel()[F]

def components(F):
    """componentes por arista compartida"""
    par = list(range(len(F)))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    E = collections.defaultdict(list)
    for i, f in enumerate(F):
        for k in range(3): E[tuple(sorted((f[k], f[(k+1)%3])))].append(i)
    for l in E.values():
        for j in l[1:]: par[find(j)] = find(l[0])
    g = collections.defaultdict(list)
    for i in range(len(F)): g[find(i)].append(i)
    return sorted(g.values(), key=len, reverse=True), E

if __name__ == '__main__':
    p, V0, F0, C = load()
    V, F = weld(V0, F0)
    print('vertices', len(V0), '->', len(V))
    deg = [i for i, f in enumerate(F) if len(set(f)) < 3 or np.linalg.norm(np.cross(V[f[1]]-V[f[0]], V[f[2]]-V[f[0]])) < 1e-6]
    print('degenerados', len(deg))
    dup = collections.Counter(tuple(sorted(f)) for f in F)
    print('triangulos duplicados (mismos 3 vertices)', sum(v-1 for v in dup.values() if v > 1))
    comps, E = components(F)
    print('componentes', len(comps))
    print('aristas', len(E), 'con 1 cara', sum(len(l) == 1 for l in E.values()), 'con >2', sum(len(l) > 2 for l in E.values()))
    for n, c in enumerate(comps):
        sub = F[c]
        ce = collections.Counter(tuple(sorted((f[k], f[(k+1)%3]))) for f in sub for k in range(3))
        b = sum(v == 1 for v in ce.values()); nm = sum(v > 2 for v in ce.values())
        P = V[np.unique(sub)]
        vol = sum(np.dot(V[f[0]], np.cross(V[f[1]], V[f[2]])) for f in sub)/6
        cols = collections.Counter(tuple((C[i]*255).astype(int)) for i in c)
        print(f'{n:3d} tri={len(c):4d} borde={b:3d} nomanif={nm:2d} vol={vol:11.1f} min={P.min(0).round(1)} dim={np.ptp(P,axis=0).round(1)} colores={len(cols)}')
