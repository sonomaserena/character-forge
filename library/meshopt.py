"""Pure-Python decoder for EXT_meshopt_compression ATTRIBUTES streams.

Implements meshoptimizer vertex codec version 0 (header 0xA0) and the NONE,
OCTAHEDRAL, QUATERNION and EXPONENTIAL filters, which is what glTF-Transform
emits for skeletal animation clips. TRIANGLES/INDICES modes and codec
version 1 are refused explicitly. Written from the published format
description (meshoptimizer vertexcodec.cpp / vertexfilter.cpp, MIT) and
cross-checked against the reference JavaScript decoder; see library/README.md.
"""
import math
import struct


class MeshoptError(ValueError):
    pass


def _block_size(stride):
    return min((8192 // stride) & ~15, 256)


def _bytes_group(data, pos, out, bits):
    if bits == 0:
        out.extend(b'\0' * 16)
        return pos
    if bits == 3:
        out.extend(data[pos:pos + 16])
        return pos + 16
    width = 2 if bits == 1 else 4
    packed = 4 if bits == 1 else 8
    sentinel = (1 << width) - 1
    extra = pos + packed
    for k in range(packed):
        byte = data[pos + k]
        for shift in range(8 - width, -1, -width):
            v = (byte >> shift) & sentinel
            if v == sentinel:
                v = data[extra]
                extra += 1
            out.append(v)
    return extra


def _decode_bytes(data, pos, count_aligned):
    groups = count_aligned // 16
    header = data[pos:pos + (groups + 3) // 4]
    pos += (groups + 3) // 4
    out = bytearray()
    for g in range(groups):
        pos = _bytes_group(data, pos, out, (header[g // 4] >> ((g % 4) * 2)) & 3)
    return pos, out


def decode_vertex_buffer(data, count, stride):
    if stride <= 0 or stride > 256 or stride % 4:
        raise MeshoptError('invalid stride')
    if not data or data[0] != 0xA0:
        raise MeshoptError('unsupported meshopt vertex codec version (only 0xA0)')
    tail = max(stride, 32)
    if len(data) < 1 + tail:
        raise MeshoptError('truncated meshopt stream')
    last = bytearray(data[len(data) - stride:])
    end = len(data) - tail
    pos = 1
    out = bytearray(count * stride)
    block = _block_size(stride)
    for start in range(0, count, block):
        n = min(block, count - start)
        aligned = (n + 15) & ~15
        for k in range(stride):
            if pos > end:
                raise MeshoptError('meshopt stream overrun')
            pos, deltas = _decode_bytes(data, pos, aligned)
            p = last[k]
            for i in range(n):
                z = deltas[i]
                p = (p + ((-(z & 1)) ^ (z >> 1))) & 0xFF
                out[(start + i) * stride + k] = p
            last[k] = p
    if pos != end:
        raise MeshoptError('meshopt stream length mismatch')
    return out


def _filter_quaternion(buf, count, stride):
    if stride != 8:
        raise MeshoptError('QUATERNION filter requires stride 8')
    scale = 1.0 / math.sqrt(2.0)
    for i in range(count):
        q = list(struct.unpack_from('<4h', buf, i * 8))
        sf = q[3] | 3
        ss = scale / sf
        x, y, z = q[0] * ss, q[1] * ss, q[2] * ss
        ww = 1.0 - x * x - y * y - z * z
        w = math.sqrt(ww if ww >= 0 else 0.0)
        r = [int(v * 32767.0 + (0.5 if v >= 0 else -0.5)) for v in (x, y, z, w)]
        qc = q[3] & 3
        o = [0] * 4
        o[(qc + 1) & 3], o[(qc + 2) & 3], o[(qc + 3) & 3], o[qc & 3] = r
        struct.pack_into('<4h', buf, i * 8, *o)


def _filter_exponential(buf, count, stride):
    for i in range(count * stride // 4):
        v = struct.unpack_from('<i', buf, i * 4)[0]
        e = v >> 24
        m = ((v << 8) & 0xFFFFFFFF)
        m = (m - (1 << 32) if m & 0x80000000 else m) >> 8
        struct.pack_into('<f', buf, i * 4, float(m) * (2.0 ** e))


def _filter_octahedral(buf, count, stride):
    if stride not in (4, 8):
        raise MeshoptError('OCTAHEDRAL filter requires stride 4 or 8')
    fmt, maxv = ('<4b', 127.0) if stride == 4 else ('<4h', 32767.0)
    for i in range(count):
        v = list(struct.unpack_from(fmt, buf, i * stride))
        one = v[2]
        x, y = v[0] / one, v[1] / one
        z = 1.0 - abs(x) - abs(y)
        t = max(-z, 0.0)
        x -= t if x >= 0 else -t
        y -= t if y >= 0 else -t
        s = maxv / math.sqrt(x * x + y * y + z * z)
        v[0], v[1], v[2] = (int(c * s + (0.5 if c * s >= 0 else -0.5)) for c in (x, y, z))
        struct.pack_into(fmt, buf, i * stride, *v)


FILTERS = {'NONE': None, 'QUATERNION': _filter_quaternion, 'EXPONENTIAL': _filter_exponential, 'OCTAHEDRAL': _filter_octahedral}


def decode_view(ext, buffers):
    """Decode one bufferView's EXT_meshopt_compression object into raw bytes."""
    mode = ext.get('mode')
    if mode != 'ATTRIBUTES':
        raise MeshoptError(f'meshopt mode {mode} not implemented')
    src = buffers[ext['buffer']]
    if src is None:
        raise MeshoptError('meshopt source buffer has no data')
    start = ext.get('byteOffset', 0)
    stream = bytes(src[start:start + ext['byteLength']])
    out = decode_vertex_buffer(stream, ext['count'], ext['byteStride'])
    name = ext.get('filter', 'NONE')
    if name not in FILTERS:
        raise MeshoptError(f'unknown meshopt filter {name}')
    if FILTERS[name]:
        FILTERS[name](out, ext['count'], ext['byteStride'])
    return bytes(out)
