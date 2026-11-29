import unittest
from characterforge.candidate import compare, profile
from characterforge.pose_worker import localize
from test_meshops import fixture
from test_advanced import surface_fixture


class Candidate(unittest.TestCase):
    def test_comparison(self):
        good={'pass':True,'stretched':0,'crushed':0}; bad={'pass':False,'stretched':35,'crushed':1}
        before={'motions':{'raise':bad,'knit':good},'transitions':{'rest -> knit':[good]}}
        after={'motions':{'raise':good,'knit':bad},'transitions':{'rest -> knit':[good]}}
        r=compare(before,after); self.assertTrue(r['same_samples']); self.assertEqual(r['newly_failed'],[('motion','knit',0)]); self.assertEqual(r['newly_passed'],[('motion','raise',0)])
        self.assertFalse(compare(before,{'motions':{'raise':good},'transitions':{}})['same_samples'])

    def test_profile(self):
        profile(fixture())
        with self.assertRaisesRegex(ValueError,'one mesh'): profile(surface_fixture().encode())

    def test_localization(self):
        p=[(0,0,0),(1,0,0),(0,1,0)]; q=[(0,0,0),(3,0,0),(0,.01,0)]
        r=localize(p,q,[(0,1,2)]); self.assertEqual((r['stretched'],r['crushed']),(2,1)); self.assertEqual(r['crushed_faces'][0]['vertices'],(0,1,2))
        self.assertEqual(r['stretched_edges'][0]['edge'],[0,1]); self.assertAlmostEqual(r['stretched_edges'][0]['ratio'],3)


if __name__=='__main__': unittest.main()
