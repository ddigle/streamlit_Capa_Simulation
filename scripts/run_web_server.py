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
  Streamlit 이 끄고 띄운다.

끝날 때 열린 연결을 기다리는 시간도 짧게 준다(기본은 끝없이 기다림). 포트는 꼭 준다 — 8501 ~ 8519
는 사람이 쓰는 앱 자리다.

기동 때 스레드 풀 상한(anyio 기본 limiter)을 `THREAD_TOKENS` 로 정한다(`thread_limit` 수명
훅) — 모듈 창 손님(Streamlit)이 처음 뜰 때 세우는 값과 같아 그 뒤 바뀌지 않는다(코어 창구의 동시
처리 폭이 모듈 창을 연 일에 기대지 않음).
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from capa_simulation.api.host import (  # noqa: E402
    DATA_DIR_ENV,
    DEFAULT_WWW,
    HostStartError,
    create_host,
)

LOOPBACK = "127.0.0.1"
GRACEFUL_SHUTDOWN_SECONDS = 5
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


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    import os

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
        )
    except HostStartError as error:
        print(str(error), file=sys.stderr)
        return 2
    import uvicorn

    uvicorn.run(app, **uvicorn_options(args))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
