from pathlib import Path


def test_tmp(tmp_path: Path) -> None:
    p = tmp_path / "x.txt"
    p.write_text("ok", encoding="utf-8")
    assert p.read_text(encoding="utf-8") == "ok"
