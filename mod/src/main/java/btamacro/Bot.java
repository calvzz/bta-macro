package btamacro;

import com.mojang.nbt.tags.CompoundTag;
import com.mojang.nbt.tags.ListTag;
import net.minecraft.client.Minecraft;
import net.minecraft.client.entity.player.PlayerLocal;
import net.minecraft.client.gui.ScreenMainMenu;
import net.minecraft.client.input.PlayerInput;
import net.minecraft.core.InventoryAction;
import net.minecraft.core.block.Block;
import net.minecraft.core.block.entity.TileEntity;
import net.minecraft.core.block.entity.TileEntityBasket;
import net.minecraft.core.item.ItemStack;
import net.minecraft.core.player.inventory.menu.MenuAbstract;
import net.minecraft.core.player.inventory.slot.Slot;
import net.minecraft.core.util.helper.Side;
import net.minecraft.core.world.World;
import net.minecraft.core.world.pos.TilePos;
import org.lwjgl.input.Keyboard;

import java.util.*;
import java.util.concurrent.*;

/**
 * Plays the macros with your character. A worker thread runs a job step by step; every step that touches the
 * game is handed to the game thread (onTick) and waited for, so the game is only ever changed from its own thread.
 */
public final class Bot {
	public static final Bot INSTANCE = new Bot();

	public static int MENU_KEY = Keyboard.KEY_K;
	public static int RADIUS = 16;
	public static boolean FUEL = true, COLLECT = true;

	private final Random rnd = new Random();
	private final ConcurrentLinkedQueue<FutureTask<?>> tasks = new ConcurrentLinkedQueue<>();
	private volatile Thread worker;
	private volatile String abortReason;
	private volatile String status = "";
	private boolean keyWasDown;
	private volatile boolean menuPressed;

	/** A key press from the game's own key events (see PlayerInputMixin). */
	public void onKey(int key, boolean pressed) { if (pressed && Keys.MENU.isKeyboardKey(key)) menuPressed = true; }
	private PlayerLocal lastPlayer;
	private int joinTicks = -1;
	private int lastHealth = -1;

	// navigation, only touched on the game thread
	private List<Pathfinder.Node> path;
	private int pathIdx, stuckTicks, replans;
	private double lastDist;
	private int[] navTarget;
	private CompletableFuture<Boolean> navDone;
	// looking
	private float[] look;
	private CompletableFuture<Boolean> lookDone;

	public boolean running() { return worker != null && worker.isAlive(); }
	public String status() { return status; }

	// ---------------------------------------------------------------- game-thread hooks

	/** Called at the start of every client tick. */
	public void onTick(Minecraft mc) {
		boolean down = mc.currentScreen == null && mc.thePlayer != null && Keys.MENU.isPressed();
		if (((down && !keyWasDown) || menuPressed) && mc.currentScreen == null && mc.thePlayer != null) mc.displayScreen(new MacroScreen());
		menuPressed = false;
		keyWasDown = down;

		PlayerLocal p = mc.thePlayer;
		if (p != lastPlayer) { lastPlayer = p; joinTicks = 0; }
		if (p != null && joinTicks >= 0 && ++joinTicks > 60) { joinTicks = -1; say("BTA Macros loaded. Press " + Keys.name() + " (change it in Options > Controls), or use the Macros button in your inventory."); }
		if (running()) {
			if (p == null || mc.currentWorld == null) stop("you left the world");
			else {
				int hp = p.getHealth();
				if (lastHealth >= 0 && hp < lastHealth) stop("you took damage");
				lastHealth = hp;
			}
		} else lastHealth = -1;

		FutureTask<?> t;
		while ((t = tasks.poll()) != null) t.run();

		if (p != null) { tickLook(p); tickNav(mc, p); }
	}

	/** Called after the game has read the movement keys: stop if you pressed one, otherwise walk for you. */
	public void onInput(PlayerInput in) {
		if (!running()) return;
		if (in.moveForward != 0 || in.moveStrafe != 0 || in.jump || in.sneak) { stop("you pressed a movement key"); return; }
		if (path != null) { in.moveForward = 1.0f; in.jump = wantJump; } else { in.moveForward = 0; in.moveStrafe = 0; in.jump = false; }
	}

	private boolean wantJump;

	private void tickNav(Minecraft mc, PlayerLocal p) {
		wantJump = false;
		if (path == null) return;
		if (pathIdx >= path.size()) { finishNav(true); return; }
		Pathfinder.Node n = path.get(pathIdx);
		double dx = n.x + 0.5 - p.x, dz = n.z + 0.5 - p.z;
		double feet = p.y - p.heightOffset;
		double horiz = Math.sqrt(dx * dx + dz * dz);
		if (horiz < 0.3 && Math.abs(feet - n.y) < 1.1) {
			pathIdx++;
			if (pathIdx >= path.size()) { finishNav(true); return; }
			n = path.get(pathIdx); dx = n.x + 0.5 - p.x; dz = n.z + 0.5 - p.z; horiz = Math.sqrt(dx * dx + dz * dz);
		}
		float yaw = (float) (Math.toDegrees(Math.atan2(dz, dx)) - 90.0);
		p.yRot = turn(p.yRot, yaw, 30f);
		p.xRot = turn(p.xRot, 10f, 10f);
		if (n.y > feet + 0.5 && p.onGround) wantJump = true;
		if (p.horizontalCollision && p.onGround) wantJump = true;
		// stuck: no progress for 3 seconds -> plan again; give up after 3 tries
		double d = horiz + Math.abs(feet - n.y);
		if (d < lastDist - 0.05) { lastDist = d; stuckTicks = 0; } else if (++stuckTicks > 60) {
			stuckTicks = 0; lastDist = Double.MAX_VALUE;
			if (++replans > 3) { finishNav(false); return; }
			List<Pathfinder.Node> np = new Pathfinder(mc.currentWorld).find(feetX(p), feetY(p), feetZ(p), navTarget[0], navTarget[1], navTarget[2]);
			if (np == null) { finishNav(false); return; }
			path = np; pathIdx = 0;
		}
	}

	private void finishNav(boolean ok) {
		path = null;
		CompletableFuture<Boolean> f = navDone; navDone = null;
		if (f != null) f.complete(ok);
	}

	private void tickLook(PlayerLocal p) {
		if (look == null) return;
		p.yRot = turn(p.yRot, look[0], 20f);
		p.xRot = turn(p.xRot, look[1], 15f);
		if (Math.abs(wrap(p.yRot - look[0])) < 1 && Math.abs(p.xRot - look[1]) < 1) {
			look = null;
			CompletableFuture<Boolean> f = lookDone; lookDone = null;
			if (f != null) f.complete(true);
		}
	}

	private static float wrap(float a) { a %= 360f; if (a >= 180) a -= 360; if (a < -180) a += 360; return a; }
	private static float turn(float from, float to, float max) {
		float d = wrap(to - from);
		if (d > max) d = max; if (d < -max) d = -max;
		return from + d;
	}

	static int feetX(PlayerLocal p) { return (int) Math.floor(p.x); }
	static int feetY(PlayerLocal p) { return (int) Math.floor(p.y - p.heightOffset + 0.01); }
	static int feetZ(PlayerLocal p) { return (int) Math.floor(p.z); }

	// ---------------------------------------------------------------- starting and stopping

	public synchronized void start(String name, Job job) {
		if (running()) { say("a macro is already running; stop it first"); return; }
		abortReason = null;
		worker = new Thread(() -> {
			try {
				status = name; say(name + ": started");
				job.run();
				say(name + ": done");
			} catch (Abort a) {
				say(name + ": stopped (" + a.getMessage() + ")");
			} catch (NoPath np) {
				say(name + ": " + np.getMessage() + ". No way around it, so logging off.");
				try { call(() -> { logOff(); return null; }); } catch (Throwable ignored) { }
			} catch (Throwable e) {
				say(name + ": failed: " + e);
				e.printStackTrace();
			} finally {
				status = "";
				try { call(() -> { Minecraft.getMinecraft().thePlayer.closeScreen(); return null; }); } catch (Throwable ignored) { }
			}
		}, "bta-macro");
		worker.setDaemon(true);
		worker.start();
	}

	public void stop(String why) {
		if (!running()) return;
		abortReason = why;
		path = null; look = null;
		if (navDone != null) { navDone.complete(false); navDone = null; }
		if (lookDone != null) { lookDone.complete(false); lookDone = null; }
		worker.interrupt();
	}

	interface Job { void run() throws Exception; }
	static final class Abort extends RuntimeException { Abort(String m) { super(m); } }
	static final class NoPath extends RuntimeException { NoPath(String m) { super(m); } }

	private void checkAbort() { if (abortReason != null) throw new Abort(abortReason); }

	private static void logOff() {
		Minecraft mc = Minecraft.getMinecraft();
		if (mc.currentWorld == null) return;
		if (mc.isMultiplayerWorld()) mc.currentWorld.sendQuittingDisconnectingPacket();
		mc.changeWorld(null);
		mc.displayScreen(new ScreenMainMenu());
	}

	// ---------------------------------------------------------------- worker-side primitives

	/** Run on the game thread and wait for the answer. */
	<T> T call(Callable<T> c) {
		checkAbort();
		FutureTask<T> t = new FutureTask<>(c);
		tasks.add(t);
		try { return t.get(15, TimeUnit.SECONDS); }
		catch (InterruptedException e) { checkAbort(); throw new Abort("interrupted"); }
		catch (ExecutionException e) { throw e.getCause() instanceof RuntimeException ? (RuntimeException) e.getCause() : new RuntimeException(e.getCause()); }
		catch (TimeoutException e) { checkAbort(); throw new Abort("the game stopped answering"); }
	}

	void sleep(long ms) {
		checkAbort();
		try { Thread.sleep(ms); } catch (InterruptedException e) { checkAbort(); throw new Abort("interrupted"); }
		checkAbort();
	}

	/** The pause after checking something: a random 0.5 to 5 seconds. */
	void checkPause() { sleep(500 + rnd.nextInt(4501)); }
	/** The pause between slot clicks, like a person's. */
	void clickPause() { sleep(150 + rnd.nextInt(250)); }

	void say(String s) {
		tasks.add(new FutureTask<>(() -> {
			Minecraft mc = Minecraft.getMinecraft();
			if (mc.hudIngame != null) mc.hudIngame.addChatMessage("\u00a77[macro] \u00a7f" + s);
			return null;
		}));
		System.out.println("[bta-macro] " + s);
	}

	void walkTo(Box b) {
		status = "walking to " + b.name();
		CompletableFuture<Boolean> done = call(() -> {
			Minecraft mc = Minecraft.getMinecraft(); PlayerLocal p = mc.thePlayer;
			List<Pathfinder.Node> np = new Pathfinder(mc.currentWorld).find(feetX(p), feetY(p), feetZ(p), b.x, b.y, b.z);
			if (np == null) return null;
			navTarget = new int[]{b.x, b.y, b.z};
			path = np; pathIdx = 0; stuckTicks = 0; replans = 0; lastDist = Double.MAX_VALUE;
			navDone = new CompletableFuture<>();
			return navDone;
		});
		if (done == null) throw new NoPath("can't find a way to " + b.name());
		boolean ok;
		try { ok = done.get(120, TimeUnit.SECONDS); }
		catch (InterruptedException e) { checkAbort(); throw new Abort("interrupted"); }
		catch (Exception e) { ok = false; }
		checkAbort();
		if (!ok) throw new NoPath("something is blocking the way to " + b.name());
		sleep(200 + rnd.nextInt(300));
	}

	void lookAt(Box b) {
		CompletableFuture<Boolean> done = call(() -> {
			PlayerLocal p = Minecraft.getMinecraft().thePlayer;
			double dx = b.x + 0.5 - p.x, dy = b.y + 0.5 - p.y, dz = b.z + 0.5 - p.z;
			look = new float[]{(float) (Math.toDegrees(Math.atan2(dz, dx)) - 90.0), (float) -Math.toDegrees(Math.atan2(dy, Math.sqrt(dx * dx + dz * dz)))};
			lookDone = new CompletableFuture<>();
			return lookDone;
		});
		try { done.get(5, TimeUnit.SECONDS); } catch (InterruptedException e) { checkAbort(); throw new Abort("interrupted"); } catch (Exception ignored) { }
		checkAbort();
	}

	/** Right-click the block. */
	void use(Box b) {
		call(() -> {
			Minecraft mc = Minecraft.getMinecraft(); PlayerLocal p = mc.thePlayer;
			mc.playerController.useOrPlaceItemStackOnTile(p, mc.currentWorld, p.inventory.getCurrentItem(), new TilePos(b.x, b.y, b.z), faceToward(p, b), 0.5, 0.5);
			p.swingItem();
			return null;
		});
	}

	private static Side faceToward(PlayerLocal p, Box b) {
		double dx = p.x - (b.x + 0.5), dy = p.y - (b.y + 0.5), dz = p.z - (b.z + 0.5);
		if (Math.abs(dy) > Math.max(Math.abs(dx), Math.abs(dz))) return dy > 0 ? Side.TOP : Side.BOTTOM;
		if (Math.abs(dx) > Math.abs(dz)) return dx > 0 ? Side.EAST : Side.WEST;
		return dz > 0 ? Side.SOUTH : Side.NORTH;
	}

	/** Walk to it, open it, wait (checking), and read what is inside. */
	void open(Box b) {
		walkTo(b);
		lookAt(b);
		status = "opening " + b.name();
		for (int attempt = 0; attempt < 3; attempt++) {
			use(b);
			for (int i = 0; i < 40; i++) {
				sleep(50);
				if (call(() -> { PlayerLocal p = Minecraft.getMinecraft().thePlayer; return p.containerMenu != null && p.containerMenu != p.inventoryMenu; })) {
					checkPause();
					read(b);
					return;
				}
			}
		}
		throw new Abort("couldn't open " + b.name());
	}

	void close() {
		call(() -> { Minecraft.getMinecraft().thePlayer.closeScreen(); return null; });
		sleep(250 + rnd.nextInt(300));
	}

	/** Read the open container's own slots into b. */
	void read(Box b) {
		call(() -> {
			PlayerLocal p = Minecraft.getMinecraft().thePlayer;
			List<Slot> own = containerSlots(p);
			b.keys = new Key[own.size()]; b.counts = new int[own.size()];
			for (int i = 0; i < own.size(); i++) { ItemStack s = own.get(i).getItemStack(); if (s != null && s.stackSize > 0) { b.keys[i] = Key.of(s); b.counts[i] = s.stackSize; } }
			b.seen = true;
			return null;
		});
	}

	static List<Slot> containerSlots(PlayerLocal p) {
		List<Slot> out = new ArrayList<>();
		for (Slot s : p.containerMenu.slots) if (s.getContainer() != p.inventory) out.add(s);
		return out;
	}

	static List<Slot> inventorySlots(PlayerLocal p) {
		List<Slot> out = new ArrayList<>();
		for (Slot s : p.containerMenu.slots) if (s.getContainer() == p.inventory) out.add(s);
		return out;
	}

	void click(int menuSlot, InventoryAction a) {
		call(() -> {
			Minecraft mc = Minecraft.getMinecraft(); PlayerLocal p = mc.thePlayer; MenuAbstract m = p.containerMenu;
			mc.playerController.handleInventoryMouseClick(m.containerId, a, new int[]{menuSlot, 0}, p);
			return null;
		});
		clickPause();
	}

	int menuIndex(Slot s) { return s.index; }

	/** Menu slot numbers for the open container: container slot i -> its menu index. */
	int containerMenuSlot(int i) { return call(() -> containerSlots(Minecraft.getMinecraft().thePlayer).get(i).index); }

	Map<Key, Integer> inventoryCounts() {
		return call(() -> {
			Map<Key, Integer> m = new HashMap<>();
			for (ItemStack s : Minecraft.getMinecraft().thePlayer.inventory.mainInventory) if (s != null && s.stackSize > 0) m.merge(Key.of(s), s.stackSize, Integer::sum);
			return m;
		});
	}

	int freeInventorySlots() {
		return call(() -> { int n = 0; for (ItemStack s : Minecraft.getMinecraft().thePlayer.inventory.mainInventory) if (s == null || s.stackSize <= 0) n++; return n; });
	}

	static int stackLimit(Key k) {
		try { return new ItemStack(k.id, 1, k.meta).getMaxStackSize(); } catch (Throwable t) { return 64; }
	}

	/** With a container open: move n of k from the inventory into container slot target. Returns how many went in. */
	int place(Key k, int target, int n) {
		int done = 0;
		while (done < n) {
			// an inventory slot holding k (the largest stack first)
			int[] src = call(() -> {
				PlayerLocal p = Minecraft.getMinecraft().thePlayer;
				Slot best = null;
				for (Slot s : inventorySlots(p)) { ItemStack it = s.getItemStack(); if (it != null && k.equals(Key.of(it)) && (best == null || it.stackSize > best.getItemStack().stackSize)) best = s; }
				Slot t = containerSlots(p).get(target);
				ItemStack ts = t.getItemStack();
				int room = ts == null ? stackLimit(k) : k.equals(Key.of(ts)) ? stackLimit(k) - ts.stackSize : 0;
				return best == null ? null : new int[]{best.index, best.getItemStack().stackSize, t.index, room};
			});
			if (src == null || src[3] <= 0) break;
			int want = Math.min(n - done, src[3]);
			click(src[0], InventoryAction.CLICK_LEFT);                       // pick the stack up
			if (src[1] <= want) {
				click(src[2], InventoryAction.CLICK_LEFT);                   // put it all down
				done += src[1];
			} else {
				for (int i = 0; i < want; i++) click(src[2], InventoryAction.CLICK_RIGHT);   // one at a time
				click(src[0], InventoryAction.CLICK_LEFT);                   // the rest goes back
				done += want;
			}
			emptyCursor();
		}
		return done;
	}

	/** If something is still held on the cursor, put it in a free inventory slot. */
	void emptyCursor() {
		Integer free = call(() -> {
			PlayerLocal p = Minecraft.getMinecraft().thePlayer;
			if (p.inventory.getHeldItemStack() == null) return null;
			for (Slot s : inventorySlots(p)) if (s.getItemStack() == null) return s.index;
			return -1;
		});
		if (free != null && free >= 0) click(free, InventoryAction.CLICK_LEFT);
	}

	/** With a container open: shift-click container slot i into the inventory. */
	void takeSlot(int i) { click(containerMenuSlot(i), InventoryAction.MOVE_STACK); }

	// ---------------------------------------------------------------- looking around

	List<Box> scan(Box.Type... types) {
		Set<Box.Type> want = EnumSet.copyOf(Arrays.asList(types));
		return call(() -> {
			Minecraft mc = Minecraft.getMinecraft(); PlayerLocal p = mc.thePlayer; World w = mc.currentWorld;
			List<Box> out = new ArrayList<>();
			int px = feetX(p), py = feetY(p), pz = feetZ(p);
			for (int x = px - RADIUS; x <= px + RADIUS; x++)
				for (int z = pz - RADIUS; z <= pz + RADIUS; z++)
					for (int y = Math.max(0, py - 8); y <= py + 8; y++) {
						TilePos pos = new TilePos(x, y, z);
						Block<?> b = w.getBlockType(pos);
						if (b == null) continue;
						int id = b.id(); Box box = null;
						if ((id == Ids.CHEST || id == Ids.CHEST_LEGACY || id == Ids.CHEST_PAINTED || id == Ids.CHEST_LEGACY_PAINTED) && want.contains(Box.Type.CHEST)) {
							int col = (id == Ids.CHEST_PAINTED || id == Ids.CHEST_LEGACY_PAINTED) ? (w.getBlockData(pos) >> 4) & 15 : -1;
							box = new Box(Box.Type.CHEST, x, y, z, col, true);
						} else if ((id == Ids.FURNACE_IDLE || id == Ids.FURNACE_ACTIVE) && want.contains(Box.Type.FURNACE)) {
							box = new Box(Box.Type.FURNACE, x, y, z, -1, id == Ids.FURNACE_IDLE);
						} else if ((id == Ids.BLAST_IDLE || id == Ids.BLAST_ACTIVE) && want.contains(Box.Type.BLAST)) {
							box = new Box(Box.Type.BLAST, x, y, z, -1, id == Ids.BLAST_IDLE);
						} else if ((id == Ids.TROMMEL_IDLE || id == Ids.TROMMEL_ACTIVE) && want.contains(Box.Type.TROMMEL)) {
							box = new Box(Box.Type.TROMMEL, x, y, z, -1, id == Ids.TROMMEL_IDLE);
						} else if (id == Ids.BASKET && want.contains(Box.Type.BASKET)) {
							box = new Box(Box.Type.BASKET, x, y, z, -1, true);
							readBasket(w, box);
						}
						if (box == null) continue;
						double dx = x + 0.5 - p.x, dy = y + 0.5 - p.y, dz = z + 0.5 - p.z;
						box.dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
						if (box.dist <= RADIUS) out.add(box);
					}
			out.removeIf(Bot::otherHalfOfDoubleChest);
			out.sort(Comparator.comparingDouble(b -> b.dist));
			return out;
		});
	}

	private static boolean otherHalfOfDoubleChest(Box b) { return false; }

	private static void readBasket(World w, Box box) {
		TileEntity te = w.getTileEntity(new TilePos(box.x, box.y, box.z));
		if (!(te instanceof TileEntityBasket)) return;
		CompoundTag t = new CompoundTag();
		((TileEntityBasket) te).writeAdditionalData(t);
		ListTag l = t.getList("Items");
		box.keys = new Key[l.tagCount()]; box.counts = new int[l.tagCount()];
		for (int i = 0; i < l.tagCount(); i++) {
			CompoundTag e = (CompoundTag) l.tagAt(i);
			box.keys[i] = new Key(e.getShort("id"), e.getShort("Damage"));
			box.counts[i] = e.getShort("Count");
		}
		box.seen = true;
	}

	/** Visit boxes in a short walking order: always the nearest unvisited one next. */
	List<Box> tour(List<Box> boxes) {
		List<Box> left = new ArrayList<>(boxes), out = new ArrayList<>();
		double[] at = call(() -> { PlayerLocal p = Minecraft.getMinecraft().thePlayer; return new double[]{p.x, p.y, p.z}; });
		while (!left.isEmpty()) {
			Box best = null; double bd = 0;
			for (Box b : left) { double d = (b.x - at[0]) * (b.x - at[0]) + (b.y - at[1]) * (b.y - at[1]) + (b.z - at[2]) * (b.z - at[2]); if (best == null || d < bd) { best = b; bd = d; } }
			left.remove(best); out.add(best); at = new double[]{best.x, best.y, best.z};
		}
		return out;
	}

	void survey(List<Box> boxes) {
		for (Box b : tour(boxes)) { if (b.seen) continue; open(b); close(); }
	}

	// ---------------------------------------------------------------- the smelting macros

	public void smelt(Planner.Mode mode) {
		String name = mode == Planner.Mode.LIMESTONE ? "Limestone -> furnaces" : mode == Planner.Mode.BASALT ? "Basalt -> furnaces"
			: mode == Planner.Mode.MARBLE ? "Limestone -> marble" : "Collect marble";
		boolean fuel = FUEL, collect = COLLECT;
		start(name, () -> {
			boolean marble = mode == Planner.Mode.MARBLE || mode == Planner.Mode.COLLECT_MARBLE;
			List<Box> all = scan(Box.Type.CHEST, Box.Type.FURNACE, Box.Type.BLAST);
			List<Box> chests = new ArrayList<>(), furnaces = new ArrayList<>(), blasts = new ArrayList<>();
			for (Box b : all) (b.type == Box.Type.CHEST ? chests : b.type == Box.Type.FURNACE ? furnaces : blasts).add(b);
			List<Box> mine = marble ? blasts : furnaces;
			say("found " + chests.size() + " chests, " + furnaces.size() + " furnaces, " + blasts.size() + " blast furnaces within " + RADIUS + " blocks");
			if (mine.isEmpty() && !(mode == Planner.Mode.LIMESTONE && !blasts.isEmpty())) { say("no " + (marble ? "blast furnaces" : "furnaces") + " nearby"); return; }

			Map<Key, Integer> baseline = inventoryCounts();
			status = "checking the furnaces";
			survey(mine);
			boolean woodMode = fuel && !marble;
			boolean wood = false;
			for (Box f : mine) if (f.idle && (Ids.isWood(f.key(f.fuel())) || Ids.CHARCOAL.equals(f.key(f.output())))) wood = true;
			if (mode == Planner.Mode.LIMESTONE || (woodMode && wood)) survey(blasts);   // limestone fills blast furnaces first
			status = "checking the chests";
			List<Box> toCheck = new ArrayList<>();
			for (Box c : chests) {
				if (mode == Planner.Mode.COLLECT_MARBLE) { if (c.colour == Ids.WHITE) toCheck.add(c); }
				else if (marble) { if (c.colour == Ids.WHITE || c.colour == Ids.BLACK) toCheck.add(c); }
				else toCheck.add(c);
			}
			survey(toCheck);
			if (marble && fuel && mode == Planner.Mode.MARBLE) {         // nether coal can be in any chest
				int nc = 0; for (Box c : chests) if (c.seen) for (Object[] o : Planner.BLAST_FUELS) nc += c.total((Key) o[0]);
				if (nc == 0) { List<Box> rest = new ArrayList<>(); for (Box c : chests) if (!c.seen) rest.add(c); survey(rest); }
			}
			List<Box> seenChests = new ArrayList<>(); for (Box c : chests) if (c.seen) seenChests.add(c);

			Planner plan = new Planner(mode, mine, woodMode || mode == Planner.Mode.LIMESTONE ? blasts : Collections.emptyList(), seenChests, fuel && mode != Planner.Mode.COLLECT_MARBLE, collect, freeInventorySlots());
			for (String n : plan.notes) say("  " + n);
			if (plan.nothingToDo()) { say("nothing to do"); return; }
			execute(plan, seenChests, baseline);
		});
	}

	private void execute(Planner plan, List<Box> chests, Map<Key, Integer> baseline) {
		// a) take things out of furnaces
		Map<Box, List<Planner.Move>> byBox = group(plan.takeOut);
		for (Box f : tour(new ArrayList<>(byBox.keySet()))) {
			status = "emptying " + f.name();
			open(f);
			for (Planner.Move m : byBox.get(f)) if (m.key.equals(f.key(m.slot))) takeSlot(m.slot);
			close();
		}
		// b) pick up from chests
		for (Box c : tour(new ArrayList<>(plan.pickups.keySet()))) {
			status = "taking from " + c.name();
			open(c);
			for (Map.Entry<Key, Integer> e : plan.pickups.get(c).entrySet()) {
				int got = 0;
				while (got < e.getValue()) {
					int best = -1;   // the stack whose size is closest to what's still needed, so we carry less extra
					for (int i = 0; i < c.keys.length; i++) if (e.getKey().equals(c.keys[i]) && (best < 0 || Math.abs(c.counts[i] - (e.getValue() - got)) < Math.abs(c.counts[best] - (e.getValue() - got)))) best = i;
					if (best < 0) break;
					takeSlot(best);
					got += c.counts[best];
					read(c);
				}
			}
			close();
		}
		// c) fill the furnaces
		Map<Box, List<Planner.Move>> deliveries = group(plan.deliveries);
		for (Box f : tour(new ArrayList<>(deliveries.keySet()))) {
			status = "filling " + f.name();
			open(f);
			for (Planner.Move m : deliveries.get(f)) {
				int n = place(m.key, m.slot, m.count);
				if (n < m.count) say("  only " + n + " of " + m.count + " " + m.key + " went into " + f.name());
			}
			close();
		}
		// d) put what is left over (finished items, leftovers) into chests
		deposit(chests, baseline);
	}

	private Map<Box, List<Planner.Move>> group(List<Planner.Move> moves) {
		Map<Box, List<Planner.Move>> m = new LinkedHashMap<>();
		for (Planner.Move mv : moves) m.computeIfAbsent(mv.box, x -> new ArrayList<>()).add(mv);
		return m;
	}

	/** Everything in the inventory beyond what you had at the start goes into chests, by the chest rules. */
	void deposit(List<Box> chests, Map<Key, Integer> baseline) {
		Map<Key, Integer> now = inventoryCounts();
		Map<Box, Map<Key, Integer>> plan = new LinkedHashMap<>();
		for (Map.Entry<Key, Integer> e : now.entrySet()) {
			int extra = e.getValue() - baseline.getOrDefault(e.getKey(), 0);
			if (extra <= 0) continue;
			Key k = e.getKey(); int limit = stackLimit(k);
			for (Box c : Planner.destinations(k, chests)) {
				if (extra == 0) break;
				int m = c.put(k, extra, limit);
				if (m > 0) { plan.computeIfAbsent(c, x -> new LinkedHashMap<>()).merge(k, m, Integer::sum); extra -= m; }
			}
			if (extra > 0) say("  " + extra + " " + k + " stay in your inventory (no chest for it nearby)");
		}
		depositPlanned(plan);
	}

	void depositPlanned(Map<Box, Map<Key, Integer>> plan) {
		for (Box c : tour(new ArrayList<>(plan.keySet()))) {
			status = "putting things in " + c.name();
			open(c);
			for (Map.Entry<Key, Integer> e : plan.get(c).entrySet()) {
				int left = e.getValue();
				// matching stacks first, then empty slots
				for (int pass = 0; pass < 2 && left > 0; pass++)
					for (int i = 0; i < c.keys.length && left > 0; i++) {
						boolean match = e.getKey().equals(c.keys[i]) && c.counts[i] < stackLimit(e.getKey());
						if ((pass == 0 && match) || (pass == 1 && c.counts[i] == 0)) { left -= place(e.getKey(), i, left); read(c); }
					}
				if (left > 0) say("  " + left + " " + e.getKey() + " didn't fit in " + c.name());
				else say("  " + e.getValue() + " " + e.getKey() + " -> " + c.name());
			}
			close();
		}
	}

	// ---------------------------------------------------------------- chests -> trommels

	/** Whether a trommel can sift this, by the game's own trommel recipes. */
	static boolean sifts(Key k) {
		try {
			ItemStack st = new ItemStack(k.id, 1, k.meta);
			List<?> rs = net.minecraft.core.data.registry.Registries.RECIPES.getAllTrommelRecipes();
			if (rs != null && !rs.isEmpty()) {
				for (Object r : rs) {
					Object in = ((net.minecraft.core.data.registry.recipe.entry.RecipeEntryTrommel) r).getInput();
					if (in instanceof net.minecraft.core.data.registry.recipe.RecipeSymbol && ((net.minecraft.core.data.registry.recipe.RecipeSymbol) in).matches(st)) return true;
				}
				return false;
			}
		} catch (Throwable ignored) { }
		return Ids.contains(Ids.TROMMEL_INPUTS, k.id);
	}

	static int burnTicks(Key k) {
		try { return net.minecraft.core.crafting.LookupFuelFurnace.instance.getFuelYield(new ItemStack(k.id, 1, k.meta)); }
		catch (Throwable t) { return Planner.burn(Planner.FURNACE_FUELS, k); }
	}

	public void trommels() {
		boolean fuel = FUEL;
		start("Chests -> trommels", () -> {
			List<Box> all = scan(Box.Type.CHEST, Box.Type.TROMMEL);
			List<Box> trommels = new ArrayList<>(), chests = new ArrayList<>();
			for (Box b : all) (b.type == Box.Type.TROMMEL ? trommels : chests).add(b);
			say("found " + chests.size() + " chests, " + trommels.size() + " trommels within " + RADIUS + " blocks");
			if (trommels.isEmpty()) { say("no trommels nearby"); return; }
			if (chests.isEmpty()) { say("no chests nearby"); return; }
			Map<Key, Integer> baseline = inventoryCounts();
			status = "checking the trommels";
			survey(trommels);
			status = "checking the chests";
			survey(chests);
			int free = freeInventorySlots();
			Planner plan = Planner.trommels(trommels, chests, fuel, free, Bot::sifts, Bot::burnTicks);
			for (String n : plan.notes) say("  " + n);
			if (plan.nothingToDo()) { say("nothing to do"); return; }
			execute(plan, chests, baseline);
		});
	}

	// ---------------------------------------------------------------- baskets -> chests

	public void baskets() {
		start("Baskets -> chests", () -> {
			List<Box> all = scan(Box.Type.CHEST, Box.Type.BASKET);
			List<Box> baskets = new ArrayList<>(), chests = new ArrayList<>();
			for (Box b : all) (b.type == Box.Type.BASKET ? baskets : chests).add(b);
			List<Box> order = BasketRules.order(baskets, this::say);
			if (order.isEmpty()) { say("no baskets with anything to move"); return; }
			if (chests.isEmpty()) { say("no chests nearby"); return; }
			survey(chests);
			Map<Key, Integer> baseline = inventoryCounts();
			for (Box b : order) {
				int need = 0; for (int i = 0; i < b.keys.length; i++) need += (b.counts[i] + stackLimit(b.keys[i]) - 1) / stackLimit(b.keys[i]);
				if (need > freeInventorySlots()) {
					BasketRules.deposit(this, chests, baseline);
					baseline = inventoryCounts();
					if (need > freeInventorySlots()) { say("  " + b.name() + " has more than fits in your inventory, skipped"); continue; }
				}
				status = "emptying " + b.name();
				walkTo(b); lookAt(b);
				Map<Key, Integer> before = inventoryCounts();
				use(b);
				for (int i = 0; i < 40 && inventoryCounts().equals(before); i++) sleep(50);
				checkPause();
				say("  emptied " + b.name());
				BasketRules.remember(b);
			}
			BasketRules.deposit(this, chests, baseline);
		});
	}
}
