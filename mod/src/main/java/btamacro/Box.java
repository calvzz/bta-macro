package btamacro;

/** What we know about one chest, furnace or blast furnace: where it is and what is in its slots. */
public final class Box {
	public enum Type { CHEST, FURNACE, BLAST, BASKET, TROMMEL }

	public final Type type;
	public final int x, y, z;
	public final int colour;          // dye colour of a painted chest, or -1
	public final boolean idle;        // furnace not burning (idle block)
	public Key[] keys = new Key[0];
	public int[] counts = new int[0];
	public boolean seen;              // contents have been read
	public double dist;

	public Box(Type type, int x, int y, int z, int colour, boolean idle) {
		this.type = type; this.x = x; this.y = y; this.z = z; this.colour = colour; this.idle = idle;
	}

	// slot layout
	public int input() { return 0; }
	public int fuel() { return type == Type.TROMMEL ? 4 : type == Type.BLAST ? 2 : 1; }
	public int output() { return type == Type.BLAST ? 3 : 2; }
	public int cookTicks() { return type == Type.BLAST ? 100 : 200; }

	public Key key(int s) { return s < keys.length ? keys[s] : null; }
	public int count(int s) { return s < counts.length ? counts[s] : 0; }

	public int total(Key k) { int n = 0; for (int i = 0; i < keys.length; i++) if (k.equals(keys[i])) n += counts[i]; return n; }
	public boolean holds(Key k) { return total(k) > 0; }
	public boolean empty() { for (int c : counts) if (c > 0) return false; return true; }
	public int freeSlots() { int n = 0; for (int c : counts) if (c == 0) n++; return n; }

	/** How many of k fit in this chest (topping up stacks, then empty slots). */
	public int room(Key k, int limit) {
		int r = 0;
		for (int i = 0; i < keys.length; i++) {
			if (counts[i] == 0) r += limit;
			else if (k.equals(keys[i])) r += Math.max(0, limit - counts[i]);
		}
		return r;
	}

	/** Pretend-add n of k (for planning); returns how many fitted. */
	public int put(Key k, int n, int limit) {
		int done = 0;
		for (int i = 0; i < keys.length && done < n; i++)
			if (counts[i] > 0 && k.equals(keys[i])) { int m = Math.min(n - done, limit - counts[i]); if (m > 0) { counts[i] += m; done += m; } }
		for (int i = 0; i < keys.length && done < n; i++)
			if (counts[i] == 0) { int m = Math.min(n - done, limit); keys[i] = k; counts[i] = m; done += m; }
		return done;
	}

	public void set(int s, Key k, int n) { keys[s] = n > 0 ? k : null; counts[s] = n; }

	public String where() { return x + " " + y + " " + z; }
	public String name() {
		switch (type) {
			case CHEST: return (colour >= 0 ? Ids.COLOURS[colour] + " " : "") + "chest " + where();
			case BLAST: return "blast furnace " + where();
			case BASKET: return "basket " + where();
			case TROMMEL: return "trommel " + where();
			default: return "furnace " + where();
		}
	}
}
