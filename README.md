# K90U（warsaw）MEMCOMP：启动故障定位、私有分配器修复与真机实测归档

本仓库是 Redmi K90 Ultra（型号 M332BF、代号 `warsaw`、测试机 `e73188d5`）上移植 Linux MEMCOMP 的一次**研究原型与证据归档**。它记录了从官方源码获取、纯基线重建、431/606 原厂模块 ABI 审计、QEMU 验证，到真机首次候选启动失败、根据持久内核日志定位根因、修改内核并再次上机验证的完整经过。

> **范围与安全状态**：最终 B 镜像是给已解锁 BL 的测试机使用的原型。为了让 OEM 签名的原厂可导出模块与新内核共存，B 关闭了 `CONFIG_MODULE_SIG_PROTECT`；它仍保留模块版本/CRC 检查，但这不是量产安全配置，不作为日常主力内核推荐。仓库不含量产/Release 认证，也不含原厂签名私钥。仓库默认 Private；作者可自行决定是否公开。

## 结果速览（截至 2026-12-23 的报告截止时间）

| 项目 | 结果 |
|---|---|
| 首次真机失败根因 | 上一版把 MEMCOMP 所需的 zsmalloc 编入内核，并导出公共 `zs_compact` 等符号；原厂 `vendor_boot` 仍加载外置 `zsmalloc.ko`，真机日志报 `zsmalloc: exports duplicate symbol zs_compact (owned by kernel)`，随后 init 加载 `zsmalloc.ko` 失败。 |
| 修复思路 | 保留内建 MEMCOMP，但给它一份**不导出的私有 zsmalloc 实现** `memcomp_priv_zs_*`；公共 `CONFIG_ZSMALLOC=m`、`CONFIG_ZRAM=m` 恢复为与原厂一致。私有实例使用独立动态 CPU hotplug 状态，避免抢占原厂 `zsmalloc.ko` 使用的固定槽。 |
| 静态 ABI | 修复版对原厂 `vendor_boot` **431/431** 模块满足：20189 个导入引用全部有匹配 CRC（内核 17203、重建非冲突伴生模块 9、原厂模块互供 2977），gap/mismatch/conflict 为 0。另有运行态 606 模块快照的全量静态审计，unresolved 0、CRC mismatch 0。 |
| QEMU | 变体 B 的 `Image` 在 QEMU 中加载**未修改的原厂 DLKM**：zsmalloc、zram、rfkill、libarc4、cfg80211、mac80211 全部 rc=0，zram 4096 B 读写通过；纯 MEMCOMP 和“MEMCOMP + 原厂 zsmalloc/zram 同内核共存”各 25 次重复、每次自测 pass 8 / fail 0 / skip 0，共各 200 项通过。 |
| 真机启动 | 用户刷入 `boot_memcomp_repair2_B_unlocked_testkey.img` 后正常开机；只读确认运行 `6.6.118-4k #4`，KernelSU 3.0.0 root 可用，原厂 `zsmalloc/zram/rfkill/libarc4/cfg80211/mac80211` 与 `kernelsu/fgetpriority` 均为 Live，`/sys/kernel/mm/memcomp` 的 zstd/page 计数真实显著非零。 |
| 真机合成微基准 | 256 MiB 高可压文本：B 的 MEMCOMP 物理池增量 7,282,688 B，原厂 zram 9,433,088 B，本样本少约 **22.8%**；256 MiB 随机：都由原厂 zram 以约 256 MiB 存放，无内存收益；64 MiB 混合（随机/零页/文本）：两后端合计省约 **1.6%**。均为短时合成样本，**不是普遍应用收益或长期稳定性**。 |
| 最终恢复状态 | 报告截止时，原厂对照后只向 `boot_a` 写回同一 B 镜像，fastboot 发送/写入/重启均 `OKAY`；但截至 14:21:31 未枚举到设备，尚未从重启后系统再次确认上线。详见真机报告第 0 节。 |

## 推荐阅读顺序

1. [早期结论复核](docs/REVALIDATION_REPORT_zh.md)：旧 431 模块兼容统计为何必须区分内核提供者与原厂模块互供，旧候选为何不可直接刷。
2. [官方来源获取](docs/OFFICIAL_SOURCE_ACQUISITION_zh.md) 与 [官方无 MEMCOMP 基线](docs/BASELINE_VALIDATION_zh.md)：精确 Android ACK 来源、工具链、配置闭包，以及为什么不能拿旧 Xiaomi vendor fragments 覆盖 GKI core。
3. [官方基线上的 MEMCOMP QEMU 验证](docs/OFFICIAL_MEMCOMP_VALIDATION_zh.md)：纯 ACK + 原厂配置链后的移植与测试；注意这一阶段验证的是早期候选设计，尚未覆盖后来真机暴露的模块所有权问题。
4. [真机候选故障分析](docs/failures/candidate_boot_failure_analysis.md)：从只读 blackbox 持久日志提取两份候选内核日志，定位重复导出。
5. [修复工程记录](docs/REPAIR_NOTES_zh.md)：补丁、变体 A/B、静态/运行态 ABI 审计和 QEMU 结果。**该文件与交付清单是上真机前形成的快照**，其中“尚未真机启动/root 待确认”是当时状态。
6. [真机启动确认](docs/REAL_DEVICE_VERIFIED_zh.md)：#4 实际开机、root、模块链和 MEMCOMP 实时计数。
7. [真机合成微基准与原厂对照](docs/REAL_DEVICE_PROBE_REPORT_zh.md)：字节计数、读回完整性、温度/负载限制、恢复间隙。

## 最终测试产物

目录 [`deliverables/repair2_b`](deliverables/repair2_b) 保持原交付文件名不变；原 [`SHA256SUMS.txt`](deliverables/repair2_b/SHA256SUMS.txt) 是最终修复变体 B 的清单。

| 文件 | 大小 | SHA-256（原件） |
|---|---:|---|
| `Image.memcomp_repair2_B` | 36,477,440 B | `ee24faef9b8710d4aa8207155f2507ae64885633f9685f76ebe5a0824d031c80` |
| `vmlinux.repair2`（由 `.xz.part-00` + `.part-01` 恢复） | 178,088,872 B | `d85623a61198a281b52f2a83fe8b9e7a305da1490d463f044bf67b6d97ba60c1` |
| `boot_memcomp_repair2_B_unlocked_testkey.img` | 100,663,296 B | `53b3fc64a3695ddd164ade5ccd74fb446b0db6d68d63e06b4c5eeae960e1fc44` |
| `config.repair2` | 212,040 B | `be4faedaa247b5a8be3b13f0b32e33f09cb482c1f04ec7066c55e1d40f70ce12` |
| `Module.symvers.repair2` | 588,861 B | `bc9f9f908599bf963c06dc65e819c42a498c4d498c416d8cf46c539416fe54b7` |
| `build.repair2.log` | 7,559 B | `032e438c16a4c2196f6464fd46382bae41320ce9c114e47801ae092ea1933835` |
| `memcomp_private_allocator.patch` | 66,525 B | `e66e4d16e703166fcdc496ff6d92e819d9a128871aad2f327bbacb78bc8a0e69` |

- `avb_test_public_key.pem` 是对应自签测试 boot 的公钥；**私钥未上传**。该 boot 仅适用于已解锁且愿意承担测试风险的设备，不能当作厂商认证包。
- GitHub 普通单个文件上限 100 MiB，故未直接提交 178 MB 的 ELF；以 xz 分卷保存并在提交前解压验证还原 SHA-256 一致。仓库未使用 Git LFS。

恢复 vmlinux（Git Bash/WSL/Linux）：

```bash
cd deliverables/repair2_b
cat vmlinux.repair2.xz.part-00 vmlinux.repair2.xz.part-01 > vmlinux.repair2.xz
xz -t vmlinux.repair2.xz
xz -dc vmlinux.repair2.xz | sha256sum
# 应得到 d85623a61198a281b52f2a83fe8b9e7a305da1490d463f044bf67b6d97ba60c1
```

## 仓库结构

```text
docs/                       基线、移植、修复、真机报告；docs/failures 保存关键故障日志摘录
source/official/             官方来源工具、配置/白名单生成、审计脚本与 prior_semantic.diff
evidence/repair/             修复补丁生成器、配置、日志、ABI/回归门 JSON、initrd 与 QEMU 日志
evidence/official/           纯基线/OEM harness 的配置、导出符号、审计与构建日志
evidence/qemu/               纯净基线及 MEMCOMP 代表验证的原始日志
evidence/device/             真机 memprobe 源码/ARM64 程序、采集脚本、CSV 与六份原始探针日志
deliverables/repair2_b/      最终内核、boot 测试包、公钥、配置/日志、补丁、vmlinux.xz 分卷
```

## 源码层与可复现性边界

最终修复树不是从零写的完整内核独立仓库；上游 ACK 约 2.1 GiB，仓库保存实验补丁与可核验证据，而不重分发整棵上游树或厂商文件。

1. 上游来源：Android `kernel/common` 的精确提交 `0908354dac1b8a65a215da1ca0c9c78dcd83014f`（官方归档 SHA-256 `fb948683955d106fe9535185f53f9e3cd46532433c7a8abdba5ca1c427f9dde4`）。官方归档解压后的 tree 与提交 JSON 一致；工具链 Android Clang r510928（归档 SHA-256 `07f3b53c8cf2fd9693f74620ac926ca608105b31e5983a93a72688177d38c5d1`）。
2. 官方 Xiaomi/Warsaw 公开配置、GKI 配置和 KMI 清单用于对照、生成官方 whitelist 与确认基线闭包；旧公开分支的 6.6.57 构建配方**不**被冒充为手机 6.6.118 的完整内部构建配方。
3. [`prior_semantic.diff`](source/official/prior_semantic.diff) 是把先前验证过的 MEMCOMP 移植语义从换行污染中归一化后保留的叠加层；它不是仅含私人分配器修复的独立补丁。[`memcomp_private_allocator.patch`](deliverables/repair2_b/memcomp_private_allocator.patch) 才是本次在 MEMCOMP 工作树上修复 zsmalloc 所有权/热插拔冲突的补丁。
4. [`apply_private_allocator_fix.py`](deliverables/repair2_b/apply_private_allocator_fix.py)、`allocator_codegen.py` 与构建脚本是实际实验脚本，含原构建机的 `/root/...`、`/mnt/e/...` 路径；在别的机器重建需改路径并准备对应上游树、工具链、原厂配置和模块，不是一键发行包。此处归档的二进制/日志哈希均已校验，文档不把静态检查或其它内核 QEMU 通过扩大为真机/长期保证。

## 实测结论与限制摘要

- **文本样本**：B 用 MEMCOMP zstd，原厂用 zram lzo-rle；各 10/10 轮读回通过，校验和一致。物理池增量 B 7,282,688 B、原厂 9,433,088 B，少 2,150,400 B（22.796%）；压缩后字节少 2,949,652 B（33.10%）。该速度样本中 B 读回均值约 386 ms，原厂约 263 ms，但 B 在游戏后更热且背景负载不同，**不能当成公平性能基准或加速证明**。
- **随机样本**：两边各 10/10 轮完整，内存约 1:1 占满 256 MiB；B 的 MEMCOMP 不接管不可压页，原厂 zram 兜底。B 的 `MADV_PAGEOUT` 异步效果明显，部分轮次当时未实际落盘，不能把无缺页的 8–9 ms 读回算作压缩读速度。
- **混合样本**：各 2/2 轮通过；B 合并 MEMCOMP 池 860,160 B + zram 16,777,216 B = 17,637,376 B，对原厂 zram `mem_used` 17,924,096 B，省 286,720 B（1.60%）；压缩后合计省 2.06%。MEMCOMP 原始记账含零页，不能拿它当物理占用。
- **边界**：各模式是一次短时合成实验；数值受并发快照与温控/负载影响。606 模块静态 ABI 通过不等于所有 OEM 驱动已逐一动态验证。长期稳定性、功耗、充电/显示/相机等完整 HyperOS 路径未由本次微基准覆盖。B 关闭 `MODULE_SIG_PROTECT` 是明确的原型安全取舍。
- **恢复回滚**：原厂 `boot_a` 等备份保留在用户本机，未上传到本仓库。任何刷写仅应针对匹配的机型和槽位并保留恢复路径；详见修复记录末尾的边界说明。

## 许可与归属

内核兼容代码及其衍生补丁源于 Linux/Android 上游（GPL-2.0）；Android、Xiaomi、Redmi、HyperOS 等名称属于各自权利人。本仓库是个人研究归档，不代表 Android/AOSP、Google、小米或 Redmi 的发布、认证或背书。除上游 GPL-2.0 兼容部分外，仓库未另行指定开源许可证；如要公开再分发或商业使用，请先自行确认适用的许可与第三方权利。
