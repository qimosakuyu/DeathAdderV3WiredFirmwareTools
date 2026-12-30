# DeathAdderV3Wired · 2026-12-30 离线批次 / Offline inventory

未做真机验证。以下仅核对本批本地文件，不代表所有历史版本或其他构建环境。非官方项目，不提供厂商固件下载。

| 文件 / File | Bytes | SHA-256 | 证据 / Evidence |
|---|---:|---|---|
| `DeathAdderV3_00B2_StockRollback_v1.02.00_r1.exe` | 14030316 | `622fc3bc4c77630735fe3f4ab7b4077c156552423429264bf1a69c78582cc2ca` | reference-match |
| `DeathAdderV3_00B2_v1.03.00_livehook.exe` | 14030733 | `c8acaa7552d7d552411e343a5e7edb9dc1aa334b4c773115bf8f253e2e7e82b7` | reference-match |

仅校验同名、同批次文件。PowerShell：`Get-FileHash -Algorithm SHA256 -LiteralPath 文件路径`。校验失败请停止使用。

**reference-match**：对应仓库既有 SHA-256，未在本轮重新构建。 / Matched the existing reference, not rebuilt in this round.

本批采用仓库原始名称；旧合集两个简化文件名按完整哈希对应。

[本批清单](SHA256SUMS_OFFLINE.txt) · [机器可读记录](offline-bundle.json) · [仓库说明](README.md)
