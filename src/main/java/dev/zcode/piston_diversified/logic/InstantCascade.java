package dev.zcode.piston_diversified.logic;

import dev.zcode.piston_diversified.PdHelpers;
import dev.zcode.piston_diversified.PistonDiversified;
import it.unimi.dsi.fastutil.ints.IntArrayList;
import it.unimi.dsi.fastutil.longs.Long2ByteOpenHashMap;
import it.unimi.dsi.fastutil.longs.Long2IntMap;
import it.unimi.dsi.fastutil.longs.Long2IntOpenHashMap;
import it.unimi.dsi.fastutil.longs.Long2ObjectOpenHashMap;
import it.unimi.dsi.fastutil.longs.LongArrayList;
import java.util.ArrayDeque;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;

/**
 * Superko-like "global sameness" guard for the instant pistons (瞬时活塞 / 瞬时黏塞).
 *
 * <p>An instant piston executes its push/pull event synchronously inside the update cascade that
 * triggered it (see {@code InstantPistonBlock}). This class spans that synchronous cascade:
 * it opens when the first instant piston event is attempted, records every block-state change
 * made during the cascade (including changes made by other blocks — those are only recorded and
 * never rejected), and closes once the outermost event has returned and the neighbor-update loop
 * has drained.</p>
 *
 * <p>Before an instant piston push/pull event is executed, the current configuration of
 * <em>every block touched so far in this cascade</em> is compared with every earlier moment of the
 * same cascade. The comparison is global: a block not yet touched at an earlier moment counts with
 * the state it had before the cascade first changed it (its initial value), so returning to the
 * initial world state is recognized as a repeat as well. If the configuration is exactly identical
 * to an earlier moment, the whole event fails (nothing is written, no updates or sound are sent)
 * and that piston is barred from executing the same event kind (extend vs. retract) for the rest
 * of this cascade. Repeated attempts are rejected silently.</p>
 *
 * <p>Recording is driven by {@code LevelSetBlockMixin}; the cascade lifetime also needs the
 * neighbor-update loop depth from {@code CollectingNeighborUpdaterMixin} because a piston event
 * triggered from inside {@code CollectingNeighborUpdater} returns before the updates it queued are
 * processed by the outer run loop.</p>
 */
public final class InstantCascade {
    /** Same caps as the Superko mod: beyond them the cascade is passed through unjudged. */
    private static final int MAX_TOUCHED = 65536;
    private static final int MAX_MOMENTS = 65536;
    private static final int MAX_VERIFICATIONS = 1 << 20;

    private static final ThreadLocal<State> ACTIVE = new ThreadLocal<>();
    private static final ThreadLocal<ArrayDeque<Mark>> MARKS = ThreadLocal.withInitial(ArrayDeque::new);
    private static final ThreadLocal<Integer> LOOP_DEPTH = ThreadLocal.withInitial(() -> 0);

    private InstantCascade() {
    }

    /** One in-flight {@code Level.setBlock} call: its position and the state it is replacing. */
    private static final class Mark {
        final long pos;
        final int oldId;

        Mark(long pos, int oldId) {
            this.pos = pos;
            this.oldId = oldId;
        }
    }

    private static final class State {
        final Level level;
        final Long2IntOpenHashMap touched = new Long2IntOpenHashMap();
        final Long2IntOpenHashMap initial = new Long2IntOpenHashMap();
        final Long2ObjectOpenHashMap<LongArrayList> writes = new Long2ObjectOpenHashMap<>();
        final Long2ObjectOpenHashMap<IntArrayList> momentsByDelta = new Long2ObjectOpenHashMap<>();
        final IntArrayList momentStep = new IntArrayList();
        final LongArrayList momentDelta = new LongArrayList();
        final Long2ByteOpenHashMap rejected = new Long2ByteOpenHashMap();
        long initialHash;
        long currentHash;
        long deltaHash;
        int step;
        int eventDepth;
        int verificationChecks;
        boolean bypass;

        State(Level level) {
            this.level = level;
            this.rejected.defaultReturnValue((byte) 0);
            // Baseline moment: the world as it was before the cascade touched anything. Its delta
            // hash is 0; once keys are touched, its effective hash over the current touched set is
            // exactly initialHash.
            addMoment(0, 0L);
        }

        void addMoment(int atStep, long delta) {
            int moment = this.momentStep.size();
            this.momentStep.add(atStep);
            this.momentDelta.add(delta);
            this.momentsByDelta.computeIfAbsent(delta, k -> new IntArrayList(2)).add(moment);
        }

        void recordChange(long pos, int oldId, int newId) {
            int previous = this.touched.get(pos);
            boolean fresh = !this.touched.containsKey(pos);
            if (fresh) {
                this.touched.put(pos, newId);
                this.initial.put(pos, oldId);
                LongArrayList history = new LongArrayList(4);
                history.add(oldId & 0xFFFFFFFFL); // step 0: initial value
                this.writes.put(pos, history);
                this.initialHash ^= hashOf(pos, oldId);
                this.currentHash ^= hashOf(pos, newId);
                this.deltaHash ^= hashOf(pos, oldId) ^ hashOf(pos, newId);
            } else {
                this.touched.put(pos, newId);
                this.currentHash ^= hashOf(pos, previous) ^ hashOf(pos, newId);
                this.deltaHash ^= hashOf(pos, previous) ^ hashOf(pos, newId);
            }
            this.step++;
            this.writes.get(pos).add(((long) this.step << 32) | (newId & 0xFFFFFFFFL));

            if (this.touched.size() > MAX_TOUCHED || this.momentStep.size() >= MAX_MOMENTS) {
                enterBypass("touched=" + this.touched.size() + ", moments=" + this.momentStep.size());
                return;
            }
            addMoment(this.step, this.deltaHash);
        }

        int findRepeatedMoment() {
            if (this.step == 0) {
                return -1;
            }
            long targetDelta = this.currentHash ^ this.initialHash;
            IntArrayList bucket = this.momentsByDelta.get(targetDelta);
            if (bucket == null) {
                return -1;
            }
            for (int i = 0; i < bucket.size(); i++) {
                int moment = bucket.getInt(i);
                // Only moments strictly before the current state count as a repetition. The latest
                // moment is the current state itself; without this every attempt after any change
                // would match it.
                if (this.momentStep.getInt(moment) >= this.step) {
                    continue;
                }
                if (this.verificationChecks + this.touched.size() > MAX_VERIFICATIONS) {
                    enterBypass("verification budget (" + this.verificationChecks + " checks)");
                    return -1;
                }
                this.verificationChecks += this.touched.size();
                if (matchesMoment(moment)) {
                    return moment;
                }
            }
            return -1;
        }

        boolean matchesMoment(int moment) {
            int atStep = this.momentStep.getInt(moment);
            for (Long2IntMap.Entry entry : this.touched.long2IntEntrySet()) {
                if (valueAt(entry.getLongKey(), atStep) != entry.getIntValue()) {
                    return false;
                }
            }
            return true;
        }

        int valueAt(long key, int atStep) {
            LongArrayList history = this.writes.get(key);
            if (history == null) {
                return 0;
            }
            int lo = 0;
            int hi = history.size() - 1;
            while (lo < hi) {
                int mid = (lo + hi + 1) >>> 1;
                if ((int) (history.getLong(mid) >>> 32) <= atStep) {
                    lo = mid;
                } else {
                    hi = mid - 1;
                }
            }
            return (int) history.getLong(lo);
        }

        void enterBypass(String detail) {
            if (this.bypass) {
                return;
            }
            this.bypass = true;
            PistonDiversified.LOGGER.warn(
                "[InstantPiston] Instant cascade too expensive to judge ({}); the rest of this cascade is passed through unjudged.",
                detail);
        }
    }

    // ------------------------------------------------------------------ cascade lifetime

    /** Called when an instant piston is about to attempt a push/pull event. */
    public static void enterEvent(Level level) {
        State state = ACTIVE.get();
        if (state == null) {
            state = new State(level);
            ACTIVE.set(state);
            MARKS.get().clear();
        }
        state.eventDepth++;
    }

    /** Called when that attempt (including all nested work) has returned. */
    public static void exitEvent() {
        State state = ACTIVE.get();
        if (state == null) {
            return;
        }
        if (state.eventDepth > 0) {
            state.eventDepth--;
        }
        maybeEnd();
    }

    public static void enterUpdateLoop() {
        LOOP_DEPTH.set(LOOP_DEPTH.get() + 1);
    }

    public static void exitUpdateLoop() {
        int depth = LOOP_DEPTH.get();
        if (depth > 0) {
            LOOP_DEPTH.set(depth - 1);
        }
        maybeEnd();
    }

    private static void maybeEnd() {
        State state = ACTIVE.get();
        if (state != null && state.eventDepth == 0 && LOOP_DEPTH.get() == 0) {
            ACTIVE.remove();
            MARKS.get().clear();
        }
    }

    // ------------------------------------------------------------------ recording (Level.setBlock)

    /** True while a server-side cascade on this level is collecting block changes. */
    public static boolean isRecording(Level level) {
        State state = ACTIVE.get();
        return state != null && state.level == level && !state.bypass;
    }

    /** HEAD of {@code Level.setBlock}: remember the state this call is replacing. */
    public static void onSetBlockHead(Level level, BlockPos pos) {
        State state = ACTIVE.get();
        if (state == null || state.level != level || state.bypass) {
            return;
        }
        if (pos.getY() < PdHelpers.minBuildHeight(level) || pos.getY() > PdHelpers.maxBuildHeight(level)) {
            return; // out-of-bounds setBlock fails before the chunk write; never reaches the record hook
        }
        MARKS.get().push(new Mark(pos.asLong(), Block.getId(level.getBlockState(pos))));
    }

    /**
     * Right after the chunk write inside {@code Level.setBlock}: pop the matching mark and record
     * the actual new state. No-op writes are ignored.
     */
    public static void onSetBlockWritten(Level level, BlockPos pos) {
        State state = ACTIVE.get();
        if (state == null || state.level != level) {
            return;
        }
        long key = pos.asLong();
        ArrayDeque<Mark> marks = MARKS.get();
        while (!marks.isEmpty() && marks.peek().pos != key) {
            marks.pop();
        }
        if (marks.isEmpty()) {
            return;
        }
        Mark mark = marks.pop();
        int oldId = mark.oldId;
        // If an outer setBlock for the same cell is still pending (its onRemove/onPlace nested
        // another write to the same cell), the oldest pending mark holds the true pre-cascade value.
        for (Mark pending : marks) {
            if (pending.pos == key) {
                oldId = pending.oldId;
            }
        }
        int newId = Block.getId(level.getBlockState(pos));
        if (newId == oldId) {
            return;
        }
        state.recordChange(key, oldId, newId);
    }

    // ------------------------------------------------------------------ judgment (instant piston events)

    /**
     * Whether an instant piston event may run now. {@code kind} is 0 for extend, 1 for retract
     * (block event ids 1 and 2 are both the retract event).
     */
    public static boolean admitEvent(Level level, BlockPos pos, int kind) {
        State state = ACTIVE.get();
        if (state == null || state.level != level || state.bypass) {
            return true;
        }
        long key = pos.asLong();
        int bit = 1 << kind;
        byte mask = state.rejected.get(key);
        if ((mask & bit) != 0) {
            return false;
        }
        int moment = state.findRepeatedMoment();
        if (moment >= 0) {
            state.rejected.put(key, (byte) (mask | bit));
            PistonDiversified.LOGGER.info(
                "[InstantPiston] Rejected {} event at {}: configuration repeats moment #{} of the instant cascade;"
                    + " this event kind is barred for the rest of the cascade.",
                kind == 0 ? "extend" : "retract", pos.toShortString(), moment);
            return false;
        }
        return true;
    }

    private static long hashOf(long pos, int stateId) {
        return mix(pos ^ (0x9E3779B97F4A7C15L * stateId));
    }

    private static long mix(long x) {
        x ^= (x >>> 33);
        x *= 0xFF51AFD7ED558CCDL;
        x ^= (x >>> 33);
        x *= 0xC4CEB9FE1A85EC53L;
        x ^= (x >>> 33);
        return x;
    }
}
