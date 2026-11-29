"""Tests for CF-05A. Offline checks run on the committed candidates; the byte-exact rebuild runs only when
CF_MESHY_SOURCE (the pinned untextured Meshy export) and CF_MESHOPT_LIB (meshoptimizer 2111560 built as a shared
library, see library/hybrid-master-body/README.md) are set."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import hybrid_master_body as hb  # noqa: E402
import hybrid_master_body_eval as ev  # noqa: E402
import master_body as mb  # noqa: E402
from test_master_body import CLIENT_PARENTS  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

ASSETS = ROOT / 'library/hybrid-master-body'
EVIDENCE = ROOT / 'library/evidence/hybrid-master-body-2026-11-29.json'


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Candidates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = json.loads(EVIDENCE.read_text())

    def test_hashes_match_evidence(self):
        for v, rec in self.evidence['variants'].items():
            for name in ('body.glb', 'body-unrigged.glb'):
                self.assertEqual(sha((ASSETS / f'{v}-{name}').read_bytes()), rec['build']['hashes'][name])
            self.assertEqual(rec['workshop_replay']['candidate_sha256'], rec['build']['hashes']['body.glb'])

    def test_rig_contract(self):
        for v in self.evidence['variants']:
            g = GLB((ASSETS / f'{v}-body.glb').read_bytes()); nodes = g.doc['nodes']; skin = g.doc['skins'][0]
            names = [nodes[i]['name'] for i in skin['joints']]
            self.assertEqual(names, mb.JOINTS)
            parent = {nodes[c]['name']: n['name'] for n in nodes for c in n.get('children', []) if 'name' in n}
            self.assertEqual({n: parent.get(n) for n in names}, CLIENT_PARENTS)
            for i in skin['joints']:
                self.assertNotIn('rotation', nodes[i]); self.assertNotIn('scale', nodes[i])
            P, F, W, D = ev.read_skinned(ASSETS / f'{v}-body.glb')
            self.assertTrue(np.allclose(W.sum(1), 1, atol=1e-6))
            self.assertLessEqual(int((W > 0).sum(1).max()), 4)
            self.assertTrue(8000 <= len(F) <= 15000)

    def test_closed_manifold_surface(self):
        for v in self.evidence['variants']:
            P, F, W, D = ev.read_skinned(ASSETS / f'{v}-body.glb'); t = hb.topology(P, F)
            self.assertEqual((t['boundary_edges'], t['nonmanifold_edges'], t['duplicate_triangles'], t['components'], t['euler_characteristic'],
                              t['zero_area_triangles'], t['inconsistent_winding_edges']), (0, 0, 0, 1, 2, 0, 0))
            self.assertGreater(t['signed_volume'], 0)


class Kernels(unittest.TestCase):
    def test_harmonic_is_linear_on_a_strip(self):
        # a flat strip x in [0,1]: fixed 0 at x=0 and 1 at x=1; the cotangent harmonic solution is x. The solver floors
        # non-positive cotangents (here the right-angle diagonals) at 1e-3 of the mean weight, which costs about 6e-5.
        nx, ny = 21, 4; xs, ys = np.meshgrid(np.linspace(0, 1, nx), np.linspace(0, 0.2, ny))
        P = np.stack([xs.ravel(), ys.ravel(), np.zeros(xs.size)], 1); F = []
        for j in range(ny - 1):
            for i in range(nx - 1):
                a = j * nx + i; F += [(a, a + 1, a + nx + 1), (a, a + nx + 1, a + nx)]
        F = np.array(F); v = (P[:, 0] > 0.999).astype(float); free = (P[:, 0] > 1e-9) & (P[:, 0] < 0.999)
        out, info = hb.harmonic(v, free, hb.cotan_laplacian(P, F))
        self.assertLess(np.abs(out - P[:, 0]).max(), 2e-4); self.assertLess(info['residual'], 1e-8)

    def test_self_intersection_detects_crossing(self):
        P = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0.2, 0.2, -0.5], [0.2, 0.2, 0.5], [0.8, 0.8, 0.0]], float)
        F = np.array([[0, 1, 2], [3, 4, 5]])
        self.assertEqual(hb.self_intersections(P, F)['intersecting_pairs'], 1)
        P2 = P.copy(); P2[3:, 2] += 2
        self.assertEqual(hb.self_intersections(P2, F)['intersecting_pairs'], 0)


@unittest.skipUnless(os.environ.get('CF_MESHY_SOURCE') and os.environ.get('CF_MESHOPT_LIB'), 'pinned Meshy source and meshoptimizer library not supplied')
class Rebuild(unittest.TestCase):
    def test_byte_exact(self):
        evidence = json.loads(EVIDENCE.read_text())
        with tempfile.TemporaryDirectory() as td:
            for v, rec in evidence['variants'].items():
                r = hb.build(Path(os.environ['CF_MESHY_SOURCE']), Path(os.environ['CF_MESHOPT_LIB']), Path(td) / v, v)
                self.assertEqual(r['record']['hashes'], rec['build']['hashes'])


if __name__ == '__main__':
    unittest.main()
