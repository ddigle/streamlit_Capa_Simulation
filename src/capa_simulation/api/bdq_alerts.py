# Purpose: 새 서버의 BigDataQuery 토큰 개발자 알림 넷(AD-10 · AD-11 · AD-23 · AD-24) 표지를 짓는다.

"""BigDataQuery 토큰 개발자 알림 넷 — 새 서버 판(장부 H2).

지금 앱은 결과 파일이 있는 서버(C-DEP)에서 모든 화면 회차 앞에 이 넷을 낸다
(`components/container_start_check.render_token_alert` — 실패 `AD-10`, 만료 1시간 전 `AD-11`,
자동 로그인 멈춤 `AD-23`, 멈추지 않은 채 서지 못함 `AD-24`). 새 서버는 요청마다 같은 판정으로 표지를
지어 돌려주고(그리지 않는다), 꽂는 자리(껍데기 알림 · Admin 알림)는 그 자리 주인이 정한다.

- **결과 파일이 없는 서버**(C-DEP 밖 — 개발 PC · 시험 빌드)는 빈 목록이다. 지금 앱이 그 서버에서
  이벤트 칸을 쓰지 않는 것과 같다(`render_token_alert` 가 `None`).
- **개발자 판정**은 지금 `sso_identity.viewer_is_developer`(쿠키를 다시 검증한 실제 개발자 —
  「이 등급으로 보기」 를 따르지 않음)의 새 서버 짝 `admin_walls.real_developer` 다. 개발자가
  아니면 넷 모두 해소 표지다(같은 수 · 같은 차례).
- **글 · 지문 · 대상**은 지금 함수를 그대로 부른다 — `AD-23` · `AD-24` 는 개발자 판정을 인자로 받는
  지금 함수(`login_stop_note` · `login_trouble_note`), `AD-10` · `AD-11` 은 판정을 안에서 읽는 지금
  함수(`token_alert_notes` · `expiry_alert_note`)와 같은 몸을 판정만 인자로 받아 다시 짓는다
  (`tests/test_web_bdq_alerts.py` 가 지금 함수와 맞댄다).
- 화면 조각(`components/*`)은 Streamlit 을 들이므로 모듈 머리에서 들이지 않는다 — 결과 파일이 있는
  서버에서 부를 때만(장부 5-2 「첫날은 지연 import 로」).

계정 · 비밀번호 · 토큰 값 · 예외 원문은 싣지 않는다(지금 표지와 같다).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    from capa_simulation import alerts
    from capa_simulation.io import bdq_login

# 넷의 차례(지금 `token_alert_notes` 와 같다).
CODES: Final = ("AD-10", "AD-11", "AD-23", "AD-24")
# `AD-10` 짧은 글 — 지금 `token_alert_notes` 의 글 그대로(시험이 맞댄다).
FAILURE_SHORT: Final = "BigDataQuery 로그인 토큰 실패 — 조회가 막힙니다"


def token_notes() -> list[dict[str, Any]]:
    """이 요청의 토큰 알림 넷(코드 차례) — 결과 파일이 없는 서버는 빈 목록. 개발자 판정은 요청
    신원(`admin_walls.real_developer`)이다."""
    from capa_simulation.io.container_start_report import report_file_exists

    if not report_file_exists():
        return []
    from capa_simulation.api import admin_walls

    return [dict(note) for note in notes_for(admin=admin_walls.real_developer())]


def notes_for(*, admin: bool) -> list[alerts.AlertNote]:
    """토큰 알림 넷의 표지 — 지금 `container_start_check.token_alert_notes` 와 같은 판정 · 글이되
    개발자 판정을 인자로 받는다. 결과 파일이 있는 서버에서만 부른다."""
    from capa_simulation import alerts
    from capa_simulation.components import container_start_check as check
    from capa_simulation.io.company_bigdataquery_adapter import last_query_failed_on_token
    from capa_simulation.io.container_start_report import (
        STATUS_FAILED,
        STEP_TOKEN,
        read_container_start_report,
    )

    report = read_container_start_report()
    step = None if report is None else report.steps.get(STEP_TOKEN)
    start_failed = step is not None and step.status == STATUS_FAILED
    query_failed = last_query_failed_on_token()
    view = check.login_view(report)
    active = (start_failed or query_failed) and admin
    failure = alerts.state_note(
        check.TOKEN_ALERT_CODE,
        scope=None,
        content=(start_failed, query_failed) if active else None,
        active=active,
        text=FAILURE_SHORT if active else None,
        full=(
            check._token_alert_text(
                step.reason if start_failed and step else None, query_failed, view=view
            )
            if active
            else None
        ),
        goto=_admin_area(),
        target=check._token_alert_target(start_failed, view) if active else None,
    )
    return [
        failure,
        expiry_note(view, admin=admin),
        check.login_stop_note(view, admin=admin),
        check.login_trouble_note(view, admin=admin),
    ]


def expiry_note(view: bdq_login.LoginView, *, admin: bool) -> alerts.AlertNote:
    """만료 1시간 전 `AD-11` — 지금 `bdq_token_admin.expiry_alert_note` 와 같은 몸(자동 로그인이 서
    있는 동안은 해소, 지문은 만료 시각 하나)이되 개발자 판정을 인자로 받는다."""
    from capa_simulation import alerts
    from capa_simulation.components import bdq_token_admin as token_admin
    from capa_simulation.io import bdq_token

    state = token_admin.read_current()
    expires = state.expires_at
    active = not view.standing and expires is not None and bdq_token.expiry_is_near(state) and admin
    return alerts.state_note(
        token_admin.EXPIRY_ALERT_CODE,
        scope=None,
        content=expires.isoformat() if active and expires is not None else None,
        active=active,
        text=(
            f"BigDataQuery 로그인 토큰 만료 "
            f"{token_admin._clock(expires, token_admin.SHORT_CLOCK_FORMAT)} — 새 토큰을 넣으세요"
            if active and expires is not None
            else None
        ),
        full=token_admin._expiry_alert_text(state) if active else None,
        goto=_admin_area(),
    )


def _admin_area() -> tuple[str, str]:
    """「그 화면으로」 — Admin Area(지금 표지의 `goto` 와 같다)."""
    from capa_simulation.navigation import ADMIN_AREA
    from capa_simulation.page_tabs_state import tab_label

    return tab_label(ADMIN_AREA), ADMIN_AREA.href
