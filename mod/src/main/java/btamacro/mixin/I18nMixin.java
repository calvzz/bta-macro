package btamacro.mixin;

import btamacro.Keys;
import net.minecraft.core.lang.I18n;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Names for the mod's entries in the Controls menu. */
@Mixin(value = I18n.class, remap = false)
public abstract class I18nMixin {
	@Inject(method = "translateKey", at = @At("HEAD"), cancellable = true)
	private void btamacro$translate(String key, CallbackInfoReturnable<String> cir) {
		String t = Keys.translate(key);
		if (t != null) cir.setReturnValue(t);
	}
}
