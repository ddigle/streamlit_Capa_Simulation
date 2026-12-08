# Purpose: C-DEP 입구 차례가 꽂는 부대공정 S3 Drive 원천이 꽂을 때 S3 에 묻지 않음을 지킨다.

"""부대공정 S3 Drive 가져오기 원천 꽂기(장부 G3) — 새 서버 쪽 몫.

지금 입구(`capa_server.py`)는 기동 때 `install_drive_source()` 로 원천을 꽂고, 닿을 곳은 누를 때
고른다(`managed` + 앱이 기동 때 읽은 S3 명단 키). 새 서버의 C-DEP 진입 파일도 같은 줄을 같은 자리
(`start_object_sync` 뒤 · 앱 앞)에 부른다(꽂는 줄은 입구 갈래가 쓴다). 그 차례가 새 서버
프로세스에서 놓는 자리에 닿는지는 `test_cdep_sync_roundtrip` 이 가짜 S3 로 본다. 여기서는 꽂기
자체가 S3 에 묻지 않고 Streamlit 을 들이지 않으며, C-DEP 꼴이 아닌 곳에서는 누르면 「쓸 수 없음」
인지 본다.
화면(편집기 · 가져오기 단추)은 뒤 판이다(장부 K3).
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from child_env import narrow_child_env

from capa_simulation import extra_process_drive
from capa_simulation.extra_process_intake import SourceFailure, install_source, installed_source
from capa_simulation.io import s3_small

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def no_source() -> Iterator[None]:
    install_source(None)
    try:
        yield
    finally:
        install_source(None)


def test_installing_the_drive_source_asks_nothing_of_s3(
    no_source: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """꽂기는 원천 객체 하나를 둘 뿐이다 — 받기 · 머리 보기 · 쓰기를 부르지 않는다."""
    calls: list[str] = []
    for name in ("get_object", "head_meta", "head_object", "put_object", "delete_object"):
        monkeypatch.setattr(s3_small, name, lambda *a, _n=name, **k: calls.append(_n))

    extra_process_drive.install_drive_source()

    source = installed_source()
    assert isinstance(source, extra_process_drive.DriveSource)
    assert (source.label, source.place) == (
        extra_process_drive.DRIVE_LABEL,
        extra_process_drive.DRIVE_PLACE,
    )
    assert calls == []


def test_outside_the_cdep_shape_pressing_says_unavailable_without_reaching_out(
    no_source: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """동기화가 `managed` 가 아니면(개발 PC · 사본 확인) 꽂힌 원천을 눌러도 닿을 곳이 없어 「쓸 수
    없음」 — S3 에 요청하지 않는다."""
    calls: list[str] = []
    monkeypatch.setattr(s3_small, "head_meta", lambda *a, **k: calls.append("head"))
    monkeypatch.setattr(s3_small, "get_object", lambda *a, **k: calls.append("get"))
    extra_process_drive.install_drive_source()
    source = installed_source()
    assert source is not None

    for press in (source.head, source.fetch):
        with pytest.raises(SourceFailure) as refused:
            press()
        assert str(refused.value) == extra_process_drive.UNAVAILABLE
    assert calls == []


_NO_STREAMLIT = """
import sys
from capa_simulation.extra_process_drive import install_drive_source
from capa_simulation.extra_process_intake import installed_source
install_drive_source()
assert installed_source() is not None
loaded = sorted(name for name in sys.modules if name.split(".")[0] == "streamlit")
print(loaded)
raise SystemExit(1 if loaded else 0)
"""


def test_the_drive_source_installs_without_streamlit(tmp_path: Path) -> None:
    """새 서버 진입 파일이 앱 앞에서 부르므로 Streamlit 을 들이지 않는다(새 프로세스)."""
    result = subprocess.run(
        [sys.executable, "-c", _NO_STREAMLIT],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        timeout=120,
        cwd=PROJECT_ROOT,
        env=narrow_child_env({"PYTHONPATH": str(PROJECT_ROOT / "src"), "HOME": str(tmp_path)}),
    )

    assert result.returncode == 0, result.stdout + result.stderr
