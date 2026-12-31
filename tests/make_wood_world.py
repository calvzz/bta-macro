"""Test world for the wood/charcoal rules.
Usage: make_wood_world.py <source BTA world> <output world> [olivine|logsonly]
Furnaces: W1 idle with 20 planks as fuel, W2 idle with 8 charcoal in its output, W3 idle with 30 oak logs as fuel,
W4 running (burning) with 10 planks as fuel, W5 empty, W6 idle smelting 5 oak logs with no fuel; one empty blast furnace.
Chests: 64 cobbled limestone (plus 10 olivine with 'olivine')."""
import os, sys, shutil, gzip
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt
from btamacro.nbt import Tag, List, SHORT, INT, COMPOUND, LIST, STRING, DOUBLE
from btamacro.region import Region
from btamacro.containers import new_stack

src, out = sys.argv[1], sys.argv[2]
olivine = len(sys.argv) > 3 and sys.argv[3] == 'olivine'
logs_only = len(sys.argv) > 3 and sys.argv[3] == 'logsonly'   # no planks and no charcoal anywhere
shutil.rmtree(out, ignore_errors=True)
os.makedirs(os.path.join(out, 'dimensions', '0', 'region'))
shutil.copy(os.path.join(src, 'level.dat'), out)
rp = os.path.join(out, 'dimensions', '0', 'region', 'r.0.0.mcr')
shutil.copy(os.path.join(src, 'dimensions', '0', 'region', 'r.0.0.mcr'), rp)

def te(kind, x, y, z, stacks, burn=0):
    t = {'id': Tag(STRING, kind), 'x': Tag(INT, x), 'y': Tag(INT, y), 'z': Tag(INT, z),
         'Items': Tag(LIST, List(COMPOUND, [new_stack(i, d, n, s) for s, i, d, n in stacks]))}
    if kind != 'minecraft:chest':
        t.update(BurnTime=Tag(SHORT, burn), CookTime=Tag(SHORT, 0), MaxBurnTime=Tag(SHORT, 300 if burn else 0))
    return t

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

r = Region(rp)
for k, name, root in r.chunks():
    lvl = root['Level'].value
    if (lvl['xPos'].value, lvl['zPos'].value) != (1, 1):
        continue
    X, Z, Y = 16, 16, 70
    c1 = [(0, 13, 0, 64)] + ([(1, 16513, 0, 10)] if olivine else [])
    tes = [te('minecraft:chest', X + 2, Y, Z + 2, c1), te('minecraft:chest', X + 3, Y, Z + 2, []),
           te('minecraft:furnace', X + 2, Y, Z + 6, [] if logs_only else [(1, 50, 0, 20)]),          # W1
           te('minecraft:furnace', X + 3, Y, Z + 6, [] if logs_only else [(2, 16391, 1, 8)]),        # W2
           te('minecraft:furnace', X + 4, Y, Z + 6, [(1, 280, 0, 30)]),         # W3
           te('minecraft:furnace', X + 5, Y, Z + 6, [(1, 50, 0, 10)], burn=150),  # W4 running
           te('minecraft:furnace', X + 6, Y, Z + 6, []),                        # W5
           te('minecraft:furnace', X + 7, Y, Z + 6, [(0, 280, 0, 5)]),          # W6
           te('minecraft:furnace_blast', X + 8, Y, Z + 6, [])]                  # B1
    for t in tes:   # a real block under every tile entity, or the game throws it away
        bid = {'minecraft:chest': 682, 'minecraft:furnace': 660, 'minecraft:furnace_blast': 662}[t['id'].value]
        set_block(lvl, t['x'].value, t['y'].value, t['z'].value, bid, 2 if bid != 682 else 0)
    lvl['TileEntities'] = Tag(LIST, List(COMPOUND, tes))
    r.write_chunk(k, name, root)
r.save()
_, root = nbt.loads(gzip.decompress(open(os.path.join(out, 'level.dat'), 'rb').read()))
root['Data'].value['Player'] = Tag(COMPOUND, {'Pos': Tag(LIST, List(DOUBLE, [24.5, 71.0, 24.5]))})
open(os.path.join(out, 'level.dat'), 'wb').write(gzip.compress(nbt.dumps(root)))
print('test world at', out)
