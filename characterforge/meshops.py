"""Bounded, offline GLB operations. Candidates require full client validation."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


class GLB:
    def __init__(self, raw):
        require(len(raw) >= 20 and struct.unpack_from('<4sII', raw) == (b'glTF', 2, len(raw)), 'invalid GLB header')
        offset = 12
        chunks = []
        while offset < len(raw):
            require(offset + 8 <= len(raw), 'truncated chunk')
            length, kind = struct.unpack_from('<I4s', raw, offset)
            offset += 8
            require(length % 4 == 0 and offset + length <= len(raw), 'invalid chunk length')
            chunks.append((kind, raw[offset:offset + length]))
            offset += length
        require([kind for kind, _ in chunks] == [b'JSON', b'BIN\x00'], 'only ordinary JSON/BIN GLBs supported')
        self.doc = json.loads(chunks[0][1])
        require(not self.doc.get('extensionsRequired'), 'required extension unsupported')
        buffers = self.doc['buffers']
        require(len(buffers) == 1 and 'uri' not in buffers[0], 'external buffers unsupported')
        n = buffers[0]['byteLength']
        require(0 <= n <= len(chunks[1][1]) <= n + 3, 'invalid buffer length')
        self.data = bytearray(chunks[1][1][:n])

    def rows(self, index, kind, components):
        a = self.doc['accessors'][index]
        require(a['type'] == kind and a['componentType'] in components and not a.get('normalized') and 'sparse' not in a, 'unsupported accessor encoding')
        v = self.doc['bufferViews'][a['bufferView']]
        require(v.get('buffer', 0) == 0 and not v.get('extensions'), 'unsupported buffer view')
        f = '<' + {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[kind] * {5121: 'B', 5123: 'H', 5125: 'I', 5126: 'f'}[a['componentType']]
        size = struct.calcsize(f)
        stride = v.get('byteStride', size)
        start = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        end = start + max(0, a['count'] - 1) * stride + (size if a['count'] else 0)
        require(stride >= size and 0 <= v.get('byteOffset', 0) <= start <= end <= v.get('byteOffset', 0) + v['byteLength'] <= len(self.data), 'accessor out of bounds')
        return [struct.unpack_from(f, self.data, start + i * stride) for i in range(a['count'])]

    def append(self, rows, kind, component, target):
        fmt = '<' + {'SCALAR': 1, 'VEC4': 4}[kind] * {5125: 'I', 5123: 'H', 5126: 'f'}[component]
        while len(self.data) % 4:
            self.data.append(0)
        offset = len(self.data)
        for row in rows:
            self.data.extend(struct.pack(fmt, *row))
        views = self.doc['bufferViews']
        accessors = self.doc['accessors']
        views.append({'buffer': 0, 'byteOffset': offset, 'byteLength': len(self.data) - offset, 'target': target})
        accessors.append({'bufferView': len(views) - 1, 'componentType': component, 'count': len(rows), 'type': kind})
        return len(accessors) - 1

    def primitive(self, plan):
        mesh = plan['mesh']
        prim = plan['primitive']
        require(type(mesh) is int and mesh >= 0 and type(prim) is int and prim >= 0, 'explicit nonnegative mesh and primitive required')
        p = self.doc['meshes'][mesh]['primitives'][prim]
        require(p.get('mode', 4) == 4 and 'indices' in p and not p.get('extensions'), 'only indexed triangle primitives supported')
        pos = self.rows(p['attributes']['POSITION'], 'VEC3', [5126])
        indices = [r[0] for r in self.rows(p['indices'], 'SCALAR', [5121, 5123, 5125])]
        require(len(indices) % 3 == 0 and all(i < len(pos) for i in indices) and all(math.isfinite(x) for row in pos for x in row), 'invalid triangle geometry')
        return p, pos, [tuple(indices[i:i + 3]) for i in range(0, len(indices), 3)]

    def encode(self):
        self.doc['buffers'][0]['byteLength'] = len(self.data)
        j = json.dumps(self.doc, allow_nan=False, separators=(',', ':')).encode()
        j += b' ' * (-len(j) % 4)
        b = bytes(self.data) + b'\x00' * (-len(self.data) % 4)
        payload = struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\x00') + b
        return struct.pack('<4sII', b'glTF', 2, 12 + len(payload)) + payload


def degenerate(pos, f):
    a, b, c = (pos[i] for i in f)
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    return all(u[i] * v[(i + 1) % 3] == u[(i + 1) % 3] * v[i] for i in range(3))


def clean(glb, plan):
    p, pos, faces = glb.primitive(plan)
    bad = [i for i, f in enumerate(faces) if degenerate(pos, f)]
    require(type(plan['max_faces']) is int and 0 < len(bad) <= plan['max_faces'] and len(bad) < len(faces), 'no eligible faces or removal exceeds budget')
    excluded = set(bad)
    p['indices'] = glb.append([(i,) for n, f in enumerate(faces) if n not in excluded for i in f], 'SCALAR', 5125, 34963)
    return {'removed_face_ids': bad, 'vertices_unchanged': True, 'faces_before': len(faces), 'faces_after': len(faces) - len(bad)}


def normalize(row):
    total = sum(row.values())
    require(total > 0 and math.isfinite(total) and all(math.isfinite(v) and v >= 0 for v in row.values()), 'invalid weights')
    return {k: v / total for k, v in row.items() if v > 0}


def reweight(glb, plan):
    p, pos, faces = glb.primitive(plan)
    attrs = p['attributes']
    require('JOINTS_1' not in attrs and 'WEIGHTS_1' not in attrs, 'only four influences supported')
    skins = {n.get('skin') for n in glb.doc['nodes'] if n.get('mesh') == plan['mesh']}
    require(len(skins) == 1 and None not in skins, 'mesh must have one unambiguous skin')
    palette = len(glb.doc['skins'][skins.pop()]['joints'])
    require(0 < palette <= 65536, 'invalid joint palette')
    js = glb.rows(attrs['JOINTS_0'], 'VEC4', [5121, 5123])
    ws = glb.rows(attrs['WEIGHTS_0'], 'VEC4', [5126])
    require(len(js) == len(ws) == len(pos), 'skin accessor count mismatch')
    weights = []
    for j, w in zip(js, ws):
        require(all(0 <= x < palette for x in j) and all(math.isfinite(x) and x >= 0 for x in w) and abs(sum(w) - 1) <= 1e-4, 'invalid source skin row')
        row = {}
        for bone, value in zip(j, w):
            row[bone] = row.get(bone, 0) + value
        weights.append(normalize(row))
    region = set(plan['vertices'])
    require(region and all(type(i) is int and 0 <= i < len(pos) for i in region), 'invalid editable region')
    seeds = {}
    for key, values in plan['seeds'].items():
        i = int(key)
        require(i in region and 1 <= len(values) <= 4, 'invalid seed vertex or influence count')
        row = {int(k): float(v) for k, v in values.items()}
        require(all(0 <= k < palette for k in row), 'seed outside palette')
        seeds[i] = normalize(row)
    neighbors = [set() for _ in pos]
    for a, b, c in faces:
        for i, j in ((a, b), (b, c), (c, a)):
            if i != j:
                neighbors[i].add(j)
                neighbors[j].add(i)
    free = region - seeds.keys()
    unseen = set(free)
    while unseen:
        stack = [unseen.pop()]
        anchored = False
        while stack:
            i = stack.pop()
            anchored |= bool(neighbors[i] - free)
            next_ids = neighbors[i] & unseen
            unseen -= next_ids
            stack.extend(next_ids)
        require(anchored, 'unseeded isolated editable component')
    for i, row in seeds.items():
        weights[i] = row
    residual = 0.0
    for iteration in range(2000):
        new = {}
        residual = 0.0
        for i in sorted(free):
            row = {}
            for j in sorted(neighbors[i]):
                for k, v in weights[j].items():
                    row[k] = row.get(k, 0) + v / len(neighbors[i])
            row = normalize(row)
            residual = max(residual, sum(abs(row.get(k, 0) - weights[i].get(k, 0)) for k in row.keys() | weights[i].keys()))
            new[i] = row
        for i, row in new.items():
            weights[i] = row
        if residual < 1e-6:
            break
    require(residual < 1e-6, 'weight diffusion did not converge')
    newj, neww = list(js), list(ws)
    dropped = 0.0
    for i in sorted(region):
        top = sorted(weights[i].items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        dropped = max(dropped, max(0.0, 1 - sum(v for _, v in top)))
        row = normalize(dict(top))
        newj[i] = tuple([k for k, _ in top] + [0] * (4 - len(top)))
        neww[i] = tuple([row[k] for k, _ in top] + [0.0] * (4 - len(top)))
    require(dropped <= 0.05, 'top-four truncation exceeds 5%')
    attrs['JOINTS_0'] = glb.append(newj, 'VEC4', 5123, 34962)
    attrs['WEIGHTS_0'] = glb.append(neww, 'VEC4', 5126, 34962)
    return {'edited_vertices': sorted(region), 'fixed_seeds': sorted(seeds), 'iterations': iteration + 1, 'residual': residual, 'max_discarded_weight': dropped, 'outside_region_rows_unchanged': True}


def stage(source, expected, output, plan, operation):
    raw = source.read_bytes()
    require(sha(raw) == expected, 'source SHA-256 mismatch')
    require(source.resolve() != output.resolve() and not output.exists(), 'candidate must be a new output file')
    glb = GLB(raw)
    detail = {'clean-degenerate': clean, 'reweight-region': reweight}[operation](glb, plan)
    candidate = glb.encode()
    GLB(candidate)
    with output.open('xb') as f:
        f.write(candidate)
    return {'operation': operation, 'source_sha256': expected, 'candidate_sha256': sha(candidate), 'plan_sha256': sha(json.dumps(plan, sort_keys=True).encode()), 'detail': detail, 'status': 'candidate-unvalidated', 'required_next': 'full client motion, runtime and visual validation; separate owner approval'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('operation', choices=['clean-degenerate', 'reweight-region'])
    p.add_argument('--source', type=Path, required=True)
    p.add_argument('--sha256', required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--plan', type=Path, required=True)
    a = p.parse_args()
    try:
        print(json.dumps(stage(a.source, a.sha256, a.output, json.loads(a.plan.read_text()), a.operation), sort_keys=True))
        return 0
    except (ValueError, KeyError, IndexError, TypeError, OSError, struct.error) as e:
        print(json.dumps({'status': 'refused', 'reason': str(e)}))
        return 4


if __name__ == '__main__':
    raise SystemExit(main())
