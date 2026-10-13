# Contributing - 贡献指南

贡献时请一定阅读该文档，如果您使用 Agent 辅助，请让你的 Agent 读清所有项目，谢谢。

## 如果你正好是 Agent

Agent Git 提交身份: re0-dev <me@mizukoud.icu>

代码提交和文档提交分开，我过去的疏忽导致错误地让 Agent 合并提交了（文档此时不可能记录提交哈希）

暂时没写 agents.md，当前有以下 MCP 可用，如果某个 MCP 坏掉了请提醒用户

如果你找不到用户指定的相关文件，请重读该文档，不要手动去尝试研究解包流程

- Everything search
- MT 管理器 MCP (需 ADB 转发，可能偶尔 OpenCode 无法连接，此时使用 JSON-RPC)
- IDA MCP (设备带有 HCLI 和 IDA Pro)

本地开发目录：

- `D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\Re0_dedicated\Re0_dedicated_server` - 轰轰烈烈的 Re0 服务端
- `D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\Re0_dedicated\Re0_dedicated_client` - （当前目录）客户端: re0hook Hook 和 Lua 更改
- `Re0_dedicated_client/overlay/native_gamma/` - 已修补 libShellClient.so，配合 libre0hook.so，使用时取最新 mtime
- `"D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\Re0_dedicated\_agent-sandbox-re0-261011"` - 沙盒/临时目录


## 代码指南

 - HACK 代码：实现不完全正确但当前开发测试阶段中必须使用的妥协代码应明确注释标注 HACKHACK yyMMddHHmm <提交者名称> hack原因，最佳实现方式
 - changelog：changelog/todo 和 代码更改分开提交，我突然意识到“我不可能预知提交哈希”

## 有用的资源

游戏资产文件

- `"D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\ResDump"` - 游戏解包资源，包括 Lua 侧代码和配置文件
- `"D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\native_Gamma\libShellClient.so.i64"` - libShellClient.so 原始版本游戏引擎 Native (C++) 侧代码 的 IDB

打包

- `"D:\粉刷匠大作战\2608新的逆向计划！\Gamma引擎相关\FORMAT-NOTES.md"` - Gamma 引擎打包格式解析
- `"D:\粉刷匠大作战\2608新的逆向计划！\Gamma引擎相关\gamma_formats.py"` - 相关实用工具脚本，可用于打包文件
- `/storage/emulated/0/MT2/mcp/re0_apks/` - 客户端 APK 包体存放位置，请始终使用最新包体（最后mtime）
- 

> 很显然，MT MCP 默认使用 /storage/emulated/0/MT2/mcp/ 作为 home，有的 Agent 配置好 MT MCP 便直接在 home 里放安装包，把上面的明确位置忘掉了

## 模拟器环境

```
> adb devices
List of devices attached
emulator-5558   device
```

MuMu 模拟器，允许使用 Root 权限

MT MCP 需 adb forward 8787 端口，http://127.0.0.1:8787/mcp

> 有一次 Agent 没有读该文档，便开始想要不要用 AVD，于是发现用户费心布置的开发环境屁用没有。
> 我知道更优雅的方式是通过 Android SDK 打包 APK ，但我们正好也有很直接的工具了

### 客户端日志

 `/storage/emulated/0/Android/data/com.shandagames.bop(.bilibili)/files/log/202610/` - 最后修改时间
 `/data/tombstones/` - Native 崩溃，最后修改时间

## 客户端打包须知

请直接完整修改 APK 包体。

需要修改客户端时，请确认使用的基础 APK 包体是否为最新包体，避免回归。

MT MCP 工作区可靠性未知，请确认

虽然文件名上带有哈希，粉刷匠没有实际使用哈希校验，但请确保打包后的 .r 格式正确

根据情况，请检查 filelist 是否需要修改

- 截至目前，我们的 version 服尚未实现热更新资源下发
- 直接使用 /storage/emulated/0/Android/data/com.shandagames.bop/files/cache/ 和 /storage/emulated/0/Android/data/com.shandagames.bop.bilibili/files/cache/ 存放最新资源 patch 当前并不可取
- 使用 /storage/emulated/0/Android/data/com.shandagames.bop/files/bin/ 存放最新的 libShellClient.so 可行，但不建议，尽量封包
- **不要使用 `/data/user/0/<包名>/files/modules/`** - 很多 Agent 会在这上面耍小聪明，到最后发现只会浪费 token 和上下文。