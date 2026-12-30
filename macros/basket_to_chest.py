#!/usr/bin/env python3
"""Basket to chest: empty the baskets near you into the chests near you (BTA 8.0.1).

Works on the world save, so close the world first (quit to the title screen or exit the game),
run this, then load the world again.

Which baskets go first:
  1. Dump baskets are skipped: a basket holding many different things with no clear main one
     (by default 6 or more kinds, and the most common kind under half of the items).
  2. The rest are ordered by how consistent they are: a basket that is all limestone, or limestone
     with a few odd blocks in it, goes before a mixed one. Baskets within 10% of each other count as equal.
  3. Then by distance from you (closest first), then by how full they are (fullest first).
  --sort changes this order.

Where items go, for each kind of item in a basket (largest pile first):
  1. Chests that already hold that item: top up its stacks, then use free slots in those chests.
  2. Empty chests, closest to the basket first, so each kind gets a chest of its own.
  3. Any other chest with free slots, closest first (use --no-mixed to skip this step).
  A few odd items (under 64, and not the basket's main item) try step 3 before step 2,
  so 5 stray dirt don't take up a whole empty chest.
Whatever does not fit stays in the basket.

Without --apply it only prints the plan. With --apply it first copies the region files it is about
to change into <world>/macro_backups/<date-time>/.
"""
import argparse, math, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from btamacro import nbt, items
from btamacro.nbt import Tag, List, BYTE, SHORT, INT, COMPOUND, LIST
from btamacro.world import World, CHEST_IDS, BASKET_IDS, player_position

CHEST_SLOTS = 27
ITEM_VERSION = 19135          # what BTA 8.0.1 writes in every item's "Version"


def item_key(d):
    """Identity of an item: id, damage/metadata and extra data (renamed, coloured, charges...)."""
    data = nbt.get(d, 'Data')
    blob = nbt.dumps(data) if data else b''
    return nbt.get(d, 'id', 0), nbt.get(d, 'Damage', 0), blob


class Container:
    def __init__(self, te, chunk, pos_from):
        self.te, self.chunk = te, chunk
        self.x, self.y, self.z = nbt.get(te, 'x'), nbt.get(te, 'y'), nbt.get(te, 'z')
        self.dist = math.dist((self.x + .5, self.y + .5, self.z + .5), pos_from)
        self.changed = False

    def where(self):
        return '%d %d %d' % (self.x, self.y, self.z)

    def distance_to(self, o):
        return math.dist((self.x, self.y, self.z), (o.x, o.y, o.z))


class Basket(Container):
    def __init__(self, te, chunk, pos_from):
        super().__init__(te, chunk, pos_from)
        self.entries = []          # [entry dict, count]
        for e in nbt.get(te, 'Items', List(COMPOUND, [])).values:
            self.entries.append([e, nbt.get(e, 'Count', 0)])

    def counts(self):
        c = {}
        for e, n in self.entries:
            k = item_key(e)
            c[k] = c.get(k, 0) + n
        return c

    @property
    def total(self):
        return sum(n for _, n in self.entries)

    @property
    def kinds(self):
        return len(self.counts())

    @property
    def purity(self):
        c = self.counts()
        return max(c.values()) / sum(c.values()) if c and sum(c.values()) else 0

    def main_item(self):
        c = self.counts()
        if not c:
            return '-'
        k = max(c, key=c.get)
        return items.name(k[0], k[1])

    def write(self):
        vals = []
        for e, n in self.entries:
            if n > 0:
                e['Count'] = Tag(SHORT, n)
                vals.append(e)
        self.te['Items'] = Tag(LIST, List(COMPOUND, vals))
        self.changed = True


class Chest(Container):
    def __init__(self, te, chunk, pos_from):
        super().__init__(te, chunk, pos_from)
        self.slots = [None] * CHEST_SLOTS
        self.extra = []            # items in slots past 27 (should not happen); kept untouched
        for it in nbt.get(te, 'Items', List(COMPOUND, [])).values:
            s = nbt.get(it, 'Slot', 0) & 255
            if s < CHEST_SLOTS and self.slots[s] is None:
                self.slots[s] = it
            else:
                self.extra.append(it)

    def holds(self, key):
        return any(s is not None and item_key(s) == key for s in self.slots)

    def empty(self):
        return all(s is None for s in self.slots)

    def free_slots(self):
        return [i for i, s in enumerate(self.slots) if s is None]

    def put(self, entry, key, count, limit, new_slots=True):
        """Add up to count of an item; returns how many went in."""
        moved = 0
        for s in self.slots:                         # top up existing stacks first
            if count == 0:
                break
            if s is not None and item_key(s) == key:
                room = limit - nbt.get(s, 'Count', 0)
                if room > 0:
                    n = min(room, count)
                    s['Count'] = Tag(BYTE, nbt.get(s, 'Count') + n)
                    count -= n; moved += n
        if new_slots:
            for i in self.free_slots():
                if count == 0:
                    break
                n = min(limit, count)
                it = {'Slot': Tag(BYTE, i), 'id': Tag(SHORT, nbt.get(entry, 'id')), 'Count': Tag(BYTE, n),
                      'Damage': Tag(SHORT, nbt.get(entry, 'Damage', 0)), 'Expanded': Tag(BYTE, 1),
                      'Version': Tag(INT, ITEM_VERSION)}
                data = nbt.get(entry, 'Data')
                if data:
                    it['Data'] = Tag(COMPOUND, data)
                self.slots[i] = it
                count -= n; moved += n
        if moved:
            self.changed = True
        return moved

    def write(self):
        vals = [s for s in self.slots if s is not None] + self.extra
        self.te['Items'] = Tag(LIST, List(COMPOUND, vals))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('world', help='path to the world folder (the one with level.dat)')
    ap.add_argument('--pos', nargs=3, type=float, metavar=('X', 'Y', 'Z'), help='centre of the search (default: where your player is saved)')
    ap.add_argument('--radius', type=float, default=16, help='how far from you to look, in blocks (default 16)')
    ap.add_argument('--dimension', type=int, default=0, help='0 overworld, 1 nether (default 0)')
    ap.add_argument('--dump-kinds', type=int, default=6, help='a basket with at least this many kinds of item... (default 6)')
    ap.add_argument('--dump-purity', type=float, default=0.5, help='...and its main item under this share is a dump basket (default 0.5)')
    ap.add_argument('--include-dumps', action='store_true', help='empty dump baskets too (last)')
    ap.add_argument('--sort', default='purity,distance,content', help='basket order, any of purity, distance, content (default purity,distance,content)')
    ap.add_argument('--no-mixed', action='store_true', help='only use chests that already hold the item, or empty chests')
    ap.add_argument('--apply', action='store_true', help='write the changes (otherwise just print the plan)')
    a = ap.parse_args()

    if a.pos:
        here = tuple(a.pos)
    else:
        here, src = player_position(a.world)
        if here is None:
            sys.exit('could not find your player position in the save; pass --pos X Y Z')
        print('your saved position: %.1f %.1f %.1f' % here)

    w = World(a.world, a.dimension)
    baskets, chests, chunk_of = [], [], {}
    for r, k, name, root, lvl in w.chunks_near(here[0], here[2], a.radius):
        for te in nbt.get(lvl, 'TileEntities', List(COMPOUND, [])).values:
            tid = nbt.get(te, 'id', '')
            if tid in BASKET_IDS or tid in CHEST_IDS:
                c = (Basket if tid in BASKET_IDS else Chest)(te, (r, k, name, root), here)
                if c.dist <= a.radius:
                    (baskets if isinstance(c, Basket) else chests).append(c)

    print('found %d baskets and %d chests within %g blocks' % (len(baskets), len(chests), a.radius))
    if not baskets or not chests:
        return

    def is_dump(b):
        return b.kinds >= a.dump_kinds and b.purity < a.dump_purity
    keys = {'purity': lambda b: -round(b.purity * 10), 'distance': lambda b: b.dist, 'content': lambda b: -b.total}
    order = [keys[s.strip()] for s in a.sort.split(',') if s.strip()]
    full = [b for b in baskets if b.total > 0]
    todo = sorted([b for b in full if not is_dump(b)], key=lambda b: [f(b) for f in order])
    dumps = sorted([b for b in full if is_dump(b)], key=lambda b: [f(b) for f in order])

    print('\nbaskets, in the order they will be emptied:')
    for b in todo + dumps:
        tag = '' if b in todo else ('  DUMP (emptied last)' if a.include_dumps else '  DUMP, skipped')
        print('  %-14s %5.1f blocks away  %5d items, %2d kinds, %3d%% %s%s' % (
            b.where(), b.dist, b.total, b.kinds, round(b.purity * 100), b.main_item(), tag))
    if a.include_dumps:
        todo += dumps

    moved_total = 0
    print('\nplan:')
    for b in todo:
        before = b.total
        piles = sorted(b.entries, key=lambda en: -en[1])
        main = piles[0] if piles else None
        for en in piles:
            entry, count = en
            if count <= 0:
                continue
            key = item_key(entry); limit = max(1, items.stack_limit(key[0]))
            label = items.name(key[0], key[1])
            near = sorted(chests, key=lambda c: c.distance_to(b))
            matching = [c for c in near if c.holds(key)]
            empty = [c for c in near if c.empty()]
            mixed = [] if a.no_mixed else [c for c in near if not c.empty() and not c.holds(key)]
            stray = en is not main and count < 64          # a few odd items: don't give them a chest of their own
            steps = [(c, True) for c in matching + (mixed + empty if stray else empty + mixed)]
            for c, new in steps:
                if en[1] == 0:
                    break
                n = c.put(entry, key, en[1], limit, new)
                if n:
                    en[1] -= n; moved_total += n
                    print('  %5d %-28s basket %-14s -> chest %s' % (n, label, b.where(), c.where()))
            if en[1]:
                print('  %5d %-28s stays in basket %s (no room)' % (en[1], label, b.where()))
        if b.total != before:
            b.write()

    print('\n%d items to move' % moved_total)
    if not moved_total:
        return
    changed = {}
    for c in todo + chests:
        if c.changed:
            if isinstance(c, Chest):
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
