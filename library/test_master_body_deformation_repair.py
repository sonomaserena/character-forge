"""CF-07B frozen experiment: preservation, reproducibility, full replay and stop evidence."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'library')]
import master_body_deformation_repair as r
OUT=ROOT/'library/master-body-deformation-repair'

class RepairEvidence(unittest.TestCase):
    def test_frozen_inputs_and_export_identity(self):
        self.assertEqual([r.sha(r.BODY),r.sha(r.FACE)],r.PINS)
        for name in ['D1-rejected','D2']:
            for role,source in [('body',r.BODY),('face',r.FACE)]:
                self.assertTrue(all(r.verify(source,OUT/f'{name}-{role}.glb').values()))
                with tempfile.TemporaryDirectory() as td:
                    dest=Path(td)/'body.glb'
                    r.stage(source,r.sha(source),dest,json.loads((OUT/f'{name}-plan.json').read_text()),'reweight-region')
                    self.assertEqual(dest.read_bytes(),(OUT/f'{name}-{role}.glb').read_bytes())

    def test_replay_and_closed_surface(self):
        evidence=json.loads((OUT/'evidence.json').read_text())
        for name in ['C3','D1-rejected','D2']:
            e=evidence['stages'][name]
            replay=json.loads((OUT/f'{name}-replay.json').read_text())
            self.assertEqual(e['sha256'],replay['candidate_sha256'])
            self.assertEqual(e['replay']['status'],'pass')
            self.assertEqual((e['replay']['summary']['motions'],e['replay']['summary']['transitions']),(24,7))
            self.assertTrue(e['replay']['comparison']['same_samples'])
            self.assertEqual(e['intersections']['rest'],0)
            t=e['topology']
            self.assertEqual((t['components'],t['euler_characteristic'],t['boundary_edges'],t['nonmanifold_edges']),(1,2,0,0))
            for pn,measured in replay['measurements']['replay']['detail']['motions'].items():
                self.assertEqual(e['local_suite'][pn],[measured['stretched'],measured['crushed']])
        b,d=[evidence['stages'][k] for k in ['C3','D2']]
        self.assertLess(d['intersections']['seated, hands on knees'],b['intersections']['seated, hands on knees'])
        # Regression is intentional frozen negative evidence, not permission to promote.
        self.assertLess(d['collapse']['knee in sit on bench']['min_ratio'],b['collapse']['knee in sit on bench']['min_ratio'])

if __name__=='__main__': unittest.main()
