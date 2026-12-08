# Purpose: Admin 접속 운영 몫(「통합인증 점검」 펼침 · 사건 고리, 모든 화면의 접속 명단 ·
# 로그인 갱신 알림)을 새 서버 창구와 알림 표지로 짓는다.

"""Admin 접속 운영 창구(`GET /api/v1/admin/sso-status`)와 틀 알림 표지(`shell_notes`).

C-DEP 에는 셸도 로그도 없어 로그인 문제를 볼 창이 Admin 「통합인증 점검」 펼침뿐이다. 그 펼침의
값(설정 판정 · 환경변수 표 · 사실 줄 · 로그인 누계 · 최근 사건 고리 · 명단 밖 로그인 · 로그인 전
실패 · 「복사」 글)은 새 서버 프로세스의 메모리(`auth.runtime`)에 있다 — 옛 입구로 바꿔 볼 수
없으므로 새 화면이 같은 값을 싣는다.

- **값은 지금 펼침(`components/sso_status.py`)과 같은 함수로 짓는다** — 그 모듈은 Streamlit 을
  끌고 오므로 처리기 안에서 들인다(`admin_area` 머리말과 같은 꼴). 이 모듈 머리는 Streamlit 을
  들이지 않는다(시험이 묶는다). 비밀값 · client id · 계정 원문은 그 함수들이 이미 싣지 않는다 —
  계정은 앞 두 글자, 포털 등록값 셋은 화면 줄에만 글자 그대로이고 「복사」 글에는 있음 · 없음이다.
- **보임은 지금과 같다** — 꺼짐이고 운영(`APP_ENV=prod`)이 아니면 `visible` 거짓만 싣는다(개발
  PC · 이 시험 빌드 그대로). 읽기는 Admin Area 와 같은 잠금(`read_gate` — 막힌 읽기는 감사 한
  줄)이다.
- **틀 알림**(`shell_notes`) — 지금 앱 정보 카드가 모든 화면 회차에 부르는 접속 명단 알림 넷
  (`AD-08` 못 읽음 · `AD-09` 환경변수 첫 버전 · `AD-19` 새 스스로 등록 · `AD-25` 등급 파일 못
  읽음 — `sso_status.render_access_alerts`)과 로그인 갱신 거절 `AD-21`
  (`sso_refresh_alert`)의 표지다. 개발자 회차에만 서고 다른 회차는 해소 표지(글 없음)다. 새
  서버의 틀 알림 자리(`api/app.py` 의 `shell/alerts`)가 이 함수를 부른다.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import read_gate

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.alerts import AlertNote

VIEW: Final = "admin_area"
TITLE: Final = "Admin Area"
SSO_BLOCK: Final = f"{VIEW}/sso_status"
# 환경변수 표 칸 폭(px) — 지금 `sso_status.environment_column_config` 와 같은 수(까닭 칸이
# 잘리지 않게).
ENVIRONMENT_WIDTHS: Final = {"환경변수": 220, "상태": 70, "까닭": 620}
# 「그 화면으로」 대상 종류 — 지금 `sso_status.SSO_STATUS_TARGET_KIND` ·
# `access_list_admin.ACCESS_LIST_TARGET_KIND` 와 같은 값(시험이 묶는다). 받는 쪽은 그 펼침을 연다.
SSO_STATUS_TARGET_KIND: Final = "sso_status"
ACCESS_LIST_TARGET_KIND: Final = "access_list"


def _table(frame: pd.DataFrame, widths: dict[str, int] | None = None) -> dict[str, Any]:
    """읽기 표 자료 — 칸 폭(px)이 있으면 싣고, 표 도구 막대 CSV 는 그 프레임으로 짓는다."""
    from capa_simulation.api import admin_area
    from capa_simulation.api.table_csv import offer

    columns = [str(name) for name in frame.columns]
    block = {
        "columns": [
            {
                "name": name,
                "label": name,
                **({"px": widths[name]} if widths and name in widths else {}),
            }
            for name in columns
        ],
        "rows": [
            [admin_area._plain(value) for value in row] for row in frame.itertuples(index=False)
        ],
    }
    return offer(block, frame)


# --------------------------------------------------------------------------- 통합인증 점검
def sso_section(now: dt.datetime | None = None) -> dict[str, Any]:
    """「통합인증 점검」 펼침의 값 — 지금 `sso_status.render_sso_status` 와 같은 차례 · 판정.

    - `conclusion` — 켜짐은 캡션 한 줄, 꺼짐(운영)은 열린 자물쇠 캡션 + 켜는 법 풍선과 「켜면 막힐
      문제」 줄, 막힘은 빨간 상자.
    - `events` 는 감사 기록이 꺼진 서버에만(켜진 서버는 「접속 · 작업 기록」 탭이 사람 단위 사건을
      보인다), 그때 앱 시작 실패는 `boot` 줄로 따로. 명단 밖 로그인 표도 감사가 꺼진 서버에만.
    - 「복사」 글은 리뷰로 나가는 글이라 포털 등록값 셋을 있음 · 없음으로만 싣는다(`status_text`).
    """
    from capa_simulation.auth import runtime
    from capa_simulation.auth.config import SsoMode

    cfg = runtime.config()
    if cfg.mode is SsoMode.OFF and not cfg.prod:
        return {"visible": False}
    from capa_simulation.audit import recorder as audit_recorder
    from capa_simulation.components import sso_status as screen

    moment = now or dt.datetime.now(dt.timezone.utc)
    title = f"통합인증 점검 · {screen.sso_verdict(cfg)}"
    if cfg.mode is SsoMode.ON:
        conclusion: dict[str, Any] = {
            "kind": "caption",
            "text": (
                screen.ON_CAPTION_LISTED if cfg.access.enforced else screen.ON_CAPTION_UNLISTED
            ),
        }
    elif cfg.mode is SsoMode.OFF:
        conclusion = {
            "kind": "caption",
            "icon": "lock_open",
            "text": screen.OFF_IN_PRODUCTION_CONCLUSION,
            "help": screen.off_in_production_help(cfg),
        }
    else:
        conclusion = {"kind": "error", "icon": "gpp_bad", "text": screen.BROKEN_CONCLUSION}
    redirect, *facts = screen.fact_lines(cfg, now=moment)
    on = cfg.mode is SsoMode.ON
    tables = not audit_recorder.enabled()
    events = screen.recent_event_table() if tables else None
    denied = screen.denied_account_line()
    anonymous = screen.anonymous_failure_line()
    return {
        "visible": True,
        "title": title,
        "copy": screen.status_text(title, cfg, now=moment),
        "conclusion": conclusion,
        "readiness": screen.readiness_line(cfg) if cfg.mode is SsoMode.OFF else None,
        "environment": _table(screen.environment_table(cfg), ENVIRONMENT_WIDTHS),
        "redirect": {"text": redirect, "help": screen.REDIRECT_HELP},
        "facts": facts,
        # 꺼짐(운영)은 갱신 경로가 404 라 누계가 늘 0 이고 로그인도 없다 — 켜짐에서만 싣는다.
        "flow": _line(screen.login_flow_line(), screen.LOGIN_FLOW_HELP) if on else None,
        "refresh": _line(screen.refresh_count_line(), screen.REFRESH_HELP) if on else None,
        "claims": screen.last_claims_line() if on else None,
        "events": (
            None
            if events is None
            else {
                "empty": "최근 사건 없음" if events.empty else None,
                "caption": None if events.empty else "최근 사건(새것 먼저)",
                "table": None if events.empty else _table(events),
            }
        ),
        "boot": None if tables else screen.boot_failure_line(),
        "denied": (
            None
            if denied is None
            else {
                "text": denied,
                "table": _table(screen.denied_account_table()) if tables else None,
            }
        ),
        "anonymous": (
            None
            if anonymous is None
            else {
                "text": anonymous,
                "help": screen.ANONYMOUS_HELP,
                "table": _table(
                    screen.recent_event_table(screen.ANONYMOUS_EVENT_LIMIT, anonymous=True)
                ),
            }
        ),
    }


def sso_view(request: Request) -> JSONResponse:
    """GET /admin/sso-status — 「통합인증 점검」 펼침 값(Admin Area 잠금 — 막힌 읽기는 감사 한
    줄)."""
    from capa_simulation.api import admin_area
    from capa_simulation.api.app import envelope, refusal

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    return envelope({"blocks": {SSO_BLOCK: sso_section()}})


# --------------------------------------------------------------------------- 틀 알림
def developer_alerts_visible() -> bool:
    """개발자 상태 알림을 세우나 — 지금 `admin_view.developer_alerts_visible` 의 새 판정(「이
    등급으로 보기」 를 따르지 않는다 — 미리 보기 중이면 실제 개발자다)."""
    from capa_simulation.api.stop_panel_view import fold_visible
    from capa_simulation.auth import request_context

    return request_context.preview_grade() is not None or fold_visible()


def _line(text: str, help_text: str) -> dict[str, str]:
    """캡션 한 줄과 그 풍선(지금 `st.caption(text, help=...)`)."""
    return {"text": text, "help": help_text}


def _goto() -> tuple[str, str]:
    return TITLE, VIEW


def _target(kind: str) -> Any:
    from capa_simulation import alerts

    return alerts.GotoTarget(kind=kind, scenario="-", revision="-")


def access_notes(*, admin: bool, now: int) -> list[AlertNote]:
    """접속 명단 알림 넷(`AD-08` · `AD-09` · `AD-19` · `AD-25`) — 지금
    `sso_status.render_access_alerts` 의 몸 그대로(시험이 지금 함수의 표지와 묶는다). S3 명단을 쓰는
    서버에서만 싣는다(아니면 빈 목록 — 지금은 Streamlit 호출이 하나도 없다). 해소 표지(개발자 아닌
    회차)에는 짧은 글 · 전문을 싣지 않는다."""
    from capa_simulation import alerts
    from capa_simulation.auth import access_store, grade_store, runtime
    from capa_simulation.components import sso_status as screen

    cfg = runtime.config()
    if not access_store.is_on(cfg):
        return []
    goto, target = _goto(), _target(ACCESS_LIST_TARGET_KIND)
    source = runtime.access_source()
    problem = None if source is None else source.problem
    unread = access_store.is_unread(cfg)
    active = (problem is not None or unread) and admin
    effect = "개발자만 들어옵니다" if unread else "지난 명단으로 판정합니다"
    todo = (
        screen.ACCESS_READ_FIX_STEP
        if problem is not None and access_store.needs_admin_fix(problem)
        else screen.ACCESS_READ_RETRY_STEP
    )
    ad08 = alerts.state_note(
        "AD-08",
        scope=None,
        content=(problem, unread) if active else None,
        active=active,
        text=f"접속 명단을 S3 에서 읽지 못했습니다 — {effect}" if active else None,
        full=(
            f"접속 명단을 S3 에서 읽지 못했습니다"
            f"{f'({screen.access_problem_text(problem)})' if problem is not None else ''}"
            f" — {effect}. {todo}"
            if active
            else None
        ),
        goto=goto,
        target=target,
    )
    seeded = source is not None and source.seeded and admin
    ad09 = alerts.state_note(
        "AD-09",
        scope=None,
        content=None,
        active=seeded,
        text="접속 명단이 환경변수 첫 버전입니다 — S3 파일 없음" if seeded else None,
        full=(
            "S3 명단 파일이 아직 없어 CAPA_ACCESS_USERS 를 첫 버전으로 씁니다. Admin 「접속 명단」 "
            "에서 첫 저장을 하면 파일이 생기고, 그 뒤에는 환경변수를 듣지 않습니다."
            if seeded
            else None
        ),
        goto=goto,
        target=target,
    )
    document = None if source is None else source.document
    days = screen.NEW_REGISTRATION_DAYS
    count, latest = (
        access_store.recent_self_registrations(document, now=now, days=days)
        if admin and document is not None
        else (0, "")
    )
    registered = admin and count > 0
    ad19 = alerts.state_note(
        "AD-19",
        scope=None,
        content=latest if registered else None,
        active=registered,
        text=f"새 등록 {count}명 — 최근 {days}일 스스로 등록" if registered else None,
        full=(
            f"최근 {days}일 동안 거절 화면의 「접속 권한 신청」 으로 "
            f"스스로 등록한 사람이 {count}명 명단에 있습니다. Admin 「접속 명단」 에서 "
            "등록 길 「스스로 등록」 줄을 보고 모르는 사람이면 지웁니다."
            if registered
            else None
        ),
        goto=goto,
        target=target,
    )
    grade_problem = grade_store.read_problem(cfg)
    grade_active = grade_problem is not None and admin
    grade_effect = (
        screen.GRADE_READ_UNREAD_EFFECT
        if grade_store.is_unread(cfg)
        else screen.GRADE_READ_HELD_EFFECT
    )
    ad25 = alerts.state_note(
        "AD-25",
        scope=None,
        content=grade_problem if grade_active else None,
        active=grade_active,
        text=screen.GRADE_READ_TEXT.format(effect=grade_effect) if grade_active else None,
        full=(
            f"{screen.GRADE_READ_TEXT.format(effect=grade_effect)}"
            f"({screen.access_problem_text(grade_problem)}). {screen.GRADE_READ_STEP}"
            if grade_active and grade_problem is not None
            else None
        ),
        goto=goto,
        target=target,
    )
    return [ad08, ad09, ad19, ad25]


def refresh_note(*, admin: bool) -> list[AlertNote]:
    """로그인 갱신 거절 `AD-21` — 지금 `sso_refresh_alert.render_refresh_alert` 의 몸 그대로.
    통합인증이 켜진 서버에서만 싣는다(아니면 빈 목록)."""
    from capa_simulation import alerts
    from capa_simulation.auth import runtime
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.components import sso_refresh_alert as screen

    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON:
        return []
    active = screen.refresh_refused() and admin
    note = alerts.state_note(
        screen.ALERT_CODE,
        scope=None,
        content=screen.CONTENT if active else None,
        active=active,
        text=screen.SHORT_TEXT if active else None,
        full=screen.FULL_TEXT.format(hours=cfg.session_seconds // 3600) if active else None,
        goto=_goto(),
        target=_target(SSO_STATUS_TARGET_KIND),
    )
    return [note]


def shell_notes(now: int | None = None) -> list[AlertNote]:
    """모든 화면의 틀 알림 자리(`shell/alerts`)에 더할 접속 운영 알림 — 접속 명단 넷 · 로그인
    갱신 거절. 통합인증 · S3 명단이 꺼진 서버(개발 PC · 이 시험 빌드)는 빈 목록이다(설정은 재시작
    전에 바뀌지 않으니 해소할 것도 없다)."""
    import time

    from capa_simulation.auth import access_store, runtime
    from capa_simulation.auth.config import SsoMode

    cfg = runtime.config()
    if cfg.mode is not SsoMode.ON and not access_store.is_on(cfg):
        return []
    admin = developer_alerts_visible()
    moment = int(time.time()) if now is None else now
    return [*access_notes(admin=admin, now=moment), *refresh_note(admin=admin)]


# --------------------------------------------------------------------------- 창구
def routes() -> list[Route]:
    """`api/admin_diag.py` 가 진단 창구와 함께 꽂는 접속 운영 창구들."""
    return [Route("/admin/sso-status", sso_view, methods=["GET"])]
