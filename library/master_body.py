"""CF-04 B: original Celestial Folkcraft humanoid master body and modular clothed prototype.

A small, deterministic, numpy-only parametric generator. Every shell is lofted from explicit
rings (sections), so topology, joint loops and region masks are controlled and reproducible.

Construction contract (see library/master-body/README.md):
  * Axes and units are the Workshop's: +Y up, +Z forward, +X the character's own left, floor y=0,
    total height 1.70 model units.
  * Ball-socket limbs. Each arm and leg tube starts with a sphere centred on its shoulder or hip
    pivot and weighted rigidly to that limb bone, so the socket maps onto itself under rotation:
    no gap opens and no edge tears there. Skin is continuous along each limb, with graded weights
    across elbow, wrist and knee loops, and along the torso and neck.
  * Head, ears, nose, thumbs and head accessories are rigid. Facial identity is deliberately absent.
  * Clothing is separate slot shells on the same skeleton. Covered body faces are hidden by an
    explicit visibility mask, never deleted from the master body.

    python library/master_body.py --out DIR [--params FILE]

writes body-unrigged.glb (then bound with the native characterforge.rigtools bind-template),
body.glb, clothed.glb (one primitive per slot), clothed-eval.glb (single evaluation primitive with
a recorded part map), metadata.json and the parameter record actually used.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT)]
from characterforge import rigtools  # noqa: E402

VERSION = 'cf04-master-body-0.1'
REFERENCE = {'path': 'library/references/CF-01-P-Humanoid-Master-Body-Production-Turnaround.jpeg',
             'sha256': '6c68b5ee7b7d7c189590bf8351743d65ed44cc2268fbadc0dd661777cc0ea8ab', 'pixels': [1536, 768]}

# Client rig (pinned Astral Bloom 4ef6a30, resident-birdsong-p): names, parents, skin order.
JOINTS = ['Hips', 'Spine02', 'Spine01', 'Spine', 'neck', 'Head', 'head_end', 'headfront',
          'LeftShoulder', 'LeftArm', 'LeftForeArm', 'LeftHand', 'RightShoulder', 'RightArm', 'RightForeArm', 'RightHand',
          'LeftUpLeg', 'LeftLeg', 'LeftFoot', 'LeftToeBase', 'RightUpLeg', 'RightLeg', 'RightFoot', 'RightToeBase']
PARENT = {'Hips': None, 'Spine02': 'Hips', 'Spine01': 'Spine02', 'Spine': 'Spine01', 'neck': 'Spine', 'Head': 'neck',
          'head_end': 'Head', 'headfront': 'Head', 'LeftShoulder': 'Spine', 'LeftArm': 'LeftShoulder', 'LeftForeArm': 'LeftArm',
          'LeftHand': 'LeftForeArm', 'RightShoulder': 'Spine', 'RightArm': 'RightShoulder', 'RightForeArm': 'RightArm',
          'RightHand': 'RightForeArm', 'LeftUpLeg': 'Hips', 'LeftLeg': 'LeftUpLeg', 'LeftFoot': 'LeftLeg', 'LeftToeBase': 'LeftFoot',
          'RightUpLeg': 'Hips', 'RightLeg': 'RightUpLeg', 'RightFoot': 'RightLeg', 'RightToeBase': 'RightFoot'}
NONDEFORM = ('head_end', 'headfront')
JI = {n: i for i, n in enumerate(JOINTS)}

# --------------------------------------------------------------------------- parameters

# Reference measurements, CF-01-P front/profile/back rows at H=1.70 (library/master-body/reference-measurements.json).
# Torso rings in REFERENCE height (y_ref): half-width, front half-depth, back half-depth.
TORSO_REF = [
    (0.506, 0.268, 0.150, 0.150), (0.537, 0.272, 0.184, 0.174), (0.569, 0.268, 0.207, 0.197), (0.617, 0.261, 0.225, 0.212),
    (0.655, 0.255, 0.236, 0.220), (0.712, 0.245, 0.240, 0.222), (0.758, 0.232, 0.240, 0.220), (0.820, 0.215, 0.228, 0.205),
    (0.884, 0.200, 0.200, 0.181), (0.947, 0.178, 0.173, 0.157), (1.010, 0.143, 0.139, 0.134), (1.045, 0.117, 0.118, 0.116),
    (1.070, 0.103, 0.104, 0.104)]

DEFAULT = {
    'version': VERSION,
    'units': 'Workshop model units; total height 1.70',
    'axes': '+Y up, +Z forward, +X anatomical left; floor y=0; identity rest rotations',
    'reference': REFERENCE,
    'height': 1.70,
    'head_adjustment': {'reference_heads_tall': 2.88, 'target_heads_tall': 2.76, 'ratio': 2.88 / 2.76,
                        'definition': 'head envelope = top of skull to chin on the bare head (no hair), measured on the generated geometry'},
    'reference_neck_base_y': 1.070,
    'head': {'width_ref': 0.601, 'depth_ref': 0.630, 'center_z': -0.010, 'top_exponent': 2.0, 'bottom_exponent': 2.4},
    'ears': {'center_drop_ref': 0.099, 'protrusion_ref': 0.100, 'embed': 0.030, 'half_thick': 0.060, 'half_height': 0.076, 'half_width': 0.056, 'center_z': -0.015},
    'nose': {'radius': 0.034, 'center_drop_ref': 0.088},
    'neck': {'radius': 0.100, 'top_y': 1.215},
    'torso_ref_rings': TORSO_REF, 'torso_exponent': 2.25, 'torso_bottom_y_ref': 0.430,
    'seat': [[0.470, 0.94, 0.90], [0.452, 0.78, 0.80], [0.440, 0.55, 0.62]],
    'joints_y': {'Hips': 0.600, 'Spine02': 0.700, 'Spine01': 0.800, 'Spine': 0.900, 'neck': 1.035, 'Head': 1.115},
    'shoulder': {'clavicle_x': 0.060, 'pivot_x': 0.180, 'pivot_y': 0.950, 'socket_radius': 0.086},
    'arm': {'pose_angle_deg': 45.0, 'upper_length': 0.205, 'fore_length': 0.185, 'hand_length': 0.150,
            'radius_upper': 0.082, 'radius_elbow': 0.073, 'radius_wrist': 0.064,
            'mitten_half_width': 0.080, 'mitten_half_thickness': 0.052, 'elbow_blend': 0.075, 'wrist_blend': 0.035},
    'thumb': {'radius': 0.031, 'length': 0.070, 'base_s': 0.035, 'base_v': 0.056, 'tilt_deg': 52.0},
    'hip': {'pivot_x': 0.152, 'pivot_y': 0.548, 'socket_radius': 0.124},
    'leg': {'knee_y': 0.292, 'ankle_y': 0.110, 'radius_thigh': 0.124, 'radius_knee': 0.112, 'radius_ankle': 0.098, 'knee_blend': 0.120},
    'foot': {'half_width': 0.150, 'height': 0.175, 'heel_z': -0.170, 'toe_z': 0.225, 'exponent': 2.6, 'toe_joint_z': 0.140, 'toe_joint_y': 0.040},
    'tessellation': {'torso_segments': 36, 'torso_rings': 30, 'head_segments': 36, 'head_rings': 26, 'arm_segments': 20,
                     'leg_segments': 22, 'foot_segments': 20, 'foot_rings': 12},
    'garment': {'sweater_offset': 0.024, 'sweater_hem_y_ref': 0.560, 'collar_bottom_y': 1.010, 'collar_top_y': 1.112, 'collar_offset': 0.032,
                'sleeve_offset': 0.024, 'cuff_offset': 0.034, 'cuff_length': 0.055, 'trouser_offset': 0.012, 'trouser_waist_y_ref': 0.740,
                'trouser_hem_y': 0.175, 'boot_offset': 0.016, 'boot_top_y': 0.235, 'knit_rib_depth': 0.0025, 'hair_offset': 0.014},
}


def smooth(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def derive(par):
    """Landmarks and joint heads from parameters. Pure function of the parameter record."""
    H = par['height']; ratio = par['head_adjustment']['ratio']
    env_ref = H / par['head_adjustment']['reference_heads_tall']
    env = H / par['head_adjustment']['target_heads_tall']
    chin = H - env
    k = (par['reference_neck_base_y'] - (env - env_ref)) / par['reference_neck_base_y']  # section scale below the neck
    hd = par['head']
    head = {'top': H, 'chin': chin, 'envelope': env, 'cy': H - env / 2, 'ax': hd['width_ref'] / 2 * ratio, 'ay': env / 2,
            'az': hd['depth_ref'] / 2 * ratio, 'cz': hd['center_z']}
    J = {}
    jy = par['joints_y']
    for n in ('Hips', 'Spine02', 'Spine01', 'Spine', 'neck', 'Head'):
        J[n] = np.array([0.0, jy[n], 0.0])
    J['head_end'] = np.array([0.0, H, 0.0])
    sh = par['shoulder']; arm = par['arm']; a = math.radians(arm['pose_angle_deg'])
    hip = par['hip']; leg = par['leg']; ft = par['foot']
    for side, sx in (('Left', 1), ('Right', -1)):
        piv = np.array([sx * sh['pivot_x'], sh['pivot_y'], 0.0]); d = np.array([sx * math.cos(a), -math.sin(a), 0.0])
        J[side + 'Shoulder'] = np.array([sx * sh['clavicle_x'], sh['pivot_y'], 0.0])
        J[side + 'Arm'] = piv
        J[side + 'ForeArm'] = piv + d * arm['upper_length']
        J[side + 'Hand'] = piv + d * (arm['upper_length'] + arm['fore_length'])
        J[side + 'UpLeg'] = np.array([sx * hip['pivot_x'], hip['pivot_y'], 0.0])
        J[side + 'Leg'] = np.array([sx * hip['pivot_x'], leg['knee_y'], 0.0])
        J[side + 'Foot'] = np.array([sx * hip['pivot_x'], leg['ankle_y'], 0.0])
        J[side + 'ToeBase'] = np.array([sx * hip['pivot_x'], ft['toe_joint_y'], ft['toe_joint_z']])
    face_z = head['cz'] + head['az'] * superellipse_rho((J['Head'][1] - head['cy']) / head['ay'], hd['bottom_exponent'])
    J['headfront'] = np.array([0.0, J['Head'][1], face_z])
    return {'k': k, 'head': head, 'joints': J}


def superellipse_rho(u, q):
    u = min(abs(u), 1.0)
    return (1 - u ** q) ** (1 / q)


# --------------------------------------------------------------------------- geometry kernels

class Part:
    """One shell: positions, faces, per-vertex weights (N x 24) and a region label per vertex."""

    def __init__(self, name, P, F, W, region, slot, rigid=None):
        self.name, self.P, self.F, self.W, self.slot = name, np.asarray(P, float), np.asarray(F, np.int64), np.asarray(W, float), slot
        self.region = np.array(region if not isinstance(region, str) else [region] * len(self.P), dtype=object)
        self.extra = {}
        assert self.W.shape == (len(self.P), len(JOINTS))
        assert np.allclose(self.W.sum(1), 1) and (self.W >= 0).all()
        orient(self)


def orient(part):
    """Make every closed shell's winding outward (positive signed volume)."""
    P, F = part.P, part.F
    vol = np.einsum('ij,ij->i', P[F[:, 0]], np.cross(P[F[:, 1]], P[F[:, 2]])).sum()
    if vol < 0:
        part.F = F[:, [0, 2, 1]]


def loft(rings, close_start=True, close_end=True):
    """rings: list of (n x 3) arrays (same n) or a single 3-vector (pole). Returns P, F, ring index per vertex."""
    P, F, ring_of = [], [], []
    starts = []
    for r, ring in enumerate(rings):
        ring = np.asarray(ring, float)
        starts.append(len(P))
        if ring.ndim == 1:
            P.append(ring); ring_of.append(r)
        else:
            P.extend(ring); ring_of.extend([r] * len(ring))
    for r in range(len(rings) - 1):
        a, b = np.asarray(rings[r]), np.asarray(rings[r + 1])
        sa, sb = starts[r], starts[r + 1]
        if a.ndim == 1 and b.ndim == 1:
            continue
        if a.ndim == 1:
            n = len(b)
            F.extend([(sa, sb + (j + 1) % n, sb + j) for j in range(n)])
        elif b.ndim == 1:
            n = len(a)
            F.extend([(sa + j, sa + (j + 1) % n, sb) for j in range(n)])
        else:
            n = len(a)
            for j in range(n):
                j1 = (j + 1) % n
                F.append((sa + j, sa + j1, sb + j1)); F.append((sa + j, sb + j1, sb + j))
    return np.array(P), np.array(F, np.int64), np.array(ring_of)


def section(center, u, v, ru, rv, n, exponent=2.0, rv_back=None, phase=0.0, rib=0.0, ribs=0):
    """Superellipse ring: center + ru*cos'(t) u + rv*sin'(t) v; optional separate back depth and knit ribs."""
    t = np.arange(n) * 2 * math.pi / n + phase
    c, s = np.cos(t), np.sin(t)
    e = 2.0 / exponent
    cu = np.sign(c) * np.abs(c) ** e; sv = np.sign(s) * np.abs(s) ** e
    rvv = np.where(sv >= 0, rv, rv if rv_back is None else rv_back)
    scale = 1 + (rib * np.cos(ribs * t) if ribs else 0)
    return center[None] + (ru * cu * scale)[:, None] * u[None] + (rvv * sv * scale)[:, None] * v[None]


def weights_rows(n, assignments):
    """assignments: list of (joint, array_of_weights) -> normalized N x 24."""
    W = np.zeros((n, len(JOINTS)))
    for j, w in assignments:
        W[:, JI[j]] += np.broadcast_to(np.asarray(w, float), (n,))
    s = W.sum(1, keepdims=True)
    assert (s > 0).all()
    return W / s


def chain_weights(coord, knots):
    """Piecewise blend along a scalar coordinate: knots = [(joint, start, end)] where joint owns [start,end]
    and adjacent joints blend smoothly across the gap between one's end and the next one's start."""
    n = len(coord); W = np.zeros((n, len(JOINTS)))
    for idx, (j, a, b) in enumerate(knots):
        w = np.ones(n)
        if idx > 0:
            pa = knots[idx - 1][2]
            w = w * smooth(pa, a, coord) if a > pa else w * (coord >= a)
        if idx < len(knots) - 1:
            nb = knots[idx + 1][1]
            w = w * (1 - smooth(b, nb, coord)) if nb > b else w * (coord < nb)
        W[:, JI[j]] += w
    s = W.sum(1, keepdims=True)
    assert (s > 1e-9).all(), 'weight gap in chain'
    return W / s


# --------------------------------------------------------------------------- body

def torso_rings(par, D, offset=0.0, y_min=None, y_max=None, rib=0.0, ribs=0, n=None):
    """Interpolated torso sections in TARGET heights (reference heights x section scale k)."""
    k = D['k']; tab = np.array(par['torso_ref_rings']); ys = tab[:, 0] * k
    nseg = n or par['tessellation']['torso_segments']
    count = par['tessellation']['torso_rings']
    lo = ys[0] if y_min is None else y_min; hi = ys[-1] if y_max is None else y_max
    out = []
    for y in np.linspace(lo, hi, max(4, int(round(count * (hi - lo) / (ys[-1] - ys[0]))))):
        hx = np.interp(y, ys, tab[:, 1]) + offset; hf = np.interp(y, ys, tab[:, 2]) + offset; hb = np.interp(y, ys, tab[:, 3]) + offset
        out.append((y, section(np.array([0, y, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), hx, hf, nseg,
                               par['torso_exponent'], rv_back=hb, rib=rib, ribs=ribs)))
    return out


def torso_weight(par, D, P):
    J = D['joints']; y = P[:, 1]
    W = chain_weights(y, [('Hips', -1, J['Hips'][1]), ('Spine02', J['Spine02'][1], J['Spine02'][1]), ('Spine01', J['Spine01'][1], J['Spine01'][1]),
                          ('Spine', J['Spine'][1], 0.975), ('neck', 1.060, 1.100), ('Head', 1.165, 9)])
    # Clavicle share on the shoulder shelf (no Workshop motion turns it; kept small and gradual).
    sh = par['shoulder']
    for side, sx in (('LeftShoulder', 1), ('RightShoulder', -1)):
        share = 0.5 * smooth(0.10, 0.20, sx * P[:, 0]) * smooth(0.84, 0.92, y) * (1 - smooth(1.00, 1.05, y))
        W = W * (1 - share)[:, None]; W[:, JI[side]] += share
    return W


def build_torso(par, D):
    J = D['joints']; k = D['k']
    rings = torso_rings(par, D)
    nseg = par['tessellation']['torso_segments']
    # neck continues the loft up into the head
    nk = par['neck']; y0 = rings[-1][0]
    neck_ys = np.linspace(y0, nk['top_y'], 7)[1:]
    for y in neck_ys:
        r = nk['radius'] + (rings[-1][1][0, 0] - nk['radius']) * (1 - smooth(y0, y0 + 0.05, y))
        rings.append((y, section(np.array([0, y, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), r, r, nseg, 2.0)))
    bottom = par['torso_bottom_y_ref'] * k
    first = rings[0][1]
    cap = []
    for yr, fx, fz in par['seat']:  # rounded seat curving into the crotch (reference heights, scale of the first ring)
        cap.append(np.array([0, yr * k, 0.0]) + (first - np.array([0, rings[0][0], 0.0])) * np.array([fx, 0, fz]))
    top = rings[-1][1].mean(0) + np.array([0, 0.03, 0])
    seq = [np.array([0, bottom, 0.0])] + cap[::-1] + [r for _, r in rings] + [top]
    P, F, _ = loft(seq)
    return Part('torso', P, F, torso_weight(par, D, P), 'torso', 'body')


def build_head(par, D):
    h = D['head']; hd = par['head']; t = par['tessellation']
    rings = [np.array([0, h['cy'] - h['ay'], h['cz']])]
    for phi in np.linspace(-math.pi / 2, math.pi / 2, t['head_rings'] + 1)[1:-1]:
        q = hd['bottom_exponent'] if phi < 0 else hd['top_exponent']
        u = math.sin(phi); y = h['cy'] + h['ay'] * u
        rho = superellipse_rho(u, q)
        rings.append(section(np.array([0, y, h['cz']]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), h['ax'] * rho, h['az'] * rho, t['head_segments'], 2.0))
    rings.append(np.array([0, h['cy'] + h['ay'], h['cz']]))
    P, F, _ = loft(rings)
    parts = [Part('head', P, F, weights_rows(len(P), [('Head', 1)]), 'head', 'body')]
    ear = par['ears']; ratio = par['head_adjustment']['ratio']
    for side, sx in (('l', 1), ('r', -1)):
        y = h['cy'] - ear['center_drop_ref'] * ratio
        surface_x = h['ax'] * superellipse_rho((y - h['cy']) / h['ay'], hd['bottom_exponent'])
        c = np.array([sx * (surface_x + ear['protrusion_ref'] * ratio - 2 * ear['half_thick'] + ear['embed']), y, ear['center_z']])
        P, F = ellipsoid(c, (ear['half_thick'], ear['half_height'], ear['half_width']), 10, 12)
        parts.append(Part('ear_' + side, P, F, weights_rows(len(P), [('Head', 1)]), 'ear', 'body'))
    ns = par['nose']; y = h['cy'] - ns['center_drop_ref'] * ratio
    z = h['cz'] + h['az'] * superellipse_rho((y - h['cy']) / h['ay'], hd['bottom_exponent']) + ns['radius'] * 0.35
    P, F = ellipsoid(np.array([0, y, z]), (ns['radius'],) * 3, 8, 10)
    parts.append(Part('nose', P, F, weights_rows(len(P), [('Head', 1)]), 'nose', 'body'))
    return parts


def ellipsoid(c, r, nr, ns, exponent=2.0, flatten_below=None):
    rings = [c - np.array([0, r[1], 0])]
    for phi in np.linspace(-math.pi / 2, math.pi / 2, nr + 1)[1:-1]:
        u = math.sin(phi); rho = superellipse_rho(u, exponent)
        rings.append(section(c + np.array([0, r[1] * u, 0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), r[0] * rho, r[2] * rho, ns, exponent))
    rings.append(c + np.array([0, r[1], 0]))
    P, F, _ = loft(rings)
    if flatten_below is not None:
        P[:, 1] = np.maximum(P[:, 1], flatten_below)
    return P, F


def arm_frame(par, sx):
    a = math.radians(par['arm']['pose_angle_deg'])
    d = np.array([sx * math.cos(a), -math.sin(a), 0.0])
    u = np.array([sx * math.sin(a), math.cos(a), 0.0])  # up-and-out, perpendicular to the arm in the coronal plane
    v = np.array([0.0, 0.0, 1.0])
    return d, u, v


def arm_profile(par, offset=0.0):
    """(s, half-extent along u, along v, exponent) stations; s=0 at the shoulder pivot."""
    a = par['arm']; sh = par['shoulder']; r0 = sh['socket_radius'] + offset
    L1, L2, L3 = a['upper_length'], a['fore_length'], a['hand_length']
    st = []
    for phi in np.linspace(-math.pi / 2, 0, 6)[1:-1]:  # the tube's own s=0 ring closes the socket  # hemispherical socket behind the pivot
        st.append((r0 * math.sin(phi), r0 * math.cos(phi), r0 * math.cos(phi), 2.0))
    def lerp(x, xs, ys):
        return float(np.interp(x, xs, ys))
    rad_s = [0, 0.04, L1 - 0.03, L1, L1 + 0.03, L1 + L2]
    rad_r = [r0, a['radius_upper'] + offset, a['radius_elbow'] + 0.004 + offset, a['radius_elbow'] + offset, a['radius_elbow'] + offset, a['radius_wrist'] + offset]
    ss = list(np.linspace(0.0, L1 - a['elbow_blend'], 5)) + list(np.linspace(L1 - a['elbow_blend'], L1 + a['elbow_blend'], 10)[1:]) + \
        list(np.linspace(L1 + a['elbow_blend'], L1 + L2 - a['wrist_blend'], 4)[1:]) + list(np.linspace(L1 + L2 - a['wrist_blend'], L1 + L2 + a['wrist_blend'], 6)[1:])
    for s in ss:
        r = lerp(s, rad_s, rad_r); st.append((s, r, r, 2.0))
    return st


def build_arm(par, D, side, sx):
    a = par['arm']; J = D['joints']; L1, L2, L3 = a['upper_length'], a['fore_length'], a['hand_length']
    d, u, v = arm_frame(par, sx); piv = J[side + 'Arm']; n = par['tessellation']['arm_segments']
    rings, ss = [], []
    st = arm_profile(par)
    for s, ru, rv, e in st:
        rings.append(section(piv + d * s, u, v, ru, rv, n, e)); ss.append(s)
    # mitten: from the wrist out, widening front-to-back, flattening in thickness, rounded tip
    w0 = L1 + L2 + a['wrist_blend']; tip = L1 + L2 + L3
    body_end = tip - a['mitten_half_width'] * 0.75
    for s in np.linspace(w0, body_end, 6)[1:]:
        f = smooth(w0, w0 + 0.05, s)
        ru = a['radius_wrist'] + (a['mitten_half_thickness'] - a['radius_wrist']) * f
        rv = a['radius_wrist'] + (a['mitten_half_width'] - a['radius_wrist']) * f
        rings.append(section(piv + d * s, u, v, ru, rv, n, 2.2)); ss.append(s)
    cap_len = tip - body_end
    for phi in np.linspace(0, math.pi / 2, 6)[1:-1]:
        s = body_end + cap_len * math.sin(phi)
        rings.append(section(piv + d * s, u, v, a['mitten_half_thickness'] * math.cos(phi), a['mitten_half_width'] * math.cos(phi), n, 2.2)); ss.append(s)
    seq = [piv - d * (par['shoulder']['socket_radius'])] + rings + [piv + d * tip]
    s_all = [-par['shoulder']['socket_radius']] + ss + [tip]
    P, F, ring_of = loft(seq)
    s = np.array(s_all)[ring_of]
    W = chain_weights(s, [(side + 'Arm', -1, L1 - a['elbow_blend']), (side + 'ForeArm', L1 + a['elbow_blend'], L1 + L2 - a['wrist_blend']),
                          (side + 'Hand', L1 + L2 + a['wrist_blend'], 9)])
    part = Part('arm_' + side[0].lower(), P, F, W, np.where(s < L1 + L2 - 0.02, 'arm', 'hand'), 'body')
    part.extra['s'] = s
    # distinct mitten thumb: rigid capsule on the front of the palm
    th = par['thumb']; tilt = math.radians(th['tilt_deg'])
    base = piv + d * (L1 + L2 + th['base_s']) + v * th['base_v'] - u * 0.012
    tdir = d * math.cos(tilt) + v * math.sin(tilt)
    tdir /= np.linalg.norm(tdir)
    tu = np.cross(tdir, v); tu /= np.linalg.norm(tu); tv = np.cross(tu, tdir)
    trings = [base - tdir * th['radius'] * 0.6]
    for s_ in np.linspace(0, th['length'], 5):
        trings.append(section(base + tdir * s_, tu, tv, th['radius'], th['radius'] * 0.92, 10))
    for phi in (0.6, 1.1):
        trings.append(section(base + tdir * (th['length'] + th['radius'] * math.sin(phi)), tu, tv, th['radius'] * math.cos(phi), th['radius'] * 0.92 * math.cos(phi), 10))
    trings.append(base + tdir * (th['length'] + th['radius']))
    TP, TF, _ = loft(trings)
    thumb = Part('thumb_' + side[0].lower(), TP, TF, weights_rows(len(TP), [(side + 'Hand', 1)]), 'hand', 'body')
    return [part, thumb]


def leg_profile(par, offset=0.0, top=None, bottom=None):
    hp, lg = par['hip'], par['leg']; r0 = hp['socket_radius'] + offset
    py = hp['pivot_y']; ky = lg['knee_y']; ay = lg['ankle_y']; b = lg['knee_blend']
    st = []
    for phi in np.linspace(-math.pi / 2, 0, 6)[1:-1]:  # the tube's own s=0 ring closes the socket
        st.append((r0 * math.sin(phi), r0 * math.cos(phi)))
    ds = [0, 0.05, py - ky - b, py - ky, py - ky + b, py - ay]
    dr = [r0, lg['radius_thigh'] + offset, lg['radius_knee'] + 0.006 + offset, lg['radius_knee'] + offset, lg['radius_knee'] + offset, lg['radius_ankle'] + offset]
    ss = list(np.linspace(0, py - ky - b, 5)) + list(np.linspace(py - ky - b, py - ky + b, 11)[1:]) + list(np.linspace(py - ky + b, (py - ay) if bottom is None else bottom, 5)[1:])
    for s in ss:
        st.append((s, float(np.interp(s, ds, dr))))
    return st


def leg_weights(par, side, s, blend=None):
    hp, lg = par['hip'], par['leg']; py = hp['pivot_y']; ky = lg['knee_y']; ay = lg['ankle_y']; b = blend or lg['knee_blend']
    return chain_weights(s, [(side + 'UpLeg', -1, py - ky - b), (side + 'Leg', py - ky + b, py - ay - 0.02), (side + 'Foot', py - ay + 0.03, 9)])


def build_leg(par, D, side, sx):
    J = D['joints']; piv = J[side + 'UpLeg']; n = par['tessellation']['leg_segments']
    d = np.array([0, -1.0, 0]); u = np.array([1.0, 0, 0]); v = np.array([0, 0, 1.0])
    st = leg_profile(par)
    st.append((par['hip']['pivot_y'] - par['leg']['ankle_y'] + 0.035, st[-1][1] * 0.9))
    rings = [section(piv + d * s, u, v, r, r, n) for s, r in st]
    seq = [piv - d * par['hip']['socket_radius']] + rings + [piv + d * (st[-1][0] + 0.03)]
    s_all = np.array([-par['hip']['socket_radius']] + [s for s, _ in st] + [st[-1][0] + 0.03])
    P, F, ring_of = loft(seq)
    s = s_all[ring_of]
    part = Part('leg_' + side[0].lower(), P, F, leg_weights(par, side, s), 'leg', 'body')
    part.extra['s'] = s
    return part


def foot_shell(par, D, side, sx, offset=0.0):
    ft = par['foot']; J = D['joints']; t = par['tessellation']
    cz = (ft['heel_z'] + ft['toe_z']) / 2; hz = (ft['toe_z'] - ft['heel_z']) / 2 + offset
    c = np.array([J[side + 'Foot'][0], ft['height'] / 2, cz])
    P, F = ellipsoid(c, (ft['half_width'] + offset, ft['height'] / 2 + offset, hz), t['foot_rings'], t['foot_segments'], ft['exponent'], flatten_below=0.0 if offset == 0 else -0.002)
    if offset == 0:
        P[:, 1] -= P[:, 1].min()
    toe = smooth(ft['toe_joint_z'] - 0.06, ft['toe_joint_z'] + 0.02, P[:, 2]) * 0.6
    W = weights_rows(len(P), [(side + 'Foot', 1 - toe), (side + 'ToeBase', toe)])
    return P, F, W


def build_body(par, D):
    parts = [build_torso(par, D)] + build_head(par, D)
    for side, sx in (('Left', 1), ('Right', -1)):
        parts += build_arm(par, D, side, sx)
        parts.append(build_leg(par, D, side, sx))
        P, F, W = foot_shell(par, D, side, sx)
        parts.append(Part('foot_' + side[0].lower(), P, F, W, 'foot', 'body'))
    return parts


# --------------------------------------------------------------------------- garments

def lipped_tube(rings, inner_scale_start=None, inner_scale_end=None, lip=0.012):
    """Close an open tube's ends by turning each end inward (a hem/lip), so no raw hole shows."""
    seq = list(rings)
    for end in ('start', 'end'):
        scale = inner_scale_start if end == 'start' else inner_scale_end
        if scale is None:
            continue
        ring = seq[0] if end == 'start' else seq[-1]
        c = ring.mean(0)
        inner = c + (ring - c) * scale
        nxt = seq[1] if end == 'start' else seq[-2]
        step = (ring.mean(0) - nxt.mean(0)); step = step / max(np.linalg.norm(step), 1e-9) * lip
        inner = inner + 0 * step
        if end == 'start':
            seq = [inner - step * 0.0] + seq
        else:
            seq = seq + [inner]
    return seq


def build_garments(par, D, body):
    G = par['garment']; J = D['joints']; k = D['k']; parts = []
    n = par['tessellation']['torso_segments']
    # Sweater body: offset torso, ribbed hem band, closed by inward lips at hem and neckline.
    hem = G['sweater_hem_y_ref'] * k
    rings = torso_rings(par, D, offset=G['sweater_offset'], y_min=hem, y_max=par['reference_neck_base_y'] * k)
    rib_rings = []
    for y, r in rings:
        if y < hem + 0.05:
            c = np.array([0, y, 0.0]); r = c + (r - c) * (1 + G['knit_rib_depth'] * np.cos(np.arange(n) * 2 * math.pi / n * 18)[:, None] * np.array([1, 0, 1]))
        rib_rings.append(r)
    top = rib_rings[-1]; c = top.mean(0)
    neck_r = par['neck']['radius'] + 0.006
    inner_top = c + (top - c) * (neck_r / np.abs(top - c)[:, [0, 2]].max(1).mean())
    bottom = rib_rings[0]; cb = bottom.mean(0)
    inner_bottom = cb + (bottom - cb) * 0.90 + np.array([0, 0.012, 0])
    seq = [inner_bottom] + rib_rings + [inner_top + np.array([0, 0.004, 0])]
    P, F, _ = loft(seq, False, False)
    parts.append(Part('sweater', P, F, torso_weight(par, D, P), 'sweater', 'sweater_torso'))
    # Turtleneck collar: separate rolled tube, inner wall hugging the neck.
    nr = par['neck']['radius']; y0, y1 = G['collar_bottom_y'], G['collar_top_y']
    outer = [section(np.array([0, y, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), nr + G['collar_offset'] + 0.012 * math.sin(math.pi * (y - y0) / (y1 - y0)),
                     nr + G['collar_offset'] + 0.012 * math.sin(math.pi * (y - y0) / (y1 - y0)), n, 2.0, rib=G['knit_rib_depth'] * 1.6, ribs=24) for y in np.linspace(y0, y1, 9)]
    roll = [section(np.array([0, y1 + 0.012, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), nr + G['collar_offset'] * 0.55, nr + G['collar_offset'] * 0.55, n)]
    inner = [section(np.array([0, y, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), nr + 0.007, nr + 0.007, n) for y in (y1, y0 + 0.01)]
    P, F, _ = loft(outer + roll + inner + [outer[0] * 0 + section(np.array([0, y0 - 0.004, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), nr + G['collar_offset'] * 0.7, nr + G['collar_offset'] * 0.7, n)], False, False)
    F = np.concatenate([F, close_ring(len(P) - n, 0, n)])
    W = chain_weights(P[:, 1], [('Spine', -1, 1.0), ('neck', 1.06, 1.095), ('Head', 1.16, 9)])
    parts.append(Part('collar', P, F, W, 'collar', 'collar'))
    # Sleeves (open at the cuff end with an inward lip) and stiff ribbed cuffs as separate shells.
    a = par['arm']; L1, L2 = a['upper_length'], a['fore_length']
    for side, sx in (('Left', 1), ('Right', -1)):
        d, u, v = arm_frame(par, sx); piv = J[side + 'Arm']; na = par['tessellation']['arm_segments']
        end = L1 + L2 - G['cuff_length'] + 0.012
        st = [x for x in arm_profile(par, G['sleeve_offset']) if x[0] <= end] + [(end, a['radius_wrist'] + G['sleeve_offset'] + 0.006, a['radius_wrist'] + G['sleeve_offset'] + 0.006, 2.0)]
        rings = [section(piv + d * s, u, v, ru, rv, na, e) for s, ru, rv, e in st]
        lipr = section(piv + d * (end - 0.006), u, v, a['radius_wrist'] + 0.010, a['radius_wrist'] + 0.010, na)
        seq = [piv - d * (par['shoulder']['socket_radius'] + G['sleeve_offset'])] + rings + [lipr]
        P, F, ring_of = loft(seq, True, False)
        s = np.array([-par['shoulder']['socket_radius'] - G['sleeve_offset']] + [x[0] for x in st] + [end - 0.006])[ring_of]
        W = chain_weights(s, [(side + 'Arm', -1, L1 - a['elbow_blend']), (side + 'ForeArm', L1 + a['elbow_blend'], L1 + L2 - a['wrist_blend']),
                              (side + 'Hand', L1 + L2 + a['wrist_blend'], 9)])
        sl = Part('sleeve_' + side[0].lower(), P, F, W, 'sleeve', 'sleeve_' + side[0].lower()); sl.extra['s'] = s
        parts.append(sl)
        # cuff: closed rectangular-profile ring (outer wall, two lips, inner wall), ribbed
        c0, c1 = L1 + L2 - G['cuff_length'], L1 + L2 - 0.004
        ro = a['radius_wrist'] + G['cuff_offset']; ri = a['radius_wrist'] + 0.006
        prof = [(c0, ri), (c0 - 0.004, ro - 0.01), (c0 + 0.006, ro)] + [(x, ro) for x in np.linspace(c0 + 0.012, c1 - 0.012, 5)] + [(c1 - 0.006, ro), (c1 + 0.002, ro - 0.012), (c1, ri)]
        rings = [section(piv + d * x, u, v, r, r, na, 2.0, rib=G['knit_rib_depth'] * 2 / r if r == ro else 0, ribs=16 if r == ro else 0) for x, r in prof]
        P, F, ring_of = loft(rings, False, False)
        F = np.concatenate([F, close_ring(len(P) - na, 0, na)])
        cs = np.array([x for x, _ in prof])[ring_of]
        # Provisional weights (independent nearest-body weights); the attach-shells ring policy replaces them.
        cuff = Part('cuff_' + side[0].lower(), P, F, nearest_weights(P, body, ('arm_' + side[0].lower(),)), 'cuff', 'cuff_' + side[0].lower())
        cuff.extra['s'] = cs
        parts.append(cuff)
    # Trousers: pelvis shell plus two ball-socket legs, one slot.
    waist = G['trouser_waist_y_ref'] * k
    tr = torso_rings(par, D, offset=G['trouser_offset'], y_min=par['torso_ref_rings'][0][0] * k, y_max=waist, n=n)
    first = tr[0][1]; c = first.mean(0); bottom = par['torso_bottom_y_ref'] * k - G['trouser_offset']
    o = G['trouser_offset']
    cap = [np.array([0, yr * k - o, 0.0]) + (first - c) * np.array([fx + o * (1 - fx) / 0.27, 0, fz + o * (1 - fz) / 0.2]) for yr, fx, fz in par['seat'][::-1]]
    top = tr[-1][1]; ct = top.mean(0)
    seq = [np.array([0, bottom, 0.0])] + cap + [r for _, r in tr] + [ct + (top - ct) * 0.88 + np.array([0, 0.006, 0])]
    P, F, _ = loft(seq, True, False)
    pelvis = Part('trousers_pelvis', P, F, torso_weight(par, D, P), 'trousers', 'trousers')
    trouser_parts = [pelvis]
    for side, sx in (('Left', 1), ('Right', -1)):
        piv = J[side + 'UpLeg']; nl = par['tessellation']['leg_segments']
        hem_s = par['hip']['pivot_y'] - G['trouser_hem_y']
        st = [(s, r) for s, r in leg_profile(par, G['trouser_offset'] + 0.006) if s < hem_s - 0.02] + [(hem_s - 0.02, par['leg']['radius_ankle'] + 0.034), (hem_s, par['leg']['radius_ankle'] + 0.036)]
        rings = [section(piv + np.array([0, -s, 0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), r, r, nl) for s, r in st]
        inner = section(piv + np.array([0, -hem_s + 0.012, 0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), par['leg']['radius_ankle'] + G['boot_offset'] + 0.006, par['leg']['radius_ankle'] + G['boot_offset'] + 0.006, nl)
        seq = [piv + np.array([0, par['hip']['socket_radius'] + G['trouser_offset'] + 0.006, 0])] + rings + [inner]
        P, F, ring_of = loft(seq, True, False)
        s = np.array([-(par['hip']['socket_radius'] + G['trouser_offset'])] + [x for x, _ in st] + [hem_s - 0.012])[ring_of]
        leg = Part('trousers_' + side[0].lower(), P, F, leg_weights(par, side, s), 'trousers', 'trousers'); leg.extra['s'] = s
        trouser_parts.append(leg)
    parts += trouser_parts
    # Boots: offset foot plus a shaft rising inside the trouser hem.
    for side, sx in (('Left', 1), ('Right', -1)):
        P, F, W = foot_shell(par, D, side, sx, G['boot_offset'])
        nl = par['tessellation']['leg_segments']; piv = J[side + 'UpLeg']
        shaft = [section(np.array([piv[0], y, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), par['leg']['radius_ankle'] + G['boot_offset'], par['leg']['radius_ankle'] + G['boot_offset'], nl)
                 for y in np.linspace(0.12, G['boot_top_y'], 6)]
        shaft.append(section(np.array([piv[0], G['boot_top_y'] - 0.01, 0.0]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), par['leg']['radius_ankle'] + 0.004, par['leg']['radius_ankle'] + 0.004, nl))
        SP, SF, _ = loft(shaft, False, False)
        SF = np.concatenate([SF, close_ring(len(SP) - nl, 0, nl)])
        sy = SP[:, 1]
        SW = chain_weights(sy, [(side + 'Foot', -1, par['leg']['ankle_y'] + 0.03), (side + 'Leg', par['leg']['ankle_y'] + 0.08, 9)])
        parts.append(Part('boot_' + side[0].lower(), P, F, W, 'boot', 'boots'))
        parts.append(Part('boot_shaft_' + side[0].lower(), SP, SF, SW, 'boot', 'boots'))
    # Hair placeholder (rigid to Head): a cap over the crown and a bun. Not a likeness.
    h = D['head']; o = G['hair_offset']; rings = []
    for phi in np.linspace(0.12, math.pi / 2, 9)[:-1]:
        u_ = math.sin(phi); y = h['cy'] + (h['ay'] + o) * u_; rho = superellipse_rho(u_, par['head']['top_exponent'])
        ring = section(np.array([0, y, h['cz']]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]), (h['ax'] + o) * rho, (h['az'] + o) * rho, 36)
        back = ring[:, 2] < h['cz'] + 0.25 * (h['az'] + o)  # hairline: leave the face clear
        ring[:, 1] -= np.where(back, 0.0, 0.0)
        rings.append(ring)
    rings.append(np.array([0, h['cy'] + h['ay'] + o, h['cz']]))
    lower = [section(np.array([0, h['cy'] + (h['ay'] + o) * math.sin(0.12) - 0.004, h['cz']]), np.array([1.0, 0, 0]), np.array([0, 0, 1.0]),
                     (h['ax'] + 0.002) * superellipse_rho(math.sin(0.12), 2.0), (h['az'] + 0.002) * superellipse_rho(math.sin(0.12), 2.0), 36)]
    P, F, _ = loft(lower + rings, False, True)
    F = np.concatenate([F, fan(len(P), P, 0, 36)])
    P = np.vstack([P, P[:36].mean(0)])
    parts.append(Part('hair_cap', P, F, weights_rows(len(P), [('Head', 1)]), 'hair', 'hair'))
    bp, bf = ellipsoid(np.array([0, h['cy'] + h['ay'] * 0.55, h['cz'] - h['az'] * 0.85]), (0.12, 0.11, 0.10), 10, 18)
    parts.append(Part('hair_bun', bp, bf, weights_rows(len(bp), [('Head', 1)]), 'hair', 'hair'))
    return parts


def close_ring(a, b, n):
    """Quad strip joining ring starting at index a to ring starting at index b (both n long)."""
    F = []
    for j in range(n):
        j1 = (j + 1) % n
        F.append((a + j, a + j1, b + j1)); F.append((a + j, b + j1, b + j))
    return np.array(F, np.int64)


def fan(center_index, P, start, n):
    return np.array([(start + (j + 1) % n, start + j, center_index) for j in range(n)], np.int64)


def nearest_weights(P, body, names):
    src = [p for p in body if p.name in names]
    BP = np.concatenate([p.P for p in src]); BW = np.concatenate([p.W for p in src])
    idx = np.argmin(((P[:, None] - BP[None]) ** 2).sum(2), 1)
    return BW[idx]


# --------------------------------------------------------------------------- GLB I/O

def pack(rows, fmt):
    rows = np.ascontiguousarray(rows)
    return rows.astype({'f': '<f4', 'H': '<u2', 'I': '<u4'}[fmt]).tobytes()


def vertex_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


class Writer:
    def __init__(self):
        self.data = bytearray(); self.views = []; self.accessors = []

    def add(self, arr, kind, comp, target=None, minmax=False):
        while len(self.data) % 4:
            self.data.append(0)
        off = len(self.data); fmt = {5126: 'f', 5123: 'H', 5125: 'I'}[comp]
        arr = np.asarray(arr)
        self.data.extend(pack(arr, fmt))
        v = {'buffer': 0, 'byteOffset': off, 'byteLength': len(self.data) - off}
        if target:
            v['target'] = target
        self.views.append(v)
        a = {'bufferView': len(self.views) - 1, 'componentType': comp, 'count': int(len(arr)), 'type': kind}
        if minmax:
            f32 = arr.astype('<f4').astype(float)
            a['min'] = [float(x) for x in f32.min(0)]; a['max'] = [float(x) for x in f32.max(0)]
        self.accessors.append(a)
        return len(self.accessors) - 1

    def glb(self, doc):
        doc['buffers'] = [{'byteLength': len(self.data)}]; doc['bufferViews'] = self.views; doc['accessors'] = self.accessors
        j = json.dumps(doc, separators=(',', ':'), sort_keys=True, allow_nan=False).encode(); j += b' ' * (-len(j) % 4)
        b = bytes(self.data) + b'\0' * (-len(self.data) % 4)
        body = struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\x00') + b
        return struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body


def merge(parts):
    P = []; F = []; W = []; off = 0; ranges = []
    for p in parts:
        P.append(p.P); F.append(p.F + off); W.append(p.W)
        ranges.append({'part': p.name, 'slot': p.slot, 'vertices': [off, off + len(p.P)], 'faces': [sum(len(x) for x in F[:-1]), sum(len(x) for x in F)]})
        off += len(p.P)
    return np.concatenate(P), np.concatenate(F), np.concatenate(W), ranges


def unrigged_glb(P, F, material):
    w = Writer()
    attrs = {'POSITION': w.add(P, 'VEC3', 5126, 34962, True), 'NORMAL': w.add(vertex_normals(P, F), 'VEC3', 5126, 34962)}
    ind = w.add(F.reshape(-1), 'SCALAR', 5125, 34963)
    doc = {'asset': {'version': '2.0', 'generator': VERSION}, 'scene': 0, 'scenes': [{'nodes': [0]}],
           'nodes': [{'name': 'master_body', 'mesh': 0}], 'materials': [material],
           'meshes': [{'name': 'master_body', 'primitives': [{'attributes': attrs, 'indices': ind, 'mode': 4, 'material': 0}]}]}
    return w.glb(doc)


def seeds_of(W):
    out = {}
    for i, row in enumerate(W):
        nz = [(JOINTS[j], float(row[j])) for j in np.argsort(-row, kind='stable')[:4] if row[j] > 0]
        out[str(i)] = {n: x for n, x in nz}
    return out


def bind_plan(D, W):
    J = D['joints']; bones = []
    for n in JOINTS:
        head = J[n]; kids = [c for c, p in PARENT.items() if p == n]
        tail = J[kids[0]] if kids and np.linalg.norm(J[kids[0]] - head) > 1e-6 else head + np.array([0, 0.05, 0])
        b = {'name': n, 'parent': PARENT[n], 'head': [float(x) for x in head], 'tail': [float(x) for x in tail], 'deform': n not in NONDEFORM}
        if n not in NONDEFORM:
            b['radius'] = 0.001  # every vertex is explicitly seeded; segment radii are never consulted
        bones.append(b)
    return {'mesh': 0, 'primitive': 0, 'bones': bones, 'seeds': seeds_of(W)}


def skinned_glb(body_doc_nodes, ibm, primitives, materials, name):
    """Write a skinned multi-primitive GLB on the bound body's exact skeleton (nodes and inverse binds copied)."""
    w = Writer(); prims = []
    for P, F, W, mat in primitives:
        top = np.argsort(-W, axis=1, kind='stable')[:, :4]
        tw = np.take_along_axis(W, top, 1); tw = tw / tw.sum(1, keepdims=True)
        tj = np.where(tw > 0, top, 0)
        attrs = {'POSITION': w.add(P, 'VEC3', 5126, 34962, True), 'NORMAL': w.add(vertex_normals(P, F), 'VEC3', 5126, 34962),
                 'JOINTS_0': w.add(tj, 'VEC4', 5123, 34962), 'WEIGHTS_0': w.add(tw, 'VEC4', 5126, 34962)}
        prims.append({'attributes': attrs, 'indices': w.add(F.reshape(-1), 'SCALAR', 5125, 34963), 'mode': 4, 'material': mat})
    nodes = copy.deepcopy(body_doc_nodes)
    mesh_node = next(i for i, n in enumerate(nodes) if 'mesh' in n)
    nodes[mesh_node]['name'] = name
    joints = [next(i for i, n in enumerate(nodes) if n.get('name') == j) for j in JOINTS]
    doc = {'asset': {'version': '2.0', 'generator': VERSION}, 'scene': 0,
           'scenes': [{'nodes': [mesh_node, joints[0]]}], 'nodes': nodes, 'materials': materials,
           'meshes': [{'name': name, 'primitives': prims}],
           'skins': [{'joints': joints, 'skeleton': joints[0], 'inverseBindMatrices': w.add(np.asarray(ibm), 'MAT4', 5126)}]}
    return w.glb(doc)


MATERIALS = {'body': {'name': 'felt-skin', 'extras': {'semantic': 'felt', 'colour': 'client-supplied'}},
             'knit': {'name': 'knit', 'extras': {'semantic': 'knit wool; shallow rib relief only', 'colour': 'client-supplied'}},
             'woven': {'name': 'woven', 'extras': {'semantic': 'woven cloth', 'colour': 'client-supplied'}},
             'leather': {'name': 'leather', 'extras': {'semantic': 'felted leather', 'colour': 'client-supplied'}},
             'hair': {'name': 'hair', 'extras': {'semantic': 'felt hair placeholder', 'colour': 'client-supplied'}}}
SLOT_MATERIAL = {'body': 'body', 'sweater_torso': 'knit', 'collar': 'knit', 'sleeve_l': 'knit', 'sleeve_r': 'knit', 'cuff_l': 'knit', 'cuff_r': 'knit',
                 'trousers': 'woven', 'boots': 'leather', 'hair': 'hair'}
SLOTS = ['body', 'sweater_torso', 'collar', 'sleeve_l', 'sleeve_r', 'cuff_l', 'cuff_r', 'trousers', 'boots', 'hair']


def visibility(body, par):
    """Explicit mask: body faces hidden under clothing. Covered = torso/neck, legs, feet and the arm up to the cuff."""
    G = par['garment']; a = par['arm']; hide_end = a['upper_length'] + a['fore_length'] - G['cuff_length'] + 0.02
    out = {}
    for p in body:
        if p.name == 'torso' or p.name.startswith(('leg_', 'foot_')):
            out[p.name] = np.ones(len(p.F), bool)
        elif p.name.startswith('arm_'):
            s = p.extra['s']; out[p.name] = (s[p.F] < hide_end).all(1)
        else:
            out[p.name] = np.zeros(len(p.F), bool)
    return out


def generate(par, out):
    out.mkdir(parents=True, exist_ok=True)
    D = derive(par)
    body = build_body(par, D)
    P, F, W, ranges = merge(body)
    raw = unrigged_glb(P, F, MATERIALS['body'])
    (out / 'body-unrigged.glb').write_bytes(raw)
    plan = bind_plan(D, W)
    plan_path = out / 'bind-plan.json'; plan_path.write_text(json.dumps(plan, sort_keys=True) + '\n')
    body_path = out / 'body.glb'
    if body_path.exists():
        body_path.unlink()
    bind = rigtools.execute('bind-template', out / 'body-unrigged.glb', hashlib.sha256(raw).hexdigest(), body_path, plan)
    bdoc = json.loads(body_path.read_bytes()[20:20 + struct.unpack_from('<I', body_path.read_bytes(), 12)[0]])
    ibm = [np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [-x, -y, -z, 1]], float).reshape(-1) for x, y, z in (D['joints'][n] for n in JOINTS)]
    garments = build_garments(par, D, body)
    return D, body, garments, ranges, bind, bdoc, ibm, plan


def assemble_clothed(par, D, body, garments, bdoc, ibm, cuff_weights=None):
    vis = visibility(body, par)
    visible_body = []
    for p in body:
        keep = ~vis[p.name]
        if keep.all():
            visible_body.append(p); continue
        if not keep.any():
            continue
        used = np.unique(p.F[keep]); remap = -np.ones(len(p.P), np.int64); remap[used] = np.arange(len(used))
        q = Part(p.name, p.P[used], remap[p.F[keep]], p.W[used], p.region[used], p.slot)
        q.extra = {k: v[used] for k, v in p.extra.items()}
        q.extra['source_vertices'] = used
        visible_body.append(q)
    if cuff_weights:
        for g in garments:
            if g.name in cuff_weights:
                g.W = cuff_weights[g.name]
    parts = visible_body + garments
    by_slot = {s: [p for p in parts if p.slot == s] for s in SLOTS}
    mats = [MATERIALS[m] for m in ('body', 'knit', 'woven', 'leather', 'hair')]
    mi = {m['name']: i for i, m in enumerate(mats)}
    prims = []; slot_ranges = []
    for s in SLOTS:
        if not by_slot[s]:
            continue
        P, F, W, rr = merge(by_slot[s])
        prims.append((P, F, W, mi[MATERIALS[SLOT_MATERIAL[s]]['name']])); slot_ranges.append({'slot': s, 'parts': rr})
    clothed = skinned_glb(bdoc['nodes'], ibm, prims, mats, 'master_body_clothed')
    P, F, W, eval_ranges = merge(parts)
    ev = skinned_glb(bdoc['nodes'], ibm, [(P, F, W, 0)], [MATERIALS['body']], 'master_body_clothed_eval')
    return clothed, ev, slot_ranges, eval_ranges, parts, vis


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--params', type=Path)
    a = ap.parse_args()
    par = json.loads(a.params.read_text()) if a.params else copy.deepcopy(DEFAULT)
    D, body, garments, ranges, bind, bdoc, ibm, plan = generate(par, a.out)
    clothed, ev, slot_ranges, eval_ranges, parts, vis = assemble_clothed(par, D, body, garments, bdoc, ibm)
    (a.out / 'clothed.glb').write_bytes(clothed); (a.out / 'clothed-eval.glb').write_bytes(ev)
    print(json.dumps({'body_sha256': bind['candidate_sha256'], 'triangles_body': int(sum(len(p.F) for p in body)),
                      'triangles_clothed': int(sum(len(p.F) for p in parts))}, indent=1))


if __name__ == '__main__':
    main()
