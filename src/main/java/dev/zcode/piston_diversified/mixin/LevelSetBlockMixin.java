package dev.zcode.piston_diversified.mixin;

import dev.zcode.piston_diversified.logic.InstantCascade;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Records every block change made during an instant-piston cascade for {@link InstantCascade}.
 *
 * <p>The mark is pushed at HEAD (before the chunk write) and consumed at the {@code getBlockState}
 * call vanilla performs right after a successful chunk write, before any update dispatch — the
 * same composable injection point the Superko mod uses. Changes by any block are recorded; the
 * judgment itself only rejects instant-piston push/pull events.</p>
 */
@Mixin(Level.class)
public abstract class LevelSetBlockMixin {
    private static final String SET_BLOCK =
        "setBlock(Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;II)Z";
    private static final String GET_STATE_INVOKE =
        "Lnet/minecraft/world/level/Level;getBlockState(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/state/BlockState;";

    @Inject(method = SET_BLOCK, at = @At("HEAD"))
    private void pistonDiversified$instantSetBlockHead(BlockPos pos, BlockState newState, int flags, int recursionLeft,
                                                       CallbackInfoReturnable<Boolean> cir) {
        InstantCascade.onSetBlockHead((Level) (Object) this, pos);
    }

    @Inject(method = SET_BLOCK, at = @At(value = "INVOKE", target = GET_STATE_INVOKE))
    private void pistonDiversified$instantSetBlockWritten(BlockPos pos, BlockState newState, int flags, int recursionLeft,
                                                          CallbackInfoReturnable<Boolean> cir) {
        InstantCascade.onSetBlockWritten((Level) (Object) this, pos);
    }
}
