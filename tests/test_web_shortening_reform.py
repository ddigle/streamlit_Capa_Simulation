# Purpose: 개편 1차 필요 단축 일정 창구 — 모두의 기본 저장 · 카드 표지 · 이번 주 띠 · 그림 거절 글.

"""개편 1차(12-07 보드 답) 필요 단축 일정 창구 몫(`api/shortening_view.py` ·
`api/shortening_writes.py`).

- **grid-20 shared-default (가)** — 고른 기간 · 공정은 그 사람 화면 값에만 걸고(창구 쓰기
  없음), 모두의 기본은 조건 카드 「모두의 기본으로 저장」(관리자부터)이 보인 기간 · 공정을 함께
  쓴다. 창구 · 등급은 그대로이고 부르는 때만 바뀐다. 결과는 지금 저장 단추처럼 사건 알림(FL) 한 줄.
- **F14 stale-texts (가)** — 호기 없는 설비 DB 의 카드 「조회할 호기 없음」 풍선은 「샘플
  데이터」 스위치 구절을 뺀 새 글(지금 앱 글은 그대로).
- **주차별 그림 거절 글** — 기록을 못 읽으면 지금 띠와 같은 감싸개 글, 날 원문은 서버 로그로만.

기존 창구 시험(`test_web_required_shortening`)의 표본 · 도우미를 그대로 쓴다(합성 DEMO fleet).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from test_web_required_shortening import (
    DAY,
    VIEW,
    _blocks,
    _equipment,
    _get,
    _send,
)
from test_web_required_shortening import host as shortening_host  # noqa: F401 — 준비(host)

from capa_simulation import settings
from capa_simulation.api import calc_entry, shortening_view, shortening_writes
from capa_simulation.api.host import create_host
from capa_simulation.persistence.equipment_cache import (
    clear_equipment_repository,
    clear_shortening_filter_cache,
)
from capa_simulation.persistence.equipment_repository import DuckDBEquipmentRepository

PROFILE = "/api/v1/shortening/filter-profile"
UPEH_GROUP = "**이 세션만** · UPEH 가정"


@pytest.fixture
def host(shortening_host: Any) -> Any:  # noqa: F811 — 들인 픽스처
    """기존 창구 시험의 표본 그대로(합성 DEMO fleet · Cut-off 10일 · 시험 판 오늘 스위치)."""
    return shortening_host


def _viewer(monkeypatch: pytest.MonkeyPatch) -> None:
    from capa_simulation.auth import grades

    monkeypatch.setattr(grades, "caller", lambda: grades.Caller(grades.VIEWER))


def _profile() -> Any:
    clear_shortening_filter_cache()
    return _equipment().load_shortening_filter_profile()


def _put(app: Any, body: dict[str, Any], query: str = "") -> tuple[int, dict[str, Any]]:
    return _send(app, "PUT", f"{PROFILE}?{DAY}{'&' + query if query else ''}", body)


# --------------------------------------------------------------------------- grid-20 카드
def test_the_shared_group_says_picks_stay_on_this_screen_and_ends_with_the_save_button(
    host: Any,
) -> None:
    from capa_simulation.components.required_shortening_panel import SHARED_FILTER_HELP

    blocks = _blocks(host)
    values = blocks["required_shortening/card.values"]
    assert values["sharedHelp"] == shortening_view.SHARED_DEFAULT_HELP
    assert values["sharedHelp"] != SHARED_FILTER_HELP
    assert "바꾸면 모든 사용자" not in values["sharedHelp"]
    assert "모두의 기본으로 저장" in values["sharedHelp"]
    assert values["canShare"] is True
    assert values["shareLabel"] == "모두의 기본으로 저장"
    items = blocks["required_shortening/card.conditions"]["items"]
    # 화면 차례 — 공용 설정 표지 · (고를 수 없는 공정 줄) · 저장 단추 · UPEH 가정 묶음.
    assert items.index("공용 설정") < items.index("모두의 기본으로 저장") < items.index(UPEH_GROUP)
    assert SHARED_FILTER_HELP == "기간 · 공정을 바꾸면 모든 사용자의 기본 조회 조건이 됩니다."


def test_a_lower_grade_gets_no_save_button(host: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    _blocks(host)  # 첫 요청이 시드 시나리오를 세운다(편집자부터)
    _viewer(monkeypatch)
    blocks = _blocks(host)
    assert blocks["required_shortening/card.values"]["canShare"] is False
    assert "모두의 기본으로 저장" not in blocks["required_shortening/card.conditions"]["items"]


# --------------------------------------------------------------------------- grid-20 쓰기
def test_a_picked_period_does_not_become_the_default_until_the_button_saves_it(host: Any) -> None:
    first = _blocks(host)["required_shortening/card.values"]
    options = [item["value"] for item in first["monthOptions"]]
    ordered = [item["value"] for item in first["processes"]]
    before = _profile()
    # 관리자가 기간 · 공정을 고른 화면(질의) — 그 화면만 바뀌고 공용 조회 조건은 그대로.
    picked = _blocks(
        host, f"start={options[1]}&end={options[2]}&processes=%5B%22{ordered[0]}%22%5D"
    )["required_shortening/card.values"]
    assert (picked["start"], picked["end"], picked["selected"]) == (
        options[1],
        options[2],
        [ordered[0]],
    )
    assert _profile() == before
    # 다른 사람의 새 세션(질의 없음)은 옛 기본으로 연다.
    fresh = _blocks(host)["required_shortening/card.values"]
    assert (fresh["start"], fresh["end"], fresh["selected"]) == (
        first["start"],
        first["end"],
        first["selected"],
    )

    query = f"start={options[1]}&end={options[2]}&processes=%5B%22{ordered[0]}%22%5D"
    status, body = _put(
        host, {"start": options[1], "end": options[2], "processes": [ordered[0]]}, query
    )
    assert status == 200, body
    assert body["data"]["result"] == "saved"
    assert body["data"]["message"].startswith("모두의 기본 조회 조건을 저장했습니다 — ")
    assert body["data"]["message"].endswith(" · 공정 1개.")
    (note,) = body["alerts"]
    assert (note["code"], note["kind"]) == ("FL-01", "event")
    assert note["href"] == "required_shortening"
    saved = _profile()
    assert (saved.start_month, saved.end_month, saved.processes) == (
        options[1],
        options[2],
        (ordered[0],),
    )
    # 이제 새 세션도 그 기간 · 공정으로 연다.
    seeded = _blocks(host)["required_shortening/card.values"]
    assert (seeded["start"], seeded["end"], seeded["selected"]) == (
        options[1],
        options[2],
        [ordered[0]],
    )
    # 같은 값을 다시 누르면 쓰지 않고 알림 한 줄(info).
    status, body = _put(
        host, {"start": options[1], "end": options[2], "processes": [ordered[0]]}, query
    )
    assert status == 200 and body["data"]["result"] == "unchanged"
    assert body["data"]["message"] == "바뀐 것이 없습니다 — 모두의 기본 조회 조건이 그대로입니다."
    assert [note["code"] for note in body["alerts"]] == ["FL-02"]
    assert _profile().version == saved.version


def test_an_emptied_process_board_saves_every_short_process(host: Any) -> None:
    first = _blocks(host)["required_shortening/card.values"]
    status, body = _put(host, {"start": first["start"], "end": first["end"], "processes": []})
    assert status == 200, body
    assert _profile().processes == ()
    # 처음 판(기간을 저장한 적 없음)이라 기간이 써진다 — 공정은 빈 목록 그대로.
    assert body["data"]["result"] == "saved" and body["data"]["message"].endswith(" · 공정 전체.")


def test_a_choice_no_longer_offered_writes_nothing(host: Any) -> None:
    first = _blocks(host)["required_shortening/card.values"]
    ordered = [item["value"] for item in first["processes"]]
    before = _profile()
    for body in (
        {"start": 190001, "end": first["end"], "processes": ordered[:1]},
        {"start": first["start"], "end": first["end"], "processes": ["DEMO_GONE"]},
        {"start": first["start"], "end": first["end"], "processes": "DEMO_A"},
    ):
        status, answer = _put(host, body)
        assert (status, answer["error"]) == (409, "filter_changed"), answer
        assert answer["message"] == shortening_writes.DEFAULT_CHANGED
        assert [note["code"] for note in answer["alerts"]] == ["FL-03"]
    assert _profile() == before


def test_a_press_with_the_previous_card_values_writes_nothing(host: Any) -> None:
    """보인 값 = 저장 값 — 고른 뒤 새 카드가 오기 전에 누른 몸(앞 카드 기간)은 같은 질의로 다시 연
    카드와 달라 409 로 거절하고 아무것도 쓰지 않는다."""
    first = _blocks(host)["required_shortening/card.values"]
    options = [item["value"] for item in first["monthOptions"]]
    before = _profile()
    picked = f"start={options[1]}&end={first['end']}"
    status, answer = _put(
        host, {"start": first["start"], "end": first["end"], "processes": first["selected"]}, picked
    )
    assert (status, answer["error"]) == (409, "filter_changed"), answer
    assert _profile() == before
    status, answer = _put(
        host, {"start": options[1], "end": first["end"], "processes": first["selected"]}, picked
    )
    assert status == 200 and answer["data"]["result"] == "saved", answer


def test_a_lower_grade_press_writes_nothing(host: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    first = _blocks(host)["required_shortening/card.values"]
    options = [item["value"] for item in first["monthOptions"]]
    before = _profile()
    _viewer(monkeypatch)
    status, body = _put(host, {"start": options[0], "end": options[1], "processes": []})
    assert status == 200 and body["data"]["result"] == "skipped" and body["alerts"] == []
    assert _profile() == before


def test_the_single_field_bodies_still_write_quietly(host: Any) -> None:
    """옛 몸(기간 하나 · 공정 하나)은 그대로 받는다 — 새 화면은 부르지 않지만 창구 꼴은
    지금과 같다."""
    first = _blocks(host)["required_shortening/card.values"]
    options = [item["value"] for item in first["monthOptions"]]
    status, body = _put(host, {"start": options[0], "end": options[1]})
    assert status == 200 and body["data"]["result"] == "saved" and body["alerts"] == []
    assert (_profile().start_month, _profile().end_month) == (options[0], options[1])


def test_saving_an_empty_board_keeps_stored_processes_this_scenario_cannot_offer(
    host: Any,
) -> None:
    """리드 답(L21 D7 — 붙든 거동을 뒤집음): 공용 설정 공정이 모두 이 시나리오에 없어(「고를
    수 없는 공용 설정 공정 n개」) 판이 빈 채 「모두의 기본으로 저장」 을 누르면, 이 화면이 공정을
    고르지 않았으므로(화면 값 질의에 공정 없음) 공정 몫은 쓰지 않는다 — 빈 판 저장으로 공용 설정
    공정이 지워지지 않는다(기간은 쓴다)."""
    first = _blocks(host)["required_shortening/card.values"]
    ordered = [item["value"] for item in first["processes"]]
    _equipment().save_shortening_filter_processes(["DEMO_GONE"], visible=ordered, source="test")
    clear_shortening_filter_cache()
    seeded = _blocks(host)["required_shortening/card.values"]
    assert seeded["selected"] == [] and seeded["absent"] is not None
    status, body = _put(host, {"start": seeded["start"], "end": seeded["end"], "processes": []})
    assert status == 200 and body["data"]["result"] == "saved", body
    assert _profile().processes == ("DEMO_GONE",)


# --------------------------------------------------------------------------- F14 카드 표지
@pytest.fixture
def empty_host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """호기 없는 설비 DB(초기화만) — 지금 화면 「샘플 데이터」 끈 모습과 같은 회차."""
    from capa_simulation.persistence.cache import get_scenario_repository

    monkeypatch.setenv(shortening_view.TODAY_QUERY_ENV, "1")
    folder = tmp_path / "db"
    folder.mkdir()
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    DuckDBEquipmentRepository(folder / "equipment_availability.duckdb").initialize()
    clear_equipment_repository()
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path / "www", data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()
    clear_equipment_repository()


def test_the_no_units_mark_help_no_longer_points_at_the_sample_switch(empty_host: Any) -> None:
    from capa_simulation.components.sample_data import NO_UNITS_HELP, NO_UNITS_MARK

    status, body = _get(empty_host, f"{VIEW}?{DAY}")
    assert status == 200, body
    blocks = body["data"]["blocks"]
    mark = blocks["required_shortening/card.values"]["mark"]
    assert mark == {"text": NO_UNITS_MARK, "help": shortening_view.NO_UNITS_HELP}
    assert "샘플 데이터" not in mark["help"] and "스위치" not in mark["help"]
    assert mark["help"] == (
        "가용설비 현황 「설비 마스터」 탭에서 호기를 입력하면 화면을 살펴볼 수 있습니다."
    )
    # 지금 앱 글은 그대로(지금 앱 시험 test_required_shortening_tab 이 붙듦).
    assert "「샘플 데이터」 스위치" in NO_UNITS_HELP
    # 카드 지문 글(card.conditions)은 표지만 — 풍선 글은 싣지 않는다(등록표 밖).
    assert blocks["required_shortening/card.conditions"]["items"] == [
        shortening_view.CARD_LABEL,
        NO_UNITS_MARK,
    ]


# --------------------------------------------------------------------------- views-26 이번 주 띠
WEEKLY = f"{VIEW}/weekly"


def _log_weeks(goal: tuple[int, int] | None = None) -> list[Any]:
    """합성 기록 넷(26-W08 ~ W11: 826 · 838 · 815 · 803일)과 고른 최종 목표."""
    from capa_simulation.persistence.equipment_cache import clear_shortening_progress_cache
    from capa_simulation.services.shortening_progress_log import ProgressGoal, ProgressWeek

    repository = _equipment()
    weeks = [ProgressWeek(2026, week) for week in (8, 9, 10, 11)]
    for week, days in zip(weeks, (826, 838, 815, 803), strict=True):
        repository.save_shortening_progress_entry(week, days, expected_days=None)
    if goal is not None:
        repository.save_shortening_progress_goal(
            ProgressGoal(goal[0], ProgressWeek(2026, goal[1])), expected_version=0
        )
    clear_shortening_progress_cache()
    return weeks


def _weekly(app: Any, today: str, theme: str = "light") -> dict[str, Any]:
    status, body = _get(app, f"{WEEKLY}?theme={theme}&today={today}")
    assert status == 200, body
    return dict(body["data"]["blocks"]["required_shortening/weekly"])


def _plain_weekly(theme: str = "light") -> dict[str, Any]:
    """같은 입력의 지금 앱 그림(`weekly_figure`) — 띠 없이."""
    from capa_simulation.api import figures
    from capa_simulation.components.plotly_layout import hover_chart_config
    from capa_simulation.components.shortening_cumulative import weekly_figure
    from capa_simulation.persistence.equipment_cache import load_shortening_progress_log

    log = load_shortening_progress_log(str(settings.EQUIPMENT_DUCKDB_PATH.resolve()))
    payload: dict[str, Any] = figures.build_in_mode(
        theme,  # type: ignore[arg-type]
        lambda: figures.figure_payload(
            weekly_figure(log, {}, label=str),
            mode=theme,  # type: ignore[arg-type]
            config=hover_chart_config(),
        ),
    )
    return payload


def _bands(payload: dict[str, Any]) -> list[dict[str, Any]]:
    return [shape for shape in payload["layout"].get("shapes", []) if shape.get("type") == "rect"]


def _words(payload: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        item
        for item in payload["layout"].get("annotations", [])
        if item.get("text") == shortening_view.WEEK_BAND_TEXT
    ]


def test_only_this_weeks_slot_gets_the_in_progress_band_and_the_traces_stay(host: Any) -> None:
    from capa_simulation.design import theme, tokens

    _blocks(host)
    _log_weeks()
    drawn = _weekly(host, "2026-03-04")  # 26-W10 — 축 자리 2(W08 · W09 · W10 · W11)
    plain = _plain_weekly()
    # 지금 앱 그림의 trace 는 그대로 — 띠는 shape · 글 하나씩만 더한다.
    assert drawn["data"] == plain["data"]
    assert len(drawn["layout"].get("shapes", [])) == len(plain["layout"].get("shapes", [])) + 1
    (band,) = _bands(drawn)
    assert (band["x0"], band["x1"]) == (1.5, 2.5)
    assert band["layer"] == "below" and band["line"]["width"] == 0
    assert band["yref"].startswith("y") and band["xref"] == "x"
    (word,) = _words(drawn)
    assert word["x"] == 2 and word["yref"] == "paper" and word["showarrow"] is False
    with theme.pinned_mode("light"):
        # 판정 · 강조 색이 아닌 중립 면 · 흐린 글자 — 흑백에서도 낱말로 읽힌다.
        assert band["fillcolor"] == tokens.BORDER
        assert word["font"]["color"] == tokens.TEXT_MUTED
    assert _bands(plain) == [] and _words(plain) == []


def test_the_band_follows_the_week_and_leaves_when_today_is_off_the_axis(host: Any) -> None:
    _blocks(host)
    _log_weeks()
    assert [(b["x0"], b["x1"]) for b in _bands(_weekly(host, "2026-03-09"))] == [(2.5, 3.5)]
    assert [(b["x0"], b["x1"]) for b in _bands(_weekly(host, "2026-02-16"))] == [(-0.5, 0.5)]
    for off in ("2026-02-15", "2026-03-16", "2026-06-01"):
        drawn = _weekly(host, off)
        assert _bands(drawn) == [] and _words(drawn) == [], off
        assert drawn["layout"] == _plain_weekly()["layout"], off


def test_a_goal_week_extends_the_axis_so_a_week_without_a_record_still_gets_the_band(
    host: Any,
) -> None:
    _blocks(host)
    _log_weeks(goal=(720, 14))  # 축 W08 ~ W14
    (band,) = _bands(_weekly(host, "2026-03-25"))  # 26-W13 — 기록 없는 주
    assert (band["x0"], band["x1"]) == (4.5, 5.5)
    dark = _weekly(host, "2026-03-25", theme="dark")
    from capa_simulation.design import theme, tokens

    with theme.pinned_mode("dark"):
        assert _bands(dark)[0]["fillcolor"] == tokens.BORDER
        assert _words(dark)[0]["font"]["color"] == tokens.TEXT_MUTED
    assert dark["data"] == _plain_weekly("dark")["data"]


# --------------------------------------------------------------------------- views-25 그림 자리
def test_the_weekly_slot_height_comes_first_and_equals_the_figure_height(host: Any) -> None:
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT

    blocks = _blocks(host)
    slot = blocks["required_shortening/cumulative"]["strip"]["weeksSlot"]
    assert slot == {
        "height": 340,
        "empty": shortening_view.WEEKLY_EMPTY,
        "code": shortening_view.STOP_CODE,
        "mark": MARK_LABEL,
        "next": MARK_NEXT,
    }
    assert shortening_view.WEEKLY_EMPTY == "기록이 없습니다."
    # 기록이 없는 답에도 그림 창구는 자리 높이를 먼저 싣는다(그림 덩이는 없음).
    status, body = _get(host, f"{WEEKLY}?theme=light&{DAY}")
    assert status == 200, body
    assert body["data"]["blocks"] == {"required_shortening/weekly.slot": slot}
    # 그림이 있는 답 — 자리 높이 = 그림 값 높이(그림 함수 상수 하나).
    _log_weeks()
    status, body = _get(host, f"{WEEKLY}?theme=dark&today=2026-03-04")
    blocks = body["data"]["blocks"]
    assert blocks["required_shortening/weekly.slot"] == slot
    assert blocks["required_shortening/weekly"]["layout"]["height"] == slot["height"]


# --------------------------------------------------------------------------- 그림 창구 거절 글
def test_an_unreadable_log_refuses_the_weekly_figure_with_the_wrapped_text_only(
    host: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """기록을 못 읽은 주차별 그림 거절(500 · `log_unread`)은 지금 띠와 같은 감싸개
    (`bootstrap_error_message` — 설비 DB 파일 줄) 글만 싣고, DuckDB 날 원문은 서버 로그로만 간다."""
    import duckdb

    from capa_simulation.page_bootstrap import OPEN_FAILED_LEAD, bootstrap_error_message
    from capa_simulation.persistence import equipment_cache

    _blocks(host)
    raw = 'IO Error: Cannot open file "/demo/elsewhere/raw-origin.duckdb": RAWMARK-7f3'
    failure = duckdb.IOException(raw)

    def broken(_database: str) -> Any:
        raise failure

    monkeypatch.setattr(equipment_cache, "load_shortening_progress_log", broken)
    equipment = settings.EQUIPMENT_DUCKDB_PATH.resolve()
    with caplog.at_level("WARNING", logger=shortening_view.__name__):
        status, body = _get(host, f"{WEEKLY}?theme=light&{DAY}")

    assert status == 500 and body["error"] == "log_unread", body
    message = body["message"]
    assert message == "누적 진척 기록을 읽지 못했습니다. " + bootstrap_error_message(
        failure, database_paths=(equipment,), markdown=False
    )
    assert OPEN_FAILED_LEAD in message and f"`{equipment}`" in message
    assert "RAWMARK-7f3" not in message and "raw-origin" not in message
    assert "RAWMARK-7f3" in caplog.text, "날 원문은 서버 로그(개발자 진단)에 남는다"
