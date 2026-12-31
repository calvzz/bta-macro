# BTA Macros: the in-game mod

A client mod for **BTA 8.0.1** that plays your character. It walks to your chests and furnaces, opens them,
and clicks the slots like you would. It works in single player and on servers, and the server doesn't need it.
Some servers don't allow macros, so check the rules first.

![The macro menu](../docs/mod-menu.png)

## Install

The mod only loads in a **Fabric (Babric) BTA 8.0.1 instance**. The official BTA launcher, or a plain BTA
instance, ignores the `mods` folder: no Macros button, nothing in Controls, no "loaded" message.

**Easiest: import the ready-made instance** (BTA 8.0.1 + BTA's Fabric loader + this mod already in it):
1. In Prism Launcher (or MultiMC): **Add Instance → Import**, paste this link and press OK:
   <https://github.com/calvzz/bta-macro/raw/main/mod/dist/BTA-8.0.1-Macros-instance.zip>
2. Launch **BTA 8.0.1 Macros**. Prism downloads BTA and the loader the first time.
3. To keep your worlds, copy your `saves` folder into this instance (right-click it → Folder → `.minecraft`).

**Or into your own Fabric BTA instance:** download
<https://github.com/calvzz/bta-macro/raw/main/mod/dist/bta-macro-1.0.1.jar> (that link gives the file itself)
and put it in the instance's `mods` folder.

The instance files are from Turnip Labs' <https://github.com/Turnip-Labs/bta-fabric-instance-repo>.

In game, chat says "BTA Macros loaded". Open the menu either way:
- the **Macros** button above your inventory (press E), or
- the key, **K** by default. Change it in **Options > Controls > BTA Macros > Open BTA Macros menu**.

![The Macros button above the inventory](../docs/mod-inventory-button.png)

## Using it

Open the menu and pick a macro:

| Button | What it does |
|---|---|
| Baskets -> chests | Empties the baskets near you into the chests near you. |
| Limestone -> furnaces | Cobbled limestone from the white chests: the blast furnaces first (marble), then the furnaces. |
| Basalt -> furnaces | Cobbled basalt from the chests into the furnaces. |
| Limestone -> marble (blast furnaces) | Cobbled limestone from the white chests into the blast furnaces, fuelled with nether coal or olivine blocks. |
| Collect marble -> white chests | Takes the finished marble out of the blast furnaces and puts it in the white chests. |
| Sand, gravel, dirt... -> trommels | Everything a trommel can sift, from the chests into the trommels, with fuel from the black chests. |

The menu also has these settings:
- **Fuel:** whether to fuel the furnaces. Fuel comes from the black chests, plus nether coal or olivine from any chest for blast furnaces.
- **Collect:** take finished items out first.
- **Radius:** 8, 16, 24 or 32 blocks.
- **Stop.**

Progress shows in chat. **Pressing a movement key, or taking damage, stops the macro at once.**

All the rules are in [RULES.md](RULES.md). In short:
- **Chests:** white chests hold the cobbled limestone and get the marble; black chests hold the charcoal.
- **Furnaces:** only idle furnaces have their wood swapped out for charcoal.
- **Baskets:** dump baskets are skipped.
- **Timing:** it waits a random 0.5 to 5 seconds every time it checks inside something.
- **Blocked paths:** if something blocks the way and there's no way around it, it logs you off.

Furnaces only smelt while you're nearby: about 10 seconds per block in a furnace, and 5 seconds in a blast
furnace. A stack of marble takes about 5½ minutes, so run **Limestone -> marble**, wait nearby, then run **Collect marble**.

## What was tested

- **Live tests:** the macros ran against a real BTA 8.0.1 server, with the real 8.0.1 client in a virtual
  screen, and their results were read back from the server's saved world.
  - **Marble:** it walked around a wall, looked in both blast furnaces and the white and black chests, and put
    64 cobbled limestone and 4 nether coal into each. The server then smelted marble.
  - **Limestone:** it took 6 charcoal and 10 planks out of the idle furnaces and shared 40 cobbled limestone as
    14, 13 and 13. It fuelled each furnace with 2 of that charcoal, and the planks went into a plain chest. The
    furnaces then smelted limestone.
  - **Blocked path:** with the furnaces walled off, it said so in chat and logged off, and the server showed the disconnect.
  - **Baskets:** it skipped the dump basket and moved 200 lapis and 5 limestone from the pure basket into a chest.
  - **Menu:** K opens the menu.
  - **Trommels:** it put 50 sand and 15 gravel into each of two trommels, fuelled each with 3 charcoal, and returned the
    rest of the charcoal to the black chest. Both trommels were burning and sifting.
  - **Limestone, blast furnaces first:** with olivine blocks and no nether coal in the black chest, it put 64 cobbled
    limestone and 4 olivine blocks into each blast furnace, and the other 40 into the three furnaces. Both blast
    furnaces made marble.
- **Real loader:** the jar was also run through BTA's own Fabric loader (`0.18.4-bta.11`), the same one a
  Turnip Labs BTA instance uses. On joining a world, chat says "BTA Macros loaded. Press K for the menu."
  A single quick tap of K opens the menu, and clicking **Limestone -> marble** filled both blast furnaces,
  which then made marble.

If there's no "BTA Macros loaded" message, no Macros button in the inventory and no BTA Macros entry in
Controls, the mod isn't being loaded. Check that the
instance is a Fabric (Babric) one and that the jar is in its `mods` folder.

## Building

`./build.sh` compiles it with plain `javac`. It needs the BTA client jar, a Fabric loader jar and a
sponge-mixin jar for compiling; see the top of the script.
