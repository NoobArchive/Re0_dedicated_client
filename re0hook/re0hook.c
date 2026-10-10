// re0hook.c —— 以 DT_NEEDED 被 libShellClient.so 加载的注入库（armeabi-v7a / bionic）。
//
// 角色：patchedD.so（= patchedC2 + DT_NEEDED 指向本库）在加载时会先加载本库并跑本库构造函数。
// 构造函数的负载（首个补丁，治 fault 0x124）：
//   ① 用 dl_iterate_phdr 找到父库 libShellClient 的运行时基址；
//   ② 校验父库 0x33E55C 处原指令（ldr.w r3,[r1,#0x124]），把 trampoline（86B，见
//      tools/mk_patch.py 用 keystone 汇编）写进父库洞穴空闲区 0x531110（临时 mprotect）；
//   ③ 把 0x33E55C 改成 B.W 0x531110 —— CManor::AddManorUnit 的 peer-kill 分支此后：
//        owner(r0) == NULL → 跳过击杀（原为 LDR [r0+0x124] → fault addr 0x124 硬崩）
//        owner != NULL     → 原语义继续（0x33E564）
//      trampoline 顺带把「命中次数 / 空 owner 次数」记到父库扩展 bss 的 0x6D7000/0x6D7004；
//      本库另起一个线程每 3 秒把计数打到 logcat（`adb logcat -s re0hook`）——用来证明
//      「运行时补丁在 Houdini 下真的被执行」。
//
// 依赖：re0_patch_blobs.h（由 tools/mk_patch.py 生成，勿手改）
// 构建：build.bat
//
// 注：路径/偏移全部是「父库内偏移」，运行时按 base 相加；trampoline 内部引用全为 PC 相对，
//     因此补丁对 ASLR 免疫（Unicorn 已按 BASE≠0 验证，见 tools/test_tramp.py）。

#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <link.h>
#include <android/log.h>

#include "re0_patch_blobs.h"

#define TAG "re0hook"
#define LOGI(...) __android_log_print(ANDROID_LOG_INFO, TAG, __VA_ARGS__)
#define LOGW(...) __android_log_print(ANDROID_LOG_WARN, TAG, __VA_ARGS__)

#define PARENT_SUBSTR "libShellClient.so"

static uintptr_t g_parent = 0;

static void marker(const char *line) {
    /* 标记文件路径按**当前进程包名**拼（`/proc/self/cmdline` 首段 = 包名）——
       bop 与 bop.bilibili 双包通用；拿不到包名就只打 logcat（不写文件）。 */
    static char s_path[128];
    if (!s_path[0]) {
        char pkg[64] = {0};
        int fd = open("/proc/self/cmdline", O_RDONLY);
        if (fd >= 0) {
            ssize_t n = read(fd, pkg, sizeof(pkg) - 1);
            close(fd);
            if (n > 0) {
                pkg[n] = 0;
                snprintf(s_path, sizeof(s_path), "/data/user/0/%s/files/re0hook.log", pkg);
            }
        }
        if (!s_path[0]) {
            return;
        }
    }
    int fd = open(s_path, O_WRONLY | O_CREAT | O_APPEND, 0666);
    if (fd >= 0) {
        write(fd, line, strlen(line));
        write(fd, "\n", 1);
        close(fd);
    }
}

static int find_parent_cb(struct dl_phdr_info *info, size_t size, void *data) {
    (void)size;
    if (info->dlpi_name && strstr(info->dlpi_name, PARENT_SUBSTR)) {
        *(uintptr_t *)data = (uintptr_t)info->dlpi_addr;
        LOGI("parent: %s base=%p", info->dlpi_name, (void *)(uintptr_t)info->dlpi_addr);
        return 1;
    }
    return 0;
}

static size_t page_size(void) {
    static size_t pg = 0;
    if (!pg) pg = (size_t)sysconf(_SC_PAGESIZE);
    return pg;
}

static int range_set(uintptr_t addr, size_t len, int prot) {
    size_t pg = page_size();
    uintptr_t s = addr & ~(uintptr_t)(pg - 1);
    uintptr_t e = (addr + len + pg - 1) & ~(uintptr_t)(pg - 1);
    return mprotect((void *)s, e - s, prot);
}

static void patch_guard(void) {
    unsigned char *guard = (unsigned char *)(g_parent + RE0_GUARD_OFF);
    unsigned char *tramp = (unsigned char *)(g_parent + RE0_TRAMP_OFF);

    if (guard[0] == re0_branch[0] && guard[1] == re0_branch[1] &&
        guard[2] == re0_branch[2] && guard[3] == re0_branch[3]) {
        LOGI("guard already installed");
        marker("guard already installed");
        return;
    }
    if (!(guard[0] == RE0_EXPECT0 && guard[1] == RE0_EXPECT1 &&
          guard[2] == RE0_EXPECT2 && guard[3] == RE0_EXPECT3)) {
        LOGW("unexpected bytes @%#lx: %02x %02x %02x %02x (skip)",
             (unsigned long)RE0_GUARD_OFF, guard[0], guard[1], guard[2], guard[3]);
        marker("guard bytes mismatch, skip");
        return;
    }
    if (range_set((uintptr_t)tramp, RE0_TRAMP_LEN, PROT_READ | PROT_WRITE) != 0) {
        LOGW("mprotect tramp fail errno=%d", errno);
        return;
    }
    memcpy(tramp, re0_tramp, RE0_TRAMP_LEN);
    __builtin___clear_cache((char *)tramp, (char *)tramp + RE0_TRAMP_LEN);
    range_set((uintptr_t)tramp, RE0_TRAMP_LEN, PROT_READ);

    if (range_set((uintptr_t)guard, 4, PROT_READ | PROT_WRITE) != 0) {
        LOGW("mprotect guard fail errno=%d", errno);
        return;
    }
    memcpy(guard, re0_branch, 4);
    __builtin___clear_cache((char *)guard, (char *)guard + 4);
    range_set((uintptr_t)guard, 4, PROT_READ);

    LOGI("guard installed: tramp=%p counters=%p/%p",
         (void *)tramp, (void *)(g_parent + RE0_HITS_OFF), (void *)(g_parent + RE0_SKIPS_OFF));
    marker("guard installed");
}

static void *watch_thread(void *arg) {
    (void)arg;
    prctl(PR_SET_NAME, "re0hook-hb", 0, 0, 0);   /* 线程名 → /proc/<pid>/task/<tid>/comm 可直接看到 */
    volatile uint32_t *hits = (volatile uint32_t *)(g_parent + RE0_HITS_OFF);
    volatile uint32_t *skips = (volatile uint32_t *)(g_parent + RE0_SKIPS_OFF);
    const unsigned char *guard = (const unsigned char *)(g_parent + RE0_GUARD_OFF);
    uint32_t lh = 0, ls = 0;
    int lok = 1;
    for (;;) {
        sleep(3);
        uint32_t h = *hits, s = *skips;
        int ok = (guard[0] == re0_branch[0] && guard[1] == re0_branch[1] &&
                  guard[2] == re0_branch[2] && guard[3] == re0_branch[3]);
        /* 只在**计数变化**或**补丁状态变化**时输出/落盘（用户口径 2026-10-10 晚：默认静默，避免刷屏；
           先前"每 3s 无条件心跳"只是为了一次性确认线程活着，已验证完毕）。
           `hits` 增长 = Houdini 执行了运行时写入的 trampoline（2026-10-10 实测命中 hits=1 ✓）。 */
        if (h != lh || s != ls || ok != lok) {
            char buf[128];
            snprintf(buf, sizeof(buf), "hits=%u null-skips=%u guard=%s", h, s, ok ? "ok" : "REVERTED!");
            LOGI("%s", buf);
            marker(buf);
            lh = h;
            ls = s;
            lok = ok;
        }
    }
    return NULL;
}

__attribute__((constructor)) static void re0_init(void) {
    struct ctx { uintptr_t base; } c = {0};
    dl_iterate_phdr(find_parent_cb, &c.base);
    g_parent = c.base;
    LOGI("loaded pid=%d parent=%p", (int)getpid(), (void *)g_parent);
    marker("loaded");
    if (!g_parent) {
        LOGW("parent libShellClient not found");
        return;
    }
    patch_guard();
    pthread_t th;
    if (pthread_create(&th, NULL, watch_thread, NULL) == 0) {
        pthread_detach(th);
    } else {
        LOGW("pthread_create fail errno=%d", errno);
    }
}
