# Purpose: 배포 ZIP 을 메일 조각으로 나누는 빌더 `--split` 과 사내 합치기 줄이 맞는지 고정한다.

"""배포 ZIP 조각 나누기.

ZIP 이 메일 한 통에 들지 않으면 같은 ZIP 을 바이트째 나눠 조각마다 한 통씩 보내고, 사내는
`cmd /c copy /b` 한 줄로 이어 원래 ZIP 으로 되돌린 뒤 지금처럼 적용한다(런북 2-1 · 안내 5장).
조각을 이은 바이트가 원래 ZIP 과 한 바이트라도 다르면 사내 적용기가 송장 해시에서 멈추므로,
여기서는 이음 · 이름 · 실패 길과 문서의 줄이 빌더가 찍는 줄과 같은지를 본다. 조각 메일마다 같은
본문 파일(사내 두 줄 · 끝 줄 ZIP sha256, CRLF)도 그 줄 그대로인지 본다. 조각 수는 크기로 정한다 —
조각마다 `MAX_PIECE_BYTES` 이하가 되는 가장 적은 수(시험은 상한을 작게 바꿔 낀다)이고 `--parts` 가
덮는다.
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
    MAX_PIECE_BYTES,
    SplitProblem,
    combine_line,
    mail_body_path,
    main,
    merge_lines,
    piece_count,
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

    pieces = split_archive(archive, 2)

    assert _joined(pieces) == original
    assert sha256_of(pieces) == hashlib.sha256(original).hexdigest() == sha256_of([archive])
    assert archive.read_bytes() == original, "나누기는 ZIP 을 읽기만 한다"
    joined = tmp_path / "joined.zip"
    joined.write_bytes(_joined(pieces))
    with zipfile.ZipFile(joined) as handle:
        assert handle.testzip() is None
        assert sorted(handle.namelist()) == ["DEPLOY_MANIFEST.json", "app.py", "static/blob.bin"]


def test_two_pieces_are_named_after_the_zip(tmp_path: Path) -> None:
    archive = _zip(tmp_path)

    pieces = split_archive(archive, 2)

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


@pytest.mark.parametrize(
    ("total", "expected"),
    [
        (1, 1),
        (MAX_PIECE_BYTES, 1),
        (MAX_PIECE_BYTES + 1, 2),
        (2 * MAX_PIECE_BYTES, 2),
        (3 * MAX_PIECE_BYTES + 1, 4),
        (4 * MAX_PIECE_BYTES, 4),
        (4 * MAX_PIECE_BYTES + 1, 5),
    ],
)
def test_the_piece_count_is_the_fewest_pieces_under_the_limit(total: int, expected: int) -> None:
    """조각 수는 조각마다 상한 이하가 되는 가장 적은 수다 — 고르게 나눈 가장 큰 조각도 상한 이하."""
    assert MAX_PIECE_BYTES == 14_226_096, "지난 배포에서 메일 한 통에 붙여 보낸 조각 크기"
    parts = piece_count(total, MAX_PIECE_BYTES)

    assert parts == expected
    assert max(piece_sizes(total, parts)) <= MAX_PIECE_BYTES
    if parts > 1:
        assert max(piece_sizes(total, parts - 1)) > MAX_PIECE_BYTES, "하나 적으면 상한을 넘는다"


def test_a_zip_under_four_limits_splits_into_four_pieces_each_under_the_limit(
    tmp_path: Path,
) -> None:
    archive = _zip(tmp_path)
    size = archive.stat().st_size
    limit = -(-size // 4)

    pieces = split_archive(archive, limit=limit)

    assert [piece.name for piece in pieces] == piece_names(archive.name, 4)
    assert all(piece.stat().st_size <= limit for piece in pieces)
    assert _joined(pieces) == archive.read_bytes()
    lines = _body_lines(archive)
    assert lines[0].decode("ascii") == (
        "cmd /c copy /y /b 209901010000.zip.001+209901010000.zip.002+209901010000.zip.003"
        "+209901010000.zip.004 209901010000.zip"
    )
    assert lines[1].decode("ascii") == "(Get-FileHash 209901010000.zip).Hash"
    assert lines[2].decode("ascii") == sha256_of([archive])


@pytest.mark.parametrize(("slack", "expected"), [(0, 0), (1, 0), (-1, 2)])
def test_a_zip_at_the_limit_is_one_mail_and_one_byte_over_is_two(
    tmp_path: Path, slack: int, expected: int
) -> None:
    """상한과 같은 ZIP 은 나누지 않는다(조각 · 본문 파일 없음) — 한 바이트 넘으면 두 조각."""
    archive = _zip(tmp_path)
    size = archive.stat().st_size

    pieces = split_archive(archive, limit=size + slack)

    assert len(pieces) == expected
    names = sorted(path.name for path in tmp_path.iterdir())
    if expected:
        assert names == sorted(
            [archive.name, mail_body_path(archive).name, *piece_names(archive.name, 2)]
        )
    else:
        assert names == [archive.name]


def test_a_zip_that_fits_one_mail_is_left_whole_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    archive = _zip(tmp_path)
    size = archive.stat().st_size
    monkeypatch.setattr(build_deploy_package, "MAX_PIECE_BYTES", size)

    assert main(["--split", str(archive)]) == 0

    out = capsys.readouterr().out
    assert f"나눔 없음  ZIP 크기 {size:,} bytes ≤ 조각 상한 {size:,} bytes — 메일 한 통." in out
    assert "사내  " not in out
    assert sorted(path.name for path in tmp_path.iterdir()) == [archive.name]


def test_leftover_pieces_stop_even_a_zip_that_fits_one_mail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """나누지 않는 판에서도 옛 조각 · 본문 파일이 남으면 멈춘다 — 남은 채 「나눔 없음」 으로 끝나면
    안내의 `scp <STAMP>.zip.*` 가 옛 조각을 함께 넘긴다."""
    archive = _zip(tmp_path)
    split_archive(archive, 2)
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    monkeypatch.setattr(build_deploy_package, "MAX_PIECE_BYTES", archive.stat().st_size)

    with pytest.raises(SplitProblem, match="지난 조각") as caught:
        split_archive(archive, limit=archive.stat().st_size)
    assert "209901010000.zip.002" in str(caught.value)
    assert main(["--split", str(archive)]) == 1

    captured = capsys.readouterr()
    assert "나누지 않았습니다." in captured.err and "209901010000.zip.mail.txt" in captured.err
    assert "나눔 없음" not in captured.out
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


def test_the_parts_flag_overrides_the_size_count_and_warns_over_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    archive = _zip(tmp_path)
    size = archive.stat().st_size
    monkeypatch.setattr(build_deploy_package, "MAX_PIECE_BYTES", -(-size // 4))

    assert main(["--split", str(archive), "--parts", "2"]) == 0

    out = capsys.readouterr().out
    assert "조각 수  2 (--parts)" in out
    assert "주의  가장 큰 조각" in out
    assert f"사내  {combine_line(archive.name, 2)}" in out
    assert sorted(tmp_path.glob("209901010000.zip.0*")) == [
        tmp_path / name for name in piece_names(archive.name, 2)
    ]


def _body_lines(archive: Path) -> list[bytes]:
    """본문 파일을 바이트로 읽어 CRLF 로 가른 줄 — 끝 CRLF 뒤 빈 조각은 뺀다."""
    raw = mail_body_path(archive).read_bytes()
    assert raw.endswith(b"\r\n")
    return raw[: -len(b"\r\n")].split(b"\r\n")


@pytest.mark.parametrize("parts", [2, 3])
def test_the_mail_body_file_holds_the_two_lines_and_the_zip_hash_in_crlf(
    tmp_path: Path, parts: int
) -> None:
    """사용자가 서피스 메모장에서 열어 두 통 본문에 통째로 붙인다 — 터미널 화면에서 복사하지
    않는다.
    """
    archive = _zip(tmp_path)

    pieces = split_archive(archive, parts)

    body = mail_body_path(archive)
    assert body.name == "209901010000.zip.mail.txt"
    assert body.parent == tmp_path
    raw = body.read_bytes()
    assert raw.isascii()
    assert raw.count(b"\n") == raw.count(b"\r\n") == 3, "줄마다 CRLF, 맨 LF 없음"
    assert raw.count(b"\r") == 3
    lines = _body_lines(archive)
    assert [line.decode("ascii") for line in lines[:2]] == merge_lines(archive.name, parts)
    assert lines[0].decode("ascii") == combine_line(archive.name, parts)
    assert lines[2].decode("ascii") == sha256_of([archive]) == sha256_of(pieces)
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        [archive.name, body.name, *piece_names(archive.name, parts)]
    )


def test_a_leftover_mail_body_alone_stops_the_split_before_writing(tmp_path: Path) -> None:
    """옛 본문 파일은 옛 조각 수의 합치기 줄을 싣는다 — 조각만 지우고 남겨도 쓰기 전에 멈춘다."""
    archive = _zip(tmp_path)
    split_archive(archive, 3)
    for piece in tmp_path.glob("*.zip.0*"):
        piece.unlink()
    body = mail_body_path(archive)
    stale = body.read_bytes()

    with pytest.raises(SplitProblem, match="지난 조각") as caught:
        split_archive(archive, 2)

    assert body.name in str(caught.value)
    assert body.read_bytes() == stale
    assert sorted(path.name for path in tmp_path.iterdir()) == [archive.name, body.name]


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
    assert "209901010000.zip.mail.txt" in str(caught.value)
    assert {piece.name: piece.read_bytes() for piece in tmp_path.glob("*.zip.0*")} == stale


def test_a_join_that_does_not_match_the_zip_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """조각 크기를 잘못 셈하면(합이 ZIP 보다 작음) 다시 읽어 이은 해시에서 멈춘다."""
    archive = _zip(tmp_path)
    monkeypatch.setattr(build_deploy_package, "piece_sizes", lambda total, parts: [1] * parts)

    with pytest.raises(SplitProblem, match="해시가 ZIP 과 다릅니다"):
        split_archive(archive, 2)
    assert not mail_body_path(archive).exists(), "이은 해시가 다르면 본문 파일을 쓰지 않는다"


def test_a_short_read_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archive = _zip(tmp_path)
    size = archive.stat().st_size
    monkeypatch.setattr(build_deploy_package, "piece_sizes", lambda total, parts: [size, 1])

    with pytest.raises(SplitProblem, match="끝이 먼저"):
        split_archive(archive, 2)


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
    monkeypatch.setattr(build_deploy_package, "MAX_PIECE_BYTES", -(-archive.stat().st_size // 2))

    assert main(["--split", str(archive)]) == 0

    out = capsys.readouterr().out
    pieces = sorted(tmp_path.glob("209901010000.zip.0*"))
    assert [piece.name for piece in pieces] == piece_names(archive.name, 2)
    assert f"sha256 {whole}" in out
    for piece in pieces:
        assert f"{piece.name} ({piece.stat().st_size:,} bytes) sha256 {sha256_of([piece])}" in out
    assert f"사내  {combine_line(archive.name, 2)}" in out
    assert "사내  (Get-FileHash 209901010000.zip).Hash" in out
    printed = [
        line.removeprefix("사내  ") for line in out.splitlines() if line.startswith("사내  ")
    ]
    body = mail_body_path(archive)
    assert [line.decode("ascii") for line in _body_lines(archive)] == [*printed, whole]
    assert f"본문  {body} " in out


def test_split_mode_failures_return_one_and_bad_flag_mixes_are_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archive = _zip(tmp_path)

    assert main(["--split", str(archive), "--parts", "1"]) == 1
    assert "나누지 않았습니다." in capsys.readouterr().err
    assert not mail_body_path(archive).exists()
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
    assert receive.index(combine_line(name, 2)) < receive.index("runbook_next.md")
    # 본문에 줄이 없으면 조각 수와 상관없이 지어 건네지 않고 멈춰 본문 파일의 줄을 다시 받는다.
    assert "조각이 둘일 때만" not in receive
    assert "본문에 두 줄이 없으면 조각 수와 상관없이 합치지 않고 멈춘다" in receive
    assert "<ZIP 파일명>.zip.mail.txt" in receive


def test_the_wsl_guide_splits_sends_pieces_and_hands_over_the_merge_lines() -> None:
    chapter = _section(WSL_GUIDE.read_text(encoding="utf-8"), "## 5. ", "\n## 6. ")

    assert "scripts/build_deploy_package.py --split ~/projects/Deploy/<STAMP>.zip" in chapter
    assert "<STAMP>.zip.001" in chapter
    assert "사내" in chapter and "Get-FileHash" in chapter
    fence = chapter[chapter.index("--split ~/projects/Deploy/<STAMP>.zip") :].split("```", 1)[0]
    scp = next(line.strip() for line in fence.splitlines() if line.strip().startswith("scp "))
    assert scp.startswith("scp ~/projects/Deploy/<STAMP>.zip.* surface:"), (
        "조각 · 본문 파일을 같은 scp 로"
    )
    assert "<STAMP>.zip.mail.txt" in chapter and "메모장" in chapter
    # 나눌지는 빌더가 크기로 정한다 — 사람이 「한 통에 들면」 으로 따로 가르지 않는다.
    assert "빌더가 크기로 정한다" in chapter and "한 통에 들면" not in chapter
