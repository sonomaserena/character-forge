"""CF-04 A: cross-shell garment weighting benchmark on the committed CC0 donor sleeve.

Reproduces the 2026-11-29 donor assembly (Quaternius female body + peasant arms) byte for byte,
classifies the sleeve primitive into explicit regions, builds weight variants with the unchanged
transfer-weights tool and the new opt-in attach-shells operation, retargets the three recorded
Mesh2Motion clips with the unchanged retarget tool, and scores every variant against the
artist-authored weights on identical geometry: 6 static poses and 24 sampled clip frames.

    python library/cross_shell_benchmark.py --work DIR --evidence library/evidence/cross-shell-weighting-2026-11-29.json

Measurements are linear-blend proxies on the donor rig; they are not the client motion suite.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import assemble  # noqa: E402
import garment_eval as ge  # noqa: E402
from characterforge import advanced, rigtools  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

ASSETS = ROOT / 'library/assets'
BODY = ASSETS / 'quaternius-superhero-female-fullbody/Superhero_Female_FullBody.gltf'
SLEEVE = ASSETS / 'quaternius-female-peasant-arms/Female_Peasant_Arms.gltf'
CLIPS = ['greeting', 'sitting-idle', 'consume']
ASSEMBLY_SHA = 'cd4d5fe634b6496a4a09b1b37ba9145fe8dac6e756fd198e2fdacf394c4182c3'
REFERENCE_CLIPS_SHA = '17e4120d2f12b746b65b364927c60609fb7b40da01346806becb1753d6dff4ef'
NAIVE_SHA = '116039f0ed6d8b88ad358789728d47e175a78af6569b8da752bc156b6eb018ef'
DIGITS = ('index', 'middle', 'ring', 'pinky', 'thumb')
FRAMES = 8


def sha(b):
    return hashlib.sha256(b).hexdigest()


def file_sha(p):
    return sha(Path(p).read_bytes())


def build_assembly(work):
    out = work / 'assembly.glb'
    if not out.exists():
        data, _ = assemble.assemble([(BODY, ['Superhero_Female']), (SLEEVE, None)])
        out.write_bytes(data)
    assert file_sha(out) == ASSEMBLY_SHA, 'assembly differs from the recorded donor experiment'
    return out


def clips(work):
    out = {}
    for c in CLIPS:
        p = work / f'clip-{c}.glb'
        if not p.exists():
            data, _ = assemble.assemble([(ASSETS / f'm2m-anim-{c}/{c}.glb', None)], include_animations=True)
            p.write_bytes(data)
        out[c] = p
    return out


def retarget_plan(clip):
    g = GLB(clip.read_bytes()); nodes = g.doc['nodes']
    names = {nodes[j]['name'] for j in g.doc['skins'][0]['joints']}
    mapping = {n: {'target': n, 'basis': [0, 0, 0, 1]} for n in names if n not in ('head', 'head_leaf')}
    mapping['head'] = {'target': 'Head', 'basis': [0, 0, 0, 1]}
    ign = sorted({(nodes[c['target']['node']]['name'], c['target']['path']) for c in g.doc['animations'][0]['channels']
                  if c['target']['path'] != 'rotation' or nodes[c['target']['node']]['name'] == 'head_leaf'})
    return {'mapping': mapping, 'source_animation': 0, 'ignore_channels': [list(x) for x in ign], 'max_keys': 1000000}


def with_clips(work, src, tag, clipfiles):
    cur, cs = src, file_sha(src)
    for k, c in enumerate(CLIPS):
        out = work / f'{tag}+clip{k}.glb'
        if out.exists():
            out.unlink()
        plan = dict(retarget_plan(clipfiles[c]), name=c)
        r = rigtools.execute('retarget-rotations', cur, cs, out, plan, clipfiles[c], file_sha(clipfiles[c]))
        cur, cs = out, r['candidate_sha256']
    return cur


# ---------------------------------------------------------------- explicit regions

def classify(asm_path):
    """Explicit, reproducible region rule for the peasant-arms primitive (primitive 1)."""
    g = GLB(asm_path.read_bytes())
    p, pos, faces = g.primitive({'mesh': 0, 'primitive': 1})
    skin = g.doc['skins'][0]; names = [g.doc['nodes'][j]['name'] for j in skin['joints']]
    _, _, rows = advanced.skin_rows(g, p, len(names), len(pos))
    pieces = list(advanced.components(advanced.adjacency(len(pos), faces)))
    piece_of = {}
    for k, c in enumerate(pieces):
        for i in c:
            piece_of[i] = k
    # Position-welded components (coincident rest positions joined): the 'actual welded' shells.
    parent = list(range(len(pieces)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    at = defaultdict(list)
    for i, x in enumerate(pos):
        at[x].append(piece_of[i])
    for group in at.values():
        for k in group[1:]:
            parent[find(k)] = find(group[0])
    welded = defaultdict(list)
    for k in range(len(pieces)):
        welded[find(k)].append(k)
    regions = {}
    for side, sign in (('left', 1), ('right', -1)):
        mine = [k for k in range(len(pieces)) if pos[pieces[k][0]][0] * sign > 0]

        def dom(i):
            return names[max(rows[i].items(), key=lambda kv: kv[1])[0]]
        sleeve = max(mine, key=lambda k: sum(1 for i in pieces[k] if dom(i).startswith('upperarm')))
        main = find(sleeve)
        hand = [k for k in mine if find(k) == main and any(dom(i).startswith(DIGITS) for i in pieces[k])]
        sleeve_pos = {pos[i] for i in pieces[sleeve]}
        cuff = [k for k in mine if find(k) == main and k != sleeve and k not in hand and any(pos[i] in sleeve_pos for i in pieces[k])]
        wraps = [k for k in mine if find(k) == main and k not in hand and k not in cuff and k != sleeve]
        trims = [k for k in mine if find(k) != main]
        ids = lambda ks: sorted(i for k in ks for i in pieces[k])
        regions[side] = {'sleeve': ids([sleeve]), 'cuff': ids(cuff), 'wraps': ids(wraps), 'trims': ids(trims), 'hand': ids(hand),
                         'pieces': {'sleeve': 1, 'cuff': len(cuff), 'wraps': len(wraps), 'trims': len(trims), 'hand': len(hand)},
                         'welded_components': {'sleeve+cuff+wraps+hand': 1, 'detached trims': len({find(k) for k in trims})}}
    return g, p, pos, faces, names, rows, regions


def joint_head(g, name):
    skin = g.doc['skins'][0]; names = [g.doc['nodes'][j]['name'] for j in skin['joints']]
    return advanced.joint_heads(g, skin)[names.index(name)]


def distal_faces(faces, ids, pos, elbow, wrist):
    """Parent faces of the sleeve whose centroid lies past the elbow along the forearm axis."""
    s = set(ids); d = advanced.sub(wrist, elbow); dd = advanced.dot(d, d)
    out = []
    for k, f in enumerate(faces):
        if set(f) <= s:
            c = tuple(sum(pos[i][a] for i in f) / 3 for a in range(3))
            if advanced.dot(advanced.sub(c, elbow), d) / dd > 0.0:
                out.append(k)
    return out


def plan_for(asm_path, variant):
    g, p, pos, faces, names, rows, regions = classify(asm_path)
    plan = {'mesh': 0, 'primitive': 1, 'side_axis': 0, 'parents': [], 'protected': [], 'shells': [], 'max_triangle_tests': 10_000_000}
    for side, s in (('left', 'l'), ('right', 'r')):
        R = regions[side]
        elbow, wrist = joint_head(g, f'lowerarm_{s}'), joint_head(g, f'hand_{s}')
        plan['parents'].append({'id': f'sleeve_{s}', 'side': side, 'vertices': R['sleeve'], 'positions_sha256': advanced.positions_digest(pos, R['sleeve'])})
        plan['protected'].append({'id': f'hand_{s}', 'side': side, 'vertices': R['hand'], 'positions_sha256': advanced.positions_digest(pos, R['hand'])})
        pf = distal_faces(faces, R['sleeve'], pos, elbow, wrist)
        allowed = [f'lowerarm_{s}', f'hand_{s}']
        if variant['scope'] == 'all':
            groups = [('cuff', R['cuff']), ('wraps', R['wraps']), ('trims', R['trims'])]
        elif variant['scope'] == 'band+trims':  # cuff and wraps are welded to each other: one shell
            groups = [('band', sorted(R['cuff'] + R['wraps'])), ('trims', R['trims'])]
        else:
            groups = [(variant['scope'], R[variant['scope']])]
        for gname, ids in groups:
            sh = {'id': f'{gname}_{s}', 'side': side, 'parent': f'sleeve_{s}', 'vertices': ids,
                  'positions_sha256': advanced.positions_digest(pos, ids), 'parent_faces': pf, 'allowed_joints': allowed,
                  'max_distance': variant['max_distance'], 'policy': variant.get('per_group', {}).get(gname, variant['policy']), 'max_role_discard': 0.05,
                  'min_normal_dot': None,
                  'normal_filter_note': 'scoped cuff/trim projection: these shells are double-sided garment cards whose normals point both toward and away from the sleeve, so a normal test would reject the inner face of every band; the projection is restricted instead to explicitly paired distal sleeve faces, one side, two roles, bounded distance'}
            if sh['policy'] == 'ring':
                sh.update(axis_joints=allowed, ring_end_region=f'hand_{s}', ring_end_band=0.02)
            plan['shells'].append(sh)
    return plan, regions


# ---------------------------------------------------------------- numpy evaluator

class Rig:
    """Arrays for numpy skinning on a garment_eval Assembly."""

    def __init__(self, path):
        self.asm = ge.Assembly(path)
        self.names = self.asm.names
        self.P = [np.array(pr['pos']) for pr in self.asm.prims]
        self.F = [np.array(pr['faces']) for pr in self.asm.prims]

    def weights(self, prim):
        W = np.zeros((len(self.P[prim]), len(self.names)))
        ix = {n: k for k, n in enumerate(self.names)}
        for i, w in enumerate(self.asm.prims[prim]['weights']):
            for n, x in w.items():
                W[i, ix[n]] += x
        return W

    def mats(self, D):
        R = np.zeros((len(self.names), 3, 3)); T = np.zeros((len(self.names), 3))
        for k, n in enumerate(self.names):
            if D.get(n) is None:
                R[k] = np.eye(3)
            else:
                R[k] = np.array(D[n][0]); T[k] = np.array(D[n][1])
        return R, T


def skin(P, W, R, T):
    X = np.einsum('jab,vb->vja', R, P) + T[None]
    return np.einsum('vj,vja->va', W, X)


def edges(F):
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    return np.unique(e, axis=0)


def tri_area(P, F):
    return np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2


def score(rig, W_ref, W_c, Wb, labels, poses, body_faces):
    P, F = rig.P[1], rig.F[1]
    E = edges(F); rest_len = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1)
    rest_area = tri_area(P, F)
    elabel = labels[E[:, 0]]; flabel = labels[F[:, 0]]
    # coincident rest positions in different index pieces: seam pairs
    key = defaultdict(list)
    for i, x in enumerate(map(tuple, P)):
        key[x].append(i)
    pairs = np.array([(a, b) for g in key.values() if len(g) > 1 for a in g for b in g if a < b] or [(0, 0)])
    out = {}
    for name, D in poses:
        R, T = rig.mats(D)
        pr, pc = skin(P, W_ref, R, T), skin(P, W_c, R, T)
        row = {}
        for tag, X in (('reference', pr), ('candidate', pc)):
            l = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1)
            torn = l > 2 * np.maximum(rest_len, 1e-9)
            crushed = (tri_area(X, F) < 0.1 * rest_area) & (rest_area > 1e-12)
            row[tag] = {'torn': {k: int((torn & (elabel == k)).sum()) for k in np.unique(labels)},
                        'crushed': {k: int((crushed & (flabel == k)).sum()) for k in np.unique(labels)},
                        'seam_crack_max_m': round(float(np.linalg.norm(X[pairs[:, 0]] - X[pairs[:, 1]], axis=1).max()), 5)}
        dev = np.linalg.norm(pr - pc, axis=1)
        changed = labels != 'other'
        row['deviation'] = {k: {'max_m': round(float(dev[labels == k].max()), 5), 'p95_m': round(float(np.percentile(dev[labels == k], 95)), 5)}
                            for k in np.unique(labels)}
        body = skin(rig.P[0], Wb, R, T)
        bf = [tuple(f) for f in rig.F[0][body_faces]]
        shell_ids = np.where(np.isin(labels, ['cuff', 'wraps', 'trims']))[0]
        row['inside_body_shells'] = {
            'reference': ge.penetration([tuple(x) for x in pr[shell_ids]], [tuple(x) for x in body], [tuple(f) for f in rig.F[0]], body_faces),
            'candidate': ge.penetration([tuple(x) for x in pc[shell_ids]], [tuple(x) for x in body], [tuple(f) for f in rig.F[0]], body_faces)}
        out[name] = row
    return out


def summarize(scores, labels_order):
    rows = []
    for name, r in scores.items():
        tr = sum(r['reference']['torn'].values()); tc = sum(r['candidate']['torn'].values())
        cr = sum(r['reference']['crushed'].values()); cc = sum(r['candidate']['crushed'].values())
        rows.append((name, tr, tc, cr, cc))
    extra = [n for n, tr, tc, cr, cc in rows if tc > tr]
    worse_crush = [n for n, tr, tc, cr, cc in rows if cc > cr]
    return {'samples': len(rows), 'samples_with_additional_torn_edges': extra, 'samples_with_additional_crushed': worse_crush,
            'torn_reference_total': sum(r[1] for r in rows), 'torn_candidate_total': sum(r[2] for r in rows),
            'max_additional_torn_in_a_sample': max((tc - tr for _, tr, tc, _, _ in rows), default=0)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--evidence', type=Path, required=True)
    ap.add_argument('--frames', type=int, default=FRAMES)
    a = ap.parse_args()
    work = a.work; work.mkdir(parents=True, exist_ok=True)
    asm = build_assembly(work); clipfiles = clips(work)
    ref_clips = with_clips(work, asm, 'artist', clipfiles)
    assert file_sha(ref_clips) == REFERENCE_CLIPS_SHA, 'reference clip assembly differs from the recorded experiment'
    g, p, pos, faces, names, rows, regions = classify(asm)
    labels = np.array(['other'] * len(pos), dtype=object)
    for side in regions.values():
        for k in ('sleeve', 'cuff', 'wraps', 'trims', 'hand'):
            labels[side[k]] = k
    # the welded cuff+wraps band is scored under its original labels
    labels = labels.astype(str)
    variants = {
        'naive-transfer (existing transfer-weights, 8 cm, no normal filter)': None,
        'A-project welded band (cuff+wraps) + trims, 2 cm': {'policy': 'project', 'scope': 'band+trims', 'max_distance': 0.02},
        'A-project welded band (cuff+wraps) + trims, 6 cm': {'policy': 'project', 'scope': 'band+trims', 'max_distance': 0.06},
        'A-project cuff only, 2 cm': {'policy': 'project', 'scope': 'cuff', 'max_distance': 0.02},
        'B-ring split cuff/wraps/trims shells (expected refusal: welded pieces split)': {'policy': 'ring', 'scope': 'all', 'max_distance': 0.02},
        'B-ring welded band (cuff+wraps) + trims, sleeve seam to hand skin': {'policy': 'ring', 'scope': 'band+trims', 'max_distance': 0.02},
        'A+B cuff projected, wraps+trims ring (expected refusal: welded pieces split)': {'policy': 'project', 'scope': 'all', 'max_distance': 0.02, 'per_group': {'wraps': 'ring', 'trims': 'ring'}},
    }
    evidence = {'evidence_id': 'cf04-cross-shell-weighting-2026-11-29', 'schema_version': 1,
                'question': 'Can explicit, hash-bound cross-shell attachment weight a detached cuff/trim garment without adding torn edges versus the artist weights?',
                'inputs': {'assembly_sha256': ASSEMBLY_SHA, 'reference_with_clips_sha256': REFERENCE_CLIPS_SHA,
                           'body': str(BODY.relative_to(ROOT)), 'garment': str(SLEEVE.relative_to(ROOT)),
                           'clips': {c: file_sha(ASSETS / f'm2m-anim-{c}/{c}.glb') for c in CLIPS}},
                'regions': {side: {'counts': {k: len(v) for k, v in R.items() if isinstance(v, list)}, 'index_pieces': R['pieces'],
                                   'welded_components': R['welded_components'],
                                   'ids_sha256': {k: hashlib.sha256(json.dumps(v).encode()).hexdigest() for k, v in R.items() if isinstance(v, list)}}
                            for side, R in regions.items()},
                'region_rule': 'Index pieces of primitive 1 split by side (x sign, +X anatomical left). sleeve = piece with most upperarm-dominant vertices; hand (protected) = pieces position-welded to the sleeve shell containing any digit-dominant vertex; cuff = other welded pieces sharing a rest position with the sleeve; wraps = remaining welded pieces; trims = pieces not position-welded to the sleeve shell.',
                'variants': {}}
    rig_ref = Rig(ref_clips)
    W_ref = rig_ref.weights(1); Wb = rig_ref.weights(0)
    body_faces = ge.donor_faces(rig_ref.asm, 0, ge.ARM_CHAIN + ('spine_03', 'spine_02', 'neck'))
    poses = [(n, rig_ref.asm.pose(ops)[0]) for n, ops in ge.POSES.items()]
    for ai, an in enumerate(rig_ref.asm.doc['animations']):
        dur = max(rig_ref.asm.doc['accessors'][s['input']].get('max', [0])[0] for s in an['samplers'])
        for f in range(a.frames):
            t = dur * f / max(a.frames - 1, 1)
            poses.append((f'clip {an["name"]} t={t:.2f}s', rig_ref.asm.clip_pose(ai, t)[0]))
    for vname, v in variants.items():
        tag = 'v%d' % len(evidence['variants'])
        out = work / f'{tag}.glb'
        if out.exists():
            out.unlink()
        if v is None:
            plan = json.loads((ROOT / 'library/evidence/donor-sleeve-transfer-2026-11-29.json').read_text())['transfer_runs']['c1']['plan']
            plan = {k: x for k, x in plan.items() if k not in ('donor_face_count', 'donor_faces_sha256')}
            plan['donor_faces'] = ge.donor_faces(ge.Assembly(asm), 0)
            res = advanced.execute('transfer-weights', plan, asm, ASSEMBLY_SHA, out)
        else:
            plan, _ = plan_for(asm, v)
            try:
                res = advanced.execute('attach-shells', plan, asm, ASSEMBLY_SHA, out)
            except ValueError as e:  # a refusal is evidence, not an error
                res = {'status': 'refused', 'reason': str(e), 'plan_sha256': hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()}
        rec = {'status': res['status'], 'plan_sha256': res.get('plan_sha256'), 'operation': 'transfer-weights' if v is None else 'attach-shells',
               'parameters': v}
        if res['status'] != 'candidate-unvalidated':
            rec['reason'] = res.get('reason'); evidence['variants'][vname] = rec; print(vname, 'REFUSED', rec['reason']); continue
        rec['candidate_sha256'] = res['candidate_sha256']
        if v is None:
            rec['matches_recorded_naive_candidate'] = res['candidate_sha256'] == NAIVE_SHA
            rec['detail'] = {k: res['detail'][k] for k in ('matched', 'inpainted', 'max_discarded_weight')}
        else:
            rec['detail'] = res['detail']
        cc = with_clips(work, out, tag, clipfiles)
        rec['candidate_with_clips_sha256'] = file_sha(cc)
        W_c = Rig(cc).weights(1)
        # protected and parent identity on decoded rows
        same = lambda k: bool(np.array_equal(W_ref[labels == k], W_c[labels == k]))
        rec['identity'] = {'hand_rows_identical': same('hand'), 'sleeve_rows_identical': same('sleeve')}
        rec['coverage'] = {k: int((np.abs(W_c[labels == k] - W_ref[labels == k]).sum(1) > 1e-6).sum()) for k in ('sleeve', 'cuff', 'wraps', 'trims', 'hand')}
        digits = [k for k, n in enumerate(rig_ref.names) if n.startswith(DIGITS)]
        rec['digit_mass_on_fabric_max'] = round(float(W_c[np.isin(labels, ['sleeve', 'cuff', 'wraps', 'trims'])][:, digits].sum(1).max()), 5)
        torso = [k for k, n in enumerate(rig_ref.names) if not ge.chain_joint(n)]
        rec['torso_drag_max_on_fabric'] = round(float(W_c[np.isin(labels, ['cuff', 'wraps', 'trims'])][:, torso].sum(1).max()), 5)
        sc = score(rig_ref, W_ref, W_c, Wb, labels, poses, body_faces)
        rec['samples'] = sc
        rec['summary'] = summarize(sc, None)
        crack = max(r['candidate']['seam_crack_max_m'] - r['reference']['seam_crack_max_m'] for r in sc.values())
        pen = max(r['inside_body_shells']['candidate'] - r['inside_body_shells']['reference'] for r in sc.values())
        rec['seam_crack_increase_max_m'] = round(crack, 5); rec['shell_penetration_increase_max'] = pen
        rec['promotion_rule'] = ('zero additional torn edges versus artist in every matched sample, no additional crushed triangles, protected hand identical, '
                                 'and no welded seam opening wider than the artist reference (tolerance 0.1 mm)')
        rec['promotable'] = (not rec['summary']['samples_with_additional_torn_edges'] and not rec['summary']['samples_with_additional_crushed']
                             and rec['identity']['hand_rows_identical'] and crack <= 1e-4)
        evidence['variants'][vname] = rec
        print(vname, rec['summary'], 'promotable' if rec['promotable'] else 'not promotable')
    evidence['pose_definitions'] = ge.POSES
    evidence['sample_count'] = len(poses)
    evidence['limits'] = ('Linear-blend proxy on the donor rig and the three retargeted CC0 clips; torn = edge longer than twice rest (Workshop criterion), '
                          'crushed = triangle area below 10% of rest. The meshopt decoder used for the clips has internal consistency checks only. '
                          'Penetration is counted for attached-shell vertices against arm/upper-torso body faces relative to the artist reference. '
                          'Not the client motion suite.')
    evidence['production_approved'] = False
    a.evidence.write_text(json.dumps(evidence, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
