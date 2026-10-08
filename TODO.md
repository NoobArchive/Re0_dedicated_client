# TODO（客户端）

> 维护规则同 `CHANGELOG.md`：**只加不减**；错误/过时的条目**保留并加注记**；完成时标 `[x]` 并补提交哈希。
> 最新条目在最上面。状态记号：`[ ]` 未做 ｜ `[~]` 进行中/部分 ｜ `[x]` 已完成。

---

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
