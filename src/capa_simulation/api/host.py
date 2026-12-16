# Purpose: 새 서버 앱을 세운다 — 상태 검사 · 창구 · 결과물 내주기 · 신원 칸 · 기동 확인.

"""새 서버의 집(Streamlit 없는 Starlette 앱 하나 — 「집 A」).

경로 표(새 화면 주소는 지금 주소를 뿌리에서 그대로 쓴다 — `screen_links`):

- `/_stcore/health` GET · HEAD — 200 `ok`. 「살아 있음」 만 답한다(DB · 동기화 상태를 섞지 않는다).
  이름은 Streamlit 것이지만 C-DEP 상태 검사 · 시작 임시 화면 · 화면 확인 도구가 이 주소를 묻는다.
- `/_stcore/script-health-check` GET · HEAD — 위와 같은 200 `ok`. 지금 앱(스크립트 상태 검사 꺼짐)은
  이 주소를 모르는 화면 주소로 보아 200 을 낸다 — C-DEP 상태 검사가 이 주소를 물어도 입구 칸을 넣은
  뒤 같은 코드가 나게 둔다(그 밖의 `/_stcore/…` 는 그대로 404).
- `/api/v1/community/…` — 커뮤니티 허브(`api.community` — http 여섯 · websocket 하나). 창구 묶음
  앞에 두고 창구 공통 머리로만 감싼다 — 창구 묶음 안 감싸개(편집본 수명 · 설비 쌍 · 무거운 계산
  문)를 지나지 않고, 묶음이 websocket 을 받기 전에 닫지 않게. 세울 때 결과물 이름표의 게임 문서
  파일 이름을 한 번 읽어 허브의 판 표지로 넘긴다(`village_build`).
- `/api/v1/…` — 창구(`api.app`). 그 밖의 `/api/…` 도 JSON 404.
- `/assets/…` — 빌드 결과물의 지문 이름 파일. 1년 캐시, 없으면 진짜 404.
- `/app/static/…` — 저장소 `static/`(글꼴 · 가이드 예시판 — 지금 주소 그대로).
- 그 밖의 GET(점 없는 화면 주소) — `index.html`(`no-cache`). 라우터가 주소를 푼다.
- 짝 없는 websocket(바꾸는 날 열려 있던 옛 Streamlit 탭이 다시 붙는 `/_stcore/stream` 등) — 받고
  곧바로 닫는다(`close_stale_socket` — close 코드 1012 「서버 바뀜, 다시 붙어도 됨」). 오류 · 로그
  traceback 없이 닫히고, 그 탭을 새로 읽으면 점 없는 주소라 새 화면(`index.html`)이 선다.

**화면 껍데기로 떨어지지 않는 앞머리**(`NO_FALLBACK_PREFIXES`)는 시험이 못박는다 — Streamlit 이
모르는 GET 에 `index.html` 200 을 내서 생긴 혼선을 되풀이하지 않는다. `/.vite/`(이름표 · 라이선스
전문)는 웹에 내지 않는다 — 점 조각으로 돌아온 주소도 고른 파일로 가른다.

**기동 확인**(연결을 받기 전 — `prepare_host` · `build_host` 안):

1. **시험 빌드 입구**(`create_host` — 진입 스크립트 · 지문 · 시험)는 통합인증이 **꺼짐**이고 **운영
   설정**(`APP_ENV`)이 아닐 때만 띄운다 — 문지기 묶음을 받지 않으므로 켜짐이면 모두 「신원 없음 →
   열람」, 꺼짐 + 운영이면 모두 관리자 판정에 문지기도 없다. **C-DEP 입구**
   (`cdep_entry.preflight` 만 `cdep=True` 를 넘긴다)는 지금 `capa_server.py` 처럼 켜짐 · 막힘 ·
   꺼짐 + 운영을 모두 띄운다 — 문지기 · 로그인 경로 묶음(`session_gate`)이 꽂혀야 하고(`build_host`
   의 `plug_problem`), 문지기가 검증한 신원을 요청 칸에 넘긴다(`identity_gate` — 등급 판정은 그
   칸을 읽는다).
2. DB 폴더를 받았으면 **두 DB 마이그레이션**을 건다(`migrate_databases`) — 지금 앱은 저장소를 처음
   열 때(첫 접속 회차 · 설비 화면)다. 실패하면 띄우지 않고 지금 앱 시작 실패 판의 경고 한 줄을
   까닭으로
   낸다. 첫 시나리오 올리기(빈 저장소의 내장 시드 · 공식버전)는 여기서 하지 않는다 — 화면이 처음
   물을 때
   계산 입구가 한 번 한다(`calc_entry`).
3. 등급 판정기를 꽂고 꽂혔는지 단언한다(`request_context.install_api_judge`).

**기동 때(이벤트 루프 — `lifespan`)**: 부르는 쪽이 준 수명 훅을 건다. 진입 스크립트
(`scripts/run_web_server.py`)는 그 훅으로 스레드 풀 상한(anyio 기본 limiter — Starlette 동기
처리기 · `run_in_threadpool` 이 함께 쓴다)을 지금 Streamlit 앱 서버 값 하나로 정한다 — 모듈 창
손님이 처음 뜰 때 세우는 값과 같아, 코어 창구의 동시 처리 폭이 「누가 모듈 창을 열었는가」 에 기대지
않는다(코어는 anyio 를 직접 들이지 않는다 — 직접 의존이 아님).

**기동 차례는 입구가 정한다.** 시험 빌드 입구(`scripts/run_web_server.py` · 지문 입구)는 통합인증
꺼짐 · 합성 표본으로 돌아 통합인증 · BigDataQuery · 감사 · 버킷 동기화를 세우지 않는다. C-DEP 새
입구(`cdep_entry` — `capa_server.py` 의 짝)는 그 기동 차례를 `capa_server.py` 와 같게
세우고(판정 `prepare_host` → 기동 차례 → 앱 세우기 `build_host`), 통합인증 묶음(`session_gate`)을
`build_host` 에 넘긴다. 어느 입구도 아직 세우지 않는 것은 `DEFERRED_STARTUP` 에 적어 둔다.

미들웨어 차례(바깥 → 안): 본문 상한(`BodyLimit` — 지금 앱과 같은 200MB) → 압축 → 통합인증
문지기(`session_gate.SessionGate` — C-DEP 입구가 넘길 때만) → 창구 쓰기 표지(`session_gate.
WriteMarkGate` — 늘) → 신원 칸 → 탭 첫 요청 감사 줄(`AuditSessionNote`) → 창구 요청 부하
재기(`RequestLoad`). 창구(`/api`)는 그 안에서 무거운 계산
문(`heavy_gate` — 진입 스크립트가 고를 때만)을 지난다.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import BaseRoute, Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocket

from capa_simulation import settings
from capa_simulation.api import community, heavy_gate, session_gate
from capa_simulation.api.app import (
    ALL_METHODS,
    API_HEADERS,
    API_PREFIX,
    ApiHeaders,
    api_app,
    remember_data_dir,
    remember_input,
)
from capa_simulation.api.audit_hooks import AuditSessionNote
from capa_simulation.api.data_place import DIVERGED_REFUSAL, judge_place
from capa_simulation.api.identity_gate import RequestIdentityGate
from capa_simulation.api.start_check_view import RequestLoad
from capa_simulation.auth import grades, request_context, runtime
from capa_simulation.auth.config import SsoMode

HEALTH_PATH: Final = "/_stcore/health"
# 상태 검사가 물을 수 있는 Streamlit 주소 하나 더 — 지금 앱이 200 을 내므로 같은 `ok` 로 답한다.
SCRIPT_HEALTH_PATH: Final = "/_stcore/script-health-check"
_LOGGER = logging.getLogger(__name__)
# 화면 껍데기(`index.html`)로 떨어지지 않는 앞머리 — 없는 파일 · 경로는 진짜 404 다.
NO_FALLBACK_PREFIXES: Final = (
    "/_stcore/",
    "/auth/",
    "/capa/",
    "/api/",
    "/app/static/",
    "/assets/",
    "/.vite/",
    "/m/",
)
# 웹에 내지 않는 결과물 폴더(이름표 · 라이선스 전문) — 고른 파일이 그 아래면 404(`ScreenFiles`).
HIDDEN_DIR: Final = ".vite"
DEFAULT_WWW: Final = settings.PROJECT_ROOT / "frontend" / "release"
# 게임 문서 입구(Vite 둘째 입구 — 결과물 이름표의 열쇠)와 그 파일 이름 꼴.
VILLAGE_ENTRY: Final = "village.html"
_BUILD_NAME: Final = re.compile(r"[A-Za-z0-9._-]{1,128}")
# 짝 없는 websocket 을 닫는 코드 — 1012 Service Restart(서버가 바뀌었고 다시 붙어도 됨). 까닭 글은
# 브라우저 개발 도구에만 보인다(125 바이트 아래 ASCII).
STALE_SOCKET_CLOSE: Final = 1012
STALE_SOCKET_REASON: Final = "capa: server changed - reload the page"
STATIC_DIR: Final = settings.PROJECT_ROOT / "static"
ASSET_CACHE: Final = "public, max-age=31536000, immutable"
GZIP_MINIMUM_BYTES: Final = 500
# 요청 본문 전체 상한 — 지금 앱(Streamlit `server.maxUploadSize = 200` MB,
# `.streamlit/config.toml`)과 같은 값. Starlette 에는 전체 상한이 없어 `request.body()` 가 본문을
# 통째로 메모리에 읽는다 — 먼저 `Content-Length` 를 보고, 흘려 읽으며 세어 넘으면 413 이다
# (`BodyLimit`).
MAX_REQUEST_BYTES: Final = 200 * 1024 * 1024
TOO_LARGE_TEXT: Final = "요청이 너무 큽니다 — 200MB 를 넘는 파일은 올릴 수 없습니다."
MISSING_BUILD_TEXT: Final = (
    "새 화면 결과물이 없습니다 — frontend 에서 npm run build 뒤 다시 띄웁니다."
)
# 지금 진입점(`capa_server.py`) · 첫 접속 회차가 하는 일 가운데 이 판이 세우지 않는 것.
DEFERRED_STARTUP: Final[Mapping[str, str]] = {
    "공식버전 부트스트랩": "화면이 처음 물을 때(첫 계산 요청) 계산 입구가 한 번(`calc_entry`)",
    "자동 갱신 예약": (
        "첫 계산 요청 · 「자동 갱신」 탭 값 때(api/auto_update_boot — 지금 회차 흉내, "
        "서버 시작 때는 Q16 답 뒤)"
    ),
    "심장박동": "managed 서버 몫 — 서버 안 타이머로 옮길 때(감사 큐 비우기는 `audit_hooks` 타이머)",
}


# 새 서버가 여는 DB 폴더(그 안 `capa_simulation.duckdb` · `equipment_availability.duckdb`)를 주는
# 환경 변수 — 지금 앱은 DB 자리가 저장소 `data/` 로 못박혀 있다(`settings.py`). 시험 빌드 · 지문
# 대조가 합성 사본을 열게 한다.
DATA_DIR_ENV: Final = "CAPA_WEB_DATA_DIR"
SIMULATION_DB_NAME: Final = "capa_simulation.duckdb"
EQUIPMENT_DB_NAME: Final = "equipment_availability.duckdb"


# 시작 때 마이그레이션이 멈춘 까닭 한 줄 — 지금 앱 시작 실패 판(`components/boot_stop.py` 의
# `HELD_LINE` ·
# `UPDATE_LINE`)과 같은 글이다(시험이 맞댄다). 그 판은 Streamlit 을 들이므로 여기서 부르지 않는다.
START_LOCKED_LINE: Final = "지금은 데이터를 열 수 없습니다 — 개발자에게 알려 주세요"
START_UPDATE_LINE: Final = "앱 업데이트를 마치지 못했습니다 — 개발자가 고칠 때까지 열 수 없습니다"
# 까닭 뒤에 붙이는 원문 길이(지금 판 `ORIGINAL_LIMIT` 와 같음).
START_ORIGINAL_LIMIT: Final = 300
# 판 올리기 실패 글 끝(`…: <파일 이름>` — `_migration_core`)의 마이그레이션 파일 번호.
_MIGRATION_FILE: Final = re.compile(r":\s*(\d{1,6})_[^\s/\\]*\.sql\s*$")


class HostStartError(RuntimeError):
    """새 서버를 띄우지 않는다 — 까닭은 사람이 읽는 한 줄.

    `code` 는 값 · 경로 · 비밀값이 없는 까닭 코드다(`missing_setting:<칸 이름>` ·
    `migration:<DB>-<번호>` · `data_place:<갈래>` 꼴 — C-DEP 새 입구가 「점검 중」 화면 · 결과 파일
    `entry` 칸에 싣는다). 모르면 빈 글이다."""

    def __init__(self, message: str, *, code: str = "") -> None:
        super().__init__(message)
        self.code = code


def data_paths(folder: Path) -> tuple[Path, Path]:
    """그 폴더의 두 DB 자리(시뮬레이션, 설비) — 지금 앱의 `data/` 이거나 시뮬레이션 DB 가 없으면
    `HostStartError`. 아무것도 바꾸지 않는다.

    C-DEP 입구 표지(`data_place.judge_place`)가 선 프로세스만 저장소 `data/` 를 받는다(DB 파일이
    없어도 — 서버 시작의 마이그레이션이 만든다) — 그 컨테이너에는 앱이 하나뿐이라 그 자리가 정본
    자리다. 표지가 서면 `data/` 밖 폴더는 거절한다. 표지가 없으면(개발 PC · 시험 빌드 · 지문) 지금
    거절 두 글 그대로다."""
    resolved = folder.expanduser().resolve()
    place = judge_place(resolved)
    if place.refusal is not None:
        side = "diverged" if place.refusal == DIVERGED_REFUSAL else "outside"
        raise HostStartError(place.refusal, code=f"data_place:{side}")
    if place.paths is not None:
        return place.paths
    if resolved == settings.DATA_DIR.expanduser().resolve():
        # 결정 1 — 두 앱을 따로 띄워 같은 DB 를 함께 쓰는 길은 버렸다. 지금 앱이 쥔 DuckDB 와
        # 부딪히거나 기동 때 마이그레이션 · 첫 계산 요청의 내장 시드가 사람의 DB 에 쓴다.
        raise HostStartError(
            f"지금 앱과 같은 DB 폴더({resolved})로는 띄우지 않습니다 — 시험 빌드는 사본 폴더를"
            " --data-dir(또는 CAPA_WEB_DATA_DIR)로 줍니다."
        )
    if not (resolved / SIMULATION_DB_NAME).is_file():
        raise HostStartError(
            f"DB 폴더에 시뮬레이션 DB 파일이 없습니다(찾은 이름 {SIMULATION_DB_NAME}): {resolved}"
        )
    return resolved / SIMULATION_DB_NAME, resolved / EQUIPMENT_DB_NAME


def use_data_dir(folder: Path) -> None:
    """두 DB 자리를 그 폴더로 바꾼다 — 계산 입구는 부를 때의 `settings.DUCKDB_PATH` 를 읽는다.

    `from capa_simulation.settings import DUCKDB_PATH` 꼴로 import 때 값을 붙드는 화면 쪽 모듈이
    있어(`spike.md` 5-5), 새 서버 창구는 DB 경로를 드러내 넘기는 함수만 부른다.
    """
    simulation, equipment = data_paths(folder)
    settings.DUCKDB_PATH = simulation
    settings.EQUIPMENT_DUCKDB_PATH = equipment
    remember_data_dir(simulation.parent)


def _migration_stop_line(exc: BaseException) -> str:
    """마이그레이션 실패 → 경고 한 줄. 판 올리기 실패(`MigrationFailed`)는 다시 해도 같아 「앱
    업데이트를
    마치지 못했습니다」, 그 밖(다른 프로세스가 쥔 잠김 · 열기 · 쓰기 실패)은 「지금은 데이터를 열 수
    없습니다」 다 — 지금 판의 갈래와 같은 글(시작 거절에는 「다시 시도」 가 없어 까닭 낱말은 원문이
    말한다)."""
    from capa_simulation.persistence._migration_core import MigrationFailed

    return START_UPDATE_LINE if isinstance(exc, MigrationFailed) else START_LOCKED_LINE


def migration_code(database: str, error: BaseException) -> str:
    """마이그레이션 멈춤의 까닭 코드(값 · 경로 없음) — 판 올리기 실패는 `migration:<DB>-<번호>`
    (파일 번호를 못 읽으면 번호 없이), 이미 적용된 파일이 바뀜은 끝에 `-changed`, 그 밖(잠김 ·
    열기 · 쓰기 실패)은 `migration:<DB>-<예외 종류>`. `database` 는 `simulation` · `equipment`."""
    from capa_simulation.persistence._migration_core import MigrationChanged, MigrationFailed

    if isinstance(error, MigrationFailed):
        found = _MIGRATION_FILE.search(str(error))
        number = f"-{found.group(1)}" if found else ""
        changed = "-changed" if isinstance(error, MigrationChanged) else ""
        return f"migration:{database}{number}{changed}"
    return f"migration:{database}-{type(error).__name__}"


def migrate_databases(simulation: Path, equipment: Path) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """두 DB 의 마이그레이션을 서버 시작 때 한 번 건다 — 적용한 번호(시뮬레이션, 설비)를 돌려준다.

    지금 앱과 같은 저장소 함수(`initialize()`)를 그대로 부른다. 뒤 요청이 여는 캐시 저장소
    (`persistence.cache.get_scenario_repository` 등)가 다시 불러도 적용할 것이 없다. 공용 표시순서
    첫 판은
    마이그레이션이 아니라 그 캐시 저장소가 처음 설 때 그대로 쓴다. 설비 DB 파일이 없으면 지금 앱이
    설비
    화면을 처음 열 때처럼 새로 만든다. 앱 자신의 쓰기라 사람 등급으로 막지 않는다(`as_system`).
    실패하면 `HostStartError`(띄우지 않음 — 까닭은 지금 앱 시작 실패 판의 경고 한 줄 + 원문).
    """
    from capa_simulation.audit.recorder import as_system
    from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
    from capa_simulation.persistence.repository import DuckDBScenarioRepository

    database = "simulation"
    try:
        with as_system("system:app"):
            applied_simulation = DuckDBScenarioRepository(simulation).initialize()
            database = "equipment"
            applied_equipment = DuckDBEquipmentRepository(equipment).initialize()
    except Exception as error:  # 어떤 실패든 사람이 읽는 한 줄로 바꿔 띄우지 않는다
        from capa_simulation.persistence._migration_core import MigrationFailed

        # 원문은 판 올리기 실패가 감싼 DuckDB 오류면 그것(지금 판 `boot_stop._source` 와 같은 고름).
        cause = error.__cause__
        source = cause if isinstance(error, MigrationFailed) and cause is not None else error
        original = " ".join(str(source).split())[:START_ORIGINAL_LIMIT]
        kind = type(source).__name__
        raise HostStartError(
            f"두 DB 마이그레이션에서 멈춰 새 서버를 띄우지 않습니다 — {_migration_stop_line(error)}"
            f"({kind}: {original})",
            code=migration_code(database, error),
        ) from error
    return applied_simulation, applied_equipment


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def database_identity(sim: Path, eq: Path) -> str | None:
    """두 DB 파일의 바이트 정체 — 지문 도구의 입력 정체(`fp_service.input_identity`)와 같은 셈
    (각 sha256 을 `+` 로 이어 다시 sha256 앞 16자). 파일이 없으면 None."""
    if not sim.is_file() or not eq.is_file():
        return None
    joined = "+".join([_file_sha256(sim), _file_sha256(eq)])
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]


def _no_fallback(path: str) -> bool:
    return any(
        path == prefix.rstrip("/") or path.startswith(prefix) for prefix in NO_FALLBACK_PREFIXES
    )


async def close_stale_socket(scope: Scope, receive: Receive, send: Send) -> None:
    """짝 없는 websocket 을 받고 곧바로 닫는다(모듈 설명 경로 표) — 파일 내주기(`StaticFiles`)는
    http 만 받아 그대로 두면 단언 오류로 넘어지고 uvicorn 로그에 traceback 이 쌓인다. 수락 전 닫기
    (핸드셰이크 403)는 close 코드가 브라우저에 닿지 않아 받은 뒤 닫는다."""
    socket = WebSocket(scope, receive, send)
    await socket.accept()
    await socket.close(code=STALE_SOCKET_CLOSE, reason=STALE_SOCKET_REASON)


class ScreenFiles(StaticFiles):
    """빌드 결과물 내주기 — 점 없는 화면 주소는 `index.html`, 지문 자산은 오래 캐시. 뿌리 마운트라
    짝 없는 websocket 도 여기로 온다(`close_stale_socket`).

    `.vite/` 막음은 날 주소가 아니라 고른 실제 파일로 판단한다(`lookup_path`) — 점 조각
    (`/assets/../.vite/…` · `/./.vite/…` · `%2e%2e`) · 겹친 빗금 · Windows 대소문자로 돌아와도
    `www/.vite` 아래면 없는 파일이다. 캐시 머리도 정리된 경로(`path`)로 가른다."""

    def __init__(self, directory: Path) -> None:
        super().__init__(directory=directory, html=True, check_dir=False)
        self.root = directory

    def lookup_path(self, path: str) -> tuple[str, os.stat_result | None]:
        full_path, found = super().lookup_path(path)
        if found is None:
            return full_path, found
        hidden = os.path.normcase(os.path.realpath(self.root / HIDDEN_DIR))
        chosen = os.path.normcase(full_path)
        if chosen == hidden or chosen.startswith(hidden + os.sep):
            return "", None
        return full_path, found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket":
            await close_stale_socket(scope, receive, send)
            return
        if not (self.root / "index.html").is_file():
            response: Response = PlainTextResponse(MISSING_BUILD_TEXT, status_code=503)
            await response(scope, receive, send)
            return
        await super().__call__(scope, receive, send)

    async def get_response(self, path: str, scope: Scope) -> Response:
        request_path = str(scope["path"])
        parts = PurePosixPath(path.replace("\\", "/")).parts
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            response = PlainTextResponse("Not Found", status_code=404)
        last = parts[-1] if parts and parts[-1] != "." else ""
        shell = response.status_code == 404 and not _no_fallback(request_path) and "." not in last
        if shell:
            response = await super().get_response("index.html", scope)
        if response.status_code == 200:
            # 1년 캐시는 고른 파일이 진짜 `assets/` 파일일 때만 — 떨어진 화면 껍데기는 늘 no-cache.
            immutable = not shell and len(parts) > 1 and parts[0] == "assets"
            response.headers["Cache-Control"] = ASSET_CACHE if immutable else "no-cache"
        return response


def village_build(www: Path) -> str | None:
    """결과물 이름표(`.vite/manifest.json`)에 적힌 게임 문서 입구 파일 이름 — 이름표가 없거나
    꼴이 다르면 None(개발 · 이름표 없는 시험 결과물). 허브가 새 판 알림 표지로 손님에게 싣는다."""
    try:
        manifest = json.loads((www / HIDDEN_DIR / "manifest.json").read_text(encoding="utf-8"))
        file = manifest[VILLAGE_ENTRY]["file"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    name = PurePosixPath(file).name if isinstance(file, str) else ""
    return name if _BUILD_NAME.fullmatch(name) else None


async def health(request: Request) -> Response:
    """「살아 있음」 만 답한다(머리 `X-Capa-Stage` 없음 — 시작 임시 화면이 이것으로 앱을 가른다).

    메모리만 보므로 이벤트 루프에서 바로 답한다 — 스레드 풀이 긴 요청으로 찼어도 상태 검사가 밀리지
    않게(`async def` 는 메모리만 보는 처리기에만).
    """
    return PlainTextResponse("ok")


async def api_not_found(request: Request) -> JSONResponse:
    return JSONResponse(
        {"data": None, "alerts": [], "versions": {}, "error": "not_found"}, status_code=404
    )


async def plain_not_found(request: Request) -> Response:
    return PlainTextResponse("Not Found", status_code=404)


async def module_host_config(request: Request) -> JSONResponse:
    """손님 host-config — 이 요청의 출처 하나만 부모 메시지를 보내게 좁힌다(`module_window`)."""
    from capa_simulation.module_window import host_config

    response = JSONResponse(host_config(f"{request.url.scheme}://{request.url.netloc}"))
    response.headers["Cache-Control"] = "no-cache"
    return response


def module_window_routes() -> list[BaseRoute]:
    """모듈 창 경로 셋 — host-config 덮개 · 글꼴(`/m/app/static`) · 손님(`/m`). 손님 앞에 둔다.
    손님 붙임 자리(`module_window.Guest`)는 첫 요청 때 Streamlit 을 들인다."""
    from capa_simulation.module_window import PREFIX, Guest

    routes: list[BaseRoute] = [
        Route(f"{PREFIX}/_stcore/host-config", module_host_config, methods=["GET"])
    ]
    if STATIC_DIR.is_dir():
        routes.append(Mount(f"{PREFIX}/app/static", app=StaticFiles(directory=STATIC_DIR)))
    routes.append(Mount(PREFIX, app=Guest()))
    return routes


def _check_startable(*, cdep: bool = False) -> None:
    """띄울지 판정의 통합인증 · 운영 설정 몫. C-DEP 입구(`cdep`)는 거절하지 않는다 — 켜짐 · 막힘은
    문지기 묶음이 지키고(`build_host` 의 `session_gate.plug_problem` — 없으면 띄우지 않는다),
    꺼짐 + 운영은 지금 앱처럼 띄워 Admin 이 AD-02 를 낸다."""
    if cdep:
        return
    cfg = runtime.config()
    if cfg.mode is not SsoMode.OFF:
        raise HostStartError(
            f"통합인증이 {cfg.mode.value} 인 설정에서는 새 서버 시험 빌드를 띄우지 않습니다 — "
            "문지기 신원 넘기기 전이라 등급 판정이 서지 않습니다(CAPA_SSO=off 로 띄웁니다)."
        )
    if cfg.operational:
        # 통합인증 꺼짐 + 운영(APP_ENV)이면 모두 관리자 판정에 문지기도 없다(지금 앱 AD-02 와 같은
        # 뜻) — 시험 빌드는 신원 넘기기 본판 전까지 운영 설정으로 띄우지 않는다.
        raise HostStartError(
            "운영 설정(APP_ENV)에서는 새 서버 시험 빌드를 띄우지 않습니다 — 통합인증 꺼짐이라 모두 "
            f"{grades.GRADE_LABELS[grades.MANAGER]} 등급으로 판정되고 문지기가 없습니다"
            "(개발 설정으로 띄웁니다)."
        )


class BodyTooLarge(Exception):
    """흘려 읽던 본문이 상한을 넘었다 — `BodyLimit` 가 413 으로 바꾼다(창구 봉투 500 이 아니다)."""


class BodyLimit:
    """요청 본문 전체 상한(순수 ASGI — 압축보다 바깥, 모든 경로).

    `Content-Length` 가 상한을 넘으면 본문을 읽지 않고 413 이다. 머리가 없거나 거짓이면 앱이 읽는
    만큼 세어 넘는 순간 `BodyTooLarge` 를 올리고, 응답을 열기 전이면 413 으로 바꾼다(창구는 JSON
    봉투 `too_large`, 그 밖은 글 한 줄). 안쪽 Starlette 의 오류 미들웨어가 평문 500 을 먼저 보내고
    다시 던지므로 500 응답은 붙들었다가, 상한 넘침이 따라오면 버린다(`UnhandledGate` 와 같은 꼴). 그
    밖의 응답을 이미 열었으면 그대로 올린다(연결이 끊긴다)."""

    def __init__(self, app: ASGIApp, limit: int = MAX_REQUEST_BYTES) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = _content_length(scope)
        if declared is not None and declared > self.limit:
            await _too_large(scope)(scope, receive, send)
            return
        seen = 0
        started = False
        held: list[Message] = []

        async def counted() -> Message:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > self.limit:
                    raise BodyTooLarge
            return message

        async def watch(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start" and message.get("status") == 500:
                held.append(message)
                return
            if held:
                held.append(message)
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counted, watch)
        except BodyTooLarge:
            if started:
                raise
            await _too_large(scope)(scope, receive, send)
            return
        except BaseException:
            for message in held:
                await send(message)
            raise
        for message in held:
            await send(message)


def _content_length(scope: Scope) -> int | None:
    for key, value in scope.get("headers", []):
        if bytes(key).lower() == b"content-length":
            try:
                return int(bytes(value).decode("latin-1").strip())
            except ValueError:
                return None
    return None


def _too_large(scope: Scope) -> Response:
    """413 — 창구는 거절 봉투(`too_large` · 글)에 창구 공통 머리를 단다. 화면은 머리 없는 답을
    「서버가 바뀌었다」 로 읽으므로(`frontend/src/api/client.ts`) 머리가 있어야 거절 글을 그린다."""
    path = str(scope.get("path", ""))
    if path == "/api" or path.startswith("/api/"):
        body: dict[str, object] = {
            "data": None,
            "alerts": [],
            "versions": {},
            "error": "too_large",
            "message": TOO_LARGE_TEXT,
        }
        response = JSONResponse(body, status_code=413)
        for raw_name, raw_value in API_HEADERS:
            response.headers[raw_name.decode("latin-1")] = raw_value.decode("latin-1")
        return response
    return PlainTextResponse(TOO_LARGE_TEXT, status_code=413)


class UnhandledGate:
    """창구가 처리 못 한 오류(응답을 열기 전)를 봉투 500 으로 바꾼다(순수 ASGI).

    지금 앱 `run_core_page` 가 화면 본문에서 잡히지 않은 오류를 카드로 바꾸는 자리의 새 판이다.
    본문은 `stop_panel_view.unhandled_body`, 원문은 서버 로그(참고 번호는 바깥 틀이 판을 세울 때
    적는다). 읽기(GET · HEAD · POST 로 받는 읽기 질의)와 쓰기를 모두 바꾼다 — 지금 앱은 화면
    본문의 쓰기가 처리 못 한 오류도 그 화면 카드로 세운다(바깥 틀이 쓰기의 이 봉투를 보면 그
    화면을 멈춤 판으로 바꾼다 — `api/writeWatch`). 응답을 연 뒤의 오류는 그대로 둔다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False
        # 안쪽 Starlette 의 ServerErrorMiddleware 는 평문 500 을 보낸 뒤 오류를 다시 던진다 —
        # 500 응답은 붙들었다가 오류가 따라오면 버리고 봉투로 바꾸고, 오류 없이 끝나면 그대로
        # 내보낸다.
        held: list[Message] = []

        async def watch(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start" and message.get("status") == 500:
                held.append(message)
                return
            if held:
                held.append(message)
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, watch)
        except BodyTooLarge:
            # 본문 상한은 바깥 `BodyLimit` 가 413 으로 바꾼다 — 붙든 500 은 버린다.
            raise
        except Exception as error:
            if started:
                raise
            from capa_simulation.api.stop_panel_view import unhandled_body

            _LOGGER.error(
                "창구가 처리 못 한 오류 — %s %s",
                scope.get("method"),
                scope.get("path"),
                exc_info=error,
            )
            await JSONResponse(unhandled_body(error), status_code=500)(scope, receive, send)
            return
        for message in held:
            await send(message)


@dataclass(frozen=True)
class HostPlan:
    """띄울지 판정을 지난 기동 값 — `prepare_host` 가 짓고 `build_host` 가 앱을 세운다.

    둘로 가른 까닭: C-DEP 새 입구(`cdep_entry`)는 판정(통합인증 · 운영 거절 · DB 폴더 ·
    마이그레이션)을 기동 차례(통합인증 · 감사 · 동기화 — 비밀값을 환경에서 뺀다) **앞에** 하고, 앱
    세우기는 그 뒤에 한다."""

    data_dir: Path | None = None
    identity: str | None = None
    input_identity: bool = False


def prepare_host(
    *,
    data_dir: Path | None = None,
    input_identity: bool = False,
    cdep: bool = False,
) -> HostPlan:
    """띄울지 판정 — 통합인증 · 운영 설정 거절(`_check_startable` — `cdep` 는 C-DEP 입구만 넘긴다),
    DB 폴더 확인 · 입력 정체 · 두 DB 마이그레이션. 거절이면 `HostStartError`. 전역 값(DB 자리 ·
    판정기)은 바꾸지 않는다 — 멈추면 아무것도 바뀌지 않는다."""
    _check_startable(cdep=cdep)
    identity: str | None = None
    if data_dir is not None:
        # 입력 정체는 마이그레이션 앞 바이트다(지문 도구가 지금 앱 쪽과 같은 입력을 쟀는지 맞댄다).
        simulation, equipment = data_paths(data_dir)
        identity = database_identity(simulation, equipment) if input_identity else None
        migrate_databases(simulation, equipment)
    return HostPlan(data_dir=data_dir, identity=identity, input_identity=input_identity)


def build_host(
    plan: HostPlan,
    www: Path | None = None,
    *,
    require_data_dir: bool = False,
    lifespan: Callable[[Starlette], AbstractAsyncContextManager[None]] | None = None,
    sso_routes: Sequence[BaseRoute] = (),
    sso_middleware: Sequence[Middleware] = (),
    gate: bool = False,
    probe: bool = False,
) -> Starlette:
    """판정을 지난 값으로 앱 하나를 세운다(DB 자리 · 입력 정체 · 등급 판정기 · 경로 · 미들웨어).

    `sso_routes` · `sso_middleware` 는 통합인증 묶음(`session_gate.sso_routes` ·
    `session_gate.sso_middleware`)이 설 자리다(C-DEP 새 입구가 넘긴다 — 경로는 `/auth` · `/capa` 의
    404 앞, 미들웨어는 압축 안 · 신원 칸 바깥). 비면 지금 시험 빌드 꼴 그대로다. 통합인증이 켜짐 ·
    막힘인데 묶음이 없으면 띄우지 않는다(`session_gate.plug_problem`).

    `gate` 면 창구를 무거운 계산 문(`heavy_gate.wrap` — 동시 상한 · 줄 · 같은 요청 합류 · HOME 응답
    기억)으로 감싼다 — 진입 스크립트만 고른다. 시험 호스트 · 지문 입구는 문 없이 둔다(앞 시험이
    남긴 기억이 뒤 시험에 나가지 않게, 지문이 늘 새로 지은 답을 견주게).

    `probe` 면 운영 탐침(`ops_probe_view` — 지금 `capa_server.py` 와 같은 `ops_probe` 창구 넷 ·
    상태 검사 감싸개)을 붙인다 — C-DEP 새 입구만 고른다. 창구는 `/capa` 404 앞, 감싸개는 미들웨어
    맨 바깥(문지기의 302 · 401 · 503 까지 응답 코드로 적는다). 붙였는지는 세울 때마다 적는다
    (`ops_probe_view.mark_routed` — Admin 「운영 탐침」 줄 · 배포 확인 `탐침` 칸이 그것을 본다)."""
    from capa_simulation.api import ops_probe_view

    ops_probe_view.mark_routed(False)
    remember_data_dir(None)
    if plan.data_dir is not None:
        use_data_dir(plan.data_dir)
    elif require_data_dir:
        raise HostStartError(
            "DB 폴더를 주지 않았습니다 — 시험 빌드는 사본 폴더를 --data-dir(또는"
            f" {DATA_DIR_ENV})로 줍니다(지금 앱의 data/ 를 함께 쓰지 않는다 — 결정 1)."
        )
    remember_input(
        plan.identity
        if plan.data_dir is not None
        else (
            database_identity(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
            if plan.input_identity
            else None
        )
    )
    request_context.install_api_judge()
    api: ASGIApp = api_app()
    if gate:
        # 감싸는 차례는 ApiHeaders → UnhandledGate → 무거운 계산 문 → 창구 하나뿐이다(문이 낸 503
        # 바쁨 봉투에도 창구 공통 머리가 붙고, 창구 오류는 문 안에서 봉투 500 이 된다).
        api = heavy_gate.wrap(api)
    community.use_build(village_build(www or DEFAULT_WWW))
    routes: list[BaseRoute] = [
        Route(HEALTH_PATH, health, methods=["GET", "HEAD"]),
        Route(SCRIPT_HEALTH_PATH, health, methods=["GET", "HEAD"]),
        # 커뮤니티 허브 — 창구 묶음 앞(모듈 설명 경로 표).
        *community.routes(ApiHeaders),
        # 창구가 처리 못 한 오류는 봉투 500 으로(UnhandledGate — 바깥 틀이 화면 멈춤 판을 세운다).
        Mount(API_PREFIX, app=ApiHeaders(UnhandledGate(api))),
        Route("/api/{rest:path}", api_not_found, methods=ALL_METHODS),
        Route("/api", api_not_found, methods=ALL_METHODS),
    ]
    routes.extend(sso_routes)
    if probe:
        routes.extend(ops_probe_view.probe_routes())
    for prefix in ("/_stcore", "/auth", "/capa"):
        routes.append(Route(prefix + "/{rest:path}", plain_not_found, methods=ALL_METHODS))
    if STATIC_DIR.is_dir():
        routes.append(Mount("/app/static", app=StaticFiles(directory=STATIC_DIR)))
    routes.extend(module_window_routes())
    routes.append(Mount("/", app=ScreenFiles(www or DEFAULT_WWW)))
    middleware = [
        # 운영 탐침 상태 검사 감싸개(붙일 때만) — 맨 바깥에서 본문을 읽지 않고 응답 코드만 적는다.
        *(ops_probe_view.probe_middleware() if probe else ()),
        # 본문 상한이 그다음 바깥 — 압축 · 문지기 · 창구 어느 것도 상한 넘는 본문을 읽지 않게.
        Middleware(BodyLimit, limit=MAX_REQUEST_BYTES),
        Middleware(GZipMiddleware, minimum_size=GZIP_MINIMUM_BYTES),
        # 통합인증 문지기(`session_gate.SessionGate`) — 신원 칸보다 바깥.
        *sso_middleware,
        # 브라우저가 보낸 창구 쓰기의 탭 표지 — 문지기 없는 입구(시험 빌드 · 사본 서버)도 지난다.
        Middleware(session_gate.WriteMarkGate),
        Middleware(RequestIdentityGate),
        # 신원 칸 안 — 탭 첫 요청의 감사 세션 줄(기록기가 설 때만)과 창구 요청 부하 재기(Admin
        # 「서버 시작 점검」 의 화면 응답 · 동시 세션 칸).
        Middleware(AuditSessionNote),
        Middleware(RequestLoad),
    ]
    # 켜짐 · 막힘인데 문지기나 로그인 경로가 없으면 띄우지 않는다(지금 앱이 「문지기 없이 시작됨」
    # 으로 멈추는 자리의 짝). 꺼짐은 늘 지난다.
    problem = session_gate.plug_problem(routes, middleware)
    if problem is not None:
        raise HostStartError(problem, code="plug:session_gate")
    app = Starlette(routes=routes, middleware=middleware, lifespan=lifespan)
    ops_probe_view.mark_routed(probe)
    return app


def create_host(
    www: Path | None = None,
    *,
    data_dir: Path | None = None,
    input_identity: bool = False,
    require_data_dir: bool = False,
    lifespan: Callable[[Starlette], AbstractAsyncContextManager[None]] | None = None,
    gate: bool = False,
) -> Starlette:
    """새 서버 앱 하나. 기동 확인을 지나지 못하면 `HostStartError` 를 던진다(앱을 만들지 않는다).

    `data_dir` 을 주면 두 DB 를 그 폴더에서 열고 첫 연결 전에 마이그레이션을 건다(`use_data_dir` ·
    `migrate_databases` — 지금 앱의 `data/` 는 거절, 마이그레이션이 멈추면 띄우지 않는다).
    주지 않으면 DB 에 닿는 창구는 503 으로 거절한다(저장소 `data/` 로 떨어지지 않는다). 진입
    스크립트 · 지문 입구는 `require_data_dir` 로 폴더 없는 기동 자체를 막는다. `input_identity` 면
    첫 연결 전에 두 DB 의 바이트 정체를 재어 응답 `meta.input` 에 싣는다 — 지문 판만(큰 DB 를
    읽는다). `lifespan` 은 기동 · 끝 훅(진입 스크립트의 스레드 풀 상한)이다. `gate` 는 무거운 계산
    문(`build_host`)이다 — 진입 스크립트만 켠다. 판정 · 세우기 둘을 한 번에 부른다(`prepare_host` →
    `build_host`)."""
    plan = prepare_host(data_dir=data_dir, input_identity=input_identity)
    return build_host(plan, www, require_data_dir=require_data_dir, lifespan=lifespan, gate=gate)


def create_host_from_env() -> Starlette:
    """환경 변수(`CAPA_WEB_DATA_DIR`)로 DB 폴더를 받는 앱 짓기 — 지문 도구 `fp_api.py --app` 이 인자
    없이 부르는 입구다(그래서 DB 정체를 잰다)."""
    import os

    folder = os.environ.get(DATA_DIR_ENV, "").strip()
    return create_host(
        data_dir=Path(folder) if folder else None, input_identity=True, require_data_dir=True
    )
