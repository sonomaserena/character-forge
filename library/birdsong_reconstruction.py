"""CF-08 · Mrs. Birdsong modular reconstruction on the retained C3 master body and CF-06B face.

    python library/birdsong_reconstruction.py [--out library/birdsong]

Reads only the pinned C3-face GLB (which contains the bare C3 body bytes as its prefix) and writes:

  birdsong.glb               assembled review candidate: C3-face bytes as a prefix, Birdsong components appended
  birdsong-eval.glb          one skinned primitive of every visible triangle, for the unchanged Workshop replay
  components/*.glb           each component on its own (head attachments in Head space, garments skinned
                             to the same 24-joint skeleton) so it can be reused or refit independently
  manifest.json              hashes, roles, dependencies, fit parameters, hidden-body mask and budgets

Master-body upgrade contract: the body and its face are never edited. Every component is fitted by
measuring the body it is given (ray casts and closest points against named joint regions), so a future
body is a separately versioned input to the same command. The refit must then be re-validated in full.
"""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'library')]
import birdsong_kit as kit  # noqa: E402
import hybrid_master_body_eval as ev  # noqa: E402
import master_body as mb  # noqa: E402
from characterforge.meshops import GLB  # noqa: E402

VERSION = 'cf08-birdsong-1'
FACE_GLB = ROOT / 'library/facial-construction/C3-face.glb'
PINS = {'C3-face': 'f4f1853ccfb03cbb709e52abd13a30c8b4b685076b16db5a001467f74ee59b84',
        'C3-body': '851aae678e54837c40abf62a04cfee7eb17960121bdd9b201ea4a075acbb6c0d'}
BODY_GLB = ROOT / 'library/hybrid-surface-refinement/C3-body.glb'
REFERENCES = {
    'CH-02-P': 'cc7cc5c947894b4679bcb9bd5c1e225ca0e340f64cf06120c241d837c096a638',
    'CH-02-A2': 'd58bb4f43f19a1f4affdeae8b891c2656b4586101f3cfa4ded400611043cae0e',
    'CH-02': '9e590a51f140efdf7a971609adc04f73840317331f4260e28f2d3904f4ddff7f',
}

# sRGB swatches sampled from CH-02-P (regional medians, lifted slightly for shading), see README.
PALETTE = {
    'skin': (246, 194, 146), 'blush': (236, 136, 118), 'nose': (234, 134, 104),
    'hair-honey': (212, 146, 80), 'hair-silver': (208, 192, 180), 'hair-honey-light': (226, 170, 108),
    'brass': (198, 152, 72), 'knit': (152, 98, 150), 'rib': (222, 182, 206),
    'felt-sage': (138, 140, 84), 'stitch': (222, 166, 78), 'felt-brown': (148, 84, 42),
}

PARAMS = {
    'version': VERSION,
    'units': 'C3 rest model units (height 1.70); +Y up, +Z front, +X character left',
    'face': {'cheek_center': [0.218, 1.284], 'cheek_radii': [0.058, 0.054], 'cheek_lift': 0.0035,
             'nose_center': [0.0, 1.326, 0.314], 'nose_radius': 0.041},
    'hair': {'center': [0.0, 1.40, -0.02],
             # lower boundary of the hair cap: polar angle from +Y (deg) at azimuth from +Z toward +X (deg)
             'boundary_deg': [[0, 55], [18, 58], [35, 64], [50, 76], [68, 96], [90, 121], [112, 123], [140, 125], [180, 128]],
             'thickness_crown': 0.030, 'thickness_side': 0.050, 'back_bulge': 0.045, 'ear_cover': 0.016, 'coils': 10,
             'coil_relief': 0.011, 'wave_rad': 0.06, 'wave_lobes': 6, 'segments': 36,
             'silver_front': [0, 2, 3], 'silver_back': [0, 2, 4, 6],
             'bun_direction': [0.70, 0.70, -0.14], 'bun_offset': 0.080, 'bun_core_radii': [0.10, 0.152], 'bun_turns': 3.4, 'bun_yarn_radius': 0.028,
             'bun_samples': 56, 'bun_sides': 5, 'tendril_turns': 2.5, 'tendril_length': 0.15, 'tendril_radius': 0.012},
    'glasses': {'rim_radius': 0.097, 'wire_radius': 0.0062, 'standoff': 0.022, 'rim_segments': 24, 'wire_sides': 5,
                'yaw_deg': 9.0, 'temple_end': [0.355, 1.435, -0.05]},
    'sweater': {'hem_bottom': 0.505, 'rib_top': 0.582, 'top': 1.05, 'ease': 0.040, 'segments': 40, 'cable_columns': 10,
                'cable_relief': 0.014, 'sleeve_start': -0.03, 'sleeve_end': 0.232, 'sleeve_radius': [0.138, 0.128, 0.116],
                'sleeve_segments': 20, 'cuff': [0.204, 0.268], 'cuff_extra': 0.014, 'clearance': 0.012, 'collar_head_share': 0.45,
                'junction_share': 0.5, 'junction_s': [-0.02, 0.09],
                'side_ease': 0.028, 'hand_zone': [0.55, 0.80]},
    'trousers': {'top': 0.66, 'hem': 0.19, 'ease': 0.022, 'inner_gap': 0.010, 'segments': 24, 'clearance': 0.008},
    'boots': {'top': 0.207, 'ease': 0.017, 'segments': 20, 'clearance': 0.008, 'stitch_y': 0.030, 'under_trousers': 0.014},
}

TORSO_JOINTS = ('Hips', 'Spine02', 'Spine01', 'Spine', 'neck', 'LeftShoulder', 'RightShoulder')
SIDES = (('Left', 1), ('Right', -1))


def srgb_linear(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def sha(b):
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- body

class Body:
    """The pinned C3 body as numbers: positions, faces, weights, joints, outward normals and regions."""

    def __init__(self, path=FACE_GLB):
        raw = path.read_bytes()
        assert sha(raw) == PINS['C3-face'], 'C3-face hash mismatch'
        self.raw = raw
        self.P, self.F, self.W, D = ev.read_skinned(path)
        self.J = D['joints']
        self.D = D
        c = self.P.mean(0)
        vol = np.einsum('ij,ij->i', self.P[self.F[:, 0]] - c, np.cross(self.P[self.F[:, 1]] - c, self.P[self.F[:, 2]] - c)).sum()
        assert vol > 0, 'C3 winding expected outward'
        self.FN = kit.face_normals(self.P, self.F)
        self.dom = np.array(mb.JOINTS)[self.W.argmax(1)]
        self.head_rigid = self.W[:, mb.JI['Head']] > 0.999

    def tris(self, vmask):
        """Faces whose three vertices all satisfy vmask."""
        return np.where(vmask[self.F].all(1))[0]

    def region(self, joints, extra=None):
        m = np.isin(self.dom, joints)
        return m if extra is None else m & extra

    def arm_s(self, side):
        a, h = self.J[side + 'Arm'], self.J[side + 'Hand']
        d = (h - a) / np.linalg.norm(h - a)
        return (self.P - a) @ d, a, d


class Part:
    """A component piece. W is None for Head-rigid pieces (stored in Head space in the assembly)."""

    def __init__(self, name, component, P, F, material, W=None, extras=None):
        self.name, self.component, self.P, self.F, self.material = name, component, np.asarray(P, float), np.asarray(F, np.int64), material
        self.W = None if W is None else np.asarray(W, float)
        self.extras = extras or {}
        assert self.F.max() < len(self.P)
        if self.W is not None:
            assert self.W.shape == (len(self.P), len(mb.JOINTS)) and np.allclose(self.W.sum(1), 1)


def head_weights(n):
    W = np.zeros((n, len(mb.JOINTS))); W[:, mb.JI['Head']] = 1
    return W


# --------------------------------------------------------------------------- face accents (CF-06B face preserved)

def face_surface(body):
    import facial_construction as fc
    return fc.Surface(body.P, body.F)


def disk(rings, segs):
    """Unit disc: centre plus `rings` concentric rings, dense enough that its chords follow the cheek."""
    t = np.arange(segs) * 2 * math.pi / segs
    uv = [np.zeros((1, 2))] + [np.column_stack([np.cos(t), np.sin(t)]) * (k / rings) for k in range(1, rings + 1)]
    F = list(kit.cap(0, 1, segs)) + list(kit.grid_faces(rings, segs) + 1)
    return np.vstack(uv), np.array(F, np.int64)


def build_face(body):
    import facial_construction as fc
    prm = PARAMS['face']
    surf = face_surface(body)
    head_ids = body.tris(body.head_rigid); head_tris = body.F[head_ids]
    uv, disk_f = disk(4, 20)
    parts = []
    for side, sx in SIDES:
        cx, cy = prm['cheek_center']; rx, ry = prm['cheek_radii']
        x = sx * cx + rx * uv[:, 0]; y = cy + ry * uv[:, 1]
        dome = 1 - (uv ** 2).sum(1)
        z = np.array([surf.z(a, b) for a, b in zip(x, y)])
        # conform along the skin normal (not +Z), so the blush wraps the curve of the cheek at three-quarter views
        cp, ti, _, _ = kit.closest_points(np.column_stack([x, y, z]), body.P, head_tris)
        P = cp + body.FN[head_ids[ti]] * (prm['cheek_lift'] + 0.0012 * dome)[:, None]
        F = np.where((kit.face_normals(P, disk_f)[:, 2] < 0)[:, None], disk_f[:, [0, 2, 1]], disk_f)
        parts.append(Part('cheek' + side, 'face-accents', P, F, 'blush'))
    c = np.array(prm['nose_center']); r = prm['nose_radius']
    P, F = kit.ellipsoid(c, np.eye(3), (r, r, r * 1.05), 8, 14)
    parts.append(Part('nose', 'face-accents', P, F, 'nose'))
    return parts


# --------------------------------------------------------------------------- hair

class HeadField:
    """Radial distance from the hair centre to the bare skull (ears and nose excluded) in any direction."""

    def __init__(self, body):
        h = PARAMS['hair']; self.c = np.array(h['center'])
        P = body.P
        ear = body.head_rigid & (np.abs(P[:, 0]) > 0.315) & (P[:, 1] < 1.395) & (P[:, 1] > 1.19) & (P[:, 2] < 0.04) & (P[:, 2] > -0.11)
        nose = np.linalg.norm(P - np.array(PARAMS['face']['nose_center']), axis=1) < 0.06
        self.ear = ear
        skull = body.tris(body.head_rigid & ~ear & ~nose)
        self.tri = P[body.F[skull]]
        self.all_tri = P[body.F[body.tris(body.head_rigid)]]
        bnd = np.radians(np.array(h['boundary_deg'], float))
        full = np.vstack([bnd, np.column_stack([2 * math.pi - bnd[1:-1, 0], bnd[1:-1, 1]])[::-1]])
        self.bphi, self.bth = full[:, 0], full[:, 1]

    @staticmethod
    def direction(theta, phi):
        return np.stack([np.sin(theta) * np.sin(phi), np.cos(theta), np.sin(theta) * np.cos(phi)], -1)

    def radius(self, theta, phi):
        d = self.direction(theta, phi).reshape(-1, 3)
        r = kit.raycast(np.broadcast_to(self.c, d.shape), d, self.tri)
        if np.isnan(r).any():
            r2 = kit.raycast(np.broadcast_to(self.c, d.shape), d, self.all_tri)
            r = np.where(np.isnan(r), r2, r)
        assert not np.isnan(r).any(), 'skull ray miss'
        return r.reshape(np.shape(theta))

    def radius_cover(self, theta, phi, cover):
        """Skull radius, widened to pass over the ears with `cover` clearance, smoothed around each ring."""
        r = self.radius(theta, phi)
        d = self.direction(theta, phi).reshape(-1, 3)
        ra = kit.raycast(np.broadcast_to(self.c, d.shape), d, self.all_tri).reshape(np.shape(theta))
        bump = np.where(np.isnan(ra), 0, np.maximum(ra + cover - r, 0))
        k = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
        sm = sum(w * np.roll(bump, i - 2, axis=-1) for i, w in enumerate(k))
        return r + np.maximum(bump, sm * 1.6)

    def boundary(self, phi):
        return kit.periodic_interp(np.mod(phi, 2 * math.pi), self.bphi, self.bth)

    def coords(self, X):
        v = X - self.c; rr = np.linalg.norm(v, axis=1)
        theta = np.arccos(np.clip(v[:, 1] / rr, -1, 1)); phi = np.arctan2(v[:, 0], v[:, 2])
        return theta, phi, rr


def build_hair(body):
    h = PARAMS['hair']; field = HeadField(body); c = field.c
    M = h['segments']; nc = h['coils']
    phi = np.arange(M) * 2 * math.pi / M
    tb = field.boundary(phi)
    back = np.clip(-np.cos(phi), 0, 1)
    side = np.abs(np.sin(phi))
    wave = -np.cos(h['wave_lobes'] * phi) * h['wave_rad']
    # ring schedule: smooth crown, then two rings per coil (groove, ridge), then the rolled lip
    ts = [0.13, 0.26, 0.38]
    coil_t = np.linspace(0.45, 1.0, 2 * nc + 1)
    ts += list(coil_t)
    rings, mats_ring, ridge = [], [], []
    for k, t in enumerate(ts):
        w = kit.smoothstep(0.42, 0.62, t)
        theta = t * tb + wave * w
        r_head = field.radius_cover(theta, phi, h['ear_cover'])
        thk = h['thickness_crown'] + (h['thickness_side'] - h['thickness_crown']) * kit.smoothstep(0.2, 0.75, t) * (0.55 + 0.45 * np.maximum(side, back))
        thk = thk + h['back_bulge'] * back * np.sin(math.pi * np.clip((t - 0.3) / 0.7, 0, 1)) ** 1.5
        is_ridge = k >= 3 and (k - 3) % 2 == 1
        rel = h['coil_relief'] * (1.0 if is_ridge else -0.4) * kit.smoothstep(0.45, 0.6, t) if k >= 3 else 0.0
        lip = kit.smoothstep(0.86, 1.0, t)
        low = kit.smoothstep(math.radians(100), math.radians(122), theta)  # hug the nape where the skull turns under
        R = r_head + thk * (1 - (0.35 + 0.3 * low) * lip) + rel
        rings.append(c + R[:, None] * field.direction(theta, phi))
        ridge.append(is_ridge)
    # rolled lip: rounded edge then tuck under the skin
    for dt, frac in ((0.035, 0.45), (0.05, -0.35)):
        theta = tb + dt + wave
        r_head = field.radius_cover(theta, phi, h['ear_cover'] * 0.5)
        rings.append(c + (r_head + frac * h['thickness_side'] * (1 if frac > 0 else 0.3))[:, None] * field.direction(theta, phi))
    P = np.vstack([c + field.radius(np.zeros(1), np.zeros(1))[0] * np.array([0, 1, 0]) + np.array([0, h['thickness_crown'], 0])] + rings)
    F = np.vstack([kit.cap(0, 1, M)[:, [0, 2, 1]], kit.grid_faces(len(rings), M) + 1])
    # winding: outward from the hair centre
    cen = P[F].mean(1); n = kit.face_normals(P, F)
    if ((cen - c) * n).sum(1).mean() < 0:
        F = F[:, [0, 2, 1]]
    # material per face from its ring band: coil index counted from the boundary
    band = np.concatenate([np.full(M, -1), np.repeat(np.arange(len(rings) - 1), 2 * M)])
    fphi = np.concatenate([phi, np.tile(np.repeat(phi + math.pi / M, 2), len(rings) - 1)])
    front, behind = set(h['silver_front']), set(h['silver_back'])
    mats = []
    for b, fp in zip(band, fphi):
        if b < 3:
            mats.append('hair-honey'); continue
        from_boundary = nc - 1 - (b - 3) // 2
        silver = front if math.cos(fp) > -0.25 else behind
        mats.append('hair-silver' if 0 <= from_boundary < nc and from_boundary in silver else 'hair-honey')
    mats = np.array(mats)
    parts = []
    for mat in ('hair-honey', 'hair-silver'):
        sel = F[mats == mat]
        used = np.unique(sel); remap = -np.ones(len(P), np.int64); remap[used] = np.arange(len(used))
        parts.append(Part('hairCap' + ('Honey' if mat == 'hair-honey' else 'Silver'), 'hair', P[used], remap[sel], mat))
    # buns: oblate yarn core with a spiral yarn rosette facing outward
    for sname, sx in SIDES:
        a = np.array(h['bun_direction']) * np.array([sx, 1, 1]); a /= np.linalg.norm(a)
        th, ph, _ = field.coords((c + a)[None])
        B = c + a * (field.radius(th, ph)[0] + h['bun_offset'])
        e1 = np.cross(a, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(a, e1)
        ra, rp = h['bun_core_radii']
        cp, cf = kit.ellipsoid(B, (a, e1, e2), (ra, rp, rp), 8, 14)
        parts.append(Part('bunCore' + sname, 'hair', cp, cf, 'hair-honey'))
        n = h['bun_samples']; u = np.linspace(0, 1, n)
        psi = 0.12 + 1.62 * u ** 0.85; alpha = sx * 2 * math.pi * h['bun_turns'] * u
        yr = h['bun_yarn_radius']
        lift = (ra + yr * 0.55) * np.cos(psi); spread = (rp + yr * 0.55) * np.sin(psi)
        path = B + a * lift[:, None] + spread[:, None] * (np.cos(alpha)[:, None] * e1 + np.sin(alpha)[:, None] * e2)
        rad = yr * (0.55 + 0.45 * kit.smoothstep(0, 0.12, u))
        tp, tf = kit.tube(path, rad, h['bun_sides'])
        parts.append(Part('bunYarn' + sname, 'hair', tp, tf, 'hair-honey'))
    # curly tendrils in front of each ear
    for sname, sx in SIDES:
        ph0 = sx * math.radians(80); th0 = float(field.boundary(np.array([ph0]))[0]) - math.radians(4)
        d0 = field.direction(np.array(th0), np.array(ph0)); S = c + d0 * (field.radius_cover(np.array([th0]), np.array([ph0]), h['ear_cover'])[0] + 0.02)
        n = 30; u = np.linspace(0, 1, n); turns = h['tendril_turns']
        out = np.array([sx * 1.0, 0, 0.35]); out /= np.linalg.norm(out); fwd = np.cross(out, [0, 1, 0])
        ang = 2 * math.pi * turns * u
        hr = 0.008 + 0.016 * kit.smoothstep(0, 0.25, u)
        path = S + np.array([0, -h['tendril_length'], 0.01]) * u[:, None] + out * (0.006 + 0.01 * u)[:, None] \
            + hr[:, None] * (np.cos(ang)[:, None] * out + np.sin(ang)[:, None] * fwd)
        rad = h['tendril_radius'] * (1 - 0.45 * u)
        tp, tf = kit.tube(path, rad, 4)
        parts.append(Part('tendril' + sname, 'hair', tp, tf, 'hair-honey-light'))
    return parts, field


# --------------------------------------------------------------------------- glasses

def build_glasses(body):
    g = PARAMS['glasses']
    import facial_construction as fc
    surf = face_surface(body)
    A = fc.SPEC['authoring']
    ex, ey = fc.selected('eye_spacing') / 2, A['eye_y']
    R, wr = g['rim_radius'], g['wire_radius']
    parts = []
    hinge = {}
    rim_z = {}
    for side, sx in SIDES:
        yaw = math.radians(g['yaw_deg']) * sx
        normal = np.array([math.sin(yaw), 0, math.cos(yaw)])
        t = np.linspace(0, 2 * math.pi, 48, endpoint=False)
        e1 = np.array([math.cos(yaw), 0, -math.sin(yaw)]); e2 = np.array([0, 1.0, 0])
        ring = lambda z0: np.array([sx * ex, ey, z0]) + R * (np.cos(t)[:, None] * e1 + np.sin(t)[:, None] * e2)
        # place the rim plane so every point of the ring clears the skin (and the eye/brow relief) by the standoff
        z0 = 0.2
        for _ in range(3):
            pts = ring(z0)
            need = max(surf.z(p[0], p[1]) + 0.0075 for p in pts) + g['standoff'] - min(p[2] for p in pts)
            z0 += need
        center = np.array([sx * ex, ey, z0])
        P, F = kit.torus(center, normal, R, wr, g['rim_segments'], g['wire_sides'])
        parts.append(Part('rim' + side, 'glasses', P, F, 'brass'))
        hinge[side] = center + R * e1 * sx + np.array([0, 0.008, 0])
        rim_z[side] = z0
    # bridge: shallow arch over the nose between the inner rim edges
    zb = max(rim_z.values())
    inner = {s: np.array([sx * (ex - R * 0.98), ey + 0.012, zb - 0.004]) for s, sx in SIDES}
    u = np.linspace(0, 1, 9)
    path = inner['Right'][None] * (1 - u)[:, None] + inner['Left'][None] * u[:, None]
    path[:, 1] += 0.016 * np.sin(math.pi * u)
    path[:, 2] += 0.010 * np.sin(math.pi * u)
    P, F = kit.tube(path, wr * 0.95, g['wire_sides'])
    parts.append(Part('bridge', 'glasses', P, F, 'brass'))
    # temples: from the hinge, around the head clear of the skin, into the hair above the ear
    field = HeadField(body)
    for side, sx in SIDES:
        end = np.array(g['temple_end']) * np.array([sx, 1, 1])
        n = 14; u = np.linspace(0, 1, n)
        base = hinge[side][None] * (1 - u)[:, None] + end[None] * u[:, None]
        # keep at least 9 mm off the bare skull along the way (radially from the hair centre)
        th, ph, rr = field.coords(base)
        rs = field.radius(th, ph)
        push = np.maximum(rs + 0.009 - rr, 0) * (1 - kit.smoothstep(0.75, 1.0, u))
        path = base + (base - field.c) / rr[:, None] * push[:, None]
        path[:, 0] += sx * 0.012 * np.sin(math.pi * np.clip(u * 1.3, 0, 1))
        P, F = kit.tube(path, wr * 0.9, g['wire_sides'])
        parts.append(Part('temple' + side, 'glasses', P, F, 'brass', extras={'tip': end.tolist()}))
    return parts


# --------------------------------------------------------------------------- garments

def ring_section(body, tri_ids, center, phi, fallback=None):
    """Horizontal far-hit distance from `center` to the given body faces at each azimuth (0 = +Z, 90° = +X)."""
    d = np.stack([np.sin(phi), np.zeros_like(phi), np.cos(phi)], 1)
    r = kit.raycast(np.broadcast_to(center, d.shape), d, body.P[body.F[tri_ids]])
    if fallback is not None:
        r = np.where(np.isnan(r), fallback(d), r)
    return r


def fill_nan(a):
    a = np.array(a, float)
    if np.isnan(a).all():
        return a
    idx = np.arange(len(a)); ok = ~np.isnan(a)
    return np.interp(idx, idx[ok], a[ok], period=len(a))


def build_sweater(body):
    s = PARAMS['sweater']; M = s['segments']
    phi = np.arange(M) * 2 * math.pi / M
    nonarm = ~np.isin(body.dom, [x + y for x in ('Left', 'Right') for y in ('Arm', 'ForeArm', 'Hand')]) & ~body.head_rigid
    torso_tris = body.tris(nonarm)
    ys = np.linspace(s['rib_top'] - 0.03, 0.985, 16)
    raw = []
    for y in ys:
        r = ring_section(body, torso_tris, np.array([0, y, 0.0]), phi)
        raw.append(fill_nan(r))
    raw = np.array(raw)
    # hang: below the fullest section, the knit falls straight
    env = raw.copy()
    for i in range(len(ys)):
        env[i] = raw[i:].max(0) if ys[i] < 0.80 else raw[i]
    # full ease front and back; less at the sides where C3's A-pose hands hang beside the hips
    side_w = np.abs(np.sin(phi))[None] ** 2 * kit.smoothstep(s['hand_zone'][0] - 0.06, s['hand_zone'][0], ys)[:, None] * (1 - kit.smoothstep(s['hand_zone'][1], s['hand_zone'][1] + 0.08, ys))[:, None]
    env = env + s['ease'] - (s['ease'] - s['side_ease']) * side_w
    # boxy superellipse floor so the oversized sweater reads square rather than following the belly
    hx = np.interp(ys, [0.55, 0.75, 0.88, 0.985], [0.315, 0.31, 0.30, 0.285])
    hz = np.interp(ys, [0.55, 0.80, 0.985], [0.285, 0.27, 0.235])
    nexp = 2.8
    cs, sn = np.cos(phi), np.sin(phi)
    box = 1 / ((np.abs(sn)[None] / hx[:, None]) ** nexp + (np.abs(cs)[None] / hz[:, None]) ** nexp) ** (1 / nexp)
    rad = np.maximum(env, box)
    # cable relief: braided columns (rib that zigzags ring to ring)
    cols = s['cable_columns']
    rings = []
    for i, y in enumerate(ys):
        zig = (0.22 if i % 2 else -0.22) * (2 * math.pi / cols)
        rel = s['cable_relief'] * np.clip(np.cos(cols * (phi + zig / cols)), -0.3, 1)
        rr = rad[i] + rel * kit.smoothstep(ys[0], ys[0] + 0.03, y)
        rings.append(np.column_stack([rr * sn, np.full(M, y), rr * cs]))
    # shoulder yoke up to the neck opening
    top_rad = rad[-1]
    for y, f in ((1.012, 0.86), (1.034, 0.70), (s['top'], 0.56)):
        rr = np.maximum(top_rad * f, 0.165 + 0.02 * np.abs(cs))
        rings.append(np.column_stack([rr * sn, np.full(M, y), rr * cs]))
    P = np.vstack(rings); F = kit.grid_faces(len(rings), M)
    F = fix_winding(P, F, np.array([0, 0.8, 0]), axis=1)
    P, moved = kit.push_out(P, F, body.P, body.F[torso_tris], body.FN[torso_tris], s['clearance'])
    W, _ = kit.transfer_weights(P, F, body.P, body.F[torso_tris], body.W, 4)
    parts = [Part('sweaterBody', 'sweater', P, F, 'knit', W, {'push_out_max': moved})]
    # hem rib: a rolled band over the bottom of the body shell
    bot = rad[0] + 0.012
    hem = []
    for y, f, rib in ((s['hem_bottom'] + 0.012, -0.022, 0.0), (s['hem_bottom'], 0.0, 1.0), (s['hem_bottom'] + 0.03, 0.006, 1.0),
                      (s['rib_top'] - 0.012, 0.004, 1.0), (s['rib_top'], -0.016, 0.0)):
        rr = bot + f + rib * 0.006 * np.cos(M / 2 * phi)
        hem.append(np.column_stack([rr * sn, np.full(M, y), rr * cs]))
    HP = np.vstack(hem); HF = kit.grid_faces(len(hem), M)
    HF = fix_winding(HP, HF, np.array([0, 0.55, 0]), axis=1)
    HP, _ = kit.push_out(HP, HF, body.P, body.F[torso_tris], body.FN[torso_tris], s['clearance'])
    HW, _ = kit.transfer_weights(HP, HF, body.P, body.F[torso_tris], body.W, 4)

    parts.append(Part('sweaterHem', 'sweater', HP, HF, 'rib', HW))
    # rolled turtleneck
    neck = []
    prof = [(0.990, 0.184, 0.158, 0), (1.026, 0.234, 0.206, 1), (1.062, 0.248, 0.218, 1), (1.096, 0.236, 0.204, 1),
            (1.120, 0.204, 0.176, 0), (1.114, 0.170, 0.142, 0), (1.078, 0.156, 0.128, 0)]
    for y, rx, rz, rib in prof:
        drop = 0.008 * np.clip(cs, 0, 1) ** 1.5 * (y > 1.04)
        rx_ = rx + rib * 0.006 * np.cos(M / 2 * phi); rz_ = rz + rib * 0.006 * np.cos(M / 2 * phi)
        neck.append(np.column_stack([rx_ * sn, y - drop, rz_ * cs + 0.004]))
    NP = np.vstack(neck); NF = kit.grid_faces(len(neck), M)
    NF = fix_winding(NP, NF, np.array([0, 1.05, 0]), axis=1)
    NW, _ = kit.transfer_weights(NP, NF, body.P, body.F[torso_tris], body.W, 3)
    NW[:, [mb.JI[x + y] for x in ('Left', 'Right') for y in ('Arm', 'ForeArm', 'Hand')]] = 0  # collar rides the spine and neck only
    NW = kit.top4(NW)
    # soft knit: the rolled lip gives way to the chin by following part of the head's motion
    share = s['collar_head_share'] * kit.smoothstep(1.05, 1.11, NP[:, 1])
    NW = NW * (1 - share)[:, None]; NW[:, mb.JI['Head']] += share
    NW = kit.top4(NW)
    parts.append(Part('collar', 'sweater', NP, NF, 'rib', NW))
    # sleeves and cuffs
    MS = s['sleeve_segments']
    for side, sx in SIDES:
        sarr, a, d = body.arm_s(side)
        arm_mask = np.isin(body.dom, [side + 'Arm', side + 'ForeArm', side + 'Hand', side + 'Shoulder'])
        arm_tris = body.tris(arm_mask | (nonarm & (sx * body.P[:, 0] > 0.12) & (body.P[:, 1] > 0.75)))
        e1 = np.cross(d, [0, 0, 1.0]); e1 /= np.linalg.norm(e1); e2 = np.cross(d, e1)
        t = np.arange(MS) * 2 * math.pi / MS
        circ = np.cos(t)[:, None] * e1 + np.sin(t)[:, None] * e2
        st = np.linspace(s['sleeve_start'], s['sleeve_end'], 11)
        r0, r1, r2 = s['sleeve_radius']
        rings = []
        for i, si in enumerate(st):
            rr = np.interp(si, [st[0], 0.13, st[-1]], [r0, r1, r2])
            rel = s['cable_relief'] * 0.8 * np.cos(6 * (t + (0.12 if i % 2 else -0.12)))
            rings.append(a + d * si + (rr + rel)[:, None] * circ)
        SP = np.vstack(rings); SF = kit.grid_faces(len(rings), MS)
        SF = fix_winding_axis(SP, SF, a, d)
        SP, moved = kit.push_out(SP, SF, body.P, body.F[body.tris(arm_mask)], body.FN[body.tris(arm_mask)], s['clearance'])
        SW = axial_weights(body, side, SP)
        SW = root_weights(body, side, SP, SW)
        parts.append(Part('sleeve' + side, 'sweater', SP, SF, 'knit', SW, {'push_out_max': moved}))
        c0, c1 = s['cuff']
        cr = r2 + s['cuff_extra']
        cuff = []
        for si, f, rib in ((c0 + 0.01, -0.018, 0), (c0, 0, 1), (c0 + 0.03, 0.004, 1), (c1 - 0.008, 0.002, 1), (c1, -0.012, 0), (c1 - 0.012, -0.026, 0)):
            rr = cr + f + rib * 0.0045 * np.cos(MS / 2 * t)
            cuff.append(a + d * si + rr[:, None] * circ)
        CP = np.vstack(cuff); CF = kit.grid_faces(len(cuff), MS)
        CF = fix_winding_axis(CP, CF, a, d)
        CW = axial_weights(body, side, CP)
        parts.append(Part('cuff' + side, 'sweater', CP, CF, 'rib', CW))
    return parts


def axial_weights(body, side, X, width=0.012):
    """Sleeve weights as a function of distance along the arm: the mean C3 arm-chain weights of arm vertices at
    the same axial coordinate. Radial noise (e.g. the armpit's torso share) is dropped, so each sleeve ring moves
    as one; the root is rigid to the upper arm (ball-socket inside the sweater body)."""
    s_body, a, d = body.arm_s(side)
    chain = [mb.JI[side + j] for j in ('Arm', 'ForeArm', 'Hand')]
    m = np.isin(body.dom, [side + 'Arm', side + 'ForeArm', side + 'Hand'])
    sb = s_body[m]; Wb = body.W[m][:, chain]
    Wb = Wb / np.maximum(Wb.sum(1, keepdims=True), 1e-9)
    sx = (X - a) @ d
    out = np.zeros((len(X), len(mb.JOINTS)))
    grid = np.linspace(-0.2, 0.4, 241)
    prof = np.array([Wb[np.abs(sb - g) < width].mean(0) if (np.abs(sb - g) < width).sum() >= 3 else [np.nan] * 3 for g in grid])
    for k in range(3):
        ok = ~np.isnan(prof[:, k]); prof[:, k] = np.interp(grid, grid[ok], prof[ok, k])
    for k, j in enumerate(chain):
        out[:, j] = np.interp(sx, grid, prof[:, k])
    return kit.top4(out)


def arm_frame(body, side):
    s, a, d = body.arm_s(side)
    return a, d


def root_weights(body, side, X, W):
    """Sleeve root shares the sweater shoulder's motion: below s=0.07 blend toward the (never-turned) shoulder joint."""
    s = PARAMS['sweater']; a, d = arm_frame(body, side)
    t = (X - a) @ d
    share = s['junction_share'] * (1 - kit.smoothstep(s['junction_s'][0], s['junction_s'][1], t))
    W = W * (1 - share)[:, None]; W[:, mb.JI[side + 'Shoulder']] += share
    return kit.top4(W)


def fix_winding(P, F, center, axis=1):
    """Lofts around a vertical axis: make normals point away from the axis."""
    cen = P[F].mean(1); n = kit.face_normals(P, F)
    rad = cen - center; rad[:, axis] = 0
    return F if (rad * n).sum(1).mean() > 0 else F[:, [0, 2, 1]]


def fix_winding_axis(P, F, a, d):
    cen = P[F].mean(1); n = kit.face_normals(P, F)
    v = cen - a; v = v - np.outer(v @ d, d)
    return F if (v * n).sum(1).mean() > 0 else F[:, [0, 2, 1]]


def leg_center(body, side, y):
    m = np.isin(body.dom, [side + 'UpLeg', side + 'Leg', side + 'Foot']) & (np.abs(body.P[:, 1] - y) < 0.03)
    Q = body.P[m]
    return np.array([(Q[:, 0].min() + Q[:, 0].max()) / 2, y, (Q[:, 2].min() + Q[:, 2].max()) / 2])


def build_trousers(body):
    t = PARAMS['trousers']; M = t['segments']
    phi = np.arange(M) * 2 * math.pi / M
    cs, sn = np.cos(phi), np.sin(phi)
    parts = []
    for side, sx in SIDES:
        own = (sx * body.P[:, 0] > -0.004)
        legm = np.isin(body.dom, [side + 'UpLeg', side + 'Leg', 'Hips', 'Spine02']) & own & ~body.head_rigid
        leg_tris = body.tris(legm)
        ys = np.concatenate([np.linspace(t['top'], 0.50, 5), np.linspace(0.47, t['hem'], 9)])
        cx = np.array([leg_center(body, side, min(max(y, 0.2), 0.45))[0] for y in ys])
        cz = np.array([leg_center(body, side, min(max(y, 0.2), 0.45))[2] for y in ys])
        cx = np.where(ys > 0.45, sx * 0.165, cx)
        raw = []
        for y, x0, z0 in zip(ys, cx, cz):
            c = np.array([x0, y, z0])

            def plane(dirs, c=c):  # inner seam plane x = sx*gap/2
                with np.errstate(divide='ignore', invalid='ignore'):
                    tt = (sx * t['inner_gap'] / 2 - c[0]) / dirs[:, 0]
                return np.where(tt > 0, tt, np.nan)
            r = ring_section(body, leg_tris, c, phi)
            fb = plane(np.stack([np.sin(phi), 0 * phi, np.cos(phi)], 1))
            r = np.where(np.isnan(r), np.minimum(fb, np.nanmax(r) if not np.isnan(r).all() else 0.2), r)
            raw.append(fill_nan(r))
        raw = np.array(raw) + t['ease']
        # straight, wide legs below the seat: each azimuth takes the fullest section from crotch to hem
        legpart = ys <= 0.47
        raw[legpart] = np.maximum(raw[legpart], raw[legpart].max(0) * 0.96)
        rings = []
        for i, (y, x0, z0) in enumerate(zip(ys, cx, cz)):
            P = np.column_stack([x0 + raw[i] * sn, np.full(M, y), z0 + raw[i] * cs])
            P[:, 0] = sx * np.maximum(sx * P[:, 0], t['inner_gap'] / 2)
            rings.append(P)
        last = rings[-1]; cen = np.array([cx[-1], t['hem'], cz[-1]])
        rings.append(cen + (last - cen) * np.array([0.9, 0, 0.9]) + np.array([0, 0.012, 0]))
        P = np.vstack(rings); F = kit.grid_faces(len(rings), M)
        F = fix_winding(P, F, np.array([cx.mean(), 0, cz.mean()]), axis=1)
        legonly = body.tris(np.isin(body.dom, [side + 'UpLeg', side + 'Leg', 'Hips', 'Spine02']) & own & ~body.head_rigid)
        P, moved = kit.push_out(P, F, body.P, body.F[legonly], body.FN[legonly], t['clearance'])
        W, _ = kit.transfer_weights(P, F, body.P, body.F[leg_tris], body.W, 4)
        parts.append(Part('trouserLeg' + side, 'trousers', P, F, 'felt-sage', W, {'push_out_max': moved}))
        # stitched outer seam
        parts.append(stitches(P, F, W, 'trouserSeam' + side, 'trousers',
                              lambda y0: np.array([cx.mean() + sx * 0.4, y0, cz.mean() + 0.02]), ys_line=np.linspace(0.47, t['hem'] + 0.03, 10), axis='y'))
    return parts


def stitches(P, F, W, name, component, aim, ys_line, axis='y', length=0.018, width=0.0065, lift=0.0022, ring_pts=None):
    """Small dash quads laid on the host surface, skinned with the host's weights at that spot."""
    N = kit.vertex_normals(P, F)
    Q, QF, QW = [], [], []
    pts = []
    if ring_pts is None:
        for y in ys_line:
            target = aim(y)
            cp, ti, bc, _ = kit.closest_points(target[None], P, F)
            pts.append((cp[0], ti[0], bc[0], np.array([0, 1.0, 0])))
    else:
        pts = ring_pts
    for cp, ti, bc, tangent in pts:
        nrm = (bc[:, None] * N[F[ti]]).sum(0); nrm /= np.linalg.norm(nrm)
        tg = tangent - nrm * np.dot(tangent, nrm); tg /= np.linalg.norm(tg)
        sd = np.cross(nrm, tg)
        o = cp + nrm * lift
        base = len(Q)
        Q += [o - tg * length / 2 - sd * width / 2, o + tg * length / 2 - sd * width / 2, o + tg * length / 2 + sd * width / 2, o - tg * length / 2 + sd * width / 2]
        quad = np.array([(0, 1, 2), (0, 2, 3)]) + base
        if np.dot(np.cross(Q[base + 1] - Q[base], Q[base + 2] - Q[base]), nrm) < 0:
            quad = quad[:, [0, 2, 1]]
        QF += list(quad)
        w = (bc[:, None] * W[F[ti]]).sum(0)
        QW += [w] * 4
    return Part(name, component, np.array(Q), np.array(QF, np.int64), 'stitch', kit.top4(np.array(QW)))


def build_boots(body, trousers):
    b = PARAMS['boots']; M = b['segments']
    phi = np.arange(M) * 2 * math.pi / M
    cs, sn = np.cos(phi), np.sin(phi)
    parts = []
    for side, sx in SIDES:
        own = sx * body.P[:, 0] > 0
        footm = np.isin(body.dom, [side + 'Foot', side + 'ToeBase', side + 'Leg']) & own
        tris = body.tris(footm)
        Q = body.P[np.isin(body.dom, [side + 'Foot', side + 'ToeBase']) & own]
        c0 = np.array([(Q[:, 0].min() + Q[:, 0].max()) / 2, 0, (Q[:, 2].min() + Q[:, 2].max()) / 2])
        anklec = leg_center(body, side, 0.2)
        ys = [0.008, 0.026, 0.05, 0.075, 0.10, 0.125, 0.15, 0.18, b['top']]
        rings = []
        for y in ys:
            w = kit.smoothstep(0.09, 0.17, y)
            c = c0 * (1 - w) + anklec * w; c = np.array([c[0], y, c[2]])
            r = fill_nan(ring_section(body, tris, c, phi)) + b['ease']
            if y < 0.03:  # rounded felt sole edge
                r = r - (0.03 - y) * 0.7
            rings.append(np.column_stack([c[0] + r * sn, np.full(M, y), c[2] + r * cs]))
        bottom = np.column_stack([c0[0] + (rings[0][:, 0] - c0[0]) * 0.92, np.zeros(M), c0[2] + (rings[0][:, 2] - c0[2]) * 0.92])
        top_in = anklec + (rings[-1] - np.array([anklec[0], b['top'], anklec[2]])) * np.array([0.85, 0, 0.85]) + np.array([0, b['top'] - 0.012, 0])
        top_in[:, 1] = b['top'] - 0.012
        allr = [bottom] + rings + [top_in]
        P = np.vstack(allr + [np.array([c0[0], 0, c0[2]])])
        F = np.vstack([kit.grid_faces(len(allr), M), kit.cap(len(P) - 1, 0, M, flip=True)])
        F = fix_winding(P, F, np.array([c0[0], 0, c0[2]]), axis=1)
        # bottom cap must face down
        P, moved = kit.push_out(P, F, body.P, body.F[tris], body.FN[tris], b['clearance'])
        P[:, 1] = np.maximum(P[:, 1], 0)
        # shaft stays inside the trouser hem: clamp radially against the trouser leg's lowest full ring
        leg = next(p for p in trousers if p.name == 'trouserLeg' + side)
        hem_ring = leg.P[-2 * PARAMS['trousers']['segments']:-PARAMS['trousers']['segments']]
        hc = hem_ring.mean(0)
        up = P[:, 1] > PARAMS['trousers']['hem'] - 0.035
        v = P[up] - hc; v[:, 1] = 0; rv = np.linalg.norm(v, axis=1)
        ang = np.arctan2(v[:, 0], v[:, 2])
        hv = hem_ring - hc; ha = np.arctan2(hv[:, 0], hv[:, 2]); hr = np.linalg.norm(hv[:, [0, 2]], axis=1)
        o = np.argsort(ha)
        lim = np.interp(ang, ha[o], hr[o], period=2 * math.pi) - b['under_trousers']
        scale = np.minimum(1, lim / np.maximum(rv, 1e-9))
        P[up, 0] = hc[0] + v[:, 0] * scale; P[up, 2] = hc[2] + v[:, 2] * scale
        W, _ = kit.transfer_weights(P, F, body.P, body.F[tris], body.W, 3)
        parts.append(Part('boot' + side, 'boots', P, F, 'felt-brown', W, {'push_out_max': moved}))
        # sole stitching around the boot
        k = 1 + int(np.argmin(np.abs(np.array(ys) - b['stitch_y'])))
        rp = allr[k]
        pts = []
        for j in range(0, M, 1):
            mid = (rp[j] + rp[(j + 1) % M]) / 2
            cp, ti, bc, _ = kit.closest_points(mid[None], P, F)
            pts.append((cp[0], ti[0], bc[0], rp[(j + 1) % M] - rp[j]))
        parts.append(stitches(P, F, W, 'soleStitch' + side, 'boots', None, None, ring_pts=pts, length=0.016, width=0.006))
    return parts


# --------------------------------------------------------------------------- body visibility

def hidden_body_faces(body, field):
    """Explicit, conservative mask of body faces fully covered by Birdsong's components.
    Faces are hidden from the assembled index list only; the body vertex buffer is untouched."""
    P = body.P; covered = np.zeros(len(P), bool)
    s = PARAMS['sweater']; t = PARAMS['trousers']
    th, ph, rr = field.coords(P)
    cap = body.head_rigid & (th < field.boundary(ph) - math.radians(4))
    covered |= cap
    nose = np.linalg.norm(P - np.array(PARAMS['face']['nose_center']), axis=1) < PARAMS['face']['nose_radius'] - 0.004
    covered |= body.head_rigid & nose
    trunk = np.isin(body.dom, TORSO_JOINTS) & (P[:, 1] < 1.075)
    covered |= trunk
    for side, sx in SIDES:
        sarr, _, _ = body.arm_s(side)
        arm = np.isin(body.dom, [side + 'Arm', side + 'ForeArm', side + 'Hand', side + 'Shoulder']) & (sarr < s['cuff'][0] + 0.018)
        covered |= arm
        covered |= np.isin(body.dom, [side + 'UpLeg', side + 'Leg']) & (P[:, 1] > 0.04)
        covered |= np.isin(body.dom, [side + 'Foot', side + 'ToeBase'])
    return covered[body.F].all(1)


# --------------------------------------------------------------------------- build

def build(body=None):
    body = body or Body()
    face = build_face(body)
    hair, field = build_hair(body)
    for p in hair + face:
        p.W = None
    glasses = build_glasses(body)
    trousers = build_trousers(body)
    garments = build_sweater(body) + trousers + build_boots(body, trousers)
    hidden = hidden_body_faces(body, field)
    return body, face, hair, glasses, garments, hidden


# --------------------------------------------------------------------------- export

MATERIAL_ROUGHNESS = {'brass': (0.35, 0.45)}


def material(name):
    metal, rough = MATERIAL_ROUGHNESS.get(name, (0.0, 1.0))
    return {'name': name, 'pbrMetallicRoughness': {'baseColorFactor': [*map(float, srgb_linear(PALETTE[name])), 1.0],
                                                   'metallicFactor': metal, 'roughnessFactor': rough},
            'extras': {'srgb': list(PALETTE[name]), 'source': 'CH-02-P swatch', 'cf08': VERSION}}


def merge_parts(parts):
    P, F, W, off = [], [], [], 0
    for p in parts:
        P.append(p.P); F.append(p.F + off); off += len(p.P)
        if p.W is not None:
            W.append(p.W)
    return np.vstack(P), np.vstack(F), (np.vstack(W) if W else None)


def by_material(parts):
    out = {}
    for p in parts:
        out.setdefault(p.material, []).append(p)
    return out


def head_origin(body):
    return body.J['Head']


def joints_weights(W):
    top = np.argsort(-W, axis=1, kind='stable')[:, :4]
    tw = np.take_along_axis(W, top, 1); tw = tw / tw.sum(1, keepdims=True)
    return np.where(tw > 0, top, 0), tw


def add_primitive(w, P, F, mat, W=None):
    attrs = {'POSITION': w.add(P, 'VEC3', 5126, 34962, True), 'NORMAL': w.add(kit.vertex_normals(P, F), 'VEC3', 5126, 34962)}
    if W is not None:
        J4, W4 = joints_weights(W)
        attrs['JOINTS_0'] = w.add(J4, 'VEC4', 5123, 34962); attrs['WEIGHTS_0'] = w.add(W4, 'VEC4', 5126, 34962)
    return {'attributes': attrs, 'indices': w.add(F.reshape(-1), 'SCALAR', 5123 if len(P) < 65536 else 5125, 34963),
            'mode': 4, 'material': mat}


COMPONENT_ORDER = ['face-accents', 'hair', 'glasses', 'sweater', 'trousers', 'boots']
HEAD_COMPONENTS = ('face-accents', 'hair', 'glasses')


def mesh_name(component):
    return {'face-accents': 'faceAccents', 'hair': 'hair', 'glasses': 'glasses', 'sweater': 'sweater', 'trousers': 'trousers', 'boots': 'boots'}[component]


def assemble(body, components, hidden):
    """Append-only assembly onto the C3-face GLB: every original byte stays a prefix."""
    g = GLB(body.raw); d = copy.deepcopy(g.doc)
    w = mb.Writer(); w.data, w.views, w.accessors = bytearray(g.data), d['bufferViews'], d['accessors']
    mat_index = {}

    def mat(name):
        if name not in mat_index:
            mat_index[name] = len(d['materials']); d['materials'].append(material(name))
        return mat_index[name]
    # body: same vertex buffer, visible faces only, Birdsong skin material
    prim = d['meshes'][0]['primitives'][0]
    prim['indices'] = w.add(body.F[~hidden].reshape(-1), 'SCALAR', 5125, 34963)
    prim['material'] = mat('skin')
    d['meshes'][0]['extras'] = {'cf08_hidden_faces': int(hidden.sum()), 'cf08_original_indices_accessor': 2}
    head = next(n for n in d['nodes'] if n.get('name') == 'Head')
    O = head_origin(body)
    for comp in COMPONENT_ORDER:
        parts = components[comp]
        prims = []
        for mname, group in by_material(parts).items():
            P, F, W = merge_parts(group)
            if comp in HEAD_COMPONENTS:
                prims.append(add_primitive(w, P - O, F, mat(mname)))
            else:
                prims.append(add_primitive(w, P, F, mat(mname), W))
        mi = len(d['meshes'])
        d['meshes'].append({'name': mesh_name(comp), 'primitives': prims, 'extras': {'component': comp, 'cf08': VERSION}})
        node = {'name': mesh_name(comp), 'mesh': mi, 'extras': {'component': comp, 'attach': 'Head' if comp in HEAD_COMPONENTS else 'skin:C3'}}
        if comp in HEAD_COMPONENTS:
            head.setdefault('children', []).append(len(d['nodes']))
        else:
            node['skin'] = 0
            d['scenes'][0]['nodes'].append(len(d['nodes']))
        d['nodes'].append(node)
    d['asset']['generator'] = VERSION
    d['asset']['extras'] = {'character': 'Mrs. Birdsong', 'case': 'CF-08', 'base': PINS, 'production_approved': False}
    return w.glb(d)


def body_skeleton(body):
    g = GLB(body.raw); d = g.doc
    nodes = copy.deepcopy(d['nodes'][:25])
    for n in nodes:
        if 'children' in n:
            n['children'] = [c for c in n['children'] if c < 25]
    a = d['skins'][0]['inverseBindMatrices']
    ibm = np.array(_mat4_rows(g, a))
    return nodes, ibm


def _mat4_rows(g, index):
    import struct
    a = g.doc['accessors'][index]; v = g.doc['bufferViews'][a['bufferView']]
    start = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    return [struct.unpack_from('<16f', g.data, start + 64 * i) for i in range(a['count'])]


def face_meshes_world(body):
    """The seven CF-06B facial meshes at rest, in body space (they are Head children with no rotation)."""
    g = GLB(body.raw); d = g.doc; O = head_origin(body); out = []
    for node in d['nodes']:
        if 'mesh' not in node or node['mesh'] == 0:
            continue
        pr = d['meshes'][node['mesh']]['primitives'][0]
        P = np.array(g.rows(pr['attributes']['POSITION'], 'VEC3', [5126])) + O
        F = np.array(g.rows(pr['indices'], 'SCALAR', [5121, 5123, 5125]), np.int64).reshape(-1, 3)
        out.append(Part(node['name'], 'cf06b-face', P, F, d['materials'][pr['material']]['name']))
    return out


def evaluation_mesh(body, components, hidden):
    """Every visible triangle as one skinned primitive, rigid head pieces weighted fully to Head.
    Returns (glb bytes, part map) for the unchanged Workshop replay."""
    keep = np.where(~hidden)[0]
    used = np.unique(body.F[keep]); remap = -np.ones(len(body.P), np.int64); remap[used] = np.arange(len(used))
    pieces = [Part('body', 'C3-body', body.P[used], remap[body.F[keep]], 'skin', body.W[used])]
    for p in face_meshes_world(body):
        pieces.append(Part(p.name, p.component, p.P, p.F, p.material, head_weights(len(p.P))))
    for comp in COMPONENT_ORDER:
        for p in components[comp]:
            pieces.append(Part(p.name, comp, p.P, p.F, p.material, p.W if p.W is not None else head_weights(len(p.P))))
    P, F, W = merge_parts(pieces)
    ranges, vo, fo = [], 0, 0
    for p in pieces:
        ranges.append({'part': p.name, 'component': p.component, 'vertices': [vo, vo + len(p.P)], 'faces': [fo, fo + len(p.F)]})
        vo += len(p.P); fo += len(p.F)
    nodes, ibm = body_skeleton(body)
    raw = mb.skinned_glb(nodes, [m for m in ibm], [(P, F, W, 0)], [{'name': 'birdsong-eval', 'extras': {'evaluation_only': True}}], 'master_body')
    return raw, ranges, (P, F, W)


def component_glb(body, comp, parts):
    """A standalone, reusable component. Head pieces in Head space; garments skinned to the C3 skeleton."""
    w = mb.Writer(); mats, prims = [], []
    O = head_origin(body)
    for mname, group in by_material(parts).items():
        mats.append(material(mname))
        P, F, W = merge_parts(group)
        prims.append(add_primitive(w, P - O if comp in HEAD_COMPONENTS else P, F, len(mats) - 1, None if comp in HEAD_COMPONENTS else W))
    extras = {'component': comp, 'cf08': VERSION, 'fitted_to': PINS, 'production_approved': False}
    if comp in HEAD_COMPONENTS:
        extras.update({'attach': 'Head', 'space': 'Head local (C3 Head joint rest origin, identity rotation)', 'head_origin_rest': [float(x) for x in O]})
        doc = {'asset': {'version': '2.0', 'generator': VERSION}, 'scene': 0, 'scenes': [{'nodes': [0]}],
               'nodes': [{'name': mesh_name(comp), 'mesh': 0, 'extras': extras}], 'materials': mats,
               'meshes': [{'name': mesh_name(comp), 'primitives': prims}]}
        return w.glb(doc)
    nodes, ibm = body_skeleton(body)
    nodes[0] = {'name': mesh_name(comp), 'mesh': 0, 'skin': 0, 'extras': extras}
    joints = list(range(1, 25))
    doc = {'asset': {'version': '2.0', 'generator': VERSION}, 'scene': 0, 'scenes': [{'nodes': [0, 1]}], 'nodes': nodes,
           'materials': mats, 'meshes': [{'name': mesh_name(comp), 'primitives': prims}],
           'skins': [{'joints': joints, 'skeleton': 1, 'inverseBindMatrices': w.add(np.asarray(ibm), 'MAT4', 5126)}]}
    return w.glb(doc)


def write(out):
    out.mkdir(parents=True, exist_ok=True); (out / 'components').mkdir(exist_ok=True)
    body, face, hair, glasses, garments, hidden = build()
    components = {'face-accents': face, 'hair': hair, 'glasses': glasses,
                  'sweater': [p for p in garments if p.component == 'sweater'],
                  'trousers': [p for p in garments if p.component == 'trousers'],
                  'boots': [p for p in garments if p.component == 'boots']}
    assembled = assemble(body, components, hidden)
    (out / 'birdsong.glb').write_bytes(assembled)
    eval_raw, ranges, _ = evaluation_mesh(body, components, hidden)
    (out / 'birdsong-eval.glb').write_bytes(eval_raw)
    files = {}
    for comp in COMPONENT_ORDER:
        raw = component_glb(body, comp, components[comp])
        (out / 'components' / f'{comp}.glb').write_bytes(raw)
        files[comp] = raw
    manifest = make_manifest(body, components, hidden, assembled, eval_raw, files, ranges)
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n')
    return manifest


DEPENDS = {'face-accents': ['C3-face (CF-06B facial surface)', 'Head joint'],
           'hair': ['C3 skull and ears (Head-rigid triangles)', 'Head joint'],
           'glasses': ['CF-06B eye positions (controls.json)', 'C3 face surface', 'hair cap (temple tips end inside it)', 'Head joint'],
           'sweater': ['C3 torso and arm surfaces and weights', '24-joint C3 skeleton'],
           'trousers': ['C3 hip and leg surfaces and weights', '24-joint C3 skeleton'],
           'boots': ['C3 feet and lower legs', 'trouser hem (shaft clamped inside it)', '24-joint C3 skeleton']}
ROLES = {'face-accents': 'Birdsong blush cheeks and coral nose cap over the preserved CF-06B face',
         'hair': 'honey-and-silver yarn hair: coiled cap, two spiral rosette buns, ear tendrils (head-fixed)',
         'glasses': 'round brass glasses: rims, arched bridge, temples tucked into the hair (head-relative, separate)',
         'sweater': 'oversized lavender cable knit: body, sleeves, pale rib hem, cuffs and rolled turtleneck',
         'trousers': 'sage felt trousers with stitched outer seams',
         'boots': 'brown felt boots with stitched soles'}


def make_manifest(body, components, hidden, assembled, eval_raw, files, ranges):
    comp = {}
    for c in COMPONENT_ORDER:
        parts = components[c]
        comp[c] = {'role': ROLES[c], 'depends_on': DEPENDS[c], 'file': f'components/{c}.glb', 'sha256': sha(files[c]), 'bytes': len(files[c]),
                   'triangles': int(sum(len(p.F) for p in parts)), 'vertices': int(sum(len(p.P) for p in parts)),
                   'attachment': 'Head (rigid, Head-local)' if c in HEAD_COMPONENTS else 'skinned to the 24-joint C3 skeleton, weights transferred from the C3 body',
                   'parts': {p.name: {'triangles': int(len(p.F)), 'material': p.material, **{k: v for k, v in p.extras.items() if not isinstance(v, (list, dict))}} for p in parts}}
    tri_visible = int((~hidden).sum()) + 420 + sum(v['triangles'] for v in comp.values())
    return {
        'id': 'CF-08', 'version': VERSION, 'status': 'isolated dressed review candidate; not production approved; no client integration',
        'base': {'C3-face': {'path': 'library/facial-construction/C3-face.glb', 'sha256': PINS['C3-face'], 'bytes': len(body.raw)},
                 'C3-body': {'path': 'library/hybrid-surface-refinement/C3-body.glb', 'sha256': PINS['C3-body']},
                 'facial_clips': 8, 'facial_meshes': 7},
        'references': REFERENCES,
        'assembled': {'file': 'birdsong.glb', 'sha256': sha(assembled), 'bytes': len(assembled), 'triangles': tri_visible,
                      'prefix': 'the complete C3-face binary buffer is the byte prefix of this file\'s buffer',
                      'draw_calls': 1 + 7 + sum(len(by_material(components[c])) for c in COMPONENT_ORDER)},
        'evaluation': {'file': 'birdsong-eval.glb', 'sha256': sha(eval_raw), 'bytes': len(eval_raw), 'triangles': tri_visible,
                       'purpose': 'single skinned primitive of every visible triangle for the unchanged Workshop replay', 'part_ranges': ranges},
        'body_adaptations': {'geometry': 'none', 'weights': 'none', 'skeleton': 'none',
                             'visibility': {'hidden_faces': int(hidden.sum()), 'visible_faces': int((~hidden).sum()),
                                            'rule': 'faces whose three vertices are covered: hair cap interior, nose cap, trunk under the sweater and collar, arms inside the sleeves, legs and feet inside trousers and boots',
                                            'hidden_face_ids_sha256': sha(np.where(hidden)[0].astype('<u4').tobytes())}},
        'components': comp,
        'fit_parameters': PARAMS, 'palette_srgb': {k: list(v) for k, v in PALETTE.items()},
        'reproduce': 'python library/birdsong_reconstruction.py --out library/birdsong',
        'upgrade_contract': {
            'pins': 'C3 body and CF-06B face by SHA-256; refuse other bytes',
            'refit': 'a new master body is a new pinned input; re-run this command against it, then rerun the full review (birdsong_review.py) before acceptance',
            'separation': 'body bytes untouched; component geometry, weights, attachment space and fit parameters live in the component files and this manifest',
            'not_transferable_automatically': ['changed topology or vertex order (hidden-face mask is by face index)', 'changed proportions (garments refit by measurement, but visual review is required)',
                                               'new corrective morphs (garments carry no morphs)', 'head joint relocation (head components are stored in Head space)'],
            'rollback': 'this manifest and the committed GLBs are the last reviewed build'},
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', type=Path, default=ROOT / 'library/birdsong')
    a = ap.parse_args()
    m = write(a.out)
    print(json.dumps({'assembled': m['assembled'], 'evaluation': {k: v for k, v in m['evaluation'].items() if k != 'part_ranges'},
                      'components': {k: {x: v[x] for x in ('triangles', 'bytes', 'sha256')} for k, v in m['components'].items()}}, indent=1))


if __name__ == '__main__':
    main()
