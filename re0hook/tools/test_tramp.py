# -*- coding: utf-8 -*-
"""
test_tramp.py —— 用 Unicorn 仿真验证「peer-kill 空 owner 守卫」trampoline 的逻辑与计数器。

用法: python test_tramp.py
覆盖:
  1) r0 == 0（空 owner）→ 跳 SKIP(0x33E57C)、skips+1、hits 不变；
  2) r0 != 0 → 跳 CONT(0x33E564)、hits+1，且 r2/r3 被正确装载（原语义）；
  3) 连续命中计数递增。
"""
import os
import sys
import struct


def _find_asm_dir():
    p = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        p = os.path.dirname(p)
        c = os.path.join(p, "tools", "native-binary", "asm")
        if os.path.isdir(os.path.join(c, "unicorn")):
            return c
    for c in (r"D:\粉刷匠大作战\2608新的逆向计划！\tools\native-binary\asm",
              r"C:\Users\Mizukoud\AppData\Local\Temp\opencode\asm"):
        if os.path.isdir(os.path.join(c, "unicorn")):
            return c
    raise RuntimeError("找不到 unicorn 目录")


sys.path.insert(0, _find_asm_dir())
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_LITTLE_ENDIAN, UcError, UC_HOOK_CODE
from unicorn.arm_const import *
import mk_patch

BASE = 0x10000000
TRAMP = BASE + mk_patch.CAVE_TRAMP
CONT = BASE + mk_patch.CONT_ADDR
SKIP = BASE + mk_patch.SKIP_ADDR
HITS = BASE + mk_patch.HITS_ADDR
SKIPS = BASE + mk_patch.SKIPS_ADDR

uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_LITTLE_ENDIAN)
uc.mem_map(BASE, 0x800000)

blob, _ = mk_patch.build_tramp()
uc.mem_write(TRAMP, blob)
# 出口哨兵（CONT/SKIP 处放 udf，配合 hook 停下）
uc.mem_write(CONT, b"\x00\xde\x00\xde")
uc.mem_write(SKIP, b"\x00\xde\x00\xde")
# r1 指向的结构： [r1+0x124] = 0x1111
R1 = BASE + 0x400000
uc.mem_write(R1 + 0x124, struct.pack("<I", 0x1111))
R0 = BASE + 0x400100
uc.mem_write(R0 + 0x124, struct.pack("<I", 0x2222))

reached = []
def on_code(uc_, address, size, user_data):
    if address in (CONT, SKIP):
        reached.append(address)
        uc_.emu_stop()
uc.hook_add(UC_HOOK_CODE, on_code)


def r32(addr):
    return struct.unpack("<I", bytes(uc.mem_read(addr, 4)))[0]


def run(r0, r1):
    reached.clear()
    uc.reg_write(UC_ARM_REG_R0, r0)
    uc.reg_write(UC_ARM_REG_R1, r1)
    uc.reg_write(UC_ARM_REG_SP, BASE + 0x500000)
    uc.reg_write(UC_ARM_REG_LR, 0)
    try:
        uc.emu_start(TRAMP | 1, 0, count=2000)
        err = None
    except UcError as e:
        err = "%s pc=%#x" % (e, uc.reg_read(UC_ARM_REG_PC))
    return err


ok = True

# 1) 空 owner
err = run(0, R1)
print("1) r0=0      -> reached=%s hits=%d skips=%d err=%s" %
      (["CONT" if a == CONT else "SKIP" for a in reached], r32(HITS), r32(SKIPS), err))
ok &= (err is None and reached == [SKIP] and r32(SKIPS) == 1 and r32(HITS) == 0)

# 2) 非空 owner
err = run(R0, R1)
print("2) r0!=0     -> reached=%s hits=%d skips=%d r2=%#x r3=%#x err=%s" %
      (["CONT" if a == CONT else "SKIP" for a in reached], r32(HITS), r32(SKIPS),
       uc.reg_read(UC_ARM_REG_R2), uc.reg_read(UC_ARM_REG_R3), err))
ok &= (err is None and reached == [CONT] and r32(HITS) == 1 and r32(SKIPS) == 1
       and uc.reg_read(UC_ARM_REG_R2) == 0x2222 and uc.reg_read(UC_ARM_REG_R3) == 0x1111)

# 3) 再来两次（计数递增）
run(0, R1)
err = run(R0, R1)
print("3) 两轮后    -> hits=%d skips=%d (期望 2/2) err=%s" % (r32(HITS), r32(SKIPS), err))
ok &= (r32(HITS) == 2 and r32(SKIPS) == 2)

# 4) SP 平衡
sp0 = BASE + 0x500000
run(R0, R1)
sp1 = uc.reg_read(UC_ARM_REG_SP)
print("4) SP 平衡   -> %#x vs %#x" % (sp0, sp1))
ok &= (sp0 == sp1)

print("RESULT:", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
