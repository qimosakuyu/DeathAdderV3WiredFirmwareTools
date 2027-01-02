"""Offline Unicorn verification suite for DeathAdder V3 Wired (00B2) EP1_IN phase-lock + 1K late-read patch.
Strictly offline — never touches physical hardware or runs vendor flasher EXEs.
"""
from __future__ import annotations

import os
import struct
import sys
import tempfile
from pathlib import Path

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_SP,
)

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_dav3_sync_preview as builder

RET_SENTINEL = 0x2001FF00


class DAV3WSyncEmu:
    def __init__(self, fw_bytes: bytes):
        self.mu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.mu.mem_map(0x20000000, 0x20000)
        self.mu.mem_write(0x20000000, fw_bytes)
        self.mu.mem_map(0x04000000, 0x8000)
        self.mu.mem_map(0x40009000, 0x1000)   # CTIMER1
        self.mu.mem_map(0x4008C000, 0x1000)   # GPIO byte pin (PIO0_15 = 0x4008C00F)
        # Stub USB1_EP_TOKEN_FN_VA and 0x2000B19C to bx lr
        self.mu.mem_write(builder.USB1_EP_TOKEN_FN_VA, struct.pack("<H", 0x4770))
        self.mu.mem_write(0x2000B19C, struct.pack("<H", 0x4770))
        self.b19c_calls = 0

        def _hook_b19c(uc, addr, size, user_data):
            if addr == 0x2000B19C:
                self.b19c_calls += 1

        self.mu.hook_add(UC_HOOK_CODE, _hook_b19c, begin=0x2000B19C, end=0x2000B19E)

    def run_ep_hook(self, ep_idx: int, usb_speed: int, divider: int, init_cnt: int) -> tuple[int, int, int, int]:
        self.mu.mem_write(builder.STATE_STRUCT_VA + 9, bytes([usb_speed]))
        self.mu.mem_write(builder.STATE_STRUCT_VA + 0x1B, bytes([init_cnt]))
        self.mu.mem_write(builder.POLL_DIVIDER_VA, bytes([divider]))
        self.mu.reg_write(UC_ARM_REG_SP, 0x04007F00)
        self.mu.reg_write(UC_ARM_REG_LR, RET_SENTINEL | 1)
        self.mu.reg_write(UC_ARM_REG_R0, 0x04001234)
        self.mu.reg_write(UC_ARM_REG_R1, ep_idx)
        self.mu.reg_write(UC_ARM_REG_R2, 0)
        self.mu.emu_start(builder.EP1_HOOK_VA | 1, RET_SENTINEL)
        new_cnt = self.mu.mem_read(builder.STATE_STRUCT_VA + 0x1B, 1)[0]
        return (
            new_cnt,
            self.mu.reg_read(UC_ARM_REG_R0),
            self.mu.reg_read(UC_ARM_REG_R1),
            self.mu.reg_read(UC_ARM_REG_R2),
        )

    def step_fs_1k_subtick(self, subtick: int) -> tuple[int, int, int, int]:
        self.b19c_calls = 0
        self.mu.mem_write(builder.SUBTICK_CNT_VA, bytes([subtick]))
        self.mu.reg_write(UC_ARM_REG_SP, 0x04007F00)
        self.mu.reg_write(UC_ARM_REG_LR, RET_SENTINEL | 1)
        self.mu.emu_start(builder.FS_1K_ENTRY_VA | 1, RET_SENTINEL)
        flags = self.mu.mem_read(builder.STATE_STRUCT_VA + 0x1E, 1)[0]
        pio = self.mu.mem_read(0x4008C00F, 1)[0]
        nxt = self.mu.mem_read(builder.SUBTICK_CNT_VA, 1)[0]
        return flags, pio, nxt, self.b19c_calls


def run_all_tests() -> None:
    official = Path(os.environ.get("DAV3W_STOCK", str(builder.DEFAULT_OFFICIAL)))
    with tempfile.TemporaryDirectory() as td:
        fw, info = builder.build_sync_preview_exe(official, Path(td) / "preview.exe")

    emu = DAV3WSyncEmu(fw)

    # Test 1: HS 1K (div=8), out-of-phase cnt=6 -> EP1_IN (ep_idx=3) snaps cnt -> 1 & preserves r0..r2
    cnt, r0, r1, r2 = emu.run_ep_hook(ep_idx=3, usb_speed=2, divider=8, init_cnt=6)
    assert cnt == 1 and r0 == 0x04001234 and r1 == 3 and r2 == 0, f"T1 failed: {(cnt, hex(r0), r1, r2)}"
    print("[PASS] T1: HS 1K (div=8) EP1_IN snaps out-of-phase cnt 6 -> 1 (preserves r0..r2)")

    # Test 2: HS 4K/2K/500/125Hz phase-lock on EP1_IN
    for div in (2, 4, 16, 64):
        cnt, _, _, _ = emu.run_ep_hook(ep_idx=3, usb_speed=2, divider=div, init_cnt=div - 1)
        assert cnt == 1, f"T2 failed for div={div}: cnt={cnt}"
    print("[PASS] T2: HS 4K/2K/500/125Hz EP1_IN phase-locks cnt -> 1")

    # Test 3: HS 8K (div=1) untouched
    cnt, _, _, _ = emu.run_ep_hook(ep_idx=3, usb_speed=2, divider=1, init_cnt=0)
    assert cnt == 0, f"T3 failed: 8K modified cnt -> {cnt}"
    print("[PASS] T3: HS 8K (div=1) untouched")

    # Test 4: Non-EP1_IN and Full-Speed mode untouched
    for ep, spd in ((2, 2), (4, 2), (5, 2), (3, 0)):
        cnt, _, _, _ = emu.run_ep_hook(ep_idx=ep, usb_speed=spd, divider=8, init_cnt=5)
        assert cnt == 5, f"T4 failed for ep={ep}, spd={spd}: cnt={cnt}"
    print("[PASS] T4: Non-EP1_IN and Full-Speed mode untouched by EP1_IN hook")

    # Test 5: Full-Speed 1 kHz 19-subtick trace: stock B19C @0 & @10, bg 200..500 us, SYNC 750 us, SPI+HID 800 us, wrap @19
    emu.mu.mem_write(builder.STATE_STRUCT_VA, bytes([0x20]))
    emu.mu.mem_write(builder.STATE_STRUCT_VA + 0x1E, bytes([0x02]))
    emu.mu.mem_write(0x4008C00F, bytes([0x01]))
    events = {}
    for t in range(19):
        events[t] = emu.step_fs_1k_subtick(t)
    assert events[0][3] == 1, f"subtick 0 should call B19C: {events[0]}"
    assert events[3][0] == 0x02 and events[3][1] == 1, f"subtick 3 should be NOP: {events[3]}"
    assert (events[4][0] & 0x10) == 0x10, f"subtick 4 (200us) should set bg bit4: {events[4]}"
    assert (events[10][0] & 0x10) == 0x00 and events[10][3] == 1, f"subtick 10 (500us) should clr bit4 & call B19C: {events[10]}"
    assert events[15][1] == 0 and (events[15][0] & 0x02) == 0, f"subtick 15 (750us) should pulse SYNC: {events[15]}"
    assert (events[16][0] & 0x01) == 0x01, f"subtick 16 (800us) should trigger SPI/HID bit0: {events[16]}"
    assert (events[18][0] & 0x01) == 0 and events[18][1] == 1 and events[18][2] == 0, f"subtick 18 wrap failed: {events[18]}"
    print("[PASS] T5: FS 1 kHz 19-subtick trace: B19C @0/@10, bg 200..500 us, SYNC 750 us, SPI+HID 800 us, wrap @19 OK")

    # Test 6: End-to-end HS 1K div=8 phase-lock -> burst lands on microframe 7 (937.5 us, 62.5 us before T=8 IN)
    cnt, _, _, _ = emu.run_ep_hook(ep_idx=3, usb_speed=2, divider=8, init_cnt=6)
    burst_mf = None
    for mf in range(1, 9):
        cnt += 1
        if cnt >= 8:
            burst_mf = mf
            cnt = 0
            break
    assert burst_mf == 7, f"T6 failed: expected burst at microframe 7, got {burst_mf}"
    print("[PASS] T6: HS 1K div=8 phase-lock places burst at microframe 7 (937.5 us, 62.5 us before T=8 IN)")
    print("ALL 6 DEATHADDER V3 WIRED SYNC + LATE-READ TESTS PASSED!")


if __name__ == "__main__":
    run_all_tests()
