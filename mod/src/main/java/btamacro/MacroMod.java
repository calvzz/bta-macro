package btamacro;

import net.fabricmc.api.ClientModInitializer;

public final class MacroMod implements ClientModInitializer {
	@Override
	public void onInitializeClient() { Keys.init(); System.out.println("[bta-macro] loaded; menu key: " + Keys.name()); }
}
