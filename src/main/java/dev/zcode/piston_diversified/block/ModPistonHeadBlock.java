package dev.zcode.piston_diversified.block;

import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.LevelReader;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.Mirror;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.piston.PistonBaseBlock;
import net.minecraft.world.level.block.piston.PistonHeadBlock;
import net.minecraft.world.level.block.piston.MovingPistonBlock;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Head block that fits every {@link PistonBaseBlock} (vanilla or modded) instead of only the two
 * vanilla pistons. Required so modded pistons can keep a head in front of them, and so dye
 * conversions can swap the head of an extended vanilla piston.
 */
public class ModPistonHeadBlock extends PistonHeadBlock {
    public ModPistonHeadBlock(Properties properties) {
        super(properties);
    }

    /** Heads fit any piston base facing the same way while it is extended. */
    protected boolean isFittingBase(BlockState headState, BlockState baseState) {
        return baseState.getBlock() instanceof PistonBaseBlock
            && baseState.getValue(PistonBaseBlock.EXTENDED)
            && baseState.getValue(FACING) == headState.getValue(FACING);
    }

    /**
     * Whether another piston may push or pull this head. Heads are push-resistant by default —
     * vanilla treats every head that way and our properties carry the BLOCK reaction, so a head in
     * the way always fails resolvers and sticky pulls. The gravity head opts in
     * ({@code GravityPistonHeadBlock}: it is meant to be moved around; detached heads fall).
     */
    public boolean pdIsPushable() {
        return false;
    }

    /**
     * Called by the piston when it deletes this head through a no-update path. The vanilla
     * retract clears the head with {@code setBlock(air, 276)} (no neighbour updates), so a
     * signal-emitting head would otherwise lose its power silently. Plain geometric heads do
     * nothing; {@code RedstoneEndRodPistonHeadBlock} releases the redstone-torch update burst.
     */
    public void pdAfterHeadRemovedWithoutUpdate(Level level, BlockPos pos, BlockState state) {
    }

    @Override
    public boolean canSurvive(BlockState state, LevelReader level, BlockPos pos) {
        BlockState behind = level.getBlockState(pos.relative(state.getValue(FACING).getOpposite()));
        return this.isFittingBase(state, behind)
            || behind.is(Blocks.MOVING_PISTON) && behind.getValue(MovingPistonBlock.FACING) == state.getValue(FACING);
    }

    //? if <1.21.2 {
    @Override
    public void playerWillDestroy(Level level, BlockPos pos, BlockState state, Player player) {
        //? if <1.20.5 {
        if (!level.isClientSide() && player.getAbilities().instabuild) {
        //?} else {
        if (!level.isClientSide() && player.preventsBlockDrops()) {
        //?}
            BlockPos behindPos = pos.relative(state.getValue(FACING).getOpposite());
            if (this.isFittingBase(state, level.getBlockState(behindPos))) {
                level.destroyBlock(behindPos, false);
            }
        }

        super.playerWillDestroy(level, pos, state, player);
    }
    //?} else {
    @Override
    public BlockState playerWillDestroy(Level level, BlockPos pos, BlockState state, Player player) {
        if (!level.isClientSide() && player.preventsBlockDrops()) {
            BlockPos behindPos = pos.relative(state.getValue(FACING).getOpposite());
            if (this.isFittingBase(state, level.getBlockState(behindPos))) {
                level.destroyBlock(behindPos, false);
            }
        }

        return super.playerWillDestroy(level, pos, state, player);
    }
    //?}

    //? if >=1.20.3 {
    @Override
    protected void affectNeighborsAfterRemoval(BlockState state, ServerLevel level, BlockPos pos, boolean movedByPiston) {
        BlockPos behindPos = pos.relative(state.getValue(FACING).getOpposite());
        if (this.isFittingBase(state, level.getBlockState(behindPos))) {
            level.destroyBlock(behindPos, true);
        }
    }

    /**
     * No-op on 1.20.3+: the head's removal hook is {@code affectNeighborsAfterRemoval}, which the
     * chunk write only calls for flags carrying bit 1 or bit 64 — and the mod's internal head
     * writes use {@code SYNC_RETRACT} (no such bit), so they never reach it.
     */
    public static void runInternalHeadRemoval(Runnable action) {
        action.run();
    }
    //?} else {
    /**
     * Depth of "the piston itself is taking its head down" (head → rod, pull-path clear).
     *
     * <p>On 1.21+ those writes use {@code SYNC_RETRACT} (276), which carries neither bit 1 nor
     * bit 64, so the chunk write never calls {@code affectNeighborsAfterRemoval} — the base is
     * untouched. 1.19.4 has no such flag: every {@code setBlock} runs {@code onRemove}, so the
     * base-destruction below would fire on the mod's own internal head replacements and delete a
     * perfectly healthy base (递推活塞 lost its base the moment the old head became a rod). This
     * flag marks those writes as internal; a real removal (player, explosion, command) is not
     * wrapped and still destroys the base.</p>
     */
    private static final ThreadLocal<Integer> INTERNAL_REMOVAL = ThreadLocal.withInitial(() -> 0);

    /** Marks the head removals in {@code action} as the piston's own internal writes. */
    public static void runInternalHeadRemoval(Runnable action) {
        INTERNAL_REMOVAL.set(INTERNAL_REMOVAL.get() + 1);
        try {
            action.run();
        } finally {
            INTERNAL_REMOVAL.set(INTERNAL_REMOVAL.get() - 1);
        }
    }

    /**
     * 1.19.4 has no {@code affectNeighborsAfterRemoval}; the vanilla head destroys its base from
     * {@code onRemove}, whose private {@code isFittingBase} only recognises the two vanilla
     * pistons — a modded base therefore survived its head being removed. Same body, answered by
     * this class's own {@link #isFittingBase} instead (P1-8).
     */
    @Override
    public void onRemove(BlockState state, Level level, BlockPos pos, BlockState newState, boolean movedByPiston) {
        if (!state.is(newState.getBlock())) {
            super.onRemove(state, level, pos, newState, movedByPiston);
            if (INTERNAL_REMOVAL.get() > 0) {
                return; // the piston is swapping its own head; the base is not going anywhere
            }
            BlockPos behindPos = pos.relative(state.getValue(FACING).getOpposite());
            if (this.isFittingBase(state, level.getBlockState(behindPos))) {
                level.destroyBlock(behindPos, true);
            }
        }
    }
    //?}

    @Override
    public BlockState rotate(BlockState state, Rotation rotation) {
        return state.setValue(FACING, rotation.rotate(state.getValue(FACING)));
    }

    @Override
    public BlockState mirror(BlockState state, Mirror mirror) {
        return state.rotate(mirror.getRotation(state.getValue(FACING)));
    }
}
