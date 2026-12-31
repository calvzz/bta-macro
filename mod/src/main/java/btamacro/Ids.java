package btamacro;

/** Block and item ids in BTA 8.0.1. */
public final class Ids {
	private Ids() {}

	// blocks
	public static final int CHEST_LEGACY = 680, CHEST_LEGACY_PAINTED = 681, CHEST = 682, CHEST_PAINTED = 683;
	public static final int FURNACE_IDLE = 660, FURNACE_ACTIVE = 661, BLAST_IDLE = 662, BLAST_ACTIVE = 663;
	public static final int BASKET = 900;
	public static final int TROMMEL_IDLE = 670, TROMMEL_ACTIVE = 671;
	/** What a trommel sifts, if the game's recipe list can't be read: dirt, scorched dirt, rich scorched dirt, mud,
	 *  sand, gravel, clay block, soul sand, brimsand, sulfur block. */
	public static final int[] TROMMEL_INPUTS = {220, 221, 222, 225, 250, 251, 760, 810, 1085, 1098};
	public static final int TROMMEL_TICKS = 50;   // one item sifted every 2.5 s while fuelled

	// items (id, damage)
	public static final Key COBBLE_LIMESTONE = new Key(13, 0), LIMESTONE = new Key(3, 0);
	public static final Key COBBLE_BASALT = new Key(12, 0), BASALT = new Key(2, 0);
	public static final Key MARBLE = new Key(5, 0);
	public static final Key COAL = new Key(16391, 0), CHARCOAL = new Key(16391, 1);
	public static final Key CHARCOAL_BLOCK = new Key(440, 0), COAL_BLOCK = new Key(430, 0);
	public static final Key NETHER_COAL = new Key(16488, 0), NETHER_COAL_BLOCK = new Key(436, 0);
	public static final Key OLIVINE = new Key(16513, 0), OLIVINE_BLOCK = new Key(439, 0);

	public static final int[] LOGS = {280, 281, 282, 283, 284, 285, 286, 287, 1072};
	public static final int[] PLANKS = {50, 51};
	public static final int WOOD_BURN = 300;

	public static boolean isLog(Key k) { return k != null && contains(LOGS, k.id); }
	public static boolean isPlank(Key k) { return k != null && contains(PLANKS, k.id); }
	public static boolean isWood(Key k) { return isLog(k) || isPlank(k); }

	public static final int WHITE = 0, BLACK = 15;
	public static final String[] COLOURS = {"white", "orange", "magenta", "light blue", "yellow", "lime", "pink", "grey",
		"light grey", "cyan", "purple", "blue", "brown", "green", "red", "black"};

	static boolean contains(int[] a, int v) { for (int x : a) if (x == v) return true; return false; }
}
