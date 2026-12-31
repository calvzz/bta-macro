#!/usr/bin/env python3
"""BTA macros: a small window with a button for each macro.

Each button first shows what it would do. Press "Do it" to carry it out.
Close the world in BTA first (quit to the title screen).
"""
import json, os, subprocess, sys, threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(os.path.expanduser('~'), '.bta_macro.json')

MACROS = [   # button label, script, fixed arguments, uses furnace options
    ('Baskets \u2192 chests', 'basket_to_chest.py', [], False),
    ('Limestone \u2192 furnaces', 'chest_to_furnace.py', ['--material', 'limestone'], True),
    ('Basalt \u2192 furnaces', 'chest_to_furnace.py', ['--material', 'basalt'], True),
]


def guess_saves():
    for p in (os.path.join(os.environ.get('APPDATA', ''), '.minecraft', 'saves'),
              os.path.expanduser('~/Library/Application Support/minecraft/saves'),
              os.path.expanduser('~/.minecraft/saves')):
        if os.path.isdir(p):
            return p
    return os.path.expanduser('~')


class App:
    def __init__(self, root):
        self.root = root
        root.title('BTA macros')
        self.s = self.load()
        self.pending = None

        f = ttk.Frame(root, padding=10); f.pack(fill='both', expand=True)
        ttk.Label(f, text='World folder (the one with level.dat):').grid(row=0, column=0, columnspan=3, sticky='w')
        self.world = tk.StringVar(value=self.s.get('world', ''))
        ttk.Entry(f, textvariable=self.world, width=70).grid(row=1, column=0, columnspan=2, sticky='we')
        ttk.Button(f, text='Browse\u2026', command=self.browse).grid(row=1, column=2, padx=(6, 0))

        o = ttk.Frame(f); o.grid(row=2, column=0, columnspan=3, sticky='w', pady=8)
        ttk.Label(o, text='Search radius:').pack(side='left')
        self.radius = tk.StringVar(value=str(self.s.get('radius', 16)))
        ttk.Spinbox(o, from_=4, to=128, width=5, textvariable=self.radius).pack(side='left', padx=(4, 16))
        self.fuel = tk.BooleanVar(value=self.s.get('fuel', True))
        ttk.Checkbutton(o, text='Add coal to furnaces', variable=self.fuel).pack(side='left', padx=(0, 16))
        self.collect = tk.BooleanVar(value=self.s.get('collect', True))
        ttk.Checkbutton(o, text='Collect finished items from furnaces first', variable=self.collect).pack(side='left')

        b = ttk.Frame(f); b.grid(row=3, column=0, columnspan=3, sticky='w')
        self.buttons = []
        for label, script, args, furn in MACROS:
            btn = ttk.Button(b, text=label, command=lambda m=(label, script, args, furn): self.preview(m))
            btn.pack(side='left', padx=(0, 8)); self.buttons.append(btn)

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
        self.s.update(world=self.world.get(), radius=self.radius.get(), fuel=self.fuel.get(), collect=self.collect.get())
        try:
            json.dump(self.s, open(SETTINGS, 'w'))
        except OSError:
            pass

    def browse(self):
        d = filedialog.askdirectory(initialdir=self.world.get() or guess_saves(), title='Pick your world folder')
        if d:
            self.world.set(d)

    def command(self, m, apply):
        label, script, args, furn = m
        cmd = [sys.executable, os.path.join(HERE, 'macros', script), self.world.get(), '--radius', self.radius.get()] + args
        if furn and self.fuel.get():
            cmd.append('--fuel')
        if furn and self.collect.get():
            cmd.append('--collect')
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
        w = self.world.get()
        if not os.path.isfile(os.path.join(w, 'level.dat')):
            messagebox.showerror('BTA macros', 'Pick your world folder first: the one with level.dat in it.')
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
