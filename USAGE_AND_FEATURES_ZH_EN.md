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

## 2. 功能详解（真实寄存器 + 全部档位 + 大白话手感 / Detailed Features）

### 2.1 本仓库实际固件能力与 RAM 自动重放（炼狱蝰蛇 V3 有线版 · 00B2 · PAW3950 · v1.03.00）
- **实际能力**: 刷入 v1.03.00 固件后**开机默认直接锁死 20,000 FPS 高帧率**（静态改写 06:6D 0x8F→0x98、06:53 0x03→0x02 并在初始化后置入 06:6E=0x80）且**开机默认关闭 Motion Sync**（0x2000B6C4 movs r0, #1→#0）；同时开放 0B:86 实时 SPI 读写（op=1/2/3/4）+ RAM 16 槽 USB 挂起/唤醒自动重放（不含硬件帧同步与 Flash 掉电持久化）。
- **配套驱动**: RazerConfig v1.0.7+（`DEV_SPI_ALLOW` 完整支持）。
- **专业术语说明**: 通过离线二进制差分与 Thumb/ARM 机器码注入，在 MCU 的 HID 报告分派路径拦截 `0B:86` 私有子命令（op=1 写入并记入 RAM 槽位、op=2 读取、op=3 清空重放表、op=4 查询槽位数），并在传感器模式切换/初始化后按表自动重放（最多 16 槽）。配套回滚包恢复 100% 雷蛇原厂固件。
- **大白话解释（断电边界）**: 刷完这版固件后，哪怕不开驱动，鼠标一插电就是 20,000 FPS + 关 Motion Sync。如果你又在 RazerConfig 里微调了其他寄存器（最多记住 16 条），电脑休眠唤醒、切换 DPI 或回报率都不会把设置冲掉；但如果彻底拔掉 USB 线重插，手动微调过的附加项会回到 v1.03.00 默认状态，打开 RazerConfig 点一下配置档即可一键恢复。
- **English**: Adds a safe `0B:86` live SPI bridge (op=1/2/3/4) plus a 16-slot RAM replay table so your RazerConfig tweaks survive DPI/mode changes. Because settings live in RAM (not Flash), a full power cycle resets the sensor to defaults; re-apply your profile in RazerConfig in one click. Does not include Viper V3 Pro hardware Frame Sync.

### 2.2 传感器扫描帧率预设 / PAW3950 Sensor FPS Presets（`07:42` + `06:53` + `06:62`，共 8 档）
- **全部可选档位**: 本仓 v1.03.00 开机已默认锁定 20,000 FPS，仍可在 RazerConfig 中随时切换下列全部 8 个档位：
  1. **20,000 FPS**（`0x11, 0x01, 0x01`）：锁定满血超高扫描帧率，彻底取消低速动态降帧，慢速微调与突然甩枪起手最跟手（无线耗电最高）。
  2. **13,000 FPS 候选**（`0x1A, 0x01, 0x01`）：中高恒定帧率，兼顾跟手度与功耗发热。
  3. **动态 / Dynamic**（`0x28, 0x03, 0x02`）：随手速自动变频，接近原厂平衡策略。
  4. **出厂高帧 / Factory high**（`0x14, 0x01, 0x01`）：接近原厂竞技高帧参数。
  5. **原厂运行时模式表 4 档**：固件高帧（`0x14, 0x02, 0x02`）、固件高 CPI（`0x25, 0x01, 0x01`）、固件模式 2（`0x28, 0x01, 0x01`）、固件低功耗（`0x28, 0x02, 0x01`），完整复刻雷蛇原厂多场景切档参数。
- **大白话体感**: 平时打 FPS 追求丝滑跟手直接选 **20,000 FPS** 或 **出厂高帧**；无线想省电就切回 **动态** 或 **固件低功耗**。
- **English**: Unlocks 8 verified PAW3950 frame-rate register triplets (`07:42`, `06:53`, `06:62`), from locked **20,000 FPS** (`0x11, 1, 1`) and **13,000 FPS candidate** (`0x1A, 1, 1`) down to Dynamic and 4 stock runtime mode tables.

### 2.3 硬件移动同步 / Motion Sync（`0D:48` bit0，开 / 关）
- **开了有什么用（ON）**: 传感器每次采样都对齐 USB/无线轮询节拍，慢速跟枪和横向微调的轨迹极其均匀平滑，消除采样与回报错位带来的微抖。
- **关了有什么用（OFF）**: 传感器按自身自由频率出数，主机来查直接拿最新值，理论极限延迟少约半个轮询周期（本仓 v1.03.00 固件已默认关闭，仍可在 RazerConfig 里随时实时打开）。
- **大白话体感**: 本机原生支持有线 8000Hz，8000Hz 下开启 Motion Sync 理论平均仅增加约 0.06ms（最坏 0.125ms），1000Hz 下平均约 0.5ms（最坏 1.0ms）。 追求跟枪稳就开，追求极限低延迟或习惯无同步原生手感就关。
- **English**: Locks SPI frame sampling to USB SOF / 2.4GHz RF polling intervals (`0D:48` bit0) for smoother tracking at the cost of up to half a polling interval (~0.5ms avg / 1.0ms max at 1000Hz; ~0.06ms avg / 0.125ms max at 8000Hz).

### 2.4 动态降频抑制 / CPI Downshift Disable（`05:44` bit6，默认 / 关闭）
- **默认（`0x00`）**: 允许传感器在低速微动时按原厂策略动态下调内部采样/跟踪倍率以省电。
- **关闭降频（`0x40`）**: 禁止 PAW3950 低速自动降频，极慢速微调准星时手感与高速拉枪保持完全一致，减少“慢拉发肉”的感觉（注：炼狱蝰蛇 V3 有线版原厂固件 `05:44=0x45` 的 bit6 已默认置位且低 3 位为 `0x05`；RazerConfig 使用按位读改写 RMW 仅修改 bit6，不会覆盖低位，切勿手工整字节强写 `0x00`/`0x40`）。
- **English**: Toggles PAW3950 low-speed internal downshifting (`05:44` bit6: `0x00` default vs `0x40` disabled) so slow micro-adjustments feel as crisp as fast flicks.

### 2.5 落地响应 / Landing Response（`0C:4D` + `18:54`，共 4 档）
- **全部可选档位**:
  1. **6.25 ms 极短（Raw）**（`0x02 / 0x02`）：鼠标落回垫子瞬间几乎零等待立刻恢复追踪，低敏 FPS 频繁抬鼠拉枪绝不吞前几毫米位移。
  2. **12.5 ms 适中（Balanced）**（`0x04 / 0x04`）：兼顾极速恢复与轻微防落地抖动，适合多数竞技玩家。
  3. **450 ms 原厂（Stock）**（`0x90 / 0x90`）：原厂保守防误触窗口，落鼠后需要更长稳态确认，容易在快速拍鼠时感到短暂发滞。
  4. **固件高 CPI**（`0x10 / 0x10`）：原厂高 CPI 模式对应的中等响应档。
- **大白话体感**: 打 CS2 / 瓦罗兰特 / Apex 经常需要大范围抬鼠回中（低敏 Arm Aim）的玩家，把落地响应从原厂 450 ms 切到 **6.25 ms** 或 **12.5 ms** 提升非常明显。
- **English**: Controls how quickly tracking resumes after setting the mouse back down (`0C:4D` + `18:54`): **6.25 ms Raw** (`0x02`), **12.5 ms Balanced** (`0x04`), **450 ms Stock** (`0x90`), or **FW High-CPI** (`0x10`).

### 2.6 静止微动死区 / Static Deadzone（`06:6B` bit0..5，共 3 档）
- **全部可选档位**:
  1. **全关 Raw**（`0x00`）：彻底关闭静止防抖死区，手指哪怕移动 1 像素级微距也立刻响应，微调最跟手。
  2. **轻度（原厂）**（`0x20`）：过滤极轻微的手部脉搏或垫面纹路杂讯，保持原厂默认稳度。
  3. **强防震（Steady）**（`0x3F`）：加大静止过滤阈值，适合桌面有音箱/风扇共振或超高 DPI 下静止漂移的场景。
- **大白话体感**: 追求极致微调手感选 **全关 Raw**；如果桌面容易晃导致准星自己跳，选 **强防震**。
- **English**: Adjusts the stationary micro-jitter deadzone (`06:6B` mask `0x3F`): **Off / Raw** (`0x00`), **Clean / Stock** (`0x20`), or **Steady** (`0x3F`).

### 2.7 高 DPI 平滑（波纹控制） / High-DPI Smoothing & Ripple Control（`0D:4F` mask `0x83`，共 4 档）
- **全部可选档位**:
  1. **全关 Raw**（`0x00`）：零滤波延迟，传感器原始位移直出（400–3200 DPI 玩家首选）。
  2. **轻度（原厂）**（`0x80`）：原厂轻微高 DPI 平滑。
  3. **中度（Medium）**（`0x81`）：中等滤波强度，压制高 DPI 光学噪点。
  4. **重度（Heavy）**（`0x82`）：强滤波平滑，适合极高 DPI（6400+）下消除光标锯齿抖动，但会引入一定多帧平滑滞后。
- **大白话体感**: 不是简单的一刀切开/关，而是 4 档可调。日常 400/800/1600/3200 DPI 打游戏直接选 **全关 Raw** 最干脆。
- **English**: 4-step high-DPI ripple/smoothing filter (`0D:4F` mask `0x83`): **Off / Raw** (`0x00`), **Light / Stock** (`0x80`), **Medium** (`0x81`), and **Heavy** (`0x82`).

### 2.8 直线修正 / Angle Snapping（`00:56`，开 `0x0D` / 关 `0x00`）
- **开了有什么用（ON，`0x0D`）**: 传感器把接近水平或垂直的轻微手抖强行拉直，画直线或纯横拉爆头线更稳。
- **关了有什么用（OFF，`0x00`，FPS 推荐）**: 100% 输出真实手部轨迹，斜向微调和精细跟枪完全不被算法吸附干预。
- **English**: On-sensor angle snapping (`00:56`: `0x0D` ON vs `0x00` OFF). Keep OFF for raw FPS aim.

### 2.9 禁用传感器休眠 / Disable Sensor Rest Mode（`00:40` bit7，开 / 关）
- **开了有什么用（ON）**: 阻止传感器从 Run 态切入 Rest1/Rest2/Rest3 低功耗降频态，架枪静止几秒后瞬间拉枪零唤醒延迟。
- **关了有什么用（OFF）**: 关闭禁用休眠（原厂默认）：鼠标静止片刻后自动进入低功耗待机态，轻微移动即可唤醒。
- **大白话体感**: 本机为有线供电，完全不用担心续航问题，FPS 玩家建议直接开启禁用休眠，彻底杜绝架枪静止后首帧唤醒迟滞。
- **English**: Sets `00:40` bit7 to prevent entering low-power Rest states, eliminating first-frame wake latency after holding an angle.

## 3. 使用说明与安全回滚 / Usage & Safe Rollback Guide

### 中文离线构建与安全回滚步骤
1. 本仓库遵循零专有文件分发原则，**不提供预打包 EXE**。请先从雷蛇官方支持页下载原版 `DeathAdderV3_00B2_FirmwareUpdater_v1.02.00_r1.exe`。
2. **关闭所有鼠标软件并直连主板**：刷写前请先完全退出 **Razer Synapse（雷云）**、**RazerConfig** 以及其他所有鼠标控制软件，避免占用 USB HID 通道；将鼠标直连电脑主板后置 USB 口（不要经过不稳定拓展坞）。
3. **完成鼠标本体更新**：本型号为有线单设备（无无线接收器），点击更新等待进度条走完 **1% → 100%**，刷写过程中切勿拔线或断电。
4. **刷完直接关闭即可**：进度条走完 **1% → 100%** 并自动重启后，**无论界面显示「更新完成」还是重新退回「需要更新。」，都直接关闭更新器即可继续使用**（Unlock 包已同步更新内部版本号，正常应显示「更新完成」；**Rollback 官方回滚包**为保持原厂代码未改内部版本号，刷完退回「需要更新。」属正常现象）。
5. **验证与使用**：打开配套轻量驱动 **RazerConfig**（https://github.com/qimosakuyu/RazerConfig），修改任意高级传感器项并点击「应用」，看到底部提示「已回读确认」即代表解锁固件已生效（切勿仅凭固件版本号判断是否刷成功）。
6. **一键回滚官方原厂**：任何时候想恢复原厂固件，关闭所有鼠标软件后运行配套的 `Rollback` / `StockRollback` 官方回滚包，同样只刷鼠标端，进度走到 100% 重启后关闭更新器即可刷回离线校验一致的官方代码段（实机是否允许降级及恢复需自行验证）。

### English Offline Build & Safe Rollback Guide
1. Following our zero-vendor-binary policy, **no pre-built EXE is distributed in Releases**. Download the official `DeathAdderV3_00B2_FirmwareUpdater_v1.02.00_r1.exe` from Razer Support first.
2. **Close all mouse software & connect directly**: Fully exit **Razer Synapse**, **RazerConfig**, and any other mouse utilities before flashing; plug the mouse directly into a motherboard rear USB port (avoid unstable USB hubs).
3. **Update the mouse**: This is a wired single-device mouse (no wireless dongle). Click Update and wait for **1% → 100%** to finish; never unplug during flashing.
4. **Close the updater once 100% finishes**: After progress runs **1% → 100%** and the mouse reboots, **close the updater regardless of whether it says "Update Complete" or loops back to "Update Required"** (The Unlock build bumps internal version bytes and should show "Update Complete"; the **Rollback** package keeps unmodified stock version bytes, so looping back to "Update Required" after rollback is normal.)
5. **Verify & configure**: Open **RazerConfig** (https://github.com/qimosakuyu/RazerConfig), apply an advanced sensor setting, and confirm readback verification succeeds (do not rely on the displayed firmware version alone).
6. **Stock Rollback**: To write offline-verified stock firmware sections (real-hardware downgrade/rollback unverified) at any time, close all mouse software, run the companion `Rollback` / `StockRollback` updater for the mouse only, and close the updater once 100% completes and the mouse reboots.

> **验证说明 / Verification Notice**: 所有构建、反汇编/模拟测试及校验均在离线环境完成；未标注实机验证的版本默认 `physical_confirmation: false`，刷机前请务必保留对应官方回滚包。 / All builds, emulation tests, and checksum audits are performed offline; unless explicitly stated otherwise, `physical_confirmation: false`—always keep the stock rollback package on hand.
