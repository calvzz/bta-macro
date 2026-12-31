#!/usr/bin/env python3
"""Chest to furnace: take cobbled limestone or cobbled basalt out of the chests near you and smelt it
in the furnaces near you (BTA 8.0.1).

  --material limestone   cobbled limestone -> limestone, in furnaces (the default)
  --material basalt      cobbled basalt -> basalt, in furnaces
  --material marble      cobbled limestone -> marble, in blast furnaces

The cobble is shared out evenly, so every furnace finishes at the same time; the nearest furnaces
get the odd extra ones. Each input slot holds up to 64. Skipped furnaces:
  - one smelting something else;
  - one whose output slot has something else in it, which would stop it smelting (--collect clears that).
Limestone and basalt only use furnaces, and marble only uses blast furnaces.

  --fuel      fuel the furnaces from whichever chests have fuel, enough for what is in them:
                furnaces:       charcoal blocks, then charcoal, then nether coal blocks, nether coal, coal, coal blocks
                blast furnaces: nether coal, olivine blocks, nether coal blocks, then olivine (the only things they burn)
              A fuel slot holding something else is left alone.
  --collect   first take whatever is finished out of the output slots and put it in chests.
  --collect-only   only do that; don't refill anything. Use it once the smelting is done.
  --store-in COLOUR   put collected items only in chests dyed this colour (e.g. white).

Smelting only happens while you are playing near the furnaces: about 10 s per block in a furnace
and 5 s in a blast furnace, so a full stack of 64 takes about 11 or 5 minutes.

Close the world first (quit to the title screen), run this, then load the world again.
Without --apply it only prints the plan. With --apply it first copies the region files it is about
to change into <world>/macro_backups/<date-time>/.
"""
import argparse, math, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt, items
from btamacro.nbt import List, COMPOUND
from btamacro.containers import Chest, SlotContainer
from btamacro.world import World, CHEST_IDS, COLOURS, chest_colour, player_position


class Furnace(SlotContainer):
    SLOTS = 3
    INPUT, FUEL, OUTPUT = 0, 1, 2
    OTHER_INPUTS = ()
    COOK = 200                      # ticks per item
    KIND = 'furnace'
    FUELS = [                       # (id, damage) -> burn ticks, in the order they are used
        ((440, 0), 12800),          # charcoal block
        ((16391, 1), 1600),         # charcoal
        ((436, 0), 25600),          # nether coal block
        ((16488, 0), 6400),         # nether coal
        ((16391, 0), 1600),         # coal
        ((430, 0), 12800),          # coal block
    ]


class BlastFurnace(Furnace):
    SLOTS = 4
    INPUT, FUEL, OUTPUT = 0, 2, 3
    OTHER_INPUTS = (1,)             # a one-ingredient recipe needs the second input slot empty
    COOK = 100
    KIND = 'blast furnace'
    FUELS = [((16488, 0), 1600), ((439, 0), 1600), ((436, 0), 12800), ((16513, 0), 200)]   # nether coal, olivine block, nether coal block, olivine


MATERIALS = {   # name: (input (id, damage), output (id, damage), furnace class, tile entity ids)
    'limestone': ((13, 0), (3, 0), Furnace, {'minecraft:furnace', 'Furnace'}),
    'basalt': ((12, 0), (2, 0), Furnace, {'minecraft:furnace', 'Furnace'}),
    'marble': ((13, 0), (5, 0), BlastFurnace, {'minecraft:furnace_blast'}),
}
CHARCOAL = (16391, 1, b'')
LOGS = {280, 281, 282, 283, 284, 285, 286, 287, 1072}     # oak, pine, birch, cherry, eucalyptus, mossy oak, thorn, palm, scorched
PLANKS = {50, 51}                                         # planks, painted planks
WOOD_BURN = 300                                           # a log or a plank burns for 300 ticks (1.5 items)


def is_wood(key):
    return key is not None and (key[0] in LOGS or key[0] in PLANKS)


def idle(f):
    """True if the furnace isn't running: nothing burning and nothing cooking."""
    return not (nbt.get(f.te, 'BurnTime', 0) or 0) and not (nbt.get(f.te, 'CookTime', 0) or 0)


class Pool:
    """Wood and charcoal taken out of idle furnaces, waiting to be used. Acts like a chest for taking."""
    def __init__(self):
        self.items = {}                                   # key -> [count, data]

    def add(self, key, n, data):
        self.items.setdefault(key, [0, data])[0] += n

    def total(self, keys):
        return sum(v[0] for k, v in self.items.items() if k in keys)

    def take(self, keys, n):
        out = []
        for k in [k for k in self.items if k in keys]:
            m = min(n, self.items[k][0])
            if m:
                self.items[k][0] -= m; n -= m
                out.append((k, self.items[k][1], m))
        return out


FUEL_NAMES = {(440, 0): 'charcoal block', (16391, 1): 'charcoal', (436, 0): 'nether coal block',
              (16488, 0): 'nether coal', (16391, 0): 'coal', (430, 0): 'coal block'}


def iname(key):
    return FUEL_NAMES.get(tuple(key[:2])) or items.name(key[0], key[1])


def store(chests, key, n, data, near_to):
    """Put n of key into chests: ones that hold it, then empty ones, then any. Returns ([(chest, count)], left)."""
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


def mins(ticks):
    m = ticks / 20 / 60
    return 'about %d min' % round(m) if m >= 1.5 else 'about %d s' % round(ticks / 20)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('world', help='path to the world folder (the one with level.dat)')
    ap.add_argument('--material', choices=sorted(MATERIALS), default='limestone')
    ap.add_argument('--pos', nargs=3, type=float, metavar=('X', 'Y', 'Z'), help='centre of the search (default: where your player is saved)')
    ap.add_argument('--radius', type=float, default=16, help='how far from you to look, in blocks (default 16)')
    ap.add_argument('--dimension', type=int, default=0, help='0 overworld, 1 nether (default 0)')
    ap.add_argument('--fuel', action='store_true', help='also fuel the furnaces from the chests')
    ap.add_argument('--collect', action='store_true', help='first move finished items out of the furnaces into chests')
    ap.add_argument('--collect-only', action='store_true', help='only collect finished items; refill nothing')
    ap.add_argument('--store-in', metavar='COLOUR', choices=COLOURS + [c.replace(' ', '_') for c in COLOURS],
                    help='put collected items only in chests dyed this colour (e.g. white)')
    ap.add_argument('--apply', action='store_true', help='write the changes (otherwise just print the plan)')
    a = ap.parse_args(argv)
    if a.collect_only:
        a.collect = True
    colour = a.store_in.replace('_', ' ') if a.store_in else None

    (in_id, in_dmg), (out_id, out_dmg), F, furnace_ids = MATERIALS[a.material]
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
    chests, furnaces, blasts = [], [], []
    want_blasts = F is Furnace and a.fuel and not a.collect_only    # spare blast furnaces can turn wood into charcoal
    for r, k, name, root, lvl in w.chunks_near(here[0], here[2], a.radius):
        for te in nbt.get(lvl, 'TileEntities', List(COMPOUND, [])).values:
            tid = nbt.get(te, 'id', '')
            cls = Chest if tid in CHEST_IDS else F if tid in furnace_ids else \
                BlastFurnace if want_blasts and tid == 'minecraft:furnace_blast' else None
            if cls:
                c = cls(te, (r, k, name, root), here)
                if c.dist <= a.radius:
                    if cls is Chest:
                        c.colour = chest_colour(lvl, c.x, c.y, c.z)
                        chests.append(c)
                    elif cls is not F:
                        blasts.append(c)
                    else:
                        furnaces.append(c)
    chests.sort(key=lambda c: c.dist); furnaces.sort(key=lambda f: f.dist); blasts.sort(key=lambda f: f.dist)
    supply = sum(c.total({in_key}) for c in chests)
    print('found %d chests (%d %s in them) and %d %ss within %g blocks' % (len(chests), supply, in_name, len(furnaces), F.KIND, a.radius))
    if colour:
        print('%d of the chests are dyed %s' % (sum(1 for c in chests if c.colour == colour), colour))
    if not furnaces:
        return
    print('\nplan:')
    moved = 0

    # 0. wood and charcoal out of idle furnaces: charcoal to fuel the limestone, wood to make more charcoal
    pool = Pool()
    wood_mode = a.fuel and not a.collect_only and F is Furnace
    if wood_mode:
        for f in furnaces + blasts:
            if not idle(f):
                continue
            ok, fk = f.key(type(f).OUTPUT), f.key(type(f).FUEL)
            if ok == CHARCOAL:
                n = f.count(type(f).OUTPUT); pool.add(ok, n, nbt.get(f.slots[type(f).OUTPUT], 'Data')); f.remove(type(f).OUTPUT, n)
                print('  %5d %-22s out of %s %-14s (finished charcoal, to use as fuel)' % (n, 'charcoal', type(f).KIND, f.where()))
            if type(f) is F and is_wood(fk):
                n = f.count(F.FUEL); pool.add(fk, n, nbt.get(f.slots[F.FUEL], 'Data')); f.remove(F.FUEL, n)
                print('  %5d %-22s out of %s %-14s fuel slot (wood, to make charcoal)' % (n, iname(fk), F.KIND, f.where()))

    # 1. collect finished items
    if a.collect:
        targets = [c for c in chests if c.colour == colour] if colour else chests
        for f in furnaces:
            ok = f.key(F.OUTPUT)
            if ok is None:
                if a.collect_only and f.count(F.INPUT):
                    print('        %s %-14s still has %d %s to smelt (%s)' % (F.KIND, f.where(), f.count(F.INPUT), items.name(*f.key(F.INPUT)[:2]), mins(f.count(F.INPUT) * F.COOK)))
                continue
            n, nm = f.count(F.OUTPUT), items.name(*ok[:2])
            placed, left = store(targets, ok, n, nbt.get(f.slots[F.OUTPUT], 'Data'), f)
            for c, m in placed:
                print('  %5d %-22s %s %-14s -> %schest %s' % (m, nm, F.KIND, f.where(), (colour + ' ') if colour else '', c.where()))
            if n - left:
                f.remove(F.OUTPUT, n - left); moved += n - left
            if left:
                why = 'no %s chest nearby' % colour if colour and not targets else 'chests full'
                print('  %5d %-22s stays in %s %s (%s)' % (left, nm, F.KIND, f.where(), why))
            if a.collect_only and f.count(F.INPUT):
                print('        %s %-14s still has %d %s to smelt (%s)' % (F.KIND, f.where(), f.count(F.INPUT), items.name(*f.key(F.INPUT)[:2]), mins(f.count(F.INPUT) * F.COOK)))

    usable = []
    if not a.collect_only:
        # 2. share the cobble out evenly
        for f in furnaces:
            ik, ok = f.key(F.INPUT), f.key(F.OUTPUT)
            if ik not in (None, in_key) or any(f.key(s) is not None for s in F.OTHER_INPUTS):
                busy = ik if ik not in (None, in_key) else f.key(F.OTHER_INPUTS[0])
                print('        %s %-14s is busy with %s, skipped' % (F.KIND, f.where(), items.name(*busy[:2])))
            elif ok not in (None, out_key):
                print('        %s %-14s has %s in its output slot, skipped (use --collect)' % (F.KIND, f.where(), items.name(*ok[:2])))
            elif ok == out_key and f.count(F.OUTPUT) >= 64:
                print('        %s %-14s output slot is full, skipped (use --collect)' % (F.KIND, f.where()))
            else:
                usable.append(f)
        give = {id(f): 0 for f in usable}
        left = supply
        while left:
            room = [f for f in usable if f.count(F.INPUT) + give[id(f)] < 64]
            if not room:
                break
            f = min(room, key=lambda f: (f.count(F.INPUT) + give[id(f)], f.dist))
            give[id(f)] += 1; left -= 1
        need = supply - left
        for c in chests:                                # nearest chests first
            if need == 0:
                break
            for key, data, n in c.take({in_key}, need):
                need -= n
        for f in usable:
            n = give[id(f)]
            if n:
                f.add(F.INPUT, in_key, n); moved += n
                print('  %5d %-22s chests -> %s %-14s (now %d, done in %s)' % (n, in_name, F.KIND, f.where(), f.count(F.INPUT), mins(f.count(F.INPUT) * F.COOK)))
        if left:
            print('  %5d %-22s stay in the chests (no room in the %ss)' % (left, in_name, F.KIND))
        if not supply:
            print('        no %s in the chests' % in_name)

    # 3. fuel, from whichever chests have it, in the preferred order
    if a.fuel and not a.collect_only:
        burn = {(k[0], k[1]): t for k, t in F.FUELS}
        for f in usable:
            todo = f.count(F.INPUT)
            if not todo:
                continue
            fk = f.key(F.FUEL)
            if fk is not None and (fk[0], fk[1]) not in burn:
                print('        %s %-14s has %s as fuel, left alone' % (F.KIND, f.where(), iname(fk)))
                continue
            have = f.count(F.FUEL) * burn[(fk[0], fk[1])] if fk else 0
            have += nbt.get(f.te, 'BurnTime', 0) or 0
            need_ticks = todo * F.COOK - have
            if need_ticks <= 0:
                continue
            kinds = [(k, t) for k, t in F.FUELS if fk is None or (fk[0], fk[1]) == k]
            kinds.sort(key=lambda kt: not pool.total({kt[0] + (b'',)}))    # charcoal out of the furnaces first
            got = 0
            for (fid, fdmg), t in kinds:
                key = (fid, fdmg, b'')
                sources = [pool] + chests
                avail = sum(c.total({key}) for c in sources)
                if not avail:
                    continue
                want = min(64 - f.count(F.FUEL), math.ceil(need_ticks / t), avail)
                src = set()
                for c in sources:
                    if got == want:
                        break
                    for k2, data, n in c.take({key}, want - got):
                        f.add(F.FUEL, key, n, data); got += n; src.add('furnaces' if c is pool else 'chests')
                if got:
                    moved += got
                    print('  %5d %-22s %s -> %s %-14s fuel' % (got, iname(key), ' + '.join(sorted(src)), F.KIND, f.where()))
                    break
            if not got:
                print('        no %s fuel in the chests for %s %s' % ('nether coal or olivine' if F is BlastFurnace else 'charcoal or coal', F.KIND, f.where()))

    # 4. the wood taken out makes more charcoal, in furnaces with nothing else to do.
    #    Fuel for that: charcoal if there is any, otherwise planks, otherwise some of the logs themselves.
    if wood_mode:
        OLIVINE = [((439, 0, b''), 1600), ((16513, 0, b''), 200)]        # olivine block, olivine
        for lk in [k for k in pool.items if k[0] in LOGS]:
            for f in blasts:                    # blast furnaces first, if there is olivine for them (twice as fast)
                B = BlastFurnace
                logs = pool.items[lk][0]
                ik, ok, fk = f.key(B.INPUT), f.key(B.OUTPUT), f.key(B.FUEL)
                if not logs or ik not in (None, lk) or f.key(1) is not None or ok not in (None, CHARCOAL) or f.count(B.OUTPUT) >= 64:
                    continue
                opts = [(k, t) for k, t in OLIVINE if (fk is None or fk == k) and sum(c.total({k}) for c in chests)]
                if not opts:
                    continue
                n = min(logs, 64 - f.count(B.INPUT))
                if n <= 0:
                    continue
                pool.take({lk}, n); f.add(B.INPUT, lk, n, pool.items[lk][1]); moved += n
                print('  %5d %-22s -> %s %-14s to make charcoal (done in %s)' % (n, iname(lk), B.KIND, f.where(), mins(f.count(B.INPUT) * B.COOK)))
                have = (nbt.get(f.te, 'BurnTime', 0) or 0) + (f.count(B.FUEL) * dict(OLIVINE)[fk] if fk else 0)
                for key, t in opts:
                    want = min(max(0, math.ceil((f.count(B.INPUT) * B.COOK - have) / t)), 64 - f.count(B.FUEL))
                    got = 0
                    for c in chests:
                        if got >= want:
                            break
                        for k2, data, m in c.take({key}, want - got):
                            f.add(B.FUEL, key, m, data); got += m
                    if got:
                        moved += got; have += got * t
                        print('  %5d %-22s chests -> %s %-14s fuel for the charcoal' % (got, iname(key), B.KIND, f.where()))
                    if have >= f.count(B.INPUT) * B.COOK:
                        break
        charcoal_keys = {(440, 0, b''): 12800, CHARCOAL: 1600}
        for lk in [k for k in pool.items if k[0] in LOGS]:
            for f in furnaces:
                logs = pool.items[lk][0]
                ik, ok, fk = f.key(F.INPUT), f.key(F.OUTPUT), f.key(F.FUEL)
                if not logs or ik not in (None, lk) or ok not in (None, CHARCOAL) or f.count(F.OUTPUT) >= 64 or f in usable and f.count(F.INPUT):
                    continue
                if fk is not None and fk not in charcoal_keys and not is_wood(fk):
                    continue
                n = min(logs, 64 - f.count(F.INPUT))
                if n <= 0:
                    continue
                sources = [pool] + chests
                # fuel that is already there, or charcoal, or planks; if none, burn some of the logs (1 log cooks 1.5)
                have = (nbt.get(f.te, 'BurnTime', 0) or 0)
                if fk:
                    have += f.count(F.FUEL) * charcoal_keys.get(fk, WOOD_BURN)
                fuel_plan = None
                for key, t in list(charcoal_keys.items()) + [(k, WOOD_BURN) for k in pool.items if k[0] in PLANKS]:
                    if fk is not None and fk != key:
                        continue
                    avail = sum(c.total({key}) for c in ([pool] if is_wood(key) else sources))
                    if avail:
                        fuel_plan = (key, t, avail); break
                if fuel_plan is None and (fk is None or fk == lk):
                    burn_logs = 0
                    while burn_logs < n and have + burn_logs * WOOD_BURN < (n - burn_logs + f.count(F.INPUT)) * F.COOK:
                        burn_logs += 1
                    n -= burn_logs
                    if burn_logs:
                        pool.take({lk}, burn_logs); f.add(F.FUEL, lk, burn_logs, pool.items[lk][1]); moved += burn_logs
                        print('  %5d %-22s -> %s %-14s fuel (no charcoal, so the wood fuels itself)' % (burn_logs, iname(lk), F.KIND, f.where()))
                if n <= 0:
                    continue
                pool.take({lk}, n); f.add(F.INPUT, lk, n, pool.items[lk][1]); moved += n
                print('  %5d %-22s -> %s %-14s to make charcoal (done in %s)' % (n, iname(lk), F.KIND, f.where(), mins(f.count(F.INPUT) * F.COOK)))
                if fuel_plan:
                    key, t, avail = fuel_plan
                    want = min(max(0, math.ceil((f.count(F.INPUT) * F.COOK - have) / t)), 64 - f.count(F.FUEL), avail)
                    got, src = 0, set()
                    for c in ([pool] if is_wood(key) else sources):
                        if got == want:
                            break
                        for k2, data, m in c.take({key}, want - got):
                            f.add(F.FUEL, key, m, data); got += m; src.add('furnaces' if c is pool else 'chests')
                    if got:
                        moved += got
                        print('  %5d %-22s %s -> %s %-14s fuel for the charcoal' % (got, iname(key), ' + '.join(sorted(src)), F.KIND, f.where()))

        # furnaces already holding logs but with no fuel: spare planks (or charcoal) from the pool
        for f in furnaces:
            ik = f.key(F.INPUT)
            if ik is None or ik[0] not in LOGS or f.key(F.FUEL) is not None or (nbt.get(f.te, 'BurnTime', 0) or 0):
                continue
            for key in sorted((k for k in pool.items if pool.items[k][0] and (k[0] in PLANKS or k == CHARCOAL)), key=lambda k: k == CHARCOAL):
                t = 1600 if key == CHARCOAL else WOOD_BURN
                want = min(math.ceil(f.count(F.INPUT) * F.COOK / t), 64)
                got = sum(m for k2, data, m in pool.take({key}, want))
                if got:
                    f.add(F.FUEL, key, got, pool.items[key][1]); moved += got
                    print('  %5d %-22s furnaces -> %s %-14s fuel for its logs' % (got, iname(key), F.KIND, f.where()))
                    break

    # 5. anything left over from the furnaces goes into chests; nothing is ever dropped
    for key, (n, data) in list(pool.items.items()):
        if n:
            placed, left = store(chests, key, n, data, furnaces[0])
            for c, m in placed:
                print('  %5d %-22s -> chest %s (left over)' % (m, iname(key), c.where()))
                moved += m
            if left:
                sys.exit('%d %s taken out of the furnaces would have nowhere to go (chests full). Nothing changed.' % (left, iname(key)))

    print('\n%d items to move' % moved)
    if not moved:
        return
    changed = {}
    for c in chests + furnaces + blasts:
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
