from regions import *
from shapely.ops import unary_union
V,F,C,nt,log=repair(); faces,lab=planar_faces(V,F)
L0=np.ptp(V[:,1])
regs=[]
for i in VISIBLE:
    f=faces[i]; bycol=collections.defaultdict(list)
    for ti in f['tri']:
        P=V[F[ti]]-f['o']; q=shapely.Polygon(np.c_[P@f['u'],P@f['v']])
        if q.area>1e-4: bycol[tuple((C[ti]*255).astype(int))].append(q.buffer(1e-3,join_style='mitre'))
    for col,l in bycol.items():
        g=unary_union(l).buffer(-1e-3,join_style='mitre')
        for p in getattr(g,'geoms',[g]):
            if p.area>0.5:
                touches = p.distance(f['poly'].exterior)<0.05
                regs.append((i,col,p.area,2*p.area/p.length,touches))
print('colores',len({r[1] for r in regs}),'manchas de color',len(regs))
for L in (100,150,200):
    s=L/L0; w=np.array([r[3]*s for r in regs])
    print(L,'mm: ancho medio de mancha <0,42 mm:',int((w<0.42).sum()),'| <0,8:',int((w<0.8).sum()),'| mínimo',round(w.min(),2),'| mediana',round(float(np.median(w)),2))
print('colores por placa', {i:len({r[1] for r in regs if r[0]==i}) for i in VISIBLE})
# costado de cabina: desvío al unir las 3 caras
for g in ((5,14,7),(8,15,6)):
    P=V[np.unique(np.concatenate([F[faces[i]['tri']].ravel() for i in g]))]; c=P.mean(0); _,_,vt=np.linalg.svd(P-c)
    print(g,'desvío máx de un plano único a 150 mm:',round(float(np.abs((P-c)@vt[2]).max())*150/L0,2),'mm')
