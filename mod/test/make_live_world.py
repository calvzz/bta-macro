"""Live test world for the client mod. Everything sits in chunk (1,1): a flat stone floor at y=69, a wall at z=23
with a gap at the east end, chests north of it and furnaces south of it, and the player starting south of it.
Usage: make_live_world.py <source BTA world> <output world> [blocked|baskets|trommels]
'blocked' closes the gap in the wall, so there is no way from the furnaces to the chests."""
import os, sys, shutil, gzip
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
from btamacro import nbt
from btamacro.nbt import Tag, List, SHORT, INT, COMPOUND, LIST, STRING, DOUBLE
from btamacro.region import Region
from btamacro.containers import new_stack

src, out = sys.argv[1], sys.argv[2]
blocked = len(sys.argv) > 3 and sys.argv[3] == 'blocked'
with_baskets = len(sys.argv) > 3 and sys.argv[3] == 'baskets'   # a pure lapis basket and a dump basket
with_trommels = len(sys.argv) > 3 and sys.argv[3] == 'trommels'  # two trommels, sand and gravel, olivine instead of nether coal
shutil.rmtree(out, ignore_errors=True)
os.makedirs(os.path.join(out, 'dimensions', '0', 'region'))
shutil.copy(os.path.join(src, 'level.dat'), out)
rp = os.path.join(out, 'dimensions', '0', 'region', 'r.0.0.mcr')
shutil.copy(os.path.join(src, 'dimensions', '0', 'region', 'r.0.0.mcr'), rp)

def set_block(lvl, x, y, z, bid, meta=0):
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

def te(kind, x, y, z, stacks):
    t = {'id': Tag(STRING, kind), 'x': Tag(INT, x), 'y': Tag(INT, y), 'z': Tag(INT, z),
         'Items': Tag(LIST, List(COMPOUND, [new_stack(i, d, n, s) for s, i, d, n in stacks]))}
    if kind != 'minecraft:chest':
        t.update(BurnTime=Tag(SHORT, 0), CookTime=Tag(SHORT, 0), MaxBurnTime=Tag(SHORT, 0))
    return t

STONE, CHEST, PAINTED, FURNACE, BLAST = 1, 682, 683, 660, 662
WHITE, BLACK = 0, 15
r = Region(rp)
for k, name, root in r.chunks():
    lvl = root['Level'].value
    if (lvl['xPos'].value, lvl['zPos'].value) != (1, 1):
        continue
    for x in range(16, 32):
        for z in range(16, 32):
            for y in range(60, 69):
                set_block(lvl, x, y, z, STONE)
            set_block(lvl, x, 69, z, STONE)
            for y in range(70, 80):
                set_block(lvl, x, y, z, 0)
    for x in range(16, 32 if blocked else 29):          # the wall, two high, gap at x 29-31 unless blocked
        for y in (70, 71):
            set_block(lvl, x, y, 23, STONE)
    if blocked:                                          # and close off the sides of the chunk too
        for z in range(16, 32):
            for y in (70, 71):
                set_block(lvl, 16, y, z, STONE); set_block(lvl, 31, y, z, STONE)
    for x in range(16, 32):
        for y in (70, 71):
            set_block(lvl, x, y, 16, STONE); set_block(lvl, x, y, 31, STONE)
    chests = [  # x, z, block, metadata, stacks
        (19, 18, PAINTED, WHITE << 4, [(0, 13, 0, 64), (1, 13, 0, 64), (2, 13, 0, 40)]),      # white: 168 cobble limestone
        (21, 18, PAINTED, WHITE << 4, [(0, 5, 0, 10)]),                                       # white: 10 marble
        (23, 18, PAINTED, BLACK << 4, [(0, 16391, 1, 20), (1, 440, 0, 2), (2, 16488, 0, 10)]),  # black: charcoal, charcoal blocks, nether coal
        (25, 18, CHEST, 0, []),                                                               # plain, empty
    ]
    if with_trommels:
        chests[2] = (23, 18, PAINTED, BLACK << 4, [(0, 16391, 1, 20), (1, 440, 0, 2), (2, 439, 0, 10)])   # black: olivine blocks, no nether coal
        chests[3] = (25, 18, CHEST, 0, [(0, 250, 0, 64), (1, 250, 0, 36), (2, 251, 0, 30)])              # plain: 100 sand, 30 gravel
    tes = []
    for x, z, bid, meta, stacks in chests:
        set_block(lvl, x, 70, z, bid, meta | 2)
        tes.append(te('minecraft:chest', x, 70, z, stacks))
    furn = [  # x, z, block, stacks
        (20, 28, FURNACE, [(1, 50, 0, 10)]),        # idle, planks as fuel
        (22, 28, FURNACE, [(2, 16391, 1, 6)]),      # idle, 6 finished charcoal
        (24, 28, FURNACE, []),                      # empty
        (27, 28, BLAST, []), (29, 28, BLAST, []),   # empty blast furnaces
    ]
    for x, z, bid, stacks in furn:
        set_block(lvl, x, 70, z, bid, 2)
        tes.append(te('minecraft:furnace' if bid == FURNACE else 'minecraft:furnace_blast', x, 70, z, stacks))
    if with_trommels:
        for x in (18, 21):
            set_block(lvl, x, 70, 25, 670, 2)
            tes.append(te('minecraft:trommel', x, 70, 25, []))
    if with_baskets:
        def basket(x, z, entries):
            set_block(lvl, x, 70, z, 900, 0)
            items = [{'Version': Tag(INT, 19135), 'id': Tag(SHORT, i), 'Damage': Tag(SHORT, d), 'Data': Tag(COMPOUND, {}), 'Count': Tag(SHORT, n)} for i, d, n in entries]
            return {'id': Tag(STRING, 'minecraft:basket'), 'x': Tag(INT, x), 'y': Tag(INT, 70), 'z': Tag(INT, z), 'Items': Tag(LIST, List(COMPOUND, items))}
        tes.append(basket(19, 21, [(16479, 4, 200), (3, 0, 5)]))                                          # lapis, with a few limestone
        tes.append(basket(27, 21, [(3, 0, 2), (2, 0, 2), (50, 0, 2), (88, 0, 1), (16391, 0, 3), (12, 0, 1)]))  # dump basket
    lvl['TileEntities'] = Tag(LIST, List(COMPOUND, tes))
    r.write_chunk(k, name, root)
r.save()
_, root = nbt.loads(gzip.decompress(open(os.path.join(out, 'level.dat'), 'rb').read()))
d = root['Data'].value
for key, v in (('SpawnX', 24), ('SpawnY', 70), ('SpawnZ', 26)):
    d[key] = Tag(d[key].type, v)
d.pop('Player', None)
open(os.path.join(out, 'level.dat'), 'wb').write(gzip.compress(nbt.dumps(root)))
print('live test world at', out)
