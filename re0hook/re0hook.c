// re0hook —— 注入到《粉刷匠大作战》进程的"运行时补丁"库（armeabi-v7a / bionic）。
//
// 用途：`libShellClient.so` 里**没有可执行 code cave**（.text 唯一 15B 零区是字面池）→ 无法直接 `B.W <cave>`。
// 本库由 `libShellClient.so` 的 `DT_NEEDED` 被动加载，其**构造函数**先跑，于是我们可以在**运行时**：
//   ① 找到 libShellClient 的加载基址；
//   ② 在它附近 mmap 一段 **RWX** 内存（保证 B.W 的 ±16MB 范围够用），在里面写 trampoline；
//   ③ mprotect 目标页 → 把原指令改成 `B.W <trampoline>`。
//
// 首个补丁：`CManor::AddManorUnit` 的 **peer-kill 空 owner 守卫**（治 `fault 0x124`，见 r0_install_* ）。
// 原逻辑（文件偏移，vaddr==file offset）：
//   0x33E554  LDR  R3,[R0] ; LDR R3,[R3,#8] ; BLX R3   ; R0 = peer 旗的 owner 玩家（可 NULL）
//   0x33E55A  LDR  R1,[R5,#0x50]
//   0x33E55C  LDR.W R3,[R1,#0x124]
//   0x33E560  LDR.W R2,[R0,#0x124]   ; ← R0==0 → fault 0x124
//   0x33E564  MOV  R8,R0 ; CMP R2,R3 ; BEQ loc_33E57C ; ... ; loc_33E57C: ADDS R7,#1
// 我们只替换 **0x33E55C 这一条(4B)** 为 `B.W <tramp>`；tramp 里重做原指令，并在 R0==0 时跳到 0x33E57C（跳过击杀）。
//
// 构建见同目录 build.bat / README.md。

#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/mman.h>
#include <link.h>
#include <pthread.h>

// 目标 .so 的文件名（bionic 里 dlpi_name 是完整路径）
#define TARGET_SO "libShellClient.so"

// ---- 运行时补丁原语 --------------------------------------------------------
static uintptr_t g_base = 0;     // libShellClient 的加载基址（vaddr==file_offset）
static uintptr_t g_tramp = 0;    // 我们 mmap 的 RWX trampoline 区

static size_t g_page = 0;

static void r0_log(const char *s) {
    // 写 /data/local/tmp/re0hook.log（app 通常有权限；失败则静默）
    int fd = open("/data/local/tmp/re0hook.log", O_WRONLY | O_CREAT | O_APPEND, 0666);
    if (fd >= 0) { write(fd, s, strlen(s)); write(fd, "\n", 1); close(fd); }
}

// 把 [addr, addr+len) 所在页改成 RWX，写 bytes，再尝试恢复
static int r0_patch(uintptr_t addr, const void *bytes, size_t len) {
    if (!g_page) g_page = (size_t)sysconf(_SC_PAGESIZE);
    uintptr_t s = addr & ~(g_page - 1);
    uintptr_t e = (addr + len + g_page - 1) & ~(g_page - 1);
    if (mprotect((void *)s, e - s, PROT_READ | PROT_WRITE | PROT_EXEC) != 0) return -1;
    memcpy((void *)addr, bytes, len);
    __builtin___clear_cache((char *)addr, (char *)(addr + len));
    mprotect((void *)s, e - s, PROT_READ | PROT_EXEC);
    return 0;
}

// 在 base 附近 mmap 一段 RWX（B.W 只有 ±16MB；就近放保证够得着）
static uintptr_t r0_alloc_exec_near(uintptr_t base, size_t len) {
    if (!g_page) g_page = (size_t)sysconf(_SC_PAGESIZE);
    len = (len + g_page - 1) & ~(g_page - 1);
    for (int i = 1; i <= 64; i++) {                 // 从 base+16MB 起，逐 16MB 试
        uintptr_t hint = base + (uintptr_t)i * (16u << 20);
        void *p = mmap((void *)hint, len, PROT_READ | PROT_WRITE | PROT_EXEC,
                       MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (p == MAP_FAILED) continue;
        // 确保与原址距离 < 16MB（给随后打补丁的地点）
        return (uintptr_t)p;
    }
    return 0;
}

// Thumb-2 `B.W` (T4) 编码：从 pc(指令地址) 跳到 target(偶数地址)
static uint32_t r0_enc_bw(uint32_t pc, uint32_t target) {
    int32_t off = (int32_t)(target & ~1u) - (int32_t)(pc + 4);
    uint32_t S = (off >> 24) & 1, I1 = (off >> 23) & 1, I2 = (off >> 22) & 1;
    uint32_t imm10 = (off >> 12) & 0x3FF, imm11 = (off >> 1) & 0x7FF;
    uint32_t J1 = (~(I1 ^ S)) & 1, J2 = (~(I2 ^ S)) & 1;
    uint32_t hw1 = 0xF000u | (S << 10) | imm10;
    uint32_t hw2 = 0x9000u | (J1 << 13) | (J2 << 11) | imm11;
    return hw1 | (hw2 << 16);
}

// ---- 定位 libShellClient ---------------------------------------------------
struct find_ctx { uintptr_t base; };
static int r0_phdr_cb(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size;
    struct find_ctx *c = (struct find_ctx *)data;
    const char *n = info->dlpi_name ? info->dlpi_name : "";
    if (strstr(n, TARGET_SO) != NULL) { c->base = (uintptr_t)info->dlpi_addr; return 1; }
    return 0;
}
static uintptr_t r0_find_base(void) {
    struct find_ctx c = {0};
    dl_iterate_phdr(r0_phdr_cb, &c);
    return c.base;
}

// ---- 补丁 1：CManor::AddManorUnit peer-kill 空 owner 守卫 -------------------
// trampoline（24B，16 对齐）：
//   T+0  ldr.w r3,[r1,#0x124]     ; 原 0x33E55C
//   T+4  cmp   r0,#0
//   T+6  beq   1f                  ; R0==0 → skip
//   T+8  ldr.w r2,[r0,#0x124]     ; 原 0x33E560
//   T+12 ldr   pc,[pc,#0]         ; → 字面量 @T+16 = CONT
//   T+14 ldr   pc,[pc,#4]         ; → 字面量 @T+20 = SKIP
//   T+16 <CONT>  = base+0x33E564|1
//   T+20 <SKIP>  = base+0x33E57C|1
static int r0_install_addmanor_guard(uintptr_t base) {
    uintptr_t T = r0_alloc_exec_near(base, 64);
    if (!T) { r0_log("re0hook: mmap exec failed"); return -1; }
    T = (T + 15) & ~(uintptr_t)15;               // 16 对齐（ldr pc 字面量对齐依赖）
    g_tramp = T;
    if (T - base > (15u << 20)) {                // B.W 范围兜底
        r0_log("re0hook: tramp too far"); return -1;
    }
    uint8_t *t = (uint8_t *)T;
    // ldr.w r3,[r1,#0x124]
    t[0]=0x31; t[1]=0x24; t[2]=0xF8; t[3]=0xD1;
    // cmp r0,#0
    t[4]=0x00; t[5]=0x28;
    // beq T+14  (cond B T1: target = (addr+4) + imm8*2 → imm8 = (14-6-4)/2 = 2)
    t[6]=0x02; t[7]=0xD0;
    // ldr.w r2,[r0,#0x124]
    t[8]=0x21; t[9]=0x24; t[10]=0xF0; t[11]=0xD0;
    // ldr pc,[pc,#0]  (T1: 0x4F00|imm8; base=Align(addr+4,4); addr=T+12→PC=T+16→@T+16)
    t[12]=0x00; t[13]=0x4F;
    // ldr pc,[pc,#4]  (addr=T+14→PC=T+18→Align=T+16; +4 → @T+20)
    t[14]=0x01; t[15]=0x4F;
    *(uint32_t *)(t + 16) = (uint32_t)(base + 0x33E564) | 1u;   // CONT
    *(uint32_t *)(t + 20) = (uint32_t)(base + 0x33E57C) | 1u;   // SKIP
    __builtin___clear_cache((char *)t, (char *)(t + 24));

    // 把 0x33E55C 的 4 字节改成 B.W T
    uint32_t bw = r0_enc_bw((uint32_t)(base + 0x33E55C), (uint32_t)T);
    if (r0_patch(base + 0x33E55C, &bw, 4) != 0) { r0_log("re0hook: patch 0x33E55C failed"); return -1; }
    char buf[128];
    snprintf(buf, sizeof(buf), "re0hook: base=%p tramp=%p OK", (void *)base, (void *)T);
    r0_log(buf);
    return 0;
}

// ---- 构造函数（DT_INIT_ARRAY；被依赖库初始化前执行） ------------------------
__attribute__((constructor)) static void re0_init(void) {
    g_base = r0_find_base();
    if (!g_base) { r0_log("re0hook: libShellClient not found"); return; }
    char buf[96];
    snprintf(buf, sizeof(buf), "re0hook: libShellClient base=%p", (void *)g_base);
    r0_log(buf);
    r0_install_addmanor_guard(g_base);
}
