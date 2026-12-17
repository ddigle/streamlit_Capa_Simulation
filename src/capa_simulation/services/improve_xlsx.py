# Purpose: 개선 카드 목록 · 개선 보고 엑셀(사진 없이 글만)을 io/xlsx_small 위에서 짓는다.

"""개선 카드 엑셀 — 카드 목록 「개선 카드」 한 시트, 개선 보고 「요약」 · 「카드」 두 시트.

- 사진은 싣지 않는다. 글은 마크다운으로 풀지 않고 그대로 싣는다.
- **글은 모두 글자 칸**(sharedStrings)이다. `=` · `+` · `-` · `@` 로 시작하는 글도 수식이
  되지 않는다 — `io/xlsx_small` 은 수식(`<f>`)을 쓰지 않고 글을 늘 공유 글자로 둔다. 수는
  번호 · 사진 수 · 개선 수뿐이다.
- **한 칸 32,767자.** `xlsx_small` 은 자르지 않으므로 여기서 칸 글을 그 안으로 둔다(넘으면
  32,766자 + 「…」). Excel 은 UTF-16 단위로 세므로 BMP 밖 글자는 둘로 센다.
- 상태 · 수는 `improve_range` · `improve_report` 가 정한 그대로 옮긴다 — 여기서 날짜를 견주지
  않는다. 날짜는 「YYYY-MM-DD」 글자다. 밝은 꼴(흰 바탕)로 짓는다.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Final

from capa_simulation.io.xlsx_small import Edge, Sheet, Style, XlsxCell, workbook_bytes
from capa_simulation.services.improve_range import State, state_on
from capa_simulation.services.improve_report import (
    Report,
    ReportRow,
    category_text,
    floor_text,
)

CELL_MAX: Final = 32_767
STATE_WORDS: Final[Mapping[str, str]] = {"doing": "진행 중", "done": "완료"}

CARDS_SHEET: Final = "개선 카드"
SUMMARY_SHEET: Final = "요약"
REPORT_CARDS_SHEET: Final = "카드"
CARD_COLUMNS: Final = (
    "번호",
    "제목",
    "층",
    "그때 이름",
    "분류",
    "상태",
    "전 날짜",
    "후 날짜",
    "쓴 사람",
    "글",
    "전 사진 수",
    "후 사진 수",
)
_CARD_WIDTHS: Final = (8, 32, 9, 28, 14, 9, 12, 12, 16, 60, 10, 10)
_ELLIPSIS: Final = "…"
_RULE: Final = Edge("thin", "#C9CFD5")
_HEAD: Final = Style(bold=True, fill="#EEF1F4", bottom=_RULE)
_LABEL: Final = Style(bold=True)
_PLAIN: Final = Style()
_WRAP: Final = Style(wrap=True, vertical="top")


def _units(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def clip(text: str) -> str:
    """칸 글을 32,767자 안으로 — 넘으면 32,766자 + 「…」(UTF-16 단위로 센다)."""
    if len(text) * 2 <= CELL_MAX or _units(text) <= CELL_MAX:
        return text
    kept: list[str] = []
    used = 0
    for character in text:
        width = 2 if ord(character) > 0xFFFF else 1
        if used + width > CELL_MAX - 1:
            break
        kept.append(character)
        used += width
    return "".join(kept) + _ELLIPSIS


def _text(value: str | None, style: Style = _PLAIN) -> XlsxCell:
    """글자 칸 — 빈 글은 빈 칸."""
    return XlsxCell(clip(value) if value else None, style)


def _day(value: date | None) -> XlsxCell:
    return XlsxCell(value.isoformat() if value is not None else None)


def _number(value: int) -> XlsxCell:
    return XlsxCell(value)


def _head_row(labels: Sequence[str]) -> list[XlsxCell | None]:
    return [XlsxCell(label, _HEAD) for label in labels]


def _card_row(
    *,
    no: int,
    title: str,
    floor: str,
    place: str,
    cat: int | None,
    state: State | None,
    before: date,
    after: date | None,
    author: str,
    text: str | None,
    n_before: int,
    n_after: int,
    cat_names: Mapping[int, str],
) -> list[XlsxCell | None]:
    return [
        _number(no),
        _text(title),
        _text(floor_text(floor)),
        _text(place),
        _text(category_text(cat, cat_names)),
        _text(STATE_WORDS[state] if state is not None else None),
        _day(before),
        _day(after),
        _text(author),
        _text(text, _WRAP),
        _number(n_before),
        _number(n_after),
    ]


def _card_sheet(name: str, rows: Sequence[Sequence[XlsxCell | None]]) -> Sheet:
    return Sheet(
        name=name,
        rows=[_head_row(CARD_COLUMNS), *rows],
        widths=dict(enumerate(_CARD_WIDTHS)),
        freeze=(1, 0),
    )


def cards_workbook(
    rows: Sequence[ReportRow],
    *,
    day: date,
    texts: Mapping[int, str],
    cat_names: Mapping[int, str],
    created: datetime,
) -> bytes:
    """카드 목록 엑셀 — 시트 「개선 카드」 하나, 줄은 받은 차례. 상태는 `day` 의 그날 상태다."""
    body = [
        _card_row(
            no=row.no,
            title=row.title,
            floor=row.floor,
            place=row.place,
            cat=row.cat,
            state=state_on(row, day),
            before=row.before,
            after=row.after,
            author=row.author,
            text=texts.get(row.no),
            n_before=row.n_before,
            n_after=row.n_after,
            cat_names=cat_names,
        )
        for row in rows
    ]
    return workbook_bytes([_card_sheet(CARDS_SHEET, body)], created=created)


def _summary_rows(report: Report, cat_names: Mapping[int, str]) -> list[list[XlsxCell | None]]:
    counted = report.tally
    rows: list[list[XlsxCell | None]] = [
        _head_row(("항목", "값", "수")),
        [XlsxCell("기간", _LABEL), _text(f"{report.start.isoformat()} ~ {report.end.isoformat()}")],
        [XlsxCell("보는 날", _LABEL), _day(report.view_day)],
        [XlsxCell("조건", _LABEL), _text(report.head)],
        [XlsxCell("개선", _LABEL), None, _number(counted.total)],
        [XlsxCell("완료", _LABEL), None, _number(counted.done)],
        [XlsxCell("진행 중", _LABEL), None, _number(counted.doing)],
        [XlsxCell("새로 시작", _LABEL), None, _number(counted.started)],
    ]
    floors = [(floor_text(word), count) for word, count in counted.by_floor]
    cats = [(category_text(cat, cat_names), count) for cat, count in counted.by_cat]
    for label, items in (("층별", floors), ("분류별", cats)):
        if not items:
            rows.append([XlsxCell(label, _LABEL)])
        for position, (name, count) in enumerate(items):
            head = XlsxCell(label, _LABEL) if position == 0 else None
            rows.append([head, _text(name), _number(count)])
    return rows


def report_workbook(report: Report, *, cat_names: Mapping[int, str], created: datetime) -> bytes:
    """개선 보고 엑셀 — 「요약」(기간 · 보는 날 · 조건 · 수 · 층별 · 분류별)과 「카드」(기간에 든
    카드 모두, 번호 차례 · 글 포함). 상태는 보고의 보는 날 그대로다."""
    summary = Sheet(
        name=SUMMARY_SHEET,
        rows=_summary_rows(report, cat_names),
        widths={0: 12, 1: 40, 2: 8},
        freeze=(1, 0),
    )
    body = [
        _card_row(
            no=line.no,
            title=line.title,
            floor=line.floor,
            place=line.place,
            cat=line.cat,
            state=line.state,
            before=line.before,
            after=line.after,
            author=line.author,
            text=line.text,
            n_before=line.n_before,
            n_after=line.n_after,
            cat_names=cat_names,
        )
        for line in report.listed
    ]
    return workbook_bytes([summary, _card_sheet(REPORT_CARDS_SHEET, body)], created=created)
