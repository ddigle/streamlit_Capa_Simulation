# Purpose: 새 서버 「DB 등록」 DB 조회 길(목록 · 검색 · 고르기 · 저장 · 거부)을 가짜 BDQ 로 지킨다.

"""새 서버 「DB 등록」 의 DB 조회 길(`api.scenario_register` — 장부 H3).

사내 BigDataQuery 대신 가짜(시험 대역)를 끼운다 — 목록 조회(`fetch_simulation_catalog`)는 합성 목록
(`DEMO-*` 코드)을, 상세 조회 공급자(`BigDataQueryCoreDataProvider`)는 내장 시드 원천을 돌려주고 부른
기간 · 이름을 남긴다. 설정 판정(조회 SQL · 패키지 · CUSTOM 원천 표)은 「다 섬」 으로 끼운다. 그 밖은
지금 판정 · 저장 함수 그대로이고, 저장 뒤 저장소를 직접 읽어 지금 앱이 읽는 자리와 같은지 본다.

- 탭마다(`X-Capa-Tab`) 목록 칸이 따로라 시험마다 새 탭 표지를 쓴다.
- 거부 글은 지금 화면(`_save_scenario` · `_submitted_detail_window`)의 글 그대로다(굵게 표지만
  걷음) — 원문과 맞대는 시험이 따로 있다.
"""

from __future__ import annotations

import inspect
import json
import re
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, scenario_register
from capa_simulation.api.host import create_host
from capa_simulation.auth import grades, request_context
from capa_simulation.components import bigdataquery_registration as bq
from capa_simulation.components.source_csv_registration import SAME_NAME_TEXT
from capa_simulation.io import bigdataquery_catalog, company_bigdataquery_adapter
from capa_simulation.io.core_data_source import CoreDataBatch
from capa_simulation.page_bootstrap import bootstrap_error_message
from capa_simulation.services.bigdataquery_catalog_view import (
    DISPLAY_COLUMNS,
    UNSAVABLE_REASON,
)
from capa_simulation.services.builtin_seed import build_builtin_seed_dataset
from capa_simulation.services.custom_source_check import CELL_COLUMNS, CustomSourceCheck

BASE = "/api/v1/scenario-mgmt/register"
WINDOW = {"start": "2026-08-01", "end": "2026-09-30"}
# (시뮬레이션명, 코드, PLAN명, PLAN 코드, 원천 등록시각) — 같은 코드 · PLAN 의 옛 줄 하나(가장 이른
# 날), 같은 코드의 다른 PLAN 하나, 저장할 수 없는 코드(빈칸) 하나.
CATALOG = (
    ("DEMO 시뮬 41", "DEMO-SIM-41", "PLAN A", "PLAN-A", "2026-09-02 03:04:05"),
    ("DEMO 시뮬 41", "DEMO-SIM-41", "PLAN A", "PLAN-A", "2026-08-30 01:00:00"),
    ("DEMO 시뮬 41", "DEMO-SIM-41", "PLAN B", "PLAN-B", "2026-09-01 10:00:00"),
    ("DEMO 시뮬 42", "DEMO-SIM-42", "PLAN A", "PLAN-A", "2026-09-05 09:00:00"),
    ("DEMO 깨진 코드", "DEMO SIM 43", "PLAN A", "PLAN-A", "2026-09-06 09:00:00"),
)


@dataclass
class FakeBigDataQuery:
    """가짜 BigDataQuery — 목록 · 상세 조회가 부른 기간과 공급자 인자를 남긴다."""

    catalog: pd.DataFrame
    catalog_windows: list[str] = field(default_factory=list)
    providers: list[dict[str, Any]] = field(default_factory=list)
    fetched: list[str] = field(default_factory=list)
    custom_check: CustomSourceCheck | None = None
    catalog_error: Exception | None = None
    fetch_error: Exception | None = None

    def fetch_catalog(self, window: Any) -> pd.DataFrame:
        self.catalog_windows.append(window.label())
        if self.catalog_error is not None:
            raise self.catalog_error
        return self.catalog.copy()

    def provider_class(self) -> type:
        fake = self

        class FakeProvider:
            def __init__(self, **kwargs: Any) -> None:
                fake.providers.append(kwargs)
                self._name = kwargs["simulation_name"]
                self._registered_at = kwargs["source_registered_at"]

            def fetch(self, simulation_code: str) -> CoreDataBatch:
                fake.fetched.append(simulation_code)
                if fake.fetch_error is not None:
                    raise fake.fetch_error
                return CoreDataBatch(
                    simulation_code=simulation_code,
                    simulation_name=self._name,
                    source_type="BIGDATAQUERY",
                    frame=build_builtin_seed_dataset().source_data.copy(),
                    source_registered_at=self._registered_at,
                    custom_check=fake.custom_check,
                )

        return FakeProvider


@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("regdb_db")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    # 첫 계산 요청이 내장 시드를 공식버전으로 세운다.
    assert http(app, "GET", "/api/v1/views/scenario-management").status == 200
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeBigDataQuery:
    frame = pd.DataFrame(
        CATALOG,
        columns=["simulation_name", "simulation_code", "plan_name", "plan_code", "regist_data"],
    )
    bdq = FakeBigDataQuery(frame)
    monkeypatch.setattr(bigdataquery_catalog, "fetch_simulation_catalog", bdq.fetch_catalog)
    monkeypatch.setattr(bigdataquery_catalog, "is_bigdataquery_catalog_configured", lambda: True)
    adapter = company_bigdataquery_adapter
    monkeypatch.setattr(adapter, "is_bigdataquery_adapter_configured", lambda: True)
    monkeypatch.setattr(adapter, "is_bigdataquery_package_available", lambda: True)
    monkeypatch.setattr(adapter, "custom_source_problem", lambda: None)
    monkeypatch.setattr(adapter, "BigDataQueryCoreDataProvider", bdq.provider_class())
    return bdq


@pytest.fixture
def tab() -> dict[str, str]:
    """시험마다 새 브라우저 탭(목록 칸이 탭마다 따로)."""
    return {"x-capa-tab": f"t-{uuid.uuid4().hex[:12]}"}


def _post(
    app: Any, path: str, payload: dict[str, Any], tab: dict[str, str]
) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        "POST",
        f"{BASE}{path}",
        headers={"content-type": "application/json", **tab},
        body=json.dumps(payload).encode("utf-8"),
    )
    body = json.loads(response.body)
    refused = (body.get("data") or {}).get("refused") if response.status == 200 else None
    if refused:
        return int(refused["status"]), {"error": refused["code"], "message": refused["message"]}
    return response.status, body["data"]


def _repository() -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    return get_scenario_repository(str(settings.DUCKDB_PATH.resolve()))


def _signature(code: str, plan: str, registered_at: str) -> str:
    return f"{code}|{plan}|{registered_at}"


def _listed(app: Any, tab: dict[str, str], **search: str) -> dict[str, Any]:
    status, data = _post(app, "/catalog", {**WINDOW, **search}, tab)
    assert status == 200, data
    listing: dict[str, Any] = data["listing"]
    return listing


def _form(code: str, name: str, **extra: str) -> dict[str, str]:
    return {
        "code": code,
        "source_name": name,
        "scenario_name": f"{name} ({code})",
        "revision_name": "초기 리비전",
        "registered_at": "",
        "note": "",
        "detail_start": "",
        "detail_end": "",
        **extra,
    }


def test_the_configured_tab_opens_the_db_save_and_carries_the_list_texts(
    host: Any, fake: FakeBigDataQuery
) -> None:
    response = http(host, "GET", BASE)
    db = json.loads(response.body)["data"]["texts"]["db"]
    assert db["save_locked"] is None and db["query_locked"] is None
    assert db["search_label"] == "검색" and db["search_help"] == bq.CATALOG_KEYWORD_HELP
    assert db["scope_label"] == "표시 범위" and db["scopes"] == ["전체", "미등록만", "등록됨만"]
    assert db["hidden_help"] == bq.PICK_HIDDEN_HELP and db["unsavable"] == UNSAVABLE_REASON
    assert db["list_height"] == bq.CATALOG_LIST_HEIGHT_PX
    # 새 화면 낱말(보드 MB-RESET ④ 나 — 지금 앱은 「선택 해제 · 폼 초기화」).
    assert db["reset"] == "선택 해제 · 입력 지우기"


def test_the_catalog_lists_code_plan_rows_newest_first_and_holds_them_for_the_tab(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    listing = _listed(host, tab)

    assert fake.catalog_windows == ["2026-08-01 ~ 2026-09-30"]
    assert re.fullmatch(
        r"2026-08-01 ~ 2026-09-30 · \d\d:\d\d:\d\d 조회 · 코드·PLAN 기준 4건", listing["caption"]
    )
    table = listing["table"]
    assert [column["name"] for column in table["columns"]] == list(DISPLAY_COLUMNS)
    codes = [row[2]["text"] for row in table["rows"]]
    assert codes == ["DEMO SIM 43", "DEMO-SIM-42", "DEMO-SIM-41", "DEMO-SIM-41"]
    assert [row[1]["text"] for row in table["rows"]] == ["불가", "가능", "가능", "가능"]
    assert listing["savable"] == [False, True, True, True]
    assert listing["signatures"][2] == _signature("DEMO-SIM-41", "PLAN-A", "2026-09-02 03:04:05")
    assert listing["picked"] is None and listing["hidden"] is False and listing["busy"] is None
    # 다른 탭은 이 목록을 보지 않는다.
    status, data = _post(host, "/catalog/view", {}, {"x-capa-tab": "t-other"})
    assert status == 200 and data["listing"] is None


def test_search_and_scope_narrow_the_held_list_with_the_current_filter(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    _listed(host, tab)

    def view(**search: str) -> dict[str, Any]:
        status, data = _post(host, "/catalog/view", search, tab)
        assert status == 200
        listing: dict[str, Any] = data["listing"]
        return listing

    narrowed = view(keyword="plan-b")
    assert [row[4]["text"] for row in narrowed["table"]["rows"]] == ["PLAN-B"]
    both = view(keyword="demo-sim-41 plan")  # 공백은 AND
    assert len(both["table"]["rows"]) == 2
    none = view(keyword="zzz")
    assert none["table"] is None and none["empty"] == "검색 조건에 맞는 코드가 없습니다."
    assert none["searchable"] is True
    registered = view(scope="등록됨만")
    assert registered["empty"] == "검색 조건에 맞는 코드가 없습니다."
    assert len(fake.catalog_windows) == 1, "검색 · 표시 범위는 사내 조회를 다시 하지 않는다"


def test_an_empty_period_says_so_without_the_search_box(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    fake.catalog = fake.catalog.iloc[0:0]
    listing = _listed(host, tab)
    assert listing["empty"] == "이 기간에는 시뮬레이션 코드가 없습니다."
    assert listing["searchable"] is False and listing["table"] is None


def test_a_failed_catalog_query_refuses_and_keeps_the_previous_list(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    first = _listed(host, tab)
    fake.catalog_error = RuntimeError("BigDataQuery 목록 조회 실패(합성)")
    status, data = _post(host, "/catalog", WINDOW, tab)
    assert status == 502 and data["error"] == "catalog_failed"
    status, kept = _post(host, "/catalog/view", {}, tab)
    assert kept["listing"]["caption"] == first["caption"]


def test_picking_a_row_prefills_the_form_and_the_detail_window_from_the_whole_code(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    _listed(host, tab)
    signature = _signature("DEMO-SIM-41", "PLAN-A", "2026-09-02 03:04:05")

    status, data = _post(host, "/catalog/pick", {"signature": signature}, tab)

    assert status == 200
    pick = data["pick"]
    assert pick["fresh"] is True and pick["savable"] is True
    assert pick["prefill"] == {
        "simulation_code": "DEMO-SIM-41",
        "source_name": "DEMO 시뮬 41",
        "scenario_name": "DEMO 시뮬 41 (DEMO-SIM-41)",
        "revision_name": "초기 리비전",
        "registered_at": "2026-09-02 03:04:05",
        "note": "원천 PLAN PLAN A(PLAN-A) · 목록 조회기간 2026-08-01 ~ 2026-09-30",
    }
    # 상세 조회 기본 창은 코드 전체(PLAN 가리지 않음)의 가장 이른 날 7일 전 ~ 가장 늦은 날 3일 뒤.
    assert pick["detail"] == ["2026-08-23", "2026-09-05"]
    assert pick["span_line"] == "고른 코드의 원천 등록일 · 2026-08-30 ~ 2026-09-02"

    assert _post(host, "/catalog/view", {}, tab)[1]["listing"]["picked"] == 2
    hidden = _post(host, "/catalog/view", {"keyword": "42"}, tab)[1]["listing"]
    assert hidden["picked"] is None and hidden["hidden"] is True
    again = _post(host, "/catalog/pick", {"signature": signature}, tab)[1]["pick"]
    assert again["fresh"] is False and "prefill" not in again
    assert _post(host, "/catalog/pick", {"signature": ""}, tab)[1]["pick"] is None
    assert _post(host, "/catalog/view", {}, tab)[1]["listing"]["picked"] is None


def test_the_db_save_queries_the_detail_window_and_stores_a_new_scenario(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    _listed(host, tab)
    signature = _signature("DEMO-SIM-42", "PLAN-A", "2026-09-05 09:00:00")
    pick = _post(host, "/catalog/pick", {"signature": signature}, tab)[1]["pick"]
    prefill = pick["prefill"]
    before = len(_repository().list_scenarios(include_archived=True))

    status, data = _post(
        host,
        "/db/save",
        {
            "code": prefill["simulation_code"],
            "source_name": prefill["source_name"],
            "scenario_name": prefill["scenario_name"],
            "revision_name": prefill["revision_name"],
            "registered_at": prefill["registered_at"],
            "note": prefill["note"],
            "detail_start": pick["detail"][0],
            "detail_end": pick["detail"][1],
        },
        tab,
    )

    assert status == 200, data
    assert fake.fetched == ["DEMO-SIM-42"]
    window = fake.providers[-1]["window"]
    assert (window.start_date.isoformat(), window.end_date.isoformat()) == tuple(pick["detail"])
    assert fake.providers[-1]["simulation_name"] == "DEMO 시뮬 42"
    scenarios = _repository().list_scenarios(include_archived=True)
    assert len(scenarios) == before + 1
    saved = next(item for item in scenarios if item.scenario_name == prefill["scenario_name"])
    assert str(saved.source_simulation_code) == "DEMO-SIM-42"
    assert data["notices"][0]["kind"] == "success"
    assert data["notices"][0]["text"].endswith("올렸습니다.")
    assert data["revision_id"] and data["scenario_id"] == saved.scenario_id
    # 목록은 남고 고름은 비었다 — 저장한 코드는 「등록됨」 으로 다시 센다.
    listing = _post(host, "/catalog/view", {}, tab)[1]["listing"]
    assert listing["picked"] is None and listing["hidden"] is False
    registered = {row[2]["text"]: row[0]["text"] for row in listing["table"]["rows"]}
    assert registered["DEMO-SIM-42"] == "등록됨" and registered["DEMO-SIM-41"] == "미등록"


@dataclass(frozen=True)
class Refusal:
    pick: str | None
    form: dict[str, str]
    status: int
    code: str
    message: str


REFUSALS: dict[str, Refusal] = {
    "빈 필수 칸 · 기간도 없음": Refusal(
        None,
        _form("", "", scenario_name=""),
        422,
        "missing_fields",
        "필수 칸이 비어 있습니다: 조회할 시뮬레이션 코드, 원천 시뮬레이션명, 저장할 시나리오명, "
        f"{bq.DETAIL_WINDOW_FIELDS}",
    ),
    "등록시점 꼴": Refusal(
        None,
        _form("DEMO-SIM-50", "DEMO 50", registered_at="2026/09/02"),
        422,
        "bad_registered_at",
        bootstrap_error_message(
            ValueError("원천 DB 등록시점은 YYYY-MM-DD HH:MM:SS 형식이어야 합니다.")
        ),
    ),
    "기간 한쪽만": Refusal(
        None,
        _form("DEMO-SIM-50", "DEMO 50", detail_start="2026-09-01"),
        422,
        "half_detail_window",
        scenario_register.DETAIL_HALF_TEXT,
    ),
    "기간 거꾸로": Refusal(
        None,
        _form("DEMO-SIM-50", "DEMO 50", detail_start="2026-09-05", detail_end="2026-09-01"),
        422,
        "bad_detail_window",
        scenario_register.DETAIL_ORDER_TEXT,
    ),
    "기간 · 등록시점 둘 다 없음": Refusal(
        None,
        _form("DEMO-SIM-50", "DEMO 50"),
        422,
        "missing_detail_window",
        scenario_register.DETAIL_MISSING_TEXT,
    ),
    "다른 코드에 고른 행의 등록시점": Refusal(
        _signature("DEMO-SIM-41", "PLAN-A", "2026-09-02 03:04:05"),
        _form("DEMO-SIM-50", "DEMO 50", registered_at="2026-09-02 03:04:05"),
        422,
        "other_registered_at",
        "「원천 DB 등록시점」이 목록에서 고른 다른 코드의 값 그대로입니다. 코드를 바꿨으면 이 "
        "코드의 등록시점으로 고치거나 비우세요.",
    ),
    "다른 코드에 고른 행의 기간": Refusal(
        _signature("DEMO-SIM-41", "PLAN-A", "2026-09-02 03:04:05"),
        _form("DEMO-SIM-50", "DEMO 50", detail_start="2026-08-23", detail_end="2026-09-05"),
        422,
        "other_detail_window",
        "상세 조회 기간이 목록에서 고른 다른 코드의 원천 등록일로 채워진 그대로입니다. 코드를 "
        "바꿨으면 기간을 이 코드에 맞는 날짜로 고치거나, 기간을 비우고 「원천 DB 등록시점」을 이 "
        "코드의 값으로 적으세요.",
    ),
    "저장할 수 없는 코드를 고름": Refusal(
        _signature("DEMO SIM 43", "PLAN-A", "2026-09-06 09:00:00"),
        _form("DEMO SIM 43", "DEMO 43", detail_start="2026-08-30", detail_end="2026-09-08"),
        409,
        "save_locked",
        UNSAVABLE_REASON,
    ),
}


@pytest.mark.parametrize("name", list(REFUSALS))
def test_the_db_save_refuses_like_the_current_form_and_writes_nothing(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str], name: str
) -> None:
    case = REFUSALS[name]
    _listed(host, tab)
    if case.pick is not None:
        assert _post(host, "/catalog/pick", {"signature": case.pick}, tab)[0] == 200
    before = len(_repository().list_scenarios(include_archived=True))

    status, data = _post(host, "/db/save", case.form, tab)

    assert (status, data["error"], data["message"]) == (case.status, case.code, case.message)
    assert fake.fetched == [], "거부는 사내 조회 앞이다"
    assert len(_repository().list_scenarios(include_archived=True)) == before


def test_the_same_name_is_refused_before_the_query(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    taken = _repository().list_scenarios(include_archived=True)[0].scenario_name
    form = _form("DEMO-SIM-51", "DEMO 51", scenario_name=taken, registered_at="2026-09-02")
    status, data = _post(host, "/db/save", form, tab)
    assert (status, data["error"], data["message"]) == (409, "same_name", SAME_NAME_TEXT)
    assert fake.fetched == []


def test_an_unconfigured_detail_query_locks_the_save(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(company_bigdataquery_adapter, "is_bigdataquery_adapter_configured", bool)
    form = _form("DEMO-SIM-52", "DEMO 52", registered_at="2026-09-02")
    status, data = _post(host, "/db/save", form, tab)
    assert (status, data["error"], data["message"]) == (409, "save_locked", bq.DETAIL_LOCKED_HELP)
    response = http(host, "GET", BASE)
    assert json.loads(response.body)["data"]["texts"]["db"]["save_locked"] == bq.DETAIL_LOCKED_HELP


def test_a_failed_detail_query_gives_the_diagnostic_refusal_and_writes_nothing(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    fake.fetch_error = RuntimeError("BigDataQuery 상세 조회 실패(합성)")
    before = len(_repository().list_scenarios(include_archived=True))
    form = _form("DEMO-SIM-53", "DEMO 53", registered_at="2026-09-02 10:00:00")
    status, data = _post(host, "/db/save", form, tab)
    assert status == 422 and data["error"] == "save_failed"
    # 개발 PC(통합인증 꺼짐 · 운영 아님)는 개발자 몫이라 원문 그대로다(`diagnostic_message`).
    assert data["message"] == bootstrap_error_message(fake.fetch_error)
    assert len(_repository().list_scenarios(include_archived=True)) == before
    # 등록시점만 적으면 상세 조회 창은 그 날 7일 전 ~ 3일 뒤(지금 `registration_detail_window`).
    window = fake.providers[-1]["window"]
    assert window.label() == "2026-08-26 ~ 2026-09-05"


def test_a_custom_mismatch_after_the_save_raises_sc05_with_its_table(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    cells = pd.DataFrame([["DEMO-CAPA-1", "2026-09", 3, 0]], columns=list(CELL_COLUMNS))
    fake.custom_check = CustomSourceCheck(
        main_rows=3,
        main_distinct_rows=3,
        custom_rows=0,
        kinds=2,
        one_side_cells=1,
        count_mismatch_cells=0,
        cells=cells,
    )
    form = _form("DEMO-SIM-54", "DEMO 54", registered_at="2026-09-02 10:00:00")
    status, data = _post(host, "/db/save", form, tab)
    assert status == 200, data
    custom = [notice for notice in data["notices"] if notice.get("code") == "SC-05"]
    assert len(custom) == 1 and custom[0]["kind"] == "warning"
    assert custom[0]["text"].startswith("CUSTOM 원천 대조 어긋난 칸 1개")
    assert [table["title"] for table in custom[0]["tables"]] == [bq.CUSTOM_CELLS_TITLE]
    # 차례는 지금 `finish_registration` 과 같다 — 성공 다음(업무 키 충돌이 없으면 바로 다음).
    assert data["notices"][1]["code"] == "SC-05"


def test_a_tab_that_registered_from_the_db_saves_on_it_without_reloading(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    """DB 등록 응답으로 탭이 새 시나리오에 선다(화면은 불러오기 확인을 따로 부르지 않는다) — 그
    탭의 사이드바 「새 리비전 저장」 이 「다시 불러와」 로 막히지 않는다."""
    form = _form("DEMO-SIM-58", "DEMO 58", registered_at="2026-09-02 10:00:00")
    status, data = _post(host, "/db/save", form, tab)
    assert status == 200, data
    payload = {"source": f"revision:{data['revision_id']}", "name": "DB 등록 뒤 저장", "note": ""}
    response = http(
        host,
        "POST",
        "/api/v1/scenario-edits/revision",
        headers={"content-type": "application/json", **tab},
        body=json.dumps(payload).encode("utf-8"),
    )
    body = json.loads(response.body)
    # 편집 없이 누른 저장 — 「다시 불러와」(seen_missing)가 아니라 그 리비전 그대로라는 안내다.
    assert response.status == 200 and "refusal" not in body["data"], body
    assert body["data"]["notice"]["text"].startswith("바뀐 것이 없습니다"), body


def test_a_switched_off_custom_source_raises_sc06_with_the_switch_and_the_code(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    fake.custom_check = CustomSourceCheck.switched_off(build_builtin_seed_dataset().source_data)
    form = _form("DEMO-SIM-55", "DEMO 55", registered_at="2026-09-02 10:00:00")
    status, data = _post(host, "/db/save", form, tab)
    assert status == 200, data
    notice = next(notice for notice in data["notices"] if notice.get("code") == "SC-06")
    adapter = company_bigdataquery_adapter
    assert notice["text"].endswith(
        f"끄개 {adapter.BDQ_CUSTOM_SOURCE_ENV}={adapter.CUSTOM_SOURCE_OFF} · 시뮬레이션 코드 "
        "DEMO-SIM-55"
    )
    assert "tables" not in notice or not notice["tables"]


def test_the_tab_marks_a_held_list_and_drop_lets_it_go(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str]
) -> None:
    """새로고침으로 화면이 목록을 잃으면 화면이 놓는다 — 탭 값이 「쥔 목록 있음」 을 싣고, 놓은
    뒤에는 목록도 고름도 없다(화면에 없는 고름으로 저장을 거부하지 않게)."""

    def listed() -> bool:
        response = http(host, "GET", BASE, headers=tab)
        return bool(json.loads(response.body)["data"]["listed"])

    assert listed() is False
    _listed(host, tab)
    signature = _signature("DEMO SIM 43", "PLAN-A", "2026-09-06 09:00:00")
    assert _post(host, "/catalog/pick", {"signature": signature}, tab)[0] == 200
    assert listed() is True
    assert _post(host, "/catalog/drop", {}, tab)[1] == {"dropped": True}
    assert listed() is False
    assert _post(host, "/catalog/view", {}, tab)[1]["listing"] is None
    # 고른 저장 불가 행이 남지 않았다 — 손으로 적은 코드는 그 까닭으로 막히지 않는다.
    form = _form("DEMO-SIM-56", "DEMO 56", registered_at="2026-09-02 10:00:00")
    status, data = _post(host, "/db/save", form, tab)
    assert status == 200, data


@pytest.mark.parametrize(
    ("path", "payload"),
    [
        ("/catalog", WINDOW),
        ("/catalog/view", {}),
        ("/catalog/pick", {"signature": ""}),
        ("/catalog/reset", {}),
        ("/db/save", {"code": "DEMO-SIM-57"}),
    ],
)
def test_every_db_route_except_drop_is_walled_for_the_viewer(
    host: Any, fake: FakeBigDataQuery, tab: dict[str, str], path: str, payload: dict[str, Any]
) -> None:
    """숨김만으로는 막히지 않는다 — DB 조회 길 창구는 모두 「DB 등록」 등급(실무자부터) 벽이다."""
    grades.install_caller_source(lambda: grades.Caller(grades.VIEWER))
    try:
        response = http(
            host,
            "POST",
            f"{BASE}{path}",
            headers={"content-type": "application/json", **tab},
            body=json.dumps(payload).encode("utf-8"),
        )
    finally:
        request_context.install_api_judge()
    assert response.status == 403, (path, response.status)
    assert fake.catalog_windows == [] and fake.fetched == []


def test_the_refusal_texts_are_the_current_screen_texts() -> None:
    """상세 조회 기간 거부 글은 지금 `_submitted_detail_window` 의 `st.error` 글 그대로다."""
    source = inspect.getsource(bq._submitted_detail_window)
    flat = " ".join(source.split()).replace('" "', "")
    for text in (
        scenario_register.OTHER_REGISTERED_AT_TEXT,
        scenario_register.DETAIL_ORDER_TEXT,
        scenario_register.OTHER_WINDOW_TEXT,
        scenario_register.DETAIL_HALF_TEXT,
        scenario_register.DETAIL_MISSING_TEXT,
    ):
        assert text in flat, text
    save = " ".join(inspect.getsource(bq._save_scenario).split())
    assert "필수 칸이 비어 있습니다: {', '.join(missing)}" in save
    assert '"같은 이름의 시나리오가 이미 있습니다. 이름을 바꿔 저장하세요."' in save
