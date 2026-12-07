# Purpose: 받은 알림 표지에 딸린 표의 공정(processes)이 실리는지와 공정 없는 표지는 그대로인지 본다.

"""개편 1차 views-14 — Alarm 판 「공정」 거르기의 서버 몫.

`alert_capture.captured` 가 받은 표지마다 딸린 표(`tables`)의 「공정」 칸 값을 뽑아 `processes`
(원래 이름 · 표시명 · 그 공정 줄 수)로 붙인다. 공정 칸이 없는 표지 · 표 없는 사건(예 쌍 옮김
SB-14 — `api/pair_move._note`)에는 붙이지 않는다. 지문이 견주는 알림 칸(`ALERT_FIELDS`)은 그대로다.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from capa_simulation import alerts
from capa_simulation.api import alert_capture, pair_move
from capa_simulation.components.state_alerts import alert_table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from fp_core import ALERT_FIELDS  # noqa: E402


def _frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "공정": ["DEMO-공정 B", "DEMO-공정 A", "DEMO-공정 B", "DEMO-공정 B", None],
            "호기": ["DEMO-EQ-01", "DEMO-EQ-02", "DEMO-EQ-03", "DEMO-EQ-04", "DEMO-EQ-05"],
        }
    )


def test_captured_notes_carry_the_processes_of_their_tables() -> None:
    """DEMO-공정 B 가 세 줄 든 표를 단 표지는 processes 에 B(3) · A(1) — 처음 나온 차례, 빈 값은 뺌.
    표 없는 표지에는 칸이 없다. 화면 · 주소 채우기는 그대로다."""
    table = alert_table(_frame(), title="딸린 표", file_name="demo.csv")
    assert table is not None
    with alert_capture.captured("산출 결과", "calculation_result") as notes:
        alerts.state(
            "ST-21", scope={"x": 1}, content=3, active=True, text="짧은 글", tables=[table]
        )
        alerts.state("ST-21", scope={"x": 2}, content=4, active=True, text="표 없는 글")
    with_table, bare = notes
    assert with_table["processes"] == [
        {"name": "DEMO-공정 B", "label": "DEMO-공정 B", "rows": 3},
        {"name": "DEMO-공정 A", "label": "DEMO-공정 A", "rows": 1},
    ]
    assert "processes" not in bare
    assert (with_table["page"], with_table["href"]) == ("산출 결과", "calculation_result")
    assert "processes" not in ALERT_FIELDS


def test_process_labels_follow_the_shown_names_and_other_columns_are_ignored() -> None:
    """표시명이 있으면 label 은 표시명(원래 이름은 name), 공정 칸이 없는 표는 셈 밖."""
    note = {
        "tables": [
            {
                "columns": ["호기", "공정"],
                "rows": [["DEMO-EQ-01", "P-B"], ["DEMO-EQ-02", "P-B"], ["DEMO-EQ-03", " "]],
                "shown": {"공정": {"P-B": "DEMO-공정 B"}},
            },
            {"columns": ["호기", "공정소분류"], "rows": [["DEMO-EQ-04", "P-C"]], "shown": {}},
        ]
    }
    assert alert_capture.note_processes(note) == [
        {"name": "P-B", "label": "DEMO-공정 B", "rows": 2}
    ]
    assert alert_capture.note_processes({"code": "X"}) == []


def test_pair_move_note_has_no_processes() -> None:
    """쌍 옮김 사건 표지(SB-14)는 딸린 표가 없어 processes 가 빈 칸이다."""
    note = pair_move._note(("A", None), ("B", None), "DEMO 쌍을 옮겼습니다.", "tab-1")
    assert alert_capture.note_processes(note) == []
    assert "processes" not in note
