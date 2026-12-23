# K90 Ultra：官方 ACK 6.6.118 源码与原厂配置获取记录

记录时间：2026-12-22（Asia/Shanghai）。本轮只下载、校验和留存证据；没有编译、移植 memcomp、修改手机或刷机。

## 1. 精确 ACK 6.6.118：已从 Android 官方 Gitiles 取得并校验

- 官方项目：`https://android.googlesource.com/kernel/common`
- 完整提交：`0908354dac1b8a65a215da1ca0c9c78dcd83014f`
- 官方提交元数据：`official_commit_0908354.json`，SHA-256 `B07A991CBE280E1BE2CCFDD74318BCF8A9DBE941740BF1E7EC7FF3F489C16EA4`
- 元数据中的 tree：`be57ddd783b0fdd0670886e058d5e4f50823280c`
- 归档 URL：`https://android.googlesource.com/kernel/common/+archive/0908354dac1b8a65a215da1ca0c9c78dcd83014f.tar.gz`
- 下载响应：HTTP 200，压缩归档完整大小 **238,393,682 bytes**；curl 退出码 0。
- 压缩归档：`official_kernel_common_0908354.tar.gz`
- 归档 SHA-256：`FB948683955D106FE9535185F53F9E3CD46532433C7A8ABDBA5CA1C427F9DDE4`
- 响应头证据：`official_archive_headers.txt`，SHA-256 `4B53892315925DB2EC9DD661F5569A21A3DD3B60B3D4FC538716556A3866B01D`
- 完整性：WSL `gzip -t` 返回 0；`tar -tzf` 返回 0，列出 **87,683** 个成员，清单见 `official_ack_members.txt`。
- 隔离解压：`/home/hao/k90u_ack_0908354`（WSL ext4），约 1.5 GB，**82,268 个普通文件 + 63 个符号链接**，合计 82,331 个文件条目。
- 内容校验：对全新解压目录仅初始化本地 Git 索引，强制纳入归档中所有文件（包括上游跟踪但匹配 `.gitignore` 的文件），`git write-tree` 得到
  `be57ddd783b0fdd0670886e058d5e4f50823280c`，与官方提交元数据的 tree 完全一致。这是内容树校验，不是新增提交。
- 解压树根 `Makefile`：`VERSION = 6`、`PATCHLEVEL = 6`、`SUBLEVEL = 118`、`NAME = Pinguïn Aangedreven`。留档 `official_ack_Makefile.txt`，SHA-256 `d7d3a0c343cc6bd72614d0b04b0769b0f48984f8ecbd3c7eb4303c4675091f66`。
- 解压树 `kernel/module/version.c` SHA-256：`59e095d2e241f81f9148ace8e62a557376ec74f904a349f27aa1504737165ac0`；ACK 自带 `arch/arm64/configs/gki_defconfig` SHA-256：`92a9642f4a3524ac6b5ae1e8318cf5eece81212c419154fbc74b009730fc8e9a`。

结论：精确到提交的官方 ACK 6.6.118 源码已实际取得，归档完整性、版本号及 Git tree 内容均独立通过。

## 2. 小米官方 Warsaw 配置：已定位并摘录原厂公开配置链

- 官方仓库：`MiCode/Xiaomi_Kernel_OpenSource`，官方分支 `warsaw-w-oss`，提交 `8a58b40360496c110c198d4f8b51a50edb3a3ccf`。
- 已下载官方归档：`E:\test\memcomp_k90u\warsaw-w-oss-official.zip`，286,902,333 bytes，SHA-256 `64A020FED64F721BA8AE5F5FDDF21A716638EDBBAB1980DF0EF6503885079DCF`。
- 归档含 83,329 个条目及真正的 Warsaw 配置链；摘录保存于 `xiaomi_official_build_config\`、`xiaomi_official_warsaw_config\`，存档清单 `xiaomi_official_zip_inventory.txt`。
- 关键原件：`arch/arm64/configs/gki_defconfig`、`arch/arm64/configs/consolidate.fragment`、`arch/arm64/configs/vendor/warsaw_perf.config`、`.../warsaw_consolidate.config`、`.../sun_perf.config`、`.../sun_consolidate.config`、`build.config.constants`、`build.config.common`、`build.config.aarch64`、`build.config.msm.common`、`build.config.msm.perf`、`build.config.msm.sun`、`build.config.msm.warsaw`、`sun.bzl`、`warsaw.bzl`、`xiaomi_sm8750_common.bzl`、模块清单。
- `build.config.msm.warsaw` 引用 `msm-kernel/build.config.msm.sun`；该文件再继承 ARM64/MSM common 配置及 `.perf`，后者定义 `perf` 构建使用 `gki_defconfig` 加 vendor fragments，KMI generation 8、Clang r510928。归档是 repo 同步的扁平布局，引用中的 `msm-kernel/` 等项目路径映射不代表文件缺失。
- 原厂 gki 配置和 phone 提取配置均见 `CONFIG_LOCALVERSION="-4k"`、`CONFIG_MODVERSIONS=y`、`CONFIG_MODULE_SIG=y`；gki 原件有 `CONFIG_ZRAM=m`、KASAN 等，warsaw perf 原文有 `CONFIG_ZRAM=m`、`CONFIG_ZSMALLOC=m`、`CONFIG_MEMCG=y`。手机内核 banner 的 Android Clang `r510928` 与官方 `build.config.constants` 一致。这是官方配置链适用于此设备谱系的有力交叉证据。

### 必须保留的证据边界

Android 侧取得的是精确 `6.6.118` ACK 提交；小米公开 Warsaw 分支的根 `Makefile` 仍是 `6.6.57`，并未发现公开的根树版本为 `6.6.118` 的 Warsaw 分支。小米归档确实提供了官方构建脚本与配置原件（不是从手机 `.config` 猜写的 fragments），但还没有独立证据证明手机当前那一次 `6.6.118` 构建使用的每个配置字节与此公开分支原件完全相同。不得把公开官方配置的存在说成已还原该次私有机的逐字节构建配方，也不得把 ACK 6.6.118 树说成小米完整 BSP 源码。

## 3. 当前状态

两项官方来源已经实际拿到并校验；没有继续使用非官方来源冒充，也没有走“公开 6.6.57 整树直接当 6.6.118”的退路。官方 ACK 树保持原始内容；此前社区树编译出的 `Image` 及 QEMU 结果仍是历史测试产物，不因本轮来源进展而变成可刷写版本。本记录不构成 ABI 兼容或真机可启动结论。
