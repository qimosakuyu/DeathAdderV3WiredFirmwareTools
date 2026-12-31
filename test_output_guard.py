"""Pure-stdlib regression for non-destructive output creation."""
from pathlib import Path
import tempfile

from output_guard import ensure_new_output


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

    source = Path(__file__).with_name("build_dav3_v10300.py").read_text(encoding="utf-8")
    assert "if not force:\n        ensure_new_output(output_path)" in source
    assert "os.link(tmp_path, output_path)" in source
    assert "if force:\n            os.replace(tmp_path, output_path)" in source
    print("PASS DA V3 Wired no-overwrite default and explicit --force path")


if __name__ == "__main__":
    main()
