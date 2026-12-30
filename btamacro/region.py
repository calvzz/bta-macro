"""Read and rewrite chunks in McRegion (.mcr) / Anvil-style region files, as BTA 8 uses."""
import os, struct, zlib, gzip, time
from . import nbt

SECTOR = 4096


class Region:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            self.data = bytearray(f.read())
        if len(self.data) < 2 * SECTOR:
            self.data.extend(b'\0' * (2 * SECTOR - len(self.data)))
        self.dirty = False

    def _loc(self, k):
        off = int.from_bytes(self.data[4 * k:4 * k + 3], 'big')
        return off, self.data[4 * k + 3]

    def chunks(self):
        """Yield (local index, root name, root dict) for every chunk in the file."""
        for k in range(1024):
            off, cnt = self._loc(k)
            if off == 0:
                continue
            p = off * SECTOR
            ln = struct.unpack_from('>i', self.data, p)[0]
            comp = self.data[p + 4]
            raw = bytes(self.data[p + 5:p + 4 + ln])
            raw = zlib.decompress(raw) if comp == 2 else gzip.decompress(raw) if comp == 1 else raw
            name, root = nbt.loads(raw)
            yield k, name, root

    def write_chunk(self, k, name, root):
        body = zlib.compress(nbt.dumps(root, name))
        blob = struct.pack('>i', len(body) + 1) + b'\x02' + body
        need = (len(blob) + SECTOR - 1) // SECTOR
        off, cnt = self._loc(k)
        if not (off and need <= cnt):            # does not fit where it was: append at the end of the file
            off = (len(self.data) + SECTOR - 1) // SECTOR
            self.data.extend(b'\0' * (off * SECTOR - len(self.data)))
            cnt = need
        p = off * SECTOR
        end = p + cnt * SECTOR
        if len(self.data) < end:
            self.data.extend(b'\0' * (end - len(self.data)))
        self.data[p:end] = blob + b'\0' * (cnt * SECTOR - len(blob))
        self.data[4 * k:4 * k + 4] = off.to_bytes(3, 'big') + bytes([cnt])
        self.data[SECTOR + 4 * k:SECTOR + 4 * k + 4] = struct.pack('>I', int(time.time()))
        self.dirty = True

    def save(self):
        if self.dirty:
            tmp = self.path + '.tmp'
            with open(tmp, 'wb') as f:
                f.write(self.data)
            os.replace(tmp, self.path)
            self.dirty = False
