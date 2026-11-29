"""Opt-in cross-shell attachment (characterforge.advanced attach-shells) on a synthetic detached cuff."""
import json
import math
import struct
import tempfile
import unittest
from pathlib import Path

from characterforge.advanced import attach_shells, execute, positions_digest, transfer, OPS
from characterforge.meshops import GLB, sha

N = 6  # ring segments


def ring(x, r, sx=1):
    return [(sx * x, r * math.cos(2 * math.pi * k / N), r * math.sin(2 * math.pi * k / N)) for k in range(N)]


def tube(rings, start):
    faces = []
    for a in range(len(rings) - 1):
        for k in range(N):
            k1 = (k + 1) % N
            i, j = start + a * N, start + (a + 1) * N
            faces += [(i + k, i + k1, j + k1), (i + k, j + k1, j + k)]
    return faces


def arm(sx=1, cuff_x=0.30, welded=False):
    """sleeve (x 0.05-0.28, weighted upper->fore), detached cuff ring (two rings near cuff_x),
    hand tube (x 0.34-0.42, protected, fore->hand). One primitive, three joints."""
    pos, faces, joints, weights = [], [], [], []
    sleeve = [ring(x, 0.05, sx) for x in (0.05, 0.12, 0.20, 0.28)]
    for r_, x in zip(sleeve, (0.05, 0.12, 0.20, 0.28)):
        w = min(1, max(0, (x - 0.10) / 0.12))
        for p in r_:
            pos.append(p); joints.append((0, 1, 0, 0)); weights.append((1 - w, w, 0, 0))
    faces += tube(sleeve, 0)
    c0 = len(pos)
    cuff = [ring(0.28, 0.05, sx) if welded else ring(cuff_x - 0.02, 0.058, sx), ring(cuff_x + 0.02, 0.058, sx)]
    for r_ in cuff:
        for p in r_:
            pos.append(p); joints.append((0, 0, 0, 0)); weights.append((1, 0, 0, 0))  # wrong on purpose: rigid upper arm
    faces += tube(cuff, c0)
    h0 = len(pos)
    hand = [ring(x, 0.045, sx) for x in (0.34, 0.38, 0.42)]
    for r_, x in zip(hand, (0.34, 0.38, 0.42)):
        w = min(1, (x - 0.33) / 0.06)
        for p in r_:
            pos.append(p); joints.append((1, 2, 0, 0)); weights.append((1 - w, w, 0, 0))
    faces += tube(hand, h0)
    return pos, faces, joints, weights, {'sleeve': list(range(0, c0)), 'cuff': list(range(c0, h0)), 'hand': list(range(h0, len(pos)))}


def glb(pos, faces, joints, weights, heads=((0, 0, 0), (0.2, 0, 0), (0.35, 0, 0))):
    data = bytearray(); views = []; accessors = []

    def add(fmt, rows, kind, comp, extra=None):
        while len(data) % 4:
            data.append(0)
        off = len(data)
        for r in rows:
            data.extend(struct.pack('<' + fmt, *r))
        views.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data) - off})
        a = {'bufferView': len(views) - 1, 'componentType': comp, 'count': len(rows), 'type': kind}
        a.update(extra or {}); accessors.append(a); return len(accessors) - 1
    P = add('3f', pos, 'VEC3', 5126, {'min': [min(p[k] for p in pos) for k in range(3)], 'max': [max(p[k] for p in pos) for k in range(3)]})
    J = add('4H', joints, 'VEC4', 5123); W = add('4f', weights, 'VEC4', 5126)
    I = add('I', [(i,) for f in faces for i in f], 'SCALAR', 5125)
    ibm = add('16f', [(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -x, -y, -z, 1) for x, y, z in heads], 'MAT4', 5126)
    nodes = [{'name': 'mesh', 'mesh': 0, 'skin': 0}, {'name': 'upper', 'translation': list(heads[0]), 'children': [2]},
             {'name': 'fore', 'translation': [heads[1][k] - heads[0][k] for k in range(3)], 'children': [3]},
             {'name': 'hand', 'translation': [heads[2][k] - heads[1][k] for k in range(3)]}]
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0, 1]}], 'nodes': nodes,
           'meshes': [{'primitives': [{'attributes': {'POSITION': P, 'JOINTS_0': J, 'WEIGHTS_0': W}, 'indices': I}]}],
           'skins': [{'joints': [1, 2, 3], 'inverseBindMatrices': ibm}], 'buffers': [{'byteLength': len(data)}], 'bufferViews': views, 'accessors': accessors}
    j = json.dumps(doc).encode(); j += b' ' * (-len(j) % 4); b = bytes(data) + b'\0' * (-len(data) % 4)
    body = struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\x00') + b
    return struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body


def plan_for(pos, faces, ids, policy='project', side='left', **over):
    sleeve_faces = [k for k, f in enumerate(faces) if set(f) <= set(ids['sleeve'])]
    shell = {'id': 'cuff', 'side': side, 'parent': 'sleeve', 'vertices': ids['cuff'], 'positions_sha256': positions_digest(pos, ids['cuff']),
             'parent_faces': sleeve_faces, 'allowed_joints': ['fore', 'hand'], 'max_distance': 0.03, 'policy': policy, 'min_normal_dot': None,
             'normal_filter_note': 'synthetic double-sided band'}
    if policy == 'ring':
        shell.update(axis_joints=['fore', 'hand'], ring_end_region='hand', ring_end_band=0.02)
    shell.update(over)
    return {'mesh': 0, 'primitive': 0, 'side_axis': 0,
            'parents': [{'id': 'sleeve', 'side': 'left', 'vertices': ids['sleeve'], 'positions_sha256': positions_digest(pos, ids['sleeve'])}],
            'protected': [{'id': 'hand', 'side': 'left', 'vertices': ids['hand'], 'positions_sha256': positions_digest(pos, ids['hand'])}],
            'shells': [shell]}


def rows(g):
    p = g.doc['meshes'][0]['primitives'][0]
    return g.rows(p['attributes']['JOINTS_0'], 'VEC4', [5123]), g.rows(p['attributes']['WEIGHTS_0'], 'VEC4', [5126])


class AttachShells(unittest.TestCase):
    def setUp(self):
        self.pos, self.faces, j, w, self.ids = arm()
        self.raw = glb(self.pos, self.faces, j, w)
        self.pos = GLB(self.raw).primitive({'mesh': 0, 'primitive': 0})[1]  # float32-rounded, as the tool sees them

    def test_project_seeds_detached_cuff_from_its_sleeve(self):
        g = GLB(self.raw); before = rows(g)
        r = attach_shells(g, plan_for(self.pos, self.faces, self.ids))
        js, ws = rows(g)
        for i in self.ids['cuff']:  # no rigid upper-arm weight survives; the cuff follows the sleeve end (fore)
            self.assertEqual(js[i][0], 1); self.assertAlmostEqual(ws[i][0], 1.0, places=6)
        for i in self.ids['sleeve'] + self.ids['hand']:  # parent and protected rows byte-identical (decoded)
            self.assertEqual((js[i], ws[i]), (before[0][i], before[1][i]))
        self.assertEqual(r['changed_vertices'], len(self.ids['cuff']))
        self.assertEqual(r['shells']['cuff']['pieces'], 1)

    def test_ring_field_is_continuous_from_sleeve_seam_to_hand(self):
        g = GLB(self.raw); r = attach_shells(g, plan_for(self.pos, self.faces, self.ids, 'ring'))
        js, ws = rows(g); d = r['shells']['cuff']
        self.assertAlmostEqual(d['seam_fraction'], 0.0, places=6)  # sleeve end is pure fore
        self.assertGreater(d['end_fraction'], 0.0)                  # hand skin's first ring carries some hand
        frac = lambda i: sum(w for k, w in zip(js[i], ws[i]) if k == 2)
        near, far = self.ids['cuff'][:N], self.ids['cuff'][N:]
        self.assertTrue(all(frac(a) <= frac(b) + 1e-9 for a, b in zip(near, far)))
        self.assertTrue(all(abs(frac(a) - frac(near[0])) < 1e-6 for a in near))  # ring-constant: a stiff band stays round

    def test_welded_seam_takes_parent_rows_verbatim(self):
        pos, faces, j, w, ids = arm(welded=True)
        raw = glb(pos, faces, j, w); g = GLB(raw); pos = g.primitive({'mesh': 0, 'primitive': 0})[1]
        for policy in ('project', 'ring'):
            g = GLB(raw); r = attach_shells(g, plan_for(pos, faces, ids, policy))
            js, ws = rows(g)
            self.assertEqual(r['shells']['cuff']['welded_anchors'], N)
            for a, b in zip(ids['cuff'][:N], ids['sleeve'][-N:]):  # coincident pairs share one row: no crack
                self.assertEqual(pos[a], pos[b])
                self.assertEqual({k: round(x, 6) for k, x in zip(js[a], ws[a]) if x}, {k: round(x, 6) for k, x in zip(js[b], ws[b]) if x})

    def test_welded_pieces_split_across_shells_refused(self):
        plan = plan_for(self.pos, self.faces, self.ids)
        a, b = dict(plan['shells'][0]), dict(plan['shells'][0])
        a.update(id='cuff_a', vertices=self.ids['cuff'][:N], positions_sha256=positions_digest(self.pos, self.ids['cuff'][:N]))
        b.update(id='cuff_b', vertices=self.ids['cuff'][N:], positions_sha256=positions_digest(self.pos, self.ids['cuff'][N:]))
        # the two rings are joined by faces; this checks the face-closure guard. A positional weld is checked below.
        with self.assertRaisesRegex(ValueError, 'shares a face'):
            attach_shells(GLB(self.raw), dict(plan, shells=[a, b]))
        # An index-disjoint copy of the cuff shares every rest position with it: a positional weld, no shared face.
        pos, faces, j, w, ids = arm()
        c = ids['cuff']; base = len(pos)
        pos = pos + [pos[i] for i in c]; j = j + [j[i] for i in c]; w = w + [w[i] for i in c]
        faces = faces + [tuple(base + c.index(v) for v in f) for f in faces if set(f) <= set(c)]
        raw = glb(pos, faces, j, w); pos = GLB(raw).primitive({'mesh': 0, 'primitive': 0})[1]
        copy_ids = list(range(base, base + len(c)))
        plan = plan_for(pos, faces, ids)
        twin = dict(plan['shells'][0], id='cuff_twin', vertices=copy_ids, positions_sha256=positions_digest(pos, copy_ids))
        with self.assertRaisesRegex(ValueError, 'welded pieces split'):
            attach_shells(GLB(raw), dict(plan, shells=[plan['shells'][0], twin]))

    def test_unseeded_shell_refused(self):
        pos, faces, j, w, ids = arm(cuff_x=0.60)
        raw = glb(pos, faces, j, w); pos = GLB(raw).primitive({'mesh': 0, 'primitive': 0})[1]
        with self.assertRaisesRegex(ValueError, 'unseeded'):
            attach_shells(GLB(raw), plan_for(pos, faces, ids))

    def test_wrong_side_and_mixed_side_refused(self):
        with self.assertRaisesRegex(ValueError, 'side'):
            attach_shells(GLB(self.raw), plan_for(self.pos, self.faces, self.ids, side='right'))
        mixed = dict(self.ids); mixed['cuff'] = self.ids['cuff'] + [0]
        with self.assertRaises(ValueError):
            attach_shells(GLB(self.raw), plan_for(self.pos, self.faces, mixed))

    def test_overlapping_assignment_refused(self):
        ids = dict(self.ids); ids['cuff'] = self.ids['cuff'] + self.ids['hand'][:1]
        with self.assertRaisesRegex(ValueError, 'overlapping|shares a face'):
            attach_shells(GLB(self.raw), plan_for(self.pos, self.faces, ids))

    def test_hash_and_face_contracts(self):
        plan = plan_for(self.pos, self.faces, self.ids); plan['shells'][0]['positions_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'plan hash'):
            attach_shells(GLB(self.raw), plan)
        plan = plan_for(self.pos, self.faces, self.ids); plan['shells'][0]['parent_faces'] = [len(self.faces) - 1]  # a hand face
        with self.assertRaisesRegex(ValueError, 'parent faces'):
            attach_shells(GLB(self.raw), plan)
        plan = plan_for(self.pos, self.faces, self.ids); plan['shells'][0].pop('normal_filter_note')
        with self.assertRaisesRegex(ValueError, 'reason'):
            attach_shells(GLB(self.raw), plan)
        plan = plan_for(self.pos, self.faces, self.ids, allowed_joints=['upper', 'fore'])
        with self.assertRaisesRegex(ValueError, 'allowed roles'):
            attach_shells(GLB(self.raw), dict(plan, shells=[dict(plan['shells'][0], policy='ring', axis_joints=['fore', 'hand'], ring_end_region='hand')]))

    def test_cli_candidate_and_legacy_operation_untouched(self):
        self.assertIs(OPS['transfer-weights'], transfer)
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / 'a.glb'; src.write_bytes(self.raw); out = Path(t) / 'b.glb'
            r = execute('attach-shells', plan_for(self.pos, self.faces, self.ids), src, sha(self.raw), out)
            self.assertEqual(r['status'], 'candidate-unvalidated'); self.assertEqual(r['candidate_sha256'], sha(out.read_bytes()))
            again = Path(t) / 'c.glb'
            execute('attach-shells', plan_for(self.pos, self.faces, self.ids), src, sha(self.raw), again)
            self.assertEqual(out.read_bytes(), again.read_bytes())  # deterministic bytes


if __name__ == '__main__':
    unittest.main()
