# K90U / SM8750 内核与 memcomp：复核记录

日期：2026-12-22。以下结论均来自只读审计、离线构建或 QEMU；没有刷写手机，没有修改 `E:\ROM` 原始备份，没有提交 Git。

## 1. 先给结论

1. **此前的 QEMU 成果真实，但适用范围比“可供 K90U 使用”窄得多。**
   - 我们自己的 arm64 6.6 内核可以从源码构建并在 QEMU 启动。
   - KUnit/MTE 测试镜像的累计结果为 **473 pass / 0 fail / 11 skip / 484 total**；另一次不带 MTE 的运行是 472 pass / 0 fail / 12 skip。
   - 最终 production-config 重建镜像在 QEMU 的 25 次外部 selftest 循环中，25 次均为 **8 pass / 0 fail / 0 skip / 0 error**，未命中 panic/Oops/BUG/Call trace 文本。
   - 这些证明的是测试内核 + 随测试构建的模块/静态用户态程序；**不是 Redmi K90 Ultra 真机启动、电话/相机/驱动稳定性或性能的证明。**

2. **“431 个厂商驱动主要都在 vendor_boot 的 .ko 里”被原厂备份直接证实。**
   - 从原始 `vendor_boot_a.img` 提取 LZ4 vendor ramdisk、解开 SVR4 cpio，得到 431 个 `.ko`。
   - 其中确实有 `zram.ko`、`zsmalloc.ko`、`mi_memory.ko`、`mi_reclaim.ko`、`sched-walt.ko`、`msm_drm.ko` 等；不是必须把这些模块逐个重编才能保留硬件驱动。
   - 这不代表任何自编内核都能直接加载它们：还必须满足所需导出符号、CRC/KMI、配置及签名等兼容条件。

3. **备份中确实存在内核版本字串与厂商模块 vermagic 首段不同的现象。**
   - `boot_a/b` 与 `vendor_boot_a/b` 各自两份哈希一致。
   - `vendor_boot` 解出的 `zram.ko` 等 vermagic 首段是 `6.6.57-android15-8-gbe5655e9a6db-4k`；`boot` 内嵌 Linux version 是 `6.6.118-android15-8-g0908354dac1b-ab16143355-4k`。
   - 源码 `kernel/module/version.c:80-87` 的 `same_magic()` 在有 CRC 时跳过首段版本前缀，比较后面的 SMP/preempt/ABI 等内容。所以不能仅凭“模块写了 6.6.57”断言一定不能加载，也不能仅凭“新内核也叫 6.6.118”断言一定能加载。

4. **当前最终重建镜像不能把原厂模块兼容视为已通过；相反，已有强证据表明它不能直接上手机。**
   - 最终镜像：`E:\test\memcomp_k90u\evidence\Image_runtime_final.img`，36,018,688 字节，SHA-256 `ed6e717fb8a3c488c8988c4618ac211f836cb6f0eddf26fd0dfa16374d5377ab`。
   - `/root/k90u66_out/Module.symvers` 只有 **189** 个导出符号。
   - 全量审计 431 个原厂 `.ko`：**0 个模块的导入需求被全部满足**；20,189 次导入引用中，3,762 次在重建导出表中找到且 CRC 全部相同，另有 16,427 次所需的导出符号缺失；0 次 CRC 不一致。
   - 例：`zsmalloc.ko` 需 50 项，10 项匹配、40 项缺；`zram.ko` 需 242 项，37 项匹配、205 项缺。均不满足加载条件。
   - 这是比“有 7 条 BTF/CO-RE 警告”严重得多的可用性问题。**现有 Image 只能标记为 QEMU 验证/离线研究产物，不能刷入日常机。**

5. **缺导出的重要原因已经定位到构建闭环，而不只是未知的源码差异。**
   - 原厂提取配置和重建配置均有 `CONFIG_TRIM_UNUSED_KSYMS=y`、`CONFIG_UNUSED_KSYMS_WHITELIST="abi_symbollist.raw"`。
   - 原构建缺少该 ABI whitelist，临时用空文件绕过；同时主要为构建 `Image` 而没有把整套外部模块纳入同一次 modpost/链接闭环。裁剪机制因而不会保留全部厂商模块所需导出。
   - 已存在的匹配项 CRC 全部相同，是积极信号，但不能抵消缺失导出，也尚未证明全部 431 模块的类型/KMI/签名兼容。

证据：`E:\test\k90u_revalidation\vendor_crc_audit.json`；审计脚本 `E:\test\k90u_revalidation\audit_vendor_module_crc.py`；最终 QEMU 日志 `E:\test\memcomp_k90u\evidence\qemu_runtime_final.log`；KUnit/MTE 记录 `E:\test\memcomp_k90u\evidence\MTE_VALIDATION.md`。

## 2. cctv18/oppo_oplus_realme_sm8750 实际是什么

- 仓库定位是面向 OPPO/OnePlus/realme SM8750（含 MTK 变体）的自动构建/补丁集合，不是 Redmi K90 Ultra 的 BSP，也没有找到可执行内存压缩后端 **memcomp** 的实现。全源码归档搜索 `memcomp` 为零命中。
- 2026-12-22 读取的 `main` 为 `1f68e2c058416a79dcdc5f5052000d8b7d3e7d36`；GitHub API 显示无 Releases。无需登录即可下载完整源码归档做静态审计。
- `fastbuild_6.6.118.yml` 目标分支是 `oneplus/sm8750_b_16.0.0_oneplus_13_6.6.118`。流程下载 Clang18 工具链，移除 `android/abi_gki_protected_exports_*`，往 gki_defconfig 加 KernelSU/SUSFS、-O2、网络/zram 等选项，编 `Image` 后用 AnyKernel 打包。这是欧加 OKI 风格自定义构建，不是可直接当 K90U 原厂 Image 的产物。
- `local/builder_6.6.118.sh` 提到的 `oneplus/sm8750_v_16.0.0_oneplus_13_6.6.118` 在审计时该 fork 的分支列表里未找到；脚本可能是旧版本，不能照抄就算构建方案成立。我们未运行该脚本或制作其启动包。
- 有用的可借鉴项：6.6.118 的工具链/构建自动化、部分网络/调度/zram 补丁、AnyKernel 打包思路。不能直接移植的项：欧加专属电源/调度、非 GKI 风驰补丁、不同厂商配置与未知 ABI。
- 它不是 memcomp 的上游或 K90U 已验证移植。**结论：不能拿它替代我们的 memcomp 移植，也不能仅因同是 SM8750 就套其配置/补丁到 K90U。**

审计副本：`E:\test\k90u_revalidation\cctv18\oppo_oplus_realme_sm8750-1f68e2c058416a79dcdc5f5052000d8b7d3e7d36`。

## 3. memcomp 移植已做到哪里

- 工作树基于公开社区 K90U/SM8750 6.6.118 树（本身含 KernelSU/BORE-like 修改），不是原厂内部完整 BSP。
- 移植参考 nakixii 上游 Linux 6.12 RFC 与 `ltcdz5/memcomp` OKI 6.1 社区移植；做了 6.6 folio/rmap/PTE/THP 等适配。`mm/memcomp/fault.h` 中一处真实 mTHP 订单计算错误已修复并进入最终构建。
- 最终源码增量：`E:\test\memcomp_k90u\evidence\k90u_memcomp_port_final.patch`，5,812,419 字节。KUnit 测试基础设施也做了适配，但不等于各功能都已真机验证。
- KUnit 最终结果的可信表述：旧测试镜像 SHA-256 `ec60967cff8dffcb58a7e72194cc0a3a29923bbc06e9da8d8d09ca7639f9e806`，在 QEMU TCG `-M virt,mte=on -cpu max` 中 473/484 通过；剩余 11 skip 为 10 个当前 arm64 不可用的 soft-dirty/UFFD-WP swap 位路径和 1 个双 N_MEMORY 节点测试。不是全部功能无条件通过。
- production-config 最终镜像在 QEMU 的 selftest 覆盖 256 页 PAGEOUT/refault 字节完整、clean swap-cache eviction、dirty rewrite、带 memcomp PTE 的 swapoff、swap 优先级恢复；25 轮重复是顺序压力测试，不是并发证明/泄漏证明。

## 4. 下一步建议（尚未执行）

1. 停止把当前 `Image_runtime_final.img` 作为可上机版本传播；保持只读备份和已 Tested 的 KernelSU/Tuner 状态不动。
2. 先补齐真正的原厂基线：匹配原厂 6.6.118 build ID、defconfig/片段、ABI/whitelist、Clang18 r510928 和全部厂商模块构建闭环。公开可核验源和本地备份存在版本差，不能口头假定一致。
3. 在一致基线上重新做 memcomp；构建至少 `Image + 全部所需外部模块`，让 TRIM 保留厂商模块所需导出。逐个比对原厂 `zram/zsmalloc/mi_* /sched-*` 等模块的 `__versions` CRC，而不是只看 uname。
4. 在 QEMU 先测加载原厂模块和自编模块；手机只在有可恢复 fastboot/recovery、验证 AVB/签名和回退方案后做受控试验。不要在主力机无备份时刷试错 Image。
