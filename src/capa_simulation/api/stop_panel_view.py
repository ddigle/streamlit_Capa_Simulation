# Purpose: 화면 오류 멈춤 판 창구 — 잡은 화면 오류를 참고 번호로 적고 판 글을 지어 돌려준다.

"""화면 오류 멈춤 판(`POST /api/v1/shell/screen-failure`) — 지금 `page_failure_card` 의 새 판.

지금 앱은 코어 화면 본문에서 잡히지 않은 오류를 그 화면 자리의 카드 하나로 세운다(앱 안 멈춤 판의 한
꼴 `stop_panel` — 경고 띠 → 주 단추 「다시 시도」 → 문의 줄 → 참고 줄 → 접힌 「개발자용 진단」).
새 앱은 화면을 브라우저가 그리므로 화면이 넘어지는 자리는 화면 칸의 오류 울타리(`ScreenHost`)다.
울타리가 오류를 잡으면 이 창구에 화면 id · 오류 종류 · 첫 줄 · 위치(부품 차례)를 보내고, 서버가
지금과 같은 기록(`page_failures` — 참고 번호 · 시각 · 화면 · 종류만, 본문 없음)과 서버
로그(참고 번호와 원문)를 남긴 뒤 판 글을 지어 돌려준다(결정 4 — 문장은 서버가 짓는다).

- **글** — 띠 · 주 단추 · 문의 줄 · 참고 줄은 지금 상수(`page_failure_card.HEADLINE` ·
  `stop_panel.RETRY_LABEL` · `stop_panel.contact_caption` · `stop_panel.reference_line`)를 그대로
  부른다. 참고 줄의 시각은 실패를 적은 순간이다(`AD-22` 와 같은 순간 — 지금과 같다).
- **접힌 진단** — 개발자 몫에만 싣는다. 판정은 지금 `admin_view.developer_notes_visible` 과 같은
  갈래를 새 서버 판정으로 옮긴 것이다 — 운영 아닌 서버의 통합인증 켜짐이면 실제 개발자
  (`admin_walls.real_developer`), 그 밖은 `diag.full` 등급(통합인증이 꺼진 시험 서버는 누구나).
  진단 줄 꼴은 지금 `page_failure_card.diagnostic_lines` 와 같다(화면 · 오류 · 위치) — 위치는
  파이썬 프레임 대신 브라우저가 보낸 부품 차례다.
- **화면 이름 · 주소**는 브라우저 글을 믿지 않고 껍데기 선언(`shell_manifest.screens_by_id`)에서
  고른다. 선언되지 않은 화면 id 는 고정 글(`UNDECLARED_SCREEN`)로 적고, 오류 종류도 알려진 이름
  (`KNOWN_KINDS`) 밖이면 「Error」 로 접는다 — `page_failures` 의 실패 쌍(알림 지문)이 「코어 화면
  수 × 예외 형식 수라 끝이 있다」 는 불변식을 지키고, 꾸민 화면 이름이 기록 · 알림에 서지 않게.
  같은 (사람, 탭)이 짧은 사이에 거듭 보내면(`WINDOW_LIMIT` — 오류 고리 · 꾸민 요청) 새로 적지 않고
  그 탭의 마지막 기록(참고 번호)으로 판을 세운다.
- **창구가 처리 못 한 오류**(T12) — 화면 창구가 처리 못 한 오류(지금 앱이라면 화면 본문에서
  잡히지 않아 `run_core_page` 가 카드로 바꾸는 오류)는 `UnhandledGate`(host)가 봉투 500
  (`error: "unhandled"` · 오류 종류 · 개발자 몫이면 첫 줄 — `unhandled_body`)으로 돌려주고,
  바깥 틀이 그 화면 몫 질의 · 쓰기의 이 실패를 보면 같은 판을 세워 이 창구에 적는다. 오류 종류는
  지금 카드와 같은 `type(exc).__name__`(「ZeroDivisionError」 · 「CatalogException」 등)이다
  — 파이썬 내장 예외 이름(`PYTHON_KINDS`)과 이 서버가 봉투에 실어 내보낸 이름(`_ISSUED` —
  상한 `ISSUED_LIMIT`)만 그대로 적고, 그 밖은 「Error」 로 접는다(브라우저가 꾸민 이름은
  기록에 서지 않고, 이 프로세스가 실제로 낸 예외 형식 수라 실패 쌍 불변식 그대로).
- 개발자 상태 알림 `AD-22` 는 지금처럼 시작 점검 알림이 설 수 있는 서버(CD — `start_check_alert_
  possible`)에서만 서는데, 새 서버에는 아직 알림 상태 칸이 없어 싣지 않는다(시험 빌드 — 기록은
  같은 `page_failures` 에 남는다).
"""

from __future__ import annotations

import builtins
import logging
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

if TYPE_CHECKING:
    from capa_simulation.page_failures import PageFailure

# 브라우저가 보내는 값의 상한 — 오류 종류 이름 · 첫 줄 · 위치 줄 수 · 줄 길이.
KIND_LIMIT: Final = 80
LINE_LIMIT: Final = 200
FRAME_COUNT: Final = 12
# 그대로 적는 오류 종류 — 브라우저 내장 오류와 새 앱이 던지는 이름. 그 밖은 「Error」.
KNOWN_KINDS: Final = frozenset(
    {
        "Error",
        "TypeError",
        "ReferenceError",
        "RangeError",
        "SyntaxError",
        "URIError",
        "EvalError",
        "AggregateError",
        "InternalError",
        "DOMException",
        "ApiError",
        "ChunkLoadError",
    }
)
# 창구가 처리 못 한 오류(서버 파이썬 예외)의 종류 — 내장 예외 이름(끝이 있는 집합)만 그대로 적는다.
PYTHON_KINDS: Final = frozenset(
    name
    for name in dir(builtins)
    if isinstance(getattr(builtins, name), type)
    and issubclass(getattr(builtins, name), BaseException)
)
# 창구가 처리 못 한 오류의 봉투 코드(바깥 틀 `ApiError.code`).
UNHANDLED_CODE: Final = "unhandled"
# 봉투에 실어 내보낸 오류 종류 이름(내장 밖 — duckdb · pandas 오류 등)을 들고 있을 상한
# (오래된 것부터 버린다).
ISSUED_LIMIT: Final = 256
# 껍데기 선언에 없는 화면(모듈 화면 자리 등)을 적는 이름 — 브라우저가 보낸 id 는 서버 로그에만.
UNDECLARED_SCREEN: Final = "모듈 화면"
# 같은 (사람, 탭)의 짧은 사이 기록 상한과, 그 셈을 드는 탭 수 상한(오래된 탭부터 버린다).
WINDOW_SECONDS: Final = 60.0
WINDOW_LIMIT: Final = 10
TAB_SLOTS: Final = 256
_LOGGER = logging.getLogger(__name__)
_LOCK = threading.Lock()
_BY_TAB: OrderedDict[tuple[str, str], tuple[deque[float], PageFailure]] = OrderedDict()
_ISSUED: OrderedDict[str, None] = OrderedDict()


def _clip(value: Any, limit: int) -> str:
    text = str(value or "").strip()
    return text.splitlines()[0][:limit] if text else ""


def _word(value: Any) -> str:
    return "".join(ch for ch in _clip(value, KIND_LIMIT) if ch.isalnum() or ch == "_")


def _issued(name: str) -> bool:
    with _LOCK:
        return name in _ISSUED


def _kind(value: Any) -> str:
    """오류 종류 이름 — 낱말 글자만(참고 줄 끝에 누구에게나 보이는 값이다). 알려진 이름
    (`KNOWN_KINDS` · `PYTHON_KINDS` · 이 서버가 봉투에 실어 낸 이름 `_ISSUED`) 밖이거나 비면
    「Error」."""
    text = _word(value)
    return text if text in KNOWN_KINDS or text in PYTHON_KINDS or _issued(text) else "Error"


def issue_kind(error: BaseException) -> str:
    """봉투에 실을 오류 종류 — 지금 카드와 같은 `type(exc).__name__`(낱말 글자만, 비면
    「Exception」).
    내장 밖 이름은 `_ISSUED` 에 들어 판이 그 이름을 되받아 적을 수 있다(상한 `ISSUED_LIMIT`)."""
    name = _word(type(error).__name__) or "Exception"
    if name not in PYTHON_KINDS:
        with _LOCK:
            _ISSUED[name] = None
            _ISSUED.move_to_end(name)
            while len(_ISSUED) > ISSUED_LIMIT:
                _ISSUED.popitem(last=False)
    return name


def _record_once(page: str, href: str, kind: str) -> PageFailure:
    """`page_failures` 에 하나 적는다 — 같은 (사람, 탭)이 `WINDOW_SECONDS` 안에 `WINDOW_LIMIT` 번을
    넘겨 보내면 적지 않고 그 탭의 마지막 기록을 돌려준다(건수가 꾸민 요청으로 부풀지 않게)."""
    from capa_simulation import page_failures
    from capa_simulation.api.space_draft import who

    slot = who()
    now = time.monotonic()
    with _LOCK:
        held = _BY_TAB.get(slot)
        if held is not None:
            stamps, last = held
            while stamps and now - stamps[0] > WINDOW_SECONDS:
                stamps.popleft()
            if len(stamps) >= WINDOW_LIMIT:
                _BY_TAB.move_to_end(slot)
                return last
    failure = page_failures.record_failure(page=page, href=href, kind=kind)
    with _LOCK:
        stamps = _BY_TAB[slot][0] if slot in _BY_TAB else deque()
        stamps.append(now)
        _BY_TAB[slot] = (stamps, failure)
        _BY_TAB.move_to_end(slot)
        while len(_BY_TAB) > TAB_SLOTS:
            _BY_TAB.popitem(last=False)
    return failure


def fold_visible() -> bool:
    """접힌 「개발자용 진단」 을 싣나 — 지금 `admin_view.developer_notes_visible` 의 새 판정."""
    from capa_simulation.api import admin_walls
    from capa_simulation.auth import request_context, runtime
    from capa_simulation.auth.config import SsoMode

    try:
        cfg = runtime.config()
        if not cfg.operational and cfg.mode is SsoMode.ON:
            return admin_walls.real_developer()
        return request_context.screen_allowed("diag.full")
    except Exception:  # noqa: BLE001 — 판이 마지막 자리라 닫힌 쪽(진단 없음)으로 물러선다
        return False


def unhandled_body(error: BaseException) -> dict[str, Any]:
    """창구가 처리 못 한 오류의 봉투(500) — 띠 글 · 오류 종류(지금 카드와 같은
    `type(exc).__name__` — `issue_kind`) · 개발자 몫이면 첫 줄. 바깥 틀이 이 종류 · 첫 줄로 판을
    세워 `record` 에 적는다(지금 `page_failure_card._record` 의 종류 · 진단 첫 줄)."""
    from capa_simulation.components.page_failure_card import HEADLINE, first_line

    kind = issue_kind(error)
    return {
        "data": None,
        "alerts": [],
        "versions": {},
        "error": UNHANDLED_CODE,
        "message": HEADLINE,
        "failure": {"kind": kind, "line": first_line(error) if fold_visible() else ""},
    }


def record(body: Mapping[str, Any]) -> dict[str, Any]:
    """실패 하나를 적고 판 글을 짓는다."""
    from capa_simulation.api import shell_manifest
    from capa_simulation.components.diagnostic_copy import (
        ADMIN_DIAGNOSTIC_LABEL,
        COPIED_MESSAGE,
        COPY_LABEL,
        COPY_TITLE,
        MANUAL_MESSAGE,
        diagnostic_text,
    )
    from capa_simulation.components.page_failure_card import HEADLINE
    from capa_simulation.components.stop_panel import CONTACT_PREFIX, RETRY_LABEL, reference_line
    from capa_simulation.settings import app_contact_email

    screen = _clip(body.get("screen"), LINE_LIMIT)
    declared = shell_manifest.screens_by_id().get(screen)
    page = str(declared["title"]) if declared else UNDECLARED_SCREEN
    href = str(declared["href"]) if declared else ""
    kind = _kind(body.get("kind"))
    message = _clip(body.get("message"), LINE_LIMIT)
    raw_frames = body.get("frames")
    frames = [
        _clip(frame, LINE_LIMIT)
        for frame in (raw_frames if isinstance(raw_frames, list) else [])[:FRAME_COUNT]
        if _clip(frame, LINE_LIMIT)
    ]
    failure = _record_once(page, href, kind)
    _LOGGER.error(
        "새 앱 화면 %s 실패 — 참고 번호 %s · %s: %s · %s",
        href or (screen if not declared else page),
        failure.ref,
        kind,
        message,
        " < ".join(frames),
    )
    # 참고 줄은 적힌 기록 그대로 — 상한 뒤 마지막 기록을 다시 쓴 판도 그 번호 · 종류와 짝이 맞는다.
    reference = f"{reference_line(failure.ref, now=failure.epoch)} · {failure.kind}"
    # 문의 줄 — 메일만(창구 글은 로그인 · 접속 멈춤만 싣는다 — 지금 `render_stop_footer` 와 같다).
    email = app_contact_email()
    fold: dict[str, Any] | None = None
    if fold_visible():
        lines = [
            f"화면 · {page or href or '-'}",
            f"오류 · {kind}" + (f": {message}" if message else ""),
        ]
        if frames:
            lines.append("위치")
            lines.extend(f"  {frame}" for frame in frames)
        fold = {
            "label": ADMIN_DIAGNOSTIC_LABEL,
            "copy": COPY_LABEL,
            "copyTitle": COPY_TITLE,
            "copied": COPIED_MESSAGE,
            "manual": MANUAL_MESSAGE,
            "text": diagnostic_text(HEADLINE, [reference], lines),
            "body": "\n\n".join(["\n".join([reference]), "\n".join(lines)]),
        }
    return {
        "headline": HEADLINE,
        "icon": "error",
        "retry": RETRY_LABEL,
        "contact": {"prefix": CONTACT_PREFIX, "email": email} if email else None,
        "reference": reference,
        "ref": failure.ref,
        "fold": fold,
    }


async def screen_failure_route(request: Request) -> JSONResponse:
    """POST /shell/screen-failure — 본문 {screen, kind, message, frames}."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope, refusal
    from capa_simulation.api.write_gate import BodyError, json_body

    try:
        body = await json_body(request)
    except BodyError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(await run_in_threadpool(record, body))


ROUTES: Final = [Route("/shell/screen-failure", screen_failure_route, methods=["POST"])]
