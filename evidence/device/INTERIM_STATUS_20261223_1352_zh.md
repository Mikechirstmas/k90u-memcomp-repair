# K90U 真机稳定性与收益验收：中间状态（未结案）

采样时间：2026-12-23 13:52（Asia/Shanghai）。本报告区分已取得证据与尚未取得的真机数据；不把离线采样行当成稳定运行证据，也不把 QEMU/合成负载当成真实收益。

## 1. 真机：当前不可观测，验收尚未开始

- `adb devices -l` 为空；重启本机 adb server 后仍为空。
- 当前 Windows 的 USB PnP 中未发现匹配的手机/ADB/MTP 设备。因此目前至少是 USB 层面不可见，不能仅凭这个现象区分拔线、关机、重启/卡住或硬件问题。
- 最后已知状态是**修复版 B 曾在真机正常启动并完成接口、负载及 RTS 空载网络测试**；这些既有结果保留，但**不等于** 24 小时稳定性通过。断开的具体时刻和重启原因没有连续遥测，不能补写。
- 13:44 起第一轮采集 25 条全部 `adb_ok=0`，已收尾；13:49 起新采集器持续运行。离线行只记录“ADB 不可用”，内存、uptime、内核日志字段为空。
- 24 小时只读采集器：`collect_telemetry.ps1`，每 10 s 取样；恢复连接后自动采集。累计 vmstat（直接/kswapd 扫描回收、主缺页、OOM kill）、kernel release、uptime、MemAvailable、memcomp/zram 实时计数、温升/电池及周期性 dmesg/crash log。失联事件单独记录；不写手机。
- **待办**：恢复 USB/供电连接并保持同一修复版 B 运行。若是重新开机，先核对三次采样 uptime 是否递增（不凭一次读数下结论）。

## 2. 已完成的离线工程化

### 2.1 构建与 ABI 回归

- 全新输出目录使用 `configure_profile.sh B` 从验过的原厂配置生成 profile B：`MEMCOMP=y`、`ZSMALLOC=m`、`ZRAM=m`、公共 11 个 `zs_*` API 仍由外置公共 zsmalloc 导出，只有 `MODULE_SIG_PROTECT` 相对 A 关闭；构建成功（官方 Clang r510928，耗时约 3 min 36 s，RC=0，96 个 `.ko`）。
- 新构建的 `Module.symvers` 仍精确等于干净基线，`vmlinux.symvers` 也一致；Image 文件哈希与先前的 B 不同（嵌入构建时间等），所以**可复现的是配置、接口与验证结果，不宣称整镜像逐字节可复现**。
- `regression_gate.py` 对新构建 B：**31/31 PASS**。它验证固定源哈希、公共模块仍导出恰好 11 个标准 API、私有对象无公共导出/无全局数据泄漏、私有热插拔使用动态槽，MEMCOMP 仅依赖预期 10 个私有符号、无额外公共 KMI、431 原厂模块审计计数及编译诊断零异常。
- 证据：`repair/regression_gate_fresh_B.json`、`repair/build.repair2.log`、`repair/allocator_pinning.json`、`repair/allocator_codegen.py`（check 模式不改源码）。

### 2.2 真机测量工具已自检，但尚未在手机上运行

- 静态 aarch64 `memprobe`：按模式写入匿名内存 → `MADV_PAGEOUT` → 校验读回的全部页抽样哈希，输出页错误、期间 meminfo/memcomp 计数。模式为 zero/text/random/mixed，均为**合成负载**。
- 在一次性 QEMU（修复版 B）中自检：64 MiB mixed 两轮读回校验成功，`PAGEOUT rc=0` 后 MEMCOMP 计数从 0 变为 `[50331648, 745472, 917504]`，读取后归零。只说明工具能驱动内核路径及发现不一致，**这些 TCG 数值不是手机稳定性或性能结果**。
- `analyze_telemetry.py` 已用当前全离线 CSV 自检：正确报告 `live=0`，不生成内存收益指标。

## 3. 收益量化口径（待真实数据）

- 原厂 zram：记录 `orig_data_bytes / compr_data_bytes / mem_used_bytes`，同时看 `/proc/swaps` 已用交换和 `/proc/meminfo` SwapFree、MemAvailable；不能只看压缩率。
- MEMCOMP：记录 raw stored（不包含零页）、compressed bytes、pool bytes；如启用预分配还需加上其占用的常驻内存，不能只报压缩后字节数。
- 有价值的是同设备、同温度/电量范围、同使用轨迹下的**可用内存余量、实际回收量、压缩/解压 CPU 与耗时、应用重载/卡顿、回收失败/抖动**，不是挑选一个好看的压缩比。
- 原厂对照需要一次可回滚的 A/B 重启切换和冷热窗平衡；在手机重新可见前无法执行。仅采集 B 不足以测量“相对原厂的收益”，只能用此前原厂快照作非同期背景，不能冒充实测 A/B。
- 原计划后续在真机空闲释放内存后运行 memprobe（小规模先行并监测温度/OOM/失联），再逐步提升，保留每轮原始输出；合成值单列，不外推为整机收益。

## 4. 当前状态

- 源码修复、可回滚实验版 B 镜像、静态门禁均已验证；未发现新的静态回归。
- **手机当前未连接到本机，真机 24h 验收、真实收益量化均未完成。** 采集器保留运行；设备恢复后继续。
- 未修改原厂备份，未把私有分配器替代原厂 zsmalloc，未声称已达到长期稳定或可发布。
