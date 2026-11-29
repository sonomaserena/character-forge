"""Deep, read-only glTF 2.0 / GLB inspection for the Character Asset Library.

Standard library only. Reads a .glb or a .gltf whose buffers and images are
data URIs or plain relative files in the same directory (no traversal, no
schemes). Measures what a construction decision needs: skeleton hierarchy and
rest pose, inverse-bind consistency, canonical role mapping, skin-weight
statistics, rest-pose bounds, welded topology (reusing characterforge.advanced
helpers), materials, morph targets and animation channels.

The report is evidence about one exact file. It is not a conformance validator
and it does not prove deformation quality in motion.
"""
import base64
from collections import Counter
import json
import math
from pathlib import Path, PurePosixPath
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(Path(__file__).resolve().parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
from characterforge.advanced import adjacency, components, edge_uses  # noqa: E402  (reuse existing topology helpers)

COMPONENT = {5120: ('b', 127.0), 5121: ('B', 255.0), 5122: ('h', 32767.0), 5123: ('H', 65535.0), 5125: ('I', None), 5126: ('f', None)}
WIDTH = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}
MAX_FILE = 256 * 1024 * 1024

# Workshop humanoid runtime skeleton (Astral Bloom, resident replacements at 4ef6a30;
# see benchmarks/birdsong-replacement.json). Roles are CharacterForge's canonical names.
WORKSHOP_ROLES = {
    'hips': 'Hips', 'spine': 'Spine02', 'chest': 'Spine', 'neck': 'neck', 'head': 'Head',
    'shoulder.l': 'LeftShoulder', 'upperarm.l': 'LeftArm', 'forearm.l': 'LeftForeArm', 'hand.l': 'LeftHand',
    'shoulder.r': 'RightShoulder', 'upperarm.r': 'RightArm', 'forearm.r': 'RightForeArm', 'hand.r': 'RightHand',
    'thigh.l': 'LeftUpLeg', 'shin.l': 'LeftLeg', 'foot.l': 'LeftFoot', 'toe.l': 'LeftToeBase',
    'thigh.r': 'RightUpLeg', 'shin.r': 'RightLeg', 'foot.r': 'RightFoot', 'toe.r': 'RightToeBase',
}
CORE_ROLES = ['hips', 'spine', 'chest', 'neck', 'head'] + [f'{r}.{s}' for s in 'lr' for r in ('shoulder', 'upperarm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'toe')]
HELPER = re.compile(r'(ik|pole|control|ctrl|target|slot|_end$|end$|front$|twist|root$|^root|armature|weapon|prop|attach|socket)')


def fail(reason):
    raise ValueError(reason)


# ---------------------------------------------------------------- loading
def _safe_sibling(base, uri):
    if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', uri) or uri.startswith(('/', '\\')):
        fail(f'non-local URI refused: {uri}')
    from urllib.parse import unquote
    rel = PurePosixPath(unquote(uri))
    if '..' in rel.parts or rel.is_absolute():
        fail(f'path traversal refused: {uri}')
    path = (base / Path(*rel.parts)).resolve()
    if base.resolve() not in path.parents and path != base.resolve():
        fail(f'URI escapes asset directory: {uri}')
    return path


def _data_uri(uri):
    head, _, payload = uri.partition(',')
    return base64.b64decode(payload) if head.endswith(';base64') else payload.encode()


def load(path):
    """Return (doc, buffers, dependency_files). dependency_files maps uri -> bytes length."""
    path = Path(path)
    if path.stat().st_size > MAX_FILE:
        fail('file exceeds inspection budget')
    raw = path.read_bytes()
    bin_chunk = None
    if raw[:4] == b'glTF':
        magic, version, length = struct.unpack_from('<4sII', raw)
        if version != 2 or length != len(raw):
            fail('invalid GLB header')
        offset, chunks = 12, []
        while offset < len(raw):
            if offset + 8 > len(raw):
                fail('truncated GLB chunk')
            size, kind = struct.unpack_from('<I4s', raw, offset)
            offset += 8
            if offset + size > len(raw):
                fail('GLB chunk overruns file')
            chunks.append((kind, raw[offset:offset + size]))
            offset += size
        if not chunks or chunks[0][0] != b'JSON':
            fail('GLB lacks leading JSON chunk')
        doc = json.loads(chunks[0][1])
        bin_chunk = next((c for k, c in chunks[1:] if k == b'BIN\x00'), None)
    else:
        doc = json.loads(raw.decode('utf-8'))
    if str(doc.get('asset', {}).get('version', '2.0')).split('.')[0] != '2':
        fail('only glTF 2.x supported')
    deps, buffers = {}, []
    for i, b in enumerate(doc.get('buffers', [])):
        uri = b.get('uri')
        if uri is None:
            if 'EXT_meshopt_compression' in b.get('extensions', {}) and b['extensions']['EXT_meshopt_compression'].get('fallback'):
                buffers.append(None)  # placeholder; real data lives in compressed views
                continue
            if bin_chunk is None or i != 0:
                fail('buffer without URI requires GLB BIN chunk')
            data = bin_chunk
        elif uri.startswith('data:'):
            data = _data_uri(uri)
        else:
            dep = _safe_sibling(path.parent, uri)
            data = dep.read_bytes()
            deps[uri] = len(data)
        if len(data) < b.get('byteLength', 0):
            fail(f'buffer {i} shorter than declared byteLength')
        buffers.append(data)
    decode_meshopt(doc, buffers)
    for img in doc.get('images', []):
        uri = img.get('uri')
        if uri and not uri.startswith('data:'):
            dep = _safe_sibling(path.parent, uri)
            deps[uri] = dep.stat().st_size if dep.exists() else None
    return doc, buffers, deps


def decode_meshopt(doc, buffers):
    """Replace EXT_meshopt_compression views with decoded in-memory buffers."""
    views = doc.get('bufferViews', [])
    if not any('EXT_meshopt_compression' in v.get('extensions', {}) for v in views):
        return
    from meshopt import decode_view
    for v in views:
        ext = v.get('extensions', {}).get('EXT_meshopt_compression')
        if ext:
            data = decode_view(ext, buffers)
            buffers.append(data)
            v['buffer'], v['byteOffset'], v['byteLength'] = len(buffers) - 1, 0, len(data)
            v['byteStride'] = ext['byteStride'] if v.get('byteStride') else v.get('byteStride')
            if v['byteStride'] is None:
                del v['byteStride']
            v['extensions'] = {k: x for k, x in v['extensions'].items() if k != 'EXT_meshopt_compression'}
            doc.setdefault('_decoded', []).append('EXT_meshopt_compression')


def accessor(doc, buffers, index):
    a = doc['accessors'][index]
    fmt, scale = COMPONENT[a['componentType']]
    width = WIDTH[a['type']]
    count = a['count']
    if 'bufferView' in a:
        v = doc['bufferViews'][a['bufferView']]
        buf = buffers[v.get('buffer', 0)]
        item = struct.calcsize('<' + fmt) * width
        stride = v.get('byteStride') or item
        start = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        if count and start + (count - 1) * stride + item > v.get('byteOffset', 0) + v['byteLength']:
            fail(f'accessor {index} out of bounds')
        if stride == item:
            flat = struct.unpack_from(f'<{count * width}{fmt}', buf, start)
            rows = [flat[i:i + width] for i in range(0, len(flat), width)]
        else:
            rows = [struct.unpack_from(f'<{width}{fmt}', buf, start + i * stride) for i in range(count)]
    else:
        rows = [(0,) * width for _ in range(count)]
    if a.get('sparse'):
        s = a['sparse']
        iv = doc['bufferViews'][s['indices']['bufferView']]
        ifmt = COMPONENT[s['indices']['componentType']][0]
        idx = struct.unpack_from(f'<{s["count"]}{ifmt}', buffers[iv.get('buffer', 0)], iv.get('byteOffset', 0) + s['indices'].get('byteOffset', 0))
        vv = doc['bufferViews'][s['values']['bufferView']]
        vals = struct.unpack_from(f'<{s["count"] * width}{fmt}', buffers[vv.get('buffer', 0)], vv.get('byteOffset', 0) + s['values'].get('byteOffset', 0))
        rows = list(rows)
        for n, i in enumerate(idx):
            rows[i] = vals[n * width:(n + 1) * width]
    if a.get('normalized') and scale:
        rows = [tuple(max(x / scale, -1.0) for x in r) for r in rows]
    return rows


# ---------------------------------------------------------------- math
def mat_mul(a, b):  # column-major 4x4 as 16-tuples
    return tuple(sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4))


def mat_point(m, p):
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14])


IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)


def local_matrix(node):
    if 'matrix' in node:
        return tuple(float(x) for x in node['matrix'])
    tx, ty, tz = node.get('translation', (0, 0, 0))
    x, y, z, w = node.get('rotation', (0, 0, 0, 1))
    sx, sy, sz = node.get('scale', (1, 1, 1))
    r = (1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w),
         2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w),
         2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y))
    return (r[0] * sx, r[1] * sx, r[2] * sx, 0.0, r[3] * sy, r[4] * sy, r[5] * sy, 0.0, r[6] * sz, r[7] * sz, r[8] * sz, 0.0, tx, ty, tz, 1.0)


def world_matrices(doc):
    nodes = doc.get('nodes', [])
    parent = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            parent[c] = i
    cache = {}

    def world(i):
        if i not in cache:
            m = local_matrix(nodes[i])
            cache[i] = mat_mul(world(parent[i]), m) if i in parent else m
        return cache[i]
    return [world(i) for i in range(len(nodes))], parent


def r6(x):
    return round(x, 6)


# ---------------------------------------------------------------- roles
def side_of(name):
    n = name.lower()
    if re.search(r'(^|[^a-z])(l|left)([^a-z]|$)', n.replace('left', ' left ')) or n.startswith('left') or re.search(r'[._ -]l$', n) or n.endswith('_l') or 'left' in n:
        return 'l'
    if re.search(r'(^|[^a-z])(r|right)([^a-z]|$)', n.replace('right', ' right ')) or n.startswith('right') or re.search(r'[._ -]r$', n) or n.endswith('_r') or 'right' in n:
        return 'r'
    return None


def strip_side(name):
    n = name.lower()
    n = re.sub(r'(left|right)', '', n)
    n = re.sub(r'([._ -])(l|r)$', '', n)
    n = re.sub(r'^(l|r)[._ -]', '', n)
    return re.sub(r'[^a-z0-9]', '', n)


def map_roles(names, parent_of, depth_of):
    """Map joint names to canonical roles by name pattern. Returns role->name and notes."""
    roles, notes = {}, []
    candidates = [n for n in names if not HELPER.search(n.lower().replace('.', '_'))]
    spine = sorted([n for n in candidates if 'spine' in n.lower() or 'chest' in n.lower()], key=lambda n: depth_of[n])
    for n in candidates:
        base, side = strip_side(n), side_of(n)
        sided = None
        if base in ('hips', 'pelvis', 'hip') and side is None:
            roles.setdefault('hips', n)
        elif base.startswith('neck') and side is None:
            roles.setdefault('neck', n)
        elif base == 'head' and side is None:
            roles.setdefault('head', n)
        elif side and re.fullmatch(r'(shoulder|clavicle)\d*', base):
            sided = 'shoulder'
        elif side and re.fullmatch(r'(upperarm|arm|uparm)\d*', base):
            sided = 'upperarm'
        elif side and re.fullmatch(r'(forearm|lowerarm|elbow)\d*', base):
            sided = 'forearm'
        elif side and base in ('hand', 'wrist'):
            sided = 'hand'
        elif side and re.fullmatch(r'(upleg|upperleg|thigh)\d*', base):
            sided = 'thigh'
        elif side and re.fullmatch(r'(leg|lowerleg|shin|calf|knee)\d*', base):
            sided = 'shin'
        elif side and base in ('foot', 'ankle'):
            sided = 'foot'
        elif side and re.fullmatch(r'(toe|toes|toebase|ball)\d*', base):
            sided = 'toe'
        if sided:
            key = f'{sided}.{side}'
            if sided == 'hand' and key in roles and 'wrist' in roles[key].lower() and base == 'hand':
                notes.append(f'{key}: preferred {n} over wrist {roles[key]}')
                roles[key] = n
            elif key in roles and sided == 'hand' and base == 'wrist':
                pass
            else:
                roles.setdefault(key, n)
    if spine:
        roles.setdefault('spine', spine[0])
        top = spine[-1]
        if top != roles['spine']:
            roles.setdefault('chest', top)
        else:
            notes.append('single spine joint mapped to both spine and chest')
            roles.setdefault('chest', top)
    missing = [r for r in CORE_ROLES if r not in roles]
    return roles, missing, notes


# ---------------------------------------------------------------- analysis
def primitive_geometry(doc, buffers, prim):
    pos = accessor(doc, buffers, prim['attributes']['POSITION'])
    mode = prim.get('mode', 4)
    if 'indices' in prim:
        idx = [r[0] for r in accessor(doc, buffers, prim['indices'])]
    else:
        idx = list(range(len(pos)))
    if mode == 4:
        faces = [tuple(idx[i:i + 3]) for i in range(0, len(idx) - len(idx) % 3, 3)]
    elif mode == 5:
        faces = [tuple(idx[i:i + 3]) if i % 2 == 0 else (idx[i + 1], idx[i], idx[i + 2]) for i in range(len(idx) - 2)]
    elif mode == 6:
        faces = [(idx[0], idx[i], idx[i + 1]) for i in range(1, len(idx) - 1)]
    else:
        faces = []
    return pos, faces


def topology_summary(pos, faces):
    """Welded (by exact-ish position) and raw topology using CharacterForge helpers."""
    key, remap = {}, []
    for p in pos:
        k = (round(p[0], 5), round(p[1], 5), round(p[2], 5))
        remap.append(key.setdefault(k, len(key)))
    wfaces = [(remap[a], remap[b], remap[c]) for a, b, c in faces if len({remap[a], remap[b], remap[c]}) == 3]
    edges = edge_uses(wfaces)
    comps = list(components(adjacency(len(key), wfaces)))
    used = {v for f in wfaces for v in f}
    comps = [c for c in comps if c[0] in used or len(c) > 1]
    return {
        'vertices': len(pos), 'triangles': len(faces), 'welded_vertices': len(key),
        'uv_or_normal_split_vertices': len(pos) - len(key),
        'degenerate_or_collapsed_triangles': len(faces) - len(wfaces),
        'welded_components': len(comps),
        'component_sizes_top': sorted((len(c) for c in comps), reverse=True)[:8],
        'boundary_edges': sum(1 for u in edges.values() if len(u) == 1),
        'nonmanifold_edges': sum(1 for u in edges.values() if len(u) > 2),
        'closed': all(len(u) == 2 for u in edges.values()) if edges else False,
    }


def inspect_file(path, topology=True):
    doc, buffers, deps = load(path)
    nodes = doc.get('nodes', [])
    world, parent = world_matrices(doc)
    report = {
        'generator': doc.get('asset', {}).get('generator'),
        'extensions_used': doc.get('extensionsUsed', []),
        'extensions_required': doc.get('extensionsRequired', []),
        'dependencies': deps,
        'decoded_extensions': sorted(set(doc.get('_decoded', []))),
        'counts': {k: len(doc.get(k, [])) for k in ('nodes', 'meshes', 'skins', 'materials', 'textures', 'images', 'animations')},
    }
    # skins / skeletons
    skins = []
    joint_world = {}
    for si, skin in enumerate(doc.get('skins', [])):
        joints = skin.get('joints', [])
        names = [nodes[j].get('name', f'node{j}') for j in joints]
        jset = set(joints)
        ibm = accessor(doc, buffers, skin['inverseBindMatrices']) if 'inverseBindMatrices' in skin else [IDENTITY] * len(joints)
        bind = [mat_mul(world[j], tuple(m)) for j, m in zip(joints, ibm)]
        spread = max((max(abs(x - y) for x, y in zip(b, bind[0])) for b in bind), default=0.0)
        heads = {nodes[j].get('name', f'node{j}'): tuple(r6(x) for x in world[j][12:15]) for j in joints}
        depth = {}
        for j in joints:
            d, k = 0, j
            while k in parent:
                k, d = parent[k], d + 1
            depth[nodes[j].get('name', f'node{j}')] = d
        hierarchy = {nodes[j].get('name', f'node{j}'): (nodes[parent[j]].get('name') if j in parent and parent[j] in jset else None) for j in joints}
        roles, missing, notes = map_roles(names, hierarchy, depth)
        rest_rot = [n for n, j in zip(names, joints) if any(abs(a - b) > 1e-4 for a, b in zip(nodes[j].get('rotation', (0, 0, 0, 1)), (0, 0, 0, 1)))]
        skins.append({
            'skin': si, 'joint_count': len(joints), 'joints': names, 'parents': hierarchy,
            'rest_heads': heads, 'skeleton_root': nodes[skin['skeleton']].get('name') if 'skeleton' in skin else None,
            'bind_matches_rest': spread < 1e-3, 'bind_rest_spread': r6(spread),
            'joints_with_rest_rotation': len(rest_rot),
            'roles': roles, 'missing_core_roles': missing, 'role_notes': notes,
            'workshop_role_coverage': f'{sum(1 for r in WORKSHOP_ROLES if r in roles)}/{len(WORKSHOP_ROLES)}',
        })
        joint_world[si] = (joints, bind)
    report['skins'] = skins
    # mesh instances
    meshes, all_pts, skinned_pts = [], [], []
    users = {}
    for ni, n in enumerate(nodes):
        if 'mesh' in n:
            users.setdefault(n['mesh'], []).append(ni)
    for mi, mesh in enumerate(doc.get('meshes', [])):
        inst = users.get(mi, [None])[0]
        skin_index = nodes[inst].get('skin') if inst is not None else None
        for pi, prim in enumerate(mesh.get('primitives', [])):
            attrs = prim.get('attributes', {})
            entry = {'mesh': mi, 'primitive': pi, 'name': mesh.get('name'), 'node': nodes[inst].get('name') if inst is not None else None,
                     'attributes': sorted(attrs), 'material': prim.get('material'), 'skin': skin_index,
                     'morph_targets': len(prim.get('targets', [])), 'morph_names': mesh.get('extras', {}).get('targetNames', [])}
            if 'POSITION' not in attrs:
                meshes.append(entry)
                continue
            pos, faces = primitive_geometry(doc, buffers, prim)
            rest = pos
            if skin_index is not None and 'JOINTS_0' in attrs and 'WEIGHTS_0' in attrs:
                joints, bind = joint_world[skin_index]
                js = accessor(doc, buffers, attrs['JOINTS_0'])
                ws = accessor(doc, buffers, attrs['WEIGHTS_0'])
                if 'JOINTS_1' in attrs and 'WEIGHTS_1' in attrs:
                    js = [a + b for a, b in zip(js, accessor(doc, buffers, attrs['JOINTS_1']))]
                    ws = [a + b for a, b in zip(ws, accessor(doc, buffers, attrs['WEIGHTS_1']))]
                infl, bad_sum, zero, per_joint, dominant = Counter(), 0, 0, Counter(), Counter()
                rest = []
                for p, j, w in zip(pos, js, ws):
                    total = sum(w)
                    live = [(int(a), b) for a, b in zip(j, w) if b > 1e-6]
                    infl[len(live)] += 1
                    if total <= 1e-6:
                        zero += 1
                        rest.append(p)
                        continue
                    if abs(total - 1) > 1e-3:
                        bad_sum += 1
                    for a, b in live:
                        per_joint[a] += 1
                    dominant[max(live, key=lambda t: t[1])[0]] += 1
                    acc = [0.0, 0.0, 0.0]
                    for a, b in live:
                        q = mat_point(bind[a], p)
                        for k in range(3):
                            acc[k] += q[k] * b / total
                    rest.append(tuple(acc))
                names = [nodes[j].get('name', f'node{j}') for j in joints]
                entry['skin_weights'] = {
                    'influence_histogram': {str(k): v for k, v in sorted(infl.items())},
                    'max_influences': max(infl) if infl else 0,
                    'weight_sum_off_by_1e-3': bad_sum, 'zero_weight_vertices': zero,
                    'joints_used': len(per_joint),
                    'dominant_joint_vertices': {names[k]: v for k, v in dominant.most_common()},
                }
            elif inst is not None:
                rest = [mat_point(world[inst], p) for p in pos]
                entry['rigid_parent'] = nodes[parent[inst]].get('name') if inst in parent else None
            lo = [min(p[k] for p in rest) for k in range(3)] if rest else [0, 0, 0]
            hi = [max(p[k] for p in rest) for k in range(3)] if rest else [0, 0, 0]
            entry['rest_bounds'] = {'min': [r6(x) for x in lo], 'max': [r6(x) for x in hi]}
            all_pts.extend((lo, hi))
            if 'skin_weights' in entry:
                skinned_pts.extend((lo, hi))
            if topology and faces:
                entry['topology'] = topology_summary(pos, faces)
            meshes.append(entry)
    report['primitives'] = meshes
    if all_pts:
        lo = [min(p[k] for p in all_pts) for k in range(3)]
        hi = [max(p[k] for p in all_pts) for k in range(3)]
        report['rest_bounds'] = {'min': [r6(x) for x in lo], 'max': [r6(x) for x in hi], 'size': [r6(h - l) for l, h in zip(lo, hi)]}
        report['up_axis_guess'] = 'Y' if (hi[1] - lo[1]) >= max(hi[0] - lo[0], hi[2] - lo[2]) else 'non-Y (inspect)'
    if skinned_pts:
        lo = [min(p[k] for p in skinned_pts) for k in range(3)]
        hi = [max(p[k] for p in skinned_pts) for k in range(3)]
        report['skinned_rest_bounds'] = {'min': [r6(x) for x in lo], 'max': [r6(x) for x in hi], 'size': [r6(h - l) for l, h in zip(lo, hi)]}
    report['totals'] = {'vertices': sum(m.get('topology', {}).get('vertices', 0) for m in meshes),
                        'triangles': sum(m.get('topology', {}).get('triangles', 0) for m in meshes)}
    # proportions
    bounds = report.get('skinned_rest_bounds') or report.get('rest_bounds')
    if skins and bounds:
        s = skins[0]
        r = s['roles']
        h = bounds['size'][1]
        base = r.get('neck') or r.get('head')
        if base and h > 0:
            top = bounds['max'][1]
            head_len = top - s['rest_heads'][base][1]
            sh = [s['rest_heads'][r[k]] for k in ('upperarm.l', 'upperarm.r') if k in r]
            hp = [s['rest_heads'][r[k]] for k in ('thigh.l', 'thigh.r') if k in r]
            report['proportions'] = {
                'height': r6(h), 'head_measured_from': base, 'head_length': r6(head_len),
                'heads_tall_estimate': r6(h / head_len) if head_len > 0 else None,
                'shoulder_width': r6(math.dist(*sh)) if len(sh) == 2 else None,
                'hip_joint_width': r6(math.dist(*hp)) if len(hp) == 2 else None,
                'hip_height': r6(s['rest_heads'][r['hips']][1] - bounds['min'][1]) if 'hips' in r else None,
                'note': 'skinned geometry only; head length runs from the neck (or head) joint to the top, so hair and hats count'}
    # materials
    mats = []
    for m in doc.get('materials', []):
        pbr = m.get('pbrMetallicRoughness', {})
        mats.append({'name': m.get('name'), 'base_color_factor': pbr.get('baseColorFactor'),
                     'base_color_texture': 'baseColorTexture' in pbr, 'metallic_roughness_texture': 'metallicRoughnessTexture' in pbr,
                     'normal_texture': 'normalTexture' in m, 'occlusion_texture': 'occlusionTexture' in m,
                     'alpha_mode': m.get('alphaMode', 'OPAQUE'), 'double_sided': m.get('doubleSided', False),
                     'extensions': sorted(m.get('extensions', {}))})
    report['materials'] = mats
    report['images'] = [{'uri': i.get('uri') if not str(i.get('uri', '')).startswith('data:') else 'data:', 'mime': i.get('mimeType'), 'embedded': 'bufferView' in i} for i in doc.get('images', [])]
    # animations
    joint_names = {j for s in doc.get('skins', []) for j in s.get('joints', [])}
    hip_names = {s['roles'].get('hips') for s in skins} | {n.get('name') for j, n in enumerate(nodes) if j in joint_names and j not in parent or (j in parent and parent[j] not in joint_names)}
    anims = []
    for a in doc.get('animations', []):
        paths, interp, duration, trans_nonroot = Counter(), set(), 0.0, {}
        targets = set()
        for ch in a.get('channels', []):
            t = ch.get('target', {})
            paths[t.get('path')] += 1
            sampler = a['samplers'][ch['sampler']]
            interp.add(sampler.get('interpolation', 'LINEAR'))
            inp = doc['accessors'][sampler['input']]
            duration = max(duration, (inp.get('max') or [max(r[0] for r in accessor(doc, buffers, sampler['input']))])[0])
            node = t.get('node')
            if node is not None:
                targets.add(node)
                name = nodes[node].get('name', f'node{node}')
                if t.get('path') == 'translation' and node in joint_names and name not in hip_names:
                    rest_t = nodes[node].get('translation', (0, 0, 0))
                    moved = max((math.dist(v[:3], rest_t) for v in accessor(doc, buffers, sampler['output'])), default=0.0)
                    if moved > 1e-3:
                        trans_nonroot[name] = r6(moved)
        anims.append({'name': a.get('name'), 'duration': r6(duration), 'channels': len(a.get('channels', [])),
                      'paths': dict(paths), 'interpolation': sorted(interp), 'target_nodes': len(targets),
                      'moving_translation_below_hips': dict(sorted(trans_nonroot.items()))})
    report['animations'] = anims
    report['limitations'] = ('Rest-pose and static measurements only. Bounds use linear-blend skinning at rest. '
                             'Topology welds coincident positions at 1e-5. Role mapping is name-pattern based and must be reviewed. '
                             'No full glTF validation, no motion, collision or visual review.')
    return report


# ---------------------------------------------------------------- compatibility
def compare_skeletons(a, b, tol=1e-3):
    """Compare first skins of two inspection reports."""
    if not a.get('skins') or not b.get('skins'):
        return {'verdict': 'not-comparable', 'reason': 'one side has no skin'}
    sa, sb = a['skins'][0], b['skins'][0]
    na, nb = set(sa['joints']), set(sb['joints'])
    shared = na & nb
    parent_mismatch = sorted(n for n in shared if sa['parents'].get(n) != sb['parents'].get(n))
    dist = {n: math.dist(sa['rest_heads'][n], sb['rest_heads'][n]) for n in shared}
    worst = max(dist.items(), key=lambda kv: kv[1]) if dist else (None, 0.0)
    role_pairs = {r: (sa['roles'].get(r), sb['roles'].get(r)) for r in CORE_ROLES}
    role_shared = sum(1 for x, y in role_pairs.values() if x and y)
    if na == nb and not parent_mismatch and worst[1] <= tol:
        verdict = 'identical-skeleton'
    elif na == nb and not parent_mismatch:
        verdict = 'same-hierarchy-different-rest'
    elif shared and len(shared) >= 0.8 * min(len(na), len(nb)) and not parent_mismatch:
        verdict = 'subset-hierarchy'
    elif role_shared >= len(CORE_ROLES) - 2:
        verdict = 'role-mappable'
    elif role_shared >= len(CORE_ROLES) - 6:
        verdict = 'role-mappable-partial'
    else:
        verdict = 'incompatible'
    return {'verdict': verdict, 'shared_joints': len(shared), 'only_a': sorted(na - nb), 'only_b': sorted(nb - na),
            'parent_mismatches': parent_mismatch, 'max_rest_head_distance': r6(worst[1]), 'worst_joint': worst[0],
            'core_roles_on_both': f'{role_shared}/{len(CORE_ROLES)}',
            'role_pairs': {r: list(v) for r, v in role_pairs.items() if v[0] or v[1]}}


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('files', nargs='+', type=Path)
    p.add_argument('--no-topology', action='store_true')
    p.add_argument('--compare', action='store_true', help='compare skeletons of exactly two files')
    args = p.parse_args()
    reports = [inspect_file(f, not args.no_topology) for f in args.files]
    out = compare_skeletons(*reports) if args.compare and len(reports) == 2 else (reports[0] if len(reports) == 1 else reports)
    print(json.dumps(out, indent=1))
