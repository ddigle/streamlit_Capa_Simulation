# Purpose: 파일 바꿔치기 다시 시도와 그것을 쓰는 감사 표지 · BDQ 토큰 · 모듈 파일 자리를 검증한다.

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest
from object_store_fakes import windows_refusal

from capa_simulation import file_replace, module_helpers
from capa_simulation.audit import spool
from capa_simulation.io import bdq_token


def _refuse_replace(
    monkeypatch: pytest.MonkeyPatch, times: int, make: Callable[[str, str], OSError]
) -> tuple[list[OSError], list[float]]:
    """바꿔치기의 앞 `times` 번을 `make` 가 만든 예외로 막고, 그 뒤는 진짜 `os.replace` 에 넘긴다.
    낸 예외와 쉼(초)을 모은다 — 쉼은 실제로 자지 않는다."""
    refused: list[OSError] = []
    pauses: list[float] = []
    real_replace = os.replace

    def held(source: str, target: str) -> None:
        if len(refused) < times:
            refused.append(make(str(source), str(target)))
            raise refused[-1]
        real_replace(source, target)

    monkeypatch.setattr(os, "replace", held)
    monkeypatch.setattr(file_replace, "_pause", pauses.append)
    return refused, pauses


def _permission_error(winerror: int, target: str) -> PermissionError:
    """Windows 는 넷째 인자로 `winerror` 를 세우고, Linux 는 그 인자를 버려 그때만 칸을 단다."""
    error = PermissionError(13, "denied", target, winerror)
    if getattr(error, "winerror", None) is None:
        vars(error)["winerror"] = winerror
    return error


def _write_marker(folder: Path, value: int) -> Path:
    path = folder / "spool-demo.jsonl"
    spool.mark_shipped(path, value)
    return path.with_name(path.name + spool.SHIPPED_SUFFIX)


def _write_token(folder: Path, value: int) -> Path:
    target = folder / "token" / "demo.json"
    bdq_token.write_private(target, str(value).encode("ascii"))
    return target


def _write_module_file(folder: Path, value: int) -> Path:
    place = folder / "module" / "demo.csv"
    place.parent.mkdir(parents=True, exist_ok=True)
    module_helpers._replace_atomically(place, str(value).encode("ascii"))
    return place


SITES = pytest.mark.parametrize(
    "write",
    [_write_marker, _write_token, _write_module_file],
    ids=["audit-shipped-marker", "bdq-token", "module-file"],
)


@pytest.mark.parametrize("winerror", [5, 32])
@SITES
def test_a_replace_held_by_another_program_on_windows_is_retried_at_each_site(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    winerror: int,
    write: Callable[[Path, int], Path],
) -> None:
    """백신 · 색인 프로그램이 막 쓴 파일을 잠깐 쥐면 Windows 는 바꿔치기를 거절한다(WinError 5 ·
    32). 쉼을 두고 다시 시도해 새 내용이 선다 — 동기화 상태 파일과 같은 도우미다."""
    refused, pauses = _refuse_replace(
        monkeypatch, 2, lambda source, target: windows_refusal(winerror, source, target)
    )

    written = write(tmp_path, 7)

    assert len(refused) == 2
    assert pauses == list(file_replace.RETRY_PAUSES[:2])
    assert written.read_text(encoding="ascii") == "7"


@pytest.mark.parametrize(
    "make",
    [
        lambda source, target: PermissionError(13, "Permission denied", target),
        lambda source, target: _permission_error(1224, target),
        lambda source, target: OSError(28, "No space left on device", target),
    ],
    ids=["no-winerror", "other-winerror", "not-permission"],
)
@SITES
def test_other_replace_failures_are_raised_at_once_at_each_site(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make: Callable[[str, str], OSError],
    write: Callable[[Path, int], Path],
) -> None:
    """다시 시도는 Windows 의 남이 쥔 파일 거절뿐이다 — 다른 OS 의 권한 거절(`winerror` 칸 없음) ·
    다른 Windows 번호 · 권한 거절이 아닌 예외는 첫 실패를 그대로 올리고 쉬지 않는다."""
    refused, pauses = _refuse_replace(monkeypatch, 99, make)

    with pytest.raises(OSError) as caught:
        write(tmp_path, 7)

    assert caught.value is refused[0]
    assert len(refused) == 1
    assert pauses == []


def test_a_replace_refused_to_the_end_raises_the_last_refusal_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """끝까지 거절되면 마지막 거절을 감싸지 않고 올린다(시도는 쉼 수 + 1). 쉼의 합은 1초 아래다."""
    source = tmp_path / "new.txt"
    target = tmp_path / "old.txt"
    source.write_text("new", encoding="ascii")
    target.write_text("old", encoding="ascii")
    refused, pauses = _refuse_replace(
        monkeypatch, 99, lambda source, target: windows_refusal(32, source, target)
    )

    with pytest.raises(PermissionError) as caught:
        file_replace.replace_file(source, target)

    assert caught.value is refused[-1]
    assert len(refused) == len(file_replace.RETRY_PAUSES) + 1
    assert pauses == list(file_replace.RETRY_PAUSES)
    assert 0 < sum(pauses) < 1.0
    assert target.read_text(encoding="ascii") == "old"
    assert source.read_text(encoding="ascii") == "new"


def test_the_helper_imports_no_other_capa_module() -> None:
    """동기화 표시 쓰기가 COMMIT 직후에 부르는 길이라 잎 모듈이다 — 다른 `capa_simulation` 모듈을
    import 하지 않는다."""
    text = Path(file_replace.__file__).read_text(encoding="utf-8")

    assert "capa_simulation" not in "".join(
        line for line in text.splitlines() if line.startswith(("import ", "from "))
    )
