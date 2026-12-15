# Purpose: 새 서버 바깥 틀이 올리기가 멈춘 동안 저장한 DB 가 있음(SY-09)을 누구에게나 멈춘 까닭에
# 맞는 글로 알리고 개발자에게만 할 일 글 · 「그 화면으로」 를 싣는지 본다.

"""새 서버만의 동기화 알림 `SY-09`(`api.ops_alerts.render_unsynced_saves_alert`).

- 조건은 올리기가 멈춤(`SY-03` 판정)이고 바뀐 DB 가 있을 때뿐이다 — 멈췄어도 바뀐 것이 없거나,
  멈추지 않은 「올릴 것 있음」 · 실패(`SY-02` 몫)에는 서지 않는다(해소 표지).
- 지문 내용은 DB 이름 목록이다 — 멈춘 동안 다른 DB 에 첫 저장이 들면 다시 뜬다.
- 멈춘 까닭이 「게시하지 못한 세대가 있음」 이면 그 세대에 담긴 저장은 버킷에 있고 되돌리기로
  정본이 될 수 있다 — 「버킷에 오르지 않음」 · 「이 서버에만 있음」 · 「정본에 들지 않음」 이라 하지
  않고, 사라지는 것은 그 뒤의 저장뿐이라고 말한다.
- 짧은 글은 누구나 읽는 꼴이고, 멈춘 까닭 · CI/CD · 환경변수 표 · 「그 화면으로」 는 개발자 몫이다.
- 합성 장면(일꾼 사본 · 동기화 판정)만 쓴다 — 버킷 · DB 는 없다.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import replace
from typing import Any

import pytest
import sso_support
from test_web_ops_alerts import (  # noqa: F401 — 들인 픽스처(자동 `_fresh` · 통합인증 · 쿠키 막기)
    _fresh,
    _identity,
    no_cookies,
    sso_on,
)

from capa_simulation import alerts, object_sync_worker, sync_boot
from capa_simulation.api import ops_alerts
from capa_simulation.auth.request_context import RequestIdentity, bound
from capa_simulation.components import object_sync_status
from capa_simulation.object_sync_worker import WorkerStatus
from capa_simulation.persistence import sync_state
from capa_simulation.services.object_storage_manifest import FAILURE_TIMEOUT, PushDecision
from capa_simulation.sync_boot import SyncBoot

CODE = ops_alerts.UNSYNCED_SAVES_CODE
PARENT_MOVED = PushDecision.PARENT_MOVED.value


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    sync_state.clear_all()
    sync_boot.forget_boot_result()
    decided = SyncBoot(True, None, None, False, ())
    monkeypatch.setattr(sync_boot, "_boot", lambda: decided)
    yield
    sync_state.clear_all()
    sync_boot.forget_boot_result()


def _worker(monkeypatch: pytest.MonkeyPatch, **values: object) -> None:
    idle = WorkerStatus(alive=True, phase=object_sync_worker.PHASE_IDLE, last_tick=time.monotonic())
    status = replace(idle, **values)  # type: ignore[arg-type]
    monkeypatch.setattr(object_sync_worker, "current_status", lambda: status)


def _notes(loginid: str) -> dict[str, dict[str, Any]]:
    with bound(RequestIdentity(identity=_identity(loginid), tab="tab-a")):
        return {str(note["code"]): note for note in ops_alerts.frame_notes()}


def test_the_code_follows_the_sync_group_as_an_error_state() -> None:
    """동기화 무리(`SY-*`)의 다음 번호이고 `SY-08` 뒤에 더했다(번호를 다시 쓰지 않는다) — 저장이
    정본에 닿지 못한 것이라 `SY-02` 와 같은 오류 단계의 상태 알림이다."""
    spec = alerts.spec(CODE)
    assert (spec.level, spec.kind) == ("error", "state")
    codes = [entry.code for entry in alerts.SPECS]
    assert codes.index("SY-08") < codes.index(CODE)
    assert sorted(code for code in alerts.REGISTRY if code.startswith("SY-"))[-1] == CODE


def test_saves_held_while_uploading_stopped_reach_everyone(
    monkeypatch: pytest.MonkeyPatch,
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    """멈춘 동안 시뮬레이션 DB 에 저장이 있으면 개발자도 다른 사람도 받는다. 다른 사람의 글에는
    환경변수 표 · CI/CD · 런북이 없고 「그 화면으로」 도 없다."""
    _worker(monkeypatch, blocked=PARENT_MOVED, dirty={"simulation": True, "equipment": False})

    developer = _notes(sso_support.LOGINID)
    other = _notes(sso_support.OTHER_LOGINID)

    mine = developer[CODE]
    assert mine["active"] is True
    assert mine["short"] == "저장이 아직 버킷에 오르지 않음 — 시뮬레이션"
    assert "원격이 앞섬" in mine["full"] and "C-DEP 환경변수 표" in mine["full"]
    assert mine["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND
    theirs = other[CODE]
    assert theirs["active"] is True
    assert theirs["short"] == "저장이 아직 버킷에 오르지 않음 — 개발자에게 알려 주세요"
    assert "다음 배포에 사라질 수 있습니다" in theirs["full"]
    for word in ("C-DEP", "CI/CD", "런북", "원격이 앞섬"):
        assert word not in theirs["full"]
    assert "target" not in theirs or not theirs["target"]
    # 멈춤 알림은 그대로 함께 선다 — 이 알림은 그 위에 「저장이 남았다」 를 더한다.
    assert developer["SY-03"]["active"] is True and other["SY-03"]["active"] is True


def test_saves_held_in_an_unpublished_generation_are_not_called_server_only(
    monkeypatch: pytest.MonkeyPatch,
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    """게시하지 못한 세대가 있어 멈춘 서버 — 그 세대에 담긴 저장은 버킷에 있어 되돌리기로 고른 뒤의
    CI/CD 가 받아 온다. 그 걸음을 「저장이 사라진다」 로 말리지 않고, 사라지는 것은 그 뒤의 저장
    뿐이라고 나눠 말한다. 되돌리기로 정본에 든 뒤에도 같은 까닭으로 서므로 「정본에 들지 않음」 이라
    단언하지 않는다. 다른 사람의 글에는 「이 서버에만」 도 개발자 할 일도 없다."""
    _worker(
        monkeypatch,
        blocked=PushDecision.BLOCKED_UNPUBLISHED.value,
        dirty={"simulation": True, "equipment": False},
    )

    mine = _notes(sso_support.LOGINID)[CODE]
    theirs = _notes(sso_support.OTHER_LOGINID)[CODE]

    assert mine["active"] is True and theirs["active"] is True
    assert mine["short"] == "게시하지 못한 세대가 있어 올리기가 멈춤 — 시뮬레이션"
    assert mine["full"].startswith(
        "게시하지 못한 세대가 있어 올리기가 멈췄습니다(저장한 DB — 시뮬레이션). "
    )
    assert "담긴 저장은 스냅샷이 버킷에 남아 있고" in mine["full"]
    assert "그 뒤의 저장만 이 서버에 있어" in mine["full"]
    assert "세대를 고른 뒤 CI/CD 로 받습니다" in mine["full"]
    assert mine["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND
    assert theirs["short"] == "저장이 다음 배포에 보이지 않을 수 있음 — 개발자에게 알려 주세요"
    for note in (mine, theirs):
        for word in ("버킷에 오르지 않", "정본에 들지 않", "이 서버에만"):
            assert word not in note["short"] and word not in note["full"], word
    for word in ("C-DEP", "CI/CD", "런북", "게시하지 못한"):
        assert word not in theirs["full"] and word not in theirs["short"]


def test_a_first_save_to_the_other_database_raises_it_again(
    monkeypatch: pytest.MonkeyPatch,
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    _worker(monkeypatch, blocked=PARENT_MOVED, dirty={"simulation": True})
    first = _notes(sso_support.OTHER_LOGINID)[CODE]
    _worker(monkeypatch, blocked=PARENT_MOVED, dirty={"simulation": True, "equipment": True})
    second = _notes(sso_support.OTHER_LOGINID)[CODE]
    developer = _notes(sso_support.LOGINID)[CODE]

    assert first["active"] is True and second["active"] is True
    assert first["fp"] != second["fp"]
    assert developer["short"] == "저장이 아직 버킷에 오르지 않음 — 시뮬레이션 · 가용설비"


@pytest.mark.parametrize(
    "values",
    [
        # 멈췄지만 그 뒤 저장이 없다 — 멈춤은 `SY-03` 이 말한다.
        {"blocked": PARENT_MOVED},
        # 멈추지 않은 「올릴 것 있음」 — 곧 올라간다.
        {"dirty": {"simulation": True}},
        # 이어진 실패 — 「저장이 정본에 올라가지 못함」(`SY-02`)이 이미 말한다.
        {"failures": 3, "failure_kind": FAILURE_TIMEOUT, "dirty": {"simulation": True}},
    ],
)
def test_it_stays_resolved_unless_saves_are_held_by_a_stop(
    monkeypatch: pytest.MonkeyPatch,
    values: dict[str, object],
    sso_on: None,  # noqa: F811 — 들인 픽스처
    no_cookies: None,  # noqa: F811 — 들인 픽스처
) -> None:
    _worker(monkeypatch, **values)

    note = _notes(sso_support.LOGINID)[CODE]

    assert note["active"] is False
    assert note["fp"] == ""
