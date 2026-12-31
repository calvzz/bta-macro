"""Build a test world for chest_to_furnace: copy one region of a real BTA 8.0.1 world and put chests
and furnaces in one chunk. Usage: make_furnace_world.py <source BTA world> <output world>"""
import os, sys, shutil, gzip
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt
from btamacro.nbt import Tag, List, BYTE, SHORT, INT, COMPOUND, LIST, STRING, DOUBLE
from btamacro.region import Region
from btamacro.containers import new_stack

src, out = sys.argv[1], sys.argv[2]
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
def furnace(x, y, z, stacks, blast=False):
    return te('minecraft:furnace_blast' if blast else 'minecraft:furnace', x, y, z, stacks, BurnTime=0, CookTime=0, MaxBurnTime=0)

r = Region(rp)
for k, name, root in r.chunks():
    lvl = root['Level'].value
    if (lvl['xPos'].value, lvl['zPos'].value) != (1, 1):
        continue
    X, Z = 16, 16
    tes = [
        te('minecraft:chest', X + 2, 70, Z + 2, [(0, 13, 0, 64), (1, 13, 0, 64), (2, 13, 0, 64), (3, 13, 0, 8),   # 200 cobble limestone
                                                 (4, 12, 0, 64), (5, 12, 0, 36), (6, 16391, 0, 10)]),          # 100 cobble basalt, 10 coal
        te('minecraft:chest', X + 3, 70, Z + 2, [(0, 13, 0, 64), (1, 13, 0, 26), (2, 16391, 1, 5)]),          # 90 cobble limestone, 5 charcoal
        te('minecraft:chest', X + 4, 70, Z + 2, []),                                                          # empty chest
        furnace(X + 6, 70, Z + 6, []),                                            # F1 empty
        furnace(X + 7, 70, Z + 6, [(0, 13, 0, 20), (1, 16391, 0, 2)]),            # F2 20 cobble + 2 coal
        furnace(X + 8, 70, Z + 6, [(0, 250, 0, 30)]),                             # F3 busy smelting sand
        furnace(X + 9, 70, Z + 6, [(2, 3, 0, 30)]),                               # F4 30 finished limestone
        furnace(X + 10, 70, Z + 6, [(1, 50, 0, 20)]),                             # F5 oak planks as fuel
        furnace(X + 11, 70, Z + 6, [], blast=True),                               # blast furnace: not used
    ]
    lvl['TileEntities'] = Tag(LIST, List(COMPOUND, tes))
    r.write_chunk(k, name, root)
r.save()
_, root = nbt.loads(gzip.decompress(open(os.path.join(out, 'level.dat'), 'rb').read()))
root['Data'].value['Player'] = Tag(COMPOUND, {'Pos': Tag(LIST, List(DOUBLE, [24.5, 71.0, 24.5]))})
open(os.path.join(out, 'level.dat'), 'wb').write(gzip.compress(nbt.dumps(root)))
print('test world at', out)
