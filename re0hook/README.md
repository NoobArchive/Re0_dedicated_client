# re0hook —— 注入库（DT_NEEDED 被动加载 + 运行时打补丁）

> 2026-10-10 晚：**DT_NEEDED 注入链路已打通**（bop/bili 双包实测；见 `docs/__next-session/NEXT-SESSION-12.md`）。
> 本目录 = 注入库源码 + 生成脚本 + 产物说明。父库改动在本目录的 `tools/mk_patch.py` 里（打在
> `native_Gamma/libShellClient.patchedC2.so` 上，产出 `libShellClient.patchedD.so`）。

## 1. 为什么是这条路（背景）
- `libShellClient.so` **没有可执行 code cave** 的旧结论只对 `.text` 成立；实际上 **两个 LOAD 之间有
  0x48C 零填充**（`0x530FCC..0x531458`），扩段 filesz 后就是可执行洞穴 —— `tools/native-binary/build_c2.py`
  早就用它放了领地钩子（现役 `patchedC2`，md5 `07cc33…`）。
- 但要写"复杂逻辑 handler"用 C 更可控 → 让父库**多一条 `DT_NEEDED` 指向我们自己的库**，库的构造函数在
  父库任何用户代码之前运行，做**运行时打补丁**。
- ⚠️ **游戏每次启动都会用 APK 里的 `.so` 覆盖 `files/modules/libShellClient.so`**（"模块缓存"）→
  **改 `.so` 必须真正打进 APK**（`CONTRIBUTING.md`：请直接完整修改 APK 包体）。只改 `files/modules/` 无效。

## 2. 三个文件的关系
```
libShellClient.patchedC2.so   （线上版：方案B+拾取+方案C 领地钩子+阈值，md5 07cc33c892cfcb06bfa9d84c5608f113）
        │  tools/mk_patch.py   （keystone 汇编守卫 trampoline + 改 .dynamic 加 DT_NEEDED + 放宽 DT_STRSZ）
        ▼
libShellClient.patchedD.so    （= C2 + DT_NEEDED "libre0hook.so"；md5 a8757330ea9517d6f04717a32ea497c4）
        +  libre0hook.so      （本目录 build.bat 用 NDK r30 编出；ELF32/ARM/ET_DYN）
        │  MT MCP：mt_apk_workspace_open → session_create → copy_entry(local_to_edit_session) ×2
        │          → session_check → build(sign)
        ▼
re0_1.3.3_hook.apk / re0_1.3.3_hook_bili.apk   （lib/armeabi-v7a/ 下两个 .so；V1/V2/V3 同签名 a40da80a…）
```

## 3. ELF 改写怎么做（都在 `tools/mk_patch.py` 里有 assert 守卫）
| 项 | 值 |
|---|---|
| `.dynamic` 表 | 文件偏移 `0x553F90`，声明 41 槽；实际 [34] 之后全 0 → **借空槽 [35] 写 `DT_NEEDED`**，后面的 0 槽天然充当终止 `DT_NULL`（**不碰 `.got`**） |
| 名字串 | `libre0hook.so`（**相对名**，双包通用）写进洞穴尾空闲区 `0x531410` |
| `DT_STRSZ` | `0xEDDB3` → `0x4E4812`（放宽覆盖名字串；bionic 按 dynamic 表解析，不按节） |
| 运行时 trampoline | 父库洞穴空闲区 `0x531110..0x531166`（86B，由 C 库运行时写入） |
| 计数器 | 父库扩展 bss 空闲段 `0x6D7000`(hits)/`0x6D7004`(null-skips)（领地缓冲只用到 `0x6D2FD8`） |

## 4. 首个负载：`CManor::AddManorUnit` peer-kill **空 owner 守卫**（治 `fault 0x124`）
```
0x33E55C  ldr.w r3,[r1,#0x124]      ← 原指令，被改成 B.W 0x531110
0x33E560  ldr.w r2,[r0,#0x124]      ← R0 = 上一次虚调用返回的 owner，可为 NULL → fault addr 0x124
```
trampoline（keystone 汇编，`tools/mk_patch.py`；Unicorn 已验证 SKIP/CONT/计数/SP 平衡）：
```
ldr.w r3,[r1,#0x124]        ; 原指令
cmp   r0,#0
beq   null_path
ldr.w r2,[r0,#0x124]        ; 原指令
b     bump_hits             ; hits++ → b.w 0x33E564（原路径）
null_path:                  ; skips++ → b.w 0x33E57C（跳过击杀）
```
构造器另起线程每 3 秒**检查一次**，只在**计数变化/补丁状态变化**时输出到 logcat（`adb logcat -s re0hook`，默认静默不刷屏）：
`hits=N null-skips=M guard=ok|REVERTED!` —— `guard=ok`=补丁仍在该地址（被还原会报 `REVERTED!`）；
**`hits` 变化 = 运行时补丁真的被执行**（Houdini 执行运行时写入的 trampoline —— 2026-10-10 实测命中 `hits=1` ✓）。
线程名 `re0hook-hb`。（如需"活着"证明：临时版本曾用每 3s 无条件心跳 `hb #n ...`，已按用户要求改回只在变化时输出。）

## 5. 构建 / 部署 / 验证
```bat
:: 1) 生成父库 DT_NEEDED 版 + blob 头（需要 tools/native-binary/asm 下的 keystone）
python tools\mk_patch.py
:: 2) 编注入库（NDK r30）
build.bat
:: 3) 离线验证 trampoline 逻辑（Unicorn）
python tools\test_tramp.py        :: 期望 RESULT: PASS
```
部署（实测流程，Windows 侧 adb + MT MCP 8787）：
1. `adb push` 两个产物到 `/storage/emulated/0/MT2/mcp/re0_apks/`；
2. MT MCP：`mt_apk_workspace_open`(最新源 APK) → `mt_apk_session_create` → `mt_apk_copy_entry`
   (`direction=local_to_edit_session`) 替换 `lib/armeabi-v7a/libShellClient.so`、新增 `lib/armeabi-v7a/libre0hook.so`
   → `mt_apk_session_check` → `mt_apk_build`(sign=true)；
3. `pm install -r` 新 APK；**删** `files/modules/libShellClient.so` 强制刷新；
4. 起游戏 → `adb logcat -s re0hook` 应见 `loaded` / `guard installed`；`/proc/<pid>/maps` 应见 `libre0hook.so`（在 `/data/app/.../lib/arm/`）。

## 6. 已踩的坑（供复用）
- `.bat` 必须**纯 ASCII**（中文注释会被 cmd 按 GBK 解析炸掉）。
- 手编 Thumb 近跳：**无条件 `b` 是 11 位立即数**（`11100 imm11`）、条件跳才是 8 位；编错会偏移 512 字节。
- `ldr/str r3,[r12]` 因基址是 r12 → 必须 32 位编码（4B），布局要用"两遍汇编"定址，别硬编码偏移。
- **`files/modules/` 只是缓存**：游戏启动时从 APK 复制覆盖（即使用 root 把目录设只读也会被覆盖）→ 必须封包。
- MT MCP 的 `mt_apk_copy_entry` 合法 `direction` 只有 `workspace_to_local` / `local_to_edit_session`。

## 7. 下一步（见 NEXT-SESSION-12.md）
- 用本库写**线同步 handler**（C 版：hook `RegisterMsgCmd` 追加 `#0x40 LineSync` → `CreateManorLine`/`AddUnit`/`SetCurLine`）
  或继续洞穴 asm；以及"击杀归属"等。
- 本库路径/标记按包名硬编码了 bop（`MARKER_PATH`），做 bili 专用逻辑时注意（当前 logcat 均可用）。
