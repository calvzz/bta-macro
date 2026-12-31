package btamacro;

import java.util.*;

/**
 * Works out what to move, with the same rules as the save-file macros:
 *  - white chests hold the cobbled limestone, and marble goes into any white chest;
 *  - black chests hold the charcoal (and the other furnace fuel);
 *  - cobble is shared out evenly, up to 64 per furnace;
 *  - only idle furnaces have their charcoal output and wood fuel taken out; the charcoal fuels the limestone,
 *    the wood is smelted into more charcoal (blast furnace with olivine first, otherwise a free furnace,
 *    fuelled with charcoal, then planks, then some of the logs themselves).
 */
public final class Planner {
	public enum Mode { LIMESTONE, BASALT, MARBLE, COLLECT_MARBLE }

	public static final class Move {
		public final Box box; public final int slot; public final Key key; public final int count;
		Move(Box box, int slot, Key key, int count) { this.box = box; this.slot = slot; this.key = key; this.count = count; }
	}

	public final List<Move> takeOut = new ArrayList<>();                 // whole slots emptied into the inventory
	public final Map<Box, Map<Key, Integer>> pickups = new LinkedHashMap<>(); // taken from chests
	public final List<Move> deliveries = new ArrayList<>();               // put into furnace slots
	public final List<String> notes = new ArrayList<>();
	public final Map<Key, Integer> pool = new LinkedHashMap<>();         // what takeOut puts in the inventory

	public static final Object[][] FURNACE_FUELS = {   // key, burn ticks, in order of use
		{Ids.CHARCOAL_BLOCK, 12800}, {Ids.CHARCOAL, 1600}, {Ids.NETHER_COAL_BLOCK, 25600},
		{Ids.NETHER_COAL, 6400}, {Ids.COAL, 1600}, {Ids.COAL_BLOCK, 12800}};
	public static final Object[][] BLAST_FUELS = {{Ids.NETHER_COAL, 1600}, {Ids.NETHER_COAL_BLOCK, 12800}};
	static final Object[][] OLIVINE_FUELS = {{Ids.OLIVINE_BLOCK, 1600}, {Ids.OLIVINE, 200}};

	private final List<Box> chests;
	private int freeSlots;

	public Planner(Mode mode, List<Box> furnaces, List<Box> blasts, List<Box> chests, boolean fuel, boolean collect, int freeSlots) {
		this.chests = chests;
		this.freeSlots = freeSlots;
		boolean marble = mode == Mode.MARBLE || mode == Mode.COLLECT_MARBLE;
		Key in = mode == Mode.BASALT ? Ids.COBBLE_BASALT : Ids.COBBLE_LIMESTONE;
		Key out = marble ? Ids.MARBLE : mode == Mode.BASALT ? Ids.BASALT : Ids.LIMESTONE;
		List<Box> white = colour(Ids.WHITE), black = colour(Ids.BLACK);
		boolean woodMode = fuel && mode != Mode.COLLECT_MARBLE && !marble;
		Set<Box> emptiedOutput = new HashSet<>();

		// 0. charcoal out of idle furnaces' output slots, wood out of idle furnaces' fuel slots
		if (woodMode) {
			List<Box> all = new ArrayList<>(furnaces); all.addAll(blasts);
			for (Box f : all) {
				if (!f.idle) continue;
				if (Ids.CHARCOAL.equals(f.key(f.output()))) {
					takeOut(f, f.output(), "finished charcoal, to use as fuel"); emptiedOutput.add(f);
				}
				if (f.type == Box.Type.FURNACE && Ids.isWood(f.key(f.fuel()))) takeOut(f, f.fuel(), "wood, to make charcoal");
			}
		}

		// 1. collect finished items
		if (collect || mode == Mode.COLLECT_MARBLE) {
			for (Box f : furnaces) {
				Key ok = f.key(f.output());
				if (ok == null || emptiedOutput.contains(f)) continue;
				if (marble && white.isEmpty()) { notes.add(f.count(f.output()) + " " + ok + " stays in " + f.name() + " (no white chest nearby)"); continue; }
				takeOut(f, f.output(), "finished, goes into a " + (Ids.MARBLE.equals(ok) ? "white " : "") + "chest");
			}
		}
		if (mode == Mode.COLLECT_MARBLE) {
			for (Box f : furnaces)
				if (f.count(f.input()) > 0) notes.add(f.name() + " still has " + f.count(f.input()) + " " + f.key(f.input()) + " to smelt (" + mins(f.count(f.input()) * f.cookTicks()) + ")");
			return;
		}

		// 2. share the cobble out evenly
		List<Box> sources = new ArrayList<>(mode == Mode.BASALT ? notColour(Ids.BLACK) : white);
		List<Box> usable = new ArrayList<>();
		for (Box f : furnaces) {
			Key ik = f.key(f.input()), ok = f.key(f.output());
			Key second = f.type == Box.Type.BLAST ? f.key(1) : null;
			if ((ik != null && !ik.equals(in)) || second != null) { notes.add(f.name() + " is busy with " + (second != null ? second : ik) + ", skipped"); continue; }
			if (ok != null && !ok.equals(out)) { notes.add(f.name() + " has " + ok + " in its output slot, skipped"); continue; }
			if (ok != null && f.count(f.output()) >= 64) { notes.add(f.name() + " output slot is full, skipped"); continue; }
			usable.add(f);
		}
		int supply = 0; for (Box c : sources) supply += c.total(in);
		int poolStacks = 0; for (int n : pool.values()) poolStacks += (n + 63) / 64;
		int carry = Math.max(0, (this.freeSlots - poolStacks - 4) * 64);   // keep 4 slots for fuel
		if (supply > carry) { notes.add("only carrying " + carry + " " + in + " this round (inventory space)"); supply = carry; }
		Map<Box, Integer> give = new HashMap<>();
		int left = supply;
		while (left > 0) {
			Box best = null;
			for (Box f : usable) {
				int have = f.count(f.input()) + give.getOrDefault(f, 0);
				if (have >= 64) continue;
				if (best == null || have < best.count(best.input()) + give.getOrDefault(best, 0)) best = f;
			}
			if (best == null) break;
			give.merge(best, 1, Integer::sum); left--;
		}
		int need = supply - left;
		takeFrom(sources, in, need);
		for (Box f : usable) {
			int n = give.getOrDefault(f, 0);
			if (n > 0) {
				deliveries.add(new Move(f, f.input(), in, n));
				f.set(f.input(), in, f.count(f.input()) + n);
				notes.add(n + " " + in + " -> " + f.name() + " (done in " + mins(f.count(f.input()) * f.cookTicks()) + ")");
			}
		}
		if (supply == 0) notes.add("no " + in + " in the " + (mode == Mode.BASALT ? "" : "white ") + "chests");

		// 3. fuel
		if (fuel) {
			boolean blastMode = marble;
			Object[][] fuels = blastMode ? BLAST_FUELS : FURNACE_FUELS;
			List<Box> fuelChests = new ArrayList<>(black);
			if (blastMode) for (Box c : chests) if (!fuelChests.contains(c)) fuelChests.add(c);   // nether coal from any chest
			for (Box f : usable) {
				int todo = f.count(f.input());
				if (todo == 0) continue;
				Key fk = f.key(f.fuel());
				if (fk != null && burn(fuels, fk) == 0) { notes.add(f.name() + " has " + fk + " as fuel, left alone"); continue; }
				int needTicks = todo * f.cookTicks() - (fk != null ? f.count(f.fuel()) * burn(fuels, fk) : 0);
				if (needTicks <= 0) continue;
				List<Object[]> kinds = new ArrayList<>();
				for (Object[] o : fuels) if (fk == null || fk.equals(o[0])) kinds.add(o);
				kinds.sort(Comparator.comparing(o -> pool.getOrDefault((Key) o[0], 0) == 0));   // charcoal out of the furnaces first
				boolean got = false;
				for (Object[] o : kinds) {
					Key k = (Key) o[0]; int t = (Integer) o[1];
					int want = Math.min(64 - f.count(f.fuel()), (needTicks + t - 1) / t);
					int fromPool = Math.min(want, pool.getOrDefault(k, 0));
					int fromChests = takeFrom(fuelChests, k, want - fromPool);
					int n = fromPool + fromChests;
					if (n == 0) continue;
					if (fromPool > 0) pool.merge(k, -fromPool, Integer::sum);
					deliveries.add(new Move(f, f.fuel(), k, n));
					f.set(f.fuel(), k, f.count(f.fuel()) + n);
					notes.add(n + " " + k + " -> " + f.name() + " as fuel");
					got = true; break;
				}
				if (!got) notes.add("no " + (blastMode ? "nether coal" : "charcoal or coal") + " for " + f.name());
			}
		}

		// 4. the wood taken out makes more charcoal
		if (woodMode) {
			for (Key lk : new ArrayList<>(pool.keySet())) {
				if (!Ids.isLog(lk)) continue;
				for (Box b : blasts) {                       // blast furnaces with olivine first
					int logs = pool.getOrDefault(lk, 0);
					if (logs == 0) break;
					Key ik = b.key(b.input()), ok = b.key(b.output()), fk = b.key(b.fuel());
					if ((ik != null && !ik.equals(lk)) || b.key(1) != null || (ok != null && !ok.equals(Ids.CHARCOAL)) || b.count(b.output()) >= 64) continue;
					Object[] opt = null;
					for (Object[] o : OLIVINE_FUELS) if ((fk == null || fk.equals(o[0])) && available(chests, (Key) o[0]) > 0) { opt = o; break; }
					if (opt == null) continue;
					int n = Math.min(logs, 64 - b.count(b.input()));
					if (n <= 0) continue;
					pool.merge(lk, -n, Integer::sum);
					deliveries.add(new Move(b, b.input(), lk, n)); b.set(b.input(), lk, b.count(b.input()) + n);
					notes.add(n + " logs -> " + b.name() + " to make charcoal (" + mins(b.count(b.input()) * b.cookTicks()) + ")");
					int t = (Integer) opt[1];
					int have = fk != null ? b.count(b.fuel()) * t : 0;
					int want = Math.min(64 - b.count(b.fuel()), Math.max(0, (b.count(b.input()) * b.cookTicks() - have + t - 1) / t));
					int got = takeFrom(chests, (Key) opt[0], want);
					if (got > 0) { deliveries.add(new Move(b, b.fuel(), (Key) opt[0], got)); b.set(b.fuel(), (Key) opt[0], b.count(b.fuel()) + got); notes.add(got + " " + opt[0] + " -> " + b.name() + " as fuel"); }
				}
				for (Box f : furnaces) {                     // then a furnace with nothing else to do
					int logs = pool.getOrDefault(lk, 0);
					if (logs == 0) break;
					Key ik = f.key(f.input()), ok = f.key(f.output()), fk = f.key(f.fuel());
					if ((ik != null && !ik.equals(lk)) || (ok != null && !ok.equals(Ids.CHARCOAL)) || f.count(f.output()) >= 64) continue;
					if (fk != null && !Ids.CHARCOAL.equals(fk) && !Ids.CHARCOAL_BLOCK.equals(fk) && !Ids.isWood(fk)) continue;
					int n = Math.min(logs, 64 - f.count(f.input()));
					if (n <= 0) continue;
					Key fuelKey = null; int t = 0;
					for (Object[] o : new Object[][]{{Ids.CHARCOAL_BLOCK, 12800}, {Ids.CHARCOAL, 1600}}) {
						Key k = (Key) o[0];
						if ((fk == null || fk.equals(k)) && (pool.getOrDefault(k, 0) > 0 || available(black, k) > 0)) { fuelKey = k; t = (Integer) o[1]; break; }
					}
					if (fuelKey == null) for (Key pk : pool.keySet()) if (Ids.isPlank(pk) && pool.get(pk) > 0 && (fk == null || fk.equals(pk))) { fuelKey = pk; t = Ids.WOOD_BURN; break; }
					int have = fk != null ? f.count(f.fuel()) * (Ids.isWood(fk) ? Ids.WOOD_BURN : fk.equals(Ids.CHARCOAL_BLOCK) ? 12800 : 1600) : 0;
					if (fuelKey == null && (fk == null || fk.equals(lk))) {   // no charcoal and no planks: the wood fuels itself
						int burnLogs = 0;
						while (burnLogs < n && have + burnLogs * Ids.WOOD_BURN < (n - burnLogs + f.count(f.input())) * f.cookTicks()) burnLogs++;
						n -= burnLogs;
						if (burnLogs > 0) {
							pool.merge(lk, -burnLogs, Integer::sum);
							deliveries.add(new Move(f, f.fuel(), lk, burnLogs)); f.set(f.fuel(), lk, f.count(f.fuel()) + burnLogs);
							notes.add(burnLogs + " logs -> " + f.name() + " as fuel (no charcoal, so the wood fuels itself)");
							have += burnLogs * Ids.WOOD_BURN;
						}
					}
					if (n <= 0) continue;
					pool.merge(lk, -n, Integer::sum);
					deliveries.add(new Move(f, f.input(), lk, n)); f.set(f.input(), lk, f.count(f.input()) + n);
					notes.add(n + " logs -> " + f.name() + " to make charcoal (" + mins(f.count(f.input()) * f.cookTicks()) + ")");
					if (fuelKey != null) {
						int want = Math.min(64 - f.count(f.fuel()), Math.max(0, (f.count(f.input()) * f.cookTicks() - have + t - 1) / t));
						int fromPool = Math.min(want, pool.getOrDefault(fuelKey, 0));
						int got = fromPool + (Ids.isWood(fuelKey) ? 0 : takeFrom(black, fuelKey, want - fromPool));
						if (fromPool > 0) pool.merge(fuelKey, -fromPool, Integer::sum);
						if (got > 0) { deliveries.add(new Move(f, f.fuel(), fuelKey, got)); f.set(f.fuel(), fuelKey, f.count(f.fuel()) + got); notes.add(got + " " + fuelKey + " -> " + f.name() + " as fuel for the charcoal"); }
					}
				}
			}
			// furnaces already holding logs but with no fuel get spare planks (or charcoal)
			for (Box f : furnaces) {
				Key ik = f.key(f.input());
				if (ik == null || !Ids.isLog(ik) || f.key(f.fuel()) != null || !f.idle && f.count(f.input()) == 0) continue;
				for (Key pk : new ArrayList<>(pool.keySet())) {
					if (pool.get(pk) <= 0 || !(Ids.isPlank(pk) || pk.equals(Ids.CHARCOAL))) continue;
					int t = pk.equals(Ids.CHARCOAL) ? 1600 : Ids.WOOD_BURN;
					int n = Math.min(pool.get(pk), Math.min(64, (f.count(f.input()) * f.cookTicks() + t - 1) / t));
					pool.merge(pk, -n, Integer::sum);
					deliveries.add(new Move(f, f.fuel(), pk, n)); f.set(f.fuel(), pk, n);
					notes.add(n + " " + pk + " -> " + f.name() + " as fuel for its logs");
					break;
				}
			}
		}
	}

	private void takeOut(Box f, int slot, String why) {
		Key k = f.key(slot); int n = f.count(slot);
		takeOut.add(new Move(f, slot, k, n));
		pool.merge(k, n, Integer::sum);
		f.set(slot, null, 0);
		notes.add(n + " " + k + " out of " + f.name() + " (" + why + ")");
	}

	/** Plan to take up to n of k from these chests, nearest first. Returns how many. */
	private int takeFrom(List<Box> from, Key k, int n) {
		int got = 0;
		List<Box> order = new ArrayList<>(from); order.sort(Comparator.comparingDouble(b -> b.dist));
		for (Box c : order) {
			if (got >= n) break;
			int have = c.total(k) - pickups.getOrDefault(c, Collections.emptyMap()).getOrDefault(k, 0);
			int m = Math.min(have, n - got);
			if (m > 0) { pickups.computeIfAbsent(c, x -> new LinkedHashMap<>()).merge(k, m, Integer::sum); got += m; }
		}
		return got;
	}

	private int available(List<Box> from, Key k) {
		int n = 0;
		for (Box c : from) n += c.total(k) - pickups.getOrDefault(c, Collections.emptyMap()).getOrDefault(k, 0);
		return n;
	}

	private List<Box> colour(int col) { List<Box> l = new ArrayList<>(); for (Box c : chests) if (c.colour == col) l.add(c); return l; }
	private List<Box> notColour(int col) { List<Box> l = new ArrayList<>(); for (Box c : chests) if (c.colour != col) l.add(c); return l; }

	static int burn(Object[][] fuels, Key k) { for (Object[] o : fuels) if (o[0].equals(k)) return (Integer) o[1]; return 0; }

	public static String mins(int ticks) {
		double m = ticks / 20.0 / 60.0;
		return m >= 1.5 ? "about " + Math.round(m) + " min" : "about " + Math.round(ticks / 20.0) + " s";
	}

	public boolean nothingToDo() { return takeOut.isEmpty() && deliveries.isEmpty(); }

	/** Where leftover items go: the chests to try, in order. */
	public static List<Box> destinations(Key k, List<Box> chests) {
		List<Box> holds = new ArrayList<>(), empty = new ArrayList<>(), any = new ArrayList<>();
		boolean isFuel = k.equals(Ids.CHARCOAL) || k.equals(Ids.CHARCOAL_BLOCK) || k.equals(Ids.COAL) || k.equals(Ids.COAL_BLOCK)
			|| k.equals(Ids.NETHER_COAL) || k.equals(Ids.NETHER_COAL_BLOCK);
		for (Box c : chests) {
			if (k.equals(Ids.MARBLE) || k.equals(Ids.COBBLE_LIMESTONE)) { if (c.colour != Ids.WHITE) continue; }   // marble and cobble: white chests
			else if (isFuel) { if (c.colour != Ids.BLACK) continue; }                                               // fuel: black chests
			else if (c.colour == Ids.BLACK || c.colour == Ids.WHITE) continue;                                       // everything else: other chests
			if (c.holds(k)) holds.add(c); else if (c.empty()) empty.add(c); else any.add(c);
		}
		Comparator<Box> near = Comparator.comparingDouble(b -> b.dist);
		holds.sort(near); empty.sort(near); any.sort(near);
		List<Box> out = new ArrayList<>(holds); out.addAll(empty); out.addAll(any);
		return out;
	}
}
