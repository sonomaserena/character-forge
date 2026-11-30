"""Depth clearance between facial relief and a projected triangulated skin."""
import numpy as np


def blend_grid(targets, steps):
    """Sample a base-to-target ramp or the base/smile/open simplex."""
    if targets == 1:
        return ((i / steps,) for i in range(steps + 1))
    assert targets == 2
    return ((i / steps, j / steps) for i in range(steps + 1) for j in range(steps + 1 - i))


def cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def interpolate(tri, xy):
    a, b, c = np.moveaxis(tri, -2, 0)
    edge1, edge2 = b - a, c - a
    det = cross(edge1, edge2)
    with np.errstate(divide='ignore', invalid='ignore'):
        u = cross(xy - a[..., :2], edge2) / det
        v = cross(edge1, xy - a[..., :2]) / det
        z = a[..., 2] + u * edge1[..., 2] + v * edge2[..., 2]
    inside = (u >= -1e-8) & (v >= -1e-8) & (u + v <= 1 + 1e-8)
    return z, inside


class Clearance:
    def __init__(self, skin):
        # Vertical triangles have no projected area.
        area = cross(skin[:, 1] - skin[:, 0], skin[:, 2] - skin[:, 0])
        self.skin = skin[np.abs(area) > 1e-12]
        self.low = self.skin[:, :, :2].min(axis=1)
        self.high = self.skin[:, :, :2].max(axis=1)

    def ranges(self, face):
        """Exact per-triangle extrema over projected skin overlaps for one pose.

        The difference between two triangle planes is affine. Extrema on their
        intersection occur at a contained vertex or an edge crossing.
        """
        lo = face[:, :, :2].min(axis=1)
        hi = face[:, :, :2].max(axis=1)
        overlap = ((hi[:, None] >= self.low) & (lo[:, None] <= self.high)).all(axis=-1)
        face_id, skin_id = np.nonzero(overlap)
        a, b = face[face_id], self.skin[skin_id]
        za, on_a = interpolate(a[:, None], b[..., :2])
        zb, on_b = interpolate(b[:, None], a[..., :2])

        # All 3x3 edge pairs for each candidate overlap.
        p, q = a[:, :, None, :], b[:, None, :, :]
        u = np.roll(p, -1, axis=1) - p
        v = np.roll(q, -1, axis=2) - q
        det = cross(u, v)
        with np.errstate(divide='ignore', invalid='ignore'):
            ta, tb = cross(q - p, v) / det, cross(q - p, u) / det
            dz = p[..., 2] + ta * u[..., 2] - q[..., 2] - tb * v[..., 2]
        on_both = (ta >= 0) & (ta <= 1) & (tb >= 0) & (tb <= 1)
        samples = np.concatenate((za - b[..., 2], a[..., 2] - zb, dz.reshape(-1, 9)), axis=1)
        valid = np.concatenate((on_a, on_b, on_both.reshape(-1, 9)), axis=1)
        near = np.full(len(face), np.inf)
        far = np.full(len(face), -np.inf)
        np.minimum.at(near, face_id, np.where(valid, samples, np.inf).min(axis=1))
        np.maximum.at(far, face_id, np.where(valid, samples, -np.inf).max(axis=1))
        return near, far
