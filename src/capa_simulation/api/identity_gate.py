# Purpose: 새 서버 요청마다 신원 칸을 담고 끝에 되돌리는 문지기 자리(통합인증 꺼짐 개발 길)다.

"""신원 칸 미들웨어(순수 ASGI).

지금 문지기(`auth/gate.py`)는 쿠키를 검증하고 그 신원을 버린다. 새 서버는 그 안쪽에 이 미들웨어를
두어 요청마다 신원 칸(`auth/request_context`)을 담는다. 이번 판은 **통합인증 꺼짐 개발 길만** 짓는다
— 지금 앱과 같은 뜻으로 로그인 없이 열리고 칸의 신원은 비며(판정기가 「운영 아님 → 제한 없음」 ·
「켜짐 아님 → 관리자」 로 먼저 가른다), 새 화면이 싣는 탭 표지(`X-Capa-Tab`)만 담는다. 켜짐에서
문지기가 검증한 신원을 넘기는 일은 문지기를 고치는 다음 몫이라, 새 서버는 켜짐 · 막힘 설정이면
아예 뜨지 않는다(`host.create_host`).

http 만 본다. 칸은 `finally` 로 되돌린다 — 응답을 보내다 끊겨도 다음 요청에 남지 않는다.
"""

from __future__ import annotations

import re
from typing import Final

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from capa_simulation.auth.request_context import RequestIdentity, bound

TAB_HEADER: Final = "x-capa-tab"
# 탭 표지 꼴 — 브라우저가 지은 짧은 id(sessionStorage). 꼴 밖이면 없는 것으로 본다.
_TAB_PATTERN: Final = re.compile(r"[A-Za-z0-9_-]{1,64}")


def tab_mark(raw: str | None) -> str | None:
    """머리 값이 탭 표지 꼴이면 그 값, 아니면 None."""
    if raw is None:
        return None
    value = raw.strip()
    return value if _TAB_PATTERN.fullmatch(value) else None


class RequestIdentityGate:
    """요청마다 신원 칸을 담는다(통합인증 꺼짐 — 신원 없음 + 탭 표지)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        held = RequestIdentity(identity=None, tab=tab_mark(Headers(scope=scope).get(TAB_HEADER)))
        with bound(held):
            await self.app(scope, receive, send)
