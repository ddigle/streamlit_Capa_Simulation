# Purpose: 표준 목표가 공용 공정으로 주차 표 · CSV 만 좁히는 것(카드 · 프리셋 · 양식 그대로)을 본다.

"""표준 목표 창구 — 공정 공유 2차(설계 규칙 UI-LAY-02 ③ 「저장 기본값은 건드리지 않는다」).

- 공용 공정(질의 `process` · `origin`)은 카드 「공정 필터」 안에서 주차 표 · 주차 CSV 줄만 남긴다 —
  카드를 그 공정 하나로 고른 CSV 와 바이트까지 같다.
- 카드 값 · 공용 기본값 배지 · 리비전 프리셋 · 상태 알림(ST-17 빈칸) · 붙여넣기 양식 · 로직 분석은
  그대로다.
- 사이드바 「공정」 줄의 선택지는 카드가 고른 공정이다. 카드 밖 공용 공정은 걸리지 않고 「이 화면에
  없음」 이다.
- 줄은 주차 표가 선 회차에만 선다 — 로직 분석 · 저장된 가용대수 없음에는 이 값이 결과를 바꾸지 않아
  세우지 않는다.
- 계산이 멈춘 회차의 줄은 잠긴다 — 공정 선택지 앞에서 멈추든 주차 계산에서 멈추든 같다.
- 고르지 않은 공정의 오류는 공용 공정으로 좁힌 표 · CSV 를 막지 않는다(카드로 그 공정만 고른 때와
  같다).
"""

from __future__ import annotations

import csv
import io
import json
from typing import Any
from urllib.parse import quote

import pytest
from asgi_driver import http
from test_web_standard_target import BASE, _json
from test_web_standard_target import host as target_host  # noqa: F401 — 준비(host)

from capa_simulation.api import calc_entry
from capa_simulation.api import standard_target_view as view

METRIC = f"metric={quote('대당 일 Capa')}"


@pytest.fixture(scope="module")
def host(target_host: Any) -> Any:  # noqa: F811 — 들인 픽스처
    return target_host


def _open(app: Any, *query: str) -> dict[str, Any]:
    status, body = _json(app, "?".join((BASE, "&".join((METRIC, *query)))))
    assert status == 200, body
    return dict(body["data"])


def _csv(app: Any, *query: str) -> bytes:
    response = http(app, "GET", "?".join((f"{BASE}/weekly.csv", "&".join((METRIC, *query)))))
    assert response.status == 200
    return bytes(response.body)


def _processes(body: bytes) -> list[str]:
    rows = list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))
    return list(dict.fromkeys(row["공정"] for row in rows if row["공정"]))


def _card(processes: list[str]) -> str:
    return f"processes={quote(json.dumps(processes))}"


def test_the_shared_process_narrows_the_table_and_the_csv_only(host: Any) -> None:
    plain = _open(host)
    options = [item["value"] for item in plain["view"]["filter"]["options"]]
    drawn = _processes(_csv(host))
    assert len(drawn) >= 3
    other = drawn[1]
    shared = (f"process={quote(other)}", "origin=HOME")
    narrowed = _open(host, *shared)
    csv_body = _csv(host, *shared)
    assert _processes(csv_body) == [other]
    assert csv_body == _csv(host, _card([other]))
    groups = {row["group"] for row in narrowed["view"]["body"]["table"]["rows"]}
    assert len(groups) == 1
    row = narrowed["view"]["process"]["row"]
    assert (row["value"], row["accent"], row["status"]) == (
        row["texts"][options.index(other)],
        True,
        {"text": "HOME 에서"},
    )
    assert (row["options"], row["selected"], row["missing"]) == (options, [other], [])
    # 카드 값 · 배지 · 프리셋 · 나머지 화면 값과 덩이(주차 CSV 밖 — 알림까지)는 글자까지 같다.
    for key in plain["view"]:
        if key not in ("body", "process"):
            assert narrowed["view"][key] == plain["view"][key], key
    for name, block in plain["blocks"].items():
        if name != "standard_target_capa/weekly.csv":
            assert narrowed["blocks"][name] == block, name
    assert narrowed["view"]["body"]["csv"] == plain["view"]["body"]["csv"]


def test_a_shared_process_outside_the_card_pick_leaves_the_table(host: Any) -> None:
    drawn = _processes(_csv(host))
    picked, outside = drawn[0], drawn[-1]
    card = _card([picked])
    shown = _open(host, card, f"process={quote(outside)}", "origin=HOME")
    assert shown["view"]["filter"]["selected"] == [picked]
    row = shown["view"]["process"]["row"]
    assert (row["options"], row["selected"], row["missing"]) == ([picked], [], [outside])
    assert (row["value"], row["icon"], row["status"]) == ("전체 1공정", "filter_alt_off", None)
    assert _csv(host, card, f"process={quote(outside)}") == _csv(host, card)
    # 걸린 공정 하나 · 없는 공정 하나가 섞이면 걸린 것만 좁힌다.
    both = _open(host, _card(drawn[:2]), f"process={quote(picked)}", f"process={quote(outside)}")
    row = both["view"]["process"]["row"]
    assert (row["selected"], row["missing"], row["icon"]) == ([picked], [outside], "filter_alt")


def test_the_paste_template_and_the_logic_analysis_keep_the_card_pick(host: Any) -> None:
    drawn = _processes(_csv(host))
    card, shared = _card(drawn[:2]), f"process={quote(drawn[0])}"
    plain = http(host, "GET", f"{BASE}/template.csv?{card}")
    marked = http(host, "GET", f"{BASE}/template.csv?{card}&{shared}")
    assert plain.status == marked.status == 200 and plain.body == marked.body
    logic = f"metric={quote('로직 분석')}"
    _status, before = _json(host, f"{BASE}?{logic}&{card}")
    _status, after = _json(host, f"{BASE}?{logic}&{card}&{shared}")
    assert after["data"]["view"]["body"] == before["data"]["view"]["body"]


def test_the_row_stands_only_with_the_weekly_table(host: Any) -> None:
    """이 값이 결과를 바꾸지 않는 본문에는 조건 줄을 세우지 않는다 — 머리 칩 · 탭 표지가 읽는
    선택지는 화면 단위라 그대로 싣는다."""
    drawn = _processes(_csv(host))
    asked = f"{_card(drawn[:2])}&process={quote(drawn[0])}&origin=HOME"
    for metric, kind in (("로직 분석", "logic"), ("가용대수", "empty"), ("대당 일 Capa", "weekly")):
        _status, body = _json(host, f"{BASE}?metric={quote(metric)}&{asked}")
        shown = body["data"]["view"]
        assert shown["body"]["kind"] == kind
        assert (shown["process"]["row"] is not None) == (kind == "weekly"), metric
        assert shown["process"]["options"] == drawn[:2]


def test_a_stop_before_the_choices_locks_the_row(
    host: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capa_simulation.services import month_filter

    def stop(*_args: Any, **_kwargs: Any) -> Any:
        raise ValueError("달 범위를 읽지 못함")

    monkeypatch.setattr(month_filter, "available_month_range", stop)
    shown = _open(host, "process=Mold")
    row = shown["view"]["process"]["row"]
    assert (row["value"], row["disabled"], row["options"]) == ("계산 멈춤", True, [])

    def missing(*_args: Any, **_kwargs: Any) -> Any:
        raise calc_entry.NoRevision

    monkeypatch.setattr(calc_entry, "open_source", missing)
    shown = _open(host)
    row = shown["view"]["process"]["row"]
    line = shown["blocks"]["standard_target_capa/error"]["line"]
    assert line and (row["value"], row["disabled"]) == (line, True)


@pytest.fixture
def broken_first(host: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """주차 표 첫 공정 소요대수가 음수인 회차 — 그 공정이 든 주차 계산만 멈춘다. 내는 값은 첫 ·
    둘째 공정이다."""
    from capa_simulation.services import simulation_cache as cache

    kept = (
        cache.get_weekly_standard_target_capacity,
        cache.get_all_process_standard_target,
    )
    first, second = _processes(_csv(host))[:2]
    split = cache.get_standard_target_split

    def negative(*args: Any, **kwargs: Any) -> Any:
        prepared, rows = split(*args, **kwargs)
        prepared = prepared.copy()
        row = prepared.index[prepared["공정"].eq(first)][0]
        prepared.loc[row, "소요대수"] = -1.0
        return prepared, rows

    monkeypatch.setattr(cache, "get_standard_target_split", negative)
    for kind in kept:
        kind.clear()
    yield first, second
    for kind in kept:
        kind.clear()


def test_a_stop_in_the_weekly_calculation_locks_the_row(host: Any, broken_first: Any) -> None:
    first, _second = broken_first
    for shared in ((), (f"process={quote(first)}", "origin=HOME")):
        shown = _open(host, *shared)
        assert shown["view"]["body"] == {"kind": "error"}
        row = shown["view"]["process"]["row"]
        assert (row["value"], row["disabled"], row["options"]) == ("계산 멈춤", True, [])
        assert (row["accent"], row["status"], row["missing"]) == (False, None, [])
        # 카드 「공정 필터」 는 그대로 고를 수 있다 — 멈춘 공정을 빼고 다시 셀 길이다.
        assert shown["view"]["filter"]["options"]


def test_an_error_of_another_process_leaves_the_narrowed_table(
    host: Any, broken_first: Any
) -> None:
    first, second = broken_first
    shared = (f"process={quote(second)}", "origin=HOME")
    shown = _open(host, *shared)
    assert shown["view"]["body"]["kind"] == "weekly"
    assert shown["view"]["process"]["row"]["status"] == {"text": "HOME 에서"}
    assert _csv(host, *shared) == _csv(host, _card([second]))
    # 걸린 공정 가운데 멈춘 공정이 있으면 지금처럼 멈춘다.
    stopped = http(host, "GET", f"{BASE}/weekly.csv?{METRIC}&process={quote(first)}")
    assert stopped.status == 409


@pytest.fixture
def missing(monkeypatch: pytest.MonkeyPatch) -> list[set[str]]:
    """창구가 센 빈칸(ST-17) 공정 — 요청마다 하나."""
    seen: list[set[str]] = []
    weekly_result = view.weekly_result

    def noted(opened: view.Opened) -> view.WeeklyResult:
        done = weekly_result(opened)
        seen.append(set(done.missing["공정"]))
        return done

    monkeypatch.setattr(view, "weekly_result", noted)
    return seen


def test_the_missing_list_counts_the_card_processes(host: Any, missing: list[set[str]]) -> None:
    drawn = _processes(_csv(host))
    _open(host, _card(drawn[:2]), f"process={quote(drawn[0])}")
    assert missing[-1] == set(drawn[:2])


def test_the_missing_list_of_a_stopped_card_counts_the_shown_processes(
    host: Any, broken_first: Any, missing: list[set[str]]
) -> None:
    """카드가 고른 공정 가운데 멈춘 공정이 있으면 빈칸을 셀 수 없다 — 표에 선 공정만 센다."""
    first, second = broken_first
    _open(host, _card([first, second]), f"process={quote(second)}")
    assert missing[-1] == {second}


def test_the_query_reads_the_shared_process_apart_from_the_card() -> None:
    params = view.parse_params({"processes": '["A"]', "process": "B", "origin": "HOME"})
    assert (params.processes, params.shared, params.origin) == (("A",), ("B",), "HOME")
    assert view.parse_params({}).shared == ()
