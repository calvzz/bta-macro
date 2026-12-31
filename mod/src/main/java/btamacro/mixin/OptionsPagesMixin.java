package btamacro.mixin;

import btamacro.Keys;
import net.minecraft.client.gui.options.components.KeyBindingComponent;
import net.minecraft.client.gui.options.components.OptionsCategory;
import net.minecraft.client.gui.options.data.OptionsPages;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Puts the macro key in Options > Controls, under "BTA Macros". */
@Mixin(value = OptionsPages.class, remap = false)
public abstract class OptionsPagesMixin {
	@Inject(method = "init", at = @At("TAIL"))
	private static void btamacro$controls(CallbackInfo ci) {
		OptionsPages.CONTROLS.withComponent(new OptionsCategory("btamacro.category").withComponent(new KeyBindingComponent(Keys.MENU)));
	}
}
