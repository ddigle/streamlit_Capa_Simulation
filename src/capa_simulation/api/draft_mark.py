# Purpose: 창구 응답에 탭 편집본 표지 머리(X-Capa-Draft)를 달아 화면이 계산 대상을 고르게 한다.

"""편집본 표지 머리(순수 ASGI).

지금 앱은 계산 화면(HOME · 산출 결과 · Static Capa …)이 세션의 활성 시나리오 — 기준 정보 · 생산
계획에서 적용했으나 저장하지 않은 편집이 쌓인 표 — 로 계산한다. 새 앱은 그 편집본을 서버가 탭마다
하나 든다(`api.scenario_edits`). 화면은 저장 전 편집이 있으면 계산 요청에 `source=draft:<번호>` 를,
없으면 `source=revision:<id>` 를 실어야 한다(상태 설계 2-4 — 「`draft` 또는 `revision` 인자
하나」).

그 고름의 재료를 이 머리가 준다. 탭 머리(`X-Capa-Tab`)를 실은 요청의 응답마다 그 탭 편집본의
「번호.판.리비전」(적용한 편집이 없으면 「-」)을 단다. 판은 어느 화면의 적용이든 오르므로, 화면은
값이 바뀐 때 계산 질의를 낡혀 다시 받는다. 표지는 응답을 보낼 때 읽는다 — 쓰기 창구 응답은 쓴 뒤의
판을 싣는다.
"""

from __future__ import annotations

from typing import Final

from starlette.types import ASGIApp, Message, Receive, Scope, Send

HEADER: Final = b"x-capa-draft"


class DraftMark:
    """응답 머리 `X-Capa-Draft` — 탭 머리를 실은 요청에만."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def with_mark(message: Message) -> None:
            if message["type"] == "http.response.start":
                mark = _mark()
                if mark is not None:
                    message["headers"] = [*message.get("headers", []), (HEADER, mark.encode())]
            await send(message)

        await self.app(scope, receive, with_mark)


def _mark() -> str | None:
    from capa_simulation.api import scenario_edits

    user, tab = scenario_edits.request_who()
    if tab == scenario_edits.NO_TAB:
        return None
    return scenario_edits.mark_of(user, tab)
