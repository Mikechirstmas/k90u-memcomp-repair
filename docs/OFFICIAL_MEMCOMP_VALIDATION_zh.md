# 官方 ACK 6.6.118 基线 → MEMCOMP 独立叠层：验证结果

日期：2026-12-23（北京时间）。目标设备：REDMI K90 Ultra / warsaw。

## 结论

这一阶段达到了**可审计的构建、ABI 静态闭环和 QEMU 运行时验证**：

1. 从 Google 官方 Android Googlesource 完整下载了精确提交 `0908354dac1b8a65a215da1ca0c9c78dcd83014f` 的 ACK 源码，并校验了归档、成员及 `Makefile` 版本 6.6.118。
2. 找到了小米官方 `MiCode/Xiaomi_Kernel_OpenSource` 的真实 Warsaw 构建配置链（不是第三方仓库），固定 Android clang `r510928`，与手机 stock boot 的编译器标识及关键配置一致。公开 OEM 树本身仍是 6.6.57；没有拿它冒充 6.6.118 内核源码。
3. 先构建了**不含 MEMCOMP** 的干净基线：最终配置与手机备份中提取的 stock 配置均有 6185 个配置符号，**差异 0**；原厂 431 个 vendor_boot 模块共 20,189 次导入全部满足，内核 CRC mismatch 0、 unresolved 0。
4. 然后才在独立副本恢复 MEMCOMP 层，用同一官方 ACK 源、官方小米配置来源、同一个官方 r510928 工具链重新生成配置并完整构建。最终相对 stock 只有 MEMCOMP/ ZSMALLOC/ ZRAM 相关的 15 项配置文本变化，未发现其他配置漂移。
5. 新内核中，原厂 431 个模块仍 **431/431 全部满足**，内核导出 CRC mismatch 0、unresolved 0。MEMCOMP 开启后 11 个 `zs_*` 导出从外置 `zsmalloc` 提供者变为 vmlinux 内建提供者，**11 个符号的 CRC 均保持不变**。
6. 新内核在 QEMU 中实际绑定 `memcomp: using zstd`，载入匹配的 virtio 传输模块，激活 `/dev/vda` swap；两轮独立启动各执行 25 次完整的带 disposable swap + swapoff 测试，**每轮 200 项 TAP 断言通过，0 fail / 0 skip / 0 error**，MCSTAT 实际观测到非零存储、压缩和池使用。

**这不是手机 Release 验证，也没有刷机。** 该 Image 是 QEMU 验证内核，不含可上锁手机的 AVB/厂商签名包装，未在手机运行。详见末尾边界。

## 1. 官方材料与版本边界

| 材料 | 官方来源 | 本地校验 |
|---|---|---|
| 精确 ACK 6.6.118 源码 | `android.googlesource.com/kernel/common`，完整 SHA `0908354dac1b8a65a215da1ca0c9c78dcd83014f`，tree `be57ddd783b0fdd0670886e058d5e4f50823280c` | `official_kernel_common_0908354.tar.gz`，238,393,682 B，SHA-256 `fb948683955d106fe9535185f53f9e3cd46532433c7a8abdba5ca1c427f9dde4` |
| Gitiles 提交元数据 | 同一官方仓库 `+/<full-sha>?format=JSON` | `official_commit_0908354.json`，SHA-256 `b07a991cbe280e1be2ccfdd74318bcf8a9dbe941740bf1e7ec7ff3f489c16ea4` |
| 小米官方 Warsaw 构建配置 | `MiCode/Xiaomi_Kernel_OpenSource` 的 `warsaw-w-oss`，提交 `8a58b40360496c110c198d4f8b51a50edb3a3ccf` | 官方下载 `warsaw-w-oss-official.zip`，286,902,333 B，SHA-256 `64a020fed64f721ba8ae5f5fddf21a716638edbbab1980df0ef6503885079dcf`；只读摘录在 `xiaomi_official_build_config/` |

- 小米配置链包含 `warsaw.bzl`、`build.config.msm.warsaw` → `sun` → `msm.perf/common`、`gki_defconfig`、`warsaw_perf.config`、`sun_perf.config` 等。
- `build.config.constants` 固定 `CLANG_VERSION=r510928`；stock boot 的实际编译器也标识 `Android ... based on r510928 ... clang 18.0.0`。官方配置选择 `perf` 路径时给出 `LOCALVERSION="-4k"`、`MODVERSIONS=y`、`MODULE_SIG=y`、`ZRAM=m/ZSMALLOC=m/MEMCG=y` 等，和 stock 提取配置一致。
- 公开小米树声明 6.6.57，并非内部 6.6.118 工作树。精确 6.6.118 C 源码采用官方 ACK 归档；小米官方材料用于构建规则/配置交叉校验；最终配置逐符号与备份内嵌 stock 配置对照。没有声称持有小米内部签名私钥或未发布的完整 OEM 6.6.118 源码包。

## 2. 干净基线：先证明不加 MEMCOMP 可用

官方 ACK 源码提取到独立目录 `/root/k90u_clean_base`（后经恢复副本验证完整），官方 Android clang r510928 位于 `/root/official_clang_r510928`。用官方 ACK 符号列表生成 `abi_symbollist.raw`，保留 `MODVERSIONS`、完整白名单导出，避免旧 community 测试内核仅 189 导出的问题。

| 工件（`E:\test\k90u_revalidation\`） | 字节 | SHA-256 |
|---|---:|---|
| `Image.clean_base.img` | 36,801,024 | `4e3ede1549a4ac3c226ab17b5db4325744fb4e646c9a4ef71887adbe9c614d2e` |
| `vmlinux.clean_base` | 178,127,008 | `bc92b5fd60f7edcc3e5bec26dc9e4569574bcd7fcb5e7c0ef7cf41ca274c072d` |
| `Module.symvers.clean_base` | 588,861 | `bc9f9f908599bf963c06dc65e819c42a498c4d498c416d8cf46c539416fe54b7` |
| `config.clean_base.final` | 211,882 | `9aa0063c296300a886fe13c23b95030212c61587d790424151f1baaa9aa5de9d` |

- 配置比较：`compare_kernel_configs.py stock_kernel.config config.clean_base.final` → **6185 symbols；6185 symbols；0 differences**。
- `Module.symvers` 9468 行，vmlinux 直接导出 9116 个；原厂 431 模块总计 20,189 次导入：17,203 次直接由新 vmlinux 的相同 CRC 满足，2,977 次由其他原厂模块满足，9 次由原厂 GKI 伴生 `rfkill/libarc4` 满足；0 未解决、0 CRC mismatch。
- QEMU 干净基线：载入原厂 `zsmalloc.ko/zram.ko`，4096 B zram 写读通过；用本地测试密钥签出的重建 GKI 伴生 `rfkill.ko/libarc4.ko` 启动后，原厂 `cfg80211.ko/mac80211.ko` 依赖链成功加载。记录 `qemu_vendor_smoke_clean_baseline_signed_chain.log`，SHA-256 `9d52b5d440f799001ddb564f4b3e7149854f4d6b1befebd7fe58125ff62a823d`。`failures=0 vendor_modules_loaded=PASS zram_io=PASS wireless_chain=PASS`。
- 基线通过后才在 `/root/k90u_prod_memcomp` 的独立副本恢复 MEMCOMP 语义层。详细基线报告 `BASELINE_VALIDATION_zh.md`。

## 3. 恢复 MEMCOMP 后的最终构建

- 源：上述官方 ACK 归档。语义叠层为 `official/prior_semantic.diff`（旧社区树验证过的 MEMCOMP 实现及测试；去除 CRLF 假差异，不带旧树其他无关改动）。
- 工具链：官方 Android clang r510928；`CONFIG_CC_VERSION_TEXT="Android (11368308, +pgo, +bolt, +lto, +mlgo, based on r510928) clang version 18.0.0 ..."`。
- 2026-12-23 01:01:06 +08:00 构建完成，`BUILD_RC=0`。编译诊断：`error:` 0，普通 `warning:` 0，`BTF: duplicate` 0；产出 94 个 `.ko`，导出表 9468 行。
- 最终关键选择：`CONFIG_MEMCOMP=y`、`CONFIG_MEMCOMP_DEFAULT_COMPRESSOR="zstd"`、`CONFIG_ZSMALLOC=y`、`CONFIG_CRYPTO_ZSTD=y`、`CONFIG_SWAP=y`、`CONFIG_ZRAM` 未设置、`CONFIG_ZSWAP` 未设置；`CONFIG_MEMCOMP_DEBUG_STATS`、`CONFIG_MEMCOMP_PROACTIVE_CONTROLLER` 未启用。保留 stock 的 `LOCALVERSION="-4k"`、`MODVERSIONS=y`、`MODULE_SIG=y/MODULE_SIG_PROTECT=y/MODULE_SIG_ALL=y`、`KASAN=y/KASAN_HW_TAGS=y`、`DEBUG_INFO_BTF=y` 等。
- 最终配置相对 stock：15 项文本差异，全部是设计所需：新增 MEMCOMP 四项（启用 y、zstd、两个关闭的调试/主动控制项）；`ZSMALLOC m→y`；`ZRAM m→未设置` 及七个仅依赖 ZRAM 的压缩算法/功能项消失。其他配置保持。可用 `compare_kernel_configs.py` 复核。

| 最终工件（`E:\test\k90u_revalidation\`） | 字节 | SHA-256 |
|---|---:|---|
| `Image.official_memcomp.img` | 37,067,264 | `d38883d19f36c83ac5b3d84542aa7a5985be780c026f7e0f70d0a9b79802fb6e` |
| `vmlinux.official_memcomp` | 178,682,976 | `804d5658b2658e701dbe771de1e60eed3249b5ba7db2a400e6ec3f7397526631` |
| `Module.symvers.official_memcomp` | 588,817 | `7d68f165aa47a9657367e2e35625414d9572254708e49fcacd473f2e33ac709f` |
| `vmlinux.symvers.official_memcomp` | 564,276 | `64478bfe568decac03c43039fc61208f1b5207ec0798dea4d9d950e058ced7f2` |
| `config.official_memcomp_final` | 211,730 | `9109754b265c9a33da46e46b84c3e82d069efbc85168ee86e786c0e5bf0fd481` |
| `build_official_memcomp.log` | 254,621 | `38229c33848a6bceffe9b4f81652d58a285300c23f8209286df8490dfc081a56` |

## 4. MEMCOMP 构建的原厂模块 ABI 审计

`audit_clean_kernel_abi.py /root/k90u_memcomp_official_out/Module.symvers official_memcomp_kernel_abi_audit.json`；结果文件 SHA-256 `ab9f9ff6824376df1b0fca77f1fc0e3185b0c9647a25f0db45e72dfcaa2187ce`。

| 审计项 | 结果 |
|---|---:|
| 原厂 vendor_boot `.ko` 扫描 | 431 |
| 导入总出现次数 | 20,189 |
| 新 vmlinux 相同 CRC 满足 | 17,218 |
| 新 vmlinux CRC mismatch | 0 |
| 新构建 GKI 伴生 rfkill/libarc4 满足 | 9 |
| 其他原厂模块满足 | 2,962 |
| unresolved | 0 |
| 全部导入闭环的模块 | **431 / 431** |
| 有缺口或冲突的模块 | **0** |

冻结的 2766 个所需内核符号中，2757 个由 vmlinux 直接导出并匹配 CRC；余下 9 个为 `rfkill_*`、`arc4_*`，由伴生模块提供。与干净基线相比，导出名称集合不变、行数同为 9468；仅 11 个 `zs_*` 符号提供者从 `mm/zsmalloc` 改为 `vmlinux`，其 CRC 全部保持原值。运行 `compare_symvers_added.py` 可复核，这表明恢复 MEMCOMP 没造成已知内核 ABI 破坏。

这一步是全量 ELF 导入/导出/CRC 静态审计，不是声称已在手机运行全部 431 个模块。

## 5. QEMU 运行时验证（两轮独立启动）

### 环境与签名处理

- QEMU TCG `virt/cortex-a57`，2 vCPU，2 GiB 访存；`/dev/vda` 是新建的 256 MiB **虚拟 guest 磁盘**，`mkswap` 只写该隔离镜像，测试每次允许 swapon/swapoff，不触碰主机 swap、手机或备份。
- 使用已审阅的静态用户态测试程序 `/init` 与 `/memcomp_selftest`（`--swap-device /dev/vda --allow-swapoff --swapon-flags 0`）。新构建的四个 virtio transport 模块原输出未自动附带嵌入签名；首次直接运行出现 `finit_module ... Permission denied`，测试程序退回无 active swap 默认模式（3 pass/5 skip），该次只保留为诊断，**不算通过**。
- 修正方式：用本次官方构建目录内自动生成的成对测试私钥/证书 `certs/signing_key.pem` / `signing_key.x509` 和内核 `scripts/sign-file`，仅对 `/root/k90u_memcomp_official_out/qemu_test_signed/` 中四份模块**副本**签名，再装入 QEMU initrd。它们不是原厂模块，也不是手机可安装签名。最终 initrd `official_memcomp_initrd.cpio.gz` 1,243,471 B，SHA-256 `dabcc9f7709d4936a041cf9033429ae0cad6866a7730e70e214ada8f13fccf2e`。
- 最终成功日志内 `module loaded` / swapon 成功 / `running memcomp_selftest 25 repetitions (disposable swap device + swapoff)`，无 Permission denied、无 CRC mismatch、无 Unknown symbol、无 module verification failed，无 panic/oops/BUG/WARNING/Call trace。

### 两轮结果

| 指标 | Run 1 | Run 2 独立重启 |
|---|---|---:|
| 日志（`E:\test\k90u_revalidation\`） | `qemu_official_memcomp_signed.log` | `qemu_official_memcomp_signed_repeat.log` |
| 日志 SHA-256 | `c74fcef49b0e85eda19e8b9ebc52e913030d0ec4fc8d52cc2347a8c7b183b736` | `4167871ea34e3c6b323226bee479cef798cedf5c07b75aa832cc41df28125c64` |
| QEMU 退出 | 0 | 0 |
| 内核实际 banner | `Linux version 6.6.118-4k ... Android ... r510928 ... clang 18.0.0 ... LLD 18.0.0 ... #1 SMP PREEMPT Wed Dec 23 01:00:33 CST 2026` | 同一 Image |
| zstd 绑定 | `memcomp: using zstd` | `memcomp: using zstd` |
| 每次测试的 swap | `Adding 262140k swap on /dev/vda`；25 次进程成功退出并 swapoff | 同 |
| TAP pass / fail / skip / error | 每轮 25× `pass:8 fail:0 skip:0 error:0`，共 200 通过 | 共 200 通过 |
| 测试进程 `status/exited/code` | 25/25 都是 `0/1/0` | 25/25 都是 `0/1/0` |
| 非零退出迭代 | 0 | 0 |
| MCSTAT 采样 | 15,000 | 15,000 |
| MCSTAT 非零样本 | 6,360 | 6,617 |
| MCSTAT 状态转换样本 | 4,171 | 4,367 |
| MCSTAT `max_stored` | 1,048,576 | 1,048,576 |
| MCSTAT `max_compressed` | 21,504 | 21,504 |
| MCSTAT `max_pool` | 24,576 | 24,576 |

非零统计、多次状态转换和实际经历 swapon/swapoff 的完整断言排除了“仅内核打印 using zstd、实际没压缩”的假阳性。

## 6. 对旧结论的最终修正

- 旧 community Warsaw 工作树上的 MEMCOMP QEMU/自测结果仍是该历史树内部有效的开发证据，但不能当作官方 stock 或手机 vendor 模块兼容证明。
- 旧运行时内核 `ed6e…` 的导出审计只有 189 行、对原厂模块有大量缺失，根因方向为未正确恢复官方 KMI/导出白名单及工具链/源差异；不是“安卓厂商驱动都在 vmlinux 里”。431 个外置模块已从真实 vendor_boot ramdisk 提取并审计。
- `vermagic` 第一段 6.6.57 与 6.6.118 不同不等于必然不能加载；内核 `same_magic` 比较版本后字段/CRC。兼容性必须用真实符号导出/导入/CRC/配置验证；本次官方基线做到 431/431 静态闭环和代表链 QEMU 烟测，但仍不替代真机测试。
- `cctv18/oppo_oplus_realme_sm8750` 是欧加真 SM8750/6.6 自动移植构建参考，实际为 OKI/厂商 fork 的构建脚本、补丁和 AnyKernel 打包，不是小米官方 Warsaw 源，也没有 MEMCOMP；未用作本次原厂基线或刷机材料。

## 7. 交付边界与下一道门槛

- 手机没有任何写入；既有备份和旧手机侧模块未改动。构建环境的只读原始 ext4 发生 journal/reflink 故障后，使用只读挂载+`e2fsck`修复副本，注册为 `UbuntuK90U` 并成功完成编译；旧发行版注册仍不可用，恢复副本 `E:\wsl_recovery\ubuntu-k90u-recovered.vhdx` 保留。该环境插曲不改核验数据。
- 目前交付是官方 ACK 源派生、带完整构建/配置/ABI/QEMU 证据的验证内核与补丁来源，不是可上锁手机的 Release boot 镜像。真机阶段仍需匹配的 boot/vendor_boot 打包、OEM/AVB 认证链与可恢复通道，并在独立风险步骤中取得实际开机和各 vendor 模块加载证据；本次没有也不能声称这些已完成。
