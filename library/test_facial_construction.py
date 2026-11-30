"""Export regressions for the isolated C3 facial candidate."""
import unittest
import numpy as np
import facial_construction_review as review


class FaceExport(unittest.TestCase):
    def test_protected_body_and_budget(self):
        record = review.validate()
        self.assertLessEqual(record['face_triangles'],600)
        self.assertLess(record['bytes'],2500000)
        self.assertEqual(record['skin_joints'],24)

    def test_wink_and_closure(self):
        neutral = review.model({})
        wink = review.model({'blinkLeft':1})
        for part,rest,closed in zip(review.parts,neutral[1:],wink[1:]):
            name = part[0]
            if name not in ('eyeLeft','glintLeft'):
                np.testing.assert_array_equal(rest[0],closed[0])
            if name=='eyeLeft':
                self.assertLess(np.ptp(closed[0][:,1]),.015)
            if name=='glintLeft':
                self.assertTrue(all(z<review.s.z(x,y) for x,y,z in closed[0]))

    def test_exported_keys_match_authoring_poses(self):
        self.assertEqual(set(review.clips), {'Expression study', 'Blink', 'Wink', 'Neutral',
                                            'Happy', 'Surprise', 'Curious', 'Sleepy'})
        for clip, keys in review.face.CLIPS.items():
            for t, controls in keys:
                for a, b in zip(review.model(controls)[1:], review.model({}, time=t, clip=clip)[1:]):
                    np.testing.assert_allclose(a[0], b[0], atol=1e-7)

    def test_wink_clip_keeps_forward_gaze_and_relaxed_brows(self):
        wink = review.clips['Wink']
        for side in ('Left', 'Right'):
            np.testing.assert_array_equal(wink['eye' + side][1][:, 1:], 0)
            np.testing.assert_array_equal(wink['brow' + side][1], 0)
        np.testing.assert_array_equal(wink['eyeLeft'][1], 0)
        np.testing.assert_array_equal(wink['mouth'][1][:, 1], 0)
        times, keys = wink['eyeRight']
        np.testing.assert_allclose(times[keys[:, 0] == 1], [.38, .42])
        np.testing.assert_allclose(wink['mouth'][1][keys[:, 0] == 1, 0], .42)


if __name__=='__main__':
    unittest.main()
