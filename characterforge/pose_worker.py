"""Localize Workshop's exact stretch and crush predicates on a named pose."""
import json
import math
from pathlib import Path
import sys


def area(p,t):
    a,b,c=(p[i] for i in t); u=[b[i]-a[i] for i in range(3)]; v=[c[i]-a[i] for i in range(3)]
    return math.sqrt((u[1]*v[2]-u[2]*v[1])**2+(u[2]*v[0]-u[0]*v[2])**2+(u[0]*v[1]-u[1]*v[0])**2)


def localize(pos,moved,tris):
    seen=set(); edges=[]; faces=[]
    for i,t in enumerate(tris):
        for a,b in ((t[0],t[1]),(t[1],t[2]),(t[2],t[0])):
            if (b,a) in seen: continue
            seen.add((a,b)); r=math.dist(pos[a],pos[b]); d=math.dist(moved[a],moved[b])
            if r>1e-5 and d>2*r: edges.append({'edge':[a,b],'face':i,'ratio':d/r,'rest':[pos[a],pos[b]],'posed':[moved[a],moved[b]]})
        r=area(pos,t); d=area(moved,t)
        if r>1e-9 and d<.1*r: faces.append({'face':i,'vertices':t,'ratio':d/r})
    return {'stretched':len(edges),'crushed':len(faces),'stretched_edges':edges,'crushed_faces':faces}


def main():
    data=json.load(sys.stdin); case=data['case']; model=Path(case['path']); sys.path.insert(0,str(Path('workshop').resolve()))
    import geometry
    import articulation
    if case['suite']=='button': spec=json.loads((model.parent/'spec.json').read_bytes())
    else:
        sys.path.insert(0,str(Path('workshop/fixes').resolve())); from humanoid_check import spec_for
        spec=spec_for(case['suite'])
    poses={m['name']:m['pose'] for m in spec['motions']}; result={}
    for name in data['poses']:
        if name not in poses: raise ValueError('unknown pose: '+name)
        pos,moved,tris,_=geometry.pose(str(model),articulation._norm(poses[name])); out=localize(pos,moved,tris)
        reference=geometry.deform(str(model),articulation._norm(poses[name]));
        if any(out[k]!=reference[k] for k in ('stretched','crushed')): raise ValueError('localization differs from Workshop counts')
        result[name]=out
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__=='__main__': main()
