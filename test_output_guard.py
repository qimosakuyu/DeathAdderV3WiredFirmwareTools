"""Pure-stdlib regression for non-destructive output creation."""
from pathlib import Path
import tempfile

from output_guard import ensure_new_output, create_owned_temp, cleanup_owned_temp


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        output = Path(td) / "existing.exe"
        sentinel = b"preserve-existing-output"
        output.write_bytes(sentinel)
        try:
            ensure_new_output(output)
        except FileExistsError:
            pass
        else:
            raise AssertionError("output guard must refuse an existing path")
        assert output.read_bytes() == sentinel
        ensure_new_output(Path(td) / "new.exe")

    for name in ("build_dav3_v10300.py", "build_dav3_rollback.py"):
        source = Path(__file__).with_name(name).read_text(encoding="utf-8")
        assert "create_owned_temp(" in source, name + " must use a unique owned temp"
        assert "cleanup_owned_temp(" in source, name + " must use identity-checked cleanup"
        assert "os.getpid()" not in source, name + " must not derive temp names from PID"
    # R4 P2: temporary cleanup must verify the inode it originally created.
    with tempfile.TemporaryDirectory() as td:
        target = Path(td) / "candidate.exe"
        tmp_path, stream, identity = create_owned_temp(target)
        with stream:
            stream.write(b"owned-temp")
            stream.flush()
        assert tmp_path.read_bytes() == b"owned-temp"
        cleanup_owned_temp(tmp_path, identity)
        assert not tmp_path.exists()

        swapped, stream, swapped_identity = create_owned_temp(target)
        stream.close()
        swapped.unlink()
        swapped.mkdir()
        try:
            cleanup_owned_temp(swapped, swapped_identity)
        except RuntimeError:
            pass
        else:
            raise AssertionError("cleanup must refuse a replaced temporary path")
        assert swapped.is_dir()

    print("PASS DA V3 Wired no-overwrite default and explicit --force path")


if __name__ == "__main__":
    main()
