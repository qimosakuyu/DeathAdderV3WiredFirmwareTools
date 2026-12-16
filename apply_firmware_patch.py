
"""Offline VFP1 patch application. Never runs or flashes an updater."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import zipfile

PINS = [{'release': 'DeathAdderV3-Wired-00B2-v1.03.00-r4', 'official': {'name': 'DeathAdderV3_00B2_FirmwareUpdater_v1.02.00_r1.exe', 'bytes': 14040312, 'sha256': 'd71637d12aa8b0d29ad6e4f359746823b6c8288b08df22865c69749a2d5a04de'}, 'modes': {'livehook': {'patch': 'livehook.vfp', 'patch_bytes': 34503, 'patch_sha256': 'e7ecb52ca488b3aee732171a4e4fa0c1483715f41361ac53dc66326e09196810', 'output': 'DeathAdderV3_00B2_v1.03.00_livehook.exe', 'output_bytes': 14030689, 'output_sha256': '42654b6ff0c62bd8df5292149dce7821f76c1fbd00a703c5589289a75f6c2315'}, 'rollback': {'patch': 'rollback.vfp', 'patch_bytes': 7260, 'patch_sha256': '8b1170d0b02d6aa3906a756bf0c744da27986240e3822bde2f43c932102c54ff', 'output': 'DeathAdderV3_00B2_StockRollback_v1.02.00_r1.exe', 'output_bytes': 14030316, 'output_sha256': '622fc3bc4c77630735fe3f4ab7b4077c156552423429264bf1a69c78582cc2ca'}}, 'asset': {'name': 'DeathAdderV3-Wired-00B2-v1.03.00-r4-patches.zip', 'bytes': 41738, 'sha256': '3aeb06c24dabc2b360a67ea64415a233520c84e8e718241dbafff88578c4511b'}}]
HDR = struct.Struct("<4sII32s32s")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def fail(msg):
    raise ValueError(msg)

def check_blob(data, size, digest, label):
    if len(data) != size or sha(data) != digest:
        fail(f"{label}: length or SHA-256 mismatch")

def apply(src, blob, limit):
    if len(blob) < HDR.size:
        fail("truncated header")
    magic, size, expected, source_sha, output_sha = HDR.unpack_from(blob)
    if magic != b"VFP1" or size != len(src) or expected != limit or source_sha.hex() != sha(src):
        fail("patch header does not match the pinned source and output size")
    out = bytearray()
    cur = HDR.size
    while cur < len(blob):
        op = blob[cur:cur+1]
        cur += 1
        width = {b"A":4, b"C":8}.get(op)
        if width is None or cur + width > len(blob):
            fail("unknown or truncated record")
        count, = struct.unpack_from("<I",blob,cur)
        if not count or len(out) + count > expected:
            fail("invalid output length")
        if op == b"A":
            cur += 4
            if cur + count > len(blob):
                fail("truncated literal")
            out.extend(blob[cur:cur+count])
            cur += count
        else:
            off, = struct.unpack_from("<I",blob,cur+4)
            cur += 8
            if off + count > len(src):
                fail("invalid copy window")
            out.extend(src[off:off+count])
    check_blob(out,expected,output_sha.hex(),"VFP1 output")
    return out

def read_pinned(path, size, digest, label):
    if not path.is_file() or path.stat().st_size != size:
        fail(f"{label}: unexpected file size")
    data=path.read_bytes()
    check_blob(data,size,digest,label)
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path)
    p.add_argument("official",type=Path)
    p.add_argument("mode",choices=("livehook","rollback"))
    p.add_argument("out_dir",type=Path,help="Existing directory; output filename is chosen automatically")
    a=p.parse_args()
    if not a.bundle.is_file():
        fail("bundle not found")
    if a.bundle.stat().st_size > max(x["asset"]["bytes"] for x in PINS):
        fail("bundle size out of range")
    raw=a.bundle.read_bytes()
    pin=next((x for x in PINS if (len(raw),sha(raw))==(x["asset"]["bytes"],x["asset"]["sha256"])), None)
    if pin is None:
        fail("unknown or changed bundle")
    src=read_pinned(a.official,pin["official"]["bytes"],pin["official"]["sha256"],"official updater")
    m=pin["modes"][a.mode]
    if not a.out_dir.is_dir():
        fail("output directory must already exist")
    target=a.out_dir/m["output"]
    if os.path.lexists(target):
        fail("output already exists; refusing to overwrite")
    import io
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if z.getinfo(m["patch"]).file_size != m["patch_bytes"]:
            fail("patch entry size mismatch")
        blob=z.read(m["patch"])
    check_blob(blob,m["patch_bytes"],m["patch_sha256"],"patch")
    out=apply(src,blob,m["output_bytes"])
    check_blob(out,m["output_bytes"],m["output_sha256"],"pinned output")
    fd,temp=tempfile.mkstemp(prefix=".vfp-",suffix=".tmp",dir=a.out_dir)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(out)
            f.flush()
            os.fsync(f.fileno())
        read_pinned(Path(temp),m["output_bytes"],m["output_sha256"],"written file")
        if os.name=="nt":
            os.rename(temp,target)  # Windows rename does not overwrite an existing destination.
        else:
            os.link(temp,target)  # Atomic creation with no overwrite on POSIX.
    finally:
        Path(temp).unlink(missing_ok=True)
    print(f"{target.name}  {m['output_bytes']} B  {m['output_sha256']}")
    print("Verified offline only; no updater was run.")

if __name__=="__main__":
    try:
        main()
    except (OSError,ValueError,zipfile.BadZipFile) as exc:
        raise SystemExit(str(exc))
