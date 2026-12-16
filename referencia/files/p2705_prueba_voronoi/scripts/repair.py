from common import *
from topo import weld
import mapbox_earcut as earcut

def boundary(F):
    d = {(f[k], f[(k+1) % 3]): i for i, f in enumerate(F) for k in range(3)}
    return {(a, b): i for (a, b), i in d.items() if (b, a) not in d}

def split_tjunctions(V, F, C, tol=0.05):
    F = [list(f) for f in F]; C = list(C); n = 0
    while True:
        bd = boundary(F); bv = sorted({v for e in bd for v in e}); done = True
        for (a, b), i in bd.items():
            ab = V[b]-V[a]; L2 = ab @ ab
            for w in bv:
                if w in F[i]: continue
                t = (V[w]-V[a]) @ ab / L2
                if 1e-3 < t < 1-1e-3 and np.linalg.norm(V[w]-V[a]-t*ab) < tol:
                    c = [v for v in F[i] if v not in (a, b)][0]
                    F[i] = [a, w, c]; F.append([w, b, c]); C.append(C[i]); n += 1; done = False
                    break
            if not done: break
        if done: return np.array(F), np.array(C), n

def loops_of(F):
    bd = list(boundary(F)); out = collections.defaultdict(list)
    for a, b in bd: out[b].append(a)          # recorrido invertido: orientación de la tapa
    loops = []
    while any(out.values()):
        s = next(k for k, v in out.items() if v); path = [s]
        while out[path[-1]]:
            nxt = out[path[-1]].pop()
            if nxt in path:
                j = path.index(nxt); loops.append(path[j:]); path = path[:j+1]
                if len(path) == 1 and not out[path[0]]: break
            else: path.append(nxt)
    return loops

def cap(V, loop):
    P = V[loop]; c = P.mean(0)
    _, s, vt = np.linalg.svd(P-c)
    if s[-1] < 0.05:                                   # hueco plano
        Q = (P-c) @ vt[:2].T
        t = earcut.triangulate_float64(Q, np.array([len(Q)], np.uint32)).reshape(-1, 3)
        area = lambda q: 0.5*np.sum(q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1])
        sg = np.sign(area(Q))
        return [[loop[i] for i in (tri if np.sign(area(Q[tri])) == sg else tri[::-1])] for tri in t], 'plano'
    # banda de rueda: dos arcos paralelos (x = mín y x = máx) que se cosen entre sí
    x = P[:, 0]; xm = (x.min()+x.max())/2; n = len(loop)
    start = next(i for i in range(n) if x[i] < xm and x[i-1] >= xm)
    order = [loop[(start+i) % n] for i in range(n)]
    L = [v for v in order if V[v][0] < xm]; R = [v for v in order if V[v][0] >= xm][::-1]
    assert len(L) == len(R), (len(L), len(R))
    tris = []
    for i in range(len(L)-1):
        tris += [[L[i], L[i+1], R[i+1]], [L[i], R[i+1], R[i]]]
    return tris, 'banda'

def repair():
    p, V, F, C = load()
    V, F = weld(V, F)
    F, C, nt = split_tjunctions(V, F, C)
    F = F.tolist(); C = list(C); log = []
    for loop in loops_of(F):
        tris, kind = cap(V, loop)
        log.append((kind, len(loop), len(tris)))
        F += tris; C += [np.array([0.34]*3)]*len(tris)
    return V, np.array(F), np.array(C), nt, log
