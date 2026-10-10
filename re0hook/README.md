# re0hook —— 运行时补丁注入库（armeabi-v7a / Android bionic）

给《粉刷匠大作战》客户端用的**注入库**。`libShellClient.so` 里**没有可执行 code cave**（`.text` 唯一 15B 零区是
字面池）→ 无法直接 `B.W <cave>` 打守卫/挂钩子。本库经 `libShellClient.so` 的 **`DT_NEEDED` 被动加载**，
其**构造函数先跑**，于是可在**运行时**：

1. 定位 `libShellClient.so` 的加载基址（`dl_iterate_phdr`；本 .so 的 `vaddr == file offset`）；
2. 在**它附近** `mmap` 一段 **RWX**（`B.W` 只有 ±16MB，就近放保证够得着）；
3. 在 RWX 里写 **trampoline**（重做被替换的原指令 + 我们的新逻辑）；
4. `mprotect` 目标页 → 把原指令改成 `B.W <trampoline>`。

## 构建（Windows，NDK r30）
```bat
build.bat
```
（等价命令，见 `docs/native-toolchain.md` §2-B）
```bat
set NDK=D:\Android\Sdk\ndk\30.0.16248370
"%NDK%\toolchains\llvm\prebuilt\windows-x86_64\bin\armv7a-linux-androideabi21-clang.cmd" ^
    -shared -fPIC -O2 -o libre0hook.so re0hook.c
```
校验：`llvm-readelf -h libre0hook.so` → **Class=ELF32 / Machine=ARM / Type=DYN**；`-d` 应含 `DT_NEEDED libc.so`、
`DT_INIT_ARRAY`。

## 注入（把库里塞进游戏）
1. 把 `libre0hook.so` 放进 **APK** 的 `lib/armeabi-v7a/libre0hook.so`（装机后落到 app native 库目录，
   bionic 对裸名 `DT_NEEDED` 可搜到）。
2. 给 `libShellClient.so`（`lib/armeabi-v7a/` 那份，= `native_Gamma/libShellClient.so`）的 `.dynamic`
   追加一条 **`DT_NEEDED libre0hook.so`**（名字写进 `.dynstr` 尾部 padding）。
   - **必须保留 `DT_NULL` 终止**、条目数够，否则**加载器直接拒载**（游戏起不来）。
   - 可用 MT MCP（`mt_apk_*`）改 APK；或本地改 .so 后回封。
3. 装 APK（`adb shell pm install -r <设备路径>` + **清缓存**：见 `CONTRIBUTING.md`）。

## 验证
- 加载即写 `/data/local/tmp/re0hook.log`：
  ```
  re0hook: libShellClient base=0x.....
  re0hook: base=0x..... tramp=0x..... OK
  ```
  （见 `adb shell cat /data/local/tmp/re0hook.log`。）构造函数先于被依赖库自身初始化执行——所以这行**出现在游戏初始化前**。
- 之后 `0x33E55C` 处已变成 `B.W tramp`，`CManor::AddManorUnit` 的 peer-kill 分支在 **owner==NULL 时跳过击杀**
  （治 `fault 0x124`：t23/t25/t28/t30）。

## 首个补丁：`CManor::AddManorUnit` peer-kill 空 owner 守卫
```
0x33E55C  LDR.W R3,[R1,#0x124]     →  B.W <tramp>
tramp:  ldr.w r3,[r1,#0x124]   ; 原指令
        cmp   r0,#0
        beq   skip             ; R0(owner)==0 → 跳过击杀
        ldr.w r2,[r0,#0x124]   ; 原指令
        → 0x33E564（继续正常路径）
skip:   → 0x33E57C（跳过击杀）
```
（trampoline 用 `ldr pc,[pc,#..]` 从**同页字面量**取绝对目标，避免手编 `B.W` 的远跳；`CONT/SKIP` 在运行时按 base 填。）

## 后续可加的补丁（同一框架）
- **轨迹线同步 / 归属**（需给 `CGameConnToField` 注入新消息 handler：hook `RegisterMsgCmd@0x389844` 追加表项，
  handler 按 `objectID` → `manor->CreateManorLine`（`CManorClient::CreateManorLine@0x392B04`）→ 逐格 `AddUnit`）；
- `CManor::RemovePlayer` 空旗删除守卫（备选 B：`0x33E9B4` `2b b9`→`05 e0`，**2 字节、位置无关**，最简单，先小试可用它验证注入链路）。

## 注意
- `re0hook.c` 里**只做运行时补丁**；补丁目标/branch 目标等都**按 base 动态算**，不用绝对硬编码。
- 若 `mmap` 拿不到 ±16MB 的近地址，`B.W` 不够远 → 需改用"两跳 veneer"或 `ldr pc,[pc,#..]`+字面量方案。
- ⚠️ 改 `.dynamic` 有**拒载**风险；每次改完先确认游戏能起、`re0hook.log` 有输出。
