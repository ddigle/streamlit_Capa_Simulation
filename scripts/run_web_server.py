# Purpose: 새 서버(React 화면 + /api/v1 창구)를 uvicorn 으로 띄우는 진입 스크립트다.

"""새 서버 진입(시험 빌드 — Streamlit 을 들이지 않는다).

    PYTHONPATH=src .venv/bin/python scripts/run_web_server.py --port 8765 --data-dir <DB 사본 폴더>
    PYTHONPATH=src .venv/bin/python scripts/run_web_server.py --port 8080 --host 0.0.0.0 \
        --data-dir <DB 사본 폴더>

DB 폴더는 꼭 준다(`--data-dir` 또는 환경 변수 `CAPA_WEB_DATA_DIR`) — 지금 앱의 저장소 `data/` 는
거절한다(결정 1: 두 앱이 같은 DB 를 함께 쓰지 않는다).

uvicorn 기본값 가운데 운영에서 틀리는 셋을 여기서 못박는다(ops 위험 6).

- **듣는 주소** — uvicorn 기본은 `127.0.0.1` 이라 컨테이너 밖 앞단이 닿지 못한다. 이 스크립트도
  기본은 `127.0.0.1`(개발 PC 에서 밖으로 열리지 않게)이고, 컨테이너 입구는 `--host 0.0.0.0` 을
  드러내 적는다.
- **일꾼 1** — 접속 명단 · 등급 · 공지 · 편집본이 프로세스 메모리이고 DuckDB 를 쓰는 프로세스는
  하나여야 한다.
- **접근 기록 끔** — uvicorn 은 접근 기록에 질의까지 적는다(로그인 콜백의 `code` 가 남는다). 지금은
  Streamlit 이 끄고 띄운다. `access_log=False` 만으로는 모자란다 — uvicorn 은 새 연결마다 접근
  기록기(`uvicorn.access`)에 처리기가 있는지 보고 적을지 정하는데, 모듈 창 손님(Streamlit)이 설정을
  읽을 때마다 그 기록기에 처리기를 다시 붙인다. 그래서 띄우기 전에 그 기록기에 모든 줄을 버리는
  거르개를 단다(`keep_access_log_off` — 처리기가 몇 번 붙든 줄은 나가지 않는다).

끝날 때 열린 연결을 기다리는 시간도 짧게 준다(기본은 끝없이 기다림). 포트는 꼭 준다 — 8501 ~ 8519
는 사람이 쓰는 앱 자리다.

기동 때 스레드 풀 상한(anyio 기본 limiter)을 `THREAD_TOKENS` 로 정한다(`thread_limit` 수명
훅) — 모듈 창 손님(Streamlit)이 처음 뜰 때 세우는 값과 같아 그 뒤 바뀌지 않는다(코어 창구의 동시
처리 폭이 모듈 창을 연 일에 기대지 않음).

**C-DEP 갈래(`--cdep`)** — 시작 스크립트가 입구 칸 `CAPA_FRONTEND=react` 를 보고 넘기는 새 입구다
(`capa_server.py` 의 짝 — 차례는 `capa_simulation.api.cdep_entry`).

    python scripts/run_web_server.py --cdep --host 0.0.0.0 --port 8080

1. 시작 임시 응답(`container_stage`)으로 포트를 다시 잡는다 — 무거운 import · 띄울지 판정 ·
   마이그레이션 · 통합인증 명단 읽기 동안 상태 검사에 답한다(시작 1분 한도). 그래서 이 파일의 머리는
   새 서버를 import 하지 않는다.
2. 띄울지 판정(`cdep_entry.preflight` — 비밀값을 빼기 전) → 기동 차례(`cdep_entry.start_services`
   — 선 뒤에는 다시 부르지 않는다) → 앱 세우기. **어디서 멈춰도 지금 입구(Streamlit)로 물러서지
   않는다**(사용자 12-09 지시 「React 로만 구성」 — 실패 시험은 사내 PC 사본에서 한다). 결과 파일
   `entry` 칸에 까닭 낱말(`start_refused` · `boot_failed`)과 까닭 코드(`entry_code` — 값 · 경로 없는
   짧은 낱말)를 남기고, 임시 응답을 「점검 중」(설정 갈래)으로 쥔 채 `HOLD_SECONDS` 마다 다시 해
   본다. 그 화면은 판정 거절 · 기동 실패 · DB 마이그레이션 멈춤을 제목으로 가르고 코드 · 되돌리는
   손을 싣는다(`container_stage.EntryHold`). 이 동안 상태 검사는 200 이라 CI/CD 는 성공으로 보인다.
   프로세스는 끝나지 않는다(PID 1 이 끝나 C-DEP 가 되풀이해 띄우며 받기를 되풀이하는 길을 막는다).
   되돌리기는 입구 칸을 걷고 CI/CD 다.
3. 임시 응답을 닫고 uvicorn 이 같은 포트를 잡는다(수명 훅이 「앱 응답까지 n초」 끝 표를 남긴다).
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
import time
from collections.abc import AsyncIterator, Callable, Mapping, MutableMapping, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# 새 서버(`capa_simulation.api.host`)는 부를 때 import 한다 — C-DEP 갈래가 포트를 다시 잡기 전에
# 무거운 import 로 포트가 닫힌 틈을 늘리지 않게. 아래 두 값은 host 의 같은 이름과 같다(시험이
# 맞댄다).
DATA_DIR_ENV = "CAPA_WEB_DATA_DIR"
DEFAULT_WWW = PROJECT_ROOT / "frontend" / "release"

LOOPBACK = "127.0.0.1"
# uvicorn 이 요청 줄(질의 포함)을 적는 기록기 이름.
ACCESS_LOGGER = "uvicorn.access"
GRACEFUL_SHUTDOWN_SECONDS = 5
# C-DEP 갈래 — 판정 · 기동 차례 · 앱 세우기가 실패한 뒤 「점검 중」 임시 응답을 쥐고 다시 해 보는
# 간격(시작 스크립트의 사람 갈래 물러남과 같은 값).
HOLD_SECONDS = 300
CDEP_PREFIX = "[cdep_entry]"
# 판정 거절 · 기동 실패의 까닭 낱말 — 진입 모듈의 `REASON_START_REFUSED` · `REASON_BOOT_FAILED` 와
# 같다(시험이 맞댄다). 진입 모듈을 못 불러와도 쓰게 여기 따로 둔다.
REASON_START_REFUSED = "start_refused"
REASON_BOOT_FAILED = "boot_failed"
# 까닭 코드(`entry_code`) — 불러오기 실패의 머리와, 코드를 달지 않은 뜻밖의 예외가 난 자리의 머리
# (판정 · 기동 차례 · 앱 세우기).
CODE_IMPORT = "import_error"
PHASE_PREFLIGHT = "preflight"
PHASE_BOOT = "boot"
PHASE_BUILD = "build"
_MODULE_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*")
# 스레드 풀 상한 — 지금 Streamlit 앱 서버의 값(`starlette_server_config`
# `.ANYIO_STATIC_FILE_THREAD_TOKENS` — 시험이 맞댄다). 손님이 같은 값을 세워 기동 뒤 바뀌지 않는다.
THREAD_TOKENS = 28


@asynccontextmanager
async def thread_limit(_app: Any) -> AsyncIterator[None]:
    """기동 때 한 번 — 이 이벤트 루프의 스레드 풀 상한을 `THREAD_TOKENS` 로 정한다."""
    from anyio import to_thread

    to_thread.current_default_thread_limiter().total_tokens = THREAD_TOKENS
    yield


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="새 서버(React 화면 + 창구)를 띄운다.")
    parser.add_argument("--port", type=int, required=True, help="듣는 포트(꼭 준다)")
    parser.add_argument(
        "--host",
        default=LOOPBACK,
        help="듣는 주소 — 기본 127.0.0.1, 컨테이너는 0.0.0.0 을 준다",
    )
    parser.add_argument(
        "--www", type=Path, default=DEFAULT_WWW, help="빌드 결과물 폴더(기본 frontend/release)"
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help=f"두 DB 를 여는 사본 폴더(꼭 준다 — 환경 변수 {DATA_DIR_ENV} 로도, data/ 는 거절)",
    )
    parser.add_argument(
        "--input-identity",
        action="store_true",
        help="기동 때 두 DB 의 바이트 정체를 재어 응답 meta.input 에 싣는다(지문 대조 판)",
    )
    parser.add_argument(
        "--cdep",
        action="store_true",
        help="C-DEP 새 입구(시작 스크립트가 넘김) — DB 자리는 데이터 자리 판정이 정한다",
    )
    return parser


def uvicorn_options(args: argparse.Namespace) -> dict[str, Any]:
    """`uvicorn.run` 에 넘길 값 — 듣는 주소 · 일꾼 · 접근 기록은 늘 드러내 적는다."""
    return {
        "host": str(args.host),
        "port": int(args.port),
        "workers": 1,
        "access_log": False,
        "timeout_graceful_shutdown": GRACEFUL_SHUTDOWN_SECONDS,
        "log_level": "info",
    }


def drop_access_line(_record: logging.LogRecord) -> bool:
    """접근 기록기 거르개 — 어떤 줄도 지나지 않는다."""
    return False


def keep_access_log_off() -> None:
    """접근 기록기(`uvicorn.access`)에 `drop_access_line` 거르개를 단다(한 번만).

    거르개는 기록기 자리라 처리기를 비우고 다시 붙여도 남는다 — 모듈 창 손님(Streamlit)이 설정을
    읽을 때마다 붙이는 처리기도, uvicorn 이 기동 때 다시 세우는 기록 설정(`dictConfig` 는 처리기만
    걷는다)도 이것을 걷지 않는다."""
    logger = logging.getLogger(ACCESS_LOGGER)
    if drop_access_line not in logger.filters:
        logger.addFilter(drop_access_line)


def run_server(app: Any, args: argparse.Namespace, serve: Callable[..., object] | None) -> None:
    """두 갈래가 함께 쓰는 띄우기 — 접근 기록을 막고 `uvicorn_options` 로 띄운다(`serve` 가 없으면
    `uvicorn.run`)."""
    keep_access_log_off()
    if serve is None:
        import uvicorn

        serve = uvicorn.run
    serve(app, **uvicorn_options(args))


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cdep:
        if args.data_dir is not None or args.input_identity:
            parser.error("--cdep 은 --data-dir · --input-identity 와 함께 쓰지 않는다")
        return serve_cdep(args)
    from capa_simulation.api.host import HostStartError, create_host

    folder = args.data_dir or (
        Path(os.environ[DATA_DIR_ENV]) if os.environ.get(DATA_DIR_ENV) else None
    )
    try:
        app = create_host(
            Path(args.www),
            data_dir=folder,
            input_identity=bool(args.input_identity),
            require_data_dir=True,
            lifespan=thread_limit,
            # 무거운 계산 문(동시 상한 · 줄 · 합류 · HOME 응답 기억 — `CAPA_WEB_HEAVY_LIMIT` 0 이면
            # 꺼짐). 시험 호스트 · 지문 입구(`create_host_from_env`)는 문 없이 둔다.
            gate=True,
        )
    except HostStartError as error:
        print(str(error), file=sys.stderr)
        return 2
    run_server(app, args, None)
    return 0


def _refusal_line(error: BaseException) -> str:
    """까닭 한 줄 — 띄울지 판정의 거절은 그 글, 그 밖(뜻밖의 예외 · import 실패)은 종류 이름."""
    try:
        from capa_simulation.api.cdep_entry import detail_line
        from capa_simulation.api.host import HostStartError
    except Exception:
        return type(error).__name__
    return detail_line(error) if isinstance(error, HostStartError) else type(error).__name__


def entry_code(error: BaseException, phase: str) -> str:
    """까닭 코드 — 「점검 중」 화면 · 결과 파일 `entry` 칸에 싣는 값 · 경로 · 비밀값 없는 짧은 낱말.

    불러오기 실패는 `import_error:<모듈>`(진입 모듈을 못 불러와도 이 파일이 가른다), 판정 · 앱
    세우기가 단 코드(`HostStartError.code` — `missing_setting:<칸 이름>` ·
    `migration:<DB>-<번호>` · `data_place:<갈래>` · `plug:session_gate`)는 그대로, 그 밖은
    `<phase>:<예외 종류>` 다(기동 차례에서 올라오는 예외는 통합인증 기동뿐 — `boot:<예외 종류>`)."""
    if isinstance(error, ImportError):
        name = error.name or ""
        return f"{CODE_IMPORT}:{name}" if _MODULE_NAME.fullmatch(name) else CODE_IMPORT
    try:
        from capa_simulation.api.host import HostStartError
    except Exception:
        return f"{phase}:{type(error).__name__}"
    if isinstance(error, HostStartError) and error.code:
        return error.code
    return f"{phase}:{type(error).__name__}"


def _note_hold(reason: str, code: str, line: str) -> None:
    """결과 파일 `entry` 칸에 「점검 중」 을 쥔 까닭(낱말 · 코드 · 한 줄)을 남긴다 — 진입 모듈을 못
    불러왔으면 진행 줄만."""
    try:
        from capa_simulation.api import cdep_entry
    except Exception:
        return
    cdep_entry.note_entry({"reason": reason, "code": code, "detail": line})


def _entry_hold(reason: str, code: str) -> Any:
    """임시 응답에 넘길 까닭(`container_stage.EntryHold` — 화면이 판정 거절 · 기동 실패 · DB
    마이그레이션 멈춤을 가르고 코드를 싣는다). 못 불러오면 None(설정 갈래 판 그대로)."""
    try:
        import container_stage
    except Exception:
        return None
    return container_stage.EntryHold(reason, code)


def _say(text: str) -> None:
    try:
        print(f"{CDEP_PREFIX} {text}", flush=True)
    except Exception:
        pass


def open_cdep_stage(port: str, environ: Mapping[str, str]) -> Any:
    """시작 스크립트와 같은 임시 응답을 다시 세운다 — 단계 줄의 「앱」 칸이 지금이다. 세우지 못해도
    기동은 이어 간다(시작 스크립트의 `open_start_stage` 그대로)."""
    import container_stage
    import container_start

    stage = container_start.open_start_stage(port, environ)
    stage.begin(managed=container_start.plan_sync(environ).managed)
    stage.step(container_stage.STEP_APP)
    return stage


def _hold_kind() -> str:
    """「점검 중」 갈래 — 설정을 고쳐야 열리는 갈래(입구 칸을 걷고 CI/CD)."""
    from capa_simulation.services.object_storage_manifest import FAILURE_CONFIG

    return str(FAILURE_CONFIG)


def serve_cdep(
    args: argparse.Namespace,
    *,
    environ: MutableMapping[str, str] | None = None,
    open_stage: Callable[[str, Mapping[str, str]], Any] = open_cdep_stage,
    serve: Callable[..., object] | None = None,
    calls: Mapping[str, Callable[..., object]] | None = None,
    sleep: Callable[[float], None] = time.sleep,
    hold_kind: Callable[[], str] = _hold_kind,
) -> int:
    """C-DEP 새 입구(모듈 설명 1 ~ 3). 멈추면 「점검 중」 을 쥐고 다시 해 본다 — 지금 입구로
    물러서지 않는다."""
    env = os.environ if environ is None else environ
    port = str(args.port)
    stage = open_stage(port, dict(env))
    attempt = 1

    def hold(reason: str, code: str) -> None:
        nonlocal attempt
        entry = _entry_hold(reason, code)
        stage.fail(attempt, hold_kind(), wait_seconds=HOLD_SECONDS, entry=entry)
        sleep(HOLD_SECONDS)
        attempt += 1
        stage.attempt(attempt)

    try:
        # 띄울지 판정(import 실패 포함) — 비밀값을 빼기 전이다. 거절이면 까닭을 남기고 쥔다.
        while True:
            try:
                from capa_simulation.api import cdep_entry

                plan = cdep_entry.preflight(env)
            except Exception as error:
                line = _refusal_line(error)
                code = entry_code(error, PHASE_PREFLIGHT)
                _note_hold(REASON_START_REFUSED, code, line)
                _say(f"새 입구를 띄우지 않음({code}) — 점검 중으로 쥐고 다시 해 봄: {line}")
                hold(REASON_START_REFUSED, code)
                continue
            break
        # 기동 차례 · 앱 세우기 — 통합인증 기동이 비밀값을 환경에서 뺀다. 기동 차례는 한 번 선
        # 뒤 다시 부르지 않는다(반박 X4 — 감사 시작 줄 · BDQ 멈춤 표시 · 동기화 일꾼이 겹치지 않게).
        # 그 뒤의 다시 해 보기는 앱 세우기만이다. 통합인증 기동(`MUST_PASS`)에서 멈췄으면 뒤
        # 단계는 아직 돌지 않았으므로 기동 차례부터 다시 한다.
        failed: list[str] = []
        services_up = False
        while True:
            try:
                if not services_up:
                    failed = cdep_entry.start_services(calls, environ=env)
                    services_up = True
                app = cdep_entry.build_app(
                    plan, www=Path(args.www), lifespan=cdep_entry.ready_lifespan(thread_limit)
                )
            except Exception as error:
                code = entry_code(error, PHASE_BUILD if services_up else PHASE_BOOT)
                _note_hold(REASON_BOOT_FAILED, code, type(error).__name__)
                _say(f"새 입구 기동이 멈춤({code}) — 점검 중으로 쥐고 다시 해 봄")
                hold(REASON_BOOT_FAILED, code)
                continue
            break
        cdep_entry.note_entry(
            {"reason": None, "code": "", "detail": "", "boot_failed": failed, "attempts": attempt}
        )
        if failed:
            _say("실패한 기동 단계: " + ", ".join(failed))
    finally:
        stage.close()
    run_server(app, args, serve)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
