# Purpose: Admin Area 의 「통합인증 점검」 펼침과 「서버 시작 점검」 표의 통합인증 줄을 짓는다.

"""통합인증 점검.

C-DEP 서버에는 셸도 로그도 없어 통합인증의 설정 판정 · 서명 인증서 · 최근 사건을 Admin Area 에서
읽는다. **값은 싣지 않는다** — 환경변수는 이름과 있음/없음 · 까닭만, 비밀값(`JWT_SECRET_KEY`)은
「있음 · 검사 통과」 같은 사실만, client id 는 「있음」 만, 접속 명단은 개수만, 클레임은 이름만,
계정은 앞 두 글자만(`mask_account`)이다.
redirect_uri · issuer 는 비밀이 아니고 포털 등록값과 한 글자씩 대 봐야 하므로 글자 그대로 싣는다.

- 꺼짐이고 운영(`APP_ENV=prod`)이 아니면 아무것도 그리지 않는다 — 개발 PC · 사내 WebIDE 화면 그대로.
- 꺼짐(운영)이면 「주소를 아는 사람은 누구나 들어옵니다」 경고와 「켜면 막힐 문제」(`readiness`)를
  그린다. 다만 운영 서버의 Admin Area 는 개발자에게만 열리고(`sso_identity.admin_area_locked`) 꺼진
  서버에는 개발자 신원이 없어 이 펼침은 화면에 닿지 않는다 — 켜기 전 미리 보기 길이 없고, 켜려다
  막히면 설정 화면(`web.config_page`)의 접힌 「개발자용 진단」 이 「고칠 것 n개」 와 다시 접힌
  「환경변수 전체(n)」 표(이 펼침과 같은 꼴)로 까닭을 말한다(`docs/sso_setup.md` 5장). 운영인데
  꺼짐 알림 `AD-02` 는 이 펼침이 아니라 Admin Area 가 잠금 판정 앞에서 낸다
  (`render_off_in_production_alert`) — 잠긴 회차에도 Alarm 으로 닿는다.
- 막힘이면 문지기가 앱을 열지 않으므로 이 펼침에 닿지 않는다(설정 화면이 진단 창구다). 닿았다면
  문지기 없이 뜬 것이고 `app.py` 가 먼저 멈춘다 — 그래도 판정은 그대로 그린다.

설정은 프로세스가 기동 때 한 번 읽은 것(`auth.runtime.config`)이고, 최근 사건은 프로세스 메모리의
고리(재시작하면 비워진다)다. 명단 밖 로그인은 그 고리를 밀어내지 못하게 계정별 표로 따로 그린다.
켜짐이면 로그인 유지 시간(마지막 사용 뒤 · 최대) 사실 줄 아래에 로그인 갱신
(`POST /auth/sso/refresh`) 결과 누계 한 줄을 싣는다 — 갱신은 사건 고리에 적지 않는다(5분마다
사람마다 한 줄이면 고리가 갱신으로만 찬다). 그 아래 마지막 로그인의 클레임 이름 한 줄은 ADFS 가 그룹
클레임을 주는지 보는 길이다(재시작하면 비워진다). DB 를 열지 않는다.

S3 명단 줄(`access_s3_line`)은 「C-DEP 에서 S3 로 닿는가」 의 답이다 — 키 · 서명 · 명단 값 ·
주소를 싣지 않아 리뷰 압축본에 그대로 옮길 수 있다. 쓰기 권한은 저장해 보기 전에는 모른다(GET ·
HEAD 가 되어도).

접속 명단 상태 알림 셋(`AD-08` 못 읽음 · `AD-09` 환경변수 첫 버전 · `AD-19` 새 스스로 등록 —
`render_access_alerts`)은 이 펼침이 아니라 앱 정보 카드(`app_credits.render_app_credits` — 모든 화면
모든 회차)가 부른다. 못 읽은 동안은 개발자만 들어오므로 개발자가 Admin 을 열기 전 어느 화면에서나
알아야 한다(2026-11-08 사용자 답 U4).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from streamlit.elements.lib.column_types import ColumnConfig

from capa_simulation import alerts, sync_boot
from capa_simulation.audit import recorder as audit_recorder
from capa_simulation.audit import shipper as audit_shipper
from capa_simulation.auth import access_store, grade_store, grades, names, runtime
from capa_simulation.auth.access import SourceProblem
from capa_simulation.auth.config import SsoConfig, SsoMode, SsoProblem
from capa_simulation.components import admin_view, sso_identity
from capa_simulation.components.diagnostic_copy import (
    diagnostic_text,
    plain_lines,
    render_diagnostic_copy,
    table_lines,
)
from capa_simulation.components.literal_markdown import literal_markdown
from capa_simulation.components.object_sync_status import sync_panel_target
from capa_simulation.io import s3_small
from capa_simulation.io.container_start_report import (
    STATUS_FAILED,
    STATUS_LABELS,
    STATUS_OK,
    STATUS_SKIPPED,
    mask_account,
)
from capa_simulation.korea_time import kst_clock
from capa_simulation.navigation import ADMIN_AREA, ADMIN_AREA_LOG_TAB
from capa_simulation.page_tabs_state import tab_label
from capa_simulation.sidebar_status import open_remembered_box, remembered_expander

# 펼침 key. 「서버 시작 점검」 바로 뒤 · 탭 묶음 위에 서므로 자리를 key 로 고정한다.
EXPANDER_KEY = "admin_area_sso_status"
# 알림의 「그 화면으로」 가 Admin Area 에 닿은 뒤 이 펼침을 여는 받는 쪽의 이름
# (`alerts.GotoTarget`).
SSO_STATUS_TARGET_KIND = "sso_status"
# 감사 알림이 여는 탭(아이콘 없이 — `alerts.state` 의 `tab`).
AUDIT_TAB_NAME = ADMIN_AREA_LOG_TAB.split(": ", 1)[-1]
COPY_KEY = "sso_status"
START_STEP_LABEL = "통합인증"
RECENT_EVENT_LIMIT = 20
ANONYMOUS_EVENT_LIMIT = 10
ANONYMOUS_COUNT_LIMIT = 8
DENIED_ACCOUNT_LIMIT = 20
CERT_WARNING_DAYS = 30
# 진단 펼침의 시각 꼴 — KST 초까지(`korea_time` — `container_start_check` 도 이 꼴로 적는다).
CLOCK_FORMAT = "%Y-%m-%d %H:%M:%S"
# 「새 등록」 알림(`AD-19`)이 세는 기간(일).
NEW_REGISTRATION_DAYS = 30
# 앱 시작 실패 줄의 머리 낱말(`boot_failure_line`).
BOOT_FAILURE_LABEL = "앱 시작 실패"

# 비밀값 줄의 까닭 — 값은 싣지 않고 검사를 지났다는 사실만. 사람이 고른 문장인지는 가리지 못한다.
SECRET_CHECKS_PASSED = "길이 · 글자 가짓수 · 자리표 · 되풀이 · 차례 검사 통과(무작위 값인지는 모름)"

VERDICT_ON = "켜짐"
VERDICT_OFF = "꺼짐"
VERDICT_OFF_PROD = "꺼짐(운영)"
VERDICT_BROKEN = "막힘"

# 로그인 갱신 결과 누계의 화면 이름(`runtime.REFRESH_OUTCOMES` 차례).
REFRESH_OUTCOME_LABELS: dict[str, str] = {
    "renewed": "다시 발급",
    "skipped": "건너뜀",
    "unauthorized": "로그인 없음",
    "forbidden": "출처·머리 거절",
    "bad_request": "꼴 거절",
}
# 로그인 갱신 누계 줄의 풍선 — 범위와 「출처·머리 거절」 을 읽는 법(설계 규칙 UI-TXT-01).
REFRESH_HELP = (
    "앱을 쓰는 동안 로그인을 늘린 횟수의 기동 뒤 누계입니다 — 재시작하면 0 입니다. 「출처·머리 "
    f"거절」 만 늘고 「다시 발급」 이 0 이면 접속 주소가 `{names.ENV_PUBLIC_URL}` 과 같은지 봅니다."
)
# 로그인 시작 · 돌아옴 누계 줄의 풍선 — 범위와 「ADFS 화면에서 멈춤」 을 읽는 법.
LOGIN_FLOW_HELP = (
    "브라우저가 통합인증(ADFS)으로 간 로그인 시작과 그 가운데 앱으로 돌아온 수의 기동 뒤 "
    "누계입니다 — 재시작하면 0 입니다. 링크 미리보기 · 감시 요청 · 같은 로그인의 다시 보냄은 세지 "
    "않습니다. 돌아옴이 시작보다 훨씬 적으면 사람들이 ADFS 화면에서 멈춘 것입니다 — 포털 등록 주소"
    "(redirect\\_uri) · 앱 등록 번호 · ADFS 장애 · 계정 잠김은 앱으로 돌아오지 않아 사건이 남지 "
    "않습니다. 멈춘 화면을 찍어 받아 그 글로 고칩니다."
)
# redirect_uri 줄의 풍선 — 포털 등록값과 대 보는 법.
REDIRECT_HELP = "redirect\\_uri 는 포털 Endpoint URL 과 한 글자도 같아야 합니다."
ANONYMOUS_HELP = "로그인하지 않은 누구나 보낼 수 있는 요청이라 따로 셉니다."

# S3 명단을 읽거나 쓰지 못한 까닭의 화면 이름(`io/s3_small` · `auth/access_store` 분류).
ACCESS_PROBLEM_LABELS: dict[str, str] = {
    s3_small.KIND_UNREACHABLE: "주소에 닿지 못함",
    s3_small.KIND_TIMEOUT: "시간 초과",
    s3_small.KIND_TLS: "인증서 확인 실패",
    s3_small.KIND_AUTH: "인증 거절",
    s3_small.KIND_NO_BUCKET: "버킷 없음",
    s3_small.KIND_TOO_LARGE: "파일이 너무 큼",
    s3_small.KIND_OTHER: "그 밖의 응답",
    access_store.KIND_CORRUPT: "파일 깨짐",
    access_store.KIND_UNKNOWN_FORMAT: "모르는 파일 형식",
    access_store.KIND_CONFIG: "설정 값 빠짐 · 틀림",
    access_store.KIND_FILE_GONE: "파일 없음",
}

ON_CAPTION_LISTED = "통합인증이 켜져 있습니다 — 로그인하고 접속 명단에 있는 사람만 앱에 들어옵니다."
ON_CAPTION_UNLISTED = (
    "통합인증이 켜져 있습니다 — 접속 명단이 꺼져 있어 로그인한 사람은 모두 들어옵니다."
)
OFF_IN_PRODUCTION_CONCLUSION = (
    "운영 서버인데 통합인증이 꺼져 있습니다 — 주소를 아는 사람은 누구나 들어옵니다."
)
OFF_IN_PRODUCTION_HELP = (
    f"포털 승인 메일의 Client ID 를 환경변수(`{names.ENV_CLIENT_ID}`)에 넣으면 켜집니다."
)
OFF_IN_PRODUCTION_WARNING = f"{OFF_IN_PRODUCTION_CONCLUSION} {OFF_IN_PRODUCTION_HELP}"
# `CAPA_SSO=off` 로 꺼진 서버의 까닭 낱말과 켜는 법(`off_in_production_help`) — C-DEP 에서 꺼지는
# 길은 그 칸뿐이라 client id 가 이미 있으면 그것을 넣으라고 하지 않는다.
SWITCHED_OFF_FLAG = f"{names.ENV_SSO}=off"
SWITCHED_OFF_HELP = f"환경변수 표의 `{SWITCHED_OFF_FLAG}` 칸을 걷으면 켜집니다."
SWITCHED_OFF_NO_CLIENT_HELP = (
    f"포털 승인 메일의 Client ID 를 환경변수(`{names.ENV_CLIENT_ID}`)에 넣고 "
    f"`{SWITCHED_OFF_FLAG}` 칸을 걷으면 켜집니다."
)
# `AD-08` 전문의 할 일 두 갈래(거절 화면 「점검 중」 과 같은 가름 — `access_store.needs_admin_fix`).
ACCESS_READ_RETRY_STEP = "잠시 뒤 Admin 「접속 명단」 의 「다시 읽기」 로 다시 읽습니다."
ACCESS_READ_FIX_STEP = (
    "다시 해도 같은 까닭입니다 — 환경변수 · 저장소 권한 · 명단 파일을 고친 뒤 "
    "Admin 「접속 명단」 의 「다시 읽기」 로 다시 읽습니다."
)
BROKEN_CONCLUSION = "통합인증 설정을 마치지 못했습니다"


def sso_verdict(cfg: SsoConfig) -> str:
    if cfg.mode is SsoMode.ON:
        return VERDICT_ON
    if cfg.mode is SsoMode.BROKEN:
        return VERDICT_BROKEN
    return VERDICT_OFF_PROD if cfg.prod else VERDICT_OFF


def sso_start_step(cfg: SsoConfig | None = None) -> tuple[str, str, str]:
    """「서버 시작 점검」 표의 넷째 줄 `(단계, 결과, 까닭)` — 결과 파일이 아니라 지금 설정에서."""
    current = runtime.config() if cfg is None else cfg
    if current.mode is SsoMode.ON:
        return START_STEP_LABEL, STATUS_LABELS[STATUS_OK], ""
    if current.mode is SsoMode.OFF:
        reason = SWITCHED_OFF_FLAG if current.switched_off else f"{names.ENV_CLIENT_ID} 없음"
        return START_STEP_LABEL, STATUS_LABELS[STATUS_SKIPPED], reason
    problem_names = " · ".join(dict.fromkeys(problem.env for problem in current.problems))
    return START_STEP_LABEL, STATUS_LABELS[STATUS_FAILED], problem_names


def _off_steps(cfg: SsoConfig) -> tuple[str, str]:
    """꺼진 운영 서버의 (알림 짧은 글의 할 일, 켜는 법 한 문장) 짝 — `CAPA_SSO=off` 로 꺼졌으면 그
    칸을 걷는다(client id 도 없으면 둘 다)."""
    if not cfg.switched_off:
        return "Client ID 환경변수를 넣으세요", OFF_IN_PRODUCTION_HELP
    if cfg.client_id:
        return f"{SWITCHED_OFF_FLAG} 칸을 걷으세요", SWITCHED_OFF_HELP
    return f"Client ID 를 넣고 {SWITCHED_OFF_FLAG} 칸을 걷으세요", SWITCHED_OFF_NO_CLIENT_HELP


def off_in_production_help(cfg: SsoConfig) -> str:
    """꺼진 운영 서버를 켜는 법 한 문장(`_off_steps` 짝의 둘째)."""
    return _off_steps(cfg)[1]


def started_environment_caption(presence: dict[str, bool] | None) -> str | None:
    """결과 파일에 남은 「시작 때 있던 통합인증 환경변수」 한 줄. 그 칸이 없는 옛 파일은 `None`."""
    if presence is None:
        return None
    present = [name for name in names.SSO_ENVIRONMENT if presence.get(name)]
    listed = " · ".join(f"`{name}`" for name in present) if present else "없음"
    return f"**시작 때 있던 통합인증 환경변수** · {listed}"


def _problem_text(problems: list[SsoProblem]) -> str:
    return " · ".join(problem.reason for problem in problems)


def environment_table(cfg: SsoConfig) -> pd.DataFrame:
    """환경변수 이름 | 상태 | 까닭. 값은 싣지 않는다.

    켜짐 · 막힘은 `problems`, 꺼짐은 「켜면 막힐 문제」(`readiness`)를 까닭으로 싣는다. 알림
    (`notices` — 인증서 만료 가까움 등)은 막지 않으므로 상태를 바꾸지 않고 까닭에만 붙인다.
    """
    issues: dict[str, list[SsoProblem]] = {}
    for problem in cfg.problems if cfg.mode is not SsoMode.OFF else cfg.readiness:
        issues.setdefault(problem.env, []).append(problem)
    notices: dict[str, list[SsoProblem]] = {}
    for notice in cfg.notices:
        # 파일이 없는 동안 이 목록은 첫 버전이다 — 「쓰지 않음」 이 아니다.
        if notice.code == "s3_users_ignored" and not access_store.holds_a_file():
            continue
        notices.setdefault(notice.env, []).append(notice)
    rows: list[tuple[str, str, str]] = []
    for name in names.SSO_ENVIRONMENT:
        present = cfg.env_presence.get(name, False)
        found = issues.pop(name, [])
        if found:
            status = "틀림" if present else "없음"
            reason = _problem_text(found)
        elif name == names.ENV_SECRET and present:
            status, reason = "있음", SECRET_CHECKS_PASSED
        else:
            status, reason = ("있음" if present else "없음"), ""
        extra = _problem_text(notices.pop(name, []))
        rows.append((name, status, " · ".join(part for part in (reason, extra) if part)))
    for env, found in issues.items():
        rows.append((env, "틀림", _problem_text(found)))
    return pd.DataFrame(rows, columns=["환경변수", "상태", "까닭"])


def environment_column_config() -> dict[str, ColumnConfig]:
    """까닭은 기본 폭에서 잘려 넓히고 나머지 칸은 줄인다 — 앱 관리자(개발자)가 셀을 눌러 펴지
    않고 읽는다.
    px 로 적는 까닭은 `container_start_check.step_column_config` 와 같다."""
    return {
        "환경변수": st.column_config.TextColumn(width=220),
        "상태": st.column_config.TextColumn(width=70),
        "까닭": st.column_config.TextColumn(width=620),
    }


def _days_left(now: datetime, not_after: datetime) -> int:
    return (not_after - now).days


def access_line(cfg: SsoConfig) -> str:
    """접속 명단 사실 한 줄 — 개수만. 통합인증이 켜져 있지 않으면 명단은 아직 듣지 않는다.

    S3 명단을 쓰는 켜진 서버는 등급 넷(개발자 · 관리자 · 실무자 · 열람 — 「접속 명단」 표와 같은
    판정 `grade_store.grade_of`)으로 센다. 그 밖(환경변수 명단 · 아직 켜지지 않음)은 등급 파일을
    읽지 않아 개발자와 「그 밖」 둘이다."""
    access = runtime.current_access(cfg)
    if not access.enforced:
        return "**접속 명단** · 꺼짐(인증된 사람 전부)"
    state = "켜짐" if cfg.mode is SsoMode.ON else "통합인증이 켜지면 적용"
    if access_store.is_on(cfg):
        counts = dict.fromkeys(grades.GRADES, 0)
        for loginid in access.grades:
            counts[grade_store.grade_of(cfg, loginid)] += 1
        people = " · ".join(
            f"{grades.label_of(grade)} {counts[grade]}" for grade in reversed(grades.GRADES)
        )
    else:
        people = f"개발자 {access.admin_count} · 그 밖 {access.user_count}"
    return f"**접속 명단** · {state} · {people} · 읽지 못함 {access.unreadable_count}"


def access_problem_text(problem: SourceProblem) -> str:
    """까닭 한 조각 — 분류 이름과 HTTP 상태 · 저장소 오류 코드. 값 · 키는 어디에도 없다."""
    label = ACCESS_PROBLEM_LABELS.get(problem.kind, problem.kind)
    details = [f"HTTP {problem.status}" if problem.status else "", literal_markdown(problem.code)]
    details = [item for item in details if item]
    return f"{label}({' · '.join(details)})" if details else label


def _write_text(saved_at: int | None, problem: SourceProblem | None) -> str:
    if problem is not None:
        verdict = "결과 모름" if problem.unconfirmed else "실패"
        return f"쓰기 {verdict} · {access_problem_text(problem)}"
    if saved_at is not None:
        return f"쓰기 정상 · {_clock_text(saved_at)}"
    return "쓰기 저장할 때 알게 됨"


def access_s3_line(cfg: SsoConfig) -> str:
    """S3 명단 한 줄 — 꺼짐 · 정상 · 실패와 그 까닭. 키 · 서명 · 주소 · 명단 값을 싣지 않는다."""
    if not cfg.access_s3_requested:
        return "**S3 명단** · 꺼짐"
    if cfg.mode is not SsoMode.ON:
        return "**S3 명단** · 통합인증이 켜지면 적용"
    source = runtime.access_source()
    if source is None:
        return "**S3 명단** · 실패 · 아직 읽지 않음 · 개발자만 들어옴"
    parts = ["**S3 명단** · 정상" if source.problem is None else "**S3 명단** · 실패"]
    if source.problem is not None:
        parts.append(access_problem_text(source.problem))
        if source.attempted_at is not None:
            parts.append(f"시도 {_clock_text(source.attempted_at)}")
        retries = runtime.access_retry_failures()
        if retries:
            parts.append(f"자가 회복 실패 {retries}")
    document = source.document
    if document is None or source.read_at is None:
        parts.append("마지막 읽기 없음 · 개발자만 들어옴")
    else:
        parts += [
            f"마지막 읽기 {_clock_text(source.read_at)}",
            f"명단 {len(document.entries)}",
            f"버전 {document.revision}",
        ]
        if source.seeded:
            parts.append("환경변수 첫 버전 · 파일 없음")
        if document.demoted:
            parts.append(f"모르는 등급 값 {document.demoted}")
    parts.append(_write_text(source.saved_at, source.save_problem))
    registrations = runtime.self_register_failures()
    if registrations:
        parts.append(f"스스로 등록 실패 {registrations}")
    return " · ".join(parts)


def fact_lines(
    cfg: SsoConfig, *, now: datetime | None = None, shareable: bool = False
) -> list[str]:
    """표 아래 한 줄씩 — redirect_uri · issuer · 인증서 · 유지 시간 · 쿠키 이름 · 문지기 · 명단.

    첫 줄은 redirect_uri 다 — 화면이 그 풍선을 그 줄에 단다(`render_sso_status`).

    `shareable` 이면 포털 등록값 셋(redirect_uri · issuer · 인증서 지문)을 글자 그대로 싣지 않는다 —
    화면에서는 포털과 한 글자씩 대 보지만 리뷰에는 옮기지 않는 값이고(Guide), 복사 글은 리뷰로
    나간다(`status_text`).
    """
    moment = now or datetime.now(timezone.utc)
    redirect = literal_markdown(cfg.redirect_uri) if cfg.redirect_uri else "계산하지 못함"
    issuer = literal_markdown(cfg.issuer) if cfg.issuer else "없음"
    if shareable:
        redirect = "있음" if cfg.redirect_uri else redirect
        issuer = "있음" if cfg.issuer else issuer
    lines = [
        f"**redirect\\_uri** · {redirect}",
        f"`{names.ENV_ISSUER}` · {issuer}",
        f"`{names.ENV_CLIENT_ID}` · {'있음' if cfg.client_id else '없음'}",
    ]
    for cert in cfg.signing_certs:
        days = _days_left(moment, cert.not_after)
        thumbprint = (
            ""
            if shareable
            else f"x5t {literal_markdown(cert.x5t)} · SHA-256 {cert.sha256[:16]}… · "
        )
        lines.append(
            f"**서명 인증서** · {thumbprint}만료 {cert.not_after.strftime('%Y-%m-%d')}"
            f"(남은 날 {days}) · RSA {cert.key_bits}비트"
        )
    lines += [
        f"**로그인 유지** · 마지막 사용 뒤 {cfg.session_hours}시간 · "
        f"최대 {cfg.session_max_hours}시간 · 세션 쿠키 이름 {literal_markdown(cfg.session_cookie)}",
        f"**문지기** · {'있음' if runtime.gate_installed() else '없음(app.py 로 뜸)'} · "
        f"잠금(`{names.ENV_SSO}=required`) {'예' if cfg.locked else '아니오'}",
        access_line(cfg),
        access_s3_line(cfg),
    ]
    return lines


def last_claims_line() -> str:
    """마지막 로그인의 클레임 이름 한 줄 — 값은 없다. 그룹 클레임이 있는지 여기서 본다."""
    claim_names = runtime.last_login_claims()
    listed = " · ".join(literal_markdown(name) for name in claim_names) or "아직 없음"
    return f"**마지막 로그인의 클레임 이름** · {listed}"


def refresh_count_line() -> str:
    """로그인 갱신 결과 누계 한 줄(기동 뒤 — 재시작하면 0).

    「출처·머리 거절」 이 있는데 「다시 발급」 이 0 이면 앞단이 갱신 머리 · `Origin` 을 버리거나
    접속 주소가 `CAPA_PUBLIC_URL` 과 다른 것이다 — 읽는 법은 풍선(`REFRESH_HELP`)과 Guide 가 말한다.
    """
    counts = runtime.refresh_counts()
    items = " · ".join(
        f"{REFRESH_OUTCOME_LABELS[outcome]} {counts[outcome]}"
        for outcome in runtime.REFRESH_OUTCOMES
    )
    return f"**로그인 갱신(기동 뒤 누계)** · {items}"


def login_flow_line() -> str:
    """로그인 시작 · 돌아옴 누계 한 줄(기동 뒤 — 재시작하면 0). 돌아옴은 실패 · 거절도 센다."""
    starts, returns = runtime.login_flow_counts()
    return f"**로그인 시작 · 돌아옴(기동 뒤 누계)** · 시작 {starts} · 돌아옴 {returns}"


def readiness_line(cfg: SsoConfig) -> str:
    """꺼짐 때 「켜면 막힐 문제」 한 줄 — client id 를 넣기 전에 나머지 값을 미리 본다."""
    if not cfg.readiness:
        return "**켜면 막힐 문제** · 없음"
    items = " · ".join(f"`{problem.env}` — {problem.reason}" for problem in cfg.readiness)
    return f"**켜면 막힐 문제** · {items}"


def _event_code(fields: dict[str, str]) -> str:
    """사건 표의 「사유 코드」 칸 — 실패 사유 · IdP 오류 · 설정 문제 이름 · 빠진 명단 항목 수 ·
    인증서 남은 날 차례.

    만료로 닫힌 열린 탭(`session_closed`)은 끝난 까닭 `end`(idle · max)를 붙인다 — C-DEP 에는 서버
    로그 창구가 없어 「쓰는 중인데 끊겼다」 문의를 하루 상한인지 유휴인지 이 칸으로 가른다. 로그인
    실패(`login_fail`)는 진단 번호의 앞 글자 `diag` 를 「진단 …」 으로 붙인다 — 실패 화면 바닥 참고
    줄의 「진단 <번호>」 를 받은 개발자가 이 칸과 맞춘다(로그인 전 실패 표는 펼침에 늘 있고, 서명이
    맞은 뒤의 실패는 감사 기록이 켜진 서버면 「복사」 글 `status_text` 의 최근 사건 표에서).
    명단을 다시 쓰며 못 읽는 항목을 빠뜨린 저장(`access_saved` · `access_self_registered` 의
    `dropped` 가 0 보다 큼)은 파일의 고친 기록과 같은 이름 `drop_unreadable n` 이다 — 감사 기록기가
    꺼진 서버에서는 이 표가 그 수를 보는 화면 창구다.
    """
    for key in ("reason", "error", "problems", "mode"):
        value = fields.get(key, "")
        if value and value != "-":
            end = fields.get("end", "")
            # 앱 시작 실패(`boot_fail`)는 오류 종류 이름 — 판의 참고 줄 끝과 같은 값이다.
            kind = fields.get("kind", "")
            diag = fields.get("diag", "")
            parts = (end, kind, f"진단 {diag}" if diag else "")
            tail = [part for part in parts if part and part != "-"]
            return " · ".join((value, *tail))
    dropped = fields.get("dropped", "")
    if dropped.isdigit() and int(dropped) > 0:
        return f"{access_store.CHANGE_DROP} {int(dropped)}"
    days = fields.get("days", "")
    return f"남은 날 {days}" if days else "-"


def _clock_text(at: int) -> str:
    return kst_clock(at, CLOCK_FORMAT)


def recent_event_table(limit: int = RECENT_EVENT_LIMIT, *, anonymous: bool = False) -> pd.DataFrame:
    """최근 사건(새것 먼저) — 시각 | 사건 | 사유 코드 | 계정(앞 두 글자).

    기본은 무인증 실패를 뺀 고리(설정 · 로그인 · 로그아웃 · 연결 닫음 · 서명이 통과한 뒤의 실패)다 —
    로그인하지 않은 누구나 남길 수 있는 실패가 이 표를 밀어내지 못한다. `anonymous=True` 면 그
    실패만 따로 본다. IdP 의 오류 설명(`error_description`)은 싣지 않는다.
    """
    rows = []
    for event in runtime.recent_events(limit, anonymous=anonymous):
        fields = dict(event.fields)
        loginid = fields.get("loginid", "-")
        rows.append(
            (
                _clock_text(event.at),
                event.event,
                _event_code(fields),
                mask_account(loginid) if loginid and loginid != "-" else "-",
            )
        )
    return pd.DataFrame(rows, columns=["시각", "사건", "사유 코드", "계정"])


def _utc_minute(at: int) -> str:
    """앱 시작 실패 판의 참고 줄과 같은 시각 꼴 — `YYYY-MM-DD HH:MM UTC`
    (`stop_panel.reference_line`)."""
    return datetime.fromtimestamp(at, tz=timezone.utc).strftime("%Y-%m-%d %H:%M") + " UTC"


def boot_failure_line() -> str | None:
    """앱 시작 실패 줄(새것 먼저, 고리의 `boot_fail` 마다 한 줄) — 「앱 시작 실패 · <갈래> · <오류
    종류> · <처음 시각>」. 시각은 판의 참고 줄과 같은 UTC 분이다 — 같은 갈래가 이어지면 처음 한
    번만 남는다(`runtime.note_boot_failure`). 고리 전체(50줄)에서 고르므로 최근 사건 표의 상한에
    밀리지 않는다. 없으면 `None`."""
    lines = [
        " · ".join(
            (
                BOOT_FAILURE_LABEL,
                literal_markdown(event.value("reason")),
                literal_markdown(event.value("kind")),
                _utc_minute(event.at),
            )
        )
        for event in runtime.recent_events(runtime.MAX_EVENTS, anonymous=False)
        if event.event == runtime.BOOT_FAIL_EVENT
    ]
    return "  \n".join(lines) if lines else None


def denied_account_line() -> str | None:
    """명단 밖 로그인 누계 한 줄(기동 뒤 — 재시작하면 0). 아무도 막히지 않았으면 `None`."""
    total = runtime.denied_total()
    if not total:
        return None
    return f"명단 밖 로그인(기동 뒤 누계 {total} · 계정 {len(runtime.denied_accounts())})"


def denied_account_table(limit: int = DENIED_ACCOUNT_LIMIT) -> pd.DataFrame:
    """명단 밖 로그인(최근에 막힌 사람 먼저) — 마지막 시각 | 계정(앞 두 글자) | 횟수."""
    rows = [
        (_clock_text(item.last_at), mask_account(item.loginid), item.count)
        for item in runtime.denied_accounts(limit)
    ]
    return pd.DataFrame(rows, columns=["마지막 시각", "계정", "횟수"])


def anonymous_failure_line(limit: int = ANONYMOUS_COUNT_LIMIT) -> str | None:
    """무인증 실패 누계 한 줄(기동 뒤 · 사유별 · 많은 것 먼저). 없으면 `None`."""
    counts = runtime.anonymous_failure_counts()
    if not counts:
        return None
    total = sum(counts.values())
    items = list(counts.items())
    shown = " · ".join(f"{literal_markdown(key)} {count}" for key, count in items[:limit])
    rest = f" · 그 밖 {len(items) - limit}가지" if len(items) > limit else ""
    return f"**로그인 전 실패** · 누계 {total} · {shown}{rest}"


def _cert_warning() -> str:
    return (
        f"서명 인증서 만료가 {CERT_WARNING_DAYS}일 안입니다 — 새 인증서를 "
        f"`{names.ENV_SIGNING_CERT}` 에 쉼표로 더해 두세요(`{names.SETUP_DOC}`)."
    )


def _expiring_certs(cfg: SsoConfig, now: datetime) -> list[str]:
    return [
        cert.x5t
        for cert in cfg.signing_certs
        if _days_left(now, cert.not_after) <= CERT_WARNING_DAYS
    ]


def _viewer_is_developer() -> bool:
    """개발자 상태 알림 한 판정(`admin_view.developer_alerts_visible` — 「이 등급으로 보기」 를
    따르지 않는다). S3 명단 서버는 통합인증이 켜져 있어
    (`access_store.is_on`) 개발자 판정(`sso_identity.viewer_is_developer`)과 같다."""
    return admin_view.developer_alerts_visible()


def _admin_area_goto() -> tuple[str, str]:
    """개발자 알림의 고칠 화면 — 어느 화면에서 떠도 「그 화면으로」 는 Admin Area 다(그 안 펼침까지
    여는 줄은 대상을 함께 싣는다)."""
    return tab_label(ADMIN_AREA), ADMIN_AREA.href


def sso_status_target() -> alerts.GotoTarget:
    """이 펼침을 가리키는 알림(로그인 갱신 거절 `AD-21`)이 들고 가는 대상 — 받는 쪽이 「통합인증
    점검」 펼침을 연다(나머지 칸은 쓰지 않는다)."""
    return alerts.GotoTarget(kind=SSO_STATUS_TARGET_KIND, scenario="-", revision="-")


def open_sso_status(_scenario: str, _revision: str) -> None:
    """알림 칸의 「그 화면으로」 콜백이 Admin Area 에 닿은 회차 맨 앞에서 부른다 — 「통합인증
    점검」 펼침을 연다(설계 규칙 UI-NAV-01 — 데려가면 그 자리까지 연다)."""
    open_remembered_box(EXPANDER_KEY)


def _access_list_goto_target() -> alerts.GotoTarget:
    """접속 명단 알림 셋이 들고 가는 대상 — 받는 쪽이 「접속 명단」 펼침을 연다(설계 규칙
    UI-NAV-01). 그 펼침 모듈이 이 모듈을 불러 쓰므로 부를 때 가져온다."""
    from capa_simulation.components.access_list_admin import access_list_target

    return access_list_target()


def _access_read_alert(cfg: SsoConfig, *, admin: bool) -> None:
    """상태 알림 `AD-08` — 못 읽은 동안은 개발자만 들어오고, 읽어 둔 뒤의 실패는 지난 명단이다.

    조치 알림이고 그 자리(「다시 읽기」)가 개발자에게만 있어 개발자 회차(`admin`)에만 세운다. 다른
    사람의 회차는 해소로 부른다 — 사실은 「통합인증 점검」 의 「S3 명단」 줄이 그대로 말한다. 해소
    표지에는 짧은 글 · 전문을 싣지 않는다(개발자 아닌 · 익명 회차의 숨은 표지에 개발자 글이 실리지
    않게 — `sso_refresh_alert` 와 같은 꼴, 아래 둘 · 감사 알림도 같다).
    할 일은 거절 화면 「점검 중」 과 같은 두 갈래다(`access_store.needs_admin_fix` — 보드
    p0-unread): 잠시 뒤 풀리는 까닭이면 「다시 읽기」, 다시 해도 같은 까닭이면 설정 · 권한 ·
    파일을 먼저 고친다.
    """
    source = runtime.access_source()
    problem = None if source is None else source.problem
    unread = access_store.is_unread(cfg)
    active = (problem is not None or unread) and admin
    effect = "개발자만 들어옵니다" if unread else "지난 명단으로 판정합니다"
    todo = (
        ACCESS_READ_FIX_STEP
        if problem is not None and access_store.needs_admin_fix(problem)
        else ACCESS_READ_RETRY_STEP
    )
    alerts.state(
        "AD-08",
        scope=None,
        content=(problem, unread) if active else None,
        active=active,
        text=f"접속 명단을 S3 에서 읽지 못했습니다 — {effect}" if active else None,
        full=(
            f"접속 명단을 S3 에서 읽지 못했습니다"
            f"{f'({access_problem_text(problem)})' if problem is not None else ''} — {effect}. "
            f"{todo}"
            if active
            else None
        ),
        goto=_admin_area_goto(),
        target=_access_list_goto_target(),
    )


def _access_seed_alert(*, admin: bool) -> None:
    """상태 알림 `AD-09` — 파일이 없어 환경변수 목록으로 판정하는 동안. 첫 저장이 쓰면 풀린다.

    `AD-08` 과 같이 그 자리(「접속 명단」)가 있는 개발자 회차(`admin`)에만 세운다.
    """
    source = runtime.access_source()
    seeded = source is not None and source.seeded and admin
    alerts.state(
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
        goto=_admin_area_goto(),
        target=_access_list_goto_target(),
    )


def _new_registration_alert(*, admin: bool, now: int) -> None:
    """상태 알림 `AD-19` 「새 등록 n명」 — 최근 30일 스스로 등록해 지금도 명단에 있는 사람 수.

    개발자 회차에만 세우고 개수만 싣는다. 지문은 고친 기록의 가장 새 스스로 등록 시각이라 새 등록이
    있을 때만 알림창이 뜬다(사람을 빼도 뜨지 않는다 — UI-NTF-07). 「그 화면으로」 가 Admin Area 의
    「접속 명단」 펼침을 연다(`access_list_admin.open_access_list` — UI-NAV-01).
    """
    source = runtime.access_source()
    document = None if source is None else source.document
    count, latest = (
        access_store.recent_self_registrations(document, now=now, days=NEW_REGISTRATION_DAYS)
        if admin and document is not None
        else (0, "")
    )
    active = admin and count > 0
    alerts.state(
        "AD-19",
        scope=None,
        content=latest if active else None,
        active=active,
        text=f"새 등록 {count}명 — 최근 {NEW_REGISTRATION_DAYS}일 스스로 등록" if active else None,
        full=(
            f"최근 {NEW_REGISTRATION_DAYS}일 동안 거절 화면의 「접속 권한 신청」 으로 "
            f"스스로 등록한 사람이 {count}명 명단에 있습니다. Admin 「접속 명단」 에서 "
            "등록 길 「스스로 등록」 줄을 보고 모르는 사람이면 지웁니다."
            if active
            else None
        ),
        goto=_admin_area_goto(),
        target=_access_list_goto_target(),
    )


GRADE_READ_TEXT = "등급 파일을 읽지 못했습니다 — {effect}"
GRADE_READ_UNREAD_EFFECT = "개발자 말고 모두 열람으로 읽습니다"
GRADE_READ_HELD_EFFECT = "기억해 둔 등급으로 판정합니다"
GRADE_READ_STEP = "Admin 「접속 명단」 의 「다시 읽기」 로 다시 읽습니다."


def _grade_read_alert(cfg: SsoConfig, *, admin: bool) -> None:
    """상태 알림 `AD-25` — 등급 파일을 읽지 못함(`grade_store.read_problem`).

    못 읽은 동안은 개발자 말고 모두 열람이고(못 읽었다고 넓어지지 않는다), 한 번 읽은 뒤의 실패는
    기억해 둔 등급으로 잇는다. 그 자리(「다시 읽기」)가 개발자에게만 있어 개발자 회차(`admin`)에만
    세우고 다른 회차는 해소로 부른다(해소 표지에는 글을 싣지 않는다 — `AD-08` 과 같은 꼴).
    """
    problem = grade_store.read_problem(cfg)
    active = problem is not None and admin
    effect = GRADE_READ_UNREAD_EFFECT if grade_store.is_unread(cfg) else GRADE_READ_HELD_EFFECT
    alerts.state(
        "AD-25",
        scope=None,
        content=problem if active else None,
        active=active,
        text=GRADE_READ_TEXT.format(effect=effect) if active else None,
        full=(
            f"{GRADE_READ_TEXT.format(effect=effect)}"
            f"({access_problem_text(problem)}). {GRADE_READ_STEP}"
            if active and problem is not None
            else None
        ),
        goto=_admin_area_goto(),
        target=_access_list_goto_target(),
    )


def render_access_alerts() -> None:
    """접속 명단 상태 알림 넷(`AD-08` · `AD-09` · `AD-19` · 등급 파일 `AD-25`) — 개발자의 어느
    화면에서나 뜨게 매 회차 부른다.

    S3 명단을 쓰는 서버에서만 부른다 — 설정은 재시작 전에 바뀌지 않으니 해소할 것이 없고, 꺼진
    서버(개발 PC · 사내 WebIDE · 시험)는 Streamlit 호출이 하나도 없어 요소 순번이 그대로다. 켜진
    서버에서는 부를 때마다 이벤트 칸에 늘 네 자리를 쓴다(갈래와 상관없이 — `alerts.state`). 신원은
    이 회차 쿠키에서 한 번만 다시 검증해 넷에 쓴다.
    """
    cfg = runtime.config()
    if not access_store.is_on(cfg):
        return
    admin = _viewer_is_developer()
    _access_read_alert(cfg, admin=admin)
    _access_seed_alert(admin=admin)
    _new_registration_alert(admin=admin, now=int(time.time()))
    _grade_read_alert(cfg, admin=admin)


def _audit_goto() -> tuple[str, str]:
    """감사 알림의 기록 탭 자리 — 어느 화면에서 떠도 Admin Area 「접속 · 작업 기록」 탭이다(`AD-13`
    과 「DB 동기화」 펼침이 없는 서버의 `AD-12`)."""
    return tab_label(ADMIN_AREA), ADMIN_AREA.href


def render_audit_alerts() -> None:
    """감사 기록 상태 알림 둘(`AD-12` 보관 안 됨 · `AD-13` 사슬 이상) — 매 회차 갈래 없이 부른다.

    감사 기록기가 켜진 서버(통합인증 켜짐 기동 — 프로세스 동안 바뀌지 않는다)에서만 부르고, 꺼진
    서버(개발 PC · 사내 WebIDE · 시험)는 Streamlit 호출이 하나도 없어 요소 순번이 그대로다. 켜진
    서버에서는 부를 때마다 이벤트 칸에 늘 두 자리를 쓴다. 판정 재료는 메모리 표지뿐이다(파일 IO
    없음). 개발자 회차에만 세우고 다른 회차는 해소로 부른다(해소 표지에는 글을 싣지 않는다).
    `AD-12` 의 「그 화면으로」 는 전문이 가리키는 「DB 동기화」 펼침까지다 — 그 펼침이 서는 서버
    (`managed`)에서만이고, 펼침이 없는 서버(「동기화 아님」)는 기록 탭이다(설계 규칙 UI-NAV-01).
    """
    if not audit_recorder.enabled():
        return
    # 실제 개발자 — 「이 등급으로 보기」 를 따르지 않는다(기록 탭 열람 판정 `viewer_can_audit` 은
    # 미리 보기 동안 거짓이라 그대로 쓰면 켜고 끄는 사이 두 알림이 해소 · 다시 뜸으로 흔들린다).
    viewer = sso_identity.viewer_is_developer()
    managed = sync_boot.is_managed()
    keeping = audit_shipper.keeping_problems(managed=managed) if viewer else ()
    alerts.state(
        "AD-12",
        scope=None,
        content=keeping or None,
        active=bool(keeping),
        text=(
            "접속 · 작업 기록이 버킷에 보관되지 않습니다 — " + " · ".join(keeping)
            if keeping
            else None
        ),
        full=(
            "접속 · 작업 기록이 버킷에 보관되지 않습니다(" + " · ".join(keeping) + "). DB 동기화 "
            "칸을 보고 「지금 올리기」 를 누릅니다. 계속되면 정본 개발 에이전트에 리뷰로 알립니다."
            if keeping
            else None
        ),
        # 탭과 대상을 함께 실으면 알림 칸이 탭 길의 마지막 칸을 누르지 않고 대상만 보낸다.
        tab="" if managed else AUDIT_TAB_NAME,
        goto=_admin_area_goto() if managed else _audit_goto(),
        target=sync_panel_target() if managed else None,
    )
    late = audit_shipper.chain_problems() if viewer else ()
    alerts.state(
        "AD-13",
        scope=None,
        content=late or None,
        active=bool(late),
        text=(
            f"접속 · 작업 기록 조각 {len(late)}개가 너무 늦게 왔습니다 — 일별 묶음 밖"
            if late
            else None
        ),
        full=(
            f"14일보다 늦게 온 기록 조각이 {len(late)}개 있습니다. 고치려 하지 않고 날짜를 월 점검 "
            "기록(앱 밖)에 적은 뒤 저장소 관리자 · 보안 담당에 알립니다."
            if late
            else None
        ),
        tab=AUDIT_TAB_NAME,
        goto=_audit_goto(),
    )


def _conclusion(cfg: SsoConfig) -> str:
    if cfg.mode is SsoMode.ON:
        return ON_CAPTION_LISTED if cfg.access.enforced else ON_CAPTION_UNLISTED
    return OFF_IN_PRODUCTION_CONCLUSION if cfg.mode is SsoMode.OFF else BROKEN_CONCLUSION


def status_text(title: str, cfg: SsoConfig, *, now: datetime) -> str:
    """「복사」 글 — 펼침과 같은 차례의 결론 · 표 · 사실 · 사건. 복사 글은 리뷰로 나가므로 포털
    등록값 셋은 있음 · 없음으로만 싣는다(`fact_lines` 의 `shareable`). 그 밖의 줄에는 원래 비밀값 ·
    주소 · 명단 값이 없고 계정은 앞 두 글자뿐이다(모듈 설명)."""
    head = [_conclusion(cfg)]
    if cfg.mode is SsoMode.OFF:
        head.append(readiness_line(cfg))
    facts = fact_lines(cfg, now=now, shareable=True)
    if cfg.mode is SsoMode.ON:
        facts += [login_flow_line(), refresh_count_line(), last_claims_line()]
    events = recent_event_table()
    denied = denied_account_line()
    anonymous = anonymous_failure_line()
    return diagnostic_text(
        title,
        plain_lines(head),
        table_lines(environment_table(cfg)),
        plain_lines(facts),
        ["최근 사건 없음"] if events.empty else ["최근 사건(새것 먼저)", *table_lines(events)],
        [] if denied is None else [denied, *table_lines(denied_account_table())],
        (
            []
            if anonymous is None
            else [
                *plain_lines([anonymous]),
                *table_lines(recent_event_table(ANONYMOUS_EVENT_LIMIT, anonymous=True)),
            ]
        ),
    )


def render_off_in_production_alert() -> None:
    """상태 알림 `AD-02` 「운영인데 통합인증이 꺼짐」 — Admin Area 가 잠금 판정 **앞**에서 부른다.

    통합인증이 꺼진 운영 서버에는 개발자 신원이 없어 Admin Area 가 모두에게 잠기고(`sso_identity.
    admin_area_locked`) 펼침 본문에 닿지 않는다 — 잠긴 회차에도 Alarm 으로 닿게 펼침 밖에 둔다. 그
    서버는 누구나 들어오는 상태라 알림이 보이는 사람을 가리지 않는다. 켜진 서버 · 개발에서는 해소로
    부르고, 해소 표지에는 짧은 글 · 전문을 싣지 않는다 — 켜진 서버에서 주소로 Admin Area 를 연
    개발자 아닌 회차의 숨은 표지에 운영 낱말이 실리지 않게(개발자 몫 알림과 같은 꼴).
    """
    cfg = runtime.config()
    off_in_production = cfg.mode is SsoMode.OFF and cfg.prod
    step, help_text = _off_steps(cfg)
    alerts.state(
        "AD-02",
        scope=None,
        content=off_in_production or None,
        active=off_in_production,
        text=f"운영 서버인데 통합인증이 꺼져 있습니다 — {step}" if off_in_production else None,
        full=(
            alerts.plain_text(f"{OFF_IN_PRODUCTION_CONCLUSION} {help_text}")
            if off_in_production
            else None
        ),
    )


def render_sso_status() -> None:
    """Admin Area 「통합인증 점검」 펼침. 꺼짐이고 운영이 아니면 그리지 않는다.

    서명 인증서 만료 임박(`AD-03`)은 상태 알림이다(알림창 · Alarm — 그리지 않는 회차에도 부른다,
    해소). 운영인데 꺼짐(`AD-02`)은 Admin Area 가 잠금 앞에서 부른다
    (`render_off_in_production_alert`). 접속 명단 알림(`AD-08` · `AD-09` · `AD-19`)은 여기서
    부르지 않는다 — 앱 정보 카드가 모든 화면에서 부른다(`render_access_alerts`). 펼침 안의 결론은
    값 한 줄이고 하는 법 · 보관 범위는 풍선 · Guide 가 말한다 — 인증서 만료 임박은 `AD-03` 과 표
    까닭 칸이 말하므로 줄을 따로 세우지 않는다(설계 규칙 UI-TXT-01 · 04 · UI-NTF-02)."""
    cfg = runtime.config()
    now = datetime.now(timezone.utc)
    expiring = _expiring_certs(cfg, now)
    alerts.state(
        "AD-03",
        scope=None,
        content=sorted(expiring) or None,
        active=bool(expiring),
        text=f"통합인증 서명 인증서 만료가 {CERT_WARNING_DAYS}일 안입니다 — 새 인증서를 더하세요",
        full=alerts.plain_text(_cert_warning()),
    )
    if cfg.mode is SsoMode.OFF and not cfg.prod:
        return
    title = f"통합인증 점검 · {sso_verdict(cfg)}"
    with remembered_expander(title, icon=":material/verified_user:", key=EXPANDER_KEY):
        render_diagnostic_copy(status_text(title, cfg, now=now), key=COPY_KEY)
        if cfg.mode is SsoMode.ON:
            st.caption(ON_CAPTION_LISTED if cfg.access.enforced else ON_CAPTION_UNLISTED)
        elif cfg.mode is SsoMode.OFF:
            st.caption(
                f":material/lock_open: {OFF_IN_PRODUCTION_CONCLUSION}",
                help=off_in_production_help(cfg),
            )
            st.caption(readiness_line(cfg))
        else:
            st.error(BROKEN_CONCLUSION, icon=":material/gpp_bad:")
        st.dataframe(
            environment_table(cfg),
            column_config=environment_column_config(),
            hide_index=True,
            width="stretch",
        )
        redirect, *facts = fact_lines(cfg, now=now)
        st.caption(redirect, help=REDIRECT_HELP)
        st.caption("  \n".join(facts))
        if cfg.mode is SsoMode.ON:
            # 꺼짐(운영)은 갱신 경로가 404 라 누계가 늘 0 이고 로그인도 없다 — 켜짐에서만 싣는다.
            st.caption(login_flow_line(), help=LOGIN_FLOW_HELP)
            st.caption(refresh_count_line(), help=REFRESH_HELP)
            st.caption(last_claims_line())
        # 감사 기록이 켜진 서버는 사람 단위 사건을 「접속 · 작업 기록」 탭(개발자)이
        # 보인다 — 여기에는 누계 줄만 남기고 표는 그리지 않는다(같은 정보를 두 자리에 두지
        # 않는다, UI-TXT-07). 리뷰용 「복사」 글(`status_text`)은 그대로 표까지 싣는다. 로그인 전
        # 실패 표는 늘 그린다 — 감사 줄에는 그 실패가 한 시간 건수뿐이라 겹치지 않고, 실패
        # 화면 참고 줄의 진단 번호를 맞추는 자리다(보드 decided-login 5).
        tables = not audit_recorder.enabled()
        if tables:
            events = recent_event_table()
            if events.empty:
                st.caption("최근 사건 없음")
            else:
                st.caption("최근 사건(새것 먼저)")
                st.dataframe(events, hide_index=True, width="stretch")
        else:
            # 앱 시작 실패 줄은 감사 기록이 켜져도 늘 싣는다 — 감사 대응표 밖이라 「접속 · 작업
            # 기록」 탭에 없고, 판의 참고 줄과 짝을 맞추는 자리다(보드 boot-record). 감사가 꺼진
            # 서버는 위 최근 사건 표가 같은 줄을 싣는다.
            boot = boot_failure_line()
            if boot is not None:
                st.caption(boot)
        denied = denied_account_line()
        if denied is not None:
            st.caption(denied)
            if tables:
                st.dataframe(denied_account_table(), hide_index=True, width="stretch")
        anonymous = anonymous_failure_line()
        if anonymous is not None:
            st.caption(anonymous, help=ANONYMOUS_HELP)
            st.dataframe(
                recent_event_table(ANONYMOUS_EVENT_LIMIT, anonymous=True),
                hide_index=True,
                width="stretch",
            )
