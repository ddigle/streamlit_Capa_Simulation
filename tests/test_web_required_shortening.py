# Purpose: 새 서버 필요 단축 일정 창구 — 보일 글이 패널과 같고 쓰기가 보인 계획만 얼리는지 본다.

"""필요 단축 일정 창구(`api/shortening_view.py` · `api/shortening_writes.py`).

- **보일 글 묶기** — 창구는 카드 · KPI · LOB · 호기 줄을 HTML 이 아니라 구조 값으로 내린다(결정 4 ·
  나중 물음 L29). 그 글 규칙은 패널 마크업 함수(`required_shortening_panel._kpi_markup` ·
  `_lob_markup` · `_card_markup` · `_card_table` · `_units_markup`)와 한 벌이라, 같은 재료로 두 쪽을
  지어 보이는 글(태그를 걷은 글)이 같은지 본다 — 지문 대조의 AppTest 쪽에는 `st.html` 을 읽는 자리가
  없어 이 시험이 그 몫을 맡는다.
- **보인 계획 = 얼린 계획** — 화면을 그린 뒤 남의 Cut-off 저장이 끼면 그 화면의 지문으로 보낸
  기준선 · 「이번 주 값 넣기」 는 409(낡은 판)로 거절되고 아무것도 쓰이지 않는다. 같은 이름 · 확인
  체크 없음 같은 업무 규칙 거절은 200 답의 `refusal` 칸이다(생산 계획과 같은 꼴). 새 지문으로
  보내면 서버가 다시 세운 계획(오늘 · 조회 달 · 기준 · 출처)을 얼린다. 호기 표가 칸마다 같은지는
  이 시드 표본에서 비므로 풍부한 합성 표본 탐침(worklog `probe_freeze.py`)이 본다.
- 누적 기록 · 최종 목표의 겹친 저장 대조 · 등급 벽(403)과 첫 화면 심기(공용 조회 조건)도 본다.

DB 는 빈 시뮬레이션 저장소(첫 계산 요청이 내장 합성 시드를 세운다)와 합성 데모 fleet 을 저장본
하나로 세운 설비 DB(모든 공정 Cut-off 10일)다. 시드 공정 이름(`DEMO_*`)에 맞게 fleet 공정 셋을 바꿔
맞댄 공정을 세우고, 업무 「오늘」 은 질의(`today` — 시험 판 스위치 `CAPA_WEB_TODAY_QUERY`)로 시드
기간 안의 날에 못박는다(벽시계에 기대지 않게). 이 표본은 모자란 달이 서지 않아, 호기 줄 · 부족 칸은
합성 행으로 따로 묶는다.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pandas as pd
import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, shortening_view
from capa_simulation.api.host import create_host
from capa_simulation.persistence.equipment_cache import clear_equipment_repository
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository
from capa_simulation.services.equipment_samples import (
    sample_downtime_schedule,
    sample_equipment_baseline,
    sample_equipment_master,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import fp_core  # noqa: E402

VIEW = "/api/v1/views/required-shortening"
TODAY = date(2026, 3, 2)
DAY = f"today={TODAY.isoformat()}"
# 내장 합성 시드의 공정 이름에 맞춘 합성 fleet 공정(값은 모두 합성).
SEED_NAMES = {
    "Die Attach": "DEMO_Chip_Attach",
    "Final Test": "DEMO_Final_Test",
    "Burn-In": "DEMO_Wafer_Inspect",
}


def _cutoff(days: float, processes: list[str]) -> pd.DataFrame:
    return pd.DataFrame(
        {"공정": processes, "Cutoff일수": [days] * len(processes), "비고": [None] * len(processes)}
    )


def _master() -> pd.DataFrame:
    master = sample_equipment_master(anchor_date=TODAY)
    master["공정소분류"] = master["공정소분류"].map(lambda name: SEED_NAMES.get(name, name))
    return master


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    from capa_simulation.persistence.cache import get_scenario_repository

    monkeypatch.setenv(shortening_view.TODAY_QUERY_ENV, "1")
    folder = tmp_path / "db"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    repository = DuckDBEquipmentRepository(folder / "equipment_availability.duckdb")
    repository.initialize()
    master = _master()
    repository.save_snapshot(
        sample_equipment_baseline(), master, sample_downtime_schedule(anchor_date=TODAY)
    )
    repository.save_process_cutoff(_cutoff(10.0, sorted(set(master["공정소분류"]))))
    clear_equipment_repository()
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path / "www", data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_repository()


def _get(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _send(
    app: Any, method: str, target: str, body: dict[str, Any], tab: str | None = None
) -> tuple[int, dict[str, Any]]:
    headers = {"content-type": "application/json"}
    if tab is not None:
        headers["x-capa-tab"] = tab
    response = http(app, method, target, headers=headers, body=json.dumps(body).encode("utf-8"))
    return response.status, json.loads(response.body)


def _blocks(app: Any, query: str = "") -> dict[str, Any]:
    status, body = _get(app, f"{VIEW}?{DAY}{'&' + query if query else ''}")
    assert status == 200, body
    return dict(body["data"]["blocks"])


def _equipment() -> DuckDBEquipmentRepository:
    return DuckDBEquipmentRepository(settings.EQUIPMENT_DUCKDB_PATH)


# --------------------------------------------------------------------------- 보일 글
def _text(*parts: object) -> str:
    return fp_core.visible_text(" ".join(str(part) for part in parts if part not in (None, "")))


def _grid_text(months: list[str], first: str, rows: list[dict[str, Any]]) -> list[str]:
    words: list[str] = [first, *months]
    for row in rows:
        words.append(row["label"])
        for cell in row["cells"]:
            if cell is None:
                words.append("—")
            elif "chip" in cell and "num" not in cell:
                words.append("—" if cell["chip"] is None else cell["chip"]["text"])
                words.append(cell.get("name") or "")
            else:
                words.append(cell.get("num") or "")
                words.extend(cell.get("subs") or [])
    return words


def _card_text(card: dict[str, Any]) -> str:
    words: list[str] = [card["name"], card["cutoff"], card["badge"]["text"]]
    if card["highlight"]:
        words.append(card["highlight"])
    words.extend(_grid_text(card["months"], "", card["rows"]))
    units = card["units"]
    if units["empty"]:
        words.append(units["empty"])
    else:
        words.extend(label["text"] for label in units["axis"])
        for row in units["rows"]:
            dates = " → ".join(f"{word} {day}" for word, day in row["dates"])
            words.extend([row["name"], dates, row["result"]])
    return _text(*words)


@pytest.mark.parametrize("basis", ["Static", "설비 마스터"])
def test_the_drawn_values_say_what_the_panel_markup_says(host: Any, basis: str) -> None:
    from capa_simulation.components import required_shortening_panel as panel
    from capa_simulation.services.shortening_watch import unit_managers

    first = _blocks(host)["required_shortening/card.values"]
    every = json.dumps([item["value"] for item in first["processes"]])
    assert json.loads(every), "합성 표본에 맞댄 공정이 없다"
    # 목표 130% — 합성 시드에서 모자란 달 · 당길 호기 · 신규 호기가 서는 목표다.
    asked = {"processes": every, "level": "130", "basis": basis}
    blocks = _blocks(host, "&".join(f"{name}={quote(value)}" for name, value in asked.items()))
    opened = shortening_view.open_view({"today": TODAY.isoformat(), **asked})
    assert opened.plan is not None and opened.plan.processes
    level_plan = opened.plan.at(opened.level)
    scope = opened.scope
    short = panel._short_processes(level_plan)
    kpi = fp_core.visible_text(panel._kpi_markup(level_plan, scope, short))
    drawn = blocks["required_shortening/kpis"]["items"]
    assert _text(*[f"{item['label']} {item['value']}" for item in drawn]) == kpi

    thresholds = shortening_view._thresholds_of(opened)
    lob = blocks["required_shortening/lob"]
    markup = panel._lob_markup(
        list(opened.months),
        shortening_view._lob_rows(opened),
        level_plan,
        scope,
        thresholds,
        opened.labels,
    )
    assert _text(lob["title"], *_grid_text(lob["months"], "월", lob["rows"]), lob["error"]) == (
        fp_core.visible_text(markup)
    )

    cards = blocks["required_shortening/cards"]["items"]
    assert cards, "카드가 하나도 없다"
    managers = unit_managers(opened.plan.unit_master)
    others = panel.other_basis_dates(opened.plan)
    for card in cards:
        expected = panel._card_markup(
            card["process"],
            opened.labels.label(card["process"]),
            opened.plan.cutoff_days.get(card["process"], 0),
            level_plan,
            list(opened.months),
            opened.level,
            thresholds,
            opened.plan.today,
            managers=managers,
            other_dates=others,
            basis=opened.plan.basis,
        )
        assert _card_text(card) == fp_core.visible_text(expected), card["process"]
    # 오른쪽 차례 줄 값(D3-Q4 가) — 이 표본은 모자란 달이 서지 않아 카드마다 「충족」
    # (부족 갈래는 합성 호기 줄 시험이 본다).
    assert all(card["rail"] == "충족" for card in cards if card["badge"]["status"] == "secure")
    assert all(isinstance(card["rail"], str) and card["rail"] for card in cards)
    titles = {
        row["title"] for card in cards for row in card["units"]["rows"] if card["units"]["rows"]
    }
    assert all(title.split(" · ")[0] for title in titles)


def _units_frame() -> pd.DataFrame:
    """호기 줄 갈래 셋(당김 · 신규 추가N · Static 남는 호기)과 해를 넘는 날 · 모듈 · 빈 해소 월."""
    rows = [
        ("P", "DEMO-UNIT-001", "단축", date(2026, 6, 20), date(2026, 4, 2), 79, 1.5, "26.04", 1),
        (
            "P",
            "DEMO-UNIT-LONG-NAME-0002",
            "단축",
            date(2027, 2, 3),
            date(2026, 11, 30),
            65,
            2.0,
            "",
            2,
        ),
        ("P", "추가1", "신규", None, date(2026, 9, 15), None, 1.0, "26.09", 1),
        ("P", "DEMO-UNIT-003", "단축", None, date(2026, 7, 1), None, 1.0, "26.07", 1),
    ]
    frame = pd.DataFrame(
        rows,
        columns=[
            "공정",
            "호기",
            "구분",
            "기존 Qual",
            "목표 Qual",
            "단축일수",
            "늘어난 환산대수",
            "해소 기여 월",
            "모듈 수",
        ],
    )
    frame["단축일수"] = frame["단축일수"].astype("Int64")
    return frame


def test_the_rail_mark_is_the_longest_cut_then_new_count_then_spare_count_then_short() -> None:
    """오른쪽 차례 줄 값(D3-Q4 가) — 부족 카드는 그 호기 줄 「−N일」 가운데 가장 긴 값.

    당길 호기 없이 신규가 있으면 「신규 N대」, 남는 호기만이면 「남는 N대」, 호기 줄이 없으면
    「부족」, 부족하지 않으면 「충족」."""
    units = _units_frame()
    months = [202603 + offset for offset in range(10)]
    drawn = shortening_view.unit_rows(
        units,
        months,
        today=date(2026, 3, 2),
        short=True,
        managers={},
        other_dates={},
        basis="Static",
    )
    cuts = [
        int(row["result"].removeprefix("\u2212").removesuffix("일"))
        for row in drawn["rows"]
        if row["kind"] == "cut"
    ]
    assert shortening_view.rail_mark(units, short=True) == f"\u2212{max(cuts)}일" == "\u221279일"
    only_new = units.loc[units["구분"].eq("신규")]
    assert shortening_view.rail_mark(only_new, short=True) == "신규 1대"
    # 남는 호기(현재 일정 없음 — 카드 줄 「남는 호기」)만인 카드는 「부족」 이 아니라 그 수.
    spare = units.loc[units["구분"].ne("신규") & units["기존 Qual"].isna()]
    assert [row["result"] for row in drawn["rows"] if row["name"] in set(spare["호기"])] == [
        "남는 호기"
    ]
    assert shortening_view.rail_mark(spare, short=True) == "남는 1대"
    assert shortening_view.rail_mark(pd.concat([only_new, spare]), short=True) == "신규 1대"
    assert shortening_view.rail_mark(units.iloc[0:0], short=True) == "부족"
    assert shortening_view.rail_mark(units, short=False) == "충족"


@pytest.mark.parametrize("basis", ["Static", "설비 마스터"])
def test_unit_rows_say_what_the_panel_unit_markup_says(basis: str) -> None:
    from capa_simulation.components import required_shortening_panel as panel

    months = [202603 + offset for offset in range(10)]
    today = date(2026, 3, 2)
    managers = {"DEMO-UNIT-001": "DEMO 담당 A"}
    others = {"DEMO-UNIT-001": date(2026, 8, 1), "DEMO-UNIT-003": date(2028, 1, 1)}
    units = _units_frame()
    drawn = shortening_view.unit_rows(
        units, months, today=today, short=True, managers=managers, other_dates=others, basis=basis
    )
    words = [label["text"] for label in drawn["axis"]]
    for row in drawn["rows"]:
        words.extend([row["name"], " → ".join(f"{w} {d}" for w, d in row["dates"]), row["result"]])
    markup = panel._units_markup(
        units, months, today=today, short=True, managers=managers, other_dates=others, basis=basis
    )
    assert _text(*words) == fp_core.visible_text(markup)
    titles = [row["title"] for row in drawn["rows"]]
    import html as html_lib
    import re

    assert titles == [
        html_lib.unescape(found)
        for found in re.findall(r'class="shk-unit" title="([^"]*)"', markup)
    ]
    kinds = [row["kind"] for row in drawn["rows"]]
    assert kinds == ["cut", "cut", "new", "spare"]
    assert (
        drawn["rows"][0]["marks"]["other"] is not None and "other" not in drawn["rows"][3]["marks"]
    )
    empty = shortening_view.unit_rows(
        units.iloc[0:0], months, today=today, short=True, managers={}, other_dates={}, basis=basis
    )
    assert empty["empty"] == fp_core.visible_text(
        panel._units_markup(units.iloc[0:0], months, today=today, short=True)
    )


def test_card_cells_say_what_the_panel_card_table_says() -> None:
    from capa_simulation.components import required_shortening_panel as panel
    from capa_simulation.services.required_shortening import STATUS_EXPIRED, STATUS_SHORTENED
    from capa_simulation.services.securement_threshold import SecurementThresholds

    months = [202603, 202604, 202605, 202606]
    by_month = {
        202603: {
            "가용대수": 3.0,
            "단축후가용대수": 3.0,
            "소요대수": 2.5,
            "확보율": 1.2,
            "과부족": 0.25,
            "단축후과부족": 0.25,
            "상태": "충족",
        },
        202604: {
            "가용대수": 2.0,
            "단축후가용대수": 3.5,
            "소요대수": 3.1,
            "확보율": 0.645,
            "과부족": -1.41,
            "단축후과부족": 0.09,
            "상태": STATUS_SHORTENED,
        },
        202605: {
            "가용대수": 2.0,
            "단축후가용대수": 2.0,
            "소요대수": 3.3,
            "확보율": float("nan"),
            "과부족": -1.63,
            "단축후과부족": -1.63,
            "상태": STATUS_EXPIRED,
        },
    }
    thresholds = SecurementThresholds(1.1, 1.0)
    rows = shortening_view.card_table(by_month, months, 1.1, thresholds)
    words = _grid_text(["26.03", "26.04", "26.05", "26.06"], "", rows)
    markup = panel._card_table(by_month, months, 1.1, thresholds)
    assert _text(*words) == fp_core.visible_text(markup)


def test_the_first_view_seeds_the_shared_profile_and_query_values_win(host: Any) -> None:
    first = _blocks(host)
    values = first["required_shortening/card.values"]
    options = [item["value"] for item in values["monthOptions"]]
    ordered = [item["value"] for item in values["processes"]]
    chosen = ordered[:2]
    repository = _equipment()
    repository.save_shortening_filter_months(options[1], options[3], source="test")
    repository.save_shortening_filter_processes(chosen, visible=ordered, source="test")
    from capa_simulation.persistence.equipment_cache import clear_shortening_filter_cache

    clear_shortening_filter_cache()
    seeded = _blocks(host)["required_shortening/card.values"]
    assert (seeded["start"], seeded["end"]) == (options[1], options[3])
    assert seeded["selected"] == chosen
    asked = _blocks(
        host,
        f"start={options[0]}&end={options[2]}&processes=%5B%5D&level=120&basis="
        + quote("설비 마스터"),
    )
    values = asked["required_shortening/card.values"]
    assert (values["start"], values["end"], values["selected"]) == (options[0], options[2], [])
    assert values["basis"] == "설비 마스터"
    assert asked["required_shortening/level"]["text"] == "120%"
    status, body = _get(host, f"{VIEW}?{DAY}&level=400")
    assert status == 422 and "300%" in body["message"]


def test_the_equipment_scenario_condition_is_plain_text(host: Any) -> None:
    """조회 조건 패널의 설비 시나리오 값 칸은 평문이다 — 이름에 구두점(「(v1.2-A)」)이 있어도 새
    화면 줄(평글로 그림)에 사람 글 막음 역빗금이 실리지 않는다(지금 앱 칸 · 껍데기 줄과 같은 글)."""
    repository = _equipment()
    scenario = repository.list_equipment_scenarios()[0]
    name = f"{scenario.scenario_name} (v1.2-A)"
    repository.rename_equipment_scenario(
        scenario.equipment_scenario_id, name=name, expected_name=scenario.scenario_name
    )
    clear_equipment_repository()
    rows = _blocks(host)["required_shortening/conditions"]["rows"]
    value = next(row["value"] for row in rows if row["slug"] == "equipment_scenario")
    assert name in value and "\\" not in value, value


def test_the_baseline_refusal_names_the_assumption_scenario_as_typed(host: Any) -> None:
    """가정 설비 시나리오로 연 회차의 기준선 거절은 새 화면이 평글로 그린다(저장 단추 풍선 ·
    「이번 주 값 넣기」 풍선 · 저장 거절 글) — 이름의 구두점이 막음 역슬래시 없이 그대로다."""
    repository = _equipment()
    release = repository.latest_equipment_release()
    assert release is not None
    name = "가정 (v1.2-A) a_b"
    made = repository.clone_equipment_scenario(
        release.schedule_revision_id, name=name, created_by="DEMO"
    )
    clear_equipment_repository()
    pair = f"{made.equipment_scenario_id}:{made.latest_schedule_revision_id}"
    response = http(host, "GET", f"{VIEW}?{DAY}", headers={"x-capa-eq": pair})
    blocks = json.loads(response.body)["data"]["blocks"]
    save = blocks["required_shortening/save"]
    fill = blocks["required_shortening/cumulative"]["fill"]["help"]
    posted = http(
        host,
        "POST",
        f"/api/v1/shortening/baselines?{DAY}",
        headers={"content-type": "application/json", "x-capa-eq": pair},
        body=json.dumps({"name": "A", "token": save["token"]}).encode("utf-8"),
    )
    body = json.loads(posted.body)

    assert posted.status == 200 and body["data"]["result"] == "refused", body
    shown = [save["refusal"], fill, body["data"]["message"], body["alerts"][0]["full"]]
    for text in shown:
        assert f"「{name}」" in text and "\\" not in text, text


def test_a_baseline_freezes_the_plan_it_was_shown_and_refuses_a_changed_one(host: Any) -> None:
    from capa_simulation.persistence.equipment_cache import load_shortening_baselines

    token = _blocks(host)["required_shortening/save"]["token"]
    assert token == _blocks(host)["required_shortening/save"]["token"], "지문이 같은 입력에 흔들림"
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    # 화면을 그린 뒤 남이 Cut-off 를 고쳤다 — 그 화면의 지문으로는 얼리지 않는다.
    _equipment().save_process_cutoff(_cutoff(20.0, sorted(set(_master()["공정소분류"]))))
    clear_equipment_repository()
    status, body = _send(
        host, "POST", f"/api/v1/shortening/baselines?{DAY}", {"name": "A", "token": token}
    )
    assert status == 409 and body["error"] == "plan_changed"
    assert body["alerts"][0]["code"] == "FL-03"
    assert load_shortening_baselines(database) == ()
    fresh = _blocks(host)["required_shortening/save"]["token"]
    assert fresh != token
    status, body = _send(
        host,
        "POST",
        f"/api/v1/shortening/baselines?{DAY}",
        {"name": "A", "savedBy": "DEMO", "token": fresh},
    )
    assert status == 200 and body["data"]["result"] == "saved", body
    assert body["alerts"][0]["code"] == "FL-01"
    listed = load_shortening_baselines(database)
    assert [summary.name for summary in listed] == ["A"]
    from capa_simulation.persistence.equipment_cache import load_shortening_baseline

    # 얼린 것은 다시 세운(= 화면이 받은 지문의) 계획 — 오늘 · 조회 달 · 기준 · 출처가 그 계획 것.
    # 이 시드 표본은 모자란 달이 없어 호기 표가 비므로, 호기 표 칸마다 같은지는 풍부한 합성 표본에서
    # 따로 본다(worklog probe_freeze.py — 다섯 목표 8 · 12 · 21 · 46 · 150행 같음).
    saved = load_shortening_baseline(database, listed[0].baseline_id).summary
    opened = shortening_view.open_view({"today": TODAY.isoformat()})
    assert opened.source is not None
    assert saved.plan_today == opened.plan.today == TODAY
    assert (saved.start_month, saved.end_month) == (opened.months[0], opened.months[-1])
    assert saved.schedule_basis == opened.plan.basis
    assert saved.scenario_content_token == opened.source.content_token
    assert saved.saved_by == "DEMO"
    status, body = _send(
        host, "POST", f"/api/v1/shortening/baselines?{DAY}", {"name": "A", "token": fresh}
    )
    # 업무 규칙 거절은 4xx 가 아니라 200 답의 refusal 칸(생산 계획과 같은 꼴) — 결과 알림은 FL-03.
    assert status == 200 and body["data"]["refusal"]["code"] == "name_taken"
    assert body["data"]["refusal"]["text"].startswith("기준선을 저장하지 않았습니다 — ")
    assert "error" not in body and body["alerts"][0]["code"] == "FL-03"
    assert [summary.name for summary in load_shortening_baselines(database)] == ["A"]
    baseline_id = listed[0].baseline_id
    status, body = _send(
        host, "DELETE", f"/api/v1/shortening/baselines/{baseline_id}", {}
    )  # 확인 없음
    assert status == 200 and body["data"]["refusal"]["code"] == "confirm"
    assert body["data"]["result"] == "refused"
    status, body = _send(
        host, "DELETE", f"/api/v1/shortening/baselines/{baseline_id}", {"confirm": True}
    )
    assert status == 200 and body["data"]["result"] == "deleted"
    assert load_shortening_baselines(database) == ()


def test_a_second_baseline_save_with_the_same_body_gets_the_first_answer(host: Any) -> None:
    """화면은 누름마다 새 요청을 보낸다 — 같은 질의 · 본문의 둘째 기준선 저장은 쓰지 않고 첫 성공
    답을 받는다(같은 본문 거름 — 장부 `SAME_BODY`, 지금 앱 `write_once` 의 입력 지문 몫). 이름이
    다르면 따로 선다."""
    from capa_simulation.persistence.equipment_cache import load_shortening_baselines

    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    token = _blocks(host)["required_shortening/save"]["token"]
    target = f"/api/v1/shortening/baselines?{DAY}"
    status, first = _send(host, "POST", target, {"name": "B", "token": token})
    assert status == 200 and first["data"]["result"] == "saved", first
    status, again = _send(host, "POST", target, {"name": "B", "token": token})
    assert status == 200 and again == first, again
    status, other = _send(host, "POST", target, {"name": "C", "token": token})
    assert status == 200 and other["data"]["result"] == "saved", other
    assert sorted(summary.name for summary in load_shortening_baselines(database)) == ["B", "C"]


def test_a_baseline_body_over_the_limit_is_refused_without_a_write(host: Any) -> None:
    """기준선 창구의 본문은 상한(`shortening_writes.BODY_LIMIT`)까지다 — 올바른 계획 지문 · 이름에
    버리는 칸을 더해 상한을 넘긴 본문은 풀지 않고 413 이고 쓰지 않는다. 잇달아 다시 보내도 같다(같은
    본문 거름을 건너뛴 본문이 처리기에서 쓰이는 길이 없다)."""
    from capa_simulation.api import shortening_writes
    from capa_simulation.persistence.equipment_cache import load_shortening_baselines

    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    token = _blocks(host)["required_shortening/save"]["token"]
    target = f"/api/v1/shortening/baselines?{DAY}"
    payload = {"name": "큰 본문", "token": token, "pad": "x" * shortening_writes.BODY_LIMIT}
    for _press in range(2):
        status, body = _send(host, "POST", target, payload, tab="bigtab")
        assert status == 413 and body["error"] == "too_large", body
    names = [summary.name for summary in load_shortening_baselines(database)]
    assert "큰 본문" not in names, names


def test_a_baseline_saved_again_after_its_tab_deleted_it_is_written_again(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """기준선 저장 → 지우기 → 창 안 같은 본문 저장은 다시 쓴다 — 같은 탭의 지우기(덧붙인 것을
    없애는 쓰기)가 그 탭의 같은 본문 칸을 비운다(지금 앱은 저장 뒤 폼 세대를 올려 그 뒤 누름은 새로
    쓴다). 첫 「저장했습니다」 답만 다시 받고 기준선은 없는 일이 없다."""
    from capa_simulation.api import write_gate
    from capa_simulation.persistence.equipment_cache import load_shortening_baselines

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    token = _blocks(host)["required_shortening/save"]["token"]
    target = f"/api/v1/shortening/baselines?{DAY}"
    payload = {"name": "지운 뒤 다시", "token": token}
    status, first = _send(host, "POST", target, payload, tab="basetab")
    assert status == 200 and first["data"]["result"] == "saved", first
    gone = first["data"]["baseline"]["id"]
    status, body = _send(
        host, "DELETE", f"/api/v1/shortening/baselines/{gone}", {"confirm": True}, tab="basetab"
    )
    assert status == 200 and body["data"]["result"] == "deleted", body
    status, again = _send(host, "POST", target, payload, tab="basetab")
    assert status == 200 and again["data"]["result"] == "saved", again
    assert again["data"]["baseline"]["id"] != gone
    names = [summary.name for summary in load_shortening_baselines(database)]
    assert names.count("지운 뒤 다시") == 1, names


def test_another_baseline_saved_between_two_presses_keeps_the_first_answer(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """기준선 저장 → 같은 탭의 다른 기준선 저장 → 창 안 같은 본문 저장은 첫 답 그대로다 — 다른
    저장은 덧붙인 기준선을 없애거나 바꾸지 않아 그 탭의 같은 본문 칸을 비우지 않는다(방금 한 저장
    뒤에 「이미 있는 이름」 거절을 보지 않는다). 다른 탭의 지우기도 그 칸을 비우지 않는다."""
    from capa_simulation.api import write_gate
    from capa_simulation.persistence.equipment_cache import load_shortening_baselines

    monkeypatch.setattr(write_gate.SAME_BODY, "keep_seconds", 60.0)
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    token = _blocks(host)["required_shortening/save"]["token"]
    target = f"/api/v1/shortening/baselines?{DAY}"
    payload = {"name": "사이 저장 앞", "token": token}
    status, first = _send(host, "POST", target, payload, tab="keeptab")
    assert status == 200 and first["data"]["result"] == "saved", first
    between = {"name": "사이 저장", "token": token}
    status, other = _send(host, "POST", target, between, tab="keeptab")
    assert status == 200 and other["data"]["result"] == "saved", other
    status, again = _send(host, "POST", target, payload, tab="keeptab")
    assert status == 200 and again == first, again
    gone = other["data"]["baseline"]["id"]
    status, body = _send(
        host, "DELETE", f"/api/v1/shortening/baselines/{gone}", {"confirm": True}, tab="othertab"
    )
    assert status == 200 and body["data"]["result"] == "deleted", body
    status, again = _send(host, "POST", target, payload, tab="keeptab")
    assert status == 200 and again == first, again
    names = [summary.name for summary in load_shortening_baselines(database)]
    assert names.count("사이 저장 앞") == 1 and "사이 저장" not in names, names


def test_records_and_the_goal_check_what_was_seen(host: Any) -> None:
    from capa_simulation.persistence.equipment_cache import (
        load_shortening_progress_log,
        load_shortening_progress_snapshots,
    )

    cumulative = _blocks(host)["required_shortening/cumulative"]
    week, fill = cumulative["thisWeek"], cumulative["fill"]
    assert not fill["locked"] and fill["token"], fill
    target = f"/api/v1/shortening/cumulative/weeks/{week}?{DAY}"
    status, body = _send(host, "PUT", target, {"days": 5, "expectedDays": None, "fill": "stale"})
    assert status == 409 and body["error"] == "plan_changed"
    status, body = _send(
        host, "PUT", target, {"days": fill["days"], "expectedDays": None, "fill": fill["token"]}
    )
    assert status == 200 and body["data"]["result"] == "saved", body
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    log = load_shortening_progress_log(database)
    assert [(entry.week.label, entry.days) for entry in log.entries] == [(week, fill["days"])]
    assert len(load_shortening_progress_snapshots(database)) == 1
    status, body = _send(host, "PUT", target, {"days": fill["days"], "expectedDays": fill["days"]})
    assert status == 200 and body["data"]["result"] == "unchanged"
    status, body = _send(host, "PUT", target, {"days": 1, "expectedDays": None})
    assert status == 409 and body["error"] == "conflict"
    status, body = _send(host, "DELETE", target, {"expectedDays": fill["days"]})
    assert status == 200 and body["data"]["result"] == "deleted"
    goal = cumulative["goalWeeks"][-1]
    status, body = _send(
        host,
        "PUT",
        "/api/v1/shortening/cumulative/goal",
        {"goal": {"days": 10, "week": goal}, "expectedVersion": 0},
    )
    assert status == 200 and body["data"]["version"] == 1
    status, body = _send(
        host,
        "PUT",
        "/api/v1/shortening/cumulative/goal",
        {"goal": {"days": 9, "week": goal}, "expectedVersion": 0},
    )
    assert status == 409 and body["error"] == "conflict"
    strip = _blocks(host)["required_shortening/cumulative"]["strip"]
    assert strip["goal"]["target"] == f"최종 목표 10일({goal})"


def test_writes_stop_at_the_grade_wall(host: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.audit import recorder
    from capa_simulation.auth import grades
    from capa_simulation.persistence.equipment_cache import load_shortening_progress_log

    events: list[str] = []
    monkeypatch.setattr(recorder, "record", lambda ev, **_kw: events.append(ev))
    token = _blocks(host)["required_shortening/save"]["token"]
    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))
    status, body = _send(
        host, "POST", f"/api/v1/shortening/baselines?{DAY}", {"name": "B", "token": token}
    )
    assert status == 403 and body["error"] == "grade"
    # 거절 글은 지금 refusal_text 꼴(「실무자부터 기준선을 남기거나 지울 수 있습니다」).
    assert body["message"] == grades.refusal_text("shortening.baseline")
    week = _blocks(host)["required_shortening/cumulative"]["thisWeek"]
    status, _body = _send(
        host, "PUT", f"/api/v1/shortening/cumulative/weeks/{week}?{DAY}", {"days": 3}
    )
    assert status == 403
    # 창구 앞 거절도 거절 한 번 = 감사 한 줄(D6).
    assert events == ["authz_fail_grade", "authz_fail_grade"]
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    assert load_shortening_progress_log(database).entries == ()
    viewer = _blocks(host)
    assert viewer["required_shortening/baselines"]["canSave"] is False
    assert viewer["required_shortening/cumulative"]["canLog"] is False


def test_the_download_route_serves_the_fingerprinted_bytes(host: Any) -> None:
    import base64

    status, body = _get(host, f"{VIEW}/files?{DAY}")
    assert status == 200
    files = body["data"]["blocks"]
    # 「진척 비교 CSV」 는 기준선을 고른 질의에만 선다(`test_web_shortening_tools`).
    plain = {
        key: name
        for key, name in shortening_view.FILE_BLOCKS.items()
        if key != shortening_view.PROGRESS_CSV
    }
    assert set(files) == set(plain.values())
    for key, name in plain.items():
        response = http(host, "GET", f"{VIEW}/files/{key}?{DAY}")
        assert response.status == 200
        assert response.body == base64.b64decode(files[name]["base64"]), key
    assert http(host, "GET", f"{VIEW}/files/nope?{DAY}").status == 404


def test_a_goal_write_without_the_seen_version_is_refused(host: Any) -> None:
    """D7 — 누적 진척 최종 목표 쓰기는 화면이 본 version(`expectedVersion`)을 서버가 요구한다.
    빠지면 「대조 없음」 으로 쓰지 않고(빈 본문이 목표를 지우던 길) 409 seen_missing 으로 거절한다
    (지금 화면은 늘 expected_version 을 넘긴다 — 나중 저장 거절 R4 를 서버가 지킴)."""
    from capa_simulation.components.write_guard import SEEN_MISSING_MESSAGE
    from capa_simulation.persistence.equipment_cache import load_shortening_progress_log

    target = "/api/v1/shortening/cumulative/goal"
    for body in ({}, {"goal": None}, {"goal": None, "expectedVersion": None}):
        status, answer = _send(host, "PUT", target, body)
        assert (status, answer["error"]) == (409, "seen_missing"), answer
        assert answer["message"] == SEEN_MISSING_MESSAGE
    status, answer = _send(host, "PUT", target, {"goal": None, "expectedVersion": "1"})
    assert (status, answer["error"]) == (422, "bad_expected"), answer
    database = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    assert load_shortening_progress_log(database).goal.version == 0


def test_a_calculation_stop_keeps_the_basis_switch_and_raises_the_mark_first(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산이 멈춘 회차 — 지금 화면은 카드 맨 위 「현재 일정 기준」 전환을 `_prepare` 앞에서 그려
    멈춘 회차에도 같은 자리에 서고(그 밑 「공정 없음」 표지 한 줄), 본문 머리 마크 칸의 RS-01 은
    상태 알림(SB-19 · SB-20 · RS-02 …)보다 앞이다. 기준 값 글은 마크 곁에 선다."""
    from capa_simulation.services import simulation_cache
    from capa_simulation.services.static_qual_schedule import BASES
    from capa_simulation.sidebar_status import NO_PROCESS_MARK

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 계산 오류")

    monkeypatch.setattr(simulation_cache, "check_scenario_capacity", broken)
    blocks = _blocks(host)
    card = blocks["required_shortening/card.values"]
    assert card["mark"]["text"] == NO_PROCESS_MARK
    assert card["bases"] == list(BASES) and card["basis"] in BASES and card["basisHelp"]
    codes = [note["code"] for note in blocks["required_shortening/alerts"]["items"]]
    assert codes[0] == "RS-01" and codes.count("RS-01") == 1
    assert " · 오늘 " in blocks["required_shortening/stop"]["basis"]


def test_a_missing_official_release_is_one_grey_line_and_sc01_like_the_page(host: Any) -> None:
    """공식버전 표지가 없는 저장소(시나리오는 있음) — 지금 화면은 활성 시나리오를 못 열어 그 예외
    글로 `_render_stop` → `render_data_error` 를 부르고, 그 글이 빈 상태라 마크 대신 회색
    「공식버전 없음」 한 줄 · 상태 알림 SC-01 이다(RS-01 사건 아님). 새 서버도 같은 자리 · 같은
    알림(반박 F1 (2))."""
    import duckdb

    from capa_simulation.page_bootstrap import MISSING_OFFICIAL_CODE

    _blocks(host)
    connection = duckdb.connect(str(settings.DUCKDB_PATH))
    connection.execute("DELETE FROM app_meta.official_release")
    connection.execute("CHECKPOINT")
    connection.close()
    # 30초 칸만 비운다 — 부트스트랩 표지까지 비우면 하나뿐인 내장 시드를 다시 발행한다.
    calc_entry._RECHECK.forget()
    blocks = _blocks(host)
    stop = blocks["required_shortening/stop"]
    assert stop["mark"] is None and stop["next"] is None
    assert stop["line"] == "공식버전 없음"
    assert " · 오늘 " in stop["basis"]
    codes = [note["code"] for note in blocks["required_shortening/alerts"]["items"]]
    assert MISSING_OFFICIAL_CODE in codes and "RS-01" not in codes


def test_an_unreadable_progress_log_drops_the_report_and_raises_rs01_first(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """누적 진척 기록부터 못 읽으면 — 지금 화면은 띠 자리에 데이터 Error 마크 + 사건 `RS-01`(띠가
    본문 맨 위라 다른 알림보다 앞)이고 「내려받기 ▾」 에 「진척 보고」 가 없다(`_report_file` 이
    None — CSV 셋은 그대로). 새 서버도 같은 메뉴 · 같은 알림(10차 _shared 224 두 앱 장면 nolog)."""
    import duckdb

    from capa_simulation.persistence import equipment_cache

    assert shortening_view.REPORT_XLSX in [
        item["key"] for item in _blocks(host)["required_shortening/downloads"]["items"]
    ]

    def broken(_path: str) -> object:
        raise duckdb.Error("DEMO 기록 읽기 실패")

    monkeypatch.setattr(equipment_cache, "load_shortening_progress_log", broken)
    blocks = _blocks(host)
    assert blocks["required_shortening/cumulative"]["error"].startswith(
        "누적 진척 기록을 읽지 못했습니다."
    )
    keys = [item["key"] for item in blocks["required_shortening/downloads"]["items"]]
    assert shortening_view.REPORT_XLSX not in keys and len(keys) == 3
    notes = blocks["required_shortening/alerts"]["items"]
    assert notes[0]["code"] == "RS-01"
    assert notes[0]["short"].startswith(shortening_view.CUMULATIVE_UNREAD_BRIEF)
    assert "DEMO 기록 읽기 실패" in notes[0]["full"]
    assert [note["code"] for note in notes].count("RS-01") == 1


def test_board_tables_take_the_page_dataframe_default_height() -> None:
    """보드 · 기한 임박 · 이행 지연 표 높이는 지금 st.dataframe 기본(height 를 주지 않음 — 열
    줄까지는 내용 높이, 넘으면 350px 표 안 스크롤 · 두 앱 장면 w12-screens-misc board 의 지금
    앱 잰 값)이다."""
    ten = pd.DataFrame({"공정": [f"P{i}" for i in range(10)]})
    twelve = pd.DataFrame({"공정": [f"P{i}" for i in range(12)]})
    assert shortening_view.table_payload(ten)["height"] == "content"
    assert shortening_view.table_payload(twelve)["height"] == 350
    source = (ROOT / "src/capa_simulation/components/shortening_board.py").read_text(
        encoding="utf-8"
    )
    for anchor in ("key=key,", "key=_IMMINENT_TABLE_KEY,", "key=_DELAYED_TABLE_KEY"):
        start = source.rindex("st.dataframe(", 0, source.index(anchor))
        assert "height=" not in source[start : source.index(anchor)], anchor
