# Purpose: 창구가 처리 못 한 오류가 봉투 500 이 되고 멈춤 판이 그 파이썬 오류 종류를 적는지 지킨다.

"""T12 — 지금 앱은 화면 본문에서 잡히지 않은 오류를 `run_core_page` 가 그 화면 카드(참고 번호 ·
오류 종류)로 바꾼다. 새 서버는 창구가 처리 못 한 오류를 `UnhandledGate` 가 봉투 500
(`error: "unhandled"` · 오류 종류 · 개발자 몫이면 첫 줄)으로 돌려주고, 바깥 틀이 같은 판을 세워
`/shell/screen-failure` 에 적는다 — 오류 종류는 지금 카드와 같은 `type(exc).__name__`(지금 참고
줄 끝). 읽기(GET · POST 로 받는 읽기 질의)와 쓰기가 같다 — 지금 앱은 화면 본문의 쓰기 오류도 그
화면 카드다.
"""

from __future__ import annotations

import json
from typing import Any

from asgi_driver import http
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Route

from capa_simulation.api.app import ApiHeaders
from capa_simulation.api.host import UnhandledGate


class CatalogLike(ZeroDivisionError):
    """내장 예외를 이은 화면 쪽 오류(duckdb `CatalogException` 같은 것) — 종류는 그 형식
    이름 그대로."""


def _app() -> Any:
    def crash(request: Request) -> JSONResponse:
        raise ZeroDivisionError("0 으로 나눔\n둘째 줄")

    def odd(request: Request) -> JSONResponse:
        raise CatalogLike("이은 오류")

    def fine(request: Request) -> JSONResponse:
        return JSONResponse({"data": {"ok": True}})

    def own500(request: Request) -> JSONResponse:
        return JSONResponse({"data": None, "error": "own"}, status_code=500)

    def streamed(request: Request) -> StreamingResponse:
        async def chunks() -> Any:
            yield b"first"
            raise RuntimeError("열린 뒤 오류")

        return StreamingResponse(chunks())

    def crash_write(request: Request) -> JSONResponse:
        raise ZeroDivisionError("쓰기 중 오류")

    routes = [
        Route("/crash-write", crash_write, methods=["POST"]),
        Route("/crash", crash),
        Route("/odd", odd),
        Route("/fine", fine),
        Route("/own500", own500),
        Route("/streamed", streamed),
    ]
    return ApiHeaders(UnhandledGate(Starlette(routes=routes)))


def test_an_unhandled_error_becomes_an_api_envelope_500_with_its_kind() -> None:
    from capa_simulation.components.page_failure_card import HEADLINE

    answer = http(_app(), "GET", "/crash")
    assert answer.status == 500
    headers = {key.lower(): value for key, value in answer.headers}
    assert headers["x-capa-api"] == "1" and headers["cache-control"] == "no-store"
    body = json.loads(answer.body)
    assert body["data"] is None and body["error"] == "unhandled" and body["message"] == HEADLINE
    # 통합인증이 꺼진 시험 서버는 진단 몫이 누구에게나 선다(지금 developer_notes_visible) — 첫 줄만.
    assert body["failure"] == {"kind": "ZeroDivisionError", "line": "0 으로 나눔"}
    # 지금 page_failure_card 와 같은 type(exc).__name__ — 첫 내장 조상으로 접지 않는다.
    assert json.loads(http(_app(), "GET", "/odd").body)["failure"]["kind"] == "CatalogLike"
    assert http(_app(), "GET", "/fine").status == 200
    # 창구가 스스로 낸 500 봉투(오류 아님)는 그대로 지나간다.
    assert json.loads(http(_app(), "GET", "/own500").body) == {"data": None, "error": "own"}


def test_a_write_or_post_read_error_becomes_the_same_envelope() -> None:
    """쓰기 · POST 로 받는 읽기 질의도 같은 봉투 500 — 지금 앱은 화면 본문의 쓰기 오류도 그
    화면 카드다(T12 b51 · b55)."""
    answer = http(_app(), "POST", "/crash-write")
    assert answer.status == 500
    headers = {key.lower(): value for key, value in answer.headers}
    assert headers["x-capa-api"] == "1"
    body = json.loads(answer.body)
    assert body["error"] == "unhandled"
    assert body["failure"] == {"kind": "ZeroDivisionError", "line": "쓰기 중 오류"}


def test_an_error_after_the_response_opened_is_left_to_the_server() -> None:
    import pytest

    with pytest.raises(RuntimeError):
        http(_app(), "GET", "/streamed")


def test_the_stop_panel_records_python_builtin_kinds_and_folds_the_rest() -> None:
    from capa_simulation import page_failures
    from capa_simulation.api import stop_panel_view
    from capa_simulation.api.app import api_app

    def post(kind: str) -> dict[str, Any]:
        answer = http(
            api_app(),
            "POST",
            "/shell/screen-failure",
            body=json.dumps({"screen": "calculation_result", "kind": kind}).encode(),
            headers={"content-type": "application/json"},
        )
        assert answer.status == 200, answer.body
        data: dict[str, Any] = json.loads(answer.body)["data"]
        return data

    stop_panel_view._BY_TAB.clear()
    stop_panel_view._ISSUED.clear()
    panel = post("ZeroDivisionError")
    assert panel["reference"].endswith(" · ZeroDivisionError")
    assert page_failures.recent_failures()[-1].kind == "ZeroDivisionError"
    assert post("NotAPythonError")["reference"].endswith(" · Error")
    # 이 서버가 봉투에 실어 낸 내장 밖 이름은 그대로 적는다(지금 카드 「CatalogException」
    # 처럼) — 내지 않은 이름은 접는다.
    assert post("CatalogLike")["reference"].endswith(" · Error")
    http(_app(), "GET", "/odd")
    assert post("CatalogLike")["reference"].endswith(" · CatalogLike")
    assert page_failures.recent_failures()[-1].kind == "CatalogLike"
    assert "ZeroDivisionError" in stop_panel_view.PYTHON_KINDS
    assert "Exception" in stop_panel_view.PYTHON_KINDS
    stop_panel_view._BY_TAB.clear()
