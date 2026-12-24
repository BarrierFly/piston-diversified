# Piston Diversified / 活塞多样化

A Fabric mod that adds piston variants. **Mod v4** ships 2 more pistons (instant, instant sticky) on top of the 38 of v1/v2/v3. Current release: **0.4.0** (1.19.4 / 1.21.10 / 1.21.11 / 26.2).

一个添加活塞变种的 Fabric 模组。**mod v4** 在 v1/v2/v3 的 38 种之上再实装 2 种（瞬时活塞、瞬时黏塞）。当前版本：**0.4.0**（1.19.4 / 1.21.10 / 1.21.11 / 26.2）。

## Piston list / 活塞列表 (v1)

| Piston | 活塞 | Notes / 说明 |
| --- | --- | --- |
| Honey Piston | 蜂蜜活塞 | Sticky; pulls the second cell back after a 0-tick instant retract (no block displacement). 瞬推时第2格可拉回，不丢方块。 |
| Projectile Piston | 抛射活塞 | Launches the front block as a falling block (af2022 dispenser motion); impact & scrape on collision. 抛射前方方块，撞击/刮动原创机制。 |
| Chain Piston / Sticky | 连锁型活塞/黏塞 | Counts as powered while a piston head points at it (cyan dye to convert, water bottle to revert). 活塞头指向即有信号。 |
| Loop Piston | 循环型活塞 | Self-oscillates while powered (purple dye conversion). 有信号时反复伸缩。 |
| Wind Charge Piston | 风弹活塞 | Pushes nothing; applies the wind charge trigger interaction when extended (1.20.5+; crafted with a wind charge). 推出后对前方执行风弹交互。 |
| Silent Piston | 静音活塞 | No sounds, no game events (wool crafting). 无声音、不触发幽匿感测体。 |
| Recoil Piston | 后坐活塞 | With a blocked front, the base recoils backwards instead. 前方有方块时底座后移。 |
| Piston End Rod | 活塞端杆 | End-rod arm, light 15 (retracted base + head). 端杆造型，发15级光。 |
| Skull Piston | 头颅活塞 | Head has an independent POWERED face (calm/excited observer face). 头部独立激活表情。 |
| Directional QC Piston / Sticky | 随朝向QC活塞/黏塞 | QC reads the head cell instead of the cell above. QC改为读取活塞头格。 |
| Observer Piston / Sticky | 侦测器活塞/黏塞 | Detects updates on the back face; observer timing. 从底座面检测更新。 |
| Piston Redstone End Rod | 活塞红石端杆 | End-rod arm; head emits a torch-style signal forwards; light 8. 头部输出红石火把信号。 |
| Long Push Piston | 长推活塞 | Extends on placement, never retracts. 放置直接推出，永不收回。 |
| Weak Piston | 虚弱活塞 | Cannot push; destroys destroy-on-push blocks; 2×2 rod. 推不动方块，可破坏易碎方块。 |
| Fast Piston / Sticky | 快速活塞/黏塞 | Moving pistons finish the same tick progress reaches 1 (ice crafting). 移塞提前一tick落位。 |

## Piston list / 活塞列表 (v2)

| Piston | 活塞 | Notes / 说明 |
| --- | --- | --- |
| Potato Piston | 马铃薯活塞 | Floatater-style structure selection (3 connection rules, `potato_push_limit` gamerule, default 32); the pushed structure keeps gliding through the air after the piston is gone (递归飞行). Destroy-on-push blocks and glued replaceables (grass, snow) travel with the structure; water cells travel with it and the source water stays behind; **known limitation: a waterlogged block (waterlogged=true, e.g. a waterlogged slab) is silently wiped where it sits — no drop, no residual water — because the potato's replace/landing paths still treat it as empty air**; block entities are never carried — a chest in front stops the push, and so does the world border (推不动就不动). 结构选取采用三条连接规则，飞行结构递归推进；POP 类方块与黏到的可替换方块（草、雪片）随结构一起被完整带走，水格随结构飞行、原地留水；**已知限制：含水状态方块（waterlogged=true，如含水台阶/楼梯）目前会被推出/落位路径当作空格直接抹除（无掉落物、不留水）**；方块实体不会被带走——正前方的箱子会挡停推动，推到世界边界同样停住而不是丢方块。 |
| Pickaxe Piston | 镐活塞 | Mines the front block with its carried pickaxe instead of pushing it (silky touch / fortune apply, no durability); the tool rides on the block and the item. Blocks vanilla cannot push (obsidian and friends) are mined too when the pickaxe can harvest them. 用携带的镐瞬间挖掘前方方块（黑曜石等原版推不动的方块在下界合金镐下也可挖），镐随方块与物品无损往返。 |
| Recursive Piston / Sticky | 递推活塞/黏塞 | Telescoping arm: while powered the head pushes out one cell at a time (head + rods against the 12 push budget). 通电时逐格伸出，头与杆计入推动上限。 |
| Turn Push Piston / Sticky | 拐推活塞/黏塞 | Pushes the front structure sideways (placement-time bend direction) and ends in a bent head; the arrow on the retracted plate shows which way it bends (the bent head keeps the plain piston top — an arrow on that face would have to point out of itself). The sticky version pulls the block glued to the bent plate back to the head cell. 推出方向为放置时选定的拐弯方向，活塞盖上的箭头指示拐弯方向（仅收回状态可见，推出后弯头盖沿用普通活塞盖贴图）；黏性版沿拐弯方向把方块拉回头所在格。 |
| Wall Merge Piston / Sticky | 墙并活塞/黏塞 | Wall-post rods connect side-by-side pistons; the group holds out while any base is powered and retracts together (sticky groups share the summed pull budget). 杆部连成墙，任一底座有信号则整组不收回。 |
| 0-Tick Piston / Sticky | 0t计划刻活塞/黏塞 | Block events replaced by 0gt scheduled ticks; the extend/retract decision is re-derived from live signals when the tick runs. 以0gt计划刻代替方块事件。 |
| Gravity Piston | 重力活塞 | Up = normal push; sideways = the head becomes a falling block; down = telescopes through air until it meets a block, **and once at least one rod is out the arm stays out — dropping the signal never retracts it, by design** (only a bare head with zero rods retracts). a headless base cannot retract. Unlike every other head, the gravity head can be pushed and pulled by other pistons — a detached head falls like sand. 侧推头变重力方块，下推逐格伸出；**设计特性：只要伸出了至少一格杆，断电不收回（保持伸出），仅杆数为 0（头紧贴底座）时可正常收回**；无头底座不可收回；与其他活塞头不同，重力头可被其他活塞推拉，脱离的头像沙子一样下落。 |
| Strong Piston I / II / III | 强力活塞一/二/三档 | Counts unpushable blocks (obsidian, bedrock, …) as 6 / 3 / 2 pushable blocks against the 12 budget, so they really move (1.21.4+; the blocks still exist on 1.19.4). 不可推动方块按 6/3/2 折算计入推动上限并真实移动。 |

## Piston list / 活塞列表 (v3)

| Piston | 活塞 | Notes / 说明 |
| --- | --- | --- |
| Hooded Piston | 带罩活塞 | Wears a five-plate hood — every hood face is a cover plate set in a dark rim, so the shell reads as a shell; the retracted base is a full block whose hood opening — the piston's own bottom face, the side opposite its facing — is the splice (the hood's frame running around the bare base showing through it), the extended base the bare 8×8×12 core. The hood faces never stick — slime/honey against the hood is neither dragged in nor glued out (双向隔断). 五块盖板拼成的整格罩，罩面带深色边框；收回态罩口（活塞自己的底面，即朝向的反面）画出罩沿边框与裸底座的拼合；罩面一律不参与黏结（双向隔断）。 |
| Hooded Sticky Piston | 带罩黏塞 | Same hood in slime-tinted plating; its five outer faces are sticky in both states, so the four side neighbours of the hood cell travel with every extend/retract — **including when the front cell cannot be pulled at all** (the structure may be discontinuous). 罩五面黏；正面拉不动方块时侧面照样随行（结构可不连续）。 |
| Deferred Piston | 全更新置后活塞 | A normal piston whose move defers every update (NC, PP, and the 1.21+ extra update) into one FIFO batch replayed after the last write of the stage. 推出/收回两阶段内的全部更新延后到阶段末统一回放。 |
| Deferred Sticky Piston | 全更新置后黏塞 | The sticky version; the sticky-pull path defers its updates the same way. 黏性版，黏拉路径的更新同样入批延后。 |
| Opposing Piston | 对推活塞 | Immovable, and inert unless a reverse-facing opposing piston sits within 41 cells in front; a pair hands its extend/retract over to each other. 自身不可推动；前方 41 格内有反向对推活塞才响应信号，成对互推/互收。 |

## Piston list / 活塞列表 (v4)

| Piston | 活塞 | Notes / 说明 |
| --- | --- | --- |
| Instant Piston | 瞬时活塞 | When it would schedule an extend/retract block event it runs the event synchronously instead; every moved block, the head and the base state are written straight to their final states (no `moving_piston` ever exists, no animation, the whole move finishes inside the instant update cascade). Before each push/pull event a Superko-like global-sameness guard compares the current configuration of all cascade-touched blocks with earlier moments of the same cascade; a repeat fails the whole event and bars that piston from the same event kind (extend vs. retract) for the rest of the cascade. Only instant-piston events are rejected; changes by other blocks are merely recorded (install and enable the Superko mod if you want those judged too). 原应添加方块事件时直接同步执行对应事件；移塞方块创建即到位——所有被推/拉方块、活塞头与底座状态一次直接写入最终状态，全程不生成 `moving_piston`、无动画，整个过程在瞬时更新级联内完成。每次推/拉事件前做类 Superko 的禁全同判定：若级联内已触及方块的整体局面与此前任一时刻完全相同，则本次事件整体失败并在本上级联内禁止该活塞再次执行同类事件（推出/收回分列）。只拦截瞬时活塞的事件，其他方块的改动仅记录不拦截（需要一并判定请另行安装并启用 Superko）。 |
| Instant Sticky Piston | 瞬时黏塞 | Same as the Instant Piston, plus the sticky pull on retract (one front block, vanilla sticky rules). 同瞬时活塞，收回时按原版黏塞规则拉回前方一格方块。 |

## Crafting / 合成

All recipes are shapeless unless a 3-row grid is shown; in grids `T`/`P` = any planks, `#` = cobblestone, `R` = redstone. Recipes live in `data/piston_diversified/recipes` (`recipe` in 1.21+).

除给出 3 行排布的为有序合成外，其余均为无序合成；排布中 `T`/`P` = 任意木板，`#` = 圆石，`R` = 红石粉。配方位于 `data/piston_diversified/recipes`（1.21+ 为 `recipe`）。

| Piston | 活塞 | Crafting / 合成 |
| --- | --- | --- |
| Honey Piston | 蜂蜜活塞 | Piston + Honey Bottle / 活塞 + 蜂蜜瓶 |
| Projectile Piston | 抛射活塞 | Piston + Bow / 活塞 + 弓 |
| Chain Piston / Sticky | 连锁型活塞/黏塞 | Cyan dye on Piston / Sticky / Loop (see Conversions) / 对活塞、黏塞或循环塞使用青色染料（见转换） |
| Loop Piston | 循环型活塞 | Purple dye on Piston / Chain (see Conversions) / 对活塞或连锁塞使用紫色染料（见转换） |
| Wind Charge Piston | 风弹活塞 | Piston + Wind Charge / 活塞 + 风弹（1.20.5+ only, no recipe in 1.19.4 / 仅 1.20.5+，1.19.4 无配方） |
| Silent Piston | 静音活塞 | Piston + any Wool / 活塞 + 任意羊毛 |
| Recoil Piston | 后坐活塞 | Grid `TTT` / `PXP` / `#R#`, `X` = iron ingot / 排布中 `X` = 铁锭 |
| Piston End Rod | 活塞端杆 | Piston + End Rod / 活塞 + 末地烛 |
| Skull Piston | 头颅活塞 | Piston + the 6 mob heads (skeleton, wither skeleton, zombie, player, creeper, dragon) / 活塞 + 六种生物头颅 |
| Directional QC Piston / Sticky | 随朝向QC活塞/黏塞 | Grid `TRT` / `#X#` / `#P#`, `X` = iron ingot; sticky: QC Piston + Slime Ball / 排布中 `X` = 铁锭；黏性版 = QC活塞 + 黏液球 |
| Observer Piston / Sticky | 侦测器活塞/黏塞 | Piston + Observer / 活塞 + 侦测器; sticky: Observer Piston + Slime Ball / 黏性版 = 侦测器活塞 + 黏液球 |
| Piston Redstone End Rod | 活塞红石端杆 | Piston + End Rod + Redstone / 活塞 + 末地烛 + 红石粉 |
| Long Push Piston | 长推活塞 | Piston + Block of Redstone / 活塞 + 红石块 |
| Weak Piston | 虚弱活塞 | Grid `TTT` / `#N#` / `#R#`, `N` = iron nugget / 排布中 `N` = 铁粒 |
| Fast Piston / Sticky | 快速活塞/黏塞 | Grid `TTT` / `#I#` / `#R#`, `I` = ice; sticky: Fast Piston + Slime Ball / 排布中 `I` = 冰；黏性版 = 快速活塞 + 黏液球 |
| Potato Piston | 马铃薯活塞 | Piston + Potato / Poisonous Potato / 活塞 + 马铃薯或毒马铃薯 |
| Pickaxe Piston | 镐活塞 | Piston + any Pickaxe (the pickaxe is kept) / 活塞 + 任意镐（镐被保留） |
| Recursive Piston / Sticky | 递推活塞/黏塞 | Piston + Piston / 活塞 + 活塞; sticky: Grid `SS` / `SS`, `S` = Sticky Piston / 黏性版排布 `S` = 黏塞 |
| Turn Push Piston / Sticky | 拐推活塞/黏塞 | Grid `#TT` / `#X#` / `#R#` (or the mirrored form with the planks on the right); sticky: + Slime Ball / 排布见左，木板也可放右侧；黏性版 = 拐推活塞 + 黏液球 |
| Wall Merge Piston / Sticky | 墙并活塞/黏塞 | Piston + any Wall / 活塞 + 任意墙; sticky: + Slime Ball / 黏性版 = 墙并活塞 + 黏液球 |
| 0-Tick Piston / Sticky | 0t计划刻活塞/黏塞 | Piston + String / 活塞 + 线; sticky: + Slime Ball / 黏性版 = 0t活塞 + 黏液球 |
| Gravity Piston | 重力活塞 | Grid `TTT` / `#G#` / `#R#`, `G` = Gravel / 排布中 `G` = 砂砾 |
| Strong Piston I / II / III | 强力活塞一/二/三档 | Vanilla piston grid with 1 / 2 / 3 of the top planks replaced by Creaking Hearts (`H`) / 原版活塞配方上排改 1/2/3 个嘎枝之心 `H`（1.21.4+） |
| Hooded Piston | 带罩活塞 | Grid `TTT` / `PPP` / `#R#` (the whole middle row of cobblestone replaced by planks) / 排布：中层整行换木板 |
| Hooded Sticky Piston | 带罩黏塞 | Hooded Piston + Slime Ball / 带罩活塞 + 黏液球 |
| Deferred Piston | 全更新置后活塞 | Vanilla piston grid with the bottom redstone replaced by Nether Quartz (`Q`) / 原版活塞配方下排红石换下界石英 `Q` |
| Deferred Sticky Piston | 全更新置后黏塞 | Deferred Piston + Slime Ball / 全更新置后活塞 + 黏液球 |
| Opposing Piston | 对推活塞 | Piston + Tripwire Hook / 活塞 + 绊线钩 |
| Instant Piston | 瞬时活塞 | Piston + Lightning Rod / 活塞 + 闪电避雷针 |
| Instant Sticky Piston | 瞬时黏塞 | Instant Piston + Slime Ball / 瞬时活塞 + 黏液球 |

## Building / 构建

Requires JDK 17/21/25 (auto-provisioned via foojay). Gradle wrapper included.

```bash
./gradlew build                 # active version (1.21.11) / 当前版本
./gradlew :1.19.4:build :1.21.10:build :1.21.11:build :26.2.x:build   # all nodes
```

Release build (fills `build/libs/<version>/` for all four nodes) / 发布构建（产物集中到 `build/libs/<版本>/`）:

```bash
./gradlew clean
./gradlew :1.19.4:buildAndCollect :1.21.10:buildAndCollect :1.21.11:buildAndCollect :26.2.x:buildAndCollect
python tools/check_release_jars.py   # jar self-check / 产物自检（mixin 注入签名）
```

Multi-version via [Stonecutter](https://stonecutter.kikugie.dev/): 1.19.4 / 1.21.10 / 1.21.11 / 26.2, mojang mappings, primary version 1.21.11.

多版本由 Stonecutter 管理，主版本 1.21.11，使用 mojang mappings。

Version-specific availability: the wind charge piston needs 1.20.5+, the strong pistons need the creaking heart (1.21.4+) — on older versions the blocks exist (creative tab / commands) but have no recipe.

版本差异：风弹活塞需 1.20.5+，强力活塞需嘎枝之心（1.21.4+）；旧版本方块仍注册（创造栏/指令可得）但无配方。

Gamerule / 规则：`potato_push_limit` (default 32, range 1–1024) caps the potato piston's structure size. On 1.21.11+/26.2 it is registered as `piston_diversified:potato_push_limit` (own namespace since 0.3.1; the command takes the full id; 1.19.4/1.21.10 keep the bare `potato_push_limit` name). **Upgrade note:** the first 0.3.1 load of a world saved by 0.3.0 fails to parse the whole game-rules save (the old `minecraft:potato_push_limit` id no longer exists), so for that one load **every gamerule — vanilla ones included — falls back to its default**; re-set the ones you care about, the next save is clean.

规则：`potato_push_limit`（默认 32，范围 1–1024）限制马铃薯活塞单次推动的结构规模。1.21.11+/26.2 上自 0.3.1 起注册在 `piston_diversified:` 自命名空间（命令需使用完整 id；1.19.4/1.21.10 仍为不带命名空间的 `potato_push_limit`）。**升级提示：**0.3.0 存档首次用 0.3.1 加载时，整份 game_rules 存档会因旧 id `minecraft:potato_push_limit` 不存在而解析失败——**该次加载所有 gamerule（含原版规则）一律回落默认值**，需要的规则需重新设置；之后的存档是干净的。

## Compatibility notes / 兼容性说明

- The deferred (全更新置后) piston's batching is deliberately global while one of its move stages is open: every neighbour update emitted in that window — including ones from third-party logic another piston or block triggers — is collected and replayed at the stage tail. This matches the planned "defer everything inside the stage" behaviour, but it is a cross-mod assumption worth knowing. 全更新置后活塞的延后批次在阶段内是全局的：阶段期间任何第三方逻辑发出的邻居更新也会入批延后到阶段末回放。
- Moving-piston `finalTick` (a flying cell settling) is **not** batched even inside such a stage: its flag-3 write and neighbour update go out immediately, exactly where vanilla puts them (0.3.2). 移动活塞的 `finalTick`（飞行格落位）**不**入批：其 flag 3 写入与自身邻居更新按原版时点即发（0.3.2）。
- The potato piston's hood barrier applies to connection rules 2/3 only for a *plain* hood face; the 带罩黏塞's own five sticky faces keep rule 3 (the plan's "隔断只对非自家的黏性面生效")（0.3.2 落地）. 马铃薯活塞的罩面隔断只作用于**非黏性**罩面；带罩黏塞自身五面黏的规则 3 仍然生效（0.3.2 落地）。
- The instant pistons' Superko-like guard is scoped to one synchronous instant cascade (from the first instant-piston event attempt until the outermost event and the neighbour-update loop have drained) and compares all blocks touched in that cascade, including changes made by other blocks. It only rejects instant-piston push/pull events and bars the rejected event kind for the rest of the cascade; changes made by other blocks (and other pistons) are recorded but never rejected. To judge those as well, install and enable the separate Superko mod. Very large cascades pass through unjudged once the 65536 touched/moment caps or the verification budget are exceeded (a warning is logged). 瞬时活塞的类禁全同保护只作用于一次同步瞬时级联（从首个瞬时活塞事件尝试开始，到最外层事件与邻居更新队列清空为止），比较级联内所有被触及的方块（含其他方块的改动）；只拒绝瞬时活塞的推/拉事件并在本上级联内封禁该活塞的同类事件，其他方块/活塞的改动只记录不拒绝（需要一并判定请安装并启用 Superko）。触及方块/时刻超过 65536 或比对预算耗尽后本上级联放行不判定并输出警告日志。

## Testing / 测试

Recent test coverage / 最近覆盖：

- Waterlogged-block handling in the pickaxe / recoil / gravity pistons now counts a waterlogged solid as a block (P2-4). 镐/后坐/重力活塞把含水方块当普通方块。
- The potato piston's rule 3 stops at a plain hood face; the 带罩黏塞's own sticky faces still glue (P2-5). 马铃薯规则 3 在非黏性罩面处隔断；带罩黏塞自身五面黏照常。

`tools/piston_testbed.py` boots a headless dev server over RCON and asserts piston behaviour (data-file parse check plus 44 cases, including the v3/v4 regression sets) on all four version nodes.

```bash
python tools/piston_testbed.py --start --version 1.21.11
```

`tools/piston_testbed.py` 启动无头开发服并通过 RCON 断言活塞行为（数据文件解析检查 + 44 项用例，含 v3/v4 回归组）。

## Conversions / 转换

- Cyan dye: piston/sticky/loop → chain (sticky stays sticky for sticky sources). 青色染料转换。
- Purple dye: piston/chain → loop. 紫色染料转换。
- Water bottle: chain/loop → vanilla piston. 水瓶还原。

## Assets / 资产

All textures are derived from the vanilla jar by `tools/gen_assets.py` (also generates blockstates, models, recipes, loot tables, lang, icon). Re-run after editing the table.

所有贴图由 `tools/gen_assets.py` 从原版 jar 派生生成，同脚本生成模型/配方/战利品表/语言/图标。

## Changelog / 更新日志

### 0.4.0

- mod v4: instant piston / instant sticky piston. When an instant piston would schedule a block event it executes the corresponding extend/retract event synchronously instead; moved blocks, the head and the base state are written straight to their final state (no `moving_piston`, no animation, the move completes inside the instant update cascade). 瞬时活塞/瞬时黏塞：原应添加方块事件时直接同步执行对应事件；移塞方块创建即到位，直接写入最终状态，全程无移塞方块与动画。
- Superko-like guard for instant pistons: before a push/pull event, the configuration of every cascade-touched block is compared with earlier moments of the same cascade; an identical configuration fails the event and bars that piston's same event kind for the rest of the cascade. Other blocks' changes are recorded only. 类 Superko 禁全同：事件前比较级联已触及方块的全局局面与此前时刻，完全相同则事件失败并在本上级联内封禁该活塞的同类事件；其他方块改动仅记录。
- Assets/recipes: plate lightning pattern, Instant Piston = Piston + Lightning Rod, Instant Sticky Piston = Instant Piston + Slime Ball (generated for all four nodes). 资产与配方：盖面闪电图案；瞬时活塞 = 活塞 + 避雷针，瞬时黏塞 = 瞬时活塞 + 黏液球，四节点生成。
- Testing / 测试：`tools/piston_testbed.py` adds 5 instant-piston cases (sync push/retract, sticky two-block pull, chest/obsidian rejection, single-block and two-block self-oscillation termination). 新增 5 组瞬时活塞测试（同步推收、黏性双块拉回、箱子/黑曜石拒绝、单块/双块自激振荡截断）。

### 0.3.2

- Fixed / 修复（P0-3 / P1-5）：拐推活塞/黏塞与递推黏塞把派生格当成了"活塞位"传给结构解析器，真正的底座因此进入结构——侧推/斜拉会把底座一起带走，执行阶段又在新原位写回一个底座，于是**每伸一次就多出一个活塞**。`PistonlessPush.execute` 与解析器现在接受显式的排除位，拐推、递推黏塞及后坐全部传真实底座。The sideways resolver's "piston" was a derived cell, so the real base joined the structure and got duplicated on every push; the resolver and the piston-less push now take an explicit excluded cell.
- Fixed / 修复（P1-6 / P2-3）：收回时没有先结束前沿格仍在飞行的移塞（原版第一步就做），导致 1 刻脉冲下蜂蜜活塞的瞬推拉回失效、所有黏性活塞的活塞头在前沿格多待 2 刻。现在收回无条件先对该格 `finalTick`。Retracts now finish the front cell's flying moving piston first, exactly like vanilla.
- Fixed / 修复（P1-7）：**所有**模组活塞在不拉回的收回路径上都丢掉了头清除本该发出的形状更新与一阶邻居更新（无更新清头让后面的 `removeBlock` 变成空操作）——红石端杆旁边的红石灯因此一直亮着。现在按原版分流：拉回路径无更新清头（供解析器让位），非拉回路径走 `removeBlock`（带更新）；红石端杆的二阶广播保留。Every modded piston lost the head-removal updates on the non-pull retract path — a lamp beside the redstone end rod stayed lit. The head is now cleared vanilla's way on each path, and the redstone head keeps its second-order burst.
- Fixed / 修复（P1-8）：1.19.4 移除外加活塞头不销毁底座（原版头只认自己的两种活塞）。补了 `onRemove` 覆盖。On 1.19.4 a removed modded head left its base behind; an `onRemove` override now uses the mod's own base check.
- Fixed / 修复（P2-4）：含水方块被当成液体（镐活塞不挖、后坐活塞推穿、重力活塞穿过）。现在只把真正的液体方块（`LiquidBlock`）当流体。Waterlogged solids counted as liquid; only real fluid cells count now.
- Fixed / 修复（P2-5）：马铃薯活塞规则 3 未受罩面隔断，黏液结构会把带罩活塞一起拖走。现在罩面在规则 2/3 上是隔断（带罩黏塞自身五面黏不受影响）。Potato rule 3 now respects the hood barrier.
- Fixed / 修复（P3-4）：全更新置后(黏)活塞不再把 `finalTick`（前沿/二格移塞落位）的更新并入批次，它们在批次外按原版时点即发。The deferred piston no longer batches `finalTick` updates.
- Fixed / 修复（P3-5）：1.19.4 的游戏事件改回 `PISTON_EXTEND` / `PISTON_CONTRACT`，与原版一致（影响振动频率/幽匿感测体）。1.19.4 emits the dedicated piston game events again.
- Fixed / 修复（P3-6）：1.19.4 风弹活塞的手动回退补上蜂巢/蜂箱（怒气范围内的蜜蜂）。The 1.19.4 wind-charge fallback now angers bees around a beehive too.
- Fixed / 修复（P3-7）：镐活塞的掉落现在经原版战利品表（`survives_explosion` 生效），携带镐在放置时先写入再去判定首次伸缩。The pickaxe piston's drops go through the loot table again, and the carried pickaxe is written before the placement extend check.
- Cleaned / 清理（P3-8）：删掉 12 张没有任何模型引用的贴图（以及 2 个无引用的递推底座模型），`gen_assets.py` 新增"无未引用贴图"自检并在每次生成后自动清理。Removed 12 unreferenced textures (plus 2 unreferenced recursive base models); the generator now prunes and verifies them.
- Fixed / 修复（P3-9）：26.1+ 马铃薯飞行队列的存档 id 改到自有命名空间。The potato flight saved data moved to the mod's own namespace on 26.1+.
- Testing / 测试：`tools/piston_testbed.py` 新增 7 组回归用例（拐推×黏性方块、递推黏塞粘接结构、蜂蜜短脉冲、收回头清除更新、含水方块、罩面隔断、移除头销毁底座），四节点均可运行。Added regression cases for every fix above.

### 0.3.1

- Fixed / 修复：镐活塞的携带镐在第一次伸缩或被任意活塞推/拉后就变成默认下界合金镐（移动活塞只携带方块状态、落地重建默认方块实体）。现在把镐挂到移动活塞上随行，落地写回并同步 `tool` 状态；自身收回、被原版/模组活塞推动、被拉回、马铃薯与无活塞推动路径全覆盖。The pickaxe piston's carried pickaxe survived no move — the stack now rides the moving piston and is written back on landing, on every path that moves it.
- Fixed / 修复：`potato_push_limit` 在 1.19.4/1.21.10 的正式包里注册失败（按 Mojang 名反射查找，运行时是 intermediary 名）导致规则不存在、静默回落 32——改走 fabric-game-rule-api-v1（映射无关）。1.21.11+/26.2 同步改为自命名空间 id `piston_diversified:potato_push_limit` 并补语言键。 注意：自命名空间使 0.3.0 旧存档首次加载时整份 game_rules 解析失败（所有 gamerule 回落默认值，需重设），详见上方升级提示。The gamerule registered by Mojang-name reflection only in dev; production 1.19.4/1.21.10 silently fell back to the constant — now via the Fabric game-rule API. The 1.21.11+/26.2 id moved to the mod's own namespace.
- Fixed / 修复：发布物 `build/libs/` 里的 jar 与源码不同步（旧签名 Mixin 会导致客户端渲染阶段崩溃）——本次 clean 全量重建，并新增 `tools/check_release_jars.py` 产物自检（校验 `PistonHeadRendererMixin$moddedHeadState` 单参签名）。Rebuilt all release jars from clean and added a release self-check for the mixin signature.
- Fixed / 修复：`mineable/pickaxe` 标签漏掉 v3 的 5 个变种（带罩×2、全更新置后×2、对推）及其头部，四节点全部补齐并改为由 `tools/gen_assets.py` 生成，避免下次再手改四处。The mineable/pickaxe tag missed all five v3 variants and their heads on every node — now generated from the variant table.
- Fixed / 修复：拐推弯头在水平朝向 + 南/北拐弯（以及竖直朝向 + 南/北拐弯）下杆与盖板之间留 2px 缝隙（碰撞箱/轮廓与盖板不咬合）。The bent head's arm left a 2px gap against north/south plates.
- Fixed / 修复：1.19.4 测试床的 `initial-enabled-packs` 不含 mod 数据包，数据文件校验实际是空跑——测试床现在每次启动都会合并写入。The 1.19.4 testbed booted without the mod's datapack, so its data-file check was vacuous — the pack list is now merged in on every boot.
- Cleaned / 清理：删除 22 个孤儿资源（3 个从不注册的 `strong_piston_*_head` blockstate、19 个无引用模型），`gen_assets.py` 新增"无未引用模型/无未注册 blockstate"与拐推几何咬合、`_LOCAL_BEND` 6×6 完备性自检。Removed 22 orphan resources and added generator self-checks (no unreferenced models, no unregistered blockstates, bent-head plate/arm bite, bend-table completeness).
- Documented / 文档：马铃薯活塞对含水状态方块的已知限制（见活塞列表）与重力活塞下推伸出后的"保持伸出"设计特性；补全更新置后活塞的兼容性说明。Documented the potato piston's waterlogged-block limitation and the gravity piston's stay-extended behaviour as intended.

### 0.3.0

- mod v3: hooded piston / hooded sticky, deferred piston / deferred sticky, opposing piston. 带罩/带罩黏塞、全更新置后/黏塞、对推活塞。
- The hood is a five-plate whole-cell shell (models + collision boxes match); 带罩黏塞's five outer faces are sticky in both states, while any hood face is a sticky barrier (罩面隔断). 罩=五块盖板整格壳；带罩黏塞五面黏、其余罩面隔断。
- 全更新置后(黏)活塞 defers every move update (NC / PP / extra) into one FIFO batch replayed at the stage tail; mixins on `ServerLevel`, `BlockStateBase` and the vanilla resolver collect them. 全更新置后(黏)活塞把全部更新入批延后到阶段末回放。
- Version-specific engine differences for the deferred batch live in the interception layer; on 1.19.4 the batch carries only NC/PP (no extra update). 版本差异收在拦截层：1.19.4 无额外更新。

### 0.2.1

- Fixed / 修复：含水方块被马铃薯活塞复制（源格改为置水，脱水副本飞行）。
- Fixed：后坐活塞底座回移动画对客户端不可见（~2gt 闪现）。
- Fixed：马铃薯飞行链在下界/末地永久冻结（飞行队列现按维度推进）。
- Fixed：马铃薯结构顶到世界边界时最前排方块丢失（出界即整体停住）。
- Fixed：递推活塞伸出态基座模型杆短 4px（与碰撞箱不符）。
- Fixed：缩回的自制活塞永远推不动（现与原版缩回活塞一致可推可拉）；伸出的自制活塞按原版语义不可推；1.19.4 缩回基座不再导红。
- Fixed：1.19.4 风弹回退现会引爆 TNT 且作用半径与原版一致。
- Change：马铃薯活塞把黏到的可替换方块（草、雪片）作为真实成员完整带走，含水方块脱水飞行、原地留水，正前方的方块实体挡停推动（不会被带走）。
- Change：重力活塞头可被其他活塞推拉（其余活塞头维持不可推拉）。
- Change：自制活塞基座/头/递推杆挖掘速度与原版活塞一致（补 mineable/pickaxe 标签）。

### 0.2.0

- mod v2: potato, pickaxe, recursive (×2), turn push (×2), wall merge (×2), 0-tick (×2), gravity, strong (I–III). 马铃薯、镐、递推×2、拐推×2、墙并×2、0t 计划刻×2、重力、强力三档。

## License / 授权

[WTFPL v2](./LICENSE) — do what the fuck you want to.
