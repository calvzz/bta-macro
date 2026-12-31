# BTA macros

Python macros for **Better Than Adventure 8.0.1**. They work on your world save, so they need nothing installed in the game. Python 3.8 or newer is all you need, with no extra packages.

## In game: the client mod

The mod in [`mod/`](mod/README.md) plays your character on a live world: it walks to your chests and furnaces and
clicks the slots for you, in single player or on a server. Press **K** in game. The rules are in
[`mod/RULES.md`](mod/RULES.md).

The rest of this page is the older save-file version, which only works with the world closed.

## The easy way: the macro window

```
python bta_macros.py
```

1. Press a button: **Baskets → chests**, **Limestone → furnaces**, **Basalt → furnaces**, **Limestone → marble (blast furnaces)** or **Collect marble**.
2. Check the plan it shows, then press **Do it**.

It finds your world by itself: whichever BTA world you played most recently, in your `.minecraft` or in a Prism / MultiMC instance. Its name is shown at the top. On Linux it needs Tk (`sudo apt install python3-tk`); Windows and macOS Python already include it.

If it says **No single-player world found**:
- **On a server:** there's no save on your PC, so these Python macros can't work. Use the in-game mod instead.
- **Saves somewhere unusual:** press **Choose world folder...** and pick your world folder (the one with
  `level.dat`), your `saves` folder, or the game folder. It remembers your choice.

![The macro window](docs/window.png)

**Close the world before running a macro** (quit to the title screen, or exit the game). The game keeps the world in memory, so it would overwrite the changes when it saves.

## basket_to_chest

Empties the baskets near you into the chests near you.

```
python macros/basket_to_chest.py "<path to your world folder>"
```

This only prints the plan. To do it, add `--apply`:

```
python macros/basket_to_chest.py "<path to your world folder>" --apply
```

The world folder is the one with `level.dat` in it, e.g. `.minecraft/saves/My World` (with Prism or MultiMC it is inside the instance folder). It uses the position your player was saved at, and looks 16 blocks around you.

### Which baskets go first

1. **Dump baskets are skipped.** A dump basket holds lots of different things with no clear main one: 6 or more kinds, with the most common one under half the items.
2. **Consistent baskets go first.** A basket of only limestone or only lapis comes before a mixed one. So does one with mostly limestone and a few odd blocks. Baskets within 10% of each other count as equal.
3. **Then the closest, then the fullest.**

### Where the items go

Each kind of item in a basket is handled in turn, the biggest pile first:

1. **Chests that already have that item.** Their stacks are topped up, then their free slots are used.
2. **Empty chests, closest to the basket first.** This gives each kind its own chest.
3. **Any other chest with space, closest first.**

A few odd items (under 64, and not the basket's main item) skip step 2, so 5 stray dirt don't take a whole chest. Whatever doesn't fit stays in the basket. Items keep their damage, colour, name and other data.

### Example

```
baskets, in the order they will be emptied:
  28 70 28         5.7 blocks away    505 items,  2 kinds,  99% lapis lazuli
  18 70 18         8.5 blocks away    900 items,  1 kinds, 100% limestone
  24 70 18         6.0 blocks away     43 items,  2 kinds,  93% limestone
  20 70 25         4.2 blocks away     30 items, 10 kinds,  10% stone  DUMP, skipped

plan:
    500 lapis lazuli                 basket 28 70 28       -> chest 23 70 21
      5 dirt                         basket 28 70 28       -> chest 26 70 26
    900 limestone                    basket 18 70 18       -> chest 21 70 21
     40 limestone                    basket 24 70 18       -> chest 21 70 21
      3 tool pickaxe iron:12         basket 24 70 18       -> chest 23 70 21
```

### Options

| Option | What it does |
|---|---|
| `--apply` | Make the changes. Without it, nothing is written. |
| `--radius 24` | Search distance in blocks (default 16). |
| `--pos X Y Z` | Search around this point instead of your player. |
| `--dimension 1` | Use the Nether (default 0, the Overworld). |
| `--dump-kinds 6`, `--dump-purity 0.5` | What counts as a dump basket. |
| `--include-dumps` | Empty dump baskets too, after the others. |
| `--sort distance,content,purity` | Change the basket order. Use any of `purity`, `distance` and `content`. |
| `--no-mixed` | Only use chests that already have the item, or empty chests. |

### Backups and undo

Before writing, `--apply` copies every region file it is about to change into `<world>/macro_backups/<date-time>/`. To undo, close the world and copy those files back into `dimensions/0/region/`.

## chest_to_furnace

Takes cobbled limestone or cobbled basalt out of the chests near you and smelts it in the furnaces near you.

| `--material` | Smelts | In |
|---|---|---|
| `limestone` (default) | cobbled limestone → limestone | furnaces |
| `basalt` | cobbled basalt → basalt | furnaces |
| `marble` | cobbled limestone → marble | blast furnaces |

```
python macros/chest_to_furnace.py "<world folder>" --material marble --fuel --collect --store-in white
```

Add `--apply` to do it.

- **Shared out evenly.** Every furnace gets the same amount, so they all finish together. The input slot takes up to 64, and anything left stays in the chests. It takes from the nearest chests first.
- **`--fuel`** takes fuel from whichever chests have it, enough for what's in each furnace:
  - **Furnaces:** charcoal blocks first, then charcoal, then nether coal blocks, nether coal, coal, coal blocks. One charcoal block smelts exactly 64.
  - **Blast furnaces:** nether coal, then nether coal blocks. In BTA 8.0.1 blast furnaces burn only nether coal (and olivine). Charcoal and coal don't work in them. 4 nether coal smelt 64 marble.

  A fuel slot already holding something else is left alone.
- **Wood and charcoal** (furnace modes, with `--fuel`). Only furnaces that aren't running are touched, meaning nothing burning and nothing cooking; running furnaces are left alone.
  - Charcoal sitting in an idle furnace's output slot is taken out and used as fuel for the limestone or basalt before any from the chests.
  - Logs or planks in an idle furnace's fuel slot are taken out; that furnace gets charcoal instead.
  - The logs taken out are smelted into more charcoal:
    - **In a blast furnace first**, if one is free and there's olivine (or olivine blocks) in the chests to fuel it. It's twice as fast. The second input slot is kept empty, since logs plus ash would make scorched logs instead.
    - Otherwise in a furnace that isn't doing anything else, or one already smelting logs. It's fuelled with charcoal if there is any, then planks, and if there's nothing else, some of the logs themselves: about 2 of every 5.
  - Whatever is left over goes into chests. If the chests are full, nothing is changed at all, so nothing is ever lost.
- **`--collect`** first moves whatever is finished in the output slots into chests: ones that already hold it, then empty ones, then any.
- **`--collect-only`** only collects, and refills nothing. Use it once the smelting is done. It also says how much each furnace still has left to smelt.
- **`--store-in white`** puts collected items only into chests dyed that colour. Any of the 16 dye colours works (`light_blue`, ...). If there's no chest of that colour nearby, or they're full, the items stay in the furnace. Undyed chests don't count.
- **Skipped furnaces:**
  - a furnace smelting something else;
  - a furnace with a different item, or a full stack, in its output slot, which would stop it smelting. `--collect` clears this.

### How long it takes

Furnaces only smelt while you're playing near them. A furnace takes 10 seconds per block, so a full stack of 64 takes about 11 minutes. A blast furnace takes 5 seconds per block, so 64 marble takes about 5½ minutes. The plan shows the time for each furnace.

**Marble, start to finish:**

1. Quit to the title screen, then press **Limestone → marble (blast furnaces)** and **Do it**.
2. Load the world and stay near the blast furnaces for about 6 minutes.
3. Quit to the title screen, then press **Collect marble** and **Do it**. The marble goes into the white dyed chests.

Same options as above for `--radius`, `--pos` and `--dimension`.

## Layout

- `btamacro/`: shared code for macros.
  - `nbt.py` reads and writes NBT with BTA's own array tag types, unchanged byte for byte.
  - `region.py` reads and rewrites chunks in region files.
  - `world.py` finds containers and your saved position.
  - `items.py` + `items.tsv` hold all 647 BTA 8.0.1 items with names and stack sizes, dumped from the game (`tests/ItemDump.java`).
- `btamacro/containers.py`: chests and furnaces as slot lists (take, put, write back).
- `macros/`: one script per macro.
- `bta_macros.py`: the window with a button per macro.
- `tests/`: build test worlds, then check the result with BTA's own chest, basket and furnace code (`run_test.sh`, which needs a BTA 8.0.1 jar).

## How it was checked

- **NBT:** every chunk of a 38,734-chunk BTA world was read and written back byte for byte.
- **marble:** a test world with white and red dyed chests and blast furnaces: one empty, one with a full stack of marble waiting, one busy. Then the real BTA 8.0.1 server was run on that world. The blast furnaces smelted the cobble into marble with the nether coal the macro had put in them. The regular furnace smelted its limestone with the charcoal block it was given. **Collect marble** then put all the marble into the white chests and none into the red one.
- **chest_to_furnace:** run with limestone and with basalt on a test world with several furnaces: one empty, one already smelting cobble with coal, one busy with sand, one holding finished limestone, one burning planks, plus a blast furnace. BTA's own `TileEntityFurnace` loaded the result: every furnace was filled and fuelled as planned, and the busy ones were untouched.
- **basket_to_chest:** it was run on a test world built from a real BTA world. BTA's own `TileEntityChest` and `TileEntityBasket` code then loaded the result. Every item was where the plan said it would go, with damage values intact. Dump baskets and out-of-range chests were untouched, and only the chunk holding the containers changed.
