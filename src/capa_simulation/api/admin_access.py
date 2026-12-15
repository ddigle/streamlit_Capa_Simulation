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
ACCESS_BLOCK: Final = f"{VIEW}/access_list"
# 명단 사람 줄의 「빼기」 칸 표지 — 지금 편집 표의 줄 지우기 · 되살리기(`edit_grid` ROW_REMOVED)의
# 짝. 새 화면 편집 표에는 줄 지우기 op 가 없어 이 고르기 칸으로 뺄 사람을 고른다(비우면 되살림).
REMOVE_COLUMN: Final = "빼기"
REMOVE_MARK: Final = "빼기"
# 작업 줄 「고칠 칸 n개」 — 지금 `access_list_admin._render_actions` 의 빨간 글과 같은 글.
ERRORS_TEXT: Final = "고칠 칸 {n}개"
# 「기억한 명단으로 파일 다시 만들기」 — 새 화면 몫(지금 앱에는 없다). 받아 둔 명단 파일이
# 저장소에서 사라졌다고 읽힌 동안만 작업 줄에 선다(`access_store.can_restore`). 이름 · 풍선 ·
# 결과 글.
RESTORE_LABEL: Final = "기억한 명단으로 파일 다시 만들기"
RESTORE_HELP: Final = (
    "S3 에서 사라진 명단 파일을 기억한 명단(사람 · 개발자 등급)으로 다시 씁니다 — "
    "실무자 · 관리자 등급 파일은 쓰지 않습니다. "
    "서버를 다시 띄우면 기억한 명단도 사라지니 그 전에 누릅니다"
)
# 「접속 명단을 S3 에서 읽지 못했습니다」(`AD-08`) 전문 끝에 잇는 할 일 — 그 단추가 선 동안만.
RESTORE_ALERT_STEP: Final = (
    f"파일이 지워진 것이면 서버를 다시 띄우기 전에 그 곁의 「{RESTORE_LABEL}」 를 누릅니다."
)
RESTORED_MESSAGE: Final = (
    "기억한 명단으로 접속 명단 파일을 다시 만들었습니다 — 명단 {n} · 버전 {rev}"
)
RESTORE_PRESENT_MESSAGE: Final = (
    "S3 에 접속 명단 파일이 있어 다시 만들지 않았습니다 — 「다시 읽기」 로 받으세요"
)
RESTORE_NOTHING_MESSAGE: Final = "서버가 파일에서 받아 둔 명단이 없어 다시 만들지 않았습니다"
# 사라진 파일 때문에 막힌 저장 — 지금 앱 글(`CONFLICT_MESSAGE` · `DOWN_LIST_FAILED_MESSAGE`)의
# 「다시 읽기」 는 또 「파일 없음」 이라 풀리지 않으므로 그 단추를 말한다.
GONE_MESSAGE: Final = (
    f"S3 의 접속 명단 파일이 사라져 저장하지 않았습니다 — 「{RESTORE_LABEL}」 뒤 다시 저장하세요"
)
GONE_DOWN_MESSAGE: Final = (
    "등급 파일에는 적었고 명단은 파일이 사라져 저장하지 못해 개발자로 남았습니다 — "
    f"「{RESTORE_LABEL}」 뒤 다시 저장하세요"
)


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
    verdict = screen.sso_verdict(cfg)
    title = f"통합인증 점검 · {verdict}"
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
        # 목록 줄 둘째 줄 — 제목 끝 판정 · 점(D4-A): 켜짐 정상 · 꺼짐 볼 것 · 막힘.
        "verdict": verdict,
        "tone": {screen.VERDICT_ON: "ok", screen.VERDICT_BROKEN: "bad"}.get(verdict, "wait"),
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
    회차)에는 짧은 글 · 전문을 싣지 않는다.

    하나만 지금과 다르다 — 기억한 명단으로 파일을 다시 만들 수 있는 동안 `AD-08` 전문 끝에 그
    단추(새 화면에만 있다)를 잇는다(`RESTORE_ALERT_STEP`)."""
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
    if access_store.can_restore(cfg):
        todo = f"{todo} {RESTORE_ALERT_STEP}"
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


# --------------------------------------------------------------------------- 접속 명단
class AccessRefused(Exception):
    """접속 명단 창구 거절(상태 코드 · 코드 · 글)."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _verified() -> Any:
    """요청 신원(문지기가 검증해 넘긴 것) — 없으면 None. 지금 `sso_identity.verified_identity` 의
    짝."""
    from capa_simulation.auth import request_context

    held = request_context.current()
    return None if held is None else held.identity


def _developer(cfg: Any) -> Any:
    """명단을 고칠 실제 개발자의 신원 — 아니면 None(「이 등급으로 보기」 를 따르지 않는다)."""
    from capa_simulation.auth import access_store

    identity = _verified()
    if identity is None or not access_store.is_admin(cfg, identity.loginid):
        return None
    return identity


def _listed(cfg: Any, document: Any) -> tuple[dict[str, str], dict[str, str]]:
    """명단 사람(견주는 꼴 loginid → 지금 등급) · 등록 시각 글 — 지금 `access_list_grid.build_table`
    과 같은 읽기."""
    from capa_simulation.auth import grade_store

    listed: dict[str, str] = {}
    added: dict[str, str] = {}
    for entry in document.entries:
        listed[entry.loginid] = grade_store.grade_of(cfg, entry.loginid)
        added[entry.loginid] = entry.added_at
    return listed, added


def _grid_parts() -> dict[str, Any]:
    """표 하나(지금 `access_list_grid` — 명단 줄 · 새 줄)의 꼴: 분류 칸 「No.」 · 새 줄 수 · 줄 규칙
    (명단 줄 · 새 줄의 잠긴 칸과 까닭 — 나 자신 · 환경변수 개발자 줄은 `locked`) · 칸 형식(계정 꼴 ·
    글자 수) · 못 읽은 칸 까닭 글(지금 표 글 `errors` · `colErrors` · `locked`)."""
    from capa_simulation.components import access_list_grid as grid
    from capa_simulation.services import edit_grid_texts

    texts = edit_grid_texts.texts(grid.SPEC, changes_label=grid.CHANGES_LABEL)
    formats: dict[str, dict[str, Any]] = {}
    for column in grid.SPEC.value_columns:
        fmt = grid.SPEC.format_of(column)
        if fmt.kind != "text":
            continue
        own = {
            key: value
            for key, value in (("pattern", fmt.pattern), ("max_length", fmt.max_length))
            if value
        }
        if own:
            formats[column] = own
    return {
        "key_column": grid.KEY_COLUMN,
        "fresh_rows": grid.FRESH_ROWS,
        "fresh_label": "새 {n}",
        "listed_why": grid.LISTED_WHY,
        "fresh_locked": list(grid.RULE_KINDS[grid.FRESH].cols),
        "fresh_why": grid.FRESH_WHY,
        "formats": formats,
        "grid_texts": {
            "errors": {**texts["errors"], "pattern": grid.ACCOUNT_PATTERN_ERROR},
            "colErrors": texts.get("colErrors", {}),
            "locked": texts.get("locked", ""),
            "changesButton": grid.CHANGES_BUTTON,
        },
        "errors_text": ERRORS_TEXT,
    }


def _locked(cfg: Any, document: Any, own: str | None) -> dict[str, str]:
    """등급 · 줄을 바꿀 수 없는 사람 → 까닭(나 자신 · 환경변수 개발자 — 지금 표의 줄 규칙)."""
    from capa_simulation.auth import access_store
    from capa_simulation.components import access_list_grid as grid

    env = access_store.env_admins(cfg)
    out: dict[str, str] = {}
    for entry in document.entries:
        if entry.loginid == own:
            out[entry.loginid] = grid.SELF_WHY
        elif entry.loginid in env:
            out[entry.loginid] = grid.ENV_WHY
    return out


def access_section(now: int | None = None) -> dict[str, Any]:
    """「접속 명단」 펼침 값 — 지금 `access_list_admin.render_access_list_admin` 과 같은 보임
    (통합인증 · S3 명단이 켜진 서버의 실제 개발자)과 값(작업 줄 끝 캡션 · 명단 표 · 최근 등록 ·
    빼기).

    명단 표 줄마다 업무 키(`keys` — 견주는 꼴 loginid)와 편집을 시작할 때의 (등급, 등록 시각)
    (`origins` — 저장 판의 「그 사이 바뀐 줄」 대조), 바꿀 수 없는 줄의 까닭(`locked`)을 싣는다.
    """
    import time

    from capa_simulation.auth import access_store, grade_store, grades, runtime
    from capa_simulation.auth.access import entry_key

    cfg = runtime.config()
    if not access_store.is_on(cfg):
        return {"visible": False}
    identity = _developer(cfg)
    if identity is None:
        return {"visible": False}
    from capa_simulation.components import access_list_admin as screen
    from capa_simulation.components import access_list_grid as grid
    from capa_simulation.services import access_list_plan as plan

    source = runtime.access_source()
    document = None if source is None else source.document
    texts = {
        "title": screen.EXPANDER_LABEL,
        "save": screen.SAVE_LABEL,
        "save_help": screen.SAVE_HELP,
        "discard": "편집 취소",
        "discard_help": screen.DISCARD_HELP,
        "reread": "다시 읽기",
        "new_title": "새로 넣을 사람",
        "recent": screen.RECENT_LABEL,
    }
    if document is None:
        return {"visible": True, "read": False, "unread": "접속 명단 읽지 못함", **texts}
    own = entry_key(identity.loginid)
    listed, added = _listed(cfg, document)
    locked = _locked(cfg, document, own)
    access = runtime.current_access(cfg)
    caption = screen.list_caption(
        document.revision,
        len(document.entries),
        access.admin_count,
        len(access_store.env_admins(cfg)),
        unread=grade_store.read_problem(cfg) is not None,
    )
    rows = [
        [
            entry.loginid,
            entry.name or None,
            entry.dept or None,
            grid.date_text(entry.added_at) or None,
            grid.via_label(entry),
            grades.label_of(listed[entry.loginid]),
            None,
        ]
        for entry in document.entries
    ]
    recent = screen.recent_changes_table(document, now=int(time.time()) if now is None else now)
    columns = [*plan.VALUE_COLUMNS, REMOVE_COLUMN]
    return {
        "visible": True,
        "read": True,
        **texts,
        "caption": caption,
        "revision": int(document.revision),
        "columns": columns,
        "listed_locked": list(plan.LISTED_LOCKED_COLUMNS),
        "grade_options": list(plan.GRADE_OPTIONS),
        "remove_mark": REMOVE_MARK,
        "new_columns": [plan.ACCOUNT_COLUMN, plan.NAME_COLUMN, plan.DEPT_COLUMN, plan.GRADE_COLUMN],
        "keys": [entry.loginid for entry in document.entries],
        "origins": [[listed[entry.loginid], added[entry.loginid]] for entry in document.entries],
        "locked": locked,
        "rows": rows,
        "recent_table": None if recent.empty else _table(recent),
        "recent_empty": "없음" if recent.empty else None,
        "problems_lead": screen.PROBLEMS_LEAD,
        "restore": (
            {"label": RESTORE_LABEL, "help": RESTORE_HELP}
            if access_store.can_restore(cfg)
            else None
        ),
        **_grid_parts(),
    }


def _origins(raw: Any) -> dict[str, tuple[str, str]]:
    if not isinstance(raw, dict):
        return {}
    out: dict[str, tuple[str, str]] = {}
    for key, value in raw.items():
        if isinstance(value, list) and len(value) == 2 and all(isinstance(v, str) for v in value):
            out[str(key)] = (value[0], value[1])
    return out


def _grade_index(label: Any) -> float | None:
    """「등급」 칸 글(열람 · 실무자 · 관리자 · 개발자) → 고르기 칸 차례 번호(저장 판의 값 꼴)."""
    from capa_simulation.services import access_list_plan as plan

    if not isinstance(label, str) or label not in plan.GRADE_OPTIONS:
        return None
    return float(plan.GRADE_OPTIONS.index(label))


def _profile(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value)
    return text if text.strip() else None


def draft_of(body: dict[str, Any]) -> tuple[Any, tuple[str, ...]]:
    """창구 본문 → 저장 판의 초안(`edit_grid.DraftState`)과 새 줄 키. 등급 바꿈은 「등급」 칸,
    빼기는 줄 지우기 표지, 새 사람은 새 줄(`+1` …)의 칸이다 — 지금 표가 세션 칸에 쥐는 초안과 같은
    꼴."""
    from capa_simulation.services import access_list_plan as plan
    from capa_simulation.services.edit_grid import ROW_REMOVED

    cells: dict[str, dict[str, Any]] = {}
    changed = body.get("grades")
    if isinstance(changed, dict):
        for key, label in changed.items():
            cells.setdefault(str(key), {})[plan.GRADE_COLUMN] = _grade_index(label)
    removed = body.get("removed")
    if isinstance(removed, list):
        for key in removed:
            cells.setdefault(str(key), {})[ROW_REMOVED] = 1.0
    fresh: list[str] = []
    added = body.get("added")
    if isinstance(added, list):
        for number, person in enumerate(
            (item for item in added if isinstance(item, dict)), start=1
        ):
            key = plan.fresh_key(number)
            fresh.append(key)
            row = {
                plan.ACCOUNT_COLUMN: _profile(person.get("account")),
                plan.NAME_COLUMN: _profile(person.get("name")),
                plan.DEPT_COLUMN: _profile(person.get("dept")),
                plan.GRADE_COLUMN: _grade_index(person.get("grade")),
            }
            if any(value is not None for value in row.values()):
                cells[key] = row
    draft = {"cells": cells, "bad": {}} if cells else None
    return draft, tuple(fresh)


def _say_the_file_is_gone(cfg: Any, saved: Any, grades_before: Any) -> None:
    """명단 파일이 사라졌다고 읽힌 동안(`access_store.can_restore`) 명단 쓰기가 막힌 글을 「기억한
    명단으로 파일 다시 만들기」 를 말하는 글로 바꾼다. 같은 글이라도 이번 저장이 등급 파일에서
    「그 사이 바뀜」 으로 막혔으면 명단을 다시 만들어도 풀리지 않으므로 그대로 둔다."""
    from capa_simulation.auth import access_store, runtime
    from capa_simulation.components import access_list_admin as screen

    if not access_store.can_restore(cfg):
        return
    saved.warnings = [
        GONE_DOWN_MESSAGE if text == screen.DOWN_LIST_FAILED_MESSAGE else text
        for text in saved.warnings
    ]
    now = runtime.grade_source()
    problem = None if now is None or now is grades_before else now.save_problem
    if saved.refusal == screen.CONFLICT_MESSAGE and (problem is None or problem.kind != "conflict"):
        saved.refusal = GONE_MESSAGE


def save_access_list(body: dict[str, Any]) -> dict[str, Any]:
    """「저장」 — 보낸 고침을 저장 판으로 읽어(`access_list_plan.plan_changes`) 문제가 없으면 지금
    저장 함수 차례(빼기 → 등급 → 넣기 — `access_list_admin._write_plan`)로 쓴다. 결과 글은 지금
    알림 글 그대로이고(명단 파일이 사라진 동안 막힌 글만 `_say_the_file_is_gone`), 쓴 줄
    키(`done`)를 돌려준다(화면이 그 고침만 걷는다)."""
    from capa_simulation.api.admin_area import caption_text
    from capa_simulation.auth import access_store, runtime
    from capa_simulation.auth.access import entry_key
    from capa_simulation.components import access_list_admin as screen
    from capa_simulation.services import access_list_plan as plan

    cfg = runtime.config()
    if not access_store.is_on(cfg):
        raise AccessRefused(404, "access_list_off", "접속 명단을 쓰지 않는 서버입니다")
    identity = _developer(cfg)
    if identity is None:
        raise AccessRefused(403, "not_admin", screen.NOT_ADMIN_MESSAGE)
    source = runtime.access_source()
    document = None if source is None else source.document
    if document is None:
        return {"saved": False, "level": "error", "message": screen.UNREAD_MESSAGE, "done": []}
    draft, fresh = draft_of(body)
    if draft is None:
        return {"saved": False, "level": "info", "message": screen.NOTHING_CHANGED, "done": []}
    own = entry_key(identity.loginid)
    listed, added = _listed(cfg, document)
    changes = plan.plan_changes(
        draft,
        listed=listed,
        fresh=fresh,
        locked=frozenset(_locked(cfg, document, own)),
        added_at=added,
        origins=_origins(body.get("origins")),
    )
    if changes.problems.any:
        message = screen.PROBLEMS_LEAD + changes.problems.text()
        return {
            "saved": False,
            "message": message,
            "refused": {"code": "invalid", "message": message, "status": 422},
        }
    if changes.empty:
        return {"saved": False, "level": "info", "message": screen.NOTHING_CHANGED, "done": []}
    grades_before = runtime.grade_source()
    saved = screen._write_plan(cfg, identity, changes)
    _say_the_file_is_gone(cfg, saved, grades_before)
    parts = saved.parts()
    done = sorted(saved.done)
    if saved.refusal is not None:
        before = f" — 앞서 저장: {' · '.join(parts)}" if parts else ""
        return {
            "saved": bool(parts),
            "level": "error",
            # 지금 알림은 `flash` 가 평문으로 풀어 낸다 — 저장소 오류 코드의 막음을 여기서 푼다.
            "message": caption_text(saved.refusal) + before,
            "done": done,
        }
    if saved.warnings:
        return {
            "saved": True,
            "level": "error",
            "message": " · ".join([*saved.warnings, *parts]),
            "done": done,
        }
    return {
        "saved": True,
        "level": "success",
        "message": f"접속 명단을 저장했습니다 — {' · '.join(parts)} · 버전 {saved.revision}",
        "done": done,
    }


def reread_access_list(body: dict[str, Any]) -> dict[str, Any]:
    """「다시 읽기」 — 명단과 등급 파일을 함께(`grade_store.reread`). 실패해도 메모리 한 벌은
    그대로다. 보낸 고침의 처음 값(`origins`)이 새로 읽은 명단과 다른 줄 키(`stale`)를 돌려준다 —
    화면이 그 줄의 고침을 걷는다(지금 `access_list_grid.drop_stale`)."""
    from capa_simulation.api.admin_area import caption_text
    from capa_simulation.auth import access_store, grade_store, runtime
    from capa_simulation.auth.access import ListDocument
    from capa_simulation.components import access_list_admin as screen
    from capa_simulation.components.sso_status import access_problem_text
    from capa_simulation.services import access_list_plan as plan

    cfg = runtime.config()
    if not access_store.is_on(cfg):
        raise AccessRefused(404, "access_list_off", "접속 명단을 쓰지 않는 서버입니다")
    try:
        listed_problem, graded_problem = grade_store.reread(cfg, _verified())
    except access_store.NotAdminError as error:
        raise AccessRefused(403, "not_admin", screen.NOT_ADMIN_MESSAGE) from error
    problem = listed_problem or graded_problem
    if problem is not None:
        lead = screen.LIST_READ_FAILED if listed_problem is not None else screen.GRADES_READ_FAILED
        return {
            "saved": False,
            "level": "error",
            "message": f"{lead} — {caption_text(access_problem_text(problem))}",
            "stale": [],
        }
    source = runtime.access_source()
    document = ListDocument() if source is None else source.document or ListDocument()
    listed, added = _listed(cfg, document)
    origins = _origins(body.get("origins"))
    stale = sorted(key for key in origins if plan.is_stale(key, listed, added, origins))
    return {
        "saved": False,
        "level": "success",
        "message": (
            f"접속 명단을 다시 읽었습니다 — 명단 {len(document.entries)} · 버전 {document.revision}"
            + (f" · 그 사이 바뀐 줄 {len(stale)}개의 고침을 걷었습니다" if stale else "")
        ),
        "stale": stale,
    }


def restore_access_list(_body: dict[str, Any]) -> dict[str, Any]:
    """「기억한 명단으로 파일 다시 만들기」 — 저장소에 명단 파일이 없을 때만 메모리의 명단을 그대로
    다시 쓴다(`access_store.restore_file` — 쓰기 직전에 저장소를 다시 본다). 결과 글은 수만이다."""
    from capa_simulation.api.admin_area import caption_text
    from capa_simulation.auth import access_store, runtime
    from capa_simulation.components import access_list_admin as screen
    from capa_simulation.io.s3_small import S3Failure

    cfg = runtime.config()
    if not access_store.is_on(cfg):
        raise AccessRefused(404, "access_list_off", "접속 명단을 쓰지 않는 서버입니다")
    if _developer(cfg) is None:
        raise AccessRefused(403, "not_admin", screen.NOT_ADMIN_MESSAGE)
    try:
        written = access_store.restore_file(cfg, _verified())
    except access_store.NotAdminError as error:
        raise AccessRefused(403, "not_admin", screen.NOT_ADMIN_MESSAGE) from error
    except access_store.StoreUnreadError:
        return {"saved": False, "level": "error", "message": RESTORE_NOTHING_MESSAGE}
    except access_store.FilePresentError:
        return {"saved": False, "level": "error", "message": RESTORE_PRESENT_MESSAGE}
    except S3Failure as failure:
        message = caption_text(screen.save_failure_message(failure))
        return {"saved": False, "level": "error", "message": message}
    return {
        "saved": True,
        "level": "success",
        "message": RESTORED_MESSAGE.format(n=len(written.entries), rev=written.revision),
    }


def access_view(request: Request) -> JSONResponse:
    """GET /admin/access-list — 「접속 명단」 펼침 값(Admin Area 잠금 — 막힌 읽기는 감사 한 줄)."""
    from capa_simulation.api import admin_area
    from capa_simulation.api.app import envelope, refusal

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    return envelope({"blocks": {ACCESS_BLOCK: access_section()}})


def _access_write(work: Any) -> Any:
    """접속 명단 쓰기 창구 한 벌 — 본문 · Admin 잠금(거절 감사 한 줄) 뒤 S3 쓰기를 스레드 풀에서."""

    async def route(request: Request) -> JSONResponse:
        from starlette.concurrency import run_in_threadpool

        from capa_simulation.api import admin_area
        from capa_simulation.api.app import refusal

        try:
            body = await admin_area._body(request)
            admin_area._require_open_write()
            data = await run_in_threadpool(work, body)
        except admin_area.AdminError as error:
            return admin_area._refuse(error)
        except AccessRefused as error:
            return refusal(error.status, error.code, error.message)
        return admin_area._reply(data)

    return route


# --------------------------------------------------------------------------- 창구
def routes() -> list[Route]:
    """`api/admin_diag.py` 가 진단 창구와 함께 꽂는 접속 운영 창구들."""
    return [
        Route("/admin/sso-status", sso_view, methods=["GET"]),
        Route("/admin/access-list", access_view, methods=["GET"]),
        Route("/admin/access-list", _access_write(save_access_list), methods=["PUT"]),
        Route("/admin/access-list/reread", _access_write(reread_access_list), methods=["POST"]),
        Route("/admin/access-list/restore", _access_write(restore_access_list), methods=["POST"]),
    ]
