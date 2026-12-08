# Purpose: 새 서버 BDQ 토큰 알림 넷(AD-10 · 11 · 23 · 24)을 지금 앱 판정 · 글과 장면마다 맞댄다.

"""새 서버 BigDataQuery 토큰 개발자 알림 넷(`api.bdq_alerts` — 장부 H2).

지금 앱의 짓기(`container_start_check.token_alert_notes` — 개발자 판정은
`sso_identity.viewer_is_developer`)와 새 서버 짓기(`bdq_alerts.notes_for(admin=…)`)를 같은 장면에서
불러 표지가 한 글자도 다르지 않은지 본다. 장면은 합성이다 — 결과 파일(자동 로그인 칸 · 토큰 줄),
`managed` + 키, tmp 토큰 폴더, 프로세스 기억에 둔 저장 객체(`bdq_login_store.remember`), 조회 토큰
실패 표지. 가짜 BDQ 패키지 · S3 에는 묻지 않는다(알림은 S3 에 묻지 않고 읽는다).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from bdq_login_support import ACCOUNT, PASSWORD, new_key
from test_bdq_token import fake_jwt

from capa_simulation import settings as app_settings
from capa_simulation.api import admin_walls, bdq_alerts
from capa_simulation.components import container_start_check, sso_identity
from capa_simulation.components.bdq_login_admin import bdq_login_target
from capa_simulation.io import bdq_login, bdq_token, company_bigdataquery_adapter
from capa_simulation.io import bdq_login_store as store
from capa_simulation.io import container_start_report as report_contract
from capa_simulation.io.bdq_login_store import LoginSecret, StoredLogin
from capa_simulation.io.object_storage import MODE_ENV
from capa_simulation.navigation import ADMIN_AREA
from capa_simulation.page_tabs_state import tab_label

ENV_USER = "demo_env_user"


def _server(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    cell: Mapping[str, object] | None = None,
    *,
    token_step: Mapping[str, str] | None = None,
) -> Path:
    """C-DEP 서버 꼴 — 결과 파일(자동 로그인 칸 `cell` · 토큰 줄 `token_step`) · `managed` + 키 ·
    tmp 토큰 폴더. 토큰 폴더를 돌려준다."""
    path = tmp_path / "container_start.json"
    steps: dict[str, Mapping[str, str]] = {
        name: {"status": "ok", "reason": "정상"} for name in report_contract.STEPS
    }
    if token_step is not None:
        steps[report_contract.STEP_TOKEN] = token_step
    data: dict[str, object] = {"version": 1, "written_at": "", "steps": steps}
    if cell is not None:
        data["bdq_login"] = dict(cell)
    path.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(app_settings, "CONTAINER_START_REPORT_PATH", path)
    monkeypatch.setenv(MODE_ENV, "managed")
    monkeypatch.setenv(report_contract.BDQ_SECRET_KEY_ENV, new_key())
    monkeypatch.setenv(report_contract.BDQ_USER_NAME_ENV, ENV_USER)
    folder = tmp_path / "credential"
    monkeypatch.setattr(bdq_token, "CREDENTIAL_DIR", folder)
    return folder


def _stored(state: store.StoredState = store.STATE_OK, reason: str | None = None) -> StoredLogin:
    return StoredLogin(
        secret=LoginSecret(ACCOUNT, PASSWORD),
        cipher="demo-cipher",
        entered_by="de",
        entered_at="2026-11-16T09:00:00+09:00",
        state=state,
        stop_reason=reason,
        stopped_at="2026-11-16T10:00:00+09:00" if reason else None,
    )


def _expiring(folder: Path, account: str) -> None:
    """만료 30분 전 토큰 한 벌(그 계정 이름의 파일)."""
    expires = (datetime.now(timezone.utc) + timedelta(minutes=30)).replace(microsecond=0)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"bigdataquery.token.{account}").write_text(fake_jwt(expires), encoding="utf-8")


def _both(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> list[dict[str, Any]]:
    """지금 짓기와 새 짓기를 같은 장면에서 — 같으면 새 표지(dict)를 돌려준다."""
    monkeypatch.setattr(sso_identity, "viewer_is_developer", lambda: admin)
    current = [dict(note) for note in container_start_check.token_alert_notes()]
    fresh = [dict(note) for note in bdq_alerts.notes_for(admin=admin)]
    assert fresh == current
    assert [note["code"] for note in fresh] == list(bdq_alerts.CODES)
    return fresh


def _active(notes: list[dict[str, Any]]) -> list[str]:
    return [str(note["code"]) for note in notes if note["active"]]


def _secret_free(notes: list[dict[str, Any]]) -> None:
    text = json.dumps(notes, ensure_ascii=False)
    assert PASSWORD not in text and ACCOUNT not in text


def _stop(_tmp: Path, _folder: Path) -> None:
    store.remember(_stored(store.STATE_STOPPED, "token_unchanged"))


def _stop_unconfirmed(_tmp: Path, _folder: Path) -> None:
    reason = next(iter(sorted(bdq_login.UNCONFIRMED_REJECT_REASONS)))
    store.remember(_stored(store.STATE_STOPPED, reason))


def _query_failed_with_account(_tmp: Path, _folder: Path) -> None:
    store.remember(_stored())
    company_bigdataquery_adapter._note_token_failure(True)


def _query_failed_without_account(_tmp: Path, _folder: Path) -> None:
    store.remember(None)
    company_bigdataquery_adapter._note_token_failure(True)


def _expiry_without_account(_tmp: Path, folder: Path) -> None:
    store.remember(None)
    _expiring(folder, ENV_USER)


def _expiry_while_standing(_tmp: Path, folder: Path) -> None:
    store.remember(_stored())
    _expiring(folder, ACCOUNT)


def _nothing(_tmp: Path, _folder: Path) -> None:
    store.remember(_stored())


SCENES: dict[str, tuple[Mapping[str, object] | None, Mapping[str, str] | None, Any, list[str]]] = {
    # 장면 이름: (자동 로그인 칸, 토큰 줄, 손, 개발자에게 서는 코드)
    "조용함": ({"status": "ok", "remaining_minutes": 470}, None, _nothing, []),
    "저장된 멈춤": (None, None, _stop, ["AD-23"]),
    "확인 못 한 멈춤": (None, None, _stop_unconfirmed, ["AD-23"]),
    "시작의 거절": ({"status": "rejected", "reason": "token_unchanged"}, None, None, ["AD-23"]),
    "시작에 닿지 못함": ({"status": "unreached", "reason": "timeout"}, None, None, ["AD-24"]),
    "조회 토큰 실패 · 계정 있음": (None, None, _query_failed_with_account, ["AD-10"]),
    "조회 토큰 실패 · 계정 없음": (None, None, _query_failed_without_account, ["AD-10"]),
    "시작 토큰 줄 실패": (
        None,
        {"status": "failed", "reason": "토큰 파일을 쓰지 못함"},
        _nothing,
        ["AD-10"],
    ),
    "만료 임박 · 계정 없음": (None, None, _expiry_without_account, ["AD-11"]),
    "만료 임박 · 자동 로그인 서 있음": (None, None, _expiry_while_standing, []),
}


@pytest.mark.parametrize("admin", [True, False], ids=["개발자", "개발자 아님"])
@pytest.mark.parametrize("scene", list(SCENES))
def test_the_new_notes_match_the_current_notes_scene_by_scene(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, scene: str, admin: bool
) -> None:
    cell, token_step, hand, expected = SCENES[scene]
    folder = _server(tmp_path, monkeypatch, cell, token_step=token_step)
    if hand is not None:
        hand(tmp_path, folder)

    notes = _both(monkeypatch, admin=admin)

    assert _active(notes) == (expected if admin else [])
    _secret_free(notes)


def test_the_stop_and_trouble_notes_carry_the_bdq_login_box_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """멈춤 · 서지 못함은 Admin 「BDQ 자동 로그인」 펼침을 대상으로 든다 — 새 화면 Admin 이 그
    대상(`kind`)을 받아 펼침을 열어야 지금처럼 닿는다(W9 꽂기)."""
    _server(tmp_path, monkeypatch, {"status": "unreached", "reason": "timeout"})
    notes = _both(monkeypatch, admin=True)
    trouble = next(note for note in notes if note["code"] == "AD-24")
    assert trouble["target"] == bdq_login_target()
    assert (trouble["page"], trouble["href"]) == (tab_label(ADMIN_AREA), ADMIN_AREA.href)


def test_a_server_without_the_start_report_raises_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """결과 파일이 없는 서버(C-DEP 밖 — 개발 PC · 시험 빌드)는 표지가 없다(지금 앱은 이벤트 칸도
    쓰지 않는다)."""
    monkeypatch.setattr(app_settings, "CONTAINER_START_REPORT_PATH", tmp_path / "none.json")
    monkeypatch.setattr(admin_walls, "real_developer", lambda: True)
    company_bigdataquery_adapter._note_token_failure(True)
    assert bdq_alerts.token_notes() == []


@pytest.mark.parametrize("developer", [True, False])
def test_the_request_judges_the_developer_with_the_new_server_wall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, developer: bool
) -> None:
    """요청마다의 판정은 새 서버의 실제 개발자 판정(`admin_walls.real_developer`)이다 — 넷은 늘 서고
    개발자가 아니면 해소다."""
    _server(tmp_path, monkeypatch)
    _stop(tmp_path, tmp_path)
    monkeypatch.setattr(admin_walls, "real_developer", lambda: developer)

    notes = bdq_alerts.token_notes()

    assert [note["code"] for note in notes] == list(bdq_alerts.CODES)
    assert _active(notes) == (["AD-23"] if developer else [])
    json.dumps(notes)  # 창구 봉투에 그대로 싣는다


def test_a_view_that_cannot_be_read_falls_back_to_resolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """상태를 읽다 무엇이 나도 알림은 해소로 물러선다(지금 `login_view` 그대로)."""
    _server(tmp_path, monkeypatch, {"status": "rejected", "reason": "login_raised"})

    def explode(_start: object = None) -> bdq_login.LoginView:
        raise RuntimeError("view")

    monkeypatch.setattr(bdq_login, "current_view", explode)
    monkeypatch.setattr(admin_walls, "real_developer", lambda: True)
    assert _active(bdq_alerts.token_notes()) == []


def test_the_failure_short_text_is_the_current_text() -> None:
    """`AD-10` 짧은 글은 지금 짓기의 글 그대로다(장면 맞대기가 서지 않는 개발자 아님 판에서도)."""
    import inspect

    source = inspect.getsource(container_start_check.token_alert_notes)
    assert f'"{bdq_alerts.FAILURE_SHORT}"' in source
