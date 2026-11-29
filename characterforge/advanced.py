"""Offline topology patches, constrained surface transfer and corrective authoring."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import struct

from .meshops import GLB, degenerate, normalize, require, sha


def sub(a, b): return tuple(x-y for x, y in zip(a,b))
def add(a, b): return tuple(x+y for x, y in zip(a,b))
def mul(a, s): return tuple(x*s for x in a)
def dot(a, b): return sum(x*y for x,y in zip(a,b))
def cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a): return math.sqrt(dot(a,a))
def unit(a):
    n = norm(a)
    require(n > 1e-12, 'undefined direction')
    return mul(a,1/n)


def vec(v):
    require(len(v)==3 and all(math.isfinite(x) for x in v), 'expected finite 3-vector')
    return tuple(v)


def adjacency(n, faces):
    adj = [set() for _ in range(n)]
    for a,b,c in faces:
        for i,j in ((a,b),(b,c),(c,a)):
            if i != j:
                adj[i].add(j); adj[j].add(i)
    return adj


def components(adj):
    unseen = set(range(len(adj)))
    while unseen:
        stack = [min(unseen)]; unseen.remove(stack[0]); group = []
        while stack:
            i = stack.pop(); group.append(i)
            more = adj[i] & unseen; unseen -= more; stack.extend(sorted(more))
        yield sorted(group)


def edge_uses(faces):
    edges = defaultdict(list)
    for k,(a,b,c) in enumerate(faces):
        for i,j in ((a,b),(b,c),(c,a)):
            edges[tuple(sorted((i,j)))].append((k,i,j))
    return edges


def topology(g, plan):
    _,pos,faces = g.primitive(plan)
    groups = list(components(adjacency(len(pos),faces)))
    edges = edge_uses(faces)
    out = {'vertices':len(pos),'faces':len(faces),'components':groups,
           'boundary_edges':[list(e) for e,u in sorted(edges.items()) if len(u)==1],
           'nonmanifold_edges':[list(e) for e,u in sorted(edges.items()) if len(u)>2],
           'zero_area_faces':[i for i,f in enumerate(faces) if degenerate(pos,f)]}
    if 'region_a' in plan or 'region_b' in plan:
        a,b = set(plan['region_a']),set(plan['region_b'])
        require(a and b and not a&b and all(type(i) is int and 0<=i<len(pos) for i in a|b),'invalid disjoint region labels')
        out['cross_region_faces']=[i for i,f in enumerate(faces) if a.intersection(f) and b.intersection(f)]
    return out


def patch(g,plan):
    p,pos,faces = g.primitive(plan)
    remove = set(plan['remove_faces']); add_faces = [tuple(f) for f in plan.get('add_faces',[])]
    require(remove and all(type(i) is int and 0<=i<len(faces) for i in remove),'invalid removal IDs')
    require(type(plan['max_changed_faces']) is int and len(remove)+len(add_faces)<=plan['max_changed_faces'],'face budget exceeded')
    require(all(len(f)==3 and all(type(i) is int and 0<=i<len(pos) for i in f) and not degenerate(pos,f) for f in add_faces),'invalid cap triangles')
    require(all(not set(f)&set(plan.get('protected_vertices',[])) for f in [faces[i] for i in remove]+add_faces),'protected vertex touched')
    kept = [f for i,f in enumerate(faces) if i not in remove]
    existing = {tuple(sorted(f)) for f in kept}
    for f in add_faces:
        key=tuple(sorted(f)); require(key not in existing,'duplicate cap face'); existing.add(key)
    new = kept+add_faces
    require(new,'empty mesh')
    before,after=edge_uses(faces),edge_uses(new)
    touched={tuple(sorted((i,j))) for a,b,c in [faces[i] for i in remove]+add_faces for i,j in ((a,b),(b,c),(c,a))}
    for e in touched:
        uses=after.get(e,[])
        require(len(uses)<=2,'patch creates nonmanifold edge')
        require(len(uses)!=2 or uses[0][1:]==uses[1][1:][::-1],'patch creates inconsistent winding')
        require(len(uses)!=1 or len(before.get(e,[]))==1 or plan.get('allow_new_boundary') is True,'patch opens new boundary; provide cap or explicit permission')
    p['indices']=g.append([(i,) for f in new for i in f],'SCALAR',5125,34963)
    return {'removed_faces':sorted(remove),'added_faces':add_faces,'vertex_order_preserved':True,'new_boundary_edges':[list(e) for e in sorted(touched) if len(after.get(e,[]))==1 and len(before.get(e,[]))!=1]}


def closest(p,a,b,c):
    # Project to triangle plane, then consider each finite edge if outside.
    u,v,w=sub(b,a),sub(c,a),sub(p,a)
    uu,uv,vv=dot(u,u),dot(u,v),dot(v,v)
    det=uu*vv-uv*uv
    if det>1e-24:
        s=(dot(w,u)*vv-dot(w,v)*uv)/det; t=(dot(w,v)*uu-dot(w,u)*uv)/det
        if s>=0 and t>=0 and s+t<=1:
            q=add(a,add(mul(u,s),mul(v,t)))
            return dot(sub(p,q),sub(p,q)),(1-s-t,s,t)
    choices=[]
    for i,j in ((0,1),(1,2),(2,0)):
        vs=(a,b,c); d=sub(vs[j],vs[i]); dd=dot(d,d)
        t=max(0.,min(1.,dot(sub(p,vs[i]),d)/dd)) if dd else 0.
        q=add(vs[i],mul(d,t)); bary=[0.,0.,0.]; bary[i]=1-t; bary[j]=t
        choices.append((dot(sub(p,q),sub(p,q)),tuple(bary)))
    return min(choices)


class BVH:
    def __init__(self, records):
        self.lo=tuple(min(r[2][k] for r in records) for k in range(3))
        self.hi=tuple(max(r[3][k] for r in records) for k in range(3))
        self.children=[]; self.records=[]
        if len(records)<=8: self.records=records
        else:
            axis=max(range(3),key=lambda k:self.hi[k]-self.lo[k])
            records=sorted(records,key=lambda r:(r[2][axis]+r[3][axis],r[0])); m=len(records)//2
            self.children=[BVH(records[:m]),BVH(records[m:])]

    def distance(self,p):
        return sum(max(a-x,0,x-b)**2 for a,b,x in zip(self.lo,self.hi,p))

    def query(self,p,n,limit,min_dot,counter):
        best=None; stack=[self]
        while stack:
            node=stack.pop()
            if node.distance(p)>limit: continue
            stack.extend(sorted(node.children,key=lambda x:x.distance(p),reverse=True))
            for i,tri,lo,hi,normal in node.records:
                if dot(n,normal)<min_dot: continue
                counter[0]-=1; require(counter[0]>=0,'correspondence budget exceeded')
                d,bary=closest(p,*tri)
                if d<=limit and (best is None or (d,i)<best[:2]):
                    best=(d,i,bary); limit=d
        return best


def transfer(g,plan):
    # Independent primitives of a single skinned mesh share one coordinate frame and palette.
    p,pos,faces=g.primitive(plan); donor_id=plan['donor_primitive']
    require(type(donor_id) is int and donor_id!=plan['primitive'],'separate donor primitive required')
    d,dp,df=g.primitive({'mesh':plan['mesh'],'primitive':donor_id})
    skins={n.get('skin') for n in g.doc['nodes'] if n.get('mesh')==plan['mesh']}
    require(len(skins)==1 and None not in skins,'shared unambiguous skin required')
    palette=len(g.doc['skins'][skins.pop()]['joints']); require(0<palette<=65536,'invalid palette')
    for attrs in (p['attributes'],d['attributes']):
        require(not any(k.startswith(('JOINTS_','WEIGHTS_')) and k not in ('JOINTS_0','WEIGHTS_0') for k in attrs),'more than four influences unsupported')
    js=g.rows(d['attributes']['JOINTS_0'],'VEC4',[5121,5123]); ws=g.rows(d['attributes']['WEIGHTS_0'],'VEC4',[5126])
    require(len(js)==len(ws)==len(dp),'donor row mismatch')
    donor=[]
    for j,w in zip(js,ws):
        require(all(0<=k<palette for k in j) and abs(sum(w)-1)<1e-4 and all(math.isfinite(x) and x>=0 for x in w),'invalid donor weight')
        row=defaultdict(float)
        for k,x in zip(j,w): row[k]+=x
        donor.append(normalize(row))
    require('donor_faces' in plan,'explicit anatomically matched donor face IDs required')
    ids=set(plan['donor_faces']); require(ids and all(type(i) is int and 0<=i<len(df) for i in ids),'invalid donor face selection')
    records=[]
    for i in sorted(ids):
        tri=tuple(dp[j] for j in df[i]); n=cross(sub(tri[1],tri[0]),sub(tri[2],tri[0]))
        if norm(n)>1e-12: records.append((i,tri,tuple(min(v[k] for v in tri) for k in range(3)),tuple(max(v[k] for v in tri) for k in range(3)),unit(n)))
    require(records,'no nondegenerate donor faces'); tree=BVH(records)
    distance=float(plan['max_distance']); min_dot=float(plan['min_normal_dot'])
    require(math.isfinite(distance) and distance>0 and 0<=min_dot<=1,'invalid correspondence thresholds')
    budget=plan.get('max_triangle_tests',2_000_000); require(type(budget) is int and 0<budget<=10_000_000,'invalid work budget'); counter=[budget]
    normals=[(0.,0.,0.) for _ in pos]
    for a,b,c in faces:
        n=cross(sub(pos[b],pos[a]),sub(pos[c],pos[a]))
        for i in (a,b,c): normals[i]=add(normals[i],n)
    seeds={}; matches=[]
    for i,x in enumerate(pos):
        if norm(normals[i])<=1e-12: continue
        match=tree.query(x,unit(normals[i]),distance**2,min_dot,counter)
        if match is None: continue
        dist,f,bary=match; row=defaultdict(float)
        for v,s in zip(df[f],bary):
            for k,w in donor[v].items(): row[k]+=s*w
        seeds[i]=normalize(row); matches.append({'vertex':i,'donor_face':f,'distance':math.sqrt(dist)})
    adj=adjacency(len(pos),faces); weights=dict(seeds); coverage=[]
    min_coverage=float(plan['min_component_coverage']); require(0<min_coverage<=1,'invalid minimum coverage')
    for group in components(adj):
        anchors=[i for i in group if i in seeds]; ratio=len(anchors)/len(group)
        require(ratio>=min_coverage,'unseeded or insufficiently matched target component')
        coverage.append({'vertices':len(group),'matched':len(anchors)})
        mean=defaultdict(float)
        for i in anchors:
            for k,w in seeds[i].items(): mean[k]+=w/len(anchors)
        for i in group:
            if i not in seeds: weights[i]=dict(mean)
    free=sorted(set(range(len(pos)))-seeds.keys()); residual=0.
    for iteration in range(2000):
        update={}; residual=0.
        for i in free:
            row=defaultdict(float)
            for j in sorted(adj[i]):
                for k,w in weights[j].items(): row[k]+=w/len(adj[i])
            row=normalize(row); residual=max(residual,sum(abs(row.get(k,0)-weights[i].get(k,0)) for k in row.keys()|weights[i].keys())); update[i]=row
        weights.update(update)
        if residual<1e-6: break
    require(residual<1e-6,'inpainting did not converge')
    outj=[]; outw=[]; discarded=0.
    for i in range(len(pos)):
        top=sorted(weights[i].items(),key=lambda kv:(-kv[1],kv[0]))[:4]; discarded=max(discarded,max(0.,1-sum(w for _,w in top)))
        row=normalize(dict(top)); outj.append(tuple([k for k,_ in top]+[0]*(4-len(top)))); outw.append(tuple([row[k] for k,_ in top]+[0.]*(4-len(top))))
    require(discarded<=.05,'top-four truncation exceeds 5%')
    p['attributes']['JOINTS_0']=g.append(outj,'VEC4',5123,34962); p['attributes']['WEIGHTS_0']=g.append(outw,'VEC4',5126,34962)
    return {'matched':len(seeds),'inpainted':len(free),'coverage':coverage,'matches':matches,'triangle_tests':budget-counter[0],'iterations':iteration+1,'residual':residual,'max_discarded_weight':discarded,'method':'normal/distance-filtered barycentric seeds and graph-harmonic inpainting'}


def solve3(matrix,b):
    require(len(matrix)==3,'expected 3x3 matrix')
    a=[list(vec(r))+[v] for r,v in zip(matrix,vec(b))]
    scale=max(abs(v) for r in a for v in r[:3]); require(scale>0,'singular skin transform')
    for k in range(3):
        p=max(range(k,3),key=lambda i:abs(a[i][k])); require(abs(a[p][k])>1e-8*scale,'singular/ill-conditioned skin transform')
        a[k],a[p]=a[p],a[k]; a[k]=[v/a[k][k] for v in a[k]]
        for i in range(3):
            if i!=k:
                s=a[i][k]; a[i]=[x-s*y for x,y in zip(a[i],a[k])]
    return tuple(r[3] for r in a)


def corrective(g,plan):
    p,pos,_=g.primitive(plan); mesh=g.doc['meshes'][plan['mesh']]
    require(len(mesh['primitives'])==1,'single-primitive morph authoring only')
    nodes=[(i,n) for i,n in enumerate(g.doc['nodes']) if n.get('mesh')==plan['mesh']]; ids={i for i,_ in nodes}
    require(not any(c.get('target',{}).get('node') in ids and c['target'].get('path')=='weights' for a in g.doc.get('animations',[]) for c in a['channels']),'existing weight animation requires separate migration')
    targets=p.setdefault('targets',[]); extras=mesh.setdefault('extras',{}); names=extras.setdefault('targetNames',[])
    name=plan['name']; require(isinstance(name,str) and name.strip() and name not in names and len(names)==len(targets),'invalid name or existing unnamed targets')
    limit=float(plan['max_displacement']); require(math.isfinite(limit) and limit>0,'invalid displacement limit')
    rows=[]
    for k,v in plan['deltas'].items():
        i=int(k); require(str(i)==k and 0<=i<len(pos),'invalid vertex ID')
        d=solve3(v['skin_linear'],v['posed_delta']) if isinstance(v,dict) else vec(v)
        require(norm(d)<=limit and all(math.isfinite(x) for x in d),'displacement exceeds budget')
        if norm(d)>0: rows.append((i,d))
    require(rows,'empty corrective'); rows.sort(); require(type(plan['max_vertices']) is int and len(rows)<=plan['max_vertices'],'vertex budget exceeded')
    # Accessor bounds describe the actual float32 values, including implicit zeros only when present.
    rows=[(i,struct.unpack('<3f',struct.pack('<3f',*d))) for i,d in rows]
    bounds=[d for _,d in rows]+([(0.,0.,0.)] if len(rows)<len(pos) else [])
    def view(data):
        while len(g.data)%4: g.data.append(0)
        offset=len(g.data); g.data.extend(data); views=g.doc['bufferViews']; views.append({'buffer':0,'byteOffset':offset,'byteLength':len(data)}); return len(views)-1
    iv=view(b''.join(struct.pack('<I',i) for i,_ in rows)); vv=view(b''.join(struct.pack('<3f',*d) for _,d in rows))
    access=g.doc['accessors']; access.append({'componentType':5126,'type':'VEC3','count':len(pos),'min':[min(d[k] for d in bounds) for k in range(3)],'max':[max(d[k] for d in bounds) for k in range(3)],'sparse':{'count':len(rows),'indices':{'bufferView':iv,'componentType':5125},'values':{'bufferView':vv}}})
    for obj in [mesh]+[n for _,n in nodes]:
        if 'weights' in obj: require(len(obj['weights'])==len(targets),'morph weight count mismatch'); obj['weights'].append(0.)
    targets.append({'POSITION':len(access)-1}); names.append(name)
    return {'target':name,'sparse_vertices':len(rows),'driver':'not authored; runtime must explicitly drive target','max_displacement':max(norm(d) for _,d in rows)}


def ik(plan):
    root,target,pole=map(vec,(plan['root'],plan['target'],plan['pole'])); a,b=map(float,plan['lengths'])
    require(math.isfinite(a+b) and min(a,b)>0,'invalid segment lengths')
    delta=sub(target,root); d=norm(delta); axis=unit(delta)
    side=sub(sub(pole,root),mul(axis,dot(sub(pole,root),axis))); side=unit(side)
    reach=max(abs(a-b)+1e-10,min(a+b,d)); x=(a*a-b*b+reach*reach)/(2*reach); h=math.sqrt(max(0.,a*a-x*x))
    elbow=add(root,add(mul(axis,x),mul(side,h))); end=add(root,mul(axis,reach))
    return {'root':root,'joint':elbow,'end':end,'target_error':norm(sub(target,end)),'reachable':abs(d-reach)<1e-9,'segment_lengths':[norm(sub(elbow,root)),norm(sub(end,elbow))],'scope':'position proposal only; joint limits, rotations and runtime unverified'}


OPS={'patch-faces':patch,'transfer-weights':transfer,'add-corrective':corrective}


def execute(operation,plan,source=None,expected=None,output=None):
    if operation=='two-bone-ik': return {'status':'proposal','detail':ik(plan)}
    require(source is not None and expected is not None,'source and SHA-256 required'); raw=source.read_bytes(); require(sha(raw)==expected,'source SHA-256 mismatch'); g=GLB(raw)
    report={'operation':operation,'source_sha256':expected,'plan_sha256':sha(json.dumps(plan,sort_keys=True,allow_nan=False).encode())}
    if operation=='topology': return dict(report,status='inspected',detail=topology(g,plan))
    require(output is not None and output.resolve()!=source.resolve() and not output.exists(),'fresh candidate output required')
    detail=OPS[operation](g,plan); data=g.encode(); GLB(data)
    with output.open('xb') as f: f.write(data)
    return dict(report,status='candidate-unvalidated',detail=detail,candidate_sha256=sha(data),required_next='full client motion, export, runtime and visual validation')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('operation',choices=['topology','two-bone-ik',*OPS]); p.add_argument('--plan',type=Path,required=True); p.add_argument('--source',type=Path); p.add_argument('--sha256'); p.add_argument('--output',type=Path); a=p.parse_args()
    try:
        print(json.dumps(execute(a.operation,json.loads(a.plan.read_text()),a.source,a.sha256,a.output),sort_keys=True,allow_nan=False)); return 0
    except (ValueError,KeyError,IndexError,TypeError,OSError,struct.error,OverflowError) as e:
        print(json.dumps({'status':'refused','reason':str(e)})); return 4


if __name__=='__main__': raise SystemExit(main())
