package dev.zcode.piston_diversified;

//? if <1.21.11 {
import net.minecraft.resources.ResourceLocation;
//?} else {
import net.minecraft.resources.Identifier;
//?}

/** Small cross-version helpers (the only stonecutter guards besides block/ObserverPistonBlock). */
public final class PdHelpers {
    /** File id of the potato flight queue's saved data (not a registry id). */
    public static final String POTATO_FLIGHT_DATA_ID = "piston_diversified_potato_flight";

    private PdHelpers() {
    }

    //? if <1.20.5 {
    public static ResourceLocation id(String path) {
        return new ResourceLocation(PistonDiversified.MOD_ID, path);
    }
    //?} else if <1.21.11 {
    public static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath(PistonDiversified.MOD_ID, path);
    }
    //?} else {
    public static Identifier id(String path) {
        return Identifier.fromNamespaceAndPath(PistonDiversified.MOD_ID, path);
    }
    //?}

    /** Id in the vanilla namespace (for referencing vanilla registry entries). */
    //? if <1.20.5 {
    public static ResourceLocation mcId(String path) {
        return new ResourceLocation("minecraft", path);
    }
    //?} else if <1.21.11 {
    public static ResourceLocation mcId(String path) {
        return ResourceLocation.withDefaultNamespace(path);
    }
    //?} else {
    public static Identifier mcId(String path) {
        return Identifier.withDefaultNamespace(path);
    }
    //?}

    /** True if the stack's item is registered under the given path (dye item names are stable even where classes changed). */
    public static boolean isItemNamed(net.minecraft.world.item.ItemStack stack, String path) {
        return net.minecraft.core.registries.BuiltInRegistries.ITEM.getKey(stack.getItem()).getPath().equals(path);
    }

    /** True if the stack is a water bottle. */
    public static boolean isWaterBottle(net.minecraft.world.item.ItemStack stack) {
        if (!stack.is(net.minecraft.world.item.Items.POTION)) {
            return false;
        }
        //? if >=1.20.5 {
        net.minecraft.world.item.alchemy.PotionContents contents = stack.get(net.minecraft.core.component.DataComponents.POTION_CONTENTS);
        return contents != null && contents.is(net.minecraft.world.item.alchemy.Potions.WATER);
        //?} else {
        return net.minecraft.world.item.alchemy.PotionUtils.getPotion(stack) == net.minecraft.world.item.alchemy.Potions.WATER;
        //?}
    }

    /**
     * True only for a cell that actually holds fluid as its own block (water/lava source or
     * flow), not for a waterlogged solid.
     *
     * <p>{@code BlockState#getFluidState()} is non-empty for every waterlogged block too
     * ({@code waterlogged=true} carries a still-water fluid state), so using it as "this cell is
     * liquid" made 含水台阶 count as open air: the pickaxe piston refused to mine it, the recoil
     * piston pushed through it instead of recoiling, and the gravity piston's chain ran through
     * it. The block class is the reliable test — a fluid cell is a {@code LiquidBlock}; a
     * waterlogged solid is its own block with a fluid state attached.</p>
     */
    public static boolean isLiquidCell(net.minecraft.world.level.block.state.BlockState state) {
        return state.getBlock() instanceof net.minecraft.world.level.block.LiquidBlock;
    }

    /** Whether the entity drops gamerule is enabled (GameRules moved packages across versions). */
    public static boolean entityDropsEnabled(net.minecraft.server.level.ServerLevel level) {
        //? if <1.21.11 {
        return level.getGameRules().getBoolean(net.minecraft.world.level.GameRules.RULE_DOENTITYDROPS);
        //?} else {
        return level.getGameRules().get(net.minecraft.world.level.gamerules.GameRules.ENTITY_DROPS);
        //?}
    }

    /** Registry key for a block of this mod (newer versions need it set on Properties). */
    public static net.minecraft.resources.ResourceKey<net.minecraft.world.level.block.Block> blockKey(String path) {
        return net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.BLOCK, id(path));
    }

    /** ResourceKey of the vanilla redstone creative tab (CreativeModeTabs fields differ across versions). */
    public static net.minecraft.resources.ResourceKey<net.minecraft.world.item.CreativeModeTab> redstoneTabKey() {
        //? if >=1.20.5 {
        // The vanilla tab's registry id lives in the minecraft namespace (CreativeModeTabs#REDSTONE_BLOCKS
        // is private) — our own namespace made the fabric event bind to a tab that does not exist.
        return net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.CREATIVE_MODE_TAB, mcId("redstone_blocks"));
        //?} else {
        return null;
        //?}
    }

    /** Registry key for the projectile entity (ResourceKey.create needs the version id type). */
    //? if <1.21.11 {
    public static net.minecraft.resources.ResourceKey<net.minecraft.world.entity.EntityType<?>> entityTypeKey(ResourceLocation id) {
        return net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENTITY_TYPE, id);
    }
    //?} else {
    public static net.minecraft.resources.ResourceKey<net.minecraft.world.entity.EntityType<?>> entityTypeKey(Identifier id) {
        return net.minecraft.resources.ResourceKey.create(net.minecraft.core.registries.Registries.ENTITY_TYPE, id);
    }
    //?}

    /** Drops the block item for an entity (spawnAtLocation signatures differ across versions). */
    public static void spawnBlockDrop(net.minecraft.world.entity.Entity entity, net.minecraft.server.level.ServerLevel level, net.minecraft.world.level.block.Block block) {
        //? if >=1.20.5 {
        entity.spawnAtLocation(level, block);
        //?} else {
        entity.spawnAtLocation(new net.minecraft.world.item.ItemStack(block));
        //?}
    }

    /** Level's random source (field vs accessor differs across versions). */
    public static net.minecraft.util.RandomSource pdRandom(net.minecraft.world.level.Level level) {
        //? if >=26.1 {
        return level.getRandom();
        //?} else {
        return level.random;
        //?}
    }

    /** Vanilla-TNT-style explosion in place (radius 4, destructive interaction). */
    public static void explodeTnt(net.minecraft.server.level.ServerLevel level, net.minecraft.core.BlockPos pos) {
        net.minecraft.world.phys.Vec3 center = net.minecraft.world.phys.Vec3.atCenterOf(pos);
        level.explode(null, center.x, center.y, center.z, 4.0F, net.minecraft.world.level.Level.ExplosionInteraction.TNT);
    }

    /** Dimension id as a string (the ResourceKey accessor was renamed in 1.21.11). */
    public static String dimensionId(net.minecraft.server.level.ServerLevel level) {
        //? if <1.21.11 {
        return level.dimension().location().toString();
        //?} else {
        return level.dimension().identifier().toString();
        //?}
    }

    /** Whether an NBT compound carries a nested compound under the given key (API moved in 1.21.2). */
    public static boolean hasCompound(net.minecraft.nbt.CompoundTag tag, String key) {
        //? if <1.21.2 {
        return tag.contains(key, net.minecraft.nbt.Tag.TAG_COMPOUND);
        //?} else {
        return tag.get(key) instanceof net.minecraft.nbt.CompoundTag;
        //?}
    }

    /** World floor (renamed from getMinBuildHeight in 1.20). */
    public static int minBuildHeight(net.minecraft.world.level.LevelHeightAccessor level) {
        //? if <1.20 {
        return level.getMinBuildHeight();
        //?} else {
        return level.getMinY();
        //?}
    }

    /** World ceiling (renamed from getMaxBuildHeight in 1.20). */
    public static int maxBuildHeight(net.minecraft.world.level.LevelHeightAccessor level) {
        //? if <1.20 {
        return level.getMaxBuildHeight();
        //?} else {
        return level.getMaxY();
        //?}
    }
}
