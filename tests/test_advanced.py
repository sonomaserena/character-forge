import json
import struct
import tempfile
import unittest
from pathlib import Path
from characterforge.meshops import GLB, sha
from characterforge.advanced import execute, topology, patch, transfer, corrective, ik, closest
from test_meshops import fixture


def surface_fixture():
    g=GLB(fixture())
    p=g.doc['meshes'][0]['primitives'][0]
    p['indices']=g.append([(i,) for i in (0,1,2)],'SCALAR',5125,34963)
    points=[(.2,.2,.01),(.7,.1,.01),(.1,.7,.01),(.2,.2,.5)]
    off=len(g.data); g.data.extend(b''.join(struct.pack('<3f',*v) for v in points))
    vs=g.doc['bufferViews']; vs.append({'buffer':0,'byteOffset':off,'byteLength':48})
    acc=g.doc['accessors']; acc.append({'bufferView':len(vs)-1,'componentType':5126,'type':'VEC3','count':4})
    posid=len(acc)-1
    indices=g.append([(i,) for i in (0,1,2,0,2,3)],'SCALAR',5125,34963)
    g.doc['meshes'][0]['primitives'].append({'attributes':{'POSITION':posid},'indices':indices})
    return g


class Advanced(unittest.TestCase):
    def test_topology_labels(self):
        g=GLB(fixture()); r=topology(g,{'mesh':0,'primitive':0,'region_a':[0],'region_b':[2]})
        self.assertEqual(r['cross_region_faces'],[0]); self.assertEqual(r['zero_area_faces'],[1]); self.assertEqual(r['components'],[[0,1,2]])
        # Nearby donor and garment primitives remain separate indexed surfaces.
        g=surface_fixture(); self.assertEqual(topology(g,{'mesh':0,'primitive':1})['vertices'],4)

    def test_patch_and_protection(self):
        g=GLB(fixture()); plan={'mesh':0,'primitive':0,'remove_faces':[1],'max_changed_faces':1}
        with self.assertRaisesRegex(ValueError,'protected'): patch(g,dict(plan,protected_vertices=[0]))
        with self.assertRaisesRegex(ValueError,'boundary'): patch(g,plan)
        r=patch(g,dict(plan,allow_new_boundary=True)); self.assertTrue(r['vertex_order_preserved']); self.assertEqual(g.primitive(plan)[2],[(0,1,2)])

    def test_closest(self):
        d,b=closest((.2,.3,1),(0,0,0),(1,0,0),(0,1,0)); self.assertAlmostEqual(d,1); self.assertEqual(tuple(round(x,5) for x in b),(.5,.2,.3))
        d,b=closest((2,0,0),(0,0,0),(1,0,0),(0,1,0)); self.assertEqual((d,b),(1.,(0.,1.,0.)))

    def test_transfer_and_inpaint(self):
        g=surface_fixture(); donor_before=g.doc['meshes'][0]['primitives'][0]['attributes'].copy()
        plan={'mesh':0,'primitive':1,'donor_primitive':0,'donor_faces':[0],'max_distance':.05,'min_normal_dot':0.,'min_component_coverage':.5}
        r=transfer(g,plan); self.assertEqual((r['matched'],r['inpainted']),(3,1)); self.assertEqual(g.doc['meshes'][0]['primitives'][0]['attributes'],donor_before)
        p,_,_=g.primitive(plan); w=g.rows(p['attributes']['WEIGHTS_0'],'VEC4',[5126]); self.assertTrue(all(abs(sum(x)-1)<1e-6 for x in w))
        # Donor's joint 1 is at triangle corner B: vertex 1 has 0.7 of joint 1.
        j=g.rows(p['attributes']['JOINTS_0'],'VEC4',[5123]); self.assertAlmostEqual(sum(x for k,x in zip(j[1],w[1]) if k==1),.7,places=5)
        self.assertAlmostEqual(sum(x for k,x in zip(j[3],w[3]) if k==1),.15,places=5)
        with self.assertRaisesRegex(ValueError,'insufficient'): transfer(surface_fixture(),dict(plan,max_distance=.001))

    def test_corrective(self):
        g=GLB(fixture()); r=corrective(g,{'mesh':0,'primitive':0,'name':'bend','max_displacement':.2,'max_vertices':1,'deltas':{'1':{'skin_linear':[[2,0,0],[0,1,0],[0,0,1]],'posed_delta':[.2,0,0]}}})
        self.assertEqual(r['sparse_vertices'],1); g=GLB(g.encode()); p,_,_=g.primitive({'mesh':0,'primitive':0}); a=g.doc['accessors'][p['targets'][0]['POSITION']]; self.assertEqual(a['count'],3)
        v=g.doc['bufferViews'][a['sparse']['values']['bufferView']]; self.assertAlmostEqual(struct.unpack_from('<f',g.data,v['byteOffset'])[0],.1)
        self.assertEqual(g.doc['meshes'][0]['extras']['targetNames'],['bend'])
        with self.assertRaisesRegex(ValueError,'singular'): corrective(g,{'mesh':0,'primitive':0,'name':'bad','max_displacement':1,'max_vertices':1,'deltas':{'1':{'skin_linear':[[0,0,0],[0,1,0],[0,0,1]],'posed_delta':[1,0,0]}}})

    def test_full_sparse_bounds(self):
        g=GLB(fixture()); corrective(g,{'mesh':0,'primitive':0,'name':'shift','max_displacement':1,'max_vertices':3,'deltas':{str(i):[.1,.2,.3] for i in range(3)}})
        p,_,_=g.primitive({'mesh':0,'primitive':0}); a=g.doc['accessors'][p['targets'][0]['POSITION']]; self.assertEqual(a['min'],a['max']); self.assertGreater(a['min'][0],0)

    def test_ik(self):
        p={'root':[0,0,0],'target':[1,0,0],'pole':[0,1,0],'lengths':[1,1]}; r=ik(p); self.assertTrue(r['reachable']); self.assertAlmostEqual(r['joint'][1],3**.5/2); self.assertAlmostEqual(r['segment_lengths'][0],1)
        r=ik(dict(p,target=[3,0,0])); self.assertFalse(r['reachable']); self.assertAlmostEqual(r['target_error'],1)
        with self.assertRaisesRegex(ValueError,'undefined'): ik(dict(p,pole=[2,0,0]))

    def test_candidate_hash(self):
        with tempfile.TemporaryDirectory() as td:
            s=Path(td)/'source.glb'; o=Path(td)/'candidate.glb'; raw=fixture(); s.write_bytes(raw); p={'mesh':0,'primitive':0,'remove_faces':[1],'max_changed_faces':1,'allow_new_boundary':True}
            with self.assertRaisesRegex(ValueError,'SHA-256'): execute('patch-faces',p,s,'bad',o)
            r=execute('patch-faces',p,s,sha(raw),o); self.assertEqual(r['candidate_sha256'],sha(o.read_bytes())); self.assertEqual(s.read_bytes(),raw)
            with self.assertRaisesRegex(ValueError,'fresh'): execute('patch-faces',p,s,sha(raw),o)


if __name__=='__main__': unittest.main()
