"""CF-08 Birdsong reconstruction: kit helpers, committed artifacts and preservation contracts."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import birdsong_kit as kit  # noqa: E402
import birdsong_reconstruction as br  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

OUT = ROOT / 'library/birdsong'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


class KitTests(unittest.TestCase):
    def test_raycast_and_closest_point_on_sphere(self):
        P, F = kit.ellipsoid(np.zeros(3), np.eye(3), (1, 1, 1), 16, 24)
        r = kit.raycast(np.zeros((3, 3)), np.eye(3), P[F])
        self.assertTrue(np.all(np.abs(r - 1) < 0.02))
        _, _, bc, d = kit.closest_points(np.array([[0, 2.0, 0], [0.3, 0, 0]]), P, F)
        self.assertAlmostEqual(d[0], 1.0, delta=0.02); self.assertAlmostEqual(d[1], 0.7, delta=0.02)
        self.assertTrue(np.allclose(bc.sum(1), 1))

    def test_tube_is_closed_and_outward(self):
        path = np.column_stack([np.linspace(0, 1, 12), np.zeros(12), np.zeros(12)])
        P, F = kit.tube(path, 0.1, 6)
        E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
        _, counts = np.unique(E, axis=0, return_counts=True)
        self.assertTrue(np.all(counts == 2))
        c = P.mean(0); vol = np.einsum('ij,ij->i', P[F[:, 0]] - c, np.cross(P[F[:, 1]] - c, P[F[:, 2]] - c)).sum()
        self.assertGreater(vol, 0)

    def test_top4_normalizes(self):
        W = kit.top4(np.array([[0.4, 0.3, 0.1, 0.1, 0.1, 0.0]]))
        self.assertEqual(int((W > 0).sum()), 4); self.assertAlmostEqual(float(W.sum()), 1.0)


class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = json.loads((OUT / 'manifest.json').read_text())

    def test_pins_and_hashes(self):
        self.assertEqual(sha(br.FACE_GLB), br.PINS['C3-face']); self.assertEqual(sha(br.BODY_GLB), br.PINS['C3-body'])
        self.assertEqual(sha(OUT / 'birdsong.glb'), self.m['assembled']['sha256'])
        self.assertEqual(sha(OUT / 'birdsong-eval.glb'), self.m['evaluation']['sha256'])
        for k, v in self.m['components'].items():
            self.assertEqual(sha(OUT / v['file']), v['sha256'], k)

    def test_c3_face_preserved_as_prefix(self):
        a, b = GLB(br.FACE_GLB.read_bytes()), GLB((OUT / 'birdsong.glb').read_bytes())
        self.assertEqual(bytes(b.data[:len(a.data)]), bytes(a.data))
        self.assertEqual(a.doc['animations'], b.doc['animations'])
        self.assertEqual(a.doc['meshes'][1:8], b.doc['meshes'][1:8])
        self.assertEqual(a.doc['skins'], b.doc['skins'])
        self.assertEqual(len(b.doc['animations']), 8)

    def test_budget(self):
        self.assertTrue(8000 <= self.m['assembled']['triangles'] <= 15000)
        self.assertLess(self.m['assembled']['bytes'], 2_500_000)

    def test_evaluation_mesh_weights(self):
        g = GLB((OUT / 'birdsong-eval.glb').read_bytes())
        self.assertEqual(len(g.doc['meshes'][0]['primitives']), 1)
        p = g.doc['meshes'][0]['primitives'][0]
        W = np.array(g.rows(p['attributes']['WEIGHTS_0'], 'VEC4', [5126]))
        self.assertTrue(np.allclose(W.sum(1), 1, atol=1e-6)); self.assertTrue((W >= 0).all())

    def test_components_standalone(self):
        for comp in br.COMPONENT_ORDER:
            g = GLB((OUT / 'components' / f'{comp}.glb').read_bytes())
            node = g.doc['nodes'][0]
            self.assertEqual(node['extras']['component'], comp)
            if comp in br.HEAD_COMPONENTS:
                self.assertEqual(node['extras']['attach'], 'Head'); self.assertNotIn('skins', g.doc)
            else:
                self.assertEqual(len(g.doc['skins'][0]['joints']), 24)

    def test_head_components_are_head_children(self):
        g = GLB((OUT / 'birdsong.glb').read_bytes()); d = g.doc
        head = next(n for n in d['nodes'] if n.get('name') == 'Head')
        names = {d['nodes'][i]['name'] for i in head['children']}
        self.assertTrue({'faceAccents', 'hair', 'glasses'} <= names)
        for n in d['nodes']:
            if n.get('name') in ('sweater', 'trousers', 'boots'):
                self.assertEqual(n['skin'], 0)


if __name__ == '__main__':
    unittest.main()
