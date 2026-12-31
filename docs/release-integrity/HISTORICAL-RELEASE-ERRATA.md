# Historical Release integrity notice — DeathAdderV3WiredFirmwareTools

- **Status:** HOLD — historical metadata conflict
- **Affected tag:** `v1.03.00-r4`
- **Audit reference:** DENIA-GITHUB-REPAIR-ALL / R1 independent evidence, captured 2026-12-31
- **Scope:** metadata reconciliation only; no assertion that either candidate digest identifies a safe or valid firmware artifact.

## Recorded discrepancy

| Source location | Release body assertion | Attached evidence |
|---|---|---|
| Release body line 32 / patch ZIP | 41,738 B; SHA-256 `3aeb06c24dabc2b360a67ea64415a233520c84e8e718241dbafff88578c4511b` | Attached `DeathAdderV3-Wired-00B2-v1.03.00-r4-patches.zip`: 32,593 B; SHA-256 `d6a5cb28329f83ebd766a0232159381cd586f352944106c46c1fbfdf4299929c` |

## Required handling

1. The existing Release, tag, body, and attached assets are preserved unchanged. This notice does not rewrite history.
2. Do not treat the Release body digest as a valid asset checksum until the raw asset bytes and complete checksum file have been independently re-fetched and hashed.
3. Where the attached evidence is a `SHA256SUMS_PACKAGES.txt` line, its value is the digest stated by that checksum file, not a directly computed executable digest.
4. Keep this tag on HOLD. This discrepancy does not prove that either binary is correct, flashable, recoverable, or safe.
5. Any corrected publication must use a new version/tag, fresh asset inventory, independently computed SHA-256 values, and an explicit supersession note. Do not overwrite or delete the historical Release.

## Evidence boundary

The values above reproduce the discrepancy recorded in the R1 evidence archive. They are not a fresh live re-fetch in this R2 commit. Before any release decision, independently re-read the current GitHub Release API response and download the exact raw assets to verify whether the conflict still exists.
