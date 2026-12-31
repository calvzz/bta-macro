package btamacro;

import net.fabricmc.api.ClientModInitializer;

public final class MacroMod implements ClientModInitializer {
	@Override
	public void onInitializeClient() { System.out.println("[bta-macro] loaded; press K in game for the macro menu"); }
}
