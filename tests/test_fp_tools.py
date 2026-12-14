# Purpose: 지문 대조 도구가 내장 시드 사본에서 돌고 같은 입력은 같게 · 바뀐 칸은 다르게 잡는지 본다.

"""지문 대조 도구의 「돌기만 하면 된다」 와 결정성 시험 — 내장 시드(합성 리터럴)로만 돈다.

합성 표본의 수치는 계약이 아니다(AGENTS 10-1) — 지문 파일을 정답으로 두지 않고, 같은 입력을 두 번
떠서
같음 · 한 칸을 바꿔 다름을 본다.
"""

from __future__ import annotations

import datetime as dt
import json
import pickle
import re
import sys
import types
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from before_custom_copy import (
    database_before_route_exceptions,
    database_with_route_exceptions,
    seed_route_declaration,
)
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from capa_simulation.application_bootstrap import ensure_initial_scenario
from capa_simulation.navigation import ALL_SPECS
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.route_load_exceptions import NO_ROUTE_LOAD_EXCEPTIONS

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import fp_api  # noqa: E402
import fp_compare  # noqa: E402
import fp_core  # noqa: E402
import fp_registry  # noqa: E402
import fp_screens  # noqa: E402
import fp_service  # noqa: E402
import fp_today  # noqa: E402
import inspect_revision_calculations as inspect  # noqa: E402


@pytest.fixture(scope="module")
def seed_copy(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    """내장 시드로 세운 시뮬레이션 DB 와 빈 설비 DB — 저장소 밖 임시 자리."""
    folder = tmp_path_factory.mktemp("fp_seed")
    sim, eq = folder / "capa_simulation.duckdb", folder / "equipment_availability.duckdb"
    scenario = DuckDBScenarioRepository(sim)
    scenario.initialize()
    ensure_initial_scenario(scenario)
    DuckDBEquipmentRepository(eq).initialize()
    return sim, eq


# --------------------------------------------------------------------------- 등록표
def test_registry_screens_follow_the_navigation_declaration() -> None:
    registry = fp_registry.load()

    assert fp_registry.problems(registry) == []
    assert [(s.id, s.path, s.title) for s in registry.screens] == [
        (Path(spec.path).stem, spec.path, spec.title) for spec in ALL_SPECS
    ]


def test_registry_fills_static_capa_and_the_shell_first() -> None:
    registry = fp_registry.load()
    filled = {screen.id for screen in registry.screens if screen.blocks}

    assert {"static_capa", "calculation_result"} <= filled, (
        "바닥 몫은 늘 찬다 — 다른 화면은 그 화면을 옮기는 웨이브가 채운다(산출 결과는 히트맵)"
    )
    blocks = registry.screen("static_capa").blocks
    assert {block.owner for block in blocks} == {"screen", "shell"}
    assert {"alerts", "items", "table", "metrics", "text"} <= {block.kind for block in blocks}
    calculation = registry.screen("calculation_result").blocks
    assert ("calculation_result@확보율/heatmap", "figure", "free") in [
        (block.id, block.kind, block.today) for block in calculation
    ]
    assert {block.id for block in [*blocks, *calculation]} <= set(registry.api_block_ids())


def test_registry_problems_catch_a_broken_line() -> None:
    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    screen = next(item for item in data["screens"] if item["id"] == "static_capa")
    screen["blocks"].append(dict(screen["blocks"][0]))
    screen["blocks"].append({"id": "home/x", "kind": "그림", "apptest": {"source": "section"}})

    found = fp_registry.problems(fp_registry.parse(data))
    assert any("겹친다" in line for line in found)
    assert any("머리가 화면 id 와 다르다" in line for line in found)
    assert any("모르는 갈래" in line for line in found)
    assert any("index · count" in line for line in found)

    title = dict(screen["blocks"][0])
    title.update(id="static_capa/no-today")
    title.pop("today")
    screen["blocks"].append(title)
    found = fp_registry.problems(fp_registry.parse(data))
    assert any("no-today" in line and "today(depends · free)" in line for line in found)

    cutoff_screen = next(
        item for item in data["screens"] if item["id"] == "available_equipment_status"
    )
    cutoff = next(
        item
        for item in cutoff_screen["blocks"]
        if item["id"] == "available_equipment_status/cutoff"
    )
    cutoff["api"]["record_kinds"] = {"Cutoff일수": "number", "없는 열": "number"}
    found = fp_registry.problems(fp_registry.parse(data))
    assert any("records 밖 열 ['없는 열']" in line for line in found)
    del cutoff["api"]["records"]
    found = fp_registry.problems(fp_registry.parse(data))
    assert any("record_kinds 는 records 와 함께만" in line for line in found)


# --------------------------------------------------------------------------- 오늘 얼리기
@pytest.fixture
def probe_module(monkeypatch: pytest.MonkeyPatch) -> Iterator[types.ModuleType]:
    module = types.ModuleType("capa_simulation._fp_today_probe")
    module.date = dt.date  # type: ignore[attr-defined]
    module.datetime = dt.datetime  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, module.__name__, module)
    yield module


def test_freeze_pins_today_in_loaded_modules_and_restores(probe_module: types.ModuleType) -> None:
    real_date, real_datetime = dt.date, dt.datetime
    restore = fp_today.freeze(dt.date(2026, 11, 2))
    try:
        assert probe_module.date.today() == real_date(2026, 11, 2)
        assert probe_module.datetime.now() == real_datetime(2026, 11, 2, fp_today.NOW_HOUR)
        assert dt.date.today() == real_date(2026, 11, 2)
        utc = dt.datetime.now(dt.timezone.utc)
        assert utc == real_datetime(2026, 11, 2, tzinfo=dt.timezone.utc)
        # 진짜 값도 가짜 이름으로 isinstance 가 참이고, 가짜로 만들어도 진짜 값이 나온다.
        assert isinstance(real_datetime(2026, 1, 1), probe_module.datetime)
        assert type(probe_module.date(2026, 1, 2)) is real_date
        # pickle(Streamlit 캐시)이 진짜 값을 되살린다.
        assert pickle.loads(pickle.dumps(real_datetime(2026, 1, 1, 3))) == real_datetime(
            2026, 1, 1, 3
        )
        assert fp_today.frozen_day() == real_date(2026, 11, 2)
    finally:
        restore()
    assert dt.date is real_date and dt.datetime is real_datetime
    assert probe_module.date is real_date and fp_today.frozen_day() is None


# --------------------------------------------------------------------------- 1단
def _service(path: Path) -> dict[str, Any]:
    blocks, _report = fp_service.capture(path, keep=True)
    return fp_core.manifest({"input": "seed", "today": "2026-11-02"}, blocks)


def test_service_capture_is_the_same_twice_and_carries_every_attr(
    seed_copy: tuple[Path, Path],
) -> None:
    sim, _eq = seed_copy
    first, second = _service(sim), _service(sim)

    assert fp_core.compare(first, second) == []
    names = {bid.split("/", 2)[2] for bid in first["blocks"]}
    assert {"unit_capacity", "required_equipment", "securement_rate", "home_wafer_months"} <= names
    assert {"density"} <= names
    attrs = {name.split("@", 1)[1] for name in names if "@" in name}
    assert {"excluded_capacity_rows", "excluded_required_equipment_rows"} <= attrs
    assert {"assumed_capacity_defaults", "assumed_capacity_months"} <= attrs, (
        "사전 꼴 attrs 도 뜬다"
    )
    assert "excluded_load_rows" in attrs, "부하 표의 튜플 꼴 attrs 도 뜬다"


def test_service_capture_points_at_a_changed_upeh_cell(seed_copy: tuple[Path, Path]) -> None:
    sim, _eq = seed_copy
    import duckdb

    connection = duckdb.connect(str(sim), read_only=True)
    try:
        revision = inspect.list_revisions(connection, active_only=False)[0]
        tables = inspect.load_tables(connection, revision)
        declaration = NO_ROUTE_LOAD_EXCEPTIONS
    finally:
        connection.close()
    changed = tables["RQ_UPEH"].copy()
    column = next(
        c for c in changed.columns if "UPEH" in str(c).upper() and changed[c].dtype.kind == "f"
    )
    first = changed[column].first_valid_index()
    changed[column] = changed[column].mask(changed.index == first, changed[column] * 1.01)
    tag = "calc/S01r1"
    base = fp_service.revision_blocks(tag, tables, declaration, keep=False)
    moved = fp_service.revision_blocks(tag, {**tables, "RQ_UPEH": changed}, declaration, keep=False)

    found = fp_core.compare(
        fp_core.manifest({"input": "seed", "today": "d"}, base),
        fp_core.manifest({"input": "seed", "today": "d"}, moved),
    )
    hit = {finding.block for finding in found if finding.severity == "fail"}
    assert f"{tag}/unit_capacity" in hit and f"{tag}/required_equipment" in hit


def test_service_main_refuses_a_place_inside_the_repository(tmp_path: Path) -> None:
    inside = PROJECT_ROOT / "data" / "capa_simulation.duckdb"
    code = fp_service.main(
        ["--db", str(inside), "--work", str(tmp_path), "--out", str(tmp_path / "o.json")]
    )
    assert code == 2 and not (tmp_path / "o.json").exists()


def test_service_main_writes_a_manifest_without_values(
    seed_copy: tuple[Path, Path], tmp_path: Path
) -> None:
    sim, eq = seed_copy
    out = tmp_path / "svc.json"
    argv = ["--db", str(sim), "--eq", str(eq), "--work", str(tmp_path / "w"), "--out", str(out)]

    assert fp_service.main(argv) == 0
    manifest = fp_core.load_manifest(out.read_text(encoding="utf-8"))
    assert manifest["header"]["today"] == fp_service.DEFAULT_TODAY
    assert manifest["header"]["input"] == fp_service.input_identity(sim, eq)
    assert manifest["header"]["synthetic"] is True
    assert '"values"' not in out.read_text(encoding="utf-8")


def test_service_counts_a_copy_without_the_declaration_table_as_empty_and_says_so(
    seed_copy: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """선언 표가 없는 사본(0039 뒤 · 0040 전)은 확인 스크립트의 같은 갈래처럼 빈 선언으로 세고 그
    사실(`route_exceptions_missing`)을 지문 머리와 재기에 싣는다 — 덩이는 표가 있는 빈 선언 사본과
    같다. 선언 판이 있는 사본은 그 판을 계산에 넘긴다(빈 선언으로 덮지 않는다)."""
    sim, eq = seed_copy
    before = database_before_route_exceptions(sim, tmp_path / "before.duckdb")
    declared = seed_route_declaration()
    with_table = database_with_route_exceptions(sim, tmp_path / "declared.duckdb", declared)
    runs = {"seed": sim, "before": before, "declared": with_table}
    handed: dict[str, list[dict[str, str]]] = {run: [] for run in runs}
    current: list[str] = []
    original = fp_service.revision_blocks

    def spy(
        tag: str, tables: Mapping[str, pd.DataFrame], declaration: Any, *, keep: bool
    ) -> dict[str, fp_core.Block]:
        handed[current[-1]].append(dict(declaration))
        return original(tag, tables, declaration, keep=keep)

    monkeypatch.setattr(fp_service, "revision_blocks", spy)
    missing: dict[str, object] = {}
    for run, path in runs.items():
        current.append(run)
        out = tmp_path / f"{run}.json"
        work = tmp_path / run
        argv = ["--db", str(path), "--eq", str(eq), "--work", str(work), "--out", str(out)]
        assert fp_service.main(argv) == 0
        report = json.loads(out.with_suffix(".report.json").read_text(encoding="utf-8"))
        missing[run] = fp_core.load_manifest(out.read_text(encoding="utf-8"))["header"][
            "route_exceptions_missing"
        ]
        assert missing[run] is report["route_exceptions_missing"]

    assert missing == {"seed": False, "before": True, "declared": False}
    assert handed["before"] and all(item == {} for item in handed["before"])
    assert handed["declared"] and all(item == declared for item in handed["declared"])
    assert fp_core.compare(_service(sim), _service(before)) == []


# --------------------------------------------------------------------------- 새 서버 쪽
def _contract_payloads(frame: pd.DataFrame) -> dict[str, Any]:
    columns = [{"name": "년월", "label": "년월"}, {"name": "소요대수", "label": "소요대수"}]
    rows = [
        [{"value": int(month), "text": f"{int(month) // 100 % 100}.{int(month) % 100:02d}"},
         {"value": float(value), "text": f"{value:.1f}대"}]
        for month, value in zip(frame["생산계획년월"], frame["소요대수"], strict=True)
    ]  # fmt: skip
    return {
        "static_capa/title": {"items": ["Static Capa"]},
        "static_capa/warning.table": {"columns": columns, "rows": rows},
        "static_capa/warning.metrics": {"items": [{"label": "미달 공정·월", "value": "2건"}]},
        "static_capa/alerts": {
            "items": [{"code": "ST-01", "kind": "state", "active": False, "text": "없음"}]
        },
    }


def _stub_app(payload: dict[str, Any], *, raw_body: bytes | None = None) -> Starlette:
    def view(request: Request) -> Response:
        if raw_body is not None:
            return Response(raw_body, media_type="application/json")
        assert request.query_params.get("today") == "2026-11-02"
        meta = {"period": [202601, 202812], "today": "2026-11-02", "input": "i"}
        return JSONResponse({"blocks": payload, "meta": meta})

    # 껍데기 manifest 창구는 일부러 두지 않는다 — 새 서버가 화면을 하나씩 옮기는 동안의 꼴.
    return Starlette(routes=[Route("/api/v1/views/static-capa", view)])


def _paths_but_static_capa(registry: fp_registry.Registry) -> list[str]:
    """등록표 새 서버 창구 가운데 Static Capa 묶음 밖(대역 앱 · 저장 응답에 없는 창구)."""
    paths = {fp_api.spec_path(registry, spec) for spec in registry.blocks() if spec.api}
    return sorted(paths - {"/api/v1/views/static-capa"})


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        {"생산계획년월": [202611, 202612], "소요대수": [0.012345678912, 19.2307692307]}
    )


def test_api_capture_reads_the_contract_into_the_same_digests() -> None:
    registry = fp_registry.load()
    frame = _frame()
    fetch = fp_api.asgi_fetcher(_stub_app(_contract_payloads(frame)))
    done = fp_api.capture(registry, fetch, {"today": "2026-11-02"})
    blocks = done.blocks

    assert done.metas == {
        "/api/v1/views/static-capa": {
            "period": [202601, 202812],
            "today": "2026-11-02",
            "input": "i",
        }
    }
    # 웨이브마다 화면 창구가 늘어도 서게 — 대역 앱에 없는 창구 전부(Static Capa 밖)를 등록표로.
    assert sorted(done.unavailable) == _paths_but_static_capa(registry), (
        "없는 창구는 멈추지 않고 적는다"
    )
    assert "/api/v1/views/static-capa" not in done.unavailable
    assert set(blocks) == {
        "static_capa/title",
        "static_capa/warning.table",
        "static_capa/warning.metrics",
        "static_capa/alerts",
    }
    spec = registry.block("static_capa/warning.table")
    expected = fp_core.table_block(
        pd.DataFrame({"년월": ["26.11", "26.12"], "소요대수": frame["소요대수"]}),
        key_columns=spec.key_columns,
        display=[["년월", "소요대수"], ["26.11", "0.0대"], ["26.12", "19.2대"]],
    )
    got = blocks["static_capa/warning.table"]
    # 머리 꼴(F4 · F5)은 따로 본다(`test_header_shape_compares_label_kind_help_and_editable_…`).
    assert {key: value for key, value in got.items() if not key.startswith("header")} == expected, (
        "년월은 등록표대로 보일 글을 값으로"
    )
    assert len(got["header_cols"]) == 2
    assert blocks["static_capa/warning.metrics"] == fp_core.metrics_block([["미달 공정·월", "2건"]])


def test_api_capture_flags_the_to_json_truncation() -> None:
    registry = fp_registry.load()
    frame = _frame()
    good = fp_api.capture(
        registry, fp_api.asgi_fetcher(_stub_app(_contract_payloads(frame))), {"today": "2026-11-02"}
    ).blocks
    cut = json.loads(frame.to_json(orient="split"))  # 기본 double_precision=10
    truncated = pd.DataFrame(cut["data"], columns=cut["columns"])
    bad = fp_api.capture(
        registry,
        fp_api.asgi_fetcher(_stub_app(_contract_payloads(truncated))),
        {"today": "2026-11-02"},
    ).blocks

    found = fp_core.compare(
        fp_core.manifest({"input": "i", "today": "d"}, good),
        fp_core.manifest({"input": "i", "today": "d"}, bad),
    )
    assert {finding.block for finding in found if finding.severity == "fail"} == {
        "static_capa/warning.table"
    }


def test_api_capture_marks_a_table_whose_server_text_is_null() -> None:
    """보일 글을 하나라도 비운 표는 보이는 글 비교가 통째로 꺼지지 않고 「서버가 비움」 으로
    적혀 실패로 나온다(D1)."""
    registry = fp_registry.load()
    payload = _contract_payloads(_frame())
    payload["static_capa/warning.table"]["rows"][0][1]["text"] = None
    blocks = fp_api.capture(
        registry, fp_api.asgi_fetcher(_stub_app(payload)), {"today": "2026-11-02"}
    ).blocks
    table = blocks["static_capa/warning.table"]
    assert "display" not in table and table["display_missing"] == "text-null"
    good = fp_api.capture(
        registry,
        fp_api.asgi_fetcher(_stub_app(_contract_payloads(_frame()))),
        {"today": "2026-11-02"},
    ).blocks
    found = fp_core.compare(
        fp_core.manifest({"input": "i", "today": "d"}, good),
        fp_core.manifest({"input": "i", "today": "d"}, blocks),
    )
    assert [(f.block, f.code, f.severity) for f in found] == [
        ("static_capa/warning.table", "display-missing", "fail")
    ]


def test_api_capture_refuses_nan_tokens_and_broken_shapes() -> None:
    registry = fp_registry.load()
    nan_body = b'{"blocks": {"static_capa/title": {"items": [NaN]}}}'
    with pytest.raises(fp_api.ContractError, match="NaN"):
        fp_api.capture(registry, fp_api.asgi_fetcher(_stub_app({}, raw_body=nan_body)), {})
    broken = {"static_capa/warning.table": {"columns": [{"name": "년월"}], "rows": [[1, 2]]}}
    with pytest.raises(fp_api.ContractError, match="칸 수"):
        fp_api.capture(registry, fp_api.asgi_fetcher(_stub_app(broken)), {"today": "2026-11-02"})
    with pytest.raises(fp_api.ContractError, match="blocks"):
        fp_api.capture(registry, fp_api.asgi_fetcher(_stub_app({}, raw_body=b"{}")), {})


def test_api_capture_checks_the_tab_parts_against_the_bundle() -> None:
    """가용설비 화면 값 묶음(탭 없음 — 지문이 견주는 몫)을 받으면 탭 몫 넷으로도 다시 묻는다 — 탭
    몫이 묶음을 그 탭으로 자른 것과 같으면 조용하고, 탭 몫 길에만 생긴 어긋남(값 · 빠진 덩이 ·
    차례)은 짚는다(11차 반박 F1 — 화면은 탭 몫만 묻는다). 탭 몫을 답하지 않는 판은 맞대지 않는다."""
    base = "/api/v1/views/available-equipment"
    whole = {"t": 1, "m": 2, "s1": 3, "s2": 4, "p": 5}
    parts = {
        "master": {"t": 1, "m": 2},
        "summary": {"t": 1, "s1": 3, "s2": 4},
        "gap": {"t": 1},
        "preference": {"t": 1, "p": 5},
    }

    def fetcher(table: Mapping[str, Mapping[str, Any]]) -> Any:
        def fetch(path: str, query: Mapping[str, str]) -> Mapping[str, Any]:
            assert path == base
            tab = query.get("tab")
            return {"data": {"blocks": table[tab] if tab else whole, "meta": {}}}

        return fetch

    assert fp_api.check_tab_parts(fetcher(parts), base, {"theme": "dark"}, whole) == []
    assert fp_api.check_tab_parts(fetcher(parts), "/api/v1/views/static-capa", {}, whole) == []
    assert fp_api.check_tab_parts(fetcher(parts), base, {"tab": "master"}, whole) == []
    changed = {**parts, "summary": {"t": 1, "s1": 3, "s2": 99}}
    assert fp_api.check_tab_parts(fetcher(changed), base, {}, whole) == [
        "summary: 묶음과 값이 다른 덩이 s2"
    ]
    dropped = {**parts, "preference": {"t": 1}}
    assert fp_api.check_tab_parts(fetcher(dropped), base, {}, whole) == [
        "어느 탭 몫에도 없는 묶음 덩이 ['p']"
    ]
    turned = {**parts, "summary": {"t": 1, "s2": 4, "s1": 3}}
    assert fp_api.check_tab_parts(fetcher(turned), base, {}, whole) == [
        "summary: 덩이 차례가 묶음과 다르다"
    ]

    def saved(path: str, query: Mapping[str, str]) -> Mapping[str, Any]:
        if query.get("tab"):
            raise fp_api.ViewUnavailable("저장 응답 없음")
        return {"blocks": whole}

    assert fp_api.check_tab_parts(saved, base, {}, whole) == []


def test_api_main_keeps_going_when_a_view_is_missing(
    seed_copy: tuple[Path, Path], tmp_path: Path
) -> None:
    """저장해 둔 응답에 껍데기 · 그림 창구가 없어도 Static Capa 덩이는 뜨고, 머리에 답 없는 창구가
    남는다."""
    sim, eq = seed_copy
    saved = tmp_path / "responses"
    saved.mkdir()
    meta = {
        "period": [202601, 202812],
        "today": fp_service.DEFAULT_TODAY,
        "input": fp_service.input_identity(sim, eq),
    }
    body = {"blocks": _contract_payloads(_frame()), "meta": meta}
    (saved / "static-capa.json").write_text(json.dumps(body), encoding="utf-8")
    out = tmp_path / "api.json"
    argv = ["--responses", str(saved), "--sim", str(sim), "--eq", str(eq), "--out", str(out)]

    assert fp_api.main(argv) == 0
    manifest = fp_core.load_manifest(out.read_text(encoding="utf-8"))
    assert "static_capa/warning.table" in manifest["blocks"]
    assert sorted(manifest["header"]["unavailable"]) == _paths_but_static_capa(fp_registry.load())
    assert manifest["header"]["period"] == [202601, 202812]
    assert manifest["header"]["input"] == meta["input"]
    assert manifest["header"]["today_applied"] is True


def test_api_main_in_process_drops_the_auto_update_opt_in_before_the_app_loads(
    seed_copy: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """손 안 ASGI 판(`--app`)은 앱을 들이기 전에 자동 갱신 예약 허락 칸을 뺀다 — 사용자 앱을 띄운
    창에서 지문을 떠도 새 서버가 첫 계산 요청에서 사본 위에 예약 스레드를 세우지 않는다(지금 앱 쪽
    `check_deploy_screens` · `benchmark_home` 과 같다). 이름은 예약 모듈이 읽는 그 칸이다."""
    import os

    from capa_simulation.auto_update_scheduler import ENV_VAR

    assert fp_api.AUTO_UPDATE_ENV_VAR == ENV_VAR
    sim, eq = seed_copy
    seen: list[str | None] = []

    class Loaded(Exception):
        pass

    def load(target: str) -> Any:
        seen.append(os.environ.get(ENV_VAR))
        raise Loaded(target)

    monkeypatch.setenv(ENV_VAR, "1")
    monkeypatch.setattr(fp_api, "load_app", load)
    monkeypatch.setattr(fp_api, "_demo_custom_table", lambda: None)
    monkeypatch.setattr(fp_today, "freeze", lambda day: lambda: None)
    argv = ["--app", "x:y", "--sim", str(sim), "--eq", str(eq), "--out", str(tmp_path / "a.json")]

    with pytest.raises(Loaded):
        fp_api.main(argv)

    assert seen == [None]


def test_api_main_stops_when_the_server_opened_another_db_or_did_not_say(
    seed_copy: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """머리 입력 정체는 서버가 응답에 적은 값이다 — 없거나 --sim · --eq 원본과 다르면 멈춘다
    (도구 인자를 머리에 찍고 통과하던 빈틈 — D3 · F3)."""
    sim, eq = seed_copy
    saved = tmp_path / "responses"
    saved.mkdir()
    out = tmp_path / "api.json"
    argv = ["--responses", str(saved), "--sim", str(sim), "--eq", str(eq), "--out", str(out)]
    for meta in (
        {"today": fp_service.DEFAULT_TODAY},
        {"today": fp_service.DEFAULT_TODAY, "input": "0" * 16},
    ):
        body = {"blocks": _contract_payloads(_frame()), "meta": meta}
        (saved / "static-capa.json").write_text(json.dumps(body), encoding="utf-8")
        assert fp_api.main(argv) == 1
        assert not out.exists()
    assert "다른 DB" in capsys.readouterr().err


def test_served_header_drops_today_dependent_blocks_when_the_server_saw_another_day() -> None:
    """서버가 본 오늘이 견줄 날과 다르면 오늘에 기대는 덩이(`today: depends`)는 뜬 것에서 빼고,
    머리에 서버 오늘 · 얼림 여부를 남긴다 — 견주기는 정보 줄로 알린다."""
    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    screen = next(item for item in data["screens"] if item["id"] == "static_capa")
    for block in screen["blocks"]:
        if block["id"] == "static_capa/warning.metrics":
            block["today"] = "depends"
    registry = fp_registry.parse(data)
    payload = _contract_payloads(_frame())
    done = fp_api.capture(
        registry, fp_api.asgi_fetcher(_stub_app(payload)), {"today": "2026-11-02"}
    )
    for meta in done.metas.values():
        meta["today"] = "2026-12-02"
    header = fp_api.served_header(registry, done, expected_input="i", today="2026-11-02")

    assert header == {
        "input": "i",
        "today": "2026-11-02",
        "today_seen": "2026-12-02",
        "today_applied": False,
        "modules": None,
    }
    assert "static_capa/warning.metrics" not in done.blocks
    assert "static_capa/warning.table" in done.blocks
    assert done.unavailable["static_capa/warning.metrics"].startswith("서버 오늘 2026-12-02")
    left = fp_core.manifest({"input": "i", "today": "2026-11-02"}, {})
    found = fp_core.compare(left, fp_core.manifest(header, {}))
    assert [(f.code, f.severity) for f in found] == [("today-unapplied", "info")]


# --------------------------------------------------------------------------- 견주기 CLI
def test_compare_cli_exit_codes_and_json_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    header = {"input": "i", "today": "2026-11-02"}
    left = tmp_path / "l.json"
    right = tmp_path / "r.json"
    left.write_text(
        json.dumps(fp_core.manifest(header, {"a": fp_core.text_block(["1"])})), encoding="utf-8"
    )
    right.write_text(
        json.dumps(fp_core.manifest(header, {"a": fp_core.text_block(["2"])})), encoding="utf-8"
    )
    report = tmp_path / "rep.json"

    assert fp_compare.main([str(left), str(left)]) == 0
    assert fp_compare.main([str(left), str(right), "--json", str(report)]) == 1
    written = json.loads(report.read_text(encoding="utf-8"))
    assert written["failed"] is True and list(written["blocks"]) == ["a"]
    assert "✗ a: text 다름" in capsys.readouterr().out
    assert fp_compare.main([str(left), str(tmp_path / "없음.json")]) == 2

    # --show-values 는 값 설명 줄도 실패 줄로 세운다 — 머리 줄이 짚힌 덩이 수를 따로 적어 깃발 없는
    # 판(실패 1)과 맞댈 수 있다.
    valued = [tmp_path / "lv.json", tmp_path / "rv.json"]
    for path, value in zip(valued, ("1", "2"), strict=True):
        block = fp_core.items_block([value, "x"], keep_values=True)
        path.write_text(json.dumps(fp_core.manifest(header, {"a": block})), encoding="utf-8")
    assert fp_compare.main([str(valued[0]), str(valued[1]), "--show-values"]) == 1
    head = capsys.readouterr().out.splitlines()[0]
    assert "실패 2 · 경고 0" in head and head.endswith("짚힌 덩이 실패 1 · 경고 0 · 정보 0")
    assert fp_compare.main([str(valued[0]), str(valued[1])]) == 1
    assert "짚힌 덩이" not in capsys.readouterr().out

    # 경고 줄(보이는 글을 한쪽이 못 지음)만 있는 두 판 — 보통은 0, 엄격(웨이브 관문)이면 1.
    frame = pd.DataFrame({"a": [1]})
    warned = tmp_path / "w.json"
    built = tmp_path / "b.json"
    warned.write_text(
        json.dumps(
            fp_core.manifest(
                header, {"t": fp_core.table_block(frame, display_missing="unknown-format")}
            )
        ),
        encoding="utf-8",
    )
    built.write_text(
        json.dumps(
            fp_core.manifest(header, {"t": fp_core.table_block(frame, display=[["a"], ["1"]])})
        ),
        encoding="utf-8",
    )
    assert fp_compare.main([str(warned), str(built)]) == 0
    assert fp_compare.main([str(warned), str(built), "--strict", "--json", str(report)]) == 1
    written = json.loads(report.read_text(encoding="utf-8"))
    assert written["failed"] is True and written["strict"] is True


# --------------------------------------------------------------------------- 선언(--declared)
HEADER = {"input": "i", "today": "2026-11-02"}
BASE = pd.DataFrame({"x": [1, 2, 3], "y": ["a", "b", "c"]})


def _manifest(path: Path, blocks: Mapping[str, fp_core.Block], **header: Any) -> str:
    path.write_text(json.dumps(fp_core.manifest({**HEADER, **header}, blocks)), encoding="utf-8")
    return str(path)


def _entry(block: str, shape: Any, **more: Any) -> dict[str, Any]:
    return {"block": block, "shape": shape, "ledger": ["views-0"], "why": "시험 까닭", **more}


def _declared(path: Path, *entries: Mapping[str, Any], **extra: Any) -> str:
    body = {"schema": fp_compare.DECLARED_SCHEMA, "blocks": list(entries), **extra}
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return str(path)


def _figure(*ys: list[int], size: int = 10) -> fp_core.Block:
    return fp_core.figure_block(
        {"data": [{"type": "bar", "y": y} for y in ys], "layout": {"font": {"size": size}}}
    )


def _item(text: str) -> str:
    return str(fp_core.items_block([text])["item_digests"][0])


def test_a_declared_shape_is_counted_apart_and_keeps_strict_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """선언 덩이가 선언 꼴(행 차례만)로만 다르면 「선언 n」 으로 따로 세고 --strict 도 0 이다. 선언
    판은 줄마다 꼴 이름을 대괄호에 싣는다. 같은 두 판을 선언 없이 견주면 1 이고 머리 줄에 「선언」
    칸 · 대괄호가 서지 않는다(깃발 없는 판은 그대로)."""
    turned = BASE.iloc[[2, 0, 1]].reset_index(drop=True)
    left = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE)})
    right = _manifest(tmp_path / "r.json", {"t": fp_core.table_block(turned)})
    declared = _declared(tmp_path / "d.json", _entry("t", {"row-order": {}}))
    report = tmp_path / "rep.json"

    assert fp_compare.main([left, right, "--strict"]) == 1
    out = capsys.readouterr().out
    assert "선언" not in out and "  ✗ t: 행 차례만 다름" in out
    assert (
        fp_compare.main([left, right, "--strict", "--declared", declared, "--json", str(report)])
        == 0
    )
    out_lines = capsys.readouterr().out.splitlines()
    assert out_lines[0].endswith("실패 0 · 경고 0 · 정보 0 · 선언 1 · 엄격(경고도 실패)")
    assert (
        out_lines[1]
        == "  ◇ t [row-order]: 행 차례만 다름(내용 같음) — 정렬 · 표시순서를 본다 — 선언"
    )
    written = json.loads(report.read_text(encoding="utf-8"))
    assert written["failed"] is False and written["blocks"] == {} and written["severity"] == {}
    assert written["declared"]["count"] == 1
    assert [f["code"] for f in written["declared"]["blocks"]["t"]] == ["row-order"]


def test_a_declared_block_with_another_shape_or_an_undeclared_block_still_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """덩이 id 만으로 통째 숨기지 않는다 — 선언 덩이라도 꼴이 다르면(값 다름 · 그림 값) 실패, 선언
    밖 덩이도 실패다. 선언 꼴에 든 줄만 따로 센다."""
    changed = BASE.copy()
    changed.loc[0, "x"] = 9
    turned = BASE.iloc[[2, 0, 1]].reset_index(drop=True)
    pair = {"u": fp_core.items_block(["p", "q"]), "g": _figure([1])}
    left = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE), **pair})
    declared = _declared(
        tmp_path / "d.json", _entry("t", {"row-order": {}}), _entry("g", {"figure-style": {}})
    )

    other_shape = _manifest(tmp_path / "r1.json", {"t": fp_core.table_block(changed), **pair})
    assert fp_compare.main([left, other_shape, "--strict", "--declared", declared]) == 1
    head = capsys.readouterr().out.splitlines()[0]
    assert "실패 3 · 경고 0 · 정보 0 · 선언 0" in head, head

    outside = _manifest(
        tmp_path / "r2.json",
        {"t": fp_core.table_block(turned), "u": fp_core.items_block(["p"]), "g": _figure([1])},
    )
    assert fp_compare.main([left, outside, "--strict", "--declared", declared]) == 1
    out = capsys.readouterr().out
    assert "실패 1 · 경고 0 · 정보 0 · 선언 1" in out and "  ✗ u [items]: items 다름" in out

    # 한 덩이에 선언 꼴(그림 꼴)과 선언 밖 꼴(그림 값)이 함께 — 그림 꼴 줄만 떼고 그림 값 줄은
    # 남는다.
    mixed = _manifest(
        tmp_path / "r3.json",
        {"t": fp_core.table_block(BASE), "u": pair["u"], "g": _figure([2], size=12)},
    )
    assert fp_compare.main([left, mixed, "--strict", "--declared", declared]) == 1
    out = capsys.readouterr().out
    assert "실패 1 · 경고 0 · 정보 0 · 선언 1" in out and "  ✗ g [figure]: 그림 값 다름" in out
    assert "  ◇ g [figure-style]: 그림 꼴(색 · 글꼴 · 치수)만 다름 — 경고 — 선언" in out

    # 경고 꼴만 다름 — 선언이 그림 값(figure)만 적었으면 --strict 에서 그 경고는 그대로 실패다.
    styled = _manifest(
        tmp_path / "r4.json",
        {"t": fp_core.table_block(BASE), "u": pair["u"], "g": _figure([1], size=12)},
    )
    figure_only = _declared(tmp_path / "d2.json", _entry("g", {"figure": {"same": []}}))
    assert fp_compare.main([left, styled, "--strict", "--declared", figure_only]) == 1
    assert fp_compare.main([left, styled, "--strict", "--declared", declared]) == 0


def test_a_declared_figure_must_keep_its_trace_count_and_its_steady_traces(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """그림 값 선언은 trace 수가 같고 `same` 자리 trace 가 그대로일 때만 뗀다 — trace 1 이 바뀌거나
    trace 가 늘면 선언 덩이라도 실패이고, 대괄호에 까닭 낱말(`same` · `n`)이 선다."""
    left = _manifest(tmp_path / "l.json", {"g": _figure([1], [5])})
    declared = _declared(tmp_path / "d.json", _entry("g", {"figure": {"same": [1]}}))
    report = tmp_path / "rep.json"

    within = _manifest(tmp_path / "r0.json", {"g": _figure([2], [5])})
    assert fp_compare.main([left, within, "--strict", "--declared", declared]) == 0
    assert (
        "  ◇ g [figure]: 그림 값 다름 — trace 2→2, 다른 trace [0] — 선언" in capsys.readouterr().out
    )

    steady_moved = _manifest(tmp_path / "r1.json", {"g": _figure([2], [6])})
    argv = [left, steady_moved, "--strict", "--declared", declared, "--json", str(report)]
    assert fp_compare.main(argv) == 1
    out = capsys.readouterr().out
    assert "선언 0" in out and "  ✗ g [figure:same]: 그림 값 다름" in out, out
    written = json.loads(report.read_text(encoding="utf-8"))
    assert [f["declared_miss"] for f in written["blocks"]["g"]] == ["same"]

    one_more = _manifest(tmp_path / "r2.json", {"g": _figure([2], [5], [7])})
    assert fp_compare.main([left, one_more, "--strict", "--declared", declared]) == 1
    assert "  ✗ g [figure:n]: 그림 값 다름 — trace 2→3" in capsys.readouterr().out


def test_a_declared_moved_figure_keeps_the_shifted_traces_in_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`moved` 를 적은 그림 선언(trace 하나가 빠지고 끝에 하나가 더해져 사이가 밀린 그림)은
    한쪽에만 있는 trace 를 그 수까지 빼면 나머지 trace 가 차례까지 같을 때만 뗀다. 밀린
    자리의 trace 값이 바뀌거나 두 trace 가 자리를 바꾸면 `same` 밖이어도 실패다
    (`[figure:moved]`)."""
    traces = [[0], [1], [2], [3], [4], [5]]
    left = _manifest(tmp_path / "l.json", {"g": _figure(*traces)})
    declared = _declared(tmp_path / "d.json", _entry("g", {"figure": {"same": [0, 1], "moved": 1}}))

    def run(*ys: list[int]) -> int:
        right = _manifest(tmp_path / "r.json", {"g": _figure(*ys)})
        return fp_compare.main([left, right, "--strict", "--declared", declared])

    assert run([0], [1], [3], [4], [5], [9]) == 0
    assert "선언 1" in capsys.readouterr().out
    assert run([0], [1], [3], [8], [5], [9]) == 1
    assert "  ✗ g [figure:moved]: 그림 값 다름" in capsys.readouterr().out
    assert run([0], [1], [4], [3], [5], [9]) == 1
    assert "[figure:moved]" in capsys.readouterr().out
    assert run([0], [1], [2], [3], [4], [5]) == 0  # 같은 그림은 줄이 없다
    assert run([0], [7], [3], [4], [5], [9]) == 1  # 그대로여야 할 trace 가 먼저 걸린다
    assert "[figure:same]" in capsys.readouterr().out


_RANKED_HOVER = "%{customdata[1]}<br>Capa %{customdata[3]}<br>확보율 %{customdata[2]:.1%}"


def _ranked(
    rows: list[list[Any]], colors: list[str], *, lying: bool, hover: str = _RANKED_HOVER
) -> dict[str, Any]:
    """순위 막대 trace — 세운 판은 자리가 x, 눕힌 판은 차례를 뒤집고 x · y 를 바꾼다."""
    if lying:
        return {
            "type": "bar",
            "orientation": "h",
            "x": [row[2] for row in rows][::-1],
            "y": list(range(len(rows))),
            "customdata": rows[::-1],
            "marker": {"color": colors[::-1]},
            "hovertemplate": hover,
        }
    return {
        "type": "bar",
        "x": list(range(len(rows))),
        "y": [row[2] for row in rows],
        "customdata": rows,
        "marker": {"color": colors},
        "hovertemplate": hover,
    }


def test_a_declared_moved_figure_keeps_the_values_of_the_one_sided_traces(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`moved` 그림 선언은 한쪽에만 있는 trace 들의 점 행(customdata 행 + 막대 색 + 풍선 꼴 글)
    모음도 두 쪽에서 같아야 뗀다 — 세운 순위 막대가 눕힌 줄로 옮겨 가도 공정 · 확보율 · Capa · 판정
    색 · 풍선이 보이는 칸은 그대로여야 한다. 값을 바꾸거나 공정을 맞바꾸거나 색을 바꾸거나 풍선
    「Capa」 줄이 다른 칸을 보이면 `[figure:moved]` 이고, 점 차례(같은 칸 안 순위 자리)는 보지
    않는다. 칸을 더하기 전에 뜬 두 지문은 앞처럼 trace 만 보고, 한쪽만 칸이 없으면 견줄 수 없어
    벗어남이다."""
    rows: list[list[Any]] = [
        ["2026-11", "P1", 0.95, 120],
        ["2026-11", "P2", 0.8, 90],
        ["2026-12", "P3", 0.7, 80],
    ]
    colors = ["#00AA00", "#CC0000", "#CC0000"]
    steady = [{"type": "bar", "y": [1]}, {"type": "bar", "y": [2]}, {"type": "bar", "y": [3]}]

    def figure(moved: dict[str, Any], *, upright: bool) -> fp_core.Block:
        data = [*steady[:2], moved, steady[2]] if upright else [*steady, moved]
        return fp_core.figure_block({"data": data, "layout": {}})

    left_block = figure(_ranked(rows, colors, lying=False), upright=True)
    left = _manifest(tmp_path / "l.json", {"g": left_block})
    shape = {"figure": {"same": [0, 1], "moved": 1}, "figure-style": {}}
    declared = _declared(tmp_path / "d.json", _entry("g", shape))

    def run(block: fp_core.Block, base: str = left) -> int:
        right = _manifest(tmp_path / "r.json", {"g": block})
        return fp_compare.main([base, right, "--strict", "--declared", declared])

    assert run(figure(_ranked(rows, colors, lying=True), upright=False)) == 0
    assert "선언 2" in capsys.readouterr().out
    swapped = [[*rows[0][:1], "P2", *rows[0][2:]], [*rows[1][:1], "P1", *rows[1][2:]], rows[2]]
    rated = [[*row[:2], row[2] * 0.9, row[3]] for row in rows]
    wafer_hover = _RANKED_HOVER.replace("[3]", "[2]")
    for wrong, paint, hover in (
        (swapped, colors, _RANKED_HOVER),
        (rated, colors, _RANKED_HOVER),
        (rows, ["#CC0000"] * 3, _RANKED_HOVER),
        (rows, colors, wafer_hover),
    ):
        assert run(figure(_ranked(wrong, paint, lying=True, hover=hover), upright=False)) == 1
        assert "  ✗ g [figure:moved]: 그림 값 다름" in capsys.readouterr().out
    reranked = [rows[1], rows[0], rows[2]]
    assert (
        run(figure(_ranked(reranked, [colors[1], colors[0], colors[2]], lying=True), upright=False))
        == 0
    )
    capsys.readouterr()

    legacy = {k: v for k, v in left_block.items() if k != "trace_rows"}
    lying_block = figure(_ranked(rated, colors, lying=True), upright=False)
    lying_legacy = {k: v for k, v in lying_block.items() if k != "trace_rows"}
    legacy_left = _manifest(tmp_path / "l0.json", {"g": legacy})
    assert run(lying_legacy, legacy_left) == 0
    capsys.readouterr()
    assert run(lying_block, legacy_left) == 1
    assert "[figure:moved]" in capsys.readouterr().out


def test_a_declared_figure_keeps_the_bar_colours_of_its_steady_traces(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`same` 자리 trace 는 점 행(막대 판정 색)까지 그대로여야 뗀다 — 색은 꼴 해시 몫이라 그림 꼴
    선언(`figure-style {}`)이 덩이 통째로 받아도, 그대로인 trace 의 판정 색만 바뀌면 그림 값 줄은
    `[figure:same]`, 그림 꼴 줄은 `[figure-style:same]` 이다(밀린 trace 와 함께).
    `same` 밖 trace 의 색 · 글꼴만 바뀐 꼴 줄은 선언 그대로이고, 칸을 더하기 전에 뜬 두 지문은
    trace 만 본다."""

    def bars(colours: list[str], last: int, size: int = 10, tail: str = "#777") -> fp_core.Block:
        data = [
            {"type": "bar", "y": [1, 2], "marker": {"color": colours}},
            {"type": "bar", "y": [3, 4], "marker": {"color": "#555555"}},
            {"type": "bar", "y": [last], "marker": {"color": tail}},
        ]
        return fp_core.figure_block({"data": data, "layout": {"font": {"size": size}}})

    shape = {"figure": {"same": [0, 1]}, "figure-style": {}}
    declared = _declared(tmp_path / "d.json", _entry("g", shape))
    left_block = bars(["#00AA00", "#CC0000"], 5)
    left = _manifest(tmp_path / "l.json", {"g": left_block})

    def run(block: fp_core.Block, base: str = left) -> str:
        right = _manifest(tmp_path / "r.json", {"g": block})
        code = fp_compare.main([base, right, "--strict", "--declared", declared])
        return f"{code} {capsys.readouterr().out}"

    out = run(bars(["#00AA00", "#CC0000"], 6, size=12))
    assert out.startswith("0 ") and "선언 2" in out, out
    out = run(bars(["#CC0000", "#00AA00"], 6, size=12))
    assert out.startswith("1 ") and "  ✗ g [figure:same]: 그림 값 다름" in out, out
    assert "  ! g [figure-style:same]: 그림 꼴" in out, out
    out = run(bars(["#CC0000", "#00AA00"], 5))  # 값은 그대로 — 꼴 줄 하나만
    assert out.startswith("1 ") and "  ! g [figure-style:same]" in out, out
    assert "[figure:" not in out, out
    out = run(bars(["#00AA00", "#CC0000"], 6, tail="#000"))  # same 밖 trace 의 색은 꼴 선언 몫
    assert out.startswith("0 ") and "선언 2" in out, out

    legacy = {k: v for k, v in left_block.items() if k != "trace_rows"}
    swapped = bars(["#CC0000", "#00AA00"], 6, size=12)
    legacy_left = _manifest(tmp_path / "l0.json", {"g": legacy})
    out = run({k: v for k, v in swapped.items() if k != "trace_rows"}, legacy_left)
    assert out.startswith("0 "), out


def test_a_declared_item_change_must_drop_and_add_exactly_the_declared_items(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """항목 선언은 빠진 · 새 항목 digest 가 `left_only` · `right_only` 와 같을 때만 뗀다 — 다른
    항목도 바뀌거나 선언한 새 항목이 빠지면 실패(`[items:only]`)다."""
    left = _manifest(tmp_path / "l.json", {"u": fp_core.items_block(["p", "q", "r"])})
    entry = _entry("u", {"items": {"left_only": [_item("r")], "right_only": [_item("s")]}})
    declared = _declared(tmp_path / "d.json", entry)

    def run(*items: str) -> int:
        right = _manifest(tmp_path / "r.json", {"u": fp_core.items_block(list(items))})
        return fp_compare.main([left, right, "--strict", "--declared", declared])

    assert run("p", "q", "s") == 0
    assert "선언 1" in capsys.readouterr().out
    assert run("p", "z", "s") == 1
    assert "  ✗ u [items:only]: items 다름 — 왼쪽에만 2 · 오른쪽에만 2" in capsys.readouterr().out
    assert run("p", "q") == 1
    assert "[items:only]" in capsys.readouterr().out


def test_a_declared_item_change_keeps_the_other_items_in_order(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """항목 선언은 빠진 · 새 항목 밖 항목이 차례까지 같을 때만 뗀다 — 선언한 바뀜이 있는 판에서
    남은 항목의 차례가 바뀌면 실패(`[items:order]`)다(선언 없는 판의 「차례만 다름」 과 같은 뜻).
    겹친 항목이 있어도 어느 것을 뺄지 고르지 않는다."""
    left = _manifest(tmp_path / "l.json", {"u": fp_core.items_block(["p", "q", "r", "p"])})
    entry = _entry("u", {"items": {"left_only": [_item("r")], "right_only": [_item("s")]}})
    declared = _declared(tmp_path / "d.json", entry)

    def run(*items: str) -> int:
        right = _manifest(tmp_path / "r.json", {"u": fp_core.items_block(list(items))})
        return fp_compare.main([left, right, "--strict", "--declared", declared])

    assert run("p", "q", "p", "s") == 0
    assert run("s", "p", "q", "p") == 0
    assert run("q", "p", "p", "s") == 1
    assert "  ✗ u [items:order]: items 다름 — 왼쪽에만 1 · 오른쪽에만 1" in capsys.readouterr().out
    assert run("p", "p", "q", "s") == 1
    assert "[items:order]" in capsys.readouterr().out


def test_a_declared_item_change_may_name_candidates_one_per_db_state(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """빠진 · 새 항목 칸이 digest 목록의 목록이면 DB 상태마다 다른 후보다 — 실제로 빠진 항목
    다중집합이 후보 가운데 하나와 같을 때만 뗀다(HOME GAP 토글 줄의 잠김 칸이 공용 비교 대상 유무로
    갈림). 후보 밖이면 실패(`[items:only]`)이고, 남은 항목 차례 좁힘은 후보 판에도 그대로다."""
    left_open = fp_core.items_block([["p"], ["GAP", "False", "False"], ["q"]])
    left_locked = fp_core.items_block([["p"], ["GAP", "False", "True"], ["q"]])
    open_row, locked_row = left_open["item_digests"][1], left_locked["item_digests"][1]
    candidates = {"left_only": [[open_row], [locked_row]], "right_only": []}
    declared = _declared(tmp_path / "d.json", _entry("u", {"items": candidates}))

    def run(left: fp_core.Block, *rows: list[str]) -> int:
        paths = (tmp_path / "l.json", tmp_path / "r.json")
        sides = (left, fp_core.items_block([list(row) for row in rows]))
        argv = [_manifest(path, {"u": side}) for path, side in zip(paths, sides, strict=True)]
        return fp_compare.main([*argv, "--strict", "--declared", declared])

    assert run(left_open, ["p"], ["q"]) == 0
    assert "선언 1" in capsys.readouterr().out
    assert run(left_locked, ["p"], ["q"]) == 0
    assert "선언 1" in capsys.readouterr().out
    other = fp_core.items_block([["p"], ["GAP", "True", "False"], ["q"]])
    assert run(other, ["p"], ["q"]) == 1
    assert "  ✗ u [items:only]: items 다름 — 왼쪽에만 1 · 오른쪽에만 0" in capsys.readouterr().out
    assert run(left_open, ["p"], ["z"]) == 1
    assert "[items:only]" in capsys.readouterr().out
    assert run(left_locked, ["q"], ["p"]) == 1
    assert "[items:order]" in capsys.readouterr().out


@pytest.mark.parametrize(
    "only",
    [
        [["a1b2c3d4e5f6"]],  # 후보 하나는 글 목록으로 적는다
        [["a1b2c3d4e5f6"], ["a1b2c3d4e5f6"]],  # 같은 후보 둘
        [["a1b2c3d4e5f6", "b"], ["b", "a1b2c3d4e5f6"]],  # 차례만 다른 같은 다중집합
        [["a1b2c3d4e5f6"], "b"],  # 섞인 꼴
        [["a1b2c3d4e5f6"], [""]],  # 빈 digest
    ],
)
def test_a_candidate_list_must_name_two_distinct_candidates(
    tmp_path: Path, only: list[Any]
) -> None:
    left = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE)})
    declared = _declared(
        tmp_path / "d.json", _entry("t", {"items": {"left_only": only, "right_only": []}})
    )

    assert fp_compare.main([left, left, "--declared", declared]) == 2


def test_a_declaration_with_rounds_holds_only_in_those_rounds(tmp_path: Path) -> None:
    """`rounds` 를 적은 선언(빈 설비 DB 회차에만 서는 바뀜)은 회차 머리가 그 이름인 판에서만 건다 —
    회차 머리가 없는 판(사내 펜스)에서는 같은 바뀜도 실패(`round`)로 남는다."""
    entry = _entry(
        "u",
        {"items": {"left_only": [_item("q")], "right_only": [_item("z")]}},
        rounds=["empty_fleet"],
    )
    declared = fp_compare.load_declared(
        Path(_declared(tmp_path / "d.json", entry)).read_text(encoding="utf-8")
    )
    for round_name, matched in (("empty_fleet", 1), (None, 0)):
        header = {} if round_name is None else {"round": round_name}
        left = fp_core.manifest({**HEADER, **header}, {"u": fp_core.items_block(["p", "q"])})
        right = fp_core.manifest({**HEADER, **header}, {"u": fp_core.items_block(["p", "z"])})
        found = fp_core.compare(left, right)
        kept, apart, missed = fp_compare.split_declared(found, declared, left, right)
        assert len(apart) == matched and len(kept) == 1 - matched, round_name
        assert list(missed.values()) == ([] if matched else ["round"])


def test_value_lines_follow_their_declared_shape(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--show-values 의 값 줄(`items-values`)은 제 꼴(items)을 따른다 — 선언 꼴 · 좁힘이 맞으면
    함께 따로 센다."""
    left = _manifest(tmp_path / "l.json", {"u": fp_core.items_block(["p", "q"], keep_values=True)})
    right = _manifest(tmp_path / "r.json", {"u": fp_core.items_block(["p", "z"], keep_values=True)})
    narrow = {"items": {"left_only": [_item("q")], "right_only": [_item("z")]}}
    declared = _declared(tmp_path / "d.json", _entry("u", narrow))

    assert fp_compare.main([left, right, "--show-values", "--declared", declared]) == 0
    head = capsys.readouterr().out.splitlines()[0]
    assert "실패 0 · 경고 0 · 정보 0 · 선언 2" in head and "짚힌 덩이 실패 0" in head, head


@pytest.mark.parametrize(
    ("entries", "extra"),
    [
        ((_entry("t", ["row-order"]),), {}),  # 앞 판 꼴(꼴 이름 목록 — 좁힘 없음)
        ((_entry("t", {"missing": {}}),), {}),
        ((_entry("t", {"kind": {}}),), {}),
        ((_entry("t", {"unfilled": {}}),), {}),
        ((_entry("t", {"stood": {}}),), {}),
        ((_entry("t", {"other": {}}),), {}),
        ((_entry("t", {"items-values": {"left_only": [], "right_only": []}}),), {}),
        ((_entry("t", {"display": {}}),), {}),
        ((_entry("t", {"rows": {}}),), {}),
        ((_entry("t", {}),), {}),
        ((_entry("t", {"figure": {}}),), {}),
        ((_entry("t", {"figure": {"same": [-1]}}),), {}),
        ((_entry("t", {"figure": {"same": [True]}}),), {}),
        ((_entry("t", {"figure": {"same": [0, 0]}}),), {}),
        ((_entry("t", {"figure": {"same": [], "moved": 0}}),), {}),
        ((_entry("t", {"figure": {"same": [], "moved": True}}),), {}),
        ((_entry("t", {"figure": {"moved": 1}}),), {}),
        ((_entry("t", {"items": {"left_only": [], "right_only": [], "moved": 1}}),), {}),
        ((_entry("t", {"items": {"left_only": []}}),), {}),
        ((_entry("t", {"items": {"left_only": [], "right_only": [""]}}),), {}),
        ((_entry("t", {"items": {"left_only": [], "right_only": [], "n": 1}}),), {}),
        ((_entry("t", {"row-order": {"same": []}}),), {}),
        ((_entry("t", {"row-order": {}}, rounds=[]),), {}),
        ((_entry("t", {"row-order": {}}, rounds="empty_fleet"),), {}),
        ((_entry("(머리)", {"row-order": {}}),), {}),
        ((_entry("t", {"row-order": {}}), _entry("t", {"items": {}})), {}),
        ((_entry("t", {"row-order": {}}),), {"schema": "fp-declared/1"}),
        ((), {}),
    ],
)
def test_a_declaration_that_could_hide_a_change_without_narrowing_is_refused(
    tmp_path: Path, entries: tuple[dict[str, Any], ...], extra: dict[str, Any]
) -> None:
    """좁힐 칸이 없는 꼴(덩이가 서지 않음 · 갈래 다름 · 회차 줄 · 갈래 모를 다름 · 값 줄 · 보이는
    글 · 행 값)과 좁힘 칸이 빠지거나 틀린 꼴, 앞 판 꼴 · 빈 회차 · 머리 줄 · 겹친 덩이 · 빈 목록은
    선언 파일로 받지 않는다(종료 2)."""
    left = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE)})
    declared = _declared(tmp_path / "d.json", *entries, **extra)

    assert fp_compare.main([left, left, "--declared", declared]) == 2


def test_a_declaration_line_needs_its_ledger_and_reason(tmp_path: Path) -> None:
    left = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE)})
    full = _entry("t", {"row-order": {}})
    for broken in (
        {k: v for k, v in full.items() if k != "why"},
        {**full, "why": " "},
        {**full, "ledger": []},
        {**full, "note": "칸 더함"},
    ):
        path = _declared(tmp_path / "d.json", broken)
        assert fp_compare.main([left, left, "--declared", path]) == 2, broken


def test_a_stop_line_names_the_side_but_not_the_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """종료 2 의 멈춤 줄은 어느 파일인지(왼쪽 · 오른쪽 · 선언)만 말하고 파일 자리는 싣지 않는다 —
    사내에서는 자리에 계정 이름이 든다(런북 7-46 ③ 은 첫 「:」 앞 앞머리만 옮긴다)."""
    present = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE)})
    gone = str(tmp_path / "fp-now.json")
    for argv, head in (
        ([gone, present], "멈춤 — 왼쪽 지문 목록을 읽지 못했다: "),
        ([present, gone], "멈춤 — 오른쪽 지문 목록을 읽지 못했다: "),
        ([present, present, "--declared", gone], "멈춤 — 선언 파일을 읽지 못했다: "),
    ):
        assert fp_compare.main(argv) == 2
        err = capsys.readouterr().err
        assert err.startswith(head) and str(tmp_path) not in err and "fp-now" not in err, err


def test_a_report_that_cannot_be_written_stops_without_the_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """보고 json 을 쓰지 못하면(폴더 자리 · 잠긴 파일) Traceback 없이 멈춤 줄 하나와 종료 2 다 —
    머리 줄 · 실패 셈과 앞뒤가 어긋난 종료 1 이 아니고, 멈춤 줄에 자리가 없다(런북 7-46 ③)."""
    present = _manifest(tmp_path / "l.json", {"t": fp_core.table_block(BASE)})
    folder = tmp_path / "fp-diff.json"
    folder.mkdir()

    assert fp_compare.main([present, present, "--json", str(folder)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("멈춤 — 보고 json 을 쓰지 못했다: ") and str(tmp_path) not in err, err
    assert "fp-diff" not in err and "Traceback" not in err


def test_the_repo_declaration_names_registered_blocks_codes_and_rounds() -> None:
    """저장소 선언(`docs/react/fp_declared.json` — 런북 7-46 ③ 이 넘김)은 읽히고, 덩이는 모두
    등록표 덩이, 꼴은 견줌이 실제로 쓰는 줄 꼴 이름, 회차는 등록표 회차 이름, 항목 digest 는 행
    요약값 꼴이다(오타는 아무 줄도 떼지 못해 조용히 낡는다). 목록이 개편 장부 선언과 한 벌인지는
    장부를 가진 정본 개발 쪽 확인이 본다."""
    path = PROJECT_ROOT / "docs" / "react" / "fp_declared.json"
    declared = fp_compare.load_declared(path.read_text(encoding="utf-8"))
    registry = fp_registry.load()
    registered = {block.id for block in registry.blocks()}
    source = (PROJECT_ROOT / "scripts" / "fp_core.py").read_text(encoding="utf-8")
    written = set(re.findall(r'Finding\(\s*bid,\s*"(?:fail|warn|info)",\s*"([\w-]+)"', source))
    listlike = {
        kind
        for kind, comparer in fp_core._COMPARERS.items()
        if comparer is fp_core._compare_listlike
    }
    written |= listlike

    assert declared and set(declared) <= registered, sorted(set(declared) - registered)
    unknown = {
        block: sorted(set(entry.shape) - written)
        for block, entry in declared.items()
        if set(entry.shape) - written
    }
    assert unknown == {}, unknown
    rounds = {name for entry in declared.values() for name in entry.rounds or ()}
    assert rounds <= set(registry.rounds), sorted(rounds - set(registry.rounds))
    digests = [
        digest
        for entry in declared.values()
        for narrowing in entry.shape.values()
        for key in ("left_only", "right_only")
        if key in narrowing
        for candidate in fp_compare.only_candidates(narrowing, key)
        for digest in candidate.elements()
    ]
    assert digests and all(re.fullmatch(r"[0-9a-f]{12}", d) for d in digests), digests


# ---------------------------------------------------------- 2단(지금 앱 화면) — 따로 한 프로세스
def test_screen_capture_runs_on_the_seed_copy(seed_copy: tuple[Path, Path], tmp_path: Path) -> None:
    """뜨는 파일이 conftest 대역 · 화면 코드가 바뀌어도 도는지 — 내장 시드로 Static Capa 한 판."""
    sim, eq = seed_copy
    out = tmp_path / "screens.json"
    argv = ["--sim", str(sim), "--eq", str(eq), "--work", str(tmp_path / "w"), "--out", str(out)]

    assert fp_screens.main(argv) == 0
    manifest = fp_core.load_manifest(out.read_text(encoding="utf-8"))
    assert manifest["header"]["today"] == fp_service.DEFAULT_TODAY
    assert manifest["header"]["input"] == fp_service.input_identity(sim, eq)
    present = set(manifest["blocks"])
    assert {
        "static_capa/title",
        "static_capa/conditions",
        "static_capa/card.threshold",
        "static_capa/menu",
        "static_capa/alerts",
        "static_capa/shell_alerts",
        "static_capa/warning.heading",
    } <= present
    assert present <= set(fp_registry.load().api_block_ids()), "지문 목록에는 등록표 id 만"


def test_screen_capture_stops_when_the_registry_count_is_off(
    seed_copy: tuple[Path, Path], tmp_path: Path
) -> None:
    """등록표가 적은 구획 수가 화면과 다르면 「위치 어긋남」 으로 멈춘다 — 표가 하나 더 서면 뒤
    번호가 밀린다."""
    sim, eq = seed_copy
    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    screen = next(item for item in data["screens"] if item["id"] == "static_capa")
    for block in screen["blocks"]:
        if block["apptest"].get("source") == "section":
            block["apptest"]["count"] = 3
    registry = tmp_path / "registry.json"
    registry.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "screens.json"
    argv = ["--sim", str(sim), "--eq", str(eq), "--work", str(tmp_path / "w"), "--out", str(out)]

    assert fp_screens.main([*argv, "--registry", str(registry)]) != 0
    report = json.loads(out.with_suffix(".report.json").read_text(encoding="utf-8"))
    assert "위치 어긋남" in str(report["pages"]["static_capa"]["error"])


def test_saved_responses_are_named_by_the_whole_path(tmp_path: Path) -> None:
    """저장 응답은 경로 전체 이름을 먼저 읽는다 — 끝 마디가 같은 두 창구(`…/load-conversion/files`
    · `…/required-shortening/files`)가 같은 파일을 읽지 않는다(F6). 옛 꼴(끝 마디)로 물러선다."""
    saved = tmp_path / "responses"
    saved.mkdir()
    plan = "/api/v1/views/load-conversion/files"
    shortening = "/api/v1/views/required-shortening/files"
    assert fp_api.saved_name(plan) == "api__v1__views__load-conversion__files.json"
    (saved / fp_api.saved_name(plan)).write_text(json.dumps({"who": "plan"}), encoding="utf-8")
    (saved / fp_api.saved_name(shortening)).write_text(
        json.dumps({"who": "shortening"}), encoding="utf-8"
    )
    (saved / "static-capa.json").write_text(json.dumps({"who": "old"}), encoding="utf-8")
    fetch = fp_api.file_fetcher(saved)
    assert fetch(plan, {})["who"] == "plan"
    assert fetch(shortening, {})["who"] == "shortening"
    assert fetch("/api/v1/views/static-capa", {})["who"] == "old"
    with pytest.raises(fp_api.ViewUnavailable):
        fetch("/api/v1/views/home", {})


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        (406.33299999999997, "406.333"),
        (406.0, "406"),
        (1234, "1234"),
        (0.5, "0.5"),
        (1.23456, "1.2346"),
        (2.00005, "2"),
        (0.0000123, "0.00001"),
        (-3.25, "-3.25"),
    ],
)
def test_the_default_number_text_matches_streamlit_and_the_server(value: float, shown: str) -> None:
    """칸 설정 없는 수 칸 글 — 지금 앱 쪽 흉내(`fp_core.default_number_text`)와 새 서버
    (`cell_text.dataframe_default_number`)가 Streamlit `formatNumber` 기본 갈래와 같은 글(F2)."""
    from capa_simulation.api.cell_text import dataframe_default_number

    assert fp_core.default_number_text(value) == shown
    assert dataframe_default_number(value) == shown
    assert fp_core.browser_cell_text(value, None) == shown


def test_unregistered_response_blocks_are_written_to_the_header() -> None:
    """등록표 밖 응답 덩이가 조용히 빠지지 않는다(F3) — 표 · 그림 · 큰 자료와 꼴 목록(`form`)에
    없는 작은 덩이(KPI 줄 — F1)는 `data`, 꼴 목록에 적은 것만 `meta`, 등록표 `new_only` 에 적은
    것은 따로. 견줌은 그 자료 덩이를 정보 줄로 알린다."""
    registry = fp_registry.parse(
        {
            "schema": "t",
            "screens": [],
            "new_only": {"s/only": "새 화면 전용"},
            "form": {"s/tabs": "탭 이름표", "s/grid": "표지만 꼴 목록에 있어도 표는 자료"},
        }
    )
    done = fp_api.Captured()
    for name, payload in (
        ("s/table", {"columns": [], "rows": []}),
        ("s/figure", {"data": [], "layout": {}}),
        ("s/big", {"items": ["가" * 2000]}),
        ("s/kpis", {"items": [{"label": "부족 공정", "value": "6 / 12"}]}),
        ("s/grid", {"columns": [], "rows": []}),
        ("s/tabs", {"items": ["가", "나"]}),
        ("s/only", {"rows": []}),
    ):
        done.unregistered[name] = fp_api.payload_class(registry, name, payload)
    head = fp_api.unregistered_header(registry, done)
    assert head == {
        "data": ["s/big", "s/figure", "s/grid", "s/kpis", "s/table"],
        "new_only": ["s/only"],
        "covered": [],
        "meta": ["s/tabs"],
    }
    left = fp_core.manifest({"route": "screens"}, {})
    right = fp_core.manifest({"route": "api", "unregistered": head}, {})
    notes = fp_core.compare(left, right)
    assert [(note.code, note.severity) for note in notes] == [("unregistered", "info")]
    assert "s/table" in notes[0].detail


def _spec(api: dict[str, Any], kind: str = "table") -> fp_registry.BlockSpec:
    return fp_registry.BlockSpec(
        id="s/x", kind=kind, screen="s", owner="screen", state="first", apptest={},
        producer="", api={"view": "v", **api},
    )  # fmt: skip


def test_shape_payload_reads_the_part_the_screen_draws() -> None:
    """등록표 `api` 칸이 화면 상태 덩이 안 React 가 그리는 자리를 덩이 꼴로 바꾼다(F3) — pick(없는
    자리면 None) · item_field · records(+ column_help) · filter · drop · figure_long · join."""
    shape = fp_api.shape_payload
    month = {"202611": {"cards": [{"title": "① 소요", "formula": "식", "notes": ["가", "나"]}]}}
    joined = {"list": "cards", "fields": ["title", "formula", "notes"]}
    assert shape(_spec({"pick": ["202611"], "join": joined}, "text"), month) == {
        "items": ["① 소요 식 가 나"]
    }
    assert shape(_spec({"pick": ["#0"], "join": joined}, "text"), month) == {
        "items": ["① 소요 식 가 나"]
    }
    assert shape(_spec({"pick": ["202612"], "join": joined}, "text"), month) is None
    assert shape(_spec({"item_field": "text"}, "items"), {"items": [{"id": 1, "text": "A"}]}) == {
        "items": ["A"]
    }
    cutoff = {"rows": [{"공정": "Mold", "Cutoff일수": 7.0}], "column_help": {"Cutoff일수": "풍선"}}
    table = shape(_spec({"records": ["공정", "Cutoff일수"]}), cutoff)
    assert table["columns"] == [
        {"name": "공정", "label": "공정"},
        {"name": "Cutoff일수", "label": "Cutoff일수", "help": "풍선"},
    ]
    kinded = {"records": ["공정", "Cutoff일수"], "record_kinds": {"Cutoff일수": "number"}}
    assert shape(_spec(kinded), cutoff)["columns"][1] == {
        "name": "Cutoff일수", "label": "Cutoff일수", "help": "풍선", "kind": "number",
    }  # fmt: skip
    rules = {
        "columns": [{"name": "페이지", "label": "페이지"}, {"name": "값", "label": "값"}],
        "rows": [["A", 1], ["B", 2], ["A", 3]],
    }
    picked = shape(_spec({"filter": {"페이지": "A"}, "drop": ["페이지"]}), rules)
    assert picked["columns"] == [{"name": "값", "label": "값"}]
    assert picked["rows"] == [[1], [3]]
    figure = {"data": [{"name": "가용", "x": ["W1", "W2"], "y": [1.5, 2]}]}
    long = shape(_spec({"figure_long": {"x": "주", "series": "상태", "y": "대수"}}), figure)
    assert long["rows"] == [["W1", "가용", 1.5], ["W2", "가용", 2]]
    lob = {"title": "LOB", "months": ["26.11"], "rows": [{"label": "확보율", "cells": [
        {"chip": {"text": "108%", "status": "warning"}, "name": "Mold"}]}]}  # fmt: skip
    lob_join = {"fields": ["title", "=월", "months", "rows"], "skip": ["status"]}
    assert shape(_spec({"join": lob_join}, "text"), lob) == {
        "items": ["LOB 월 26.11 확보율 108% Mold"]
    }
    unit = {
        "items": [{"name": "U1", "dates": [["현재", "27.09"], ["단축", "27.08"]], "kind": "cut"}]
    }
    dates = {"list": "items", "each": True, "skip": ["kind"],
             "fields": ["name", {"each": "dates", "sep": "→"}]}  # fmt: skip
    shaped = shape(_spec({"join": dates}, "text"), unit)
    assert shaped == {"items": ["U1 현재 27.09 → 단축 27.08"]}


def test_an_empty_records_table_keeps_the_kind_react_hardcodes() -> None:
    """빈 표(행 0)는 값이 없어 칸 갈래를 짐작하면 글이 된다 — 지금 앱 칸 설정(NumberColumn)은
    수라 머리 꼴 경고가 났다(빈 설비 DB 회차 Cut-off). 등록표 `record_kinds` 가 React 가 화면
    코드에 박은 갈래를 주면 지금 앱 쪽과 같은 머리이고, 주지 않으면 앞 판 그대로 글이다."""
    help_text = "풍선"
    current = fp_core.table_block(
        pd.DataFrame({"공정": [], "Cutoff일수": []}),
        header=[["공정", "text", "", []], ["Cutoff일수", "number", help_text, []]],
    )
    empty = {"rows": [], "column_help": {"Cutoff일수": help_text}}
    records = {"records": ["공정", "Cutoff일수"]}

    def served(api: dict[str, Any]) -> fp_core.Block:
        spec = _spec(api)
        return fp_api.block_from_payload(spec, fp_api.shape_payload(spec, empty), keep=False)

    kinded = served({**records, "record_kinds": {"Cutoff일수": "number"}})
    assert kinded["header"] == current["header"]
    assert fp_core._compare_header("t", current, kinded, False) == []
    guessed = served(records)
    assert [item.code for item in fp_core._compare_header("t", current, guessed, False)] == [
        "header"
    ]


def test_a_vega_figure_compares_its_spec_and_data_whatever_the_dataset_names() -> None:
    """Altair 그림 덩이(R7) — 지금 앱 그림 칸(명세 + Arrow 틀, 이름은 바이트 해시)과 새 서버
    덩이(명세 + 행 목록, 이름은 행 해시)는 이름을 차례 번호로 바꾸고 자료를 표로 펴서 같은
    값이다. 명세 한 칸(막대 색)만 달라도 값이 다르다."""
    spec = {"data": {"name": "aaa"}, "mark": {"type": "bar"}, "encoding": {"x": {"field": "주"}}}
    frame = pd.DataFrame(
        {"주차시작일": pd.to_datetime(["2026-11-02"]), "주": ["W45"], "대수": [418.333]}
    )
    current = fp_core.value_block(fp_core.vega_value(spec, {"aaa": frame}))
    rows = [{"주차시작일": "2026-11-02", "주": "W45", "대수": 418.333}]
    payload: dict[str, Any] = {
        "spec": {**spec, "data": {"name": "bbb"}},
        "datasets": {"bbb": rows},
        "config": {},
    }
    react = fp_api.block_from_payload(
        _spec({"vega_spec": True}, "value"),
        fp_api.shape_payload(_spec({"vega_spec": True}, "value"), payload),
        keep=False,
    )
    assert (
        fp_core.compare(
            fp_core.manifest({}, {"s/x": current}), fp_core.manifest({}, {"s/x": react})
        )
        == []
    )
    recolored = {**payload, "spec": {**payload["spec"], "mark": {"type": "bar", "color": "red"}}}
    other = fp_api.block_from_payload(
        _spec({"vega_spec": True}, "value"),
        fp_api.shape_payload(_spec({"vega_spec": True}, "value"), recolored),
        keep=False,
    )
    assert [note.code for note in fp_core._compare_value("s/x", current, other, False)] == ["value"]


def test_header_shape_compares_label_kind_help_and_editable_options() -> None:
    """머리 꼴(F4 · F5) — 지금 앱 칸 설정과 새 서버 칸 설명을 같은 꼴로 짓고, 풍선 · 칸 갈래가
    다르면 꼴 경고다. 읽기 표 · 잠긴 칸의 고름 선택지는 보이지 않아 뺀다. 빈 열은 갈래를 견주지
    않는다."""
    frame = pd.DataFrame({"공정": ["a"], "값": [1.5], "빈": [None]})
    config = {
        "공정": {"type_config": {"type": "selectbox", "options": [{"value": "a", "label": "A"}]}},
        "값": {"type_config": {"type": "number", "format": "%.1f"}, "help": "풍선"},
        "빈": {"type_config": {"type": "number"}},
    }
    read_only = fp_core.browser_header(frame, config)
    assert read_only == [["공정", "text", "", []], ["값", "number", "풍선", []], ["빈", "", "", []]]
    assert fp_core.browser_header(frame, config, editable=True)[0] == ["공정", "text", "", ["A"]]
    left = fp_core.table_block(frame, header=read_only, keep_values=True)
    same = fp_core.table_block(frame, header=read_only, keep_values=True)
    assert fp_core._compare_table("t", left, same, True) == []
    other = [read_only[0], ["값", "text", "", []], read_only[2]]
    changed = fp_core.table_block(frame, header=other, keep_values=True)
    found = fp_core._compare_table("t", left, changed, True)
    assert [(item.code, item.severity) for item in found] == [
        ("header", "warn"),
        ("header-values", "warn"),
    ]
    assert fp_core.failed(found, strict=True) and not fp_core.failed(found)
    assert fp_core.kind_class("percent", [0.5]) == "number"
    assert fp_core.kind_class(None, [True, None]) == "checkbox"
    assert fp_core.kind_class("date", ["2026-11-02"]) == "text"
    assert fp_api.js_string(2.0) == "2" and fp_api.js_string(None) == ""


def test_a_block_with_its_own_query_is_fetched_with_it() -> None:
    """등록표 `api.query`(그 덩이가 서는 조건 — 지금 앱 `apptest.session` 의 짝, HOME GAP 덤벨)는
    같은 창구라도 덧 질의를 실은 요청 한 번으로 따로 뜬다."""
    registry = fp_registry.parse(
        {
            "schema": fp_registry.SCHEMA,
            "screens": [
                {
                    "id": "s",
                    "path": "s.py",
                    "title": "S",
                    "blocks": [
                        {"id": "s/a", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/a"}, "today": "free"},
                        {"id": "s/b", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/b", "query": {"gap": "1"}},
                         "today": "free"},
                    ],
                }
            ],
        }
    )  # fmt: skip
    asked: list[dict[str, str]] = []

    def fetch(path: str, query: Any) -> dict[str, Any]:
        asked.append(dict(query))
        gap = query.get("gap") == "1"
        blocks = {"s/a": {"items": ["기본"]}, **({"s/b": {"items": ["GAP"]}} if gap else {})}
        return {"data": {"blocks": blocks, "meta": {}}}

    done = fp_api.capture(registry, fetch, {"today": "2026-11-02"})
    assert asked == [{"today": "2026-11-02"}, {"today": "2026-11-02", "gap": "1"}]
    assert set(done.blocks) == {"s/a", "s/b"}


def test_condition_blocks_are_read_from_the_rows_react_draws() -> None:
    """F5 — 조회 조건 덩이는 서버가 따로 실은 `items` 가 아니라 React 가 그리는 `rows`(이름 · 상태
    글 · 값)에서 보이는 글을 짓는다. 값 칸 key 가 `_field` 로 끝나지 않는 줄(HOME 공정 필터 —
    지금 앱 지문 뜨기가 읽지 못함)은 값을 싣지 않는다."""
    spec = fp_registry.BlockSpec(
        id="home/conditions", kind="items", screen="home", owner="screen", state="first",
        apptest={"source": "conditions"}, producer="", api={"view": "home"},
    )  # fmt: skip
    payload = {
        "items": ["시나리오", "옛 글", "기간", "26.01 → 28.12"],
        "rows": [
            {"name": "시나리오", "status": None, "value": "DEMO · r3"},
            {"name": "조회기간", "status": {"text": "적용"}, "value": "26.01 → 28.12"},
            {"name": "공정 필터", "status": None, "value": "22 / 24 공정", "key": "x_dialog_open"},
            {"name": "히트맵", "status": None, "value": "핵심 공정", "key": "x_field"},
        ],
    }
    shaped = fp_api.shape_payload(spec, payload)
    assert shaped["items"] == [
        "시나리오", "DEMO · r3", "조회기간", "적용", "26.01 → 28.12",
        "공정 필터", "히트맵", "핵심 공정",
    ]  # fmt: skip


def test_fields_picks_and_column_texts_shapes() -> None:
    """4차 넓히기 — `fields`(고른 칸 글, 빈 칸은 뺌) · `picks`(고른 값 줄 [이름표, 보이는 값,
    잠김] — 선택지 이름표 · [값, 이름표] 짝 · 목록 값 · 빈 값의 fallback · 다른 칸으로 잠김) ·
    `column_texts`(React 가 그 열을 다른 덩이 글로 그리는 편집 표)."""
    shape = fp_api.shape_payload
    heading = {"caption": "공용 버전 v1", "mark": {"text": "밖 2건", "help": None}, "csv": None}
    assert shape(_spec({"fields": ["caption", "mark.text", "mark.help", "csv", "없음"]}, "text"),
                 heading) == {"items": ["공용 버전 v1", "밖 2건"]}  # fmt: skip
    card = {
        "product": {"label": "제약 제품", "value": "DEMO-A", "disabled": False},
        "period": {"start_label": "시작", "start": 202611, "disabled": True,
                   "options": [{"value": 202611, "text": "26.11"}]},
        "general": {"input_label": "기준", "value": None, "fallback": 110},
        "held": {"label": "보유", "value": ["U1", "U2"],
                 "options": [{"value": "U1", "text": "U1 · 1"}, {"value": "U2", "text": "U2 · 1"}]},
        "upeh": {"percent": 100, "start": 202611, "options": [[202611, "26.11"]]},
    }  # fmt: skip
    picks = [
        {"label": "product.label", "value": "product.value", "disabled": "product.disabled"},
        {"label": "period.start_label", "value": "period.start", "options": "period.options",
         "disabled": "period.disabled"},
        {"label": "general.input_label", "value": "general.value", "fallback": "general.fallback"},
        {"label": "held.label", "value": "held.value", "options": "held.options"},
        {"label": "=UPEH 시작", "value": "upeh.start", "options": "upeh.options",
         "disabled": {"at": "upeh.percent", "equals": 100}},
        {"label": "없는.label", "value": "없는.value"},
    ]  # fmt: skip
    assert shape(_spec({"picks": picks}, "items"), card) == {
        "items": [
            ["제약 제품", "DEMO-A", "False"],
            ["시작", "26.11", "True"],
            ["기준", "110", "False"],
            ["보유", "U1 · 1 | U2 · 1", "False"],
            ["UPEH 시작", "26.11", "True"],
        ]
    }
    pills = {
        "general": {"label": "기준", "presets": [None, 100, 110], "none_label": "HOME 기준",
                    "unit": "%", "value": None},
        "days": {"label": "기간", "presets": [15, 30], "unit": "일", "value": 30.0},
        "odd": {"label": "여유", "presets": [0, 1], "unit": "%", "value": 2.5},
    }  # fmt: skip
    preset_picks = [{"label": f"{name}.label", "preset": name} for name in pills]
    assert shape(_spec({"picks": preset_picks}, "items"), pills) == {
        "items": [["기준", "HOME 기준", "False"], ["기간", "30일", "False"], ["여유", "", "False"]]
    }
    table = {"columns": [{"name": "공정", "label": "공정"}, {"name": "그룹", "label": "그룹"}],
             "rows": [["A", None], ["B", "PKG"]]}  # fmt: skip
    envelope = {"s/heading": {"texts": ["가 (A)", "B"]}}
    wanted = {"공정": {"block": "s/heading", "pick": ["texts"]}}
    shaped = shape(_spec({"column_texts": wanted}), table, envelope)
    assert shaped["rows"] == [
        [{"value": "A", "text": "가 (A)"}, None],
        [{"value": "B", "text": "B"}, "PKG"],
    ]
    assert shape(_spec({"column_texts": wanted}), table, {})["rows"] == table["rows"]
    spec = fp_registry.BlockSpec(
        id="s/x", kind="table", screen="s", owner="screen", state="first", apptest={},
        producer="", api={"view": "v", "text": "js_string"}, normalize={"display": True},
    )  # fmt: skip
    block = fp_api.table_payload(spec, shaped, True)
    assert block["values"]["display"][1:] == [["가 (A)", ""], ["B", "PKG"]]
    # 숨긴 칸(`hidden`)은 보이는 글에서 빠지고 자료에는 남는다(지금 앱 `browser_display` 와 같은
    # 꼴 — 7차 반박 F3, 단계 전환 › 전환 일정 목록의 설비키).
    keyed = {
        "columns": [
            {"name": "설비명", "label": "설비명"},
            {"name": "설비키", "label": "설비", "hidden": True},
        ],
        "rows": [[{"value": "EQ-01", "text": "EQ-01"}, {"value": "EQ-01", "text": "EQ-01"}]],
    }
    block = fp_api.table_payload(spec, keyed, True)
    assert block["values"]["display"] == [["설비명"], ["EQ-01"]]
    assert block["values"]["columns"] == ["설비명", "설비키"]


def test_a_frame_index_table_carries_the_index_cells_like_the_screen_side() -> None:
    """등록표 `normalize.frame_index` 덩이(가용설비 gap.check · process.table)는 새 서버 표 자료의
    `frame_index` 칸(`table_csv.index_cells`)을 해시로 싣는다 — 지금 앱 쪽은 st.dataframe 에 넘긴
    프레임 색인을 같은 함수로 받아 둔다. 기본 색인(칸 없음)이면 None, 등록표가 묻지 않으면 칸이
    없다(12차 b49)."""
    from capa_simulation.api import table_csv

    frame = pd.DataFrame({"공정": ["B", "A"], "값": [1.0, 2.0]}, index=[5, 2])
    payload = {
        "columns": [{"name": "공정", "label": "공정"}, {"name": "값", "label": "값"}],
        "rows": [["B", 1.0], ["A", 2.0]],
        table_csv.INDEX: table_csv.index_cells(frame),
    }
    spec = fp_registry.BlockSpec(
        id="s/x", kind="table", screen="s", owner="screen", state="first", apptest={},
        producer="", api={"view": "v"}, normalize={"frame_index": True},
    )  # fmt: skip
    block = fp_api.table_payload(spec, payload, False)
    assert block["frame_index"] == fp_core.frame_index_digest(table_csv.index_cells(frame))
    assert block["frame_index"] is not None
    plain = {key: value for key, value in payload.items() if key != table_csv.INDEX}
    assert fp_api.table_payload(spec, plain, False)["frame_index"] is None
    assert "frame_index" not in fp_api.table_payload(_spec({}), payload, False)


def test_number_column_without_format_and_widget_value_text() -> None:
    """꼴 없는 수 칸(걸음 1 정수 — Admin 표시순서 편집 표)은 쉼표 없는 정수 글, 걸음이 없으면 기본
    수 꼴, 흉내 내지 못하는 꼴은 None. 고른 값 글은 정수꼴 실수를 정수로(120.0 ↔ 120)."""
    config = {"type_config": {"type": "number", "min_value": 1, "step": 1}}
    assert fp_core.browser_cell_text(3, config) == "3"
    assert fp_core.browser_cell_text(None, config) == ""
    assert fp_core.browser_cell_text(1.5, config) is None
    assert fp_core.browser_cell_text(1.25, {"type_config": {"type": "number"}}) == "1.25"
    assert fp_core.browser_cell_text(0.5, {"type_config": {"type": "number", "step": 0.1}}) is None
    values = (120.0, 120, None, True, 1.5, dt.date(2026, 11, 2))
    assert [fp_core.shown_value(v) for v in values] == [
        "120", "120", "", "True", "1.5", "2026-11-02",
    ]  # fmt: skip


def test_registry_problems_know_the_new_sources() -> None:
    """새 찾는 법(help · picks · choices · component items)과 api picks 의 꼴 어긋남을 짚는다."""
    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    screen = next(item for item in data["screens"] if item["id"] == "static_capa")
    for block_id, apptest, api, kind in (
        ("static_capa/h", {"source": "help"}, None, "text"),
        ("static_capa/p", {"source": "picks"}, None, "items"),
        ("static_capa/c", {"source": "choices"}, None, "items"),
        ("static_capa/i", {"source": "component", "items": "options", "key": "k"}, None, "items"),
        ("static_capa/k", {"source": "title"}, {"view": "v", "picks": []}, "text"),
        (
            "static_capa/m",
            {"source": "title", "kept": ["month"], "session": {"x": 1}},
            None,
            "text",
        ),
    ):
        screen["blocks"].append(
            {"id": block_id, "kind": kind, "apptest": apptest, "api": api, "today": "free"}
        )
    found = fp_registry.problems(fp_registry.parse(data))
    assert any("static_capa/h" in line and "of" in line for line in found)
    assert any("static_capa/p" in line and "keys" in line for line in found)
    assert any("static_capa/m" in line and "kept" in line for line in found)
    assert any("static_capa/c" in line and "key" in line for line in found)
    assert any("static_capa/i" in line and "name" in line for line in found)
    assert any("static_capa/k" in line and "items" in line for line in found)


# --------------------------------------------------------------------------- 모듈 켬 회차(F5)
FIXTURE_MODULES = PROJECT_ROOT / "tests" / "fixtures" / "modules"


def test_registry_problems_know_the_popover_and_menu_box_lines() -> None:
    """팝오버 덩이는 key · take(label · table · captions)가 있어야 하고, 메뉴 skip_boxes 는
    목록이다. 등록표의 모듈 덩이(사이드바 상자 · Admin 「모듈 상태」 셋)는 새 서버 자리가 찼다."""
    registry = fp_registry.load()
    module_blocks = {
        "internal_modules/menu.box",
        "admin_area/modules.title",
        "admin_area/modules.table",
        "admin_area/modules.captions",
    }
    assert module_blocks <= set(registry.api_block_ids())
    for menu in ("home/menu", "static_capa/menu"):
        assert registry.block(menu).apptest["skip_boxes"] == ["internal_modules_box"]

    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    screen = next(item for item in data["screens"] if item["id"] == "static_capa")
    for block_id, apptest in (
        ("static_capa/pop", {"source": "popover", "key": "k"}),
        ("static_capa/pop2", {"source": "popover", "take": "label"}),
        ("static_capa/box", {"source": "menu", "skip_boxes": "internal_modules_box"}),
    ):
        screen["blocks"].append({"id": block_id, "kind": "text", "apptest": apptest})
    found = fp_registry.problems(fp_registry.parse(data))
    assert any("static_capa/pop:" in line and "take" in line for line in found)
    assert any("static_capa/pop2:" in line and "key" in line for line in found)
    assert any("static_capa/box:" in line and "skip_boxes" in line for line in found)


def test_plain_markdown_and_the_localized_number_text() -> None:
    """지금 앱 마크다운(굵게 · 코드 · 사람 글 막음)을 새 서버가 내리는 꾸밈 없는 글로, 수 칸 꼴
    `localized`(Intl 기본 — 세 자리 쉼표 · 소수 셋째 자리)를 흉내 낸다."""
    assert fp_core.plain_markdown("**데모 모듈** · L0 Lab · 담당 데모\\_담당") == (
        "데모 모듈 · L0 Lab · 담당 데모_담당"
    )
    assert fp_core.plain_markdown("`CAPA_MODULES_ROOT` /a/b · 별표 \\*") == (
        "CAPA_MODULES_ROOT /a/b · 별표 *"
    )
    assert [fp_core.localized_cell(v) for v in (None, 0, 1234, 1234567, 12.5, 1234.5678)] == [
        "", "0", "1,234", "1,234,567", "12.5", "1,234.568",
    ]  # fmt: skip
    config = {"type_config": {"type": "number", "format": "localized"}}
    assert fp_core.browser_cell_text(12345, config) == "12,345"


LOCALIZED_VALUES = [
    0, -0.0, 1234, -1234, 1234567, 12.5, 1234.5678, -0.0004, 0.0005, 2.0005, -2.0005, 1e21 / 1e6,
    999.9996, 0.1 + 0.2, -1234.5,
]  # fmt: skip


def test_the_localized_number_text_is_what_intl_gives() -> None:
    """`localized_cell` 흉내를 Intl 과 견준다 — 지금 앱 수 칸 꼴 `localized` 는 프런트가
    `Intl.NumberFormat(navigator.languages)` 기본값으로 쓴다(한국어 브라우저 — 끊음은 쉼표). 음의
    0(-0.0)도 Intl 처럼 「-0」 이다(부호 표시 auto)."""
    from js_runner import run_js_json

    script = (
        "const values = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
        "const f = new Intl.NumberFormat(['ko-KR']);"
        "process.stdout.write(JSON.stringify(values.map((v) => f.format(v === '-0' ? -0 : v))));"
    )
    values = ["-0" if v == 0 and str(v).startswith("-") else v for v in LOCALIZED_VALUES]
    expected = run_js_json(script, what="localized 수 칸 Intl 견줌", stdin=json.dumps(values))
    assert [fp_core.localized_cell(v) for v in LOCALIZED_VALUES] == expected


def test_the_module_header_must_match_and_the_served_one_comes_from_the_module_routes() -> None:
    """머리 `modules`(모듈 판 정체) — 두 판이 다르면 견주지 않는다(한쪽만 켰어도). 새 서버 쪽은
    모듈 창구가 응답 머리에 실은 값이고, 창구마다 다르면 멈춘다. 안 켠 판(없음)끼리는 같다."""
    header = {"input": "i", "today": "2026-11-02"}
    block = {"a": fp_core.text_block(["1"])}
    on = fp_core.manifest({**header, "modules": "6:abc"}, block)
    other = fp_core.manifest({**header, "modules": "5:def"}, block)
    off = fp_core.manifest({**header, "modules": None}, block)
    old = fp_core.manifest(header, block)

    assert fp_core.compare(on, on) == []
    assert fp_core.compare(off, old) == []
    for left, right in ((on, other), (on, off), (off, on)):
        found = fp_core.compare(left, right)
        assert [f.code for f in found] == ["header"] and "modules" in found[0].detail

    done = fp_api.Captured()
    done.metas = {
        "/api/v1/views/static-capa": {"input": "i", "today": "2026-11-02"},
        "/api/v1/shell/modules": {"input": "i", "today": "2026-11-02", "modules": "6:abc"},
    }
    registry = fp_registry.load()
    served = fp_api.served_header(registry, done, expected_input="i", today="2026-11-02")
    assert served["modules"] == "6:abc"
    done.metas["/api/v1/admin/modules"] = {"input": "i", "today": "2026-11-02", "modules": "x"}
    with pytest.raises(fp_api.ContractError, match="modules"):
        fp_api.served_header(registry, done, expected_input="i", today="2026-11-02")


def test_compare_cli_ignore_header_takes_the_module_identity_too(tmp_path: Path) -> None:
    """일부러 어긋낸 판(새 서버 쪽만 모듈 하나 뺌)은 머리에서 멈추고, `--ignore-header` 면 덩이
    다름으로 짚는다."""
    header = {"input": "i", "today": "2026-11-02"}
    left = tmp_path / "l.json"
    right = tmp_path / "r.json"
    left.write_text(
        json.dumps(
            fp_core.manifest({**header, "modules": "6:a"}, {"m": fp_core.items_block([["x", "y"]])})
        ),
        encoding="utf-8",
    )
    right.write_text(
        json.dumps(fp_core.manifest({**header, "modules": "4:b"}, {"m": fp_core.items_block([])})),
        encoding="utf-8",
    )
    report = tmp_path / "rep.json"
    assert fp_compare.main([str(left), str(right), "--json", str(report)]) == 1
    assert list(json.loads(report.read_text(encoding="utf-8"))["blocks"]) == ["(머리)"]
    assert fp_compare.main([str(left), str(right), "--ignore-header", "--json", str(report)]) == 1
    assert list(json.loads(report.read_text(encoding="utf-8"))["blocks"]) == ["m"]


def test_api_main_refuses_a_module_root_without_the_in_process_app(
    seed_copy: tuple[Path, Path], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sim, eq = seed_copy
    argv = ["--responses", str(tmp_path), "--sim", str(sim), "--eq", str(eq)]
    out = tmp_path / "api.json"
    assert fp_api.main([*argv, "--out", str(out), "--modules", str(FIXTURE_MODULES)]) == 2
    assert "--app" in capsys.readouterr().err and not out.exists()


def test_use_modules_switches_the_root_in_this_process(monkeypatch: pytest.MonkeyPatch) -> None:
    """손 안 ASGI 판의 모듈 켬 — 뿌리 · 데이터 뿌리(임시) · 끄는 스위치(주면)를 이 프로세스
    환경에."""
    from capa_simulation import module_registry
    from capa_simulation.api import internal_modules_view

    for name in (
        module_registry.ROOT_ENV_VAR,
        module_registry.DATA_ROOT_ENV_VAR,
        module_registry.DISABLED_ENV_VAR,
    ):
        monkeypatch.setenv(name, "")
    fp_api.use_modules(FIXTURE_MODULES)
    first = internal_modules_view.root_identity()
    assert first is not None and first.split(":")[0] == str(
        sum(
            1
            for path in FIXTURE_MODULES.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        )
    )
    assert module_registry.data_root() != FIXTURE_MODULES
    fp_api.use_modules(FIXTURE_MODULES, "demo_ok")
    assert internal_modules_view.root_identity() not in (None, first)
    module_registry.clear_discovery_cache()


def test_screen_capture_with_the_modules_on_draws_the_module_blocks(
    seed_copy: tuple[Path, Path], tmp_path: Path
) -> None:
    """모듈 켬 회차(F5) — conftest 가 없는 자리로 돌린 모듈 뿌리를 뜨기만 다시 켠다. 사이드바
    「모듈」 상자 · 색인 · Admin 「모듈 상태」 팝오버 덩이가 서고, 팝오버 표가 Admin 본문 표
    자리 번호를 밀지 않으며(「위치 어긋남」 없음), 바깥 틀 메뉴는 모듈 상자 링크를 싣지 않는다."""
    sim, eq = seed_copy
    out = tmp_path / "screens.json"
    argv = [
        "--sim", str(sim), "--eq", str(eq), "--work", str(tmp_path / "w"), "--out", str(out),
        "--pages", "internal_modules,admin_area,static_capa", "--keep-values",
        "--modules", str(FIXTURE_MODULES),
    ]  # fmt: skip

    assert fp_screens.main(argv) == 0
    manifest = fp_core.load_manifest(out.read_text(encoding="utf-8"))
    identity = manifest["header"]["modules"]
    assert identity is not None and identity.startswith(
        str(
            sum(
                1
                for path in FIXTURE_MODULES.rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            )
        )
        + ":"
    )
    blocks = manifest["blocks"]
    box = blocks["internal_modules/menu.box"]["values"]
    assert box[0] == ["현황 요약", "internal_modules"]
    assert ["데모 화면 (구현중)", "mod-demo_ok-main"] in box
    assert not any(item[1].startswith("mod-") for item in blocks["static_capa/menu"]["values"])
    body = blocks["internal_modules/body"]["values"]
    assert body[0] == "데모 모듈 · L0 Lab · 담당 데모 담당", "굵게 표지는 보이는 글이 아니다"
    assert blocks["admin_area/modules.title"]["values"] == ["모듈 상태 · 켜짐 3 · 꺼짐 1 · 실패 2"]
    assert blocks["admin_area/modules.captions"]["values"][0].startswith(
        f"CAPA_MODULES_ROOT {FIXTURE_MODULES}"
    )
    assert "admin_area/modules.table" in blocks and "admin_area/process_rename.table" in blocks
    report = json.loads(out.with_suffix(".report.json").read_text(encoding="utf-8"))
    assert not [page for page, info in report["pages"].items() if info["error"]]


# 지문 대조를 부르는 판의 7장이 펜스를 두는 머리 — 런북 6-2 「새 화면 판 · 지문 도구」 가 정한다.
FINGERPRINT_PLACE = "**지문 대조 — L2**"
FINGERPRINT_ROW = "| 14 | **지문 대조 L2**"
# 이번 7장이 그 머리를 싣지 않으면 마지막으로 펜스를 실은 판의 7-0 차례 14 줄 · 7-46 ③ 절 견본을
# 본다 — 다음에 부르는 판의 7장이 옮길 꼴이 지금 코드와 맞는지는 늘 본다.
FINGERPRINT_SAMPLE = PROJECT_ROOT / "tests" / "fixtures" / "runbook_l2_fence.md"


def _fingerprint_sources() -> tuple[str, str]:
    """(지문 대조 절 글, 7-0 차례 14 줄) — 절은 머리 「지문 대조 — L2」 에서 다음 절 머리 앞까지.
    운영이 새 화면으로 바뀐 뒤에는 지문 대조를 부르는 판의 7장만 그 머리 · 펜스를 싣는다(런북
    6-2 「새 화면 판 · 지문 도구」) — 싣지 않은 판이면 견본(`tests/fixtures/runbook_l2_fence.md`)을
    읽는다."""
    text = (PROJECT_ROOT / "docs" / "internal_update_runbook.md").read_text(encoding="utf-8")
    seven = text.split("\n## 7. ", 1)[1].split("\n## 8. ", 1)[0]
    if FINGERPRINT_PLACE not in seven:
        seven = FINGERPRINT_SAMPLE.read_text(encoding="utf-8")
    begin = seven.index(FINGERPRINT_PLACE)
    end = seven.find("\n### ", begin)
    third = seven[begin : end if end > 0 else len(seven)]
    row = next(line for line in seven.splitlines() if line.startswith(FINGERPRINT_ROW))
    return third, row


def _runbook_fingerprint_fence() -> list[str]:
    """런북 7장 지문 대조(L2) 펜스의 줄(빈 줄 뺌) — 지문 대조 절의 첫 PowerShell 펜스."""
    third, _row = _fingerprint_sources()
    fence = third.split("```powershell\n", 1)[1].split("```", 1)[0]
    return [line.strip() for line in fence.splitlines() if line.strip()]


def test_the_runbook_fingerprint_fence_turns_the_modules_off_on_the_new_screen_side(
    seed_copy: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """런북 7-46 ③(L2) — 사내 저장소에는 `modules/` 가 있다. 지금 화면 쪽(`fp_screens` → pytest)은
    시험 바탕(conftest)이 모듈 뿌리를 없는 자리로 돌려 머리 `modules` 가 None 이고, 새 화면 쪽
    (`fp_api --app`, `--modules` 없음)은 저장소 `modules/` 를 읽어 머리가 달라 견주기 전에 멈춘다.
    펜스가 `fp_api` 줄 앞에 `CAPA_MODULES_ROOT=off` 를 세우면 두 머리가 같고, 끝에서 그 칸을
    걷는다."""
    import re
    import shutil

    from capa_simulation import module_registry, settings
    from capa_simulation.api import app as api_app
    from capa_simulation.api import internal_modules_view

    lines = _runbook_fingerprint_fence()
    screens_at = next(i for i, line in enumerate(lines) if "scripts/fp_screens.py" in line)
    api_at = next(i for i, line in enumerate(lines) if "scripts/fp_api.py" in line)
    [(set_at, value)] = [
        (i, found.group(1))
        for i, line in enumerate(lines)
        if (found := re.search(r'\$env:CAPA_MODULES_ROOT = "([^"]*)"', line))
    ]
    assert screens_at < set_at < api_at and value == module_registry.ROOT_OFF
    removed = "Remove-Item Env:CAPA_MODULES_ROOT -ErrorAction Ignore"
    assert [i for i, line in enumerate(lines) if removed in line][0] > api_at

    now_side = internal_modules_view.root_identity()  # fp_screens 가 부르는 시험의 바탕 그대로
    assert now_side is None
    folder = tmp_path / "n"
    folder.mkdir()
    for source in seed_copy:
        shutil.copy2(source, folder / source.name)
    monkeypatch.setenv("CAPA_WEB_DATA_DIR", str(folder))
    monkeypatch.setattr(settings, "DUCKDB_PATH", settings.DUCKDB_PATH)
    monkeypatch.setattr(settings, "EQUIPMENT_DUCKDB_PATH", settings.EQUIPMENT_DUCKDB_PATH)
    for key in ("data_dir", "input"):
        monkeypatch.setitem(api_app._SERVED, key, api_app._SERVED[key])
    fetch = fp_api.asgi_fetcher(fp_api.load_app("capa_simulation.api.host:create_host_from_env"))
    data = json.loads(fp_registry.REGISTRY_PATH.read_text(encoding="utf-8"))
    data["screens"] = [item for item in data["screens"] if item["id"] == "internal_modules"]
    registry = fp_registry.parse(data)
    header = {"input": fp_service.input_identity(*seed_copy), "today": fp_service.DEFAULT_TODAY}
    blocks = {"a": fp_core.text_block(["1"])}
    now = fp_core.manifest({**header, "modules": now_side}, blocks)

    def new_side() -> dict[str, Any]:
        done = fp_api.capture(registry, fetch, {"today": fp_service.DEFAULT_TODAY})
        served = fp_api.served_header(
            registry, done, expected_input=header["input"], today=header["today"]
        )
        return fp_core.manifest({**header, "modules": served["modules"]}, blocks)

    # 사내 저장소처럼 modules/ 가 있고, 사용자 창에는 그 칸이 없다.
    monkeypatch.setattr(settings, "MODULES_DIR", FIXTURE_MODULES)
    monkeypatch.delenv(module_registry.ROOT_ENV_VAR)
    module_registry.clear_discovery_cache()
    plain = new_side()
    assert plain["header"]["modules"] is not None
    assert [finding.code for finding in fp_core.compare(now, plain)] == ["header"]

    monkeypatch.setenv(module_registry.ROOT_ENV_VAR, value)
    turned_off = new_side()
    assert turned_off["header"]["modules"] == now_side
    assert fp_core.compare(now, turned_off) == []
    module_registry.clear_discovery_cache()


def test_the_runbook_fingerprint_fence_compares_strictly_with_the_repo_declaration() -> None:
    """런북 7-46 ③(L2) 끝 견줌 줄은 엄격 판에 저장소 선언(`--declared`)을 넘기고 값은 싣지 않는다 —
    선언이 없으면 새 판이 일부러 바꾼 덩이가 사내 L2 를 늘 종료 1 로 돌린다."""
    [line] = [line for line in _runbook_fingerprint_fence() if "scripts/fp_compare.py" in line]
    args = fp_compare.parse_args(line.split("scripts/fp_compare.py", 1)[1].split())

    assert args.strict and not args.show_values
    assert args.declared is not None and args.declared.as_posix() == "docs/react/fp_declared.json"
    assert fp_compare.load_declared((PROJECT_ROOT / args.declared).read_text(encoding="utf-8"))
    # 종료 1 · 2 를 옮기는 꼴 — 실패 덩이는 대괄호 꼴 낱말과 함께, 멈춤은 앞머리 · 시작 못함 ·
    # 예외 종류 이름으로(경로를 옮길 자리가 없게).
    third, row = _fingerprint_sources()
    for part in (third, row):
        assert "실패 덩이 <id>[<꼴>]" in part and "지문 종료 2; 뜨기 <s>/<a>; <멈춤" in part
        assert "시작 못함" in part and "지문 종료 1; 뜨기 <s>/<a>; 멈춤 <예외 종류 이름>" in part


def test_the_runbook_fingerprint_fence_hands_over_both_capture_exit_codes() -> None:
    """런북 7-46 ③(L2) — PowerShell 은 앞 줄이 실패해도 다음 줄을 친다. 펜스는 앞 판 지문 json 을
    먼저 지워(쓰기 전에 멈춘 뜨기가 낡은 json 과 견주지 않고 견줌 2 로 드러나게) 두 뜨기 종료 코드를
    `$s` · `$a` 로 받아 끝 줄 `지문 종료 n; 뜨기 s/a` 로 찍고, 압축본 꼴은 6-2 · 7-0 차례 14 ·
    7-46 ③ 모두 `지문 종료 n;` 바로 뒤에 `뜨기 <s>/<a>;` 를 싣는다 — 뜨기 멈춤과 진짜 어긋남이
    사내를 한 번 더 오가지 않고 갈린다."""
    lines = _runbook_fingerprint_fence()
    screens_at = next(i for i, line in enumerate(lines) if "scripts/fp_screens.py" in line)
    api_at = next(i for i, line in enumerate(lines) if "scripts/fp_api.py" in line)
    compare_at = next(i for i, line in enumerate(lines) if "scripts/fp_compare.py" in line)

    assert lines[0] == 'Remove-Item "$HOME\\fp-now.json", "$HOME\\fp-new.json" -ErrorAction Ignore'
    assert lines[screens_at + 1] == "$s = $LASTEXITCODE"
    assert lines[api_at + 1] == "$a = $LASTEXITCODE"
    assert lines[compare_at + 1 :] == ['"지문 종료 $LASTEXITCODE; 뜨기 $s/$a"']
    text = (PROJECT_ROOT / "docs" / "internal_update_runbook.md").read_text(encoding="utf-8")
    screens = text[text.index("## 6-2. ") : text.index("## 6-3. ")]
    third, row = _fingerprint_sources()
    assert "`지문 종료 n; 뜨기 s/a`" in screens and "`지문 종료 n; 뜨기 s/a`" in third
    for part in (third, row):
        # 압축본 꼴마다(0 · 1 · 1 멈춤 · 2) 종료 코드 바로 뒤 칸이 뜨기 둘이다.
        after_code = re.findall(r"`지문 종료 (?:[012]|<0\|1>); ([^;`]*);", part)
        assert len(after_code) >= 4 and set(after_code) == {"뜨기 <s>/<a>"}, after_code
    assert "`뜨기 0/0`" in row and "정보 n 은 빨강 아닌" in row
    assert "`정보 n` 은 빨강이 아니다" in third


# --------------------------------------------------------------------------- 멈춘 회차 · 변형 표본
def _broken_seed(seed_copy: tuple[Path, Path], tmp_path: Path, *sql: str) -> tuple[Path, Path]:
    """내장 시드 사본에 SQL 몇 줄을 얹은 사본(멈춘 회차 장면 — 합성 행만 고친다)."""
    import shutil

    import duckdb

    sim, eq = seed_copy
    folder = tmp_path / "broken"
    folder.mkdir()
    shutil.copy2(sim, folder / sim.name)
    shutil.copy2(eq, folder / eq.name)
    connection = duckdb.connect(str(folder / sim.name))
    try:
        for line in sql:
            connection.execute(line)
        connection.execute("CHECKPOINT")
    finally:
        connection.close()
    return folder / sim.name, folder / eq.name


def test_a_stopped_render_is_captured_as_absent_blocks_not_a_position_mismatch(
    seed_copy: tuple[Path, Path], tmp_path: Path
) -> None:
    """멈춘 회차(「데이터 Error」 마크) — 산출 결과 「확보율」 탭은 그림 셋이 서지 않아도 「위치
    어긋남」 으로 멈추지 않고 그 덩이 없음, 머리 · 글 덩이도 빈 목록이 아니라 없음(새 서버가
    키를 두지 않는 것과 같은 꼴). VOC 글 표를 못 읽은 회차도 글 줄 · 수 줄 덩이가 없다."""
    sim, eq = _broken_seed(
        seed_copy,
        tmp_path,
        "DELETE FROM rev_data.rq_eqp_avbl "
        "WHERE 공정 = (SELECT min(공정) FROM rev_data.rq_eqp_avbl)",
        "ALTER TABLE app_meta.voc_post RENAME COLUMN author TO author_retired",
    )
    out = tmp_path / "screens.json"
    argv = ["--sim", str(sim), "--eq", str(eq), "--work", str(tmp_path / "w"), "--out", str(out)]
    assert fp_screens.main([*argv, "--pages", "calculation_result,voc", "--tabs"]) == 0
    report = json.loads(out.with_suffix(".report.json").read_text(encoding="utf-8"))
    stopped = report["pages"]["calculation_result@확보율"]
    assert stopped["error"] is None and stopped["stopped"] is True
    assert report["pages"]["voc"]["stopped"] is True
    assert report["pages"]["calculation_result"]["stopped"] is False, "보통 회차는 그대로"
    blocks = json.loads(out.read_text(encoding="utf-8"))["blocks"]
    assert blocks["calculation_result@확보율/alerts"]["codes"] == [["ST-20", 1]]
    assert blocks["voc/alerts"]["codes"] == [["VO-01", 1]]
    absent = {"calculation_result@확보율/heading", "calculation_result@확보율/heatmap"}
    absent |= {"voc/posts", "voc/summary"}
    assert not absent & set(blocks)


def test_or_block_when_picks_and_the_empty_cell_text() -> None:
    """멈춘 회차의 새 서버 덩이 꼴 — `or_block`(그 덩이가 없으면 같은 자리 표지를 싣는 덩이 ·
    그 안 자리), 고른 값 줄 `when`(박은 이름표 줄은 그 값 자리가 있을 때만) · 줄이 하나도 없으면
    덩이 없음, join `empty`(목록 안 빈 칸에 React 가 세우는 글)."""
    registry = fp_registry.parse(
        {
            "schema": fp_registry.SCHEMA,
            "screens": [
                {
                    "id": "s",
                    "path": "s.py",
                    "title": "S",
                    "blocks": [
                        {"id": "s/mark", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/absent", "or_block": "s/error",
                                 "join": {"fields": ["=!", "mark", "next"]}},
                         "today": "free"},
                        {"id": "s/basis", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/basis", "pick": ["text"],
                                 "or_block": {"block": "s/stop", "pick": ["basis"]}},
                         "today": "free"},
                    ],
                }
            ],
        }
    )  # fmt: skip
    assert fp_registry.problems(registry) == []
    stopped = {
        "s/error": {"mark": "데이터 Error", "next": "Alarm 확인 필요"},
        "s/stop": {"basis": "기준 · 오늘 2026-11-02"},
    }
    done = fp_api.capture(
        registry, lambda _p, _q: {"data": {"blocks": stopped, "meta": {}}}, {"today": "d"}
    )
    assert done.blocks["s/mark"] == fp_core.text_block(["! 데이터 Error Alarm 확인 필요"])
    assert done.blocks["s/basis"] == fp_core.text_block(["기준 · 오늘 2026-11-02"])
    # `when` — 멈춘 회차가 마크 대신 빈 상태 회색 줄(공식버전 없음)이면 마크 덩이는 서지
    # 않는다(지금 앱 place_html 도 마크를 그리지 않음 — 박은 「!」 만으로 덩이를 세우지 않는다).
    gated = fp_registry.parse(
        {
            "schema": fp_registry.SCHEMA,
            "screens": [
                {
                    "id": "s",
                    "path": "s.py",
                    "title": "S",
                    "blocks": [
                        {"id": "s/mark", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/absent",
                                 "or_block": {"block": "s/error", "when": "mark"},
                                 "join": {"fields": ["=!", "mark", "next"]}},
                         "today": "free"},
                    ],
                }
            ],
        }
    )  # fmt: skip
    assert fp_registry.problems(gated) == []
    empty = {"s/error": {"mark": None, "next": None, "line": "공식버전 없음"}}
    done = fp_api.capture(
        gated, lambda _p, _q: {"data": {"blocks": empty, "meta": {}}}, {"today": "d"}
    )
    assert "s/mark" not in done.blocks
    done = fp_api.capture(
        gated, lambda _p, _q: {"data": {"blocks": stopped, "meta": {}}}, {"today": "d"}
    )
    assert done.blocks["s/mark"] == fp_core.text_block(["! 데이터 Error Alarm 확인 필요"])

    shape = fp_api.shape_payload
    picks = [
        {"label": "=현재 일정 기준", "value": "basis"},
        {"label": "=시작 월", "value": "start", "when": "start"},
    ]
    stopped_card = {"basis": "Static", "mark": {"text": "공정 없음"}}
    assert shape(_spec({"picks": picks}, "items"), stopped_card) == {
        "items": [["현재 일정 기준", "Static", "False"]]
    }
    assert shape(_spec({"picks": picks[1:]}, "items"), stopped_card) is None, "줄이 없으면 없음"
    lob = {"title": "LOB", "rows": [{"label": "Density", "cells": [None, {"num": "1.00"}]}],
           "error": "계획 값을 읽지 못했습니다 — 까닭"}  # fmt: skip
    joined = {"join": {"fields": ["title", "rows", "error"], "empty": "—"}}
    assert shape(_spec(joined, "text"), lob) == {
        "items": ["LOB Density — 1.00 계획 값을 읽지 못했습니다 — 까닭"]
    }
    no_empty = {"join": {"fields": ["title", "rows"]}}
    assert shape(_spec(no_empty, "text"), lob) == {"items": ["LOB Density 1.00"]}


def test_the_envelope_error_mark_is_read_as_a_block_only_where_registered() -> None:
    """봉투 `blocks` 밖 멈춘 자리 마크(`data.error` — VOC 가 글을 못 읽은 회차)는 등록표 덩이
    이름 `@error` 로 읽는다 — 마크 · 둘째 칸 글이 빠지면 지문이 갈리고, 등록 덩이가 없는 창구의
    data.error 는 등록표 밖 자료로 세지 않는다(9차 반박 F3)."""
    registry = fp_registry.parse(
        {
            "schema": fp_registry.SCHEMA,
            "screens": [
                {
                    "id": "s",
                    "path": "s.py",
                    "title": "S",
                    "blocks": [
                        {"id": "s/error", "kind": "items", "apptest": {"source": "mark"},
                         "api": {"view": "v", "block": fp_api.ENVELOPE_ERROR,
                                 "fields": ["mark", "next", "line"]},
                         "today": "free"},
                        {"id": "s/title", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "w", "block": "s/title"}, "today": "free"},
                    ],
                }
            ],
        }
    )  # fmt: skip
    assert fp_registry.problems(registry) == []
    mark = {"code": "VO-01", "mark": "데이터 Error", "next": "Alarm 확인 필요"}

    def fetch(path: str, _query: Mapping[str, str]) -> Mapping[str, Any]:
        blocks = {"s/title": {"items": ["S"]}} if path.endswith("/w") else {}
        return {"data": {"blocks": blocks, "meta": {}, "error": mark}}

    done = fp_api.capture(registry, fetch, {"today": "d"})
    assert done.blocks["s/error"] == fp_core.items_block(["데이터 Error", "Alarm 확인 필요"])
    assert fp_api.ENVELOPE_ERROR not in done.unregistered
    quiet = fp_api.capture(
        registry, lambda _p, _q: {"data": {"blocks": {}, "meta": {}, "error": None}}, {"today": "d"}
    )
    assert "s/error" not in quiet.blocks, "마크가 없는 회차는 덩이 없음"


def test_require_filled_flags_a_block_the_sample_did_not_stand(tmp_path: Path) -> None:
    """견주기는 두 쪽 모두 없는 덩이를 건너뛴다 — 변형 표본이 세워야 하는 덩이는 `--require-filled`
    로 두 쪽 모두 있고 비지 않았는지 따로 본다."""
    filled = fp_core.alerts_block([{"code": "VO-01", "kind": "event", "short": "못 읽음"}])
    empty = fp_core.alerts_block([])
    head = {"input": "i", "today": "d"}
    left = fp_core.manifest(head, {"voc/alerts": filled, "s/a": empty})
    right = fp_core.manifest(head, {"voc/alerts": filled, "s/a": empty})
    assert fp_core.unfilled(left, right, ["voc/alerts"]) == []
    found = fp_core.unfilled(left, right, ["s/a", "s/없음"])
    assert [(item.block, item.code) for item in found] == [
        ("s/a", "unfilled"),
        ("s/없음", "unfilled"),
    ]
    # 표(n_rows) · 그림(n_traces) 덩이도 크기대로 — 차 있으면 통과, 비면 실패(7차 반박 F2 — 고침
    # 앞은 n 만 읽어 차 있는 표 · 그림도 늘 「없거나 빔」).
    table = fp_core.table_block(pd.DataFrame({"a": [1, 2]}))
    no_rows = fp_core.table_block(pd.DataFrame({"a": []}))
    figure = fp_core.figure_block({"data": [{"type": "bar", "x": [1], "y": [2]}], "layout": {}})
    blank = fp_core.figure_block({"data": [], "layout": {}})
    sized = {"t": table, "t0": no_rows, "f": figure, "f0": blank}
    both = fp_core.manifest(head, sized), fp_core.manifest(head, sized)
    assert fp_core.unfilled(*both, ["t", "f"]) == []
    assert [item.block for item in fp_core.unfilled(*both, ["t0", "f0"])] == ["t0", "f0"]
    paths = []
    for name, manifest in (("l", left), ("r", right)):
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        paths.append(str(path))
    assert fp_compare.main([*paths, "--require-filled", "voc/alerts"]) == 0
    assert fp_compare.main([*paths, "--require-filled", "voc/alerts", "s/a"]) == 1


_EARLY = """
import inspect, sys
sys.path.insert(0, sys.argv[1])
import fp_api
if sys.argv[2] == "early":
    fp_api.early_data_dir()
import fp_service  # noqa: F401 — 화면 쪽 모듈(page_bootstrap)을 들인다
from capa_simulation import page_bootstrap
default = inspect.signature(page_bootstrap.bootstrap_error_message).parameters["database_paths"]
print(default.default[0])
"""


def test_the_in_process_server_names_its_own_data_folder_in_db_error_text(tmp_path: Path) -> None:
    """손 안 ASGI 판(`fp_api.py --app`)은 DB 폴더(`CAPA_WEB_DATA_DIR`)를 화면 쪽 모듈보다 먼저
    적용한다 — 운영 입구(`run_web_server` → `create_host`)처럼 서버 DB 오류 글(VO-01 등 「- 파일:」
    줄)의 기본 DB 자리가 서버가 연 폴더다(7차 반박 F1 — 고침 앞은 체크아웃 `data/` 를 적어 두 쪽을
    다른 체크아웃에서 뜨면 거짓 실패, 엉뚱한 파일을 적는 퇴행은 숨음)."""
    import subprocess

    from child_env import narrow_child_env

    folder = tmp_path / "served"
    folder.mkdir()
    (folder / "capa_simulation.duckdb").write_bytes(b"")
    project = Path(__file__).resolve().parents[1]

    def default_path(order: str) -> str:
        result = subprocess.run(
            [sys.executable, "-c", _EARLY, str(project / "scripts"), order],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=180,
            env=narrow_child_env(
                {"PYTHONPATH": str(project / "src"), "CAPA_WEB_DATA_DIR": str(folder)}
            ),
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout.strip().splitlines()[-1]

    assert default_path("early") == str(folder.resolve() / "capa_simulation.duckdb")
    assert default_path("late") != str(folder.resolve() / "capa_simulation.duckdb")
    source = (project / "scripts" / "fp_api.py").read_text(encoding="utf-8")
    body = source[source.index("def main(") :]
    assert body.index("early_data_dir()") < body.index("import fp_service")


def test_db_file_folders_in_alert_text_compare_as_one_mark() -> None:
    """알림 글의 DB 파일 자리(「- 파일:」 줄)는 두 쪽이 제 DB 폴더를 적는다 — 지금 앱은 체크아웃
    `data/`, 새 서버는 받은 DB 폴더(7차 반박 F1 고침 뒤 손 안 판도 그렇다). 폴더는 표지로 바꿔
    견주고 파일 이름은 그대로 본다."""

    def note(path: str) -> dict[str, str]:
        return {"code": "VO-01", "kind": "event", "short": "못 읽음", "full": f"- 파일: `{path}`"}

    left = fp_core.alerts_block([note("/srv/tree/data/capa_simulation.duckdb")])
    right = fp_core.alerts_block([note("/tmp/w/fp-x/N/capa_simulation.duckdb")])
    other = fp_core.alerts_block([note("/tmp/w/fp-x/N/equipment_availability.duckdb")])
    assert left["digest"] == right["digest"]
    assert left["digest"] != other["digest"]
    assert fp_core.db_paths_marked("C:\\app\\data\\capa_simulation.duckdb") == (
        "<DB>/capa_simulation.duckdb"
    )
    assert fp_core.db_paths_marked(3) == 3


# --------------------------------------------------------------------------- 회차(12차 e01 · e02)
def _round_registry(**round_fields: Any) -> fp_registry.Registry:
    return fp_registry.parse(
        {
            "schema": fp_registry.SCHEMA,
            "screens": [
                {
                    "id": "s",
                    "path": "s.py",
                    "title": "S",
                    "blocks": [
                        {"id": "s/a", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/a"}, "today": "free"},
                        {"id": "s/b", "kind": "text", "apptest": {"source": "title"},
                         "api": {"view": "v", "block": "s/b"}, "today": "free"},
                    ],
                }
            ],
            "rounds": {"empty": {"about": "빈 회차", "session": {"k": False}, **round_fields}},
        }
    )  # fmt: skip


def test_a_round_names_registered_blocks_and_keeps_require_apart_from_absent() -> None:
    """등록표 회차(`rounds`)는 about · 세션 값 · 세움(require) · 서지 않음(absent)이고, 두 목록은
    등록한 덩이 id 이며 서로 겹치지 않는다(12차 e01). 실제 등록표의 빈 설비 DB 회차는 「샘플
    데이터」 끔이고 꼴이 맞다."""
    good = _round_registry(require=["s/a"], absent=["s/b"])
    assert not fp_registry.problems(good)
    spec = good.rounds["empty"]
    assert (spec.session, spec.require, spec.absent) == ({"k": False}, ("s/a",), ("s/b",))
    bad = fp_registry.problems(_round_registry(require=["s/a", "s/x"], absent=["s/a"]))
    assert any("등록표에 없는 덩이 ['s/x']" in line for line in bad), bad
    assert any("함께 든 덩이 ['s/a']" in line for line in bad), bad
    real = fp_registry.load()
    empty = real.rounds["empty_fleet"]
    assert empty.session == {"dynamic_capa_sample_data": False}
    assert "space_status/no_units" in empty.require and "space_status/pending" in empty.require
    assert "available_equipment_status@Summary/unit.list" in empty.absent
    assert not fp_registry.problems(real)


def test_a_round_block_that_stands_on_both_sides_fails_once() -> None:
    """회차의 「서지 않음」 표기 덩이가 두 쪽 모두 서면 실패(값이 같아 견주기가 통과시키는 갈래) —
    한쪽에만 서면 견주기가 이미 「…에 없음」 으로 내므로 다시 세지 않는다. 머리 `round` 가 다르면
    견주지 않는다."""
    header = {"input": "i", "today": "2026-11-02", "round": "empty"}
    block = fp_core.text_block(["같음"])
    both = fp_core.manifest(header, {"s/b": block})
    one = fp_core.manifest(header, {})
    stood = fp_core.stood(both, both, ["s/b"])
    assert [(f.block, f.code, f.severity) for f in stood] == [("s/b", "stood", "fail")]
    assert not fp_core.stood(both, one, ["s/b"])
    assert [f.code for f in fp_core.compare(both, one)] == ["missing"]
    plain = fp_core.manifest({"input": "i", "today": "2026-11-02"}, {"s/b": block})
    refused = fp_core.compare(both, plain)
    assert [f.code for f in refused] == ["header"] and "round" in refused[0].detail


def test_compare_cli_reads_the_round_from_the_header_and_the_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """머리에 회차가 실린 두 판은 등록표 그 회차의 세움 · 서지 않음을 함께 본다 — 세움 덩이가 두 쪽
    모두 없으면 `--only` 머리로 좁혀도 실패(서 있는 덩이로 좁히지 않는다), 서지 않음 덩이가 두 쪽
    모두 서면 실패. 회차 없는 판은 그대로."""
    reg = tmp_path / "reg.json"
    reg.write_text(
        json.dumps(
            {
                "schema": fp_registry.SCHEMA,
                "screens": [{"id": "s", "path": "s.py", "title": "S", "blocks": [
                    {"id": "s/a", "kind": "text", "apptest": {"source": "title"}},
                    {"id": "s/b", "kind": "text", "apptest": {"source": "title"}},
                ]}],
                "rounds": {"empty": {"about": "빈 회차", "require": ["s/a"], "absent": ["s/b"]}},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )  # fmt: skip

    def write(name: str, blocks: dict[str, Any], **header: Any) -> str:
        path = tmp_path / name
        manifest = fp_core.manifest({"input": "i", "today": "2026-11-02", **header}, blocks)
        path.write_text(json.dumps(manifest), encoding="utf-8")
        return str(path)

    text = fp_core.text_block(["글"])
    ok = write("ok.json", {"s/a": text}, round="empty")
    assert fp_compare.main([ok, ok, "--strict", "--registry", str(reg)]) == 0
    assert "회차 empty(세움 1 · 서지 않음 1)" in capsys.readouterr().out
    bare = write("bare.json", {}, round="empty")
    assert fp_compare.main([bare, bare, "--strict", "--only", "s", "--registry", str(reg)]) == 1
    assert "s/a" in capsys.readouterr().out
    stood = write("stood.json", {"s/a": text, "s/b": text}, round="empty")
    assert fp_compare.main([stood, stood, "--strict", "--registry", str(reg)]) == 1
    assert "서지 않음 표기" in capsys.readouterr().out
    plain = write("plain.json", {})
    assert fp_compare.main([plain, plain, "--strict", "--registry", str(reg)]) == 0
    assert "회차" not in capsys.readouterr().out


def test_screen_material_absent_when_and_append_follow_what_react_draws() -> None:
    """봉투 `data.screen` 은 덩이 이름 `@screen` 으로 읽고(호기 없는 Space 「조회할 호기 없음」 ·
    「연결 대기」 — 12차 e02, 서버 고침 없음), `absent_when` 은 다른 덩이 자리가 차면(`empty` 면 그
    자리가 있고 비면 — 빈 이력 표) 덩이 없음(React 가 대신 그리는 꼴 — 입력 비가동 「넣을 칸이
    없습니다.」 갈래의 표), `append` 는 같은 자리에 이어 그리는 다른 덩이 글이다. 자리가 비면 덩이는
    서지 않는다(보통 회차)."""
    registry = fp_registry.parse(
        {
            "schema": fp_registry.SCHEMA,
            "screens": [{"id": "s", "path": "s.py", "title": "S", "blocks": [
                {"id": "s/mark", "kind": "text", "apptest": {"source": "title"},
                 "api": {"view": "v", "block": "@screen", "pick": ["card", "noUnits"],
                         "fields": ["text"]}, "today": "free"},
                {"id": "s/pending", "kind": "items", "apptest": {"source": "pending"},
                 "api": {"view": "v", "block": "@screen", "pick": ["pending", "heading"],
                         "fields": ["text", "help"],
                         "append": [{"block": "@screen", "at": "pending.slot.title"}]},
                 "today": "free"},
                {"id": "s/table", "kind": "text", "apptest": {"source": "title"},
                 "api": {"view": "v", "block": "s/table",
                         "absent_when": {"block": "s/meta", "at": "no_cells"}}, "today": "free"},
                {"id": "s/caption", "kind": "text", "apptest": {"source": "title"},
                 "api": {"view": "v", "block": "s/caption",
                         "append": [{"block": "s/meta", "at": "no_cells.text"}]}, "today": "free"},
                {"id": "s/history", "kind": "text", "apptest": {"source": "title"},
                 "api": {"view": "v", "block": "s/history",
                         "absent_when": [{"block": "s/meta", "at": "no_cells"},
                                         {"block": "s/history", "at": "rows", "empty": True}]},
                 "today": "free"},
            ]}],
        }
    )  # fmt: skip
    assert not fp_registry.problems(registry)
    empty_screen = {
        "card": {"noUnits": {"text": "조회할 호기 없음", "help": "풍선"}},
        "pending": {"heading": {"text": "Space 현황", "help": "들어올 값"},
                    "slot": {"title": "설비 운영 DB 연결 대기"}},
    }  # fmt: skip
    answers = {
        True: {"blocks": {"s/table": {"items": ["표"]}, "s/caption": {"items": ["버전 없음"]},
                          "s/meta": {"no_cells": {"text": "넣을 칸이 없습니다."}},
                          "s/history": {"items": ["v1"], "rows": [{"버전": "v1"}]}},
               "screen": empty_screen},
        False: {"blocks": {"s/table": {"items": ["표"]}, "s/caption": {"items": ["버전 없음"]},
                           "s/meta": {"no_cells": None},
                           "s/history": {"items": ["v1"], "rows": [{"버전": "v1"}]}},
                "screen": {"card": {"value": "x"}, "pending": None}},
    }  # fmt: skip
    for empty, data in answers.items():

        def fetch(_path: str, _query: Any, answer: dict[str, Any] = data) -> dict[str, Any]:
            return {"data": answer}

        done = fp_api.capture(registry, fetch, {})
        if empty:
            assert done.blocks["s/mark"] == fp_core.text_block(["조회할 호기 없음"])
            assert done.blocks["s/pending"] == fp_core.items_block(
                ["Space 현황", "들어올 값", "설비 운영 DB 연결 대기"]
            )
            assert "s/table" not in done.blocks
            assert done.blocks["s/caption"] == fp_core.text_block(
                ["버전 없음", "넣을 칸이 없습니다."]
            )
        else:
            assert "s/mark" not in done.blocks and "s/pending" not in done.blocks
            assert done.blocks["s/table"] == fp_core.text_block(["표"])
            assert done.blocks["s/caption"] == fp_core.text_block(["버전 없음"])
        assert ("s/history" in done.blocks) is not empty
        assert "@screen" not in done.unregistered

    # `empty` — 그 자리가 있고 비면 덩이 없음(빈 이력 표 대신 화면 글), 차면 그대로.
    no_saves = {"s/history": {"items": [], "rows": []}, "s/meta": {"no_cells": None}}
    done = fp_api.capture(registry, lambda _p, _q: {"data": {"blocks": no_saves}}, {})
    assert "s/history" not in done.blocks


def test_the_unit_list_filter_column_is_a_column_the_current_table_always_carries() -> None:
    """가용설비 gap.units 뜨기의 거르는 열(등록표 apptest.column — 12차 h01)은 지금 `_unit_table` 이
    늘 싣는 열이다 — 아니면 호기 목록이 선 회차에도 덩이가 빠진다."""
    from capa_simulation.components.availability_gap_panel import _unit_table

    column = str(
        fp_registry.load().block("available_equipment_status@Summary/gap.units").apptest["column"]
    )
    rows = pd.DataFrame(
        {
            "공정": ["P1", "P1"],
            "분류": ["가용", "기존보유"],
            "설비명": ["U-01", None],
            "기존보유분류": [None, "Down"],
            "설비키": ["U-01", None],
            "기여일수": [30, 30],
            "구간일수": [30, 30],
            "대수": [1.0, 2.0],
            "환산대수": [1.0, 2.0],
            "생산계획년월": [202611, 202611],
        }
    )
    for with_month in (True, False):
        assert column in _unit_table(rows, with_month=with_month).columns
