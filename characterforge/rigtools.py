"""Native explicit-template binding and mapped rotation-only glTF animation transfer."""
import argparse
import json
import math
from pathlib import Path
import struct

from .advanced import dot, norm, sub, add, mul, vec
from .meshops import GLB, normalize, require, sha


def append(g,rows,kind,component=5126):
    count={'SCALAR':1,'VEC4':4,'MAT4':16}[kind]
    fmt='<'+count*{5126:'f',5123:'H'}[component]
    while len(g.data)%4: g.data.append(0)
    offset=len(g.data)
    for r in rows: g.data.extend(struct.pack(fmt,*r))
    views=g.doc['bufferViews']; views.append({'buffer':0,'byteOffset':offset,'byteLength':len(g.data)-offset})
    a={'bufferView':len(views)-1,'componentType':component,'count':len(rows),'type':kind}
    if kind=='SCALAR': a.update(min=[rows[0][0]],max=[rows[-1][0]])
    g.doc['accessors'].append(a); return len(g.doc['accessors'])-1


def identity(n):
    return ('matrix' not in n and n.get('translation',[0,0,0])==[0,0,0] and n.get('rotation',[0,0,0,1])==[0,0,0,1] and n.get('scale',[1,1,1])==[1,1,1])


def bind(g,plan):
    p,pos,_=g.primitive(plan); doc=g.doc; nodes=doc['nodes']
    require(not doc.get('skins') and not doc.get('animations') and len(doc['meshes'])==1 and len(doc['meshes'][0]['primitives'])==1,'requires single unrigged, unanimated mesh')
    mesh_nodes=[i for i,n in enumerate(nodes) if 'mesh' in n]
    require(len(mesh_nodes)==1,'requires one mesh node'); ni=mesh_nodes[0]
    require(identity(nodes[ni]) and not any(ni in n.get('children',[]) for n in nodes),'requires identity mesh transform and root scene node')
    scenes=[s for s in doc['scenes'] if ni in s.get('nodes',[])]; require(scenes,'mesh must be a scene root')
    require(not any(k.startswith(('JOINTS_','WEIGHTS_')) for k in p['attributes']),'existing skin attributes')
    specs=plan['bones']; require(1<=len(specs)<=256,'template must have 1–256 bones')
    names={}; bones=[]; root=None
    for i,b in enumerate(specs):
        name=b['name']; require(isinstance(name,str) and name.strip() and name not in names and not any(n.get('name')==name for n in nodes),'duplicate/invalid bone name')
        parent=b.get('parent'); head=vec(b['head']); tail=vec(b['tail']); deform=b.get('deform',True)
        require(type(deform) is bool,'deform must be boolean')
        if parent is None:
            require(root is None,'single root required'); root=i
        else: require(parent in names,'parents must precede children')
        radius=float(b.get('radius',0)); mask=set(b['vertices']) if 'vertices' in b else None
        if deform: require(norm(sub(tail,head))>1e-8 and math.isfinite(radius) and radius>0,'invalid deform segment/radius')
        require(mask is None or all(type(j) is int and 0<=j<len(pos) for j in mask),'invalid vertex mask')
        bones.append((name,parent,head,tail,deform,radius,mask)); names[name]=i
    require(root is not None,'root required')
    seeds={}
    for key,values in plan.get('seeds',{}).items():
        i=int(key); require(str(i)==key and 0<=i<len(pos) and 1<=len(values)<=4,'invalid seed')
        row={names[k]:float(v) for k,v in values.items()}; require(all(bones[j][4] and (bones[j][6] is None or i in bones[j][6]) for j in row),'seed uses excluded bone'); seeds[i]=normalize(row)
    outj=[]; outw=[]; dropped=0.; ownership=[0]*len(bones)
    for i,x in enumerate(pos):
        if i in seeds: row=seeds[i]
        else:
            row={}
            for j,(_,_,a,b,deform,radius,mask) in enumerate(bones):
                if not deform or (mask is not None and i not in mask): continue
                d=sub(b,a); t=max(0.,min(1.,dot(sub(x,a),d)/dot(d,d))); dist=norm(sub(x,add(a,mul(d,t))))
                if dist<radius: row[j]=(1-dist/radius)**2
            require(row,'uncovered vertex: '+str(i)); row=normalize(row)
        top=sorted(row.items(),key=lambda kv:(-kv[1],kv[0]))[:4]; dropped=max(dropped,max(0.,1-sum(w for _,w in top)))
        ownership[top[0][0]]+=1; row=normalize(dict(top)); outj.append(tuple([j for j,_ in top]+[0]*(4-len(top)))); outw.append(tuple([row[j] for j,_ in top]+[0.]*(4-len(top))))
    require(dropped<=.05,'top-four truncation exceeds 5%')
    base=len(nodes); matrices=[]
    for i,(name,parent,head,_,_,_,_) in enumerate(bones):
        local=head if parent is None else sub(head,bones[names[parent]][2]); nodes.append({'name':name,'translation':list(local)})
        if parent is not None: nodes[base+names[parent]].setdefault('children',[]).append(base+i)
        x,y,z=head; matrices.append((1.,0.,0.,0.,0.,1.,0.,0.,0.,0.,1.,0.,-x,-y,-z,1.))
    for scene in scenes: scene['nodes'].append(base+root)
    doc['skins']=[{'joints':list(range(base,base+len(bones))),'skeleton':base+root,'inverseBindMatrices':append(g,matrices,'MAT4')}]
    nodes[ni]['skin']=0; p['attributes']['JOINTS_0']=g.append(outj,'VEC4',5123,34962); p['attributes']['WEIGHTS_0']=g.append(outw,'VEC4',5126,34962)
    return {'bones':list(names),'dominant_vertices':dict(zip(names,ownership)),'seeded_vertices':len(seeds),'max_discarded_weight':dropped,'method':'explicit template, masked compact-support segment weights, identity rest rotations','scope':'no automatic joint discovery; visual and deformation validation required'}


def quat(v):
    require(len(v)==4 and all(math.isfinite(x) for x in v),'invalid quaternion'); n=norm(v)
    require(abs(n-1)<.002,'non-unit quaternion'); return mul(v,1/n)


def conj(q): return (-q[0],-q[1],-q[2],q[3])


def qmul(a,b):
    x,y,z,w=a; X,Y,Z,W=b
    return (w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z)


def bone_names(g):
    require(len(g.doc['skins'])==1,'requires exactly one skin')
    nodes=g.doc['nodes']; out={}
    for i in g.doc['skins'][0]['joints']:
        name=nodes[i].get('name'); require(isinstance(name,str) and name and name not in out,'joint names must be unique'); out[name]=i
    return out


def retarget(g,donor,plan):
    source_names=bone_names(donor); target_names=bone_names(g); sn=donor.doc['nodes']; tn=g.doc['nodes']
    mapping=plan['mapping']; require(mapping and all(k in source_names and v['target'] in target_names for k,v in mapping.items()),'unknown source/target joint')
    require(len({v['target'] for v in mapping.values()})==len(mapping),'mapping must be one-to-one')
    index=plan['source_animation']; require(type(index) is int and index>=0,'invalid animation index'); clip=donor.doc['animations'][index]
    name=plan['name']; require(isinstance(name,str) and name.strip() and not any(a.get('name')==name for a in g.doc.get('animations',[])),'duplicate/invalid clip name')
    ignores={tuple(v) for v in plan.get('ignore_channels',[])}; used_ignores=set(); mapped=set(); channels=[]; samplers=[]; keys=0
    limit=plan.get('max_keys',100000); require(type(limit) is int and 0<limit<=1000000,'invalid key budget')
    for ch in clip['channels']:
        target=ch['target']; si=target['node']; source_name=sn[si].get('name'); path=target['path']; pair=(source_name,path)
        if pair in ignores: used_ignores.add(pair); continue
        require(path=='rotation' and source_name in mapping and source_names[source_name]==si,'unsupported or unmapped channel; explicitly list omissions')
        require(source_name not in mapped,'duplicate source rotation channel'); mapped.add(source_name)
        spec=mapping[source_name]; ti=target_names[spec['target']]; require('matrix' not in sn[si] and 'matrix' not in tn[ti],'matrix-authored rest node unsupported')
        sr=quat(sn[si].get('rotation',[0,0,0,1])); tr=quat(tn[ti].get('rotation',[0,0,0,1])); basis=quat(spec['basis'])
        samp=clip['samplers'][ch['sampler']]; interpolation=samp.get('interpolation','LINEAR'); require(interpolation in ('LINEAR','STEP'),'only LINEAR or STEP rotations supported')
        time=donor.rows(samp['input'],'SCALAR',[5126]); values=donor.rows(samp['output'],'VEC4',[5126]); require(time and len(time)==len(values),'invalid key counts')
        require(all(math.isfinite(t[0]) and t[0]>=0 for t in time) and all(a[0]<b[0] for a,b in zip(time,time[1:])),'nonmonotonic key times')
        keys+=len(time); require(keys<=limit,'key budget exceeded'); out=[]
        for v in values:
            delta=qmul(conj(sr),quat(v)); q=quat(qmul(tr,qmul(qmul(basis,delta),conj(basis))))
            if out and dot(q,out[-1])<0: q=mul(q,-1)
            out.append(q)
        samplers.append({'input':append(g,time,'SCALAR'),'output':append(g,out,'VEC4'),'interpolation':interpolation}); channels.append({'sampler':len(samplers)-1,'target':{'node':ti,'path':'rotation'}})
    require(channels and mapped==set(mapping) and used_ignores==ignores,'empty clip, unused map or unused omission')
    g.doc.setdefault('animations',[]).append({'name':name,'samplers':samplers,'channels':channels})
    return {'clip':name,'rotation_channels':len(channels),'keys':keys,'mapped':sorted(mapped),'explicitly_omitted':sorted(used_ignores),'scope':'local rotation deltas only; no translation, scale, root motion, IK, contact or joint-limit correction'}


def execute(operation,source,digest,output,plan,donor=None,donor_digest=None):
    raw=source.read_bytes(); require(sha(raw)==digest,'source SHA-256 mismatch'); require(output.resolve()!=source.resolve() and not output.exists(),'fresh candidate output required'); g=GLB(raw)
    report={'operation':operation,'source_sha256':digest,'plan_sha256':sha(json.dumps(plan,sort_keys=True,allow_nan=False).encode())}
    if operation=='bind-template': detail=bind(g,plan)
    else:
        require(donor is not None and output.resolve()!=donor.resolve(),'separate donor and candidate required'); dr=donor.read_bytes(); require(sha(dr)==donor_digest,'donor SHA-256 mismatch'); detail=retarget(g,GLB(dr),plan); report['donor_sha256']=donor_digest
    data=g.encode(); GLB(data)
    with output.open('xb') as f: f.write(data)
    return dict(report,status='candidate-unvalidated',candidate_sha256=sha(data),detail=detail,required_next='full deformation, animation contact, export and runtime validation')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('operation',choices=['bind-template','retarget-rotations']); p.add_argument('--source',type=Path,required=True); p.add_argument('--sha256',required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--plan',type=Path,required=True); p.add_argument('--donor',type=Path); p.add_argument('--donor-sha256'); a=p.parse_args()
    try:
        print(json.dumps(execute(a.operation,a.source,a.sha256,a.output,json.loads(a.plan.read_text()),a.donor,a.donor_sha256),sort_keys=True,allow_nan=False)); return 0
    except (ValueError,KeyError,TypeError,IndexError,OSError,struct.error,OverflowError) as e:
        print(json.dumps({'status':'refused','reason':str(e)})); return 4


if __name__=='__main__': raise SystemExit(main())
