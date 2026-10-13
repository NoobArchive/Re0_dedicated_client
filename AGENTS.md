# Agent Instructions for Re0_dedicated_client

This file provides context for AI coding agents (GitHub Copilot, Claude, etc.) working in this repository.

途中决定采用客户端方案增强同步，需要修改 Lua 代码和对 Native 代码进行补丁，便有了该仓库

不再完全是 stub，但仍然在继续编辑中

## Project Overview

逆向已停运手游《粉刷匠大作战》v1.3.3 网络协议，重实现服务端（World/版本服/Field）

当前仓库 AI slop 含量爆棚，如果您认为某一模块写的很烂或很乱，不是你的问题，是多轮开发未重构导致的。

## Key Conventions

阅读完本文档后请详细阅读 CONTRIBUTING.md。

### Git

Agent Git 提交身份: re0-dev <me@mizukoud.icu>

请不要直接在相应仓库 Git 配置文件中写死提交身份，会导致同环境人类开发者自行提交的提交身份被篡改。

代码提交和文档提交分开，我过去的疏忽导致错误地让 Agent 合并提交了（文档此时不可能记录提交哈希）

### Test before run

在进行代码更改后实际将新二进制文件封包前，请完成本地测试，避免非法指令等低级错误。相关测试代码请您自己编写

## MCPs

当前有以下 MCP 可用，如果某个 MCP 坏掉了请提醒用户

如果你找不到用户指定的相关文件，请重读 CONTRIBUTING.md，不要手动去尝试研究解包流程。

- Everything search - OpenCode 全局
- MT 管理器 MCP (需 ADB 转发，可能偶尔 OpenCode 无法连接，此时使用 JSON-RPC)
- IDA MCP (设备带有 HCLI 和 IDA Pro)

## Useful files

CONTRIBUTING.md 中有提及，深入到各模块的有用文件请见相应文档

### `"D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\ResDump"` - 游戏资源解包，包含配置文件和 Lua 代码

> 曾经使用 `\_agent-sandbox\gx_dump`，新文件夹由原路径复制得来

原版游戏资源文件有用文件登记见该目录 readme.md

## Research docs

现追增专题目录，部分比较难啃的难关与坑点可以在这里呈现

Re0_dedicated\docs\additional-research