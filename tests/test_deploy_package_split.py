# Purpose: 배포 ZIP 을 메일 조각으로 나누는 빌더 `--split` 과 사내 합치기 줄이 맞는지 고정한다.

"""배포 ZIP 조각 나누기.

ZIP 이 메일 한 통에 들지 않으면 같은 ZIP 을 바이트째 나눠 조각마다 한 통씩 보내고, 사내는
`cmd /c copy /b` 한 줄로 이어 원래 ZIP 으로 되돌린 뒤 지금처럼 적용한다(런북 2-1 · 안내 5장).
조각을 이은 바이트가 원래 ZIP 과 한 바이트라도 다르면 사내 적용기가 송장 해시에서 멈추므로,
여기서는 이음 · 이름 · 실패 길과 문서의 줄이 빌더가 찍는 줄과 같은지를 본다.
"""

from __future__ import annotations

import hashlib
import os
import sys
import zipfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import build_deploy_package  # noqa: E402
from build_deploy_package import (  # noqa: E402
    DEFAULT_PARTS,
    SplitProblem,
    combine_line,
    main,
    piece_names,
    piece_sizes,
    sha256_of,
    split_archive,
)

RUNBOOK = PROJECT_ROOT / "docs" / "internal_update_runbook.md"
WSL_GUIDE = PROJECT_ROOT / "docs" / "wsl_dev_environment.md"


def _zip(folder: Path, *, payload: int = 70_001, name: str = "209901010000.zip") -> Path:
    """합성 배포 ZIP — 압축이 거의 안 되는 바이트로 크기를 맞춘다."""
    archive = folder / name
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as handle:
        handle.writestr("app.py", "# Purpose: 합성 견본.\n")
        handle.writestr("static/blob.bin", os.urandom(payload))
        handle.writestr("DEPLOY_MANIFEST.json", "{}")
    return archive


def _joined(pieces: list[Path]) -> bytes:
    return b"".join(piece.read_bytes() for piece in pieces)


def test_joining_the_pieces_gives_back_the_same_bytes_and_hash(tmp_path: Path) -> None:
    archive = _zip(tmp_path)
    original = archive.read_bytes()

    pieces = split_archive(archive)

    assert _joined(pieces) == original
    assert sha256_of(pieces) == hashlib.sha256(original).hexdigest() == sha256_of([archive])
    assert archive.read_bytes() == original, "나누기는 ZIP 을 읽기만 한다"
    joined = tmp_path / "joined.zip"
    joined.write_bytes(_joined(pieces))
    with zipfile.ZipFile(joined) as handle:
        assert handle.testzip() is None
        assert sorted(handle.namelist()) == ["DEPLOY_MANIFEST.json", "app.py", "static/blob.bin"]


def test_the_default_is_two_pieces_named_after_the_zip(tmp_path: Path) -> None:
    archive = _zip(tmp_path)

    pieces = split_archive(archive)

    assert DEFAULT_PARTS == 2
    assert [piece.name for piece in pieces] == ["209901010000.zip.001", "209901010000.zip.002"]
    assert all(piece.parent == tmp_path for piece in pieces)
    sizes = [piece.stat().st_size for piece in pieces]
    assert sum(sizes) == archive.stat().st_size
    assert max(sizes) - min(sizes) <= 1


@pytest.mark.parametrize("parts", [3, 5])
def test_the_part_count_can_change(tmp_path: Path, parts: int) -> None:
    archive = _zip(tmp_path)

    pieces = split_archive(archive, parts)

    assert [piece.name for piece in pieces] == piece_names(archive.name, parts)
    assert pieces[-1].name == f"209901010000.zip.{parts:03d}"
    assert _joined(pieces) == archive.read_bytes()


def test_piece_sizes_never_leave_an_empty_piece() -> None:
    """올림 나눗셈(조각마다 ⌈n/k⌉)은 끝 조각을 0 바이트로 남길 수 있다 — 10 바이트 · 6 조각."""
    assert piece_sizes(10, 6) == [2, 2, 2, 2, 1, 1]
    assert piece_sizes(10, 2) == [5, 5]
    assert piece_sizes(7, 7) == [1] * 7


def test_the_combine_line_names_every_piece_in_order() -> None:
    assert combine_line("209901010000.zip", 2) == (
        "cmd /c copy /y /b 209901010000.zip.001+209901010000.zip.002 209901010000.zip"
    )
    assert combine_line("x.zip", 3) == "cmd /c copy /y /b x.zip.001+x.zip.002+x.zip.003 x.zip"


@pytest.mark.parametrize("parts", [1, 0, -2])
def test_fewer_than_two_parts_is_refused(tmp_path: Path, parts: int) -> None:
    archive = _zip(tmp_path)

    with pytest.raises(SplitProblem, match="2 이상"):
        split_archive(archive, parts)
    assert sorted(path.name for path in tmp_path.iterdir()) == [archive.name]


def test_more_parts_than_bytes_or_the_name_width_is_refused(tmp_path: Path) -> None:
    archive = _zip(tmp_path, payload=10)
    size = archive.stat().st_size

    with pytest.raises(SplitProblem, match="바이트 수보다"):
        split_archive(archive, size + 1)
    with pytest.raises(SplitProblem, match="너무 많습니다"):
        split_archive(archive, 1000)
    assert sorted(path.name for path in tmp_path.iterdir()) == [archive.name]


def test_a_missing_file_a_non_zip_name_and_a_non_zip_body_are_refused(tmp_path: Path) -> None:
    with pytest.raises(SplitProblem, match="ZIP 이 없습니다"):
        split_archive(tmp_path / "209901010000.zip")

    renamed = _zip(tmp_path, name="209901010000.bin")
    with pytest.raises(SplitProblem, match=r"\.zip 으로 끝나는"):
        split_archive(renamed)

    fake = tmp_path / "fake.zip"
    fake.write_bytes(b"not a zip at all" * 100)
    with pytest.raises(SplitProblem, match="ZIP 으로 읽히지"):
        split_archive(fake)
    assert not list(tmp_path.glob("*.0[0-9][0-9]"))


def test_leftover_pieces_stop_the_split_before_writing(tmp_path: Path) -> None:
    """지난 세 조각 곁에 새 두 조각을 쓰면 옛 `.003` 이 남아 사내가 셋을 잇는다."""
    archive = _zip(tmp_path)
    split_archive(archive, 3)
    stale = {piece.name: piece.read_bytes() for piece in sorted(tmp_path.glob("*.zip.0*"))}

    with pytest.raises(SplitProblem, match="지난 조각") as caught:
        split_archive(archive, 2)

    assert "209901010000.zip.003" in str(caught.value)
    assert {piece.name: piece.read_bytes() for piece in tmp_path.glob("*.zip.0*")} == stale


def test_a_join_that_does_not_match_the_zip_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """조각 크기를 잘못 셈하면(합이 ZIP 보다 작음) 다시 읽어 이은 해시에서 멈춘다."""
    archive = _zip(tmp_path)
    monkeypatch.setattr(build_deploy_package, "piece_sizes", lambda total, parts: [1] * parts)

    with pytest.raises(SplitProblem, match="해시가 ZIP 과 다릅니다"):
        split_archive(archive)


def test_a_short_read_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archive = _zip(tmp_path)
    size = archive.stat().st_size
    monkeypatch.setattr(build_deploy_package, "piece_sizes", lambda total, parts: [size, 1])

    with pytest.raises(SplitProblem, match="끝이 먼저"):
        split_archive(archive)


def test_split_mode_skips_git_and_the_runbook_and_prints_the_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--split` 은 다 만든 ZIP 만 본다 — 태그를 단 ZIP 을 다시 만들 수 없어서다."""

    def _must_not_run(*_args: object, **_kwargs: object) -> object:
        raise AssertionError("--split 이 빌드 길을 탔다")

    for name in ("tracked_files", "source_problems", "runbook_stamp_mismatch", "git_output"):
        monkeypatch.setattr(build_deploy_package, name, _must_not_run)
    archive = _zip(tmp_path)
    whole = sha256_of([archive])

    assert main(["--split", str(archive)]) == 0

    out = capsys.readouterr().out
    pieces = sorted(tmp_path.glob("209901010000.zip.0*"))
    assert [piece.name for piece in pieces] == piece_names(archive.name, 2)
    assert f"sha256 {whole}" in out
    for piece in pieces:
        assert f"{piece.name} ({piece.stat().st_size:,} bytes) sha256 {sha256_of([piece])}" in out
    assert f"사내  {combine_line(archive.name, 2)}" in out
    assert "사내  (Get-FileHash 209901010000.zip).Hash" in out


def test_split_mode_failures_return_one_and_bad_flag_mixes_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archive = _zip(tmp_path)

    assert main(["--split", str(archive), "--parts", "1"]) == 1
    assert "나누지 않았습니다." in capsys.readouterr().err
    for argv in (
        ["--parts", "3"],
        ["--split", str(archive), "--no-tag"],
        ["--split", str(archive), "--out", str(tmp_path)],
        ["--split", str(archive), "--stamp", "209901010000"],
    ):
        with pytest.raises(SystemExit) as stopped:
            main(argv)
        assert stopped.value.code == 2
    assert not list(tmp_path.glob("*.zip.0*"))


def _section(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin : text.index(end, begin + len(start))]


def test_the_runbook_merge_lines_match_what_the_builder_prints() -> None:
    """런북 2-1 의 합치기 줄은 빌더가 찍는 `사내` 줄에서 stamp 만 자리표로 둔 꼴이다."""
    receive = _section(RUNBOOK.read_text(encoding="utf-8"), "### 2-1.", "### 2-2.")
    name = "<ZIP 파일명>.zip"

    assert combine_line(name, 2) in receive
    assert f"(Get-FileHash {name}).Hash" in receive
    assert "조각이 둘" in receive
    assert receive.index(combine_line(name, 2)) < receive.index("runbook_next.md")


def test_the_wsl_guide_splits_sends_pieces_and_hands_over_the_merge_lines() -> None:
    chapter = _section(WSL_GUIDE.read_text(encoding="utf-8"), "## 5. ", "\n## 6. ")

    assert "scripts/build_deploy_package.py --split ~/projects/Deploy/<STAMP>.zip" in chapter
    assert "<STAMP>.zip.001" in chapter
    assert "사내" in chapter and "Get-FileHash" in chapter
