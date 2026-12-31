"""Test world for marble: blast furnaces, a regular furnace, plain chests and dyed (white, red) chests.
Usage: make_marble_world.py <source BTA world> <output world> [finished]
With 'finished', the blast furnaces start out done: input used up, 64 marble in the output slot."""
import os, sys, shutil, gzip
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt
from btamacro.nbt import Tag, List, SHORT, INT, COMPOUND, LIST, STRING, DOUBLE
from btamacro.region import Region
from btamacro.containers import new_stack

src, out = sys.argv[1], sys.argv[2]
finished = len(sys.argv) > 3 and sys.argv[3] == 'finished'
shutil.rmtree(out, ignore_errors=True)
os.makedirs(os.path.join(out, 'dimensions', '0', 'region'))
shutil.copy(os.path.join(src, 'level.dat'), out)
rp = os.path.join(out, 'dimensions', '0', 'region', 'r.0.0.mcr')
shutil.copy(os.path.join(src, 'dimensions', '0', 'region', 'r.0.0.mcr'), rp)

def te(kind, x, y, z, stacks, **extra):
    t = {'id': Tag(STRING, kind), 'x': Tag(INT, x), 'y': Tag(INT, y), 'z': Tag(INT, z),
         'Items': Tag(LIST, List(COMPOUND, [new_stack(i, d, n, s) for s, i, d, n in stacks]))}
    for k, v in extra.items():
        t[k] = Tag(SHORT, v)
    return t
def blast(x, y, z, stacks):
    return te('minecraft:furnace_blast', x, y, z, stacks, BurnTime=0, CookTime=0, MaxBurnTime=0)

def set_block(lvl, x, y, z, bid, meta):
    lx, lz = x & 15, z & 15
    if 'Sections' in lvl:
        for s in lvl['Sections'].value.values:
            if s['yPos'].value == y >> 4:
                i = ((y & 15) << 8) | (lz << 4) | lx
                b = bytearray(s['Blocks'].value); b[2 * i:2 * i + 2] = bid.to_bytes(2, 'little'); s['Blocks'] = Tag(s['Blocks'].type, bytes(b))
                d = bytearray(s['Data'].value); d[i] = meta; s['Data'] = Tag(s['Data'].type, bytes(d))
                return
        raise SystemExit('no section for y=%d' % y)
    i = (lx * 16 + lz) * 256 + y
    b = bytearray(lvl['Blocks'].value); b[2 * i:2 * i + 2] = bid.to_bytes(2, 'little'); lvl['Blocks'] = Tag(lvl['Blocks'].type, bytes(b))
    d = bytearray(lvl['Data'].value); d[i] = meta; lvl['Data'] = Tag(lvl['Data'].type, bytes(d))

WHITE, RED = 0, 14
r = Region(rp)
for k, name, root in r.chunks():
    lvl = root['Level'].value
    if (lvl['xPos'].value, lvl['zPos'].value) != (1, 1):
        continue
    X, Z = 16, 16
    chests = [  # x, z, block, metadata, stacks
        (2, 2, 682, 0, [(0, 13, 0, 64), (1, 13, 0, 64), (2, 13, 0, 64), (3, 16488, 0, 10), (4, 440, 0, 3)]),  # 192 cobble limestone, 10 nether coal, 3 charcoal blocks
        (3, 2, 682, 0, [(0, 13, 0, 64), (1, 16391, 1, 20)]),                                                 # 64 cobble limestone, 20 charcoal
        (5, 2, 683, WHITE << 4, [(0, 5, 0, 10)]),                                                            # white chest with 10 marble
        (6, 2, 683, RED << 4, []),                                                                           # red chest
        (7, 2, 683, WHITE << 4, []),                                                                         # second white chest, empty
    ]
    tes = []
    for x, z, bid, meta, stacks in chests:
        set_block(lvl, X + x, 70, Z + z, bid, meta)
        tes.append(te('minecraft:chest', X + x, 70, Z + z, stacks))
    if finished:
        tes += [blast(X + 6, 70, Z + 6, [(3, 5, 0, 64), (2, 16488, 0, 1)]), blast(X + 7, 70, Z + 6, [(3, 5, 0, 64)]),
                blast(X + 8, 70, Z + 6, [(0, 13, 0, 20), (3, 5, 0, 44)])]                                   # still smelting: 20 left
    else:
        tes += [blast(X + 6, 70, Z + 6, []),                                          # B1 empty
                blast(X + 7, 70, Z + 6, [(3, 5, 0, 64)]),                             # B2 full marble output
                blast(X + 8, 70, Z + 6, [(1, 250, 0, 10)]),                           # B3 busy (sand in the second input slot)
                te('minecraft:furnace', X + 9, 70, Z + 6, [], BurnTime=0, CookTime=0, MaxBurnTime=0)]  # regular furnace
    for t in tes:   # a real block under every furnace, or the game throws the tile entity away
        bid = {'minecraft:furnace': 660, 'minecraft:furnace_blast': 662}.get(t['id'].value)
        if bid:
            set_block(lvl, t['x'].value, t['y'].value, t['z'].value, bid, 2)
    lvl['TileEntities'] = Tag(LIST, List(COMPOUND, tes))
    r.write_chunk(k, name, root)
r.save()
_, root = nbt.loads(gzip.decompress(open(os.path.join(out, 'level.dat'), 'rb').read()))
root['Data'].value['Player'] = Tag(COMPOUND, {'Pos': Tag(LIST, List(DOUBLE, [24.5, 71.0, 24.5]))})
open(os.path.join(out, 'level.dat'), 'wb').write(gzip.compress(nbt.dumps(root)))
print('test world at', out)
