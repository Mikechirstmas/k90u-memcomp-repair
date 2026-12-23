# K90U memcomp 候选内核：真机失败日志复核

## 结论

- 候选 `Image` 没有被 bootloader 拒绝。`blackbox` 原始分区里保留了两次自定义内核的实际启动日志，内核版本均为 `6.6.118-4k (root@DESKTOP-1L488CI) ... #1 SMP PREEMPT Wed Dec 23 01:00:33 CST 2026`，分别对应 `mtdoops.boot_index=255` 与 `256`，均已执行到 `/init` 并加载多批厂商模块。
- 第一个明确、可复现的失败点是 **内核内置 zsmalloc 与原厂外置 `zsmalloc.ko` 冲突**。候选内核已包含并导出 `zs_compact`，原厂 ramdisk 仍执行 `insmod zsmalloc.ko`，模块因重复导出被内核拒绝。这是构建配置与配套 ramdisk 不匹配，不是闪存/SK 解锁问题，也不是此前根据旧 `Module.symvers` 推测的“所有厂商模块都加载不了”。
- 黑匣子中保存的候选日志只是约 14 KB 的截取片段，末尾被存储边界截断；不能把最后时间戳 `10.977` 当作确切的死机时刻，也不能据此排除后续还有第二个问题。

## 原始证据

- 只读抓取的 MTD 原始快照：`oops_mtd0ro_readonly.bin`，16 MiB，SHA-256 `C2D38E3DF05CEAC55A243BF9C3BAC1FC861CFA032D4FF6EDA53A82746989BFEC`。这是循环记录，只有上次正常关机的尾部；没有候选的完整 panic。
- 只读抓取的整分区 `blackbox_readonly.bin`，161,480,704 字节，SHA-256 `1E567921E0055E57339F56D1B739F30C12B9235CFBCB162D0977F63CED0C39A1`。
- `blackbox_readonly.bin` 内 `0x440077b`、`0x4e0077b` 两处为候选内核日志；已分别提取为 `candidate_boot_index255_blackbox.log`、`candidate_boot_index256_blackbox.log`。

## 候选日志关键行

`candidate_boot_index256_blackbox.log`：

```text
1: Linux version 6.6.118-4k (root@DESKTOP-1L488CI) ... #1 SMP PREEMPT Wed Dec 23 01:00:33 CST 2026
26: [    0.451280][    T1] ksuinit::init[1]: Hello, KernelSU!
32: [    0.622997][    T1] kernelsu: no symbol version for module_layout
34: [    0.625349][    T1] Kernel module BTF mismatch detected, BTF debug info may be unavailable for some modules
58: [    0.642875][  T118] miev: module is from the staging directory, the quality is unknown, you have been warned.
59: [    0.643074][  T120] zsmalloc: exports duplicate symbol zs_compact (owned by kernel)
62: [    0.643176][  T120] init: Failed to insmod '/lib/modules/zsmalloc.ko' with args '': Exec format error
63: [    0.643189][  T120] init: LoadWithAliases was unable to load zsmalloc, tried: zsmalloc
111: [   10.975882][   T87] qcom-dcvs ... deferred probe / -517 messages continue to truncated end
```

原厂正常启动的同类日志里有：

```text
init: Loading module /lib/modules/zsmalloc.ko with args ''
init: Loaded kernel module /lib/modules/zsmalloc.ko
init: Loaded kernel module /lib/modules/zram.ko
```

候选日志对应的加载尝试没有 `Loaded kernel module /lib/modules/zsmalloc.ko`，而是明确的重复导出和 `Exec format error`。

## 配置层面的直接原因

| 配置 | 原厂手机提取 `.config` | 小米公开 `warsaw_perf.config` / 不含移植的基线 | 已构建成功的 memcomp 候选 |
|---|---:|---:|---:|
| `CONFIG_ZSMALLOC` | `m` | `m` | `y`（内建） |
| `CONFIG_ZRAM` | `m` | `m` | 未设置 |
| `CONFIG_MEMCOMP` | 不存在 | 不存在 | `y` |

memcomp 移植层的 `mm/Kconfig` 主动强制了该拓扑：`config MEMCOMP` 为 `bool`，带 `depends on ... ZRAM=n && !ZSWAP` 并 `select ZSMALLOC`。因此启用当前版本的 memcomp 后，不可能同时保持原厂的 `ZSMALLOC=m`、`ZRAM=m`。候选镜像只更换了 `boot_a`，原厂 `vendor_boot` ramdisk 仍按原厂拓扑加载 `zsmalloc.ko`，冲突必然发生。

`kernelsu: no symbol version for module_layout`、`Kernel module BTF mismatch detected`、`miev` 的 `CHRDEV` major 警告以及若干 `BPF: Invalid name_offset` 也出现在原厂正常启动日志里，不能单独当作这次失败的根因。`miev`/`mi_rmap_efficiency` 等部分厂商模块在候选日志中确实继续运行过；但这只是截取日志能证明的范围，不等于其余厂商模块全部通过兼容性验证。

## 修复顺序

1. **手机侧保持原厂 `boot_a`。** 当前手机已正常回到原厂 `6.6.118-android15-8-g0908354dac1b-ab16143355-4k`；不要再把已经交付的 memcomp 候选包刷入日常机。
2. **先单独验证无 memcomp 的严格基线。** 官方配置应保留 `CONFIG_ZSMALLOC=m`、`CONFIG_ZRAM=m`、`CONFIG_MEMCOMP` 未启用。对全部 431 个原厂模块逐个比对所需导出符号、CRC、`vermagic` 和依赖；基线不能在真机或可信的等价测试环境完成加载验证前，不再加 memcomp。
3. **修复 memcomp 与 zsmalloc/zram 的所有权边界，而非关一个警告。** 当前内建 memcomp 需要内建 zsmalloc，因此配套测试环境必须有意排除原厂 ramdisk 对 `zsmalloc.ko` 和依赖它的 `zram.ko` 的加载，并同步处理依赖它们的系统组件；这需要独立、可回滚的配套 `vendor_boot`/启动环境，不能仅改 `boot_a` 或强删模块符号。另一个方向是重构 memcomp，使其可作为外置模块使用原厂导出的 zsmalloc，同时保持内建 mm 挂接可安全注册/卸载；这不是改一个 `y/m` 就能完成，未经实现和验证不能当作成品。
4. **重新构建后重新做 ABI 审计和 QEMU 测试。** 确认配置、模块拓扑、符号 CRC 一致；再考虑下一次可恢复真机验证。下一次应保存完整日志，而不只依赖约 14 KB 的黑匣子截取，以确认 zsmalloc 冲突消失后是否还有后续故障。

## 对之前说法的修正

- 之前说“闪后无证据、可能 bootloader 拒收”已过时：黑匣子有两次候选内核实际执行至 `/init` 的日志。
- 之前把“厂商 `.ko` 可复用”说得过宽：是否可加载不仅看 `vermagic`，还取决于内建/外置所有权、导出与 CRC。纯基线保留原厂 `m` 拓扑只是起点，不等于全部兼容性已经证明。
- 之前把 QEMU 自测成功与真机可用性分得不够清楚：QEMU 只验证了测试内核和自建测试模块；真机暴露的是原厂 ramdisk 与新内核配置的集成冲突。
