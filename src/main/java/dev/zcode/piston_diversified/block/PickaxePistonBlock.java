package dev.zcode.piston_diversified.block;

import dev.zcode.piston_diversified.entity.PickaxePistonBlockEntity;
import dev.zcode.piston_diversified.logic.PickaxeData;
import dev.zcode.piston_diversified.registry.ModBlocks;
import java.util.List;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.material.PushReaction;
//? if <1.20.5 {
import net.minecraft.world.level.storage.loot.LootContext;
//?} else {
import net.minecraft.world.level.storage.loot.LootParams;
//?}
import net.minecraft.world.level.storage.loot.parameters.LootContextParams;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.state.BlockBehaviour.Properties;

/**
 * 镐活塞 — never moves blocks. When it extends, the front block (if any) must be pickaxe-mineable
 * with the carried pickaxe: it is then mined instantly with that pickaxe's enchantments (silky
 * touch / fortune apply, no durability), and the head slides out. Anything else in front fails
 * the extension; liquids are simply displaced like a vanilla piston does.
 */
public class PickaxePistonBlock extends ModPistonBaseBlock implements EntityBlock {
    public static final EnumProperty<PickaxeTool> TOOL = EnumProperty.create("tool", PickaxeTool.class);

    public PickaxePistonBlock(Properties properties) {
        super(false, properties);
        this.registerDefaultState(this.defaultBlockState().setValue(TOOL, PickaxeTool.NETHERITE));
    }

    @Override
    public Block headBlock() {
        return ModBlocks.PICKAXE_PISTON_HEAD;
    }

    @Override
    public void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
        super.createBlockStateDefinition(builder);
        builder.add(TOOL);
    }

    @Override
    public BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return new PickaxePistonBlockEntity(pos, state);
    }

    @Override
    public void setPlacedBy(Level level, BlockPos pos, BlockState state, net.minecraft.world.entity.LivingEntity placer, ItemStack stack) {
        // Write the carried pickaxe BEFORE the first extend check: the super call runs
        // checkIfExtend, which mines the front block with the stack it finds on the block entity.
        // Doing it the other way round always mined once with the default netherite pickaxe (P3-7).
        if (!level.isClientSide() && level.getBlockEntity(pos) instanceof PickaxePistonBlockEntity be) {
            ItemStack pickaxe = PickaxeData.get(stack, level.registryAccess());
            if (pickaxe.isEmpty()) {
                pickaxe = PickaxePistonBlockEntity.defaultPickaxe(); // no carry data: keep the default
            }
            be.setPickaxe(pickaxe);
            PickaxeTool tool = PickaxeTool.of(pickaxe);
            if (tool != null && state.getValue(TOOL) != tool) {
                state = state.setValue(TOOL, tool);
                level.setBlock(pos, state, 2);
            }
        }
        super.setPlacedBy(level, pos, state, placer, stack);
    }

    /**
     * The dropped item re-carries the pickaxe data (方块 → 物品无损). Vanilla's loot path still
     * runs first, so the loot table keeps its {@code survives_explosion} condition — being blown up
     * now behaves like every other piston instead of always dropping (P3-7).
     */
    //? if <1.20.5 {
    @Override
    public List<ItemStack> getDrops(BlockState state, LootContext.Builder params) {
        List<ItemStack> drops = super.getDrops(state, params);
        BlockEntity be = params.getParameter(LootContextParams.BLOCK_ENTITY);
    //?} else {
    @Override
    protected List<ItemStack> getDrops(BlockState state, LootParams.Builder params) {
        List<ItemStack> drops = super.getDrops(state, params);
        BlockEntity be = params.getOptionalParameter(LootContextParams.BLOCK_ENTITY);
    //?}
        if (drops.isEmpty()) {
            return drops; // the loot table rolled nothing (e.g. the explosion destroyed it)
        }
        if (be instanceof PickaxePistonBlockEntity pickaxeBe) {
            // 1.19.4's loot builder hands out a ServerLevel already; newer ones a plain Level
            //? if <1.20.5 {
            PickaxeData.set(drops.get(0), pickaxeBe.getPickaxe(), ((net.minecraft.server.level.ServerLevel) params.getLevel()).registryAccess());
            //?} else {
            if (params.getLevel() instanceof net.minecraft.server.level.ServerLevel serverLevel) {
                PickaxeData.set(drops.get(0), pickaxeBe.getPickaxe(), serverLevel.registryAccess());
            }
            //?}
        }
        return drops;
    }

    @Override
    protected BlockState customizeHeadState(BlockState headState, Direction direction, BlockState baseState) {
        return headState.setValue(PickaxePistonHeadBlock.TOOL, baseState.getValue(TOOL));
    }

    /**
     * Obsidian (and every other block vanilla refuses to push) fails the extend pre-resolve, so
     * the extend event would never be sent and the mining branch never even got to run. Answer the
     * pre-check for exactly the fronts this piston can actually mine — anything else must stay a
 * *failed* resolve, or the piston would extend with a move that cannot clear its own front cell.
 */
    @Override
    protected boolean extendEventWithoutResolve(Level level, BlockPos pos, Direction direction) {
        BlockPos frontPos = pos.relative(direction);
        BlockState frontState = level.getBlockState(frontPos);
        ItemStack pickaxe = level.getBlockEntity(pos) instanceof PickaxePistonBlockEntity be
            ? be.getPickaxe()
            : ItemStack.EMPTY;
        return !pickaxe.isEmpty() && this.canMine(frontState, pickaxe);
    }

    // ------------------------------------------------------------- mining extension

    @Override
    protected boolean handleExtend(Level level, BlockPos pos, Direction direction, BlockState state) {
        BlockPos frontPos = pos.relative(direction);
        BlockState frontState = level.getBlockState(frontPos);
        if (frontState.isAir() || dev.zcode.piston_diversified.PdHelpers.isLiquidCell(frontState)) {
            return false; // vanilla empty push; liquids are displaced like a piston does
        }
        if (level.isClientSide()) {
            return true; // the server mines and extends; block updates animate the client
        }

        ItemStack pickaxe = level.getBlockEntity(pos) instanceof PickaxePistonBlockEntity be
            ? be.getPickaxe()
            : ItemStack.EMPTY;
        if (pickaxe.isEmpty() || !this.canMine(frontState, pickaxe)) {
            return true; // 推出失败: the wrong tool cannot move the front block
        }

        BlockEntity frontBe = frontState.hasBlockEntity() ? level.getBlockEntity(frontPos) : null;
        Block.dropResources(frontState, level, frontPos, frontBe, null, pickaxe);
        level.removeBlock(frontPos, false);
        level.gameEvent(net.minecraft.world.level.gameevent.GameEvent.BLOCK_DESTROY, frontPos,
            net.minecraft.world.level.gameevent.GameEvent.Context.of(frontState));
        return false; // front cleared — the vanilla move slides the head out
    }

    /**
     * 合适挖掘工具: the carried pickaxe must be able to harvest the block. Obsidian is deliberately
     * NOT in {@code MINEABLE_WITH_PICKAXE} — vanilla gates it behind
     * {@code requiresCorrectToolForDrops} + the pickaxe's harvest tier instead — so testing the tag
     * alone made a netherite pickaxe refuse obsidian. A block qualifies when it is pickaxe-mineable
     * by tag, or when it demands a correct tool and the carried pickaxe supplies one.
     */
    private boolean canMine(BlockState state, ItemStack pickaxe) {
        if (state.getPistonPushReaction() != PushReaction.NORMAL) {
            return false;
        }
        if (!state.is(net.minecraft.tags.BlockTags.MINEABLE_WITH_PICKAXE)
            && !state.requiresCorrectToolForDrops()) {
            return false;
        }
        return pickaxe.isCorrectToolForDrops(state);
    }
}
