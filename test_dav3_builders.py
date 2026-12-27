"""L3 verification + full Thumb-2 simulation suite for DeathAdder V3 Wired (00B2) v1.03.00."""

import ast
import sys
import io
import py_compile
import struct
import tempfile
import zipfile
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

import build_dav3_v10300 as b103
import build_dav3_rollback as brb
import apply_firmware_patch as afp

DIR = Path(__file__).resolve().parent
if len(sys.argv) != 2:
    raise SystemExit("Usage: python test_dav3_builders.py path-to-official-updater.exe")
OFFICIAL = Path(sys.argv[1]).resolve()
_TMPDIR = tempfile.TemporaryDirectory()
TMP_DIR = Path(_TMPDIR.name)
source_copy = TMP_DIR / "official-test-input.exe"
source_copy.write_bytes(OFFICIAL.read_bytes())
OFFICIAL = source_copy
OUT_LIVE = TMP_DIR / "DeathAdderV3_00B2_v1.03.00_livehook.exe"
OUT_ROLL = TMP_DIR / "DeathAdderV3_00B2_StockRollback_v1.02.00_r1.exe"

passed = 0
def check(cond, msg):
    global passed
    if not cond:
        raise AssertionError(f"FAIL: {msg}")
    passed += 1


class Dav3Sim:
    def __init__(self, base, flash):
        self.base = base
        self.flash = flash
        self.ram = {}
        self.r = [0] * 16
        self.N = self.Z = self.C = self.V = 0
        self.irq_masked = False
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
        self.hooks = {}

    def wu8(self, a, v): self.ram[a] = v & 0xFF
    def ru8(self, a):
        if self.base <= a < self.base + len(self.flash):
            return self.flash[a - self.base]
        return self.ram.get(a, 0)
    def wu32(self, a, v):
        for i in range(4): self.wu8(a + i, (v >> (8 * i)) & 0xFF)
    def ru32(self, a):
        v = 0
        for i in range(4): v |= self.ru8(a + i) << (8 * i)
        return v
    def ri(self, s):
        s = s.strip()
        if s == "sl": return 10
        if s == "sp": return 13
        if s == "lr": return 14
        if s == "pc": return 15
        return int(s[1:])
    def cmp32(self, a, b):
        a &= 0xFFFFFFFF; b &= 0xFFFFFFFF
        res = (a - b) & 0xFFFFFFFF
        self.N = (res >> 31) & 1; self.Z = 1 if res == 0 else 0
        self.C = 1 if a >= b else 0
        self.V = 1 if (((a ^ b) & (a ^ res)) >> 31) else 0

    def run(self, start_va, stop_vas=(), max_steps=10000):
        SENTINEL = 0xFFFFFFFE
        self.r[13] = 0x04007800
        self.r[14] = SENTINEL
        pc = start_va & ~1
        for _ in range(max_steps):
            if pc == SENTINEL or pc in stop_vas:
                return pc
            if pc in self.hooks:
                self.hooks[pc](self)
                pc = self.r[14] & ~1
                continue
            off = pc - self.base
            ins = next(self.md.disasm(self.flash[off:off + 4], pc))
            nxt = pc + ins.size
            self.r[15] = pc + 4
            mn, op = ins.mnemonic, ins.op_str
            if mn == "cpsid": self.irq_masked = True
            elif mn == "cpsie": self.irq_masked = False
            elif mn == "mrs":
                d_s, sys_s = [x.strip() for x in op.split(",")]
                check(sys_s == "primask", f"Unexpected MRS reg: {sys_s}")
                self.r[self.ri(d_s)] = 1 if self.irq_masked else 0
            elif mn == "msr":
                sys_s, s_s = [x.strip() for x in op.split(",")]
                check(sys_s == "primask", f"Unexpected MSR reg: {sys_s}")
                self.irq_masked = bool(self.r[self.ri(s_s)] & 1)
            elif mn == "mvns":
                d_s, s_s = [x.strip() for x in op.split(",")]
                v = (~self.r[self.ri(s_s)]) & 0xFFFFFFFF
                self.r[self.ri(d_s)] = v
                self.N = (v >> 31) & 1; self.Z = 1 if v == 0 else 0
            elif mn == "push":
                for rg in reversed([self.ri(x) for x in op.strip("{}").split(",")]):
                    self.r[13] -= 4; self.wu32(self.r[13], self.r[rg])
            elif mn == "pop":
                for rg in [self.ri(x) for x in op.strip("{}").split(",")]:
                    v = self.ru32(self.r[13]); self.r[13] += 4
                    if rg == 15: nxt = v & ~1
                    else: self.r[rg] = v
            elif mn == "bx": nxt = self.r[self.ri(op)] & ~1
            elif mn == "bl": self.r[14] = nxt | 1; nxt = int(op[1:], 16)
            elif mn in ("b", "b.w"): nxt = int(op[1:], 16)
            elif mn in ("beq", "bne", "bhi", "bls", "bhs", "blo"):
                cond = {"beq": self.Z == 1, "bne": self.Z == 0, "bhi": self.C == 1 and self.Z == 0,
                        "bls": self.C == 0 or self.Z == 1, "bhs": self.C == 1, "blo": self.C == 0}[mn]
                if cond: nxt = int(op[1:], 16)
            elif mn in ("movs", "mov"):
                d, s = [x.strip() for x in op.split(",")]
                v = int(s[1:], 0) if s.startswith("#") else self.r[self.ri(s)]
                self.r[self.ri(d)] = v & 0xFFFFFFFF
                if mn == "movs": self.N = (v >> 31) & 1; self.Z = 1 if (v & 0xFFFFFFFF) == 0 else 0
            elif mn in ("adds", "add.w", "add"):
                p = [x.strip() for x in op.split(",")]
                d = self.ri(p[0]); a = self.r[d] if len(p) == 2 else self.r[self.ri(p[1])]
                bv = int(p[-1][1:], 0) if p[-1].startswith("#") else self.r[self.ri(p[-1])]
                v = (a + bv) & 0xFFFFFFFF; self.r[d] = v
                if mn == "adds": self.Z = 1 if v == 0 else 0
            elif mn == "subs":
                p = [x.strip() for x in op.split(",")]
                d = self.ri(p[0]); a = self.r[d] if len(p) == 2 else self.r[self.ri(p[1])]
                bv = int(p[-1][1:], 0) if p[-1].startswith("#") else self.r[self.ri(p[-1])]
                self.cmp32(a, bv); self.r[d] = (a - bv) & 0xFFFFFFFF
            elif mn == "cmp":
                a_s, b_s = [x.strip() for x in op.split(",")]
                self.cmp32(self.r[self.ri(a_s)], int(b_s[1:], 0) if b_s.startswith("#") else self.r[self.ri(b_s)])
            elif mn == "and":
                p = [x.strip() for x in op.split(",")]
                self.r[self.ri(p[0])] = self.r[self.ri(p[1])] & int(p[2][1:], 0)
            elif mn == "orrs":
                p = [x.strip() for x in op.split(",")]
                self.r[self.ri(p[0])] |= self.r[self.ri(p[1])]
            elif mn == "eors":
                p = [x.strip() for x in op.split(",")]
                self.r[self.ri(p[0])] ^= self.r[self.ri(p[1])]
                self.Z = 1 if self.r[self.ri(p[0])] == 0 else 0
            elif mn in ("ldr", "ldrb", "ldrb.w"):
                d_s, mem = op.split(",", 1)
                parts = [x.strip() for x in mem.strip().strip("[]").split(",")]
                addr = ((pc + 4) & ~3) if parts[0] == "pc" else self.r[self.ri(parts[0])]
                if len(parts) == 2: addr += int(parts[1][1:], 0) if parts[1].startswith("#") else self.r[self.ri(parts[1])]
                self.r[self.ri(d_s)] = self.ru32(addr) if mn == "ldr" else self.ru8(addr)
            elif mn in ("str", "strb", "strb.w"):
                s_s, mem = op.split(",", 1)
                parts = [x.strip() for x in mem.strip().strip("[]").split(",")]
                addr = self.r[self.ri(parts[0])] + (int(parts[1][1:], 0) if len(parts) == 2 else 0)
                if mn == "str": self.wu32(addr, self.r[self.ri(s_s)])
                else: self.wu8(addr, self.r[self.ri(s_s)])
            elif mn == "nop": pass
            else:
                raise AssertionError(f"Unhandled insn @ 0x{pc:08X}: {mn} {op}")
            pc = nxt
        raise AssertionError("Step budget exceeded")


# 1. Encoding + AST + py_compile
for pyf in (DIR / "build_dav3_v10300.py", DIR / "build_dav3_rollback.py"):
    raw = pyf.read_bytes()
    check(not raw.startswith(b"\xef\xbb\xbf"), f"{pyf.name} has UTF-8 BOM")
    ast.parse(raw.decode("utf-8"), filename=str(pyf))
    py_compile.compile(str(pyf), cfile=str(TMP_DIR / (pyf.stem + ".pyc")), doraise=True)
    check(True, f"{pyf.name} compile OK")

# 2. Build EXEs
res_live = b103.build_dav3_v10300(OFFICIAL, OUT_LIVE, force=True)
res_roll = brb.build_dav3_rollback(OFFICIAL, OUT_ROLL, force=True)
check(res_live["cave_end"] <= 0x2000DE00, f"Cave fits: end=0x{res_live['cave_end']:08X}")

# 3. Extract patched DevFWLine
exe_bytes = OUT_LIVE.read_bytes()
zlen, = struct.unpack_from("<Q", exe_bytes, b103.ZIP_LEN_OFFSET)
zf = zipfile.ZipFile(io.BytesIO(exe_bytes[b103.ZIP_START_OFFSET:b103.ZIP_START_OFFSET + zlen]), "r")
entries = b103.parse_dotnet_resources(zf.read("DeviceUpdater.resources"))
base, dev_bin, _, _ = b103.decode_ihex_entries(entries, "DevFWLine")

tbh_hw, = struct.unpack_from("<H", dev_bin, b103.TBH_0B86_VA - base)
check(b103.TBH_PC_VA + tbh_hw * 2 == b103.HANDLER_VA, "TBH 0B:86 target OK")

# 4. Full Thumb-2 simulation of op=1/2/3/4 + POST_INIT_VA (06:6E=0x80 + persistent replay including 0D:48!)
sim = Dav3Sim(base, dev_bin)
spi_log = []
isr_bit3 = [False]
fail_w_at = [0]      # 1-based write call index that returns 0 (fail), 0 = never fail
read_ret = [1, 0x5A] # [ok_bool, byte_val]
w_call_idx = [0]
def hk_w(s):
    w_call_idx[0] += 1
    spi_log.append(("W", s.r[0] & 0xFF, s.r[1] & 0xFF))
    if isr_bit3[0] and len(spi_log) == 1:
        s.wu8(0x0400060E + 0x16, s.ru8(0x0400060E + 0x16) | 0x08)
    s.r[0] = 0 if (fail_w_at[0] and w_call_idx[0] == fail_w_at[0]) else 1
def hk_r_ex(s):
    spi_log.append(("R", s.r[0] & 0xFF))
    if read_ret[0]:
        s.wu8(s.r[1], read_ret[1])
        s.r[0] = 1
    else:
        s.r[0] = 0
def hk_ms(s):
    spi_log.append(("MS", s.r[0] & 0xFF))

sim.hooks[b103.SENSOR_WRITE_VA] = hk_w
sim.hooks[b103.SENSOR_READ_EX_VA] = hk_r_ex
sim.hooks[b103.MOTION_SYNC_VA] = hk_ms

# Cold boot garbage SRAM -> POST_INIT_VA must set MS(0) + 06:6E=0x80 + Bank 0 and 0 spurious replays!
sim.wu32(b103.PERSIST_RAM_VA, 0xDEADBEEF)
sim.wu32(b103.PERSIST_RAM_VA + 4, 0xCAFEBABE)
sim.wu8(b103.PERSIST_RAM_VA + 8, 9)
spi_log.clear()
sim.r[0] = 0
sim.run(b103.POST_INIT_VA)
check(spi_log == [("MS", 0), ("W", 0x7F, 0x06), ("W", 0x6E, 0x80), ("W", 0x7F, 0x00)], f"Cold boot POST_INIT: {spi_log}")

def call_0b86(op, bank=0, reg=0, val=0, init_flag=0x05, trigger_isr=False, init_primask=False):
    spi_log.clear()
    w_call_idx[0] = 0
    isr_bit3[0] = trigger_isr
    sim.irq_masked = init_primask
    sim.r[7] = 0x040031A8
    sim.r[10] = 0x0400060E
    sim.wu8(0x040031A8 + 8, op)
    sim.wu8(0x040031A8 + 9, bank)
    sim.wu8(0x040031A8 + 10, reg)
    sim.wu8(0x040031A8 + 11, val)
    sim.wu8(0x0400060E + 0x16, init_flag)
    ex = sim.run(b103.HANDLER_VA, stop_vas=(b103.HID_EPILOGUE_VA, b103.HID_NOTSUP_VA, b103.HID_STATUS_EXIT_VA))
    check(sim.irq_masked == init_primask, f"PRIMASK preserved: expected {init_primask}, got {sim.irq_masked}")
    return ex, list(spi_log), sim.ru8(0x040031A8 + 8), sim.ru8(0x040031A8 + 11), sim.ru8(0x0400060E + 0x16)

# QUERY on garbage SRAM -> 0
ex, log, a0, cnt, _ = call_0b86(4)
check(ex == b103.HID_EPILOGUE_VA and a0 == 0xAA and cnt == 0, "Cold QUERY == 0")

# Bad ops -> NOT_SUPPORTED
for bad in (0, 5, 0xFF):
    ex, log, _, _, fl = call_0b86(bad, init_flag=0x05)
    check(ex == b103.HID_NOTSUP_VA and log == [] and fl == 0x05, f"Bad op={bad}")

# READ (op=2) with mid-SPI ISR bit 3 -> never persisted, preserves bit 3!
ex, log, a0, rv, fl = call_0b86(2, 0x06, 0x53, 0, init_flag=0x04, trigger_isr=True)
check(ex == b103.HID_EPILOGUE_VA and a0 == 0xAA and rv == 0x5A and fl == 0x0C, f"READ OK fl=0x{fl:02X}")
_, _, _, cnt, _ = call_0b86(4)
check(cnt == 0, "READ not persisted")

# WRITE (op=1) for 0C:4D=0x02, 0D:48=0xFD (Motion Sync ON), 0C:4D=0x05 (in-place update) with ISR bit 3!
ex, log, a0, _, fl = call_0b86(1, 0x0C, 0x4D, 0x02, init_flag=0x05, trigger_isr=True)
check(ex == b103.HID_EPILOGUE_VA and a0 == 0xAA and fl == 0x0D, "WRITE preserved ISR bit 3 + bit 0")
call_0b86(1, 0x0D, 0x48, 0xFD)
call_0b86(1, 0x0C, 0x4D, 0x05)
_, _, _, cnt, _ = call_0b86(4)
check(cnt == 2, f"In-place update kept count=2 (got {cnt})")

# USB resume / sensor_init -> POST_INIT_VA replays 0C:4D=0x05 AND 0D:48=0xFD AFTER MS(0) + 06:6E=0x80!
spi_log.clear()
sim.r[0] = 0
sim.run(b103.POST_INIT_VA)
check(spi_log == [
    ("MS", 0), ("W", 0x7F, 0x06), ("W", 0x6E, 0x80), ("W", 0x7F, 0x00),
    ("W", 0x7F, 0x0C), ("W", 0x4D, 0x05),
    ("W", 0x7F, 0x0D), ("W", 0x48, 0xFD),
    ("W", 0x7F, 0x00),
], f"POST_INIT replay mismatch: {spi_log}")

# Cap at 16 + canary untouched + corrupted count=99 rejected
sim.wu32(b103.PERSIST_RAM_VA + 0x3C, 0x12345678)
for i in range(20):
    call_0b86(1, 0x05, 0x10 + i, i)
_, _, _, cnt, _ = call_0b86(4)
check(cnt == 16 and sim.ru32(b103.PERSIST_RAM_VA + 0x3C) == 0x12345678, "16-entry cap + canary OK")
sim.wu8(b103.PERSIST_RAM_VA + 8, 99)
_, _, _, cnt, _ = call_0b86(4)
check(cnt == 0, "Corrupted count=99 rejected")

# CLEAR (op=3)
ex, _, a0, _, _ = call_0b86(3)
check(ex == b103.HID_EPILOGUE_VA and a0 == 0xAA, "CLEAR OK")
_, _, _, cnt, _ = call_0b86(4)
check(cnt == 0, "QUERY==0 after CLEAR")

# P1-Astra: SPI failure must return HID status=0x03 (FAILURE), NEVER persist;
# if bank-0 restore fails (fail_idx==3), polling bit 0 MUST stay paused (0x04), NOT re-enabled!
for fail_idx, desc, exp_fl in ((1, "bank-select fail", 0x05), (2, "reg-write fail", 0x05), (3, "bank0-restore fail", 0x04)):
    fail_w_at[0] = fail_idx
    ex, log, _, _, fl = call_0b86(1, 0x0C, 0x4D, 0x07, init_flag=0x05, init_primask=True)
    fail_w_at[0] = 0
    check(ex == b103.HID_STATUS_EXIT_VA and sim.r[0] == 3 and fl == exp_fl, f"SPI {desc}: ex=0x{ex:X} r0={sim.r[0]} fl=0x{fl:02X} exp=0x{exp_fl:02X}")
    _, _, _, cnt, _ = call_0b86(4)
    check(cnt == 0, f"SPI {desc} must NOT persist (cnt={cnt})")

# P1-Astra: Valid 0xFF read vs SPI read failure (r0=0) cleanly distinguished!
read_ret[:] = [1, 0xFF]
ex, _, a0, rv, _ = call_0b86(2, 0x06, 0x53, 0, init_primask=True)
check(ex == b103.HID_EPILOGUE_VA and a0 == 0xAA and rv == 0xFF, "Valid 0xFF read succeeds + PRIMASK=1 preserved")
read_ret[:] = [0, 0x00]
ex, _, _, _, _ = call_0b86(2, 0x06, 0x53, 0)
read_ret[:] = [1, 0x5A]
check(ex == b103.HID_STATUS_EXIT_VA and sim.r[0] == 3, "SPI read failure returns HID status=3")

# P1-Astra: POST_INIT bank-6 fail must skip 06:6E=0x80 (never write to wrong bank!) and bank-0 restore fail must skip REPLAY!
call_0b86(1, 0x0C, 0x4D, 0x05)
spi_log.clear(); w_call_idx[0] = 0; fail_w_at[0] = 1
sim.r[0] = 0
sim.run(b103.POST_INIT_VA)
fail_w_at[0] = 0
check(("W", 0x6E, 0x80) not in spi_log and ("W", 0x7F, 0x00) in spi_log, f"POST_INIT bank-6 fail skipped 06:6E: {spi_log}")
spi_log.clear(); w_call_idx[0] = 0; fail_w_at[0] = 3
sim.r[0] = 0
sim.run(b103.POST_INIT_VA)
fail_w_at[0] = 0
check(("W", 0x4D, 0x05) not in spi_log, f"POST_INIT bank-0 restore fail skipped REPLAY: {spi_log}")
call_0b86(3)
# op=0x1F authorship fingerprint (modelId=0x44, XOR 0x5A, zero plaintext)
check(b"qimosakuyu" not in sim.flash, "Zero plaintext author in DAV3 Wired flash")
sim.wu8(0x040031A8 + 5, 17)
ex, _, a0, _, _ = call_0b86(0x1F)
got_auth = bytes(sim.ru8(0x040031A8 + 9 + i) for i in range(16))
check(ex == b103.HID_EPILOGUE_VA and a0 == 0xAA and got_auth == b'SY\x01Dqimosakuyu\xf0I', f"op=0x1F mismatch: ex=0x{ex:X} a0=0x{a0:X} got={got_auth!r}")
sim.wu8(0x040031A8 + 5, 4)
ex_s, _, _, _, _ = call_0b86(0x1F)
check(ex_s == b103.HID_NOTSUP_VA, f"op=0x1F short-len must reject: 0x{ex_s:X}")

# 5. Negative boundary tests
for fn, name in ((b103.build_dav3_v10300, "v10300"), (brb.build_dav3_rollback, "rollback")):
    try: fn(OFFICIAL, OFFICIAL, force=True); check(False, f"{name} same-path")
    except ValueError: check(True, f"{name} refused same-path")
for fn, outp, name in ((b103.build_dav3_v10300, OUT_LIVE, "v10300"), (brb.build_dav3_rollback, OUT_ROLL, "rollback")):
    try: fn(OFFICIAL, outp, force=False); check(False, f"{name} overwrite")
    except FileExistsError: check(True, f"{name} refused overwrite without --force")

# P0: rollback version replacement must never change the resource string slot length.
bad_ver_out = TMP_DIR / "rollback-version-length-must-fail.exe"
saved_compare_ver = brb.ROLLBACK_COMPARE_VER
try:
    brb.ROLLBACK_COMPARE_VER = saved_compare_ver + "X"
    try:
        brb.build_dav3_rollback(OFFICIAL, bad_ver_out, force=True)
        check(False, "rollback accepted a version string with mismatched length")
    except RuntimeError as exc:
        check("length must match" in str(exc), f"rollback version-length invariant: {exc}")
finally:
    brb.ROLLBACK_COMPARE_VER = saved_compare_ver
check(not bad_ver_out.exists(), "rollback version-length rejection produced no output")

# P0: a bundle truncated by exactly one byte must be rejected by the size gate.
truncated_bundle = TMP_DIR / "bundle-truncated-by-one-byte.zip"
truncated_bundle.write_bytes(b"\x00" * (min(x["asset"]["bytes"] for x in afp.PINS) - 1))
saved_argv = sys.argv
try:
    sys.argv = ["apply_firmware_patch.py", str(truncated_bundle), str(OFFICIAL), "rollback", str(TMP_DIR)]
    try:
        afp.main()
        check(False, "apply accepted a bundle truncated by one byte")
    except ValueError as exc:
        check(str(exc) == "bundle size out of range", f"one-byte-truncated bundle fast rejection: {exc}")
finally:
    sys.argv = saved_argv

print(f"[ALL PASS] {passed} L3 checks passed for DeathAdder V3 Wired (00B2) v1.03.00 (full parity)!")
print(f"  Livehook EXE : {OUT_LIVE} ({res_live['size']:,} B, SHA-256={res_live['sha256']})")
print(f"  Cave margin  : {0x2000DE00 - res_live['cave_end']} B free | sizes={res_live['code_sizes']}")
print(f"  Rollback EXE : {OUT_ROLL} ({res_roll['size']:,} B, SHA-256={res_roll['sha256']})")
