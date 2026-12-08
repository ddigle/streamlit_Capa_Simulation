# Purpose: C-DEP 새 입구의 기동 차례 — 띄울지 판정(비밀값을 빼기 전) · 물러설 줄 · 기동 · 앱.

"""C-DEP 새 입구(`capa_server.py` 의 짝 — React 화면 + 새 서버).

시작 스크립트(`scripts/container_start.py`)가 입구 칸 `CAPA_FRONTEND=react` 를 보면 새 서버 진입
스크립트의 C-DEP 갈래(`scripts/run_web_server.py --cdep`)로 넘긴다. 그 갈래가 이 모듈을 차례대로
부른다.

1. **띄울지 판정**(`preflight`) — 비밀값 · 접속 명단을 환경에서 빼기 **전**에 한다(반박 A1).
   통합인증 · 운영 설정 거절(`host.prepare_host` 의 `_check_startable`), 데이터 자리
   (`data_place` — S3 동기화 갈래의 판정을 꽂는 자리), 두 DB 마이그레이션. 거절
   (`HostStartError`)이면 진입 스크립트가 처음 받은 환경 그대로 지금 입구(`fallback_command`)로
   갈아 끼우고 결과 파일 `entry` 칸에 남긴다(`note_entry`) — 지금 입구가 받는 값은 시작 스크립트가
   넘긴 것과 같다.
2. **기동 차례**(`start_services` — `BOOT_ORDER`, `capa_server.py` 와 같은 차례): start_sso →
   start_bdq_login → start_audit · install_audit_hooks → start_object_sync · install_drive_source.
   **이 뒤로는 물러서지 않는다** — 비밀값이 환경에서 빠져 지금 입구가 통합인증 막힘으로 뜬다.
   실패하면 진입 스크립트가 임시 응답(「점검 중」)을 쥔 채 프로세스를 살려 둔다.
3. **앱**(`build_app` → `host.build_host`) — 통합인증 묶음 자리(`sso_stack` — 신원 갈래를 꽂는
   자리).
4. **준비 끝 표**(`ready_lifespan` → `note_app_ready`) — uvicorn 이 받기 직전, 「앱 응답까지
   n초」 의 끝.

포트 · 임시 응답 · 물러서기 exec 는 진입 스크립트 몫이다(scripts 폴더의 임시 응답을 이 꾸러미가
들이지 않게). 이 모듈은 Streamlit 을 들이지 않는다 — 머리에서는 표준 라이브러리와 `host` 만 읽고,
기동 함수는 부를 때 불러온다(`capa_server.py` 가 부르는 것과 같은 함수 — 행위자 해석기만
Streamlit 을 들이는 `components/audit_actor` 대신 새 서버 쪽 자리).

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

# 물러설 줄 — 시작 스크립트의 지금 입구(`container_start.app_command`)와 같다(시험이 맞댄다).
FALLBACK_COMMAND_HEAD: Final = ("streamlit", "run", "capa_server.py", "--server.port")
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


def fallback_command(port: str) -> list[str]:
    """지금 입구 줄 — 띄울지 판정이 거절하면 진입 스크립트가 이 줄로 갈아 끼운다."""
    return [*FALLBACK_COMMAND_HEAD, port]


@dataclass(frozen=True)
class DataPlace:
    """새 입구가 여는 DB 폴더 — `app_data_ok` 는 저장소 `data/` 를 받는다는 판정(조건을 본
    뒤에만)."""

    folder: Path
    app_data_ok: bool = False


def data_place(environ: Mapping[str, str]) -> DataPlace:
    """C-DEP 새 입구의 데이터 자리 — **S3 동기화 갈래의 판정(`api/data_place.py`)을 꽂는 자리.**

    그 판정이 서기 전에는 시험 빌드와 같은 규칙만 받는다 — 사본 폴더(`CAPA_WEB_DATA_DIR`)가 있으면
    그것, 없으면 `HostStartError`(진입 스크립트가 지금 입구로 물러선다). 저장소 `data/` 는 받지
    않는다(`app_data_ok=False` — `host.data_paths` 가 거절)."""
    folder = environ.get(DATA_DIR_ENV, "").strip()
    if folder:
        return DataPlace(Path(folder))
    raise HostStartError(
        "C-DEP 새 입구의 데이터 자리 판정이 아직 서지 않았습니다 — 지금 화면으로 띄웁니다"
        f"(사본 폴더 {DATA_DIR_ENV} 도 없음)."
    )


def preflight(
    environ: Mapping[str, str],
    *,
    place: Callable[[Mapping[str, str]], DataPlace] = data_place,
) -> HostPlan:
    """띄울지 판정 — 비밀값 · 명단을 환경에서 빼기 전에 한다(반박 A1). 아무것도 빼지 않는다.
    거절이면 `HostStartError`(까닭 한 줄)."""
    chosen = place(environ)
    return prepare_host(data_dir=chosen.folder, app_data_ok=chosen.app_data_ok)


def install_audit_hooks() -> None:
    """감사 행위자 해석기 · 탭 첫 요청 기록을 꽂는 자리 — **감사 갈래의 `api/audit_hooks.py` 를
    꽂는다.** 그때까지는 아무것도 하지 않는다(통합인증 꺼짐 기동에서는 지금도 기록기가 서지
    않는다)."""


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
    맨 앞에서 운영 입구가 읽지 않는 시험 칸을 환경에서 뺀다."""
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
    """통합인증 묶음(경로 · 문지기) — **신원 갈래의 `api/session_gate.py` 를 꽂는 자리.** 그때까지는
    비어 있다(띄울지 판정이 통합인증 꺼짐만 받으므로 시험 빌드 꼴 그대로다)."""
    return (), ()


def ready_lifespan(
    inner: Callable[[Any], AbstractAsyncContextManager[None]] | None = None,
) -> Callable[[Any], AbstractAsyncContextManager[None]]:
    """수명 훅 — 안쪽 훅(스레드 풀 상한)을 건 뒤 「앱이 받을 준비를 마친 시각」 을 한 번 남긴다."""

    @asynccontextmanager
    async def lifespan(app: Any) -> AsyncIterator[None]:
        from capa_simulation.io.container_start_report import note_app_ready

        if inner is None:
            note_app_ready()
            yield
            return
        async with inner(app):
            note_app_ready()
            yield

    return lifespan


def build_app(
    plan: HostPlan,
    *,
    www: Path | None = None,
    lifespan: Callable[[Any], AbstractAsyncContextManager[None]] | None = None,
) -> Starlette:
    """판정을 지난 값으로 새 서버 앱을 세운다 — 통합인증 묶음 자리와 함께."""
    routes, middleware = sso_stack()
    return build_host(
        plan,
        www,
        require_data_dir=True,
        lifespan=lifespan,
        sso_routes=routes,
        sso_middleware=middleware,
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
