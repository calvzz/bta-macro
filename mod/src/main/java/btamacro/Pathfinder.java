package btamacro;

import net.minecraft.core.block.Block;
import net.minecraft.core.world.World;
import net.minecraft.core.world.pos.TilePos;
import org.joml.primitives.AABBdc;

import java.util.*;

/** A* over block positions a player can stand in: walk, step up one block (jump), drop up to three. */
public final class Pathfinder {
	public static final double REACH = 4.0;
	private static final int MAX_NODES = 6000;

	public static final class Node {
		public final int x, y, z;
		Node(int x, int y, int z) { this.x = x; this.y = y; this.z = z; }
		long key() { return ((long) (x & 0x3FFFFFF) << 38) | ((long) (z & 0x3FFFFFF) << 12) | (y & 0xFFF); }
		@Override public String toString() { return x + " " + y + " " + z; }
	}

	private final World w;
	public Pathfinder(World w) { this.w = w; }

	private Block<?> block(int x, int y, int z) { return w.getBlockType(new TilePos(x, y, z)); }

	boolean passable(int x, int y, int z) {
		Block<?> b = block(x, y, z);
		if (b == null || b.id() == 0) return true;
		if (b.getMaterial().isLiquid()) return false;
		return b.getCollisionAABB(w, new TilePos(x, y, z)) == null;
	}

	boolean floor(int x, int y, int z) {
		Block<?> b = block(x, y, z);
		if (b == null || b.id() == 0) return false;
		if (b.getMaterial().isLiquid()) return false;
		AABBdc bb = b.getCollisionAABB(w, new TilePos(x, y, z));
		return bb != null && bb.maxY() - y <= 1.2;                 // not fences or walls
	}

	public boolean standable(int x, int y, int z) { return floor(x, y - 1, z) && passable(x, y, z) && passable(x, y + 1, z); }

	/** Can a player standing at n reach the block at (tx,ty,tz)? */
	public static boolean inReach(Node n, int tx, int ty, int tz) {
		double ex = n.x + 0.5, ey = n.y + 1.62, ez = n.z + 0.5;
		double dx = tx + 0.5 - ex, dy = ty + 0.5 - ey, dz = tz + 0.5 - ez;
		return dx * dx + dy * dy + dz * dz <= REACH * REACH;
	}

	/** Path from the player's feet to a spot within reach of the target block, or null if there is none. */
	public List<Node> find(int sx, int sy, int sz, int tx, int ty, int tz) {
		Node start = new Node(sx, sy, sz);
		if (inReach(start, tx, ty, tz)) return new ArrayList<>(Collections.singletonList(start));
		Map<Long, Node> from = new HashMap<>();
		Map<Long, Double> g = new HashMap<>();
		PriorityQueue<Object[]> open = new PriorityQueue<>(Comparator.comparingDouble(o -> (Double) o[0]));
		g.put(start.key(), 0.0);
		open.add(new Object[]{h(start, tx, ty, tz), start});
		int seen = 0;
		while (!open.isEmpty() && seen++ < MAX_NODES) {
			Node cur = (Node) open.poll()[1];
			if (inReach(cur, tx, ty, tz) && !(cur.x == tx && cur.z == tz)) {
				LinkedList<Node> path = new LinkedList<>();
				for (Node n = cur; n != null; n = from.get(n.key())) path.addFirst(n);
				return path;
			}
			double gc = g.get(cur.key());
			for (Node nb : neighbours(cur)) {
				double cost = gc + Math.sqrt((nb.x - cur.x) * (nb.x - cur.x) + (nb.z - cur.z) * (nb.z - cur.z)) + (nb.y > cur.y ? 0.6 : 0) + (nb.y < cur.y ? 0.3 : 0);
				Double old = g.get(nb.key());
				if (old != null && old <= cost) continue;
				g.put(nb.key(), cost); from.put(nb.key(), cur);
				open.add(new Object[]{cost + h(nb, tx, ty, tz), nb});
			}
		}
		return null;
	}

	private static double h(Node n, int tx, int ty, int tz) {
		return Math.sqrt((n.x - tx) * (n.x - tx) + (n.y - ty) * (n.y - ty) + (n.z - tz) * (n.z - tz)) * 1.1 - REACH;
	}

	private List<Node> neighbours(Node c) {
		List<Node> out = new ArrayList<>();
		int[][] dirs = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}, {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
		for (int[] d : dirs) {
			int nx = c.x + d[0], nz = c.z + d[1];
			if (d[0] != 0 && d[1] != 0)   // diagonal only if both sides are clear, so we don't clip corners
				if (!(passable(c.x + d[0], c.y, c.z) && passable(c.x + d[0], c.y + 1, c.z) && passable(c.x, c.y, c.z + d[1]) && passable(c.x, c.y + 1, c.z + d[1]))) continue;
			if (standable(nx, c.y, nz)) { out.add(new Node(nx, c.y, nz)); continue; }
			if (d[0] != 0 && d[1] != 0) continue;   // no diagonal jumps or drops
			if (standable(nx, c.y + 1, nz) && passable(c.x, c.y + 2, c.z)) { out.add(new Node(nx, c.y + 1, nz)); continue; }
			for (int drop = 1; drop <= 3; drop++) {
				if (!passable(nx, c.y - drop + 1, nz)) break;
				if (standable(nx, c.y - drop, nz)) { out.add(new Node(nx, c.y - drop, nz)); break; }
			}
		}
		return out;
	}
}
