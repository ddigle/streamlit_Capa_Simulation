# Purpose: 새 화면 「공정」 줄 덩이 한 함수(여러 개 · 하나 · 멈춤)와 따라가는 화면 선언을 지킨다.

"""공용 공정 줄 덩이(`api/shared_process_row.process_row`) — 공정 공유 2차.

- 여러 개 따라감 줄은 있던 화면(가용설비 Main — 지금 `render_process_filter` 와 같은 글)과 같은 값 ·
  출처 · 강조 · 없는 공정이다.
- 하나 고름 줄은 강조 · 출처를 달지 않는다(브라우저가 단다). 공정이 아닌 선택지(「전체 합계」)는
  선택지 목록에 들지 않는다.
- 멈춘 줄은 잠긴 채 선택지가 없다.
- 새 화면의 따라가는 화면 선언(`state/sharedProcess.ts FOLLOWERS`)은 지금 앱 선언
  (`shared_process.FOLLOWERS`)에 2차 화면만 더한 것이다.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from capa_simulation import shared_process
from capa_simulation.api import available_equipment_view
from capa_simulation.api.shared_process_row import MULTI, SINGLE, picker_texts, process_row

NAMES = {"Mold": "몰드", "Underfill": "Underfill", "PMC": "PMC"}
OPTIONS = ["Mold", "Underfill", "PMC"]
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _text(value: object) -> str:
    return NAMES.get(str(value), str(value))


@pytest.mark.parametrize(
    ("shared", "origin"),
    [
        ((), None),
        (("Mold",), "HOME"),
        (("PMC", "Mold"), "HOME"),
        (("Mold", "없는 공정"), "가용설비"),
        (("없는 공정",), "HOME"),
    ],
)
def test_the_multi_row_says_what_the_main_row_says(
    shared: tuple[str, ...], origin: str | None
) -> None:
    row = process_row(OPTIONS, _text, screen="가용설비", shared=shared, origin=origin)
    hits = [option for option in OPTIONS if option in shared]
    main = available_equipment_view.process_row(OPTIONS, hits, shared, _text, origin)
    same = ("slug", "name", "screen", "status", "value", "icon", "disabled", "accent", "help")
    assert {key: row[key] for key in same} == {key: main[key] for key in same}
    for key in ("options", "texts", "selected", "missing"):
        assert row[key] == main[key], key
    assert row["mode"] == MULTI


def test_the_single_row_leaves_the_accent_to_the_browser_and_keeps_the_total_apart() -> None:
    row = process_row(
        OPTIONS, _text, screen="Static 대비 일정", mode=SINGLE, selected="Mold", whole="전체 합계"
    )
    assert (row["value"], row["selected"], row["whole"]) == ("몰드", ["Mold"], "전체 합계")
    assert (row["accent"], row["status"], row["from"]) == (False, None, "{origin} 에서")
    assert "전체 합계" not in row["options"]
    total = process_row(OPTIONS, _text, screen="s", mode=SINGLE, selected=None, whole="전체 합계")
    assert (total["value"], total["selected"]) == ("전체 합계", [])
    gone = process_row(OPTIONS, _text, screen="s", mode=SINGLE, selected="없는 공정")
    assert gone["selected"] == []


def test_the_stopped_row_is_locked_without_choices() -> None:
    row = process_row(OPTIONS, _text, screen="표준 목표", shared=("Mold",), stopped="계산 멈춤")
    assert (row["value"], row["disabled"], row["accent"]) == ("계산 멈춤", True, False)
    assert (row["options"], row["selected"], row["missing"]) == ([], [], [])


def test_the_picker_texts_are_the_calculation_result_board() -> None:
    from capa_simulation.api.calculation_result_view import PICKER_TEXTS

    assert picker_texts() == {"title": "공정", "icon": "filter_alt", **PICKER_TEXTS}


def test_the_react_followers_are_the_current_ones_and_the_second_round() -> None:
    """지금 앱 선언은 그대로다 — 2차는 새 화면에만 짓고 지금 앱 모듈에 줄을 더하지 않는다."""
    source = (PROJECT_ROOT / "frontend" / "src" / "state" / "sharedProcess.ts").read_text("utf-8")
    block = source.split("export const FOLLOWERS", 1)[1].split("\n}", 1)[0]
    declared = {
        screen: (name, mode)
        for screen, name, mode in re.findall(
            r"^  (\w+): \{ name: '([^']+)', mode: '(\w+)' \}", block, flags=re.MULTILINE
        )
    }
    current = {Path(page).stem: follower for page, follower in shared_process.FOLLOWERS.items()}
    assert {key: declared[key] for key in current} == current
    assert {key: value for key, value in declared.items() if key not in current} == {
        "required_shortening": ("필요 단축 일정", "single"),
        "standard_target_capa": ("표준 목표", "multi"),
    }
