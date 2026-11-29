"""CF-05A: hybrid master body. Reduce the owner-supplied continuous Meshy surface and bind it to the CF-04 rig.

    python library/hybrid_master_body.py --source MESHY_UNTEXTURED.glb --meshopt LIBMESHOPT.so --out DIR [--variant A|B]

Steps (see library/hybrid-master-body-experiment.md):
  1. Verify the source SHA-256, then normalize to Workshop units: floor y = 0, height 1.70, +Y up, +Z forward,
     +X the character's own left. Only a uniform scale and a floor translation are applied; the source already
     faces +Z and is symmetric to 2.4 mm on average.
  2. Measure landmarks from the surface itself (crotch, armpit, arm axis and wrist, leg centres, foot top, neck,
     chin) and place the client's exact 24 joints on them. Rest rotations stay identity; inverse binds are the
     negated joint heads, recomputed by the native bind-template.
  3. Reduce with meshoptimizer's attribute-aware edge-collapse simplifier (pinned upstream 2111560, MIT, compiled
     locally; nothing is vendored). Protection is an attribute channel (vertex normal x region factor), so bend
     zones, thumbs, feet, neck and face contours keep more triangles. Topology is checked after reduction.
  4. Weight analytically by explicit anatomical regions and graded chains, with masked harmonic smoothing of the
     arm and leg shares only inside the shoulder and hip bands. Every vertex is seeded; bind with the unchanged
     characterforge.rigtools bind-template. No corrective morphs are copied.

The build is numpy-only apart from the meshoptimizer shared library, and deterministic for fixed inputs.
"""
import argparse
import ctypes
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import master_body as mb  # noqa: E402
from characterforge import rigtools  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

VERSION = 'cf05a-hybrid-master-body-0.1'
SOURCE = {'repository': 'sonomaserena/astral-bloom', 'revision': '363728d90e2acae2f17d35a534fc8fa5656eb6f9',
          'path': 'workshop/staging/felt-doll-master/felt-doll-master-untextured.glb',
          'sha256': '86c802741d18e18514d82b2d30479b694388254aee892f0bea02c304552f39a0'}
APPEARANCE = {'path': 'workshop/staging/felt-doll-master/felt-doll-master-textured.glb',
              'sha256': 'bae4560be005db18602807b64c15c0bdaaaf225041cd31c2965f841b5f660ca0', 'use': 'appearance reference only; not read by the build'}
MESHOPT = {'upstream': 'https://github.com/zeux/meshoptimizer', 'revision': '2111560a8f647c51d0707b5e677019753e6ea080', 'version': '1.3 (MESHOPTIMIZER_VERSION 1030)',
           'license': 'MIT (LICENSE.md sha256 f03037ca7bad1e3eb7f4a63fa6084a8baabd5ba30d3c239a9a7f35705d873e26)',
           'files_sha256': {'src/simplifier.cpp': '719303b6970398631e30724e8eebc6cd2e7e08b67fe8ab7cbf7eecafdaa08616',
                            'src/allocator.cpp': '036b0f875c51a086a6f66f4fff4818cded51e84a7bfa6490fd6fff54b2f8d32c',
                            'src/indexgenerator.cpp': 'f362cdcd8af10016333bf699347a9364335987f413f061e5b7e8cafe3b498948',
                            'src/meshoptimizer.h': '2d0877a66d7053250813b8430ae560a4836063df7d2daffa445c8b2c4ccdce66'},
           'build': 'g++ -O2 -shared -fPIC -o libmeshopt_simplify.so simplifier.cpp allocator.cpp indexgenerator.cpp (g++ 13.3.0); scratch only, not committed',
           'function': 'meshopt_simplifyWithAttributes', 'registry': 'docs/foundation/resources.md#meshoptimizer'}
JOINTS, PARENT, JI, NONDEFORM = mb.JOINTS, mb.PARENT, mb.JI, mb.NONDEFORM

# Reduction and weighting parameters. Variant A is the initial candidate; B is the one targeted correction.
PARAMS = {
    'A': {
        'height': 1.70,
        'reduction': {'target_triangles': 10000, 'options': 'Regularize', 'target_error': 1.0, 'attribute_weight': 2.0,
                      'protection_channel': 'normalized position x (protection - 1); smooth, so it adds error inside protected zones without chasing engraved detail',
                      'protection': {'base': 1.0, 'shoulder': 3.0, 'elbow': 2.5, 'wrist': 2.5, 'hand_and_thumb': 2.5, 'hip': 3.0, 'knee': 2.5,
                                     'ankle_and_foot': 1.8, 'neck': 2.5, 'face_front': 2.0, 'ears': 2.0}},
        'joints': {'hip_pivot_above_crotch_in_leg_radii': 0.8, 'hips_above_hip_pivot': 0.05, 'spine_below_shoulder_pivot': 0.05,
                   'neck_below_chin': 0.05, 'head_above_chin': 0.03, 'ankle_fraction_of_foot_top': 0.63, 'knee_fraction_hip_to_ankle': 0.585,
                   'toe_joint_fraction_heel_to_toe': 0.785, 'toe_joint_y': 0.04, 'clavicle_x': 0.06,
                   'arm_pivot_up_axis_from_separation_in_radii': 1.0, 'wrist_radius_rise': 0.06},
        'weights': {'trunk': {'neck_core': [0.012, 0.035], 'head_from_chin': 0.03, 'head_overhang_radius': [0.10, 0.13], 'head_overhang_y_above_neck': [0.015, 0.05]},
                    'shoulder': {'cap_band': [-0.07, 0.03], 'lateral_gate': [0.08, 0.14], 'radial_gate_in_tube_radii': [1.15, 1.6], 'clavicle_share': 0.35,
                                 'smooth_radius': 0.17, 'arm_fixed_beyond_s': 0.11, 'solver': 'cotangent harmonic, conjugate gradient to 1e-10'},
                    'elbow_blend_in_tube_radii': 0.75, 'wrist_blend_in_tube_radii': 0.5,
                    'hip': {'smooth_radius': 0.21, 'leg_fixed_below_crotch': 0.09, 'solver': 'cotangent harmonic, conjugate gradient to 1e-10'},
                    'knee_blend': 0.08, 'ankle_blend': [0.02, 0.03], 'toe_blend': [-0.06, 0.02], 'toe_share': 0.6},
    },
}
# B, the one targeted correction (decided from A's measured seated failure, before B was built): the seated family tears at the
# back of the hip (buttock) and the front of the knee under 1.35 rad of flexion. Hypothesis: linear-blend stretch across bend
# bands narrower than the measured 13 cm leg radius. Change only the leg bands: knee blend 0.08 -> one leg radius, and the hip's
# harmonic region 0.21 -> 0.28 with the leg held fixed from 0.14 (not 0.09) below the crotch. Geometry, joints, shoulders,
# elbows, wrists, neck and feet are unchanged. Stop rule: if the seated family still exceeds the Workshop limit, or any sample
# that passed in A fails in B, stop and report both.
PARAMS['B'] = copy.deepcopy(PARAMS['A'])
PARAMS['B']['weights'].pop('knee_blend'); PARAMS['B']['weights']['knee_blend_in_leg_radii'] = 1.0
PARAMS['B']['weights']['hip'].update(smooth_radius=0.28, leg_fixed_below_crotch=0.14)


def sha(b):
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- loading and normalization

def load_source(path):
    raw = Path(path).read_bytes()
    assert sha(raw) == SOURCE['sha256'], 'Meshy source bytes differ from the pinned SHA-256'
    g = GLB(raw); p = g.doc['meshes'][0]['primitives'][0]
    P = np.array(g.rows(p['attributes']['POSITION'], 'VEC3', [5126]), float)
    N = np.array(g.rows(p['attributes']['NORMAL'], 'VEC3', [5126]), float)
    F = np.array(g.rows(p['indices'], 'SCALAR', [5125]), np.int64).reshape(-1, 3)
    info = {'bytes': len(raw), 'sha256': sha(raw), 'vertices': len(P), 'triangles': len(F), 'distinct_positions': int(len(np.unique(P, axis=0))),
            'nodes': g.doc['nodes'], 'skins': len(g.doc.get('skins', [])), 'animations': len(g.doc.get('animations', [])),
            'bounds_min': P.min(0).round(5).tolist(), 'bounds_max': P.max(0).round(5).tolist(), 'generator': g.doc['asset'].get('generator')}
    return P, N, F, info


def normalize(P, height):
    y0 = P[:, 1].min(); s = height / np.ptp(P[:, 1])
    return (P - np.array([0, y0, 0])) * s, {'scale': s, 'floor_translation_y': -y0, 'axes': 'unchanged: source already +Y up, +Z forward, +X anatomical left'}


# --------------------------------------------------------------------------- topology

def edges_of(F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    return np.unique(np.sort(E, 1), axis=0)


def topology(P, F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); S = np.sort(E, 1)
    key = S[:, 0] * (len(P) + 1) + S[:, 1]; _, cnt = np.unique(key, return_counts=True)
    directed = E[:, 0] * (len(P) + 1) + E[:, 1]
    # components by union-find over edges
    par = np.arange(len(P))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for a, b in np.unique(S, axis=0):
        ra, rb = find(a), find(b)
        if ra != rb:
            par[ra] = rb
    used = np.unique(F)
    comps = len({find(i) for i in used})
    area = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1) / 2
    ang = min_angles(P, F)
    vol = np.einsum('ij,ij->i', P[F[:, 0]], np.cross(P[F[:, 1]], P[F[:, 2]])).sum() / 6
    nE = len(cnt)
    return {'vertices_used': int(len(used)), 'unused_vertices': int(len(P) - len(used)), 'triangles': int(len(F)), 'edges': int(nE),
            'boundary_edges': int((cnt == 1).sum()), 'nonmanifold_edges': int((cnt > 2).sum()),
            'inconsistent_winding_edges': int(len(directed) - len(np.unique(directed))), 'components': int(comps),
            'euler_characteristic': int(len(used) - nE + len(F)), 'zero_area_triangles': int((area < 1e-12).sum()),
            'min_area': float(area.min()), 'min_angle_deg': float(ang.min()), 'angles_below_5_deg': int((ang < 5).sum()),
            'duplicate_triangles': int(len(F) - len(np.unique(np.sort(F, 1), axis=0))), 'signed_volume': float(vol)}


def min_angles(P, F):
    A, B, C = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]

    def ang(u, v):
        c = (u * v).sum(1) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-30)
        return np.degrees(np.arccos(np.clip(c, -1, 1)))
    return np.minimum(np.minimum(ang(B - A, C - A), ang(A - B, C - B)), ang(A - C, B - C))


def self_intersections(P, F, cell=0.04):
    """Pairs of non-adjacent triangles whose surfaces cross (edge-through-triangle test both ways). Grid broad phase."""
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
        ts = np.array(ts)
        I, J = np.triu_indices(len(ts), 1)
        a, b = ts[I], ts[J]
        ok = (lo[a] <= hi[b]).all(1) & (lo[b] <= hi[a]).all(1)
        for x, y in zip(a[ok], b[ok]):
            pairs.add((min(x, y), max(x, y)))
    if not pairs:
        return {'pairs_tested': 0, 'intersecting_pairs': 0, 'examples': []}
    pr = np.array(sorted(pairs))
    shared = (F[pr[:, 0]][:, :, None] == F[pr[:, 1]][:, None, :]).any((1, 2))
    pr = pr[~shared]
    hit = np.zeros(len(pr), bool)
    for s, t in ((0, 1), (1, 0)):
        A = P[F[pr[:, t]]]
        for k in range(3):
            p0 = P[F[pr[:, s], k]]; p1 = P[F[pr[:, s], (k + 1) % 3]]
            hit |= seg_tri(p0, p1, A[:, 0], A[:, 1], A[:, 2])
    bad = pr[hit]
    return {'pairs_tested': int(len(pr)), 'intersecting_pairs': int(len(bad)),
            'examples': [[int(a), int(b), [round(float(x), 3) for x in P[F[a]].mean(0)]] for a, b in bad[:8]]}


def seg_tri(p0, p1, a, b, c):
    d = p1 - p0; e1 = b - a; e2 = c - a
    h = np.cross(d, e2); det = (e1 * h).sum(1)
    ok = np.abs(det) > 1e-14; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    s = p0 - a; u = (s * h).sum(1) * inv; q = np.cross(s, e1); v = (d * q).sum(1) * inv; t = (e2 * q).sum(1) * inv
    return ok & (u > 1e-9) & (v > 1e-9) & (u + v < 1 - 1e-9) & (t > 1e-9) & (t < 1 - 1e-9)


# --------------------------------------------------------------------------- cross-sections and landmarks

def plane_loops(Q, F, E, origin, normal):
    """Connected loops of the surface's section by a plane. Returns a list of point arrays."""
    h = (Q - origin) @ normal; a, b = E[:, 0], E[:, 1]; m = (h[a] * h[b]) < 0
    if not m.any():
        return []
    t = h[a[m]] / (h[a[m]] - h[b[m]]); pts = Q[a[m]] + (Q[b[m]] - Q[a[m]]) * t[:, None]
    key = a[m] * (len(Q) + 1) + b[m]; order = np.argsort(key); skey = key[order]
    par = np.arange(len(pts))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    hf = h[F]; cut = np.where((hf > 0).any(1) & (hf < 0).any(1))[0]
    for f in cut:
        ks = []
        for i in range(3):
            u, v = sorted((F[f, i], F[f, (i + 1) % 3])); k = u * (len(Q) + 1) + v; j = np.searchsorted(skey, k)
            if j < len(skey) and skey[j] == k:
                ks.append(order[j])
        for k in ks[1:]:
            ra, rb = find(k), find(ks[0])
            if ra != rb:
                par[ra] = rb
    lab = np.array([find(i) for i in range(len(pts))])
    return [pts[lab == l] for l in np.unique(lab)]


def horizontal(Q, F, E, y):
    return sorted(plane_loops(Q, F, E, np.array([0, y, 0.0]), np.array([0, 1.0, 0])), key=lambda p: p[:, 0].mean())


def measure(Q, F, jp):
    """Landmarks measured on the normalized source surface, and joint heads placed on them (left side mirrored)."""
    E = edges_of(F); L = {}
    ys = np.round(np.arange(0.30, 0.70, 0.005), 4)
    two = [y for y in ys if len(horizontal(Q, F, E, y)) == 2]
    L['crotch_y'] = float(max(two) + 0.005)
    ys = np.round(np.arange(0.60, 1.00, 0.005), 4)
    three = [y for y in ys if len(horizontal(Q, F, E, y)) == 3]
    L['armpit_y'] = float(max(three))
    hw = []
    for y in np.round(np.arange(0.56, L['armpit_y'] + 1e-9, 0.01), 4):
        loops = horizontal(Q, F, E, y); mid = min(loops, key=lambda p: abs(p[:, 0].mean()))
        hw.append((float(y), float(np.abs(mid[:, 0]).max()), float(mid[:, 2].mean())))
    L['torso_halfwidth_below_armpit'] = hw
    legs = []
    for y in np.arange(0.25, 0.425, 0.025):
        lp = [p for p in horizontal(Q, F, E, y) if p[:, 0].mean() > 0]
        p = lp[0]; legs.append((p.mean(0), (p[:, 0].max() - p[:, 0].min()) / 2, p[:, 2].max()))
    leg_c = np.mean([c for c, _, _ in legs], 0); leg_r = float(np.mean([r for _, r, _ in legs])); leg_zmax = float(np.mean([z for _, _, z in legs]))
    L['leg_centre_xz'] = [float(leg_c[0]), float(leg_c[2])]; L['leg_half_width'] = leg_r
    foot_top = None
    for y in np.arange(0.30, 0.05, -0.005):
        lp = [p for p in horizontal(Q, F, E, y) if p[:, 0].mean() > 0]
        if lp and lp[0][:, 2].max() > leg_zmax + 0.02:
            foot_top = float(y); break
    L['foot_top_y'] = foot_top
    feet = Q[(Q[:, 1] < foot_top) & (Q[:, 0] > 0)]
    L['foot'] = {'heel_z': float(feet[:, 2].min()), 'toe_z': float(feet[:, 2].max()), 'centre_x': float((feet[:, 0].min() + feet[:, 0].max()) / 2)}
    # neck and chin on the midline
    ext = []
    for y in np.arange(1.00, 1.16, 0.005):
        lp = horizontal(Q, F, E, y); p = min(lp, key=lambda p: abs(p[:, 0].mean()))
        ext.append((float(y), float(np.abs(p[:, 0]).max()), float(p[:, 2].max())))
    ny, nr, nz = min(ext, key=lambda e: e[1])
    L['neck_narrowest'] = {'y': ny, 'half_width': nr, 'front_z': nz}
    mid = Q[(np.abs(Q[:, 0]) < 0.03) & (Q[:, 2] > nz + 0.03) & (Q[:, 1] > ny - 0.05) & (Q[:, 1] < 1.4)]
    L['chin_y'] = float(mid[:, 1].min())
    L['top_y'] = float(Q[:, 1].max())
    L['head_envelope'] = L['top_y'] - L['chin_y']; L['heads_tall'] = jp_height(Q) / L['head_envelope']
    # arm axis by iterated perpendicular sections (left side)
    sh = np.array([0.22, 0.95, -0.01]); hand = np.array([0.43, 0.63, 0.0])
    for _ in range(4):
        d = (hand - sh) / np.linalg.norm(hand - sh); Lt = np.linalg.norm(hand - sh); rows = []
        for tt in np.linspace(-0.1, 1.05, 47):
            o = sh + d * tt * Lt; lp = plane_loops(Q, F, E, o, d)
            best = min(lp, key=lambda p: np.linalg.norm(p.mean(0) - o)); c = best.mean(0); r = np.linalg.norm(best - c, axis=1)
            rows.append((float(tt), c, float(r.mean()), len(lp)))
        C = np.array([c for tt, c, _, _ in rows if 0.35 < tt < 0.8])
        cc = C.mean(0); _, _, vt = np.linalg.svd(C - cc); dd = vt[0]; dd = dd if dd[1] < 0 else -dd
        sh = cc + dd * ((sh - cc) @ dd); hand = cc + dd * ((hand - cc) @ dd)
    sep = next(i for i, (tt, c, r, n) in enumerate(rows) if r < 0.15)  # first section that is the arm alone
    tube = float(np.median([r for tt, c, r, n in rows[sep:] if tt < 0.65]))
    up = [c for tt, c, r, n in rows[sep:] if tt < 0.65]
    cu = np.mean(up, 0); _, _, vt = np.linalg.svd(np.array(up) - cu); du = vt[0]; du = du if du[1] < 0 else -du
    wrist_row = next(rows[i] for i in range(sep, len(rows)) if rows[i][0] > 0.6 and rows[i][2] > tube * (1 + jp['wrist_radius_rise']))
    sep_c = rows[sep][1]
    pivot = cu + du * ((sep_c - cu) @ du) - du * tube * jp['arm_pivot_up_axis_from_separation_in_radii']
    wrist = wrist_row[1]  # centroid of the first section where the mitten widens past the tube
    L['arm'] = {'upper_axis_direction': du.round(5).tolist(), 'angle_below_horizontal_deg': float(np.degrees(np.arcsin(-du[1]))),
                'tube_radius': tube, 'separation_point': sep_c.round(4).tolist(), 'wrist_section_t': wrist_row[0],
                'whole_arm_axis_direction': dd.round(5).tolist(), 'hand_lowest_y': float(Q[(Q[:, 0] > 0.3) & (Q[:, 1] > 0.4)][:, 1].min()),
                'pivot_to_wrist_angle_below_horizontal_deg': float(np.degrees(np.arctan2(pivot[1] - wrist_row[1][1], wrist_row[1][0] - pivot[0]))),
                'pivot_to_wrist_length': float(np.linalg.norm(wrist_row[1] - pivot))}
    # joints
    J = {}
    pivot_y = L['crotch_y'] + jp['hip_pivot_above_crotch_in_leg_radii'] * leg_r
    ankle = jp['ankle_fraction_of_foot_top'] * foot_top
    knee = pivot_y - jp['knee_fraction_hip_to_ankle'] * (pivot_y - ankle)
    tz = lambda y: float(np.interp(y, [h[0] for h in hw], [h[2] for h in hw]))
    hips_y = pivot_y + jp['hips_above_hip_pivot']; spine_y = pivot[1] - jp['spine_below_shoulder_pivot']
    J['Hips'] = [0, hips_y, tz(hips_y)]
    for n, f in (('Spine02', 1 / 3), ('Spine01', 2 / 3)):
        y = hips_y + f * (spine_y - hips_y); J[n] = [0, y, tz(min(y, L['armpit_y']))]
    J['Spine'] = [0, spine_y, tz(L['armpit_y'])]
    J['neck'] = [0, L['chin_y'] - jp['neck_below_chin'], J['Spine'][2]]
    J['Head'] = [0, L['chin_y'] + jp['head_above_chin'], J['Spine'][2]]
    J['head_end'] = [0, L['top_y'], J['Spine'][2]]
    face = Q[(np.abs(Q[:, 0]) < 0.02) & (np.abs(Q[:, 1] - J['Head'][1]) < 0.01)]
    J['headfront'] = [0, J['Head'][1], float(face[:, 2].max())]
    for side, sx in (('Left', 1), ('Right', -1)):
        m = np.array([sx, 1, 1])
        J[side + 'Shoulder'] = (np.array([jp['clavicle_x'], pivot[1], pivot[2]]) * m).tolist()
        J[side + 'Arm'] = (pivot * m).tolist(); J[side + 'Hand'] = (wrist * m).tolist(); J[side + 'ForeArm'] = ((pivot + wrist) / 2 * m).tolist()
        lx, lz = leg_c[0], leg_c[2]
        J[side + 'UpLeg'] = [sx * lx, pivot_y, lz]; J[side + 'Leg'] = [sx * lx, knee, lz]; J[side + 'Foot'] = [sx * L['foot']['centre_x'], ankle, lz]
        tzj = L['foot']['heel_z'] + jp['toe_joint_fraction_heel_to_toe'] * (L['foot']['toe_z'] - L['foot']['heel_z'])
        J[side + 'ToeBase'] = [sx * L['foot']['centre_x'], jp['toe_joint_y'], tzj]
    J = {n: np.array(J[n], float) for n in JOINTS}
    return L, J


def jp_height(Q):
    return float(np.ptp(Q[:, 1]))


# --------------------------------------------------------------------------- reduction

def load_meshopt(path):
    lib = ctypes.CDLL(str(path)); f = lib.meshopt_simplifyWithAttributes; f.restype = ctypes.c_size_t
    f.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t,
                  ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_float, ctypes.c_uint, ctypes.POINTER(ctypes.c_float)]
    return lib


OPTIONS = {'none': 0, 'Regularize': 1 << 4, 'RegularizeLight': 1 << 6}


def dist_to_segment(P, a, b):
    d = b - a; t = np.clip((P - a) @ d / (d @ d), 0, 1)
    return np.linalg.norm(P - (a + np.outer(t, d)), axis=1)


def protection(Q, J, L, pr):
    """Per-vertex protection factor (>= base) from explicit anatomical zones."""
    w = np.full(len(Q), pr['base'])
    near = lambda c, r: np.linalg.norm(Q - c, axis=1) < r
    for side in ('Left', 'Right'):
        w = np.where(near(J[side + 'Arm'], 0.16), np.maximum(w, pr['shoulder']), w)
        w = np.where(near(J[side + 'ForeArm'], 0.10), np.maximum(w, pr['elbow']), w)
        w = np.where(near(J[side + 'Hand'], 0.08), np.maximum(w, pr['wrist']), w)
        hand_far = (Q - J[side + 'Hand']) @ (J[side + 'Hand'] - J[side + 'ForeArm']) > 0
        w = np.where(hand_far & (np.sign(Q[:, 0]) == np.sign(J[side + 'Hand'][0])), np.maximum(w, pr['hand_and_thumb']), w)
        w = np.where(near(J[side + 'UpLeg'], 0.20), np.maximum(w, pr['hip']), w)
        w = np.where(near(J[side + 'Leg'], 0.12), np.maximum(w, pr['knee']), w)
        w = np.where((Q[:, 1] < L['foot_top_y'] + 0.03) & (np.sign(Q[:, 0]) == np.sign(J[side + 'Foot'][0])), np.maximum(w, pr['ankle_and_foot']), w)
    rxz = np.hypot(Q[:, 0], Q[:, 2] - J['neck'][2])
    w = np.where((Q[:, 1] > J['neck'][1] - 0.06) & (Q[:, 1] < J['Head'][1] + 0.05) & (rxz < 0.2), np.maximum(w, pr['neck']), w)
    w = np.where((Q[:, 1] > L['chin_y']) & (Q[:, 1] < L['chin_y'] + 0.36) & (Q[:, 2] > 0.18) & (np.abs(Q[:, 0]) < 0.26), np.maximum(w, pr['face_front']), w)
    w = np.where((np.abs(Q[:, 0]) > 0.30) & (Q[:, 1] > L['chin_y']), np.maximum(w, pr['ears']), w)
    return w


def reduce(lib, Q, N, F, prot, rp):
    P32 = np.ascontiguousarray(Q, np.float32); I = np.ascontiguousarray(F.reshape(-1), np.uint32)
    A = np.ascontiguousarray(Q * (prot - 1)[:, None], np.float32); AW = np.full(3, rp['attribute_weight'], np.float32)
    out = np.zeros_like(I); err = ctypes.c_float(0)
    n = lib.meshopt_simplifyWithAttributes(out.ctypes.data, I.ctypes.data, len(I), P32.ctypes.data, len(P32), 12, A.ctypes.data, 12, AW.ctypes.data, 3,
                                           None, rp['target_triangles'] * 3, rp['target_error'], OPTIONS[rp['options']], ctypes.byref(err))
    Fo = out[:n].reshape(-1, 3).astype(np.int64)
    used = np.unique(Fo); remap = -np.ones(len(Q), np.int64); remap[used] = np.arange(len(used))
    P, F = Q[used].copy(), remap[Fo]
    t = topology(P, F)
    assert t['boundary_edges'] == 0 and t['nonmanifold_edges'] == 0 and t['duplicate_triangles'] == 0 and t['components'] == 1 \
        and t['euler_characteristic'] == 2 and t['zero_area_triangles'] == 0 and t['inconsistent_winding_edges'] == 0, ('reduction broke the closed surface', t)
    return P, F, used, float(err.value)


# --------------------------------------------------------------------------- weights

def cotan_laplacian(P, F):
    """Symmetric cotangent edge weights (negative cotangents clamped to a small positive floor) as COO arrays."""
    I, Jn, Wt = [], [], []
    for k in range(3):
        a, b, c = F[:, k], F[:, (k + 1) % 3], F[:, (k + 2) % 3]
        u, v = P[a] - P[c], P[b] - P[c]
        cot = (u * v).sum(1) / np.maximum(np.linalg.norm(np.cross(u, v), axis=1), 1e-12)
        I.append(a); Jn.append(b); Wt.append(0.5 * cot)
    I = np.concatenate(I); Jn = np.concatenate(Jn); Wt = np.concatenate(Wt)
    key = np.minimum(I, Jn) * len(P) + np.maximum(I, Jn)
    uk, inv = np.unique(key, return_inverse=True); w = np.zeros(len(uk)); np.add.at(w, inv, Wt)
    w = np.maximum(w, 1e-3 * np.abs(w).mean())
    return uk // len(P), uk % len(P), w


def harmonic(values, free, lap, tol=1e-10, max_iter=5000):
    """Solve the cotangent Laplace equation on the free vertices with the others fixed (Dirichlet), by conjugate gradient."""
    a, b, w = lap; n = len(values); v = values.astype(float).copy()
    fi = np.where(free)[0]
    if not len(fi):
        return v, {'free': 0, 'iterations': 0, 'residual': 0.0}
    deg = np.zeros(n); np.add.at(deg, a, w); np.add.at(deg, b, w)

    def L(x):  # (D - A) x
        y = deg * x; np.add.at(y, a, -w * x[b]); np.add.at(y, b, -w * x[a]); return y
    mask = free.astype(float)
    fixed_part = v * (1 - mask)
    rhs = -L(fixed_part) * mask
    x = v * mask; r = rhs - L(x) * mask; p = r.copy(); rs = r @ r; it = 0
    for it in range(1, max_iter + 1):
        Ap = L(p) * mask; alpha = rs / (p @ Ap); x += alpha * p; r -= alpha * Ap; rn = r @ r
        if math.sqrt(rn) < tol * max(1.0, math.sqrt(rhs @ rhs)):
            break
        p = r + (rn / rs) * p; rs = rn
    v[fi] = x[fi]
    return v, {'free': int(len(fi)), 'iterations': it, 'residual': float(math.sqrt(rn))}


def chain(coord, knots):
    return mb.chain_weights(coord, knots)


def weights(P, F, J, L, wp):
    n = len(P); lap = cotan_laplacian(P, F); W = np.zeros((n, len(JOINTS))); x, y, z = P.T; solves = {}
    region = np.full(n, 'torso', dtype=object)
    # trunk chain by height; head rigid above the chin and on the head overhang
    tw = wp['trunk']; chin = L['chin_y']
    trunk = chain(y, [('Hips', -1, J['Hips'][1]), ('Spine02', J['Spine02'][1], J['Spine02'][1]), ('Spine01', J['Spine01'][1], J['Spine01'][1]),
                      ('Spine', J['Spine'][1], J['neck'][1] - 0.02), ('neck', J['neck'][1] + tw['neck_core'][0], J['neck'][1] + tw['neck_core'][1]),
                      ('Head', chin + tw['head_from_chin'] * 0.5, 9)])
    # head share: the chain's Head weight, raised smoothly on the head's overhang (jaw and occiput above the shoulders)
    rxz = np.hypot(x, z - J['neck'][2]); ny = J['neck'][1]
    over = mb.smooth(*tw['head_overhang_radius'], rxz) * mb.smooth(ny + tw['head_overhang_y_above_neck'][0], ny + tw['head_overhang_y_above_neck'][1], y)
    hs = np.maximum(trunk[:, JI['Head']], over)
    rest = trunk.copy(); rest[:, JI['Head']] = 0; rs = rest.sum(1, keepdims=True)
    trunk = np.where(rs > 1e-12, rest / np.maximum(rs, 1e-12), 0) * (1 - hs)[:, None]; trunk[:, JI['Head']] += hs
    head = hs > 0.999
    region[hs > 0.5] = 'head'
    sw = wp['shoulder']; hp = wp['hip']
    share_arm = {}; share_leg = {}
    hwy = np.array(L['torso_halfwidth_below_armpit'])
    for side, sx in (('Left', 1), ('Right', -1)):
        lat = sx * x
        piv, wr = J[side + 'Arm'], J[side + 'Hand']; d = (wr - piv) / np.linalg.norm(wr - piv)
        s = (P - piv) @ d
        below = y <= L['armpit_y']
        outside = lat > np.interp(y, hwy[:, 0], hwy[:, 1]) + 0.003
        above_hands = y > L['arm']['hand_lowest_y'] - 0.02  # legs and feet below the mittens are never arm
        radial = np.linalg.norm((P - piv) - np.outer(s, d), axis=1)  # distance from the arm axis line
        tube = L['arm']['tube_radius']
        near_axis = 1 - mb.smooth(tube * sw['radial_gate_in_tube_radii'][0], tube * sw['radial_gate_in_tube_radii'][1], radial)
        a0 = np.where(below, (outside & (lat > 0.15) & above_hands).astype(float),
                      mb.smooth(sw['cap_band'][0], sw['cap_band'][1], s) * mb.smooth(sw['lateral_gate'][0], sw['lateral_gate'][1], lat) * near_axis)
        a0[head] = 0
        dist = np.linalg.norm(P - piv, axis=1)
        fixed_arm = below & outside & above_hands & (s > sw['arm_fixed_beyond_s'])
        free = (dist < sw['smooth_radius']) & ~fixed_arm & ~head & (lat > 0.05)
        a, solves['arm_' + side] = harmonic(a0, free, lap)
        a = np.clip(a, 0, 1); a[(lat <= 0.05) | head] = 0
        share_arm[side] = a; region[(a > 0.5)] = 'arm_' + side[0].lower()
        # leg share: 1 on this leg below the crotch band, 0 on the other leg and on the trunk beyond the hip band;
        # the converged harmonic field in between is the smoothest blend the surface allows (no hand-shaped midline ramp)
        hp_piv = J[side + 'UpLeg']; low = y < L['crotch_y'] - hp['leg_fixed_below_crotch']
        b0 = (low & (sx * x > 0)).astype(float)
        far = (np.linalg.norm(P - hp_piv, axis=1) >= hp['smooth_radius']) & (y > L['crotch_y'])
        free = ~low & ~far & ~head & (share_arm[side] <= 0)
        b, solves['leg_' + side] = harmonic(b0, free, lap)
        b = np.clip(b, 0, 1)
        share_leg[side] = b; region[(b > 0.5)] = 'leg_' + side[0].lower()
    # clavicle share inside the trunk on the shoulder shelf
    for side, sx in (('Left', 1), ('Right', -1)):
        c = sw['clavicle_share'] * mb.smooth(0.08, 0.16, sx * x) * mb.smooth(J['Spine01'][1], J['Spine'][1], y) * (1 - mb.smooth(J['neck'][1] - 0.02, J['neck'][1] + 0.02, y))
        c[head] = 0
        trunk = trunk * (1 - c)[:, None]; trunk[:, JI[side + 'Shoulder']] += c
    total_limb = sum(share_arm.values()) + sum(share_leg.values())
    over = total_limb > 1
    for d_ in (share_arm, share_leg):
        for k in d_:
            d_[k] = np.where(over, d_[k] / np.maximum(total_limb, 1e-12), d_[k])
    total_limb = sum(share_arm.values()) + sum(share_leg.values())
    W = trunk * (1 - total_limb)[:, None]
    for side, sx in (('Left', 1), ('Right', -1)):
        piv, el, wr = J[side + 'Arm'], J[side + 'ForeArm'], J[side + 'Hand']
        d = (wr - piv) / np.linalg.norm(wr - piv); s = (P - piv) @ d; L1 = np.linalg.norm(el - piv); L2 = np.linalg.norm(wr - el)
        eb, wb = wp['elbow_blend_in_tube_radii'] * L['arm']['tube_radius'], wp['wrist_blend_in_tube_radii'] * L['arm']['tube_radius']
        arm = chain(s, [(side + 'Arm', -9, L1 - eb), (side + 'ForeArm', L1 + eb, L1 + L2 - wb), (side + 'Hand', L1 + L2 + wb, 9)])
        W += arm * share_arm[side][:, None]
        hpv = J[side + 'UpLeg']; sl = hpv[1] - y
        kb = wp['knee_blend'] if 'knee_blend' in wp else wp['knee_blend_in_leg_radii'] * L['leg_half_width']; ab = wp['ankle_blend']
        kn = hpv[1] - J[side + 'Leg'][1]; an = hpv[1] - J[side + 'Foot'][1]
        toe = mb.smooth(J[side + 'ToeBase'][2] + wp['toe_blend'][0], J[side + 'ToeBase'][2] + wp['toe_blend'][1], z) * wp['toe_share']
        leg = chain(sl, [(side + 'UpLeg', -9, kn - kb), (side + 'Leg', kn + kb, an - ab[0]), (side + 'Foot', an + ab[1], 9)])
        foot = leg[:, JI[side + 'Foot']].copy()
        leg[:, JI[side + 'Foot']] = foot * (1 - toe); leg[:, JI[side + 'ToeBase']] = foot * toe
        W += leg * share_leg[side][:, None]
        region[(share_leg[side] > 0.5) & (y < J[side + 'Foot'][1] + 0.06)] = 'foot_' + side[0].lower()
        region[(share_arm[side] > 0.5) & (s > L1 + L2)] = 'hand_' + side[0].lower()
    W /= W.sum(1, keepdims=True)
    return W, region, {'arm_share': share_arm, 'leg_share': share_leg, 'solves': solves}


# --------------------------------------------------------------------------- GLB

def bind_plan(J, W):
    bones = []
    for n in JOINTS:
        head = J[n]; kids = [c for c, p in PARENT.items() if p == n]
        tail = J[kids[0]] if kids and np.linalg.norm(J[kids[0]] - head) > 1e-6 else head + np.array([0, 0.05, 0])
        b = {'name': n, 'parent': PARENT[n], 'head': [float(x) for x in head], 'tail': [float(x) for x in tail], 'deform': n not in NONDEFORM}
        if n not in NONDEFORM:
            b['radius'] = 0.001
        bones.append(b)
    return {'mesh': 0, 'primitive': 0, 'bones': bones, 'seeds': mb.seeds_of(W)}


def build(source, meshopt, out, variant='A'):
    par = copy.deepcopy(PARAMS[variant]); out.mkdir(parents=True, exist_ok=True)
    P0, N0, F0, info = load_source(source)
    Q, norm = normalize(P0, par['height'])
    L, J = measure(Q, F0, par['joints'])
    prot = protection(Q, J, L, par['reduction']['protection'])
    lib = load_meshopt(meshopt)
    P, F, used, err = reduce(lib, Q, N0, F0, prot, par['reduction'])
    W, region, shares = weights(P, F, J, L, par['weights'])
    raw = mb.unrigged_glb(P, F, mb.MATERIALS['body'])
    unrigged = out / 'body-unrigged.glb'; unrigged.write_bytes(raw)
    plan = bind_plan(J, W); (out / 'bind-plan.json').write_text(json.dumps(plan, sort_keys=True) + '\n')
    body = out / 'body.glb'
    if body.exists():
        body.unlink()
    bind = rigtools.execute('bind-template', unrigged, sha(raw), body, plan)
    D = {'joints': J}
    rec = {'version': VERSION, 'variant': variant, 'parameters': par, 'source': dict(SOURCE, intake=info), 'normalization': norm,
           'landmarks': L, 'joints': {n: [round(float(v), 5) for v in J[n]] for n in JOINTS}, 'parents': PARENT,
           'reduction': {'tool': MESHOPT, 'relative_error_reported': err, 'source_vertices_kept': int(len(used)),
                         'protection_factor_histogram': {str(k): int(v) for k, v in zip(*np.unique(prot, return_counts=True))}},
           'bind': bind, 'counts': {'triangles': int(len(F)), 'vertices': int(len(P)), 'glb_bytes': body.stat().st_size},
           'hashes': {'body-unrigged.glb': sha(raw), 'body.glb': sha(body.read_bytes())}}
    return {'P': P, 'F': F, 'W': W, 'region': region, 'shares': shares, 'J': J, 'D': D, 'L': L, 'Q': Q, 'F0': F0, 'used': used, 'prot': prot, 'record': rec}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source', type=Path, required=True); ap.add_argument('--meshopt', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True); ap.add_argument('--variant', default='A', choices=sorted(PARAMS))
    a = ap.parse_args()
    r = build(a.source, a.meshopt, a.out, a.variant)
    (a.out / 'build-record.json').write_text(json.dumps(r['record'], indent=1, sort_keys=True, default=float) + '\n')
    print(json.dumps({'body_sha256': r['record']['hashes']['body.glb'], 'counts': r['record']['counts']}, indent=1))


if __name__ == '__main__':
    main()
