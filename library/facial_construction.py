"""CF-06A deterministic append-only GLB construction. Run from any directory."""
import hashlib
import json
from pathlib import Path
import numpy as np
import hybrid_master_body_eval as ev
import master_body as mb
from characterforge.meshops import GLB

ROOT = Path(__file__).resolve().parent
BODY = ROOT / 'hybrid-surface-refinement/C3-body.glb'
OUT = ROOT / 'facial-construction'
SPEC = json.loads((OUT / 'controls.json').read_text())
A = SPEC['authoring']
HASH = '851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d'


def selected(key):
    value, lo, hi = A[key]
    assert lo <= value <= hi
    return value


class Surface:
    """Orthographic frontmost intersection on the undisturbed head."""
    def __init__(self, p, f):
        tri = p[f]
        self.tri = tri[(tri[:, :, 1].min(1) > 1.1) & (tri[:, :, 2].max(1) > 0)]
        self.a, b, c = self.tri.transpose(1, 0, 2)
        self.u, self.v = b - self.a, c - self.a
        self.det = self.u[:, 0]*self.v[:, 1] - self.v[:, 0]*self.u[:, 1]

    def z(self, x, y):
        dx, dy = x-self.a[:, 0], y-self.a[:, 1]
        det = np.where(abs(self.det)>1e-12, self.det, np.nan)
        u = (dx*self.v[:, 1]-dy*self.v[:, 0])/det
        v = (dy*self.u[:, 0]-dx*self.u[:, 1])/det
        hit = (u >= -1e-8) & (v >= -1e-8) & (u+v <= 1+1e-8)
        return (self.a[:, 2]+u*self.u[:, 2]+v*self.v[:, 2])[hit].max()


def disk():
    angle = np.arange(20)*2*np.pi/20
    ring = np.column_stack((np.cos(angle), np.sin(angle)))
    faces = []
    for i in range(20):
        a, b = i+1, (i+1)%20+1
        faces.extend([(0,a,b),(a,a+20,b+20),(a,b+20,b)])
    return np.vstack(([0,0],ring*0.55,ring)), np.array(faces)


def shape(role, side, state, surface, uv):
    u, v = uv.T
    dome = 1-u*u-v*v
    x0 = side*selected('eye_spacing')/2
    lift = .0018 + .002*dome
    if role in ('eye','glint'):
        blink = float(state=='closed')
        gaze = (state=='left')-(state=='right')
        if role=='glint':
            u, v = -.22+.14*u, .38+.105*v
        radius = selected('eye_radius')
        x = x0+.016*gaze+radius*u
        y = A['eye_y'] + radius*selected('eye_aspect')*v*(1-blink)
        y += blink*(.004*v+.006*u*u-.006)
        lift = .0018+(.006-.005*blink)*(1-u*u-v*v)
        if role=='glint':
            lift += .0009-.006*blink
    elif role=='brow':
        x = side*.155+.039*u
        y = selected('brow_y')+selected('brow_arch')*(1-u*u)-side*.016*u+.006*v+.031*(state=='lift')
    else:
        width, curve, height = {'rest':(selected('mouth_half_width'),.026,.006),
                                'smile':(.079,.036,.012),'open':(.026,0,.028)}[state]
        x = width*u
        y = A['mouth_y']+curve*u*u+height*v
    return np.column_stack((x,y,[surface.z(i,j) for i,j in zip(x,y)]+lift))


def weights(name, controls):
    c = {k:float(np.clip(controls.get(k,0),*bounds)) for k,bounds in SPEC['channels'].items()}
    side = 'Left' if name.endswith('Left') else 'Right'
    if name.startswith(('eye','glint')):
        blink = c['blink'+side]
        return [blink,(1-blink)*max(0,c['gaze']),(1-blink)*max(0,-c['gaze'])]
    if name.startswith('brow'):
        return [c['brow'+side]]
    return [c['smile']*(1-c['open']),c['open']]


PRE = SPEC['presets']
KEYS = [(0,{}),(.65,PRE['happy']),(.9,PRE['happy']),(1.0,dict(PRE['happy'],blinkLeft=1,blinkRight=1)),
        (1.14,PRE['happy']),(1.8,PRE['surprise']),(2.15,dict(PRE['surprise'],gaze=1,blinkRight=1)),
        (2.6,{'gaze':-1}),(3.1,{})]


def build():
    raw = BODY.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==HASH
    g = GLB(raw)
    d = g.doc
    w = mb.Writer()
    w.data, w.views, w.accessors = g.data, d['bufferViews'], d['accessors']
    p,f,_,rig = ev.read_skinned(BODY)
    surface = Surface(p,f)
    origin = rig['joints']['Head']
    head = next(n for n in d['nodes'] if n['name']=='Head')
    uv, faces = disk()
    ind = w.add(faces.flatten(),'SCALAR',5123,34963)
    times = w.add(np.array([k[0] for k in KEYS])[:,None],'SCALAR',5126,minmax=True)
    anim = {'name':'Expression study','channels':[],'samplers':[]}
    d['animations'] = [anim]
    materials = {}
    for role in ('eye','glint','stitch'):
        srgb = np.array(A['srgb'][role])/255
        linear = np.where(srgb<=.04045,srgb/12.92,((srgb+.055)/1.055)**2.4)
        materials[role] = len(d['materials'])
        d['materials'].append({'name':role,'pbrMetallicRoughness':{'baseColorFactor':[*linear,1],'metallicFactor':0,'roughnessFactor':1}})
    for role in ('eye','glint','brow','mouth'):
        states = {'eye':['closed','left','right'],'glint':['closed','left','right'],'brow':['lift'],'mouth':['smile','open']}[role]
        for side in ([0] if role=='mouth' else [-1,1]):
            name = role+{0:'',-1:'Right',1:'Left'}[side]
            base = shape(role,side,'rest',surface,uv)-origin
            normal = mb.vertex_normals(base,faces)
            targets = []
            for state in states:
                dest = shape(role,side,state,surface,uv)-origin
                targets.append({'POSITION':w.add(dest-base,'VEC3',5126,34962,True),
                                'NORMAL':w.add(mb.vertex_normals(dest,faces)-normal,'VEC3',5126,34962)})
            prim = {'attributes':{'POSITION':w.add(base,'VEC3',5126,34962,True),'NORMAL':w.add(normal,'VEC3',5126,34962)},
                    'indices':ind,'material':materials.get(role,materials['stitch']),'targets':targets}
            node = len(d['nodes'])
            head['children'].append(node)
            d['nodes'].append({'name':name,'mesh':len(d['meshes'])})
            d['meshes'].append({'name':name,'weights':[0]*len(states),'extras':{'targetNames':states},'primitives':[prim]})
            values = np.array([weights(name,c) for _,c in KEYS])
            anim['channels'].append({'sampler':len(anim['samplers']),'target':{'node':node,'path':'weights'}})
            anim['samplers'].append({'input':times,'output':w.add(values.flatten(),'SCALAR',5126),'interpolation':'LINEAR'})
    return w.glb(d)


if __name__=='__main__':
    (OUT/'C3-face.glb').write_bytes(build())
