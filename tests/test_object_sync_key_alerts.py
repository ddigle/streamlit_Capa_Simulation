# Purpose: 올리기 거절이 이어질 때의 키 만료 의심 알림과 표 고침을 말하는 SY-02 글을 지킨다.

"""`components/object_sync_status.py` — 키 만료 의심(`SY-07`) · `SY-02` 전문.

- 올리기 실패 갈래가 「저장소가 거절」 로 이어지면(`SY-02` 가 그 갈래로 섰을 때) 개발자에게만 키
  만료 의심과 표를 고치기 전 할 차례가 선다. 다른 갈래 · 일반 사용자에게는 서지 않는다.
- `SY-02` 전문은 CI/CD 와 함께 C-DEP 환경변수 표를 고쳐도 pod 가 다시 떠 그 저장이 사라진다고
  말한다.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import replace

import pytest
from alert_marks import active_state, states
from streamlit.testing.v1 import AppTest

from capa_simulation import alerts, object_sync_worker, sync_boot
from capa_simulation.components import object_sync_status
from capa_simulation.object_sync_worker import WorkerStatus
from capa_simulation.persistence import sync_state
from capa_simulation.services.object_storage_manifest import (
    FAILURE_DENIED,
    FAILURE_LABELS,
    FAILURE_WORKER_ABSENT,
)
from capa_simulation.sync_boot import SyncBoot

ALERTS = """
from capa_simulation.components.object_sync_status import render_object_sync_alerts

render_object_sync_alerts()
"""


@pytest.fixture(autouse=True)
def _isolated() -> Iterator[None]:
    sync_state.clear_all()
    sync_boot.forget_boot_result()
    yield
    sync_state.clear_all()
    sync_boot.forget_boot_result()


def _managed(monkeypatch: pytest.MonkeyPatch) -> None:
    decided = SyncBoot(True, None, None, False, ())
    monkeypatch.setattr(sync_boot, "_boot", lambda: decided)


def _worker(monkeypatch: pytest.MonkeyPatch, **values: object) -> None:
    idle = WorkerStatus(alive=True, phase=object_sync_worker.PHASE_IDLE, last_tick=time.monotonic())
    status = replace(idle, **values)  # type: ignore[arg-type]
    monkeypatch.setattr(object_sync_worker, "current_status", lambda: status)


def _view(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> None:
    monkeypatch.setattr(object_sync_status, "developer_alerts_visible", lambda: admin)


def _registry_fallback(code: str) -> tuple[str, str]:
    """글을 주지 않은 표지의 (짧은 글, 전문) — 등록부 이름(`alerts._base` 의 떨어지는 자리). 개발자
    몫 알림의 해소 표지는 이 꼴이어야 한다(`tests/test_admin_alert_resolved_markers.py` 와 같은
    그물)."""
    entry = alerts.spec(code)
    full = entry.full or entry.short or entry.title
    return alerts.short_text(entry.short or full), full


def _denied(monkeypatch: pytest.MonkeyPatch, *, failures: int = 3) -> None:
    _worker(
        monkeypatch,
        failures=failures,
        failure_kind=FAILURE_DENIED,
        last_success_utc="2026-12-01T15:04:59Z",
    )


def test_the_code_is_a_registered_state_for_action() -> None:
    spec = alerts.REGISTRY[object_sync_status.KEY_DENIED_CODE]
    assert (spec.kind, spec.level) == ("state", "action")
    assert len(object_sync_status.KEY_DENIED_SHORT) <= alerts.SHORT_LIMIT


def test_denials_that_keep_coming_raise_the_key_alert_for_the_admin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """세 번 이어진 「저장소가 거절」 — `SY-02` 는 그 갈래로, `SY-07` 은 키 만료 의심과 표를 고치기
    전 할 차례로 선다. 마지막 올림은 KST 분까지이고 「그 화면으로」 는 Admin 「DB 동기화」
    펼침이다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _denied(monkeypatch)

    app = AppTest.from_string(ALERTS).run()

    assert not list(app.exception), [element.message for element in app.exception]
    overdue = active_state(app, "SY-02")
    assert overdue is not None
    assert overdue["short"] == f"저장이 정본에 올라가지 못함 — {FAILURE_LABELS[FAILURE_DENIED]}"
    note = active_state(app, object_sync_status.KEY_DENIED_CODE)
    assert note is not None
    assert note["short"] == "키 만료 의심 — 표를 고치기 전 할 차례"
    full = str(note["full"])
    assert "어느 칸이든 고치면 pod 가 다시 떠" in full
    assert "마지막 올림(2026-12-02 00:04)" in full
    assert "사본 받기로 먼저 시험" in full
    assert note["href"] == "admin_area"
    assert note["target"]["kind"] == object_sync_status.SYNC_TARGET_KIND


def test_fewer_denials_or_another_kind_do_not_raise_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """「이어지면」 은 `SY-02` 의 문턱(세 번 · 5분)이다 — 한 번의 거절이나 다른 갈래의 실패에는 서지
    않는다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _denied(monkeypatch, failures=1)

    app = AppTest.from_string(ALERTS).run()
    assert active_state(app, "SY-02") is None
    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is None

    _worker(monkeypatch, failures=3, failure_kind="unreachable")
    app.run()
    assert active_state(app, "SY-02") is not None
    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is None


def test_the_key_alert_clears_once_an_upload_goes_through(monkeypatch: pytest.MonkeyPatch) -> None:
    _managed(monkeypatch)
    _view(monkeypatch, admin=True)
    _denied(monkeypatch)
    app = AppTest.from_string(ALERTS).run()
    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is not None

    _worker(monkeypatch, last_success_utc="2026-12-02T01:00:00Z")
    app.run()

    assert active_state(app, object_sync_status.KEY_DENIED_CODE) is None
    [*_, last] = states(app, object_sync_status.KEY_DENIED_CODE)
    assert last["active"] is False


def test_a_user_gets_no_key_alert_and_no_admin_words(monkeypatch: pytest.MonkeyPatch) -> None:
    """일반 사용자는 할 일이 없다 — 같은 수의 표지(해소)이고 표 · 키 낱말이 실리지 않는다."""
    _managed(monkeypatch)
    _view(monkeypatch, admin=False)
    _denied(monkeypatch)

    app = AppTest.from_string(ALERTS).run()

    [note] = states(app, object_sync_status.KEY_DENIED_CODE)
    assert note["active"] is False
    code = object_sync_status.KEY_DENIED_CODE
    assert (note["short"], note["full"]) == _registry_fallback(code)
    overdue = active_state(app, "SY-02")
    assert overdue is not None
    assert "서버 설정을 바꾸면 그 저장은 사라집니다" in str(overdue["full"])
    assert "C-DEP" not in str(overdue["full"])


def test_the_overdue_text_says_editing_the_table_also_drops_the_saves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`SY-02` 개발자 전문 — CI/CD 만이 아니라 환경변수 표를 고쳐도 pod 가 다시 떠 그 저장이
    사라진다."""
    text = object_sync_status._overdue_full(FAILURE_DENIED, admin=True)
    assert "CI/CD 를 누르거나 C-DEP 환경변수 표를 고치면" in text
    assert "어느 칸이든 pod 가 다시 뜸" in text
    absent = object_sync_status._overdue_full(FAILURE_WORKER_ABSENT, admin=True)
    assert absent.endswith(object_sync_status.WORKER_ABSENT_LINE)
