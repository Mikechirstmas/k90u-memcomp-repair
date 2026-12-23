/* Disposable QEMU /init wrapper for validating memprobe itself. Not for phone. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/swap.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>

static void show_mc(const char *tag) {
    char b[256] = {0}; int fd = open("/sys/kernel/mm/memcomp/stat", O_RDONLY);
    if (fd >= 0) { ssize_t n = read(fd, b, sizeof(b)-1); close(fd); if (n > 0) { for (ssize_t i=0;i<n;i++) if (b[i]=='\n') b[i]=0; printf("PROBE_INIT %s memcomp_stat=[%s]\n", tag, b); } }
    else printf("PROBE_INIT %s memcomp_stat_errno=%d\n", tag, errno);
}
static int loadmod(const char *path) {
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) { printf("PROBE_INIT finit %s errno=%d\n", path, errno); return -1; }
    int rc = syscall(273, fd, "", 0); int e = errno; close(fd);
    printf("PROBE_INIT finit %s rc=%d errno=%d\n", path, rc, e); return rc;
}
int main(void) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    mkdir("/proc", 0755); mkdir("/sys", 0755); mkdir("/dev", 0755); mkdir("/tmp", 0777);
    printf("PROBE_INIT pid=%d mounts proc=%d sysfs=%d devtmpfs=%d errno=%d\n", getpid(),
           mount("proc", "/proc", "proc", 0, NULL), mount("sysfs", "/sys", "sysfs", 0, NULL),
           mount("devtmpfs", "/dev", "devtmpfs", 0, NULL), errno);
    const char *mods[] = {"/virtio_pci_legacy_dev.ko", "/virtio_pci_modern_dev.ko", "/virtio_pci.ko", "/virtio_blk.ko"};
    for (int i=0;i<4;i++) loadmod(mods[i]);
    for (int i=0;i<50 && access("/dev/vda", F_OK); i++) usleep(100000);
    int sr = swapon("/dev/vda", 0); int se = errno;
    printf("PROBE_INIT swapon rc=%d errno=%d\n", sr, se);
    show_mc("before");
    pid_t pid = fork();
    if (pid == 0) {
        execl("/memprobe", "memprobe", "--mib", "64", "--pattern", "mixed", "--cycles", "2", NULL);
        perror("execl memprobe"); _exit(127);
    }
    int status = 0; waitpid(pid, &status, 0);
    printf("PROBE_INIT child_status=%d exit_code=%d\n", status, WIFEXITED(status) ? WEXITSTATUS(status) : -1);
    show_mc("after");
    sync(); reboot(RB_POWER_OFF); for (;;) pause();
}
