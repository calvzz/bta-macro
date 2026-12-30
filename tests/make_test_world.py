"""Build a test world: copy one region of a real BTA 8.0.1 world and put baskets and chests in one chunk.
Usage: make_test_world.py <source BTA world> <output world>"""
import os, sys, shutil
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt
from btamacro.nbt import Tag, List, BYTE, SHORT, INT, COMPOUND, LIST, STRING, DOUBLE
from btamacro.region import Region
import gzip

src, out = sys.argv[1], sys.argv[2]
shutil.rmtree(out, ignore_errors=True)
os.makedirs(os.path.join(out, 'dimensions', '0', 'region'))
shutil.copy(os.path.join(src, 'level.dat'), out)
rp = os.path.join(out, 'dimensions', '0', 'region', 'r.0.0.mcr')
shutil.copy(os.path.join(src, 'dimensions', '0', 'region', 'r.0.0.mcr'), rp)

def entry(i, n, dmg=0, data=None):
    e = {'Version': Tag(INT, 19135), 'id': Tag(SHORT, i), 'Damage': Tag(SHORT, dmg), 'Data': Tag(COMPOUND, data or {}), 'Count': Tag(SHORT, n)}
    return e
def basket(x, y, z, entries):
    return {'id': Tag(STRING, 'minecraft:basket'), 'x': Tag(INT, x), 'y': Tag(INT, y), 'z': Tag(INT, z), 'Items': Tag(LIST, List(COMPOUND, entries))}
def chest(x, y, z, its=()):
    v = []
    for slot, i, n, dmg in its:
        v.append({'Slot': Tag(BYTE, slot), 'id': Tag(SHORT, i), 'Count': Tag(BYTE, n), 'Damage': Tag(SHORT, dmg), 'Expanded': Tag(BYTE, 1), 'Version': Tag(INT, 19135)})
    return {'id': Tag(STRING, 'minecraft:chest'), 'x': Tag(INT, x), 'y': Tag(INT, y), 'z': Tag(INT, z), 'Items': Tag(LIST, List(COMPOUND, v))}

r = Region(rp)
for k, name, root in r.chunks():
    lvl = root['Level'].value
    if (lvl['xPos'].value, lvl['zPos'].value) != (1, 1):
        continue
    X, Z = 16, 16
    tes = [
        basket(X + 2, 70, Z + 2, [entry(3, 900)]),                                     # pure limestone, 900
        basket(X + 12, 70, Z + 12, [entry(16479, 500, 4), entry(220, 5)]),            # lapis (dye:4) + 5 dirt
        basket(X + 4, 70, Z + 9, [entry(i, 3) for i in (1, 2, 4, 10, 50, 190, 220, 250, 60, 16393)]),  # dump
        basket(X + 8, 70, Z + 2, [entry(16385, 3, 12), entry(3, 40)]),               # 3 damaged pickaxes + limestone
        chest(X + 5, 70, Z + 5, [(0, 3, 30, 0)]),                                    # already has 30 limestone
        chest(X + 6, 70, Z + 5), chest(X + 7, 70, Z + 5),
        chest(X + 10, 70, Z + 10, [(0, 50, 64, 0), (5, 190, 10, 0)]),                 # mixed chest
        chest(X + 40, 70, Z + 40),                                                   # out of range
    ]
    lvl['TileEntities'] = Tag(LIST, List(COMPOUND, tes))
    r.write_chunk(k, name, root)
r.save()

# put the player at the middle of the test chunk
_, root = nbt.loads(gzip.decompress(open(os.path.join(out, 'level.dat'), 'rb').read()))
d = root['Data'].value
d['Player'] = Tag(COMPOUND, {'Pos': Tag(LIST, List(DOUBLE, [24.5, 71.0, 24.5]))})
open(os.path.join(out, 'level.dat'), 'wb').write(gzip.compress(nbt.dumps(root)))
print('test world at', out)
