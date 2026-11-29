"""Offline tests for the CF-04 master-body generator (numpy only; no client checkout needed)."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import master_body as mb  # noqa: E402
import master_body_eval as ev  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

CLIENT_PARENTS = {  # recovered from pinned resident-birdsong-p model.glb at Astral Bloom 4ef6a30
    'Hips': None, 'Spine02': 'Hips', 'Spine01': 'Spine02', 'Spine': 'Spine01', 'neck': 'Spine', 'Head': 'neck', 'head_end': 'Head', 'headfront': 'Head',
    'LeftShoulder': 'Spine', 'LeftArm': 'LeftShoulder', 'LeftForeArm': 'LeftArm', 'LeftHand': 'LeftForeArm',
    'RightShoulder': 'Spine', 'RightArm': 'RightShoulder', 'RightForeArm': 'RightArm', 'RightHand': 'RightForeArm',
    'LeftUpLeg': 'Hips', 'LeftLeg': 'LeftUpLeg', 'LeftFoot': 'LeftLeg', 'LeftToeBase': 'LeftFoot',
    'RightUpLeg': 'Hips', 'RightLeg': 'RightUpLeg', 'RightFoot': 'RightLeg', 'RightToeBase': 'RightFoot'}


class MasterBody(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.par = copy.deepcopy(mb.DEFAULT)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name)
        cls.D, cls.body, cls.garments, cls.ranges, cls.bind, cls.bdoc, cls.ibm, _ = mb.generate(cls.par, cls.out / 'a')

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_deterministic_bytes(self):
        mb.generate(copy.deepcopy(mb.DEFAULT), self.out / 'b')
        for name in ('body-unrigged.glb', 'body.glb'):
            self.assertEqual((self.out / 'a' / name).read_bytes(), (self.out / 'b' / name).read_bytes(), name)

    def test_rig_matches_client_contract(self):
        g = GLB((self.out / 'a/body.glb').read_bytes()); nodes = g.doc['nodes']
        names = [nodes[j]['name'] for j in g.doc['skins'][0]['joints']]
        self.assertEqual(sorted(names), sorted(CLIENT_PARENTS))
        parent = {nodes[c]['name']: n.get('name') for n in nodes for c in n.get('children', [])}
        self.assertEqual({n: parent.get(n) for n in names}, CLIENT_PARENTS)
        self.assertTrue(all('rotation' not in nodes[j] and 'matrix' not in nodes[j] for j in g.doc['skins'][0]['joints']))
        self.assertEqual(len(g.doc['meshes']), 1); self.assertEqual(len(g.doc['meshes'][0]['primitives']), 1)

    def test_weights_valid_and_nondeforming_bones_empty(self):
        for p in self.body + self.garments:
            self.assertTrue(np.allclose(p.W.sum(1), 1), p.name)
            self.assertTrue(((p.W > 0).sum(1) <= 4).all(), p.name)
            for n in mb.NONDEFORM:
                self.assertFalse(p.W[:, mb.JI[n]].any(), (p.name, n))

    def test_body_shells_closed_and_nondegenerate(self):
        for p in self.body:
            e = np.sort(np.concatenate([p.F[:, [0, 1]], p.F[:, [1, 2]], p.F[:, [2, 0]]]), 1)
            _, counts = np.unique(e, axis=0, return_counts=True)
            self.assertTrue((counts == 2).all(), p.name + ' has boundary or nonmanifold edges')
            area = np.linalg.norm(np.cross(p.P[p.F[:, 1]] - p.P[p.F[:, 0]], p.P[p.F[:, 2]] - p.P[p.F[:, 0]]), axis=1)
            self.assertTrue((area > 1e-10).all(), p.name + ' has degenerate faces')

    def test_head_adjustment_and_height(self):
        h = ev.head_definition(self.body, self.D, self.par)
        self.assertAlmostEqual(h['total_height'], 1.70, places=4)
        self.assertAlmostEqual(h['heads_tall'], 2.76, places=3)
        self.assertAlmostEqual(h['ratio_applied'], 2.88 / 2.76, places=4)
        self.assertAlmostEqual(min(p.P[:, 1].min() for p in self.body), 0.0, places=6)

    def test_bilateral_symmetry(self):
        for p in self.body:
            if p.name[-2:] in ('_l', '_r'):
                continue
            mirrored = p.P * np.array([-1, 1, 1])
            d = np.sqrt(((mirrored[:, None] - p.P[None]) ** 2).sum(2)).min(1) if len(p.P) < 4000 else None
            if d is not None:
                self.assertLess(d.max(), 1e-6, p.name)
        for a, b in (('arm_l', 'arm_r'), ('leg_l', 'leg_r'), ('foot_l', 'foot_r'), ('thumb_l', 'thumb_r'), ('ear_l', 'ear_r')):
            pa = next(p for p in self.body if p.name == a); pb = next(p for p in self.body if p.name == b)
            key = lambda P: P[np.lexsort(np.round(P, 6).T[::-1])]  # compare point sets; vertex order may differ by side
            self.assertTrue(np.allclose(key(pa.P * np.array([-1, 1, 1])), key(pb.P), atol=1e-9), (a, b))
            self.assertTrue(np.allclose(np.sort(pa.W.sum(0)), np.sort(pb.W.sum(0))), (a, b))

    def test_ball_socket_maps_onto_itself(self):
        """Rotating a limb about its pivot leaves the socket sphere's point set in place (no gap at the socket)."""
        sk = ev.Skeleton(self.D); arm = next(p for p in self.body if p.name == 'arm_l')
        sock = arm.extra['s'] <= 0
        X = ev.skin(arm.P[sock], arm.W[sock], sk.mats({'LeftArm': {'z': 0.8}}))
        r = np.linalg.norm(X - self.D['joints']['LeftArm'], axis=1)
        self.assertTrue(np.allclose(r, np.linalg.norm(arm.P[sock] - self.D['joints']['LeftArm'], axis=1)))

    def test_visibility_and_budget(self):
        vis = mb.visibility(self.body, self.par)
        self.assertTrue(vis['torso'].all() and vis['leg_l'].all() and not vis['head'].any())
        arm = vis['arm_l']; self.assertTrue(arm.any() and not arm.all())
        clothed, evalglb, slots, eval_ranges, parts, _ = mb.assemble_clothed(self.par, self.D, self.body, self.garments, self.bdoc, self.ibm)
        tris = sum(len(p.F) for p in parts)
        self.assertLessEqual(tris, 15000); self.assertGreaterEqual(tris, 8000)
        self.assertLess(len(clothed), 2_500_000)
        self.assertEqual(eval_ranges[-1]['vertices'][1], sum(len(p.P) for p in parts))
        g = GLB(clothed); self.assertEqual(len(g.doc['meshes'][0]['primitives']), len(slots))

    def test_workshop_predicates_vectorized_equal_exact(self):
        sk = ev.Skeleton(self.D); P, F, W, _ = mb.merge(self.body)
        X = ev.skin(P, W, sk.mats({'LeftForeArm': {'x': -1.5}, 'LeftLeg': {'x': 1.35}}))
        self.assertEqual(ev.workshop_counts(P, X, F), ev.workshop_counts_fast(P, X, F))


if __name__ == '__main__':
    unittest.main()
