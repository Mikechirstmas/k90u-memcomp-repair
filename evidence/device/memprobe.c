/* Synthetic anonymous-page reclaim benchmark for K90U MEMCOMP acceptance.
 * Readers: writes N MiB, asks the kernel to page it out, verifies every byte
 * after fault-in and prints counters. No root, kernel write, or device node
 * access is required. Patterns are synthetic and must not be presented as a
 * representative application trace.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <getopt.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

#define PAGE 4096UL
static const char phrase[] =
    "K90U memory acceptance: anonymous pages retain content across compression and fault-in. ";

static uint64_t now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC_RAW, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}
static uint64_t rng_next(uint64_t *s) {
    uint64_t x = *s;
    x ^= x >> 12; x ^= x << 25; x ^= x >> 27;
    *s = x;
    return x * 2685821657736338717ULL;
}
static uint64_t hash_page(const unsigned char *p) {
    uint64_t h = 1469598103934665603ULL;
    /* One word per cache line keeps this a memory read check, not a hash benchmark. */
    for (unsigned i = 0; i < PAGE; i += 64) {
        uint64_t v;
        memcpy(&v, p + i, sizeof(v));
        h ^= v; h *= 1099511628211ULL;
    }
    return h;
}
static void fill_page(unsigned char *p, int pattern, uint64_t seed) {
    if (pattern == 0) { /* zero */
        memset(p, 0, PAGE);
    } else if (pattern == 1) { /* repetitive text-like synthetic workload */
        for (unsigned i = 0; i < PAGE; i++) p[i] = (unsigned char)phrase[(i + (unsigned)seed) % (sizeof(phrase) - 1)];
    } else if (pattern == 2) { /* incompressible pseudo-random words */
        for (unsigned i = 0; i < PAGE; i += 8) {
            uint64_t v = rng_next(&seed);
            memcpy(p + i, &v, sizeof(v));
        }
    } else { /* mixed: 1/4 random, 1/4 zero, 1/2 repetitive text */
        unsigned kind = (unsigned)(seed & 3);
        if (kind == 0) {
            for (unsigned i = 0; i < PAGE; i += 8) { uint64_t v = rng_next(&seed); memcpy(p + i, &v, 8); }
        } else if (kind == 1) {
            memset(p, 0, PAGE);
        } else {
            for (unsigned i = 0; i < PAGE; i++) p[i] = (unsigned char)phrase[(i + (unsigned)seed) % (sizeof(phrase) - 1)];
        }
    }
}
static void snapshot(const char *phase, int cycle) {
    char buf[4096];
    const char *files[] = {
        "/proc/meminfo", "/proc/swaps", "/sys/kernel/mm/memcomp/stat",
        "/sys/kernel/mm/memcomp/compressor", "/sys/kernel/mm/memcomp/exec_mode",
        "/sys/block/zram0/mm_stat"
    };
    for (unsigned f = 0; f < sizeof(files)/sizeof(files[0]); f++) {
        int fd = open(files[f], O_RDONLY | O_CLOEXEC);
        if (fd < 0) { printf("SNAP %s c%d %s=<unavailable:%s>\n", phase, cycle, files[f], strerror(errno)); continue; }
        ssize_t n = read(fd, buf, sizeof(buf) - 1); close(fd);
        if (n < 0) n = 0;
        buf[n] = 0;
        if (f == 0) {
            unsigned long long total=0, freeb=0, avail=0, stotal=0, sfree=0;
            sscanf(strstr(buf, "MemTotal:") ? strstr(buf, "MemTotal:") : "", "MemTotal: %llu", &total);
            sscanf(strstr(buf, "MemFree:") ? strstr(buf, "MemFree:") : "", "MemFree: %llu", &freeb);
            sscanf(strstr(buf, "MemAvailable:") ? strstr(buf, "MemAvailable:") : "", "MemAvailable: %llu", &avail);
            sscanf(strstr(buf, "SwapTotal:") ? strstr(buf, "SwapTotal:") : "", "SwapTotal: %llu", &stotal);
            sscanf(strstr(buf, "SwapFree:") ? strstr(buf, "SwapFree:") : "", "SwapFree: %llu", &sfree);
            printf("SNAP %s c%d memtotal_kb=%llu memfree_kb=%llu memavailable_kb=%llu swaptotal_kb=%llu swapfree_kb=%llu\n", phase, cycle, total, freeb, avail, stotal, sfree);
        } else if (f == 1) {
            unsigned long long size=0, used=0; int prio=0;
            printf("SNAP %s c%d swaps_zram_line=%s\n", phase, cycle,
                   sscanf(buf, "/dev/block/zram0 partition %llu %llu %d", &size, &used, &prio) == 3 ? "parsed" : "unparsed");
            if (strstr(buf, "/dev/block/zram0")) printf("SNAP %s c%d swaps_zram_size_kb=%llu swaps_zram_used_kb=%llu\n", phase, cycle, size, used);
        } else {
            for (ssize_t i = 0; i < n; i++) if (buf[i] == '\n') buf[i] = ' ';
            printf("SNAP %s c%d %s=%s\n", phase, cycle, files[f], buf);
        }
    }
}
static unsigned long resident_pages(unsigned char *base, size_t bytes) {
    size_t pages = bytes / PAGE;
    unsigned char *vec = calloc(pages, 1);
    if (!vec) return (unsigned long)-1;
    int r = mincore(base, bytes, vec);
    unsigned long count = (unsigned long)-1;
    if (r == 0) { count = 0; for (size_t i = 0; i < pages; i++) count += !!(vec[i] & 1); }
    free(vec);
    return count;
}
int main(int argc, char **argv) {
    size_t mib = 256; int pattern = 3; unsigned cycles = 1;
    static const struct option opts[] = {
        {"mib", required_argument, 0, 'm'}, {"pattern", required_argument, 0, 'p'},
        {"cycles", required_argument, 0, 'c'}, {0,0,0,0}
    };
    int ch;
    while ((ch = getopt_long(argc, argv, "m:p:c:", opts, NULL)) != -1) {
        if (ch == 'm') mib = strtoull(optarg, NULL, 0);
        else if (ch == 'p') {
            if (!strcmp(optarg, "zero")) pattern = 0;
            else if (!strcmp(optarg, "text")) pattern = 1;
            else if (!strcmp(optarg, "random")) pattern = 2;
            else if (!strcmp(optarg, "mixed")) pattern = 3;
            else { fprintf(stderr, "unknown pattern\n"); return 2; }
        } else if (ch == 'c') cycles = (unsigned)strtoul(optarg, NULL, 0);
        else { fprintf(stderr, "usage: memprobe --mib N --pattern zero|text|random|mixed --cycles N\n"); return 2; }
    }
    if (!mib || mib > 4096 || !cycles || cycles > 100000) { fprintf(stderr, "invalid range\n"); return 2; }
    size_t bytes = mib * 1024 * 1024;
    if (bytes % PAGE) { fprintf(stderr, "size must be page aligned\n"); return 2; }
    setvbuf(stdout, NULL, _IOLBF, 0);
    printf("MEMPROBE pid=%d mib=%zu pattern=%d cycles=%u page_bytes=%lu madv_pageout=%ld\n",
           getpid(), mib, pattern, cycles, PAGE, (long)MADV_PAGEOUT);
    snapshot("before_fill", 0);
    unsigned char *base = mmap(NULL, bytes, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED) { perror("mmap"); return 3; }
#ifdef MADV_NOHUGEPAGE
    if (madvise(base, bytes, MADV_NOHUGEPAGE)) fprintf(stderr, "warning MADV_NOHUGEPAGE: %s\n", strerror(errno));
#endif
#ifdef MADV_PAGEOUT
    for (size_t pg = 0; pg < bytes / PAGE; pg++) fill_page(base + pg * PAGE, pattern, (uint64_t)pg * 0x9e3779b97f4a7c15ULL + 1);
    uint64_t begin = now_ns();
    uint64_t before_hash = 0;
    for (size_t pg = 0; pg < bytes / PAGE; pg++) before_hash ^= hash_page(base + pg * PAGE) + 0x9e3779b97f4a7c15ULL * (uint64_t)pg;
    printf("FILL ok=1 elapsed_ns=%" PRIu64 " checksum=%016" PRIx64 " resident_pages=%lu total_pages=%zu\n",
           now_ns() - begin, before_hash, resident_pages(base, bytes), bytes / PAGE);
    for (unsigned cyc = 1; cyc <= cycles; cyc++) {
        struct rusage ru0, ru1, ru2; getrusage(RUSAGE_SELF, &ru0);
        unsigned long r0 = resident_pages(base, bytes);
        uint64_t t0 = now_ns();
        errno = 0; int rc = madvise(base, bytes, MADV_PAGEOUT); int saved = errno;
        uint64_t pageout_ns = now_ns() - t0;
        getrusage(RUSAGE_SELF, &ru1);
        printf("PAGEOUT cycle=%u rc=%d errno=%d elapsed_ns=%" PRIu64 " resident_before=%lu resident_after=%lu minflt_delta=%ld majflt_delta=%ld\n",
               cyc, rc, saved, pageout_ns, r0, resident_pages(base, bytes), ru1.ru_minflt - ru0.ru_minflt, ru1.ru_majflt - ru0.ru_majflt);
        if (cyc == 1 || cyc == cycles) snapshot("after_pageout", (int)cyc);
        t0 = now_ns(); uint64_t after_hash = 0;
        for (size_t pg = 0; pg < bytes / PAGE; pg++) after_hash ^= hash_page(base + pg * PAGE) + 0x9e3779b97f4a7c15ULL * (uint64_t)pg;
        uint64_t read_ns = now_ns() - t0; getrusage(RUSAGE_SELF, &ru2);
        printf("READBACK cycle=%u ok=%d elapsed_ns=%" PRIu64 " checksum=%016" PRIx64 " resident_pages=%lu minflt_delta=%ld majflt_delta=%ld\n",
               cyc, rc == 0 && after_hash == before_hash, read_ns, after_hash, resident_pages(base, bytes),
               ru2.ru_minflt - ru1.ru_minflt, ru2.ru_majflt - ru1.ru_majflt);
        if (after_hash != before_hash) { fprintf(stderr, "data mismatch cycle=%u\n", cyc); munmap(base, bytes); return 4; }
        if (cyc == 1 || cyc == cycles) snapshot("after_readback", (int)cyc);
    }
    munmap(base, bytes);
    printf("MEMPROBE_RESULT ok=1 mib=%zu pattern=%d cycles=%u\n", mib, pattern, cycles);
    return 0;
#else
    fprintf(stderr, "MADV_PAGEOUT unavailable at compile time\n"); return 2;
#endif
}
