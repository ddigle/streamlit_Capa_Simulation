# Purpose: 두 운영 입구가 시작 · 끝에서 부르는 정상 끝 · 갑자기 끝 표지와 앱 로거 처리기를 둔다.

"""서버 생애 표지 · 앱 로거 — 서버가 정상으로 끝났는지 갑자기 죽었는지를 다음 시작이 안다.

두 운영 입구 — 지금 입구(`capa_server.py` 모듈 수준)와 새 입구(`api/cdep_entry.start_services`)
— 가 기동 차례 맨 앞에서 `begin` 을 부르고, 받기를 마치고 끝나는 수명 훅(지금 입구
`st.App(lifespan=lifespan)` · 새 입구 `cdep_entry.ready_lifespan`)이 끝에서 `end` 를 부른다.

- **표지**(`life_path` — 시작 결과 파일 옆 `data/temp/server_life.json`): `begin` 이 앞 실행이 남긴
  표지로 앞 서버의 끝을 가른 뒤(`PreviousEnd`) 이번 실행의 「도는 중」 을 쓰고, `end` 가 「끝남」
  으로 고쳐 쓴다. 다음 시작은 「끝남」 이면 정상 끝(`END_CLEAN`), 「도는 중」 이 남았으면 갑자기
  끝(`END_SUDDEN` — SIGKILL · OOM · 처리 못 한 예외로 수명 훅의 끝을 지나지 못함), 표지가 없으면 앞
  표지 없음(`END_NONE` — 첫 시작이거나 새 디스크, CI/CD 로 새 디스크에 선 서버는 늘 이 갈래다),
  못 읽으면 모름(`END_UNREAD`)이다. `atexit` 는 쓰지 않는다 — Streamlit 이 SIGTERM 으로 끝날 때
  돌지 않고 수명 훅의 끝은 돈다(Streamlit 1.63 에서 재어 봄).
- **문** — 시작 스크립트가 돌지 않은 자리(개발 · 사내 PC — 결과 파일이 없다)에서는 표지를 읽지도
  쓰지도 않는다(`container_start_report.note_app_ready` 와 같은 문). 쓰기 실패는 기동을 막지 않고
  상태(`LifeState.written`)에 남는다 — Admin 「서버 시작 점검」 의 「앞 서버 끝」 줄
  (`components/container_start_check.life_line`)이 그 사실까지 보인다.
- **판정은 프로세스에 한 번**(`current`) — 새 입구가 기동을 다시 해 보아도 처음 판정을 쥔다(제
  「도는 중」 을 앞 실행으로 읽지 않게).
- **앱 로거**(`install_app_logger` — `begin` 이 단다): 앱 로거(`capa_simulation`)에 stdout 처리기
  하나(`WARNING` 위 · 시각 · 수준 · 로거 이름). 코어에는 로깅 설정이 없어 처리기가 없으면 앱 모듈의
  경고가 시각 · 이름 없이 stderr 로 나간다. 통합인증 로거(`capa_simulation.sso`)는 제 처리기를
  달고 위로 올리지 않아(`auth/runtime.py`) 두 번 찍히지 않는다.

앞 서버의 마지막 맥박(5분)은 이 모듈 밖이다. 표준 라이브러리와 시작 결과 파일 자리
(`container_start_report.report_path`)만 읽는다.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import re
import sys
import threading
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from capa_simulation.io.container_start_report import report_path, utc_timestamp

LIFE_NAME: Final = "server_life.json"
LIFE_VERSION: Final = 1
STATE_RUNNING: Final = "running"
STATE_ENDED: Final = "ended"
# 앞 서버의 끝 — 정상 끝 · 갑자기 끝 · 앞 표지 없음 · 표지를 읽지 못함.
END_CLEAN: Final = "clean"
END_SUDDEN: Final = "sudden"
END_NONE: Final = "none"
END_UNREAD: Final = "unread"
# 표지에 싣는 시각 꼴(`utc_timestamp`) — 어긋난 값은 읽을 때 버린다(화면에 값이 실리지 않게).
_UTC_MOMENT: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")

APP_LOGGER: Final = "capa_simulation"
APP_LOG_LEVEL: Final = logging.WARNING
APP_LOG_FORMAT: Final = "%(asctime)s %(levelname)s %(name)s %(message)s"
_HANDLER_MARK: Final = "_capa_app_stdout"


@dataclass(frozen=True)
class PreviousEnd:
    """앞 서버의 끝 — 갈래와 그 실행의 시작 · 끝 시각(UTC 글자, 모르면 None)."""

    kind: str
    started_at_utc: str | None = None
    ended_at_utc: str | None = None


@dataclass(frozen=True)
class LifeState:
    """이 프로세스가 기동 때 가른 앞 서버의 끝과 이번 실행의 시작 · 「도는 중」 을 썼는지."""

    previous: PreviousEnd
    started_at_utc: str
    written: bool


_LOCK = threading.Lock()
_STATE: LifeState | None = None


def life_path() -> Path:
    """표지 자리 — 시작 결과 파일 옆이다(시험이 결과 파일 자리를 옮기면 함께 옮는다)."""
    return report_path().with_name(LIFE_NAME)


def _moment(value: object) -> str | None:
    return value if isinstance(value, str) and _UTC_MOMENT.fullmatch(value) else None


def read_previous(path: Path | None = None) -> PreviousEnd:
    """앞 실행이 남긴 표지 → 앞 서버의 끝. 없으면 `END_NONE`, 열 수 없거나 꼴이 어긋나면
    `END_UNREAD`."""
    target = life_path() if path is None else path
    try:
        raw = target.read_bytes()
    except FileNotFoundError:
        return PreviousEnd(END_NONE)
    except OSError:
        return PreviousEnd(END_UNREAD)
    # 글자 풀기도 여기서 한다 — UTF-8 이 아닌 바이트가 기동 맨 앞에서 예외로 새지 않게.
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        return PreviousEnd(END_UNREAD)
    if not isinstance(data, dict):
        return PreviousEnd(END_UNREAD)
    started = _moment(data.get("started_at_utc"))
    state = data.get("state")
    if state == STATE_ENDED:
        return PreviousEnd(END_CLEAN, started, _moment(data.get("ended_at_utc")))
    if state == STATE_RUNNING:
        return PreviousEnd(END_SUDDEN, started)
    return PreviousEnd(END_UNREAD)


def _write(target: Path, payload: Mapping[str, object]) -> bool:
    """표지를 통째로 바꿔 쓴다(임시 파일 → `os.replace`). 실패하면 거짓 — 예외를 내지 않는다."""
    temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, target)
    except OSError:
        with contextlib.suppress(OSError):
            temporary.unlink(missing_ok=True)
        return False
    return True


def _report_present() -> bool:
    try:
        return report_path().is_file()
    except OSError:
        return False


def begin(*, now: str | None = None) -> LifeState | None:
    """기동 차례 맨 앞 — 앱 로거를 달고, 앞 서버의 끝을 가른 뒤 이번 실행의 「도는 중」 을 쓴다.

    프로세스에 한 번이다 — 두 번째 부름은 처음 판정을 돌려준다. 시작 스크립트가 돌지 않은 자리는
    None(표지를 읽지도 쓰지도 않는다). 무엇이 나도 예외를 내지 않는다."""
    global _STATE
    install_app_logger()
    with _LOCK:
        if _STATE is not None:
            return _STATE
        if not _report_present():
            return None
        target = life_path()
        previous = read_previous(target)
        started = utc_timestamp() if now is None else now
        written = _write(
            target,
            {"version": LIFE_VERSION, "state": STATE_RUNNING, "started_at_utc": started},
        )
        _STATE = LifeState(previous, started, written)
        return _STATE


def end(*, now: str | None = None) -> bool:
    """받기를 마치고 끝날 때 — 표지를 「끝남」 으로 고쳐 쓴다. `begin` 이 표지를 보지 않은
    프로세스는 아무것도 하지 않는다. 썼는지 돌려준다(예외 없음)."""
    with _LOCK:
        state = _STATE
    if state is None:
        return False
    ended = utc_timestamp() if now is None else now
    return _write(
        life_path(),
        {
            "version": LIFE_VERSION,
            "state": STATE_ENDED,
            "started_at_utc": state.started_at_utc,
            "ended_at_utc": ended,
        },
    )


def current() -> LifeState | None:
    """이 프로세스의 판정 — `begin` 이 표지를 보지 않았으면 None."""
    with _LOCK:
        return _STATE


@asynccontextmanager
async def lifespan(_app: object) -> AsyncIterator[None]:
    """지금 입구의 수명 훅(`st.App(lifespan=…)`) — 받기를 마치고 끝날 때 「끝남」 을 쓴다. 예외로
    끝나면 쓰지 않는다(다음 시작이 갑자기 끝으로 읽는다)."""
    yield
    end()


def install_app_logger() -> bool:
    """앱 로거에 stdout 처리기를 단다(모듈 설명). 이미 달렸으면 그대로 — 달았는지 돌려준다."""
    logger = logging.getLogger(APP_LOGGER)
    if any(getattr(handler, _HANDLER_MARK, False) for handler in logger.handlers):
        return False
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(APP_LOG_LEVEL)
    handler.setFormatter(logging.Formatter(APP_LOG_FORMAT))
    setattr(handler, _HANDLER_MARK, True)
    logger.addHandler(handler)
    return True


def reset() -> None:
    """시험 전용 — 판정을 비우고 앱 로거 처리기를 뗀다."""
    global _STATE
    with _LOCK:
        _STATE = None
    logger = logging.getLogger(APP_LOGGER)
    for handler in [item for item in logger.handlers if getattr(item, _HANDLER_MARK, False)]:
        logger.removeHandler(handler)
