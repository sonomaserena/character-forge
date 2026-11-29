"""CF-05A evaluation: topology, silhouette fidelity, local and authoritative motion replay, renders and evidence.

    python library/hybrid_master_body_eval.py --source MESHY_UNTEXTURED.glb --meshopt LIBMESHOPT.so \
        --client PINNED_ASTRAL_BLOOM_4ef6a30 --out SCRATCH --assets library/hybrid-master-body \
        --evidence library/evidence/hybrid-master-body-2026-11-29.json --variants A B

The client checkout is read only. Its Workshop modules provide the pose list and a posing-equivalence check;
the authoritative replay runs through the unchanged characterforge.candidate runner.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import hybrid_master_body as hb  # noqa: E402
import master_body as mb  # noqa: E402
import master_body_eval as mbe  # noqa: E402
import render  # noqa: E402
from characterforge import advanced  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

CASE = 'birdsong-replacement'
CF04 = {'path': 'library/master-body/body.glb', 'sha256': '17384da6e8867678fbab7569c0492210c68f2e2e61bd4d92a59e90a9e75a4bcd'}
REF = mb.REFERENCE
SKIN = (247, 199, 150)
POSE_RENDERS = ['wave', 'seated, hands on knees', 'knitting', 'raising a teacup', 'proxy: wrist flex', 'proxy: wrist twist']
INTERSECTION_POSES = ['rest', 'sit on bench', 'seated, hands on knees', 'knitting', 'raising a teacup', 'looking over her glasses', 'laughing, hands to chest', 'wave']
COLLAPSE = [('elbow', 'looking over her glasses', 'RightForeArm'), ('elbow', 'raising a teacup', 'RightForeArm'), ('knee', 'sit on bench', 'LeftLeg'),
            ('hip', 'sit on bench', 'LeftUpLeg'), ('shoulder', 'wave', 'RightArm'), ('wrist', 'proxy: wrist twist', 'LeftHand')]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_skinned(path):
    g = GLB(Path(path).read_bytes()); p = g.doc['meshes'][0]['primitives'][0]
    P = np.array(g.rows(p['attributes']['POSITION'], 'VEC3', [5126]), float)
    F = np.array(g.rows(p['indices'], 'SCALAR', [5125]), np.int64).reshape(-1, 3)
    J = np.array(g.rows(p['attributes']['JOINTS_0'], 'VEC4', [5123])); Wr = np.array(g.rows(p['attributes']['WEIGHTS_0'], 'VEC4', [5126]))
    W = np.zeros((len(P), len(mb.JOINTS)))
    for k in range(4):
        np.add.at(W, (np.arange(len(P)), J[:, k]), Wr[:, k])
    nodes = g.doc['nodes']; heads = {}
    for n in mb.JOINTS:  # world rest heads from the translation-only node chain (identity rest rotations)
        i = next(k for k, x in enumerate(nodes) if x.get('name') == n); t = np.array(nodes[i].get('translation', [0, 0, 0]), float); par = mb.PARENT[n]
        heads[n] = t + (heads[par] if par else 0)
    return P, F, W, {'joints': heads}


def suite_counts(P, F, W, D, poses):
    sk = mbe.Skeleton(D)
    return {name: list(mbe.workshop_counts_fast(P, mbe.skin(P, W, sk.mats(turns)), F)) for name, turns in poses}


def torn(P, F, W, D, turns):
    sk = mbe.Skeleton(D); X = mbe.skin(P, W, sk.mats(turns))
    E = hb.edges_of(F); r = np.linalg.norm(P[E[:, 0]] - P[E[:, 1]], axis=1); d = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1)
    a, b, c = F.T; area = lambda Y: np.linalg.norm(np.cross(Y[b] - Y[a], Y[c] - Y[a]), axis=1)
    return E[(r > 1e-5) & (d > 2 * r)], np.where((area(P) > 1e-9) & (area(X) < 0.1 * area(P)))[0], X


def zone(p, J):
    x, y, z = p; side = 'l' if x >= 0 else 'r'; fz = 'front' if z > 0.03 else 'back' if z < -0.03 else 'side'
    if y < J['LeftFoot'][1] + 0.06:
        return f'foot_{side}'
    if y < J['LeftLeg'][1] + 0.12:
        return f'knee_{side} {fz}'
    if y < J['LeftUpLeg'][1] + 0.12 and abs(x) < 0.3:
        return f'hip_{side} {fz}'
    if y > J['neck'][1] - 0.04 and abs(x) < 0.2:
        return 'neck'
    near = min(('shoulder', 'LeftArm'), ('elbow', 'LeftForeArm'), ('wrist', 'LeftHand'), key=lambda kv: np.linalg.norm(np.abs(p) - np.abs(J[kv[1]])))[0]
    return f'{near}_{side} {fz}'


def localize(P, F, W, D, turns):
    E, C, X = torn(P, F, W, D, turns); out = {}
    for e in E:
        k = zone((P[e[0]] + P[e[1]]) / 2, D['joints']); out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


# --------------------------------------------------------------------------- geometry fidelity

def closest_dist(points, P, F, chunk=48):
    """Exact point-to-triangle distance (Ericson's region test), brute force in chunks."""
    A, B, C = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]; AB, AC = B - A, C - A
    out = np.empty(len(points))
    for i in range(0, len(points), chunk):
        p = points[i:i + chunk, None, :]
        AP = p - A; d1 = (AB * AP).sum(-1); d2 = (AC * AP).sum(-1)
        BP = p - B; d3 = (AB * BP).sum(-1); d4 = (AC * BP).sum(-1)
        CP = p - C; d5 = (AB * CP).sum(-1); d6 = (AC * CP).sum(-1)
        va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
        den = np.where(np.abs(va + vb + vc) > 1e-30, va + vb + vc, 1e-30)
        v = vb / den; w = vc / den
        q = A + AB * v[..., None] + AC * w[..., None]
        # edges and vertices
        t_ab = np.clip(d1 / np.where(d1 - d3 != 0, d1 - d3, 1e-30), 0, 1); e_ab = A + AB * t_ab[..., None]
        t_ac = np.clip(d2 / np.where(d2 - d6 != 0, d2 - d6, 1e-30), 0, 1); e_ac = A + AC * t_ac[..., None]
        BC = C - B; t_bc = np.clip(((p - B) * BC).sum(-1) / np.maximum((BC * BC).sum(-1), 1e-30), 0, 1); e_bc = B + BC * t_bc[..., None]
        inside = (va >= 0) & (vb >= 0) & (vc >= 0)
        dist = np.where(inside, np.linalg.norm(p - q, axis=-1), np.inf)
        for e in (e_ab, e_ac, e_bc):
            dist = np.minimum(dist, np.linalg.norm(p - e, axis=-1))
        out[i:i + chunk] = dist.min(1)
    return out


def masks_at_reference(meshes, ref_view):
    """Silhouette mask rendered at the approved sheet's pixel scale and figure placement for one view."""
    name, view, (x0, x1), top, bot, centre = ref_view
    W, H = x1 - x0, 768; scale = (bot - top) / 1.70
    bounds = ((W / 2 - centre) / scale, (bot - H / 2) / scale, (H / 2) / scale)
    im, _ = render.render(meshes, view, (W, H), bounds, outline=False)
    return (np.abs(im.astype(int) - np.array(render.BACKGROUND)).sum(2) > 0), im


def reference_views():
    im = np.asarray(Image.open(ROOT / REF['path']).convert('RGB')).astype(int)
    m = (im[..., 0] - im[..., 2]) > 35; out = []
    for name, view, (x0, x1) in (('front', 'front', (0, 512)), ('profile', 'left', (512, 1024)), ('back', 'back', (1024, 1536))):
        mm = m[:, x0:x1]; ys = np.where(mm.any(1))[0]; xs = np.where(mm.any(0))[0]
        out.append(((name, view, (x0, x1), int(ys.min()), int(ys.max()), (xs.min() + xs.max()) / 2), mm))
    return out


def iou(a, b):
    return float((a & b).sum() / max((a | b).sum(), 1))


# --------------------------------------------------------------------------- region-restricted transfer comparison

def transfer_from_cf04(P, W_native, shares, J, L):
    """CF-04 weights copied by normalized limb/trunk coordinates inside matched regions only.

    Arms: normalized pivot->wrist coordinate (hands beyond the wrist by hand-length fraction) and angle about the axis.
    Legs: normalized hip->ankle coordinate and angle. Trunk: normalized hips->neck height and angle. Feet and head:
    normalized box coordinates. Shoulder and hip junction bands (limb share strictly between 0.01 and 0.99) keep the
    native rows: CF-04's rigid ball sockets have no defensible counterpart on a continuous surface.
    """
    C = json.loads((ROOT / 'library/master-body/metadata.json').read_text())
    Pc, Fc, Wc, Dc = read_skinned(ROOT / CF04['path']); Jc = Dc['joints']
    parts = {r['part']: np.arange(*r['vertices']) for r in C['body_parts']}
    W = W_native.copy(); copied = {}

    def frame(axis):
        a = axis / np.linalg.norm(axis); u = np.cross(a, [0, 0, 1.0]); u = u if np.linalg.norm(u) > 1e-6 else np.cross(a, [1.0, 0, 0]); u /= np.linalg.norm(u)
        return a, u, np.cross(a, u)

    def coords(X, o, a, u, v, length):
        q = X - o; t = q @ a / length; ang = np.arctan2(q @ v, q @ u)
        return np.stack([t, 0.25 * np.cos(ang), 0.25 * np.sin(ang)], 1)

    def copy_rows(sel, Xc, idx_c):
        if not sel.any():
            return 0
        d = ((Xq[sel][:, None, :] - Xc[None]) ** 2).sum(2); W[sel] = Wc[idx_c[d.argmin(1)]]
        return int(sel.sum())
    for side, s in (('Left', 'l'), ('Right', 'r')):
        # arms (upper/fore/hand) by normalized axis coordinate; CF-04 sockets (s<0) excluded
        pv, wr = J[side + 'Arm'], J[side + 'Hand']; a, u, v = frame(wr - pv); Lh = np.linalg.norm(wr - pv)
        pvc, wrc = Jc[side + 'Arm'], Jc[side + 'Hand']; ac, uc, vc = frame(wrc - pvc); Lc = np.linalg.norm(wrc - pvc)
        idx = np.concatenate([parts['arm_' + s], parts['thumb_' + s]]); Xc = coords(Pc[idx], pvc, ac, uc, vc, Lc); keep = Xc[:, 0] >= 0
        Xq = coords(P, pv, a, u, v, Lh); sel = shares['arm_share'][side] >= 0.99
        copied['arm_' + s] = copy_rows(sel, Xc[keep], idx[keep])
        # legs and feet
        hp, an = J[side + 'UpLeg'], J[side + 'Foot']; a, u, v = frame(an - hp); Ll = np.linalg.norm(an - hp)
        hpc, anc = Jc[side + 'UpLeg'], Jc[side + 'Foot']; ac, uc, vc = frame(anc - hpc); Llc = np.linalg.norm(anc - hpc)
        idx = parts['leg_' + s]; Xc = coords(Pc[idx], hpc, ac, uc, vc, Llc); keep = Xc[:, 0] >= 0
        Xq = coords(P, hp, a, u, v, Ll); sel = (shares['leg_share'][side] >= 0.99) & (P[:, 1] > J[side + 'Foot'][1] + 0.06)
        copied['leg_' + s] = copy_rows(sel, Xc[keep], idx[keep])
        idx = parts['foot_' + s]; box = lambda X, Y: (X - Y.min(0)) / np.ptp(Y, 0)
        fq = (shares['leg_share'][side] >= 0.99) & (P[:, 1] <= J[side + 'Foot'][1] + 0.06)
        Xq = np.zeros_like(P); Xq[fq] = box(P[fq], P[fq]); copied['foot_' + s] = copy_rows(fq, box(Pc[idx], Pc[idx]), idx)
    # trunk: normalized height from Hips to neck, angle about the vertical
    limb = sum(shares['arm_share'].values()) + sum(shares['leg_share'].values())
    sel = (limb <= 0.01) & (P[:, 1] < J['neck'][1]) & (P[:, 1] > J['Hips'][1] - 0.1)
    idx = parts['torso']
    hn = lambda X, JJ: np.stack([(X[:, 1] - JJ['Hips'][1]) / (JJ['neck'][1] - JJ['Hips'][1]), 0.25 * np.arctan2(X[:, 0], X[:, 2] - JJ['Hips'][2]) / math.pi], 1)
    Xq = hn(P, J); copied['trunk'] = copy_rows(sel, hn(Pc[idx], Jc), idx)
    W /= W.sum(1, keepdims=True)
    return W, {'rows_copied': copied, 'native_rows_kept': int(len(P) - sum(copied.values()))}


# --------------------------------------------------------------------------- renders

def sheet(rows, path, label_h=22):
    ims = []
    for label, im in rows:
        canvas = Image.new('RGB', (im.shape[1], im.shape[0] + label_h), render.BACKGROUND)
        canvas.paste(Image.fromarray(im), (0, label_h)); ImageDraw.Draw(canvas).text((6, 5), label, fill=(40, 40, 40)); ims.append(canvas)
    W = sum(i.width for i in ims); H = max(i.height for i in ims); out = Image.new('RGB', (W, H), render.BACKGROUND); x = 0
    for i in ims:
        out.paste(i, (x, 0)); x += i.width
    out.save(path, optimize=True)


def stack(paths, out):
    ims = [Image.open(p) for p in paths]; W = max(i.width for i in ims); H = sum(i.height for i in ims)
    canvas = Image.new('RGB', (W, H), render.BACKGROUND); y = 0
    for i in ims:
        canvas.paste(i, (0, y)); y += i.height
    canvas.save(out, optimize=True)


def overlay_torn(im, X, E, view, bounds, size):
    """Mark torn edges (posed) in red on a rendered image; drawn on top, so hidden ones show too (marked count)."""
    W, H = size; r, u, f = render.basis(view); cx, cy, half = bounds; scale = (H / 2) / half
    pil = Image.fromarray(im); d = ImageDraw.Draw(pil)
    for a, b in E:
        pa = ((X[a] @ r - cx) * scale + W / 2, H / 2 - (X[a] @ u - cy) * scale); pb = ((X[b] @ r - cx) * scale + W / 2, H / 2 - (X[b] @ u - cy) * scale)
        d.line([pa, pb], fill=(220, 20, 20), width=2)
    return np.asarray(pil)


def weight_colours(W):
    pal = {'Hips': (90, 90, 160), 'Spine02': (110, 130, 190), 'Spine01': (140, 160, 210), 'Spine': (170, 190, 225), 'neck': (230, 200, 90), 'Head': (240, 225, 170),
           'LeftShoulder': (120, 200, 200), 'RightShoulder': (120, 200, 200), 'LeftArm': (230, 120, 80), 'RightArm': (230, 120, 80),
           'LeftForeArm': (240, 170, 60), 'RightForeArm': (240, 170, 60), 'LeftHand': (200, 80, 160), 'RightHand': (200, 80, 160),
           'LeftUpLeg': (90, 170, 90), 'RightUpLeg': (90, 170, 90), 'LeftLeg': (150, 200, 90), 'RightLeg': (150, 200, 90),
           'LeftFoot': (120, 110, 80), 'RightFoot': (120, 110, 80), 'LeftToeBase': (90, 80, 60), 'RightToeBase': (90, 80, 60)}
    C = np.array([pal.get(n, (128, 128, 128)) for n in mb.JOINTS], float)
    return W @ C


# --------------------------------------------------------------------------- main

def evaluate_variant(v, a, spec, out, refs, src_mesh):
    t0 = time.time(); r = hb.build(a.source, a.meshopt, out / v, v); rec = r['record']
    P, F, W, D = read_skinned(out / v / 'body.glb'); J = D['joints']
    assert np.allclose(P, r['P'].astype(np.float32)) and all(np.allclose(J[n], r['J'][n], atol=1e-6) for n in mb.JOINTS)
    ev = {'variant': v, 'build': rec}
    # native topology operation on the bound candidate, plus the fuller local report
    nt = advanced.execute('topology', {'mesh': 0, 'primitive': 0}, out / v / 'body.glb', rec['hashes']['body.glb'])['detail']
    ev['topology_native'] = {k: (len(x) if isinstance(x, list) else x) for k, x in nt.items()}
    ev['topology'] = hb.topology(P, F)
    ev['self_intersections_rest'] = hb.self_intersections(P, F)
    # fidelity to the source surface (candidate vertices are a subset of source positions, so this direction measures loss)
    Q, F0 = src_mesh
    rng = np.random.default_rng(5); sample = Q[rng.choice(len(Q), 4000, replace=False)]
    dev = closest_dist(sample, P, F)
    ev['surface_deviation_source_to_candidate_m'] = {'samples': 4000, 'seed': 5, 'mean': float(dev.mean()), 'p95': float(np.percentile(dev, 95)), 'max': float(dev.max())}
    ev['bones_and_rig'] = {'names_equal_client': list(J) == mb.JOINTS, 'parents': mb.PARENT, 'rest_rotations': 'identity', 'max_influences': 4,
                           'deforming_bones_used': sorted({mb.JOINTS[j] for j in np.where(W.max(0) > 0)[0]}),
                           'digit_bones': 'none (the client rig has none; thumbs ride Hand)'}
    # local suite (Workshop predicates), wrist proxies, localization
    samples = mbe.samples(spec)
    local = suite_counts(P, F, W, D, samples); proxies = suite_counts(P, F, W, D, mbe.WRIST_PROXIES)
    poses = {m['name']: m['pose'] for m in spec['motions']}; poses.update(dict(mbe.WRIST_PROXIES))
    ev['local_suite'] = local; ev['wrist_proxies'] = proxies
    ev['torn_by_zone'] = {k: localize(P, F, W, D, poses[k]) for k in list(poses) if (local.get(k) or proxies.get(k))[0]}
    # joint collapse: posed distance from the joint to its ring of skin, relative to rest (min over ring)
    sk = mbe.Skeleton(D); col = {}
    for label, pose, joint in COLLAPSE:
        ring = np.where(np.linalg.norm(P - J[joint], axis=1) < 0.16)[0]
        M = sk.mats(poses[pose]); X = mbe.skin(P, W, M); jp = M[mb.JI[joint]] @ np.append(J[joint], 1)
        r0 = np.linalg.norm(P[ring] - J[joint], axis=1); r1 = np.linalg.norm(X[ring] - jp, axis=1)
        col[f'{label} in {pose}'] = {'joint': joint, 'vertices': int(len(ring)), 'min_ratio': float((r1 / r0).min()), 'p5_ratio': float(np.percentile(r1 / r0, 5))}
    ev['joint_collapse_proxy'] = {'rule': 'vertices within 0.16 of the joint at rest; ratio of posed to rest distance from the (posed) joint; < 1 means skin moved toward the joint', 'rows': col}
    # posed self-intersections (visible interpenetration proxy)
    si = {}
    for name in INTERSECTION_POSES:
        X = P if name == 'rest' else mbe.skin(P, W, sk.mats(poses[name])); s = hb.self_intersections(X, F)
        si[name] = {'intersecting_triangle_pairs': s['intersecting_pairs'], 'examples': s['examples'][:3]}
    ev['posed_self_intersections'] = si
    # region-restricted transfer comparison on identical geometry (local predicates only)
    Wt, tinfo = transfer_from_cf04(P, W, r['shares'], J, r['L'])
    lt = suite_counts(P, F, Wt, D, samples); pt = suite_counts(P, F, Wt, D, mbe.WRIST_PROXIES)
    ev['transfer_comparison'] = {'method': transfer_from_cf04.__doc__.strip(), 'detail': tinfo,
                                 'failed_samples': sum(1 for x in lt.values() if x[0] > 25 or x[1] > 25), 'worst_torn': max(x[0] for x in lt.values()),
                                 'samples_with_any_torn': sum(1 for x in lt.values() if x[0]), 'wrist_proxy_worst_torn': max(x[0] for x in pt.values()),
                                 'native_failed_samples': sum(1 for x in local.values() if x[0] > 25 or x[1] > 25), 'native_worst_torn': max(x[0] for x in local.values()),
                                 'native_samples_with_any_torn': sum(1 for x in local.values() if x[0]), 'native_wrist_proxy_worst_torn': max(x[0] for x in proxies.values()),
                                 'per_sample_torn_transfer_vs_native': {k: [lt[k][0], local[k][0]] for k in lt if lt[k][0] or local[k][0]}}
    ev['seconds'] = round(time.time() - t0, 1)
    return ev, (P, F, W, D, r)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', type=Path, required=True); ap.add_argument('--meshopt', type=Path, required=True)
    ap.add_argument('--client', type=Path, required=True); ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--assets', type=Path, required=True); ap.add_argument('--evidence', type=Path, required=True)
    ap.add_argument('--variants', nargs='+', default=['A'])
    a = ap.parse_args(); out = a.out; out.mkdir(parents=True, exist_ok=True); assets = a.assets; assets.mkdir(parents=True, exist_ok=True)
    rev = subprocess.run(['git', '-C', str(a.client), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    sys.path[:0] = [str(a.client / 'workshop'), str(a.client / 'workshop/fixes')]
    import humanoid_check  # noqa: E402  (pinned client, read only)
    import geometry  # noqa: E402
    spec = humanoid_check.spec_for('birdsong')
    cf_raw = (ROOT / CF04['path']).read_bytes(); assert sha(cf_raw) == CF04['sha256'], 'CF-04 control bytes changed'
    P0, N0, F0, info = hb.load_source(a.source); Q, _ = hb.normalize(P0, 1.70)
    evidence = {'evidence_id': 'cf05a-hybrid-master-body-2026-11-29', 'schema_version': 1,
                'question': 'Can a reduced continuous Meshy surface preserve the approved organic silhouette while inheriting the Workshop-compatible rig and passing the same movement tests?',
                'client': {'repository': 'sonomaserena/astral-bloom', 'suite_revision': rev, 'source_revision': hb.SOURCE['revision'], 'read_only': True},
                'source': dict(hb.SOURCE, intake_confirmed=info), 'appearance_reference': hb.APPEARANCE, 'control': CF04,
                'source_topology': hb.topology(Q, F0), 'tools': {'meshoptimizer': hb.MESHOPT, 'bind': 'characterforge.rigtools bind-template (unchanged)',
                                                                 'replay': 'characterforge.candidate (unchanged)', 'topology': 'characterforge.advanced topology (unchanged)'},
                'generator': {p: sha((ROOT / p).read_bytes()) for p in ('library/hybrid_master_body.py', 'library/hybrid_master_body_eval.py')},
                'variants': {}, 'production_approved': False}
    t = time.time(); evidence['source_self_intersections'] = hb.self_intersections(Q, F0); evidence['source_self_intersections']['seconds'] = round(time.time() - t, 1)
    refs = reference_views()
    built = {}
    for v in a.variants:
        ev, data = evaluate_variant(v, a, spec, out, refs, (Q, F0)); built[v] = data
        # posing equivalence with the Workshop's own geometry.pose, then the authoritative replay
        P, F, W, D, r = data; kn = next(m['pose'] for m in spec['motions'] if m['name'] == 'knitting')
        _, moved, _, _ = geometry.pose(str(out / v / 'body.glb'), {k: dict(x) for k, x in kn.items()})
        ev['posing_equivalence'] = {'pose': 'knitting', 'max_abs_difference_vs_workshop_geometry_pose': float(np.abs(np.array(moved) - mbe.skin(P, W, mbe.Skeleton(D).mats(kn))).max())}
        path = out / v / 'body.glb'; raw = path.read_bytes()
        run = subprocess.run([sys.executable, '-m', 'characterforge.candidate', '--case', CASE, '--client', str(a.client), '--candidate', str(path), '--sha256', sha(raw)],
                             cwd=ROOT, capture_output=True, text=True)
        rep = json.loads(run.stdout); (out / v / 'replay.json').write_text(json.dumps(rep, sort_keys=True))
        m = rep['measurements']
        ev['workshop_replay'] = {'report_id': rep['report_id'], 'status': rep['status'], 'exit_code': run.returncode, 'candidate_sha256': rep['candidate_sha256'],
                                 'baseline_report_id': rep['baseline_report_id'], 'client_revision': rep['revision'],
                                 'structure_checks': [{k: c.get(k) for k in ('check', 'pass', 'detail', 'warn') if k in c} for c in m['structure']['checks']],
                                 'summary': m['summary'], 'newly_failed': rep['comparison']['newly_failed'], 'newly_passed': rep['comparison']['newly_passed'],
                                 'same_samples': rep['comparison']['same_samples'],
                                 'motions': {k: [x['stretched'], x['crushed'], x['pass']] for k, x in m['replay']['detail']['motions'].items()},
                                 'transitions': {k: [[s['stretched'], s['crushed'], s['pass']] for s in x] for k, x in m['replay']['detail']['transitions'].items()}}
        loc_eq = all(ev['local_suite'][k][:2] == x[:2] for k, x in ev['workshop_replay']['motions'].items())
        ev['local_predicates_equal_workshop_motion_counts'] = loc_eq
        evidence['variants'][v] = ev
        print(v, ev['build']['hashes']['body.glb'][:12], rep['status'], m['summary'], 'local==workshop', loc_eq, 'seconds', ev['seconds'])
    files = renders(built, refs, spec, Q, F0, out, assets, evidence)
    evidence['renders'] = files
    for v in a.variants:
        for name in ('body.glb', 'body-unrigged.glb'):
            (assets / f'{v}-{name}').write_bytes((out / v / name).read_bytes())
        (assets / f'{v}-build-record.json').write_text(json.dumps(evidence['variants'][v]['build'], indent=1, sort_keys=True, default=float) + '\n')
    a.evidence.write_text(json.dumps(evidence, indent=1, sort_keys=True, default=float) + '\n')


def renders(built, refs, spec, Q, F0, out, assets, evidence):
    files = {}; poses = {m['name']: m['pose'] for m in spec['motions']}; poses.update(dict(mbe.WRIST_PROXIES))
    Pc, Fc, Wc, Dc = read_skinned(ROOT / CF04['path'])
    models = [('Meshy source (135,364 tris)', [(Q, F0, SKIN)]), ('CF-04 procedural control (11,252)', [(Pc, Fc, SKIN)])]
    for v, (P, F, W, D, r) in built.items():
        models.append((f'CF-05A candidate {v} ({len(F):,})', [(P, F, SKIN)]))
    # silhouettes at the approved sheet's scale: IoU against CF-01-P and against the Meshy source
    ref_img = np.asarray(Image.open(ROOT / REF['path']).convert('RGB'))
    sil = {}; rows = [np.concatenate([ref_img[:, rv[2][0]:rv[2][1]] for rv, _ in refs], 1)]
    src_masks = None
    for label, meshes in models:
        ims = []; sil[label] = {}
        masks = []
        for rv, rm in refs:
            mk, im = masks_at_reference(meshes, rv); masks.append(mk); ims.append(im)
            sil[label][rv[0]] = {'iou_vs_CF-01-P': round(iou(mk, rm), 4)}
        if src_masks is None:
            src_masks = masks
        for (rv, _), mk, sm in zip(refs, masks, src_masks):
            sil[label][rv[0]]['iou_vs_meshy_source'] = round(iou(mk, sm), 4)
        row = np.concatenate(ims, 1); pil = Image.fromarray(row); ImageDraw.Draw(pil).text((8, 8), label, fill=(30, 30, 30)); rows.append(np.asarray(pil))
    p = assets / 'silhouette-reference-source-control-candidates.png'; Image.fromarray(np.concatenate(rows, 0)).save(p, optimize=True); files[p.name] = sha(p.read_bytes())
    evidence['silhouette_iou'] = {'rule': 'figure masks at the CF-01-P sheet pixel scale (figure height = sheet figure height, centred on the sheet figure); reference mask R - B > 35',
                                  'rows': sil}
    # matched neutral front/profile/back, review scale
    bounds = (0, 0.86, 0.93); names = []
    for k, (label, meshes) in enumerate(models):
        rws = [(f'{label} {vw}', render.render(meshes, vw, (360, 540), bounds)[0]) for vw in ('front', 'left', 'back', 'three-quarter')]
        pth = out / f'neutral-{k}.png'; sheet(rws, pth); names.append(pth)
    p = assets / 'neutral-source-control-candidates.png'; stack(names, p); files[p.name] = sha(p.read_bytes())
    # phone scale (about 150 px figure height)
    ref_small = Image.fromarray(ref_img).resize((300, 150), Image.LANCZOS)
    tiles = [('CF-01-P', ref_small)]
    for label, meshes in models:
        ims = [render.render(meshes, vw, (160, 240), (0, 0.85, 0.92))[0] for vw in ('front', 'left', 'back')]
        tiles.append((label.split(' (')[0], Image.fromarray(np.concatenate(ims, 1)).resize((300, 150), Image.LANCZOS)))
    canvas = Image.new('RGB', (310 * len(tiles) + 10, 190), render.BACKGROUND)
    for k, (label, im) in enumerate(tiles):
        canvas.paste(im, (10 + k * 310, 30)); ImageDraw.Draw(canvas).text((14 + k * 310, 8), label, fill=(40, 40, 40))
    p = assets / 'phone-scale-comparison.png'; canvas.save(p, optimize=True); files[p.name] = sha(p.read_bytes())
    # head close-up: does the face detail survive the reduction?
    hb_ = (0, 1.40, 0.33); rws = []
    for label, meshes in models:
        if 'CF-04' in label:
            continue
        rws.append((label.split(' (')[0] + ' front', render.render(meshes, 'front', (300, 300), hb_)[0]))
        rws.append((label.split(' (')[0] + ' 3/4', render.render(meshes, 'three-quarter', (300, 300), hb_)[0]))
    p = assets / 'head-detail-source-vs-candidates.png'; sheet(rws, p); files[p.name] = sha(p.read_bytes())
    # poses per variant, with torn edges overlaid in red, and CF-04 for comparison
    sets = [('CF-04 control', Pc, Fc, Wc, Dc)] + [(f'candidate {v}', *built[v][:4]) for v in built]
    names = []
    for k, (label, P, F, W, D) in enumerate(sets):
        rws = []; sk = mbe.Skeleton(D)
        for name in POSE_RENDERS:
            E, C, X = torn(P, F, W, D, poses[name]); size = (300, 460); bnd = (0, 0.80, 0.95)
            im, b = render.render([(X, F, SKIN)], 'three-quarter', size, bnd); im = overlay_torn(im, X, E, 'three-quarter', b, size)
            rws.append((f'{label}: {name}  torn {len(E)}', im))
        pth = out / f'poses-{k}.png'; sheet(rws, pth); names.append(pth)
    p = assets / 'poses-control-vs-candidates.png'; stack(names, p); files[p.name] = sha(p.read_bytes())
    # seated, side view, where the candidates fail
    rws = []
    for label, P, F, W, D in sets:
        for name in ('sit on bench', 'raising a teacup'):
            E, C, X = torn(P, F, W, D, poses[name]); size = (320, 460); bnd = (0, 0.75, 0.9)
            im, b = render.render([(X, F, SKIN)], 'left', size, bnd); im = overlay_torn(im, X, E, 'left', b, size)
            rws.append((f'{label}: {name} (profile) torn {len(E)}', im))
    p = assets / 'seated-and-tea-profile.png'; sheet(rws, p); files[p.name] = sha(p.read_bytes())
    # dominant-influence map per variant
    rws = []
    for v, (P, F, W, D, r) in built.items():
        col = weight_colours(W)[F].mean(1)
        for vw in ('front', 'left', 'back'):
            rws.append((f'{v} weights {vw}', render.render([(P, F, col)], vw, (300, 450), bounds)[0]))
    p = assets / 'weight-map.png'; sheet(rws, p); files[p.name] = sha(p.read_bytes())
    return files


if __name__ == '__main__':
    main()
