"""Measure projected brow and mouth contact on the exported GLB."""
import argparse
import json
from pathlib import Path
import numpy as np
import facial_construction_review as review
from facial_surface import Clearance, blend_grid


def measure(parts, steps):
    clearance = Clearance(review.s.tri)
    result = {}
    for name, base, _, delta, _, tris, *_ in parts:
        if not name.startswith(('brow', 'mouth')):
            continue
        minimum = []
        maximum = []
        for weights in blend_grid(len(delta), steps):
            xyz = base + review.origin + np.einsum('i,ijk->jk', weights, delta)
            near, far = clearance.ranges(xyz[tris])
            assert np.isfinite(near).all() and np.isfinite(far).all()
            minimum.append(near.min())
            maximum.append(far.max())
        result[name] = {'minimum_mm': round(1000 * min(minimum), 4),
                        'maximum_mm': round(1000 * max(maximum), 4),
                        'poses_with_clipping': sum(int(x < 0) for x in minimum),
                        'poses_checked': len(minimum)}
    return result


def compare_baseline(path):
    glb = review.face.GLB(path.read_bytes())

    def read(index):
        accessor = glb.doc['accessors'][index]
        return np.array(glb.rows(index, accessor['type'], [accessor['componentType']]))

    old_parts = []
    for name, base, norm, delta, dn, tris, color in review.parts:
        primitive = next(mesh['primitives'][0] for mesh in glb.doc['meshes'] if mesh['name'] == name)
        old_base = read(primitive['attributes']['POSITION'])
        old_norm = read(primitive['attributes']['NORMAL'])
        old_delta = np.array([read(t['POSITION']) for t in primitive['targets']])
        old_dn = np.array([read(t['NORMAL']) for t in primitive['targets']])
        np.testing.assert_array_equal(read(primitive['indices']).reshape(-1, 3), tris)
        np.testing.assert_array_equal(old_base[:, :2], base[:, :2])
        np.testing.assert_array_equal(old_delta[:, :, :2], delta[:, :, :2])
        if name.startswith(('eye', 'glint')):
            for old, new in zip((old_base, old_norm, old_delta, old_dn), (base, norm, delta, dn)):
                np.testing.assert_array_equal(old, new)
        old_parts.append((name, old_base, old_norm, old_delta, old_dn, tris, color))

    old_study = review.read_clips(glb)['Expression study']
    for part in old_study:
        old_times, old_keys = old_study[part]
        new_times, new_keys = review.clips['Expression study'][part]
        np.testing.assert_array_equal(old_times[:6], new_times[:6])
        np.testing.assert_array_equal(old_keys[:6], new_keys[:6])
        blink_times, blink_keys = review.clips['Blink'][part]
        np.testing.assert_allclose(blink_times[1:4] - blink_times[1], old_times[2:5] - old_times[2], atol=1e-7)
        np.testing.assert_array_equal(blink_keys[1:4], old_keys[2:5])
    return old_parts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True, help='CF-06A C3-face.glb')
    args = parser.parse_args()
    # A denser grid with different intermediate weights than the exporter.
    steps = 49
    baseline = compare_baseline(args.baseline)
    result = {'method': 'Exact triangle-plane extrema at each of the sampled morph poses',
              'scope': 'Front projection in the C3 bind pose. Discrete weights on a 1/49 grid.',
              'baseline_sha256': review.digest(args.baseline.read_bytes()),
              'candidate_sha256': review.digest(review.PATH.read_bytes()),
              'unchanged': ['component topology and projected proportions', 'eye and glint base and targets',
                            'first six study keys including bilateral blink', 'Blink clip close and reopen intervals'],
              'before': measure(baseline, steps), 'after': measure(review.parts, steps)}
    assert all(part['minimum_mm'] > 0 for part in result['after'].values())
    (review.OUT / 'surface-clearance.json').write_text(json.dumps(result, indent=2) + '\n')
