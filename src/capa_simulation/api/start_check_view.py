# Purpose: 새 서버 Admin 「서버 시작 점검」 · 「배포 확인」 창구 · 메모리와 부하 값 줄 · 창구
# 요청 부하 재기를 둔다.

"""Admin 「서버 시작 점검」(`GET /api/v1/admin/start-check` — 장부 E3).

C-DEP 에는 셸도 로그도 없어 시작 스크립트의 결과 파일과 이 프로세스의 지금 값을 이 펼침에서 읽고
「복사」 로 받는다(런북 7-44). 지금 화면
(`components/container_start_check.render_container_start_check`)과 같은 판정 · 같은 글이다 — 그
모듈의 순수 함수(`build_step_table` · `report_fact_lines` ·
`start_verdict` · `report_text` …)를 처리기 **안에서** 늦게 들여 부른다(그 모듈은 머리에서
Streamlit 을 들인다 — 떼어 내기는 지킴 밖 몫). 이 모듈 자체는 Streamlit 을 들이지 않는다.

- **보임**: 지금 화면처럼 결과 파일이 있거나 CD 전용 환경변수가 앱에 들어온 서버
  (`start_check_alert_possible`)만 `visible`. 잠긴 Admin(화면 등급)은 403 · 막힌 읽기 감사 한 줄.
- **세 갈래**: 결과 파일을 읽음(제목 끝 판정 · 값 줄 · 단계 표 · 사실 줄 · 지금 토큰 · 비었던 CD
  환경변수 · pip 출력 끝) / 파일은 있는데 못 읽음 / CD 서버인데 파일 없음(제목 · 까닭 한 단락).
- **글 조각**: 값 줄은 지금 캡션 마크다운(굵게 라벨 · 코드 · `literal_markdown` 막음)이다 — 화면은
  HTML 로 넣지 않고 {굵게 · 코드 · 글} 조각을 글자로 그린다(`line_parts`).
- **메모리 줄의 뜻이 바뀐 칸**: 「세션」(Streamlit 연결 세션)은 새 서버에 없다 — 그 자리에 최근
  요청한 탭 수(`TAB_WINDOW_SECONDS`)와 저장 안 한 편집본을 쥔 탭 수를 싣는다. 나머지(RSS · 최고 ·
  cgroup · 공용 칸 · DuckDB 회차 끝)는 지금 함수 그대로다.
- **부하**: 「화면 응답」 은 회차 대신 창구 요청 한 번의 시간이다 — `RequestLoad`(순수 ASGI)가
  `/api/v1/` 요청마다 `load_metrics.finish_run` 에 넣고, 「동시 세션」 칸은 최근 요청한 탭 수다.
  문턱 · 판정(`load_diagnostic.signal_of`)은 그대로다. 화면이 받기 동안 짧게 거듭 묻는 진단 ·
  표지 읽기(줄 차례 · HOME 계산 단계 — `UNTIMED_PATHS`)는 표본에 넣지 않는다 — 지금 앱 부하 줄이
  프래그먼트만 도는 회차를 세지 않는 것과 같은 뜻이고, 느린 받기 하나에 빠른 물음이 덧붙어 느린
  쪽(p95)이 묽어지지 않게(탭 칸은 그대로 적는다).
- **무거운 계산 문**(새 서버만 — `heavy_gate.diag_lines`): 메모리 줄 뒤 · 부하 줄 앞에 HOME 응답
  기억 셈과 문 셈(동시 · 줄 · 합류 · 끊겨 뺌 · 바쁨 · 기다림 상한) 두 줄 — 「복사」 에도 든다.
- **개선 카드**(`improve_lines`): 문 줄 뒤에 저장 낱말 · 메모리 카드 수 · 탐침 결과 한 줄과 하루
  정리 마지막 셈 한 줄. 메모리 값만 읽는다 — 펼칠 때마다 다시 짓는 펼침이라 탐침 · 정리를 여기서
  돌리지 않는다(S3 0).
- **입구 줄**(새 서버만): 시작 스크립트가 입구 칸(`CAPA_FRONTEND`)을 보고 남긴 결과 파일 `entry`
  칸 — 뜬 입구 · 칸 값 · 몇 번째 시도에 떴나 · 실패한 기동 단계. 바꾸는 날 런북이 이 줄로 새
  화면으로 떴는지 본다. 칸이 없으면(입구 칸 없이 띄움) 줄도 없다. 사실 줄 끝(메모리 줄 앞)에 둔다.
- **지금 토큰**: 값 줄과, 실제 개발자면 「토큰 넣기」 단추 재료(넣기는 이미 있는
  `PUT /admin/bdq-login/token` — `admin_walls` 가 벽 · 감사 줄을 진다).
- **배포 확인**(`GET /api/v1/admin/deploy-check`): 같은 보임 · 같은 잠금으로 「배포 확인」 한 줄
  (`deploy_check.deploy_check_line` — 입구 `react`, 동기화는 `data_place.sync_panel_applies`, 운영
  탐침 창구는 붙인 서버(C-DEP 새 입구 — `ops_probe_view.routed`)만)을 싣는다. 펼칠 때마다 다시
  묻는다.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import OrderedDict
from typing import Any, Final

from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Receive, Scope, Send

from capa_simulation.api import community

VIEW: Final = "admin_area"
BLOCK: Final = f"{VIEW}/start_check"
DEPLOY_CHECK_BLOCK: Final = f"{VIEW}/deploy_check"
ICON: Final = "rocket_launch"
API_PATH: Final = "/api/v1/"
# 「화면 응답」 표본 밖 창구 — 보이는 화면 받기가 길어지는 동안 화면이 짧게 거듭 묻는 진단 · 표지
# 읽기: 줄 차례(`heavy_gate.LINE_PATH` — 머리 띠 QueueMark, 1초마다) · HOME 계산 단계
# (`home_view` 의 `…/progress` — 120ms 마다) · Admin 진단(`admin_diag` 의 `/admin/diag` —
# 「DB 동기화」 가 서는 서버에서 5초마다, 지금 앱이 펼침 프래그먼트만 도는 회차를 세지 않는 것과
# 같다) · 커뮤니티 상태 · 폴링(`community.POLLED_PATHS` — 물러선 화면이 1초마다). 사람이 누른
# 요청(칩 누름 확인 · 자리 상자 등)은 센다. 묶음 앞머리까지 붙인 온 경로다(이 거름은 호스트 쪽 —
# 시험이 경로를 맞댄다).
UNTIMED_PATHS: Final = frozenset(
    {
        f"{API_PATH}gate/line",
        f"{API_PATH}views/home/progress",
        f"{API_PATH}admin/diag",
        *community.POLLED_PATHS,
    }
)
# 「탭」 칸 — 이 시간 안에 창구를 부른 탭(지금 앱 「연결된 세션」 의 짝).
TAB_WINDOW_SECONDS: Final = 300.0
TAB_MEMORY_LIMIT: Final = 2048
# 제목 끝 판정 → 목록 줄 점(`admin_diag.TONE_*` 와 같은 낱말).
VERDICT_TONES: Final = {"모두 정상": "ok", "건너뜀 있음": "wait", "실패 있음": "bad"}
_PIECE: Final = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")
_ESCAPED: Final = re.compile(r"\\(.)")


def line_parts(markdown: str) -> list[dict[str, str]]:
    """캡션 마크다운 한 줄 → {kind: strong · code · text, text} 조각. 코드 밖의 `\\` 막음은
    걷는다."""
    parts: list[dict[str, str]] = []
    for piece in _PIECE.split(markdown):
        if not piece:
            continue
        if len(piece) > 4 and piece.startswith("**") and piece.endswith("**"):
            parts.append({"kind": "strong", "text": _ESCAPED.sub(r"\1", piece[2:-2])})
        elif len(piece) > 2 and piece.startswith("`") and piece.endswith("`"):
            parts.append({"kind": "code", "text": piece[1:-1]})
        else:
            parts.append({"kind": "text", "text": _ESCAPED.sub(r"\1", piece)})
    return parts


# --------------------------------------------------------------------------- 탭 · 부하
class _TabClock:
    """탭 표지 → 마지막 창구 요청 시각(단조 시계). 잠금 하나 · 상한 있는 최근 목록."""

    def __init__(self, limit: int = TAB_MEMORY_LIMIT) -> None:
        self._lock = threading.Lock()
        self._seen: OrderedDict[str, float] = OrderedDict()
        self._limit = limit

    def touch(self, tab: str, now: float) -> None:
        with self._lock:
            self._seen[tab] = now
            self._seen.move_to_end(tab)
            while len(self._seen) > self._limit:
                self._seen.popitem(last=False)

    def recent(self, now: float, window: float = TAB_WINDOW_SECONDS) -> int:
        with self._lock:
            return sum(1 for seen in self._seen.values() if now - seen <= window)

    def clear(self) -> None:
        with self._lock:
            self._seen.clear()


TABS: Final = _TabClock()


def recent_tabs(now: float | None = None) -> int:
    """`TAB_WINDOW_SECONDS` 안에 창구를 부른 탭 수."""
    return TABS.recent(time.monotonic() if now is None else now)


def draft_tabs() -> int | None:
    """저장 안 한 서버 편집본을 쥔 (사람, 탭) 수 — 무엇이 나도 None."""
    try:
        from capa_simulation.api import draft_life

        return len(draft_life.holders())
    except Exception:  # noqa: BLE001 — 진단 값 하나 — 줄은 「모름」 으로 선다
        return None


class RequestLoad:
    """창구 요청 한 번을 부하 표본으로 넣는다(순수 ASGI) — `/api/v1/` 만, 탭 표지를 적는다. 거듭
    묻는 진단 · 표지 읽기(`UNTIMED_PATHS`)는 탭만 적고 표본에 넣지 않는다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = str(scope.get("path", ""))
        if scope["type"] != "http" or not path.startswith(API_PATH):
            await self.app(scope, receive, send)
            return
        from capa_simulation import load_metrics
        from capa_simulation.api.identity_gate import TAB_HEADER, tab_mark

        tab = tab_mark(Headers(scope=scope).get(TAB_HEADER))
        if tab is not None:
            TABS.touch(tab, time.monotonic())
        if path in UNTIMED_PATHS:
            await self.app(scope, receive, send)
            return
        started = load_metrics.begin_run()
        try:
            await self.app(scope, receive, send)
        finally:
            try:
                load_metrics.finish_run(started, recent_tabs())
            except Exception:  # noqa: BLE001 — 계측이 응답을 막지 않는다
                pass


# --------------------------------------------------------------------------- 값 줄
ENTRY_LABELS: Final = {"react": "새 화면(React)", "streamlit": "지금 화면(Streamlit)"}


def entry_lines() -> list[str]:
    """결과 파일 `entry` 칸의 입구 줄(모듈 설명) — 칸이 없거나 꼴이 어긋나면 빈 목록. 값은 시작
    스크립트 · 진입 모듈이 정한 낱말(입구 이름 · 기동 단계 이름)만 싣는다."""
    from capa_simulation.io.container_start_report import report_path

    try:
        payload = json.loads(report_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    cell = payload.get("entry") if isinstance(payload, dict) else None
    if not isinstance(cell, dict):
        return []
    asked = cell.get("asked")
    parts = [
        f"**입구** · {ENTRY_LABELS.get(str(cell.get('used')), '?')}",
        f"칸 `CAPA_FRONTEND` = `{asked if asked in ENTRY_LABELS else '?'}`",
    ]
    attempts = cell.get("attempts")
    if isinstance(attempts, int) and not isinstance(attempts, bool) and attempts > 1:
        parts.append(f"{attempts}번째 시도에 뜸")
    failed = [name for name in cell.get("boot_failed") or [] if isinstance(name, str)]
    if failed:
        parts.append("실패한 기동 단계 " + ", ".join(f"`{name}`" for name in failed))
    return [" · ".join(parts)]


def memory_lines() -> list[str]:
    """메모리 값 줄 — 지금 `memory_diagnostic.memory_lines` 의 차례, 첫 줄의 세션 칸만 탭 칸."""
    import capa_simulation.settings as settings
    from capa_simulation.components import memory_diagnostic as memory
    from capa_simulation.io.memory_probe import cgroup_memory
    from capa_simulation.persistence.duckdb_memory import memory_sample

    process = memory.process_memory()
    drafts = draft_tabs()
    parts = [
        f"RSS {memory.mib_text(process.rss_bytes)}",
        f"최고 {memory.mib_text(process.peak_bytes)}",
        f"탭 {recent_tabs()}",
        f"편집본 쥔 탭 {memory.NOT_KNOWN if drafts is None else drafts}",
        f"cache_data {memory.mib_text(memory.cache_data_bytes())}",
    ]
    databases = (("시뮬레이션", settings.DUCKDB_PATH), ("설비", settings.EQUIPMENT_DUCKDB_PATH))
    return [
        f"**메모리 지금** · {' · '.join(parts)}",
        memory.cgroup_line(cgroup_memory()),
        memory.shared_line(memory.snapshot_reads(), memory.figure_bytes()),
        *(memory.duckdb_line(label, memory_sample(path)) for label, path in databases),
    ]


def load_lines() -> list[str]:
    """부하 값 줄 셋 — 지금 `load_diagnostic.load_lines` 의 차례, 동시 세션 칸은 최근 탭 수."""
    from capa_simulation import load_metrics
    from capa_simulation.components import load_diagnostic as load

    return [
        load.response_line(load_metrics.response_view()),
        load.cpu_line(load_metrics.cpu_view()),
        load.session_line(load_metrics.session_view(recent_tabs())),
    ]


def gate_lines() -> list[str]:
    """무거운 계산 문 · HOME 응답 기억 값 줄(`heavy_gate.diag_lines` — 「이름 — 값」)을 사실 줄
    꼴(굵게 라벨 · 값)로 — HOME 응답 기억(메모리 줄 곁)이 먼저, 문(부하 줄 곁)이 뒤. 넘어지면 빈
    목록(진단 줄 하나가 펼침을 막지 않는다)."""
    from capa_simulation.api import heavy_gate

    try:
        gate, memory = heavy_gate.diag_lines()
    except Exception:  # noqa: BLE001 — 진단 값 줄 — 못 지으면 줄 없이 선다
        return []
    lines: list[str] = []
    for text in (memory, gate):
        label, _, value = text.partition(" — ")
        lines.append(f"**{label}** · {value}" if value else text)
    return lines


def improve_lines() -> list[str]:
    """개선 카드 값 줄 둘 — `**개선** · <저장 낱말>[ · 카드 n] · <탐침 결과|탐침 안잼>` 과
    `**개선 정리** · <마지막 셈|안 돎>`. 메모리 값만(S3 0 — 저장소를 짓지도 않는다). 넘어지면 빈
    목록(진단 줄 하나가 펼침을 막지 않는다)."""
    from capa_simulation.deploy_check import PROBE_NOT_MEASURED
    from capa_simulation.io import improve_cleanup, improve_store

    try:
        parts: list[str] = [improve_store.status_word()]
        cards = improve_store.memory_card_count()
        if cards is not None:
            parts.append(f"카드 {cards}")
        probe = improve_store.probe_result()
        parts.append(f"탐침 {PROBE_NOT_MEASURED}" if probe is None else probe.line())
        tally = improve_cleanup.last_tally()
        cleanup = "안 돎" if tally is None else tally.line()
    except Exception:  # noqa: BLE001 — 진단 값 줄 — 못 지으면 줄 없이 선다
        return []
    return [f"**개선** · {' · '.join(parts)}", f"**개선 정리** · {cleanup}"]


def load_signal() -> Any:
    """`AD-26` 판정(`load_diagnostic.signal_of`) — 동시 세션 칸은 최근 탭 수."""
    from capa_simulation import load_metrics
    from capa_simulation.components import load_diagnostic as load

    return load.signal_of(
        load_metrics.response_view(),
        load_metrics.cpu_view(),
        load_metrics.session_view(recent_tabs()),
    )


def _steps_table(frame: Any) -> dict[str, Any]:
    from capa_simulation.api.admin_diag import _plain_table

    table = _plain_table(frame)
    # 까닭 칸이 잘리지 않게 넓힌다(지금 `step_column_config` 의 px — 단계 150 · 결과 70 · 까닭 690).
    from capa_simulation.components.container_start_check import step_column_config

    widths = {name: column.get("width") for name, column in step_column_config().items()}
    for column in table["columns"]:
        width = widths.get(column["name"])
        if isinstance(width, int):
            column["px"] = width
    return dict(table)


def token_part(*, developer: bool) -> dict[str, Any]:
    """「지금 토큰」 값 줄과 개발자의 「토큰 넣기」 단추 재료."""
    from capa_simulation.components import bdq_token_admin as token
    from capa_simulation.io import bdq_token

    line = token.token_line()
    if not developer:
        return {"line": line_parts(line), "text": line, "button": None}
    blocked = bdq_token.blocked_reason()
    return {
        "line": line_parts(line),
        "text": line,
        "button": {
            "label": token.OPEN_LABEL,
            "help": blocked if blocked is not None else token.OPEN_HELP,
            "disabled": blocked is not None,
            "title": token.DIALOG_TITLE,
            "input": token.INPUT_LABEL,
            "apply": token.APPLY_LABEL,
        },
    }


def section(*, developer: bool) -> dict[str, Any]:
    """펼침 하나의 재료 — 지금 `render_container_start_check` 와 같은 갈래 · 같은 글."""
    from capa_simulation.components import container_start_check as screen
    from capa_simulation.components.diagnostic_copy import diagnostic_text, plain_lines
    from capa_simulation.components.sso_status import sso_start_step
    from capa_simulation.io.container_start_report import read_container_start_report

    if not screen.start_check_alert_possible():
        return {"visible": False}
    report = read_container_start_report()
    if report is None:
        problem = screen._missing_problem()
        if problem is None:
            return {"visible": False}
        title, notice, _ = problem
        return {
            "visible": True,
            "icon": ICON,
            "title": title,
            "verdict": title.split(" · ", 1)[-1],
            "tone": "bad",
            "notice": line_parts(notice),
            "copy": diagnostic_text(title, plain_lines([notice])),
        }
    verdict = screen.start_verdict(report)
    title = f"서버 시작 점검 · {verdict}"
    steps = screen.build_step_table(
        report,
        (
            sso_start_step(),
            *screen.login_rows(report),
            *screen.sync_rows(report),
            *screen.key_expiry_rows(report),
            *screen.live_steps(),
        ),
    )
    facts = [
        *screen.report_fact_lines(report),
        *entry_lines(),
        *memory_lines(),
        *gate_lines(),
        *improve_lines(),
        *load_lines(),
    ]
    token = token_part(developer=developer)
    caption = screen.report_origin_caption(report)
    missing = screen.missing_environment_line(report)
    return {
        "visible": True,
        "icon": ICON,
        "title": title,
        # 목록 줄 둘째 줄 — 제목 끝 판정 · 점(D4-A).
        "verdict": verdict,
        "tone": VERDICT_TONES.get(verdict, "wait"),
        "caption": line_parts(caption),
        "steps": _steps_table(steps),
        "facts": [line_parts(line) for line in facts],
        "token": {key: value for key, value in token.items() if key != "text"},
        "missing": None if missing is None else line_parts(missing),
        "pip": (
            {"label": screen.PIP_TAIL_LABEL, "lines": list(report.pip_tail)}
            if report.pip_tail
            else None
        ),
        "copy": screen.report_text(title, report, steps, [*facts, str(token["text"])]),
    }


def start_check_view(request: Request) -> JSONResponse:
    """GET /admin/start-check — 펼침 재료(보이지 않는 서버는 `visible: false` 만)."""
    from capa_simulation.api import admin_area, admin_walls, read_gate
    from capa_simulation.api.app import envelope, refusal, served_meta

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    data = {
        "blocks": {BLOCK: section(developer=admin_walls.real_developer())},
        "meta": served_meta(),
    }
    return envelope(data)


def deploy_check_now() -> str:
    """이 서버(새 화면 입구)의 「배포 확인」 한 줄 — 펼침의 「한 줄 복사」 와 「전달 묶음」 의 압축
    줄이 함께
    부른다(같은 줄)."""
    from capa_simulation import deploy_check
    from capa_simulation.api import calc_entry, ops_probe_view
    from capa_simulation.api.app import database
    from capa_simulation.api.data_place import sync_panel_applies

    try:
        simulation_db = database()
    except calc_entry.SourceError:
        simulation_db = ""
    return deploy_check.deploy_check_line(
        "react",
        simulation_db=simulation_db,
        sync_managed=sync_panel_applies(),
        probe_routed=ops_probe_view.routed(),
    )


def deploy_check_section() -> dict[str, Any]:
    """「배포 확인」 펼침 재료 — 「서버 시작 점검」 과 같은 보임(`start_check_alert_possible`)."""
    from capa_simulation import deploy_check
    from capa_simulation.components import container_start_check as screen

    if not screen.start_check_alert_possible():
        return {"visible": False}
    return {
        "visible": True,
        "icon": deploy_check.ICON,
        "title": deploy_check.TITLE,
        "line": deploy_check_now(),
    }


def deploy_check_view(request: Request) -> JSONResponse:
    """GET /admin/deploy-check — 「배포 확인」 한 줄(보이지 않는 서버는 `visible: false` 만)."""
    from capa_simulation.api import admin_area, read_gate
    from capa_simulation.api.app import envelope, refusal, served_meta

    if read_gate.refused("admin.area"):
        return refusal(403, "admin_locked", admin_area._admin_only_text())
    data = {"blocks": {DEPLOY_CHECK_BLOCK: deploy_check_section()}, "meta": served_meta()}
    return envelope(data)


def routes() -> list[Route]:
    """`api/app.py` 가 꽂는 창구(통합 몫 — plug_specs)."""
    return [
        Route("/admin/start-check", start_check_view, methods=["GET"]),
        Route("/admin/deploy-check", deploy_check_view, methods=["GET"]),
    ]


def reset() -> None:
    """시험 전용 — 탭 시계를 비운다."""
    TABS.clear()
