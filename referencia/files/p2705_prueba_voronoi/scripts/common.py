import numpy as np, collections, os
from pdo_reader import read_pdo
from PIL import Image, ImageDraw

def load(path=None):
    p = read_pdo(path or os.environ.get('PDO', 'P2705.pdo'))
    o = p.objects[0]
    V = np.array(o.vertices)
    F = np.array([[v[0] for v in f.verts] for f in o.faces])
    C = np.array([p.materials[f.mat].color2d[1:4] for f in o.faces])
    V = V[:, [0, 2, 1]] * [1, -1, 1]  # Y arriba -> Z arriba (rotación propia); frente en -Y
    return p, V, F, C

def render(V, F, C, yaw=0, pitch=0, size=(600, 1000), edges=None, pad=20):
    """vista ortográfica; yaw=0 mira hacia +Y (cámara en -Y), Z arriba"""
    a, b = np.radians(yaw), np.radians(pitch)
    Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    c = (V.max(0) + V.min(0)) / 2
    P = (V - c) @ Rz.T @ Rx.T
    W, H = size
    s = min((W - 2*pad) / np.ptp(P[:, 0]), (H - 2*pad) / np.ptp(P[:, 2]))
    X = P[:, 0]*s + W/2; Y = H/2 - P[:, 2]*s; D = P[:, 1]
    img = np.full((H, W, 3), 255, np.uint8); zb = np.full((H, W), np.inf)
    light = np.array([-.35, -.85, .4]); light /= np.linalg.norm(light)
    for fi, f in enumerate(F):
        q = P[f]; n = np.cross(q[1]-q[0], q[2]-q[0]); nn = np.linalg.norm(n)
        if nn < 1e-12: continue
        n /= nn
        sh = 0.45 + 0.55*abs(n @ light)
        x, y, d = X[f], Y[f], D[f]
        x0, x1 = max(int(x.min()), 0), min(int(np.ceil(x.max()))+1, W)
        y0, y1 = max(int(y.min()), 0), min(int(np.ceil(y.max()))+1, H)
        den = (y[1]-y[2])*(x[0]-x[2]) + (x[2]-x[1])*(y[0]-y[2])
        if x1 <= x0 or y1 <= y0 or abs(den) < 1e-9: continue
        gx, gy = np.meshgrid(np.arange(x0, x1)+.5, np.arange(y0, y1)+.5)
        l0 = ((y[1]-y[2])*(gx-x[2]) + (x[2]-x[1])*(gy-y[2]))/den
        l1 = ((y[2]-y[0])*(gx-x[2]) + (x[0]-x[2])*(gy-y[2]))/den
        l2 = 1-l0-l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        dd = l0*d[0]+l1*d[1]+l2*d[2]
        sub = zb[y0:y1, x0:x1]; m = inside & (dd < sub)
        sub[m] = dd[m]
        img[y0:y1, x0:x1][m] = np.clip(C[fi]*sh*255, 0, 255).astype(np.uint8)
    im = Image.fromarray(img)
    if edges:
        dr = ImageDraw.Draw(im)
        for i, j in edges:
            ts = np.linspace(0, 1, 200)
            for t0, t1 in zip(ts[:-1], ts[1:]):
                t = (t0+t1)/2
                px = X[i]*(1-t)+X[j]*t; py = Y[i]*(1-t)+Y[j]*t; pd = D[i]*(1-t)+D[j]*t
                xi, yi = int(px), int(py)
                if 0 <= xi < W and 0 <= yi < H and pd <= zb[yi, xi] + (np.ptp(P[:, 1])*0.012):
                    dr.line([X[i]*(1-t0)+X[j]*t0, Y[i]*(1-t0)+Y[j]*t0, X[i]*(1-t1)+X[j]*t1, Y[i]*(1-t1)+Y[j]*t1], fill=(25, 25, 25))
    return im

def montage(ims, gap=10):
    W = sum(i.width for i in ims) + gap*(len(ims)-1); H = max(i.height for i in ims)
    out = Image.new('RGB', (W, H), 'white'); x = 0
    for i in ims:
        out.paste(i, (x, 0)); x += i.width + gap
    return out
