# Purpose: 새 서버 바깥 틀의 BDQ 토큰 알림 넷(AD-10 · 11 · 23 · 24)이 지금 앱 판정 · 글 그대로
# 한 번씩만 서는지 장면마다 맞댄다.

"""새 서버 BigDataQuery 토큰 개발자 알림 넷 — 장부 H2.

지금 앱은 결과 파일이 있는 서버(C-DEP)에서 모든 화면 회차 앞에 이 넷을 낸다
(`container_start_check.render_token_alert` — 바깥 틀 알림 자리). 새 서버는 그 함수를 그대로
빌려 바깥 틀(`GET /shell/status` 의 `shell/alerts`)에 싣는 한 갈래(`ops_alerts.state_notes` 의
`token`)로만 낸다 — 같은 넷을 따로 짓던 사본 모듈은 걷었다(같은 알림이 둘 서지 않게).

장면마다 지금 짓기(`container_start_check.token_alert_notes` — 개발자 판정 `sso_identity.
viewer_is_developer`)와 새 서버 바깥 틀 갈래(개발자 판정 `admin_walls.real_developer` — 요청 칸
신원)를 같은 장면에서 불러 표지가 한 글자도 다르지 않은지 본다. 장면은 합성이다 — 결과 파일(자동
로그인 칸 · 토큰 줄), `managed` + 키, tmp 토큰 폴더, 프로세스 기억에 둔 저장 객체
(`bdq_login_store.remember`), 조회 토큰 실패 표지. 가짜 BDQ 패키지 · S3 에는 묻지 않는다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from bdq_login_support import ACCOUNT, PASSWORD, new_key
from test_bdq_token import fake_jwt

from capa_simulation import settings as app_settings
from capa_simulation.api import admin_walls, ops_alerts, start_check_view
from capa_simulation.auth import request_context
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
# 넷의 차례(지금 `token_alert_notes` 와 같다).
CODES = ("AD-10", "AD-11", "AD-23", "AD-24")


@pytest.fixture(autouse=True)
def _fresh() -> Iterator[None]:
    request_context.install_api_judge()
    start_check_view.reset()
    ops_alerts.reset()
    company_bigdataquery_adapter._note_token_failure(False)
    yield
    company_bigdataquery_adapter._note_token_failure(False)
    start_check_view.reset()
    ops_alerts.reset()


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


def _frame_tokens(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> list[dict[str, Any]]:
    """새 서버 바깥 틀 알림(`ops_alerts.frame_notes`)의 토큰 넷 — 요청 칸 신원 판정을 바꿔 끼움."""
    monkeypatch.setattr(admin_walls, "real_developer", lambda: admin)
    return [note for note in ops_alerts.frame_notes() if note.get("code") in CODES]


def _both(monkeypatch: pytest.MonkeyPatch, *, admin: bool) -> list[dict[str, Any]]:
    """지금 짓기와 새 서버 바깥 틀 갈래를 같은 장면에서 — 같으면 새 표지(dict)를 돌려준다."""
    fresh = _frame_tokens(monkeypatch, admin=admin)
    with monkeypatch.context() as patch:
        patch.setattr(sso_identity, "viewer_is_developer", lambda: admin)
        current = [dict(note) for note in container_start_check.token_alert_notes()]
    assert fresh == current
    assert [note["code"] for note in fresh] == list(CODES)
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
def test_the_frame_notes_match_the_current_notes_scene_by_scene(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, scene: str, admin: bool
) -> None:
    cell, token_step, hand, expected = SCENES[scene]
    folder = _server(tmp_path, monkeypatch, cell, token_step=token_step)
    if hand is not None:
        hand(tmp_path, folder)

    notes = _both(monkeypatch, admin=admin)

    assert _active(notes) == (expected if admin else [])
    _secret_free(notes)


def test_each_token_alert_stands_once_in_the_outer_frame(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """바깥 틀 알림 묶음에서 토큰 넷은 한 번씩만 선다 — 같은 알림을 내는 둘째 길이 없다."""
    _server(tmp_path, monkeypatch, {"status": "unreached", "reason": "timeout"})
    company_bigdataquery_adapter._note_token_failure(True)
    monkeypatch.setattr(admin_walls, "real_developer", lambda: True)

    codes = [note.get("code") for note in ops_alerts.frame_notes()]

    assert [code for code in codes if code in CODES] == list(CODES)


def test_the_stop_and_trouble_notes_carry_the_bdq_login_box_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """멈춤 · 서지 못함은 Admin 「BDQ 자동 로그인」 펼침을 대상으로 든다 — 새 화면 Admin 이 그
    대상(`kind`)을 받아 펼침을 연다."""
    _server(tmp_path, monkeypatch, {"status": "unreached", "reason": "timeout"})
    notes = _both(monkeypatch, admin=True)
    trouble = next(note for note in notes if note["code"] == "AD-24")
    assert trouble["target"] == bdq_login_target()
    assert (trouble["page"], trouble["href"]) == (tab_label(ADMIN_AREA), ADMIN_AREA.href)


def test_a_server_without_the_start_report_raises_no_token_alert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """결과 파일이 없는 서버(C-DEP 밖 — 개발 PC · 시험 빌드)는 토큰 표지가 없다(지금 앱은 이벤트
    칸도 쓰지 않는다)."""
    monkeypatch.setattr(app_settings, "CONTAINER_START_REPORT_PATH", tmp_path / "none.json")
    company_bigdataquery_adapter._note_token_failure(True)
    assert _frame_tokens(monkeypatch, admin=True) == []


def test_a_view_that_cannot_be_read_falls_back_to_resolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """상태를 읽다 무엇이 나도 알림은 해소로 물러선다(지금 `login_view` 그대로)."""
    _server(tmp_path, monkeypatch, {"status": "rejected", "reason": "login_raised"})

    def explode(_start: object = None) -> bdq_login.LoginView:
        raise RuntimeError("view")

    monkeypatch.setattr(bdq_login, "current_view", explode)
    notes = _frame_tokens(monkeypatch, admin=True)
    assert [note["code"] for note in notes] == list(CODES)
    assert _active(notes) == []
