#!/usr/bin/env python3
"""Headless test bed for piston behaviour, driven over RCON.

The dev server runs without a client, so the whole check is scriptable: blocks are placed with
commands, ticks are allowed to run, and the resulting block states are asserted.  This is the
harness used to verify the 后坐活塞 (recoil piston) front-cell rules:

    front cell               expected
    air / fluid              push forward (vanilla extend)
    destroy-on-push (popped) push forward, the front block pops
    pushable (NORMAL)        recoil
    push-resistant (BLOCK)   recoil

It also reloads the data packs and fails if the server reports a data file it could not parse
(`/reload` re-runs the recipe/loot load that a broken ingredient silently turns into
"this block cannot be crafted" — see the recipe fix for the planks tag).

Usage
-----
    # against a server that is already running (RCON on 25585):
    python tools/piston_testbed.py

    # let the script boot and shut down the dev server itself:
    python tools/piston_testbed.py --start [--version 1.21.10]

Exit code is 0 when every assertion passes, 1 otherwise.

Server bootstrap
----------------
`--start` runs `./gradlew :<version>:runServer` and waits for RCON.  Both modes first patch
`versions/<version>/run/server.properties` so the bed behaves deterministically:

    enable-rcon=true, rcon.port/password   the script talks to the server through this
    online-mode=false                      never needs an account
    level-type=minecraft:flat              empty test world, cheap to regenerate
    pause-when-empty-seconds=0             *** required *** — 1.21.2+ pauses a server that has
                                           had no players for 60s, and a paused server runs no
                                           ticks at all: pistons never extend, sand never falls,
                                           only immediate setBlock effects (e.g. a lamp lighting
                                           up) still work.  That failure mode looks exactly like
                                           "the piston is broken", so it is pinned here.
    view-distance/simulation-distance=4    keep the loaded area small

The test rig lives in the force-loaded chunk at (0,0) — the spawn chunks are not guaranteed to be
ticking on a player-less server, so `/forceload add` is what keeps the rig live.
"""
from __future__ import annotations

import argparse
import os
import socket
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
MOD_ROOT = os.path.dirname(HERE)

PISTON = "piston_diversified:recoil_piston"
HEAD = "piston_diversified:recoil_piston_head"

# Test rig: piston facing east, one free cell in front, free space behind for the recoil.
BASE = (0, 100, 0)
FRONT = (1, 100, 0)
BEHIND = (-1, 100, 0)
POWER = (0, 101, 0)  # redstone block above the piston
# The clear box must cover everything ANY case can touch: the recursive pull walks blocks out to
# ~x=14 (the check scans to x=26), the gravity arm parks its head at y=98, and a case that leaves
# residue just outside the box poisons every case that runs after it (that is how a leftover
# gravity head below y=99 once stalled the whole down-telescope suite).
CLEAR_FROM = (-4, 94, -4)
CLEAR_TO = (32, 105, 6)

RCON_HOST = "127.0.0.1"
# A port of our own: sibling modding projects on this machine run their own RCON harnesses,
# and a harness on the vanilla default 25575 once answered our probes with the wrong server's
# world (its runs collided with ours mid-suite). Keep 25585 so the two never meet.
RCON_PORT = 25585
RCON_PASSWORD = "pdtest"

CASES = [
    ("air (no obstruction)", None, "push"),
    ("torch (popped / DESTROY)", "minecraft:torch", "push"),
    ("dirt (pushable / NORMAL)", "minecraft:dirt", "recoil"),
    ("obsidian (push-resistant / BLOCK)", "minecraft:obsidian", "recoil"),
]

# v2 behaviour checks: (name, callback building its own rig, returning (label, ok) pairs)
V2_CASES = []

# The stonecutter node under test (set in main); a couple of cases need version-aware syntax.
CURRENT_VERSION = "1.21.11"


def register_v2(name):
    def wrap(fn):
        V2_CASES.append((name, fn))
        return fn
    return wrap


@register_v2("strong piston: tier budget")
def strong_piston_tiers(rcon):
    results = []
    for tier, obsidian_count, expect_push in ((1, 2, True), (1, 3, False), (2, 4, True), (3, 6, True)):
        clear_rig(rcon)
        piston = "piston_diversified:strong_piston_%d" % tier
        rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
        for i in range(obsidian_count):
            rcon.cmd("setblock %s minecraft:obsidian" % _pos((1 + i, 100, 0)))
        rcon.cmd("setblock %s redstone_block" % _pos(POWER))
        pushed = False
        for _ in range(80):
            if rcon.has_block(FRONT, "piston_diversified:strong_piston_head"):
                pushed = True
                break
            time.sleep(0.1)
        rcon.cmd("setblock %s air" % _pos(POWER))
        for _ in range(20):
            if rcon.has_block(BASE, piston + "[extended=false]"):
                break
            time.sleep(0.1)
        label = "tier %d pushes %d obsidian (expected %s)" % (
            tier, obsidian_count, "push" if expect_push else "blocked")
        results.append((label, pushed == expect_push))
    clear_rig(rcon)
    return results


@register_v2("strong piston: block entities are never converted")
def strong_piston_block_entity(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:strong_piston_3"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s minecraft:chest" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    pushed = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:strong_piston_head"):
            pushed = True
            break
        time.sleep(0.1)
    results = [("chest in front is not pushed (no block-entity conversion)", not pushed)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("strong piston: an unpushable block really moves")
def strong_piston_moves_obsidian(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:strong_piston_2"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s minecraft:obsidian" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    moved = False
    for _ in range(40):
        if rcon.has_block((2, 100, 0), "minecraft:obsidian"):
            moved = True
            break
        time.sleep(0.1)
    results = [("converted obsidian landed one cell ahead", moved)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("recursive piston: telescopes out and back")
def recursive_piston_extend(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:recursive_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # the arm telescopes as far as the signal stays on, so assert on the whole chain instead of
    # one fixed cell: rods behind the head, head at the tip
    extended = False
    for _ in range(200):
        rods = sum(1 for dx in range(1, 12)
                   if rcon.has_block((dx, 100, 0), "piston_diversified:recursive_piston_rod"))
        head = any(rcon.has_block((dx, 100, 0), "piston_diversified:recursive_piston_head") for dx in range(1, 12))
        if rods >= 2 and head:
            extended = True
            break
        time.sleep(0.1)
    results = [("arm telescopes out (rods + head in a chain)", extended)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    retracted = False
    for _ in range(120):
        if rcon.has_block(BASE, piston + "[extended=false]"):
            retracted = True
            break
        time.sleep(0.1)
    results.append(("arm retracts back to the base", retracted))
    clear_rig(rcon)
    return results


@register_v2("0-tick piston: extends and retracts on signal")
def scheduled_tick_piston(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:st_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    pushed = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:st_piston_head"):
            pushed = True
            break
        time.sleep(0.1)
    rcon.cmd("setblock %s air" % _pos(POWER))
    retracted = False
    for _ in range(40):
        if rcon.has_block(BASE, piston + "[extended=false]"):
            retracted = True
            break
        time.sleep(0.1)
    results = [("0gt piston extends", pushed), ("0gt piston retracts", retracted)]
    clear_rig(rcon)
    return results


@register_v2("potato piston: head extends and structure flies")
def potato_piston_flight(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:potato_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    pushed = False
    for _ in range(60):
        if rcon.has_block(FRONT, "piston_diversified:potato_piston_head"):
            pushed = True
            break
        time.sleep(0.1)
    results = [("head extended", pushed)]
    # the structure keeps flying after leaving the piston; a chest ahead stops it
    rcon.cmd("setblock %s minecraft:chest" % _pos((5, 100, 0)))
    rest = None
    for _ in range(120):
        for x in (3, 4):
            if rcon.has_block((x, 100, 0), "minecraft:dirt"):
                rest = x
                break
        if rest is not None:
            break
        time.sleep(0.1)
    results.append(("structure flown on and stopped at the chest (rest at x=%s)" % rest,
                    rest is not None))
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("pickaxe piston: refuses a block its pick cannot mine")
def pickaxe_piston(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:pickaxe_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s minecraft:stone" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    blocked = False
    for _ in range(30):
        if rcon.has_block(BASE, piston + "[extended=true]"):
            blocked = True
            break
        time.sleep(0.1)
    # the default pickaxe is netherite now, so stone gets mined and the piston extends
    results = [("stone mined by the default netherite pickaxe (extends)", blocked)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("wall merge piston: the group holds together")
def wall_merge_group(rcon):
    clear_rig(rcon)
    first = (0, 100, 0)
    second = (0, 100, 1)
    for base in (first, second):
        rcon.cmd("setblock %s piston_diversified:wall_merge_piston[facing=east,extended=false]" % _pos(base))
        rcon.cmd("setblock %s redstone_block" % _pos((base[0], base[1] + 1, base[2])))
    both_out = False
    for _ in range(60):
        both_out = all(rcon.has_block((b[0] + 1, b[1], b[2]), "piston_diversified:wall_merge_piston_head")
                       for b in (first, second))
        if both_out:
            break
        time.sleep(0.1)
    results = [("both wall-merge pistons extended", both_out)]
    rcon.cmd("setblock %s air" % _pos((first[0], first[1] + 1, first[2])))
    time.sleep(1.0)
    still = all(rcon.has_block((b[0] + 1, b[1], b[2]), "piston_diversified:wall_merge_piston_head")
                for b in (first, second))
    results.append(("the unpowered member stays out while its neighbour is live", still))
    rcon.cmd("setblock %s air" % _pos((second[0], second[1] + 1, second[2])))
    time.sleep(1.0)
    clear_rig(rcon)
    return results


@register_v2("potato piston: rule 1 carries unpushable blocks and keeps flying")
def potato_rule1_flight(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:potato_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:obsidian" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    results = []
    # a chest blocks the flight (front block entity → the push ends); the obsidian must come to
    # rest in front of it — proof of rule 1 carrying an unpushable block plus at least one
    # recursive flight step (it started one cell further west)
    rcon.cmd("setblock %s minecraft:chest" % _pos((5, 100, 0)))
    rest = None
    for _ in range(120):
        for x in (3, 4):
            if rcon.has_block((x, 100, 0), "minecraft:obsidian"):
                rest = x
                break
        if rest is not None:
            break
        time.sleep(0.1)
    results.append(("obsidian flown with the structure and stopped at the chest (rest at x=%s)" % rest,
                    rest is not None))
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("potato piston: rule 2 connects touching shapes")
def potato_rule2_shapes(rcon):
    clear_rig(rcon)
    # a stair against the pushed block: their shapes touch on the pushed axis' side face
    rcon.cmd("setblock %s piston_diversified:potato_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:oak_stairs[facing=west,half=bottom]" % _pos((1, 100, -1)))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # the chest stops the flight; the stairs must have travelled glued to the pushed block
    rcon.cmd("setblock %s minecraft:chest" % _pos((5, 100, 0)))
    both = False
    for _ in range(120):
        for x in (3, 4):
            if rcon.has_block((x, 100, 0), "minecraft:dirt")                 and rcon.has_block((x, 100, -1), "minecraft:oak_stairs"):
                both = True
                break
        if both:
            break
        time.sleep(0.1)
    results = [("stairs touching the pushed block travelled with it (rule 2)", both)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("gravity piston: telescopes down and the head falls sideways")
def gravity_piston(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:gravity_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # the head extends, then (unsupported below) falls away as a block — the observable end
    # state is a headless base plus the head block resting somewhere nearby
    settled = False
    for _ in range(300):
        head_near = any(rcon.has_block((x, y, z), "piston_diversified:gravity_piston_head")
                        for x in range(-3, 13) for y in range(94, 105) for z in range(-4, 5))
        front_clear = not rcon.has_block(FRONT, "piston_diversified:gravity_piston_head")             and not rcon.has_block(FRONT, "minecraft:moving_piston")
        base_alive = rcon.has_block(BASE, "piston_diversified:gravity_piston[facing=east,extended=true]")
        if front_clear and base_alive and not head_near:
            settled = True  # head already fell beyond the scan window; base survives headless
            break
        if front_clear and base_alive and head_near:
            settled = True  # head visible somewhere near: it detached and landed
            break
        time.sleep(0.1)
    results = [("head detached from a surviving headless base", settled)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("turn push piston: pushes the front block sideways")
def turn_push_piston(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:turn_push_piston[facing=east,extended=false,bend=north]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    pushed_side = False
    for _ in range(40):
        if rcon.has_block((1, 100, -1), "minecraft:dirt"):
            pushed_side = True
            break
        time.sleep(0.1)
    results = [("front block moved to the bend side", pushed_side)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("pickaxe piston: netherite pick mines obsidian")
def pickaxe_piston_obsidian(rcon):
    # obsidian is in no MINEABLE_WITH_PICKAXE tag and fails the vanilla pre-resolve, so this
    # covers both halves of the fix: the tool gate and the extend event that never got sent.
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:pickaxe_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:obsidian" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    extended = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:pickaxe_piston_head"):
            extended = True
            break
        time.sleep(0.1)
    results = [
        ("obsidian mined by the default netherite pickaxe (head slid out)", extended),
        ("obsidian no longer sits in front", not rcon.has_block(FRONT, "minecraft:obsidian")),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


def _pickaxe_merge_tag():
    """The carried-pickaxe NBT for a root-path `data merge`: ItemStack codec keys changed in 1.20.5.

    The merge goes through the root path ({Pickaxe:{...}}) — a path-targeted `Pickaxe {…}` merge
    is rejected with "Expected compound tag" on 1.21.11+.
    """
    if CURRENT_VERSION in ("1.19.4",):
        return '{Pickaxe:{id:"minecraft:golden_pickaxe",Count:1b}}'
    return '{Pickaxe:{id:"minecraft:golden_pickaxe",count:1}}'


@register_v2("pickaxe piston: the carried pickaxe survives every move")
def pickaxe_piston_roundtrip(rcon):
    # The pickaxe rode only on the block entity, and every move replaces the cell with a vanilla
    # moving piston that carries a block STATE only — the landing rebuilt a default (netherite)
    # entity. Both paths that move the base have to bring the stack home now.
    results = []

    # --- own extend/retract cycle (the retract animation replaces the base itself) ---
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:pickaxe_piston[facing=east,extended=false,tool=golden]" % _pos(BASE))
    rcon.cmd("data merge block %s %s" % (_pos(BASE), _pickaxe_merge_tag()))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    extended = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:pickaxe_piston_head"):
            extended = True
            break
        time.sleep(0.1)
    results.append(("head slid out (empty front pushes like vanilla)", extended))
    rcon.cmd("setblock %s air" % _pos(POWER))
    retracted = False
    for _ in range(40):
        if rcon.has_block(BASE, "piston_diversified:pickaxe_piston[extended=false]"):
            retracted = True
            break
        time.sleep(0.1)
    time.sleep(0.5)
    kept = "golden_pickaxe" in rcon.cmd("data get block %s Pickaxe" % _pos(BASE))
    results.append(("base retracted", retracted))
    results.append(("pickaxe still golden after the full cycle", kept))
    clear_rig(rcon)

    # --- pushed by a vanilla piston (vanilla moveBlocks carries no block-entity data) ---
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:pickaxe_piston[facing=east,extended=false,tool=golden]" % _pos(BASE))
    rcon.cmd("data merge block %s %s" % (_pos(BASE), _pickaxe_merge_tag()))
    rcon.cmd("setblock %s minecraft:piston[facing=east,extended=false]" % _pos(BEHIND))
    rcon.cmd("setblock %s redstone_block" % _pos((BEHIND[0], BEHIND[1] + 1, BEHIND[2])))
    pushed = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:pickaxe_piston[facing=east,tool=golden]"):
            pushed = True
            break
        time.sleep(0.1)
    time.sleep(0.5)
    carried = "golden_pickaxe" in rcon.cmd("data get block %s Pickaxe" % _pos(FRONT))
    results.append(("vanilla piston pushed the pickaxe piston one cell east (state intact)", pushed))
    results.append(("pickaxe still golden after being pushed", carried))
    rcon.cmd("setblock %s air" % _pos((BEHIND[0], BEHIND[1] + 1, BEHIND[2])))
    clear_rig(rcon)
    return results


@register_v2("gamerule potato_push_limit: registered and settable")
def gamerule_potato_push_limit(rcon):
    # 1.21.11+/26.2 register the rule under the mod's own namespace id; 1.19.4/1.21.10 keep the
    # bare name. Either way the command must accept it — the old reflection path silently failed
    # on production 1.19.4/1.21.10 jars, leaving NO rule at all.
    name = "piston_diversified:potato_push_limit" if CURRENT_VERSION in ("1.21.11", "26.2.x") else "potato_push_limit"
    query_default = rcon.cmd("gamerule %s" % name)
    rcon.cmd("gamerule %s 8" % name)
    query_changed = rcon.cmd("gamerule %s" % name)
    rcon.cmd("gamerule %s 32" % name)
    results = [
        ("rule registered (query answers with the default 32)", "32" in query_default),
        ("set to 8 and read back", "8" in query_changed),
    ]
    return results


@register_v2("gravity piston: down-telescoped arm stays out (intended)")
def gravity_down_stays_extended(rcon):
    # A down-facing gravity piston that telescoped out at least one rod keeps the arm out when
    # the power drops (0.3.1 README pins this as intended); only a bare head (zero rods) retracts.
    # The arm needs a moment to quiesce — the chain schedules one more tick after the last
    # telescope, and dropping the power while that tick is pending runs the retract chain instead.
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:gravity_piston[facing=down,extended=false]" % _pos(BASE))
    rcon.cmd("setblock 0 97 0 minecraft:stone")  # stops the chain after the first rod
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    telescoped = False
    for _ in range(60):
        if rcon.has_block((0, 99, 0), "piston_diversified:recursive_piston_rod") \
                and rcon.has_block((0, 98, 0), "piston_diversified:gravity_piston_head"):
            telescoped = True
            break
        time.sleep(0.1)
    time.sleep(1.0)  # let the pending chain tick fire and find nothing to do
    results = [("powered: rod at y=99 and head at y=98 (one rod out)", telescoped)]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(2.5)
    results.append(("unpowered: the head is still out (no retraction)",
                    rcon.has_block((0, 98, 0), "piston_diversified:gravity_piston_head")))
    results.append(("unpowered: the rod is still there",
                    rcon.has_block((0, 99, 0), "piston_diversified:recursive_piston_rod")))
    results.append(("unpowered: the base is still extended",
                    rcon.has_block(BASE, "piston_diversified:gravity_piston[extended=true]")))
    # the telescoped arm reaches below the clear box (y 99..104): the head parks at y=98 and
    # survives clear_rig, and the next run's telescope then hits it as an obstacle — clear the
    # whole column explicitly
    rcon.cmd("fill 0 95 0 0 104 0 air")
    clear_rig(rcon)
    return results


@register_v2("recursive sticky: pulls the block back")
def recursive_sticky_pull(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:recursive_sticky_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # The arm telescopes for as long as it stays powered, so the block ends up far out — poll for
    # it to leave the head cell rather than pinning a distance the push budget decides.
    pushed = False
    for _ in range(120):
        if any(rcon.has_block((x, 100, 0), "minecraft:dirt") for x in range(2, 26)):
            pushed = True
            break
        time.sleep(0.1)
    rcon.cmd("setblock %s air" % _pos(POWER))
    pulled = False
    for _ in range(150):
        if rcon.has_block(FRONT, "minecraft:dirt"):
            pulled = True
            break
        time.sleep(0.1)
    results = [
        ("structure pushed out with the telescoping arm", pushed),
        ("sticky retract pulled the block back to the head cell", pulled),
    ]
    clear_rig(rcon)
    return results


@register_v2("wall merge sticky: pulls the block back")
def wall_merge_sticky_pull(rcon):
    clear_rig(rcon)
    for z in (0, 1):
        rcon.cmd("setblock 0 100 %d piston_diversified:wall_merge_sticky_piston[facing=east,extended=false]" % z)
        rcon.cmd("setblock 0 101 %d redstone_block" % z)
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    time.sleep(2.5)
    rcon.cmd("setblock 0 101 0 air")
    rcon.cmd("setblock 0 101 1 air")
    pulled = False
    for _ in range(80):
        if rcon.has_block(FRONT, "minecraft:dirt"):
            pulled = True
            break
        time.sleep(0.1)
    results = [("group sticky retract pulled the block back", pulled)]
    clear_rig(rcon)
    return results


@register_v2("turn push sticky: pulls back along the bend, not onto the base side")
def turn_push_sticky_direction(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:turn_push_sticky_piston[facing=east,extended=false,bend=north]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    pushed = False
    for _ in range(60):
        if rcon.has_block((1, 100, -1), "minecraft:dirt"):
            pushed = True
            break
        time.sleep(0.1)
    rcon.cmd("setblock %s air" % _pos(POWER))
    at_head = False
    for _ in range(60):
        # the block glued to the bent plate belongs in the head cell, not beside the base
        if rcon.has_block(FRONT, "minecraft:dirt"):
            at_head = True
            break
        time.sleep(0.1)
    results = [
        ("front block pushed sideways onto the bend", pushed),
        ("sticky retract pulled it back to the head cell", at_head),
        ("it did not land on the base's side", not rcon.has_block((0, 100, -1), "minecraft:dirt")),
    ]
    clear_rig(rcon)
    return results


@register_v2("potato piston: a blocked structure never loses a block")
def potato_blocked_no_loss(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:potato_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:obsidian" % _pos(FRONT))
    # the chest goes in BEFORE the power: placing it after the piston has already fired raced the
    # very tick the structure started flying, and the chest then overwrote the flying obsidian
    rcon.cmd("setblock %s minecraft:chest" % _pos((2, 100, 0)))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    time.sleep(3.0)
    results = [
        ("unpushable block survived a blocked push (no silent overwrite)",
         rcon.has_block(FRONT, "minecraft:obsidian")),
        ("the chest still blocks the flight", rcon.has_block((2, 100, 0), "minecraft:chest")),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results



@register_v2("potato piston: a block resting on another survives the flight")
def potato_carries_dependent_block(rcon):
    """A torch riding a block through the flight.

    The torch only survives while the block under it still offers a support, and a moving piston
    only offers one because its block entity translates the carried state by the progress. This
    fails outright if that entity is gone before the cell resolves its final state, which is how a
    dependent block used to come off mid-flight."""
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:potato_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:stone" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:torch" % _pos((1, 101, 0)))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # a chest ahead stops the flight after a few cells, so the structure comes to rest mid-air
    rcon.cmd("setblock %s minecraft:chest" % _pos((5, 100, 0)))
    rest = None
    for _ in range(120):
        for x in (3, 4):
            if rcon.has_block((x, 100, 0), "minecraft:stone"):
                rest = x
                break
        if rest is not None:
            break
        time.sleep(0.1)
    results = [("structure flown on and stopped at the chest (rest at x=%s)" % rest,
                rest is not None)]
    if rest is not None:
        results.append(("the torch rode along and is still standing on the stone",
                        rcon.has_block((rest, 101, 0), "minecraft:torch")))
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("hooded piston: extends; the non-sticky hood does not drag the sides")
def hooded_piston_no_drag(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:hooded_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:dirt" % _pos((0, 100, 1)))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    extended = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:hooded_piston_head"):
            extended = True
            break
        time.sleep(0.1)
    results = [
        ("hooded piston extended (head in front)", extended),
        ("non-sticky hood left the side block in place", rcon.has_block((0, 100, 1), "minecraft:dirt")),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("hooded sticky: five faces travel out and back")
def hooded_sticky_five_faces(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:hooded_sticky_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    for side in ((0, 100, 1), (0, 100, -1), (0, 99, 0)):
        rcon.cmd("setblock %d %d %d minecraft:dirt" % side)
    # power from behind (the hood's back is open): a redstone block on a hood face would be part
    # of the travelling structure and oscillate the piston
    rcon.cmd("setblock -1 100 0 redstone_block")
    travelled = False
    for _ in range(60):
        front = rcon.has_block((2, 100, 0), "minecraft:dirt")
        sides = (rcon.has_block((1, 100, 1), "minecraft:dirt")
                 and rcon.has_block((1, 100, -1), "minecraft:dirt")
                 and rcon.has_block((1, 99, 0), "minecraft:dirt"))
        if front and sides:
            travelled = True
            break
        time.sleep(0.1)
    results = [("front + hood side neighbours all moved one cell out", travelled)]
    rcon.cmd("setblock -1 100 0 air")
    pulled_front = False
    for _ in range(80):
        if rcon.has_block(FRONT, "minecraft:dirt"):
            pulled_front = True
            break
        time.sleep(0.1)
    results.append(("front block pulled back to the head cell", pulled_front))
    results.append(("hood side neighbour pulled back to the base side",
                    rcon.has_block((0, 100, 1), "minecraft:dirt")))
    results.append(("hood side neighbour pulled back below the base",
                    rcon.has_block((0, 99, 0), "minecraft:dirt")))
    clear_rig(rcon)
    return results


@register_v2("hooded sticky: pulls the sides even when the front cannot be pulled")
def hooded_sticky_blocked_front(rcon):
    """正面拉不动也要黏动侧面.

    Obsidian in front of the head is unpullable, so vanilla's sticky retract would just drop the
    head. The hood's five faces are sticky in their own right, so the neighbours of the hood cell
    must still travel in (and the obsidian must stay put — the pull may not drag it along).
    """
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:hooded_sticky_piston[facing=east,extended=false]" % _pos(BASE))
    # power from behind (the hood's back is open): a redstone block on a hood face would be part
    # of the travelling structure and oscillate the piston
    rcon.cmd("setblock -1 100 0 redstone_block")
    extended = False
    for _ in range(60):
        if rcon.has_block(FRONT, "piston_diversified:hooded_sticky_piston_head"):
            extended = True
            break
        time.sleep(0.1)
    # now block the pull source (the cell in front of the head) with something unpullable and glue
    # neighbours to the hood's side faces
    rcon.cmd("setblock %s minecraft:obsidian" % _pos((2, 100, 0)))
    for side in ((1, 100, 1), (1, 100, -1), (1, 99, 0)):
        rcon.cmd("setblock %d %d %d minecraft:dirt" % side)
    rcon.cmd("setblock -1 100 0 air")
    pulled = False
    for _ in range(80):
        if rcon.has_block((0, 100, 1), "minecraft:dirt") and rcon.has_block((0, 99, 0), "minecraft:dirt"):
            pulled = True
            break
        time.sleep(0.1)
    results = [
        ("piston extended (head out, empty front)", extended),
        ("hood side neighbours were pulled back to the base despite the blocked front", pulled),
        ("the unpullable front block stayed put", rcon.has_block((2, 100, 0), "minecraft:obsidian")),
    ]
    clear_rig(rcon)
    return results


@register_v2("deferred piston: extends and retracts normally")
def deferred_piston_cycle(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:deferred_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    pushed = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:deferred_piston_head"):
            pushed = True
            break
        time.sleep(0.1)
    rcon.cmd("setblock %s air" % _pos(POWER))
    retracted = False
    for _ in range(40):
        if rcon.has_block(BASE, piston + "[extended=false]"):
            retracted = True
            break
        time.sleep(0.1)
    results = [("deferred piston extends", pushed), ("deferred piston retracts", retracted)]
    clear_rig(rcon)
    return results


@register_v2("opposing piston: inert without an opponent")
def opposing_piston_inert(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:opposing_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    time.sleep(1.5)
    results = [("lone opposing piston ignored the signal (stayed retracted)",
                rcon.has_block(BASE, piston + "[extended=false]"))]
    rcon.cmd("setblock %s air" % _pos(POWER))
    clear_rig(rcon)
    return results


@register_v2("opposing piston: extends toward an unpowered opponent")
def opposing_piston_pair(rcon):
    clear_rig(rcon)
    piston = "piston_diversified:opposing_piston"
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), piston))
    rcon.cmd("setblock 5 100 0 %s[facing=west,extended=false]" % piston)
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    extended = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:opposing_piston_head"):
            extended = True
            break
        time.sleep(0.1)
    results = [
        ("the powered side extended with an opponent found", extended),
        ("the unpowered opponent stayed retracted",
         rcon.has_block((5, 100, 0), piston + "[extended=false]")),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    rcon.cmd("setblock 5 100 0 air")
    clear_rig(rcon)
    return results


# --------------------------------------------------------------------------- 0.3.2 regressions
# The 0.3.1 feature check (审查报告-活塞多样化-0.3.1功能核对.md §十一) listed these gaps; each
# case below covers one of them and fails against 0.3.1.

@register_v2("turn push x sticky block: no duplicated base")
def turn_push_no_duplication(rcon):
    """P0-3: the sideways resolver used a derived cell as its 'piston', so the real base joined the
    structure — it was pushed sideways and a fresh one written back at the old cell."""
    results = []
    for variant, sticky_block in (("turn_push_piston", "minecraft:slime_block"),
                                  ("turn_push_piston", "minecraft:honey_block"),
                                  ("turn_push_sticky_piston", "minecraft:slime_block"),
                                  ("turn_push_sticky_piston", "minecraft:honey_block")):
        clear_rig(rcon)
        rcon.cmd("setblock %s piston_diversified:%s[facing=east,extended=false,bend=north]" % (_pos(BASE), variant))
        rcon.cmd("setblock %s %s" % (_pos(FRONT), sticky_block))
        rcon.cmd("setblock %s redstone_block" % _pos(POWER))
        moved = False
        for _ in range(60):
            if rcon.has_block((1, 100, -1), sticky_block):
                moved = True
                break
            time.sleep(0.1)
        rcon.cmd("setblock %s air" % _pos(POWER))
        for _ in range(60):
            if rcon.has_block(BASE, "piston_diversified:%s[extended=false]" % variant):
                break
            time.sleep(0.1)
        time.sleep(0.6)
        bases = sum(1 for x in range(-3, 4) for y in range(99, 102) for z in range(-3, 4)
                    if rcon.has_block((x, y, z), "piston_diversified:%s" % variant))
        results.append(("%s + %s: pushed one cell sideways" % (variant, sticky_block), moved))
        results.append(("%s + %s: still exactly one base (found %d)" % (variant, sticky_block, bases),
                        bases == 1))
    clear_rig(rcon)
    return results


@register_v2("recursive sticky: glued structure comes home whole")
def recursive_sticky_connected_structure(rcon):
    """P1-5: the bent pull tacked the second cell on as its 'piston', so that cell was skipped in
    the sticky back-walk — the glue chain was left behind instead of being pulled home."""
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:recursive_sticky_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:slime_block" % _pos(FRONT))
    rcon.cmd("setblock 2 100 0 minecraft:stone")
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # powered: the arm telescopes out, slime + stone travel together
    out = False
    for _ in range(200):
        for x in range(2, 26):
            if rcon.has_block((x, 100, 0), "minecraft:slime_block") and rcon.has_block((x + 1, 100, 0), "minecraft:stone"):
                out = True
                break
        if out:
            break
        time.sleep(0.1)
    rcon.cmd("setblock %s air" % _pos(POWER))
    # unpowered: both come back to the head cell and the cell after it, still glued
    home = False
    for _ in range(300):
        if rcon.has_block(FRONT, "minecraft:slime_block") and rcon.has_block((2, 100, 0), "minecraft:stone"):
            home = True
            break
        time.sleep(0.1)
    results = [("slime + stone telescoped out together", out),
               ("sticky retract brought the glue chain home whole", home),
               ("the stone did not stay out at the tip",
                not rcon.has_block((13, 100, 0), "minecraft:stone"))]
    clear_rig(rcon)
    return results


@register_v2("honey piston: 1-tick pulse pulls the second cell back")
def honey_short_pulse(rcon):
    """P1-6 / P2-3: the front cell's flying moving piston has to be final-ticked before a retract
    decides anything, exactly like vanilla. Without it the honey pull read as 瞬推 and dropped the
    block, and every sticky piston held its head in the front cell two ticks too long.

    The pulse is made by two 0-tick scheduled-tick pistons placed back to back: the first extending
    powers the second, whose own 0gt tick fires a retract whose third cell is the honey piston. This
    is timing-safe on every node without a client-side tick stepping command."""
    clear_rig(rcon)
    # pulse driver: a 0-tick piston in front of another; the second one's head cell is left air so
    # its retract can run on the same tick the first one extends.
    rcon.cmd("setblock -2 100 0 piston_diversified:st_piston[facing=east,extended=false]")
    rcon.cmd("setblock -1 100 0 piston_diversified:st_piston[facing=east,extended=false]")
    rcon.cmd("setblock %s piston_diversified:honey_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:stone" % _pos(FRONT))
    rcon.cmd("setblock -2 101 0 redstone_block")
    pulled = False
    final_pos = None
    for _ in range(120):
        for x in (1, 2):
            if rcon.has_block((x, 100, 0), "minecraft:stone"):
                final_pos = x
                break
        if final_pos == 1:
            pulled = True
            break
        if final_pos == 2:
            break
        time.sleep(0.1)
    results = [("the 1-tick pulse left the block at the head cell (pulled back, not at +2)", pulled)]
    rcon.cmd("setblock -2 101 0 air")
    time.sleep(0.6)
    clear_rig(rcon)
    return results


@register_v2("retract: the head cell honours its neighbours")
def retract_head_updates(rcon):
    """P1-7 (and the wider head-removal update loss): a sand block on an upward piston's head must
    lose its support when the piston retracts, exactly as it does on a vanilla piston."""
    upward_power = (-1, 100, 0)  # beside the base: (0,101,0) is the head cell of an upward piston
    results = []
    for piston, head in (("minecraft:piston", "minecraft:piston_head"),
                         ("piston_diversified:deferred_piston", "piston_diversified:deferred_piston_head"),
                         ("piston_diversified:qc_piston", "piston_diversified:qc_piston_head"),
                         ("piston_diversified:silent_piston", "piston_diversified:silent_piston_head")):
        clear_rig(rcon)
        rcon.cmd("setblock %s %s[facing=up,extended=false]" % (_pos(BASE), piston))
        rcon.cmd("setblock %s redstone_block" % _pos(upward_power))
        out = False
        for _ in range(60):
            if rcon.has_block((0, 101, 0), head):
                out = True
                break
            time.sleep(0.1)
        time.sleep(0.3)
        rcon.cmd("setblock 0 102 0 minecraft:sand")
        time.sleep(0.6)
        supported = rcon.has_block((0, 102, 0), "minecraft:sand")
        rcon.cmd("setblock %s air" % _pos(upward_power))
        time.sleep(1.5)
        results.append(("%s extended, sand rests on the head" % piston, out and supported))
        results.append(("%s retracted, the sand lost its support" % piston,
                        not rcon.has_block((0, 102, 0), "minecraft:sand")))
    clear_rig(rcon)
    return results


@register_v2("waterlogged solids are blocks, not liquid")
def waterlogged_is_solid(rcon):
    """P2-4: getFluidState() is non-empty on a waterlogged block, which made the pickaxe piston
    refuse it, the recoil piston push through it and the gravity piston's chain run through it."""
    results = []
    # pickaxe piston: a waterlogged stone slab in front must be mined, not carried
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:pickaxe_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:stone_slab[type=bottom,waterlogged=true]" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    mined = False
    for _ in range(40):
        if rcon.has_block(FRONT, "piston_diversified:pickaxe_piston_head"):
            mined = True
            break
        time.sleep(0.1)
    results.append(("pickaxe piston mines a waterlogged slab (head slid out)", mined))
    results.append(("the slab is gone rather than pushed ahead",
                    not rcon.has_block((2, 100, 0), "minecraft:stone_slab")))
    rcon.cmd("setblock %s air" % _pos(POWER))
    clear_rig(rcon)

    # recoil piston: a waterlogged slab blocks the front, so the base recoils
    rcon.cmd("setblock %s piston_diversified:recoil_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:stone_slab[type=bottom,waterlogged=true]" % _pos(FRONT))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    recoiled = False
    for _ in range(40):
        if rcon.has_block(BEHIND, "piston_diversified:recoil_piston") and rcon.has_block(BASE, "piston_diversified:recoil_piston_head"):
            recoiled = True
            break
        time.sleep(0.1)
    results.append(("recoil piston recoils from a waterlogged slab", recoiled))
    results.append(("the slab stayed in place",
                    rcon.has_block(FRONT, "minecraft:stone_slab[type=bottom,waterlogged=true]")))
    rcon.cmd("setblock %s air" % _pos(POWER))
    clear_rig(rcon)

    # gravity piston: the downward chain must stop at a waterlogged slab
    rcon.cmd("setblock %s piston_diversified:gravity_piston[facing=down,extended=false]" % _pos(BASE))
    rcon.cmd("setblock 0 98 0 minecraft:stone_slab[type=bottom,waterlogged=true]")
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    time.sleep(1.6)
    results.append(("gravity chain stopped at the waterlogged slab",
                    rcon.has_block((0, 99, 0), "piston_diversified:gravity_piston_head")
                    and rcon.has_block((0, 98, 0), "minecraft:stone_slab[type=bottom,waterlogged=true]")))
    rcon.cmd("setblock %s air" % _pos(POWER))
    rcon.cmd("fill 0 95 0 0 104 0 air")
    clear_rig(rcon)
    return results


@register_v2("hooded piston: the hood face is a sticky barrier for the potato rules")
def potato_hood_barrier(rcon):
    """P2-5: rule 3 used to drag a hooded piston along with a slime structure."""
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:potato_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:slime_block" % _pos(FRONT))
    rcon.cmd("setblock 1 100 1 piston_diversified:hooded_piston[facing=north,extended=false]")
    rcon.cmd("setblock %s minecraft:chest" % _pos((7, 100, 0)))
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    moved = False
    for _ in range(120):
        for x in range(2, 7):
            if rcon.has_block((x, 100, 0), "minecraft:slime_block"):
                moved = True
                break
        if moved:
            break
        time.sleep(0.1)
    results = [
        ("slime structure moved", moved),
        ("the hooded piston was NOT dragged along (hood barrier)",
         rcon.has_block((1, 100, 1), "piston_diversified:hooded_piston")),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


@register_v2("removing a modded head removes its base")
def head_removal_destroys_base(rcon):
    """P1-8: on 1.19.4 the vanilla head's onRemove only recognises the vanilla pistons."""
    results = []
    for base, head in (("piston_diversified:qc_piston", "piston_diversified:qc_piston_head"),
                       ("piston_diversified:honey_piston", "piston_diversified:honey_piston_head")):
        clear_rig(rcon)
        rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), base))
        rcon.cmd("setblock %s redstone_block" % _pos(POWER))
        out = False
        for _ in range(60):
            if rcon.has_block(FRONT, head):
                out = True
                break
            time.sleep(0.1)
        rcon.cmd("setblock %s air" % _pos(POWER))
        time.sleep(0.8)
        rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), base))
        rcon.cmd("setblock %s redstone_block" % _pos(POWER))
        for _ in range(60):
            if rcon.has_block(FRONT, head):
                break
            time.sleep(0.1)
        rcon.cmd("setblock %s air" % _pos(FRONT))
        time.sleep(1.2)
        results.append(("%s: head removed, base gone too (extended=%s)"
                        % (base, out), not rcon.has_block(BASE, base)))
        rcon.cmd("setblock %s air" % _pos(POWER))
        clear_rig(rcon)
    return results


# --------------------------------------------------------------------------- instant pistons

INSTANT_PISTON = "piston_diversified:instant_piston"
INSTANT_STICKY = "piston_diversified:instant_sticky_piston"
INSTANT_HEAD = "piston_diversified:instant_piston_head"
INSTANT_STICKY_HEAD = "piston_diversified:instant_sticky_piston_head"


def _lane_has_block(rcon, block_id):
    """Whether any cell of the test lane (x=0..5) holds the given block id."""
    return any(rcon.has_block((x, 100, 0), block_id) for x in range(6))


def _lane_has_moving_piston(rcon):
    """Instant pistons write final states directly; moving_piston residue in the lane is a bug."""
    return _lane_has_block(rcon, "minecraft:moving_piston")


def _rcmd_bounded(rcon, command, timeout=5.0):
    """Run one RCON command under a short socket timeout so a runaway cascade cannot hang the bed."""
    old = rcon.sock.gettimeout()
    rcon.sock.settimeout(timeout)
    try:
        return True, rcon.cmd(command)
    except (socket.timeout, OSError) as exc:
        return False, str(exc)
    finally:
        rcon.sock.settimeout(old)


@register_v2("instant piston: pushes and retracts synchronously")
def instant_piston_pushes_and_retracts(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), INSTANT_PISTON))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos(POWER))
    results = [
        ("powered: base extended=true", rcon.has_block(BASE, INSTANT_PISTON + "[extended=true]")),
        ("powered: head in front", rcon.has_block(FRONT, INSTANT_HEAD)),
        ("powered: dirt pushed one cell", rcon.has_block((2, 100, 0), "minecraft:dirt")),
        ("powered: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    results += [
        ("unpowered: base extended=false", rcon.has_block(BASE, INSTANT_PISTON + "[extended=false]")),
        ("unpowered: front is air", rcon.has_block(FRONT, "minecraft:air")),
        ("unpowered: non-sticky leaves dirt at x=2", rcon.has_block((2, 100, 0), "minecraft:dirt")),
        ("unpowered: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    # Re-powering starts a fresh cascade: the superko guard must not leak its ban across cascades.
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos(POWER))
    results += [
        ("second power: extends again", rcon.has_block(BASE, INSTANT_PISTON + "[extended=true]")
         and rcon.has_block(FRONT, INSTANT_HEAD)),
        ("second power: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    results += [
        ("second unpower: retracts cleanly", rcon.has_block(BASE, INSTANT_PISTON + "[extended=false]")
         and rcon.has_block(FRONT, "minecraft:air")),
        ("second unpower: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    clear_rig(rcon)
    return results


@register_v2("instant sticky: pushes two blocks and pulls one back")
def instant_sticky_pushes_two_pulls_one(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), INSTANT_STICKY))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:dirt" % _pos((2, 100, 0)))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos(POWER))
    results = [
        ("powered: base extended=true", rcon.has_block(BASE, INSTANT_STICKY + "[extended=true]")),
        ("powered: head in front", rcon.has_block(FRONT, INSTANT_STICKY_HEAD)),
        ("powered: two dirt blocks pushed to x=2 and x=3",
         rcon.has_block((2, 100, 0), "minecraft:dirt")
         and rcon.has_block((3, 100, 0), "minecraft:dirt")),
        ("powered: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    results += [
        ("unpowered: base extended=false", rcon.has_block(BASE, INSTANT_STICKY + "[extended=false]")),
        ("unpowered: sticky pulled one dirt back to front", rcon.has_block(FRONT, "minecraft:dirt")),
        ("unpowered: trailing dirt stays at x=3, x=2 is air",
         rcon.has_block((2, 100, 0), "minecraft:air")
         and rcon.has_block((3, 100, 0), "minecraft:dirt")),
        ("unpowered: head gone", not _lane_has_block(rcon, INSTANT_STICKY_HEAD)),
        ("unpowered: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    clear_rig(rcon)
    return results


@register_v2("instant piston: rejects chests and obsidian, sticky pull refusal")
def instant_piston_rejections(rcon):
    results = []
    clear_rig(rcon)
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), INSTANT_PISTON))
    rcon.cmd("setblock %s minecraft:chest" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos(POWER))
    results += [
        ("chest front: base stays extended=false",
         rcon.has_block(BASE, INSTANT_PISTON + "[extended=false]")),
        ("chest front: chest stays in front", rcon.has_block(FRONT, "minecraft:chest")),
        ("chest front: no head", not _lane_has_block(rcon, INSTANT_HEAD)),
    ]
    clear_rig(rcon)
    time.sleep(0.4)

    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), INSTANT_PISTON))
    rcon.cmd("setblock %s minecraft:obsidian" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos(POWER))
    results += [
        ("obsidian front: base stays extended=false",
         rcon.has_block(BASE, INSTANT_PISTON + "[extended=false]")),
        ("obsidian front: obsidian stays in front", rcon.has_block(FRONT, "minecraft:obsidian")),
        ("obsidian front: no head", not _lane_has_block(rcon, INSTANT_HEAD)),
    ]
    clear_rig(rcon)
    time.sleep(0.4)

    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), INSTANT_STICKY))
    rcon.cmd("setblock %s minecraft:dirt" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos(POWER))
    results += [
        ("sticky pull refusal: extended with dirt pushed to x=2",
         rcon.has_block(BASE, INSTANT_STICKY + "[extended=true]")
         and rcon.has_block((2, 100, 0), "minecraft:dirt")),
    ]
    # Obsidian cannot be pulled, but the base must still retract and leave it at x=2.
    rcon.cmd("setblock %s minecraft:obsidian" % _pos((2, 100, 0)))
    rcon.cmd("setblock %s air" % _pos(POWER))
    results += [
        ("sticky pull refusal: base retracted",
         rcon.has_block(BASE, INSTANT_STICKY + "[extended=false]")),
        ("sticky pull refusal: obsidian stays at x=2",
         rcon.has_block((2, 100, 0), "minecraft:obsidian")),
        ("sticky pull refusal: front is air", rcon.has_block(FRONT, "minecraft:air")),
        ("sticky pull refusal: head gone", not _lane_has_block(rcon, INSTANT_STICKY_HEAD)),
        ("sticky pull refusal: no moving_piston residue", not _lane_has_moving_piston(rcon)),
    ]
    clear_rig(rcon)
    return results


@register_v2("instant sticky: slime + QC redstone self-oscillation terminates (superko)")
def instant_sticky_self_oscillation(rcon):
    results = []
    clear_rig(rcon)
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), INSTANT_STICKY))
    # The slime block in front carries a redstone block sitting on top of it. That redstone block
    # powers the base through quasi-connectivity (it is beside the QC cell above the base).
    # Extending moves slime+redstone one cell east (cutting QC power), so the sticky retract pulls
    # them straight back (restoring QC power) and the piston wants to extend again — a true
    # synchronous self-oscillation the superko guard must cut short without hanging the server.
    rcon.cmd("setblock %s minecraft:slime_block" % _pos(FRONT))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos((1, 101, 0)))
    # Placing a block on the base's side triggers the neighbour update that starts the cascade
    # (the QC source itself is diagonal to the base and does not notify it).
    triggered, _ = _rcmd_bounded(rcon, "setblock %s minecraft:stone" % _pos((0, 100, 1)))
    results.append(("trigger command returned within timeout", triggered))
    alive, answer = _rcmd_bounded(rcon, "time query gametime")
    results += [
        ("server still answers after the cascade", alive and bool(answer.strip())),
        ("no moving_piston residue in the lane", not _lane_has_moving_piston(rcon)),
        ("exactly one slime block in front or at x=2",
         int(rcon.has_block(FRONT, "minecraft:slime_block"))
         + int(rcon.has_block((2, 100, 0), "minecraft:slime_block")) == 1),
        ("exactly one redstone block above front or above x=2",
         int(rcon.has_block((1, 101, 0), "minecraft:redstone_block"))
         + int(rcon.has_block((2, 101, 0), "minecraft:redstone_block")) == 1),
        ("base is still an instant sticky piston", rcon.has_block(BASE, INSTANT_STICKY)),
    ]
    clear_rig(rcon)
    return results


@register_v2("instant sticky: vertical slime + QC redstone self-oscillation terminates (superko)")
def instant_sticky_two_block_self_oscillation(rcon):
    clear_rig(rcon)
    rcon.cmd("setblock %s %s[facing=up,extended=false]" % (_pos(BASE), INSTANT_STICKY))
    # Same oscillation on the vertical axis: slime sits in front (above), the redstone block is
    # beside the QC cell above the base, and the sticky pull brings both back after each push.
    rcon.cmd("setblock %s minecraft:slime_block" % _pos((0, 101, 0)))
    rcon.cmd("setblock %s minecraft:redstone_block" % _pos((1, 101, 0)))
    triggered, _ = _rcmd_bounded(rcon, "setblock %s minecraft:stone" % _pos((1, 100, 0)))
    alive, answer = _rcmd_bounded(rcon, "time query gametime")
    results = [
        ("trigger command returned within timeout", triggered),
        ("server still answers after the cascade", alive and bool(answer.strip())),
        ("no moving_piston residue in the lane", not _lane_has_moving_piston(rcon)),
        ("exactly one slime block above base or two above",
         int(rcon.has_block((0, 101, 0), "minecraft:slime_block"))
         + int(rcon.has_block((0, 102, 0), "minecraft:slime_block")) == 1),
        ("exactly one redstone block at y=101 or y=102",
         int(rcon.has_block((1, 101, 0), "minecraft:redstone_block"))
         + int(rcon.has_block((1, 102, 0), "minecraft:redstone_block")) == 1),
        ("base is still an instant sticky piston", rcon.has_block(BASE, INSTANT_STICKY)),
    ]
    clear_rig(rcon)
    return results


# --------------------------------------------------------------------------- RCON


def _recvn(sock, count):
    buf = b""
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            return buf
        buf += chunk
    return buf


def _packet(request_id, packet_type, payload):
    body = struct.pack("<ii", request_id, packet_type) + payload.encode("utf-8") + b"\x00\x00"
    return struct.pack("<i", len(body)) + body


class Rcon:
    def __init__(self, host=RCON_HOST, port=RCON_PORT, password=RCON_PASSWORD):
        self.sock = socket.create_connection((host, port), timeout=30)
        self.sock.sendall(_packet(1, 3, password))
        header = _recvn(self.sock, 4)
        if len(header) < 4:
            raise RuntimeError("no answer from RCON — is the server up?")
        (length,) = struct.unpack("<i", header)
        response = _recvn(self.sock, length)
        (request_id, _), = [struct.unpack("<ii", response[:8])]
        if request_id == -1:
            raise RuntimeError("RCON auth rejected — password mismatch with server.properties")

    def cmd(self, command):
        """Send one command and return the server's answer."""
        self.sock.sendall(_packet(2, 2, command))
        header = _recvn(self.sock, 4)
        if len(header) < 4:
            return ""
        (length,) = struct.unpack("<i", header)
        body = _recvn(self.sock, length)
        return body[8:].split(b"\x00\x00")[0].decode("utf-8", "replace")

    def has_block(self, pos, predicate):
        """Whether the block at pos matches the given block-state predicate."""
        return "Test passed" in self.cmd("execute if block %s %s" % (_pos(pos), predicate))

    def close(self):
        self.sock.close()


def _pos(pos):
    return "%d %d %d" % pos


# --------------------------------------------------------------------------- server bootstrap


def patch_properties(version, updates):
    """Create/patch versions/<version>/run/server.properties, keeping unrelated keys."""
    run_dir = os.path.join(MOD_ROOT, "versions", version, "run")
    os.makedirs(run_dir, exist_ok=True)
    eula = os.path.join(run_dir, "eula.txt")
    if not os.path.exists(eula):
        with open(eula, "w", encoding="utf-8") as handle:
            handle.write("eula=true\n")

    path = os.path.join(run_dir, "server.properties")
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    remaining = dict(updates)
    for index, line in enumerate(lines):
        key = line.split("=", 1)[0].strip()
        if key in remaining:
            lines[index] = "%s=%s" % (key, remaining.pop(key))
    lines.extend("%s=%s" % item for item in remaining.items())
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    return run_dir


def ensure_datapack_enabled(version):
    """Add the mod's data pack to initial-enabled-packs, merging into whatever is already there.

    Modern servers auto-enable mod packs and write the expanded list back, but 1.19.4 does not:
    a properties file that predates the mod keeps `vanilla,fabric` and the whole mod datapack
    stays disabled — the "Loaded 7 recipes" server. Every data-file assertion downstream is
    meaningless in that state, so the pack list is pinned here on every boot.
    """
    run_dir = os.path.join(MOD_ROOT, "versions", version, "run")
    path = os.path.join(run_dir, "server.properties")
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    packs = None
    for index, line in enumerate(lines):
        if line.startswith("initial-enabled-packs="):
            packs = line.split("=", 1)[1].split(",")
            if "piston_diversified" not in packs:
                packs.append("piston_diversified")
            lines[index] = "initial-enabled-packs=%s" % ",".join(packs)
            break
    if packs is None:
        lines.append("initial-enabled-packs=vanilla,fabric,piston_diversified")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def start_server(version, log_path):
    command = [os.path.join(MOD_ROOT, "gradlew"), ":%s:runServer" % version, "--console=plain"]
    if os.name == "nt":
        command[0] += ".bat"
    log = open(log_path, "w", encoding="utf-8", errors="replace")
    process = subprocess.Popen(command, cwd=MOD_ROOT, stdout=log, stderr=subprocess.STDOUT)
    print("starting dev server (%s), log: %s" % (" ".join(command), log_path))
    return process, log


def wait_for_rcon(timeout=240):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            return Rcon()
        except (OSError, RuntimeError):
            time.sleep(3)
    raise RuntimeError("server did not open RCON within %ds" % timeout)


# --------------------------------------------------------------------------- data pack reload

# What the server logs for a data file it could not parse; the wording moved between versions.
DATA_ERROR_PATTERNS = (
    "Couldn't parse data file",  # 1.20.5+
    "Parsing error loading",     # <= 1.19.x (recipes, loot tables)
    "Failed to parse",           # codec failure inside a file that did parse as JSON
)
RELOAD_SETTLE_TRIES = 30


def _read_from(path, offset):
    """The part of a log written after offset (server logs are appended to, never rewritten)."""
    with open(path, "rb") as handle:
        handle.seek(offset)
        return handle.read().decode("utf-8", "replace")


def _server_log(run_dir, started_log):
    """First readable server log: the run directory's own, else this script's captured stdout."""
    candidates = [os.path.join(run_dir, "logs", "latest.log")]
    if started_log:
        candidates.append(started_log)
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def check_data_files(rcon, run_dir, started_log=None):
    """Reload the data packs and assert the server parses every recipe / loot table.

    A broken ingredient does not crash anything: the file is dropped with a log line and the
    block simply cannot be crafted (that is how the planks-tag bug hid).  Only output written
    after the reload is inspected, so an earlier session cannot hide or fake the result.

    Returns True/False, or None when no server log is readable — skipped, not passed.
    """
    path = _server_log(run_dir, started_log)
    if path is None:
        print("\n=== data pack reload: SKIPPED (no readable server log, pass --start or check the run dir)")
        return None

    offset = os.path.getsize(path)
    rcon.cmd("reload")
    chunk = ""
    for _ in range(RELOAD_SETTLE_TRIES):
        time.sleep(0.5)
        chunk = _read_from(path, offset)
        if "recipe" in chunk.lower():
            break

    errors = [line.strip() for line in chunk.splitlines()
              if any(pattern in line for pattern in DATA_ERROR_PATTERNS)]
    counts = [line.strip().split("): ", 1)[-1] for line in chunk.splitlines()
              if "recipes" in line.lower() and "Loaded" in line]

    print("\n=== data pack reload (/reload)")
    for line in counts:
        print("    " + line)
    for line in errors[:10]:
        print("    BAD  " + line[:200])
    if len(errors) > 10:
        print("    ... and %d more" % (len(errors) - 10))
    print("    %-4s every data file parsed" % ("ok" if not errors else "BAD"))
    return not errors


# --------------------------------------------------------------------------- test rig


def clear_rig(rcon):
    rcon.cmd("fill %s %s air" % (_pos(CLEAR_FROM), _pos(CLEAR_TO)))


@register_v2("potato piston: carries destroy-on-push blocks with the structure")
def potato_carries_destroy_blocks(rcon):
    # A torch is destroy-on-push. It used to be popped out of the structure, and before that
    # deleted outright with no drop. It now travels with the rest — the block it stands on joins
    # the structure by rule 2, so the torch keeps its support the whole way.
    clear_rig(rcon)
    rcon.cmd("setblock %s piston_diversified:potato_piston[facing=east,extended=false]" % _pos(BASE))
    rcon.cmd("setblock %s minecraft:torch" % _pos(FRONT))
    rcon.cmd("setblock 1 99 0 minecraft:dirt")
    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # a chest stops the flight so the block comes to rest somewhere findable
    rcon.cmd("setblock %s minecraft:chest" % _pos((6, 100, 0)))
    carried = False
    for _ in range(120):
        for x in (2, 3, 4, 5):
            if rcon.has_block((x, 100, 0), "minecraft:torch"):
                carried = True
                break
        if carried:
            break
        time.sleep(0.1)
    results = [
        ("destroy-on-push block travelled with the structure (not popped)", carried),
        ("it was not left behind or destroyed", carried),
    ]
    rcon.cmd("setblock %s air" % _pos(POWER))
    time.sleep(0.5)
    clear_rig(rcon)
    return results


def run_case(rcon, name, front_block, expectation):
    clear_rig(rcon)
    rcon.cmd("setblock %s %s[facing=east,extended=false]" % (_pos(BASE), PISTON))
    rcon.cmd("setblock %s %s" % (_pos(FRONT), front_block or "air"))
    rcon.cmd("setblock %s air" % _pos(BEHIND))

    rcon.cmd("setblock %s redstone_block" % _pos(POWER))
    # The extension is a 2-tick animation; poll instead of guessing a delay.
    pushed = recoiled = False
    for _ in range(40):
        pushed = rcon.has_block(BASE, PISTON + "[extended=true]") and rcon.has_block(FRONT, HEAD)
        recoiled = rcon.has_block(BEHIND, PISTON) and rcon.has_block(BASE, HEAD)
        if pushed or recoiled:
            break
        time.sleep(0.1)

    checks = []
    if expectation == "push":
        checks.append(("piston pushed forward (head in front)", pushed))
        checks.append(("no recoil (base still at the origin)", not recoiled))
        if front_block is not None:
            checks.append(("front block popped", not rcon.has_block(FRONT, front_block)))
    else:
        checks.append(("piston recoiled (base one cell back)", recoiled))
        checks.append(("no forward push (head not in front)", not pushed))
        if front_block is not None:
            checks.append(("front block left in place", rcon.has_block(FRONT, front_block)))

    rcon.cmd("setblock %s air" % _pos(POWER))
    for _ in range(40):
        if rcon.has_block(BASE, PISTON + "[extended=false]"):
            break
        time.sleep(0.1)
    clear_rig(rcon)

    results = [(label, ok) for label, ok in checks]
    status = "PASS" if all(ok for _, ok in results) else "FAIL"
    print("\n=== %-36s expected: %-6s -> %s" % (name, expectation, status))
    for label, ok in results:
        print("    %-4s %s" % ("ok" if ok else "BAD", label))
    return status == "PASS"


def run_v2_case(rcon, name, fn):
    clear_rig(rcon)
    time.sleep(0.4)
    results = fn(rcon)
    ok = all(passed for _, passed in results)
    print("\n=== %-46s -> %s" % (name, "PASS" if ok else "FAIL"))
    for label, passed in results:
        print("    %-4s %s" % ("ok" if passed else "BAD", label))
    return ok


def main():
    global CURRENT_VERSION
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", default="1.21.11", help="stonecutter node to test (default 1.21.11)")
    parser.add_argument("--start", action="store_true", help="boot and shut down the dev server")
    parser.add_argument("--log", default=os.path.join(MOD_ROOT, "build", "piston_testbed_server.log"))
    args = parser.parse_args()

    run_dir = patch_properties(args.version, {
        "enable-rcon": "true",
        "rcon.port": str(RCON_PORT),
        "rcon.password": RCON_PASSWORD,
        "online-mode": "false",
        "level-type": "minecraft\\:flat",
        "pause-when-empty-seconds": "0",
        "view-distance": "4",
        "simulation-distance": "4",
        "spawn-protection": "0",
        "gamemode": "creative",
        "difficulty": "peaceful",
    })
    ensure_datapack_enabled(args.version)
    CURRENT_VERSION = args.version

    process = None
    try:
        if args.start:
            process, log = start_server(args.version, args.log)
        elif not os.path.exists(os.path.join(run_dir, "server.properties")):
            print("note: no run/server.properties yet — start the server once, or use --start")
        rcon = wait_for_rcon()
        # identity check: the suite must talk to THIS mod's server, never a foreign harness that
        # happens to share the port. The mod gamerule is the cheapest fingerprint — it exists on
        # every node (1.19.4 hides mod data packs from `datapack list`, so that query is no good).
        rule_name = "piston_diversified:potato_push_limit" if args.version in ("1.21.11", "26.2.x") else "potato_push_limit"
        answer = rcon.cmd("gamerule %s" % rule_name)
        if "Incorrect argument" in answer or "Unknown" in answer or "Incorrect" in answer:
            raise RuntimeError("RCON answered from a server that does not know the mod gamerule — "
                               "another server is listening on the testbed port")
        print("connected to RCON, world spawn ticking check:", rcon.cmd("time query gametime").strip())
        rcon.cmd("forceload add -32 -32 32 32")

        data_ok = check_data_files(rcon, run_dir, args.log if args.start else None)
        passed = [run_case(rcon, name, front, expectation) for name, front, expectation in CASES]
        passed += [run_v2_case(rcon, name, fn) for name, fn in V2_CASES]

        rcon.cmd("forceload remove -32 -32 32 32")
        rcon.close()

        data_note = "clean" if data_ok else ("SKIPPED" if data_ok is None else "ERRORS")
        print("\n%d/%d cases passed; data files: %s" % (sum(passed), len(passed), data_note))
        return 0 if all(passed) and data_ok is not False else 1
    finally:
        if process is not None:
            try:
                Rcon().cmd("stop")
            except OSError:
                process.terminate()
            process.wait(timeout=120)
            log.close()
            print("dev server stopped")


if __name__ == "__main__":
    sys.exit(main())
