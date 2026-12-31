# DeathAdderV3WiredFirmwareTools 炼狱蝰蛇 V3 有线版固件解放工具箱

> **2026-12-30 · 离线校验 / Offline only** · [本批文件与验证范围](OFFLINE.md) · [SHA-256](SHA256SUMS_OFFLINE.txt) · [JSON](offline-bundle.json)
> 未做真机刷写、掉电或恢复验收。仓库不分发厂商二进制。 / No device or recovery test; no vendor binaries.

> DeathAdderV3WiredFirmwareTools — Razer DeathAdder V3 Wired Firmware Unlock Toolkit

## 1. 仓库定位与硬件范围 / Overview & Hardware Scope

- **适用型号 / Supported Models**: Razer DeathAdder V3 Wired（炼狱蝰蛇 V3 有线版，USB 0x00B2） / Razer DeathAdder V3 Wired (USB 0x00B2)
- **光学传感器 / Optical Sensor**: Focus Pro 30K (PAW3950)
- **官方基线固件 / Stock Base Firmware**: v1.02.00_r1
- **配套仓库 / Companion Repo**: https://github.com/qimosakuyu/RazerConfig
- **开源协议 / License**: 自定义非商用与实质二次开发协议（可自用/改 UI/优化底层，严禁商用与原样搬运换皮，详见 LICENSE） / Non-Commercial & Substantive Derivative License (see LICENSE)

## 2. 功能详解（源码寄存器候选与验证边界 / Source Candidates & Evidence Boundary）

> **证据边界 / Evidence boundary**：以下功能描述仅反映源码与离线寄存器映射的设计意图；不证明实体设备已接受、功能已生效或性能已改善。所有真机刷写、读回、断电与恢复行为均为 `NOT VERIFIED`。


### 2.1 本仓库源码候选能力与 RAM 重放路径（炼狱蝰蛇 V3 有线版 · 00B2 · PAW3950 · v1.03.00）
- **源码候选能力**：离线分析显示存在启动阶段的传感器寄存器修改与 0B:86 RAM 槽位候选路径；20,000 FPS、Motion Sync 状态、USB 挂起/唤醒重放及实体设备效果均未完成真机验证。
- **配套驱动源码路径**：RazerConfig 包含 `DEV_SPI_ALLOW` 设备分支；本型号识别、命令接受与硬件功能效果尚未完成真机验证。
- **静态分析边界**：源码包含 0B:86 op=1/2/3/4 与 RAM 槽位重放候选路径；离线字节对照不能证明实体设备会重放。回滚候选的离线代码段匹配不等于真机可降级恢复。
- **证据边界（RAM 候选）**：源码设计意图是在 RAM 中保存若干参数；USB 挂起/唤醒、DPI/回报率切换及断电后的实际状态均未完成真机验证，不作自动保持承诺。
- **English**: Source contains a candidate `0B:86` SPI path and RAM replay logic. Device acceptance, actual polling rate, Motion Sync state, wake replay, and power-cycle behavior are **NOT VERIFIED**.

### 2.2 传感器扫描帧率预设 / PAW3950 Sensor FPS Presets（`07:42` + `06:53` + `06:62`，共 8 档）
- **源码候选档位映射**：离线源码列出以下 PAW3950 帧率寄存器候选；本仓 v1.03.00 是否默认设置任何帧率、设备是否接受写入及 RazerConfig 是否可切换均未验证：
  1. **20,000 FPS 目标值候选**（`0x11, 0x01, 0x01`）：源码映射目标寄存器值；实际采集帧率、动态降频、延迟及功耗均未实测。
  2. **13,000 FPS 标签候选**（`0x1A, 0x01, 0x01`）：仅为源码映射标签；实际采样率、跟手度及功耗均未测量。
  3. **动态字段候选**（`0x28, 0x03, 0x02`）：设备是否按手速动态变频及其策略均未验证。
  4. **Factory-high 字段候选**（`0x14, 0x01, 0x01`）：仅为静态映射；与原厂参数是否一致及实际效果均未验证。
  5. **运行时模式表候选 4 档**：源码列出以下四组值；是否与零售原厂模式一致、设备是否执行及各模式行为均未验证：固件高帧（`0x14, 0x02, 0x02`）、固件高 CPI（`0x25, 0x01, 0x01`）、固件模式 2（`0x28, 0x01, 0x01`）、固件低功耗（`0x28, 0x02, 0x01`）。
- **使用建议**：目前没有真机采样率、延迟、功耗或游戏体验数据，因此不推荐选择任何候选档位。
- **English**: Source maps eight candidate PAW3950 register triplets (`07:42`, `06:53`, `06:62`). Labels such as 20,000/13,000 FPS, Dynamic, and stock runtime modes are source-level interpretations only; actual capture rate, device acceptance, switching, latency, and power impact are **NOT VERIFIED**.

### 2.3 硬件移动同步 / Motion Sync（`0D:48` bit0，开 / 关）
- **开关字段候选（ON）**：源码请求设置 `0D:48` bit0；设备是否接受、采样是否对齐轮询节拍、抖动与轨迹变化均未测量。
- **关闭字段候选（OFF）**：源码映射关闭值；实际采样节奏、延迟差异及设备端默认状态均未验证。
- **参数说明**：0.06/0.125ms 与 0.5/1.0ms 仅为理想相位模型估算，不是设备端或端到端测量；同步效果与延迟变化均未实测，不提供开启/关闭建议。
- **English**: Requests SPI sampling alignment to USB SOF / 2.4GHz RF polling (`0D:48` bit0). Device behavior, jitter, and end-to-end latency are **NOT VERIFIED**; half-period values are theoretical estimates.

### 2.4 动态降频抑制 / CPI Downshift Disable（`05:44` bit6，默认 / 关闭）
- **默认值候选（`0x00`）**：源码将该值映射为默认状态；设备端是否启用动态降频及功耗行为均未验证。
- **关闭降频字段候选（`0x40`）**：源码映射 bit6 值；低速降频行为、灵敏度变化与功耗影响均未实测。静态分析显示某原厂样本字段为 `05:44=0x45`，该值不能外推为所有设备/固件版本的运行状态；RMW 写入边界须以驱动源码和设备识别为准。
- **English**: Source maps a candidate PAW3950 `05:44` bit6 value (`0x00` / `0x40`). Device acceptance, downshift behavior, sensitivity, and power impact are **NOT VERIFIED**.

### 2.5 落地响应 / Landing Response（`0C:4D` + `18:54`，共 4 档）
- **源码候选值**:
  1. **6.25 ms 标签候选（Raw）**（`0x02 / 0x02`）：6.25 ms 仅为源码/参数标签；实际恢复时间、位移丢失与轨迹均未测量。
  2. **12.5 ms 标签候选（Balanced）**（`0x04 / 0x04`）：12.5 ms 仅为源码/参数标签；实际恢复时间与抖动行为均未测量。
  3. **450 ms 标签候选（Stock）**（`0x90 / 0x90`）：450 ms 仅为源码/参数标签；与零售原厂默认值是否一致及实际恢复行为均未验证。
  4. **固件高 CPI 字段候选**（`0x10 / 0x10`）：源码将其关联至高 CPI 模式；设备端关联及响应行为均未验证。
- **参数说明**：这些值仅为源码候选映射；落地恢复时间、首段位移、抖动与游戏体验均未实测，不提供游戏场景推荐。
- **English**: Source maps four candidate landing-response pairs at `0C:4D` and `18:54`. The 6.25/12.5/450 ms labels are not hardware timing measurements; actual tracking recovery and device behavior are **NOT VERIFIED**.

### 2.6 静止微动死区 / Static Deadzone（`06:6B` bit0..5，共 3 档）
- **源码候选值**:
  1. **Raw 候选**（`0x00`）：源码选择关闭死区候选；实际阈值、静止漂移与微调响应均未实测。
  2. **轻度字段候选**（`0x20`）：滤波阈值、与原厂默认值的一致性及实际效果均未测量。
  3. **强防震字段候选**（`0x3F`）：阈值与桌面振动抑制效果未测量，不作场景推荐。
- **参数说明**：Raw/Stock/Steady 为源码候选标签；静止阈值、漂移与微调响应均未实测，不提供档位推荐。
- **English**: Source maps three candidate values for `06:6B`. Device acceptance, deadzone thresholds, jitter suppression, and tracking effects are **NOT VERIFIED**.

### 2.7 高 DPI 平滑（波纹控制） / High-DPI Smoothing & Ripple Control（`0D:4F` mask `0x83`，共 4 档）
- **源码候选值**:
  1. **Raw 候选**（`0x00`）：源码选择关闭平滑候选；滤波路径、端到端延迟及不同 DPI 下的轨迹均未测量。
  2. **轻度字段候选**（`0x80`）：与零售原厂默认值的一致性及滤波效果均未验证。
  3. **中度字段候选**（`0x81`）：滤波强度、噪点抑制与延迟效果均未测量。
  4. **重度字段候选**（`0x82`）：滤波行为、抖动变化及多帧延迟均未测量，不作 DPI/游戏场景推荐。
- **大白话说明**：源码映射 Raw/Light/Medium/Heavy 四组候选值；不同 DPI 下的滤波行为、抖动变化和端到端延迟均未实测，不提供档位或游戏场景推荐。
- **English**: Source maps four candidate `0D:4F` values (`0x00`, `0x80`, `0x81`, `0x82`). Hardware acceptance, filtering behavior, and latency effects are **NOT VERIFIED**.

### 2.8 直线修正 / Angle Snapping（`00:56`，开 `0x0D` / 关 `0x00`）
- **开启字段候选（ON，`0x0D`）**：源码映射角度修正值；实体设备是否执行预测滤波、轨迹变化及竞技影响均未测量。
- **关了有什么用（OFF，`0x00`）**: 选择源码映射的未启用值；是否获得未经滤波的实体轨迹、是否存在其他固件处理均未测量，不作“100% 原始轨迹”承诺。
- **English**: Source maps candidate angle-snapping values at `00:56` (`0x0D` / `0x00`). Device acceptance and tracking effects are **NOT VERIFIED**.

### 2.9 禁用传感器休眠 / Disable Sensor Rest Mode（`00:40` bit7，开 / 关）
- **开了有什么用（ON）**: 源码请求设置传感器 `00:40` bit7；实体设备是否接受、Rest 状态变化及首帧唤醒延迟均未验证。
- **关闭字段候选（OFF）**：源码映射原厂默认值候选；实际 Rest 状态、唤醒条件与设备端默认状态均未验证。
- **大白话体感**: 该选项旨在请求改变传感器 Run/Rest 状态；首帧唤醒延迟是否变化尚未测量，不作“彻底杜绝”承诺或使用推荐。
- **English**: Requests a change to `00:40` bit7. Device acceptance, Rest-state transitions, and first-frame wake latency are **NOT VERIFIED**.

## 3. 离线构建与验证边界 / Offline Build & Validation Boundary

> **仅限离线研究 / Offline research only**：本仓库没有独立真机刷写、功能读回、20K 帧率、Motion Sync、RAM 重放、断电或官方恢复验收。生成的 Unlock/Rollback 文件均为离线研究候选，不是经验证的设备更新器。
> **不要运行候选 EXE，不要连接设备刷写、降级或恢复，不要执行 USB/HID 写操作。**
> Do not run generated candidates or use them to flash, downgrade, recover, or write to USB/HID devices.

- 允许范围：源码阅读、离线构建、静态分析、模拟测试、文件完整性与 SHA-256 校验。
- NOT VERIFIED：设备是否接受候选包、实际 USB 报告率、传感器行为、设备识别、RAM 重放及官方回滚效果。
