# K90U 真机启动验证（变体 B）

核验时间：2026-12-23 13:25（Asia/Shanghai）。手机 `e73188d5` 通过 ADB 在线；本轮只读，没有刷写或修改手机。

用户报告刷入 `deliverables_repair2/boot_memcomp_repair2_B_unlocked_testkey.img` 后已经正常开机。以下为随后直接从运行中的手机读取的证据。

## 内核与 root

```text
Linux localhost 6.6.118-4k #4 SMP PREEMPT Wed Dec 23 13:12:16 CST 2026 aarch64 Toybox
Linux version 6.6.118-4k (root@DESKTOP-1L488CI) (Android (11368308, +pgo, +bolt, +lto, +mlgo, based on r510928) clang version 18.0.0 (...), LLD 18.0.0) #4 SMP PREEMPT Wed Dec 23 13:12:16 CST 2026
```

编译时间 `#4` 和 banner 与变体 B 的 `Image.repair2.img`（SHA-256 `ee24faef…d031c80`）一致。`su -v` 返回 `3.0.0:KernelSU`；`id` 显示 `uid=0(root)`、`context=u:r:ksu:s0`。`/proc/modules` 中 `kernelsu`（487424 B，`OE`）和 `fgetpriority`（16384 B，`OE`）均处于 `Live`。因此此前不能由 QEMU 单独证明的 KernelSU root 存活，已由真机确认。

## 原厂模块与 MEMCOMP 共存

从 `/proc/modules` 实读（均为 Live）：

```text
zsmalloc 53248 2 node_cache,zram, Live
zram 176128 2 - Live
rfkill 36864 4 btpower,cfg80211,nfc,bluetooth, Live
libarc4 16384 2 mac80211,ppp_mppe, Live
cfg80211 1351680 2 qca_cld3_kiwi_v2,mac80211, Live
mac80211 1273856 0 - Live
kernelsu 487424 1 - Live
fgetpriority 16384 0 - Live
```

旧候选的 `zsmalloc: exports duplicate symbol` / `Failed to insmod` 故障不再是启动阻断；原厂 zsmalloc、zram 以及无线模块依赖链均已实际加载。

`/sys/kernel/mm/memcomp` 存在；实读：

```text
compressor     = zstd
exec_mode      = page
boot_compressor= unavailable
async_enabled  = unavailable
sync_batch     = batches 0 / pages 0
stat           = 484470784 133470763 157011968
```

`mm/memcomp.c:5422–5427` 的 `stat_show()` 依次输出：已存原始字节 `memcomp_stored_bytes`、压缩后字节 `memcomp_compressed_bytes`、分配器池总大小 `memcomp_pool_total_size()`。故本次真机读数约为：

- MEMCOMP 已存储原始页 **484,470,784 B ≈ 462.0 MiB**；
- 压缩后 **133,470,763 B ≈ 127.3 MiB**；
- 私有 zsmalloc 池占用 **157,011,968 B ≈ 149.7 MiB**；
- 原始/压缩字节约 **3.63:1**，池占用比原始页少约 **327.5 MB**。

核验时空闲/可用内存仍充足：`MemTotal 15476688 kB`、`MemFree 1379564 kB`、`MemAvailable 8448244 kB`。`/proc/swaps` 只有原厂 `/dev/block/zram0`，Used 约 `1024 KiB`；与此同时 MEMCOMP 已直接存储数百 MiB。这证明 MEMCOMP 并非只编入内核或只初始化成功，而是已在真实手机上实际压缩内存页，并与 zram 同时存在。

## 结论与边界

- 故障根因修复已通过真机启动验证：替换私有非导出分配器、独立动态 CPU hotplug 状态后，MEMCOMP、原厂 zsmalloc、zram、无线模块链与 KernelSU/fgetpriority 共存，root 可用，MEMCOMP 实时计数显著非零。
- 这是**原型验证里程碑**，不等于长期稳定性、功耗、所有硬件路径或每个 OEM 功能均通过。当前 B 测试内核关闭了 `CONFIG_MODULE_SIG_PROTECT`；保留原厂 boot 备份，出现异常时按原报告回滚。
- 原始 `REPAIR_NOTES_zh.md` 和证据归档是刷机前形成的；其中“尚未真机启动/root 待确认”是当时状态。本文件记录刷机后的新证据。尚未据此重新做多日压力、待机或功耗测试。
