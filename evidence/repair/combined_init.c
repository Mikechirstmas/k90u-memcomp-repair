// SPDX-Identifier: GPL-2.0
/*
 * Minimal disposable-QEMU init for exercising memcomp without Android.
 * Not a device installer. Runs the upstream userspace selftest as a child.
 */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/swap.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

static void show(const char *path)
{
	char buf[8192];
	int fd = open(path, O_RDONLY | O_CLOEXEC);
	ssize_t n;

	if (fd < 0) {
		printf("MCINIT read %s: %s\n", path, strerror(errno));
		return;
	}
	printf("MCINIT %s:\n", path);
	while ((n = read(fd, buf, sizeof(buf))) > 0)
		(void)write(STDOUT_FILENO, buf, n);
	if (n < 0)
		printf("MCINIT read error %s: %s\n", path, strerror(errno));
	close(fd);
}

static void setenv_const(const char *name, const char *value)
{
	if (setenv(name, value, 1))
		printf("MCINIT setenv %s failed\n", name);
}

static int load_module(const char *path)
{
	int fd = open(path, O_RDONLY | O_CLOEXEC);
	int ret, saved;

	if (fd < 0) {
		printf("MCINIT module open %s: %s\n", path, strerror(errno));
		return -1;
	}
	ret = (int)syscall(SYS_finit_module, fd, "", 0);
	saved = errno;
	close(fd);
	if (ret)
		printf("MCINIT finit_module %s: %s\n", path, strerror(saved));
	else
		printf("MCINIT module loaded: %s\n", path);
	errno = saved;
	return ret;
}

/*
 * Observe the exported counters while the selftest is faulting pages out and
 * back in.  Before/after samples alone cannot distinguish an idle counter
 * from a counter which was never updated: a successful refault releases the
 * last compressed reference before the selftest exits.
 */
static int read_stat_fd(int fd, unsigned long long *stored,
			unsigned long long *compressed, unsigned long long *pool)
{
	char buf[160];
	ssize_t n = pread(fd, buf, sizeof(buf) - 1, 0);

	if (n <= 0)
		return -1;
	buf[n] = '\0';
	return sscanf(buf, "%llu %llu %llu", stored, compressed, pool) == 3 ? 0 : -1;
}

/* devtmpfs is not configured in the vendor config; create this one node. */
static int make_vda_node(void)
{
	char buf[64];
	unsigned int major_no, minor_no;
	int fd = open("/sys/block/vda/dev", O_RDONLY | O_CLOEXEC);
	ssize_t n;

	if (fd < 0)
		return -1;
	n = read(fd, buf, sizeof(buf) - 1);
	close(fd);
	if (n <= 0)
		return -1;
	buf[n] = '\0';
	if (sscanf(buf, "%u:%u", &major_no, &minor_no) != 2)
		return -1;
	unlink("/dev/vda");
	if (mknod("/dev/vda", S_IFBLK | 0600, makedev(major_no, minor_no))) {
		printf("MCINIT mknod /dev/vda %u:%u failed: %s\n",
		       major_no, minor_no, strerror(errno));
		return -1;
	}
	printf("MCINIT created /dev/vda as block %u:%u\n", major_no, minor_no);
	return 0;
}

static void sample_stat_live(void)
{
	unsigned long long stored = 0, compressed = 0, pool = 0;
	unsigned long long max_stored = 0, max_compressed = 0, max_pool = 0;
	unsigned long long prev_stored = ~0ULL, prev_compressed = ~0ULL;
	unsigned long long prev_pool = ~0ULL;
	unsigned int changes = 0, nonzero_samples = 0, samples = 0;
	int fd = open("/sys/kernel/mm/memcomp/stat", O_RDONLY | O_CLOEXEC);
	int i;

	if (fd < 0) {
		dprintf(STDOUT_FILENO, "MCSTAT sampler open failed: %s\n", strerror(errno));
		_exit(1);
	}
	for (i = 0; i < 15000; i++) {
		if (!read_stat_fd(fd, &stored, &compressed, &pool)) {
			samples++;
			if (stored || compressed || pool)
				nonzero_samples++;
			if (stored > max_stored)
				max_stored = stored;
			if (compressed > max_compressed)
				max_compressed = compressed;
			if (pool > max_pool)
				max_pool = pool;
			if ((stored != prev_stored || compressed != prev_compressed ||
			     pool != prev_pool) && changes++ < 48)
				dprintf(STDOUT_FILENO,
					"MCSTAT sample=%u stored=%llu compressed=%llu pool=%llu\n",
					samples, stored, compressed, pool);
			prev_stored = stored;
			prev_compressed = compressed;
			prev_pool = pool;
		}
		usleep(500);
	}
	dprintf(STDOUT_FILENO,
		"MCSTAT summary samples=%u nonzero=%u transitions=%u max_stored=%llu max_compressed=%llu max_pool=%llu\n",
		samples, nonzero_samples, changes, max_stored, max_compressed, max_pool);
	close(fd);
	_exit(0);
}

int main(void)
{
	char *const swap_argv[] = {
		"/memcomp_selftest", "--swap-device", "/dev/vda",
		"--allow-swapoff", "--swapon-flags", "0", NULL
	};
	char *const argv_plain[] = { "/memcomp_selftest", NULL };
	char **argv = argv_plain;
	char *const envp[] = {
		"HOME=/", "PATH=/", "TMPDIR=/tmp", "LANG=C", NULL
	};
	pid_t child, sampler;
	int status = 0;
	int iteration;
	const int repeats = 25;

	setvbuf(stdout, NULL, _IOLBF, 0);
	setvbuf(stderr, NULL, _IOLBF, 0);
	printf("MCINIT begin memcomp runtime harness\n");

	/* Disposable coexistence test: load byte-identical Xiaomi zsmalloc.ko and
	 * zram.ko while memcomp and its private allocator are active. */
	if (!load_module("/vendor/zsmalloc.ko") && !load_module("/vendor/zram.ko"))
		printf("MCINIT vendor zsmalloc/zram loaded while memcomp active\n");
	else
		printf("MCINIT vendor zsmalloc/zram load FAILED\n");
	if (mount("proc", "/proc", "proc", 0, NULL) && errno != EBUSY)
		printf("MCINIT mount proc: %s\n", strerror(errno));
	if (mount("sysfs", "/sys", "sysfs", 0, NULL) && errno != EBUSY)
		printf("MCINIT mount sysfs: %s\n", strerror(errno));
	if (mount("devtmpfs", "/dev", "devtmpfs", 0, NULL) && errno != EBUSY)
		printf("MCINIT mount devtmpfs: %s\n", strerror(errno));
	(void)mkdir("/tmp", 0700);
	show("/sys/kernel/mm/memcomp/compressor");
	show("/sys/kernel/mm/memcomp/stat");
	show("/proc/meminfo");
	show("/proc/swaps");
	/* Disposable virtio disk only; modules were built from this exact Image. */
	if (!load_module("/virtio_pci_legacy_dev.ko") &&
	    !load_module("/virtio_pci_modern_dev.ko") &&
	    !load_module("/virtio_pci.ko") &&
	    !load_module("/virtio_blk.ko")) {
		int i;

		for (i = 0; i < 100 && access("/dev/vda", F_OK); i++)
			usleep(20000);
		make_vda_node();
		if (access("/dev/vda", F_OK)) {
			printf("MCINIT /dev/vda did not appear: %s\n", strerror(errno));
		} else if (swapon("/dev/vda", 0)) {
			printf("MCINIT swapon /dev/vda failed: %s\n", strerror(errno));
		} else {
			printf("MCINIT swapon /dev/vda succeeded; disposable guest swapoff authorized\n");
			argv = swap_argv;
			show("/proc/swaps");
		}
	}
	setenv_const("HOME", "/");
	setenv_const("PATH", "/");
	setenv_const("TMPDIR", "/tmp");
	sampler = fork();
	if (sampler == 0)
		sample_stat_live();
	if (sampler < 0)
		printf("MCINIT sampler fork failed: %s\n", strerror(errno));
	else
		usleep(20000);
	printf("MCINIT running memcomp_selftest %d repetitions (%s)\n", repeats,
	       argv == swap_argv ? "disposable swap device + swapoff" : "default mode");
	for (iteration = 1; iteration <= repeats; iteration++) {
		status = 0;
		child = fork();
		if (child == 0) {
			execve(argv[0], argv, envp);
			printf("MCINIT exec failed: %s\n", strerror(errno));
			_exit(127);
		}
		if (child < 0) {
			printf("MCINIT fork failed: %s\n", strerror(errno));
			status = 1;
		} else if (waitpid(child, &status, 0) != child) {
			printf("MCINIT waitpid failed: %s\n", strerror(errno));
			status = 1;
		}
		printf("MCINIT iteration=%d/%d raw wait status=%d exited=%d code=%d\n",
		       iteration, repeats, status, WIFEXITED(status),
		       WIFEXITED(status) ? WEXITSTATUS(status) : -1);
		if (!WIFEXITED(status) || WEXITSTATUS(status))
			break;
	}
	printf("MCINIT repetitions completed=%d requested=%d\n",
	       iteration > repeats ? repeats : iteration - 1, repeats);
	if (sampler > 0) {
		int sampler_status;

		if (waitpid(sampler, &sampler_status, 0) == sampler)
			printf("MCINIT sampler finished raw status=%d exited=%d code=%d\n",
			       sampler_status, WIFEXITED(sampler_status),
			       WIFEXITED(sampler_status) ? WEXITSTATUS(sampler_status) : -1);
	}
	show("/sys/kernel/mm/memcomp/compressor");
	show("/sys/kernel/mm/memcomp/stat");
	show("/proc/meminfo");
	printf("MCINIT end runtime harness\n");
	sync();
	(void)reboot(RB_POWER_OFF);
	printf("MCINIT poweroff returned: %s; halting\n", strerror(errno));
	for (;;)
		pause();
}
