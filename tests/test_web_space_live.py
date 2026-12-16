# Purpose: 새 서버 Space 색 기준 「설비 상태」 · 「효율 차이」 의 창구(막기 · 질의 · 칸 · 범례 ·
# FAB 줄 · 카드)를 지킨다.

"""Space 색 기준 「설비 상태」 · 「효율 차이」(`api/space_live.py` 와 그 이음).

지금 앱에는 없는 두 기준이라 견줄 화면이 없다. 대신 둘을 본다 — 켠 요청이 약속한 칸을 싣고, 켜지
않은 요청 · 지금 앱과 나누는 선택지 · 지문 덩이에는 아무것도 새지 않는다(지금 화면과 통째로 견주는
시험은 `test_web_space_editor` · `test_web_space_status` 가 그대로 맡는다).

DB 는 합성 데모 fleet 이다. 저장할 때 붙는 호기 키가 매번 다르고 가상 값은 날마다 다르므로, 이
파일은 설비 열쇠를 설비명으로 바꿔 끼우고 날 · 시각을 못박는다 — 어느 날 돌려도 같은 그림이다.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator, Mapping
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pandas as pd
import pytest
import test_web_space_editor
from asgi_driver import http
from test_equipment_pages import PROJECT_ROOT
from test_screen_clock_kst import utc_server  # noqa: F401
from test_web_space_layer import _api, _data, _fresh, _get  # noqa: F401
from test_web_space_no_fleet import _empty_db

from capa_simulation import settings
from capa_simulation.api import app as api_app
from capa_simulation.api import space_editor, space_live
from capa_simulation.auth import grades, request_context
from capa_simulation.design import tokens
from capa_simulation.korea_time import KST
from capa_simulation.services import simulation_cache, space_virtual_source
from capa_simulation.services import space_live_layer as layer
from capa_simulation.services.equipment_samples import sample_downtime_schedule
from capa_simulation.services.space_color_basis import (
    COLOR_BASES,
    COLOR_BASIS_EFFICIENCY,
    COLOR_BASIS_SHORTENING,
    COLOR_BASIS_STATE,
    LIVE_BASES,
)

TODAY = date(2026, 12, 16)
INACTIVE = ("C4", "2F")
MODULE_FLOOR = "C2-3F"
STATE = f"basis={quote(COLOR_BASIS_STATE)}"
GAP = f"basis={quote(COLOR_BASIS_EFFICIENCY)}"
AT = "now=09:13"
UNFINISHED = "screen.unfinished"


class _Day(date):
    """오늘을 `TODAY` 로 못박은 `date` — 표본을 짓는 도우미에 끼운다."""

    @classmethod
    def today(cls) -> _Day:
        return cls(TODAY.year, TODAY.month, TODAY.day)


@pytest.fixture(autouse=True)
def _pinned(monkeypatch: pytest.MonkeyPatch) -> None:
    """오늘 = `TODAY`, `now` 를 듣는 시험 판, 설비 열쇠 = 설비명(머리말)."""
    monkeypatch.setattr(test_web_space_editor, "date", _Day)
    monkeypatch.setattr(api_app, "business_today", lambda: TODAY)
    monkeypatch.setenv(space_editor.TODAY_QUERY_ENV, "1")
    real = simulation_cache.get_space_live_roster

    def named(
        token: str,
        status: pd.DataFrame,
        downtime: pd.DataFrame,
        _keys: Mapping[str, str],
        *,
        today: date,
    ) -> Any:
        return real(token, status, downtime, {}, today=today)

    monkeypatch.setattr(simulation_cache, "get_space_live_roster", named)


def _save(folder: Path, master: pd.DataFrame | None = None) -> Path:
    """가장자리 표본(모듈 묶음 · 미배치 · 미확인) + 호기가 있는 비활성 층 하나."""
    edge = test_web_space_editor._edge_master() if master is None else master
    return test_web_space_editor._saved_fleet(
        folder / "live.duckdb", edge, inactive={INACTIVE: "UNUSED"}
    )


@pytest.fixture
def fleet(tmp_path: Path) -> Path:
    return _save(tmp_path)


def _forget() -> None:
    """명단 · 효율의 캐시를 비운다 — 다음 물음이 처음부터 셈한다."""
    simulation_cache._cached_space_live_roster.clear()
    simulation_cache._cached_space_efficiency.clear()


def _block(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(request_context, "screen_allowed", lambda action: action != UNFINISHED)


FLOORS = ("C1-1F", "C1-2F", "C2-2F", MODULE_FLOOR, "C3-1F", "C4-2F")


def _floor(app: Any, floor: str, query: str) -> dict[str, Any]:
    return _data(app, f"/space/floors/{floor}/view?{query}")


def _items(answer: Mapping[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = answer["editor"]["data"]["items"]
    return items


def _marks(answer: Mapping[str, Any]) -> dict[str, Any]:
    return {item["id"]: item.get("live") for item in _items(answer)}


def _keys_in(value: object) -> Iterator[str]:
    """겹겹의 열쇠 이름."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield str(name)
            yield from _keys_in(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from _keys_in(inner)


def _new_cells(answer: Mapping[str, Any]) -> set[str]:
    """도면 data 에 선 새 칸의 이름. `hatch` 는 범례 칸만 본다 — 팔레트와 영역 요소에는 전부터 같은
    이름이 있다."""
    legend = (answer["editor"]["data"]["legend"] or {}).get("entries") or []
    return ({"live", "inks"} & set(_keys_in(answer["editor"]))) | (
        {"hatch"} if any("hatch" in entry for entry in legend) else set()
    )


# --------------------------------------------------------------------------- 카드 · 새지 않음
def test_the_two_bases_stand_apart_from_the_shared_options(fleet: Path) -> None:
    """새 기준 둘은 `card.live` 에만 선다 — 지금 앱 라디오와 같은 `options` · 풍선과 지문 덩이에는
    이름이 없다. 고르지 않았으면 표지도 단추도 없다."""
    answer = _data(_api(fleet), "/views/space-status")
    card = answer["screen"]["card"]
    assert card["options"] == list(COLOR_BASES)
    assert card["live"]["options"] == list(LIVE_BASES) and card["live"]["picked"] is None
    assert all(f"「{basis}」" in card["live"]["help"] for basis in LIVE_BASES)
    (radio, *_groups) = answer["blocks"]["space_status/card"]
    assert radio[-len(COLOR_BASES) :] == list(COLOR_BASES)
    assert not any(basis in json.dumps(radio, ensure_ascii=False) for basis in LIVE_BASES)


def test_the_guide_camera_drops_the_bases_only_developers_see(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """따라하기 가이드는 모든 사람이 본다 — 촬영기가 이 창구의 실제 답에서 새 기준 둘만 걷고
    나머지는 그대로 둔다(확인용 서버는 운영이 아니라 둘을 세운다)."""
    monkeypatch.syspath_prepend(str(PROJECT_ROOT / "scripts"))
    monkeypatch.delitem(sys.modules, "page_guide_capture_web", raising=False)
    from page_guide_capture_web import without_developer_choices

    body = {"data": _data(_api(fleet), "/views/space-status")}
    rest = json.loads(json.dumps(body))
    rest["data"]["screen"]["card"]["live"] = None
    assert body["data"]["screen"]["card"]["live"] is not None
    assert without_developer_choices(body) == rest
    for other in ({"data": None}, {"error": "x"}):
        assert without_developer_choices(dict(other)) == other


@pytest.mark.parametrize(
    "query", ["", f"basis={quote(COLOR_BASIS_SHORTENING)}", f"basis={quote('투자Capa')}&seed=3"]
)
def test_a_request_without_the_bases_carries_none_of_the_new_keys(fleet: Path, query: str) -> None:
    """켜지 않은 층 · FAB data 어디에도 `live` · `hatch` · `inks` 열쇠가 없다. 시드를 실어도 듣지
    않는다."""
    app = _api(fleet)
    for path in (f"/space/floors/{MODULE_FLOOR}/view", "/space/fab/view"):
        answer = _data(app, f"{path}?{query}")
        assert not _new_cells(answer), path
        assert answer["meta"]["live"] is None
    # 그물이 헛돌지 않는다 — 어두운 화면에서 켠 요청에는 셋이 다 있다.
    on = [_new_cells(_floor(app, floor, f"{STATE}&{AT}&theme=dark")) for floor in FLOORS]
    assert set.union(*on) == {"live", "hatch", "inks"}


def test_the_picked_card_marks_virtual_values_and_rests_while_editing(fleet: Path) -> None:
    """고른 카드는 표지 「가상 데이터」 와 「다시 만들기」 를 세운다. 배치 편집 중에는 칠한 가상
    값이 없으니 표지가 없고 단추는 까닭과 함께 잠기며, 편집기는 공정구분 기본 색이다."""
    app = _api(fleet)
    editors = (f"/space/floors/{MODULE_FLOOR}/editor", "/space/fab/editor")
    plain = [_data(app, path) for path in editors]
    for query in (STATE, GAP):
        assert [_data(app, f"{path}?{query}") for path in editors] == plain
        card = _data(app, f"/views/space-status?{query}")["screen"]["card"]
        assert card["value"] in LIVE_BASES and card["groups"] == []
        assert card["live"]["picked"]["mark"]["text"] == "가상 데이터"
        assert card["live"]["picked"]["remake"]["lock"] is None
        rest = _data(app, f"/views/space-status?{query}&editing=1")
        assert rest["screen"]["card"]["value"] in LIVE_BASES
        assert rest["screen"]["card"]["groups"] == []
        picked = rest["screen"]["card"]["live"]["picked"]
        assert picked["mark"] is None
        assert picked["remake"]["lock"] == "배치 편집 중에는 쉽니다 — 편집을 끄면 다시 칠합니다."
        assert "live" not in set(_keys_in(rest["blocks"]))


# --------------------------------------------------------------------------- 막기
def test_a_blocked_person_is_refused_every_view_of_the_bases(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """구현 중 화면 등급이 없으면 선택지가 없고, 그 기준으로 보기를 청하면 세 창구가 같은 거절이다.
    다른 기준은 그대로 열린다."""
    app = _api(fleet)
    _block(monkeypatch)
    paths = (f"/space/floors/{MODULE_FLOOR}/view", "/space/fab/view", "/views/space-status")
    for path in paths:
        for query in (STATE, GAP):
            status, body = _get(app, f"{path}?{query}")
            assert (status, body["error"]) == (403, "basis_hidden"), (path, body)
            assert body["message"] == grades.refusal_text(UNFINISHED)
        assert _get(app, f"{path}?basis={quote('투자Capa')}")[0] == 200
    assert _data(app, "/views/space-status")["screen"]["card"]["live"] is None


def test_a_blocked_person_keeps_layout_editing_with_the_default_colours(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """등급이 내려간 채 남은 새 기준이 배치 편집을 깨지 않는다 — 편집기 · 적용 · 칸 확인 · 편집 중
    화면 묶음은 새 기준 없이 청한 답과 같다."""
    app = _api(fleet)
    _block(monkeypatch)

    def answer(method: str, path: str, query: str) -> tuple[int, Any]:
        sign = "&" if "?" in path else "?"
        body = b'{"epoch": "old"}' if method == "POST" else b""
        got = http(app, method, f"/api/v1{path}{sign}{query}", body=body)
        made = json.loads(got.body)
        return got.status, {name: made.get(name) for name in ("data", "error", "message")}

    for method, path in (
        ("GET", f"/space/floors/{MODULE_FLOOR}/editor"),
        ("GET", "/space/fab/editor"),
        ("GET", "/views/space-status?editing=1"),
        ("POST", f"/space/floors/{MODULE_FLOOR}/apply"),
        ("POST", "/space/fab/apply"),
        ("POST", f"/space/floors/{MODULE_FLOOR}/sheet-check"),
    ):
        plain = answer(method, path, "seed=1")
        assert plain[0] != 403, (path, plain)
        assert answer(method, path, f"{STATE}&seed=1") == plain, path
        assert method == "POST" or plain[0] == 200, (path, plain)


# --------------------------------------------------------------------------- 층 도면
@pytest.mark.parametrize("query", [STATE, GAP])
def test_a_floor_paints_every_unit_by_its_judgement_today(fleet: Path, query: str) -> None:
    """모든 호기의 면 · 글자색이 판정 색이다 — 판정이 없는 호기(반입 전 …)는 `live` 없이 빈 면이다.
    기준일은 준 날과 상관없이 오늘이고 까닭 글이 서며, 도면 지문은 공정구분 때와 같다(색만 바뀐다 —
    배율 · 고른 호기가 남는다)."""
    app = _api(fleet)
    later = (TODAY + timedelta(days=40)).isoformat()
    for floor in FLOORS:
        answer = _floor(app, floor, f"{query}&{AT}&asOf={later}")
        data = answer["editor"]["data"]
        assert data["asOf"] == answer["meta"]["asOf"] == TODAY.isoformat()
        basis = COLOR_BASIS_STATE if query == STATE else COLOR_BASIS_EFFICIENCY
        assert data["asOfPinned"] == space_live.PINNED_NOTES[basis]
        assert answer["meta"]["basis"] == basis
        assert data["epoch"] == _floor(app, floor, "")["editor"]["data"]["epoch"]
        bare = 0
        for item in data["items"]:
            code = item["live"]["code"] if "live" in item else "absent"
            bare += code == "absent"
            assert item["fill"] == tokens.SPACE_LIVE_FILLS[code], item["id"]
            assert item["ink"] == tokens.SPACE_LIVE_INKS[code], item["id"]
            ahead = item["realFrom"] is None or item["realFrom"] > TODAY.isoformat()
            assert not (ahead and "live" in item), item["id"]
        assert bare < len(data["items"]), floor
        assert data["live"]["mark"] == "가상 데이터"


def _split_by_three(master: pd.DataFrame) -> pd.DataFrame:
    """Model 을 공정마다 3대씩 쪼갠 표 — 모듈 묶음은 한 모델이다."""
    units = master["Main 설비"].fillna(master["설비명"])
    place = units.groupby(master["공정소분류"]).transform(lambda names: pd.factorize(names)[0])
    return master.assign(Model=("M" + (place // 3).astype(str)).astype(master["Model"].dtype))


@pytest.mark.parametrize("models", ["kept", "blank", "threes"])
def test_the_legend_faces_add_up_to_the_placed_units(tmp_path: Path, models: str) -> None:
    """층마다 면 칸의 합이 요약의 「배치 N대」 이고 칠한 색마다 그 색의 칸이 있다(배치에 세지 않는
    호기만 쓰는 색은 없다). Model 칸이 비었거나 3대씩 쪼개진 공장도 그대로이고, 들여다볼 설비가 한
    대는 선다."""
    master = test_web_space_editor._edge_master()
    if models == "blank":
        master["Model"] = pd.Series(pd.NA, index=master.index, dtype=master["Model"].dtype)
    if models == "threes":
        master = _split_by_three(master)
    app = _api(_save(tmp_path, master))
    watched = mixed = 0
    for query in (STATE, GAP):
        for floor in FLOORS:
            answer = _floor(app, floor, f"{query}&{AT}")
            entries = answer["editor"]["data"]["legend"]["entries"]
            faces = [entry for entry in entries if entry["look"] == "fill"]
            counts = [float(entry["label"].rsplit(" ", 1)[1].rstrip("대")) for entry in faces]
            placed = re.search(r"배치 ([\d.]+)대", answer["editor"]["data"]["summary"])
            assert placed and sum(counts) == pytest.approx(float(placed[1])), (floor, entries)
            fills = [entry["fill"] for entry in faces]
            assert len(set(fills)) == len(fills)
            assert {item["fill"] for item in _items(answer)} <= set(fills), floor
            watched += sum("watch" in (item.get("live") or {}) for item in _items(answer))
            mixed += sum(entry["look"] == "mixed" for entry in entries)
            for mark in _marks(answer).values():
                if mark is not None:
                    unsure = mark["code"] in ("unknown", "none") or "모델 섞어" in mark["name"]
                    assert mark.get("hatch", False) is unsure
    assert watched >= 1
    assert (mixed > 0) is (models != "kept")


def test_the_cells_say_what_the_box_shows(fleet: Path) -> None:
    """상자 안 글과 빗금 — 대기 「대기」 · 고장 「고장」 · PM 「PM」 · 상태 모름 「?」 + 빗금이고
    가동은 글이 없다. 효율은 들여다볼 설비만 숫자를 적고 판정 안 함이 빗금이다."""
    app = _api(fleet)
    texts = {"run": None, "idle": "대기", "down": "고장", "pm": "PM", "unknown": "?"}
    seen: Counter[str] = Counter()
    for seed in range(4):
        for floor in FLOORS:
            for mark in _marks(_floor(app, floor, f"{STATE}&{AT}&seed={seed}")).values():
                if mark is None:
                    continue
                seen[mark["code"]] += 1
                assert mark.get("text") == texts[mark["code"]]
                assert mark.get("hatch", False) is (mark["code"] == "unknown")
                assert mark["name"] == layer.STATE_LABELS[mark["code"]]
                assert mark["lines"][0] == ["상태", mark["name"]] and "watch" not in mark
            for mark in _marks(_floor(app, floor, f"{GAP}&seed={seed}")).values():
                if mark is None:
                    continue
                seen["watch"] += "watch" in mark
                assert ("text" in mark) is ("watch" in mark)
                if "watch" in mark:
                    assert mark["name"].startswith(f"{mark['text']} · 들여다볼 설비")
                    assert (mark["watch"] == "low") is mark["text"].startswith("−")
                assert mark.get("hatch", False) is (mark["code"] == "none")
    assert all(seen[code] for code in (*texts, "watch")), seen


def test_one_stopped_module_empties_only_its_own_box(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """모듈 묶음(설비 한 대)에서 모듈 하나가 비가동이면 그 상자만 상태가 없고 나머지 모듈은 설비의
    상태를 함께 받는다. 효율은 설비 한 대의 값이라 모두 같다."""
    master = test_web_space_editor._edge_master()
    group = master.loc[master["Main 설비"].eq(test_web_space_editor.EDGE_MODULE_PARENT), "설비명"]
    stopped, *rest = [str(name) for name in group if str(name) != f"SAMPLE-{MODULE_FLOOR}"]

    def downtime(*, anchor_date: date) -> pd.DataFrame:
        made = sample_downtime_schedule(anchor_date=anchor_date)
        made = made.loc[~made["설비명"].isin(group)]
        row = {**made.iloc[0].to_dict(), "설비명": stopped}
        row |= {
            "시작일": pd.Timestamp(TODAY - timedelta(days=1)),
            "종료일": pd.Timestamp(TODAY + timedelta(days=3)),
        }
        return pd.concat([made, pd.DataFrame([row]).astype(made.dtypes.to_dict())])

    monkeypatch.setattr(test_web_space_editor, "sample_downtime_schedule", downtime)
    app = _api(_save(tmp_path, master))
    state = _marks(_floor(app, MODULE_FLOOR, f"{STATE}&{AT}"))
    assert state[stopped] is None
    others = [state[name] for name in rest if state[name] is not None]
    assert len(others) >= 2 and all(mark == others[0] for mark in others)
    gap = _marks(_floor(app, MODULE_FLOOR, GAP))
    assert gap[stopped] is not None and gap[stopped] == gap[rest[0]]


def test_a_dark_screen_carries_the_light_colours_for_paper(fleet: Path) -> None:
    """어두운 화면에서 켠 도면은 칠한 면마다 종이에 쓸 밝은 면 · 글자색을 함께 싣는다 — 없으면 짙은
    면이 그대로 찍힌다. 밝은 화면은 바꿀 것이 없다."""
    app = _api(fleet)
    for query in (f"{STATE}&{AT}", GAP):
        dark = _floor(app, MODULE_FLOOR, f"{query}&theme=dark")
        printed = dark["editor"]["data"]["print"]
        codes = {
            item["fill"]: (item.get("live") or {"code": "absent"})["code"] for item in _items(dark)
        }
        assert len(codes) > 1
        for fill, code in codes.items():
            assert fill == tokens.palette_value("dark", "SPACE_LIVE_FILLS")[code]
            assert printed["recolor"][fill.upper()] == tokens.SPACE_LIVE_FILLS[code], code
            assert printed["inks"][fill.upper()] == tokens.SPACE_LIVE_INKS[code], code
        light = _floor(app, MODULE_FLOOR, query)["editor"]["data"]["print"]
        assert light["recolor"] == {} and light["inks"] == {}


def test_a_floor_without_any_judgement_is_all_blank(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """판정이 하나도 없는 층(모두 반입 전 · 정지 …)도 켠 보기다 — 공정구분 색으로 돌아가지 않고 모두
    빈 면이며 범례는 「상태 없음」 한 칸이다."""
    load = space_live.load

    def empty(context: Any) -> Any:
        live = load(context)
        assert live is not None
        return replace(live, kinds=live.kinds.mask(live.kinds.notna()), mark=lambda _row: None)

    monkeypatch.setattr(space_live, "load", empty)
    data = _floor(_api(fleet), "C1-1F", f"{STATE}&{AT}")["editor"]["data"]
    assert {item["fill"] for item in data["items"]} == {tokens.SPACE_LIVE_FILLS["absent"]}
    faces = [item["label"] for item in data["legend"]["entries"] if item["look"] == "fill"]
    assert faces == ["상태 없음 9대"]


def test_the_overlapping_legend_lines_count_shares_too(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """들여다볼 설비 · 모델 섞어 견줌도 설비지분으로 센다 — 모듈 넷은 한 대다. 모두 짚고 모두 섞은
    층이면 두 줄이 배치 대수와 같다."""
    load = space_live.load

    def every(context: Any) -> Any:
        live = load(context)
        assert live is not None
        all_rows = pd.Series(True, index=live.kinds.index)
        return replace(live, watch=all_rows, mixed=all_rows)

    monkeypatch.setattr(space_live, "load", every)
    data = _floor(_api(fleet), MODULE_FLOOR, GAP)["editor"]["data"]
    assert data["summary"].startswith("배치 6대")
    over = [e["label"] for e in data["legend"]["entries"] if e["look"] in ("watch", "mixed")]
    assert over == ["들여다볼 설비 6대", "모델 섞어 견줌 6대"]


def test_finding_a_unit_while_editing_the_fab_uses_the_day_the_floor_will_draw(
    fleet: Path,
) -> None:
    """FAB 배치 편집 중에는 보기가 쉬어 고른 날의 도면이지만, 「설비 찾기」 로 여는 층은 다시 새
    기준이라 오늘이다 — 후보의 자리도 오늘 것이다."""
    later = TODAY + timedelta(days=40)
    for basis in LIVE_BASES:
        context = space_editor.open_context(
            str(fleet), today=TODAY, as_of=later, basis=basis, editing=True
        )
        assert context.as_of == later and not context.live_active
        assert space_editor.unit_find(context)[0] == TODAY


# --------------------------------------------------------------------------- 시드 · 시각
def test_the_seed_makes_another_world_and_repeats_itself(fleet: Path) -> None:
    app = _api(fleet)
    for query in (f"{STATE}&{AT}", f"{GAP}&{AT}"):
        first = [_marks(_floor(app, floor, query)) for floor in FLOORS]
        zero = [_marks(_floor(app, floor, f"{query}&seed=0")) for floor in FLOORS]
        third = [_marks(_floor(app, floor, f"{query}&seed=3")) for floor in FLOORS]
        assert first == zero != third
        assert third == [_marks(_floor(app, floor, f"{query}&seed=3")) for floor in FLOORS]
    for bad in ("abc", "10000", "-1", "1.5", "%EF%BC%91"):
        status, body = _get(app, f"/space/fab/view?{STATE}&seed={bad}")
        assert (status, body["error"]) == (422, "bad_seed"), bad
        assert body["message"] == "시드는 0 ~ 9999 의 정수입니다."


@pytest.mark.parametrize("query", [STATE, GAP])
def test_another_day_is_another_roster_and_window(fleet: Path, query: str) -> None:
    """자정을 넘긴 서버는 어제의 명단 · 4주 창을 이어 쓰지 않는다 — 앞날을 물은 뒤의 답이 캐시를
    비우고 물은 답과 같다."""
    app = _api(fleet)
    later = (TODAY + timedelta(days=45)).isoformat()

    def ask(day: str) -> list[dict[str, Any]]:
        return [_marks(_floor(app, floor, f"{query}&{AT}&today={day}")) for floor in FLOORS]

    _forget()
    first, second = ask(TODAY.isoformat()), ask(later)
    _forget()
    assert second == ask(later) != first


def test_one_five_minute_slot_is_one_picture(fleet: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """같은 칸의 두 시각은 같은 도면이고 남은 시간만 다르다. 칸이 바뀌면 글이 바뀐다. 효율은 다시
    묻지 않는다. 스위치를 끈 판은 `now` 를 듣지 않는다."""
    app = _api(fleet)

    def ask(query: str) -> tuple[Any, Any]:
        answer = _floor(app, MODULE_FLOOR, query)
        return answer["editor"], answer["meta"]["live"]

    early, late = ask(f"{STATE}&now=09:10"), ask(f"{STATE}&now=09:14")
    assert early[0] == late[0] and early[0]["data"]["live"]["notes"] == ["09:10 에 지은 값"]
    assert (early[1], late[1]) == ({"refreshMs": 300_500}, {"refreshMs": 60_500})
    assert ask(f"{STATE}&now=09:15")[0]["data"]["live"]["notes"] == ["09:15 에 지은 값"]
    assert ask(f"{GAP}&now=09:10")[1] == {"refreshMs": None}
    fab = _data(app, f"/space/fab/view?{STATE}&now=09:14")
    assert fab["meta"]["live"] == late[1] and fab["editor"]["data"]["live"]["kind"] == "state"
    for bad in ("9:10", "24:00", "09:60", "0910"):
        status, body = _get(app, f"/space/fab/view?{STATE}&now={bad}")
        assert (status, body["error"]) == (422, "bad_now"), bad
        assert body["message"] == "시각은 09:10 꼴입니다."
    monkeypatch.delenv(space_editor.TODAY_QUERY_ENV)
    monkeypatch.setattr(space_live, "_now", lambda: datetime(2026, 12, 16, 21, 33, 20, tzinfo=KST))
    real = ask(f"{STATE}&now=09:10")
    assert real[0]["data"]["live"]["notes"] == ["21:30 에 지은 값"]
    assert real[1] == {"refreshMs": 100_500}


def test_the_refresh_wait_survives_a_slot_passing_during_the_work(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """셈하는 사이 칸이 넘어가면(자정을 넘겨도) 바닥 값 1초다 — 음수도 하루도 아니다."""
    context = space_editor.open_context(
        str(fleet), today=TODAY, as_of=None, basis=COLOR_BASIS_STATE
    )
    for start, end in (((9, 14, 59), (9, 15, 2)), ((23, 59, 58), (0, 0, 1))):
        context.extras.clear()
        clock = [datetime(2026, 12, 16, *moment, tzinfo=KST) for moment in (start, end)]
        monkeypatch.setattr(space_live, "_now", lambda clock=clock: clock.pop(0))
        assert space_live.load(context) is not None
        assert space_live.meta(context) == {"refreshMs": 1_000}


def test_the_note_is_korean_time_on_a_utc_server(
    fleet: Path,
    utc_server: None,  # noqa: F811
) -> None:
    """서버 시각대가 UTC 여도 「… 에 지은 값」 은 한국 시각의 5분 칸이다."""

    def slot() -> str:
        korean = datetime.now(timezone.utc) + timedelta(hours=9)
        return f"{korean:%H}:{korean.minute // 5 * 5:02d} 에 지은 값"

    app = _api(fleet)
    before = slot()
    (note,) = _floor(app, MODULE_FLOOR, STATE)["editor"]["data"]["live"]["notes"]
    assert note in {before, slot()}


# --------------------------------------------------------------------------- 거름 · FAB
@pytest.mark.parametrize("query", [STATE, GAP])
def test_the_process_filter_only_drops_units(fleet: Path, query: str) -> None:
    """공정 거름은 호기 수만 줄인다 — 남은 호기의 판정은 그대로다(무리는 늘 설비 전체). 거른 물음을
    먼저 해도 그렇다(명단 캐시에 거른 표가 남지 않는다)."""
    app = _api(fleet)
    process = f"process={quote('Die Attach')}"
    _forget()
    some = _marks(_floor(app, MODULE_FLOOR, f"{query}&{AT}&{process}"))
    whole = _marks(_floor(app, MODULE_FLOOR, f"{query}&{AT}"))
    assert 0 < len(some) < len(whole)
    assert some == {name: whole[name] for name in some}


def test_the_fab_blocks_say_one_line_each(fleet: Path) -> None:
    """층 블록 셋째 줄 — 그 층 도면의 범례와 같은 대수다. 호기 없는 층 · 비활성 층에는 줄이 없다."""
    app = _api(fleet)
    for query in (STATE, GAP):
        data = _data(app, f"/space/fab/view?{query}&{AT}")["editor"]["data"]
        lines = {name: stat["short"] for name, stat in data["linkStats"].items() if "short" in stat}
        shown = [floor for floor in FLOORS if floor != "-".join(INACTIVE)]
        assert list(lines) == [floor.replace("-", " ") for floor in shown]
        for floor in shown:
            entries = _floor(app, floor, f"{query}&{AT}")["editor"]["data"]["legend"]["entries"]
            labels = [entry["label"] for entry in entries]
            if query == STATE:
                said = [name for name in labels if name.split(" ")[0] in ("고장", "PM")]
                nothing = "고장 · PM 없음"
            else:
                said = [name for name in labels if name.startswith("들여다볼 설비")]
                nothing = "들여다볼 설비 없음"
            assert lines[floor.replace("-", " ")] == (" · ".join(said) or nothing), floor


def test_the_fab_line_never_calls_an_unseen_floor_clean(fleet: Path) -> None:
    """「없음」 은 본 층에서만 하는 말이다 — 상태 모름 · 판정 안 함뿐인 층에는 줄이 없다."""
    key = ("C1", "1F")
    for basis, code, nothing in (
        (COLOR_BASIS_STATE, "unknown", "고장 · PM 없음"),
        (COLOR_BASIS_EFFICIENCY, "none", "들여다볼 설비 없음"),
    ):
        context = space_editor.open_context(str(fleet), today=TODAY, as_of=None, basis=basis)
        live = space_live.load(context)
        assert live is not None
        quiet = replace(
            live,
            kinds=live.kinds.mask(live.kinds.notna(), code),
            watch=pd.Series(False, index=live.watch.index),
        )
        assert space_live.fab_lines(context, quiet) == {}
        counted = context.rows["counted"]
        (one, *_) = counted.index[counted["동"].eq(key[0]) & counted["층"].eq(key[1])]
        kinds = quiet.kinds.copy()
        kinds.at[one] = "run" if basis == COLOR_BASIS_STATE else "mid"
        assert space_live.fab_lines(context, replace(quiet, kinds=kinds)) == {key: nothing}


# --------------------------------------------------------------------------- 원천 · 저장 · 빈 화면
def test_a_real_source_only_takes_the_mark_away(
    fleet: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """원천이 「앱이 지은 값이 아님」 을 말하면 표지만 사라진다 — 판정 · 범례는 같은 길이다."""
    app = _api(fleet)
    before = _floor(app, MODULE_FLOOR, f"{STATE}&{AT}")
    read = space_virtual_source.read_states
    monkeypatch.setattr(
        space_virtual_source,
        "read_states",
        lambda machines, at, *, seed=0: replace(read(machines, at, seed=seed), virtual=False),
    )
    after = _floor(app, MODULE_FLOOR, f"{STATE}&{AT}")
    assert (before["editor"]["data"]["live"]["mark"], after["editor"]["data"]["live"]["mark"]) == (
        "가상 데이터",
        "",
    )
    assert _items(after) == _items(before)
    card = _data(app, f"/views/space-status?{STATE}&{AT}")["screen"]["card"]
    assert card["live"]["picked"]["mark"] is None
    assert card["live"]["picked"]["remake"]["lock"] is None


def test_a_real_source_never_points_inside_a_mixed_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """모델 칸이 빈 공장의 섞은 무리에서 짚는 것은 앱이 지은 값일 때만이다 — 실제 원천이면
    모델끼리의 차이가 설비의 차이로 읽힌다. 칠한 구간과 대수는 그대로다."""
    master = test_web_space_editor._edge_master()
    master["Model"] = pd.Series(pd.NA, index=master.index, dtype=master["Model"].dtype)
    app = _api(_save(tmp_path, master))

    def seen() -> tuple[int, list[list[str]]]:
        _forget()
        answers = [_floor(app, floor, GAP) for floor in FLOORS]
        entries = [answer["editor"]["data"]["legend"]["entries"] for answer in answers]
        faces = [[e["label"] for e in one if e["look"] in ("fill", "mixed")] for one in entries]
        marks = [mark for answer in answers for mark in _marks(answer).values()]
        return sum("watch" in (mark or {}) for mark in marks), faces

    made_up = seen()
    read = space_virtual_source.read_efficiency
    monkeypatch.setattr(
        space_virtual_source,
        "read_efficiency",
        lambda *asked, seed=0: replace(read(*asked, seed=seed), virtual=False),
    )
    real = seen()
    assert made_up[0] > 0 and real == (0, made_up[1])


def test_one_module_reads_the_source() -> None:
    """가상 원천을 들이는 자리는 창구 한 줄이다 — 실제 원천이 붙을 때 바꿀 곳이 하나다."""
    found: list[str] = []
    for root in ("src", "app_pages", "scripts"):
        for path in sorted((PROJECT_ROOT / root).rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom):
                    names = [f"{node.module}.{alias.name}" for alias in node.names]
                elif isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                else:
                    continue
                if any("space_virtual_source" in name for name in names):
                    found.append(path.relative_to(PROJECT_ROOT).as_posix())
    assert found == ["src/capa_simulation/api/space_live.py"]


def test_nothing_is_written(fleet: Path) -> None:
    """켜고 다시 만들어도 두 DB 파일과 그 폴더가 그대로다."""
    app = _api(fleet)
    paths = (f"/space/floors/{MODULE_FLOOR}/view", "/space/fab/view", "/views/space-status")

    def files() -> dict[str, tuple[int, int]]:
        return {
            path.name: (path.stat().st_size, path.stat().st_mtime_ns)
            for path in fleet.parent.rglob("*")
            if path.is_file()
        }

    for path in paths:
        _data(app, path)
    before = files()
    assert fleet.name in before
    for path in paths:
        for query in (STATE, GAP, f"{STATE}&seed=7", f"{GAP}&seed=7"):
            _data(app, f"{path}?{query}")
    assert files() == before


def test_a_screen_without_units_answers_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """호기 없는 화면은 새 기준을 청해도 청하지 않은 답과 같다 — 선택지도 표지도 없다."""
    database = _empty_db(tmp_path, "empty")
    monkeypatch.setattr(settings, "DUCKDB_PATH", database.with_name("empty_simulation.duckdb"))
    app = _api(database)
    for path in ("/space/floors/C1-1F/view", "/space/fab/view", "/views/space-status"):
        plain, asked = _data(app, path), _data(app, f"{path}?{STATE}&seed=3")
        for answer in (plain, asked):
            answer["meta"].pop("stamp", None)
        assert asked == plain, path
        assert "live" not in set(_keys_in(plain.get("screen", {}).get("card", {})))
