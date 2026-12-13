package dev.zcode.piston_diversified.logic;

import com.google.common.collect.Lists;
import com.google.common.collect.Maps;
import dev.zcode.piston_diversified.PdHelpers;
import dev.zcode.piston_diversified.block.ModPistonBaseBlock;
import java.util.List;
import java.util.Map;
import java.util.Map.Entry;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.piston.MovingPistonBlock;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.gameevent.GameEvent;

/**
 * The 无活塞推动事件 (piston-less push event): resolves and executes a push with no piston or
 * piston head involved. Used by 抛射活塞 impact/scrape and by 后坐活塞's recoil push.
 *
 * <p>Execution mirrors a normal piston push: destroy {@code toDestroy} first (TNT explodes in
 * place), then place a moving piston carrying each pushed block. The moving piston performs the
 * landing — state refresh, neighbour updates, entity pushing — exactly like a vanilla piston
 * push, only without a piston base or head.</p>
 *
 * <p>Runs on the client too. 拐推活塞 fires a vanilla block event, so the client replays the
 * sideways push here and builds the moving pistons with progress 0 — without that the client only
 * ever sees the finished cells and the push reads as a snap. Drops and explosions stay
 * server-side.</p>
 */
public final class PistonlessPush {
    private PistonlessPush() {
    }

    /** Outcome of a push: whether it ran, plus the states it destroyed (for impact feedback). */
    public record Result(boolean success, List<BlockState> destroyed) {
        static final Result FAILURE = new Result(false, List.of());
    }

    /**
     * Push the structure starting at {@code fromPos.relative(pushDirection)}, treating
     * {@code fromPos} as the cell the move pivots on (the piston base).
     */
    public static Result execute(Level level, BlockPos fromPos, Direction pushDirection,
                                 boolean allowStickiness, boolean destroyFragile, boolean destroyTnt) {
        return execute(level, fromPos.relative(pushDirection), fromPos, pushDirection,
            allowStickiness, destroyFragile, destroyTnt);
    }

    /**
     * Push the structure rooted at an explicit start cell.
     *
     * <p>{@code excludePos} is the cell the move pivots on and must be the one no structure may
     * ever claim — the piston base. Every caller used to hand in a position that was then also
     * taken as the pivot, so callers whose pivot differs from their start cell (拐推's sideways
     * push, 递推黏塞's bent pull) left the real base inside the structure: the base was pushed or
     * pulled away with the blocks and the move then wrote a fresh one back at the old cell, i.e.
     * the piston was duplicated (P0-3 / P1-5).</p>
     */
    public static Result execute(Level level, BlockPos startPos, BlockPos excludePos, Direction pushDirection,
                                 boolean allowStickiness, boolean destroyFragile, boolean destroyTnt) {
        ModPistonStructureResolver resolver = new ModPistonStructureResolver(
            level, startPos, pushDirection, excludePos, allowStickiness, destroyFragile, destroyTnt
        );
        if (!resolver.resolve()) {
            return Result.FAILURE;
        }

        List<BlockPos> toDestroy = resolver.getToDestroy();
        List<BlockPos> toPush = resolver.getToPush();
        List<BlockState> destroyedStates = Lists.newArrayList();

        // Destroy first; TNT is cleared before exploding — an explosion with the block still in
        // place would wasExplode into a second primed TNT (duplication). TNT caught in another
        // block's blast still primes naturally, vanilla-style.
        for (int i = toDestroy.size() - 1; i >= 0; i--) {
            BlockPos pos = toDestroy.get(i);
            BlockState state = level.getBlockState(pos);
            destroyedStates.add(state);
            BlockEntity be = state.hasBlockEntity() ? level.getBlockEntity(pos) : null;
            boolean tnt = state.is(Blocks.TNT);
            if (!tnt) {
                Block.dropResources(state, level, pos, be);
            }
            level.setBlock(pos, Blocks.AIR.defaultBlockState(), 18);
            level.gameEvent(GameEvent.BLOCK_DESTROY, pos, GameEvent.Context.of(state));
            if (tnt && level instanceof ServerLevel serverLevel) {
                PdHelpers.explodeTnt(serverLevel, pos);
            }
        }

        Map<BlockPos, BlockState> sources = Maps.newHashMap();
        List<BlockState> oldStates = Lists.newArrayList();
        for (BlockPos pos : toPush) {
            BlockState state = level.getBlockState(pos);
            oldStates.add(state);
            sources.put(pos, state);
        }

        // The moving piston overwrites the cell in front (which is the next block's source cell),
        // so drop those from the vacated set as we go; what is left is the tail that becomes air.
        for (int k = toPush.size() - 1; k >= 0; k--) {
            BlockPos sourcePos = toPush.get(k);
            BlockPos targetPos = sourcePos.relative(pushDirection);
            sources.remove(targetPos);
            BlockState movingState = Blocks.MOVING_PISTON
                .defaultBlockState()
                .setValue(MovingPistonBlock.FACING, pushDirection);
            level.setBlock(targetPos, movingState, ModPistonBaseBlock.SYNC_MOVING_PISTON);
            BlockEntity movingBe = MovingPistonBlock.newMovingBlockEntity(
                targetPos, movingState, oldStates.get(k), pushDirection, true, false
            );
            level.setBlockEntity(movingBe);
            // a piston-less push has no piston to anchor a client replay on, so the moving piston
            // only exists client-side if the server sends its block entity
            if (movingBe instanceof dev.zcode.piston_diversified.duck.PistonDuck duck) {
                duck.pistonDiversified$setNeedsClientSync(!level.isClientSide());
            }
        }

        BlockState airState = Blocks.AIR.defaultBlockState();
        for (BlockPos clearedPos : sources.keySet()) {
            level.setBlock(clearedPos, airState, 82);
        }

        for (Entry<BlockPos, BlockState> entry : sources.entrySet()) {
            BlockPos clearedPos = entry.getKey();
            BlockState clearedState = entry.getValue();
            clearedState.updateIndirectNeighbourShapes(level, clearedPos, 2);
            airState.updateNeighbourShapes(level, clearedPos, 2);
            airState.updateIndirectNeighbourShapes(level, clearedPos, 2);
        }

        for (BlockPos pos : toPush) {
            level.updateNeighborsAt(pos, Blocks.AIR);
        }

        return new Result(true, destroyedStates);
    }
}
