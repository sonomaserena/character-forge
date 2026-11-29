"""Normalize library components into plain GLBs and assemble modular parts.

normalize: any glTF/GLB the inspector can read (external .bin, data URIs,
EXT_meshopt_compression, normalized integer accessors) becomes a single-buffer
JSON+BIN GLB with float POSITION/NORMAL/TEXCOORD_0/WEIGHTS_0, uint16 JOINTS_0
and uint32 indices. Textures, images and extra attribute sets are dropped and
listed. Animations are re-encoded as float LINEAR/STEP samplers.

assemble: places primitives from several parts into ONE skinned mesh with ONE
skin, which is what characterforge.advanced transfer-weights and the replay
tools expect. Every part must bind the same joints with the same inverse-bind
matrices (by joint name); anything else is refused, not guessed.

Outputs are normalized candidates: never source files, never client assets.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gltf_inspect as gi  # noqa: E402

KEEP = ('POSITION', 'NORMAL', 'TEXCOORD_0', 'JOINTS_0', 'WEIGHTS_0')


class Builder:
    def __init__(self):
        self.data = bytearray()
        self.views, self.accessors = [], []

    def add(self, rows, kind, component, target=None, minmax=False):
        fmt = {5126: 'f', 5123: 'H', 5125: 'I'}[component]
        width = gi.WIDTH[kind]
        while len(self.data) % 4:
            self.data.append(0)
        start = len(self.data)
        flat = [x for r in rows for x in r]
        self.data.extend(struct.pack(f'<{len(flat)}{fmt}', *flat))
        view = {'buffer': 0, 'byteOffset': start, 'byteLength': len(self.data) - start}
        if target:
            view['target'] = target
        self.views.append(view)
        acc = {'bufferView': len(self.views) - 1, 'componentType': component, 'count': len(rows), 'type': kind}
        if minmax and rows:
            acc['min'] = [min(r[k] for r in rows) for k in range(width)]
            acc['max'] = [max(r[k] for r in rows) for k in range(width)]
        self.accessors.append(acc)
        return len(self.accessors) - 1

    def glb(self, doc):
        doc['buffers'] = [{'byteLength': len(self.data)}]
        doc['bufferViews'], doc['accessors'] = self.views, self.accessors
        j = json.dumps(doc, separators=(',', ':'), allow_nan=False).encode()
        j += b' ' * (-len(j) % 4)
        b = bytes(self.data) + b'\0' * (-len(self.data) % 4)
        body = struct.pack('<I4s', len(j), b'JSON') + j + struct.pack('<I4s', len(b), b'BIN\x00') + b
        return struct.pack('<4sII', b'glTF', 2, 12 + len(body)) + body


def _weights(js, ws):
    """Merge duplicate joints, drop zeros, keep top four, renormalize."""
    outj, outw = [], []
    for j, w in zip(js, ws):
        row = {}
        for a, b in zip(j, w):
            if b > 0:
                row[int(a)] = row.get(int(a), 0.0) + float(b)
        top = sorted(row.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
        total = sum(v for _, v in top) or 1.0
        outj.append(tuple([k for k, _ in top] + [0] * (4 - len(top))))
        outw.append(tuple([v / total for _, v in top] + [0.0] * (4 - len(top))))
    return outj, outw


def _part(path, meshes=None):
    doc, bufs, _ = gi.load(path)
    if len(doc.get('skins', [])) != 1:
        gi.fail(f'{path.name}: exactly one skin required')
    skin = doc['skins'][0]
    nodes = doc['nodes']
    names = [nodes[j].get('name') for j in skin['joints']]
    if len(set(names)) != len(names) or None in names:
        gi.fail(f'{path.name}: joint names must be unique')
    ibm = gi.accessor(doc, bufs, skin['inverseBindMatrices'])
    prims = []
    for mi, mesh in enumerate(doc.get('meshes', [])):
        if meshes is not None and mesh.get('name') not in meshes:
            continue
        for p in mesh['primitives']:
            if p.get('mode', 4) != 4:
                gi.fail(f'{path.name}: only triangle primitives')
            a = p['attributes']
            row = {'name': mesh.get('name'), 'dropped': sorted(k for k in a if k not in KEEP)}
            for k in KEEP:
                if k in a:
                    row[k] = [tuple(float(x) for x in r) for r in gi.accessor(doc, bufs, a[k])]
            if 'JOINTS_0' not in row:
                gi.fail(f'{path.name}:{mesh.get("name")}: unskinned primitive')
            row['JOINTS_0'] = [tuple(names[int(j)] for j in r) for r in row['JOINTS_0']]
            idx = [r[0] for r in gi.accessor(doc, bufs, p['indices'])] if 'indices' in p else list(range(len(row['POSITION'])))
            row['indices'] = idx
            prims.append(row)
    if meshes is not None and not prims:
        gi.fail(f'{path.name}: none of meshes {meshes} found')
    return doc, bufs, names, dict(zip(names, ibm)), prims


def assemble(parts, include_animations=False):
    """parts: list of (path, mesh-name list or None). First part defines the skeleton."""
    base_doc, base_bufs, names, ibm, _ = _part(parts[0][0], parts[0][1])
    builder = Builder()
    report = {'skeleton_from': parts[0][0].name, 'joints': len(names), 'primitives': [], 'max_ibm_difference': 0.0}
    order = {n: i for i, n in enumerate(names)}
    primitives = []
    for path, meshes in parts:
        _, _, pn, pibm, prims = _part(path, meshes)
        if set(pn) - set(names):
            gi.fail(f'{path.name}: joints not in reference skeleton: {sorted(set(pn) - set(names))[:5]}')
        for n in pn:
            d = max(abs(x - y) for x, y in zip(pibm[n], ibm[n]))
            report['max_ibm_difference'] = max(report['max_ibm_difference'], d)
            if d > 1e-4:
                gi.fail(f'{path.name}: inverse bind of {n} differs by {d:.2e}; parts do not share a bind pose')
        for row in prims:
            js, ws = _weights([tuple(order[n] for n in r) for r in row['JOINTS_0']], row['WEIGHTS_0'])
            attrs = {'POSITION': builder.add(row['POSITION'], 'VEC3', 5126, 34962, minmax=True),
                     'JOINTS_0': builder.add(js, 'VEC4', 5123, 34962), 'WEIGHTS_0': builder.add(ws, 'VEC4', 5126, 34962)}
            if 'NORMAL' in row:
                attrs['NORMAL'] = builder.add(row['NORMAL'], 'VEC3', 5126, 34962)
            if 'TEXCOORD_0' in row:
                attrs['TEXCOORD_0'] = builder.add(row['TEXCOORD_0'], 'VEC2', 5126, 34962)
            ind = builder.add([(i,) for i in row['indices']], 'SCALAR', 5125, 34963)
            primitives.append({'attributes': attrs, 'indices': ind, 'mode': 4, 'material': len(primitives)})
            report['primitives'].append({'index': len(primitives) - 1, 'source': path.name, 'mesh': row['name'],
                                         'vertices': len(row['POSITION']), 'triangles': len(row['indices']) // 3, 'dropped_attributes': row['dropped']})
    # skeleton nodes copied from the base part, stripped of meshes and skins
    src = base_doc['nodes']
    joint_nodes = [i for i, n in enumerate(src) if n.get('name') in order]
    keep = set(joint_nodes)
    parent = {c: i for i, n in enumerate(src) for c in n.get('children', [])}
    for j in list(keep):  # keep ancestors so the joint hierarchy keeps its transforms
        k = j
        while k in parent:
            k = parent[k]
            keep.add(k)
    remap = {old: new for new, old in enumerate(sorted(keep))}
    nodes = []
    for old in sorted(keep):
        n = {k: v for k, v in src[old].items() if k in ('name', 'translation', 'rotation', 'scale', 'matrix')}
        kids = [remap[c] for c in src[old].get('children', []) if c in remap]
        if kids:
            n['children'] = kids
        nodes.append(n)
    roots = [remap[i] for i in sorted(keep) if i not in parent or parent[i] not in keep]
    mesh_node = len(nodes)
    if primitives:
        nodes.append({'name': 'Assembly', 'mesh': 0, 'skin': 0})
    base_skin_joints = [remap[next(i for i in joint_nodes if src[i].get('name') == n)] for n in names]
    skin = {'joints': base_skin_joints, 'inverseBindMatrices': builder.add([tuple(ibm[n]) for n in names], 'MAT4', 5126)}
    doc = {'asset': {'version': '2.0', 'generator': 'CharacterForge library/assemble.py'},
           'scene': 0, 'scenes': [{'nodes': roots + ([mesh_node] if primitives else [])}], 'nodes': nodes, 'skins': [skin]}
    if primitives:  # a skeleton-only part (e.g. an animation clip file) carries no mesh
        doc['meshes'] = [{'name': 'Assembly', 'primitives': primitives}]
        doc['materials'] = [{'name': p['mesh'] or f'part{p["index"]}'} for p in report['primitives']]
    if include_animations and base_doc.get('animations'):
        anims = []
        for a in base_doc['animations']:
            samplers, channels = [], []
            for ch in a['channels']:
                node = ch['target'].get('node')
                if node not in remap:
                    continue
                s = a['samplers'][ch['sampler']]
                if s.get('interpolation', 'LINEAR') == 'CUBICSPLINE':
                    gi.fail('cubic spline animation not supported')
                inp = [tuple(float(x) for x in r) for r in gi.accessor(base_doc, base_bufs, s['input'])]
                out = [tuple(float(x) for x in r) for r in gi.accessor(base_doc, base_bufs, s['output'])]
                kind = {1: 'SCALAR', 3: 'VEC3', 4: 'VEC4'}[len(out[0])]
                samplers.append({'input': builder.add(inp, 'SCALAR', 5126, minmax=True), 'output': builder.add(out, kind, 5126), 'interpolation': s.get('interpolation', 'LINEAR')})
                channels.append({'sampler': len(samplers) - 1, 'target': {'node': remap[node], 'path': ch['target']['path']}})
            anims.append({'name': a.get('name'), 'samplers': samplers, 'channels': channels})
        doc['animations'] = anims
    data = builder.glb(doc)
    report['sha256'] = hashlib.sha256(data).hexdigest()
    report['bytes'] = len(data)
    report['status'] = 'normalized-candidate'
    return data, report


def normalize(path, meshes=None, include_animations=True):
    return assemble([(Path(path), meshes)], include_animations)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('parts', nargs='+', help='FILE or FILE::Mesh1,Mesh2 (first part defines the skeleton)')
    p.add_argument('--animations', action='store_true', help='carry the first part\'s animations')
    a = p.parse_args()
    try:
        if a.output.exists():
            gi.fail('output exists; candidates are never overwritten')
        parts = []
        for spec in a.parts:
            path, _, meshes = spec.partition('::')
            parts.append((Path(path), meshes.split(',') if meshes else None))
        data, report = assemble(parts, a.animations)
        with a.output.open('xb') as f:
            f.write(data)
        print(json.dumps(report, indent=1))
        return 0
    except (ValueError, KeyError, IndexError, OSError, struct.error) as e:
        print(json.dumps({'status': 'refused', 'reason': str(e)}))
        return 4


if __name__ == '__main__':
    raise SystemExit(main())
