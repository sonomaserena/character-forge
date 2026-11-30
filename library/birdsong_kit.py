"""CF-08 geometry kit: fitting, weight transfer and yarn/tube construction (numpy only).

Character-independent helpers used by birdsong_reconstruction.py. Everything here is deterministic and
reads only the arrays it is given, so a refit against a future master body is a re-run, not a port.
"""
import math

import numpy as np


# --------------------------------------------------------------------------- queries

def raycast(O, D, tri, chunk=256, far=True):
    """Möller–Trumbore. O, D: (n,3) origins and unit directions; tri: (m,3,3).
    Returns the farthest (far=True) or nearest positive hit distance per ray, NaN when nothing is hit."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    e1, e2 = b - a, c - a
    out = np.full(len(O), np.nan)
    for i in range(0, len(O), chunk):
        o, d = O[i:i + chunk, None], D[i:i + chunk, None]
        p = np.cross(d, e2[None])
        det = np.einsum('nmk,mk->nm', p, e1)
        ok = np.abs(det) > 1e-12
        inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = o - a[None]
        u = np.einsum('nmk,nmk->nm', s, p) * inv
        q = np.cross(s, e1[None])
        v = np.einsum('nk,nmk->nm', D[i:i + chunk], q) * inv
        t = np.einsum('nmk,mk->nm', q, e2) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-9)
        if far:
            tt = np.where(hit, t, -np.inf).max(1)
            out[i:i + chunk] = np.where(np.isfinite(tt), tt, np.nan)
        else:
            tt = np.where(hit, t, np.inf).min(1)
            out[i:i + chunk] = np.where(np.isfinite(tt), tt, np.nan)
    return out


def closest_points(X, P, F, k=40, chunk=256):
    """Exact closest point on the triangle set (P,F) for each row of X (Ericson's region test).
    Candidates are the k triangles with nearest centroids, which is exact for the smooth, densely
    tessellated surfaces used here and is checked by the caller's clearance pass.
    Returns (point, triangle index, barycentric (n,3), distance)."""
    A, B, C = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    cen = (A + B + C) / 3
    k = min(k, len(F))
    cp = np.zeros_like(X); ti = np.zeros(len(X), np.int64); bc = np.zeros((len(X), 3)); dist = np.zeros(len(X))
    for i in range(0, len(X), chunk):
        x = X[i:i + chunk]
        d2 = ((x[:, None] - cen[None]) ** 2).sum(2)
        cand = np.argpartition(d2, k - 1, axis=1)[:, :k]
        a, b, c = A[cand], B[cand], C[cand]
        p = x[:, None]
        ab, ac, ap = b - a, c - a, p - a
        d1 = (ab * ap).sum(2); d2_ = (ac * ap).sum(2)
        bp = p - b; d3 = (ab * bp).sum(2); d4 = (ac * bp).sum(2)
        cpp = p - c; d5 = (ab * cpp).sum(2); d6 = (ac * cpp).sum(2)
        va = d3 * d6 - d5 * d4; vb = d5 * d2_ - d1 * d6; vc = d1 * d4 - d3 * d2_
        den = va + vb + vc
        den = np.where(np.abs(den) > 1e-30, den, 1e-30)
        v = vb / den; w = vc / den; u = 1 - v - w
        bary = np.stack([u, v, w], -1)

        def put(mask, val):
            bary[mask] = val[mask] if np.ndim(val) == 3 else val

        with np.errstate(divide='ignore', invalid='ignore'):
            t = (d4 - d3) / ((d4 - d3) + (d5 - d6))
            put((va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0), np.stack([0 * t, 1 - t, t], -1))
            t = d2_ / (d2_ - d6)
            put((vb <= 0) & (d2_ >= 0) & (d6 <= 0), np.stack([1 - t, 0 * t, t], -1))
            put((d6 >= 0) & (d5 <= d6), np.array([0., 0., 1.]))
            t = d1 / (d1 - d3)
            put((vc <= 0) & (d1 >= 0) & (d3 <= 0), np.stack([1 - t, t, 0 * t], -1))
            put((d3 >= 0) & (d4 <= d3), np.array([0., 1., 0.]))
            put((d1 <= 0) & (d2_ <= 0), np.array([1., 0., 0.]))
        q = bary[..., :1] * a + bary[..., 1:2] * b + bary[..., 2:] * c
        dd = ((q - p) ** 2).sum(2)
        j = dd.argmin(1); r = np.arange(len(x))
        cp[i:i + chunk] = q[r, j]; ti[i:i + chunk] = cand[r, j]; bc[i:i + chunk] = bary[r, j]; dist[i:i + chunk] = np.sqrt(dd[r, j])
    return cp, ti, bc, dist


def face_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-15)


def vertex_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, F[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-15)


def neighbours(n, F):
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    E = np.unique(np.sort(E, 1), axis=0)
    return E


def smooth_field(V, F, iterations=3, lam=0.5, fixed=None):
    """Uniform graph-Laplacian smoothing of a per-vertex field (weights or displacements)."""
    E = neighbours(len(V), F)
    V = V.astype(float).copy()
    deg = np.zeros(len(V)); np.add.at(deg, E[:, 0], 1); np.add.at(deg, E[:, 1], 1)
    for _ in range(iterations):
        acc = np.zeros_like(V)
        np.add.at(acc, E[:, 0], V[E[:, 1]]); np.add.at(acc, E[:, 1], V[E[:, 0]])
        avg = acc / np.maximum(deg, 1)[:, None] if V.ndim == 2 else acc / np.maximum(deg, 1)
        new = V + lam * (avg - V)
        if fixed is not None:
            new[fixed] = V[fixed]
        V = new
    return V


def push_out(X, F, P, BF, BN, clearance, iterations=10, k=40):
    """Move garment vertices outward (along the body face normal at the closest point) until each sits at
    least `clearance` outside the body triangles BF. Displacements are smoothed over the garment so the
    correction never makes a lump. Returns new positions and the maximum displacement applied."""
    X = X.copy(); total = np.zeros_like(X)
    for _ in range(iterations):
        cp, ti, _, _ = closest_points(X, P, BF, k)
        s = ((X - cp) * BN[ti]).sum(1)
        need = np.maximum(clearance - s, 0)
        if need.max() < 1e-5:
            break
        disp = smooth_field(BN[ti] * need[:, None] * 1.15, F, 2, 0.5)
        X += disp; total += disp
    return X, float(np.linalg.norm(total, axis=1).max())


def transfer_weights(X, F, P, BF, BW, smooth_iterations=3, k=40):
    """Body weights at the closest point on the allowed body triangles (barycentric), then graph smoothing
    on the garment, then top-4 truncation and renormalization (the client's four-influence profile)."""
    _, ti, bc, d = closest_points(X, P, BF, k)
    W = np.einsum('nk,nkj->nj', bc, BW[BF[ti]])
    if smooth_iterations:
        W = smooth_field(W, F, smooth_iterations, 0.5)
    return top4(W), d


def top4(W):
    W = np.maximum(W, 0)
    idx = np.argsort(-W, axis=1, kind='stable')[:, 4:]
    W = W.copy(); np.put_along_axis(W, idx, 0, 1)
    W[W < 1e-4] = 0
    return W / W.sum(1, keepdims=True)


# --------------------------------------------------------------------------- construction

def grid_faces(rows, cols, closed=True):
    """Quad strips between consecutive rings of `cols` vertices (ring r occupies r*cols ...)."""
    F = []
    cc = cols if closed else cols - 1
    for r in range(rows - 1):
        for j in range(cc):
            j1 = (j + 1) % cols
            a, b, c, d = r * cols + j, r * cols + j1, (r + 1) * cols + j1, (r + 1) * cols + j
            F += [(a, b, c), (a, c, d)]
    return np.array(F, np.int64)


def cap(center_index, start, n, flip=False):
    F = np.array([(start + j, start + (j + 1) % n, center_index) for j in range(n)], np.int64)
    return F[:, [0, 2, 1]] if flip else F


def frames(path):
    """Parallel-transport (rotation-minimizing) frames along a polyline."""
    T = np.gradient(path, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True)
    ref = np.array([0, 1.0, 0]) if abs(T[0, 1]) < 0.9 else np.array([1.0, 0, 0])
    N = np.cross(T[0], ref); N /= np.linalg.norm(N)
    Ns = [N]
    for i in range(1, len(path)):
        v = np.cross(T[i - 1], T[i]); s = np.linalg.norm(v)
        if s > 1e-9:
            v /= s; ang = math.atan2(s, float(np.dot(T[i - 1], T[i])))
            N = N * math.cos(ang) + np.cross(v, N) * math.sin(ang) + v * np.dot(v, N) * (1 - math.cos(ang))
        N = N - T[i] * np.dot(N, T[i]); N /= np.linalg.norm(N)
        Ns.append(N)
    N = np.array(Ns)
    return T, N, np.cross(T, N)


def tube(path, radius, sides, caps=True, phase=0.0):
    """Sweep a circle (radius scalar or per-sample) along a polyline. Returns P, F (outward winding)."""
    path = np.asarray(path, float)
    T, N, B = frames(path)
    r = np.broadcast_to(np.asarray(radius, float), (len(path),))
    ang = np.arange(sides) * 2 * math.pi / sides + phase
    ring = np.cos(ang)[None, :, None] * N[:, None] + np.sin(ang)[None, :, None] * B[:, None]
    P = (path[:, None] + r[:, None, None] * ring).reshape(-1, 3)
    F = grid_faces(len(path), sides)
    if caps:
        s, e = len(P), len(P) + 1
        P = np.vstack([P, path[0], path[-1]])
        F = np.vstack([F, cap(s, 0, sides, flip=True), cap(e, (len(path) - 1) * sides, sides)])
    return orient_outward(P, F)


def torus(center, normal, R, r, n, sides, axis_hint=(0, 1, 0)):
    normal = np.asarray(normal, float); normal /= np.linalg.norm(normal)
    e1 = np.cross(normal, axis_hint); e1 = e1 / np.linalg.norm(e1) if np.linalg.norm(e1) > 1e-6 else np.array([1.0, 0, 0])
    e2 = np.cross(normal, e1)
    t = np.arange(n) * 2 * math.pi / n
    path = center + R * (np.cos(t)[:, None] * e1 + np.sin(t)[:, None] * e2)
    path = np.vstack([path, path[:1]])
    P, F = tube(path, r, sides, caps=False)
    # weld the duplicated seam ring
    P = P[:-sides]; F = np.where(F >= n * sides, F - n * sides, F)
    return orient_outward(P, F)


def ellipsoid(center, axes, radii, rings, segs):
    """Lat-long ellipsoid with explicit orthonormal axes (3x3 rows: pole axis first)."""
    a0, a1, a2 = (np.asarray(x, float) for x in axes)
    P = [center - a0 * radii[0]]
    for i in range(1, rings):
        ph = -math.pi / 2 + math.pi * i / rings
        t = np.arange(segs) * 2 * math.pi / segs
        ring = center + a0 * radii[0] * math.sin(ph) + math.cos(ph) * (radii[1] * np.cos(t)[:, None] * a1 + radii[2] * np.sin(t)[:, None] * a2)
        P.extend(ring)
    P.append(center + a0 * radii[0])
    P = np.array(P)
    F = list(cap(0, 1, segs, flip=True))
    F += list(grid_faces(rings - 1, segs) + 1)
    F += list(cap(len(P) - 1, 1 + (rings - 2) * segs, segs))
    return orient_outward(P, np.array(F, np.int64))


def orient_outward(P, F):
    """For a closed (or nearly closed) shell, choose the winding with positive volume about its centroid."""
    c = P.mean(0)
    vol = np.einsum('ij,ij->i', P[F[:, 0]] - c, np.cross(P[F[:, 1]] - c, P[F[:, 2]] - c)).sum()
    return P, (F if vol >= 0 else F[:, [0, 2, 1]])


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def periodic_interp(x, xs, ys, period=2 * math.pi):
    """Periodic cubic (Catmull-Rom) interpolation of control values ys at sorted angles xs."""
    xs = np.asarray(xs, float); ys = np.asarray(ys, float); x = np.mod(np.asarray(x, float) - xs[0], period) + xs[0]
    n = len(xs)
    i = np.clip(np.searchsorted(xs, x, side='right') - 1, 0, n - 1)
    x0 = xs[i]; x1 = np.where(i + 1 < n, xs[(i + 1) % n], xs[0] + period)
    t = (x - x0) / (x1 - x0)
    p0, p1, p2, p3 = ys[(i - 1) % n], ys[i], ys[(i + 1) % n], ys[(i + 2) % n]
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
