# Purpose: Admin 「전달 묶음」 — 업데이트 때 사내 에이전트에게 한 번에 건넬 칸 열둘을 허용 꼴의 낱말
# · 수 · 시각만으로 지어 제목 붙은 한 덩이 글로 내고(`POST /admin/handoff`), 걸러 낸 값은 「가림」
# 으로 센다.

"""Admin 「전달 묶음」(보드 답 D4-C — 줄 1 늘 전부 · 줄 2 한 덩이 꼴 · 줄 3 거름 · 줄 4 칸 복사
그대로).

업데이트 때 운영 서버 화면 여러 곳(서버 시작 점검 · 배포 확인 · DB 동기화 · 자동 로그인 · 통합인증 ·
접속 명단 · 모듈 상태 · 공용 설정 · 작업 기록 · 공지 · 알림)을 오가며 「복사」 · 옮겨 적던 것을 한
번에 건넨다. 붙여넣는 상대는 사내 에이전트 대화이고, 정본 개발 에이전트에게는 지금처럼 사람이 손으로
옮긴 압축본만 간다.

- **꼴**: 머리 줄 → `[칸 이름]` 마다 `키 값; 키 값` 줄 → 끝 줄 `끝 전달묶음; 칸 n/N; 줄 n; 글자 n`.
  끝 줄의 줄 · 글자는 끝 줄 **위** 글(줄을 `\\n` 으로 이은 것)의 줄 수 · 글자 수다 — 받는 쪽이
  붙여넣은 글과 견주어 잘렸는지 가른다. 칸은 늘 열둘이고 이 서버에 없는 칸은 `없음` 한 줄이다(줄 1).
- **상한**: 끝 줄까지 `LINE_LIMIT` 줄 · `CHAR_LIMIT` 자. 넘으면 머리 · 압축 줄 밖에서 가장 긴 칸부터
  끝 줄을 덜고 그 칸 끝에 `남김 n줄`(압축본과 같은 낱말)을 단다.
- **거름**(줄 3 — 보안 몫): 화면 글 · 지금 「복사」 글을 잇지 않는다 — 그 글은 리뷰 전문 몫이라 가린
  계정 · pod · 사건 표 줄 · 변경 메모를 싣는다. 칸마다 같은 원천(결과 파일 · 설정 · 일꾼 · 기록기 ·
  판 · 화면이 보낸 알림 줄)을 새로 읽어 **허용 꼴**의 값만 싣는다 — 정한 낱말 · 수 · 초 · 시각 · 판
  번호 · 크기 · 앱이 아는 환경변수 이름 · 앱이 정한 코드 목록(동기화 실패 갈래 · 멈춘 까닭 ·
  로그인 전 실패 사유 · 아는 클레임 이름). 꼴만 보는 길(빈칸 없는 영문 낱말이면 지남)은 두지
  않는다 — 호스트 이름 · 계정 · 표 이름 · 버킷 이름 꼴 낱말이 그대로 지나기 때문이다. 어긋난 값은
  `가림` 으로 바꾸고 머리 줄 `가림 n` 에 센다.
  모듈 이름은 `m<차례>` 꼴이다. 마지막 그물(`_net`)이 홈 폴더 경로 · 주소 · 메일 · IP · 키보드 밖
  글자가 든 줄을 한 번 더 `가림` 으로 바꾼다. 압축 줄은 「배포 확인」 의 「한 줄 복사」 와 글자까지
  같은 줄이다(`start_check_view.deploy_check_now`).
- **벽**: 칸마다 그 펼침의 보임 판정(`admin_diag.bdq_section` · `audit_visible` · 접속 명단 ·
  통합인증 · 서버 시작 점검)을 따른다 — 그 사람이 볼 수 없는 칸은 `없음`. 창구는 Admin
  잠금(`read_gate`)을 지난다.
- **읽기만**: 이 프로세스의 기억 · 작은 파일과 공용 설정 판 읽기뿐이다. 칸 하나가 넘어져도 묶음은
  선다 (`<칸> 모름`).
- **알림 칸**: 새 화면의 Alarm 은 브라우저(탭)에 있다 — 화면이 열린 상태 알림 줄(코드 · 단계 · 처음
  · 마지막 · 횟수 · 화면 이름)을 요청 본문으로 보내고, 이 모듈이 같은 거름으로 싣는다(짧은 글 ·
  전문은 받지 않는다).
- **탐침 한 줄**: 「운영 탐침」 재기 결과도 브라우저(탭)에 있다 — 화면이 낱말 넷(끊김 · 머리 · 유예
  · 겹침)을 요청 본문으로 보내고, 정한 꼴만 받아(`ops_probe_view.probe_tokens`) 압축 줄 칸에
  「한 줄 복사」 와 같은 꼴로 다시 짓는다.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Final

from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

VIEW: Final = "admin_area"
BLOCK: Final = f"{VIEW}/handoff"
HEAD_KEY: Final = "전달묶음"
BUNDLE_VERSION: Final = 1
END_KEY: Final = "끝 전달묶음"
LINE_LIMIT: Final = 150
CHAR_LIMIT: Final = 12_000
HIDDEN: Final = "가림"
ABSENT: Final = "없음"
UNKNOWN: Final = "모름"
CELL: Final = "; "
VALUE: Final = ", "
LEFT_WORD: Final = "남김"

COMPACT: Final = "압축 줄"
START: Final = "서버 시작 점검"
SYNC: Final = "DB 동기화"
LOGIN: Final = "BDQ 자동 로그인"
SSO: Final = "통합인증"
ACCESS: Final = "접속 명단"
PROBE: Final = "운영 탐침"
MODULES: Final = "모듈"
SETTINGS: Final = "공용 설정"
AUDIT: Final = "작업 기록"
NOTICE: Final = "공지"
ALARMS: Final = "알림"
SECTIONS: Final = (
    COMPACT,
    START,
    SYNC,
    LOGIN,
    SSO,
    ACCESS,
    PROBE,
    MODULES,
    SETTINGS,
    AUDIT,
    NOTICE,
    ALARMS,
)
# 줄이 넘칠 때 덜지 않는 칸.
_KEPT: Final = frozenset({COMPACT})
# 없음 칸의 까닭 — 정한 낱말만.
NOT_HERE: Final = "이 서버에 없음"

# 값 꼴 — 판 번호(세 마디까지 — 네 마디는 IP 꼴) · 크기 · 수(좁은 꼴만 — 열거가 있는 값은 목록으로
# 받는다) · 환경변수 이름 · 한글 짧은 까닭 · 화면 이름.
_VERSION: Final = re.compile(r"\d{1,4}(?:\.\d{1,4}){0,2}(?:(?:a|b|rc|\.post|\.dev)\d{1,4})?")
_SIZE: Final = re.compile(r"\d{1,6}(?:\.\d{1,3})? ?[KMGTP]i?B")
_DIGITS: Final = re.compile(r"\d{1,4}")
# cgroup memory.events 칸 이름(앱이 정한 목록 — `memory_probe.EVENT_FIELDS`)의 꼴.
_FIELD: Final = re.compile(r"[a-z_]{1,20}")
_ENV: Final = re.compile(r"[A-Z][A-Z0-9_]{1,63}")
_WORD: Final = re.compile(r"[가-힣]{1,12}( [가-힣]{1,12}){0,2}")
# 정상이 아닌 단계의 까닭 — 글자 모둠(한글 · 수 · 영문 · 몇 기호, 80자 안)을 지나고, 낱말마다 한글 ·
# 수이거나 앱이 아는 환경변수 이름(`known_env_names` — 꼴이 아니라 이름 목록)이거나 정한 영문
# 낱말이어야 한다. 경로(/) · 계정(*, @) · 주소(:) · pod 이름 · 영문 원문 · 모르는 대문자 낱말(토큰
# 값 꼴)은 가림.
_REASON: Final = re.compile(r"[가-힣0-9A-Za-z_ .,()·%—\-]{1,80}")
_REASON_SPLIT: Final = re.compile(r"[\s.,()·%—\-]+")
_REASON_TOKEN: Final = re.compile(r"[가-힣0-9]+")
REASON_WORDS: Final = frozenset(
    {
        "DuckDB",
        "bigdataquery",
        "pip",
        "aws",
        "CLI",
        "S3",
        "UTC",
        "KST",
        "CUSTOM",
        "DB",
        "BDQ",
        "AWS",
        "ECS",
        "SSO",
        "CD",
        "CI",
        "API",
    }
)
_ALARM_CODE: Final = re.compile(r"[A-Z]{2,3}-\d{2}")
# 아는 클레임 이름 — OpenID Connect · JWT 등록 이름과 ADFS 짧은 이름(그룹 클레임을 주는지 보는 칸).
# 설정한 loginid · 이름 · 부서 클레임 이름(`SsoConfig.claim_*`)도 받는다. 목록 밖 이름은 가림.
KNOWN_CLAIMS: Final = frozenset(
    {
        "iss",
        "sub",
        "aud",
        "exp",
        "nbf",
        "iat",
        "jti",
        "nonce",
        "auth_time",
        "acr",
        "amr",
        "azp",
        "at_hash",
        "c_hash",
        "sid",
        "ver",
        "appid",
        "apptype",
        "authmethod",
        "scp",
        "upn",
        "unique_name",
        "name",
        "given_name",
        "family_name",
        "email",
        "group",
        "groups",
        "role",
        "roles",
    }
)
# 마지막 그물 — 키보드 글자(묶음이 쓰는 기호 포함) 밖이거나 경로 · 주소 · 메일 · IP 꼴이 든 줄은
# 가린다.
_KEYBOARD: Final = re.compile(r"[0-9A-Za-z가-힣 .,;:()/?_\-=+%·→—\[\]~]+")
_UNSAFE: Final = re.compile(
    r"://|@|\\|(?:^|[^0-9A-Za-z])(?:home|Users|root|tmp|project|mnt|var|etc|opt)/"
    r"|\b\d{1,3}(?:\.\d{1,3}){3}\b"
)
_MIB: Final = 1024**2

# 정한 낱말(값 꼴 `word` 가 받는 것) — 칸마다.
START_VERDICTS: Final = frozenset({"모두 정상", "건너뜀 있음", "실패 있음"})
# 공용 설정 출처 — 앱이 적는 낱말만(표시순서 웹 편집은 「웹 직접 편집 · <화면>/<탭>」). 사람이 적은
# 변경 메모는 가림이다.
SOURCE_WORDS: Final[Mapping[str, str]] = {
    "웹 직접 편집": "웹직접편집",
    "Excel 붙여넣기": "붙여넣기",
    "초기 표시순서 시드": "초기시드",
}
_WEB_EDIT_PREFIX: Final = "웹 직접 편집 · "
LEVEL_WORDS: Final[Mapping[str, str]] = {"check": "확인", "action": "조치", "error": "오류"}
LIFE_WORDS: Final[Mapping[str, str]] = {
    "clean": "정상끝",
    "sudden": "갑자기끝",
    "none": "앞표지없음",
    "unread": "못읽음",
}


# --------------------------------------------------------------------------- 값 거름
def known_env_names() -> frozenset[str]:
    """앱이 아는 환경변수 이름 — 시작 점검 · 통합인증 · 자동 로그인 · DuckDB 한도 칸이 읽는 이름
    목록과 그 모듈의 `*_ENV` · `ENV_*` 상수. 묶음은 이 목록에 든 이름만 싣는다(대문자 꼴만으로는
    토큰 값과 가르지 못함)."""
    from capa_simulation.auth import names
    from capa_simulation.components import container_start_check as start
    from capa_simulation.io import bdq_token
    from capa_simulation.io import container_start_report as report
    from capa_simulation.persistence import duckdb_memory

    found = {
        *report.CD_ENVIRONMENT,
        *report.CD_ONLY_ENVIRONMENT,
        *names.SSO_ENVIRONMENT,
        duckdb_memory.MEMORY_LIMIT_ENV,
        "CAPA_FRONTEND",
    }
    for module in (report, start, names, bdq_token):
        for key, value in vars(module).items():
            named = key.endswith("_ENV") or key.startswith("ENV_")
            if named and isinstance(value, str) and _ENV.fullmatch(value):
                found.add(value)
    return frozenset(found)


@dataclass
class Scrub:
    """값 하나씩 꼴을 보고 어긋나면 `가림` 으로 바꿔 센다."""

    hidden: int = 0
    env_names: frozenset[str] = field(default_factory=known_env_names)

    def hide(self) -> str:
        self.hidden += 1
        return HIDDEN

    def word(self, value: object, allowed: Iterable[str]) -> str:
        """정한 낱말 가운데 하나 — 빈칸은 걷어 싣는다(`모두 정상` → `모두정상`)."""
        text = "" if value is None else str(value).strip()
        return text.replace(" ", "") if text in set(allowed) else self.hide()

    def mapped(self, value: object, words: Mapping[str, str]) -> str:
        text = "" if value is None else str(value).strip()
        return words[text] if text in words else self.hide()

    def listed(self, value: object, allowed: Iterable[str]) -> str:
        """앱이 정한 코드 목록 가운데 하나 그대로(실패 갈래 · 사유 코드 · 클레임 이름) — 목록 밖은
        꼴이 맞아도 가림."""
        text = "" if value is None else str(value).strip()
        return text if text in frozenset(allowed) else self.hide()

    def form(self, value: object, pattern: re.Pattern[str]) -> str:
        """좁은 꼴(판 번호 · 크기 · 수)만 — 낱말이 든 값은 가림."""
        text = "" if value is None else str(value).strip()
        return text if pattern.fullmatch(text) else self.hide()

    def env(self, value: object) -> str:
        """앱이 아는 환경변수 이름만 — 목록 밖 이름(꼴이 맞아도)은 가림."""
        text = "" if value is None else str(value).strip()
        return text if text in self.env_names else self.hide()

    def short(self, value: object) -> str:
        """짧은 한글 낱말(상태 칸 — 코드가 정한 글) — 빈칸은 걷는다."""
        text = "" if value is None else str(value).strip()
        return text.replace(" ", "") if _WORD.fullmatch(text) else self.hide()

    def reason(self, value: object) -> str:
        """정상이 아닌 단계의 까닭 — 한글 · 수 · 아는 환경변수 이름 · 정한 영문 낱말만(경로 · 계정 ·
        영문 원문 · 모르는 대문자 낱말이 들면 가림)."""
        text = "" if value is None else " ".join(str(value).split())
        words = [word for word in _REASON_SPLIT.split(text) if word]
        safe = all(
            _REASON_TOKEN.fullmatch(word) or word in REASON_WORDS or word in self.env_names
            for word in words
        )
        return text if _REASON.fullmatch(text) and safe else self.hide()

    def count(self, value: object) -> str:
        if isinstance(value, bool) or not isinstance(value, int):
            return self.hide() if value is not None else UNKNOWN
        return f"{value:,}"

    def mib(self, value: object) -> str:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return UNKNOWN
        return f"{value / _MIB:,.0f}MiB"

    def seconds(self, value: object, digits: int = 1) -> str:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return UNKNOWN
        return f"{value:.{digits}f}초"

    def clock(self, value: object) -> str:
        """시각 → KST `MM-DD HH:MM`. 시각 꼴이 아니면 가림."""
        moment = _moment(value)
        if moment is None:
            return UNKNOWN if value in (None, "") else self.hide()
        return _kst(moment).strftime("%m-%d %H:%M")


def _moment(value: object) -> dt.datetime | None:
    if isinstance(value, dt.datetime):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        seconds = value / 1000 if value > 1e11 else value
        try:
            return dt.datetime.fromtimestamp(seconds, dt.timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str) and value.strip():
        try:
            return dt.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


def _kst(moment: dt.datetime) -> dt.datetime:
    from capa_simulation.korea_time import KST

    if moment.tzinfo is None:
        # 저장소 시각은 시각대 없이 KST 로 적힌다(판 이력 · 프로필 머리).
        return moment.replace(tzinfo=KST)
    return moment.astimezone(KST)


def cells(*parts: str) -> str:
    return CELL.join(part for part in parts if part)


# --------------------------------------------------------------------------- 칸
@dataclass(frozen=True)
class Part:
    """칸 하나 — `lines` 가 None 이면 이 서버에 없는 칸(`why` 는 정한 까닭 낱말)."""

    name: str
    lines: tuple[str, ...] | None
    why: str = NOT_HERE


@dataclass
class Facts:
    """칸을 짓는 재료 모음 — 시험이 칸마다 합성 재료를 끼운다. 기본값은 지금 프로세스에서 모은다.
    `probe` 는 화면이 보낸 탐침 낱말 넷(끊김 · 머리 · 유예 · 겹침 — 거르기 전 그대로)."""

    alarms: Sequence[Mapping[str, Any]] = ()
    probe: object = None
    now: dt.datetime | None = None
    builders: dict[str, Callable[[Scrub], Part]] = field(default_factory=dict)


def compact_part(scrub: Scrub, probe: object = None) -> Part:
    """압축 줄 — 「배포 확인」 의 한 줄 그대로(`deploy_check_now` — 「한 줄 복사」 와 같은 함수)와,
    「운영 탐침」 면이 서는 사람이면 그 면 「한 줄 복사」 와 같은 꼴의 탐침 한 줄(`ops_probe_view.
    probe_line` — 화면이 보낸 낱말 넷은 허용 꼴만, 검사 · 이미지는 서버의 지금 값)."""
    from capa_simulation.api import ops_probe_view
    from capa_simulation.api.start_check_view import deploy_check_now

    lines = [deploy_check_now()]
    if ops_probe_view.visible():
        lines.append(ops_probe_view.probe_line(ops_probe_view.probe_tokens(probe, scrub.hide)))
    return Part(COMPACT, tuple(lines))


def _start_steps(report: Any) -> list[tuple[str, str, str]]:
    from capa_simulation.components import container_start_check as screen
    from capa_simulation.components.sso_status import sso_start_step

    rows = screen.build_step_table(
        report,
        (
            sso_start_step(),
            *screen.login_rows(report),
            *screen.sync_rows(report),
            *screen.key_expiry_rows(report),
            *screen.live_steps(),
        ),
    )
    return [(str(a), str(b), str(c)) for a, b, c in rows.itertuples(index=False, name=None)]


def start_part(scrub: Scrub) -> Part:
    """서버 시작 점검 — 판정 · 단계(정상이 아닌 단계는 허용 꼴의 까닭) · 판 · 토큰 파일 · 요청자
    계정 있음/없음 · 받기 · 한도 · 입구 · 메모리 · cgroup · 무거운 계산 문 · 부하 · 시작 때 통합인증
    환경변수 이름 · 비었던 CD 환경변수 이름 · pip 줄 수 · 앞 서버 끝. 가린 계정 · pod · 토큰 자리 ·
    HOME · pip 출력은 싣지 않는다."""
    from capa_simulation import deploy_check
    from capa_simulation.components import container_start_check as screen
    from capa_simulation.io.container_start_report import (
        read_app_ready,
        read_container_start_report,
        report_file_exists,
        seconds_between,
    )

    if not screen.start_check_alert_possible():
        return Part(START, None)
    report = read_container_start_report()
    if report is None:
        word = (
            deploy_check.REPORT_UNREADABLE if report_file_exists() else deploy_check.REPORT_MISSING
        )
        return Part(START, (f"판정 {word}",))
    lines = [f"판정 {scrub.word(screen.start_verdict(report), START_VERDICTS)}"]
    steps = []
    for name, status, reason in _start_steps(report):
        label = deploy_check.STEP_WORDS.get(name) or scrub.short(name)
        state = scrub.short(status)
        if status != deploy_check.OK_STATUS and reason.strip():
            state = f"{state}(까닭 {scrub.reason(reason)})"
        steps.append(f"{label} {state}")
    lines.append("단계 " + CELL.join(steps))
    version = report.bigdataquery_version
    token = {True: "있음", False: "없음", None: UNKNOWN}[report.token_file_exists]
    lines.append(
        cells(
            f"판 bigdataquery {scrub.form(version, _VERSION) if version else ABSENT}",
            f"토큰파일 {token}",
            f"요청자계정 {'있음' if report.user_name_masked else '없음'}",
        )
    )
    sync = report.sync
    defaults = (
        ""
        if sync is None or not (sync.duckdb_memory_limit or sync.duckdb_threads)
        else f"DuckDB기본값 memory_limit {_or_unknown(scrub, sync.duckdb_memory_limit, _SIZE)}"
        f"{VALUE}threads {_or_unknown(scrub, sync.duckdb_threads, _DIGITS)}"
    )
    lines.append(cells(f"시작 {scrub.clock(report.written_at)}", _uptime_cell(), defaults))
    pull = None if sync is None else sync.pull_seconds
    response = None if sync is None else seconds_between(sync.started_at_utc, read_app_ready())
    lines.append(
        cells(
            deploy_check.downtime_cell(pull, response),
            deploy_check.collect_limit(),
            deploy_check.collect_entry("react"),
        )
    )
    lines += _memory_lines(scrub)
    lines += _gate_lines(scrub)
    lines += _load_lines(scrub)
    environment = dict(report.sso_environment or {})
    if environment:
        lines.append(
            "통합인증환경변수 "
            + VALUE.join(
                f"{scrub.env(name)} {'있음' if present else '없음'}"
                for name, present in environment.items()
            )
        )
    missing = [scrub.env(name) for name in report.missing_environment]
    lines.append(
        cells(
            f"비었던CD환경변수 {VALUE.join(missing) if missing else ABSENT}",
            f"pip줄 {len(report.pip_tail)}",
            _life_cell(scrub),
        )
    )
    return Part(START, tuple(lines))


def _or_unknown(scrub: Scrub, value: object, pattern: re.Pattern[str]) -> str:
    """비었으면 `?`(지금 화면 「DuckDB 기본값」 줄과 같은 낱말), 있으면 좁은 꼴만."""
    return "?" if value in (None, "") else scrub.form(value, pattern)


def _uptime_cell() -> str:
    """`뜬지 n분` — 이 프로세스가 기동 때 적은 시작 시각(`server_life`)부터. 모르면 빈 글."""
    from capa_simulation import server_life

    state = server_life.current()
    moment = None if state is None else _moment(state.started_at_utc)
    if moment is None:
        return ""
    minutes = (dt.datetime.now(dt.timezone.utc) - moment).total_seconds() / 60
    return f"뜬지 {max(int(minutes), 0):,}분"


def _life_cell(scrub: Scrub) -> str:
    from capa_simulation import server_life

    state = server_life.current()
    if state is None:
        return ""
    return f"앞서버끝 {scrub.mapped(state.previous.kind, LIFE_WORDS)}"


def _memory_lines(scrub: Scrub) -> list[str]:
    from capa_simulation.api.start_check_view import draft_tabs, recent_tabs
    from capa_simulation.components import memory_diagnostic as memory
    from capa_simulation.io.memory_probe import EVENT_FIELDS, cgroup_memory

    process = memory.process_memory()
    drafts = draft_tabs()
    cgroup = cgroup_memory()
    events = dict(cgroup.events)
    limit = ABSENT if cgroup.unlimited else scrub.mib(cgroup.limit_bytes)
    reads = memory.snapshot_reads()
    return [
        cells(
            f"메모리 RSS {scrub.mib(process.rss_bytes)}",
            f"최고 {scrub.mib(process.peak_bytes)}",
            f"탭 {recent_tabs()}",
            f"편집본쥔탭 {UNKNOWN if drafts is None else drafts}",
            f"cache_data {scrub.mib(memory.cache_data_bytes())}",
        ),
        cells(
            f"cgroup 사용 {scrub.mib(cgroup.usage_bytes)}",
            f"한도 {limit}",
            *(
                f"{name} {scrub.count(events.get(name))}"
                for name in EVENT_FIELDS
                if _FIELD.fullmatch(name)
            ),
        ),
        # 공용 칸 — 「서버 시작 점검」 의 「공용 칸」 줄(`memory_diagnostic.shared_line`)과 같은 셋.
        cells(
            f"공용칸 스냅샷리비전읽음 {UNKNOWN if reads is None else scrub.count(reads[0])}",
            f"같은리비전다시읽음 {UNKNOWN if reads is None else scrub.count(reads[1])}",
            f"HOME그림 {scrub.mib(memory.figure_bytes())}",
        ),
    ]


def _gate_lines(scrub: Scrub) -> list[str]:
    from capa_simulation.api import heavy_gate
    from capa_simulation.api.home_view import MEMORY

    shot = heavy_gate.snapshot()
    if shot is None or shot["limit"] <= 0:
        gate = "무거운계산문 열림"
    else:
        gate = cells(
            f"무거운계산문 동시 {scrub.count(shot['active'])}/{scrub.count(shot['limit'])}",
            f"줄 {scrub.count(shot['queued'])}(최고 {scrub.count(shot['queued_peak'])})",
            f"합류 {scrub.count(shot['joined'])}",
            f"끊겨뺌 {scrub.count(shot['dropped'])}",
            f"바쁨 {scrub.count(shot['busy'])}",
            f"가장긴기다림 {scrub.seconds(shot['wait_max_seconds'])}",
        )
    held = MEMORY.snapshot()
    memory = cells(
        f"HOME응답기억 {scrub.count(held['entries'])}개",
        f"{scrub.mib(held['bytes'])}/{scrub.mib(held['max_bytes'])}",
        f"적중 {scrub.count(held['hits'])}",
        f"지음 {scrub.count(held['misses'])}",
        f"합류 {scrub.count(held['joined'])}",
    )
    return [memory, gate]


def _load_lines(scrub: Scrub) -> list[str]:
    from capa_simulation import load_metrics
    from capa_simulation.api.start_check_view import recent_tabs
    from capa_simulation.components.load_diagnostic import cores_text

    response = load_metrics.response_view()
    cpu = load_metrics.cpu_view()
    session = load_metrics.session_view(recent_tabs())
    return [
        cells(
            f"화면응답 최근 {scrub.count(response.runs)}회",
            f"느린쪽 {scrub.seconds(response.slow_seconds)}",
            f"최고 {scrub.seconds(response.max_seconds)}",
        ),
        # CPU — 「서버 시작 점검」 의 CPU 줄(`load_diagnostic.cpu_line`)과 같은 값 · 단위(코어, 소수
        # 둘째 자리): 5분 평균 · 기동 뒤 최고. 못 잰 값은 「모름」.
        cells(
            f"CPU 5분평균 {cores_text(cpu.cores)}",
            f"기동뒤최고 {cores_text(cpu.peak_cores)}",
            f"동시탭 지금 {scrub.count(session.now)}",
            f"최고 {scrub.count(session.peak)}",
        ),
    ]


def sync_part(scrub: Scrub) -> Part:
    """DB 동기화 — 판정 · CI/CD 판정 · 세대(시작 펜스) · 마지막 올림 · 올릴 것 · 실패 · 멈춘 까닭
    코드 · 감사 미전송. 버킷 · 키 · 주소는 싣지 않는다."""
    import time

    from capa_simulation import object_sync_worker as worker
    from capa_simulation.api import admin_diag
    from capa_simulation.api.data_place import sync_panel_applies
    from capa_simulation.audit import recorder as audit_recorder
    from capa_simulation.audit import spool as audit_spool
    from capa_simulation.components import object_sync_status as screen
    from capa_simulation.services.object_storage_manifest import FAILURE_LABELS

    if not sync_panel_applies():
        return Part(SYNC, None)
    status, health = screen.current_health()
    titles = (
        worker.TITLE_CLEAN,
        worker.TITLE_DIRTY,
        worker.TITLE_UPLOADING,
        worker.TITLE_FAILED,
        worker.TITLE_BLOCKED,
    )
    # CI/CD 판정은 새 화면 「DB 동기화」 와 같은 셈(감사 올리기 실패 · 밀림 포함 — `admin_diag`).
    cicd = scrub.word(admin_diag.cicd_verdict(health, time.monotonic())[1], admin_diag.cicd_words())
    head = f"판정 {scrub.word(health.title, titles)} · {cicd}"
    if status is None:
        return Part(SYNC, (head, f"까닭 {scrub.listed(health.overdue, FAILURE_LABELS)}"))
    dirty = [name for name, value in status.dirty.items() if value]
    generation = (
        UNKNOWN
        if status.seq is None
        else f"{status.seq}{'(시작 펜스)' if status.origin == 'boot' else ''}"
    )
    wait = (
        ""
        if status.next_try_at is None
        else f"다음시도 {max(status.next_try_at - time.monotonic(), 0):.0f}초뒤"
    )
    kind = scrub.listed(status.failure_kind, FAILURE_LABELS) if status.failure_kind else ABSENT
    blocked = scrub.listed(health.blocked, screen.BLOCKED_LABELS) if health.blocked else ABSENT
    lines = [
        head,
        cells(
            f"세대 {generation}",
            f"마지막올림 {scrub.clock(status.last_success_utc)}",
            f"올릴것 {len(dirty)}",
            f"감사미전송 {audit_spool.unsent_count() if audit_recorder.enabled() else '꺼짐'}",
        ),
        cells(
            f"연속실패 {status.failures}",
            f"실패갈래 {kind}",
            f"멈춘까닭 {blocked}",
            wait,
        ),
    ]
    return Part(SYNC, tuple(lines))


def login_part(scrub: Scrub) -> Part:
    """BDQ 자동 로그인 — 「BigDataQuery 자동 로그인」 펼침이 서는 사람만(`admin_diag.bdq_section`).
    값은 배포 확인 칸 짓개(`deploy_check.collect_login` — 상태 · 까닭 코드 · 다시 시도 · 진단 요지).
    """
    from capa_simulation import deploy_check
    from capa_simulation.api.admin_diag import bdq_section

    del scrub
    if not bdq_section().get("visible"):
        return Part(LOGIN, None)
    return Part(LOGIN, (deploy_check.collect_login(),))


def sso_part(scrub: Scrub) -> Part:
    """통합인증 — 결론 낱말 · 환경변수 이름과 상태 · 누계(로그인 시작 · 돌아옴 · 갱신 결과 · 로그인
    전 실패 사유 코드별 · 명단 밖) · 클레임 이름. 포털 등록값 · 계정 · 이름 · 부서 · 사건 표 줄은
    싣지 않는다. 사유 코드는 이 서버가 내는 목록(`anonymous_keys`), 클레임 이름은 아는 이름
    (`KNOWN_CLAIMS` · 설정한 클레임 이름)만 — 밖은 가림."""
    from capa_simulation.auth import runtime
    from capa_simulation.auth.config import SsoMode
    from capa_simulation.components import sso_status as screen

    cfg = runtime.config()
    if cfg.mode is SsoMode.OFF and not cfg.prod:
        return Part(SSO, None)
    verdicts = (
        screen.VERDICT_ON,
        screen.VERDICT_OFF,
        screen.VERDICT_OFF_PROD,
        screen.VERDICT_BROKEN,
    )
    lines = [
        cells(
            f"결론 {scrub.word(screen.sso_verdict(cfg), verdicts)}",
            readiness_cell(cfg),
            cert_cell(cfg),
        )
    ]
    table = screen.environment_table(cfg)
    lines.append(
        "환경변수 "
        + VALUE.join(
            f"{scrub.env(row[0])} {scrub.short(row[1])}"
            for row in table.itertuples(index=False, name=None)
        )
    )
    if cfg.mode is SsoMode.ON:
        starts, returns = runtime.login_flow_counts()
        refresh = runtime.refresh_counts()
        outcomes = {
            key: label.replace(" ", "") for key, label in screen.REFRESH_OUTCOME_LABELS.items()
        }
        lines.append(
            cells(
                f"로그인 시작 {scrub.count(starts)}",
                f"돌아옴 {scrub.count(returns)}",
                "갱신 "
                + VALUE.join(
                    f"{scrub.mapped(key, outcomes)} {scrub.count(value)}"
                    for key, value in refresh.items()
                ),
            )
        )
        known = KNOWN_CLAIMS | {
            str(getattr(cfg, name, "") or "")
            for name in ("claim_loginid", "claim_username", "claim_deptname")
        }
        claims = [scrub.listed(name, known - {""}) for name in runtime.last_login_claims()]
        lines.append(f"클레임이름 {VALUE.join(claims) if claims else ABSENT}")
    anonymous = runtime.anonymous_failure_counts()
    lines.append(
        "로그인전실패 "
        + (
            VALUE.join(
                f"{scrub.listed(key, anonymous_keys(cfg))} {scrub.count(value)}"
                for key, value in anonymous.items()
            )
            if anonymous
            else "0"
        )
    )
    lines.append(
        cells(
            f"명단밖로그인 누계 {scrub.count(runtime.denied_total())}",
            f"계정 {len(runtime.denied_accounts())}",
        )
    )
    return Part(SSO, tuple(lines))


def readiness_cell(cfg: Any) -> str:
    """`준비 됨` · `준비 안됨(문제 n)` — 켜짐 · 막힘은 설정 문제(`problems`), 꺼짐은 「켜면 막힐
    문제」(`readiness` — 「통합인증 점검」 의 「켜면 막힐 문제」 줄)가 없는가. 까닭 글은 싣지 않고
    수만."""
    from capa_simulation.auth.config import SsoMode

    found = cfg.readiness if cfg.mode is SsoMode.OFF else cfg.problems
    return "준비 됨" if not found else f"준비 안됨(문제 {len(found):,})"


def cert_cell(cfg: Any, now: dt.datetime | None = None) -> str:
    """`서명인증서 남은날 n[(만료 30일 안)]` — 인증서마다(「통합인증 점검」 사실 줄의 「남은 날」).
    만료 임박 낱말은 그 펼침의 알림(`AD-03` — `CERT_WARNING_DAYS` 일 안)과 같은 문턱이다. 지문 ·
    만료 날짜는 싣지 않는다."""
    from capa_simulation.components.sso_status import CERT_WARNING_DAYS

    moment = now or dt.datetime.now(dt.timezone.utc)
    days = [int((cert.not_after - moment).days) for cert in cfg.signing_certs]
    if not days:
        return f"서명인증서 {ABSENT}"
    near = f"(만료 {CERT_WARNING_DAYS}일 안)"
    return "서명인증서 남은날 " + VALUE.join(
        f"{left:,}{near if left <= CERT_WARNING_DAYS else ''}" for left in days
    )


def anonymous_keys(cfg: Any) -> frozenset[str]:
    """로그인 전 실패 누계의 키(`runtime._anonymous_key` — `사건:사유`) 가운데 이 서버가 낼 수 있는
    것. 사건은 `runtime.ANONYMOUS_EVENTS`, 사유는 오류 화면이 받는 사유 코드
    (`web.allowed_reason_codes`) · IdP 오류 코드(`web.IDP_ERROR_CODES` · 그 밖 · 꼴이 어긋난
    `unknown`) · 넘친 칸 `other` · 비었을 때 `-`. IdP 가 보낸 꼴만 맞는 오류 낱말은 사건 기록 몫이라
    여기서는 가림."""
    from capa_simulation.auth import runtime, web

    try:
        reasons = set(web.allowed_reason_codes(cfg))
    except AttributeError:  # 설정 꼴이 덜 찬 서버(클레임 이름 없음)도 목록 밖은 가림
        reasons = set(web.REASON_TEXT)
    reasons |= set(web.IDP_ERROR_CODES) | {web.IDP_ERROR_OTHER, "unknown", "other", "-"}
    return frozenset(
        f"{event}:{reason}" for event in runtime.ANONYMOUS_EVENTS for reason in reasons
    )


def access_part(scrub: Scrub) -> Part:
    """접속 명단 — 그 펼침이 서는 사람만. 등급별 수 · 명단 수 · 등급 읽기 문제 있음/없음(명단 줄은
    싣지 않음)."""
    from collections import Counter

    from capa_simulation.api import admin_access
    from capa_simulation.auth import access_store, grade_store, grades, runtime

    cfg = runtime.config()
    if not access_store.is_on(cfg) or admin_access._developer(cfg) is None:
        return Part(ACCESS, None)
    source = runtime.access_source()
    document = None if source is None else source.document
    if document is None:
        return Part(ACCESS, ("명단 읽지못함",))
    listed, _added = admin_access._listed(cfg, document)
    counted = Counter(grades.label_of(grade) for grade in listed.values())
    order = [
        grades.GRADE_LABELS[name]
        for name in (grades.DEVELOPER, grades.MANAGER, grades.EDITOR, grades.VIEWER)
    ]
    del scrub
    return Part(
        ACCESS,
        (
            cells(
                f"명단 {len(listed)}",
                "등급 " + VALUE.join(f"{label} {counted.get(label, 0)}" for label in order),
                f"등급읽기 {'문제있음' if grade_store.read_problem(cfg) is not None else '정상'}",
            ),
        ),
    )


def probe_part(scrub: Scrub) -> Part:
    """운영 탐침 — 「운영 탐침」 면이 서는 사람만(`ops_probe_view.visible` — 탐침을 붙인 C-DEP 새
    입구의 실제 개발자). 관측 · 이미지 · (경로, UA 꼴) 묶음 · 서버가 본 기다림(`bundle_lines` — 보낸
    곳 · UA 원문 · 머리 값은 싣지 않음). 브라우저가 잰 한 줄은 압축 줄 칸 몫이다."""
    from capa_simulation.api import ops_probe_view

    if not ops_probe_view.visible():
        return Part(PROBE, None)
    return Part(PROBE, ops_probe_view.bundle_lines(scrub.hide, scrub.clock, cells))


def modules_part(scrub: Scrub) -> Part:
    """모듈 — 모듈 상태 팝오버(`module_status`)의 셈(`모듈상태 N = 켜짐 + 꺼짐 + 실패`) · 꺼짐 ·
    실패 모듈은 `m<차례>`(`check_module` 과 같은 `scan.records` 차례). 런북 4-5 「전송용 요약」 의
    `모듈` 칸(점검 결과 — 통과 · 꺼짐 · 실패 · api 판)과 다른 셈이라 첫 낱말을 `모듈상태` 로
    가른다 — 압축본 `모듈` 칸은 그 블록에서 옮긴다. 모듈 폴더 이름 · 담당 · 오류 원문은 싣지
    않는다."""
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    if not scan.records and not scan.root_error:
        return Part(MODULES, None)
    del scrub
    states = [str(record.state) for record in scan.records]
    on, off, failed = (states.count(name) for name in ("on", "off", "failed"))
    lines = [f"모듈상태 {len(states)} = 켜짐 {on} + 꺼짐 {off} + 실패 {failed}"]
    marks = {
        name: [f"m{index}" for index, state in enumerate(states, start=1) if state == name]
        for name in ("off", "failed")
    }
    lines.append(
        cells(
            f"꺼짐 {VALUE.join(marks['off']) if marks['off'] else ABSENT}",
            f"실패 {VALUE.join(marks['failed']) if marks['failed'] else ABSENT}",
            f"뿌리 {'못읽음' if scan.root_error else '정상'}",
        )
    )
    return Part(MODULES, tuple(lines))


def _source_word(scrub: Scrub, source: object) -> str:
    text = "" if source is None else str(source).strip()
    if text.startswith(_WEB_EDIT_PREFIX):
        text = text.split(" · ", 1)[0]
    return scrub.mapped(text, SOURCE_WORDS)


def _profile_cell(scrub: Scrub, label: str, profile: Any) -> str:
    if int(profile.version) <= 0:
        return f"{label} 판 없음"
    return (
        f"{label} 판 {int(profile.version)}{VALUE}{scrub.clock(profile.updated_at)}"
        f"{VALUE}{_source_word(scrub, profile.source)}"
    )


def settings_part(scrub: Scrub) -> Part:
    """공용 설정 — 설정마다 판 번호 · 저장 시각 · 출처 낱말(사람이 적은 변경 메모는 가림) · 부하
    예외 선언 수 · 부대공정 칸(배포 확인 칸 짓개). 공정명 · 표시명 · 규칙 내용은 싣지 않는다."""
    from capa_simulation import deploy_check
    from capa_simulation.api.app import database
    from capa_simulation.persistence.cache import (
        load_global_display_order,
        load_global_process_group,
        load_global_process_rename,
        load_global_route_load_exceptions,
    )

    db = database()
    exceptions = load_global_route_load_exceptions(db)
    route = (
        "부하예외 판 없음"
        if exceptions.seq <= 0
        else f"부하예외 판 {int(exceptions.seq)}{VALUE}{scrub.clock(exceptions.created_at)}"
        f"{VALUE}선언 {len(exceptions.entries)}"
    )
    lines = (
        cells(
            _profile_cell(scrub, "표시명", load_global_process_rename(db)),
            _profile_cell(scrub, "표시순서", load_global_display_order(db)),
        ),
        cells(
            _profile_cell(scrub, "라인그룹", load_global_process_group(db)),
            route,
            deploy_check.collect_extra_process(db),
        ),
    )
    return Part(SETTINGS, lines)


def audit_part(scrub: Scrub) -> Part:
    """작업 기록 — 「접속 · 작업 기록」 이 서는 사람만(`admin_diag.audit_visible`). 오늘(KST) 수 ·
    미전송. 사람 · 대상 · 상세 · 세션은 싣지 않는다."""
    from capa_simulation.api.admin_diag import audit_visible
    from capa_simulation.audit import read, spool
    from capa_simulation.components import audit_log_view as screen

    if not audit_visible():
        return Part(AUDIT, None)
    today = read.kst_today()
    found = screen.daily_counts(read.load_lines(spool.root(), today, today), today, today).get(
        today
    )
    head = "기록기 켜짐"
    if found is None:
        return Part(AUDIT, (cells(head, "오늘 기록 없음", f"미전송 {spool.unsent_count()}"),))
    return Part(
        AUDIT,
        (
            cells(
                head,
                f"오늘 접속자 {len(found.people)}{VALUE}로그인 {scrub.count(found.logins)}"
                f"{VALUE}실패 {scrub.count(found.fails)}{VALUE}명단밖 {scrub.count(found.denied)}"
                f"{VALUE}작업 {scrub.count(found.work)}",
                f"미전송 {spool.unsent_count()}",
            ),
        ),
    )


def notice_part(scrub: Scrub) -> Part:
    """공지 — 지금 있음/없음 · 끝 시각(본문은 싣지 않는다)."""
    from capa_simulation import notice_board

    standing = notice_board.current(notice_board.now_kst())
    if standing is None:
        return Part(NOTICE, ("지금 없음",))
    return Part(NOTICE, (cells("지금 있음", f"끝 {scrub.clock(standing.until)}"),))


def alarms_part(scrub: Scrub, alarms: Sequence[Mapping[str, Any]]) -> Part:
    """알림 — 화면이 보낸 Alarm 줄 가운데 열린 상태 알림(확인 · 조치 · 오류). 코드 · 단계 · 처음 ·
    마지막 · 횟수 · 화면 이름(코어 화면 이름만 — 모듈 화면은 가림). 짧은 글 · 전문 · 원본 오류는
    받지도 싣지도 않는다."""
    from capa_simulation.navigation import core_page_titles

    titles = set(core_page_titles())
    rows = [
        row
        for row in alarms
        if isinstance(row, Mapping)
        and row.get("kind") == "state"
        and not row.get("resolved")
        and row.get("level") in LEVEL_WORDS
    ]
    counts = {word: 0 for word in LEVEL_WORDS.values()}
    lines: list[str] = []
    for row in rows:
        level = LEVEL_WORDS[str(row["level"])]
        counts[level] += 1
        code = str(row.get("code") or "")
        page = str(row.get("page") or "").strip()
        times = row.get("n")
        lines.append(
            cells(
                f"{code if _ALARM_CODE.fullmatch(code) else scrub.hide()} {level}",
                f"처음 {scrub.clock(row.get('first'))}",
                f"마지막 {scrub.clock(row.get('last'))}",
                f"횟수 {scrub.count(times if isinstance(times, int) else None)}",
                f"화면 {page if page in titles else (ABSENT if not page else scrub.hide())}",
            )
        )
    head = f"열린 {len(rows)} = " + " + ".join(f"{word} {count}" for word, count in counts.items())
    return Part(ALARMS, (head, *lines))


BUILDERS: Final[Mapping[str, Callable[[Scrub], Part]]] = {
    COMPACT: compact_part,
    START: start_part,
    SYNC: sync_part,
    LOGIN: login_part,
    SSO: sso_part,
    ACCESS: access_part,
    PROBE: probe_part,
    MODULES: modules_part,
    SETTINGS: settings_part,
    AUDIT: audit_part,
    NOTICE: notice_part,
}


# --------------------------------------------------------------------------- 묶음
@dataclass(frozen=True)
class Bundle:
    """지은 묶음. `lines` · `chars` 는 끝 줄과 같은 정의 — 끝 줄 **위** 글의 줄 수 · 글자 수(면
    제목 줄도 이 수를 써서 한 화면의 두 셈이 같다)."""

    text: str
    parts: tuple[Part, ...]
    left: Mapping[str, int]
    hidden: int
    lines: int
    chars: int


def _guarded(name: str, build: Callable[[], Part]) -> Part:
    """칸 하나 — 짓다 무엇이 나면 `<칸> 모름` 한 줄(칸 하나가 묶음을 막지 않는다)."""
    try:
        return build()
    except Exception:  # noqa: BLE001 — 진단 묶음
        return Part(name, (f"{name.replace(' ', '')} {UNKNOWN}",))


def _net(line: str, scrub: Scrub) -> str:
    """마지막 그물 — 키보드 밖 글자 · 경로 · 주소 · 메일 · IP 꼴이 든 줄은 첫 낱말만 두고 가린다."""
    if line and _KEYBOARD.fullmatch(line) and not _UNSAFE.search(line):
        return line
    head = line.split(" ", 1)[0] if line else ""
    if not (_KEYBOARD.fullmatch(head or "-") and not _UNSAFE.search(head)):
        head = ""
    return f"{head} {scrub.hide()}".strip()


def _head(scrub: Scrub, parts: Sequence[Part], now: dt.datetime) -> str:
    from capa_simulation import deploy_check
    from capa_simulation.auth import runtime

    try:
        place = "운영" if runtime.config().prod else "개발"
    except Exception:  # noqa: BLE001
        place = UNKNOWN
    stamp = deploy_check.collect_stamp().removeprefix("판 ")
    try:
        from capa_simulation.api.data_place import sync_panel_applies
        from capa_simulation.components import object_sync_status as screen

        status = screen.current_health()[0] if sync_panel_applies() else None
        generation = ABSENT if status is None or status.seq is None else str(status.seq)
    except Exception:  # noqa: BLE001
        generation = UNKNOWN
    present = [part for part in parts if part.lines is not None]
    absent = [part.name.replace(" ", "") for part in parts if part.lines is None]
    tail = f"(없음 {VALUE.join(absent)})" if absent else ""
    return cells(
        f"{HEAD_KEY} {BUNDLE_VERSION}",
        f"판 {stamp}",
        "입구 새화면",
        f"서버 {place}",
        f"지음 {_kst(now).strftime('%m-%d %H:%M')} KST",
        f"세대 {generation}",
        f"칸 {len(present)}/{len(parts)}{tail}",
        f"가림 {scrub.hidden}",
    )


def _body(part: Part, left: int) -> list[str]:
    lines = [f"[{part.name}]"]
    if part.lines is None:
        lines.append(f"{ABSENT} {part.why}")
        return lines
    lines += list(part.lines)
    if left:
        lines.append(f"{LEFT_WORD} {left}줄")
    return lines


def _fits(lines: Sequence[str]) -> bool:
    # 끝 줄 몫(한 줄 · 약 40자)을 남겨 견준다.
    return len(lines) + 1 <= LINE_LIMIT and len("\n".join(lines)) + 48 <= CHAR_LIMIT


def assemble(parts: Sequence[Part], scrub: Scrub, now: dt.datetime) -> Bundle:
    """칸들 → 한 덩이 글(상한 안) — 그물을 지나고, 넘치면 긴 칸부터 덜어 `남김 n줄`."""
    netted = [
        part
        if part.lines is None
        else Part(part.name, tuple(_net(line, scrub) for line in part.lines))
        for part in parts
    ]
    kept = {part.name: list(part.lines or ()) for part in netted}
    left = {part.name: 0 for part in netted}

    def compose() -> list[str]:
        body: list[str] = []
        for part in netted:
            shown = (
                part if part.lines is None else Part(part.name, tuple(kept[part.name]), part.why)
            )
            body += _body(shown, left[part.name])
        return [_head(scrub, netted, now), *body]

    lines = compose()
    while not _fits(lines):
        movable = [name for name in kept if name not in _KEPT and len(kept[name]) > 1]
        if not movable:
            break
        longest = max(movable, key=lambda name: (len(kept[name]), sum(map(len, kept[name]))))
        kept[longest].pop()
        left[longest] += 1
        lines = compose()
    above = "\n".join(lines)
    present = sum(1 for part in netted if part.lines is not None)
    end = cells(END_KEY, f"칸 {present}/{len(netted)}", f"줄 {len(lines)}", f"글자 {len(above):,}")
    final = tuple(
        part if part.lines is None else Part(part.name, tuple(kept[part.name]), part.why)
        for part in netted
    )
    return Bundle(
        text=f"{above}\n{end}",
        parts=final,
        left={name: count for name, count in left.items() if count},
        hidden=scrub.hidden,
        lines=len(lines),
        chars=len(above),
    )


def build(facts: Facts | None = None) -> Bundle:
    """지금 프로세스의 묶음 — 칸 열둘(없는 칸 포함) · 머리 · 끝 줄."""
    facts = facts or Facts()
    scrub = Scrub()
    builders: dict[str, Callable[[Scrub], Part]] = {**BUILDERS, **facts.builders}
    builders[ALARMS] = lambda scrub: alarms_part(scrub, facts.alarms)
    if COMPACT not in facts.builders:
        builders[COMPACT] = lambda scrub: compact_part(scrub, facts.probe)
    parts = [_guarded(name, partial(builders[name], scrub)) for name in SECTIONS]
    now = facts.now or dt.datetime.now(dt.timezone.utc)
    return assemble(parts, scrub, now)


def payload(bundle: Bundle, now: dt.datetime) -> dict[str, Any]:
    """창구 값 — 글 · 칸 목록(이름 · 줄 수 · 있음 · 남김) · 셈(끝 줄과 같은 줄 · 글자) · 파일
    이름."""
    stamp = _kst(now).strftime("%Y%m%d_%H%M")
    return {
        "text": bundle.text,
        "sections": [
            {
                "name": part.name,
                "present": part.lines is not None,
                "lines": 0 if part.lines is None else len(part.lines),
                "left": bundle.left.get(part.name, 0),
            }
            for part in bundle.parts
        ],
        "present": sum(1 for part in bundle.parts if part.lines is not None),
        "total": len(bundle.parts),
        "lines": bundle.lines,
        "chars": bundle.chars,
        "hidden": bundle.hidden,
        "built": _kst(now).strftime("%H:%M"),
        "file": f"전달묶음_{stamp}.txt",
    }


def _alarm_rows(body: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    raw = body.get("alarms")
    if not isinstance(raw, list):
        return []
    return [row for row in raw[:200] if isinstance(row, Mapping)]


async def handoff_view(request: Request) -> JSONResponse:
    """POST /admin/handoff — 지금 값으로 묶음을 다시 짓는다(본문 `alarms` — 화면의 열린 상태 알림
    줄, `probe` — 이 탭이 잰 탐침 낱말 넷).
    """
    from capa_simulation.api import admin_area, read_gate
    from capa_simulation.api.app import envelope, refusal, served_meta

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    try:
        body = await admin_area._body(request)
    except admin_area.AdminError as error:
        return admin_area._refuse(error)
    now = dt.datetime.now(dt.timezone.utc)
    facts = Facts(alarms=_alarm_rows(body), probe=body.get("probe"), now=now)
    bundle = await run_in_threadpool(build, facts)
    return envelope({"blocks": {BLOCK: payload(bundle, now)}, "meta": served_meta()})


def routes() -> list[Route]:
    """`api/app.py` 가 꽂는 창구(통합 몫 — `admin_diag.routes` 가 함께 꽂는다)."""
    return [Route("/admin/handoff", handoff_view, methods=["POST"])]
