"""Deterministic software rendering of posed meshes (numpy + Pillow, no GPU).

Orthographic views on the Workshop's axes: +Y up, +Z forward, +X the
character's own left. 'front' looks from +Z, 'back' from -Z, 'left' looks
from +X so the character faces image-left (the CF-01-P profile convention),
'right' from -X. Shading is a two-light Lambert with a soft rim term so the
rounded felt silhouette reads; it is a review proxy, not the client shader.

Each mesh is (positions Nx3, faces Mx3, rgb) or (positions, faces, per-face Mx3
colours), optionally followed by vertex normals Nx3 (otherwise area-weighted face normals). Output is an RGB uint8 array; compose with Pillow.
"""
import numpy as np

VIEWS = {  # (right axis, up axis, toward-camera axis)
    'front': ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    'back': ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
    'left': ((0, 0, -1), (0, 1, 0), (1, 0, 0)),
    'right': ((0, 0, 1), (0, 1, 0), (-1, 0, 0)),
    'three-quarter': ((0.7071, 0, -0.7071), (0, 1, 0), (0.7071, 0, 0.7071)),
}
BACKGROUND = (214, 214, 214)


def basis(view):
    r, u, f = (np.array(v, float) for v in VIEWS[view])
    return r, u, f


def render(meshes, view='front', size=(512, 768), bounds=None, background=BACKGROUND, outline=True):
    """Rasterize meshes into an image. bounds = (cx, cy, half_height) in view space units."""
    W, H = size
    r, u, f = basis(view)
    allp = np.concatenate([np.asarray(m[0], float) for m in meshes])
    sx, sy = allp @ r, allp @ u
    if bounds is None:
        cx, cy = (sx.min() + sx.max()) / 2, (sy.min() + sy.max()) / 2
        half = max(sy.max() - sy.min(), (sx.max() - sx.min()) * H / W) / 2 * 1.08
    else:
        cx, cy, half = bounds
    scale = (H / 2) / half
    img = np.empty((H, W, 3), float)
    img[:] = background
    depth = np.full((H, W), -np.inf)
    ident = np.full((H, W), -1, np.int64)
    light1 = np.array([-0.35, 0.55, 0.75]); light1 /= np.linalg.norm(light1)
    light2 = np.array([0.6, 0.2, 0.4]); light2 /= np.linalg.norm(light2)
    lv1, lv2 = light1, light2  # view-relative key and fill, so every view is lit alike
    base_id = 0
    for m in meshes:
        P = np.asarray(m[0], float); Fc = np.asarray(m[1], np.int64)
        col = np.asarray(m[2], float)
        if col.ndim == 1:
            col = np.broadcast_to(col, (len(Fc), 3))
        V = np.stack([(P @ r - cx) * scale + W / 2, H / 2 - (P @ u - cy) * scale, P @ f], 1)
        if len(m) > 3 and m[3] is not None:  # supplied vertex normals (e.g. the GLB's own NORMAL attribute)
            vn = np.asarray(m[3], float) / np.maximum(np.linalg.norm(m[3], axis=1, keepdims=True), 1e-12)
        else:
            vn = np.zeros_like(P)
            n = np.cross(P[Fc[:, 1]] - P[Fc[:, 0]], P[Fc[:, 2]] - P[Fc[:, 0]])
            for k in range(3):
                np.add.at(vn, Fc[:, k], n)
            vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
        VN = np.stack([vn @ r, vn @ u, vn @ f], 1)
        for fi in range(len(Fc)):
            a, b, c = Fc[fi]
            x0, y0, z0 = V[a]; x1, y1, z1 = V[b]; x2, y2, z2 = V[c]
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(area) < 1e-12:
                continue
            xmin = max(int(np.floor(min(x0, x1, x2))), 0); xmax = min(int(np.ceil(max(x0, x1, x2))), W - 1)
            ymin = max(int(np.floor(min(y0, y1, y2))), 0); ymax = min(int(np.ceil(max(y0, y1, y2))), H - 1)
            if xmin > xmax or ymin > ymax:
                continue
            xs, ys = np.meshgrid(np.arange(xmin, xmax + 1) + 0.5, np.arange(ymin, ymax + 1) + 0.5)
            w0 = ((x1 - xs) * (y2 - ys) - (x2 - xs) * (y1 - ys)) / area
            w1 = ((x2 - xs) * (y0 - ys) - (x0 - xs) * (y2 - ys)) / area
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
            if not inside.any():
                continue
            z = w0 * z0 + w1 * z1 + w2 * z2
            sub = depth[ymin:ymax + 1, xmin:xmax + 1]
            win = inside & (z > sub)
            if not win.any():
                continue
            nn = w0[..., None] * VN[a] + w1[..., None] * VN[b] + w2[..., None] * VN[c]
            nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-12)
            facing = nn[..., 2]
            if facing.mean() < 0:  # back face of a closed shell seen through a gap: keep it darker
                nn = -nn
            d1 = np.clip(nn @ lv1, 0, 1); d2 = np.clip(nn @ lv2, 0, 1)
            rim = (1 - np.clip(np.abs(nn[..., 2]), 0, 1)) ** 3
            shade = 0.38 + 0.55 * d1 + 0.18 * d2 - 0.12 * rim
            c = np.clip(col[fi] * shade[..., None], 0, 255)
            img[ymin:ymax + 1, xmin:xmax + 1][win] = c[win]
            sub[win] = z[win]
            ident[ymin:ymax + 1, xmin:xmax + 1][win] = base_id
        base_id += 1
    if outline:
        occ = ident >= 0
        edge = np.zeros_like(occ)
        edge[1:-1, 1:-1] = occ[1:-1, 1:-1] & ~(occ[:-2, 1:-1] & occ[2:, 1:-1] & occ[1:-1, :-2] & occ[1:-1, 2:])
        img[edge] *= 0.55
    return np.clip(img, 0, 255).astype(np.uint8), (cx, cy, half)
