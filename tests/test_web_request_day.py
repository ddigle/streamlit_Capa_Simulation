# Purpose: 새 서버가 업무 「오늘」 을 요청마다 한 번 읽어 머리 · 계산이 같은 날을 쓰는지 지킨다.

"""새 서버 업무 오늘 한 자리(`api.app.RequestDay` · `business_today` — R3 ㄷ · 결정 6, D9).

전에는 응답 머리(`served_meta`)와 계산 창구 일곱이 따로 `date.today()` 를 읽어, 같은 요청 안에서도
자정 무렵 머리의 오늘과 계산에 쓴 오늘이 갈릴 수 있었다. 이제 요청이 들어올 때 한 번 읽는다.
"""

from __future__ import annotations

import datetime
import json
from typing import Any

import pytest
from asgi_driver import http
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import app as api_app


def test_one_request_reads_the_business_day_once(monkeypatch: pytest.MonkeyPatch) -> None:
    days = iter(datetime.date(2026, 11, 2) + datetime.timedelta(days=n) for n in range(10))
    monkeypatch.setattr(api_app, "_wall_today", lambda: next(days))

    def route(_request: Request) -> JSONResponse:
        # 머리와 계산이 따로 읽어도(자정을 넘겨도) 같은 날이다.
        first = api_app.served_meta()["today"]
        second = api_app.business_today().isoformat()
        return JSONResponse({"meta": first, "compute": second})

    app = api_app.RequestDay(Starlette(routes=[Route("/day", route)]))
    body: dict[str, Any] = json.loads(http(app, "GET", "/day").body)
    assert body == {"meta": "2026-11-02", "compute": "2026-11-02"}
    # 다음 요청은 새로 읽는다.
    assert json.loads(http(app, "GET", "/day").body)["meta"] == "2026-11-03"


def test_the_served_api_reads_the_day_at_the_door() -> None:
    served = api_app.api_app()
    assert isinstance(getattr(served, "app", None), api_app.RequestDay)
