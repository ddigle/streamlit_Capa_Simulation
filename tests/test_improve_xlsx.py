# Purpose: 개선 엑셀이 수식 꼴 글을 글자로만 싣고 칸 글을 32,767자 안에 두는지 붙든다.

"""`capa_simulation.services.improve_xlsx` — 표준 라이브러리로 통을 열어 본다.

수식 꼴 글(`=HYPERLINK(…)` · `+1` · `@x` · `-2+3`)은 sharedStrings 로만 가고 어느 시트 XML
에도 `<f` 가 없어야 한다. 카드 · 보고 씨앗은 `test_improve_tally` 의 합성 카드 열두 장이다.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import replace
from datetime import date, datetime
from xml.etree import ElementTree

from test_improve_tally import BOARD_ROWS, END, START, FakeRow, doing_row, done_row
from xlsx_read import NS, read_workbook

from capa_simulation.services.improve_report import build_report
from capa_simulation.services.improve_xlsx import (
    CARD_COLUMNS,
    CELL_MAX,
    STATE_WORDS,
    cards_workbook,
    clip,
    report_workbook,
)

DAY = date(2026, 12, 16)
CREATED = datetime(2026, 12, 18, 9, 30, 0)
NAMES = {1: "분류 1", 2: "분류 2", 3: "분류 3"}
FORMULA_LIKE = ('=HYPERLINK("http://demo.invalid","열기")', "+1", "@x", "-2+3", "=1+1")


def _parts(data: bytes) -> dict[str, str]:
    archive = zipfile.ZipFile(io.BytesIO(data))
    return {name: archive.read(name).decode("utf-8") for name in archive.namelist()}


def _sheet_xml(parts: dict[str, str]) -> list[str]:
    sheets = [body for name, body in parts.items() if name.startswith("xl/worksheets/sheet")]
    assert sheets
    return sheets


def _formula_rows() -> list[FakeRow]:
    first, second, third, fourth, fifth = FORMULA_LIKE
    return [
        replace(BOARD_ROWS[0], title=first, place=second, author=third),
        replace(BOARD_ROWS[5], title=fourth, place=fifth, author="DEMO 사용자 A"),
    ]


def test_formula_shaped_text_goes_to_shared_strings_only() -> None:
    rows = _formula_rows()
    texts = {rows[0].no: "=SUM(A1:A3)", rows[1].no: "@글"}
    data = cards_workbook(rows, day=DAY, texts=texts, cat_names=NAMES, created=CREATED)
    parts = _parts(data)
    for body in _sheet_xml(parts):
        assert "<f" not in body
    shared = parts["xl/sharedStrings.xml"]
    sheet = read_workbook(data)["개선 카드"]
    for text in (*FORMULA_LIKE, "=SUM(A1:A3)", "@글"):
        found = [cell for cell in sheet.cells.values() if cell.value == text]
        assert found, text
        assert all(not cell.numeric for cell in found), text
    assert "HYPERLINK" in shared


def test_formula_cells_are_marked_as_shared_text_in_the_xml() -> None:
    data = cards_workbook(_formula_rows(), day=DAY, texts={}, cat_names=NAMES, created=CREATED)
    parts = _parts(data)
    strings = [
        "".join(text.text or "" for text in item.iter(f"{{{NS['m']}}}t"))
        for item in ElementTree.fromstring(parts["xl/sharedStrings.xml"]).findall("m:si", NS)
    ]
    root = ElementTree.fromstring(parts["xl/worksheets/sheet1.xml"])
    kinds: dict[str, str | None] = {}
    for cell in root.findall("m:sheetData/m:row/m:c", NS):
        value = cell.find("m:v", NS)
        if value is not None and cell.get("t") == "s":
            kinds[strings[int(value.text or "")]] = cell.get("t")
    for text in FORMULA_LIKE:
        assert kinds.get(text) == "s", text


def test_the_card_sheet_columns_and_values() -> None:
    rows = list(BOARD_ROWS[:2]) + [BOARD_ROWS[14]]
    texts = {1: "통로 쪽으로 늘어져 있던 배관을 받침에 묶어 정리함."}
    data = cards_workbook(rows, day=DAY, texts=texts, cat_names=NAMES, created=CREATED)
    sheet = read_workbook(data)["개선 카드"]
    assert sheet.row(0) == list(CARD_COLUMNS)
    assert sheet.freeze == (1, 0)
    assert sheet.row(1) == [
        1.0,
        "배관 정리",
        "C1 2F",
        "DEMO 영역 1",
        "분류 1",
        "완료",
        "2026-11-20",
        "2026-12-05",
        "DEMO 사용자 A",
        texts[1],
        1.0,
        1.0,
    ]
    assert sheet.cells[(1, 0)].numeric and sheet.cells[(1, 11)].numeric
    second = sheet.row(2)
    assert second[0] == 2.0 and second[9] is None  # 글이 texts 에 없으면 빈 칸
    # 앞날 시작 카드 — 그날 상태가 없어 빈 칸, 분류 없음은 「분류 없음」, 층은 「C2 1F」.
    third = sheet.row(3)
    assert third[2] == "C2 1F" and third[4] == "분류 없음" and third[5] is None
    assert third[7] is None


def test_state_words() -> None:
    assert STATE_WORDS == {"doing": "진행 중", "done": "완료"}
    rows = [
        done_row(1, "C1-1F", 1.0, 1.0, 1, date(2026, 12, 1), date(2026, 12, 10), "가"),
        doing_row(2, "C1-1F", 1.0, 1.0, 1, date(2026, 12, 1), "나"),
        done_row(3, "C1-1F", 1.0, 1.0, 1, date(2026, 12, 1), date(2026, 12, 20), "다"),
    ]
    data = cards_workbook(rows, day=DAY, texts={}, cat_names=NAMES, created=CREATED)
    assert read_workbook(data)["개선 카드"].column(5)[1:] == ["완료", "진행 중", "진행 중"]


def test_clip_keeps_cells_within_32767() -> None:
    assert CELL_MAX == 32_767
    exact = "가" * CELL_MAX
    assert clip(exact) == exact
    over = "나" * (CELL_MAX + 1)
    clipped = clip(over)
    assert len(clipped) == CELL_MAX and clipped.endswith("…")
    assert clipped[:-1] == "나" * (CELL_MAX - 1)
    assert clip("") == ""
    # BMP 밖 글자는 UTF-16 두 단위 — Excel 이 세는 꼴로 자른다.
    wide = "😀" * 20_000
    clipped_wide = clip(wide)
    assert len(clipped_wide.encode("utf-16-le")) // 2 <= CELL_MAX
    assert clipped_wide.endswith("…") and clipped_wide[:-1] == "😀" * ((CELL_MAX - 1) // 2)


def test_a_long_text_is_cut_in_the_workbook() -> None:
    long = "다" * 40_000
    data = cards_workbook(
        [BOARD_ROWS[0]], day=DAY, texts={1: long}, cat_names=NAMES, created=CREATED
    )
    cell = read_workbook(data)["개선 카드"].cells[(1, 9)]
    assert isinstance(cell.value, str)
    assert len(cell.value) == CELL_MAX and cell.value.endswith("…")


def test_the_report_workbook_summary_matches_the_report() -> None:
    report = build_report(
        BOARD_ROWS,
        start=START,
        end=END,
        today=DAY,
        texts={2: "닳아 보이지 않던 통로 바닥 표시를 다시 칠함."},
        cat_names=NAMES,
    )
    data = report_workbook(report, cat_names=NAMES, created=CREATED)
    book = read_workbook(data)
    assert list(book) == ["요약", "카드"]
    summary = book["요약"]
    values = {
        str(summary.cells[(row, 0)].value): summary.row(row)
        for row in range(1, 8)
        if (row, 0) in summary.cells
    }
    assert values["기간"][1] == "2026-11-16 ~ 2026-12-16"
    assert values["보는 날"][1] == "2026-12-16"
    assert values["조건"][1] == "공식 배치 · 층 모두"
    assert [values[label][2] for label in ("개선", "완료", "진행 중", "새로 시작")] == [
        12.0,
        5.0,
        7.0,
        6.0,
    ]
    floor_row = summary.find_row("층별")
    assert [summary.row(floor_row + i)[1:] for i in range(3)] == [
        ["C1 1F", 3.0],
        ["C1 2F", 6.0],
        ["C1 3F", 3.0],
    ]
    cat_row = summary.find_row("분류별")
    assert [summary.row(cat_row + i)[1:] for i in range(3)] == [
        ["분류 1", 5.0],
        ["분류 2", 4.0],
        ["분류 3", 3.0],
    ]
    cards = book["카드"]
    assert cards.row(0) == list(CARD_COLUMNS)
    assert cards.column(0)[1:] == [float(no) for no in range(1, 13)]
    assert cards.row(2)[9] == "닳아 보이지 않던 통로 바닥 표시를 다시 칠함."
    assert cards.row(2)[5] == "완료" and cards.row(6)[5] == "진행 중"
    for body in _sheet_xml(_parts(data)):
        assert "<f" not in body


def test_an_empty_report_workbook_still_opens() -> None:
    report = build_report((), start=START, end=END, today=DAY)
    book = read_workbook(report_workbook(report, cat_names={}, created=CREATED))
    summary = book["요약"]
    assert summary.row(summary.find_row("층별")) == ["층별"]
    assert summary.row(summary.find_row("분류별")) == ["분류별"]
    assert book["카드"].row(0) == list(CARD_COLUMNS)


def test_same_input_same_bytes_and_the_created_time_is_kept() -> None:
    first = cards_workbook(BOARD_ROWS, day=DAY, texts={}, cat_names=NAMES, created=CREATED)
    again = cards_workbook(BOARD_ROWS, day=DAY, texts={}, cat_names=NAMES, created=CREATED)
    assert first == again
    assert "2026-12-18T09:30:00Z" in _parts(first)["docProps/core.xml"]
