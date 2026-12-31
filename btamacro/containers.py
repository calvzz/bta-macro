"""Slot containers (chests, furnaces) read from and written back to tile entity NBT."""
import math
from . import nbt
from .nbt import Tag, List, BYTE, SHORT, INT, COMPOUND, LIST

ITEM_VERSION = 19135          # what BTA 8.0.1 writes in every item's "Version"


def item_key(d):
    """Identity of an item: id, damage/metadata and extra data (renamed, coloured, charges...)."""
    data = nbt.get(d, 'Data')
    return nbt.get(d, 'id', 0), nbt.get(d, 'Damage', 0), nbt.dumps(data) if data else b''


def new_stack(item_id, damage, count, slot, data=None):
    it = {'Slot': Tag(BYTE, slot), 'id': Tag(SHORT, item_id), 'Count': Tag(BYTE, count),
          'Damage': Tag(SHORT, damage), 'Expanded': Tag(BYTE, 1), 'Version': Tag(INT, ITEM_VERSION)}
    if data:
        it['Data'] = Tag(COMPOUND, data)
    return it


class SlotContainer:
    SLOTS = 27

    def __init__(self, te, chunk, here):
        self.te, self.chunk = te, chunk
        self.x, self.y, self.z = nbt.get(te, 'x'), nbt.get(te, 'y'), nbt.get(te, 'z')
        self.dist = math.dist((self.x + .5, self.y + .5, self.z + .5), here)
        self.slots = [None] * self.SLOTS
        self.extra = []
        for it in nbt.get(te, 'Items', List(COMPOUND, [])).values:
            s = nbt.get(it, 'Slot', 0) & 255
            if s < self.SLOTS and self.slots[s] is None:
                self.slots[s] = it
            else:
                self.extra.append(it)
        self.changed = False

    def where(self):
        return '%d %d %d' % (self.x, self.y, self.z)

    def distance_to(self, o):
        return math.dist((self.x, self.y, self.z), (o.x, o.y, o.z))

    def count(self, slot):
        s = self.slots[slot]
        return nbt.get(s, 'Count', 0) if s is not None else 0

    def key(self, slot):
        s = self.slots[slot]
        return item_key(s) if s is not None else None

    def add(self, slot, key, n, data=None):
        """Put n of key into one slot (which must be empty or hold key)."""
        s = self.slots[slot]
        if s is None:
            self.slots[slot] = new_stack(key[0], key[1], n, slot, data)
        else:
            s['Count'] = Tag(BYTE, nbt.get(s, 'Count') + n)
        self.changed = True

    def remove(self, slot, n):
        s = self.slots[slot]
        left = nbt.get(s, 'Count') - n
        if left > 0:
            s['Count'] = Tag(BYTE, left)
        else:
            self.slots[slot] = None
        self.changed = True

    def holds(self, key):
        return any(s is not None and item_key(s) == key for s in self.slots)

    def empty(self):
        return all(s is None for s in self.slots)

    def total(self, keys):
        return sum(self.count(i) for i in range(self.SLOTS) if self.key(i) in keys)

    def take(self, keys, n):
        """Take up to n items whose key is in keys, smallest stacks first. Returns [(key, data, count)]."""
        got = []
        order = sorted((i for i in range(self.SLOTS) if self.key(i) in keys), key=self.count)
        for i in order:
            if n == 0:
                break
            m = min(n, self.count(i))
            got.append((self.key(i), nbt.get(self.slots[i], 'Data'), m))
            self.remove(i, m); n -= m
        return got

    def put(self, key, count, limit, data=None, new_slots=True):
        """Add up to count of an item: top up matching stacks, then free slots. Returns how many went in."""
        moved = 0
        for i in range(self.SLOTS):
            if count == 0:
                break
            if self.key(i) == key:
                n = min(limit - self.count(i), count)
                if n > 0:
                    self.add(i, key, n); count -= n; moved += n
        if new_slots:
            for i in range(self.SLOTS):
                if count == 0:
                    break
                if self.slots[i] is None:
                    n = min(limit, count)
                    self.add(i, key, n, data); count -= n; moved += n
        return moved

    def write(self):
        for i, s in enumerate(self.slots):
            if s is not None:
                s['Slot'] = Tag(BYTE, i)
        self.te['Items'] = Tag(LIST, List(COMPOUND, [s for s in self.slots if s is not None] + self.extra))


class Chest(SlotContainer):
    SLOTS = 27


class Furnace(SlotContainer):
    SLOTS = 3
    INPUT, FUEL, OUTPUT = 0, 1, 2
