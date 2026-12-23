# K90U / warsaw：MEMCOMP 启动故障修复与隔离验证记录

日期：2026-12-23。对象：已解锁 BL 的 Redmi K90 Ultra（M332BF / warsaw），原厂启动保持可回滚。本次没有连接写入手机，也没有改动任何分区或原厂备份镜像。

## 1. 结论（按证据强度表述）

1. 真机失败的第一处明确根因已由只读 blackbox 日志定位：旧候选把 `zsmalloc` 编进内核并导出 `zs_compact` 等符号，原厂 `vendor_boot` 仍加载外置 `zsmalloc.ko`，出现 `zsmalloc: exports duplicate symbol zs_compact (owned by kernel)`；随后 init 加载 zsmalloc 失败（Exec format error），依赖它的 zram 也无法正常建立。
2. 修复后的内建 MEMCOMP 使用一份**私有、不导出**的 zsmalloc API；公共 `CONFIG_ZSMALLOC=m`、`CONFIG_ZRAM=m` 恢复为与手机 `/proc/config.gz` 一致。原厂 `zsmalloc.ko/zram.ko` 可在 MEMCOMP 已启用的新内核里同时加载并完成 zram 4 KiB 读写。
3. 最终用于解锁测试机的是**变体 B**。它相比洁净官方基线只增加 MEMCOMP 配置，并关闭 `CONFIG_MODULE_SIG_PROTECT`；关闭该项是因为真机原厂 DLKM 的导出模块由 OEM key 签名，而新内核只嵌入自己的构建 key，严格变体 A 会拒绝这些导出模块。B 是测试候选，不是可长期日常使用的安全加固成品。
4. 已产出测试签名的 boot 镜像。它尚未在手机上启动，不能把 QEMU/静态结果写成“真机已验证”。运行时 KernelSU/fgetpriority 是独立加载的自定义 LKM，其中 KernelSU 的完整性未能从只读拉取的 `ksud` 中完整还原并做全量 ABI 审计，因此 **root 保留需上机确认**。

## 2. 根因与代码修复

故障候选原件保留在 `/root/k90u_prod_memcomp` 和旧 WSL 输出，不覆盖。修复树为 `/root/k90u_repair_work`，由 `apply_private_allocator_fix.py` 从原件幂等生成。相对原件仅改 4 个原有文件、加 2 个新文件：

| 文件 | 修复 |
|---|---|
| `mm/Kconfig` | MEMCOMP 仅依赖 `MMU && 64BIT && CRYPTO && SWAP`，移除 `ZRAM=n && !ZSWAP` 和 `select ZSMALLOC`，保留 `select XXHASH`、默认 n、默认压缩器 zstd。 |
| `mm/Makefile` | 在 `CONFIG_MEMCOMP` 下额外编译私有分配器 `memcomp_zsmalloc.o`。 |
| `mm/memcomp_zsmalloc.c`（新） | 从故障候选的 `mm/zsmalloc.c` 派生私有副本；把公共 API 改成 `memcomp_priv_zs_*`，移除 11 个 `EXPORT_SYMBOL_GPL`。私有库用独立动态 CPU hotplug 槽 `CPUHP_BP_PREPARE_DYN`，不再占原厂模块使用的固定 `CPUHP_MM_ZS_PREPARE`，也不注册公开 zpool 驱动。 |
| `include/linux/memcomp_zsmalloc.h`（新） | 仅声明私有 API；仅在 `mm/memcomp.c` 定义 `MEMCOMP_ZS_API_ALIASES` 后把原 `zs_*` 调用映射到私有函数，不改公共 zsmalloc ABI。 |
| `mm/memcomp.c` | 在包含 zsmalloc 声明之后启用私有 API 别名，业务逻辑未改。 |
| `mm/zsmalloc.c` | 与故障原件保持相同，没有把修复建立在替换原厂模块上。 |

二进制 `Module.symvers` 中 11 个 `zs_*` 仍全部由外置 `mm/zsmalloc` 提供；新内建 memcomp 不导出任何公共 `zs_*`。原始失败候选、官方 clean/完整 MEMCOMP 输出均保留。

可复现补丁：`memcomp_private_allocator.patch`（66,525 B，SHA-256 `e66e4d16e703166fcdc496ff6d92e819d9a128871aad2f327bbacb78bc8a0e69`）；生成脚本 `apply_private_allocator_fix.py`。

## 3. 两种构建变体

- **A：严格模块保护**。官方 ACK 6.6.118 + Android clang r510928，`MODULE_SIG_PROTECT=y`。QEMU 中用本次内核自动生成 key 签名的**重建 GKI helper 副本**，通过全部自测；这证明代码/导出正确，但不等同于真机使用原厂签名 DLKM 的情形。
- **B：测试机候选**。在同一修复树/out 重配置，`CONFIG_MODULE_SIG_PROTECT` 从 y 改为未设置，其他公共 KMI 不变。仍 `MODVERSIONS=y`，仍发行/嵌入自己的模块签名 key；不是关闭 CRC 校验，也不是关掉 bootloader AVB 的包。QEMU 直接加载**未经修改的原厂 DLKM** 和 raw 重建 virtio 模块，仅出现预期的“签名不在信任 key 中，tainting kernel”，所有模块加载返回 0。

变体 A 与 B 的 `Module.symvers` 字节相同，均与官方洁净基线相同：

`bc9f9f908599bf963c06dc65e819c42a498c4d498c416d8cf46c539416fe54b7`

`vmlinux.symvers` 均 `be9927b0fc6233710a0528ba479811b78ffdbb27c1b0878f2450dc6730c64622`；共 9468 条导出，其中内建 vmlinux 9116 条。B 最终配置相对官方洁净基线只有 6 行有效差异：关闭 MODULE_SIG_PROTECT + 启用 MEMCOMP、默认 zstd、两个调试/主动控制项未设置。`TRIM_UNUSED_KSYMS=y` 及完整 ABI whitelist 保留，没有重演早期仅 189 条导出的裁剪问题。

## 4. 最终变体 B 产物与校验值

| 产物 | 大小 | SHA-256 |
|---|---:|---|
| `Image.memcomp_repair2_B`（即 `repair/Image.repair2.img`） | 36,477,440 B | `ee24faef9b8710d4aa8207155f2507ae64885633f9685f76ebe5a0824d031c80` |
| `vmlinux.repair2` | 178 MB 级 | `d85623a61198a281b52f2a83fe8b9e7a305da1490d463f044bf67b6d97ba60c1` |
| `config.repair2` | — | `be4faedaa247b5a8be3b13f0b32e33f09cb482c1f04ec7066c55e1d40f70ce12` |
| `build.repair2.log`（error/warning 计数 0） | — | `032e438c16a4c2196f6464fd46382bae41320ce9c114e47801ae092ea1933835` |
| `Module.symvers.repair2` | — | `bc9f9f90…fe54b7` |
| `boot_memcomp_repair2_B_unlocked_testkey.img` | 100,663,296 B | `53b3fc64a3695ddd164ade5ccd74fb446b0db6d68d63e06b4c5eeae960e1fc44` |

启动串：`Linux version 6.6.118-4k ... Android (11368308, +pgo, +bolt, +lto, +mlgo, based on r510928) clang version 18.0.0 ..., LLD 18.0.0 #4 SMP PREEMPT Wed Dec 23 13:12:16 CST 2026`。

boot 包只替换了 Android boot v4 里的 kernel：原厂 `boot_a` 参考 SHA-256 `c57c965e…9c0650`，新内核大小写入 boot header 偏移 8；ramdisk 仍为 0，vendor_boot/init_boot 不打包不替换。外层 AVB footer：`SHA256_RSA4096`，测试私钥对应的公钥 SHA-1 `abe714386e20f698eb27d768310a95272601484e`，`partition_name=boot`，分区大小 100,663,296 B，rollback index 1,796,083,200，保留官方 boot props。`avbtool verify_image` 返回 0；并验证 boot 偏移 4096 起的 36,477,440 B 与 B Image 逐字节一致。它是**解锁机器上的自签测试包**，不是原厂签名，也不是 Release 包。沿用此前已被真机 bootloader 接受的外层 hash-footer 结构；内层 legacy GKI AVB 仍未伪造 OEM 签名（现有 mkbootimg 源码说明设备启动验证使用外层 vbmeta）。

## 5. 隔离验证结果

### 5.1 QEMU（TCG，非真机）

最终三条日志均由 `Image.repair2.img` 跑出，全部 QEMU_RC=0、内核自带 `memcomp: using zstd`、无 panic/oops/BUG。

| 测试 | 关键真实结果 | 日志 SHA-256 |
|---|---|---|
| 原厂外置模块链 | 真 `system_dlkm` 扁平模块 `zsmalloc.ko`、`zram.ko`、`rfkill.ko`、`libarc4.ko` 与真 `vendor_dlkm` `cfg80211.ko`、`mac80211.ko` 全 rc=0；zram node253:0，4096 B 模式写入再读回 PASS；`SUMMARY failures=0 vendor_modules_loaded=PASS zram_io=PASS wireless_chain=PASS`。 | `48d236bd73f2efb93728eaeefae381c8abeda89b2b254315e96624299cd1e5a0` |
| 纯 MEMCOMP 自测 | 4 个重建 virtio 模块 raw 加载（无测试签名）成功，挂载 256 MiB 一次性 virtswap；25 次冷启动进程全部 exit code0，25 行 `pass:8 fail:0 xfail:0 xpass:0 skip:0 error:0`，共 200 项通过、0 跳过/失败；`fatal_module_load_markers=0`、`verification_taint_lines=1`、panic=0。MCSTAT 15000 样本中 6537 非零、4259 次状态转换，`max_stored=1048576`、`max_compressed=21504`、`max_pool=24576`。 | `ea7aa9e2039d2f452e57c738c9e2c539003f40472089d7fe13d985fec224d2aa` |
| MEMCOMP + 真原厂 zsmalloc/zram 同内核共存 | 先加载真原厂两个模块 rc=0，`MCINIT vendor zsmalloc/zram loaded while memcomp active`，再加载 4 个重建 virtio；同样 25 次、每次 8/8，共 200 通过；panic=0，MCSTAT 样本非零 6559、转换4361，stored/compressed/pool 最大值同上。 | `b08c4d54d4b08a3ca758ba2e600193de76c5efa54264621a6389b8ff7dd210b0` |

说明：B 的日志中单条 `verification_taint_lines=1` 是内核只在首次遇到未可信签名时打印一次的 taint 标记，不是模块加载失败；逐模块 `MCINIT module loaded` 及可用性已验证。QEMU 只覆盖内存回收/压缩/回写逻辑代表场景，不验证真实 SoC 驱动、电源/充电、HyperOS 启动、显示、基带、相机等。

### 5.2 静态 ABI / CRC

- 变体 B 对原厂 `vendor_boot` 431 模块：`abi_audit_repair2.json`。20189 个导入引用中，新内建内核匹配 17203、重建非冲突 GKI 伴生模块匹配 9（rfkill 7、libarc4 2）、原厂模块间匹配 2977；unresolved 0、CRC mismatch 0、冲突0；431/431 全满足。RAW 期望的 2766 个内核符号：vmlinux 实际 2757 个 CRC 全匹配，剩余9由伴生模块提供。
- 真机运行快照是 606 个名称，不是仅431。`runtime_module_inventory.json`：606 中 604 个 OEM 名称可对应到只读备份/提取的原厂模块；`zram`、`zsmalloc` 各存在两套真实原件，故全部审计。另 2 个为运行时自定义 `kernelsu`、`fgetpriority`。
- `runtime_abi_audit_repair2.json`：忽略所有重建模块作为提供者，只用新 vmlinux 的 9116 个内建导出和真实 OEM 原件互供。606 条 OEM ELF 记录、33410 个导入，内核 CRC 匹配 28712，OEM 模块间 CRC 匹配 4698，mismatch 0，OEM 提供者 CRC 冲突0，unresolved 0；606/606 记录满足。这是比只审431更强的静态证据，但仍是静态分析，不是全驱动运行证明。
- `fgetpriority.ko` 的 `modprobe --dump-modversions` 为空，没有可用于本审计的 CRC 表；它是可失败的可选隐藏模块。KernelSU 随系统运行时注入，旧候选日志已打印 KSU 启动标记并出现 module_layout 版本/BTF 告警（原厂也出现这类告警，不能据此单独判定根因）；本次未证明自定义 LKM 在 B 下一定完整保留 root。

## 6. 真机测试与回滚（未自动执行）

只有确认要测试时才操作手机。只写当前 `a` 槽的 boot，不动 vendor_boot、init_boot、super/data，不 wipe、不 lock/relock。所有原厂备份保留。

```powershell
adb -s e73188d5 reboot bootloader
fastboot devices
fastboot getvar current-slot
fastboot flash boot_a "E:\test\k90u_revalidation\repair\deliverables_repair2\boot_memcomp_repair2_B_unlocked_testkey.img"
fastboot reboot
```

若卡开机 logo/不能正常进系统：长按电源约 10–15 秒强制重启，再按音量下+电源进 Fastboot，回滚原厂 boot。无需清数据，不要 relock：

```powershell
fastboot flash boot_a "E:\ROM\k90u\字库备份_k90u\boot_a.img"
fastboot reboot
```

若正常开机，先保持原厂其他分区不动，抓以下只读证据，再谈日常使用：

```powershell
adb devices
adb shell getprop ro.boot.slot_suffix
adb shell cat /proc/version
adb shell su -c "grep -E '^(zsmalloc|zram|rfkill|libarc4|cfg80211|mac80211|kernelsu|fgetpriority) ' /proc/modules"
adb shell su -c "cat /proc/swaps; ls -la /sys/kernel/mm/memcomp 2>/dev/null"
adb shell su -c "dmesg | grep -Ei 'memcomp|zsmalloc.*duplicate|protected symbol|Failed to insmod|Kernel panic' | tail -80"
adb shell su -v
```

预期至少看到：内核 banner 为 `6.6.118-4k ... #4 ... Dec 23 13:12:16 CST 2026`；`memcomp: using zstd`；无 zsmalloc duplicate/Failed to insmod；`/proc/modules` 中 zsmalloc/zram 与 MEMCOMP 共存；KernelSU `su` 可用。随后在正常内存压力下查 memcomp 统计是否非零，才能证明新内核不仅“开机”，而且确实接管了内存压缩路径。若 KSU/root 丢失、驱动异常或内存统计不增长，立即回滚并保存 dmesg/blackbox，不应把 QEMU 结果外推为真机通过。

## 7. 证据索引

在 `E:\test\k90u_revalidation\repair\`：`Image.repair2.img`、`boot` 交付目录、`abi_audit_repair2.json`、`runtime_abi_audit_repair2.json`、`runtime_module_inventory.json`、三条 `qemu_*repair2*.log`、`apply_private_allocator_fix.py`、`memcomp_private_allocator.patch`、构建/配置/运行脚本。原始故障日志在 `E:\test\k90u_revalidation\phone_boot_failure_logs\candidate_boot_index255_blackbox.log` 与 `...256...log`。官方基线报告仍为 `E:\test\k90u_revalidation\OFFICIAL_MEMCOMP_VALIDATION_zh.md`，其中旧 `d38883…` Image 是故障前候选，不要再用旧 `flashable_20261223` 包。
