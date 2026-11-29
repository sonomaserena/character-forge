import json
import struct
import tempfile
import unittest
from pathlib import Path
from characterforge.meshops import GLB, stage, sha


def fixture():
    g = GLB.__new__(GLB)
    g.data = bytearray(struct.pack('<9f', 0,0,0, 1,0,0, 0,1,0))
    g.doc = {'asset': {'version': '2.0'}, 'buffers': [{}],
             'bufferViews': [{'buffer': 0, 'byteLength': 36}],
             'accessors': [{'bufferView': 0, 'componentType': 5126, 'count': 3, 'type': 'VEC3'}],
             'nodes': [{'mesh': 0, 'skin': 0}, {}, {}], 'skins': [{'joints': [1, 2]}]}
    i = g.append([(x,) for x in (0,1,2,0,0,1)], 'SCALAR', 5125, 34963)
    j = g.append([(0,0,0,0),(1,0,0,0),(0,0,0,0)], 'VEC4', 5123, 34962)
    w = g.append([(1.,0,0,0)] * 3, 'VEC4', 5126, 34962)
    g.doc['meshes'] = [{'primitives': [{'indices': i, 'attributes': {'POSITION': 0, 'JOINTS_0': j, 'WEIGHTS_0': w}}]}]
    return g.encode()


class Operations(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = Path(self.tmp.name) / 'source.glb'
        self.out = Path(self.tmp.name) / 'candidate.glb'
        self.raw = fixture()
        self.src.write_bytes(self.raw)
        self.plan = {'mesh': 0, 'primitive': 0}

    def tearDown(self):
        self.tmp.cleanup()

    def run_op(self, op, **plan):
        return stage(self.src, sha(self.raw), self.out, dict(self.plan, **plan), op)

    def test_clean_keeps_attributes_and_original(self):
        r = self.run_op('clean-degenerate', max_faces=1)
        g = GLB(self.out.read_bytes())
        p, pos, faces = g.primitive(self.plan)
        self.assertEqual(faces, [(0,1,2)])
        self.assertEqual(p['attributes'], GLB(self.raw).primitive(self.plan)[0]['attributes'])
        self.assertEqual(r['detail']['removed_face_ids'], [1])
        self.assertEqual(self.src.read_bytes(), self.raw)

    def test_reweight_preserves_outside_rows_and_geometry(self):
        r = self.run_op('reweight-region', vertices=[2], seeds={})
        g = GLB(self.out.read_bytes())
        p, pos, faces = g.primitive(self.plan)
        old = GLB(self.raw)
        oldp, oldpos, oldfaces = old.primitive(self.plan)
        self.assertEqual((pos,faces),(oldpos,oldfaces))
        for attr, enc in [('JOINTS_0',[5123]),('WEIGHTS_0',[5126])]:
            self.assertEqual(g.rows(p['attributes'][attr],'VEC4',enc)[:2],old.rows(oldp['attributes'][attr],'VEC4',enc)[:2])
        self.assertEqual(g.rows(p['attributes']['WEIGHTS_0'],'VEC4',[5126])[2],(.5,.5,0.,0.))
        self.assertEqual(r['status'],'candidate-unvalidated')

    def test_seed_and_unseeded(self):
        with self.assertRaisesRegex(ValueError,'unseeded'):
            self.run_op('reweight-region',vertices=[0,1,2],seeds={})
        self.assertFalse(self.out.exists())
        self.run_op('reweight-region',vertices=[0,1,2],seeds={'0':{'1':1}})
        g = GLB(self.out.read_bytes())
        p, _, _ = g.primitive(self.plan)
        self.assertTrue(all(row[0]==1 for row in g.rows(p['attributes']['JOINTS_0'],'VEC4',[5123])))

    def test_stale_hash_and_budget(self):
        with self.assertRaisesRegex(ValueError,'SHA-256'):
            stage(self.src,'bad',self.out,self.plan,'clean-degenerate')
        with self.assertRaisesRegex(ValueError,'budget'):
            self.run_op('clean-degenerate',max_faces=0)
        self.assertFalse(self.out.exists())

    def test_refuse_overwrite(self):
        self.out.write_bytes(b'protected')
        with self.assertRaisesRegex(ValueError,'new output'):
            self.run_op('clean-degenerate',max_faces=1)
        self.assertEqual(self.out.read_bytes(),b'protected')


if __name__ == '__main__':
    unittest.main()
