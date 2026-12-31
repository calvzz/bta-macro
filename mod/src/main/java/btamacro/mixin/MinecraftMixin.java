package btamacro.mixin;

import btamacro.Bot;
import net.minecraft.client.Minecraft;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = Minecraft.class, remap = false)
public class MinecraftMixin {
	@Inject(method = "runTick", at = @At("HEAD"))
	private void btamacro$tick(CallbackInfo ci) { Bot.INSTANCE.onTick((Minecraft) (Object) this); }
}
