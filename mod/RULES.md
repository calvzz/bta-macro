# In-game macro rules (client mod)

The mod plays your character on a live world, in single player or on a server. It walks, looks, right-clicks
chests and furnaces, and clicks slots, just as you would. Nothing edits save files.

## Timing
- Every time it checks something (opens a chest, basket or furnace, or reads what is inside), it waits a
  random **0.5 to 5 seconds** before acting.
- Slot clicks are spaced out like a person's, not sent all at once.

## Chests
- **White dyed chests** hold the cobbled limestone. Limestone is taken from them.
- **Marble goes into any white chest**, including ones that also hold limestone.
- **Black dyed chests** hold the charcoal and charcoal blocks (and other fuel). Fuel is taken from them, and spare fuel goes back.

## Furnaces
- **Limestone fills the blast furnaces first** (that makes marble), then the rest goes to the regular furnaces
  (that makes limestone). Basalt only uses regular furnaces.
- A blast furnace gets **one stack** of cobbled limestone, up to 64, in its first input slot only. If its second
  input slot has anything in it, it is skipped, because it won't smelt that way.
- Blast furnace fuel: nether coal, olivine blocks, nether coal blocks, then olivine (the only things it burns),
  from any chest, black ones first. With none of those around, blast furnaces are skipped.
- Cobble is shared out evenly between the furnaces, up to 64 each, so they finish together.
- Skipped furnaces: one smelting something else; one with a different item, or a full stack, in its output.
- **Idle furnaces only** (nothing burning, nothing cooking): charcoal in the output slot is taken out and used
  as fuel for the limestone; wood (logs or planks) in the fuel slot is taken out and replaced with charcoal.
- That wood is smelted into more charcoal:
  - in a free **blast furnace fuelled with olivine**, if one is free and there is olivine;
  - otherwise in a furnace with nothing else to do, fuelled with charcoal, then planks, then, if there is
    nothing else, some of the logs themselves.
- Running furnaces are never touched.

## Trommels
- Takes everything a trommel can sift (sand, gravel, dirt, scorched and rich scorched dirt, mud, clay blocks,
  soul sand, brimsand, sulfur blocks) out of the chests, but not the black ones, and shares it out evenly over the
  trommels' 4 input slots, up to 64 each.
- Fuel comes from the black chests: just enough for what each trommel holds (2.5 s per item), using whichever
  fuel wastes the least. A fuel slot holding something else is left alone.
- What it sifts out goes into a chest the trommel faces, or onto the ground if there isn't one.

## Baskets
- Same priorities as before: closest and fullest first, then purest (only limestone, only lapis, ...).
- Dump baskets (one of everything) are skipped.

## Getting around
- It walks a path to each chest and furnace, going around anything in the way.
- **If something blocks the path and there is no way around it, it stops the macro and logs you off**: it
  disconnects from a server, or saves and quits to the title screen in single player.

## Stopping it
- Press K for the menu; it has a Stop button.
- Pressing a movement key, or taking damage, stops the macro at once.
