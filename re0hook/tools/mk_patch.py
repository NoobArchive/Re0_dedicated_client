# -*- coding: utf-8 -*-
"""
mk_patch.py —— 生成 patchedD（= patchedC2 + DT_NEEDED 引 libre0hook.so）+ 守卫 trampoline 字节。

产物:
  V3-1.3.3/native_Gamma/libShellClient.patchedD.so    (父 so；游戏从 files/modules 加载)
  Re0_dedicated_client/re0hook/re0_patch_blobs.h      (trampoline 字节 + 守卫 B.W 字节)

结构（每一条都有 assert）:
  * .dynamic @0x553F90（41 槽声明，实际 [34] 后全是 0）→ 借 [35] 写 DT_NEEDED，后面 0 槽当终止。
  * 名字串 = 绝对路径（无搜索路径问题），写洞穴尾空闲区 0x531410（段 filesz 已 =0x531458）。
  * DT_STRSZ 从 0xEDDB3 放宽覆盖到名字串偏移。
  * 运行时 trampoline 由 C 库写进 0x531110（206B 连续空闲区 0x5310FE..0x5311CC 内）。
  * 命中计数器由 trampoline 写父 so 扩展 bss 空闲段 0x6D7000/0x6D7004（缓冲只用到 0x6D2FD8）。
"""
import os
import struct
import hashlib
import sys


def _find_asm_dir():
    cands = []
    p = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        p = os.path.dirname(p)
        cands.append(os.path.join(p, "tools", "native-binary", "asm"))
    cands += [
        r"D:\粉刷匠大作战\2608新的逆向计划！\tools\native-binary\asm",
        r"C:\Users\Mizukoud\AppData\Local\Temp\opencode\asm",
    ]
    for c in cands:
        if os.path.isdir(os.path.join(c, "keystone")):
            return c
    raise RuntimeError("找不到 keystone 目录（asm/）")


sys.path.insert(0, _find_asm_dir())
from keystone import Ks, KS_ARCH_ARM, KS_MODE_THUMB, KS_MODE_LITTLE_ENDIAN

ROOT = r"D:\粉刷匠大作战\2608新的逆向计划！"
SRC = os.path.join(ROOT, r"V3-1.3.3\native_Gamma\libShellClient.patchedC2.so")
DST = os.path.join(ROOT, r"V3-1.3.3\native_Gamma\libShellClient.patchedD.so")
HDR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "re0_patch_blobs.h")

CAVE_TRAMP = 0x531110
GUARD_OFF = 0x33E55C
CONT_ADDR = 0x33E564
SKIP_ADDR = 0x33E57C
HITS_ADDR = 0x6D7000
SKIPS_ADDR = 0x6D7004

DYN_OFF = 0x553F90
DYN_SLOT = 35
STRTAB = 0x4CC2C
NAME_LOC = 0x531410
NAME = b"libre0hook.so\0"

ks = Ks(KS_ARCH_ARM, KS_MODE_THUMB | KS_MODE_LITTLE_ENDIAN)


def asm1(text, addr):
    enc, cnt = ks.asm(text, addr)
    if enc is None:
        raise RuntimeError("keystone fail @%#x: %s" % (addr, text))
    return bytes(enc)


def _emit_tramp(tgt):
    """按顺序汇编一遍。tgt 给出 {bump,null,L1,L2} 目标地址；返回 (bytes, labels)。
    指令长度与目标地址无关（近跳恒 2B、b.w 恒 4B），故两遍布局一致。"""
    out = bytearray()
    addr = [CAVE_TRAMP]
    labels = {}

    def put(text):
        b = asm1(text, addr[0])
        out.extend(b)
        addr[0] += len(b)

    def beq_n(target):                       # T1 条件跳: [imm8, 0xD0|cond]
        imm8 = (target - (addr[0] + 4)) // 2
        out.extend(bytes([imm8 & 0xFF, 0xD0]))
        addr[0] += 2

    def b_n(target):                         # T1 无条件跳: 11100 imm11（11 位！）
        imm11 = (target - (addr[0] + 4)) // 2
        v = 0xE000 | (imm11 & 0x7FF)
        out.extend(bytes([v & 0xFF, v >> 8]))
        addr[0] += 2

    put("cmp   r1, #0")                      # ★A（2026-10-11）：R1 也可能为 NULL（无主格/清格后）
    beq_n(tgt["null"])                       #   → 先守它，否则 `ldr.w r3,[r1,#0x124]` 照样 fault 0x124
    put("ldr.w r3, [r1, #0x124]")            # 原指令
    put("cmp   r0, #0")
    beq_n(tgt["null"])
    put("ldr.w r2, [r0, #0x124]")            # 原指令
    b_n(tgt["bump"])
    labels["bump"] = addr[0]
    # --- bump_hits: 命中计数 ---
    put("push.w {r3, r12}")
    put("adr   r12, %d" % tgt["L1"])
    labels["L1"] = addr[0]
    d1 = HITS_ADDR - tgt["L1"]
    put("movw  r3, #%d" % (d1 & 0xFFFF))
    put("movt  r3, #%d" % ((d1 >> 16) & 0xFFFF))
    put("add   r12, r12, r3")
    put("ldr   r3, [r12]")
    put("adds  r3, #1")
    put("str   r3, [r12]")
    put("pop.w {r3, r12}")
    put("b.w   %d" % CONT_ADDR)
    labels["null"] = addr[0]
    # --- null_path: 空 owner → 跳过击杀 + 计数 ---
    put("push.w {r3, r12}")
    put("adr   r12, %d" % tgt["L2"])
    labels["L2"] = addr[0]
    d2 = SKIPS_ADDR - tgt["L2"]
    put("movw  r3, #%d" % (d2 & 0xFFFF))
    put("movt  r3, #%d" % ((d2 >> 16) & 0xFFFF))
    put("add   r12, r12, r3")
    put("ldr   r3, [r12]")
    put("adds  r3, #1")
    put("str   r3, [r12]")
    put("pop.w {r3, r12}")
    put("b.w   %d" % SKIP_ADDR)
    return bytes(out), labels


# ============================================================================
# 工厂钩子（2026-10-11）：`CGameSceneClient::CreateManor(id, color)` @ 0x38EBE4
#   它**每次都 new 一个新对象**（IDA 伪码铁证）⇒ `CGameScene::AddManor` 在"id 已存在"时也会把
#   树里的旗指针换成新对象 ⇒ 旧对象失去身份但**仍持有格子** = 幽灵/变色/分裂的总根源。
#   钩住它：id 已存在 ⇒ **复用旧对象**（只改颜色），否则才走原逻辑。
# 机制：运行时由 libre0hook 把 trampoline/桩写进父库洞穴，并把"我的 C 函数地址"写进
#   trampoline 尾部的字面量槽（父库洞穴可写 ✓，避免跨库静态寻址）。
# ============================================================================
CAVE_HOOK = 0x531200          # 钩子 trampoline（须全零）
CAVE_STUB = 0x531280          # "调用原函数"桩（须全零）
FAC_SITE = 0x38EBE4           # CreateManor 入口
FAC_CONT = 0x38EBE8           # 原函数第 2 条指令之后
FAC_ORIG = bytes.fromhex("f8b50746")   # 原前 4 字节 = push.w {r3-r7,lr} ; mov r7,r0（两条 16 位 ✓）
FAC_LIT_OFF = 24              # trampoline 里"我的 C 函数地址"字面量的字节偏移


def build_factory_blobs():
    """生成 (hook_tramp, stub)。hook_tramp 尾部偏移 FAC_LIT_OFF 处是占位字面量（运行时填）。"""
    # --- 钩子 trampoline ---
    hook = bytearray()
    hook += asm1("push.w {r0, r1, r2, r3, lr}", CAVE_HOOK)          # 0
    assert len(hook) == 4, hook.hex()
    # ldr.w r12, [pc, #16] → 读的是 (本指令地址+4)+16 = CAVE_HOOK+8+16 = CAVE_HOOK+24 ✓
    hook += asm1("ldr.w r12, [pc, #16]", CAVE_HOOK + 4)
    assert len(hook) == 8, hook.hex()
    hook += asm1("blx r12", CAVE_HOOK + 8)
    assert len(hook) == 10, hook.hex()
    hook += asm1("pop.w {r0, r1, r2, r3, lr}", CAVE_HOOK + 10)
    assert len(hook) == 14, hook.hex()
    hook += FAC_ORIG                                                # 14..18 原两条指令
    assert len(hook) == 18, hook.hex()
    hook += asm1("b.w %d" % FAC_CONT, CAVE_HOOK + 18)               # 18..22 回原函数
    assert len(hook) == 22, hook.hex()
    hook += b"\x00\x00"                                             # 22..24 对齐填充
    hook += b"\x00\x00\x00\x00"                                     # 24..28 字面量（运行时填 C 函数地址）
    assert len(hook) == 28
    assert hook[FAC_LIT_OFF:] == b"\x00" * 4
    # --- "调用原函数"桩（我的 C 在"确实要新建"时用它）---
    stub = bytearray()
    stub += FAC_ORIG                                                # 0..4
    stub += asm1("b.w %d" % FAC_CONT, CAVE_STUB + 4)                # 4..8
    assert len(stub) == 8, stub.hex()
    return bytes(hook), bytes(stub)


def build_tramp():
    """两遍：pass1 用占位目标定址，pass2 用真值并校验布局不变。"""
    ph = {k: CAVE_TRAMP + 4 for k in ("bump", "null", "L1", "L2")}
    b1, labels = _emit_tramp(ph)
    b2, labels2 = _emit_tramp(labels)
    assert labels2 == labels, (labels, labels2)
    assert len(b2) == len(b1)
    return b2, CAVE_TRAMP + len(b2)


def main():
    d = bytearray(open(SRC, "rb").read())
    md5 = hashlib.md5(d).hexdigest()
    print("src: %s\n  md5=%s size=%#x" % (SRC, md5, len(d)))
    assert md5 == "07cc33c892cfcb06bfa9d84c5608f113", "输入不是线上版 patchedC2"

    blob, end = build_tramp()
    print("trampoline @ %#x..%#x (%d bytes)" % (CAVE_TRAMP, end, len(blob)))
    assert end <= 0x5311CC, "trampoline 越界（撞 hook_tick）"
    assert all(b == 0 for b in d[CAVE_TRAMP:end]), "trampoline 落点非全零"

    br = asm1("b.w %d" % CAVE_TRAMP, GUARD_OFF)
    assert len(br) == 4
    cur = bytes(d[GUARD_OFF:GUARD_OFF + 4])
    assert cur == bytes.fromhex("d1f82431"), "守卫点原指令不符: %s" % cur.hex(" ")
    print("guard B.W @ %#x: %s -> %s (原 %s)" % (GUARD_OFF, cur.hex(" "), br.hex(" "), "d1f82431"))

    slot_off = DYN_OFF + DYN_SLOT * 8
    assert struct.unpack_from("<II", d, slot_off) == (0, 0)
    for i in (DYN_SLOT + 1, DYN_SLOT + 2):
        assert struct.unpack_from("<II", d, DYN_OFF + i * 8) == (0, 0)
    strsz_idx, old_strsz = None, None
    for i in range(41):
        t, v = struct.unpack_from("<II", d, DYN_OFF + i * 8)
        if t == 0x0A:
            strsz_idx, old_strsz = i, v
            break
    assert strsz_idx is not None
    print("DT_STRSZ slot[%d] = %#x" % (strsz_idx, old_strsz))

    name_end = NAME_LOC + len(NAME)
    assert NAME_LOC >= end, "名字串与 trampoline 重叠"
    assert name_end <= 0x531458, "名字串超段 filesz"
    assert all(b == 0 for b in d[NAME_LOC:name_end]), "名字串落点非空"
    d[NAME_LOC:name_end] = NAME
    stroff = NAME_LOC - STRTAB
    new_strsz = stroff + len(NAME) + 0x20
    struct.pack_into("<II", d, slot_off, 1, stroff)
    struct.pack_into("<II", d, DYN_OFF + strsz_idx * 8, 0x0A, new_strsz)
    print("DT_NEEDED slot[%d] -> off=%#x name=%s" % (DYN_SLOT, stroff, NAME[:-1].decode()))
    print("DT_STRSZ %#x -> %#x" % (old_strsz, new_strsz))

    open(DST, "wb").write(d)
    print("written: %s\n  md5=%s" % (DST, hashlib.md5(d).hexdigest()))

    # ---- 工厂钩子（2026-10-11）----
    fac_hook, fac_stub = build_factory_blobs()
    assert len(fac_hook) == 28 and len(fac_stub) == 8
    assert all(b == 0 for b in d[CAVE_HOOK:CAVE_HOOK + len(fac_hook)]), "工厂钩子洞穴非全零"
    assert all(b == 0 for b in d[CAVE_STUB:CAVE_STUB + len(fac_stub)]), "工厂桩洞穴非全零"
    assert d[CAVE_STUB + len(fac_stub):CAVE_STUB + len(fac_stub) + len(fac_hook)] is not None
    cur = bytes(d[FAC_SITE:FAC_SITE + 4])
    assert cur == FAC_ORIG, "工厂入口原字节不符: %s" % cur.hex(" ")
    fac_br = asm1("b.w %d" % CAVE_HOOK, FAC_SITE)
    assert len(fac_br) == 4
    print("factory hook @ %#x: %s -> %s (原 %s)" % (FAC_SITE, cur.hex(" "), fac_br.hex(" "), FAC_ORIG.hex(" ")))

    with open(HDR, "w", encoding="utf-8") as f:
        f.write("// 由 tools/mk_patch.py 生成 —— 勿手改（改参数请改脚本重跑）。\n")
        f.write("#pragma once\n#include <stdint.h>\n\n")
        f.write("#define RE0_GUARD_OFF    0x%08XUL\n" % GUARD_OFF)
        f.write("#define RE0_TRAMP_OFF    0x%08XUL\n" % CAVE_TRAMP)
        f.write("#define RE0_TRAMP_LEN    %d\n" % len(blob))
        f.write("#define RE0_HITS_OFF     0x%08XUL\n" % HITS_ADDR)
        f.write("#define RE0_SKIPS_OFF    0x%08XUL\n" % SKIPS_ADDR)
        f.write("#define RE0_EXPECT0      0xD1\n#define RE0_EXPECT1 0xF8\n")
        f.write("#define RE0_EXPECT2      0x24\n#define RE0_EXPECT3 0x31\n\n")
        f.write("static const uint8_t re0_tramp[RE0_TRAMP_LEN] = {\n    ")
        for i, b in enumerate(blob):
            f.write("0x%02x," % b)
            if (i + 1) % 8 == 0:
                f.write("\n    ")
        f.write("\n};\n\n")
        # ---- 工厂钩子（2026-10-11）----
        f.write("#define RE0_FAC_SITE     0x%08XUL\n" % FAC_SITE)
        f.write("#define RE0_FAC_HOOK_OFF 0x%08XUL\n" % CAVE_HOOK)
        f.write("#define RE0_FAC_STUB_OFF 0x%08XUL\n" % CAVE_STUB)
        f.write("#define RE0_FAC_LIT_OFF  %d\n" % FAC_LIT_OFF)
        f.write("#define RE0_FAC_HOOK_LEN %d\n#define RE0_FAC_STUB_LEN %d\n" % (len(fac_hook), len(fac_stub)))
        f.write("#define RE0_FAC_EXPECT0 %d\n#define RE0_FAC_EXPECT1 %d\n#define RE0_FAC_EXPECT2 %d\n#define RE0_FAC_EXPECT3 %d\n"
                % (FAC_ORIG[0], FAC_ORIG[1], FAC_ORIG[2], FAC_ORIG[3]))
        f.write("static const uint8_t re0_fac_hook[RE0_FAC_HOOK_LEN] = {\n    ")
        for i, b in enumerate(fac_hook):
            f.write("0x%02x," % b)
            if (i + 1) % 8 == 0:
                f.write("\n    ")
        f.write("\n};\n\n")
        f.write("static const uint8_t re0_fac_stub[RE0_FAC_STUB_LEN] = {\n    ")
        for i, b in enumerate(fac_stub):
            f.write("0x%02x," % b)
            if (i + 1) % 8 == 0:
                f.write("\n    ")
        f.write("\n};\n\n")
        f.write("static const uint8_t re0_fac_branch[4] = {0x%02x,0x%02x,0x%02x,0x%02x};\n"
                % (fac_br[0], fac_br[1], fac_br[2], fac_br[3]))
        f.write("static const uint8_t re0_branch[4] = {0x%02x,0x%02x,0x%02x,0x%02x};\n"
                % (br[0], br[1], br[2], br[3]))
    print("written: %s" % os.path.abspath(HDR))


if __name__ == "__main__":
    main()
