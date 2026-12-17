# Purpose: Admin 「배포 확인」 한 줄 — 이 프로세스가 스스로 아는 배포 뒤 상태를 낱말 · 수 · 상태
# · 초만 실은 리뷰 압축본 한 줄(`배포확인 <칸>; <칸>; …`)로 짓는다.

"""Admin 「배포 확인」(배포 뒤 리뷰 개편 셋째 「C-DEP 확인은 앱이 스스로」).

C-DEP 를 띄운 뒤 사람이 펼침 여럿(서버 시작 점검 · DB 동기화 · BDQ 자동 로그인 · 부대공정 · 운영
탐침 · 공지)을 하나씩 열어 낱말을 옮기던 것을, 앱이 지금 아는 값으로 한 줄을 지어 「한 줄 복사」 로
건넨다. 두 입구(지금 화면 `components/deploy_check_panel.py` · 새 화면 `api/start_check_view.py`)가
이 모듈 하나를 부른다 — 같은 줄이다.

- **꼴**: 키 `배포확인` 뒤에 칸을 `; ` 로 잇고, 칸 안 값 여럿은 `, ` 로 가른다(리뷰 압축본 5장 꼴 —
  키보드 글자만). 칸 차례는 `CELL_KEYS`.
- **싣는 것**: 낱말 · 개수 · 상태 · 초 · 배포 번호 · 마이그레이션 번호 · 짧은 영문 코드뿐이다. 사내
  값(이름 · 경로 · 주소 · 계정 · 시각)과 까닭 원문은 싣지 않는다 — 배포 번호처럼 파일에서 읽는 값도
  꼴(`_SAFE_WORD`)이 어긋나면 `?` 로 바꾼다.
- **읽기만**: 이미 뜬 프로세스의 기억 · 작은 파일(결과 파일 · 적용 기록 · cgroup)과 저장소 읽기
  하나(부대공정 판 이력 — 부를 때마다 DuckDB 를 한 번 연다. 그래서 지금 화면은 펼침을 편 동안만
  짓는다 — `components/deploy_check_panel.py`)뿐이다. S3 에 묻지 않고 탐침을 재지 않으며 쓰지
  않는다.
- **칸 하나가 넘어져도 줄은 선다**: 칸을 짓다 무엇이 나면 그 칸은 `<키> 모름` 이다.

칸 함수(`*_cell`)는 재료를 인자로 받는 순수 함수이고, `collect_*` 가 지금 프로세스에서 재료를
모은다 — 시험은 합성 재료로 칸마다 본다(`tests/test_deploy_check.py`). 이 모듈은 머리에서
Streamlit · 화면 조각을 들이지 않는다(`capa_server.py` 가 런타임 전에 부르는 `deploy_stamp` 처럼 —
화면 조각은 `collect_*` 안에서 늦게 들인다).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final, Literal

Entry = Literal["react", "streamlit"]

KEY: Final = "배포확인"
TITLE: Final = "배포 확인"
# 펼침 아이콘 — Material Symbols 이름(지금 화면은 `:material/<이름>:`, 새 화면은 그대로).
ICON: Final = "checklist"
EXPANDER_KEY: Final = "admin_area_deploy_check"
COPY_KEY: Final = "deploy_check"
UNKNOWN: Final = "모름"
CELL_SEPARATOR: Final = "; "
VALUE_SEPARATOR: Final = ", "

ENTRY_WORDS: Final[Mapping[str, str]] = {"react": "새화면", "streamlit": "지금화면"}
# 「서버 시작 점검」 표 단계 이름 → 줄 안 짧은 이름(7-44 ① 압축본 `C-DEP` 의 `서버점검` 칸 이름과
# 같다). 표에 없는 이름은 빈칸을 걷어 싣는다. 열쇠는 단계 이름 상수를 글자로 옮긴 것이다(화면 조각을
# 머리에서 들이지 않으려고) — 두 쪽이 같은지는 `tests/test_deploy_check.py` 가 맞댄다.
STEP_WORDS: Final[Mapping[str, str]] = {
    "bigdataquery 설치": "bigdataquery",
    "로그인 토큰 파일": "토큰",
    "요청자 계정": "요청자",
    "통합인증": "통합인증",
    "BDQ 자동 로그인": "자동로그인",
    "AWS 프로필": "AWS프로필",
    "aws CLI": "awsCLI",
    "ECS 연결": "ECS",
    "버킷 목록": "버킷",
    "DB 받기": "DB받기",
    "시각대": "시각대",
    "S3 키 기한": "S3키기한",
    "CUSTOM 원천 표": "CUSTOM원천",
    "DuckDB 메모리 한도": "DuckDB한도",
}
OK_STATUS: Final = "정상"
VERDICT_WORDS: Final[Mapping[str, str]] = {
    "모두 정상": "모두정상",
    "건너뜀 있음": "건너뜀있음",
    "실패 있음": "실패있음",
}
REPORT_MISSING: Final = "결과없음"
REPORT_UNREADABLE: Final = "못읽음"
SYNC_WORDS: Final[Mapping[str, str]] = {
    "올릴 것 없음": "올릴것없음",
    "올릴 것 있음": "올릴것있음",
    "올리는 중": "올리는중",
    "실패": "실패",
    "멈춤": "멈춤",
}
LOGIN_WORDS: Final[Mapping[str, str]] = {
    "off": "꺼짐",
    "none": "계정없음",
    "ok": "정상",
    "stopped": "멈춤",
}
PROBE_ENDED_WORDS: Final[Mapping[str, str]] = {
    "done": "다기다림",
    "gone": "끊김",
    "superseded": "밀림",
}
PROBE_NO_ROUTE: Final = "창구없음"
PROBE_NOT_MEASURED: Final = "안잼"
# 칸 차례 — 키 이름(줄 안 칸 머리). 런북 · 리뷰 압축본이 이 차례로 읽는다.
CELL_KEYS: Final = (
    "판",
    "입구",
    "마이그레이션",
    "서버점검",
    "받기",
    "한도",
    "동기화",
    "감사미전송",
    "부대공정",
    "자동로그인",
    "탐침",
    "공지",
    "개선",
)
_SAFE_WORD: Final = re.compile(r"[0-9A-Za-z._-]{1,40}")
_GIB: Final = 1024**3


def safe_word(value: object) -> str:
    """파일 · 환경에서 읽은 짧은 값 — 영숫자 · `.` · `_` · `-` 40자 안이면 그대로, 아니면 `?`."""
    text = "" if value is None else str(value).strip()
    return text if _SAFE_WORD.fullmatch(text) else "?"


def join_cells(cells: Sequence[str]) -> str:
    """`배포확인 <칸>; <칸>; …`."""
    return f"{KEY} " + CELL_SEPARATOR.join(cells)


# --------------------------------------------------------------------------- 칸(순수)
def stamp_cell(stamp: str | None) -> str:
    """`판 <배포 번호|없음>` — 사내 적용 기록(`.deploy/applied.json`)의 번호."""
    return f"판 {'없음' if not stamp else safe_word(stamp)}"


def entry_cell(entry: Entry, cell: Mapping[str, Any] | None) -> str:
    """`입구 <새화면|지금화면>, 칸 <react|streamlit|?|없음>[, 시도 n][, 기동실패 n]`.

    입구는 이 줄을 지은 서버(부른 쪽)다. 칸은 시작 스크립트가 결과 파일 `entry` 에 남긴 입구 칸
    (`CAPA_FRONTEND`) 값이다 — 칸이 없거나(입구 칸 없이 띄움 · 결과 파일 없음) 꼴이 어긋나면
    `칸 없음`. 몇 번째 시도에 떴나는 둘째 시도부터, 실패한 기동 단계는 수만 싣는다."""
    parts = [f"입구 {ENTRY_WORDS[entry]}"]
    if not isinstance(cell, Mapping):
        parts.append("칸 없음")
        return VALUE_SEPARATOR.join(parts)
    asked = cell.get("asked")
    parts.append(f"칸 {asked if asked in ENTRY_WORDS else '?'}")
    attempts = cell.get("attempts")
    if isinstance(attempts, int) and not isinstance(attempts, bool) and attempts > 1:
        parts.append(f"시도 {attempts}")
    failed = [name for name in cell.get("boot_failed") or [] if isinstance(name, str)]
    if failed:
        parts.append(f"기동실패 {len(failed)}")
    return VALUE_SEPARATOR.join(parts)


@dataclass(frozen=True)
class Generation:
    """마이그레이션 한 갈래 — 이름(`시뮬` · `설비`) · 코드가 아는 최고 번호 · DB 가 코드보다 앞설
    때만 그 DB 번호(`schema_ahead`)."""

    name: str
    code: int | None
    ahead: int | None = None


def migration_cell(generations: Sequence[Generation]) -> str:
    """`마이그레이션 시뮬 <n>[(DB <m>)], 설비 <n>[(DB <m>)]` — 뜬 앱은 기동 때 코드 번호까지
    걸었으므로 DB 번호는 코드 번호와 같다. DB 가 앞설 때(`GL-02`)만 그 번호를 괄호로 붙인다."""
    parts = []
    for item in generations:
        number = UNKNOWN if item.code is None else str(item.code)
        tail = "" if item.ahead is None else f"(DB {item.ahead})"
        parts.append(f"{item.name} {number}{tail}")
    return "마이그레이션 " + VALUE_SEPARATOR.join(parts)


def step_word(label: str) -> str:
    return STEP_WORDS.get(label, label.replace(" ", ""))


def start_cell(verdict: str | None, rows: Sequence[tuple[str, str, str]] = ()) -> str:
    """`서버점검 <모두정상|건너뜀있음|실패있음|결과없음|못읽음>[, <단계> <건너뜀|실패> …]`.

    판정은 「서버 시작 점검」 펼침 제목 끝(`container_start_check.start_verdict`)이고, 그 뒤에
    정상이 아닌 줄만 표 차례로 싣는다(까닭 글은 싣지 않는다 — 펼침 · 「복사」 몫)."""
    head = VERDICT_WORDS.get(verdict or "", verdict or UNKNOWN)
    parts = [f"서버점검 {head}"]
    parts += [f"{step_word(name)} {status}" for name, status, _ in rows if status != OK_STATUS]
    return VALUE_SEPARATOR.join(parts)


def downtime_cell(pull_seconds: float | None, response_seconds: float | None) -> str:
    """`받기 <n>초, 앱응답 <n>초` — 시작 때 DB 받기 · 시작 스크립트 맨 앞에서 앱 응답까지(모르면
    `모름`)."""
    pull = UNKNOWN if pull_seconds is None else f"{pull_seconds:.1f}초"
    response = UNKNOWN if response_seconds is None else f"{response_seconds:.0f}초"
    return f"받기 {pull}{VALUE_SEPARATOR}앱응답 {response}"


def gib_text(value: int) -> str:
    return f"{value / _GIB:.1f}GiB"


def limit_cell(
    duckdb_value: str | None,
    duckdb_problem: bool,
    cgroup_limit: int | None,
    cgroup_unlimited: bool,
) -> str:
    """`한도 DuckDB <값|없음|틀림>, 메모리 <n>GiB|없음|모름`.

    DuckDB 는 이 프로세스가 연결 설정에 넣은 한도 칸(`CAPA_DUCKDB_MEMORY_LIMIT`) — 없으면 `없음`
    (DuckDB 기본), 틀려 기본으로 물러섰으면 `틀림`. 메모리는 cgroup 한도 — 한도 없음이면 `없음`,
    못 읽으면 `모름`."""
    if duckdb_problem:
        duckdb = "틀림"
    elif duckdb_value is None:
        duckdb = "없음"
    else:
        duckdb = safe_word(duckdb_value)
    if cgroup_unlimited:
        memory = "없음"
    elif cgroup_limit is None:
        memory = UNKNOWN
    else:
        memory = gib_text(cgroup_limit)
    return f"한도 DuckDB {duckdb}{VALUE_SEPARATOR}메모리 {memory}"


def sync_cell(
    managed: bool, title: str | None, dirty: int, seq: int | None, boot_fence: bool
) -> str:
    """`동기화 <올릴것없음|올릴것있음 n|올리는중|실패|멈춤>, 세대 <n|없음>[ 시작펜스]` — 동기화가
    아닌 서버(`managed` 아님 · 사본 폴더로 뜬 새 서버)는 `동기화 해당없음`. n 은 올릴 것이 있는
    DB 수다."""
    if not managed:
        return "동기화 해당없음"
    word = SYNC_WORDS.get(title or "", (title or UNKNOWN).replace(" ", ""))
    if dirty and word == SYNC_WORDS["올릴 것 있음"]:
        word = f"{word} {dirty}"
    generation = "없음" if seq is None else f"{seq}{' 시작펜스' if boot_fence else ''}"
    return f"동기화 {word}{VALUE_SEPARATOR}세대 {generation}"


def audit_cell(enabled: bool, unsent: int | None) -> str:
    """`감사미전송 <n|꺼짐>` — 감사 기록을 남기지 않는 프로세스는 `꺼짐`."""
    if not enabled:
        return "감사미전송 꺼짐"
    return f"감사미전송 {UNKNOWN if unsent is None else unsent}"


def extra_process_cell(
    active: tuple[int, int] | None, off_latest: int | None, readable: bool = True
) -> str:
    """`부대공정 <판 n, 공정 m|꺼짐, 마지막판 n|판 없음|모름>` — 지금 판(판 번호 · 공정 수),
    꺼짐이면 마지막 판, 판 이력이 없으면 `판 없음`(Admin 「부대공정」 상태 줄과 같은 갈래 — 적용
    시각 · 공정 이름은 싣지 않는다)."""
    if not readable:
        return f"부대공정 {UNKNOWN}"
    if active is not None:
        version, count = active
        return f"부대공정 판 {version}{VALUE_SEPARATOR}공정 {count}"
    if off_latest is not None:
        return f"부대공정 꺼짐{VALUE_SEPARATOR}마지막판 {off_latest}"
    return "부대공정 판 없음"


@dataclass(frozen=True)
class LoginFacts:
    """자동 로그인 칸 재료 — 상태(`LoginView.state`) · 멈춘 까닭 코드 · 서 있는 채 걸린 갈래 코드 ·
    다시 시도 차례 · 진단 요지(`diag_gist`, 없으면 빈 글)."""

    state: str
    stop_reason: str = ""
    trouble: str = ""
    retry: int = 0
    retry_limit: int = 3
    diag: str = ""


def diag_gist(
    exit_code: int | None,
    signal: str,
    seconds: float | None,
    stage: str,
    load: str,
) -> str:
    """하위 프로세스 진단 요지 — `종료 <n>[(<시그널>)] <초>초 단계 <단계> load <light|full|->`
    (7-44 ③ 압축본 `자동로그인진단` 의 꼴)."""
    if exit_code is None:
        ended = "종료 -"
    elif signal:
        ended = f"종료 {exit_code}({safe_word(signal)})"
    else:
        ended = f"종료 {exit_code}"
    took = "-" if seconds is None else f"{seconds:.1f}"
    return f"{ended} {took}초 단계 {safe_word(stage) if stage else '-'} load {load or '-'}"


def login_cell(facts: LoginFacts) -> str:
    """`자동로그인 <꺼짐|계정없음|정상|멈춤 <까닭>>[, 걸림 <갈래>][, 다시시도 n/3][, 진단 …]` —
    까닭 · 갈래는 짧은 영문 코드다(화면 낱말은 「BDQ 자동 로그인」 펼침 · 알림 몫)."""
    word = LOGIN_WORDS.get(facts.state, safe_word(facts.state))
    if facts.state == "stopped" and facts.stop_reason:
        word = f"{word} {safe_word(facts.stop_reason)}"
    parts = [f"자동로그인 {word}"]
    if facts.state == "ok" and facts.trouble:
        parts.append(f"걸림 {safe_word(facts.trouble)}")
    if facts.retry:
        parts.append(f"다시시도 {min(max(facts.retry, 0), facts.retry_limit)}/{facts.retry_limit}")
    if facts.diag:
        parts.append(f"진단 {facts.diag}")
    return VALUE_SEPARATOR.join(parts)


@dataclass(frozen=True)
class ProbeFacts:
    """탐침 칸 재료 — 창구가 붙은 서버인가 · 마지막 기다림(청한 초 · 기다린 초 · 끝 갈래) · 상태
    검사로 본 요청 수 · 그 가운데 실패 수(둘 다 이 서버가 뜬 뒤 — 같은 바탕)."""

    routed: bool
    asked: int | None = None
    waited: float | None = None
    ended: str = ""
    checks: int = 0
    check_failures: int = 0


def probe_cell(facts: ProbeFacts) -> str:
    """`탐침 <창구없음|안잼|<끝> <기다린>초/<청한>초>[, 검사 n건[ 실패 m]]` — 서버가 본 마지막
    기다림(「끊김 재기」 한 번)과, 서버가 뜬 뒤 상태 검사로 본 요청 n건 · 그 가운데 실패 m건(m 도
    뜬 뒤 전부 — 「운영 탐침」 표의 최근 200건 고리가 아니다). 브라우저가 잰 한 줄(머리 ·
    지켜보기)은 「운영 탐침」 펼침의 「한 줄 복사」 몫이다. 창구는 지금 화면 진입 파일
    (`capa_server.py`)과 C-DEP 새 입구(`api/ops_probe_view` — `host.build_host(probe=True)`)에만
    붙는다 — 그 밖의 새 화면 서버(시험 · 사본 · 개발 PC)는 `창구없음`."""
    if not facts.routed:
        return f"탐침 {PROBE_NO_ROUTE}"
    if facts.asked is None or facts.waited is None:
        head = f"탐침 {PROBE_NOT_MEASURED}"
    else:
        ended = PROBE_ENDED_WORDS.get(facts.ended, safe_word(facts.ended))
        head = f"탐침 {ended} {facts.waited:.0f}초/{facts.asked}초"
    checks = f"검사 {facts.checks}건"
    if facts.check_failures:
        checks += f" 실패 {facts.check_failures}"
    return f"{head}{VALUE_SEPARATOR}{checks}"


def notice_cell(standing: bool) -> str:
    """`공지 <있음|없음>` — 지금 서 있는 공지(글은 싣지 않는다)."""
    return f"공지 {'있음' if standing else '없음'}"


def improve_cell(word: str, cards: int | None) -> str:
    """`개선 <ready|읽기만|off|unset|꺼짐>[, 카드 <n|모름>]` — 개선 카드 저장 낱말
    (`improve_store.status_word`)과, 쓰는 낱말(`ready` · `읽기만`)이면 이 서버 메모리 요약의 카드 수
    (아직 요약을 읽지 않았으면 `모름`). 탐침 낱말은 「서버 시작 점검」 개선 줄 몫이다."""
    if word in ("ready", "읽기만"):
        count = UNKNOWN if cards is None else str(cards)
        return f"개선 {word}{VALUE_SEPARATOR}카드 {count}"
    return f"개선 {word}"


# ------------------------------------------------------------- 재료 모으기(지금 프로세스)
def _report_payload() -> dict[str, Any] | None:
    from capa_simulation.io.container_start_report import report_path

    try:
        payload = json.loads(report_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def collect_stamp() -> str:
    from capa_simulation.deploy_stamp import deployed_stamp

    return stamp_cell(deployed_stamp())


def collect_entry(entry: Entry) -> str:
    payload = _report_payload()
    cell = None if payload is None else payload.get("entry")
    return entry_cell(entry, cell if isinstance(cell, Mapping) else None)


def collect_migration(simulation_db: str) -> str:
    """코드 번호(`snapshot_export.code_migration_version`) 둘과, 시뮬레이션 DB 가 코드보다
    앞서면 그 번호. 시뮬레이션 저장소는 Admin 화면이 어차피 여는 캐시된 저장소(같은 열쇠)의
    `schema_ahead` 라 DB 를 다시 열지 않는다. 설비 DB 는 Admin 이 열지 않으므로 코드 번호만
    싣는다(설비 DB 가 앞서면 설비 화면의 `GL-06` 몫)."""
    from capa_simulation.persistence.cache import get_scenario_repository
    from capa_simulation.persistence.snapshot_export import code_migration_version

    def code_of(dataset: Literal["simulation", "equipment"]) -> int | None:
        try:
            return code_migration_version(dataset)
        except Exception:  # noqa: BLE001 — 진단 칸 — 못 읽으면 모름
            return None

    ahead_version = None
    if simulation_db:
        try:
            ahead = get_scenario_repository(simulation_db).schema_ahead
            ahead_version = None if ahead is None else int(ahead.database_version)
        except Exception:  # noqa: BLE001
            ahead_version = None
    return migration_cell(
        [
            Generation("시뮬", code_of("simulation"), ahead_version),
            Generation("설비", code_of("equipment")),
        ]
    )


def collect_start() -> tuple[str, str]:
    """(`서버점검` 칸, `받기` 칸) — 「서버 시작 점검」 펼침과 같은 표 · 같은 판정이다."""
    from capa_simulation.components import container_start_check as screen
    from capa_simulation.components.sso_status import sso_start_step
    from capa_simulation.io.container_start_report import (
        read_app_ready,
        read_container_start_report,
        report_file_exists,
        seconds_between,
    )

    report = read_container_start_report()
    if report is None:
        verdict = REPORT_UNREADABLE if report_file_exists() else REPORT_MISSING
        return start_cell(verdict), downtime_cell(None, None)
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
    triples = [(str(a), str(b), str(c)) for a, b, c in rows.itertuples(index=False, name=None)]
    sync = report.sync
    pull = None if sync is None else sync.pull_seconds
    response = None if sync is None else seconds_between(sync.started_at_utc, read_app_ready())
    return start_cell(screen.start_verdict(report), triples), downtime_cell(pull, response)


def collect_limit() -> str:
    from capa_simulation.io.memory_probe import cgroup_memory
    from capa_simulation.persistence import _sql_helpers

    setting = _sql_helpers.DUCKDB_MEMORY_LIMIT
    problem = setting.problem is not None and setting.raw is not None
    cgroup = cgroup_memory()
    return limit_cell(setting.value, problem, cgroup.limit_bytes, cgroup.unlimited)


def collect_sync(managed: bool) -> str:
    if not managed:
        return sync_cell(False, None, 0, None, False)
    from capa_simulation.components import object_sync_status as screen

    status, health = screen.current_health()
    dirty = 0 if status is None else sum(1 for value in status.dirty.values() if value)
    seq = None if status is None else status.seq
    fence = status is not None and status.origin == "boot"
    return sync_cell(True, health.title, dirty, seq, fence)


def collect_audit() -> str:
    from capa_simulation.audit import recorder as audit_recorder
    from capa_simulation.audit import spool as audit_spool

    if not audit_recorder.enabled():
        return audit_cell(False, None)
    return audit_cell(True, audit_spool.unsent_count())


def collect_extra_process(simulation_db: str) -> str:
    from capa_simulation.persistence.cache import get_scenario_repository

    if not simulation_db:
        return extra_process_cell(None, None, readable=False)
    state = get_scenario_repository(simulation_db).load_extra_process_state()
    active = state.active
    if active is not None:
        return extra_process_cell(
            (int(active.version_no or 0), int(active.process_count or 0)), None
        )
    latest = state.latest_content
    if state.off and latest is not None:
        return extra_process_cell(None, int(latest.version_no or 0))
    return extra_process_cell(None, None)


def collect_login() -> str:
    """지금 자동 로그인 상태(S3 에 묻지 않음 — `container_start_check.login_view`)와 진단 요지 —
    이 프로세스의 마지막 시도가 하위 프로세스를 띄웠으면 그것, 아니면 시작 기록의 진단."""
    from capa_simulation.components.container_start_check import login_view
    from capa_simulation.io import bdq_login
    from capa_simulation.io.container_start_report import read_container_start_report

    report = read_container_start_report()
    view = login_view(report)
    diag = None
    try:
        live = bdq_login.peek_status()
    except Exception:  # noqa: BLE001
        live = None
    if live is not None and live.last is not None:
        diag = live.last.result.diag
    if diag is None and report is not None and report.bdq_login is not None:
        diag = report.bdq_login.child
    gist = (
        ""
        if diag is None
        else diag_gist(diag.exit_code, diag.signal, diag.seconds, diag.stage, diag.load)
    )
    return login_cell(
        LoginFacts(
            state=view.state,
            stop_reason=view.stop_reason,
            trouble=view.trouble,
            retry=view.retry,
            retry_limit=bdq_login.CUT_RETRY_LIMIT,
            diag=gist,
        )
    )


def collect_probe(routed: bool) -> str:
    if not routed:
        return probe_cell(ProbeFacts(routed=False))
    from capa_simulation import ops_probe

    records = ops_probe.wait_records()
    last = records[-1] if records else None
    return probe_cell(
        ProbeFacts(
            routed=True,
            asked=None if last is None else last.asked,
            waited=None if last is None else last.waited,
            ended="" if last is None else last.ended,
            checks=ops_probe.total_hits(),
            check_failures=ops_probe.total_failures(),
        )
    )


def collect_notice() -> str:
    from capa_simulation import notice_board

    return notice_cell(notice_board.current(notice_board.now_kst()) is not None)


def collect_improve() -> str:
    """메모리 값만(S3 0) — 끄개 · 자리 낱말과 이미 지은 저장소 한 벌의 메모리 요약 카드 수."""
    from capa_simulation.io import improve_store

    return improve_cell(improve_store.status_word(), improve_store.memory_card_count())


def _guarded(key: str, build: Callable[[], str]) -> str:
    """칸 하나 — 짓다 무엇이 나면 `<키> 모름`(진단 칸 하나가 줄을 막지 않는다)."""
    try:
        return build()
    except Exception:  # noqa: BLE001 — 진단 줄
        return f"{key} {UNKNOWN}"


def deploy_check_line(
    entry: Entry,
    *,
    simulation_db: str,
    sync_managed: bool,
    probe_routed: bool,
) -> str:
    """지금 프로세스의 「배포 확인」 한 줄. 부르는 쪽(입구)이 자기 시뮬레이션 DB 자리(빈 글이면
    DB 칸은 `모름`) · 동기화 판정 · 탐침 창구 유무를 넘긴다 — 지금 화면은
    `sync_boot.is_managed` · `runtime.gate_installed`, 새 화면은 `data_place.sync_panel_applies`
    · `ops_probe_view.routed`."""
    start: tuple[str, str] | None = None

    def start_part(index: int) -> str:
        nonlocal start
        if start is None:
            start = collect_start()
        return start[index]

    builders: dict[str, Callable[[], str]] = {
        "판": collect_stamp,
        "입구": lambda: collect_entry(entry),
        "마이그레이션": lambda: collect_migration(simulation_db),
        "서버점검": lambda: start_part(0),
        "받기": lambda: start_part(1),
        "한도": collect_limit,
        "동기화": lambda: collect_sync(sync_managed),
        "감사미전송": collect_audit,
        "부대공정": lambda: collect_extra_process(simulation_db),
        "자동로그인": collect_login,
        "탐침": lambda: collect_probe(probe_routed),
        "공지": collect_notice,
        "개선": collect_improve,
    }
    return join_cells([_guarded(key, builders[key]) for key in CELL_KEYS])
