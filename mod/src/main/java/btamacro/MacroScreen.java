package btamacro;

import net.minecraft.client.gui.ButtonElement;
import net.minecraft.client.gui.Screen;

/** The menu you get by pressing K in game. */
public final class MacroScreen extends Screen {
	private static final String[] LABELS = {"Baskets -> chests", "Limestone -> furnaces", "Basalt -> furnaces",
		"Limestone -> marble (blast furnaces)", "Collect marble -> white chests", "Sand, gravel, dirt... -> trommels"};

	@Override
	public void init() {
		buttons.clear();
		int x = width / 2 - 110, y = Math.max(34, height / 2 - 120);
		Bot bot = Bot.INSTANCE;
		for (int i = 0; i < LABELS.length; i++) {
			ButtonElement b = add(new ButtonElement(i, x, y + i * 22, 220, 20, LABELS[i]));
			b.enabled = !bot.running();
		}
		int oy = y + LABELS.length * 22 + 6;
		add(new ButtonElement(10, x, oy, 107, 20, "Fuel: " + (Bot.FUEL ? "on" : "off")));
		add(new ButtonElement(11, x + 113, oy, 107, 20, "Collect: " + (Bot.COLLECT ? "on" : "off")));
		add(new ButtonElement(12, x, oy + 22, 107, 20, "Radius: " + Bot.RADIUS));
		ButtonElement stop = add(new ButtonElement(13, x + 113, oy + 22, 107, 20, "Stop"));
		stop.enabled = bot.running();
		add(new ButtonElement(14, x, oy + 44, 220, 20, "Close"));
	}

	@Override
	protected void buttonClicked(ButtonElement b) {
		Bot bot = Bot.INSTANCE;
		switch (b.id) {
			case 0: mc.displayScreen(null); bot.baskets(); return;
			case 1: mc.displayScreen(null); bot.smelt(Planner.Mode.LIMESTONE); return;
			case 2: mc.displayScreen(null); bot.smelt(Planner.Mode.BASALT); return;
			case 3: mc.displayScreen(null); bot.smelt(Planner.Mode.MARBLE); return;
			case 4: mc.displayScreen(null); bot.smelt(Planner.Mode.COLLECT_MARBLE); return;
			case 5: mc.displayScreen(null); bot.trommels(); return;
			case 10: Bot.FUEL = !Bot.FUEL; break;
			case 11: Bot.COLLECT = !Bot.COLLECT; break;
			case 12: Bot.RADIUS = Bot.RADIUS >= 32 ? 8 : Bot.RADIUS + 8; break;
			case 13: bot.stop("you pressed Stop"); break;
			case 14: mc.displayScreen(null); return;
		}
		init();
	}

	@Override
	public void render(int mx, int my, float pt) {
		renderBackground();
		drawStringCenteredShadow(fontRenderer, "BTA macros", width / 2, Math.max(34, height / 2 - 120) - 28, 0xFFFFFF);
		String s = Bot.INSTANCE.running() ? "Running: " + Bot.INSTANCE.status() : "Pick a macro. Pressing a movement key stops it.";
		drawStringCenteredShadow(fontRenderer, s, width / 2, Math.max(34, height / 2 - 120) - 14, 0xAAAAAA);
		super.render(mx, my, pt);
	}

	@Override
	public boolean isPauseScreen() { return false; }
}
