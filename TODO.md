# TODO（客户端）

> 维护规则同 `CHANGELOG.md`：**只加不减**；错误/过时的条目**保留并加注记**；完成时标 `[x]` 并补提交哈希。
> 最新条目在最上面。状态记号：`[ ]` 未做 ｜ `[~]` 进行中/部分 ｜ `[x]` 已完成。

---

## 2026-10-11（✅ 已完成）— `#24 LineSync`：**断线重连后能看到对方轨迹线**（`78d31bc`→`543d9fa`）

- [x] **`#24` handler**：修复过程 4 个坑（详见 `../docs/__field-line-sync.md` §6.1 与 `CHANGELOG.md`）：
  Thumb bit0（SIGILL）→ vptr 校验（堆对象不在父库区间）→ **线格打包 `x|(y<<16)`**（写成 `<<8` 使所有格塌成同一格 →
  空链 → `fault 0xe`）→ 首格 peer 用**线外"上一格"**（`c0-(c1-c0)` 外推）。**用户实测确认同步成功 ✓**
  （`applied=2 skip=0`，无新 tombstone）。**结论：旗/unit 都不是问题**（`GetLineUnit` 任意格都非空）。
- [ ] **`#24` 之后的持续同步**：目前只在入局/重连发一次；若线在重连后仍不"续画"，考虑线变化时增量补发。
- [ ] **清线**（线被消费/切断时撤格）未做 —— 重连方可能看到"已经填掉的旧线"仍在。

## 2026-10-11（15:40）— ⚠️ **幽灵领地复现**（重生后出现"同色但不属于自己"的地块）—— 待修

- 用户实测（本轮线同步修好后）：**重生后发现一块地不属于自己**，"同色但行为上是某个敌人的"
  （从该块地**引不出自己的轨迹线**）。
- 服务端已核实（Field 日志 + 客户端自有日志）：**死亡→重生的报文时序是正确的**：
  `#3(v,killer)`(动画) → 700ms `#3(v,0)`(destroy/清领地) → `#17(新 per-life id)` + `#2`(重建)；
  `DEATH_CLEAR_MS=700` < `REBIRTH_MS=3000` ⇒ **"延迟 destroy 打到新旗"不成立**（已排除）。
- 初判：**客户端侧"旧旗"没被真正删掉/其格子没从场景网格里抹掉** ⇒ 旧旗（同队/同 index → 同色、
  但是**另一个 manor 对象**）的格子永久残留 ⇒ 看起来像"同色敌军领地"、也引不出线。
  这正是历史条目里"**有格子但玩家未绑**"的同一族问题（`#1` manorID / `#3(killer=0)` 两条路都没根治）。
- **下一步（按此顺序）**：
  1. **IDA**：反编译 `CGameConnToField::OnMsgCommand<CF2C_NotifyPlayerDestroy>`（`#3` handler）——
     确认 `killerID==0` 分支的**执行顺序**与范围：是否先 `DestroyPlayer` 再 `CManor::RemovePlayer`（若先销毁玩家对象，
     则随后 `RemovePlayer` 读已释放的 `player+292` → 找不到旗 → **旗永不被删**）；以及是否**清网格格**。
     （现有注释称它"清尸体/轨迹/领地"，需实证。）
  2. 选路（据 1 的结论）：
     - (a) **服务端重画**：在重生前**快照旧旗的格**，重生时用一条"覆盖"消息把这些格重新画成**空地/新旗**
       —— 需要确认有没有"清格"语义的消息（`#17`+`valuation`/空旗 是否可行），或让客户端补一个；
     - (b) **客户端 re0hook**：加一个"按 manor 清格"的能力（我们已有 `scene/GetLineUnit/GetManorUnit` 等地址，改动可控）；
     - (c) 若 1 证明是"销毁顺序"问题 → 改服务端 `#3` 的**发法/顺序**（例如先 destroy 再单独发 Die，或改成两队两段不同 id 的旗）。
  3. 复现判据：重生后，**旧位置**的格子应消失（而不是变成同色异旗）。

### ▸ 2026-10-11（15:50）IDA 查证结论：**旗销毁时"没人清格子"**（根因确认）

反编译（`libShellClient.so`）：
- **`#3` handler** `OnMsgCommand<CF2C_NotifyPlayerDestroy>` @ `0x388330`：
  - `killerID==0` 分支 = **先 `(*(scene->vt+232))(scene, player)` → `0x337EE2` = `CGameScene::RemoveObject`**
    （只做：角色虚表+28、`ResetSpeed`、**从 scene 的 id→角色 Rb 树里摘掉**、`UnRegisterMoveCharacter`）
    **再读 `*(player+292)` 取旗 → `CManor::RemovePlayer(旗, player)`**。顺序上 `+292` 仍在（`RemoveObject` 不释放对象）✓。
- **`CManor::RemovePlayer` @ `0x33E90E`** → `RemoveLinesByPlayer`（只清**线**）→ 从"玩家集合"摘除该玩家 →
  集合空则 `vtable[6]` = **`~CManor`（`0x33E9C8`，D0 删除）**。
- **`~CManor` @ `0x33E9C8`**：只 `_M_erase` 两棵 Rb 树（线/玩家）+ `~(CManorNode)`（把自身从链表摘掉）。
  **★完全没有任何"遍历自身 unit 并清格"的动作**；`CManorNode::~CManorNode` @ `0x33E60C` 也只是
  `TGammaList<CManorUnit>::CGammaListNode::Remove`（解链）。
- ⇒ **旗对象被销毁时，它的格子仍留在场景网格里 → 永久渲染 → 幽灵**（同队/同 index ⇒ 同色；
  但已换新旗对象 ⇒ "不属于你、也引不出线"）。**根因就是这条**，不是服务端时序（已排除）。
- 可用的"清格原语" = **`CManor::RemoveUnit` @ `0x33E2DC`**（`UpdateIdleGrid` + `CManorUnit::Remove`(+8=0) + 旗计数--），
  它目前**只**被 `CManor::AddManorUnit` 在"格子换主"时调用 —— 没有消息会触发它。

**候选修法（按推荐度）**
- (A) **客户端 re0hook**：hook `CManor::~CManor`（`0x33E9C8`）**入口**，遍历该旗的 unit 逐个调
  `CManor::RemoveUnit`（需要理清旗的 unit 链表遍历方式：`CManorNode::PushBack`(`0x33E36A`) 维护
  `unit+0/+4/+8` 与旗侧 head/tail；也可用旗的计数 `旗+0x68` 兜底）。→ 最干净，且**服务端不用改**。
- (B) 服务端侧：重生前**快照旧旗格**，用某种"清格"手段覆盖 —— 目前**协议里没有**这种消息（`#17` 只能加/扩展），
  除非走 (A) 让客户端补一个"按 id 清格"的 `#24`-式自定义消息。
- (C) 先不改协议，重生时把旧区域**用新旗重画**（格子变回自己的）—— 与"死亡=领地消除"的用户规格冲突，
  且会让玩家白得领地/分数，**不推荐**。

## 2026-10-11（21:00）— 幽灵领地"**多数仍在**"：`#24`-时重绑**抓不到**（孪生旗在填充之后才产生）

- 用户复测（A(守卫) + (a)(b) + FFA 取色 之后）：**有时完美，多数仍是幽灵**；
  且 **"正在完成一次圈地时重连 → 连初始领地都变幽灵"**，**不圈地时初始领地正常**。
- 结论（时序）：**join 时刻是自洽的**（`#1` entries 带活旗 id + 完整网格 ⇒ 网格与 `player+292` 同一面旗），
  所以"不圈地"正常 ✓；而**"完成圈地"时服务端 `send_manor_fill()` 会灌一大批 `#17`**（大闭环上千条）
  ⇒ 每条走 `CGameScene::AddManor(id, …)`，**在已存在该 id 的情况下又造出一面新旗**（`sameid>0` 的来源）
  ⇒ **填出来的领地归了新旗 X2，而 `player+292` 还是旧旗 X1** ⇒ 那块地"不是你的"（幽灵）。
  重连恰逢填充时，连初始领地也会被后到的 `#17` 划到 X2 上 ✓ 与用户描述完全一致。
- **⇒ 我在 `#24` 时的"重绑"只能修 join 当时的状态，抓不到"join 之后再被 `#17` 造出来的孪生旗"。**
- **下一步（两选一，我推荐 S1）**：
  - **S1 客户端自愈（小、稳）**：`#24` 时把"oid → 该玩家的 `player*` + 旗 id"记下来（最多 4 条），
    然后**心跳线程每 3s 扫一次网格**：若发现"同 id 但不同对象"的旗在网格里拥有格子 ⇒ **把 `player+292` 重绑到
    拥有领地的那面旗**（并让线挂它）。这样无论孪生旗何时产生都会被纠正（成本：~14k 格 × ≤4 id 的扫描/3s）。
  - **S2 客户端根因**：hook `CGameScene::AddManor`（或 `#17` 的处理入口），**id 已存在就复用、不再新建** ——
    从根上不产生孪生（需要 hook + 反编译 `AddManor`，工作量比 S1 大）。

## 2026-10-11（22:00）— ✅ 幽灵"第 1 步"见效（`1e0f3f6`）+ 两个新观察

- ✅ 用户复测：**初始领地与新填的领地都可用** ⇒ `CGameScene::GetManor(id)` 活旗判定 + 残留清理**生效** ✓。
- 🟡 **补敌方领地空位时，自己的领地"闪一帧"**（观感问题，非功能）：
  怀疑是**残留清理/填充 `#17` 触发了整块重绘**，或清到了"其实是自己的格"。
  下一步：把 `rebind=2` 那次清的格数/坐标打出来看是否异常（数量或位置离谱即中）。
- 🟡 **"错误初始领地颜色"与"初始生成时要替换的 AI 刷新位置"相关**（用户观察）：
  即出生点附近残留着**那个 AI 的领地/旗**（颜色 = AI 的色，而非玩家的色）。
  ⇒ 说明"**真人顶替 AI 坑位**"时**没有把该 AI 的领地/旗清掉**。
  下一步：在 join/顶替路径上对**被顶替的 AI 坑位**调 `clear_manor_cells()`（会顺带下发 `#13` 清客户端），
  并确认 `create_initial_territory()` 之前是否漏清（现在 `create_initial_territory()` 内部只清**自己的** `manor_index`）。

## 2026-10-11（当前）— 颜色/幽灵领地现状（round1/round2 实测）+ 下一步判据

- **玩家2 自己视角**：反复退出重进时 HUD 领地%**逐步下降**（15.6→11.1→11.1→0.0；17.8→13.4→13.4→11.7→31.9→14.7）
  ⇒ 说明"自己那面旗 Y"只拥有**一部分**格子，另一部分挂在**同 id 的另一面旗 X** 上（= 幽灵）
  ⇒ 每次重进/填充都可能把更多格子划到 X ⇒ % 递减 ✓（与"拖不出线"同源：`+292`=Y 而格子的 owner=X）。
- **房主视角**：玩家2 的领地面积**稳定** ✓（证明服务端数据没错），颜色**有时对（round1）有时错（round2）**。
- **死亡/自杀**：房主侧**正常（有过渡）**；玩家2 侧**只有 Y 的那部分有过渡**，X 上的幽灵部分保留 ✗。
- ⇒ 两轮实测共同指向：**X 与 Y 并存**是核心；而 `fault 0x15`（= `manor+21`）证明 **X 至少有时是"已释放"的对象** ✗
  ⇒ **必须先能区分"活 X / 死 X"**，才谈重绑或清格。
- **下一步（按序）**：
  1. **找判据**（逐个实验）：① `CManorEntity` 引用计数（vt+10 `GetRef`）② 旗的**玩家集合非空**（`manor+0x24` 起的 Rb-tree / 计数）
     ③ 直接调 `CGameScene::CheckManorDestroy(scene)` 让游戏自己清掉"没有玩家的旗"，然后再看 X 是否还在；
  2. 判据可用后：**死 X ⇒ 用 `#13` 清它的格**；**活 X ⇒ 重绑（只读不改内存）**；
  3. 若判据找不到 ⇒ 转**根治双对象**：让客户端只保留一面旗（hook `AddManor` 里那次 `(*vt+228)(id,color)` 工厂，
     id 相同就复用已有对象 —— `AddManor` 自身已按 id 去重，但**工厂仍被调用**，怀疑就是它造出 X）。
- ⚠️ 教训（已记）：对"可能是野指针"的对象，**先判死活，再读写**；`re0_ptr_ok(vptr)` 只证明"首页可读"，**不证明对象活着**。

## 2026-10-11（23:30）— 修"圈上敌方领地留空地皮/闪一帧"（`6ee6e10`）+ 两个待办

- ✅ `6ee6e10`：`#13` 是按**格坐标**清格的，而那些格此刻可能已被**别人**（填充方/圈地杀后的接管方）合法占用
  ⇒ 原来会把"刚圈好的地"也清成**空地皮**并造成"闪一帧"。现**只清"已死/残留"旗**（`GetManor(id) != owner`），
  活旗的格一律不动（记 `miss`）。日志里那种 `cleared=0 miss=25` 就是"该格已被活旗占用/本来就空"的正常情形。
- [ ] **探针日志改成 `--verbose` 开关**（用户要求：将来把 `PROBE …` 收到 `--verbose` 下，默认不打）。
- [ ] **玩家2 自己视角的"初始领地颜色错"**（房主看是对的 ⇒ **数据没问题**）：
  - 现象：**自己的**初始领地颜色错；**重生后恢复正常**；**重进（重新入局）不解** ✗。
  - ⇒ 说明"**本地玩家自己那面旗**"在 join 路径下用了**另一个取色来源**，而 `#17`（重生）路径是对的。
  - 下一步：查本地玩家的创建/上色路径（Lua `CPlayerClientLua:OnInsertToScene` 里
    `nColorID = self:GetManor():GetColorID()` 只对团战/团队生效 `if nRoomType == eRT_Team or eRT_TeamSecret`
    ⇒ **限时赛(FFA) 走的是另一个分支**！很可能就是这里：FFA 下本地玩家的 `nColorID` 取了别的来源）。

## 2026-10-11（22:30）— ⚠️ "错误初始色"两条假设被推翻（需新探针）

## 2026-10-11（22:30）— ⚠️ "错误初始色"两条假设被推翻（需新探针）

- ❌ **"顶替 AI 时没清它的领地"假设不成立**：`_takeover` 分支（`field_server.py` 2317-2359）随后走
  `create_initial_territory(team, …)`，而它**内部第一件事就是 `clear_manor_cells(manor_index)`**
  （现还会下发 `#13` 清客户端）⇒ 该 AI 的领地格在服务端/客户端都应被清掉。
- ❌ **"FFA 一人一色"假设不成立**：`self.manor_index = team = SLOT_TEAM[oid]` ⇒ **限时赛 manor 索引仅 {0,1,2}**，
  ⇒ `_manor_color(idx)` 的 `SLOT_TEAM` 映射与 `TEAM_COLORS[idx]` **完全等价** ⇒ `446a5a7` 那次改动是
  **no-op**（无回归、但也没修到问题）。⭐ 这也意味着"错误初始色"**不是取色函数**的问题。
- ✅ 需要新探针（服务端，join 时一行日志）：`mode/oid/manor_index/manor_id/_manor_color(idx)/TEAM_COLORS[idx]`
  ⇒ 用户复现"哪块颜色错、那块属于谁"时能直接对照。
- 观察到的规律（用户）："错误初始领地颜色"与**初始生成时要替换的 AI 刷新位置**相关 —— 结合上面两条被推翻，
  更可能是**客户端侧**：那块格子的 owner 旗是**按另一个索引/另一面旗**建的（例如 `#17` 携带的 manor_id 与
  网格 nibble 指向的 entry 不一致），需靠探针 + `#24` 的 `line/grid` 判定坐实。

## 2026-10-11（21:30）— ★S2 结论 + `deaa192` 重绑的**危险性**（IDA 实证）

- **S2 不可行/不需要**：`CGameScene::AddManor` @ **`0x338FEC`**（= `#17` 入口，CGameScene vt **+252**，
  注意 Itanium vtable 函数指针从 **+8** 起，先前我读偏了）**本身就按 id 查树去重**：
  查到 → `LABEL_39` 删临时节点 + **复用**；查不到才 `(*vt+228)(id,color)` 新建。
  ⇒ **`#17`/填充那批 `#17` 不可能造出"同 id 的第二面旗"** ⇒ 我此前"填充路径造孪生"的假设 **✗ 不成立**。
- ⇒ `sameid` 更可能是：**网格里的格子挂着一面"已被销毁(free)的旗"**（释放内存里 `+28`(id) 仍可读到旧值）
  —— 即**原始的"旗销毁不清格"幽灵机制** ✓。
- ⚠️⚠️ **因此 `deaa192` 的"重绑到网格里扫到的那面旗"可能把 `player+292` 绑到已释放内存** ⇒
  既解释"多数仍幽灵"，也**可能是我引入的偶发崩溃**。**必须修正**。
- **修正（下一步实施）**：改用 `CGameScene::GetManor(id)`（**`0x336804`**，按 id 查**活旗**）判定：
  - `GetManor(id) == 我的旗` ⇒ 网格里同 id 的格子是**残留/野指针** ⇒ **清掉它们**（`RemoveUnit`+`InvalidateManorEntity`）；
  - `GetManor(id) != 我的旗`（且非空）⇒ 真·孪生 ⇒ 重绑到 **`GetManor(id)`**（保证是活对象）；
  - `GetManor(id) == 0` ⇒ 我的旗本身就不在场景表里（异常）⇒ 只清残留、不重绑。
- 另：`CGameScene::CheckManorDestroy`（被 `GetIdleColorID` 调用）说明"旗销毁"是**惰性**处理的，
  格子残留正是它的缝隙 ⇒ 也可以在这里挂"清残留格"的钩子（比扫网格更省）。

## 2026-10-11（19:00）— 孪生旗（`sameid`）**大部分时候仍在**：用户实测"有时完美、多数幽灵"
- 实测结论：`deaa192` 的"以网格为准重绑"**有效但不稳**（有时完美、多数仍是幽灵）；且
  **重生/重连若发生在"正在完成一次圈地"时，连初始领地都会变幽灵；完全不做圈地时初始领地正常**。
- 这指向：**重复对象是在"领地被写/被填"的路径上产生的**，而不是每次 join 必然发生。
- **下一步（服务端治本，两条一起做，需实测验证）**：
  1. **join 不再为自己的旗走 `#17` 重发**：`build_join_grid(self.manor_index)` 目前把**本机自己的格**
     从 `#1` 网格剔除、再靠 `broadcast_manor_cells(only=self)` 用 `#17` 补回 —— 而 `#1` 的 entries
     本来就带 `manor_id_of(idx)` ⇒ 网格 nibble 与 entry id 已自洽，**这次重发很可能就是"第二面旗对象"的来源**。
     ⇒ 试：join 用 `build_join_grid(None)`（自己的格也留在网格里），并**去掉那份 `_migrated` 的 `#17` 重发**。
  2. **颜色口径统一**：`create_initial_territory()` 与 `broadcast_manor_cells()` 用的是
     `TEAM_COLORS[manor_index]`，而 `#1` entries 用的是 `_manor_color(idx)`（= `TEAM_COLORS[SLOT_TEAM[...]]`）。
     团战里二者**可以不同** ⇒ 同一 id 的两面旗**颜色不同**（正是"线色≠地色"的观感来源）。统一成 `_manor_color`。
- 若这两条后仍复现 ⇒ 改为**客户端治本**：让 `AddManor` 按 id 去重（re0hook hook 或 `#1`/`#17` 的处理入口）。

## 2026-10-11（17:00）— ⚠️ **旗 id 口径两端不一致**（幽灵领地"清不干净"+ 轨迹线颜色错）

- 实测（`#13` 上线后）：幽灵领地已能**当场**消除 ✓，但出现两个新症状：
  1. **一侧 `cleared=N` 正常、另一侧 `cleared=0`**（同一 `id`！）：
     `ClearManor id=22 (cells=2219)` → B `cleared=2219` / A `cleared=0`；
     `ClearManor id=13 (cells=11581)` → B `cleared=25`（也只清掉 25）。
  2. 重连后**圈地方"轨迹线颜色 ≠ 其领地颜色"**。
- 结论：**同一台客户端上，"网格格子的所属旗对象"与"`player+292` 绑定的旗"不是同一个对象/id**，
  而且**两端各不相同**。⇒ ① 按旗 id 清格在部分客户端必然清不到；② 线的颜色取自它挂的旗
  （我 `#24` 用的是 `player+292` 那面旗），若它与网格用的旗不同 ⇒ **线色≠地色**。
- **建议修法（按优先级）**：
  1. **`#13` 改为"给格坐标"而不是"给旗 id"**：`[13][u16 n][n×（x,y）]`（超 1023B 分块）→
     客户端对每个格取 `GetManorUnit` → 直接对 `unit+8` 那面旗调 `RemoveUnit`（**完全不比较 id**）
     ⇒ 对 id 口径免疫，两端都能清干净。
  2. **`#24` 同理**：线的"挂哪面旗"已用 `player+292`（正确来源），但要确认**颜色**是否取自该旗；
     若线色另有来源（`CManorLine` 自己的字段），需在建线时补上正确颜色 —— 待反编译 `CManorLine` 的
     ctor / 渲染取色点（`CManorLineClient::CManorLineClient@0x392AE0` → `CManorLine::CManorLine`）。
  3. 根治方向：**统一旗 id 口径**（服务端 `manor_id_of` / `#1` 条目 / `#2` 的 `SPC_TEAM_ID` / `#17`
     必须始终指同一个 id），但这会牵动 per-life id 机制（当年为躲"复用已删 id 崩溃"而引入），需谨慎。

## ⚠️ 教训（`c020094`）：注入库里用**函数指针**调父库代码必须置 Thumb 位

- 父库 `libShellClient.so` 全是 Thumb；C 里 `(fn_t)(base + off)` 调 **偶数地址** → CPU 按 ARM 译码 →
  **SIGILL（signal 4）**，症状是"重连瞬间双端崩溃"。统一用 `PARENT_FN(off) = (base+off) | 1u`。
- 本库**自己**的 C 函数地址**不要** `|1`（编译器已带 Thumb 位）。
- 用 IDA 给的地址直调时，**先加"指针落在父库映射区间"的粗校验**再调用，宁可不生效也别踩崩游戏。

## 2026-10-10 —— A2（轨迹线同步）+ `fault 0x124` 空指针守卫（客户端 native 补丁，待开工）

> 服务端侧所有"零补丁"办法已试尽：A1 / A1' 用 `#4` 回放轨迹**不能**重建远程线（`#4` 只移动角色，"线"另有状态）。
> 因此轨迹线同步只能在**客户端注入**。本节与 `Re0_dedicated_server/TODO.md` 同步记录。

▸ 2026-10-10 进展：`Re0_dedicated_client/re0hook/` 已建（`re0hook.c`/`build.bat`/`README.md`），NDK r30 编译通过
（`ELF32 / EM_ARM / ET_DYN` = armeabi-v7a）。**注入阻塞**：`libShellClient.so` 的 `.dynstr` 尾仅 **1B**、
`.dynamic` 尾仅 **4B** → **无法追加 `DT_NEEDED`**；且 9 个既有依赖**全在用**（`libandroid.so` 的
`AInputQueue*/ANativeWindow*/AConfiguration*` 等都被 import）→ **也不能"改名顶替"**。
→ **下一步择一**：
 ① **ELF 手术**：扩 `.dynamic` 所在 LOAD / 把 `libre0hook.so` 名字写进 `.dynstr`（并改 `DT_STRSZ`）→ 追加一条 `DT_NEEDED`；
 ② **改 DEX**（更省）：在 app 早期类的静态初始化里 `System.loadLibrary("re0hook")`；库内**起线程轮询**等
   `libShellClient` 出现（`dl_iterate_phdr`/`/proc/self/maps`）再打补丁 —— **免 ELF 手术**、可行度高（推荐先试 ②）。

▸ 2026-10-10（夜）**已打通 ✓（路线比 ①② 都简单）**：不需要 DEX 改造——父库可直接**静态改 .so 文件**
（方案C 早就用"两 LOAD 间 0x48C 零填充"当洞穴；本目录 `re0hook/`）：
  1. 借 `.dynamic` **空槽 [35]** 写 `DT_NEEDED libre0hook.so`（**相对名**，双包通用；名字串放洞穴尾 `0x531410`，
     `DT_STRSZ` 放宽覆盖）——`re0hook/tools/mk_patch.py` 生成 `libShellClient.patchedD.so`；
  2. `re0hook/libre0hook.so`（NDK r30）构造器：找父库基址 → 运行时把 86B trampoline 写进洞穴 `0x531110`
     → `0x33E55C` 改 `B.W` → **首个负载 = `CManor::AddManorUnit` 空 owner 守卫（治 `fault 0x124`）**；
     计数器写父库 bss `0x6D7000/4`，线程每 3s 打 logcat（`hits=`/`null-skips=`）。
  3. Unicorn 验证 PASS（`re0hook/tools/test_tramp.py`）；MT MCP 封包 → `re0_1.3.3_hook{,_bili}.apk`（同签名）已装机，
     `loaded`/`guard installed` ✓、内存字节 ✓（详见 `CHANGELOG.md` 同日条目与 `re0hook/README.md`）。
  ⚠️ **修正**：`files/modules/libShellClient.so` 是**缓存**，启动时会被 APK 里的 .so 覆盖 → **改 .so 必须封包**
  （上面的①"注入阻塞"、下面代码洞"待确认"等旧结论都以此为准）。
  → 后续：① 进对局验证 `hits=N`（Houdini 执行运行时补丁）+ peer-kill 不崩；② 用本库写**线同步 handler（C 版）**。

▸ 2026-10-10（夜·补）`fa9bf16`：库的标记文件路径改为**按包名动态拼**（`/proc/self/cmdline` → `/data/user/0/<包名>/files/re0hook.log`）
  → 官方/B站双包通用（此前写死 bop，bili 包只能看 logcat）；重编 `libre0hook.so`（md5 `190ba220…`）并重打两包装机 ✓。

▸ 2026-10-10（夜·补2）`ef82ad7`：`logcat -s re0hook` 现在**每 3s 无条件**一条心跳
  `hb #n hits=N null-skips=M guard=ok`（心跳=线程活着、`guard`=补丁在位；线程名 `re0hook-hb`）；
  **进对局后 `hits` 增长** = Houdini 执行运行时补丁的最终验证（这是唯一还欠的实测）。

▸ 2026-10-10（夜·补3）`c4578df`：**★实机验证通过** —— 游玩中打出 `hits=1 null-skips=0 guard=ok`
  ⇒ **Houdini 确实执行了运行时写入的 trampoline**（DT_NEEDED+C 库+运行时改写这条机制成立，**不必**退回静态穴 hook；
  线同步 handler 可直接用本库 C 环境）。同时按用户要求把日志改回**只在变化时输出**（3s 检查线程保留、默认静默）。

### ⚠️ 前置发现（2026-10-10）：**没有可用的 code cave**
- 可执行 section 仅 `.plt`(4040B) 与 `.text`(2.87MB)；扫 `.text`/`.plt` 的零区：**`.text` 只有一个 15B 零区
  `0x3E58F8`，但它是字面量池**（有 2 处 DataRef `0x3e550c`/`0x3e551c`，末尾 `0x80000000`）→ 不可占用；
  `.plt` 无零区。`LOAD0` 虽 R+X，但段内 `.dynsym/.dynstr/.hash/.rel.*` 等是数据（MT 判 non-exec）。
- ⇒ 直接 `B.W <cave>` 的做法**不可行**。可行替代：
  1. **劫持一个"死不用的函数"**（`.text` 内无 caller 的桩函数）作为 cave（有风险，需确认无 xref/无虚表引用）；
  2. 或找一个**等长改写**（见下）；3. 或换思路：**服务端根因**（避免"无 owner 旗"）。
- ▸ **2026-10-10 用户决定**：本方案（`DT_NEEDED` 注入自带 `libre0hook.so` + 构造函数里运行时打补丁）**先记录**，
  **以后解决"归属问题"（轨迹线同步等）时再尝试**。服务端侧先穷尽能做的。
- (a) 的等长改写思路（4B@`0x33E560`）：`CBZ R0, 0x33E57C`(2B)+`NOP`(2B) 能避免崩溃，但会**跳过 `R2` 的加载** →
  后续 `CMP R2,R3` 用陈旧 `R2` → 击杀判定错误（不可用）。**等长无解**，必须腾出空间。

### (a) `fault 0x124` 守卫（优先级最高；圈地/重连会硬崩）
- 现场：tombstone t23/t25/t28/t29 均 `fault addr 0x124`、`esi=3` → `CManor::AddManorUnit` 的 peer-kill 分支：
  ```
  0x33E554  LDR R3,[R0] / LDR R3,[R3,#8] / BLX R3   ; R0 = peer 旗的 owner 玩家（可为 NULL）
  0x33E55A  LDR  R1,[R5,#0x50]                        ; v26
  0x33E55C  LDR.W R3,[R1,#0x124]
  0x33E560  LDR.W R2,[R0,#0x124]   ; ← R0=0 → fault 0x124
  0x33E564  MOV R8,R0 ; CMP R2,R3 ; BEQ loc_33E57C ; （击杀） ; loc_33E57C: ADDS R7,#1 ; B 0x33E46C
  ```
- 补丁：`0x33E55C`(4B) → `B.W <cave>`；cave 写（**候选 cave：782B 零区 @ 文件偏移 `0x14AA4E`，可执行段**）：
  ```
  LDR.W R3,[R1,#0x124]     ; 原指令
  CMP   R0,#0
  BEQ   skip
  LDR.W R2,[R0,#0x124]     ; 原指令
  B     loc_33E564         ; 0x33E564 继续
  skip:
  B     loc_33E57C         ; 0x33E57C 跳过击杀
  ```
- 流程：`mt_apk_workspace_open` → `mt_apk_session_create` → `mt_apk_native_patch_instructions`
  （`file_offset` = IDA 地址）→ `mt_apk_build` → `adb shell pm install -r <设备路径>` + **清缓存**。
- ⚠ 动手前先 `mt_apk_native_map_address`/`native_inspect` 确认 `0x14AA4E` 是**被加载的可执行 file-backed 映射**。

### (b) A2 线同步
- 已知：线对象 = `CManorClient::CreateManorLine@0x392B04` → `new CManorLineClient(0x2C)`；加格 = `CManorLine::AddUnit`；
  挂到玩家 = `CPlayerClient::SetCurLine@0x394EDC`（玩家"当前线"字段 `+360`、绑旗字段 `+292`）。
- 注入：`CGameConnToField::RegisterMsgCmd@0x389844` 运行时构建派发表（`vector<CMsgFunction>`，项 **20B/id**，
  索引 = 消息 id（**u8**）：`{+0 CheckMsg, +4 OnMsgCommand, +12 size, +16 name}`）。需 **hook RegisterMsgCmd**
  追加一条新 id（如 `#0x40 LineSync`）的 handler（手写 ARM）。
- handler：按 `objectID` 取玩家 → `manor->CreateManorLine(player)` → 对每个线格 `AddUnit` → `SetCurLine`。
  服务端在重连/迟到**只发给本人**下发线格；**清线**方案另设计（线被消费/切断时撤格）。
- 顺序建议：**先 (a)（小、稳、直接消崩），再 (b)**。
- ▸ 2026-10-10 深夜（本轮起手线同步）：**客户端侧逆向完成**（详见 `docs/__next-session/NEXT-SESSION-13.md` §1）：
  `SetCurLine` 仅一条 `str.w r1,[r0,#0x168]`；`CreateManorLine(manor,player)` = `new(0x2C)` + ctor `0x392AE0`；
  线对象 vptr = `*(GOT@0x558650)+8`（vtable `0x54A970`）；**AddUnit 客户端实现 = `0x392CE4`**（先 `bl 0x38EEE2(line+0x14, unit+0xC)`，
  再尾调基类 `0x33E38A`）；单元结构 `x@+0xC / y@+0xE` 与领地钩子一致；派发表 `GetMsgFunction@0x3889C4` = vector
  （**20B/项、按 id 稠密注册且断言 `size==id`**）→ 新 id 需在注册完后追加/改写。
  **待做**：① objectID→`CPlayer*` 查表；② 派发表调用约定（可用"hook `#17` handler `0x3883A4` 打印入参"真机确认）；
  ③ 按 13 §2 写 C handler（注册 `#0x40` → `CreateManorLine`/`AddUnit`/`SetCurLine`）+ 服务端入局/重连下发线格。

▸ 2026-10-10（深夜·续）**★A2 不需要了（服务端即可）**：逆向发现 **`#1` 的 manor 条目本来就有"线段"**
  （`SetCurLine@0x394EDC` 的**唯一**调用点 `0x389318` 就在 `#1 AnswerJoinRoomSucceed` handler(`0x388C50`) 的条目循环
  `0x389142` 里；条目 = `[u16 oid][u8 a][u8 b][u8 hasLine][u16 nCells] + nCells×(x,y,val)`，
  链 = `GetPlayerByObjectID(0x3365C4)` → `CreateManorLine(0x33DEC4)` → `line->vt[+0x14]` → `SetCurLine`）。
  **根因** = 服务端把 `TEAM_COLORS[idx]` 填在 **`hasLine`** 位且 nCells=0 → 客户端每坑位 `SetCurLine(NULL)` **清线**。
  修 = **纯服务端**：`build_manor_entries(line_cells)` 发 `hasLine=1 + sess.trail`（server `775345c`；自测 case43）。
  → 本目录 re0hook 的 `#0x40` handler 方案**降级为兜底**（暂不做）；若 `#1` 路子实测不理想再启用。

## 2026-10-09

- [x] **对战表情商城"使用"本地同步**（overlay `ui_battleface/CWndBattleFaceItem.lua`）+ 等长回封打包
  （`re0_1.3.3_face{,_bili}.apk`，已装、已清缓存）。服务端配套 `99b54fb`（Field 按槽位下发 / `#45`/`#46` 处理 /
  `#1` 回推）。**待实测：出场/击杀/死亡三类各自生效、同类换装互斥**。
- [ ] 缓存删除已做；若后续再改 `ui_battleface` 相关 Lua，记得**同一** `223a4a58….r`（双记录）一起回封。

## 2026-10-08（第 7 轮·收尾）

- [x] 本轮客户端动作：overlay `OnDie` 带 killer（`b051f27`）+ 重打包 bop/bili 新包（`re0_1.3.3_nat_killer{,_bili}.apk`，已装）；
  部署流程与"缓存非运行时源"的实测结论已写入 `CHANGELOG.md`。
- [ ] **jinengjiacheng 技能加成 HUD**：属原生 `CRhythmWnd`（`This+10`="jinengjiacheng.wenzi"），**不在 overlay**；
  技能已改本机执行，**先肉眼验证是否已亮**（不亮再考虑客户端/服务端信号，见服务端 `TODO.md`）。
- [ ] **"两队分边"**（便于测真人互杀）：归到 World roster（服务端 TODO），客户端无需改动。

## 2026-10-08（第 7 轮·续4：待澄清）

- [ ] **真人"进不去敌队"**（用户 2026-10-08 描述，语义待确认）：疑似"真人的角色无法进入/触碰敌队 AI 以造成击杀"
  或"匹配入房进不去敌队"。待用户澄清后处理。
  （相关：AI 死亡未广播 → 观感"杀不掉"，修法已在服务端 `TODO.md` 记录。）
  ▸ 261008 zhuWin: 当前开发阶段还没有实现匹配队列机制，并且为测试方便当前刻意让进入 Field 第二方真人与第一个真人连接位于同一队伍，而不是随机分配，当前 Field 团战模式设定为非同时进场（实际团战 Field 开局需要禁止新玩家进场），存在诸多因未实现匹配队列而做的 HACK 处理（包括一些当前无奈设置但不应该设置的不当假设），需要完善匹配队列机制来实现同时进场

## 2026-10-08（第 7 轮·续3：AI 重生后击杀失效疑点）

- [ ] **AI 重生后不可被普通碰撞击杀（疑点）**：基类 `CPlayer::OnSetPosition` @0x343904 的碰撞击杀循环判定
  `*(v50+372) != 0` 才杀（`v50`=扫描到的附近玩家）。疑：服务端 `#2` 重建 AI 后该位未置位 → 重生后的 AI
  对**普通贴身碰撞**免疫（铁头/服务端强杀不受影响）。
  下一步：定位写入 `+372`(0x174) 的路径（构造 / `OnInsertToScene` / 重生流程），确认是否需要在 AI 重生时补一条消息；
  也可先试：AI 重生改"先 `#3` 销毁 + 再 `#2` 重建"（与真人重生一致）看是否恢复可击杀。
- [ ] **阵营重生点**：服务端已把 AI/真人重生改为"安全格"（本队领地→空格→原始点，`_safe_spawn_cell`，服务端 `258d477`）；
  客户端若也有重生点逻辑（`Teambattlerebornsaferange`），留意两边口径一致性。

## 2026-10-08（第 7 轮·续2：铁头碰撞判死线索）

- [ ] **铁头碰撞判死（CMPConcrete）**：`CMPConcrete` = 铁头魔法类；`OnAdd` @0x33cf60 → 调玩家虚表 +172
  （推测登记"碰撞即死"状态）。`CPlayer::KilledByPlayer` @0x342054 为**虚调用**（无直接 code xref，需从 vtable 反查调用点）。
  下一步：反编译 `CFightCalculator::UpdateMagic` @0x3349dc / `OnKilling` @0x334b04 及场景 tick 的碰撞检查，
  确认"击杀方客户端是否会对（远程玩家×本机）的碰撞判死"；若不会 → 需补客户端逻辑或改由本机**主动碰撞检测**上报。
- [ ] **实机判读**：复测后看 Field 日志——
  `PVP KILL victim=… by=…` = 链路通；`ENEMYOUT real-victim … ignored` = 有上报但条件不符；
  **两者都没有** = 客户端根本没判死（转上面那条深挖）。

## 2026-10-08（第 7 轮·续：击杀归属已落地 + 打包流程）

- [x] **击杀归属（Overlay）**：`OnDie` 携带 Killer → `@SELFOUT <killerOid>` / `@ENEMYOUT <oid> <killerOid>`；
  已重打包 bop/bili 两包并安装（见 `CHANGELOG.md` 同日条目）。〔待实机联合测试：铁头击杀、互杀横幅〕
- [ ] **Magic9 固化（客户端侧修法，推荐）**：让**本机**也执行固化——现状：使用者本机不执行
  （服务器模式本地技能路径被跳过），其他客户端经 `#19` 中继后为使用者执行 → 领地由其他方上报、分数归其他方。
  需要定位本机 UseSkill(技能 2) 的本地执行门（与方案B NOP 的 `OnSetPosition` 类似的门）。
  ▸ **2026-10-08 已用服务端方案绕过（大概率不需要客户端补丁）**：根因=**客户端按键只发 `C2F #10`、不本地执行**，
    而服务端只把 `#19` 转发给别人 → 本机永不执行。服务端改为 **`#19` 回发本机**（`80ceddd`）后，
    施法者本机按离线那套执行：固化视觉 + 本地判死都正常。**无需改客户端**。
  ▸ 同样机制也解释了**铁头**（magic7=property 9 击杀半径，纯客户端）：本机没应用 → 半径没放大 → 杀不动；
    回发 `#19` 后本机也会应用铁头（待实机确认）。
  ▸ 逆向：magic9=`CMPConcrete`→`CPlayer::ConcreteLine`→`CManorLine::Concrete`（无 IsServer 门）。
- [ ] **铁头（技能 7）受害方判死**：若受害方客户端不出 `OnDie`，查 `CPlayerClient`/`CFightCalculator`
  的碰撞死亡路径（服务端已就绪，只等客户端上报）。
- [ ] **jinengjiacheng HUD**（技能积分加成提示）：元素为原生（`jinengjiacheng.wenzi/.shuzifuhao` +
  `fx/cfg/jineng_jiacheng_{zi,da,xiao}.eft`）；需找字符串 xref 定位控制函数（本轮已记录线索，服务端侧待定）。
- [ ] **打包流程文档化**：等长原位替换 + MT MCP 流程已记入 `CHANGELOG.md`（2026-10-08 击杀归属条目）。

## 2026-10-08（第 7 轮：建档）

- [ ] **★击杀归属（Overlay 必做，服务端已待接）**：`character/CPlayerClientLua.lua` 的 `OnDie(Killer, bIsCollide)`
      已带 Killer → 把 Killer 的 objectID 带进上报：
      - 本机死：`@SELFOUT <killerOid>`（无击杀者传 0）；
      - 其他死：`@ENEMYOUT <oid> <killerOid>`。
      服务端据此广播 `#3(victim, killer)`、把击杀分/掉落记到击杀者头上，并支持**铁头（Magic7）**击杀。
      ⚠️ 改完必须回封 `.r` → 塞 APK → 安装（见 README 流程）；**实装 `.r` 才是事实源**，改完全量同步回 overlay
      （第 7 轮教训：overlay 曾丢 `@ENEMYOUT`，见 `c72a1d8`）。
- [ ] **★`.so` 领地钩子：只上报"本机玩家产生"的格**
      现状：队友共用一面队伍旗（manorID 相同）→ **双方客户端都模拟所有人的绘画** → 同一批格**双边各报一遍**
      （服务端已用"同队首次上报者"兜底归属，但流量翻倍、极端竞态仍可能错人）。
      改法方向：在 `CManor::OnAddUnit`/`OnRemoveUnit` 钩子里判断"本格是否由本机 director 产生"
      （需区分调用者；可结合上游调用点如 `CPlayer::OnSetPosition` 的 this 是否是 director 的 player），
      非本机产生 → 不上报。
- [ ] **Magic 9 固化施法者自己不显示**：线索——对方视角固化领地正确且随节奏跳动。方案选型待定：
      服务端把该技能产生的格子用 `#17` 回发施法者，或客户端补丁。
- [x] overlay 漂移修复（补回 `@ENEMYOUT` 分支；以实装 `.r` 为准）— `c72a1d8`。
- [ ] Magic 11 影分身（官方未实装，暂缓）。
