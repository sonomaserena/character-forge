"""Garment fit and weight-transfer evaluation on assembled library parts.

Read-only. Works on assemblies from library/assemble.py whose bind pose equals
the rest pose (checked). Poses are explicit, reviewable rotations of named
canonical roles toward data-derived directions (down/up/forward/inward/lateral
computed from the skeleton itself), applied as world-space rotations about
posed joint heads and skinned with linear blend skinning.

Commands
  donor-faces  write a transfer-weights plan selecting body faces whose three
               vertices are dominated by the named joint chains (explicit IDs)
  compare      score a reference weighting against a candidate weighting of the
               same garment primitive across a pose set: weight error, posed
               deviation, torn edges (>2x rest length, the Workshop criterion),
               garment-through-body penetration and drag onto non-chain joints

Measurements are geometric proxies. They do not replace the client motion
suite, collision in runtime, or visual review.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gltf_inspect as gi  # noqa: E402
from characterforge.advanced import BVH, closest, cross, dot, norm, sub, unit  # noqa: E402

ARM_CHAIN = ('clavicle', 'upperarm', 'lowerarm', 'hand', 'index', 'middle', 'ring', 'pinky', 'thumb')


def chain_joint(name, prefixes=ARM_CHAIN):
    n = name.lower()
    return any(n.startswith(p) for p in prefixes)


class Assembly:
    def __init__(self, path):
        self.path = Path(path)
        raw = self.path.read_bytes()
        self.sha256 = hashlib.sha256(raw).hexdigest()
        self.doc, self.bufs, _ = gi.load(self.path)
        self.report = gi.inspect_file(self.path, topology=False)
        s = self.report['skins'][0]
        if not s['bind_matches_rest']:
            gi.fail('bind pose differs from rest pose; pose evaluation would be wrong')
        self.names = s['joints']
        self.parent = s['parents']
        self.heads = {n: tuple(v) for n, v in s['rest_heads'].items()}
        self.roles = s['roles']
        self.children = {n: [c for c, p in self.parent.items() if p == n] for n in self.names}
        mesh = self.doc['meshes'][0]
        self.prims = []
        for p in mesh['primitives']:
            a = p['attributes']
            pos = [tuple(r) for r in gi.accessor(self.doc, self.bufs, a['POSITION'])]
            js = gi.accessor(self.doc, self.bufs, a['JOINTS_0'])
            ws = gi.accessor(self.doc, self.bufs, a['WEIGHTS_0'])
            idx = [r[0] for r in gi.accessor(self.doc, self.bufs, p['indices'])]
            faces = [tuple(idx[i:i + 3]) for i in range(0, len(idx), 3)]
            weights = [{self.names[int(j)]: w for j, w in zip(jr, wr) if w > 0} for jr, wr in zip(js, ws)]
            self.prims.append({'pos': pos, 'faces': faces, 'weights': weights})
        self.axes = self._axes()

    def _axes(self):
        r, h = self.roles, self.heads
        lat = unit(sub(h[r['upperarm.l']], h[r['upperarm.r']]))
        up = (0.0, 1.0, 0.0)
        fwd = unit(cross(lat, up))
        foot = sub(h[r['toe.l']], h[r['foot.l']])
        if dot(fwd, foot) < 0:
            fwd = tuple(-x for x in fwd)
        return {'up': up, 'down': (0.0, -1.0, 0.0), 'forward': fwd, 'back': tuple(-x for x in fwd), 'left': lat, 'right': tuple(-x for x in lat)}

    def subtree(self, j):
        out, stack = [], [j]
        while stack:
            k = stack.pop()
            out.append(k)
            stack.extend(self.children.get(k, []))
        return out

    def pose(self, ops):
        """ops: [{'role': 'upperarm.l', 'toward': 'down'|'forward'|..., 'degrees': 70}] in order."""
        D = {n: None for n in self.names}  # None = identity; else 3x4 affine (R, t)

        def apply(m, p):
            if m is None:
                return p
            R, t = m
            return tuple(sum(R[i][k] * p[k] for k in range(3)) + t[i] for i in range(3))

        def compose(a, b):  # a after b
            if b is None:
                return a
            Ra, ta = a
            Rb, tb = b
            R = [[sum(Ra[i][k] * Rb[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
            t = tuple(sum(Ra[i][k] * tb[k] for k in range(3)) + ta[i] for i in range(3))
            return R, t

        for op in ops:
            j = self.roles[op['role']] if op['role'] in self.roles else op['role']
            side = op['role'].rsplit('.', 1)[-1] if '.' in op['role'] else None
            kids = [c for c in self.children[j] if not c.lower().endswith('leaf')] or self.children[j]
            child = max(kids, key=lambda c: len(self.subtree(c)))
            h, c = apply(D[j], self.heads[j]), apply(D[j], self.heads[child])
            target = op['toward']
            if target == 'inward':
                target = 'right' if side == 'l' else 'left'
            elif target == 'outward':
                target = 'left' if side == 'l' else 'right'
            tdir = self.axes[target]
            axis = cross(unit(sub(c, h)), tdir)
            if norm(axis) < 1e-6:
                continue
            axis = unit(axis)
            ang = math.radians(op['degrees'])
            x, y, z = axis
            cs, sn, C = math.cos(ang), math.sin(ang), 1 - math.cos(ang)
            R = [[cs + x * x * C, x * y * C - z * sn, x * z * C + y * sn],
                 [y * x * C + z * sn, cs + y * y * C, y * z * C - x * sn],
                 [z * x * C - y * sn, z * y * C + x * sn, cs + z * z * C]]
            t = tuple(h[i] - sum(R[i][k] * h[k] for k in range(3)) for i in range(3))
            for k in self.subtree(j):
                D[k] = compose((R, t), D[k])
        return D, apply

    def clip_pose(self, anim, t):
        """Skinning transforms from this file's animation `anim` sampled at time t (LINEAR/STEP, slerp-free nlerp)."""
        doc, bufs = self.doc, self.bufs
        nodes = [dict(n) for n in doc['nodes']]
        a = doc['animations'][anim]
        for ch in a['channels']:
            s = a['samplers'][ch['sampler']]
            ts = [r[0] for r in gi.accessor(doc, bufs, s['input'])]
            vs = gi.accessor(doc, bufs, s['output'])
            k = max(0, min(len(ts) - 1, next((i for i, x in enumerate(ts) if x > t), len(ts)) - 1))
            if s.get('interpolation', 'LINEAR') == 'LINEAR' and k + 1 < len(ts) and ts[k + 1] > ts[k]:
                u = (t - ts[k]) / (ts[k + 1] - ts[k])
                u = min(max(u, 0.0), 1.0)
                a0, b0 = vs[k], vs[k + 1]
                if ch['target']['path'] == 'rotation' and sum(x * y for x, y in zip(a0, b0)) < 0:
                    b0 = tuple(-x for x in b0)
                v = tuple(x + (y - x) * u for x, y in zip(a0, b0))
                if ch['target']['path'] == 'rotation':
                    n = math.sqrt(sum(x * x for x in v))
                    v = tuple(x / n for x in v)
            else:
                v = vs[k]
            nodes[ch['target']['node']][ch['target']['path']] = list(v)
        posed = dict(doc, nodes=nodes)
        world, _ = gi.world_matrices(posed)
        skin = doc['skins'][0]
        ibm = gi.accessor(doc, bufs, skin['inverseBindMatrices'])
        D = {}
        for j, m in zip(skin['joints'], ibm):
            M = gi.mat_mul(world[j], tuple(m))
            D[nodes[j].get('name')] = ([[M[0], M[4], M[8]], [M[1], M[5], M[9]], [M[2], M[6], M[10]]], (M[12], M[13], M[14]))

        def apply(m, p):
            R, tt = m
            return tuple(sum(R[i][k] * p[k] for k in range(3)) + tt[i] for i in range(3))
        return D, apply

    def skin(self, prim, weights, D, apply):
        out = []
        for p, w in zip(self.prims[prim]['pos'], weights):
            acc = [0.0, 0.0, 0.0]
            for n, x in w.items():
                q = apply(D[n], p)
                for k in range(3):
                    acc[k] += q[k] * x
            out.append(tuple(acc))
        return out


def donor_faces(asm, prim, prefixes=ARM_CHAIN):
    faces = asm.prims[prim]['faces']
    ws = asm.prims[prim]['weights']
    dom = [max(w.items(), key=lambda kv: kv[1])[0] if w else None for w in ws]
    return [i for i, f in enumerate(faces) if all(dom[v] and chain_joint(dom[v], prefixes) for v in f)]


def edges_of(faces):
    e = set()
    for a, b, c in faces:
        for i, j in ((a, b), (b, c), (c, a)):
            e.add((min(i, j), max(i, j)))
    return sorted(e)


def torn(rest, posed, edges, factor=2.0):
    return sum(1 for i, j in edges if math.dist(posed[i], posed[j]) > factor * max(math.dist(rest[i], rest[j]), 1e-9))


def penetration(points, body_pos, body_faces, face_ids, depth=0.003):
    recs = []
    for i in face_ids:
        tri = tuple(body_pos[k] for k in body_faces[i])
        n = cross(sub(tri[1], tri[0]), sub(tri[2], tri[0]))
        if norm(n) > 1e-12:
            recs.append((i, tri, tuple(min(v[k] for v in tri) for k in range(3)), tuple(max(v[k] for v in tri) for k in range(3)), unit(n)))
    tree = BVH(recs)
    by_id = {r[0]: r for r in recs}
    inside = 0
    for p in points:
        hit = tree.query(p, (0.0, 0.0, 0.0), 0.05 ** 2, -1.0, [10 ** 9])
        if hit is None:
            continue
        d2, f, _ = hit
        rec = by_id[f]
        _, (a, b, c), _, _, n = rec
        _, bary = closest(p, a, b, c)
        q = tuple(bary[0] * a[k] + bary[1] * b[k] + bary[2] * c[k] for k in range(3))
        if dot(sub(p, q), n) < -depth:
            inside += 1
    return inside


POSES = {
    'rest (T)': [],
    'arms down (inward, armpit compression)': [{'role': f'upperarm.{s}', 'toward': 'down', 'degrees': 70} for s in 'lr'],
    'arm raise (outward)': [{'role': f'upperarm.{s}', 'toward': 'up', 'degrees': 45} for s in 'lr'],
    'knitting (arms down-forward, elbows flexed)': [op for s in 'lr' for op in (
        {'role': f'upperarm.{s}', 'toward': 'down', 'degrees': 60}, {'role': f'upperarm.{s}', 'toward': 'forward', 'degrees': 35},
        {'role': f'forearm.{s}', 'toward': 'inward', 'degrees': 95})],
    'hands to chest (laughing)': [op for s in 'lr' for op in (
        {'role': f'upperarm.{s}', 'toward': 'down', 'degrees': 65}, {'role': f'upperarm.{s}', 'toward': 'forward', 'degrees': 20},
        {'role': f'forearm.{s}', 'toward': 'inward', 'degrees': 130})],
    'wave (right arm up, elbow flexed)': [{'role': 'upperarm.r', 'toward': 'up', 'degrees': 20}, {'role': 'forearm.r', 'toward': 'up', 'degrees': 90},
                                          {'role': 'upperarm.l', 'toward': 'down', 'degrees': 70}],
}


def compare(reference, candidate, prim, body_prim=0, poses=POSES, clip_frames=0):
    ra, ca = Assembly(reference), Assembly(candidate)
    if ra.names != ca.names or ra.prims[prim]['pos'] != ca.prims[prim]['pos'] or ra.prims[prim]['faces'] != ca.prims[prim]['faces']:
        gi.fail('reference and candidate must share skeleton and garment geometry')
    wr, wc = ra.prims[prim]['weights'], ca.prims[prim]['weights']
    l1 = sorted(sum(abs(a.get(k, 0) - b.get(k, 0)) for k in a.keys() | b.keys()) for a, b in zip(wr, wc))
    pure_arm = [i for i, w in enumerate(wr) if w and all(chain_joint(n) for n in w)]
    drag = [sum(x for n, x in wc[i].items() if not chain_joint(n)) for i in pure_arm]
    body_faces = donor_faces(ra, body_prim, ARM_CHAIN + ('spine_03', 'spine_02', 'neck'))
    rest = ra.prims[prim]['pos']
    edges = edges_of(ra.prims[prim]['faces'])
    results = {}
    jobs = [(name, lambda ops=ops: ra.pose(ops)) for name, ops in poses.items()]
    for ai, an in enumerate(ra.doc.get('animations', [])):
        dur = max(ra.doc['accessors'][s['input']].get('max', [0])[0] for s in an['samplers'])
        for f in range(clip_frames):
            t = dur * f / max(clip_frames - 1, 1)
            jobs.append((f'clip {an.get("name")} t={t:.2f}s', lambda ai=ai, t=t: ra.clip_pose(ai, t)))
    for name, make in jobs:
        D, apply = make()
        pr = ra.skin(prim, wr, D, apply)
        pc = ra.skin(prim, wc, D, apply)
        body = ra.skin(body_prim, ra.prims[body_prim]['weights'], D, apply)
        dev = sorted(math.dist(a, b) for a, b in zip(pr, pc))
        results[name] = {
            'deviation_mean_m': round(sum(dev) / len(dev), 5), 'deviation_p95_m': round(dev[int(0.95 * (len(dev) - 1))], 5), 'deviation_max_m': round(dev[-1], 5),
            'torn_edges_reference': torn(rest, pr, edges), 'torn_edges_candidate': torn(rest, pc, edges),
            'inside_body_reference': penetration(pr, body, ra.prims[body_prim]['faces'], body_faces),
            'inside_body_candidate': penetration(pc, body, ra.prims[body_prim]['faces'], body_faces),
        }
    return {
        'reference_sha256': ra.sha256, 'candidate_sha256': ca.sha256, 'primitive': prim, 'vertices': len(wr), 'edges': len(edges),
        'height_m': round(ra.report['skinned_rest_bounds']['size'][1], 4),
        'weight_l1': {'mean': round(sum(l1) / len(l1), 4), 'p95': round(l1[int(0.95 * (len(l1) - 1))], 4), 'max': round(l1[-1], 4),
                      'vertices_over_0.5': sum(1 for x in l1 if x > 0.5)},
        'drag_onto_torso': {'pure_arm_vertices': len(pure_arm), 'mean_mass': round(sum(drag) / max(len(drag), 1), 4),
                            'max_mass': round(max(drag, default=0), 4), 'vertices_over_0.1': sum(1 for x in drag if x > 0.1)},
        'poses': results, 'pose_definitions': poses, 'axes': {k: [round(x, 4) for x in v] for k, v in ra.axes.items()},
        'penetration_depth_threshold_m': 0.003,
        'limits': 'LBS proxy on a T-pose rest; penetration checked against arm/upper-torso body faces only; not the client motion suite.',
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub_ = p.add_subparsers(dest='cmd', required=True)
    d = sub_.add_parser('donor-faces')
    d.add_argument('assembly', type=Path)
    d.add_argument('--donor', type=int, default=0)
    d.add_argument('--target', type=int, default=1)
    d.add_argument('--max-distance', type=float, default=0.05)
    d.add_argument('--min-normal-dot', type=float, default=0.3)
    d.add_argument('--min-coverage', type=float, default=0.6)
    d.add_argument('--output', type=Path, required=True)
    c = sub_.add_parser('compare')
    c.add_argument('reference', type=Path)
    c.add_argument('candidate', type=Path)
    c.add_argument('--primitive', type=int, default=1)
    c.add_argument('--body', type=int, default=0)
    c.add_argument('--clip-frames', type=int, default=0, help='also sample N frames of every clip in the reference file')
    c.add_argument('--no-poses', action='store_true')
    a = p.parse_args()
    try:
        if a.cmd == 'donor-faces':
            asm = Assembly(a.assembly)
            ids = donor_faces(asm, a.donor)
            plan = {'mesh': 0, 'primitive': a.target, 'donor_primitive': a.donor, 'donor_faces': ids,
                    'max_distance': a.max_distance, 'min_normal_dot': a.min_normal_dot, 'min_component_coverage': a.min_coverage,
                    'max_triangle_tests': 10_000_000}
            if a.output.exists():
                gi.fail('plan exists')
            a.output.write_text(json.dumps(plan) + '\n')
            out = {'plan': str(a.output), 'donor_faces': len(ids), 'assembly_sha256': asm.sha256,
                   'plan_sha256': hashlib.sha256(json.dumps(plan, sort_keys=True, allow_nan=False).encode()).hexdigest()}
        else:
            out = compare(a.reference, a.candidate, a.primitive, a.body, {} if a.no_poses else POSES, a.clip_frames)
        print(json.dumps(out, indent=1))
        return 0
    except (ValueError, KeyError, IndexError, OSError) as e:
        print(json.dumps({'status': 'refused', 'reason': str(e)}))
        return 4


if __name__ == '__main__':
    raise SystemExit(main())
