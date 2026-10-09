# 客户端改动 / 打包流程（Re0_dedicated_client）

> 本仓库保存**我们对客户端的改动**（Lua overlay + `.so` 补丁），**不是**整套 Lua 源码树。
> 约定：最新改动在最上面；改完要**重新打包进 APK 并安装**才生效。

## 为什么要 overlay 而不是整棵树
- 客户端资源在 APK 里是 **`.r` 容器**（`assets/misc/.../xxxx.r`，内容 = `[u32 len][payload]`），
  运行时解压到缓存（`/sdcard/Android/data/com.shandagames.bop/files/cache/`，文件名是 URL 编码的资源 URL）。
- ⚠️ **客户端优先用缓存**：**只要缓存里已有该 `.r`，就不会从 APK 重解压**（我们实测：改包内 `.r` 后，
  缓存里仍是旧文件，补丁不生效）。所以**改包后必须把对应 `.r` 的缓存删掉**（或整个 cache 清掉），
  让它从 APK 重新解压。`.so` 例外：它是从 APK 的 `lib/` 直接加载，改包即生效。
- 因此我们只保留**改动过的 Lua 文件**（`overlay/`），打包时把它们回封成 `.r` 再塞进 APK。

## 打包流程（MT MCP，Home=`/storage/emulated/0/MT2/mcp`）
1. 改 `overlay/` 里的 Lua。
2. 回封 `.r`（`[u32 len][payload]`）：
   对目标 `.r`（如 `assets/misc/ShellClientLua/character/66275db3….r`）解出 payload（Lua 文本），
   用 `overlay` 的对应文件替换/按字节替换，再 `struct.pack('<I', len(payload)) + payload`。
3. 把 `.r` 推到 MT Home（adb push 或 MT）。
4. MT：`mt_apk_open("re0_1.3.3.apk", temporary=false)` → `mt_apk_edit_open` →
   `mt_file_copy_workspace_entry(direction="local_to_edit_session", overwrite=true, locator="zip_entry:<path>", localPath="<Home>/<file>")`
   → `mt_apk_build(sign=true)` → `pm install -r`。
   - ⚠️ **每次 `mt_apk_build` 只包含"这一个 edit session"的改动**。若要同时改多个条目（比如 Lua `.r` + `libShellClient.so`），
     **必须放进同一个 edit session 一起 build**，否则后一次只改 Lua 的构建会把之前的 `.so` 补丁**丢掉**（我们踩过这个坑：
     方案B的 `.so` 曾因此回退成原始版）。
   - 安装后**验证**：`md5sum /data/app/.../lib/arm/libShellClient.so` == `0fd9e6fd9bbcbd5f9d436c8a2f109ea2`。
   - 改过 Lua `.r` 的，**记得删对应缓存**（见上）。

## `.r` ↔ 逻辑路径 对照（本仓库用到的）
| 包内 `.r` | overlay 文件 |
| --- | --- |
| `assets/misc/ShellClientLua/scene/16dd14d9cabad62744c59a38c6f14db4.r` | `overlay/lua/misc/ShellClientLua/scene/CGameSceneClientLua.lua` |
| `assets/misc/ShellClientLua/character/66275db317eee2ef3451f5e885c15703.r` | `overlay/lua/misc/ShellClientLua/character/CPlayerClientLua.lua` |
| `assets/misc/ShellClientLua/gamemain/b94260d63ad6a8ad5d4e2d16368af84a.r` | `overlay/lua/misc/ShellClientLua/gamemain/CGameMainLua.lua`（⚠️ 该 `.r` 是 **6 条**的容器，本文件 = 第 2 条，回封时不能只塞这一条） |
| `lib/armeabi-v7a/libShellClient.so` | 见 CHANGELOG（二进制补丁 2 字节） |
| `assets/misc/ShellClientLua/ui_battleface/223a4a580f956e02c6bba85d07827d95.r` | `overlay/lua/misc/ShellClientLua/ui_battleface/CWndBattleFaceItem.lua`（⚠️ **双记录容器**：本条 + `CWndBuyBattleFace.lua`；用 `build/make_ui_battleface_r.py` 等长回封，见 CHANGELOG 2026-10-09） |
