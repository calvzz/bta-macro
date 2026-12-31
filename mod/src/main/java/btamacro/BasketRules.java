package btamacro;

import java.util.*;
import java.util.function.Consumer;

/** Same basket rules as the save-file macro: purest first, then closest, then fullest; dump baskets are skipped. */
final class BasketRules {
	static final int DUMP_KINDS = 6;
	static final double DUMP_PURITY = 0.5;
	private static final Set<Key> mainPiles = new HashSet<>();

	static double purity(Box b) {
		int total = 0, max = 0;
		Map<Key, Integer> m = new HashMap<>();
		for (int i = 0; i < b.keys.length; i++) if (b.keys[i] != null) m.merge(b.keys[i], b.counts[i], Integer::sum);
		for (int n : m.values()) { total += n; max = Math.max(max, n); }
		return total == 0 ? 0 : (double) max / total;
	}

	static Key main(Box b) {
		Map<Key, Integer> m = new HashMap<>();
		for (int i = 0; i < b.keys.length; i++) if (b.keys[i] != null) m.merge(b.keys[i], b.counts[i], Integer::sum);
		return m.entrySet().stream().max(Map.Entry.comparingByValue()).map(Map.Entry::getKey).orElse(null);
	}

	static int kinds(Box b) { Set<Key> s = new HashSet<>(); for (Key k : b.keys) if (k != null) s.add(k); return s.size(); }
	static int content(Box b) { int n = 0; for (int c : b.counts) n += c; return n; }

	static List<Box> order(List<Box> baskets, Consumer<String> say) {
		List<Box> out = new ArrayList<>();
		for (Box b : baskets) {
			if (!b.seen || content(b) == 0) continue;
			if (kinds(b) >= DUMP_KINDS && purity(b) < DUMP_PURITY) { say.accept("  " + b.name() + " looks like a dump basket (" + kinds(b) + " kinds), skipped"); continue; }
			out.add(b);
		}
		out.sort(Comparator.<Box>comparingInt(b -> -(int) Math.floor(purity(b) * 10)).thenComparingDouble(b -> b.dist).thenComparingInt(b -> -content(b)));
		return out;
	}

	static void remember(Box b) { Key k = main(b); if (k != null) mainPiles.add(k); }

	/** Put what the baskets gave you into chests: ones holding it, then empty ones, then mixed. Strays go to mixed chests before empty ones. */
	static void deposit(Bot bot, List<Box> chests, Map<Key, Integer> baseline) {
		Map<Key, Integer> now = bot.inventoryCounts();
		Map<Box, Map<Key, Integer>> plan = new LinkedHashMap<>();
		for (Map.Entry<Key, Integer> e : now.entrySet()) {
			Key k = e.getKey();
			int extra = e.getValue() - baseline.getOrDefault(k, 0);
			if (extra <= 0) continue;
			boolean stray = !mainPiles.contains(k) && extra < 64;
			List<Box> holds = new ArrayList<>(), empty = new ArrayList<>(), mixed = new ArrayList<>();
			for (Box c : chests) if (c.holds(k)) holds.add(c); else if (c.empty()) empty.add(c); else mixed.add(c);
			Comparator<Box> near = Comparator.comparingDouble(b -> b.dist);
			holds.sort(near); empty.sort(near); mixed.sort(near);
			List<Box> order = new ArrayList<>(holds);
			if (stray) { order.addAll(mixed); order.addAll(empty); } else { order.addAll(empty); order.addAll(mixed); }
			int limit = Bot.stackLimit(k);
			for (Box c : order) {
				if (extra == 0) break;
				int m = c.put(k, extra, limit);
				if (m > 0) { plan.computeIfAbsent(c, x -> new LinkedHashMap<>()).merge(k, m, Integer::sum); extra -= m; }
			}
			if (extra > 0) bot.say("  " + extra + " " + k + " stay in your inventory (chests full)");
		}
		bot.depositPlanned(plan);
	}
}
