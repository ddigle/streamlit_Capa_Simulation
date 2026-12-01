# Purpose: 새 서버의 `/api/v1` 창구 묶음 — 응답 봉투 · 공통 머리 · 「나」 창구 · JSON 404 를 둔다.

"""창구 묶음(Streamlit 없는 ASGI 하위 앱).

- **앞머리는 `/api/v1`** 이다(`API_PREFIX` — 창구 계약 틀이 이름을 다시 정하면 여기 한 곳).
  모르는 주소는 이 묶음 스스로 **JSON 404** 를 낸다 — 바깥의 화면 되돌림이 `index.html` 200 으로
  답해 화면이 「성공한 HTML」 을 받는 일이 없게.
- **응답 봉투**는 `{data, alerts, versions}` 다. 사건 알림 글은 서버가 지어 `alerts` 에 싣는다.
- 모든 응답에 `Cache-Control: no-store` · `X-Content-Type-Options: nosniff` · `X-Capa-Api: 1` 을
  단다. 판 머리가 없거나 JSON 이 아니면 새 화면은 「서버가 바뀌었다」 로 읽는다(되돌린 날 Streamlit
  이 모르는 GET 에 `index.html` 을 내는 자리).
- 저장소 · 계산에 닿는 처리기는 **동기 `def`** 로 짓는다 — 스레드 풀 일꾼 하나가 처음부터 끝까지
  돌아 스레드 로컬(등급 깊이 · 감사 깊이 · DB 핀)이 섞이지 않는다.
"""

from __future__ import annotations

from typing import Any, Final

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from capa_simulation.auth import grades, request_context, runtime

API_PREFIX: Final = "/api/v1"
API_HEADERS: Final = (
    (b"cache-control", b"no-store"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-capa-api", b"1"),
)
ALL_METHODS: Final = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"]


def envelope(data: Any, *, status: int = 200) -> JSONResponse:
    """창구 응답 봉투 하나."""
    return JSONResponse({"data": data, "alerts": [], "versions": {}}, status_code=status)


def me(request: Request) -> JSONResponse:
    """「나」 — 신원 · 실제 등급 · 통합인증 모드(화면은 이 값으로 단추를 잠글 뿐, 벽은 서버다)."""
    cfg = runtime.config()
    caller = grades.caller()
    held = request_context.current()
    identity = held.identity if held is not None else None
    return envelope(
        {
            "signed_in": identity is not None,
            "loginid": identity.loginid if identity is not None else None,
            "name": identity.name if identity is not None else None,
            "dept": identity.dept if identity is not None else None,
            "grade": caller.grade,
            "grade_label": grades.GRADE_LABELS[caller.grade],
            "unrestricted": caller.unrestricted,
            "sign_in_ended": caller.ended,
            "sso": cfg.mode.value,
            "operational": cfg.operational,
            "tab": held.tab if held is not None else None,
        }
    )


async def not_found(request: Request) -> JSONResponse:
    return JSONResponse(
        {"data": None, "alerts": [], "versions": {}, "error": "not_found"}, status_code=404
    )


class ApiHeaders:
    """창구 응답마다 공통 머리를 단다(순수 ASGI)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                names = {bytes(key).lower() for key, _value in message.get("headers", [])}
                extra = [(key, value) for key, value in API_HEADERS if key not in names]
                message["headers"] = [*message.get("headers", []), *extra]
            await send(message)

        await self.app(scope, receive, with_headers)


def api_app() -> ASGIApp:
    """`/api/v1` 아래에 꽂는 창구 묶음."""
    routes = [
        Route("/me", me, methods=["GET"]),
        Route("/{rest:path}", not_found, methods=ALL_METHODS),
    ]
    return ApiHeaders(Starlette(routes=routes))
