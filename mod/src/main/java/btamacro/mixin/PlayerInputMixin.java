package btamacro.mixin;

import btamacro.Bot;
import net.minecraft.client.input.PlayerInput;
import net.minecraft.core.entity.player.Player;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = PlayerInput.class, remap = false)
public class PlayerInputMixin {
	@Inject(method = "tick", at = @At("TAIL"))
	private void btamacro$input(Player player, CallbackInfo ci) { Bot.INSTANCE.onInput((PlayerInput) (Object) this); }

	/** Every key press in game comes through here, however short, so a quick tap of K still opens the menu. */
	@Inject(method = "keyEvent", at = @At("HEAD"))
	private void btamacro$key(int key, int mouseButton, boolean pressed, CallbackInfo ci) { Bot.INSTANCE.onKey(key, pressed); }
}
