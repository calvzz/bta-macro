"""Find containers (tile entities) in a BTA world save and write changes back."""
import os, gzip, glob, shutil, time
from . import nbt
from .region import Region

CHEST_IDS = {'minecraft:chest', 'Chest'}
BASKET_IDS = {'minecraft:basket', 'Basket'}


class World:
    def __init__(self, path, dimension=0):
        self.path = path
        self.regdir = os.path.join(path, 'dimensions', str(dimension), 'region')
        if not os.path.isdir(self.regdir):                 # older layout
            self.regdir = os.path.join(path, 'region') if dimension == 0 else os.path.join(path, 'DIM%d' % dimension, 'region')
        if not os.path.isdir(self.regdir):
            raise SystemExit('no region folder found in %s' % path)
        self.regions = {}
        self.touched = set()

    def region(self, rx, rz):
        key = (rx, rz)
        if key not in self.regions:
            p = os.path.join(self.regdir, 'r.%d.%d.mcr' % key)
            self.regions[key] = Region(p) if os.path.exists(p) else None
        return self.regions[key]

    def chunks_near(self, x, z, radius):
        """Yield (region, local index, name, root, level) for chunks within radius blocks of x, z."""
        cx0, cx1 = int(x - radius) >> 4, int(x + radius) >> 4
        cz0, cz1 = int(z - radius) >> 4, int(z + radius) >> 4
        want = {(cx, cz) for cx in range(cx0, cx1 + 1) for cz in range(cz0, cz1 + 1)}
        for (rx, rz) in sorted({(cx >> 5, cz >> 5) for cx, cz in want}):
            r = self.region(rx, rz)
            if r is None:
                continue
            for k, name, root in r.chunks():
                lvl = nbt.get(root, 'Level', root)
                if (nbt.get(lvl, 'xPos'), nbt.get(lvl, 'zPos')) in want:
                    yield r, k, name, root, lvl

    def mark(self, r, k, name, root):
        self.touched.add((r, k, name, id(root)))
        r.write_chunk(k, name, root)

    def backup(self):
        """Copy the region files about to be changed into <world>/macro_backups/<time>/."""
        dst = os.path.join(self.path, 'macro_backups', time.strftime('%Y%m%d-%H%M%S'))
        os.makedirs(dst, exist_ok=True)
        for r in {t[0] for t in self.touched}:
            shutil.copy2(r.path, dst)
        return dst

    def save(self):
        for r in self.regions.values():
            if r is not None:
                r.save()


def player_position(path):
    """Singleplayer player position from level.dat (Data.Player.Pos), else the first players/*.dat."""
    cands = [os.path.join(path, 'level.dat')] + sorted(glob.glob(os.path.join(path, 'players', '*.dat')))
    for p in cands:
        try:
            _, root = nbt.loads(gzip.decompress(open(p, 'rb').read()))
        except Exception:
            continue
        d = nbt.get(root, 'Data', root)
        pl = nbt.get(d, 'Player', d)
        pos = nbt.get(pl, 'Pos')
        if pos and len(pos.values) == 3:
            return tuple(pos.values), p
    return None, None
