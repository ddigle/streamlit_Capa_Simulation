# Purpose: HOME 화면 값 응답 기억이 같은 바이트를 주고 열쇠가 바뀌면 다시 지으며 합류하는지 지킨다.

"""같은 내용 HOME 응답 덩이 기억(`home_view.MEMORY` · `heavy_gate.ResponseMemory` — 장부 J3).

- 같은 질의 · 같은 리비전의 둘째 요청은 계산(`home_view.compute`)을 다시 돌지 않고 첫 요청과
  **바이트로 같은** 본문 · 머리를 받는다.
- 열쇠가 바뀌면 다시 짓는다 — 공용 프로필 저장(쓰기 세대) · 업무 오늘 · 등급 · 보는 조건.
- 편집본(`draft:<번호>`) · 편집이 든 내용 토큰 · 표 CSV 다시 부름 · 문을 지나지 않은 요청은
  기억하지 않는다. 기억 자체(합류 · 상한 · 수명)는 `test_web_heavy_gate` 가 지킨다.
"""

from __future__ import annotations

import datetime
import json
from types import SimpleNamespace
from typing import Any

import pytest
from asgi_driver import http
from starlette.requests import Request

from capa_simulation import settings
from capa_simulation.api import app as api_app_module
from capa_simulation.api import calc_entry, heavy_gate, home_view
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades

HOME = "/api/v1/views/home"


def _host(tmp_path_factory: pytest.TempPathFactory, name: str, *, gate: bool) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다(운영 서버 아님). `gate` 면 창구
    묶음을 무거운 계산 창구 앞 문으로 감싼다(진입 갈래가 꽂을 줄의 흉내)."""
    from capa_simulation.api import host as host_module
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp(name)
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    calc_entry.forget_rechecks()
    real = api_app_module.api_app
    patch = pytest.MonkeyPatch()
    if gate:
        patch.setattr(host_module, "api_app", lambda: heavy_gate.wrap(real(), {}))
    try:
        return create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    finally:
        patch.undo()


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    yield _host(tmp_path_factory, "memorydb", gate=True)
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


@pytest.fixture
def counted(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """`compute` 가 돈 횟수 — 기억을 비우고 시작한다."""
    home_view.MEMORY.clear()
    calls: list[int] = []
    real = home_view.compute

    def spy(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(home_view, "compute", spy)
    return calls


def _get(app: Any, target: str) -> Any:
    response = http(app, "GET", target)
    assert response.status == 200, response.text
    return response


def test_the_second_same_request_is_the_same_bytes_without_computing(
    host: Any, counted: list[int]
) -> None:
    for target in (HOME, f"{HOME}?theme=dark&edp=0", f"{HOME}?lob_view=diff&changed=1&k=3"):
        before = home_view.MEMORY.snapshot()
        first = _get(host, target)
        made = len(counted)
        second = _get(host, target)
        assert len(counted) == made, target
        assert second.body == first.body, target
        assert second.headers == first.headers, target
        after = home_view.MEMORY.snapshot()
        assert (after["hits"] - before["hits"], after["misses"] - before["misses"]) == (1, 1)
    # 질의 이름 차례는 열쇠가 아니다.
    a = _get(host, f"{HOME}?edp=0&theme=dark")
    assert a.body == _get(host, f"{HOME}?theme=dark&edp=0").body


def test_the_answer_from_memory_is_the_answer_a_fresh_build_gives(
    host: Any, counted: list[int]
) -> None:
    remembered = _get(host, f"{HOME}?past=0")
    _get(host, f"{HOME}?past=0")
    home_view.MEMORY.clear()
    fresh = _get(host, f"{HOME}?past=0")
    assert fresh.body == remembered.body
    assert len(counted) == 2


def test_a_profile_write_moves_the_key(host: Any, counted: list[int]) -> None:
    from capa_simulation.persistence.cache import clear_global_summary_note_cache

    _get(host, HOME)
    _get(host, HOME)
    assert len(counted) == 1
    clear_global_summary_note_cache()
    _get(host, HOME)
    assert len(counted) == 2


def test_the_business_day_moves_the_key(
    host: Any, counted: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    first = json.loads(_get(host, HOME).body)
    monkeypatch.setattr(api_app_module, "_wall_today", lambda: datetime.date(2031, 1, 2))
    second = json.loads(_get(host, HOME).body)
    assert len(counted) == 2
    assert second["data"]["meta"]["today"] == "2031-01-02" != first["data"]["meta"]["today"]


def test_another_grade_does_not_share_the_answer(
    host: Any, counted: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    _get(host, HOME)
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    _get(host, HOME)
    _get(host, HOME)
    assert len(counted) == 2


def test_a_stopped_scene_is_not_remembered(
    host: Any, counted: list[int], monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.services import simulation_cache

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 계산 오류")

    monkeypatch.setattr(simulation_cache, "get_home_simulation", broken)
    target = f"{HOME}?past=0&edp=1"
    for _ in range(2):
        blocks = json.loads(_get(host, target).body)["data"]["blocks"]
        assert blocks["home/error"]["code"] == "HM-01"
    assert len(counted) == 2
    assert home_view.MEMORY.snapshot()["entries"] == 0


def test_an_open_gate_keeps_building_every_time(
    tmp_path_factory: pytest.TempPathFactory, counted: list[int]
) -> None:
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    try:
        app = _host(tmp_path_factory, "opendb", gate=False)
        first = _get(app, HOME)
        second = _get(app, HOME)
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
    assert len(counted) == 2
    assert home_view.MEMORY.snapshot()["entries"] == 0
    assert json.loads(first.body)["data"]["blocks"] == json.loads(second.body)["data"]["blocks"]


def _request(query: bytes = b"", *, gated: bool = True) -> Request:
    scope: dict[str, Any] = {
        "type": "http",
        "method": "GET",
        "path": HOME,
        "query_string": query,
        "headers": [],
    }
    if gated:
        scope[heavy_gate.GATED_KEY] = True
    return Request(scope)


def _source(kind: str, token: str) -> Any:
    return SimpleNamespace(
        source=SimpleNamespace(kind=kind),
        content_token=token,
        database="/x/capa_simulation.duckdb",
        revision_id="r1",
        scenario_name="DEMO 시나리오",
        revision_name="DEMO r1",
        revision_no=1,
        reference_version=3,
        official=("r1", 1),
        newer_revision_no=None,
    )


def test_drafts_edited_tokens_and_table_csv_recalls_are_not_remembered() -> None:
    from capa_simulation.api import table_csv
    from capa_simulation.scenario_state import pristine_content_token

    pristine = pristine_content_token(3)
    assert home_view.memory_key(_request(), _source("revision", pristine), (202601, 202612))
    # 문을 지나지 않은 요청(문을 연 서버 · 꽂지 않은 앱)은 지금처럼 짓는다.
    ungated = _request(gated=False)
    assert home_view.memory_key(ungated, _source("revision", pristine), (202601, 202612)) is None
    assert home_view.memory_key(_request(), _source("official", pristine), (202601, 202612))
    assert home_view.memory_key(_request(), _source("draft", pristine), (202601, 202612)) is None
    assert (
        home_view.memory_key(_request(), _source("revision", "edited-1"), (202601, 202612)) is None
    )
    token = table_csv._CAPTURE.set([])
    try:
        assert (
            home_view.memory_key(_request(), _source("revision", pristine), (202601, 202612))
            is None
        )
    finally:
        table_csv._CAPTURE.reset(token)


def test_the_key_reads_the_query_in_any_order_and_the_period_and_official() -> None:
    from capa_simulation.scenario_state import pristine_content_token

    source = _source("revision", pristine_content_token(3))
    one = home_view.memory_key(_request(b"edp=0&theme=dark"), source, (202601, 202612))
    two = home_view.memory_key(_request(b"theme=dark&edp=0"), source, (202601, 202612))
    assert one == two
    assert one != home_view.memory_key(_request(b"theme=dark&edp=1"), source, (202601, 202612))
    assert one != home_view.memory_key(_request(b"edp=0&theme=dark"), source, (202601, 202611))
    moved: Any = SimpleNamespace(**{**vars(source), "official": ("r2", 2)})
    assert one != home_view.memory_key(_request(b"edp=0&theme=dark"), moved, (202601, 202612))
    renamed: Any = SimpleNamespace(**{**vars(source), "revision_name": "DEMO r1 고침"})
    assert one != home_view.memory_key(_request(b"edp=0&theme=dark"), renamed, (202601, 202612))
