"""Offline regression tests for the v2 library pipeline (synthetic fixtures only)."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_library as al  # noqa: E402
import assemble  # noqa: E402
import garment_eval as ge  # noqa: E402
import gltf_inspect as gi  # noqa: E402
import meshopt  # noqa: E402

IDENT = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def build(nodes, skin_joints, ibm, prims, anims=None, external=None):
    """Tiny skinned GLB (or .gltf + .bin when external is a file name)."""
    data, views, accs = bytearray(), [], []

    def add(rows, kind, comp):
        while len(data) % 4:
            data.append(0)
        start = len(data)
        fmt = {5126: 'f', 5123: 'H', 5125: 'I'}[comp]
        for r in rows:
            data.extend(struct.pack(f'<{len(r)}{fmt}', *r))
        views.append({'buffer': 0, 'byteOffset': start, 'byteLength': len(data) - start})
        accs.append({'bufferView': len(views) - 1, 'componentType': comp, 'count': len(rows), 'type': kind})
        return len(accs) - 1
    meshes = []
    for p in prims:
        meshes.append({'name': p['name'], 'primitives': [{'attributes': {
            'POSITION': add(p['pos'], 'VEC3', 5126), 'JOINTS_0': add(p['joints'], 'VEC4', 5123),
            'WEIGHTS_0': add(p['weights'], 'VEC4', 5126)}, 'indices': add([(i,) for i in p['idx']], 'SCALAR', 5125)}]})
    skin = {'joints': skin_joints, 'inverseBindMatrices': add([tuple(m) for m in ibm], 'MAT4', 5126)}
    nodes = list(nodes) + [{'name': m['name'], 'mesh': i, 'skin': 0} for i, m in enumerate(meshes)]
    doc = {'asset': {'version': '2.0'}, 'nodes': nodes, 'skins': [skin], 'meshes': meshes, 'bufferViews': views, 'accessors': accs}
    if anims:
        doc['animations'] = []
        for a in anims:
            t = add([(x,) for x in a['times']], 'SCALAR', 5126)
            accs[t]['max'] = [max(a['times'])]
            o = add(a['values'], 'VEC4', 5126)
            doc['animations'].append({'name': a['name'], 'samplers': [{'input': t, 'output': o}], 'channels': [{'sampler': 0, 'target': {'node': a['node'], 'path': 'rotation'}}]})
    if external:
        doc['buffers'] = [{'byteLength': len(data), 'uri': external}]
        return json.dumps(doc).encode(), bytes(data)
    doc['buffers'] = [{'byteLength': len(data)}]
    j = json.dumps(doc).encode()
    j += b' ' * (-len(j) % 4)
    b = bytes(data) + b'\0' * (-len(data) % 4)
    body = struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\x00') + b
    return struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body


def arm_rig():
    """hips -> upperarm_l -> lowerarm_l, T-pose arm along +X, plus legs for axis detection."""
    nodes = [{'name': 'pelvis', 'translation': [0, 1, 0], 'children': [1, 3, 4, 5]},
             {'name': 'upperarm_l', 'translation': [0.2, 0.4, 0], 'children': [2]},
             {'name': 'lowerarm_l', 'translation': [0.3, 0, 0]},
             {'name': 'upperarm_r', 'translation': [-0.2, 0.4, 0]},
             {'name': 'foot_l', 'translation': [0.1, -1, 0], 'children': [6]},
             {'name': 'neck_01', 'translation': [0, 0.5, 0], 'children': [7]},
             {'name': 'ball_l', 'translation': [0, 0, 0.1]},
             {'name': 'Head', 'translation': [0, 0.1, 0]}]
    heads = {0: (0, 1, 0), 1: (0.2, 1.4, 0), 2: (0.5, 1.4, 0), 3: (-0.2, 1.4, 0), 4: (0.1, 0, 0), 5: (0, 1.5, 0), 6: (0.1, 0, 0.1), 7: (0, 1.6, 0)}
    joints = list(range(8))
    ibm = [[1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -heads[j][0], -heads[j][1], -heads[j][2], 1] for j in joints]
    return nodes, joints, ibm


def sleeve(name='sleeve', joint=2, x=0.6):
    return {'name': name, 'pos': [(x, 1.35, -0.05), (x, 1.45, 0.0), (x, 1.35, 0.05)], 'joints': [(joint, 0, 0, 0)] * 3,
            'weights': [(1, 0, 0, 0)] * 3, 'idx': [0, 1, 2]}


def encode_raw(values, stride):
    """Minimal meshopt v0 encoder using only 8-bit raw groups (mode 3) for testing."""
    count = len(values) // stride
    out = bytearray([0xA0])
    last = bytearray(stride)
    block = min((8192 // stride) & ~15, 256)
    for s in range(0, count, block):
        n = min(block, count - s)
        aligned = (n + 15) & ~15
        for k in range(stride):
            groups = aligned // 16
            out.extend([0xFF] * ((groups + 3) // 4))
            p = last[k]
            deltas = []
            for i in range(n):
                v = values[(s + i) * stride + k]
                d = (v - p) & 0xFF
                d = d - 256 if d > 127 else d
                deltas.append(((d << 1) ^ (d >> 7)) & 0xFF)
                p = v
            deltas += [0] * (aligned - n)
            out.extend(deltas)
            last[k] = p
    first = bytes(stride)  # decoder starts deltas from the tail's last vertex
    out.extend(bytes(max(stride, 32) - stride) + first)
    return bytes(out)


class MeshoptTests(unittest.TestCase):
    def test_roundtrip_raw_groups(self):
        vals = bytes((i * 37 + k * 11) & 0xFF for i in range(40) for k in range(8))
        self.assertEqual(meshopt.decode_vertex_buffer(encode_raw(vals, 8), 40, 8), vals)

    def test_quaternion_filter_identity(self):
        buf = bytearray(struct.pack('<4h', 0, 0, 0, 3))
        meshopt._filter_quaternion(buf, 1, 8)
        self.assertEqual(struct.unpack('<4h', buf), (0, 0, 0, 32767))

    def test_exponential_filter(self):
        buf = bytearray(struct.pack('<i', (-2 << 24) | 6))
        meshopt._filter_exponential(buf, 1, 4)
        self.assertAlmostEqual(struct.unpack('<f', buf)[0], 1.5)

    def test_refuses_other_versions_and_modes(self):
        with self.assertRaises(ValueError):
            meshopt.decode_vertex_buffer(b'\xa1' + bytes(40), 1, 4)
        with self.assertRaises(ValueError):
            meshopt.decode_view({'mode': 'TRIANGLES'}, [b''])


class InspectTests(unittest.TestCase):
    def test_skin_roles_bounds_topology(self):
        nodes, joints, ibm = arm_rig()
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'a.glb'
            f.write_bytes(build(nodes, joints, ibm, [sleeve()]))
            r = gi.inspect_file(f)
        s = r['skins'][0]
        self.assertTrue(s['bind_matches_rest'])
        self.assertEqual(s['roles']['upperarm.l'], 'upperarm_l')
        self.assertEqual(s['roles']['forearm.l'], 'lowerarm_l')
        self.assertEqual(s['roles']['head'], 'Head')
        p = r['primitives'][0]
        self.assertEqual(p['skin_weights']['max_influences'], 1)
        self.assertEqual(p['topology']['boundary_edges'], 3)
        self.assertEqual(r['skinned_rest_bounds']['min'][0], 0.6)

    def test_external_buffer_and_traversal_refusal(self):
        nodes, joints, ibm = arm_rig()
        with tempfile.TemporaryDirectory() as t:
            js, bn = build(nodes, joints, ibm, [sleeve()], external='part.bin')
            (Path(t) / 'part.gltf').write_bytes(js)
            (Path(t) / 'part.bin').write_bytes(bn)
            r = gi.inspect_file(Path(t) / 'part.gltf')
            self.assertEqual(r['dependencies'], {'part.bin': len(bn)})
            bad = json.loads(js)
            bad['buffers'][0]['uri'] = '../part.bin'
            (Path(t) / 'bad.gltf').write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                gi.inspect_file(Path(t) / 'bad.gltf')

    def test_skeleton_comparison(self):
        nodes, joints, ibm = arm_rig()
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / 'a.glb', Path(t) / 'b.glb'
            a.write_bytes(build(nodes, joints, ibm, [sleeve()]))
            moved = json.loads(json.dumps(nodes))
            moved[2]['translation'] = [0.35, 0, 0]
            b.write_bytes(build(moved, joints, ibm, [sleeve()]))
            self.assertEqual(gi.compare_skeletons(gi.inspect_file(a), gi.inspect_file(a))['verdict'], 'identical-skeleton')
            self.assertEqual(gi.compare_skeletons(gi.inspect_file(a), gi.inspect_file(b))['verdict'], 'same-hierarchy-different-rest')


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        nodes, joints, ibm = arm_rig()
        js, bn = build(nodes, joints, ibm, [sleeve()], external='part.bin')
        self.zip = t / 'pack.zip'
        with zipfile.ZipFile(self.zip, 'w') as z:
            z.writestr('Pack/part.gltf', js)
            z.writestr('Pack/part.bin', bn)
            z.writestr('Pack/../evil.bin', b'x')
        raw = self.zip.read_bytes()
        self.cat = {'archives': [{'id': 'pack', 'filename': 'pack.zip', 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}]}
        f = lambda name, data: {'path': name.rsplit('/', 1)[-1], 'member': name, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
        self.asset = {'id': 'part', 'revision': 'fixture', 'archive': 'pack', 'rights': 'evaluation_only', 'license': 'CC0-1.0',
                      'files': [f('Pack/part.gltf', js), f('Pack/part.bin', bn)]}

    def tearDown(self):
        self.tmp.cleanup()

    def test_extract_verify_and_dedupe(self):
        cache = Path(self.tmp.name) / 'cache'
        r = al.acquire(self.asset, cache, self.zip, self.cat)
        self.assertEqual(len(r['files']), 2)
        twin = dict(self.asset, id='twin')
        al.acquire(twin, cache, self.zip, self.cat)
        self.assertEqual(len(list((cache / 'objects').rglob('*'))) - len(list((cache / 'objects').glob('*'))), 2)
        self.assertFalse(r['production_approved'])

    def test_refusals_write_nothing(self):
        cache = Path(self.tmp.name) / 'cache'
        bad = json.loads(json.dumps(self.asset))
        bad['files'][1]['sha256'] = '0' * 64
        with self.assertRaises(ValueError):
            al.acquire(bad, cache, self.zip, self.cat)
        missing = json.loads(json.dumps(self.asset))
        missing['files'] = missing['files'][:1]
        with self.assertRaises(ValueError):
            al.acquire(missing, cache, self.zip, self.cat)  # undeclared external buffer
        unsafe = json.loads(json.dumps(self.asset))
        unsafe['files'][1]['path'] = '../part.bin'
        with self.assertRaises(ValueError):
            al.acquire(unsafe, cache, self.zip, self.cat)
        wrong = {'archives': [dict(self.cat['archives'][0], sha256='1' * 64)]}
        with self.assertRaises(ValueError):
            al.acquire(self.asset, cache, self.zip, wrong)
        self.assertFalse(cache.exists())


class AssembleAndPoseTests(unittest.TestCase):
    def test_assemble_and_pose(self):
        nodes, joints, ibm = arm_rig()
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / 'body.glb', Path(t) / 'cloth.glb'
            a.write_bytes(build(nodes, joints, ibm, [sleeve('body', 2, 0.55)]))
            b.write_bytes(build(nodes, joints, ibm, [sleeve('cloth', 2, 0.6)], anims=[{'name': 'bend', 'node': 2, 'times': [0, 1], 'values': [(0, 0, 0, 1), (0, 0, math.sin(math.pi / 4), math.cos(math.pi / 4))]}]))
            data, rep = assemble.assemble([(a, None), (b, None)], include_animations=False)
            self.assertEqual(len(rep['primitives']), 2)
            from characterforge.meshops import GLB
            GLB(data)
            out = Path(t) / 'asm.glb'
            out.write_bytes(data)
            asm = ge.Assembly(out)
            D, ap = asm.pose([{'role': 'upperarm.l', 'toward': 'down', 'degrees': 90}])
            p = asm.skin(1, asm.prims[1]['weights'], D, ap)[1]
            self.assertAlmostEqual(p[0], 0.25, places=5)  # vertex sits 0.05 above the arm line
            self.assertAlmostEqual(p[1], 1.0, places=5)
            clip, _ = assemble.assemble([(b, None)], include_animations=True)
            cf = Path(t) / 'clip.glb'
            cf.write_bytes(clip)
            c = ge.Assembly(cf)
            D, ap = c.clip_pose(0, 1.0)
            q = c.skin(0, c.prims[0]['weights'], D, ap)[1]
            self.assertAlmostEqual(q[0], 0.5 - 0.05, places=4)  # 90 degrees about Z at the elbow
            self.assertAlmostEqual(q[1], 1.4 + 0.1, places=4)

    def test_refuses_different_bind(self):
        nodes, joints, ibm = arm_rig()
        shifted = [list(m) for m in ibm]
        shifted[2][12] -= 0.01
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / 'a.glb', Path(t) / 'b.glb'
            a.write_bytes(build(nodes, joints, ibm, [sleeve()]))
            b.write_bytes(build(nodes, joints, shifted, [sleeve()]))
            with self.assertRaises(ValueError):
                assemble.assemble([(a, None), (b, None)])


if __name__ == '__main__':
    unittest.main()
