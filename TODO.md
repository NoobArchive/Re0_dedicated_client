# TODO（客户端）

> 维护规则同 `CHANGELOG.md`：**只加不减**；错误/过时的条目**保留并加注记**；完成时标 `[x]` 并补提交哈希。
> 最新条目在最上面。状态记号：`[ ]` 未做 ｜ `[~]` 进行中/部分 ｜ `[x]` 已完成。

---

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
