# Purpose: 저장 자리 공용 판정의 세 낱말 · 능력 값 · 텃밭마을 옛 꼴 그대로를 고정한다.

"""`io/bucket_place.place()` 와 그것을 옛 꼴로 내보내는 `io/village_saves.place()`.

켜짐 · 꺼짐은 실제 기동(`runtime.start`)으로 세우고, 능력 파일은 tmp 자리로 갈아 끼운다. 값은 모두
합성이다(`grade_support.S3_ENVIRON` · `sso_support.sso_environ`).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from grade_support import S3_ENVIRON
from sso_support import sso_environ

from capa_simulation.auth import names, runtime
from capa_simulation.auth.config import SsoMode
from capa_simulation.io import bucket_place, object_storage, village_saves
from capa_simulation.io.s3_small import S3Target

MANAGED = {object_storage.MODE_ENV: object_storage.MODE_MANAGED}
Stand = Callable[..., tuple[bucket_place.PlaceInfo, tuple[str, S3Target | None]]]


@pytest.fixture()
def stand(monkeypatch: pytest.MonkeyPatch) -> Iterator[Stand]:
    """환경 한 벌로 기동하고 `(PlaceInfo, village 2-튜플)` 을 돌려주는 부르개."""

    def run(**environ: str) -> tuple[bucket_place.PlaceInfo, tuple[str, S3Target | None]]:
        with monkeypatch.context() as patch:
            for name in (*S3_ENVIRON, object_storage.MODE_ENV):
                patch.delenv(name, raising=False)
            for name, value in environ.items():
                patch.setenv(name, value)
            runtime.reset()
            runtime.start(environ)
            info = bucket_place.place()
            old = village_saves.place()
        runtime.reset()
        return info, old

    yield run
    runtime.reset()


def _capabilities(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, text: str | None) -> None:
    path = tmp_path / "capabilities.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(object_storage, "CAPABILITIES_PATH", path)


def test_the_three_words_and_the_village_shape(stand: Stand) -> None:
    run = stand
    login = dict(sso_environ())
    drive = dict(S3_ENVIRON)
    cases = [
        ({**MANAGED, **drive}, "off"),
        ({**login, **drive}, "off"),
        ({**login, **drive, **MANAGED}, "ready"),
        ({**login, **drive, object_storage.MODE_ENV: "manged"}, "unset"),
        (
            {
                **login,
                **{k: v for k, v in drive.items() if k != names.ENV_S3_SECRET_KEY},
                **MANAGED,
            },
            "unset",
        ),
    ]
    for environ, word in cases:
        info, old = run(**environ)
        assert info.state == word, environ.keys()
        assert old == (info.state, info.target), "텃밭마을 꼴은 (낱말, 닿을 곳) 그대로다"
        assert (info.target is not None) is (word == "ready")
        assert isinstance(old, tuple) and len(old) == 2
    ready, _ = run(**login, **drive, **MANAGED)
    assert ready.target is not None
    assert "demo-secret-key" not in repr(ready) and "DEMOACCESSKEY" not in repr(ready)


def test_the_capability_comes_from_the_file(
    stand: Stand, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run = stand
    environ = {**dict(sso_environ()), **dict(S3_ENVIRON), **MANAGED}
    key = bucket_place.CONDITIONAL_PUT_KEY
    for text, expected in (
        (json.dumps({key: True}), True),
        (json.dumps({key: False}), False),
        (json.dumps({key: "true"}), False),
        (json.dumps({}), False),
        (None, False),
    ):
        _capabilities(monkeypatch, tmp_path, text)
        info, _ = run(**environ)
        assert (info.state, info.conditional_put) == ("ready", expected), text
        (tmp_path / "capabilities.json").unlink(missing_ok=True)


def test_a_broken_capability_file_is_unset_and_never_conditional(
    stand: Stand, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    run = stand
    _capabilities(monkeypatch, tmp_path, "{깨짐")
    info, old = run(**dict(sso_environ()), **dict(S3_ENVIRON), **MANAGED)
    assert (info.state, info.conditional_put, info.target) == ("unset", False, None)
    assert old == ("unset", None)


def test_the_repository_capability_file_says_conditional() -> None:
    """저장소의 능력 파일(사내 개발 버킷 실측)은 조건부 쓰기를 지킴으로 적었다 — 바뀌면 이 시험이
    알린다(개선 저장의 쓰기 길이 HEAD → PUT 으로 바뀐다)."""
    settings = object_storage.load_settings(environ={})
    assert settings.capabilities.get(bucket_place.CONDITIONAL_PUT_KEY) is True


def test_a_patched_runtime_config_is_heard(monkeypatch: pytest.MonkeyPatch) -> None:
    target = S3Target("https://s3.example.invalid", "demo-bucket", "us-east-1", "a", "s")
    fake = SimpleNamespace(mode=SsoMode.ON, access_s3=target)
    monkeypatch.setattr(runtime, "config", lambda: fake)
    monkeypatch.setenv(object_storage.MODE_ENV, object_storage.MODE_MANAGED)
    info = bucket_place.place()
    assert (info.state, info.target) == ("ready", target)
    assert village_saves.place() == ("ready", target)
    off = SimpleNamespace(mode=SsoMode.OFF, access_s3=target)
    monkeypatch.setattr(runtime, "config", lambda: off)
    assert bucket_place.place().state == "off"
    assert village_saves.place() == ("off", None)


def test_sso_off_never_reads_the_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """통합인증이 꺼진 곳은 설정 파일을 읽지 않는다(지금 차례 그대로)."""
    monkeypatch.setattr(runtime, "config", lambda: SimpleNamespace(mode=SsoMode.OFF))

    def refuse(**_kwargs: object) -> object:
        raise AssertionError("읽으면 안 된다")

    monkeypatch.setattr(object_storage, "load_settings", refuse)
    assert bucket_place.place() == bucket_place.PlaceInfo("off", None, False)
