# Purpose: C-DEP 새 입구의 기동 차례 — 판정(비밀값 빼기 전) · 기동 · 앱, 멈추면 「점검 중」.

"""C-DEP 새 입구(`capa_server.py` 의 짝 — React 화면 + 새 서버).

시작 스크립트(`scripts/container_start.py`)가 입구 칸 `CAPA_FRONTEND=react` 를 보면 새 서버 진입
스크립트의 C-DEP 갈래(`scripts/run_web_server.py --cdep`)로 넘긴다. 그 갈래가 이 모듈을 차례대로
부른다.

1. **띄울지 판정**(`preflight`) — 비밀값 · 접속 명단을 환경에서 빼기 **전**에 한다(아무것도
   바꾸지 않는다). 통합인증 켜짐 · 막힘 · 꺼짐 + 운영도 띄운다(`host.prepare_host(cdep=True)` —
   시험 빌드 입구만 거절한다; 문지기 묶음이 꽂혔는지는 앱 세우기의 `plug_problem` 이 본다),
   데이터 자리
   (`data_place` — C-DEP 표지가 선 프로세스의 저장소 `data/`, 판정은 `api/data_place.py`), 두 DB
   마이그레이션. 거절(`HostStartError`)이면 진입 스크립트가 결과 파일 `entry` 칸에 까닭을
   남기고(`note_entry` — `start_refused` 와 까닭 코드 `HostStartError.code`) 임시 응답 「점검 중」
   을 쥔다 — 화면이 판정 거절 · DB 마이그레이션 멈춤(코드 `migration:` 머리)을 제목으로 가르고
   코드를 싣는다(`scripts/container_stage.py` `EntryHold`).
2. **기동 차례**(`start_services` — `BOOT_ORDER`, `capa_server.py` 와 같은 차례): start_sso →
   start_bdq_login → start_audit · install_audit_hooks → start_object_sync · install_drive_source.
   실패하면 진입 스크립트가 임시 응답(「점검 중」)을 쥔 채 프로세스를 살려 두고 다시 해 본다.
   기동 차례는 한 번 선 뒤 다시 부르지 않는다 — 다시 해 보기는 앱 세우기만이다(감사 시작 줄 ·
   BDQ 멈춤 표시가 겹치지 않게).

**지금 입구(Streamlit)로 물러서는 길은 없다**(사용자 12-09 지시 「React 로만 구성」 — 실패 시험은
사내 PC 사본에서 한다). 되돌리기는 시작 스크립트의 입구 칸을 걷고 CI/CD 다.
3. **앱**(`build_app` → `host.build_host`) — 통합인증 묶음(`sso_stack` — `api/session_gate.py`
   의 로그인 경로 · 공지 물음 · 문지기)과 무거운 계산 문(`heavy_gate`) · 운영 탐침
   (`ops_probe_view` — 지금 진입 파일과 같은 `ops_probe` 창구 넷 · 상태 검사 감싸개)을 함께 세운다.
4. **준비 끝 표**(`ready_lifespan` → `note_app_ready`) — uvicorn 이 받기 직전, 「앱 응답까지
   n초」 의 끝. 끝날 때는 감사 큐 비우기 타이머를 멈춰 남은 줄을 한 번 더 스풀에 적고 서버 생애
   표지를 「끝남」 으로 고쳐 쓴다(`server_life` — 「도는 중」 은 기동 차례 맨 앞에서 쓴다).

포트 · 임시 응답은 진입 스크립트 몫이다(scripts 폴더의 임시 응답을 이 꾸러미가 들이지 않게). 이
모듈은 Streamlit 을 들이지 않는다 — 머리에서는 표준 라이브러리와 `host` 만 읽고, 기동 함수는 부를
때 불러온다(`capa_server.py` 가 부르는 것과 같은 함수 — 행위자 해석기만 Streamlit 을 들이는
`components/audit_actor` 대신 새 서버 쪽 자리).

**운영 입구는 시험 칸을 읽지 않는다**(`TEST_ONLY_ENVIRONMENT` — 장부 B6): 업무 오늘을 질의로 바꾸는
시험 스위치는 기동 차례 맨 앞에서 환경에서 뺀다.
"""

from __future__ import annotations

import json
import os
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.api.host import (
    DATA_DIR_ENV,
    HostPlan,
    HostStartError,
    build_host,
    prepare_host,
)

if TYPE_CHECKING:
    from starlette.applications import Starlette
    from starlette.middleware import Middleware
    from starlette.routing import BaseRoute

# 결과 파일의 입구 칸 · 까닭 낱말 — 시작 스크립트와 같은 이름(시험이 맞댄다).
ENTRY_CELL: Final = "entry"
REASON_START_REFUSED: Final = "start_refused"
REASON_BOOT_FAILED: Final = "boot_failed"
# 까닭 원문을 칸에 싣는 길이(지금 시작 실패 판 `ORIGINAL_LIMIT` 와 같은 문턱).
DETAIL_LIMIT: Final = 300
# 운영 입구가 읽지 않는 시험 칸 — 업무 오늘을 질의 `today` 로 바꾸는 스위치(`space_editor` ·
# `shortening_view` · `equipment_drafts` 가 읽는다).
TEST_ONLY_ENVIRONMENT: Final = ("CAPA_WEB_TODAY_QUERY",)
# 기동 차례 — `capa_server.py` 의 모듈 수준 차례와 같다(`install_audit_hooks` 는 그 파일의
# `install_audit_actor` 자리 — Streamlit 스크립트 스레드 쿠키 대신 요청마다 신원).
BOOT_ORDER: Final = (
    "start_sso",
    "start_bdq_login",
    "start_audit",
    "install_audit_hooks",
    "start_object_sync",
    "install_drive_source",
)
# 실패해도 다음 단계로 가는 단계(지금 `capa_server.py` 의 각 함수도 예외를 내지 않는 약속이다 —
# 어긋나도 앱은 뜨고 결과 파일에 남는다). 통합인증 기동만은 멈춘다 — 문지기 설정 없이 열지 않는다.
MUST_PASS: Final = ("start_sso",)


@dataclass(frozen=True)
class DataPlace:
    """새 입구가 여는 DB 폴더."""

    folder: Path


def data_place(environ: Mapping[str, str]) -> DataPlace:
    """C-DEP 새 입구의 데이터 자리 — 시작 스크립트가 세운 C-DEP 표지(`CAPA_CDEP_CONTAINER=1`)가 선
    프로세스는 저장소 `data/`(`data_place.entry_data_dir`). 표지가 없으면 `HostStartError` 다 —
    C-DEP 입구는 사본 폴더(`CAPA_WEB_DATA_DIR`)를 받지 않는다(그 길은 시험 빌드 입구
    `run_web_server.py --data-dir`). 그 폴더를 열어도 되는지는 `host.data_paths` 의 판정
    (`data_place.judge_place`)이 본다."""
    from capa_simulation.api.data_place import entry_data_dir
    from capa_simulation.auth.names import ENV_CDEP_CONTAINER

    folder = entry_data_dir(environ)
    if folder is not None:
        return DataPlace(folder)
    raise HostStartError(
        "C-DEP 표지(CAPA_CDEP_CONTAINER)가 없어 새 입구의 데이터 자리를 정하지 못했습니다 — C-DEP"
        " 입구는 시작 스크립트가 띄웁니다"
        f"(사본 폴더 칸 {DATA_DIR_ENV} — 시험 빌드 입구만 받습니다).",
        code=f"missing_setting:{ENV_CDEP_CONTAINER}",
    )


def preflight(
    environ: Mapping[str, str],
    *,
    place: Callable[[Mapping[str, str]], DataPlace] = data_place,
) -> HostPlan:
    """띄울지 판정 — 비밀값 · 명단을 환경에서 빼기 전에 한다(반박 A1). 아무것도 빼지 않는다.
    거절이면 `HostStartError`(까닭 한 줄)."""
    chosen = place(environ)
    return prepare_host(data_dir=chosen.folder, cdep=True)


def install_audit_hooks() -> None:
    """감사 행위자 해석기(요청 칸 신원 + 모듈 창 손님 회차) · local 큐 비우기 타이머를 꽂는다
    (`api/audit_hooks.py` — 기록기가 꺼진 프로세스는 아무것도 하지 않는다). 탭 첫 요청의 세션 줄은
    `host.build_host` 의 미들웨어(`AuditSessionNote`)다."""
    from capa_simulation.api.audit_hooks import install_audit_hooks as install

    install()


def default_calls() -> dict[str, Callable[..., object]]:
    """기동 차례의 실제 함수 — `capa_server.py` 가 부르는 것과 같은 함수(해석기 자리만 새 서버
    쪽)."""
    from capa_simulation.audit.boot import start as start_audit
    from capa_simulation.auth.server import start_sso
    from capa_simulation.extra_process_drive import install_drive_source
    from capa_simulation.io.bdq_login import start_in_app
    from capa_simulation.object_sync_worker import start_object_sync

    return {
        "start_sso": start_sso,
        "start_bdq_login": start_in_app,
        "start_audit": start_audit,
        "install_audit_hooks": install_audit_hooks,
        "start_object_sync": start_object_sync,
        "install_drive_source": install_drive_source,
    }


def start_services(
    calls: Mapping[str, Callable[..., object]] | None = None,
    *,
    environ: Any = None,
) -> list[str]:
    """기동 차례를 `BOOT_ORDER` 대로 부른다 — 실패한 단계 이름을 돌려준다(빈 목록이면 모두 섬).

    통합인증 기동(`MUST_PASS`)이 실패하면 예외를 그대로 올린다. 그 밖은 실패를 적고 다음으로 간다.
    맨 앞에서 서버 생애 표지 · 앱 로거를 세우고(`server_life.begin` — 지금 입구의 모듈 수준 첫
    부름과 같다, 프로세스에 한 번이라 다시 해 보아도 처음 판정을 쥔다) 운영 입구가 읽지 않는 시험
    칸을 환경에서 뺀다."""
    from capa_simulation.server_life import begin as begin_server_life

    begin_server_life()
    env = os.environ if environ is None else environ
    for name in TEST_ONLY_ENVIRONMENT:
        env.pop(name, None)
    table = default_calls() if calls is None else dict(calls)
    failed: list[str] = []
    cfg: object = None
    for name in BOOT_ORDER:
        call = table[name]
        try:
            if name == "start_sso":
                cfg = call()
            elif name == "start_bdq_login":
                call(env)
            elif name == "start_audit":
                call(cfg)
            else:
                call()
        except Exception as error:
            if name in MUST_PASS:
                raise
            print(f"[cdep_entry] 기동 단계 {name} 실패 — {type(error).__name__}", flush=True)
            failed.append(name)
    return failed


def sso_stack() -> tuple[Sequence[BaseRoute], Sequence[Middleware]]:
    """통합인증 묶음 — 로그인 경로 여섯 · 공지 물음(`/capa/notice`)과 문지기(`SessionGate`)
    (`api/session_gate.py` — 지금 진입 파일의 `sso_routes` · `sso_middleware` 짝). 꺼짐에서도 싣는다
    — 문지기는 창구 쓰기의 탭 표지만 보고 나머지는 넘기며, 공지 물음은 지금 앱처럼 답한다."""
    from capa_simulation.api import session_gate

    return session_gate.sso_routes(), session_gate.sso_middleware()


def ready_lifespan(
    inner: Callable[[Any], AbstractAsyncContextManager[None]] | None = None,
) -> Callable[[Any], AbstractAsyncContextManager[None]]:
    """수명 훅 — 안쪽 훅(스레드 풀 상한)을 건 뒤 「앱이 받을 준비를 마친 시각」 을 한 번 남기고,
    받기를 마치고 끝나면 서버 생애 표지를 「끝남」 으로 고쳐 쓴다(`server_life.end` — 예외로 끝나면
    쓰지 않아 다음 시작이 갑자기 끝으로 읽는다)."""

    @asynccontextmanager
    async def lifespan(app: Any) -> AsyncIterator[None]:
        from capa_simulation.api.audit_hooks import stop_drain_timer
        from capa_simulation.io.container_start_report import note_app_ready
        from capa_simulation.server_life import end as end_server_life

        finished = False
        try:
            if inner is None:
                note_app_ready()
                yield
            else:
                async with inner(app):
                    note_app_ready()
                    yield
            finished = True
        finally:
            # 끝 — 감사 큐 비우기 타이머(데몬 스레드)가 남은 줄을 한 번 더 스풀에 적는다.
            stop_drain_timer()
            if finished:
                end_server_life()

    return lifespan


def build_app(
    plan: HostPlan,
    *,
    www: Path | None = None,
    lifespan: Callable[[Any], AbstractAsyncContextManager[None]] | None = None,
) -> Starlette:
    """판정을 지난 값으로 새 서버 앱을 세운다 — 통합인증 묶음 · 무거운 계산 문 · 운영 탐침(지금
    `capa_server.py` 와 같은 창구 넷 · 상태 검사 감싸개 — `ops_probe_view`)과 함께."""
    routes, middleware = sso_stack()
    return build_host(
        plan,
        www,
        require_data_dir=True,
        lifespan=lifespan,
        sso_routes=routes,
        sso_middleware=middleware,
        gate=True,
        probe=True,
    )


def detail_line(error: BaseException) -> str:
    """까닭 한 줄 — 빈칸을 접고 `DETAIL_LIMIT` 자에서 자른다."""
    return " ".join(str(error).split())[:DETAIL_LIMIT]


def note_entry(changes: Mapping[str, object], *, path: Path | None = None) -> None:
    """결과 파일의 `entry` 칸을 고쳐 쓴다 — 시작 스크립트가 남긴 파일이 없으면(개발 · 사내 PC)
    쓰지 않는다. 진단 값이라 실패가 기동을 막지 않는다."""
    from capa_simulation.io.container_start_report import report_path

    target = report_path() if path is None else path
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if not isinstance(payload, dict):
        return
    cell = payload.get(ENTRY_CELL)
    merged = {**(cell if isinstance(cell, dict) else {}), **changes}
    payload[ENTRY_CELL] = merged
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        temporary.write_text(text, encoding="utf-8", errors="replace")
        os.replace(temporary, target)
    except OSError:
        return
