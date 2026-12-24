package dev.zcode.piston_diversified.mixin;

import dev.zcode.piston_diversified.logic.InstantCascade;
import net.minecraft.world.level.redstone.CollectingNeighborUpdater;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Tells {@link InstantCascade} about the outer neighbor-update loop. Updates queued while
 * {@code runUpdates} is already running are not processed until the outer loop continues, so an
 * instant-piston event triggered from inside the loop returns before its own updates have run;
 * the cascade must stay open until the loop drains.
 */
@Mixin(CollectingNeighborUpdater.class)
public abstract class CollectingNeighborUpdaterMixin {
    @Inject(method = "runUpdates", at = @At("HEAD"))
    private void pistonDiversified$instantEnterUpdateLoop(CallbackInfo ci) {
        InstantCascade.enterUpdateLoop();
    }

    @Inject(method = "runUpdates", at = @At("RETURN"))
    private void pistonDiversified$instantExitUpdateLoop(CallbackInfo ci) {
        InstantCascade.exitUpdateLoop();
    }
}
