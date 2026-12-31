#!/usr/bin/env python3
"""BTA macros: a small window with a button for each macro.

Each button first shows what it would do. Press "Do it" to carry it out.
Close the world in BTA first (quit to the title screen).
"""
import json, os, subprocess, sys, threading
import tkinter as tk
from tkinter import messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(os.path.expanduser('~'), '.bta_macro.json')

MACROS = [   # button label, script, fixed arguments, kind ('' / 'furnace' / 'marble' / 'collect')
    ('Baskets \u2192 chests', 'basket_to_chest.py', [], ''),
    ('Limestone \u2192 furnaces', 'chest_to_furnace.py', ['--material', 'limestone'], 'furnace'),
    ('Basalt \u2192 furnaces', 'chest_to_furnace.py', ['--material', 'basalt'], 'furnace'),
    ('Limestone \u2192 marble (blast furnaces)', 'chest_to_furnace.py', ['--material', 'marble'], 'marble'),
    ('Collect marble', 'chest_to_furnace.py', ['--material', 'marble', '--collect-only'], 'collect'),
]
COLOURS = ['any chest', 'white', 'orange', 'magenta', 'light blue', 'yellow', 'lime', 'pink', 'grey',
           'light grey', 'cyan', 'purple', 'blue', 'brown', 'green', 'red', 'black']


def saves_folders():
    """Every saves folder BTA might use: plain .minecraft, and Prism / MultiMC / PolyMC / ATLauncher instances."""
    home, appdata = os.path.expanduser('~'), os.environ.get('APPDATA', '')
    roots = [os.path.join(appdata, '.minecraft'), os.path.join(home, 'Library', 'Application Support', 'minecraft'),
             os.path.join(home, '.minecraft')]
    launchers = [os.path.join(appdata, n) for n in ('PrismLauncher', 'MultiMC', 'PolyMC', 'ATLauncher')] + \
                [os.path.join(home, '.local', 'share', n) for n in ('PrismLauncher', 'multimc', 'PolyMC')] + \
                [os.path.join(home, 'Library', 'Application Support', n) for n in ('PrismLauncher', 'MultiMC', 'PolyMC')] + \
                [os.path.join(home, n) for n in ('MultiMC', 'PrismLauncher')]
    for l in launchers:
        inst = os.path.join(l, 'instances')
        if os.path.isdir(inst):
            for i in os.listdir(inst):
                roots += [os.path.join(inst, i, '.minecraft'), os.path.join(inst, i, 'minecraft')]
    found = [os.path.join(r, 'saves') for r in roots if os.path.isdir(os.path.join(r, 'saves'))]
    return found or search_saves()


SKIP = {'node_modules', '.git', 'Packages', 'Temp', 'tmp', 'cache', 'Cache', 'assets', 'libraries', 'versions',
        'Windows', 'Program Files', 'Program Files (x86)', '$Recycle.Bin', 'AppData'}


def search_saves(max_depth=5):
    """Look wider for a 'saves' folder with a world in it, for launchers that keep the game somewhere else."""
    home = os.path.expanduser('~')
    bases = [os.environ.get('APPDATA', ''), os.environ.get('LOCALAPPDATA', ''), home]
    out = []
    for base in bases:
        if not base or not os.path.isdir(base):
            continue
        start = base.rstrip(os.sep).count(os.sep)
        for d, subs, _ in os.walk(base):
            depth = d.rstrip(os.sep).count(os.sep) - start
            if os.path.basename(d) == 'saves':
                if any(os.path.isfile(os.path.join(d, w, 'level.dat')) for w in os.listdir(d)):
                    out.append(d)
                subs[:] = []
                continue
            subs[:] = [x for x in subs if x not in SKIP and not (depth > 0 and x.startswith('.') and x != '.minecraft')] if depth < max_depth else []
    return sorted(set(out))


def current_world(chosen=None):
    """The world you are playing (or played last): the one whose save files changed most recently.
    chosen: a world folder or saves folder you picked yourself, used first."""
    if chosen and os.path.isfile(os.path.join(chosen, 'level.dat')):
        return chosen
    best, when = None, 0
    for saves in ([chosen] if chosen and os.path.isdir(chosen) else []) or saves_folders():
        for name in os.listdir(saves):
            w = os.path.join(saves, name)
            if not os.path.isfile(os.path.join(w, 'level.dat')):
                continue
            t = max(os.path.getmtime(os.path.join(w, f)) for f in ('level.dat', 'session.lock') if os.path.exists(os.path.join(w, f)))
            if t > when:
                best, when = w, t
    return best


class App:
    def __init__(self, root):
        self.root = root
        root.title('BTA macros')
        self.s = self.load()
        self.pending = None

        f = ttk.Frame(root, padding=10); f.pack(fill='both', expand=True)
        self.world_label = ttk.Label(f, text='')
        self.world_label.grid(row=1, column=0, columnspan=3, sticky='w')
        self.find_world()
        ttk.Button(f, text='Choose world folder...', command=self.choose_world).grid(row=0, column=2, sticky='e')

        o = ttk.Frame(f); o.grid(row=2, column=0, columnspan=3, sticky='w', pady=8)
        ttk.Label(o, text='Search radius:').pack(side='left')
        self.radius = tk.StringVar(value=str(self.s.get('radius', 16)))
        ttk.Spinbox(o, from_=4, to=128, width=5, textvariable=self.radius).pack(side='left', padx=(4, 16))
        self.fuel = tk.BooleanVar(value=self.s.get('fuel', True))
        ttk.Checkbutton(o, text='Add fuel (charcoal / nether coal; swap wood for charcoal)', variable=self.fuel).pack(side='left', padx=(0, 16))
        self.collect = tk.BooleanVar(value=self.s.get('collect', True))
        ttk.Checkbutton(o, text='Collect finished items from furnaces first', variable=self.collect).pack(side='left')
        o2 = ttk.Frame(f); o2.grid(row=0, column=0, columnspan=2, sticky='w')
        ttk.Label(o2, text='Marble goes in:').pack(side='left')
        self.marble_chest = tk.StringVar(value=self.s.get('marble_chest', 'white'))
        ttk.Combobox(o2, textvariable=self.marble_chest, values=COLOURS, state='readonly', width=11).pack(side='left', padx=4)
        ttk.Label(o2, text='dyed chests').pack(side='left')

        b = ttk.Frame(f); b.grid(row=3, column=0, columnspan=3, sticky='w')
        self.buttons = []
        for i, m in enumerate(MACROS):
            btn = ttk.Button(b, text=m[0], command=lambda m=m: self.preview(m))
            btn.grid(row=i // 3, column=i % 3, sticky='we', padx=(0, 8), pady=2); self.buttons.append(btn)

        self.out = tk.Text(f, width=100, height=24, font=('Courier', 10), wrap='none')
        self.out.grid(row=4, column=0, columnspan=3, sticky='nsew', pady=8)
        f.rowconfigure(4, weight=1); f.columnconfigure(0, weight=1)

        bottom = ttk.Frame(f); bottom.grid(row=5, column=0, columnspan=3, sticky='we')
        self.status = ttk.Label(bottom, text='Close the world in BTA first (quit to the title screen), then pick a macro.')
        self.status.pack(side='left')
        self.go = ttk.Button(bottom, text='Do it', state='disabled', command=self.apply)
        self.go.pack(side='right')

    def load(self):
        try:
            return json.load(open(SETTINGS))
        except Exception:
            return {}

    def save(self):
        self.s.update(radius=self.radius.get(), fuel=self.fuel.get(), collect=self.collect.get(),
                      marble_chest=self.marble_chest.get())
        try:
            json.dump(self.s, open(SETTINGS, 'w'))
        except OSError:
            pass

    def find_world(self):
        """Use the world you are in: BTA_WORLD if set (for testing), otherwise the most recently played one."""
        self.world = os.environ.get('BTA_WORLD') or current_world(self.s.get('world_dir'))
        self.world_label.config(text='World: %s   (%s)' % (os.path.basename(self.world), os.path.dirname(self.world)) if self.world else
                                'No single-player world found. Press "Choose world folder..." and pick it.\n'
                                'On a server there is no save on your PC: use the in-game mod (Macros button in your inventory).')
        return self.world

    def choose_world(self):
        from tkinter import filedialog
        d = filedialog.askdirectory(title='Pick your world folder (the one with level.dat), or your saves folder')
        if not d:
            return
        d = os.path.normpath(d)
        if not os.path.isfile(os.path.join(d, 'level.dat')) and os.path.basename(d) != 'saves' and os.path.isdir(os.path.join(d, 'saves')):
            d = os.path.join(d, 'saves')   # picked the game folder: use its saves
        self.s['world_dir'] = d
        self.save()
        if not self.find_world():
            messagebox.showwarning('BTA macros', 'There is no world (a folder with level.dat) in\n%s' % d)

    def command(self, m, apply):
        label, script, args, kind = m
        cmd = [sys.executable, os.path.join(HERE, 'macros', script), self.world, '--radius', self.radius.get()] + args
        if kind in ('furnace', 'marble') and self.fuel.get():
            cmd.append('--fuel')
        if kind in ('furnace', 'marble') and self.collect.get():
            cmd.append('--collect')
        if kind in ('marble', 'collect') and self.marble_chest.get() != 'any chest':
            cmd += ['--store-in', self.marble_chest.get().replace(' ', '_')]
        if apply:
            cmd.append('--apply')
        return cmd

    def run(self, cmd, done):
        def work():
            p = subprocess.run(cmd, capture_output=True, text=True)
            self.root.after(0, done, p.returncode, p.stdout + p.stderr)
        threading.Thread(target=work, daemon=True).start()

    def busy(self, on):
        for b in self.buttons:
            b.config(state='disabled' if on else 'normal')
        self.go.config(state='disabled')

    def show(self, text):
        self.out.delete('1.0', 'end'); self.out.insert('end', text)

    def preview(self, m):
        if not self.find_world():
            return
        self.save(); self.busy(True)
        self.status.config(text='Working out "%s"\u2026' % m[0])

        def done(code, text):
            text = text.replace('dry run: nothing written. Add --apply to do it (close the world in-game first).', 'Nothing has been changed yet.')
            self.busy(False); self.show(text)
            if code == 0 and 'items to move' in text and not text.rstrip().endswith('0 items to move') \
                    and '\n0 items to move' not in text:
                self.pending = m
                self.go.config(state='normal')
                self.status.config(text='This is only the plan. Press "Do it" to carry it out.')
            else:
                self.pending = None
                self.status.config(text='Nothing to do.' if code == 0 else 'Something went wrong (see above).')
        self.run(self.command(m, False), done)

    def apply(self):
        m = self.pending
        if not m or not messagebox.askyesno('BTA macros', 'Is the world closed in BTA?\n\n"%s" will now change your save (a backup is made first).' % m[0]):
            return
        self.busy(True); self.status.config(text='Doing "%s"\u2026' % m[0])

        def done(code, text):
            self.busy(False); self.show(text); self.pending = None
            self.status.config(text='Done. Load the world again in BTA.' if code == 0 else 'Something went wrong (see above).')
        self.run(self.command(m, True), done)


if __name__ == '__main__':
    root = tk.Tk()
    App(root)
    root.mainloop()
