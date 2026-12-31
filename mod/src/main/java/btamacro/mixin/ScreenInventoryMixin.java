package btamacro.mixin;

import btamacro.MacroScreen;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.ButtonElement;
import net.minecraft.client.gui.container.ScreenInventory;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** A "Macros" button above the inventory (press E) that opens the macro menu. */
@Mixin(value = ScreenInventory.class, remap = false)
public abstract class ScreenInventoryMixin {
	private static final int BUTTON_ID = 0xB7A;

	@Inject(method = "init", at = @At("TAIL"))
	private void btamacro$addButton(CallbackInfo ci) {
		ScreenInventory s = (ScreenInventory) (Object) this;
		int x = (s.width - s.xSize) / 2, y = (s.height - s.ySize) / 2 - 22;
		s.buttons.removeIf(b -> b.id == BUTTON_ID);
		s.add(new ButtonElement(BUTTON_ID, x, Math.max(0, y), 60, 20, "Macros"));
	}

	@Inject(method = "buttonClicked", at = @At("HEAD"), cancellable = true)
	private void btamacro$click(ButtonElement b, CallbackInfo ci) {
		if (b.id != BUTTON_ID) return;
		Minecraft.getMinecraft().displayScreen(new MacroScreen());
		ci.cancel();
	}
}
