"""Read exported geometry and animation samplers, render comparisons and verify controls."""
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw
import facial_construction as face
import gltf_inspect
import master_body_eval as mbe
import render
from hybrid_surface_refinement import posed_normals

OUT = face.OUT
PATH = OUT/'C3-face.glb'
g = face.GLB(PATH.read_bytes())
doc = g.doc
source = face.GLB(face.BODY.read_bytes())
p,f,w,rig = face.ev.read_skinned(PATH)
origin = rig['joints']['Head']
s = face.Surface(p,f)
skeleton = mbe.Skeleton(rig)
head_id = face.mb.JOINTS.index('Head')
head_node = next(n for n in doc['nodes'] if n['name']=='Head')
parts = []


def rows(index):
    a = doc['accessors'][index]
    return np.array(g.rows(index,a['type'],[a['componentType']]))


def digest(data):
    return hashlib.sha256(data).hexdigest()


for node_id in head_node['children']:
    if 'mesh' not in doc['nodes'][node_id]:
        continue
    assert node_id in head_node['children']
    node = doc['nodes'][node_id]
    mesh = doc['meshes'][node['mesh']]
    prim = mesh['primitives'][0]
    base = rows(prim['attributes']['POSITION'])
    norm = rows(prim['attributes']['NORMAL'])
    delta = np.array([rows(t['POSITION']) for t in prim['targets']])
    dn = np.array([rows(t['NORMAL']) for t in prim['targets']])
    assert delta.shape == dn.shape == (len(mesh['weights']),*base.shape)
    assert np.isfinite(delta).all() and np.isfinite(dn).all()
    tris = rows(prim['indices']).reshape(-1,3)
    assert tris.min()>=0 and tris.max()<len(base)
    color = doc['materials'][prim['material']]['name']
    parts.append((node['name'],base,norm,delta,dn,tris,face.A['srgb'][color]))


def read_clips(glb):
    tracks = {}
    for clip in glb.doc['animations']:
        tracks[clip['name']] = by_part = {}
        for channel in clip['channels']:
            target = channel['target']
            node = glb.doc['nodes'][target['node']]
            mesh = glb.doc['meshes'][node['mesh']]
            samp = clip['samplers'][channel['sampler']]
            assert target['path'] == 'weights' and samp['interpolation'] == 'LINEAR'
            times = np.array(glb.rows(samp['input'], 'SCALAR', [5126])).flatten()
            keys = np.array(glb.rows(samp['output'], 'SCALAR', [5126])).reshape(len(times), len(mesh['weights']))
            assert times[0] == 0 and np.isfinite(times).all() and np.all(np.diff(times) > 0)
            assert np.all((keys >= 0) & (keys <= 1)) and np.all(keys.sum(axis=1) <= 1 + 1e-7)
            by_part[node['name']] = times, keys
        assert set(by_part) == {part[0] for part in parts}
    return tracks


clips = read_clips(g)


def model(controls, turns=None, time=None, clip='Expression study'):
    mat = skeleton.mats(turns or {})
    normals = rows(doc['meshes'][0]['primitives'][0]['attributes']['NORMAL'])
    meshes = [(mbe.skin(p,w,mat),f,face.A['srgb']['skin_preview'],posed_normals(normals,w,mat))]
    R,t = mat[head_id,:,:3], mat[head_id,:,3]
    for name,base,norm,delta,dn,tris,color in parts:
        if time is None:
            values = face.weights(name, controls)
        else:
            times, keys = clips[clip][name]
            values = [np.interp(time, times, track) for track in keys.T]
        xyz = origin+base+np.einsum('i,ijk->jk',values,delta)
        n = norm+np.einsum('i,ijk->jk',values,dn)
        meshes.append((xyz@R.T+t,tris,color,n@R.T))
    return meshes


def panel(controls,view='front',phone=False,turns=None,time=None,clip='Expression study'):
    meshes = model(controls,turns,time,clip)
    size = (132,192) if phone else (224,212)
    bounds = (0,.85,.94) if phone else (0,1.389,.325)
    if not phone:
        pos,tris,c,n = meshes[0]
        tris = tris[pos[tris,1].max(1)>1.05]
        meshes[0] = (pos,tris,c,n)
    return Image.fromarray(render.render(meshes,view,size,bounds)[0])


def sheet(cols, rowspec, path):
    canvas = Image.new('RGB',(224*len(cols),244*len(rowspec)), '#f4f1ec')
    draw = ImageDraw.Draw(canvas)
    for i,(label,controls) in enumerate(rowspec):
        for j,(title,view,phone) in enumerate(cols):
            img = panel(controls,view,phone)
            x,y = j*224,i*244
            canvas.paste(img,(x+(224-img.width)//2,y))
            draw.text((x+10,y+216),label+' / '+title,fill='#3a2b25')
    canvas.save(OUT/path)


def validate():
    assert face.build()==PATH.read_bytes()
    assert source.data==g.data[:len(source.data)]
    for k in ['accessors','bufferViews','meshes','materials','nodes']:
        for i,old in enumerate(source.doc[k]):
            new = doc[k][i].copy()
            if k=='nodes' and old['name']=='Head':
                assert new['children'][:len(old['children'])]==old['children']
                new['children']=old['children']
            assert new==old
    assert source.doc['skins']==doc['skins'] and source.doc['scenes']==doc['scenes']
    assert np.isfinite(w).all() and w.min()>=0 and np.allclose(w.sum(1),1)
    rest = model({})
    turn = {'Head':{'y':.48},'RightArm':{'z':-.7}}
    moved = model({},turn)
    R = skeleton.mats(turn)[head_id,:,:3]
    for a,b in zip(rest[1:],moved[1:]):
        assert np.allclose((a[0]-a[0][0])@R.T,b[0]-b[0][0])
    review = gltf_inspect.inspect_file(PATH,topology=False)
    landmarks = {}
    for name,x,y in [('eyeLeft',.139,1.367),('eyeRight',-.139,1.367),('browLeft',.155,1.495),
                     ('browRight',-.155,1.495),('mouth',0,1.218),('cheekLeft',.187,1.277),
                     ('cheekRight',-.187,1.277),('nose',0,1.312)]:
        tx = [1,0,(s.z(x+.001,y)-s.z(x-.001,y))/.002]
        ty = [0,1,(s.z(x,y+.001)-s.z(x,y-.001))/.002]
        n = np.cross(tx,ty)
        landmarks[name] = {'headLocal':(np.array([x,y,s.z(x,y)])-origin).tolist(),
                           'normal':(n/np.linalg.norm(n)).tolist(),'tangentX':(tx/np.linalg.norm(tx)).tolist()}
    return {'sha256':digest(PATH.read_bytes()),'body_sha256':face.HASH,'bytes':PATH.stat().st_size,
            'additional_bytes':PATH.stat().st_size-face.BODY.stat().st_size,'face_triangles':sum(len(m[1]) for m in rest[1:]),
            'total_triangles':sum(len(m[1]) for m in rest),'primitives_and_expected_single_pass_draws':len(rest),
            'texture_bytes':0,'skin_joints':len(doc['skins'][0]['joints']),'landmarks':landmarks,
            'clip_durations_seconds': {name: keys[-1][0] for name, keys in face.CLIPS.items()},
            'head_rest_origin':origin.tolist(),'checks':['repeatable export','original binary prefix and body descriptors identical',
            'normalized finite body weights','index bounds','morph lengths','sampler ranges','rigid head turn','gltf_inspect parsed'],
            'inspection':review}


if __name__=='__main__':
    (OUT/'validation.json').write_text(json.dumps(validate(),indent=2)+'\n')
    cols = [('front','front',False),('3/4','three-quarter',False),('profile','left',False),('phone','front',True)]
    sheet(cols,list(face.PRE.items()),'expressions.png')
    study = [('open',{}),('half',{'blinkLeft':.5,'blinkRight':.5}),('closed',{'blinkLeft':1,'blinkRight':1}),
             ('reopen',{}),('gaze +X',{'gaze':1}),('gaze -X',{'gaze':-1}),
             ('wink / smile',face.GENTLE_SMILE),('wink / closed',face.WINK),('wink / reopen',face.GENTLE_SMILE)]
    sheet(cols,study,'movement.png')
    gesture = panel(face.PRE['happy'],'three-quarter',True,{'Head':{'y':-.48},'RightArm':{'z':-.95},'RightForeArm':{'z':-.6}})
    gesture.save(OUT/'turn-and-gesture.png')
    frames = [panel({},time=t) for t in np.arange(0,4.801,.05)]
    frames[0].save(OUT/'expression-study.gif',save_all=True,append_images=frames[1:],duration=50,loop=0)
