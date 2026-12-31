#!/usr/bin/env python3
"""Chest to furnace: take cobbled limestone (or cobbled basalt) out of the chests near you and put it in
the furnaces near you to smelt (BTA 8.0.1).

  --material limestone   cobbled limestone -> limestone (the default)
  --material basalt      cobbled basalt -> basalt

It shares the cobble out evenly, so every furnace smelts at the same time. Nearest furnaces get
the odd extra ones. Each furnace's input slot holds up to 64. A furnace already smelting something
else is left alone. Blast furnaces are not used: they turn cobble into marble or olivine instead.

  --fuel      also put coal or charcoal from the chests into the furnaces, enough to smelt
              what is in them (1 coal per 8 blocks). It tops up a fuel slot that already has
              coal and never touches one with another fuel in it.
  --collect   first move whatever is finished in the furnaces' output slots into chests.

Close the world first (quit to the title screen), run this, then load the world again.
Without --apply it only prints the plan. With --apply it first copies the region files it is about
to change into <world>/macro_backups/<date-time>/.
"""
import argparse, math, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt, items
from btamacro.nbt import List, COMPOUND
from btamacro.containers import Chest, Furnace
from btamacro.world import World, CHEST_IDS, player_position

FURNACE_IDS = {'minecraft:furnace', 'Furnace'}         # not 'minecraft:furnace_blast'
MATERIALS = {                                          # input (id, damage) -> what it smelts into
    'limestone': ((13, 0), (3, 0)),                    # tile.cobble.limestone -> tile.limestone
    'basalt': ((12, 0), (2, 0)),                       # tile.cobble.basalt -> tile.basalt
}
COAL_ID = 16391                                        # item.coal: damage 0 coal, 1 charcoal
ITEMS_PER_COAL = 8


def store(chests, key, n, data, near_to):
    """Put n of key into chests: ones that hold it, then empty ones, then any. Returns [(chest, count)]."""
    order = sorted(chests, key=lambda c: c.distance_to(near_to))
    steps = [c for c in order if c.holds(key)] + [c for c in order if c.empty()] + \
            [c for c in order if not c.empty() and not c.holds(key)]
    out, limit = [], items.stack_limit(key[0])
    for c in steps:
        if n == 0:
            break
        m = c.put(key, n, limit, data)
        if m:
            out.append((c, m)); n -= m
    return out, n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('world', help='path to the world folder (the one with level.dat)')
    ap.add_argument('--material', choices=sorted(MATERIALS), default='limestone')
    ap.add_argument('--pos', nargs=3, type=float, metavar=('X', 'Y', 'Z'), help='centre of the search (default: where your player is saved)')
    ap.add_argument('--radius', type=float, default=16, help='how far from you to look, in blocks (default 16)')
    ap.add_argument('--dimension', type=int, default=0, help='0 overworld, 1 nether (default 0)')
    ap.add_argument('--fuel', action='store_true', help='also fuel the furnaces with coal or charcoal from the chests')
    ap.add_argument('--collect', action='store_true', help='first move finished items out of the furnaces into chests')
    ap.add_argument('--apply', action='store_true', help='write the changes (otherwise just print the plan)')
    a = ap.parse_args(argv)

    (in_id, in_dmg), (out_id, out_dmg) = MATERIALS[a.material]
    in_key, out_key = (in_id, in_dmg, b''), (out_id, out_dmg, b'')
    in_name, out_name = items.name(in_id, in_dmg), items.name(out_id, out_dmg)

    if a.pos:
        here = tuple(a.pos)
    else:
        here, _ = player_position(a.world)
        if here is None:
            sys.exit('could not find your player position in the save; pass --pos X Y Z')
        print('your saved position: %.1f %.1f %.1f' % here)

    w = World(a.world, a.dimension)
    chests, furnaces = [], []
    for r, k, name, root, lvl in w.chunks_near(here[0], here[2], a.radius):
        for te in nbt.get(lvl, 'TileEntities', List(COMPOUND, [])).values:
            tid = nbt.get(te, 'id', '')
            cls = Chest if tid in CHEST_IDS else Furnace if tid in FURNACE_IDS else None
            if cls:
                c = cls(te, (r, k, name, root), here)
                if c.dist <= a.radius:
                    (chests if cls is Chest else furnaces).append(c)
    chests.sort(key=lambda c: c.dist); furnaces.sort(key=lambda f: f.dist)
    supply = sum(c.total({in_key}) for c in chests)
    print('found %d chests (%d %s in them) and %d furnaces within %g blocks' % (len(chests), supply, in_name, len(furnaces), a.radius))
    if not furnaces:
        return
    print('\nplan:')
    moved = 0

    # 1. collect finished blocks
    if a.collect:
        for f in furnaces:
            ok = f.key(Furnace.OUTPUT)
            if ok is not None:
                n, nm = f.count(Furnace.OUTPUT), items.name(*ok[:2])
                placed, left = store(chests, ok, n, nbt.get(f.slots[Furnace.OUTPUT], 'Data'), f)
                for c, m in placed:
                    print('  %5d %-22s furnace %-14s -> chest %s' % (m, nm, f.where(), c.where()))
                if n - left:
                    f.remove(Furnace.OUTPUT, n - left); moved += n - left
                if left:
                    print('  %5d %-22s stays in furnace %s (chests full)' % (left, nm, f.where()))

    # 2. share the cobble out evenly
    usable = []
    for f in furnaces:
        ik, ok = f.key(Furnace.INPUT), f.key(Furnace.OUTPUT)
        if ik not in (None, in_key):
            print('        furnace %-14s is busy with %s, skipped' % (f.where(), items.name(*ik[:2])))
        elif ok not in (None, out_key):     # its output could not stack, so it would never smelt
            print('        furnace %-14s has %s in its output slot, skipped (use --collect)' % (f.where(), items.name(*ok[:2])))
        elif ok == out_key and f.count(Furnace.OUTPUT) >= 64:
            print('        furnace %-14s output slot is full, skipped (use --collect)' % f.where())
        else:
            usable.append(f)
    give = {id(f): 0 for f in usable}
    left = supply
    while left:
        room = [f for f in usable if f.count(Furnace.INPUT) + give[id(f)] < 64]
        if not room:
            break
        f = min(room, key=lambda f: (f.count(Furnace.INPUT) + give[id(f)], f.dist))
        give[id(f)] += 1; left -= 1
    need = supply - left
    for c in chests:                                    # take it from the nearest chests first
        if need == 0:
            break
        for key, data, n in c.take({in_key}, need):
            need -= n
    for f in usable:
        n = give[id(f)]
        if n:
            f.add(Furnace.INPUT, in_key, n); moved += n
            print('  %5d %-22s chests -> furnace %-14s (now %d)' % (n, in_name, f.where(), f.count(Furnace.INPUT)))
    if left:
        print('  %5d %-22s stay in the chests (no room in the furnaces)' % (left, in_name))
    if not supply:
        print('        no %s in the chests' % in_name)

    # 3. fuel
    if a.fuel:
        coal_keys = lambda: {c.key(i) for c in chests for i in range(Chest.SLOTS) if c.key(i) and c.key(i)[0] == COAL_ID}
        for f in usable:
            todo = f.count(Furnace.INPUT)
            if not todo:
                continue
            fk = f.key(Furnace.FUEL)
            if fk is not None and fk[0] != COAL_ID:
                print('        furnace %-14s has %s as fuel, left alone' % (f.where(), items.name(*fk[:2])))
                continue
            want = min(64, math.ceil(todo / ITEMS_PER_COAL)) - f.count(Furnace.FUEL)
            if want <= 0:
                continue
            keys = {fk} if fk else coal_keys()
            if not keys:
                print('        no coal or charcoal in the chests for furnace %s' % f.where())
                continue
            if not fk:                                  # pick the coal kind there is most of
                keys = {max(keys, key=lambda k: sum(c.total({k}) for c in chests))}
            got = 0
            for c in chests:
                if got == want:
                    break
                for key, data, n in c.take(keys, want - got):
                    f.add(Furnace.FUEL, key, n); got += n
            if got:
                moved += got
                print('  %5d %-22s chests -> furnace %-14s fuel' % (got, items.name(*next(iter(keys))[:2]).replace('coal:1', 'charcoal'), f.where()))

    print('\n%d items to move' % moved)
    if not moved:
        return
    changed = {}
    for c in chests + furnaces:
        if c.changed:
            c.write()
            changed[(id(c.chunk[0]), c.chunk[1])] = c.chunk
    if not a.apply:
        print('dry run: nothing written. Add --apply to do it (close the world in-game first).')
        return
    for r, k, name, root in changed.values():
        w.mark(r, k, name, root)
    dst = w.backup()
    w.save()
    print('done: %d chunks updated. Backup of the old region files: %s' % (len(changed), dst))


if __name__ == '__main__':
    main()
