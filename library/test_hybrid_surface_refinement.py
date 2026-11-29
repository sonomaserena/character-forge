"""Tests for CF-05B. Offline checks use the committed stages; the byte-exact rebuild runs only when CF_MESHY_SOURCE and
CF_MESHOPT_LIB are set (see library/hybrid-master-body/README.md)."""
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
import hybrid_surface_refinement as sr  # noqa: E402

ASSETS = ROOT / 'library/hybrid-surface-refinement'
EVIDENCE = json.loads((ROOT / 'library/evidence/hybrid-surface-refinement-2026-11-29.json').read_text())


class Stages(unittest.TestCase):
    def test_control_unchanged_and_hashes(self):
        self.assertEqual(hashlib.sha256((ROOT / sr.CONTROL['path']).read_bytes()).hexdigest(), sr.CONTROL['sha256'])
        for k, st in EVIDENCE['stages'].items():
            for f in ('body.glb', 'body-unrigged.glb'):
                self.assertEqual(hashlib.sha256((ASSETS / f'{k}-{f}').read_bytes()).hexdigest(), st['hashes'][f])

    def test_normals_only_stages_equal_B_except_normals(self):
        b = sr.attributes(ROOT / sr.CONTROL['path'])
        for k in ('C1', 'C1b'):
            c = sr.attributes(ASSETS / f'{k}-body.glb')
            for a in ('POSITION', 'JOINTS_0', 'WEIGHTS_0', 'indices'):
                self.assertTrue(np.array_equal(b[a], c[a]), (k, a))
            self.assertFalse(np.array_equal(b['NORMAL'], c['NORMAL']))
            self.assertEqual(b['nodes'][1:], c['nodes'][1:]); self.assertEqual(b['skin'], c['skin'])

    def test_final_surface_closed_and_clear_at_rest(self):
        c = sr.attributes(ASSETS / 'C3-body.glb'); P = c['POSITION'].astype(float); F = c['indices'].reshape(-1, 3).astype(np.int64)
        t = hb.topology(P, F)
        self.assertEqual((t['boundary_edges'], t['nonmanifold_edges'], t['duplicate_triangles'], t['components'], t['euler_characteristic'], t['zero_area_triangles']), (0, 0, 0, 1, 2, 0))
        self.assertEqual(hb.self_intersections(P, F)['intersecting_pairs'], 0)
        b = sr.attributes(ROOT / sr.CONTROL['path'])
        d = np.linalg.norm(P - b['POSITION'], axis=1)
        self.assertEqual(int((d > 0).sum()), 16); self.assertLess(d.max(), 0.002)


@unittest.skipUnless(os.environ.get('CF_MESHY_SOURCE') and os.environ.get('CF_MESHOPT_LIB'), 'pinned Meshy source and meshoptimizer library not supplied')
class Rebuild(unittest.TestCase):
    def test_byte_exact(self):
        with tempfile.TemporaryDirectory() as td:
            _, _, stages = sr.build(Path(os.environ['CF_MESHY_SOURCE']), Path(os.environ['CF_MESHOPT_LIB']), Path(td))
            for k, st in stages.items():
                self.assertEqual(st['hashes'], EVIDENCE['stages'][k]['hashes'])


if __name__ == '__main__':
    unittest.main()
