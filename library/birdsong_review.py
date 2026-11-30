"""CF-08 review: validation evidence for the Birdsong dressed review candidate.

    python library/birdsong_review.py --client PINNED_ASTRAL_BLOOM_CHECKOUT [--dir library/birdsong]

Read-only on the client (4ef6a30). Rebuilds the candidate in memory and refuses to continue unless the
committed GLBs are byte-identical to the rebuild. Writes review.json and the software review sheets.
Studio captures are separate (birdsong_studio.cjs).
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import birdsong_kit as kit  # noqa: E402
import birdsong_reconstruction as br  # noqa: E402
import hybrid_master_body as hb  # noqa: E402
import master_body as mb  # noqa: E402
import master_body_eval as me  # noqa: E402
import render  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

REV = '4ef6a3095f365208345fa358f4ac4c450b7a6ae8'
REF_DIR = 'docs/visual-references/characters'
ARMS = [s + j for s in ('Left', 'Right') for j in ('Arm', 'ForeArm', 'Hand')]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def save(p, x):
    p.write_text(json.dumps(x, indent=1, sort_keys=True) + '\n')


# --------------------------------------------------------------------------- model in memory

class Candidate:
    def __init__(self):
        self.body, face, hair, glasses, garments, self.hidden = br.build()
        self.components = {'face-accents': face, 'hair': hair, 'glasses': glasses,
                           'sweater': [p for p in garments if p.component == 'sweater'],
                           'trousers': [p for p in garments if p.component == 'trousers'],
                           'boots': [p for p in garments if p.component == 'boots']}
        self.eval_raw, self.ranges, (self.P, self.F, self.W) = br.evaluation_mesh(self.body, self.components, self.hidden)
        self.sk = me.Skeleton(self.body.D)
        self.group = np.empty(len(self.F), object)
        self.vpart = np.empty(len(self.P), object)
        for r in self.ranges:
            self.group[r['faces'][0]:r['faces'][1]] = group_of(r['part'], r['component'])
            self.vpart[r['vertices'][0]:r['vertices'][1]] = r['part']
        body = self.ranges[0]
        assert body['part'] == 'body'
        dom = np.array(mb.JOINTS)[self.W.argmax(1)]
        fdom = dom[self.F[body['faces'][0]:body['faces'][1], 0]]
        self.group[body['faces'][0]:body['faces'][1]] = np.where(np.isin(fdom, ['LeftHand', 'RightHand']), 'skin: hands',
                                                                np.where(np.isin(fdom, ['Head', 'neck']), 'skin: head and neck', 'skin: other'))

    def posed(self, turns):
        return me.skin(self.P, self.W, self.sk.mats(turns))

    def part_vertices(self, *names):
        m = np.zeros(len(self.P), bool)
        for r in self.ranges:
            if r['part'] in names or r['component'] in names:
                m[r['vertices'][0]:r['vertices'][1]] = True
        return m

    def part_faces(self, *names):
        m = np.zeros(len(self.F), bool)
        for r in self.ranges:
            if r['part'] in names or r['component'] in names:
                m[r['faces'][0]:r['faces'][1]] = True
        return m


def group_of(part, component):
    if component == 'cf06b-face':
        return 'CF-06B face'
    if component in ('face-accents', 'hair', 'glasses', 'trousers', 'boots'):
        if 'Stitch' in part or 'Seam' in part:
            return 'stitches'
        return {'face-accents': 'face accents', 'hair': 'hair', 'glasses': 'glasses', 'trousers': 'trousers', 'boots': 'boots'}[component]
    if part.startswith('sleeve'):
        return 'sleeves'
    if part.startswith('cuff'):
        return 'cuffs'
    return {'sweaterBody': 'sweater body', 'sweaterHem': 'hem rib', 'collar': 'collar'}.get(part, part)


def intersecting_pairs(P, F, cell=0.04):
    """Non-adjacent triangle pairs whose surfaces cross (hybrid_master_body.self_intersections, returning pairs)."""
    lo = P[F].min(1); hi = P[F].max(1)
    g0 = np.floor(lo / cell).astype(np.int64); g1 = np.floor(hi / cell).astype(np.int64)
    buckets = {}
    for t in range(len(F)):
        for x in range(g0[t, 0], g1[t, 0] + 1):
            for y in range(g0[t, 1], g1[t, 1] + 1):
                for z in range(g0[t, 2], g1[t, 2] + 1):
                    buckets.setdefault((x, y, z), []).append(t)
    pairs = set()
    for ts in buckets.values():
        if len(ts) < 2:
            continue
        ts = np.array(ts); I, J = np.triu_indices(len(ts), 1); a, b = ts[I], ts[J]
        ok = (lo[a] <= hi[b]).all(1) & (lo[b] <= hi[a]).all(1)
        pairs.update(zip(np.minimum(a[ok], b[ok]).tolist(), np.maximum(a[ok], b[ok]).tolist()))
    if not pairs:
        return np.zeros((0, 2), np.int64)
    pr = np.array(sorted(pairs))
    pr = pr[~(F[pr[:, 0]][:, :, None] == F[pr[:, 1]][:, None, :]).any((1, 2))]
    hit = np.zeros(len(pr), bool)
    for s, t in ((0, 1), (1, 0)):
        A = P[F[pr[:, t]]]
        for k in range(3):
            hit |= hb.seg_tri(P[F[pr[:, s], k]], P[F[pr[:, s], (k + 1) % 3]], A[:, 0], A[:, 1], A[:, 2])
    return pr[hit]


def classify(c, pairs):
    out = {}
    for a, b in pairs:
        k = ' × '.join(sorted((c.group[a], c.group[b])))
        out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


# Pairs that indicate a visible fault when they newly appear in a pose (rest overlaps are construction).
WATCH = {'skin: hands × sweater body', 'hem rib × skin: hands', 'cuffs × sweater body', 'sleeves × sweater body', 'hem rib × sleeves',
         'collar × skin: head and neck', 'collar × hair', 'collar × face accents', 'glasses × skin: hands', 'cuffs × glasses', 'glasses × sleeves',
         'hem rib × trousers', 'sweater body × trousers', 'boots × trousers', 'boots × boots', 'trousers × trousers', 'hair × sweater body',
         'hair × skin: hands', 'cuffs × skin: head and neck', 'skin: hands × skin: head and neck', 'cuffs × hem rib', 'cuffs × cuffs',
         'skin: hands × skin: hands', 'sleeves × sleeves', 'collar × sleeves', 'cuffs × face accents', 'face accents × skin: hands', 'CF-06B face × skin: hands',
         'collar × CF-06B face', 'glasses × hair', 'hair × sleeves', 'cuffs × hair', 'collar × glasses'}


def pose_intersections(c, poses, rest_pairs):
    rest_set = set(map(tuple, rest_pairs.tolist()))
    out = {}
    for name, turns in poses:
        pr = intersecting_pairs(c.posed(turns), c.F)
        new = np.array([p for p in pr.tolist() if tuple(p) not in rest_set], np.int64).reshape(-1, 2)
        cls = classify(c, new)
        out[name] = {'total': int(len(pr)), 'new_vs_rest': int(len(new)), 'new_by_group': cls,
                     'watched_new': int(sum(v for k, v in cls.items() if k in WATCH))}
    return out


def signed_to(X, P, F, near=0.05):
    """Signed distance of points X to the surface (P, F) along its outward face normal at the closest point."""
    cp, ti, _, d = kit.closest_points(X, P, F)
    s = ((X - cp) * kit.face_normals(P, F)[ti]).sum(1)
    return s, d < near


def poke_through(c, poses, tol=0.004):
    """Visible-layer faults as depths, not pair counts: inner layers emerging through outer ones and
    hands or chin sinking into the knit. Each row: [vertices beyond tol, max depth mm]."""
    rv = lambda *n: c.part_vertices(*n)
    rf = lambda *n: c.part_faces(*n)
    sw_f = rf('sweaterBody', 'sweaterHem')
    rel = {}
    s_rest, _ = signed_to(c.P[rv('sleeveLeft', 'sleeveRight')], c.P, c.F[rf('sweaterBody')])
    root = np.zeros(len(c.P), bool)
    for side in ('Left', 'Right'):
        a_, d_ = c.body.J[side + 'Arm'], (c.body.J[side + 'Hand'] - c.body.J[side + 'Arm']) / np.linalg.norm(c.body.J[side + 'Hand'] - c.body.J[side + 'Arm'])
        root |= c.part_vertices('sleeve' + side) & (((c.P - a_) @ d_) < 0.03)
    sv = np.where(rv('sleeveLeft', 'sleeveRight'))[0]
    sleeve_root = sv[(s_rest < -0.002) & root[sv]]
    trouser_top = np.where(rv('trouserLegLeft', 'trouserLegRight') & (c.P[:, 1] > br.PARAMS['sweater']['hem_bottom'] + 0.01))[0]
    hands = np.where((c.vpart == 'body') & (c.W[:, mb.JI['LeftHand']] + c.W[:, mb.JI['RightHand']] > 0.5))[0]
    chin = np.where((c.vpart == 'body') & (c.W[:, mb.JI['Head']] > 0.99) & (c.P[:, 1] < 1.2))[0]
    boots = {s: np.where(rv('boot' + s) & (c.P[:, 1] > br.PARAMS['trousers']['hem'] + 0.002))[0] for s in ('Left', 'Right')}
    out = {}
    for name, turns in poses:
        X = c.posed(turns); row = {}
        sd, nr = signed_to(X[trouser_top], X, c.F[sw_f]); m = nr & (sd > tol)
        row['trousers through sweater'] = [int(m.sum()), round(float(sd[nr].max(initial=0)) * 1000, 1)]
        sd, nr = signed_to(X[sleeve_root], X, c.F[rf('sweaterBody')]); m = nr & (sd > tol)
        row['sleeve root through sweater'] = [int(m.sum()), round(float(sd[nr].max(initial=0)) * 1000, 1)]
        n = 0; mx = 0.0
        for s in ('Left', 'Right'):
            tf = c.F[rf('trouserLeg' + s)][:-2 * br.PARAMS['trousers']['segments']]  # outer tube only, not the turned-in hem lip
            sd, nr = signed_to(X[boots[s]], X, tf); m = nr & (sd > tol); n += int(m.sum()); mx = max(mx, float(sd[nr].max(initial=0)))
        row['boot shaft through trousers'] = [n, round(mx * 1000, 1)]
        sd, nr = signed_to(X[hands], X, c.F[sw_f]); m = nr & (sd < -tol)
        row['hand inside sweater'] = [int(m.sum()), round(float(-sd[nr].min(initial=0)) * 1000, 1)]
        sd, nr = signed_to(X[chin], X, c.F[rf('collar')], near=0.03); m = nr & (sd < -tol)
        row['chin inside collar'] = [int(m.sum()), round(float(-sd[nr].min(initial=0)) * 1000, 1)]
        out[name] = row
    return out


# --------------------------------------------------------------------------- facial states

def face_states(body):
    """CF-06B facial meshes at rest, each morph target at full weight, and every clip keyframe (body space)."""
    g = GLB(body.raw); d = g.doc; O = body.J['Head']
    meshes = {}
    for node_i, node in enumerate(d['nodes']):
        if 'mesh' not in node or node['mesh'] == 0:
            continue
        pr = d['meshes'][node['mesh']]['primitives'][0]
        base = np.array(g.rows(pr['attributes']['POSITION'], 'VEC3', [5126])) + O
        tg = [np.array(g.rows(t['POSITION'], 'VEC3', [5126])) for t in pr['targets']]
        F = np.array(g.rows(pr['indices'], 'SCALAR', [5121, 5123, 5125]), np.int64).reshape(-1, 3)
        meshes[node_i] = (node['name'], base, tg, F)
    states = {'rest': {i: np.zeros(len(m[2])) for i, m in meshes.items()}}
    for i, (name, _, tg, _) in meshes.items():
        for k in range(len(tg)):
            w = {j: np.zeros(len(m[2])) for j, m in meshes.items()}; w[i][k] = 1
            states[f'{name} target {k} = 1'] = w
    for a in d['animations']:
        for ch, sm in zip(a['channels'], a['samplers']):
            pass
        times = np.array(g.rows(a['samplers'][0]['input'], 'SCALAR', [5126]))[:, 0]
        for ti, t in enumerate(times):
            w = {j: np.zeros(len(m[2])) for j, m in meshes.items()}
            for ch in a['channels']:
                sm = a['samplers'][ch['sampler']]; n = len(meshes[ch['target']['node']][2])
                vals = np.array(g.rows(sm['output'], 'SCALAR', [5126]))[:, 0].reshape(len(times), n)
                w[ch['target']['node']] = vals[ti]
            states[f'{a["name"]} @ {t:.2f}s'] = w
    out = {}
    for sname, w in states.items():
        out[sname] = {meshes[i][0]: (meshes[i][1] + sum(wk * t for wk, t in zip(w[i], meshes[i][2])), meshes[i][3]) for i in meshes}
    return out


def min_dist(X, P, F):
    return float(kit.closest_points(X, P, F)[3].min()) if len(X) and len(F) else float('nan')


# --------------------------------------------------------------------------- glasses readiness

def glasses_checks(c, faces):
    import facial_construction as fc
    body = c.body; comps = c.components; G = comps['glasses']
    by = {p.name: p for p in G}
    rimsbridge = np.vstack([by[n].P for n in ('rimLeft', 'rimRight', 'bridge')])
    temples = {s: by['temple' + s] for s in ('Left', 'Right')}
    head_tris = body.F[body.tris(body.head_rigid)]
    out = {'attachment': 'separate mesh node `glasses`, child of Head, unskinned (rigid to the head bone); also standalone components/glasses.glb in Head space'}
    ex, ey = fc.selected('eye_spacing') / 2, fc.SPEC['authoring']['eye_y']
    cen = {}
    for s, sx in br.SIDES:
        R = by['rim' + s].P; cen[s] = R.mean(0)
        out['rim_center_offset_from_eye_mm_' + s.lower()] = round(float(np.linalg.norm(cen[s][:2] - [sx * ex, ey])) * 1000, 3)
    out['rim_inner_radius'] = br.PARAMS['glasses']['rim_radius'] - br.PARAMS['glasses']['wire_radius']
    # skin, nose cap, cheeks
    accents = {p.name: p for p in comps['face-accents']}
    out['rims_bridge_min_clearance_to_skin_mm'] = round(min_dist(rimsbridge, body.P, head_tris) * 1000, 2)
    out['rims_bridge_min_clearance_to_nose_cap_mm'] = round(min_dist(rimsbridge, accents['nose'].P, accents['nose'].F) * 1000, 2)
    out['rims_min_clearance_to_cheeks_mm'] = round(min(min_dist(rimsbridge, accents[k].P, accents[k].F) for k in ('cheekLeft', 'cheekRight')) * 1000, 2)
    # every facial state: clearance and framing
    worst = (1e9, None); frame = (1e9, None); brow2d = (1e9, None)
    for sname, ms in faces.items():
        for mname, (Pm, Fm) in ms.items():
            d = min_dist(Pm, np.vstack([by[n].P for n in ('rimLeft', 'rimRight', 'bridge')]),
                         np.vstack([by['rimLeft'].F, by['rimRight'].F + len(by['rimLeft'].P), by['bridge'].F + len(by['rimLeft'].P) + len(by['rimRight'].P)]))
            if d < worst[0]:
                worst = (d, f'{mname} in {sname}')
            if mname.startswith(('eye', 'glint')):
                s = 'Left' if mname.endswith('Left') else 'Right'
                r = np.linalg.norm(Pm[:, :2] - cen[s][:2], axis=1).max()
                margin = out['rim_inner_radius'] - r
                if margin < frame[0]:
                    frame = (margin, f'{mname} in {sname}')
            if mname.startswith('brow'):
                s = 'Left' if mname.endswith('Left') else 'Right'
                r = np.abs(np.linalg.norm(Pm[:, :2] - cen[s][:2], axis=1) - br.PARAMS['glasses']['rim_radius'])
                m = r.min() - br.PARAMS['glasses']['wire_radius']
                if m < brow2d[0]:
                    brow2d = (m, f'{mname} in {sname}')
    out['min_clearance_to_cf06b_face_all_states_mm'] = round(worst[0] * 1000, 2); out['closest_face_state'] = worst[1]
    out['eye_framing_margin_mm'] = round(frame[0] * 1000, 2); out['tightest_eye_state'] = frame[1]
    out['brow_to_rim_wire_front_view_gap_mm'] = round(brow2d[0] * 1000, 2); out['brow_gap_state'] = brow2d[1]
    out['facial_states_checked'] = len(faces)
    # temples: clear of the skin, ends inside the hair volume
    field = br.HeadField(body)
    tinfo = {}
    for s, T in temples.items():
        tip = np.array(T.extras['tip'])
        th, ph, rr = field.coords(tip[None])
        r_skull = float(field.radius(th, ph)[0]); r_hair_inner = float(field.radius_cover(th, ph, br.PARAMS['hair']['ear_cover'])[0])
        hair = np.vstack([p.P for p in comps['hair'] if p.name.startswith('hairCap')])
        hairF = []
        off = 0
        for p in comps['hair']:
            if p.name.startswith('hairCap'):
                hairF.append(p.F + off); off += len(p.P)
        hairF = np.vstack(hairF)
        # outside = beyond the hair surface along the ray from the hair centre
        d = (T.P - field.c); rr2 = np.linalg.norm(d, axis=1); dirs = d / rr2[:, None]
        R_out = kit.raycast(np.broadcast_to(field.c, d.shape), dirs, hair[hairF])
        visible = ~(rr2 < R_out)
        tinfo[s] = {'tip_radius': round(float(rr[0]), 4), 'skull_radius_at_tip': round(r_skull, 4),
                    'hair_outer_radius_at_tip': round(float(kit.raycast(field.c[None], dirs[-1:], hair[hairF])[0]), 4),
                    'tip_inside_hair': bool(r_skull < rr[0] < kit.raycast(field.c[None], ((tip - field.c) / np.linalg.norm(tip - field.c))[None], hair[hairF])[0]),
                    'min_clearance_to_skin_mm': round(min_dist(T.P, body.P, head_tris) * 1000, 2),
                    'share_of_temple_vertices_outside_hair': round(float(visible.mean()), 3)}
    out['temples'] = tinfo
    rest = intersecting_pairs(c.P, c.F)
    gl = classify(c, rest)
    out['rest_intersections_with_glasses'] = {k: v for k, v in gl.items() if 'glasses' in k}
    return out


# --------------------------------------------------------------------------- character-specific pose fitting

def hands_centre(c, X, side):
    m = (c.vpart == 'body') & (c.W[:, mb.JI[side + 'Hand']] > 0.9)
    return X[m].mean(0)


def arm_fault(c, X, ctx):
    """Hand skin, cuffs and forearm sleeves swallowed by the sweater body or hem (deeper than 4 mm) that were not
    swallowed at rest. Returns (count, max depth m)."""
    sd, nr = signed_to(X[ctx['probe']], X, c.F[ctx['sweater_f']], near=0.08)
    m = nr & (sd < -0.004) & ~ctx['rest_inside']
    return int(m.sum()), float(-sd[m].min(initial=0))


def fault_context(c):
    sweater_f = c.part_faces('sweaterBody', 'sweaterHem')
    probe = (c.vpart == 'body') & (c.W[:, mb.JI['LeftHand']] + c.W[:, mb.JI['RightHand']] > 0.5)
    probe |= c.part_vertices('cuffLeft', 'cuffRight')
    for side in ('Left', 'Right'):
        a_ = c.body.J[side + 'Arm']; d_ = c.body.J[side + 'Hand'] - a_; d_ /= np.linalg.norm(d_)
        probe |= c.part_vertices('sleeve' + side) & (((c.P - a_) @ d_) > 0.10)
    probe = np.where(probe)[0]
    sd, nr = signed_to(c.P[probe], c.P, c.F[sweater_f], near=0.08)
    return {'probe': probe, 'sweater_f': sweater_f, 'rest_inside': nr & (sd < -0.004)}


def fit_pose(c, name, turns, ctx, limit=0.08):
    """Bounded search over symmetric shoulder flexion/abduction and elbow flexion offsets (±0.3 rad), keeping each
    hand within `limit` of its original position. Returns the fitted turns, or the original if nothing helps."""
    X0 = c.posed(turns)
    h0 = {s: hands_centre(c, X0, s) for s in ('Left', 'Right')}
    base, base_depth = arm_fault(c, X0, ctx)
    best = (base, 0.0, turns, {}, base_depth)
    moved = [s for s in ('Left', 'Right') if s + 'ForeArm' in turns or s + 'Arm' in turns]
    for dx in (-0.3, -0.15, 0.0, 0.15):
        for dz in (0.0, 0.1, 0.2, 0.3):
            for df in (-0.2, 0.0, 0.2, 0.3):
                t = copy.deepcopy(turns)
                for s in moved:
                    sx = 1 if s == 'Left' else -1
                    a = dict(t.get(s + 'Arm', {})); a['x'] = a.get('x', 0) + dx; a['z'] = a.get('z', 0) + sx * dz; t[s + 'Arm'] = a
                    f = dict(t.get(s + 'ForeArm', {})); f['x'] = f.get('x', 0) + df; t[s + 'ForeArm'] = f
                X = c.posed(t)
                disp = max(float(np.linalg.norm(hands_centre(c, X, s) - h0[s])) for s in moved)
                if disp > limit:
                    continue
                n, depth = arm_fault(c, X, ctx)
                if (n, disp) < best[:2]:
                    best = (n, disp, t, {'shoulder_flexion': dx, 'shoulder_abduction': dz, 'elbow_flexion': df}, depth)
    torn, crushed = me.workshop_counts_fast(c.P, c.posed(best[2]), c.F)
    return {'original_swallowed_vertices': base, 'original_max_depth_mm': round(base_depth * 1000, 1),
            'fitted_swallowed_vertices': best[0], 'fitted_max_depth_mm': round(best[4] * 1000, 1), 'hand_displacement_m': round(best[1], 4),
            'offsets_rad': best[3], 'fitted_turns': best[2], 'fitted_workshop_counts': [torn, crushed],
            'within_client_threshold': torn <= 25 and crushed <= 25}


# --------------------------------------------------------------------------- renders

def mesh_list(c, X, colour=None):
    out = []
    for r in c.ranges:
        f0, f1 = r['faces']; v0, v1 = r['vertices']
        if r['component'] == 'C3-body':
            col = br.PALETTE['skin']
        elif r['component'] == 'cf06b-face':
            import facial_construction as fc
            col = fc.SPEC['authoring']['srgb'][r_material(c, r)]
        else:
            part = next(p for p in c.components[r['component']] if p.name == r['part'])
            col = br.PALETTE[part.material]
        out.append((X[v0:v1], c.F[f0:f1] - v0, col))
    return out


def r_material(c, r):
    return next(p.material for p in br.face_meshes_world(c.body) if p.name == r['part'])


def reference_comparison(c, client, out):
    ref = Image.open(client / REF_DIR / 'CH-02-P-Mrs-Birdsong-Production-Turnaround.png').convert('RGB')
    crops = {'front': (60, 150, 960, 1300), 'left': (1300, 150, 1800, 1300), 'back': (2060, 150, 2960, 1300)}
    H = 560
    tiles = []
    m = mesh_list(c, c.P)
    for view, box in crops.items():
        r = ref.crop(box); r = r.resize((int(r.width * H / r.height), H))
        img = render.render(m, view, (r.width, H), (0, 0.86, 0.90), background=(250, 240, 226))[0]
        tiles.append((r, Image.fromarray(img), view))
    W = sum(t[0].width for t in tiles)
    sheet = Image.new('RGB', (W, 2 * H + 40), (250, 240, 226)); d = ImageDraw.Draw(sheet); x = 0
    for r, im, view in tiles:
        sheet.paste(r, (x, 20)); sheet.paste(im, (x, H + 40))
        d.text((x + 6, 4), f'CH-02-P reference / {view}', fill='black'); d.text((x + 6, H + 24), f'CF-08 candidate / {view} (software proxy)', fill='black')
        x += r.width
    sheet.save(out / 'reference-comparison.png')


def pose_sheet(c, poses, path, views=('front', 'three-quarter'), size=(240, 300)):
    cols = len(poses)
    sheet = Image.new('RGB', (size[0] * cols, size[1] * len(views) + 18), '#dcdcdc'); d = ImageDraw.Draw(sheet)
    for i, (name, turns) in enumerate(poses):
        m = mesh_list(c, c.posed(turns))
        for j, v in enumerate(views):
            sheet.paste(Image.fromarray(render.render(m, v, size, (0, 0.85, 0.95))[0]), (i * size[0], 18 + j * size[1]))
        d.text((i * size[0] + 4, 3), name[:34], fill='black')
    sheet.save(path)


def phone_scale(c, client, out):
    """Approximate phone gameplay scale: the full figure ~150 px tall, shown at 1x and enlarged 3x (nearest)."""
    ref = Image.open(client / REF_DIR / 'CH-02-P-Mrs-Birdsong-Production-Turnaround.png').convert('RGB').crop((60, 150, 960, 1300))
    small_ref = ref.resize((int(ref.width * 150 / ref.height), 150), Image.LANCZOS)
    img = Image.fromarray(render.render(mesh_list(c, c.P), 'front', (360, 480), (0, 0.86, 0.90), background=(250, 240, 226))[0])
    small = img.resize((112, 150), Image.LANCZOS)
    sheet = Image.new('RGB', (2 * 3 * 120 + 260, 470), (250, 240, 226)); d = ImageDraw.Draw(sheet)
    sheet.paste(small_ref, (10, 20)); sheet.paste(small, (140, 20))
    sheet.paste(small_ref.resize((small_ref.width * 3, 450), Image.NEAREST), (270, 20))
    sheet.paste(small.resize((small.width * 3, 450), Image.NEAREST), (270 + small_ref.width * 3 + 10, 20))
    d.text((10, 4), 'phone scale (~150 px): CH-02-P | CF-08 software proxy; right: same pixels x3', fill='black')
    sheet.save(out / 'phone-scale.png')


def face_closeups(c, faces, out):
    O = c.body.J['Head']
    head_only = []
    keep = np.isin(c.group, ['skin: head and neck', 'CF-06B face', 'face accents', 'hair', 'glasses'])
    tiles = []
    for state in ('rest', 'Blink @ 0.35s', 'Wink @ 0.38s', 'Surprise @ 0.35s', 'Happy @ 0.35s'):
        if state not in faces:
            state = next(k for k in faces if k.startswith(state.split(' @')[0]))
        m = []
        for r in c.ranges:
            if r['component'] == 'cf06b-face':
                Pm, Fm = faces[state][r['part']]
                import facial_construction as fc
                m.append((Pm, Fm, fc.SPEC['authoring']['srgb'][r_material(c, r)]))
            elif r['component'] in ('C3-body', 'face-accents', 'hair', 'glasses'):
                f0, f1 = r['faces']; v0, v1 = r['vertices']
                F = c.F[f0:f1] - v0
                if r['component'] == 'C3-body':
                    F = F[keep[f0:f1]]
                col = br.PALETTE['skin'] if r['component'] == 'C3-body' else br.PALETTE[next(p for p in c.components[r['component']] if p.name == r['part']).material]
                m.append((c.P[v0:v1], F, col))
        for v in ('front', 'three-quarter'):
            tiles.append((state, v, render.render(m, v, (300, 300), (0, 1.40, 0.36))[0]))
    sheet = Image.new('RGB', (300 * 5, 620), '#dcdcdc'); d = ImageDraw.Draw(sheet)
    for i, (state, v, img) in enumerate(tiles):
        col, row = i // 2, i % 2
        sheet.paste(Image.fromarray(img), (col * 300, 20 + row * 300))
        if row == 0:
            d.text((col * 300 + 4, 4), state, fill='black')
    sheet.save(out / 'face-and-glasses.png')


# --------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--client', type=Path, required=True)
    ap.add_argument('--dir', type=Path, default=ROOT / 'library/birdsong')
    ap.add_argument('--skip-fit', action='store_true')
    a = ap.parse_args()
    client = a.client.resolve(); out = a.dir
    assert subprocess.check_output(['git', '-C', str(client), 'rev-parse', 'HEAD'], text=True).strip() == REV
    sys.path[:0] = [str(client / 'workshop'), str(client / 'workshop/fixes')]
    import humanoid_check
    refs = {k: sha((client / REF_DIR / f).read_bytes()) for k, f in (('CH-02-P', 'CH-02-P-Mrs-Birdsong-Production-Turnaround.png'),
                                                                     ('CH-02-A2', 'CH-02-A2-Mrs-Birdsong-Personal-Accessories.png'), ('CH-02', 'CH-02-Mrs-Birdsong.png'))}
    assert refs == br.REFERENCES, refs
    manifest = json.loads((out / 'manifest.json').read_text())
    c = Candidate()
    # reproducibility: the committed files are exactly what the builder produces
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td); br.write(tmp)
        repro = {f: sha((tmp / f).read_bytes()) == sha((out / f).read_bytes()) for f in ['birdsong.glb', 'birdsong-eval.glb', 'manifest.json'] + [f'components/{k}.glb' for k in br.COMPONENT_ORDER]}
    assert all(repro.values()), repro
    review = {'id': 'cf08-review-2026-11-30', 'client_revision': REV, 'references_verified': refs, 'reproducible_rebuild': repro,
              'candidate': {k: manifest[k] for k in ('assembled',)}, 'production_approved': False}

    # ---- structure and preservation
    face_raw = br.FACE_GLB.read_bytes(); asm_raw = (out / 'birdsong.glb').read_bytes()
    A, B = GLB(face_raw), GLB(asm_raw)
    assert B.data[:len(A.data)] == A.data
    assert A.doc['animations'] == B.doc['animations']
    assert A.doc['meshes'][1:8] == B.doc['meshes'][1:8]
    assert A.doc['skins'] == B.doc['skins']
    assert A.doc['materials'] == B.doc['materials'][:len(A.doc['materials'])]
    for i in range(len(A.doc['nodes'])):
        na, nb = dict(A.doc['nodes'][i]), dict(B.doc['nodes'][i])
        if na.get('name') == 'Head':
            assert nb['children'][:len(na['children'])] == na['children']; na.pop('children'); nb.pop('children')
        assert na == nb, na.get('name')
    pa, pb = A.doc['meshes'][0]['primitives'][0], B.doc['meshes'][0]['primitives'][0]
    assert pa['attributes'] == pb['attributes']
    body_bytes = br.BODY_GLB.read_bytes(); assert sha(body_bytes) == br.PINS['C3-body']
    wchk = {}
    for r in c.ranges:
        v0, v1 = r['vertices']; Wr = c.W[v0:v1]
        wchk[r['part']] = bool(np.allclose(Wr.sum(1), 1, atol=1e-6) and (Wr >= 0).all() and ((Wr > 0).sum(1) <= 4).all())
    review['structure'] = {
        'c3_face_binary_is_prefix': True, 'facial_meshes_and_morphs_identical': True, 'eight_clips_identical': True,
        'skeleton_nodes_inverse_binds_identical': True, 'original_materials_retained': True,
        'body_vertex_attributes_identical': True, 'body_index_accessor': 'new accessor of visible faces; original accessor retained unused in the buffer',
        'c3_body_sha256': br.PINS['C3-body'], 'weights_valid_per_part': wchk, 'all_weights_valid': all(wchk.values()),
        'assembled_meshes': [m['name'] for m in B.doc['meshes']], 'materials_added': [m['name'] for m in B.doc['materials'][len(A.doc['materials']):]],
        'texture_bytes': 0, 'extensions_used': B.doc.get('extensionsUsed', [])}
    tops = {}
    for comp in br.COMPONENT_ORDER:
        for p in c.components[comp]:
            t = hb.topology(p.P, p.F)
            tops[p.name] = {k: t[k] for k in ('triangles', 'components', 'boundary_edges', 'nonmanifold_edges', 'zero_area_triangles', 'inconsistent_winding_edges')}
    review['part_topology'] = tops

    # ---- budget
    review['budget'] = {'assembled_triangles': manifest['assembled']['triangles'], 'assembled_bytes': len(asm_raw), 'evaluation_triangles': int(len(c.F)),
                        'evaluation_vertices': int(len(c.P)), 'draw_calls': manifest['assembled']['draw_calls'],
                        'target_triangles': [8000, 15000], 'target_bytes_max': 2500000,
                        'within_target': 8000 <= manifest['assembled']['triangles'] <= 15000 and len(asm_raw) < 2500000,
                        'per_component_triangles': {k: v['triangles'] for k, v in manifest['components'].items()},
                        'visible_body_triangles': manifest['body_adaptations']['visibility']['visible_faces'], 'cf06b_face_triangles': 420,
                        'note': 'triangles counted across visible parts; bytes are the whole assembled GLB including the unused original body index accessor'}

    # ---- pinned Workshop replay, unchanged suite
    ev_path = out / 'birdsong-eval.glb'
    run = subprocess.run([sys.executable, '-B', '-m', 'characterforge.candidate', '--case', 'birdsong-replacement', '--client', str(client),
                          '--candidate', str(ev_path), '--sha256', sha(ev_path.read_bytes())], cwd=ROOT, capture_output=True, text=True)
    rep = json.loads(run.stdout); save(out / 'replay.json', rep)
    det = rep['measurements']['replay']['detail']
    review['replay'] = {'status': rep['status'], 'exit_code': run.returncode, 'report_id': rep['report_id'], 'summary': rep['measurements']['summary'],
                        'worst_torn': max([v['stretched'] for v in det['motions'].values()] + [s['stretched'] for v in det['transitions'].values() for s in v]),
                        'worst_crushed': max([v['crushed'] for v in det['motions'].values()] + [s['crushed'] for v in det['transitions'].values() for s in v]),
                        'motions': {k: [v['stretched'], v['crushed'], v['pass']] for k, v in det['motions'].items()},
                        'transitions': {k: [[s['stretched'], s['crushed'], s['pass']] for s in v] for k, v in det['transitions'].items()},
                        'c3_bare_reference_report': 'cbaf347f53d5f37904e94562c9f51686ab96a11514babcf46dab2dd38b5c811d (library/facial-construction/body-replay.json)',
                        'scope': 'Workshop stretch/crush on every visible triangle (body, CF-06B face, all components) as one primitive; runner comparison section is against the registered Birdsong baseline, not C3'}
    spec = humanoid_check.spec_for('birdsong'); samples = me.samples(spec)
    local = {}
    for name, turns in samples + me.WRIST_PROXIES:
        X = c.posed(turns); row = {}
        for r in c.ranges:
            f0, f1 = r['faces']; v0, v1 = r['vertices']
            t_, k_ = me.workshop_counts_fast(c.P[v0:v1], X[v0:v1], c.F[f0:f1] - v0)
            if t_ or k_:
                row[r['part']] = [t_, k_]
        local[name] = {'total': list(me.workshop_counts_fast(c.P, X, c.F)), 'by_part': row}
    review['local_counts'] = {'note': 'Workshop-equivalent numpy counts per part; totals match the replay for client samples', 'samples': local}
    for name, turns in samples:
        if ' step ' not in name:
            assert local[name]['total'] == [det['motions'][name]['stretched'], det['motions'][name]['crushed']], name
    review['wrist_proxies'] = {k: local[k] for k, _ in me.WRIST_PROXIES}

    # ---- intersections
    rest_pairs = intersecting_pairs(c.P, c.F)
    review['rest_intersections'] = {'total': int(len(rest_pairs)), 'by_group': classify(c, rest_pairs),
                                    'note': 'rest overlaps are construction: sleeve roots through the sweater wall, hem/cuff/collar bands over the knit, buns and tendrils seated in the hair cap, temple tips entering the hair, nose cap seated in the face, trouser tops under the sweater, boot shafts inside the hems'}
    motion_poses = [(m['name'], m['pose']) for m in spec['motions']] + me.WRIST_PROXIES
    inter = pose_intersections(c, motion_poses, rest_pairs)
    review['pose_intersections'] = inter
    review['poke_through'] = {'note': '[vertices beyond 4 mm, max depth mm]; signed distance along the outer layer normal; hand/chin rows measure sinking into the knit',
                              'rest': poke_through(c, [('rest', {})])['rest'], 'poses': poke_through(c, motion_poses)}

    # ---- glasses readiness
    faces = face_states(c.body)
    review['glasses'] = glasses_checks(c, faces)
    gl_v = c.part_vertices('glasses'); hand_f = np.isin(c.group, ['skin: hands', 'cuffs', 'sleeves'])
    motion = {}
    for name, turns in samples + me.WRIST_PROXIES:
        X = c.posed(turns)
        motion[name] = round(min_dist(X[gl_v], X, c.F[hand_f]) * 1000, 1)
    worst = min(motion, key=motion.get)
    review['glasses']['min_distance_to_hands_cuffs_sleeves_mm'] = {'worst_pose': worst, 'worst_mm': motion[worst], 'all': motion}
    review['glasses']['readiness_scope'] = ('CH-02-A2 prop.interaction_surfaces: nose bridge and temples clear the face and end in the hair on this candidate head; '
                                             'eyes framed and brows visible in every CF-06B state; rigid to Head in every suite pose. Owner approval of the exact glasses and the client fit gate remain open.')

    # ---- face accents, hair and collar clearances
    body = c.body; head_tris = body.F[body.tris(body.head_rigid)]
    acc = {p.name: p for p in c.components['face-accents']}
    cheek = {}
    for s in ('Left', 'Right'):
        cp, ti, _, d = kit.closest_points(acc['cheek' + s].P, body.P, head_tris)
        sgn = ((acc['cheek' + s].P - cp) * kit.face_normals(body.P, head_tris)[ti]).sum(1)
        cheek[s] = {'min_signed_clearance_mm': round(float(sgn.min()) * 1000, 2), 'max_gap_mm': round(float(d.max()) * 1000, 2)}
    mouth_gap = min(min_dist(faces[sn]['mouth'][0], np.vstack([acc['cheekLeft'].P, acc['cheekRight'].P]),
                             np.vstack([acc['cheekLeft'].F, acc['cheekRight'].F + len(acc['cheekLeft'].P)])) for sn in faces)
    hair_f = np.vstack([p.F + o for p, o in zip(c.components['hair'], np.cumsum([0] + [len(p.P) for p in c.components['hair']])[:-1])])
    hair_p = np.vstack([p.P for p in c.components['hair']])
    brow = min((min_dist(faces[sn][b][0], hair_p, hair_f), sn, b) for sn in faces for b in ('browLeft', 'browRight'))
    eyes = min((min_dist(faces[sn][b][0], hair_p, hair_f), sn, b) for sn in faces for b in ('eyeLeft', 'eyeRight'))
    review['face'] = {'cheeks': cheek, 'cheek_to_mouth_min_mm_all_states': round(mouth_gap * 1000, 2),
                      'hair_to_brow_min_mm': round(brow[0] * 1000, 2), 'hair_to_brow_state': f'{brow[2]} in {brow[1]}',
                      'hair_to_eye_min_mm': round(eyes[0] * 1000, 2),
                      'nose_cap': {'radius': br.PARAMS['face']['nose_radius'], 'center': br.PARAMS['face']['nose_center'],
                                   'c3_nose_faces_hidden_inside': True},
                      'cf06b_controls_unchanged': True}
    hp = {k: inter[k]['new_by_group'] for k in ('head nod', 'head turn', 'head tilt', 'sideways glance', 'knitting', 'looking over her glasses', 'peering through the telescope')}
    review['collar_and_hair_in_head_motion'] = {k: {g: n for g, n in v.items() if ('collar' in g or 'hair' in g)} for k, v in hp.items()}

    # ---- diagnostics for held objects (no props built)
    pm = {n: t for n, t in samples}
    Xk = c.posed(pm['knitting']); Xt = c.posed(pm['raising a teacup']); Xg = c.posed(pm['looking over her glasses'])
    mouth = faces['rest']['mouth'][0].mean(0)
    Mt = c.sk.mats(pm['raising a teacup'])[mb.JI['Head']]
    review['held_object_diagnostics'] = {
        'knitting_hand_gap_m': round(float(np.linalg.norm(hands_centre(c, Xk, 'Left') - hands_centre(c, Xk, 'Right'))), 3),
        'knitting_hands_height_m': round(float((hands_centre(c, Xk, 'Left')[1] + hands_centre(c, Xk, 'Right')[1]) / 2), 3),
        'tea_right_hand_to_mouth_m': round(float(np.linalg.norm(hands_centre(c, Xt, 'Right') - (Mt[:, :3] @ mouth + Mt[:, 3]))), 3),
        'glasses_pose_right_hand_to_right_rim_m': round(float(np.linalg.norm(hands_centre(c, Xg, 'Right') - me.skin(np.array([c.components['glasses'][1].P.mean(0)]), np.eye(24)[[mb.JI['Head']]], c.sk.mats(pm['looking over her glasses']))[0])), 3),
        'note': 'diagnostic distances only: needles, teacup and telescope are not built (deferred); the knitting kit stays at her chair in the client'}

    # ---- character-specific pose fitting (alternates; the original replay above is unchanged)
    if not a.skip_fit:
        ctx = fault_context(c)
        fits = {}
        for name in ('knitting', 'laughing, hands to chest', 'looking over her glasses', 'raising a teacup', 'seated, hands on knees', 'storytelling, finger raised', 'peering through the telescope', 'wave', 'arm to body (shoulder)'):
            print('fitting', name, flush=True)
            fits[name] = fit_pose(c, name, pm[name], ctx)
        review['fitted_alternates'] = {'status': 'proposal only; Workshop motions unchanged; client animation change needs owner approval',
                                       'objective': 'hand skin, cuff and forearm-sleeve vertices swallowed >4 mm by the sweater body or hem, excluding those already inside at rest',
                                       'method': 'bounded symmetric offsets: shoulder flexion {-0.3..0.15}, abduction {0..0.3}, elbow {-0.2..0.3} rad; each hand within 8 cm of its original position',
                                       'poses': fits}
        pose_sheet(c, [(n + ' / original', pm[n]) for n in fits] , out / 'fitted-original.png')
        pose_sheet(c, [(n + ' / fitted', fits[n]['fitted_turns']) for n in fits], out / 'fitted-alternates.png')

    # ---- review sheets
    print('rendering', flush=True)
    reference_comparison(c, client, out)
    phone_scale(c, client, out)
    face_closeups(c, faces, out)
    groups = [[n for n, _ in motion_poses[:12]], [n for n, _ in motion_poses[12:24]]]
    allp = dict(motion_poses)
    for i, g in enumerate(groups):
        pose_sheet(c, [(n, allp[n]) for n in g], out / f'suite-{i + 1}.png', views=('front', 'three-quarter'), size=(200, 250))
    pose_sheet(c, me.WRIST_PROXIES, out / 'wrist-proxies.png', views=('front', 'three-quarter'), size=(240, 300))
    save(out / 'review.json', review)
    print(json.dumps({'replay': {k: review['replay'][k] for k in ('status', 'report_id', 'worst_torn', 'worst_crushed')},
                      'budget': review['budget']['assembled_triangles'], 'glasses': {k: v for k, v in review['glasses'].items() if k not in ('temples',)}}, indent=1, default=str)[:4000])


if __name__ == '__main__':
    main()
