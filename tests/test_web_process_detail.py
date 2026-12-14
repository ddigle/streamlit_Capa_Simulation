# Purpose: 새 서버 공정 Capa 상세 창구가 지금 화면과 같은 글 · 덩이 · 거절 · 파일로 답하는지 지킨다.

"""새 서버 공정 Capa 상세 창구(`api.process_detail_view`).

- 화면 글(카드 이름 · 머리 배지 · 풍선)은 화면 파일(`app_pages/process_capa_detail.py` — import 하면
  화면을 그림)의 상수를 떼어 와 견준다(두 벌의 그물).
- 창구는 내장 시드로 첫 공식버전을 스스로 세운 빈 저장소에서 끝까지 부른다. 설비 DB 가 비어 있어
  설비 일정이 서지 않는 갈래(① 만 · PD-01 · 호기 CSV 없음)를 탄다. 설비 일정이 서는 갈래와 지금
  화면과의 값 같음은 지문 대조(`scripts/fp_registry.json` 의 이 화면 덩이)가 합성 검수 표본으로
  본다.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest
from asgi_driver import http

from capa_simulation import settings
from capa_simulation.api import calc_entry, process_detail_view
from capa_simulation.api.host import create_host

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PAGE = PROJECT_ROOT / "app_pages" / "process_capa_detail.py"
VIEW = "/api/v1/views/process-capa-detail"


def _page_constants() -> dict[str, Any]:
    tree = ast.parse(PAGE.read_text(encoding="utf-8"))
    out: dict[str, Any] = {}
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)):
            continue
        try:
            out[node.targets[0].id] = ast.literal_eval(node.value)
        except ValueError:
            continue
    return out


def test_screen_texts_match_the_page_file() -> None:
    constants = _page_constants()
    for name in (
        "CARD_LABEL",
        "OFFICIAL_BADGE",
        "HOME_RATE_TOLERANCE",
        "SHORTENING_LINK_OFFICIAL_HELP",
        "UPEH_SCOPE_HELP",
        "INVERSE_HELP",
        "INVERSE_NONE_MARK",
        "INVERSE_NONE_HELP",
    ):
        assert getattr(process_detail_view, name) == constants[name], name
    # 카드 아이콘은 화면 파일의 `:material/<이름>:` 꼴에서 이름만.
    assert constants["CARD_ICON"] == f":material/{process_detail_view.CARD_ICON}:"
    source = PAGE.read_text(encoding="utf-8")
    for text in (
        process_detail_view.NO_PROCESS_TEXT,
        process_detail_view.PRODUCT_FILTER_HELP.replace("\n", ""),
        process_detail_view.BACK_TO_SHORTENING_HELP,
    ):
        flat = "".join(part.strip().strip('"') for part in source.splitlines())
        assert text.replace(" ", "") in flat.replace(" ", ""), text


def test_registry_blocks_point_at_this_view() -> None:
    registry = json.loads((PROJECT_ROOT / "scripts" / "fp_registry.json").read_text("utf-8"))
    screen = next(item for item in registry["screens"] if item["id"] == "process_capa_detail")
    assert len(screen["blocks"]) >= 10
    for block in screen["blocks"]:
        api = block["api"]
        target = api.get("path") or f"/api/v1/views/{api['view']}"
        assert target in (
            f"/api/v1{process_detail_view.VIEW_PATH}",
            f"/api/v1{process_detail_view.ROUTE_FACTORS_PATH}",
        ), block["id"]
        assert block["today"] in ("free", "depends")


# --------------------------------------------------------------------------- 창구 끝-끝
@pytest.fixture(scope="module")
def host(tmp_path_factory: pytest.TempPathFactory) -> Any:
    """빈 저장소 — 첫 계산 요청이 내장 시드를 공식버전으로 세운다. 설비 DB 는 비어 있다."""
    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("webdb")
    get_scenario_repository(str((folder / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www"), data_dir=folder)
    yield app
    settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    calc_entry.forget_rechecks()


def _json(app: Any, target: str) -> tuple[int, dict[str, Any]]:
    response = http(app, "GET", target)
    return response.status, json.loads(response.body)


def _blocks(app: Any, query: str = "") -> dict[str, Any]:
    status, body = _json(app, f"{VIEW}{query}")
    assert status == 200, body
    return {
        key.removeprefix("process_capa_detail/"): value
        for key, value in body["data"]["blocks"].items()
    }


def test_the_view_serves_the_screen_blocks_without_a_schedule(host: Any) -> None:
    blocks = _blocks(host)
    assert blocks["title"] == {"items": ["공정 Capa 상세"]}
    for name in ("header", "kpis", "tools", "canvas.labels", "canvas.months", "canvas.frame"):
        assert name in blocks, name
    assert blocks["header"]["items"][0].startswith("**")
    assert "Static · Core Data" in blocks["header"]["items"][0]
    assert [item["label"] for item in blocks["kpis"]["items"]] == [
        "최저 확보율",
        "확보 기준 미달",
        "부족 원인",
        "대책",
    ]
    # 설비 일정이 서지 않으면 대책은 「일정 없음」, 그 자리는 마크 · 알림은 본문 PD-01 이 맨 앞.
    assert blocks["kpis"]["items"][3]["value"] == "일정 없음"
    assert blocks["absent"]["mark"] == "데이터 Error"
    assert blocks["absent"]["next"] == "Alarm 확인 필요"
    assert blocks["absent"]["next"] == "Alarm 확인 필요"
    codes = [note["code"] for note in blocks["alerts"]["items"]]
    assert codes[0] == "PD-01" and codes[-1] == "PD-04"
    assert "closing" not in blocks
    # 설비 일정이 서지 않으면 제약 시뮬레이션 링크는 자리를 지킨 채 꺼지고 풍선이 까닭(D11).
    link = blocks["links"]["constraint"]
    assert link["disabled"] is True and link["help"].startswith("설비 일정이 서야 엽니다 — ")
    for name in ("canvas.labels", "canvas.months"):
        chart = blocks[name]["chart"]
        assert chart["schema"] == "capa-figure/1" and chart["theme"] == "light"
    frame = blocks["canvas.frame"]
    months = frame["months"]
    assert months and frame["column_px"] > 0 and frame["header_height"] > 0
    # 근거 카드는 모든 달 몫(달 칸 누름 왕복 0), 여는 달이 지문 덩이다.
    assert sorted(blocks["evidence.months"]) == sorted(str(month) for month in months)
    entry = blocks["entry"]
    assert entry["month"] in months
    assert blocks["evidence"]["month"] == entry["month"]
    assert entry["process"] in [value for value, _label in entry["options"]]
    assert blocks["card.condition"]["items"][0] == "공정 상세 조건"
    rows = blocks["conditions"]["rows"]
    assert [row["slug"] for row in rows][:2] == ["scenario", "period"]
    assert rows[-1]["slug"] == "process"


def test_the_frame_head_is_the_figure_header_text(host: Any) -> None:
    """판 안을 굴리는 동안 화면이 다시 세우는 머리 줄(canvas.frame head — 보드 답 MA-FIT 줄 8 가)은
    그림 머리 줄과 같은 글 · 크기 · 들임이고, 부족 달은 월 그림 머리 아래끝 띠 자리 그대로다."""
    from capa_simulation.components.month_sheet_canvas import (
        HEADER_FONT_PX,
        LABEL_FONT_PX,
        LABEL_INSET_PX,
    )
    from capa_simulation.components.process_capa_canvas import SHORTAGE_STRIP_PX

    blocks = _blocks(host)
    frame = blocks["canvas.frame"]
    head = frame["head"]
    first = blocks["canvas.labels"]["layout"]["annotations"][0]["text"]
    assert first == f"<b>{head['label']}</b>" and head["label"].startswith("구분 · ")
    middle = frame["height"] - frame["header_height"] / 2
    months = blocks["canvas.months"]["layout"]
    drawn = [note["text"] for note in months["annotations"] if note["y"] == middle]
    assert drawn == [f"<b>{text}</b>" for text in head["months"]]
    assert len(head["months"]) == len(frame["months"])
    assert (head["label_font"], head["font"], head["inset"], head["strip_px"]) == (
        LABEL_FONT_PX,
        HEADER_FONT_PX,
        LABEL_INSET_PX,
        SHORTAGE_STRIP_PX,
    )
    bottom = frame["height"] - frame["header_height"]
    strips = sorted(
        int(shape["x0"])
        for shape in months["shapes"]
        if shape.get("type") == "rect"
        and shape.get("y0") == bottom
        and shape.get("y1") == bottom + SHORTAGE_STRIP_PX
    )
    assert head["shortage"] == strips
    assert frame["colors"]["shortage"].startswith("#")


def test_the_frame_head_reads_the_shortage_strips_the_month_figure_drew() -> None:
    """머리 줄 부족 달은 월 그림에 이미 그린 머리 아래끝 띠 자리(행 모델을 한 벌 더 짓지 않음) —
    판정이 경고 · 부족인 달 그대로다. 합성 견본(`test_process_capa_canvas` 의 DEMO 공정 요약)에는
    부족 달이 서고, 테마가 바뀌어 띠 색이 달라도 같은 자리를 읽는다."""
    from test_process_capa_canvas import _canvas, _summary

    from capa_simulation.api import figures

    summary = _summary()
    expected = [
        index for index, status in enumerate(summary["판정"]) if status in ("warning", "shortage")
    ]
    assert expected
    for mode in ("light", "dark"):
        drawn = figures.build_in_mode(mode, lambda: _canvas(summary=summary))
        layout = figures.spec_of(drawn.months)["layout"]
        read = process_detail_view.shortage_months(
            layout, height=drawn.height, header_height=drawn.header_height
        )
        assert read == expected, mode


def test_the_frame_head_carries_the_strips_read_off_the_served_month_figure(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """화면 덩이의 머리 줄 부족 달은 같은 답에 실은 월 그림(`canvas.months`)에서 읽은 값 그대로다
    (빈 저장소 견본에는 부족 달이 없어 읽은 값을 바꿔 길을 본다)."""
    seen: list[dict[str, Any]] = []

    def marked(layout: Any, *, height: float, header_height: float) -> list[int]:
        seen.append({"layout": layout, "height": height, "header_height": header_height})
        return [7]

    monkeypatch.setattr(process_detail_view, "shortage_months", marked)
    blocks = _blocks(host, "?theme=dark")
    frame = blocks["canvas.frame"]
    assert frame["head"]["shortage"] == [7]
    assert len(seen) == 1
    assert seen[0]["layout"] == blocks["canvas.months"]["layout"]
    assert (seen[0]["height"], seen[0]["header_height"]) == (
        frame["height"],
        frame["header_height"],
    )


def test_the_frame_head_marks_the_shortage_months_it_is_given() -> None:
    """머리 줄 글은 라벨 그림 첫 줄 글(마크업만 뺌) · 달 글이고, 부족 달은 넘긴 자리 그대로다."""
    from types import SimpleNamespace

    note = SimpleNamespace(text="<b>구분 · A &amp; B</b>")
    drawn = SimpleNamespace(labels=SimpleNamespace(layout=SimpleNamespace(annotations=[note])))
    done = SimpleNamespace(months=(202701, 202702, 202703))
    head = process_detail_view.frame_head(done, drawn, (0, 2))  # type: ignore[arg-type]
    assert head["label"] == "구분 · A & B"
    assert head["months"] == ["27.01", "27.02", "27.03"]
    assert head["shortage"] == [0, 2]


def test_a_dark_theme_bakes_another_template(host: Any) -> None:
    light = _blocks(host)["canvas.months"]
    dark = _blocks(host, "?theme=dark")["canvas.months"]
    assert dark["chart"]["theme"] == "dark"
    # 색은 그림에 구워진다(칸 채움 · 글자색) — 자리 · 값은 같고 색만 다르다.
    assert [trace.get("type") for trace in dark["data"]] == [
        trace.get("type") for trace in light["data"]
    ]
    assert dark["data"] != light["data"]
    assert dark["layout"]["template"] != light["layout"]["template"]


def test_an_unknown_process_opens_the_default_and_sends_pd02(host: Any) -> None:
    default = _blocks(host)["entry"]["process"]
    blocks = _blocks(host, "?process=%EC%97%86%EB%8A%94%20%EA%B3%B5%EC%A0%95")
    assert blocks["entry"]["process"] == default
    assert "PD-02" in [note["code"] for note in blocks["alerts"]["items"]]


def test_a_month_outside_the_axis_opens_the_default_month_and_sends_pd03(host: Any) -> None:
    default = _blocks(host)["entry"]
    blocks = _blocks(host, f"?process={default['process']}&month=203912")
    assert blocks["entry"]["month"] == default["month"]
    assert "PD-03" in [note["code"] for note in blocks["alerts"]["items"]]


def test_collapsed_sections_and_the_product_toggle_reach_the_canvas(host: Any) -> None:
    opened = _blocks(host)
    folded = _blocks(host, "?collapsed=summary&expand=1")
    assert folded["tools"]["sections"]["opened"] == [
        section for section in ("dynamic", "downtime_effect", "units", "downtime")
    ]
    # ① 이 접히면(설비 일정 없음 — ② 도 없음) 제품별 소요대수는 쓰지 못한다.
    assert folded["tools"]["expand"]["disabled"] is True
    assert folded["canvas.frame"]["height"] < opened["canvas.frame"]["height"]


@pytest.mark.parametrize(
    ("query", "status", "error"),
    [
        ("?collapsed=nope", 422, "bad_query"),
        ("?basis=both", 422, "bad_query"),
        ("?units_view=x", 422, "bad_query"),
        ("?split=nope", 422, "bad_query"),
        ("?month=202713", 422, "bad_query"),
        ("?upeh=abc", 422, "bad_query"),
        ("?theme=blue", 422, "bad_theme"),
        ("?source=nope", 422, "bad_source"),
    ],
)
def test_the_view_refuses_with_a_readable_reason(
    host: Any, query: str, status: int, error: str
) -> None:
    got, body = _json(host, f"{VIEW}{query}")
    assert (got, body["error"]) == (status, error)
    assert body["message"]


def test_route_factors_answer_for_the_opening_month(host: Any) -> None:
    month = _blocks(host)["entry"]["month"]
    status, body = _json(host, f"{VIEW}/route-factors")
    assert status == 200
    blocks = body["data"]["blocks"]
    assert blocks["process_capa_detail/route_factors.meta"]["month"] == month
    table = blocks.get("process_capa_detail/route_factors")
    if table is not None:
        cells = [cell for row in table["rows"] for cell in row]
        assert table["columns"] and all(set(cell) == {"value", "text"} for cell in cells)
        # 경로마다 UPEH · ST 가운데 하나만 값이다 — 빈 칸은 「None」 이 아니라 빈 글.
        assert all(cell["text"] == "" for cell in cells if cell["value"] is None)
    got, refused = _json(host, f"{VIEW}/route-factors?at=203912")
    assert (got, refused["error"]) == (422, "bad_month")


def test_the_sheet_downloads_and_the_unit_csv_needs_a_schedule(host: Any) -> None:
    response = http(host, "GET", f"{VIEW}/sheet.xlsx")
    assert response.status == 200
    disposition = response.header("content-disposition") or ""
    assert disposition.startswith("attachment; filename*=UTF-8''process_capa_detail_")
    assert disposition.endswith(".xlsx")
    assert response.body[:2] == b"PK"
    status, body = _json(host, f"{VIEW}/units.csv")
    assert (status, body["error"]) == (409, "no_schedule")


def test_an_upeh_assumption_adds_the_badge_reset_and_effect_line(host: Any) -> None:
    card = _blocks(host)["card.condition"]
    if not card["upeh"].get("options"):
        pytest.skip("시드 조회기간에 이번 달 이후의 달이 없다 — 가정을 걸 구간이 없음")
    before = _blocks(host)["kpis"]
    blocks = _blocks(host, "?upeh=110")
    assert ":orange-badge[UPEH 가정 110%" in blocks["header"]["items"][0]
    # 가정 프레임이 공식 확보율 칸에 새지 않는다 — 다시 100% 로 열면 KPI 가 처음 그대로.
    assert _blocks(host, "?upeh=100")["kpis"] == before
    assert "100% 로" in blocks["card.condition"]["items"]
    assert blocks["effect"]["icon"] == "science"
    # 범위 밖은 지금 칸처럼 가까운 끝으로.
    assert _blocks(host, "?upeh=300")["card.condition"]["upeh"]["percent"] == 150


def test_the_query_parsers_keep_browser_values() -> None:
    ask = process_detail_view.parse_ask(
        {"process": " P ", "month": "202703", "from": "shortening", "target": "1.1", "h_rate": "1"}
    )
    assert (ask.process, ask.month, ask.source) == ("P", 202703, "shortening")
    assert ask.card == {"target": "1.1"} and ask.home == {"h_rate": "1"}
    options = process_detail_view.parse_options(
        {"collapsed": "units, downtime", "expand": "1", "upeh": "79", "upeh_from": "2027-01"}
    )
    assert options.collapsed == frozenset({"units", "downtime"})
    assert options.expand is True and options.upeh_percent == 80 and options.upeh_start == 202701


def test_the_routes_never_touch_the_streamlit_session(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """계산 창구는 세션 칸을 읽지도 쓰지도 않는다 — 실행 문맥 없는 서버의 `st.session_state` 는
    모든 요청이 함께 쓰는 모의 칸이라 닿으면 사람 사이로 샌다(D5 — Static Capa 창구와 같은 그물)."""
    import traceback

    import streamlit.runtime.state.session_state_proxy as proxy

    touched: list[str] = []
    real = proxy.get_session_state

    def traced() -> Any:
        frames = [f for f in traceback.extract_stack()[:-1] if "capa_simulation" in f.filename]
        touched.append(" / ".join(f"{Path(f.filename).name}:{f.lineno}" for f in frames[-3:]))
        return real()

    monkeypatch.setattr(proxy, "get_session_state", traced)
    process = _blocks(host)["entry"]["process"]
    for target in (
        VIEW,
        f"{VIEW}?theme=dark&collapsed=units&expand=1",
        f"{VIEW}?process=%EC%97%86%EB%8A%94",
        f"{VIEW}?process={process}&month=203912",
        f"{VIEW}?process={process}&entry=shortening&target=1.1&period=202611-202812",
        f"{VIEW}?process={process}&entry=home&h_rate=1.05&h_raw=1.0",
        f"{VIEW}?upeh=110",
        f"{VIEW}/route-factors",
        f"{VIEW}/sheet.xlsx",
    ):
        assert http(host, "GET", target).status == 200, target
    assert touched == [], touched[:5]


def test_a_threshold_read_failure_stops_like_the_page(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """판정 기준을 읽다 실패하면 화면 파일처럼 「데이터 Error」 마크 · PD-01 로 멈춘다 — 설비
    시나리오 줄은 잠그지 않고 서고(2026-11-10 답 Q2-29), 공정 줄은 잠긴 값(「계산 멈춤」), 카드는
    「공정 없음」 한 줄로 선다."""
    from capa_simulation.components.data_error_mark import data_error_note
    from capa_simulation.page_bootstrap import bootstrap_error_message, stopped_field_value
    from capa_simulation.persistence import cache
    from capa_simulation.sidebar_status import NO_PROCESS_MARK

    def broken(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("시험용 판정 기준 오류")

    monkeypatch.setattr(cache, "load_global_securement_threshold", broken)
    blocks = _blocks(host)
    message = bootstrap_error_message(ValueError("시험용 판정 기준 오류"))
    assert blocks["error"]["message"] == message and blocks["error"]["mark"] == "데이터 Error"
    assert "header" not in blocks and "kpis" not in blocks
    assert blocks["card.condition"]["items"] == ["공정 상세 조건", NO_PROCESS_MARK]
    [note] = [item for item in blocks["alerts"]["items"] if item["code"] == "PD-01"]
    expected = data_error_note(message, code="PD-01", text=process_detail_view.ERROR_TEXT)
    for field in ("code", "kind", "level", "short", "full", "cause", "id"):
        assert note.get(field) == expected.get(field), field
    rows = {row["slug"]: row for row in blocks["conditions"]["rows"]}
    assert "(고정)" not in rows["equipment_scenario"]["value"]
    assert "mark" not in rows["equipment_scenario"]
    assert rows["process"]["value"] == stopped_field_value(message)
    # 마크 곁 「Alarm 확인 필요」(지금 `data_error_mark_html` 둘째 칸) · 화면 입력에서 멈춘 회차는
    # 설비 줄 알림만(SB-20) — 옛 배포 흔적 SB-19 는 설비를 여는 뒤 갈래 몫이라 서지 않는다.
    from capa_simulation.components.data_error_mark import MARK_NEXT

    assert blocks["error"]["next"] == MARK_NEXT
    assert "SB-19" not in [item["code"] for item in blocks["alerts"]["items"]]


def test_the_session_free_notes_match_the_alert_builders() -> None:
    """세션 없이 지은 사건 알림 · 데이터 Error 알림이 지금 함수(`alerts.event_note` ·
    `data_error_note`)와 같은 칸이다 — 화면 · 주소(그 함수는 세션 칸에서 읽음)와 우연 id 만
    다르다."""
    from capa_simulation import alerts
    from capa_simulation.components.constraint_equipment_plan import EQUIPMENT_SCREEN, absent_note
    from capa_simulation.components.data_error_mark import data_error_note

    mine = process_detail_view._event("PD-02", "넘겨받은 공정 「X」은 없어 기본 공정을 엽니다")
    theirs = alerts.event_note("PD-02", text="넘겨받은 공정 「X」은 없어 기본 공정을 엽니다")
    assert {k: v for k, v in mine.items() if k not in ("id", "page", "href")} == {
        k: v for k, v in theirs.items() if k not in ("id", "page", "href")
    }
    assert (mine["page"], mine["href"]) == ("공정 Capa 상세", "process_capa_detail")
    absent = absent_note(
        "설비 일정 없음: Cut-off 미기재", "까닭 글.", screen="공정 Capa 상세", process_label="P"
    )
    page_mine = process_detail_view._page_error(
        absent.message, text=absent.text, goto=tuple(EQUIPMENT_SCREEN)
    )
    page_theirs = dict(
        data_error_note(absent.message, code="PD-01", text=absent.text, goto=EQUIPMENT_SCREEN)
    )
    assert page_mine == page_theirs


@pytest.mark.parametrize(
    ("entry", "section"), [("home", "summary"), ("gap", "downtime"), ("shortening", "units")]
)
def test_an_entry_road_reopens_its_section_and_draws_its_band(
    host: Any, entry: str, section: str
) -> None:
    process = _blocks(host)["entry"]["process"]
    extra = {
        "home": "&h_rate=1.05&h_raw=1.0&h_delta=5&h_exec=1&h_section=%EC%A3%BC%EC%9A%94",
        "gap": "",
        "shortening": "&target=1.1&period=202611-202812&shortened=2&new=1&eq=A~B~C",
    }[entry]
    blocks = _blocks(host, f"?process={process}&month=&entry={entry}{extra}")
    assert blocks["entry"]["reopen"] == section
    bands = blocks["bands"]
    if entry == "home":
        assert bands["origin"]["text"].startswith("HOME 주요 · ")
        # HOME 칸 방문은 공식 설비 시나리오로 잠근다(조건 줄 「(고정)」 · 제약 링크 풍선).
        rows = {row["slug"]: row for row in blocks["conditions"]["rows"]}
        assert rows["equipment_scenario"]["value"].endswith("(고정)")
        # 팝업 없는 잠근 꼴 — 값 칸이 꺼지고 줄 아래 표지 한 마디의 풍선이 까닭 · 푸는 법을 말한다
        # (지금 render_equipment_scenario_row(locked_reason=HOME_VISIT_LOCK_REASON)).
        from capa_simulation.components.equipment_scenario_status import (
            HOME_VISIT_LOCK_REASON,
            LOCK_REASON_MARK,
        )

        assert rows["equipment_scenario"]["disabled"] is True
        assert rows["equipment_scenario"]["mark"] == {
            "text": LOCK_REASON_MARK,
            "help": HOME_VISIT_LOCK_REASON,
        }
        assert "사이드바 설비 시나리오 기준으로 엽니다." in blocks["links"]["constraint"]["help"]
    elif entry == "shortening":
        card = bands["card"]["text"]
        assert card.startswith("필요 단축 일정 카드(목표 110%(1.10) · 기간 26.11–28.12)")
        assert "\\" not in card
    else:
        assert bands == {"origin": None, "card": None}


@pytest.mark.parametrize(
    ("slug", "name"),
    [("lob", "Capa LOB 현황"), ("key_process", "주요공정 확보율"), ("bottleneck", "상세 B/N 공정")],
)
def test_the_home_figure_name_reads_as_the_page_section(host: Any, slug: str, name: str) -> None:
    """HOME 칸 길은 누른 그림 이름(h_section — lob · key_process · bottleneck)을 싣고, 출처
    띠는 지금 open_clicked_home_cell 이 그림마다 넘기는 구획 이름(HOME_*_SECTION)으로 선다 —
    「HOME <구획> · YY.MM 칸에서 열었습니다」."""
    from capa_simulation.process_detail_state import (
        HOME_BOTTLENECK_SECTION,
        HOME_KEY_PROCESS_SECTION,
        HOME_LOB_SECTION,
    )

    assert name in (HOME_LOB_SECTION, HOME_KEY_PROCESS_SECTION, HOME_BOTTLENECK_SECTION)
    process = _blocks(host)["entry"]["process"]
    home = f"&h_rate=1.05&h_raw=1.0&h_section={slug}"
    blocks = _blocks(host, f"?process={process}&month=&entry=home{home}")
    assert blocks["bands"]["origin"]["text"].startswith(f"HOME {name} · ")


def test_plain_drops_only_the_markdown_escapes() -> None:
    from capa_simulation.components.literal_markdown import literal_markdown, quoted

    text = "E2E~가정~A [x](y) *b* 1~2차/3~4차 $a$ 50% · 한글"
    assert process_detail_view.plain(literal_markdown(text)) == text
    assert process_detail_view.plain(quoted(text)) == f"「{text}」"
    assert process_detail_view.plain(None) is None


def test_no_official_is_a_scene_not_a_refusal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """공식버전이 없으면 409 가 아니라 지금 화면과 같은 장면이다 — 빈 상태 회색 줄 · 상태 알림
    `SC-01` 하나 ·
    마크 없음 · 잠긴 공정 줄 「공식버전 없음」(tests/test_no_revision_pages.py 와 같은 표지)."""
    from capa_simulation.persistence.cache import get_scenario_repository

    monkeypatch.setattr(calc_entry, "latest_official", lambda _database: None)
    monkeypatch.setattr(calc_entry, "_ensure_bootstrapped", lambda _database: None)
    get_scenario_repository(str((tmp_path / "capa_simulation.duckdb").resolve()))
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    try:
        app = create_host(tmp_path / "www", data_dir=tmp_path)
        status, body = _json(app, "/api/v1/views/process-capa-detail")
        csv_status, _csv = _json(app, "/api/v1/views/process-capa-detail/units.csv")
        with_static = _json(app, "/api/v1/views/static-capa")[1]["data"]["blocks"]
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
    assert status == 200, body
    assert csv_status == 409
    blocks = body["data"]["blocks"]
    error = blocks["process_capa_detail/error"]
    assert error["mark"] is None and error["line"]
    notes = blocks["process_capa_detail/alerts"]["items"]
    # 화면 코드 사건 알림 없이 SC-01 하나 — 뒤는 지금 화면이 멈춘 회차에도 세우는 설비 시나리오
    # 줄의 상태 알림 SB-20(넷째 표본 지문 — 반박 F1 (4)).
    assert [(note["code"], note["kind"]) for note in notes] == [
        ("SC-01", "state"),
        ("SB-20", "state"),
    ]
    # 다른 화면(Static Capa)이 같은 저장소에서 내는 줄과 같은 범위 · 지문 · 글이다(어느 화면을
    # 돌아도 Alarm 줄 하나).
    static_note = next(
        note for note in with_static["static_capa/alerts"]["items"] if note["code"] == "SC-01"
    )
    assert (notes[0]["scope"], notes[0]["fp"], notes[0]["short"]) == (
        static_note["scope"],
        static_note["fp"],
        static_note["short"],
    )
    process_row = blocks["process_capa_detail/conditions"]["rows"][-1]
    assert (process_row["slug"], process_row["value"]) == ("process", "공식버전 없음")


def test_picker_options_split_a_display_name_clashing_with_another_process(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """공정 고르기 판 선택지(entry.options)와 그 공정을 연 회차의 조회 조건 「공정」 값 칸은 지금
    공정 칸(`process_field._text_func` — `ProcessLabels.unique_format_func`)처럼 표시명이 다른 공정
    원본과 같으면 「표시명 (원본)」 으로 가른다(4차 지문 entry.options · conditions[겹친 표시명] 이
    찾은 어긋남 — 합성 표본 Shipping Inspection → 「AVI」)."""
    import pandas as pd

    from capa_simulation.persistence.cache import get_scenario_repository

    folder = tmp_path_factory.mktemp("webdb_clash")
    database = str((folder / "capa_simulation.duckdb").resolve())
    get_scenario_repository(database)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www_clash"), data_dir=folder)
    try:
        options = _blocks(app)["entry"]["options"]
        assert len(options) >= 2
        first, second = options[0][0], options[1][0]
        get_scenario_repository(database).replace_global_process_rename(
            pd.DataFrame({"공정": [second], "표시명": [first]}), source="시험"
        )
        from capa_simulation.persistence.cache import clear_global_process_rename_cache

        clear_global_process_rename_cache()
        shown = dict(map(tuple, _blocks(app)["entry"]["options"]))
        assert shown[first] == first
        assert shown[second] == f"{first} ({second})"
        # 그 공정을 연 회차의 조회 조건 「공정」 값 칸도 같은 글자(지금 `text(selected)`).
        opened = _blocks(app, f"?process={second}")["conditions"]["rows"]
        assert [row["value"] for row in opened if row["slug"] == "process"] == [
            f"{first} ({second})"
        ]
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()


def test_the_shell_status_carries_the_shared_display_names(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    """껍데기 상태가 공용 표시명 프로필(Admin `Proc Rename`)을 싣는다 — 바깥 틀 머리 칩 · 판 ·
    탭 풍선이 보낸 글자보다 먼저 읽는다(지금 `process_field._shared_display_names`). 프로필이
    없으면 빈 매핑이고, 같은 탭에서 표시명을 바꾼 뒤 다시 받은 상태는 새 이름이다(옛 표시명이
    남지 않음)."""
    import pandas as pd

    from capa_simulation.persistence.cache import (
        clear_global_process_rename_cache,
        get_scenario_repository,
    )

    folder = tmp_path_factory.mktemp("webdb_shell_labels")
    database = str((folder / "capa_simulation.duckdb").resolve())
    get_scenario_repository(database)
    before = (settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
    calc_entry.forget_rechecks()
    app = create_host(tmp_path_factory.mktemp("www_shell_labels"), data_dir=folder)
    try:
        status, body = _json(app, "/api/v1/shell/status")
        assert status == 200, body
        assert body["data"]["process_labels"] == {}
        process = _blocks(app)["entry"]["options"][0][0]
        for shown in ("이름 하나", "이름 둘"):
            get_scenario_repository(database).replace_global_process_rename(
                pd.DataFrame({"공정": [process], "표시명": [f" {shown} "]}), source="시험"
            )
            clear_global_process_rename_cache()
            status, body = _json(app, "/api/v1/shell/status")
            assert status == 200, body
            assert body["data"]["process_labels"] == {process: shown}
    finally:
        settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH = before
        calc_entry.forget_rechecks()
