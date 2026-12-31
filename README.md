# DeathAdder V3 Wired Firmware Tools

> [!WARNING]
> **使用前必读 · 非官方 · 本批仅离线验证**　实验性固件研究工具，不是官方更新器。错刷可能造成鼠标或接收器永久失效，回滚不保证成功。普通调参无需刷固件。
> [完整风险和责任边界 / Read before use](DISCLAIMER.md) · [许可 / License](LICENSE) · [反馈 / Issues](https://github.com/qimosakuyu/DeathAdderV3WiredFirmwareTools/issues)
> Experimental firmware tools. The mouse or receiver can become permanently unusable. Recovery is not guaranteed. Offline checks only; no hardware validation.

> **2026-12-30 · 离线校验 / Offline only** · [本批文件与验证范围](OFFLINE.md) · [SHA-256](SHA256SUMS_OFFLINE.txt) · [JSON](offline-bundle.json)
> 未做真机刷写、掉电或恢复验收。仓库不分发厂商二进制。 / No device or recovery test; no vendor binaries.


> **离线研究边界 / Offline-Only Notice**: 本仓所有构建与仿真均在离线环境完成（`physical_flash_verified: false`，**未做真机实测**）。

**仅适用于炼狱蝰蛇 V3 有线版（RZ01-0464 / PID 00B2）。** 不是 V3 Pro、V3 HyperSpeed、V4 或其他无线型号。这个仓库没有毒蝰固件、无线接收器补丁或雷蛇原装升级器。

[离线构建步骤](#下载与离线生成) · [旧版补丁归档 (ViperV3ProFirmwareTools)](https://github.com/qimosakuyu/ViperV3ProFirmwareTools/releases/tag/dav3-v1.03.00-r4) · [雷蛇官方输入下载页](https://mysupport.razer.com/app/answers/detail/a_id/13817) · [RazerConfig 各选项说明](https://github.com/qimosakuyu/RazerConfig/blob/main/README.md#高级传感器逐档说明)

## 有线版专属功能与取舍

| 功能 | 有什么用 | 注意什么 |
|---|---|---|
| 20K 传感器配置 | 提供高采样预设，适合比较快速移动与起手 | 指的是传感器配置，不是 USB 20K，也未确认每种表面均稳定。 |
| Motion Sync 默认为关 | 给你一个不启用动作同步的对照；兼容软件可按读回切换 | 曲线和手感可能不同，不能承诺固定延迟收益。 |
| Livehook | 通过兼容配置软件实时调已识别的传感器预设，不是每次调参都得刷机 | 只用读回有效的预设；别把软件里的所有高级项都当成此机型支持。 |
| USB 挂起/恢复后重放 | 传感器重新初始化后尝试恢复已登记的设置 | 这是运行时恢复，不是断电永久保存；有线休眠、恢复与失败行为仍待实机确认。 |
| r4 错误保护 | 区分合法读值与 SPI 失败，核对恢复 Bank 0 的结果，失败时不视为写入成功 | 离线通过不等于刷机后无异常。没有无线槽位、接收器灯效、低电量或 RF 功能。 |

**这是实验补丁，不是帧同步版本。** 尚未验证真机刷写、USB 挂起唤醒、长时间追踪或是否接受原厂降级。不要用于唯一可用鼠标。遇到刷写失败不要连续重试。

## 下载与离线生成

从上方雷蛇官方支持页下载 `DeathAdderV3_00B2_FirmwareUpdater_v1.02.00_r1.exe`，然后下载对应 Release 的补丁 ZIP 与 `apply_firmware_patch.py`。把三者放同一目录，执行：

```powershell
py -3 -B .\apply_firmware_patch.py ".\DeathAdderV3-Wired-00B2-v1.03.00-r4-patches.zip" ".\DeathAdderV3_00B2_FirmwareUpdater_v1.02.00_r1.exe" livehook .
```

如需离线合成回退候选，把 `livehook` 替换为 `rollback`。脚本只校验输入、生成并核对一个新文件，**不会启动升级器、刷机或覆盖已有文件**。回退候选的原厂载荷离线核对一致，不保证设备接受降级。

| 内容 | 字节 | SHA-256 |
|---|---:|---|
| 官方输入 | 14,040,312 | `d71637d12aa8b0d29ad6e4f359746823b6c8288b08df22865c69749a2d5a04de` |
| 机型专用补丁 ZIP | 32,593 | `d6a5cb28329f83ebd766a0232159381cd586f352944106c46c1fbfdf4299929c` |
| 离线合成的 Livehook 更新器 | 14,030,733 | `c8acaa7552d7d552411e343a5e7edb9dc1aa334b4c773115bf8f253e2e7e82b7` |
| 离线合成的回退候选 | 14,030,316 | `622fc3bc4c77630735fe3f4ab7b4077c156552423429264bf1a69c78582cc2ca` |

## 源码与复现

`build_dav3_v10300.py` 是有线版构建器，`build_dav3_rollback.py` 是回退候选构建器。两者只依赖 Python 标准库。开发者可安装 `requirements-dev.txt` 中的 Capstone，然后运行 `py -3 -B test_dav3_builders.py <官方升级器路径>`。测试使用临时副本，不执行升级器或访问鼠标。

已重跑 **201 项离线检查**。此仓库只发布自有工具源码和差分补丁，不分发厂商固件或合成更新器。

## 中英使用说明与功能详解 / Bilingual Usage & Feature Guide

- 完整功能开/关对比、专业术语说明、大白话解读及中英使用步骤，请查看：[USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)
- Full Chinese/English feature breakdown (ON vs OFF, technical + plain language) and step-by-step usage guide: [USAGE_AND_FEATURES_ZH_EN.md](./USAGE_AND_FEATURES_ZH_EN.md)

## 验证状态与使用边界 / Verification Status & Usage Boundary

- **当前状态**：本仓库目前只有离线分析、构建、仿真与文件校验证据；尚未完成对应型号的真机刷写、功能读回、断电保持、唤醒稳定性及官方恢复验收（如适用）。因此，当前不能宣称固件钩子已在实体设备生效，也不能承诺修改包或回滚包可被设备接受。
- **如何判定真机生效**：必须在精确型号、硬件版本、连接方式和固件版本均匹配的实体设备上完成刷写与读回验证，并保存原始日志和设备状态证据。仅凭驱动界面选项亮起、离线仿真或文件哈希一致，均不足以证明固件已生效。
- **雷云（Razer Synapse）兼容性**：当前没有足够的真机证据确认与雷云同时运行或切换时的行为；不要把未经验证的经验描述当作兼容性保证。
- **风险底线**：在真机刷写、异常恢复与官方回退路径完成独立验证前，不建议在唯一主力设备上尝试本仓库的实验候选。离线生成回退候选不等于设备一定接受降级。

<!-- LEGAL-NOTICE:START -->
## 安全红线与免责声明 / Safety Redline & Disclaimer
- **刷前四项自检**：① 核对精确型号与 USB PID（严禁跨型号混刷）；② 校验文件 SHA-256；③ 备好原厂回滚包；④ 知晓刷写可能导致保修失效或设备变砖，风险自担。
- **非官方与零原厂二进制 / Non-Affiliation & No Binaries**：独立社区研究项目，与 Razer Inc. 及 PixArt Imaging 无隶属关系，不含亦不分发任何受版权保护的原厂固件镜像；依据本仓 [LICENSE](LICENSE)（非商用许可）按原样（AS-IS）提供，反作弊与赛事合规由用户自负。
- **免费防骗 / Free & Anti-Scam**：完整源码与脚本均在 GitHub 免费获取，严禁商用与二手平台付费倒卖；作者不提供付费售后，请警惕二次打包篡改。
- **权利人通道与完整条款 / Contact & Full Terms**：权利人如有异议请通过 [GitHub Issues](https://github.com/qimosakuyu/DeathAdderV3WiredFirmwareTools/issues) 联系核实处理；完整条款见 [DISCLAIMER.md](https://github.com/qimosakuyu/qimosakuyu/blob/main/DISCLAIMER.md)。
<!-- LEGAL-NOTICE:END -->

> **代码洞边界说明 / Code-Cave Headroom**：`build_dav3_v10300.py` 在 `0x2000DC32..0x2000DE00` 占用 462 B / 463 B（含 1 B 对齐填充，**剩余空间 0 B / exact fit**），新增逻辑前需先缩减或重排布局。
