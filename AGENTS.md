# Agent Instructions for Re0_dedicated_client

This file provides context for AI coding agents (GitHub Copilot, Claude, etc.) working in this repository.

## Project Overview

zhuWin/Re0_dedicated_server 正在进行：逆向已停运手游《粉刷匠大作战》v1.3.3.4.7 网络协议，重实现服务端（World/版本服/Field）

途中决定采用客户端方案增强同步，需要修改 Lua 代码和对 Native 代码进行补丁，便有了该仓库

当前仓库 AI slop 含量爆棚，如果您认为某一模块写的很烂或很乱，不是你的问题，是多轮开发未重构导致的。

## Key Conventions

阅读完本文档后请详细阅读 CONTRIBUTING.md。很抱歉 AGENTS.md 暂时是 stub，稍后处理。

### Test before run

在进行代码更改后运行新更改前，请完成冒烟测试(/server/selftest )，相关测试代码请您自己编写

## Useful files

### `"D:\粉刷匠大作战\2608新的逆向计划！\V3-1.3.3\ResDump"` - 游戏资源解包，包含配置文件和 Lua 代码

> 曾经使用 `\_agent-sandbox\gx_dump`，新文件夹由原路径复制得来

待补充，过去没有完整记录，很抱歉。

ResDump 下 有新的 readme.md 用来记录已用到的文件

## Research docs

现追增专题目录，部分比较难啃的难关与坑点可以在这里呈现

Re0_dedicated\docs\additional-research