package btamacro;

import net.minecraft.core.item.ItemStack;

/** An item kind: id and damage/metadata. */
public final class Key {
	public final int id, meta;
	public Key(int id, int meta) { this.id = id; this.meta = meta; }
	public static Key of(ItemStack s) { return s == null ? null : new Key(s.itemID, s.getMetadata()); }
	@Override public boolean equals(Object o) { return o instanceof Key && ((Key) o).id == id && ((Key) o).meta == meta; }
	@Override public int hashCode() { return id * 31 + meta; }
	@Override public String toString() { return Names.of(this); }
}
