"""Offline builder for DeathAdder V3 Wired (00B2, v1.02.00_r1 -> v1.03.00, NXP LPC5528 + PAW3950):
  Stacks on top of build_dav3_v10300.py (20K FPS + Motion Sync OFF + 0B:86 unlock) and adds:
    1) High-Speed USB 2.0 EP1_IN microframe phase-lock at 0x20000130 (aligns [0x0400060E+0x1B] = 1
       on EP1_IN completion when HS mode==2 and polling divider > 1: 4K/2K/1K/500/125Hz,
       eliminating 0..875 us random plug-in phase-slip; 8K divider==1 untouched).
    2) Full-Speed USB 1.1 1 kHz late-read dispatcher at 0x20000168 (hooks 0x20006EF0, preserves
       stock 0x2000B19C calls at subtick 0 & 10, moves background bit4 to 200..500 us, and shifts
       PIO0_15 SYNC + PAW3950 SPI/HID burst from 150/200 us to 750/800 us, cutting ~600 us latency).

Strictly offline. Never runs any updater EXE, never touches physical hardware,
never overwrites official input. physical_flash_verified = False.
"""
from __future__ import annotations

import os
import argparse
import hashlib
import io
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_dav3_v10300 as base_builder

BASE = 0x20000000
SIZE = 56832  # 0xDE00

# Unused vector-tail zero cave (IRQ60..111 padding, verified all-zero & unreferenced)
CAVE_VA = 0x20000130
CAVE_END = 0x20000200
EP1_HOOK_VA = 0x20000130
FS_1K_HOOK_VA = 0x20000168

# Verified stock addresses in DeathAdderV3_00B2 v1.02.00_r1
USB1_EP_LOOP_BL_VA = 0x20005148       # bl #0x20004c34 (USB_DeviceLpc3511IpInterruptToken)
USB1_EP_TOKEN_FN_VA = 0x20004C34

FS_1K_ENTRY_VA = 0x20006EF0           # push {r4, lr}; ldr r4, [pc, #0x94]
FS_1K_B19C_VA = 0x20006F0C            # bl #0x2000b19c ; b 0x20006f66
FS_1K_SYNC_VA = 0x20006F20            # PIO0_15 SYNC start
FS_1K_BURST_VA = 0x20006F40           # set bit0 (SPI burst + HID load)
FS_1K_CLR0_PIO1_VA = 0x20006F4A       # clr bit0 + PIO0_15=1
FS_1K_BG_SET_VA = 0x20006F5C          # set bit4 (background)
FS_1K_EPILOGUE_VA = 0x20006F66        # inc subtick, wrap @19, CTIMER1->IR |= 1, pop {r4, pc}

STATE_STRUCT_VA = 0x0400060E          # +0x09=usb_speed (2=HS, 0=FS), +0x1B=sof_div_cnt, +0x1E=flags
SUBTICK_CNT_VA = 0x04000A30           # 0..18 subtick counter
POLL_DIVIDER_VA = 0x04000B74          # 8K=1, 4K=2, 2K=4, 1K=8, 500=16, 125=64

DEFAULT_OFFICIAL = Path(os.environ.get("RAZER_OFFICIAL_DIR", ".")) / "DeathAdderV3_00B2_FirmwareUpdater_v1.02.00_r1.exe"


def encode_movw(rd: int, imm16: int) -> bytes:
    imm4 = (imm16 >> 12) & 0xF
    i = (imm16 >> 11) & 1
    imm3 = (imm16 >> 8) & 0x7
    imm8 = imm16 & 0xFF
    hw1 = 0xF240 | (i << 10) | imm4
    hw2 = (imm3 << 12) | (rd << 8) | imm8
    return struct.pack("<HH", hw1, hw2)


def encode_movt(rd: int, imm16: int) -> bytes:
    imm4 = (imm16 >> 12) & 0xF
    i = (imm16 >> 11) & 1
    imm3 = (imm16 >> 8) & 0x7
    imm8 = imm16 & 0xFF
    hw1 = 0xF2C0 | (i << 10) | imm4
    hw2 = (imm3 << 12) | (rd << 8) | imm8
    return struct.pack("<HH", hw1, hw2)


def assemble_ep1_in_phaselock(base_va: int) -> bytes:
    """Thumb-2 ep1_in_phaselock(r0=usb_state, r1=ep_idx, r2=is_setup):
    Preserves r0, r1, r2, lr (uses only scratch r3, r12) and tail-branches to USB1_EP_TOKEN_FN_VA.
    """
    code = bytearray()
    code += struct.pack("<H", 0x2903)             # cmp r1, #3
    bne1_off = len(code)
    code += struct.pack("<H", 0xD100)             # bne.n tail
    code += encode_movw(3, STATE_STRUCT_VA & 0xFFFF)
    code += encode_movt(3, (STATE_STRUCT_VA >> 16) & 0xFFFF)
    code += struct.pack("<HH", 0xF893, 0xC009)    # ldrb.w r12, [r3, #9]
    code += struct.pack("<HH", 0xF1BC, 0x0F02)    # cmp.w r12, #2
    bne2_off = len(code)
    code += struct.pack("<H", 0xD100)             # bne.n tail
    code += encode_movw(12, POLL_DIVIDER_VA & 0xFFFF)
    code += encode_movt(12, (POLL_DIVIDER_VA >> 16) & 0xFFFF)
    code += struct.pack("<HH", 0xF89C, 0xC000)    # ldrb.w r12, [r12, #0]
    code += struct.pack("<HH", 0xF1BC, 0x0F01)    # cmp.w r12, #1
    bls_off = len(code)
    code += struct.pack("<H", 0xD900)             # bls.n tail
    code += struct.pack("<HH", 0xF04F, 0x0C01)    # mov.w r12, #1
    code += struct.pack("<HH", 0xF883, 0xC01B)    # strb.w r12, [r3, #0x1B]

    tail_off = len(code)
    for b_off, base_op in ((bne1_off, 0xD100), (bne2_off, 0xD100), (bls_off, 0xD900)):
        rel = (tail_off - (b_off + 4)) // 2
        assert 0 <= rel <= 127
        struct.pack_into("<H", code, b_off, base_op | (rel & 0xFF))

    code += base_builder.encode_thumb_bw(base_va + tail_off, USB1_EP_TOKEN_FN_VA)
    assert base_va + len(code) <= FS_1K_HOOK_VA, f"EP1 hook overlaps FS1K hook: 0x{base_va+len(code):X}"
    return bytes(code)


def assemble_fs_1k_lateread(base_va: int) -> bytes:
    """Replacement FS 1 kHz CTIMER1 callback dispatcher reusing stock action blocks:
      subtick  0 (  0 us): stock bl 0x2000B19C (0x20006F0C)
      subtick  4 (200 us): set bit4 background early (0x20006F5C)
      subtick 10 (500 us): clr bit4 background + stock bl 0x2000B19C (0x20006F0C)
      subtick 15 (750 us): PIO0_15 SYNC start (0x20006F20)
      subtick 16 (800 us): set bit0 SPI burst + HID load (0x20006F40, -600 us latency)
      subtick 18 (900 us): clr bit0 + PIO0_15=1 (0x20006F4A)
      others             : stock epilogue (0x20006F66: inc, wrap@19, CTIMER1->IR|=1, pop {r4, pc})
    """
    code = bytearray()
    code += struct.pack("<H", 0xB510)             # push {r4, lr}
    code += encode_movw(4, SUBTICK_CNT_VA & 0xFFFF)
    code += encode_movt(4, (SUBTICK_CNT_VA >> 16) & 0xFFFF)
    code += struct.pack("<H", 0x7820)             # ldrb r0, [r4, #0]

    # Helper: emit cmp r0, #imm ; bne +4 ; b.w target
    def emit_case(val: int, target_va: int) -> None:
        code.extend(struct.pack("<H", 0x2800 | (val & 0xFF)))  # cmp r0, #val
        code.extend(struct.pack("<H", 0xD101))                 # bne +2 (skip 4-byte b.w: pc+4+2 = +6)
        code.extend(base_builder.encode_thumb_bw(base_va + len(code), target_va))

    emit_case(0, FS_1K_B19C_VA)
    emit_case(4, FS_1K_BG_SET_VA)
    emit_case(15, FS_1K_SYNC_VA)
    emit_case(16, FS_1K_BURST_VA)
    emit_case(18, FS_1K_CLR0_PIO1_VA)

    # subtick 10: clr bit4 of [STATE_STRUCT_VA + 0x1E], then b.w FS_1K_B19C_VA
    code += struct.pack("<H", 0x280A)             # cmp r0, #10
    bne10_off = len(code)
    code += struct.pack("<H", 0xD100)             # bne.n default (patched below)
    code += encode_movw(0, STATE_STRUCT_VA & 0xFFFF)
    code += encode_movt(0, (STATE_STRUCT_VA >> 16) & 0xFFFF)
    code += struct.pack("<H", 0x7F81)             # ldrb r1, [r0, #0x1E]
    code += struct.pack("<HH", 0xF021, 0x0110)    # bic.w r1, r1, #0x10
    code += struct.pack("<H", 0x7781)             # strb r1, [r0, #0x1E]
    code += base_builder.encode_thumb_bw(base_va + len(code), FS_1K_B19C_VA)

    default_off = len(code)
    rel = (default_off - (bne10_off + 4)) // 2
    assert 0 <= rel <= 127
    struct.pack_into("<H", code, bne10_off, 0xD100 | (rel & 0xFF))
    code += base_builder.encode_thumb_bw(base_va + default_off, FS_1K_EPILOGUE_VA)

    assert base_va + len(code) <= CAVE_END, f"FS1K hook overflows cave: 0x{base_va+len(code):X}"
    return bytes(code)


def apply_sync_patches_to_fw(fw_v10300: bytes) -> tuple[bytes, dict]:
    fw = bytearray(fw_v10300)
    assert len(fw) == SIZE

    cave_off = CAVE_VA - BASE
    cave_end_off = CAVE_END - BASE
    assert all(b == 0 for b in fw[cave_off:cave_end_off]), "Vector-tail cave not zero!"

    bl_off = USB1_EP_LOOP_BL_VA - BASE
    expected_bl = base_builder.encode_thumb_bl(USB1_EP_LOOP_BL_VA, USB1_EP_TOKEN_FN_VA)
    assert bytes(fw[bl_off : bl_off + 4]) == expected_bl, "Stock EP loop BL mismatch!"

    fs_off = FS_1K_ENTRY_VA - BASE
    assert bytes(fw[fs_off : fs_off + 4]) == bytes([0x10, 0xB5, 0x25, 0x4C]), "Stock FS 1K prologue mismatch!"

    ep1_code = assemble_ep1_in_phaselock(EP1_HOOK_VA)
    fs1k_code = assemble_fs_1k_lateread(FS_1K_HOOK_VA)

    fw[EP1_HOOK_VA - BASE : EP1_HOOK_VA - BASE + len(ep1_code)] = ep1_code
    fw[FS_1K_HOOK_VA - BASE : FS_1K_HOOK_VA - BASE + len(fs1k_code)] = fs1k_code
    fw[bl_off : bl_off + 4] = base_builder.encode_thumb_bl(USB1_EP_LOOP_BL_VA, EP1_HOOK_VA)
    fw[fs_off : fs_off + 4] = base_builder.encode_thumb_bw(FS_1K_ENTRY_VA, FS_1K_HOOK_VA)

    info = {
        "ep1_va": f"0x{EP1_HOOK_VA:08X}",
        "ep1_bytes": len(ep1_code),
        "fs1k_va": f"0x{FS_1K_HOOK_VA:08X}",
        "fs1k_bytes": len(fs1k_code),
        "cave_used": (FS_1K_HOOK_VA + len(fs1k_code)) - CAVE_VA,
        "cave_total": CAVE_END - CAVE_VA,
        "fw_size": len(fw),
        "physical_flash_verified": False,
    }
    return bytes(fw), info


def build_sync_preview_exe(official_path: Path, output_path: Path) -> tuple[bytes, dict]:
    with tempfile.TemporaryDirectory() as td:
        v103_exe = Path(td) / "dav3_v10300_base.exe"
        base_builder.build_dav3_v10300(official_path, v103_exe, force=True)
        raw = v103_exe.read_bytes()

    orig_zip_len, = struct.unpack_from("<Q", raw, base_builder.ZIP_LEN_OFFSET)
    orig_zip_bytes = raw[base_builder.ZIP_START_OFFSET : base_builder.ZIP_START_OFFSET + orig_zip_len]
    orig_zf = zipfile.ZipFile(io.BytesIO(orig_zip_bytes), "r")
    orig_res = orig_zf.read("DeviceUpdater.resources")
    entries = base_builder.parse_dotnet_resources(orig_res)

    base_va, fw_v10300, va_to_line, _ = base_builder.decode_ihex_entries(entries, "DevFWLine")
    assert base_va == BASE and len(fw_v10300) == SIZE

    fw_final, info = apply_sync_patches_to_fw(fw_v10300)

    # Diff fw_v10300 -> fw_final and patch DeviceUpdater.resources in-place
    new_res = bytearray(orig_res)
    by_line: dict[str, list[tuple[int, int, int]]] = {}
    for off in range(SIZE):
        if fw_final[off] != fw_v10300[off]:
            k, idx = va_to_line[BASE + off]
            by_line.setdefault(k, []).append((idx, fw_v10300[off], fw_final[off]))

    for k, mods in by_line.items():
        ent = entries[k]
        orig_line = ent["val"]
        stripped = orig_line.rstrip("\r\n")
        eol = orig_line[len(stripped):]
        rec = bytearray(bytes.fromhex(stripped[1:]))
        for idx, old_b, new_b in mods:
            assert rec[4 + idx] == old_b
            rec[4 + idx] = new_b
        rec[-1] = (-sum(rec[:-1])) & 0xFF
        new_line_bytes = (":" + rec.hex().upper() + eol).encode("utf-8")
        assert len(new_line_bytes) == ent["str_len"]
        new_res[ent["str_offset"] : ent["str_offset"] + len(new_line_bytes)] = new_line_bytes

    out_zip_io = io.BytesIO()
    with zipfile.ZipFile(out_zip_io, "w") as out_zf:
        for zi_in in orig_zf.infolist():
            member_data = bytes(new_res) if zi_in.filename == "DeviceUpdater.resources" else orig_zf.read(zi_in.filename)
            zi = zipfile.ZipInfo(filename=zi_in.filename, date_time=zi_in.date_time)
            zi.compress_type = zi_in.compress_type
            zi.external_attr = zi_in.external_attr
            out_zf.writestr(zi, member_data, compress_type=zi_in.compress_type)
    new_zip_bytes = out_zip_io.getvalue()

    pe_stub = bytearray(raw[: base_builder.ZIP_START_OFFSET])
    struct.pack_into("<Q", pe_stub, base_builder.ZIP_LEN_OFFSET, len(new_zip_bytes))
    pe_off, = struct.unpack_from("<I", pe_stub, 0x3C)
    csum_off = pe_off + 24 + 64
    struct.pack_into("<I", pe_stub, csum_off, 0)
    full = bytearray(pe_stub) + new_zip_bytes
    csum = base_builder.calc_pe_checksum(bytes(full))
    struct.pack_into("<I", full, csum_off, csum)

    output_path.write_bytes(bytes(full))
    info["patched_extra_lines"] = len(by_line)
    info["exe_size"] = len(full)
    info["exe_sha256"] = hashlib.sha256(full).hexdigest()
    return fw_final, info


def main() -> None:
    ap = argparse.ArgumentParser(description="Build DeathAdder V3 Wired (00B2) EP1_IN phase-lock + 1K late-read preview EXE")
    ap.add_argument("--official", type=Path, default=DEFAULT_OFFICIAL)
    ap.add_argument("--out", type=Path, default=HERE / "DeathAdderV3_00B2_v1.03.00_sync_lateread_preview.exe")
    args = ap.parse_args()

    _, info = build_sync_preview_exe(args.official, args.out)
    print(f"BUILD OK: {args.out}")
    print(f"  Size   : {info['exe_size']:,} B")
    print(f"  SHA256 : {info['exe_sha256']}")
    print(f"  Cave   : 0x{CAVE_VA:08X} ({info['cave_used']} B used / {info['cave_total']} B free; EP1={info['ep1_bytes']} B, FS1K={info['fs1k_bytes']} B)")
    print(f"  Lines  : +{info['patched_extra_lines']} iHex lines on top of v1.03.00 (image size unchanged: {info['fw_size']} B)")
    print(f"  physical_flash_verified: {info['physical_flash_verified']}")


if __name__ == "__main__":
    main()
