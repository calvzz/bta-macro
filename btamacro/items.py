"""BTA 8.0.1 item table (id, translation key, max stack size), dumped from the game's own Item registry."""
import os

_T = {}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'items.tsv'), encoding='utf-8') as f:
    for line in f:
        p = line.rstrip('\n').split('\t')
        if len(p) >= 3 and p[0].isdigit():
            _T[int(p[0])] = (p[1], int(p[2] or 64))


def stack_limit(item_id):
    return _T.get(item_id, ('', 64))[1]


DYES = ['ink sac', 'red dye', 'green dye', 'cocoa beans', 'lapis lazuli', 'purple dye', 'cyan dye', 'light grey dye',
        'grey dye', 'pink dye', 'lime dye', 'yellow dye', 'light blue dye', 'magenta dye', 'orange dye', 'bone meal']


def name(item_id, damage=0):
    key = _T.get(item_id, ('id %d' % item_id,))[0]
    if key == 'item.dye' and 0 <= damage < 16:
        return DYES[damage]
    for pre in ('tile.', 'item.'):
        if key.startswith(pre):
            key = key[len(pre):]
    n = key.replace('.', ' ')
    return n + (':%d' % damage if damage else '')
