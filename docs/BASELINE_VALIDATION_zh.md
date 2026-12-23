# 官方 ACK 6.6.118 干净基线验收记录

## 范围

- 手机：REDMI K90 Ultra / warsaw。只读使用既有备份，不刷机、不改备份、不改既有手机侧模块。
- 参考运行内核标识：`6.6.118-android15-8-g0908354dac1b-ab16143355-4k`。
- 本记录只验收 **不启用 MEMCOMP 的干净基线**；启用 MEMCOMP 后的独立构建与验证另记。

## 1. 精确官方 ACK 源码已取得

- 官方项目：`https://android.googlesource.com/kernel/common`。
- 完整提交：`0908354dac1b8a65a215da1ca0c9c78dcd83014f`；tree `be57ddd783b0fdd0670886e058d5e4f50823280c`；parent `a6a16c2570b259f917ddc3bbfadef7c64ee7e22c`。
- 官方 Gitiles 元数据：`official_commit_0908354.json`，SHA-256 `b07a991cbe280e1be2ccfdd74318bcf8a9dbE941740bf1e7ec7ff3f489c16ea4`（大小写不敏感）。
- 官方归档 `+archive/<full-sha>.tar.gz` 已完整下载；HTTP 200，附件名 `common-0908354dac1b8a65a215da1ca0c9c78dcd83014f.tar.gz`。
- 本地归档 `official_kernel_common_0908354.tar.gz`：238,393,682 字节，SHA-256 `fb948683955d106fe9535185f53f9e3cd46532433c7a8abdba5ca1c427f9dde4`。
- 归档完整性、成员和提取后的 `Makefile`（6.6.118）检查记录在 `official_validate_ack.log` / `official_ack_Makefile.txt` / `official_ack_members.txt`。这是官方 ACK 源码，不是第三方 xuanyuan 仓库的内核源码。

## 2. 小米官方 Warsaw 原厂配置材料

- 官方仓库 `MiCode/Xiaomi_Kernel_OpenSource`，分支 `warsaw-w-oss`，提交 `8a58b40360496c110c198d4f8b51a50edb3a3ccf`。
- 本地官方下载 `..\memcomp_k90u\warsaw-w-oss-official.zip`：286,902,333 字节，SHA-256 `64a020fed64f721ba8ae5f5fddf21a716638edbbab1980df0ef6503885079dcf`。
- 摘录在 `xiaomi_official_build_config/`；它包含真实的 `warsaw.bzl`、`build.config.msm.warsaw`、`build.config.msm.sun`、`build.config.msm.perf`、`gki_defconfig`、`consolidate.fragment`、`warsaw_perf.config`、`warsaw_consolidate.config`、`sun_perf.config` 等。
- 关键对齐证据：官方 `build.config.constants` 固定 `CLANG_VERSION=r510928`；手机 stock boot 的编译标识也是 `Android ... based on r510928 ... clang 18.0.0`。官方 `gki_defconfig` 给出 `LOCALVERSION="-4k"`、`MODVERSIONS=y`、`MODULE_SIG=y`、`ZRAM=m`、`KASAN=y`；`warsaw_perf.config` 给 `warsaw` 追加 `ZSMALLOC=m`、`MEMCG=y` 等。
- **版本边界**：公开分支树自身 `Makefile` 为 6.6.57，不是 6.6.118 的完整 OEM 工作树；不能把它冒充精确 6.6.118 源码。精确 6.6.118 源码来自上面的官方 ACK；配置以小米官方发布链作交叉校验，再用手机备份内嵌的完整最终配置作逐项验收。
- 未取得、也未声称取得小米内部签名私钥、完整内部构建服务器、或设备端专用源码。

## 3. 干净基线构建与配置一致性

- 独立源目录：从官方 ACK 归档提取，不覆盖、不混入旧 community `J-x-Z/Redmi-k90u-sm8750-Warsaw` 树，也不混入 MEMCOMP。
- 官方 Android clang `r510928`（`official_clang_r510928`），不是先前 Ubuntu clang 18.1.3。
- 官方 ACK 的 KMI/符号列表生成 build-input 白名单 `abi_symbollist.raw`；设置 `TRIM_UNUSED_KSYMS` 和 `UNUSED_KSYMS_WHITELIST="abi_symbollist.raw"`，避免旧测试构建仅有 189 个导出的问题。
- 最终 `config.clean_base.final` 与手机 stock 备份中提取的 `stock_kernel.config` 比较：**两边各 6185 个配置符号，差异 0**。比较包括未设置的 `# CONFIG_... is not set` 项。脚本 `compare_kernel_configs.py`。

### 基线工件

| 工件 | 大小 | SHA-256 |
|---|---:|---|
| `Image.clean_base.img` | 36,801,024 | `4e3ede1549a4ac3c226ab17b5db4325744fb4e646c9a4ef71887adbe9c614d2e` |
| `vmlinux.clean_base` | 178,127,008 | `bc92b5fd60f7edcc3e5bec26dc9e4569574bcd7fcb5e7c0ef7cf41ca274c072d` |
| `Module.symvers.clean_base` | 588,861 | `bc9f9f908599bf963c06dc65e819c42a498c4d498c416d8cf46c539416fe54b7` |
| `config.clean_base.final` | 211,882 | `9aa0063c296300a886fe13c23b95030212c61587d790424151f1baaa9aa5de9d` |

## 4. 原厂 431 个 vendor_boot 模块的 ABI/CRC 闭环

- 原始模块来自只读 `vendor_boot_a/b.img` 的第一阶段 ramdisk，未修改这些模块。
- `Module.symvers.clean_base` 有 9468 行，其中 9116 个 vmlinux 导出。
- 431 个原厂模块总计 **20,189 次导入**：
  - 17,203 次由新 vmlinux 导出并以相同 CRC 满足；
  - 2,977 次由其他原厂模块导出满足；
  - 9 次由原厂 GKI 伴生模块 `rfkill.ko`、`libarc4.ko` 满足；
  - 未解决 0；CRC mismatch 0。
- 431/431 模块满足闭环，0 个模块存在缺口或冲突。完整明细 `clean_kernel_abi_audit_preserve_stock.json`；核心结论：
  - `imports_kernel_crc_match=17203`
  - `imports_kernel_crc_mismatch=0`
  - `imports_unresolved=0`
  - `fully_satisfied_modules=431`
- 对 vmlinux 单独的审计显示 2757 个唯一所需内核符号全部匹配；另外 9 个由 GKI 伴生模块提供，不伪造为 vmlinux 直接导出。
- 仍必须在真机加载才能证明运行时行为；本审计是 ELF/符号/CRC 静态闭环加 QEMU 烟测，不是手机实机验收。

## 5. QEMU 运行时检查

- 废弃早期只基于 community 树、Ubuntu clang、189 个导出的兼容性假设。
- 干净基线 QEMU 最终成功记录：`qemu_vendor_smoke_clean_baseline_signed_chain.log`，SHA-256 `9d52b5d440f799001ddb564f4b3e7149854f4d6b1befebd7fe58125ff62a823d`。
- 该轮载入原厂 `zsmalloc.ko`、`zram.ko`，对 zram 做 4096 字节写入/读回 PASS；又载入本地测试签名密钥签出的重建 GKI 伴生 `rfkill.ko`、`libarc4.ko`，随后成功载入与原厂配套的 `cfg80211.ko`、`mac80211.ko`，形成实际依赖链。
- 结果：`failures=0 vendor_modules_loaded=PASS zram_io=PASS wireless_chain=PASS`；panic/oops 0。
- 签名边界：手机原厂 GKI 模块是 Google 密钥签名，本地开发内核不信任该签名；这不是模块 CRC/ABI 失败。QEMU 中测试的是 `zsmalloc/zram/cfg80211/mac80211` 等原厂模块与**本地测试密钥重建的伴生模块**的组合；没有把重签模块当原厂模块，也没有声称已在真机验证。

## 6. 尚不能声称的事

- 尚未刷入手机；没有可刷写包、没有禁用 AVB、没有写 backup 分区。
- 干净基线是官方 ACK + 官方配置证据 + 与 stock 配置逐项等同的独立重建，不等于小米内部签名 Release 镜像，也不能直接用于绕过验证启动。
- 下一步仅按已批准计划，在独立副本恢复 MEMCOMP，重新构建并审计新增差异；失败不触碰手机。
