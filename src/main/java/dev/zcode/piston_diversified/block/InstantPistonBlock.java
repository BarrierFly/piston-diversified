package dev.zcode.piston_diversified.block;

import com.google.common.collect.Lists;
import com.google.common.collect.Maps;
import dev.zcode.piston_diversified.PdHelpers;
import dev.zcode.piston_diversified.logic.InstantCascade;
import dev.zcode.piston_diversified.registry.ModBlocks;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Map.Entry;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.piston.PistonHeadBlock;
import net.minecraft.world.level.block.piston.PistonMovingBlockEntity;
import net.minecraft.world.level.block.piston.PistonStructureResolver;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.block.state.properties.PistonType;
import net.minecraft.world.level.gameevent.GameEvent;
//? if >=1.21.2 {
import net.minecraft.world.level.redstone.ExperimentalRedstoneUtils;
//?}

/**
 * 瞬时活塞 / 瞬时黏塞 — the block-event channel is bypassed: when the piston would schedule an
 * extend/retract block event it runs the very same event synchronously instead ("直接按执行相应
 * 事件的规则尝试执行"). The move is also delivered immediately: every block that vanilla would put
 * into a moving piston is written straight to its final state in the same call (no
 * {@code MOVING_PISTON} block or block entity ever exists, so the whole move finishes inside the
 * instant update cascade with no delay).
 *
 * <p>All final writes use {@link #SILENT_PLACEMENT} (no neighbour update, no shape update, client
 * sync only); once the complete final layout is in place — including the base's EXTENDED state so
 * the head survives — the same notifications a landed piston move owes its surroundings are
 * emitted: shape/indirect updates, neighbour updates and the landed cell's own
 * {@code neighborChanged}. When the event runs from inside {@code CollectingNeighborUpdater}
 * those notifications queue and run in the outer loop, with the cascade kept open by
 * {@link InstantCascade}.</p>
 *
 * <p>Before a push/pull event executes, {@link InstantCascade} checks the Superko-like repetition
 * rule: if the current configuration of the cascade-touched blocks repeats an earlier moment, the
 * event fails outright and that piston may not try the same event kind again for the rest of the
 * cascade.</p>
 */
public class InstantPistonBlock extends ModPistonBaseBlock {
    /**
     * 82 = UPDATE_MOVE_BY_PISTON(64) | UPDATE_KNOWN_SHAPE(16) | UPDATE_CLIENTS(2). Suppresses the
     * direct neighbour update (flag 1) and setBlock's shape triple (flag 16) while still syncing
     * the final state to the client and marking the overwrite as piston-driven.
     */
    private static final int SILENT_PLACEMENT = 82;
    /** Head-removal write without notifications (the notifications are sent explicitly at tail). */
    private static final int SILENT_REMOVAL = 18;

    public InstantPistonBlock(boolean sticky, Properties properties) {
        super(sticky, properties);
    }

    @Override
    public Block headBlock() {
        return this.sticky ? ModBlocks.INSTANT_STICKY_PISTON_HEAD : ModBlocks.INSTANT_PISTON_HEAD;
    }

    // ------------------------------------------------------------ event channel replacement

    @Override
    protected void sendExtendEvent(Level level, BlockPos pos, Direction direction) {
        if (level.isClientSide()) {
            super.sendExtendEvent(level, pos, direction);
            return;
        }
        this.triggerEvent(level.getBlockState(pos), level, pos, 0, direction.get3DDataValue());
    }

    @Override
    protected void sendRetractEvent(Level level, BlockPos pos, Direction direction, int type) {
        if (level.isClientSide()) {
            super.sendRetractEvent(level, pos, direction, type);
            return;
        }
        this.triggerEvent(level.getBlockState(pos), level, pos, type, direction.get3DDataValue());
    }

    /**
     * The judge sits in front of the vanilla event rules: a rejected event returns false before
     * {@code super.triggerEvent} can write anything, play a sound or post a game event.
     */
    @Override
    public boolean triggerEvent(BlockState state, Level level, BlockPos pos, int id, int param) {
        if (level.isClientSide() || (id != 0 && id != 1 && id != 2)) {
            return super.triggerEvent(state, level, pos, id, param);
        }
        int kind = id == 0 ? 0 : 1;
        InstantCascade.enterEvent(level);
        try {
            if (!InstantCascade.admitEvent(level, pos, kind)) {
                return false;
            }
            return super.triggerEvent(state, level, pos, id, param);
        } finally {
            InstantCascade.exitEvent();
        }
    }

    // ------------------------------------------------------------ extend

    @Override
    protected void executeExtend(Level level, BlockPos pos, Direction direction, BlockState state) {
        BlockState extendedState = state.setValue(EXTENDED, true);
        if (!this.instantMoveBlocks(level, pos, direction, true, state, extendedState)) {
            return;
        }
        if (!this.isSilent()) {
            level.playSound(null, pos, SoundEvents.PISTON_EXTEND, SoundSource.BLOCKS, 0.5F,
                PdHelpers.pdRandom(level).nextFloat() * 0.25F + 0.6F);
            this.extendGameEvent(level, pos, extendedState);
        }
    }

    // ------------------------------------------------------------ retract

    @Override
    protected void executeRetract(Level level, BlockPos pos, Direction direction, BlockState state, int id, Boolean pullOverride) {
        BlockPos frontPos = pos.relative(direction);
        this.finalTickFrontCell(level, frontPos);

        BlockPos secondPos = this.retractPullSource(pos, direction, state);
        BlockState secondState = level.getBlockState(secondPos);
        boolean secondExtending = this.sticky
            && secondState.is(Blocks.MOVING_PISTON)
            && level.getBlockEntity(secondPos) instanceof PistonMovingBlockEntity secondBe
            && secondBe.getDirection() == direction
            && secondBe.isExtending();
        boolean pulls = secondExtending
            ? this.pullOnInstantRetract()
            : this.sticky && this.stickyPullDecision(level, secondPos, direction, id, pullOverride, secondState);

        BlockState restoredBase = state.setValue(EXTENDED, false).setValue(FACING, direction);
        BlockState frontState = level.getBlockState(frontPos);

        // Write the restored base first: a head removed afterwards no longer sees an extended base.
        level.setBlock(pos, restoredBase, SILENT_PLACEMENT);

        if (secondExtending) {
            this.finalTickFrontCell(level, secondPos);
        }

        boolean moved = false;
        if (pulls) {
            moved = this.instantMoveBlocks(level, pos, direction, false, state, restoredBase);
        } else {
            // Plain removal: whatever sits in the head cell goes away (vanilla removeBlock).
            if (!frontState.isAir()) {
                level.setBlock(frontPos, Blocks.AIR.defaultBlockState(), SILENT_REMOVAL);
            }
        }

        if (pulls && moved) {
            // instantMoveBlocks cleared the head, moved the pull structure and sent the base's
            // transition notifications itself; the pulled front block's landing notifications cover
            // the head cell.
            if (level.getBlockState(frontPos).isAir() && !frontState.isAir()) {
                // Defensive: pull resolved without landing anything in the head cell.
                this.notifyRemovedCell(level, frontPos, frontState, direction.getOpposite());
            }
        } else {
            // No pull, or the pull failed its resolve after the head was already cleared.
            if (level.getBlockState(frontPos).isAir() && !frontState.isAir()) {
                this.notifyRemovedCell(level, frontPos, frontState, direction.getOpposite());
            }
            this.notifyBaseTransition(level, pos, state, restoredBase, direction.getOpposite(), true);
        }

        if (!this.isSilent()) {
            level.playSound(null, pos, SoundEvents.PISTON_CONTRACT, SoundSource.BLOCKS, 0.5F,
                PdHelpers.pdRandom(level).nextFloat() * 0.15F + 0.6F);
            //? if <1.20.2 {
            level.gameEvent(GameEvent.PISTON_CONTRACT, pos, GameEvent.Context.of(restoredBase));
            //?} else {
            level.gameEvent(GameEvent.BLOCK_DEACTIVATE, pos, GameEvent.Context.of(restoredBase));
            //?}
        }
    }

    // ------------------------------------------------------------ instant move body

    private static final class Landing {
        final BlockPos pos;
        final BlockState oldState;
        final BlockState movedState;
        BlockState finalState;

        Landing(BlockPos pos, BlockState oldState, BlockState movedState) {
            this.pos = pos;
            this.oldState = oldState;
            this.movedState = movedState;
            this.finalState = movedState;
        }
    }

    /**
     * Vanilla {@code moveBlocks} structure with the moving-piston stage replaced by final writes.
     * {@code baseState} is the piston's own state before the move; {@code newBaseState} is the
     * state written into the base cell (extended on extend, restored on retract).
     */
    private boolean instantMoveBlocks(Level level, BlockPos pos, Direction facing, boolean extending,
                                      BlockState baseState, BlockState newBaseState) {
        if (!extending) {
            this.clearHeadCell(level, pos, facing);
        }

        PistonStructureResolver resolver = new PistonStructureResolver(level, pos, facing, extending);
        if (!resolver.resolve()) {
            return false;
        }
        if (!this.canPushBlocks() && !resolver.getToPush().isEmpty()) {
            return false;
        }

        Map<BlockPos, BlockState> map = Maps.newHashMap();
        List<BlockPos> toPush = resolver.getToPush();
        List<BlockState> oldStates = Lists.newArrayList();
        for (BlockPos pushedPos : toPush) {
            BlockState pushedState = level.getBlockState(pushedPos);
            oldStates.add(pushedState);
            map.put(pushedPos, pushedState);
        }

        List<BlockPos> toDestroy = resolver.getToDestroy();
        BlockState[] destroyedStates = new BlockState[toPush.size() + toDestroy.size()];
        Direction moveDirection = extending ? facing : resolver.getPushDirection();
        int i = 0;

        for (int j = toDestroy.size() - 1; j >= 0; j--) {
            BlockPos destroyPos = toDestroy.get(j);
            BlockState destroyState = level.getBlockState(destroyPos);
            BlockEntity destroyBe = destroyState.hasBlockEntity() ? level.getBlockEntity(destroyPos) : null;
            Block.dropResources(destroyState, level, destroyPos, destroyBe);
            if (!destroyState.is(BlockTags.FIRE) && level.isClientSide()) {
                level.levelEvent(2001, destroyPos, Block.getId(destroyState));
            }
            level.setBlock(destroyPos, Blocks.AIR.defaultBlockState(), SILENT_REMOVAL);
            level.gameEvent(GameEvent.BLOCK_DESTROY, destroyPos, GameEvent.Context.of(destroyState));
            destroyedStates[i++] = destroyState;
        }

        List<Landing> landings = new ArrayList<>();
        for (int k = toPush.size() - 1; k >= 0; k--) {
            BlockPos pushedPos = toPush.get(k);
            BlockState pushedState = level.getBlockState(pushedPos);
            BlockPos targetPos = pushedPos.relative(moveDirection);
            map.remove(targetPos);
            BlockState oldAtTarget = level.getBlockState(targetPos);
            BlockState movedState = oldStates.get(k);
            level.setBlock(targetPos, movedState, SILENT_PLACEMENT);
            landings.add(new Landing(targetPos, oldAtTarget, movedState));
            destroyedStates[i++] = pushedState;
        }

        if (extending) {
            BlockPos frontPos = pos.relative(facing);
            PistonType headType = this.sticky ? PistonType.STICKY : PistonType.DEFAULT;
            BlockState headState = this.customizeHeadState(
                this.headBlock().defaultBlockState()
                    .setValue(PistonHeadBlock.FACING, facing)
                    .setValue(PistonHeadBlock.TYPE, headType),
                facing,
                baseState
            );
            map.remove(frontPos);
            BlockState oldAtFront = level.getBlockState(frontPos);
            level.setBlock(frontPos, headState, SILENT_PLACEMENT);
            landings.add(new Landing(frontPos, oldAtFront, headState));
        }

        BlockState airState = Blocks.AIR.defaultBlockState();
        for (BlockPos clearedPos : map.keySet()) {
            level.setBlock(clearedPos, airState, SILENT_PLACEMENT);
        }

        // Base final state goes in before neighbor-dependent shape resolution so a placed head sees
        // an extended base (and therefore survives).
        level.setBlock(pos, newBaseState, SILENT_PLACEMENT);

        // Resolve the landed states against the now-final neighbor layout, silently.
        List<Landing> surviving = new ArrayList<>(landings);
        for (Landing landing : landings) {
            BlockState adjusted = Block.updateFromNeighbourShapes(landing.movedState, level, landing.pos);
            if (adjusted.isAir()) {
                // Vanilla's tick landing: the moved block cannot survive at the destination and is
                // destroyed (dropping like a broken block) instead of vanishing.
                level.setBlock(landing.pos, landing.movedState, SILENT_PLACEMENT);
                Block.updateOrDestroy(landing.movedState, adjusted, level, landing.pos, 3);
                surviving.remove(landing);
                continue;
            }
            if (adjusted.hasProperty(BlockStateProperties.WATERLOGGED)
                && adjusted.getValue(BlockStateProperties.WATERLOGGED)) {
                adjusted = adjusted.setValue(BlockStateProperties.WATERLOGGED, false);
            }
            if (adjusted != landing.movedState) {
                level.setBlock(landing.pos, adjusted, SILENT_PLACEMENT);
            }
            landing.finalState = adjusted;
        }

        // ---- stage-tail notifications (all final states are already in the world) ----

        for (Entry<BlockPos, BlockState> entry : map.entrySet()) {
            BlockPos clearedPos = entry.getKey();
            BlockState clearedState = entry.getValue();
            clearedState.updateIndirectNeighbourShapes(level, clearedPos, 2);
            airState.updateNeighbourShapes(level, clearedPos, 2);
            airState.updateIndirectNeighbourShapes(level, clearedPos, 2);
        }

        i = 0;
        for (int l = toDestroy.size() - 1; l >= 0; l--) {
            BlockState destroyedState = destroyedStates[i++];
            BlockPos destroyPos = toDestroy.get(l);
            if (level instanceof ServerLevel serverLevel) {
                //? if >=1.20.3 {
                destroyedState.affectNeighborsAfterRemoval(serverLevel, destroyPos, false);
                //?}
            }
            destroyedState.updateIndirectNeighbourShapes(level, destroyPos, 2);
            this.updateNeighbors(level, destroyPos, destroyedState.getBlock(), resolver.getPushDirection());
        }

        for (int m = toPush.size() - 1; m >= 0; m--) {
            this.updateNeighbors(level, toPush.get(m), destroyedStates[i++].getBlock(), resolver.getPushDirection());
        }

        // Landing notifications for every moved block and the freshly placed head cell.
        for (Landing landing : surviving) {
            BlockState finalState = landing.finalState;
            landing.oldState.updateIndirectNeighbourShapes(level, landing.pos, 2);
            finalState.updateNeighbourShapes(level, landing.pos, 2);
            finalState.updateIndirectNeighbourShapes(level, landing.pos, 2);
            this.updateNeighbors(level, landing.pos, finalState.getBlock(), resolver.getPushDirection());
            this.notifyCellChanged(level, landing.pos, finalState.getBlock(), resolver.getPushDirection());
        }

        // Base EXTENDED flip (extend) / landing-back (retract).
        this.notifyBaseTransition(level, pos, baseState, newBaseState, resolver.getPushDirection(), !extending);
        return true;
    }

    // ------------------------------------------------------------ notification helpers

    /**
     * Notifications for a cell that changed from {@code oldState} to whatever is there now
     * (vanilla setBlock flag 3's shape triple plus the neighbour update).
     */
    private void notifyRemovedCell(Level level, BlockPos cell, BlockState oldState, Direction pushDirection) {
        if (oldState.isAir()) {
            return;
        }
        if (level instanceof ServerLevel serverLevel) {
            //? if >=1.20.3 {
            oldState.affectNeighborsAfterRemoval(serverLevel, cell, false);
            //?}
        }
        oldState.updateIndirectNeighbourShapes(level, cell, 2);
        BlockState airState = Blocks.AIR.defaultBlockState();
        airState.updateNeighbourShapes(level, cell, 2);
        airState.updateIndirectNeighbourShapes(level, cell, 2);
        this.updateNeighbors(level, cell, oldState.getBlock(), pushDirection);
    }

    /** The base cell's transition from the old base state to the new one. */
    private void notifyBaseTransition(Level level, BlockPos pos, BlockState oldState, BlockState newState,
                                      Direction pushDirection, boolean notifySelf) {
        oldState.updateIndirectNeighbourShapes(level, pos, 2);
        newState.updateNeighbourShapes(level, pos, 2);
        newState.updateIndirectNeighbourShapes(level, pos, 2);
        this.updateNeighbors(level, pos, oldState.getBlock(), pushDirection);
        if (notifySelf) {
            this.notifyCellChanged(level, pos, newState.getBlock(), pushDirection);
        }
    }

    private void notifyCellChanged(Level level, BlockPos pos, Block block, Direction pushDirection) {
        //? if >=1.21.2 {
        level.neighborChanged(pos, block, ExperimentalRedstoneUtils.initialOrientation(level, pushDirection, null));
        //?} else {
        level.neighborChanged(pos, block, pos);
        //?}
    }

    private void updateNeighbors(Level level, BlockPos pos, Block block, Direction pushDirection) {
        //? if >=1.21.2 {
        level.updateNeighborsAt(pos, block, ExperimentalRedstoneUtils.initialOrientation(level, pushDirection, null));
        //?} else {
        level.updateNeighborsAt(pos, block);
        //?}
    }
}
