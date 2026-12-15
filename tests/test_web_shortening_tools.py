# Purpose: 새 서버 필요 단축 일정 계산기 · UPEH 칸 · 강조 · 진척 비교가 지금 화면과 같은지 본다.

"""필요 단축 일정 3차 몫(`api/qual_deadline_tool.py` · `api/shortening_view.py`).

- **Qual 마감 계산기** — 창구는 지금 팝업이 부르는 서비스 함수(`compute_qual_deadlines` ·
  `unit_table_rows` · `check_table_rows` · `parse_pasted_months` · `example_input` ·
  `cleared_input`)로
  짓는다. 예시 결과 표는 지문 대조(`qual.units` · `qual.checks`)가 지금 앱 팝업과 맞대고, 여기서는
  붙여넣기 · 되돌리기 · 비우기 · 범위 밖 칸 · 소수 목표가 지금 칸 규칙과 같은지 본다.
- **UPEH 가정** — 이 화면 숫자에는 걸지 않는다(계획 지문 · CSV 그대로). 켜면 조건 카드 「이 화면
  미반영」 표지 · 「100% 로」 와 기준선 저장 거절이 선다(지금 `render_upeh_assumption_controls
  (applied_here=False)` · `_save_context`).
- **강조 공정** — 카드 맨 앞 · 배지(건 곳 글) · 공용 설정 밖 줄 · 맞대지 못한 공정 줄(지금
  `render_highlight_notice`). 공정 선택(공용 프로필)은 건드리지 않는다.

DB · 업무 「오늘」 은 `test_web_required_shortening` 의 시험 서버를 그대로 쓴다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pandas as pd
import pytest
import test_web_required_shortening as base
from asgi_driver import http
from test_shortening_progress import LG, _frame, _lineage, _real
from test_web_required_shortening import DAY, VIEW, _blocks, _get

from capa_simulation import settings
from capa_simulation.api import qual_deadline_tool, shortening_progress_view
from capa_simulation.components.shortening_progress_panel import progress_view
from capa_simulation.components.upeh_assumption_controls import NOT_APPLIED_HELP, NOT_APPLIED_MARK
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import (
    DuckDBEquipmentRepository,
    EquipmentSaveRequest,
)
from capa_simulation.services.korean_particle import topic_particle
from capa_simulation.services.qual_deadline import (
    EXAMPLE_MONTHS,
    check_table_rows,
    compute_qual_deadlines,
    example_input,
    unit_table_rows,
)
from capa_simulation.services.required_shortening import KIND_SHORTENED, LEVEL_COLUMN
from capa_simulation.services.shortening_baseline import (
    BASELINE_UNIT_COLUMNS,
    BaselineProvenance,
    ShorteningBaselineDraft,
    normalize_baseline_units,
)
from capa_simulation.services.shortening_progress import compare_progress
from capa_simulation.services.shortening_watch import (
    UNIT_STATUS_COLUMNS,
    delayed_rows,
    unit_managers,
)

TOOL = "/api/v1/tools/qual-deadline"


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    """`test_web_required_shortening` 의 시험 서버 그대로(같은 DB · 업무 「오늘」 스위치)."""
    yield from base.host._get_wrapped_function()(tmp_path, monkeypatch)


def _post(app: Any, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    response = http(
        app,
        "POST",
        TOOL,
        headers={"content-type": "application/json"},
        body=json.dumps(body).encode("utf-8"),
    )
    return response.status, json.loads(response.body)


def _cells(table: dict[str, Any]) -> list[tuple[str, ...]]:
    return [tuple(cell["text"] for cell in row) for row in table["rows"]]


# --------------------------------------------------------------------------- Qual 마감 계산기
def test_the_example_is_the_calculator_seed_with_the_business_today(host: Any) -> None:
    status, body = _get(host, f"{VIEW}/qual-deadline")
    assert status == 200, body
    data = body["data"]
    today = date.fromisoformat(data["meta"]["today"])
    seed = example_input(today)
    result = compute_qual_deadlines(seed)
    blocks = data["blocks"]
    assert _cells(blocks["required_shortening/qual.units"]) == [
        row.cells for row in unit_table_rows(result)
    ]
    assert _cells(blocks["required_shortening/qual.checks"]) == [
        row.cells for row in check_table_rows(result)
    ]
    assert blocks["required_shortening/qual.checks"]["tones"] == [
        row.tone for row in check_table_rows(result)
    ]
    assert blocks["required_shortening/qual.example"] is True
    state = data["state"]
    assert (state["cutoff"], state["year"], state["base"], state["today"]) == (
        10,
        2027,
        18.0,
        today.isoformat(),
    )
    assert [row["units"] for row in state["months"]] == [m.units_text for m in EXAMPLE_MONTHS]
    assert data["texts"]["headings"] == {
        "inputs": "입력",
        "results": "결과",
        "units": "호기별 Qual 마감",
        "checks": "월 점검",
    }


def test_a_changed_number_recomputes_and_drops_the_example_badge(host: Any) -> None:
    _, body = _get(host, f"{VIEW}/qual-deadline")
    state = body["data"]["state"]
    state["months"][1]["target"] = 19.3456
    status, answer = _post(host, {"action": "compute", "state": state})
    assert status == 200, answer
    data = answer["data"]
    # 목표 칸은 자르지 않는다(지금 칸에 step 을 주지 않는 까닭) — 적은 값이 그대로 돌아온다.
    assert data["state"]["months"][1]["target"] == 19.3456
    assert data["blocks"]["required_shortening/qual.example"] is False
    # 비운 목표 달은 판정하지 않는다(그 달 「목표」 칸이 「—」).
    state["months"][4]["target"] = None
    _, answer = _post(host, {"action": "compute", "state": state})
    checks = _cells(answer["data"]["blocks"]["required_shortening/qual.checks"])
    assert checks[4][2] == "—"


def test_paste_fills_from_january_and_says_how_many_lines_were_left_out(host: Any) -> None:
    _, body = _get(host, f"{VIEW}/qual-deadline")
    state = body["data"]["state"]
    lines = "\n".join(f"{20 + n}\tX{n}" for n in range(14))
    status, answer = _post(host, {"action": "paste", "state": state, "text": lines})
    assert status == 200
    data = answer["data"]
    assert data["notice"]["kind"] == "success"
    assert data["notice"]["text"].startswith("12개월을 넣었습니다.")
    assert "2줄" in data["notice"]["text"]
    assert data["state"]["months"][0] == {"target": 20, "units": "X0"}
    # 빈 붙여넣기는 아무것도 바꾸지 않는다(거절이 아니라 알림).
    status, answer = _post(host, {"action": "paste", "state": state, "text": "  \n"})
    assert status == 200 and answer["data"]["notice"]["kind"] == "info"
    assert answer["data"]["state"] == state
    # 두 줄만 붙이면 3월부터는 그대로다.
    _, answer = _post(host, {"action": "paste", "state": state, "text": "1\tA\n2\tB"})
    assert answer["data"]["state"]["months"][2] == state["months"][2]


def test_clear_keeps_cutoff_year_and_today_and_reset_brings_the_example_back(host: Any) -> None:
    _, body = _get(host, f"{VIEW}/qual-deadline")
    state = dict(body["data"]["state"], cutoff=12, year=2028)
    _, answer = _post(host, {"action": "clear", "state": state})
    cleared = answer["data"]["state"]
    assert (cleared["cutoff"], cleared["year"], cleared["today"]) == (12, 2028, state["today"])
    assert cleared["base"] is None
    assert all(row == {"target": None, "units": ""} for row in cleared["months"])
    assert answer["data"]["blocks"]["required_shortening/qual.units"] is None
    assert answer["data"]["blocks"]["required_shortening/qual.units.empty"] == (
        "적은 신규 호기가 없습니다."
    )
    _, answer = _post(host, {"action": "reset", "state": cleared})
    assert answer["data"]["state"] == body["data"]["state"]
    assert answer["data"]["blocks"]["required_shortening/qual.example"] is True


def test_out_of_range_cells_are_refused_like_the_widgets(host: Any) -> None:
    _, body = _get(host, f"{VIEW}/qual-deadline")
    state = body["data"]["state"]
    for patch, code in (
        ({"cutoff": 366}, "bad_cutoff"),
        ({"cutoff": 1.5}, "bad_cutoff"),
        ({"year": 1999}, "bad_year"),
        ({"today": "1999-12-31"}, "bad_today"),
    ):
        status, answer = _post(host, {"action": "compute", "state": {**state, **patch}})
        assert status == 422 and answer["error"] == code, (patch, answer)
    status, answer = _post(host, {"action": "nope", "state": state})
    assert status == 422 and answer["error"] == "bad_action"


def test_the_tool_reads_no_database() -> None:
    """계산기는 설비 DB · 시나리오를 열지 않는다 — 창구 함수만으로 돈다(서버 없이)."""
    today = date(2026, 11, 2)
    answer = qual_deadline_tool.run({"action": "reset"}, today)
    assert answer["state"]["today"] == today.isoformat()
    assert answer["blocks"]["required_shortening/qual.example"] is True


def test_the_result_tables_carry_the_toolbar_csv_cells_of_the_current_frames() -> None:
    """결과 두 표는 표 도구 막대 CSV 칸 글(`csv_cells`)을 싣는다.

    이어 붙이면 지금 화면이 st.dataframe 에 넘기는 프레임(같은 줄 · 같은 칸 이름 — Styler
    의 자료)의 막대 내려받기 바이트(table_csv.csv_bytes)와 같다(두 앱 받은 파일 대조는
    w10-tables qual 장면)."""
    import pandas as pd

    from capa_simulation.api.table_csv import csv_bytes
    from capa_simulation.services.qual_deadline import (
        CHECK_TABLE_COLUMNS,
        UNIT_TABLE_COLUMNS,
        check_table_rows,
        compute_qual_deadlines,
        example_input,
        unit_table_rows,
    )

    today = date(2026, 11, 2)
    blocks = qual_deadline_tool.run({"action": "reset"}, today)["blocks"]
    result = compute_qual_deadlines(example_input(today))
    for name, columns, rows in (
        ("units", UNIT_TABLE_COLUMNS, [row.cells for row in unit_table_rows(result)]),
        ("checks", CHECK_TABLE_COLUMNS, [row.cells for row in check_table_rows(result)]),
    ):
        cells = blocks[f"required_shortening/qual.{name}"]["csv_cells"]
        joined = "\ufeff" + ",".join(cells["head"]) + "\n"
        joined += "".join(",".join(row) + "\n" for row in cells["rows"])
        assert joined.encode("utf-8") == csv_bytes(pd.DataFrame(rows, columns=list(columns))), name


# --------------------------------------------------------------------------- UPEH 가정
def test_the_upeh_assumption_marks_the_card_and_refuses_a_baseline_but_keeps_the_plan(
    host: Any,
) -> None:
    plain = _blocks(host)
    field = plain["required_shortening/card.values"]["upeh"]
    # 적용 구간은 시작 · 끝 한 벌인 달 값 칸이다 — 이름과 100% 라 잠긴 까닭(풍선)은 서버 글.
    assert field["monthsLabel"] == "UPEH 적용 기간" and "100%" in field["lockedHelp"]
    assert field["percent"] == 100 and field["notApplied"] is None and field["reset"] is None
    assert field["help"].endswith(NOT_APPLIED_HELP)
    assert plain["required_shortening/save"]["refusal"] is None
    options = [month for month, _ in field["options"]]
    assert options, "이 표본은 조회기간에 이번 달 이후 달이 있다"
    assumed = _blocks(host, f"upeh=150&upeh_from={options[-1]}&upeh_to={options[0]}")
    field = assumed["required_shortening/card.values"]["upeh"]
    assert field["percent"] == 150
    assert field["notApplied"] == {"text": NOT_APPLIED_MARK, "help": NOT_APPLIED_HELP}
    assert field["reset"]["label"] == "100% 로"
    if len(options) > 1:
        assert field["swapped"] == "UPEH 적용 시작이 끝보다 늦어 바꿔 읽었습니다."
    assert "UPEH 가정 150%" in assumed["required_shortening/save"]["refusal"]
    # 이 화면 숫자는 늘 공식 계획 — 지문 · KPI 가 같다.
    assert (
        assumed["required_shortening/save"]["token"] == plain["required_shortening/save"]["token"]
    )
    assert assumed.get("required_shortening/kpis") == plain.get("required_shortening/kpis")
    items = assumed["required_shortening/card.conditions"]["items"]
    assert NOT_APPLIED_MARK in items and "100% 로" in items
    # 선택지 밖 달(조회기간이 바뀐 뒤 남은 옛 달)은 지우지 않고 끝 달로 새 값을 적는다.
    outside = _blocks(host, "upeh=120&upeh_from=190001&upeh_to=290012")
    field = outside["required_shortening/card.values"]["upeh"]
    assert (field["start"], field["end"]) == (options[0], options[-1])
    # 범위 밖 값은 가까운 끝(지금 칸 `_settle_percent`).
    clamped = _blocks(host, "upeh=300")["required_shortening/card.values"]["upeh"]
    assert clamped["percent"] == 150


# --------------------------------------------------------------------------- 강조 공정
def test_a_highlight_tops_the_cards_and_says_when_it_is_outside_the_shared_pick(
    host: Any,
) -> None:
    ordered = [
        item["value"] for item in _blocks(host)["required_shortening/card.values"]["processes"]
    ]
    assert len(ordered) >= 2
    shared, outside = ordered[0], ordered[-1]
    picked = quote(json.dumps([shared]))
    blocks = _blocks(host, f"processes={picked}&highlight={quote(outside)}")
    cards = blocks["required_shortening/cards"]["items"]
    assert [card["process"] for card in cards][:2] == [outside, shared]
    assert cards[0]["highlight"] == "공정 Capa 상세에서 연 공정"
    assert all(card["highlight"] is None for card in cards[1:])
    notice = blocks["required_shortening/highlight"]
    assert notice["matched"] and not notice["inScope"]
    assert "공용 설정의 공정 선택 밖 — KPI·CSV 에 들지 않음" in notice["text"]
    assert notice["off"] == "강조 끄기"
    # 공정 선택은 그대로(강조는 공정 필터를 심지 않는다).
    assert blocks["required_shortening/card.values"]["selected"] == [shared]
    board = blocks["required_shortening/board"]
    assert outside not in board["order"]
    # 진척 보드에서 고른 강조는 그 배지 글.
    from_board = _blocks(
        host, f"processes={picked}&highlight={quote(outside)}&highlight_from=board"
    )
    assert from_board["required_shortening/cards"]["items"][0]["highlight"] == (
        "진척 보드에서 고른 공정"
    )
    status, body = _get(host, f"{VIEW}?{DAY}&highlight=x&highlight_from=nowhere")
    assert status == 422 and body["error"] == "bad_highlight_from"


def test_an_unmatched_highlight_says_there_is_no_card(host: Any) -> None:
    blocks = _blocks(host, "highlight=DEMO-NOT-MATCHED")
    notice = blocks["required_shortening/highlight"]
    assert not notice["matched"]
    assert "맞댄 공정이 아니라 카드가 없습니다" in notice["text"]
    # 조사는 한 길(`korean_particle`)로 — 읽지 못하는 끝은 갈래 꼴.
    assert f"「DEMO-NOT-MATCHED」{topic_particle('DEMO-NOT-MATCHED')}" in notice["text"]
    cards = blocks["required_shortening/cards"]["items"]
    assert "DEMO-NOT-MATCHED" not in [card["process"] for card in cards]
    assert _blocks(host)["required_shortening/highlight"] is None


# --------------------------------------------------------------------------- 진척 비교
def _save_baseline(app: Any, name: str, query: str = "") -> str:
    token = _blocks(app, query)["required_shortening/save"]["token"]
    response = http(
        app,
        "POST",
        f"/api/v1/shortening/baselines?{DAY}{'&' + query if query else ''}",
        headers={"content-type": "application/json"},
        body=json.dumps({"name": name, "token": token}).encode("utf-8"),
    )
    body = json.loads(response.body)
    assert response.status == 200, body
    return str(body["data"]["baseline"]["id"])


def test_a_chosen_baseline_draws_the_progress_view_and_its_files(host: Any) -> None:
    baseline_id = _save_baseline(host, "기준선 P")
    blocks = _blocks(host, f"compare={baseline_id}")
    # 진척 비교 화면 — KPI · LOB · 일반 카드 대신 요약 · 두 줄 카드(지금 `_render_progress`).
    assert "required_shortening/kpis" not in blocks
    assert "required_shortening/lob" not in blocks
    assert "required_shortening/cards" not in blocks
    summary = blocks["required_shortening/progress.summary"]
    assert summary["total"]["label"] == "단축 필요일수 합계"
    assert summary["total"]["target"] == "(목표 110%)"
    assert summary["reference"]["name"] == "기준선 P"
    assert summary["reference"]["lines"][-1] == "현재 일정 기준 Static"
    assert "required_shortening/progress.cards" in blocks
    keys = [item["key"] for item in blocks["required_shortening/downloads"]["items"]]
    assert keys[3] == "equipment_shortening_progress_csv"
    assert keys[-1] == "equipment_shortening_report_xlsx"
    progress_name = blocks["required_shortening/downloads"]["items"][3]["fileName"]
    assert progress_name.startswith("required_shortening_progress_110pct_")
    response = http(
        host, "GET", f"{VIEW}/files/equipment_shortening_progress_csv?{DAY}&compare={baseline_id}"
    )
    assert response.status == 200
    assert response.body.decode("utf-8-sig").splitlines()[0].startswith("목표 확보율")
    # 비교 안 함 질의에는 진척 비교 CSV 가 없다.
    response = http(host, "GET", f"{VIEW}/files/equipment_shortening_progress_csv?{DAY}")
    assert response.status == 409


def _freeze_one_unit(path: Path, baseline_id: str) -> tuple[str, str]:
    """맞댄 공정의 한 행 호기 하나가 110% 에서 14일 당길 호기였던 기준선을 새로 저장한다 — (기준선
    id, 호기). 시드 표본은 모자란 달이 서지 않아 화면이 저장한 기준선에는 호기 줄이 없다."""
    repository = DuckDBEquipmentRepository(path)
    shown = repository.load_shortening_baseline(baseline_id)
    session = repository.load_official_snapshot()
    assert session is not None
    master = session.equipment
    single = master.loc[
        master["공정소분류"].isin(list(shown.processes)) & master["Main 설비"].isna()
    ].iloc[0]
    unit = str(single["설비명"])
    units = pd.DataFrame(
        [
            {
                LEVEL_COLUMN: 110,
                "공정": single["공정소분류"],
                "호기": unit,
                "구분": KIND_SHORTENED,
                "설비명": unit,
                "모듈 수": 1,
                "환산비": 1.0,
                "기존 Qual": date(2026, 4, 15),
                "목표 Qual": date(2026, 4, 1),
                "단축일수": 14,
                "늘어난 환산대수": 1.0,
                "대상 월": 202604,
                "해소 기여 월": "",
            }
        ],
        columns=list(BASELINE_UNIT_COLUMNS),
    )
    summary = shown.summary
    saved = repository.save_shortening_baseline(
        ShorteningBaselineDraft(
            name="기준선 N",
            plan_today=summary.plan_today,
            start_month=summary.start_month,
            end_month=summary.end_month,
            processes=shown.processes,
            cutoff_days=shown.cutoff_days,
            units=normalize_baseline_units(units),
            provenance=BaselineProvenance(equipment_revision_id=session.revision.revision_id),
            schedule_basis=summary.schedule_basis,
        )
    )
    return saved.baseline_id, unit


def _rename_in_the_app(path: Path, old: str, new: str) -> None:
    """화면의 이름 바꾸기와 같은 저장(이름 지도 — 호기 키 그대로)."""
    repository = DuckDBEquipmentRepository(path)
    session = repository.load_official_snapshot()
    assert session is not None and session.schedule is not None
    repository.save_equipment(
        EquipmentSaveRequest(
            baseline=session.baseline,
            equipment=session.equipment.replace({"설비명": {old: new}}),
            downtime=session.downtime.replace({"설비명": {old: new}}),
            equipment_scenario_id=session.schedule.equipment_scenario_id,
            base_common_revision_id=session.revision.revision_id,
            base_schedule_revision_id=session.schedule.schedule_revision_id,
            renames={new: old},
        )
    )


def test_a_renamed_unit_keeps_one_row_with_a_mark_and_its_old_name_only_in_the_tip(
    host: Any,
) -> None:
    """기준선 뒤에 화면에서 이름을 바꾼 호기 — 카드 줄은 지금 이름에 표지 「이름 바꿈」 이고 그때
    이름은 풍선에만 있다(설계 규칙 UI-TXT-01 · 04). 바꾸기 전에는 표지도 풍선 글도 없다. CSV 끝 칸이
    그때 이름이다."""
    path = settings.EQUIPMENT_DUCKDB_PATH
    baseline_id, old = _freeze_one_unit(path, _save_baseline(host, "기준선 P"))
    clear_equipment_repository()

    def rows() -> list[dict[str, Any]]:
        blocks = _blocks(host, f"compare={baseline_id}")
        cards = blocks["required_shortening/progress.cards"]
        return [row for card in cards["items"] for row in card["units"]["rows"]]

    (before,) = rows()
    assert (before["name"], before["badge"]["text"], before["renamed"]) == (old, "해소", None)
    assert "기준선 때 이름" not in before["title"]

    _rename_in_the_app(path, old, f"{old}-NEW")
    clear_equipment_repository()
    (after,) = rows()
    assert (after["name"], after["badge"]["text"]) == (f"{old}-NEW", "해소")
    assert after["renamed"] == "이름 바꿈"
    assert after["title"].startswith(f"{old}-NEW · 기준선 때 이름 {old} · 상태 해소")
    assert (after["past"], after["now"], after["lanes"]) == (
        before["past"],
        before["now"],
        before["lanes"],
    )
    response = http(
        host, "GET", f"{VIEW}/files/equipment_shortening_progress_csv?{DAY}&compare={baseline_id}"
    )
    header, line = response.body.decode("utf-8-sig").splitlines()
    assert header.endswith(",모듈 수,기준선 호기") and line.endswith(f",1,{old}")


def test_a_target_the_baseline_did_not_freeze_says_so_instead_of_comparing(host: Any) -> None:
    baseline_id = _save_baseline(host, "기준선 L")
    blocks = _blocks(host, f"compare={baseline_id}&level=115")
    assert blocks["required_shortening/empty"]["line"] == "기준선에 목표 115% 결과가 없습니다."
    assert "required_shortening/progress.summary" not in blocks


def test_a_baseline_deleted_elsewhere_turns_the_comparison_off_with_an_event(host: Any) -> None:
    baseline_id = _save_baseline(host, "기준선 G")
    response = http(
        host,
        "DELETE",
        f"/api/v1/shortening/baselines/{baseline_id}",
        headers={"content-type": "application/json"},
        body=json.dumps({"confirm": True}).encode("utf-8"),
    )
    assert response.status == 200
    blocks = _blocks(host, f"compare={baseline_id}&compare_name={quote('기준선 G')}")
    gone = blocks["required_shortening/baselines"]["gone"]
    assert gone["code"] == "RS-06" and gone["kind"] == "event"
    assert "「기준선 G」" in gone["short"] and "진척 비교를 껐습니다" in gone["short"]
    assert blocks["required_shortening/baselines"]["compare"] == "-"
    assert "required_shortening/progress.summary" not in blocks


def test_saving_while_comparing_on_another_basis_freezes_the_shown_plan(host: Any) -> None:
    from capa_simulation import settings
    from capa_simulation.api import shortening_view
    from capa_simulation.persistence.equipment_cache import (
        load_shortening_baseline,
        load_shortening_baselines,
    )

    master_basis = quote("설비 마스터")
    baseline_id = _save_baseline(host, "기준선 M", f"basis={master_basis}")
    # 전환은 Static 인데 기준선은 설비 마스터 — 진척 비교는 그 기준의 계획을 보이고 그것을 얼린다.
    blocks = _blocks(host, f"compare={baseline_id}")
    summary = blocks["required_shortening/progress.summary"]
    assert (
        summary["reference"]["lines"][-1]
        == "현재 일정 기준 설비 마스터 — 이 기준으로 견줌(전환은 Static)"
    )
    token = blocks["required_shortening/save"]["token"]
    opened = shortening_view.open_view({"today": DAY.split("=")[1], "basis": "설비 마스터"})
    assert token == shortening_view.plan_token(opened.keyed)
    response = http(
        host,
        "POST",
        f"/api/v1/shortening/baselines?{DAY}&compare={baseline_id}",
        headers={"content-type": "application/json"},
        body=json.dumps({"name": "기준선 N", "token": token}).encode("utf-8"),
    )
    assert response.status == 200, response.body[:300]
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    saved = next(s for s in load_shortening_baselines(database) if s.name == "기준선 N")
    assert (
        load_shortening_baseline(database, saved.baseline_id).summary.schedule_basis
        == "설비 마스터"
    )


def test_a_renamed_unit_that_is_newly_needed_has_the_mark_too() -> None:
    """기준선 때는 당기지 않던 호기가 이름이 바뀐 뒤 「신규 필요」 로 섰다 — 표지가 없으면 이름이
    그대로라는 뜻으로 읽히므로 이 줄도 「이름 바꿈」 과 그때 이름 풍선이 선다."""
    need, secure = date(2027, 3, 1), date(2027, 3, 11)
    rows = compare_progress(
        _frame([]),
        _frame([_real(LG, "EQ-31", need, secure), _real(LG, "EQ-32", need, secure)]),
        current_processes=[LG],
        today=date(2027, 2, 1),
        lineage=_lineage({"EQ-07": "1", "EQ-32": "2"}, {"EQ-31": "1", "EQ-32": "2"}),
    )
    new, same = shortening_progress_view.units(rows, [202702, 202703], today=date(2027, 2, 1))[
        "rows"
    ]
    assert (new["name"], new["badge"]["text"], new["renamed"]) == (
        "EQ-31",
        "신규 필요",
        "이름 바꿈",
    )
    assert new["title"].startswith("EQ-31 · 기준선 때 이름 EQ-07 · 상태 신규 필요")
    assert (same["name"], same["renamed"]) == ("EQ-32", None)
    assert "기준선 때 이름" not in same["title"]


def test_two_rows_of_one_name_keep_their_own_late_mark_and_manager() -> None:
    """B 를 지우고 A 를 B 로 바꿨고 지금 B 는 Qual 을 마쳤다 — 카드에 「B」 줄이 둘이어도 지연
    표지는 지운 옛 B 하나에만 서고(머리 1대), 담당자는 지금 B 에만 선다."""
    secure, today = date(2027, 3, 20), date(2027, 3, 10)
    rows = compare_progress(
        _frame(
            [_real(LG, "A", date(2027, 3, 1), secure), _real(LG, "B", date(2027, 2, 20), secure)]
        ),
        _frame([_real(LG, "B", date(2027, 3, 12), secure)]),
        current_processes=[LG],
        today=today,
        lineage=_lineage({"A": "1", "B": "2"}, {"B": "1"}),
    )
    status = pd.DataFrame(
        [{"호기": "B", "담당자": "DEMO 담당 A", "완료": True}], columns=list(UNIT_STATUS_COLUMNS)
    )
    view = progress_view(rows, ordered=[LG], scope=[LG], selected=False, months=[202702, 202703])
    card = shortening_progress_view.card(
        LG,
        LG,
        10,
        view,
        today=today,
        delayed=delayed_rows(view.rows, status, today=today, processes=[LG]),
        managers=unit_managers(status),
    )
    assert card["late"] == "지연 1대"
    assert [
        (row["name"], row["renamed"], row["late"], row["manager"]) for row in card["units"]["rows"]
    ] == [("B", "이름 바꿈", None, "담당 DEMO 담당 A"), ("B", None, "지연", None)]
