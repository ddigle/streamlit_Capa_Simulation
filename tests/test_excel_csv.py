# Purpose: 내려받는 CSV 의 Excel 지킴(식별 칸 ="…" · 글 칸 ' 접두)과 되올릴 때 한 겹
# 벗기기를 사례 표 · 되올리는 입구마다의 왕복 · 내려받기 자리 그물(파이썬 AST · 부품 JS)로 검사한다.

from __future__ import annotations

import ast
import csv
import io
import itertools
import json
import re
from dataclasses import replace
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from extra_process_fixtures import template_files
from test_equipment_availability import _downtime, _equipment

from capa_simulation.api.table_csv import cell_text, csv_bytes
from capa_simulation.services.display_order_csv import (
    display_order_from_clipboard,
    display_order_from_csv,
    display_order_to_csv,
)
from capa_simulation.services.display_order_editor import validate_display_order
from capa_simulation.services.equipment_contract import empty_equipment_master
from capa_simulation.services.equipment_csv import (
    baseline_csv_bytes,
    downtime_csv_bytes,
    equipment_csv_bytes,
    read_baseline_clipboard,
    read_baseline_csv,
    read_downtime_clipboard,
    read_downtime_csv,
    read_equipment_update,
)
from capa_simulation.services.equipment_validation import (
    prepare_downtime_schedule,
    prepare_equipment_baseline,
    prepare_equipment_master,
)
from capa_simulation.services.excel_csv import (
    excel_csv_bytes,
    excel_csv_text,
    formula_like,
    guard_excel_text,
    guard_formula_text,
    restore_csv_frame,
    strip_excel_text_guard,
)
from capa_simulation.services.extra_process_pack import (
    pack_to_zip,
    read_pack_files,
    read_pack_zip,
)
from capa_simulation.services.past_data import (
    PAST_DETAIL_COLUMNS,
    past_table_from_clipboard,
    past_table_to_csv,
    prepare_past_table,
)
from capa_simulation.services.process_rename import (
    PROCESS_RENAME_COLUMNS,
    prepare_process_rename_rules,
    process_rename_from_clipboard,
    process_rename_to_csv,
)
from capa_simulation.services.reference_csv import (
    parse_reference_edit_clipboard,
    reference_edit_csv_bytes,
)
from capa_simulation.services.weekly_availability_input import (
    build_weekly_availability_template,
    parse_weekly_availability_clipboard,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads(
    (PROJECT_ROOT / "tests" / "fixtures" / "excel_csv_cases.json").read_text(encoding="utf-8")
)["cases"]
# 왕복에 싣는 수식 꼴 글 — 수식 · `-` 이름 · 큰따옴표 든 수식 · 원래 `'` 로 시작한 수식 꼴.
FORMULAS = ("=1+1", "-PKG 이동", '=HYPERLINK("http://demo.invalid")', "'=x", "+82", "@담당")


# --------------------------------------------------------------------------- 사례 표
@pytest.mark.parametrize("case", CASES, ids=[case["note"] for case in CASES])
def test_each_case_guards_as_the_table_says_and_one_strip_gives_it_back(
    case: dict[str, str],
) -> None:
    """글 칸(`'` 접두)과 식별 칸(`="…"`) 꼴이 사례 표와 같고, 한 겹 벗기면 원래 글이다 — 새 화면
    쌍둥이(`frontend/src/text/excelCsv.ts`)도 같은 표의 `text` 를 맞댄다."""
    value = case["value"]
    assert guard_formula_text(value) == case["text"]
    assert guard_excel_text(value) == case["key"]
    assert strip_excel_text_guard(case["text"]) == value
    assert strip_excel_text_guard(case["key"]) == value


def test_the_prefix_is_reversible_however_many_quotes_lead() -> None:
    """`'` 가 몇 개 앞서 있든 붙이고 한 겹 벗기면 그대로다 — 두 번 벗기면 달라진다(입구마다 한
    번)."""
    for quotes in range(4):
        for body in ("=x", "-PKG", "abc", "-5", "-", ""):
            value = "'" * quotes + body
            assert strip_excel_text_guard(guard_formula_text(value)) == value
            assert strip_excel_text_guard(guard_excel_text(value)) == value
    assert strip_excel_text_guard(strip_excel_text_guard("''=x")) == "=x"


def test_every_short_text_survives_one_guard_and_one_strip() -> None:
    """지킴에 걸리는 글자로 지은 네 자까지의 글 모두 — 붙이고 한 겹 벗기면 글자 그대로다(빈칸 ·
    줄바꿈 뒤의 `="…"` 처럼 지킴 없이 나가는 글도 벗겨지지 않는다)."""
    for length in range(5):
        for letters in itertools.product("'=+-@\"1.,% e\n", repeat=length):
            value = "".join(letters)
            assert strip_excel_text_guard(guard_formula_text(value)) == value
            assert strip_excel_text_guard(guard_excel_text(value)) == value


def test_formula_like_is_the_decided_four_leads() -> None:
    """`=` · `+` · `@` 나 수가 아닌 `-` — 수인 `-`(`-5` · `-0.3`)와 `-` 만으로 된 글은 빼고, 탭 ·
    앞 빈칸은 보지 않는다."""
    assert all(formula_like(text) for text in ("=a", "+a", "@a", "-a", "-1+2", "- 항목"))
    assert not any(
        formula_like(text)
        for text in ("-5", "-.5", "-1e3", "-1,234", "-3.2%", "-", "--", "a=b", " =a", "")
    )


# --------------------------------------------------------------------------- 내보내기 꼴
def test_the_export_guards_text_and_headers_but_not_numbers_or_dates() -> None:
    """글 칸만 지킨다 — 음수 · NaN · 날짜 칸은 그대로, 머리도 글 칸 꼴, 식별 칸은 `="…"`."""
    frame = pd.DataFrame(
        {
            "이름": ["-PKG", "보통", None],
            "값": [-1.5, 2.0, float("nan")],
            "날": pd.to_datetime(pd.Series(["2026-01-02", None, "2026-03-04"])),
            "-머리": ["=x", "y", "z"],
            "키": ["007", "-K", "k"],
        }
    )

    text = excel_csv_text(frame, key_columns=["키"], date_format="%Y-%m-%d")

    assert text.splitlines() == [
        "이름,값,날,'-머리,키",
        '\'-PKG,-1.5,2026-01-02,\'=x,"=""007"""',
        '보통,2.0,,y,"=""-K"""',
        ",,2026-03-04,z,k",
    ]
    assert excel_csv_bytes(frame).startswith("\ufeff".encode())
    assert frame["이름"].tolist()[0] == "-PKG", "받은 표는 고치지 않는다"


def test_the_float_format_still_reaches_the_numbers() -> None:
    frame = pd.DataFrame({"공정": ["=P"], "값": [1.23456]})

    assert excel_csv_text(frame, float_format="%.2f").splitlines()[1] == "'=P,1.23"


def test_restore_strips_one_layer_from_headers_and_text_only() -> None:
    raw = pd.DataFrame({"'=머리": ["'-PKG", '="007"', "''=x", "-5", None], "수": [1, 2, 3, 4, 5]})

    restored = restore_csv_frame(raw)

    assert list(restored.columns) == ["=머리", "수"]
    assert restored["=머리"].tolist()[:4] == ["-PKG", "007", "'=x", "-5"]
    assert restored["수"].tolist() == [1, 2, 3, 4, 5]


def test_the_toolbar_csv_guards_text_values_but_leaves_number_text_alone() -> None:
    """표 도구 막대 CSV(새 화면 — `cellsCsv` 칸 글도 같은 `cell_text`)는 글 값만 막는다 — 수 칸의
    `-0` · `-Infinity` 는 글 값이 아니라 그대로다."""
    assert cell_text("=1+1") == "'=1+1"
    assert cell_text('=HYPERLINK("u")') == '"\'=HYPERLINK(""u"")"'
    assert cell_text(-0.0) == "-0"
    assert cell_text(float("-inf")) == "-Infinity"
    assert cell_text("-") == "-"
    frame = pd.DataFrame({"-이름": ["-PKG"], "수": [-2]})
    assert csv_bytes(frame) == "\ufeff'-이름,수\n'-PKG,-2\n".encode()


# --------------------------------------------------------------------------- 왕복 그물
def _excel_copy(payload: bytes | str) -> str:
    """Excel 로 연 CSV 를 머리째 복사한 글 — `="…"` 는 Excel 이 돌려 안의 글이 오고, `'` 접두 글은
    보이는 그대로 온다(사내 Excel 이 `'` 를 보이는 쪽 — 감추는 쪽은 원래 글이 온다)."""
    text = payload.decode("utf-8-sig") if isinstance(payload, bytes) else payload
    rows = list(csv.reader(io.StringIO(text)))

    def shown(cell: str) -> str:
        matched = re.fullmatch(r'="(.*)"', cell, re.DOTALL)
        return matched.group(1) if matched else cell

    return "\r\n".join("\t".join(shown(cell) for cell in row) for row in rows) + "\r\n"


def _same(left: pd.DataFrame, right: pd.DataFrame) -> None:
    pd.testing.assert_frame_equal(
        left.reset_index(drop=True), right.reset_index(drop=True), check_dtype=False
    )


def _equipment_with_formulas() -> pd.DataFrame:
    """두 호기의 글 칸(메모 셋 · 담당자 · 시나리오 메모)에 수식 꼴 글 여섯을 싣는다."""
    equipment = prepare_equipment_master(_equipment())
    first, second = equipment.index[:2]
    cells = {
        (first, "메모1"): FORMULAS[0],
        (second, "메모1"): FORMULAS[1],
        (first, "시나리오 메모"): FORMULAS[2],
        (second, "메모2"): FORMULAS[3],
        (first, "메모3"): FORMULAS[4],
        (first, "담당자"): FORMULAS[5],
    }
    for (row, column), text in cells.items():
        equipment.loc[row, column] = text
    return equipment


def test_the_equipment_master_round_trips_through_the_file_and_an_excel_copy() -> None:
    equipment = _equipment_with_formulas()
    payload = equipment_csv_bytes(equipment)
    text = payload.decode("utf-8-sig")
    assert "'=1+1" in text and "'-PKG 이동" in text and "''=x" in text

    for source in (payload, _excel_copy(payload)):
        read = read_equipment_update(source, empty_equipment_master()).rows
        _same(read, equipment)


def test_the_downtime_and_baseline_round_trip_through_the_file_and_an_excel_copy() -> None:
    equipment = prepare_equipment_master(_equipment())
    downtime = prepare_downtime_schedule(_downtime(), equipment=equipment)
    downtime.loc[downtime.index[0], "상세사유"] = "=1+1"
    downtime.loc[downtime.index[0], "비고"] = "-PKG"
    baseline = prepare_equipment_baseline(
        pd.DataFrame(
            {
                "공정": ["Process-A", "Process-B"],
                "분류": ["전체", "임대"],
                "기존보유대수": [2.0, 3.0],
                "비고": ["'=x", '=HYPERLINK("u")'],
            }
        )
    )

    down_bytes = downtime_csv_bytes(downtime)
    base_bytes = baseline_csv_bytes(baseline)
    _same(read_downtime_csv(down_bytes, equipment=equipment), downtime)
    _same(read_downtime_clipboard(_excel_copy(down_bytes), equipment=equipment), downtime)
    _same(read_baseline_csv(base_bytes), baseline)
    _same(read_baseline_clipboard(_excel_copy(base_bytes)), baseline)


def test_the_reference_edit_form_round_trips_formula_shaped_keys() -> None:
    template = pd.DataFrame(
        {
            "공정": ["=P1", "-P2", "'=P3", "007"],
            "양산구분": ["양산", "ER", "양산", "ER"],
            "202608": [0.9, 0.8, 0.7, 0.6],
        }
    )
    payload = reference_edit_csv_bytes(template, ["공정", "양산구분"])

    for paste in (_excel_copy(payload), payload.decode("utf-8-sig").replace(",", "\t")):
        result = parse_reference_edit_clipboard(
            paste, template, ["공정", "양산구분"], "RQ_RUN_RATE"
        )
        assert result["공정"].tolist() == template["공정"].tolist()


def test_the_process_rename_and_past_tables_round_trip() -> None:
    rules = prepare_process_rename_rules(
        pd.DataFrame([("=SAW", "-절단"), ("MOLD", "'=성형")], columns=list(PROCESS_RENAME_COLUMNS))
    )
    _same(process_rename_from_clipboard(_excel_copy(process_rename_to_csv(rules))), rules)

    detail = prepare_past_table(
        pd.DataFrame(
            {
                "생산계획년월": ["202601", "202602"],
                "제품정보": ["-DEMO", "=DEMO"],
                "Stack": ["+1", "2"],
                "Customer": ["@C", "C"],
                "생산수량": [10, 20],
            }
        ),
        PAST_DETAIL_COLUMNS,
    )
    back = past_table_from_clipboard(
        _excel_copy(past_table_to_csv(detail, PAST_DETAIL_COLUMNS)), PAST_DETAIL_COLUMNS
    )
    _same(back, detail)


def test_the_display_order_round_trips_through_the_file_and_an_excel_copy() -> None:
    rules = validate_display_order(
        pd.DataFrame(
            {
                "페이지 구분": ["HOME", "HOME"],
                "탭 구분": ["계획", "계획"],
                "정렬우선순위": [1, 1],
                "분류컬럼": ["제품정보", "제품정보"],
                "정렬방식": ["사용자지정", "사용자지정"],
                "분류값": ["-A", "=B"],
                "값표시순서": [1, 2],
                "활성여부": ["Y", "Y"],
            }
        )
    )
    payload = display_order_to_csv(rules)

    pd.testing.assert_frame_equal(display_order_from_csv(payload), rules)
    pd.testing.assert_frame_equal(display_order_from_clipboard(_excel_copy(payload)), rules)


def test_the_weekly_availability_form_round_trips_formula_shaped_processes() -> None:
    processes = ["-P1", "=P2"]
    template = build_weekly_availability_template(processes, date(2026, 1, 5), date(2026, 1, 18))
    template["가용대수"] = 3.0

    read = parse_weekly_availability_clipboard(
        _excel_copy(excel_csv_bytes(template)), known_processes=processes
    )

    assert sorted(set(read["공정"])) == sorted(processes)


def test_the_extra_process_pack_round_trips_formula_shaped_memos() -> None:
    reading = read_pack_files(template_files())
    assert reading.pack is not None
    first = reading.pack.processes[0]
    edited = replace(
        reading.pack,
        processes=(replace(first, memo='=HYPERLINK("u")'), *reading.pack.processes[1:]),
    )

    again = read_pack_zip(pack_to_zip(edited))

    assert again.pack is not None
    assert again.pack.processes[0].memo == '=HYPERLINK("u")'


# --------------------------------------------------------------------------- 내려받기 자리 AST 그물
OWNER = "src/capa_simulation/services/excel_csv.py"
# 지금 앱(Streamlit 화면)의 내려받기 — 손대지 않는다(새 화면으로 바꾸는 날 뒤 걷음). 그 표는 Excel
# 지킴 없이 나간다. 새 자리를 여기에 더하지 않는다 — 새 내려받기는 `excel_csv_bytes` 로 짓는다.
CURRENT_APP_TO_CSV = {
    "app_pages/calculation_result.py": 3,
    "app_pages/load_conversion.py": 3,
    "app_pages/process_capa_detail.py": 1,
    "app_pages/standard_target_capa.py": 1,
    "src/capa_simulation/components/availability_gap_panel.py": 2,
    "src/capa_simulation/components/cutoff_management.py": 1,
    "src/capa_simulation/components/exclusion_table.py": 1,
    "src/capa_simulation/components/scenario_input_check.py": 1,
}
# 제 쓰개를 쓰는 묶음 — 칸마다 지킴을 씌운다(`extra_process_pack.text_cell` → `guard_excel_text`).
OWN_WRITERS = {"src/capa_simulation/services/extra_process_pack.py": 1}


# 부품 JS 가 브라우저에서 CSV 파일을 만드는 자리. 지금 앱 알림 표(`alert_center.js`)는 손대지 않아
# 지킴 없이 나가고(새 화면은 `excelCsv.ts` 로 짓는다), 도면 편집기는 파이썬이 지은 글과
# `sheetGuardText` 를 거친 글만 내려받는다(사례는 `test_space_unit_sheet_js.py`).
COMPONENTS = "src/capa_simulation/components"
JS_CSV_BLOBS = {
    f"{COMPONENTS}/alert_center_assets/alert_center.js": 1,
    f"{COMPONENTS}/space_layout_editor_assets/editor.js": 1,
}
# 큰따옴표를 둘로 싸는 자리 — 위 두 파일의 칸 글과, 표에서 복사한 글(TSV — 파일이 아니다).
JS_QUOTE_DOUBLERS = {**JS_CSV_BLOBS, f"{COMPONENTS}/edit_grid_assets/eg_select.js": 1}


def _calls(path: Path) -> tuple[int, int]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    to_csv = writers = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr == "to_csv":
            to_csv += 1
        elif node.func.attr in {"writer", "DictWriter"} and isinstance(node.func.value, ast.Name):
            writers += node.func.value.id == "csv"
    return to_csv, writers


def test_csv_downloads_are_built_in_one_place() -> None:
    """앱 코드(`src/capa_simulation` · `app_pages`)의 `.to_csv(` · `csv.writer(` 는 내려받는 CSV
    한 곳(`excel_csv`) 안에만 둔다 — 지금 앱 화면 · 제 쓰개 묶음은 위 목록의 수 그대로다."""
    found_to_csv: dict[str, int] = {}
    found_writers: dict[str, int] = {}
    for path in [
        *(PROJECT_ROOT / "app_pages").rglob("*.py"),
        *(PROJECT_ROOT / "src" / "capa_simulation").rglob("*.py"),
    ]:
        name = path.relative_to(PROJECT_ROOT).as_posix()
        if name == OWNER:
            continue
        to_csv, writers = _calls(path)
        if to_csv:
            found_to_csv[name] = to_csv
        if writers:
            found_writers[name] = writers

    assert found_to_csv == CURRENT_APP_TO_CSV, "새 내려받기는 excel_csv.excel_csv_bytes 로 짓는다"
    assert found_writers == OWN_WRITERS


def test_component_scripts_build_csv_only_in_the_known_places() -> None:
    """부품 JS(`src/capa_simulation` 의 `.js` · `.html`)가 CSV 파일을 만들거나 칸 글을 큰따옴표로
    싸는 자리는 위 목록의 수 그대로다 — 새 자리는 파이썬이 지은 글을 쓰거나 같은 지킴을 거친다."""
    sources = {
        path.relative_to(PROJECT_ROOT).as_posix(): path.read_text(encoding="utf-8")
        for suffix in ("*.js", "*.html")
        for path in (PROJECT_ROOT / "src" / "capa_simulation").rglob(suffix)
    }

    def holding(pattern: str) -> dict[str, int]:
        counts = {name: len(re.findall(pattern, text)) for name, text in sources.items()}
        return {name: count for name, count in counts.items() if count}

    assert holding(r"new Blob\([^\n]*text/csv") == JS_CSV_BLOBS
    doubled = r"""replace(?:All)?\((?:/"/g|'"'|"\\""), ?(?:'""'|"\\"\\""|`""`)\)"""
    assert holding(doubled) == JS_QUOTE_DOUBLERS
    editor = sources[f"{COMPONENTS}/space_layout_editor_assets/editor.js"]
    assert "sheetGuardText(String(value))" in editor
