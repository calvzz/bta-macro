"""Minimal NBT reader/writer that keeps every tag's type, so a file can be read, edited and written back unchanged.

A tag is a Tag(type, value). Compounds are dicts of name -> Tag, lists are List(elem_type, [values]),
where each value is the raw Python value (for compound elements: a dict; for list elements: a List).
"""
import struct
from collections import namedtuple

END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTES, STRING, LIST, COMPOUND, SHORTS, DOUBLES, LONGS = range(14)
# BTA's tag ids 11-13 differ from modern Minecraft: 11 = short array, 12 = double array, 13 = long array.
_ARR = {SHORTS: 2, DOUBLES: 8, LONGS: 8}
Tag = namedtuple('Tag', 'type value')
List = namedtuple('List', 'elem values')
_FMT = {BYTE: '>b', SHORT: '>h', INT: '>i', LONG: '>q', FLOAT: '>f', DOUBLE: '>d'}
_SIZE = {BYTE: 1, SHORT: 2, INT: 4, LONG: 8, FLOAT: 4, DOUBLE: 8}


def _read(b, i, t):
    if t in _FMT:
        return struct.unpack_from(_FMT[t], b, i)[0], i + _SIZE[t]
    if t == BYTES:
        n = struct.unpack_from('>i', b, i)[0]; i += 4
        return bytes(b[i:i + n]), i + n
    if t == STRING:
        n = struct.unpack_from('>H', b, i)[0]; i += 2
        return b[i:i + n].decode('utf-8', 'surrogateescape'), i + n
    if t == LIST:
        et = b[i]; n = struct.unpack_from('>i', b, i + 1)[0]; i += 5
        out = []
        for _ in range(n):
            v, i = _read(b, i, et); out.append(v)
        return List(et, out), i
    if t == COMPOUND:
        d = {}
        while True:
            tt = b[i]; i += 1
            if tt == END:
                return d, i
            n = struct.unpack_from('>H', b, i)[0]; i += 2
            k = b[i:i + n].decode('utf-8', 'surrogateescape'); i += n
            v, i = _read(b, i, tt)
            d[k] = Tag(tt, v)
    if t in _ARR:                    # kept as raw big-endian bytes
        n = struct.unpack_from('>i', b, i)[0]; i += 4
        w = _ARR[t]
        return bytes(b[i:i + n * w]), i + n * w
    raise ValueError('unknown NBT tag type %d at offset %d' % (t, i))


def _write(out, t, v):
    if t in _FMT:
        out += struct.pack(_FMT[t], v)
    elif t == BYTES:
        out += struct.pack('>i', len(v)); out += v
    elif t == STRING:
        e = v.encode('utf-8', 'surrogateescape'); out += struct.pack('>H', len(e)); out += e
    elif t == LIST:
        out.append(v.elem); out += struct.pack('>i', len(v.values))
        for x in v.values:
            _write(out, v.elem, x)
    elif t == COMPOUND:
        for k, tag in v.items():
            out.append(tag.type)
            e = k.encode('utf-8', 'surrogateescape'); out += struct.pack('>H', len(e)); out += e
            _write(out, tag.type, tag.value)
        out.append(END)
    elif t in _ARR:
        out += struct.pack('>i', len(v) // _ARR[t]); out += v
    else:
        raise ValueError('unknown NBT tag type %d' % t)


def loads(b):
    """Parse an uncompressed NBT document. Returns (root_name, root_dict)."""
    t = b[0]
    if t != COMPOUND:
        raise ValueError('root tag is not a compound')
    n = struct.unpack_from('>H', b, 1)[0]
    name = b[3:3 + n].decode('utf-8', 'surrogateescape')
    v, _ = _read(b, 3 + n, COMPOUND)
    return name, v


def dumps(root, name=''):
    out = bytearray([COMPOUND])
    e = name.encode('utf-8'); out += struct.pack('>H', len(e)); out += e
    _write(out, COMPOUND, root)
    return bytes(out)


def get(d, key, default=None):
    t = d.get(key)
    return default if t is None else t.value
