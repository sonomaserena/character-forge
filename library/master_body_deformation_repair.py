"""CF-07B: one regional weight trial, one correction; no geometry or rig edits.
Run: python library/master_body_deformation_repair.py --client PINNED_CHECKOUT
Outputs are exclusive-created. Use a fresh --out directory to reproduce.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'library')]
import hybrid_master_body as hb
import hybrid_master_body_eval as ev
import hybrid_surface_refinement as sr
import master_body as mb
import master_body_eval as me
import render
from characterforge.meshops import GLB, stage

BODY = ROOT/'library/hybrid-surface-refinement/C3-body.glb'
FACE = ROOT/'library/facial-construction/C3-face.glb'
PINS = ['851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d',
        'f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84']
REV = '4ef6a3095f365208345fa358f4ac4c450b7a6ae8'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p, x): p.write_text(json.dumps(x, indent=2, sort_keys=True)+'\n')

def plan(P,W,hip_power,wrist_power):
    # Actual support from C3's palette; never introduce cross-limb influences.
    hip=(W[:,16:].sum(1)>0)&(W[:,16:].sum(1)<1)&(P[:,2]>0)&(P[:,1]<.73)
    wrist=np.zeros(len(P),bool)
    for side in ('Left','Right'):
        h=W[:,mb.JI[side+'Hand']]
        wrist |= (h>0)&(h<1)&(W[:,mb.JI[side+'ForeArm']]>0)
    Q=W.copy()
    for mask,power in [(hip,hip_power),(wrist,wrist_power)]:
        q=Q[mask]**power; Q[mask]=q/q.sum(1,keepdims=True)
    ids=np.where(np.max(abs(Q-W),1)>1e-8)[0]
    return {'mesh':0,'primitive':0,'vertices':ids.tolist(),
            'seeds':{str(i):{str(j):float(v) for j,v in enumerate(Q[i]) if v>0} for i in ids}}, {
        'hip_power':hip_power,'wrist_power':wrist_power,'hip_mask_vertices':int(hip.sum()),
        'wrist_mask_vertices':int(wrist.sum()),'changed_rows':len(ids),'max_row_l1':float(abs(Q-W).sum(1).max()),
        'p95_changed_row_l1':float(np.percentile(abs(Q-W).sum(1)[ids],95)),
        'position_movement_max_m':0,'position_movement_p95_m':0,'geometry_deviation_m':0}

def measure(path,poses,samples):
    P,F,W,D=ev.read_skinned(path); sk=me.Skeleton(D)
    intersections={}
    for name,t in poses.items():
        intersections[name]=hb.self_intersections(me.skin(P,W,sk.mats(t)),F)['intersecting_pairs']
    collapse={}
    for label,pn,joint in ev.COLLAPSE+[('wrist','proxy: wrist flex','LeftHand'),('wrist','proxy: sip from a cup','RightHand')]:
        ring=np.where(np.linalg.norm(P-D['joints'][joint],axis=1)<.16)[0]
        M=sk.mats(poses[pn]); X=me.skin(P,W,M); jp=M[mb.JI[joint]]@np.append(D['joints'][joint],1)
        q=np.linalg.norm(X[ring]-jp,axis=1)/np.linalg.norm(P[ring]-D['joints'][joint],axis=1)
        collapse[label+' in '+pn]={'min_ratio':float(q.min()),'p5_ratio':float(np.percentile(q,5))}
    return {'sha256':sha(path),'bytes':path.stat().st_size,'triangles':len(F),'vertices':len(P),
        'topology':hb.topology(P,F),'local_suite':ev.suite_counts(P,F,W,D,samples),
        'wrist_proxies':ev.suite_counts(P,F,W,D,me.WRIST_PROXIES),'intersections':intersections,'collapse':collapse}

def verify(original,candidate):
    a,b=GLB(original.read_bytes()),GLB(candidate.read_bytes())
    # Existing binary data, including all face targets, samplers and inverse binds, are unchanged.
    assert a.data==b.data[:len(a.data)]
    for key in ('nodes','skins','animations','materials'):
        assert a.doc.get(key)==b.doc.get(key),key
    assert a.doc['meshes'][1:]==b.doc['meshes'][1:]
    pa,pb=[g.doc['meshes'][0]['primitives'][0] for g in (a,b)]
    assert pa['indices']==pb['indices']
    assert {k:v for k,v in pa['attributes'].items() if k not in ('JOINTS_0','WEIGHTS_0')}=={k:v for k,v in pb['attributes'].items() if k not in ('JOINTS_0','WEIGHTS_0')}
    A,_,W,_=ev.read_skinned(original); B,_,Q,_=ev.read_skinned(candidate)
    assert np.array_equal(A,B)
    assert np.all((W>0)==(Q>0)), 'independent support changed'
    assert np.max(abs(Q.sum(1)-1))<1e-6
    return {'original_binary_prefix_equal':True,'geometry_normals_indices_equal':True,'nodes_skin_inverse_binds_equal':True,
        'all_face_components_morphs_clips_equal':True,'influence_support_equal':True,'head_weights_equal':bool(np.array_equal(W[A[:,1]>=1.05],Q[A[:,1]>=1.05]))}

def meshes(path,turns):
    g=GLB(path.read_bytes()); d=g.doc; P,F,W,D=ev.read_skinned(path); M=me.Skeleton(D).mats(turns)
    def rows(i):
        a=d['accessors'][i]; return np.array(g.rows(i,a['type'],[a['componentType']]))
    N=rows(d['meshes'][0]['primitives'][0]['attributes']['NORMAL'])
    out=[(me.skin(P,W,M),F,sr.SKIN,sr.posed_normals(N,W,M))]
    origin=D['joints']['Head']; R,t=M[mb.JI['Head'],:,:3],M[mb.JI['Head'],:,3]
    colors=json.loads((ROOT/'library/facial-construction/controls.json').read_text())['authoring']['srgb']
    for node in d['nodes']:
        if 'mesh' not in node or node['mesh']==0: continue
        pr=d['meshes'][node['mesh']]['primitives'][0]
        out.append(((rows(pr['attributes']['POSITION'])+origin)@R.T+t,rows(pr['indices']).reshape(-1,3),colors[d['materials'][pr['material']]['name']],rows(pr['attributes']['NORMAL'])@R.T))
    return out

def comparisons(out,paths,poses):
    names=['rest','seated, hands on knees','looking over her glasses','knitting','raising a teacup','proxy: wrist twist']
    for pn in names:
        sheet=Image.new('RGB',(900,510),'#ddd'); draw=ImageDraw.Draw(sheet)
        for row,(label,path) in enumerate(paths.items()):
            model=meshes(path,poses[pn])
            for col,view in enumerate(('front','left','three-quarter')):
                img=render.render(model,view,(300,235),(0,.82,.98))[0]
                sheet.paste(Image.fromarray(img),(col*300,row*255+20));draw.text((col*300+5,row*255+4),label+' / '+pn+' / '+view,fill='black')
        sheet.save(out/(pn.replace(' ','-').replace(':','')+'.png'))

def conclusion(evidence, out):
    b,d=[evidence['stages'][k] for k in ('C3','D2')]
    for name in ('D1-rejected','D2'):
        face=out/(name+'-face.glb')
        evidence['stages'][name]['face_export']={'sha256':sha(face),'bytes':face.stat().st_size,'triangles':10420}
    evidence['verdict']={'retain':'C3','promote':False,'stop':'one trial and one correction exhausted',
        'failed_gate':'knee collapse regression and residual visible overlap',
        'knee_min_ratio_before':b['collapse']['knee in sit on bench']['min_ratio'],
        'knee_min_ratio_after':d['collapse']['knee in sit on bench']['min_ratio'],
        'mask_audit':'leg weight sum < 1 without tolerance also selects some lower-leg and foot rows; no third trial'}
    return evidence


def main():
    ap=argparse.ArgumentParser(__doc__);ap.add_argument('--client',type=Path,required=True);ap.add_argument('--out',type=Path,default=ROOT/'library/master-body-deformation-repair');a=ap.parse_args()
    assert subprocess.check_output(['git','-C',str(a.client),'rev-parse','HEAD'],text=True).strip()==REV
    assert [sha(BODY),sha(FACE)]==PINS
    a.out.mkdir(parents=True,exist_ok=True)
    sys.path[:0]=[str(a.client/'workshop'),str(a.client/'workshop/fixes')]
    import humanoid_check
    spec=humanoid_check.spec_for('birdsong');samples=me.samples(spec)
    poses={m['name']:m['pose'] for m in spec['motions']};poses.update(dict(me.WRIST_PROXIES));poses['rest']={}
    targeted={k:poses[k] for k in dict.fromkeys(ev.INTERSECTION_POSES+[x[0] for x in me.WRIST_PROXIES])}
    P,F,W,D=ev.read_skinned(BODY)
    evidence={'id':'cf07b-2026-11-30','base_commit':'b79fbef','client_revision':REV,'production_approved':False,'stages':{}}
    paths={'C3':BODY}
    for name,hp,wp in [('D1-rejected',1.4,1.15),('D2',.8,.85)]:
        pl,change=plan(P,W,hp,wp);save(a.out/(name+'-plan.json'),pl)
        for role,source in [('body',BODY),('face',FACE)]:
            dest=a.out/(name+'-'+role+'.glb'); stage(source,sha(source),dest,pl,'reweight-region')
            verify(source,dest)
        paths[name]=a.out/(name+'-body.glb')
        evidence['stages'][name]={'change':change,'preservation':verify(FACE,a.out/(name+'-face.glb'))}
    for name,path in paths.items():
        print('measuring',name,flush=True)
        result=measure(path,targeted,samples)
        run=subprocess.run([sys.executable,'-m','characterforge.candidate','--case',ev.CASE,'--client',str(a.client),'--candidate',str(path),'--sha256',sha(path)],cwd=ROOT,capture_output=True,text=True)
        rep=json.loads(run.stdout);save(a.out/(name+'-replay.json'),rep)
        result['replay']={'status':rep['status'],'exit_code':run.returncode,'report_id':rep['report_id'],'summary':rep['measurements']['summary'],'comparison':rep['comparison']}
        evidence['stages'].setdefault(name,{}).update(result)
        save(a.out/'evidence.json',evidence)
    conclusion(evidence,a.out)
    comparisons(a.out,{'C3':FACE,'D2':a.out/'D2-face.glb'},poses)
    save(a.out/'evidence.json',evidence)
    print(json.dumps({n:{k:r[k] for k in ['wrist_proxies','intersections','replay']} for n,r in evidence['stages'].items()},indent=2))
if __name__=='__main__':main()
