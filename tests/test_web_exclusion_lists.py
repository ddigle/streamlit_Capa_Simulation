# Purpose: 새 서버 소요대수 제외 목록 쌍둥이가 지금 앱 목록 짓기와 같은 목록 · 알림을 내는지 본다.

"""소요대수 제외 목록 쌍둥이(`api/exclusion_lists`).

지금 앱 파일(`components/required_exclusion_notice`)은 고치지 않으므로(보드 6) 새 서버는 같은 짓기를
세션 칸 없이 따로 둔다. 같은 입력에서 지금 함수(고침 꼬리 = 세션 판정)와 쌍둥이(고침 꼬리 =
`unsaved`)가 같은 목록(이름 · 프레임 · 칸 · 파일 이름 · 풍선 · 알림 표)과 같은 상태 알림(ST-15 ·
ST-21 · ST-22 의 모든 인자)을 내는지, 쌍둥이는 세션 칸을 읽지 않고 위젯 열쇠를 싣지 않는지 본다.
값은 합성.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from capa_simulation import alerts
from capa_simulation.api import exclusion_lists as twin
from capa_simulation.components import edit_file_tail
from capa_simulation.components import required_exclusion_notice as current
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.components.state_alerts import AlertScope
from capa_simulation.services.required_equipment import (
    PKG_UNCOUNTED_REASON,
    RESULT_DIMENSIONS,
    UNROUTED_KEY_MISMATCH_REASON,
    UNROUTED_REASON_COLUMN,
    UNROUTED_UNUSED_REASON,
)
from capa_simulation.services.route_load_exceptions import ROUTE_LOAD_BASIS_MISSING_REASON

SCOPE = AlertScope({"demo": "scope"}, "데모 범위")


def _route_rows(reason: str, count: int, load: float = 1.0) -> list[dict[str, Any]]:
    return [
        {
            **{column: f"DEMO-{column}-{n}" for column in RESULT_DIMENSIONS},
            "부하량": load if n % 2 == 0 else 0.0,
            "제외사유": reason,
        }
        for n in range(count)
    ]


def _required(big: str | None = None) -> pd.DataFrame:
    """경로 쪽 제외 — 대당 Capa 없음 · PKG Buffer 밖 · 부하 예외 바탕 없음. `big` 사유만 알림 표
    상한을 넘겨 본문 목록 쪽 글을 낸다."""
    sizes = {"대당 Capa 없음": 3, PKG_UNCOUNTED_REASON: 2, ROUTE_LOAD_BASIS_MISSING_REASON: 1}
    rows = [
        row
        for reason, size in sizes.items()
        for row in _route_rows(reason, alerts.TABLE_ROW_LIMIT + 1 if reason == big else size)
    ]
    return pd.DataFrame(rows)


def _plan_side() -> tuple[pd.DataFrame, pd.DataFrame]:
    keys = {"생산계획년월": 202612, "제품정보": "DEMO-P", "Stack": "1", "CUSTOM": "DEMO"}
    load = pd.DataFrame([{**keys, "WF 구분": "DEMO", "누락 기준정보": "RQ_YIELD"}])
    unrouted = pd.DataFrame(
        [
            {**keys, "양산구분": "DEMO", "부하량": 1.0, UNROUTED_REASON_COLUMN: reason}
            for reason in (UNROUTED_KEY_MISMATCH_REASON, UNROUTED_UNUSED_REASON)
        ]
    )
    return load, unrouted


def _recorded(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, dict[str, Any]]]:
    calls: list[tuple[str, dict[str, Any]]] = []

    def record(code: str, **kwargs: Any) -> None:
        calls.append((code, kwargs))

    monkeypatch.setattr(alerts, "state", record)
    return calls


def _same_lists(left: tuple[Any, ...], right: tuple[Any, ...]) -> None:
    assert len(left) == len(right)
    for one, two in zip(left, right, strict=True):
        assert one.title == two.title
        assert one.frame.equals(two.frame), one.title
        assert list(one.dimensions) == list(two.dimensions)
        assert (one.file_name, dict(one.column_help)) == (two.file_name, dict(two.column_help))
        # 열쇠는 지금 함수의 위젯 key 다 — 위젯을 세우지 않는 쌍둥이는 싣지 않는다(같은 키를 두
        # 모듈이 적지 않는다 — AGENTS 14-5).
        assert one.key.startswith("download_") and two.key == twin.NO_WIDGET
        assert one.table == two.table, one.title


def _session_says(monkeypatch: pytest.MonkeyPatch, unsaved: bool) -> None:
    """지금 함수의 고침 꼬리 판정(세션 칸)을 그 값으로 — 세션 칸 대신."""
    monkeypatch.setattr(edit_file_tail, "has_unsaved_scenario_changes", lambda: unsaved)


@pytest.mark.parametrize("unsaved", [False, True])
@pytest.mark.parametrize("big", [None, "대당 Capa 없음", PKG_UNCOUNTED_REASON])
def test_the_route_side_lists_and_alerts_match_the_current_function(
    monkeypatch: pytest.MonkeyPatch, unsaved: bool, big: str | None
) -> None:
    calls = _recorded(monkeypatch)
    _session_says(monkeypatch, unsaved)
    frame = _required(big)
    common: dict[str, Any] = {
        "scope": SCOPE,
        "tab": "소요대수",
        "display_order": None,
        "labels": ProcessLabels(),
        "file_suffix": "202601_202612",
    }

    made = current.alert_required_exclusions(frame, **common)
    current_calls = list(calls)
    calls.clear()
    built = twin.alert_required_exclusions(frame, **common, unsaved=unsaved)

    _same_lists(made, built)
    assert [code for code, _ in current_calls] == ["ST-15", "ST-21", "ST-22"]
    assert calls == current_calls
    assert all(item.file_name.endswith("_unsaved.csv") is unsaved for item in built)


@pytest.mark.parametrize("unsaved", [False, True])
def test_the_plan_side_lists_match_the_current_function(
    monkeypatch: pytest.MonkeyPatch, unsaved: bool
) -> None:
    _session_says(monkeypatch, unsaved)
    load, unrouted = _plan_side()
    common: dict[str, Any] = {
        "display_order": None,
        "labels": ProcessLabels(),
        "file_suffix": "Full_Period",
    }

    made = current.plan_exclusion_lists(load, unrouted, **common)
    built = twin.plan_exclusion_lists(load, unrouted, **common, unsaved=unsaved)

    _same_lists(made, built)
    assert [item.title for item in built] == [current.LOAD_EXCLUSION_TITLE, current.UNROUTED_TITLE]
    assert len(built[1].frame) == 1, "고칠 것만(쓰지 않는 조합은 뺌)"
    assert twin.plan_exclusion_lists(None, None, **common, unsaved=unsaved) == ()


def test_the_twin_never_reads_the_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """쌍둥이는 세션 판정을 부르지 않는다(지금 함수는 부른다 — 그물이 헛돌지 않는지 함께 본다)."""
    asked: list[str] = []

    def ask() -> bool:
        asked.append("asked")
        return False

    monkeypatch.setattr(edit_file_tail, "has_unsaved_scenario_changes", ask)
    _recorded(monkeypatch)
    load, unrouted = _plan_side()
    builders: list[Callable[[], object]] = [
        lambda: twin.plan_exclusion_lists(
            load,
            unrouted,
            display_order=None,
            labels=ProcessLabels(),
            file_suffix="x",
            unsaved=True,
        ),
        lambda: twin.alert_required_exclusions(
            _required(),
            scope=SCOPE,
            tab="소요대수",
            display_order=None,
            labels=ProcessLabels(),
            file_suffix="x",
            unsaved=False,
        ),
    ]
    for build in builders:
        build()
    assert asked == []
    current.plan_exclusion_lists(
        load, unrouted, display_order=None, labels=ProcessLabels(), file_suffix="x"
    )
    assert asked, "지금 함수는 세션 판정을 부른다 — 대역이 닿는 자리가 맞다"


def test_the_twin_reads_its_texts_from_the_current_module() -> None:
    """목록 이름 · 풍선 · 칸 차례는 지금 모듈의 것 그대로를 읽는다(쌍둥이에 따로 두지 않는다)."""
    source = Path(twin.__file__).read_text(encoding="utf-8")
    for name in (
        "LOAD_EXCLUSION_TITLE",
        "UNROUTED_TITLE",
        "REQUIRED_EXCLUSION_TITLE",
        "PKG_UNCOUNTED_TITLE",
        "ROUTE_BASIS_MISSING_TITLE",
        "LOAD_EXCLUSION_HELP",
        "UNROUTED_HELP",
    ):
        assert getattr(twin, name) is getattr(current, name), name
        assert f'{name} = "' not in source and f"{name}: Final" not in source, name
