package btamacro;

import java.util.HashMap;
import java.util.Map;

/** Readable names for the items the macros talk about. */
public final class Names {
	private static final Map<Key, String> N = new HashMap<>();
	static {
		N.put(Ids.COBBLE_LIMESTONE, "cobbled limestone"); N.put(Ids.LIMESTONE, "limestone");
		N.put(Ids.COBBLE_BASALT, "cobbled basalt"); N.put(Ids.BASALT, "basalt"); N.put(Ids.MARBLE, "marble");
		N.put(Ids.COAL, "coal"); N.put(Ids.CHARCOAL, "charcoal"); N.put(Ids.CHARCOAL_BLOCK, "charcoal block");
		N.put(Ids.COAL_BLOCK, "coal block"); N.put(Ids.NETHER_COAL, "nether coal"); N.put(Ids.NETHER_COAL_BLOCK, "nether coal block");
		N.put(Ids.OLIVINE, "olivine"); N.put(Ids.OLIVINE_BLOCK, "olivine block");
	}
	private static final String[] DYES = {"ink sac", "red dye", "green dye", "cocoa beans", "lapis lazuli", "purple dye", "cyan dye",
		"light grey dye", "grey dye", "pink dye", "lime dye", "yellow dye", "light blue dye", "magenta dye", "orange dye", "bone meal"};
	private static final Map<Integer, String> KEYS = new HashMap<>();
	static {   // item table dumped from BTA 8.0.1: id, translation key, stack limit
		try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.InputStreamReader(Names.class.getResourceAsStream("/btamacro/items.tsv"), "UTF-8"))) {
			for (String line; (line = r.readLine()) != null; ) {
				String[] f = line.split("\t");
				if (f.length >= 2) try { KEYS.put(Integer.parseInt(f[0]), f[1]); } catch (NumberFormatException ignored) { }
			}
		} catch (Exception ignored) { }
	}

	public static String of(Key k) {
		String s = N.get(k);
		if (s != null) return s;
		String key = KEYS.get(k.id);
		if ("item.dye".equals(key) && k.meta >= 0 && k.meta < 16) return DYES[k.meta];
		if (key == null) return "item " + k.id + (k.meta != 0 ? ":" + k.meta : "");
		if (key.startsWith("tile.") || key.startsWith("item.")) key = key.substring(5);
		return key.replace('.', ' ') + (k.meta != 0 ? ":" + k.meta : "");
	}
}
