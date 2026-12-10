# Purpose: 새 서버 「월 머지」 · 「부대공정 얹기」 창구의 차례 · 거부 · 저장을 끝-끝으로 본다.

"""새 서버 시나리오 관리 › 「월 머지」 · 「부대공정 얹기」(`api.scenario_derive` — 장부 K2).

지금 화면 시험(`test_scenario_merge_ui` · `test_extra_process_overlay`)의 장면을 같은 합성 표본으로
새 창구에 옮긴다 — 미리보기 덩이(표 · 값 줄 · 거부 · 잠긴 저장)와 저장 뒤 저장소 상태를 본다. 한
장면은 지금 화면(AppTest)과 새 창구로 같은 머지를 저장해 리비전 메모 · 16표 · 출처가 같은지 맞댄다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from asgi_driver import http
from extra_process_fixtures import AOI, BOND
from test_duckdb_repository import _metadata
from test_extra_process_overlay import _apply, _derived, _second_version
from test_extra_process_registration import apply_template, register
from test_scenario_merge_ui import (
    _app,
    _expected_non_monthly,
    _monthly_tables,
    _overlapping_donor,
    _save_button,
    _with_history,
)

from capa_simulation import settings
from capa_simulation.api import calc_entry, scenario_derive, scenario_mgmt
from capa_simulation.api.host import create_host
from capa_simulation.components.scenario_extra_overlay import (
    EXTRA_OVERLAY_MODE,
    MIXED_REFUSAL,
    OVERLAY_OPERATION,
)
from capa_simulation.components.scenario_month_merge import (
    DROPPED_HISTORY_HELP,
    EMPTY_MONTHS_HELP,
    OVERLAP_LABELS,
)
from capa_simulation.persistence.models import ScenarioPreset, ScenarioSnapshot
from capa_simulation.persistence.repository import DuckDBScenarioRepository
from capa_simulation.services.scenario_transform import MONTHLY_TABLES, NON_MONTHLY_TABLES
from capa_simulation.services.virtual_product import VirtualProductRecord, records_to_frame

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MERGE = "/api/v1/scenario-mgmt/merge"
EXTRA = "/api/v1/scenario-mgmt/extra"

Pair = tuple[DuckDBScenarioRepository, ScenarioSnapshot, ScenarioSnapshot]


@pytest.fixture
def host(tmp_path: Path) -> Iterator[Any]:
    """빈 DB 폴더로 띄운 새 서버 — 끝나면 설정 경로 · 계산 입구 칸 · 얹기 메모를 되돌린다."""
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    scenario_derive.forget_overlay_memo()
    (tmp_path / "db").mkdir()
    (tmp_path / "www").mkdir()
    # 새 서버는 DB 파일이 있는 폴더로만 선다 — 마이그레이션만 건 빈 DB 를 먼저 둔다.
    DuckDBScenarioRepository(tmp_path / "db" / "capa_simulation.duckdb").initialize()
    yield create_host(tmp_path / "www", data_dir=tmp_path / "db")
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    scenario_derive.forget_overlay_memo()


def _database() -> Path:
    return settings.DUCKDB_PATH.resolve()


@pytest.fixture
def pair(host: Any) -> Pair:
    """지금 화면 시험의 `sources` 와 같은 두 원본 — 베이스 2027-01 · 덧붙일 2028-01~02."""
    repository = DuckDBScenarioRepository(_database())
    repository.initialize()
    base_tables = _monthly_tables([202701])
    donor_tables = _monthly_tables([202801, 202802])
    donor_tables["RQ_CHIP_EQ"] = pd.concat(
        [donor_tables["RQ_CHIP_EQ"], donor_tables["RQ_CHIP_EQ"].assign(Stack="12H")],
        ignore_index=True,
    )
    donor_tables["RQ_DISPLAY_ORDER"] = donor_tables["RQ_DISPLAY_ORDER"].assign(분류값="Donor")
    base = repository.create_scenario(
        _metadata("베이스 2027"), base_tables, ScenarioPreset(202701, 202701, ("Process-A",))
    )
    donor = repository.create_scenario(
        _metadata("덧붙일 2028"), donor_tables, ScenarioPreset(202801, 202802, ("Process-A",))
    )
    repository.initialize_global_display_order(base_tables["RQ_DISPLAY_ORDER"])
    repository.replace_global_display_order(
        base_tables["RQ_DISPLAY_ORDER"].assign(분류값="공용 표시순서"), source="UI 검증"
    )
    return repository, base, donor


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _post(
    app: Any, target: str, payload: dict[str, Any], key: str | None = None
) -> tuple[int, dict[str, Any]]:
    """고칠 수 있는 거절(200 + `data.refused`)을 (상태, `{error, message}`)로 편다. `key` 는 요청
    열쇠(`Idempotency-Key`)."""
    headers = {"content-type": "application/json"}
    if key is not None:
        headers["idempotency-key"] = key
    response = http(app, "POST", target, headers=headers, body=json.dumps(payload).encode("utf-8"))
    body = json.loads(response.body)
    refused = (body.get("data") or {}).get("refused") if response.status == 200 else None
    if refused:
        return int(refused["status"]), {"error": refused["code"], "message": refused["message"]}
    return response.status, body


def _preview(
    app: Any, base: ScenarioSnapshot, donor: ScenarioSnapshot, **query: Any
) -> dict[str, Any]:
    params = "".join(f"&{key}={value}" for key, value in query.items())
    status, body = _get(
        app,
        f"{MERGE}/preview?base={base.revision.revision_id}&donor={donor.revision.revision_id}"
        + params,
    )
    assert status == 200, body
    data: dict[str, Any] = body["data"]
    return data


def _merge(
    app: Any, base: ScenarioSnapshot, donor: ScenarioSnapshot, key: str | None = None, **fields: Any
) -> tuple[int, dict[str, Any]]:
    payload = {
        "base": base.revision.revision_id,
        "donor": donor.revision.revision_id,
        "policy": "reject",
        **fields,
    }
    return _post(app, MERGE, payload, key)


def _rows(table: dict[str, Any], key: str | None = None) -> Any:
    """표 덩이를 줄 사전들로(`key` 를 주면 그 칸 값으로 찾는 사전)."""
    names = [column["name"] for column in table["columns"]]
    rows = [
        {name: cell["value"] for name, cell in zip(names, row, strict=True)}
        for row in table["rows"]
    ]
    return {row[key]: row for row in rows} if key else rows


def _created(repository: DuckDBScenarioRepository, name: str) -> ScenarioSnapshot:
    item = next(s for s in repository.list_scenarios() if s.scenario_name == name)
    return repository.load_revision(item.active_revision_id, apply_global_display_order=False)


# ------------------------------------------------------------------------------- 월 머지
def test_the_preview_stacks_the_current_order_and_writes_nothing(host: Any, pair: Pair) -> None:
    repository, base, donor = pair

    data = _preview(host, base, donor)

    comparison = _rows(data["comparison"], "표")
    assert set(comparison) == set(NON_MONTHLY_TABLES)
    assert comparison["RQ_CHIP_EQ"]["베이스 행 수"] == 1
    assert comparison["RQ_CHIP_EQ"]["덧붙일 쪽 행 수"] == 2
    assert comparison["RQ_CHIP_EQ"]["보충 행 수"] == 1
    assert comparison["RQ_DISPLAY_ORDER"]["비교"] == "다름 · 베이스 유지"
    assert [item["value"] for item in data["months"]] == [202801, 202802]
    assert (data["start"], data["end"], data["policy"]) == (202801, 202802, "reject")
    assert "overlap" not in data and "merge_error" not in data
    assert data["axis"].startswith("12개 표의 월 축 일치 · ")
    # 감사 D6: 빈 달은 막지 않는 값 줄 하나(풍선이 뜻을 말한다).
    assert data["empty"] == {
        "label": "빈 달",
        "value": "11개월",
        "tone": "orange",
        "tail": "2027-02~2027-12",
        "help": EMPTY_MONTHS_HELP,
    }
    preview = _rows(data["preview"])
    assert {row["결과 월 수"] for row in preview} == {3}
    assert {row["행 수 증감"] for row in preview} == {2}
    assert data["blocking"] == [] and data["lines"] == []
    assert data["save"]["default_name"] == "베이스 2027 · 월 머지"
    assert data["save"]["virtual"] is None
    assert (data["locked"], data["error"]) == (False, None)
    assert len(repository.list_scenarios()) == 2


def test_a_merge_saved_here_matches_one_saved_by_the_current_screen(host: Any, pair: Pair) -> None:
    """같은 두 원본 · 범위를 지금 화면과 새 창구로 저장하면 리비전 메모 · 16표 · 프리셋 · 출처가
    같다(이름만 다르다)."""
    repository, base, donor = pair
    app = _app(_database(), base, donor)
    app.text_input(key="scenario_merge_name").set_value("화면 머지")
    app.text_area(key="scenario_merge_note").set_value("같은 메모")
    _save_button(app).click().run()
    assert not app.exception, [item.message for item in app.exception]

    status, saved = _merge(host, base, donor, name="창구 머지", note="같은 메모")

    assert status == 200, saved
    assert saved["data"]["saved_help"]
    assert [item["kind"] for item in saved["data"]["notices"]] == ["success"]
    screen, served = _created(repository, "화면 머지"), _created(repository, "창구 머지")
    assert saved["data"]["revision_id"] == served.revision.revision_id
    assert served.revision.note == screen.revision.note
    assert served.revision.note is not None and "사용자 메모: 같은 메모" in served.revision.note
    assert served.preset == screen.preset
    assert served.scenario.source_type == screen.scenario.source_type
    assert set(served.tables) == set(screen.tables)
    for name, frame in screen.tables.items():
        pd.testing.assert_frame_equal(served.tables[name], frame)
    for name in MONTHLY_TABLES:
        expected = pd.concat([base.tables[name], donor.tables[name]], ignore_index=True)
        pd.testing.assert_frame_equal(served.tables[name], expected)
    for name, expected in _expected_non_monthly(base, donor).items():
        pd.testing.assert_frame_equal(served.tables[name], expected)
    for source in (base, donor):
        assert len(repository.list_revisions(source.scenario.scenario_id)) == 1


def test_a_narrower_range_saves_only_those_months(host: Any, pair: Pair) -> None:
    repository, base, donor = pair

    data = _preview(host, base, donor, start=202802)
    assert (data["start"], data["end"]) == (202802, 202802)
    assert {row["결과 월 수"] for row in _rows(data["preview"])} == {2}
    status, _ = _merge(host, base, donor, start=202802, name="범위를 바꾼 결과")

    assert status == 200
    changed = _created(repository, "범위를 바꾼 결과")
    for name in MONTHLY_TABLES:
        assert set(changed.tables[name]["생산계획년월"]) == {202701, 202802}


def test_a_second_save_with_another_key_gets_the_first_answer(host: Any, pair: Pair) -> None:
    """화면은 누름마다 새 요청 열쇠를 싣는다 — 같은 본문의 둘째 저장은 쓰지 않고 첫 성공 답을
    받는다(같은 본문 거름 — 장부 `SAME_BODY`, 머지 · 부대공정 덧씌우기가 함께 쓰는
    `scenario_derive._save`). 다른 이름은 따로 선다."""
    repository, base, donor = pair
    status, first = _merge(host, base, donor, key="press-merge-1", name="두 번 누른 머지")
    assert status == 200, first
    status, again = _merge(host, base, donor, key="press-merge-2", name="두 번 누른 머지")
    assert status == 200 and again == first, again
    status, other = _merge(host, base, donor, key="press-merge-3", name="다른 이름 머지")
    assert status == 200 and other["data"]["scenario_id"] != first["data"]["scenario_id"]
    names = [item.scenario_name for item in repository.list_scenarios(include_archived=True)]
    assert names.count("두 번 누른 머지") == 1 and names.count("다른 이름 머지") == 1


def test_overlapping_months_refuse_under_the_choice_until_a_side_is_picked(
    host: Any, pair: Pair
) -> None:
    repository, base, donor = pair
    donor = _overlapping_donor(repository, donor)

    refused = _preview(host, base, donor)

    assert refused["overlap"] == {
        "count": 1,
        "options": [{"value": key, "label": label} for key, label in OVERLAP_LABELS.items()],
    }
    assert "겹쳐 저장할 수 없습니다" in refused["merge_error"]
    assert refused["locked"] is True and "save" not in refused
    row = _rows(refused["sources"], "월")["2027-01"]
    assert (row["겹침"], row["선택 출처"]) == ("겹침", "미선택 · 저장 차단")
    status, body = _merge(host, base, donor, name="막힐 머지")
    assert status == 409 and body["error"] == "merge_blocked"
    assert "겹쳐 저장할 수 없습니다" in body["message"]

    for policy, label, quantity in (("base", "베이스", 100.0), ("donor", "덧붙일 쪽", 900.0)):
        chosen = _preview(host, base, donor, policy=policy)
        assert "merge_error" not in chosen and chosen["locked"] is False
        assert _rows(chosen["sources"], "월")["2027-01"]["선택 출처"] == label
        status, _ = _merge(host, base, donor, policy=policy, name=f"겹침 {policy} 결과")
        assert status == 200
        saved = _created(repository, f"겹침 {policy} 결과")
        plan = saved.tables["RQ_PKG_PLAN"].set_index("생산계획년월")
        assert plan.loc[202701, "생산수량"] == quantity
        assert saved.revision.note is not None and f"2027-01: {label}" in saved.revision.note
    assert len(repository.list_scenarios()) == 4


def test_a_history_clash_locks_the_save_whatever_the_overlap_choice(host: Any, pair: Pair) -> None:
    repository, base, donor = pair
    base = _with_history(repository, base, (VirtualProductRecord("Product-A", "8H", "A", "8H"),))
    clashing = _with_history(
        repository, donor, (VirtualProductRecord("Product-A", "8H", "B", "8H"),)
    )

    data = _preview(host, base, clashing)

    assert "가상제품 복제 이력이 충돌" in data["error"] and "Product-A · 8H" in data["error"]
    assert data["locked"] is True and "save" not in data
    # 거부 앞까지 쌓은 덩이는 남는다(지금 화면이 그 앞까지 그린 것과 같다).
    assert "preview" in data and "sources" in data
    status, body = _merge(host, base, clashing, name="충돌 머지")
    assert status == 409 and "가상제품 복제 이력이 충돌" in body["message"]
    # 충돌 없는 리비전으로 바꾸면 풀린다.
    assert _preview(host, base, donor)["locked"] is False
    # 겹친 달의 처리를 골라도 이력 충돌은 그대로 막는다.
    overlapping = _with_history(
        repository,
        _overlapping_donor(repository, donor),
        (VirtualProductRecord("Product-A", "8H", "B", "8H"),),
    )
    for policy in ("base", "donor"):
        chosen = _preview(host, base, overlapping, policy=policy)
        assert "가상제품 복제 이력이 충돌" in chosen["error"] and chosen["locked"] is True
        status, _ = _merge(host, base, overlapping, policy=policy, name=f"충돌 {policy}")
        assert status == 409
    assert len(repository.list_scenarios()) == 2


def test_the_merge_refusals_keep_the_tilde_in_names_as_typed(
    host: Any, pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    """머지 거부 두 줄(오류 · 합치기 거부)은 새 화면이 평글로 그린다 — 이름의 물결표가 막음
    역슬래시 없이 그대로다(저장 거절 글도 같은 글)."""
    from capa_simulation.services import scenario_month_merge

    repository, base, donor = pair
    base = _with_history(repository, base, (VirtualProductRecord("P~A", "8H", "A", "8H"),))
    clashing = _with_history(repository, donor, (VirtualProductRecord("P~A", "8H", "B", "8H"),))

    data = _preview(host, base, clashing)
    status, body = _merge(host, base, clashing, name="물결 머지")

    assert "P~A · 8H" in data["error"] and "\\" not in data["error"]
    assert status == 409 and "P~A · 8H" in body["message"] and "\\" not in body["message"]

    def refuse(*_: Any, **__: Any) -> None:
        raise ValueError("「1~3월 계획」 과 겹친 월이 있어 합칠 수 없습니다.")

    monkeypatch.setattr(scenario_month_merge, "merge_scenario_months", refuse)
    merged = _preview(host, base, donor)
    assert merged["merge_error"] == "「1~3월 계획」 과 겹친 월이 있어 합칠 수 없습니다."


def test_a_module_gap_blocks_with_examples(host: Any, pair: Pair) -> None:
    repository, base, donor = pair
    tables = dict(donor.tables)
    upeh = tables["RQ_UPEH"]
    tables["RQ_UPEH"] = pd.concat([upeh, upeh.assign(공정="Process-Z")], ignore_index=True)
    no_module = repository.save_revision(
        donor.scenario.scenario_id,
        tables,
        donor.preset,
        revision_name="모듈수 없는 공정",
        parent_revision_id=donor.revision.revision_id,
    )

    data = _preview(host, base, no_module)

    (blocked,) = [message for message in data["blocking"] if "RQ_MODULE" in message]
    assert "Process-Z" in blocked and "2028-01~2028-02" in blocked
    assert data["locked"] is True and "save" not in data
    status, body = _merge(host, base, no_module, name="모듈 없는 머지")
    assert (status, body["error"]) == (409, "merge_blocked")
    assert "RQ_MODULE" in body["message"] and "Process-Z" in body["message"]
    assert len(repository.list_scenarios()) == 2


def test_plans_left_out_of_the_chip_tables_and_history_stand_as_value_lines(
    host: Any, pair: Pair
) -> None:
    """감사 D3 · D1 · D4: 조용히 빠지는 계획 · 섞인 키 · 보존 안 한 이력은 값 줄(이름 · 주황 값 ·
    꼬리 · 풍선)이고 저장은 막지 않는다. 메모의 「n건 보존」 은 결과에 남은 건수다."""
    repository, base, donor = pair
    tables = dict(donor.tables)
    plan = tables["RQ_PKG_PLAN"]
    tables["RQ_PKG_PLAN"] = pd.concat(
        [plan, plan.assign(제품정보="Product~Z", 생산수량=50.0)], ignore_index=True
    )
    unknown = repository.save_revision(
        donor.scenario.scenario_id,
        tables,
        donor.preset,
        revision_name="Chip 구성 없는 계획",
        parent_revision_id=donor.revision.revision_id,
    )
    clash = VirtualProductRecord("Product-A", "8H", "원본 A", "8H")
    gone = VirtualProductRecord("Product-Gone", "8H", "원본 A", "8H")
    unknown = _with_history(repository, unknown, (clash, gone))

    data = _preview(host, base, unknown)

    lines = {line["label"]: line for line in data["lines"]}
    for name, effect in (("RQ_CHIP_QTY", "부하량·소요대수"), ("RQ_CHIP_EQ", "Density 환산(HOME)")):
        line = lines[f"{name} 없음"]
        assert line["value"].startswith("제품 1개 · 계획 ") and line["tone"] == "orange"
        assert line["tail"].startswith("Product~Z · 8H")
        assert name in line["help"] and effect in line["help"]
    assert "Product-A · 8H" in lines["가상·실제 섞임"]["tail"]
    assert lines["보존 안 함"] == {
        "label": "보존 안 함",
        "value": "1건",
        "tone": "orange",
        "tail": "Product-Gone · 8H",
        "help": DROPPED_HISTORY_HELP,
    }
    assert data["save"]["virtual"]["label"] == "함께 저장할 가상제품 복제 이력 · 1건"
    status, _ = _merge(host, base, unknown, name="이력 정리 머지")
    assert status == 200
    created = _created(repository, "이력 정리 머지")
    pd.testing.assert_frame_equal(
        repository.list_virtual_products(created.revision.revision_id),
        records_to_frame((clash,)),
    )
    assert created.revision.note is not None
    assert "가상제품 복제 이력: 1건 보존" in created.revision.note
    assert "결과 표에 없어 뺀 이력 1건" in created.revision.note


def test_the_calculation_check_refuses_or_warns_and_names_stay_as_typed(
    host: Any, pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산 검사에 막히면 쓰지 않고 그 글(평문 — 물결표 그대로), 허락하며 경고하면 저장 뒤 경고
    알림이다(지금 AMB-05 (나) — 알림창 · Alarm 몫)."""
    from capa_simulation.components import capacity_gate
    from capa_simulation.components.capacity_gate import GateVerdict

    repository, base, donor = pair
    refusal = "이 결과는 Capa 계산이 실패해 저장하지 않았습니다. 오류: 「P~Q~R」 칸"
    monkeypatch.setattr(
        capacity_gate, "derived_save_verdict", lambda *a, **k: GateVerdict(False, refusal)
    )
    status, body = _merge(host, base, donor, name="머지~결과~본")
    assert (status, body["error"], body["message"]) == (409, "calculation_refused", refusal)
    assert len(repository.list_scenarios()) == 2

    warning = "원본(베이스~2027~)부터 있던 Capa 계산 오류가 결과에도 남아 있습니다."
    monkeypatch.setattr(
        capacity_gate, "derived_save_verdict", lambda *a, **k: GateVerdict(True, warning)
    )
    status, body = _merge(host, base, donor, name="머지~결과~본")

    assert status == 200, body
    notices = body["data"]["notices"]
    assert [(item["kind"], item["text"]) for item in notices] == [
        ("success", "새 시나리오 ‘머지~결과~본’을 저장했습니다."),
        ("warning", warning),
    ]
    assert "머지~결과~본" in {item.scenario_name for item in repository.list_scenarios()}


def test_a_grade_that_cannot_create_sees_the_preview_without_a_save(
    host: Any, pair: Pair, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, base, donor = pair
    monkeypatch.setattr(scenario_derive, "_can", lambda action: False)

    data = _preview(host, base, donor)

    assert data["save"] is None and data["locked"] is False
    assert "preview" in data


@pytest.mark.parametrize(
    ("query", "status", "code"),
    [
        ("donor=x", 422, "missing_revision"),
        ("base=x&donor=y&policy=both", 422, "bad_policy"),
        ("base=x&donor=y&start=2027-01", 422, "bad_month"),
        ("base=x&donor=y", 404, "revision_not_found"),
    ],
)
def test_a_bad_merge_request_is_refused_with_its_reason(
    host: Any, pair: Pair, query: str, status: int, code: str
) -> None:
    got, body = _get(host, f"{MERGE}/preview?{query}")
    assert (got, body["error"]) == (status, code)


def test_the_derive_texts_come_from_the_current_screen_source() -> None:
    """상수가 없는 글은 지금 조각 원문에 그대로 있어야 한다(두 벌의 그물)."""
    components = PROJECT_ROOT / "src" / "capa_simulation" / "components"
    sources = "".join(
        (components / name).read_text(encoding="utf-8")
        for name in (
            "scenario_month_merge.py",
            "scenario_extra_overlay.py",
            "scenario_transform.py",
        )
    )
    texts = scenario_mgmt.screen_texts()
    for name in (
        "merge_comparison",
        "merge_range",
        "merge_start",
        "merge_end",
        "merge_overlap",
        "merge_sources",
        "merge_preview",
        "extra_spinner",
    ):
        assert texts[name] in sources, name
    for name in ("merge_overlap_help",):
        # 두 줄로 나눠 적힌 풍선 — 원문의 두 문장이 모두 있다.
        for sentence in texts[name].split(". "):
            assert sentence.rstrip(".") in sources, name
    assert f"**{texts['merge_overlap_count']}**" in sources
    for role in ("베이스", "덧붙일", "바탕"):
        assert f'label="{role}"' in sources


# ------------------------------------------------------------------------------- 부대공정 얹기
@pytest.fixture
def based(host: Any) -> tuple[DuckDBScenarioRepository, ScenarioSnapshot]:
    """판 1 로 등록한 시나리오(BOND · AOI 합침) 위에 판 2 가 올라온 DB(지금 화면 시험 `based`)."""
    from auto_update_fakes import new_repository

    repository = new_repository(_database())
    apply_template(repository)
    snapshot, _ = register(repository)
    _apply(repository, _second_version(), expected_seq=1)
    return repository, snapshot


def test_the_overlay_saves_a_new_scenario_with_the_new_provenance(
    host: Any, based: tuple[DuckDBScenarioRepository, ScenarioSnapshot]
) -> None:
    repository, base = based
    revision = base.revision.revision_id

    status, body = _get(host, f"{EXTRA}/preview?revision={revision}")

    assert status == 200, body
    data = body["data"]
    assert data["active"] == 2 and "refusal" not in data
    assert data["caption"].startswith("부대공정 판 2 · ")
    assert [row["결과"] for row in _rows(data["outcomes"])] == ["합침", "합침"]
    assert data["save"]["default_name"] == f"{base.scenario.scenario_name} · 부대공정 판 2"
    # 판 차례가 그 사이 바뀌었으면 쓰지 않는다.
    status, stale = _post(host, EXTRA, {"revision_id": revision, "version": 1, "name": "x"})
    assert (status, stale["error"]) == (409, "extra_version_changed")

    status, saved = _post(host, EXTRA, {"revision_id": revision, "version": 2, "name": "얹은 결과"})

    assert status == 200, saved
    assert [item["kind"] for item in saved["data"]["notices"]] == ["success", "info"]
    created = next(
        item for item in repository.list_scenarios() if item.source_type == OVERLAY_OPERATION
    )
    snapshot = repository.load_revision(created.active_revision_id)
    assert {BOND, AOI} <= set(snapshot.preset.included_processes)
    provenance = repository.load_dataset_extra_process(created.dataset_id)
    assert {(item.process_name, item.version_no) for item in provenance} == {(BOND, 2), (AOI, 2)}
    assert snapshot.revision.note is not None and "부대공정 판 2 · 2 합침" in snapshot.revision.note
    assert {
        item.version_no for item in repository.load_dataset_extra_process(base.scenario.dataset_id)
    } == {1}


def test_a_base_with_mixed_rows_is_refused_right_under_its_box(
    host: Any, based: tuple[DuckDBScenarioRepository, ScenarioSnapshot]
) -> None:
    from capa_simulation.components.scenario_transform import carried_extra_process

    repository, merged_source = based
    bdq_source = _derived(repository, merged_source, "BDQ 원본", graduated=(BOND,))
    carried = carried_extra_process(
        repository, ((merged_source, "월 머지 베이스"), (bdq_source, "월 머지 덧붙임"))
    )
    mixed = _derived(repository, merged_source, "섞인 바탕", provenance=carried)
    revision = mixed.revision.revision_id

    _, body = _get(host, f"{EXTRA}/preview?revision={revision}")

    data = body["data"]
    assert data["refusal"] == MIXED_REFUSAL.format(count=1)
    assert [row["공정"] for row in _rows(data["mixed"])] == [BOND]
    assert not {"caption", "outcomes", "save"} & set(data)
    status, refused = _post(host, EXTRA, {"revision_id": revision, "version": 2, "name": "x"})
    assert (status, refused["error"]) == (409, "extra_mixed")


def test_the_overlay_mode_and_preview_follow_the_active_version(
    host: Any, based: tuple[DuckDBScenarioRepository, ScenarioSnapshot]
) -> None:
    repository, base = based
    revision = base.revision.revision_id
    assert EXTRA_OVERLAY_MODE in scenario_mgmt._modes(repository)

    repository.turn_off_extra_process(expected_seq=2, applied_by=None)

    assert EXTRA_OVERLAY_MODE not in scenario_mgmt._modes(repository)
    _, body = _get(host, f"{EXTRA}/preview?revision={revision}")
    assert body["data"] == {"active": None}
    status, refused = _post(host, EXTRA, {"revision_id": revision, "version": 2, "name": "x"})
    assert (status, refused["error"]) == (409, "extra_version_changed")
