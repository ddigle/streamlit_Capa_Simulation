# Purpose: 새 서버 통합인증 묶음 — 기동 · 로그인 경로 · 공지 물음 · 문지기 · 창구 401 · 저장 출처.

"""새 서버의 통합인증 묶음(sso 묶음).

지금 진입 파일(`capa_server.py`)이 `start_sso()` 를 부른 뒤 `st.App(routes=sso_routes(),
middleware=sso_middleware())` 로 감싸는 일을 새 서버(`api/host.py`)에도 한다. 지금 앱 파일
(`auth/server.py` · `auth/gate.py` · `auth/web.py`)은 고치지 않고 그대로 부른다 — 환경변수 · 비밀값
(`JWT_SECRET_KEY`) · 공개 주소(`CAPA_PUBLIC_URL`) · 쿠키 이름이 같으므로 지금 입구가 발급한 세션
쿠키를 새 입구가 그대로 받고(HS256 · 서버 상태 없음 — 입구를 바꾸는 날은 지금 앱 재시작과 같다),
콜백 · 로그아웃 주소도 같아 포털 등록을 새로 하지 않는다.

- `start_sso` — 지금 진입 파일의 것 그대로(환경변수를 한 번 읽어 검증하고 로그 처리기를 단 뒤
  비밀값 · 접속 명단을 환경에서 빼고, S3 명단 · 등급 파일을 한 번 읽는다). 진입 스크립트가 앱을 짓기
  **전에** 부른다. 그 뒤로는 비밀값이 환경에 없다(C-DEP 입구의 띄울지 판정은 이것보다 앞이다).
- `sso_routes` — 통합인증 경로 여섯과 공지 물음(`GET /capa/notice`). 새 서버의 `/auth/*` · `/capa/*`
  평문 404 경로보다 앞에 둔다.
- `sso_middleware` — 문지기 `SessionGate` 하나. 맨 바깥에 둔다(아래).
- `WriteMarkGate` — `build_host` 가 늘 다는 쓰기 표지 확인. 문지기가 없는 입구(시험 빌드
  `run_web_server.py --data-dir` — 사내 PC 사본 서버)도 아래 2 를 브라우저가 보낸 쓰기(Origin ·
  `Sec-Fetch-Site` 가 있는 요청)에 건다 — 둘 다 없는 손님(시험 · 재기 도구)은 넘긴다.
- `plug_problem` — 켜짐 · 막힘 설정인데 경로 · 문지기가 꽂히지 않았으면 까닭 한 줄(새 서버 기동
  거절용 — 지금 앱이 「문지기 없이 시작됨」 으로 멈추는 자리의 짝).

**문지기 `SessionGate`.** 안에 지금 문지기 `SsoGate` 를 그대로 쥐고, 창구(`/api` · `/api/…`)의 http
만 스스로 본다. 그 밖(화면 주소 · 결과물 · 상태 검사 · 로그인 경로 · 공지 물음 · 모듈 창의 http ·
websocket)은 `SsoGate` 가 지금과 같이 본다 — 상태 검사만 공개, 쿠키 없는 최상위 탐색은 IdP 로 302,
그 밖 http 는 401, websocket 은 수락 전 닫힘, 막힘은 설정 화면 · 503.

창구 차례:

1. 막힘이면 503 봉투(`sso_unavailable`).
2. 저장 요청(POST · PUT · PATCH · DELETE)은 탭 표지(`X-Capa-Tab` — 새 화면이 모든 창구 요청에
   싣는다)가 꼭 있어야 하고, Origin 이 있으면 공개 주소의 출처, `Sec-Fetch-Site` 가 있으면
   `same-origin` 이어야 한다. 아니면 403 봉투(`cross_origin`)다. 사용자 정의 머리는 같은 출처
   fetch 만 실을 수 있다(폼은 못 싣고, 교차 출처는 사전 요청에서 막힌다). Origin 을 꼭 요구하지 않는
   까닭 — 앞단이 Origin 을 떼면 Origin 만 보는 확인은 모든 저장을 막는다. **꺼짐도 본다**(지금 앱도
   꺼짐에서 websocket 출처를 본다 — Streamlit `enableCORS`). 꺼짐은 Origin 값만 견주지 않는다(공개
   주소가 없을 수 있다 — 탭 표지만으로 다른 사이트의 폼 · text/plain 요청이 막힌다). 세션 쿠키
   검증(HMAC)보다 먼저 본다 — 교차 출처 시도가 세션 유효 여부를 응답 차이로 알아내지 못하게
   (갱신 경로 `web.refresh` 와 같은 차례).
3. 꺼짐이면 여기서 넘긴다(로그인 없이 열림 — 지금 꺼짐과 같다).
4. 세션 쿠키를 검증해(새 요청의 엄격 판정 — 문지기 http 와 같은 `identity_from_cookie_header`)
   신원이 아니면 **늘 401 봉투**(`login_required`)에 까닭 낱말 머리(`X-Capa-Sso-Reason` — 문지기의
   `ended_reason`)다. 탐색으로 보지 않아 IdP 로 302 하지 않는다 — 앞단이 `Sec-Fetch-*` 를 떼면 지금
   문지기는 창구 GET 을 탐색으로 보아 IdP 로 보내고, 화면 fetch 는 교차 출처 오류로 끝난다(공지
   물음이 겪은 일 — `auth/gate.py` 머리 설명).
5. 신원이면 안쪽으로 넘긴다. 신원 칸(`identity_gate.RequestIdentityGate`)이 쿠키를 다시 검증해 칸에
   담고, 판정기(`request_context.api_caller`)가 쓰는 순간 한 번 더 본다.

봉투는 창구 거절 꼴(`error` · `message`)에 창구 공통 머리(`X-Capa-Api: 1` · `no-store` ·
`nosniff`)를 단다 — 화면(`frontend/src/api/client.ts`)이 창구 답으로 읽는다. 출처 거절은 통합인증
사건 한 줄(`api_write_refused` · 까닭 낱말만 — 신원 · 경로 · 머리 값은 싣지 않는다)로 남겨 Admin
「통합인증 점검」 최근 사건에서 보인다(C-DEP 에는 셸 · 로그 창이 없다).

이 모듈은 Streamlit 을 들이지 않는다(지금 진입 파일의 `auth/server.py` 와 같은 꼴).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Mapping, Sequence
from typing import Final

from starlette.middleware import Middleware
from starlette.responses import JSONResponse
from starlette.routing import BaseRoute
from starlette.types import ASGIApp, Receive, Scope, Send

from capa_simulation.api.app import API_HEADERS
from capa_simulation.api.identity_gate import TAB_HEADER, tab_mark
from capa_simulation.auth import names, runtime
from capa_simulation.auth import server as auth_server
from capa_simulation.auth.config import SsoConfig, SsoMode
from capa_simulation.auth.gate import SsoGate, ended_reason, request_headers
from capa_simulation.auth.identity import Identity, identity_from_cookie_header
from capa_simulation.auth.web import CONFIG_TITLE, origin_allowed

API_ROOT: Final = "/api"
WRITE_METHODS: Final = frozenset({"POST", "PUT", "PATCH", "DELETE"})

LOGIN_REQUIRED_CODE: Final = "login_required"
LOGIN_REQUIRED_MESSAGE: Final = "다시 로그인해야 합니다"
CROSS_ORIGIN_CODE: Final = "cross_origin"
CROSS_ORIGIN_MESSAGE: Final = "이 앱 화면에서 보낸 요청이 아니라 받지 않았습니다"
UNAVAILABLE_CODE: Final = "sso_unavailable"
UNAVAILABLE_MESSAGE: Final = CONFIG_TITLE

# 출처 거절의 까닭 낱말(사건 한 줄 · 시험) — 탭 표지 없음 · Origin 다름 · Sec-Fetch-Site 다름.
REFUSED_TAB: Final = "tab"
REFUSED_ORIGIN: Final = "origin"
REFUSED_SITE: Final = "site"
WRITE_REFUSED_EVENT: Final = "api_write_refused"

start_sso = auth_server.start_sso


def is_api_path(path: str) -> bool:
    """창구 주소인가(`/api` · `/api/…` — `/apix` 는 아니다)."""
    return path == API_ROOT or path.startswith(API_ROOT + "/")


def write_origin_problem(headers: Mapping[str, str], cfg: SsoConfig) -> str | None:
    """저장 요청 출처 판정 — 까닭 낱말 또는 None(통과). 머리 이름은 소문자 맵이다
    (`gate.request_headers`). 꺼짐은 Origin 값을 견주지 않는다(모듈 설명 창구 차례 2)."""
    if tab_mark(headers.get(TAB_HEADER)) is None:
        return REFUSED_TAB
    origin = headers.get("origin")
    if cfg.mode is not SsoMode.OFF and origin is not None and not origin_allowed(origin, cfg):
        return REFUSED_ORIGIN
    site = headers.get("sec-fetch-site")
    if site is not None and site != "same-origin":
        return REFUSED_SITE
    return None


def browser_write(headers: Mapping[str, str]) -> bool:
    """브라우저가 보낸 요청인가 — 브라우저는 교차 출처 POST 에 Origin 을, 요즘 것은 모든 요청에
    `Sec-Fetch-Site` 를 싣는다(시험 · 재기 도구 · curl 은 둘 다 싣지 않는다)."""
    return "origin" in headers or "sec-fetch-site" in headers


async def refuse_write(problem: str, scope: Scope, receive: Receive, send: Send) -> None:
    """출처 거절 — 사건 한 줄(까닭 낱말만) + 403 봉투."""
    runtime.record_event(WRITE_REFUSED_EVENT, level=logging.WARNING, reason=problem)
    await api_refusal(403, CROSS_ORIGIN_CODE, CROSS_ORIGIN_MESSAGE)(scope, receive, send)


def api_refusal(status: int, code: str, message: str) -> JSONResponse:
    """창구 거절 봉투 + 창구 공통 머리(`api.app.API_HEADERS`)."""
    response = JSONResponse(
        {"data": None, "alerts": [], "versions": {}, "error": code, "message": message},
        status_code=status,
    )
    for raw_name, raw_value in API_HEADERS:
        response.headers[raw_name.decode("latin-1")] = raw_value.decode("latin-1")
    return response


class SessionGate:
    """새 서버 문지기(순수 ASGI) — 창구는 스스로, 그 밖은 지금 문지기 `SsoGate` 가 본다(모듈 설명).

    만들어질 때 `SsoGate` 를 지어 「문지기 있음」 표지(`runtime.mark_gate_installed`)를 세운다 —
    신원 칸은 그 표지가 없으면 신원을 넘기지 않는다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.sso = SsoGate(app)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not is_api_path(str(scope.get("path", ""))):
            await self.sso(scope, receive, send)
            return
        cfg = runtime.config()
        if cfg.mode is SsoMode.BROKEN:
            await api_refusal(503, UNAVAILABLE_CODE, UNAVAILABLE_MESSAGE)(scope, receive, send)
            return
        headers = request_headers(scope)
        method = str(scope.get("method", "GET")).upper()
        if method in WRITE_METHODS:
            problem = write_origin_problem(headers, cfg)
            if problem is not None:
                await refuse_write(problem, scope, receive, send)
                return
        if cfg.mode is SsoMode.OFF:
            await self.app(scope, receive, send)
            return
        found = identity_from_cookie_header(headers.get("cookie"), cfg, int(time.time()))
        if not isinstance(found, Identity):
            response = api_refusal(401, LOGIN_REQUIRED_CODE, LOGIN_REQUIRED_MESSAGE)
            response.headers[names.REASON_HEADER] = ended_reason(found, cfg)
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


class WriteMarkGate:
    """창구 쓰기 표지 확인(순수 ASGI · 모듈 설명) — 브라우저가 보낸 창구 쓰기(`browser_write`)에
    `write_origin_problem` 을 건다. 문지기(`SessionGate`)가 있으면 같은 판정을 이미 지나 아무 일도
    하지 않는다 — 문지기 없는 입구의 몫이다."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and is_api_path(str(scope.get("path", "")))
            and str(scope.get("method", "GET")).upper() in WRITE_METHODS
        ):
            headers = request_headers(scope)
            if browser_write(headers):
                problem = write_origin_problem(headers, runtime.config())
                if problem is not None:
                    await refuse_write(problem, scope, receive, send)
                    return
        await self.app(scope, receive, send)


def sso_routes() -> list[BaseRoute]:
    """통합인증 경로 여섯과 공지 물음 — 지금 진입 파일의 `auth.server.sso_routes` 그대로."""
    return auth_server.sso_routes()


def sso_middleware() -> list[Middleware]:
    """문지기 하나(`SessionGate`) — 미들웨어 목록 맨 앞(맨 바깥)에 둔다."""
    return [Middleware(SessionGate)]


def plug_problem(routes: Sequence[BaseRoute], middleware: Sequence[Middleware]) -> str | None:
    """켜짐 · 막힘 설정인데 문지기나 콜백 경로가 꽂히지 않았으면 까닭 한 줄, 아니면 None.

    꺼짐은 늘 None 이다(지금 꺼짐과 같다 — 로그인 없이 연다. 쓰기 표지는 문지기가 없어도
    `WriteMarkGate` 가 본다)."""
    cfg = runtime.config()
    if cfg.mode is SsoMode.OFF:
        return None
    if not any(getattr(item, "cls", None) is SessionGate for item in middleware):
        return (
            f"통합인증이 {cfg.mode.value} 인 설정인데 문지기(session_gate.sso_middleware)가 없어"
            " 새 서버를 띄우지 않습니다."
        )
    if not any(getattr(route, "path", None) == names.CALLBACK_PATH for route in routes):
        return (
            f"통합인증이 {cfg.mode.value} 인 설정인데 로그인 경로(session_gate.sso_routes)가 없어"
            " 새 서버를 띄우지 않습니다."
        )
    return None
