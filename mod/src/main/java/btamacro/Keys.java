package btamacro;

import net.minecraft.client.input.InputDevice;
import net.minecraft.client.option.GameSettings;
import net.minecraft.client.option.KeyBinding;
import org.lwjgl.input.Keyboard;

/** The mod's key, registered with the game so it shows up (and can be changed) in Options > Controls. */
public final class Keys {
	private Keys() {}

	public static final KeyBinding MENU = GameSettings.register(new KeyBinding("key.btamacro.menu").setDefault(InputDevice.keyboard, Keyboard.KEY_K));

	public static void init() { /* loading the class registers the key */ }

	/** Names shown in the Controls menu (see I18nMixin). */
	public static String translate(String key) {
		if (key == null || !key.contains("btamacro")) return null;
		if (key.contains("btamacro.menu")) return key.endsWith(".desc") || key.endsWith(".tooltip") ? "Opens the BTA Macros menu" : "Open BTA Macros menu";
		if (key.contains("btamacro.category")) return "BTA Macros";
		return null;
	}

	public static String name() { try { return MENU.getKeyName(); } catch (Throwable t) { return "K"; } }
}
