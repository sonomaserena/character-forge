"""CF-04 B evaluation: cuff policy comparison, pinned Workshop replay, seam/exposure proxies and renders.

    python library/master_body_eval.py --client PINNED_ASTRAL_BLOOM_CHECKOUT --out DIR \
        --evidence library/evidence/master-body-feasibility-2026-11-29.json --assets library/master-body

The client checkout is read only. Its Workshop modules are imported from it for the pose list and for an
equivalence check of the numpy skinning used here; the authoritative replay runs through
characterforge.candidate, unchanged.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import master_body as mb  # noqa: E402
import render  # noqa: E402
from characterforge import advanced  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

CASE = 'birdsong-replacement'
COLOURS = {'body': (247, 199, 150), 'sweater_torso': (196, 112, 120), 'collar': (184, 100, 110), 'sleeve_l': (196, 112, 120),
           'sleeve_r': (196, 112, 120), 'cuff_l': (150, 78, 92), 'cuff_r': (150, 78, 92), 'trousers': (88, 98, 132),
           'boots': (118, 82, 58), 'hair': (214, 214, 222)}
RENDER_POSES = ['arm raise (shoulder)', 'wave', 'knitting', 'seated, hands on knees', 'raising a teacup']
# Local proxy poses that bend the wrist. No pose in the pinned client suite turns a Hand bone, so the client
# suite cannot discriminate cuff weightings; these are labelled proxies, never client results.
WRIST_PROXIES = [
    ('proxy: wrist flex', {s + b: v for s in ('Left', 'Right') for b, v in (('ForeArm', {'x': -0.9}), ('Hand', {'x': -0.7}))}),
    ('proxy: wrist extend', {s + b: v for s in ('Left', 'Right') for b, v in (('ForeArm', {'x': -0.9}), ('Hand', {'x': 0.6}))}),
    ('proxy: wrist deviation', {'LeftHand': {'z': -0.5}, 'RightHand': {'z': 0.5}}),
    ('proxy: wrist twist', {'LeftHand': {'y': 0.9}, 'RightHand': {'y': -0.9}}),
    ('proxy: sip from a cup', {'RightArm': {'x': -0.6}, 'RightForeArm': {'x': -1.3}, 'RightHand': {'x': -0.5}, 'LeftArm': {'x': -0.6}, 'LeftForeArm': {'x': -1.3}, 'LeftHand': {'x': -0.5}}),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- posing (Workshop-equivalent)

def rot(axis, a):
    c, s = math.cos(a), math.sin(a)
    return {'x': np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), 'y': np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            'z': np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


class Skeleton:
    def __init__(self, D):
        self.J = D['joints']

    def mats(self, turns):
        """Skinning matrices (24 x 3 x 4) for Workshop turns: local x then y then z, on identity rest rotations."""
        world = {}
        for n in mb.JOINTS:
            R = np.eye(3)
            v = turns.get(n)
            if v is not None:
                v = dict(v) if isinstance(v, dict) else {v[0]: v[1]}
                for a in 'xyz':
                    if v.get(a):
                        R = R @ rot(a, v[a])
                R = R * v.get('s', 1)
            p = mb.PARENT[n]
            if p is None:
                world[n] = (R, self.J[n].copy())
            else:
                PR, Pt = world[p]
                world[n] = (PR @ R, Pt + PR @ (self.J[n] - self.J[p]))
        M = np.zeros((len(mb.JOINTS), 3, 4))
        for k, n in enumerate(mb.JOINTS):
            R, t = world[n]
            M[k, :, :3] = R; M[k, :, 3] = t - R @ self.J[n]
        return M


def skin(P, W, M):
    X = np.einsum('jab,vb->vja', M[:, :, :3], P) + M[None, :, :, 3]
    return np.einsum('vj,vja->va', W, X)


def blend(a, b, t):
    out = {}
    for bone in set(a) | set(b):
        va = dict(a.get(bone, {})); vb = dict(b.get(bone, {}))
        out[bone] = {k: va.get(k, 1.0 if k == 's' else 0.0) + (vb.get(k, 1.0 if k == 's' else 0.0) - va.get(k, 1.0 if k == 's' else 0.0)) * t for k in set(va) | set(vb)}
    return out


def samples(spec):
    poses = {m['name']: m['pose'] for m in spec['motions']}
    out = [(m['name'], m['pose']) for m in spec['motions']]
    for tr in spec['transitions']:
        a = {} if tr['from'] == 'rest' else poses[tr['from']]; b = poses[tr['to']]; n = tr.get('steps', 4)
        out += [(f'{tr["from"]} -> {tr["to"]} step {k}/{n}', blend(a, b, k / n)) for k in range(1, n + 1)]
    return out


# --------------------------------------------------------------------------- Workshop criteria, per part

def workshop_counts(P0, P1, F):
    """Exactly the Workshop's stretch and crush predicates (directed-edge dedup, 2x length, 10% area)."""
    seen = set(); torn = 0
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    for x, y in ((a, b), (b, c), (c, a)):
        r = np.linalg.norm(P0[x] - P0[y], axis=1); d = np.linalg.norm(P1[x] - P1[y], axis=1)
        for i, j, ok in zip(x, y, (r > 1e-5) & (d > 2 * r)):
            if (j, i) in seen:
                continue
            seen.add((i, j))
            torn += bool(ok)
    area = lambda P: np.linalg.norm(np.cross(P[b] - P[a], P[c] - P[a]), axis=1)
    r0, r1 = area(P0), area(P1)
    return int(torn), int(((r0 > 1e-9) & (r1 < 0.1 * r0)).sum())


def workshop_counts_fast(P0, P1, F):
    """Vectorized equivalent used for the per-part tables (asserted equal to workshop_counts on the merged mesh)."""
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    key = np.minimum(E[:, 0], E[:, 1]) * (len(P0) + 1) + np.maximum(E[:, 0], E[:, 1])
    _, first = np.unique(key, return_index=True)
    E = E[np.sort(first)]
    r = np.linalg.norm(P0[E[:, 0]] - P0[E[:, 1]], axis=1); d = np.linalg.norm(P1[E[:, 0]] - P1[E[:, 1]], axis=1)
    a, b, c = F[:, 0], F[:, 1], F[:, 2]
    area = lambda P: np.linalg.norm(np.cross(P[b] - P[a], P[c] - P[a]), axis=1)
    r0, r1 = area(P0), area(P1)
    return int(((r > 1e-5) & (d > 2 * r)).sum()), int(((r0 > 1e-9) & (r1 < 0.1 * r0)).sum())


# --------------------------------------------------------------------------- ray coverage (holes and protrusion)

def first_hits(O, Dn, V, T, max_t):
    """For each ray (origin O, unit direction Dn) whether it hits any triangle within max_t (Moller-Trumbore)."""
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    lo = np.minimum(np.minimum(A, B), C); hi = np.maximum(np.maximum(A, B), C)
    E1, E2 = B - A, C - A
    hit = np.zeros(len(O), bool)
    for i in range(len(O)):
        o, d = O[i], Dn[i]; e = o + d * max_t
        slo = np.minimum(o, e) - 1e-4; shi = np.maximum(o, e) + 1e-4
        m = np.where((hi >= slo).all(1) & (lo <= shi).all(1))[0]
        if not len(m):
            continue
        p = np.cross(d, E2[m]); det = (E1[m] * p).sum(1)
        ok = np.abs(det) > 1e-12; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = o - A[m]; u = (s * p).sum(1) * inv
        q = np.cross(s, E1[m]); v = (q * d).sum(1) * inv; t = (q * E2[m]).sum(1) * inv
        hit[i] = bool((ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-5) & (t <= max_t)).any())
    return hit


def crossings(O, d, V, T, far=4.0):
    """Number of triangles each ray (common direction d) crosses: odd = the origin is inside that closed shell."""
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    E1, E2 = B - A, C - A
    p = np.cross(d, E2); det = (E1 * p).sum(1); ok = np.abs(det) > 1e-14; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    out = np.zeros(len(O), int)
    for i in range(0, len(O), 256):
        s = O[i:i + 256, None] - A[None]
        u = (s * p[None]).sum(2) * inv
        q = np.cross(s, E1[None]); v = (q * d).sum(2) * inv; t = (q * E2[None]).sum(2) * inv
        out[i:i + 256] = (ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-7) & (t < far)).sum(1)
    return out


def exposure(hidden, body_all, cover, M, max_t=0.16, stride=2):
    """Hidden-body samples that are on the outer body envelope (not inside another closed body shell)
    and whose posed outward ray escapes every garment and visible-body surface: holes, moving gaps or protrusion."""
    posed = {p.name: skin(p.P, p.W, M) for p in body_all}
    V = []; T = []; off = 0
    for p in cover:
        X = skin(p.P, p.W, M); V.append(X); T.append(p.F + off); off += len(X)
    V = np.concatenate(V); T = np.concatenate(T)
    d0 = np.array([0.1234, 0.9771, 0.1713]); d0 /= np.linalg.norm(d0)
    out = {}
    for p, mask in hidden:
        X = posed[p.name]; F = p.F[mask][::stride]
        if not len(F):
            continue
        cen = X[F].mean(1); n = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        inside = np.zeros(len(cen), bool)
        for q in body_all:
            if q.name == p.name:
                continue
            inside |= crossings(cen, d0, posed[q.name], q.F) % 2 == 1
        test = ~inside
        hit = np.ones(len(cen), bool)
        if test.any():
            hit[test] = first_hits(cen[test] + n[test] * 1e-4, n[test], V, T, max_t)
        esc = test & ~hit
        out[p.name] = {'samples': int(len(F)), 'interior': int(inside.sum()), 'escaped': int(esc.sum()),
                       'escaped_at': [[round(float(x), 3) for x in c] for c in cen[esc][:5]]}
    return out


# --------------------------------------------------------------------------- cuff policy comparison

def cuff_study(par, D, body, garments, work):
    """Weight each cuff three ways on identical geometry and compare at the wrist under every Workshop sample."""
    a = par['arm']; L1, L2 = a['upper_length'], a['fore_length']; G = par['garment']
    sk = Skeleton(D); results = {}
    parts = {p.name: p for p in body + garments}
    variants = {}
    prims = []; sets = {}; off = 0
    for s in 'lr':
        arm, sl, cf = parts['arm_' + s], parts['sleeve_' + s], parts['cuff_' + s]
        hand = np.where(arm.extra['s'] >= L1 + L2 - 0.004)[0]; under = np.where(arm.extra['s'] < L1 + L2 - 0.004)[0]
        sets[s] = {'hand': (hand + off).tolist(), 'arm_under': (under + off).tolist()}; off += len(arm.P)
        sets[s]['sleeve'] = list(range(off, off + len(sl.P))); sl_off = off; off += len(sl.P)
        sets[s]['cuff'] = list(range(off, off + len(cf.P))); off += len(cf.P)
        sets[s]['sleeve_faces_offset'] = sl_off
        prims += [arm, sl, cf]
    P, F, W, _ = mb.merge(prims)
    bdoc_nodes, ibm = work['bdoc']['nodes'], work['ibm']
    authoring = mb.skinned_glb(bdoc_nodes, ibm, [(P, F, W, 0)], [mb.MATERIALS['knit']], 'cuff_authoring')
    src = work['dir'] / 'cuff-authoring.glb'; src.write_bytes(authoring); src_sha = sha(authoring)
    g = GLB(authoring); _, gpos, gfaces = g.primitive({'mesh': 0, 'primitive': 0})
    for policy in ('ring', 'project'):
        plan = {'mesh': 0, 'primitive': 0, 'side_axis': 0, 'parents': [], 'protected': [], 'shells': []}
        for s, side, Side in (('l', 'left', 'Left'), ('r', 'right', 'Right')):
            S = sets[s]
            plan['parents'].append({'id': 'sleeve_' + s, 'side': side, 'vertices': S['sleeve'], 'positions_sha256': advanced.positions_digest(gpos, S['sleeve'])})
            for k in ('hand', 'arm_under'):
                plan['protected'].append({'id': f'{k}_{s}', 'side': side, 'vertices': S[k], 'positions_sha256': advanced.positions_digest(gpos, S[k])})
            sl_set = set(S['sleeve']); fore = D['joints'][Side + 'ForeArm']; wrist = D['joints'][Side + 'Hand']
            dvec = wrist - fore
            pf = [i for i, f in enumerate(gfaces) if set(f) <= sl_set and np.dot(np.mean([gpos[j] for j in f], 0) - fore, dvec) / dvec.dot(dvec) > 0.3]
            sh = {'id': 'cuff_' + s, 'side': side, 'parent': 'sleeve_' + s, 'vertices': S['cuff'], 'positions_sha256': advanced.positions_digest(gpos, S['cuff']),
                  'parent_faces': pf, 'allowed_joints': [Side + 'ForeArm', Side + 'Hand'], 'max_distance': 0.02, 'policy': policy, 'min_normal_dot': None,
                  'normal_filter_note': 'closed cuff band: its inner wall faces the sleeve end it overlaps, so a normal test would reject the inner wall; projection is confined to the paired distal sleeve faces of the same side'}
            if policy == 'ring':
                sh.update(axis_joints=[Side + 'ForeArm', Side + 'Hand'], ring_end_region='hand_' + s, ring_end_band=0.02)
            plan['shells'].append(sh)
        out = work['dir'] / f'cuff-{policy}.glb'
        if out.exists():
            out.unlink()
        try:
            res = advanced.execute('attach-shells', plan, src, src_sha, out)
        except ValueError as e:
            res = {'status': 'refused', 'reason': str(e)}
        rec = {'status': res['status'], 'plan_sha256': res.get('plan_sha256'), 'candidate_sha256': res.get('candidate_sha256'), 'reason': res.get('reason')}
        if res['status'] == 'candidate-unvalidated':
            rec['detail'] = res['detail']
            cg = GLB(out.read_bytes()); cp = cg.doc['meshes'][0]['primitives'][0]
            js = cg.rows(cp['attributes']['JOINTS_0'], 'VEC4', [5123]); ws = cg.rows(cp['attributes']['WEIGHTS_0'], 'VEC4', [5126])
            Wn = np.zeros((len(js), len(mb.JOINTS)))
            for i, (j, w) in enumerate(zip(js, ws)):
                for jj, x in zip(j, w):
                    Wn[i, jj] += x
            variants[policy] = {s: Wn[sets[s]['cuff']] for s in 'lr'}
            # protected and parent rows identical on decoded values
            og = GLB(authoring); op = og.doc['meshes'][0]['primitives'][0]
            same = all(og.rows(op['attributes']['JOINTS_0'], 'VEC4', [5123])[i] == js[i] and og.rows(op['attributes']['WEIGHTS_0'], 'VEC4', [5126])[i] == ws[i]
                       for s in 'lr' for i in sets[s]['hand'] + sets[s]['arm_under'] + sets[s]['sleeve'])
            rec['protected_and_parent_rows_identical'] = same
        results[policy] = rec
    variants['independent nearest-body'] = {s: parts['cuff_' + s].W for s in 'lr'}
    # Score at the wrist: cuff torn/crushed, sleeve-end tuck (sleeve end ring must stay inside the cuff) and
    # hand-cuff tuck (visible hand start must stay inside the cuff inner wall), across every Workshop sample.
    spec = work['spec']; table = {}
    for (name, cw), group in [((n, c), g) for n, c in variants.items() for g in ('client suite (31 samples)', 'wrist proxies (local)')]:
        worst = {'cuff_torn': 0, 'cuff_crushed': 0, 'sleeve_end_outside_cuff_m': 0.0, 'hand_start_outside_cuff_m': 0.0, 'worst_sample': None}
        table.setdefault(name, {})[group] = worst
        for sname, turns in (samples(spec) if group.startswith('client') else WRIST_PROXIES):
            M = sk.mats(turns); row = {}
            for s in 'lr':
                cf = parts['cuff_' + s]; X0 = cf.P; X1 = skin(cf.P, cw[s], M)
                t, c = workshop_counts_fast(X0, X1, cf.F)
                worst['cuff_torn'] = max(worst['cuff_torn'], t); worst['cuff_crushed'] = max(worst['cuff_crushed'], c)
                sl = parts['sleeve_' + s]; arm = parts['arm_' + s]
                Side = 'Left' if s == 'l' else 'Right'
                for key, part, sel in (('sleeve_end_outside_cuff_m', sl, sl.extra['s'] >= sl.extra['s'].max() - 1e-6),
                                       ('hand_start_outside_cuff_m', arm, np.abs(arm.extra['s'] - (L1 + L2 - G['cuff_length'] + 0.025)) < 0.012)):
                    pts = skin(part.P[sel], part.W[sel], M)
                    # local cuff frame from its posed ring: distance beyond the posed cuff's inner radius envelope
                    cen = X1.mean(0); ax = skin(np.array([D['joints'][Side + 'Hand']]), np.eye(len(mb.JOINTS))[[mb.JI[Side + 'Hand']]], M)[0] - \
                        skin(np.array([D['joints'][Side + 'ForeArm']]), np.eye(len(mb.JOINTS))[[mb.JI[Side + 'ForeArm']]], M)[0]
                    ax /= np.linalg.norm(ax)
                    rad_c = np.linalg.norm((X1 - cen) - np.outer((X1 - cen) @ ax, ax), axis=1).max()
                    rad_p = np.linalg.norm((pts - cen) - np.outer((pts - cen) @ ax, ax), axis=1).max()
                    worst[key] = max(worst[key], round(float(max(0.0, rad_p - rad_c)), 5))
            score = (worst['cuff_torn'], worst['hand_start_outside_cuff_m'], worst['sleeve_end_outside_cuff_m'])
            if any(score) and worst.get('_best', ()) < score:
                worst['_best'] = score; worst['worst_sample'] = sname
        worst.pop('_best', None)
    return results, variants, table


# --------------------------------------------------------------------------- renders

def posed_meshes(parts, M, colour_of):
    return [(skin(p.P, p.W, M), p.F, np.array(colour_of(p), float)) for p in parts]


def sheet(rows, path, label_h=26):
    """rows: list of (label, image array). Concatenate horizontally with labels."""
    ims = []
    for label, im in rows:
        canvas = Image.new('RGB', (im.shape[1], im.shape[0] + label_h), render.BACKGROUND)
        canvas.paste(Image.fromarray(im), (0, label_h))
        ImageDraw.Draw(canvas).text((8, 6), label, fill=(40, 40, 40))
        ims.append(canvas)
    W = sum(i.width for i in ims); H = max(i.height for i in ims)
    out = Image.new('RGB', (W, H), render.BACKGROUND); x = 0
    for i in ims:
        out.paste(i, (x, 0)); x += i.width
    out.save(path, optimize=True)


def renders(par, D, body, clothed_parts, spec, out):
    sk = Skeleton(D); poses = {m['name']: m['pose'] for m in spec['motions']}
    skin_col = lambda p: COLOURS['body']
    slot_col = lambda p: COLOURS[p.slot] if p.slot != 'body' else COLOURS['body']
    bounds = (0, 0.86, 0.93)
    files = {}
    for tag, parts, col in (('body', body, skin_col), ('clothed', clothed_parts, slot_col)):
        M = sk.mats({})
        rows = [(f'{tag} {v}', render.render(posed_meshes(parts, M, col), v, (420, 640), bounds)[0]) for v in ('front', 'left', 'back')]
        p = out / f'{tag}-neutral-front-profile-back.png'; sheet(rows, p); files[p.name] = sha(p.read_bytes())
        rows = []
        for name in RENDER_POSES:
            M = sk.mats(poses[name])
            view = 'three-quarter'
            rows.append((name, render.render(posed_meshes(parts, M, col), view, (360, 560), (0, 0.80, 0.95))[0]))
        p = out / f'{tag}-poses.png'; sheet(rows, p); files[p.name] = sha(p.read_bytes())
    # Phone scale: the approved reference and the generated body at about 150 px figure height.
    ref = Image.open(ROOT / mb.REFERENCE['path']).convert('RGB')
    small_ref = ref.resize((300, 150), Image.LANCZOS)
    M = sk.mats({})
    gen = [render.render(posed_meshes(body, M, skin_col), v, (160, 240), (0, 0.85, 0.92))[0] for v in ('front', 'left', 'back')]
    clo = [render.render(posed_meshes(clothed_parts, M, slot_col), v, (160, 240), (0, 0.85, 0.92))[0] for v in ('front', 'left', 'back')]
    strip = lambda ims: Image.fromarray(np.concatenate(ims, 1)).resize((300, 150), Image.LANCZOS)
    canvas = Image.new('RGB', (300 * 3 + 40, 190), render.BACKGROUND)
    for k, (label, im) in enumerate((('CF-01-P reference', small_ref), ('generated body', strip(gen)), ('clothed prototype', strip(clo)))):
        canvas.paste(im, (10 + k * 310, 30)); ImageDraw.Draw(canvas).text((14 + k * 310, 8), label, fill=(40, 40, 40))
    p = out / 'phone-scale-comparison.png'; canvas.save(p, optimize=True); files[p.name] = sha(p.read_bytes())
    # Side-by-side at sheet scale for silhouette review (reference pixels stay in documentation).
    big = [render.render(posed_meshes(body, M, skin_col), v, (512, 768), (0, 0.85, 0.92 * 768 / 768 * 0.95))[0] for v in ('front', 'left', 'back')]
    comp = np.concatenate([np.asarray(ref), np.concatenate(big, 1)], 0)
    p = out / 'reference-vs-body.png'; Image.fromarray(comp).save(p, optimize=True); files[p.name] = sha(p.read_bytes())
    return files


# --------------------------------------------------------------------------- measurement of the generated head

def head_definition(body, D, par):
    head = next(p for p in body if p.name == 'head')
    top, chin = head.P[:, 1].max(), head.P[:, 1].min()
    H = max(p.P[:, 1].max() for p in body) - min(p.P[:, 1].min() for p in body)
    env = top - chin
    return {'definition': par['head_adjustment']['definition'], 'top_y': round(float(top), 5), 'chin_y': round(float(chin), 5),
            'envelope': round(float(env), 5), 'total_height': round(float(H), 5), 'heads_tall': round(float(H / env), 4),
            'width': round(float(np.ptp(head.P[:, 0])), 5), 'depth': round(float(np.ptp(head.P[:, 2])), 5),
            'target_envelope': round(par['height'] / par['head_adjustment']['target_heads_tall'], 5),
            'reference_envelope_at_2.88': round(par['height'] / par['head_adjustment']['reference_heads_tall'], 5),
            'ratio_applied': round(env / (par['height'] / par['head_adjustment']['reference_heads_tall']), 5),
            'ears_and_nose': 'excluded from the envelope; rigid to Head'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--client', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True, help='scratch directory for candidates')
    ap.add_argument('--assets', type=Path, required=True, help='committed candidate/evidence directory')
    ap.add_argument('--evidence', type=Path, required=True)
    a = ap.parse_args()
    out = a.out; out.mkdir(parents=True, exist_ok=True); assets = a.assets; assets.mkdir(parents=True, exist_ok=True)
    rev = subprocess.run(['git', '-C', str(a.client), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    sys.path[:0] = [str(a.client / 'workshop'), str(a.client / 'workshop/fixes')]
    import humanoid_check  # noqa: E402  (pinned client, read only)
    import geometry  # noqa: E402
    spec = humanoid_check.spec_for('birdsong')
    par = copy.deepcopy(mb.DEFAULT)
    D, body, garments, ranges, bind, bdoc, ibm, plan = mb.generate(par, out)
    work = {'dir': out, 'bdoc': bdoc, 'ibm': ibm, 'spec': spec}
    # Inverse binds written by bind-template equal the generator's
    g = GLB((out / 'body.glb').read_bytes()); acc = g.doc['accessors'][g.doc['skins'][0]['inverseBindMatrices']]
    view = g.doc['bufferViews'][acc['bufferView']]
    got = np.frombuffer(bytes(g.data[view.get('byteOffset', 0):view.get('byteOffset', 0) + 64 * acc['count']]), '<f4').reshape(-1, 16)
    ibm_ok = bool(np.allclose(got, np.array(ibm, dtype='<f4'), atol=0))
    cuff_runs, cuff_variants, cuff_table = cuff_study(par, D, body, garments, work)
    def bad(name):
        return sum(v['cuff_torn'] + v['cuff_crushed'] + 100 * (v['hand_start_outside_cuff_m'] + v['sleeve_end_outside_cuff_m']) for v in cuff_table[name].values())
    ranked = sorted(cuff_table, key=lambda n: (bad(n), n != 'ring'))
    chosen = ranked[0]
    cw = {'cuff_' + s: cuff_variants[chosen][s] for s in 'lr'}
    clothed, ev, slot_ranges, eval_ranges, clothed_parts, vis = mb.assemble_clothed(par, D, body, garments, bdoc, ibm, cw)
    (out / 'clothed.glb').write_bytes(clothed); (out / 'clothed-eval.glb').write_bytes(ev)
    # numpy posing equals the Workshop's own posing on the evaluation mesh
    sk = Skeleton(D)
    Pm, Fm, Wm, _ = mb.merge(clothed_parts)
    test_pose = spec['motions'][[m['name'] for m in spec['motions']].index('knitting')]['pose']
    rest_w, moved_w, tris_w, _ = geometry.pose(str(out / 'clothed-eval.glb'), {k: dict(v) for k, v in test_pose.items()})
    ours = skin(Pm, Wm, sk.mats(test_pose))
    # weights in the file are float32 top-4; compare positions after applying the file's own weights
    eg = GLB(ev); ep = eg.doc['meshes'][0]['primitives'][0]
    fj = np.array(eg.rows(ep['attributes']['JOINTS_0'], 'VEC4', [5123])); fw = np.array(eg.rows(ep['attributes']['WEIGHTS_0'], 'VEC4', [5126]))
    Wf = np.zeros_like(Wm)
    for k in range(4):
        np.add.at(Wf, (np.arange(len(Wf)), fj[:, k]), fw[:, k])
    Pf = np.array(eg.rows(ep['attributes']['POSITION'], 'VEC3', [5126]), float)
    ours_f = skin(Pf, Wf, sk.mats(test_pose))
    posing_equivalence = {'pose': 'knitting', 'max_abs_difference_vs_workshop_geometry_pose': float(np.abs(np.array(moved_w) - ours_f).max()),
                          'float64_generator_vs_file_weights_max_m': float(np.abs(ours - ours_f).max())}
    # authoritative replays through the unchanged candidate runner
    replays = {}
    for tag, path in (('body', out / 'body.glb'), ('clothed-eval', out / 'clothed-eval.glb')):
        raw = path.read_bytes()
        r = subprocess.run([sys.executable, '-m', 'characterforge.candidate', '--case', CASE, '--client', str(a.client), '--candidate', str(path), '--sha256', sha(raw)],
                           cwd=ROOT, capture_output=True, text=True)
        rep = json.loads(r.stdout); (out / f'replay-{tag}.json').write_text(json.dumps(rep, sort_keys=True))
        m = rep['measurements']
        replays[tag] = {'report_id': rep['report_id'], 'status': rep['status'], 'exit_code': r.returncode, 'candidate_sha256': rep['candidate_sha256'],
                        'baseline_report_id': rep['baseline_report_id'], 'client_revision': rep['revision'],
                        'structure_checks': [{k: c.get(k) for k in ('check', 'pass', 'detail', 'warn') if k in c} for c in m['structure']['checks']],
                        'summary': m['summary'], 'newly_failed': rep['comparison']['newly_failed'], 'newly_passed': rep['comparison']['newly_passed'],
                        'same_samples': rep['comparison']['same_samples'],
                        'motions': {k: [v['stretched'], v['crushed'], v['pass']] for k, v in m['replay']['detail']['motions'].items()},
                        'transitions': {k: [[s['stretched'], s['crushed'], s['pass']] for s in v] for k, v in m['replay']['detail']['transitions'].items()}}
    # per-part tables on the clothed evaluation mesh, with proof that they sum to the Workshop totals
    per_part = {}; equivalence = []
    for sname, turns in samples(spec):
        M = sk.mats(turns); X1 = skin(Pf, Wf, M)
        rows = {}
        for r in eval_ranges:
            v0, v1 = r['vertices']; f0, f1 = r['faces']
            t, c = workshop_counts_fast(Pf[v0:v1], X1[v0:v1], Fm[f0:f1] - v0)
            if t or c:
                rows[r['part']] = [t, c]
        per_part[sname] = rows
        if sname in replays['clothed-eval']['motions']:
            wt, wc = replays['clothed-eval']['motions'][sname][:2]
            equivalence.append([sname, sum(v[0] for v in rows.values()) == wt, sum(v[1] for v in rows.values()) == wc])
    exact = workshop_counts(Pf, skin(Pf, Wf, sk.mats(test_pose)), Fm)
    # holes, moving gaps and protrusion: hidden body under clothing must stay covered in every sample
    hidden = [(p, vis[p.name]) for p in body if vis[p.name].any()]
    cover = [p for p in clothed_parts if p.slot != 'body' or p.name.startswith(('head', 'ear', 'nose', 'arm', 'thumb'))]
    for p in clothed_parts:
        if p.name in cw:
            p.W = cw[p.name]
    exp = {}
    for sname, turns in [('rest', {})] + samples(spec):
        e = exposure(hidden, body, cover, sk.mats(turns))
        exp[sname] = {k: v['escaped'] for k, v in e.items()}
        if any(v['escaped'] for v in e.values()):
            exp.setdefault('_escaped_examples', {})[sname] = {k: v['escaped_at'] for k, v in e.items() if v['escaped']}
        exp.setdefault('_samples', {k: [v['samples'], v['interior']] for k, v in e.items()})
    # duplicate-surface (z-fighting) proxy at rest: garment vertices within 2 mm of another slot's vertices
    zf = {}
    slots = {}
    for p in clothed_parts:
        slots.setdefault(p.slot, []).append(p.P)
    slots = {k: np.concatenate(v) for k, v in slots.items()}
    for s1, A in slots.items():
        for s2, B in slots.items():
            if s1 >= s2:
                continue
            close = 0
            for i in range(0, len(A), 512):
                d = np.sqrt(((A[i:i + 512, None] - B[None]) ** 2).sum(2)).min(1); close += int((d < 0.002).sum())
            if close:
                zf[f'{s1}|{s2}'] = close
    # renders
    files = renders(par, D, body, clothed_parts, spec, assets)
    (assets / 'reference-measurements.json').write_text(json.dumps(reference_measurements(), indent=1) + '\n')
    # commit-ready candidates
    for name in ('body.glb', 'clothed.glb', 'clothed-eval.glb', 'body-unrigged.glb'):
        (assets / name).write_bytes((out / name).read_bytes())
    tri = lambda parts: int(sum(len(p.F) for p in parts))
    meta = {
        'version': mb.VERSION, 'status': 'isolated feasibility candidate; not production, not approved',
        'parameters': par, 'derived': {'section_scale_below_neck': round(D['k'], 6), 'joints': {n: [round(float(x), 5) for x in v] for n, v in D['joints'].items()},
                                       'parents': mb.PARENT, 'head': head_definition(body, D, par)},
        'rig': {'names': mb.JOINTS, 'rest_rotations': 'identity', 'inverse_binds': 'translation only (-head)', 'nondeforming': list(mb.NONDEFORM),
                'headfront_convention': 'Head joint height, on the face surface (pinned replacement convention)',
                'bind_tool': 'characterforge.rigtools bind-template, every vertex explicitly seeded', 'inverse_binds_match_generator': ibm_ok},
        'body_parts': [{'part': r['part'], 'vertices': r['vertices'], 'faces': r['faces']} for r in ranges],
        'regions': {p.name: sorted(set(p.region.tolist())) for p in body},
        'construction': 'ball-socket shells at shoulders and hips (sphere centred on the pivot, rigid to the limb); continuous graded skin along limbs, torso and neck; rigid head, ears, nose, thumbs, feet (toe blend), hair',
        'facial_identity': 'missing by design: plain placeholder head with ears and a nose marker; eyes, brows, mouth and cheeks are not modelled',
        'slots': slot_ranges, 'evaluation_mesh_map': eval_ranges,
        'visibility_mask': {'rule': 'hide torso/neck, legs, feet and arm faces with every vertex before s = upper+fore-cuff_length+0.02 (inside the cuff)',
                            'hidden_faces': {k: int(v.sum()) for k, v in vis.items()}},
        'attachments': {'hand_grip_l': {'joint': 'LeftHand', 'at': [round(float(x), 4) for x in D['joints']['LeftHand'] + mb.arm_frame(par, 1)[0] * 0.075]},
                        'hand_grip_r': {'joint': 'RightHand', 'at': [round(float(x), 4) for x in D['joints']['RightHand'] + mb.arm_frame(par, -1)[0] * 0.075]},
                        'head_top': {'joint': 'Head', 'at': [round(float(x), 4) for x in D['joints']['head_end']]},
                        'headfront': {'joint': 'Head', 'at': [round(float(x), 4) for x in D['joints']['headfront']]},
                        'note': 'glasses, teacup and telescope attachment tests are reserved for the full character'},
        'counts': {'body_triangles': tri(body), 'clothed_visible_triangles': tri(clothed_parts), 'clothed_draw_calls': len(slot_ranges),
                   'body_glb_bytes': (out / 'body.glb').stat().st_size, 'clothed_glb_bytes': len(clothed), 'clothed_eval_glb_bytes': len(ev)},
        'hashes': {n: sha((out / n).read_bytes()) for n in ('body-unrigged.glb', 'body.glb', 'clothed.glb', 'clothed-eval.glb')},
        'reference': mb.REFERENCE,
    }
    (assets / 'metadata.json').write_text(json.dumps(meta, indent=1, sort_keys=True) + '\n')
    (assets / 'parameters.json').write_text(json.dumps(par, indent=1, sort_keys=True) + '\n')
    evidence = {
        'evidence_id': 'cf04-master-body-feasibility-2026-11-29', 'schema_version': 1,
        'question': 'Can an original, parametric Celestial Folkcraft master body on the pinned 24-bone client rig, and a simple modular clothed prototype, pass the pinned Birdsong motion suite without breaking garment seams?',
        'client': {'repository': 'sonomaserena/astral-bloom', 'revision': rev, 'read_only': True},
        'reference': dict(mb.REFERENCE, status='owner-approved CF-01-P; visual authority for silhouette only'),
        'generator': {'path': 'library/master_body.py', 'sha256': sha((ROOT / 'library/master_body.py').read_bytes()), 'version': mb.VERSION,
                      'parameters_sha256': sha(json.dumps(par, sort_keys=True).encode())},
        'candidates': meta['hashes'], 'counts': meta['counts'], 'head': meta['derived']['head'],
        'bind': {'tool': 'characterforge.rigtools bind-template', 'candidate_sha256': bind['candidate_sha256'], 'plan_sha256': bind['plan_sha256'], 'inverse_binds_match_generator': ibm_ok},
        'cuff_policy_study': {'runs': cuff_runs, 'wrist_scores': cuff_table, 'wrist_proxy_poses': dict(WRIST_PROXIES), 'chosen_for_prototype': chosen, 'choice_rule': 'fewest cuff tears/crushes and least sleeve-end or hand-start escape from the cuff across client samples and wrist proxies; ties go to the ring policy'},
        'workshop_replay': replays,
        'posing_equivalence': posing_equivalence,
        'per_part_counts_clothed': per_part,
        'per_part_sums_equal_workshop_motion_counts': all(e[1] and e[2] for e in equivalence), 'per_part_equivalence_rows': equivalence,
        'exact_predicate_check_knitting': exact,
        'exposure': {'method': 'every second hidden-body face centroid, posed; samples inside another closed body shell (ray parity) are interior by construction; any other sample whose outward ray meets no garment or visible-body surface within 0.16 units is escaped (hole, moving gap or protrusion)', 'escaped_by_sample': exp},
        'duplicate_surface_proxy_rest': {'rule': 'garment vertices within 2 mm of another slot', 'counts': zf},
        'renders': files,
        'unmeasured': ['runtime felt shader and colour', 'device performance and draw-call cost', 'collision between limbs and torso (Workshop does not test it)',
                       'face, hair and outfit identity', 'held props and glasses', 'client runtime integration'],
        'production_approved': False,
    }
    a.evidence.write_text(json.dumps(evidence, indent=1, sort_keys=True) + '\n')
    print(json.dumps({'replays': {k: (v['status'], v['summary']['failed_motions'], v['summary']['failed_transitions']) for k, v in replays.items()},
                      'cuff': cuff_table, 'chosen': chosen, 'equivalence': evidence['per_part_sums_equal_workshop_motion_counts'], 'posing': posing_equivalence,
                      'head': meta['derived']['head'], 'counts': meta['counts'], 'zf': zf,
                      'exposure_total': {k: sum(v.values()) for k, v in exp.items() if not k.startswith('_') and sum(v.values())}}, indent=1))


def reference_measurements(path=None):
    """Silhouette rows of the approved CF-01-P sheet at H=1.70 (warm felt vs neutral grey: R-B > 35).

    Returns the per-view figure extent and, every 12 px, the horizontal runs in model units relative to each
    view's figure centre. Approximate 2D measurements: they inform, but do not define, 3D landmarks.
    """
    path = path or ROOT / mb.REFERENCE['path']
    raw = Path(path).read_bytes()
    assert sha(raw) == mb.REFERENCE['sha256'], 'reference bytes differ from the approved fingerprint'
    im = np.asarray(Image.open(path).convert('RGB')).astype(int)
    mask = (im[..., 0] - im[..., 2]) > 35
    out = {'reference_sha256': mb.REFERENCE['sha256'], 'rule': 'pixel is figure when R - B > 35', 'height_units': 1.70, 'views': {}}
    for name, (x0, x1) in {'front': (0, 512), 'profile (faces image-left)': (512, 1024), 'back': (1024, 1536)}.items():
        m = mask[:, x0:x1]; ys = np.where(m.any(1))[0]; top, bot = int(ys.min()), int(ys.max())
        scale = 1.70 / (bot - top); cols = np.where(m[top + (bot - top) * 9 // 10])[0]
        centre = (np.where(m.any(0))[0].min() + np.where(m.any(0))[0].max()) / 2
        rows = []
        for y in range(top, bot + 1, 12):
            xs = np.where(m[y])[0]
            if not len(xs):
                continue
            runs = []; s = xs[0]; p = xs[0]
            for q in xs[1:]:
                if q != p + 1:
                    runs.append((s, p)); s = q
                p = q
            runs.append((s, p))
            rows.append({'y_px': int(y), 'height': round(1.70 - (y - top) * scale, 4),
                         'runs': [[round((a - centre) * scale, 4), round((b - centre) * scale, 4)] for a, b in runs]})
        out['views'][name] = {'top_px': top, 'bottom_px': bot, 'units_per_px': round(scale, 6), 'rows': rows}
    out['owner_assessment'] = {'heads_tall_front': 2.88, 'profile_mitten_lower_px': 5, 'note': 'drawing discrepancy; template uses symmetric mitten/joint placement'}
    return out


if __name__ == '__main__':
    main()
