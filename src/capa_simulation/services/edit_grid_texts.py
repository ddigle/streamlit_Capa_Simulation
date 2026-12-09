# Purpose: 범용 편집 그리드의 브라우저 글 표(오류 · 붙여넣기 · 채우기 · 되돌리기 알림)를 짓는다.

"""범용 편집 그리드 글 표(결정 4 — 화면 글은 파이썬이 짓는다).

새 서버 편집본 창구(`api/grid_drafts`)가 싣는 글 표다. 지금 앱 그리드 껍데기(`components/edit_grid`
— 지금 앱 쪽 원본)의 글 짓기와 한 벌인 쌍둥이를 Streamlit 을 들이지 않는 자리에 둔다. 지금 앱 파일은
고치지 않으므로(보드 6) 두 곳에 있고, `tests/test_edit_grid_texts_twin.py` 가 두 쪽 몸 · 글이 같은지
묶는다. 브라우저는 `{n}` 같은 칸만 채운다. 오류 글의 하한 · 상한은 그 표의 형식으로 채우고, 줄 규칙
표는 제 글을 더한다.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from capa_simulation.services.edit_grid import (
    LOCKED_TOAST,
    PASTE_CELL_LIMIT,
    TEXT_KINDS,
    GridSpec,
    format_value,
)
from capa_simulation.services.korean_particle import with_subject_particle

# 표 도구 막대 「적용 전 (n)」 단추 글 — 열한 그리드 공통. 변경 목록 이름(부르는 쪽
# `changes_label` — 「적용 전 변경」)은 그 단추 풍선 · 서랍 제목 · 빈 글이 그대로 쓴다(설계 규칙
# UI-LAY-11 — 이름은 짧게, 원래 뜻은 풍선). 「변경」 은 머리 띠 칩(이 세션의 변경 — 건수)의
# 낱말이라 이 단추에 쓰지 않는다 — 한 화면에 같은 낱말이 다른 수로 서지 않게(UI-CON-02).
CHANGES_BUTTON: Final = "적용 전"


def _bound_text(value: float | None, spec: GridSpec) -> str:
    """오류 글의 하한 · 상한 — 칸 글과 같은 꼴이되 percent 는 끝 0 을 걷는다(「100% 이하로」 —
    칸 글은 소수 둘째 자리 고정이지만 경계는 정한 기준 값이다)."""
    if value is None:
        return ""
    text = format_value(value, spec.fmt)
    if spec.fmt.kind != "percent" or "." not in text:
        return text
    return text[:-1].rstrip("0").rstrip(".") + "%"


# 고르기 칸 오류 글이 항목을 다 잇는 목록의 상한 — 넘으면 앞 셋과 수만(상태 줄은 한 줄이다).
CHOICE_ERROR_ITEMS: Final = 6
CHOICE_ERROR_CHARS: Final = 40


def choice_error(options: Sequence[str]) -> str:
    """고르기 칸 오류 글 — 짧은 목록은 항목을 다 잇고, 긴 목록은 앞 셋 · 「…」 · 수."""
    joined = " · ".join(options)
    if len(options) <= CHOICE_ERROR_ITEMS and len(joined) <= CHOICE_ERROR_CHARS:
        return f"{joined} 가운데 하나를 적습니다"
    return f"{' · '.join(options[:3])} … {len(options):,}개 가운데 하나를 적습니다"


def _rows_texts(spec: GridSpec) -> dict[str, Any]:
    """줄 규칙 표만의 글 — 줄 지우기 단추 · 변경 목록 · 지운 줄 잠김 · 새 줄이 모자란 붙여넣기
    거절 · 글 · 고르기 칸 오류. 칸마다 다른 오류 글(고르기 항목 · 글자 수)은 값 칸 차례 번호로
    `colErrors` 에 싣는다 — 표에 하나면 마지막 칸 글이 앞 칸을 덮는다."""
    found: dict[str, Any] = {}
    if spec.row_ops:
        found.update(
            rowRemove="줄 지우기",
            rowRestore="줄 되살리기",
            rowRemoveHint="고른 줄을 지웁니다 — 저장해야 빠집니다(빈 새 줄은 칸을 비웁니다)",
            rowRestoreHint="고른 지운 줄을 되살립니다",
            rowRemoved="줄 지움",
            removedRow="지운 줄입니다 — 「줄 되살리기」 뒤에 고칩니다",
            freshShort="새 줄이 {n}줄 모자라 붙이지 않았습니다 — 나눠 붙이면 새 줄이 늘어납니다",
        )
    errors: dict[str, str] = {}
    by_column: dict[str, dict[str, str]] = {}
    for col, column in enumerate(spec.value_columns if spec.column_formats else ()):
        fmt = spec.format_of(column)
        own: dict[str, str] = {}
        if fmt.kind == "choice":
            own["choice"] = choice_error(fmt.options)
        if fmt.kind in TEXT_KINDS:
            errors["text"] = "줄바꿈 · 탭 같은 글자는 받지 않습니다"
            if fmt.max_length:
                own["len"] = f"{fmt.max_length}자 이하로 적습니다"
            if fmt.pattern is not None:
                errors["pattern"] = "꼴이 맞지 않습니다"
        if own:
            by_column[str(col)] = own
    if errors:
        found["kindErrors"] = errors
    if by_column:
        found["colErrors"] = by_column
    return found


def texts(spec: GridSpec, *, changes_label: str) -> dict[str, Any]:
    """그리드 글(한국어) — 껍데기에 싣는다. 오류 문구의 하한·상한은 그 표의 형식으로 채운다. 줄 규칙
    표는 제 글을 더한다(`_rows_texts` — 그 밖의 표 글은 그대로)."""
    fmt = spec.fmt
    maximum = f"{_bound_text(fmt.max_value, spec)} 이하로 적습니다"
    if fmt.kind == "percent":
        maximum += " — 85% 는 0.85 또는 85% 로 적습니다"
    found = _base_texts(spec, changes_label=changes_label, maximum=maximum)
    extra = _rows_texts(spec)
    kind_errors = extra.pop("kindErrors", None)
    if kind_errors:
        found["errors"] = {**found["errors"], **kind_errors}
    return {**found, **extra}


def _base_texts(spec: GridSpec, *, changes_label: str, maximum: str) -> dict[str, Any]:
    fmt = spec.fmt
    return {
        "toolbar": f"{spec.title} 표 도구",
        "find": "찾기",
        "findCount": "{i}/{n}",
        "findNone": "없음",
        "undo": "되돌리기",
        "redo": "다시 실행",
        "fit": "칸 폭 맞춤",
        "changes": changes_label,
        "changesButton": CHANGES_BUTTON,
        "full": "전체 화면",
        "fullExit": "전체 화면 닫기 (Esc)",
        "summary": "개수 {count} · 합계 {sum} · 평균 {avg}",
        "summaryCells": "칸 {n}개",
        "summaryCount": "개수 {count}",
        "findHint": "표에서 찾기 (Ctrl+F) — Enter 다음 · Shift+Enter 이전 · Esc 지움",
        "findPrev": "이전 일치 (Shift+Enter)",
        "findNext": "다음 일치 (Enter)",
        "undoHint": "되돌리기 (Ctrl+Z)",
        "redoHint": "다시 실행 (Ctrl+Y)",
        "fitHint": (
            "모든 칸 폭을 글에 맞춥니다 — 머리 경계를 끌면 그 칸 폭, 두 번 누르면 그 칸만 맞춤"
        ),
        "fitDone": "칸 폭 맞춤 — {n}칸",
        "resizeHint": "끌어 칸 폭 바꾸기 · 두 번 눌러 맞춤",
        "widthDone": "칸 폭 {width}px",
        "changesTitle": "{label} {n}칸",
        "changesEmpty": f"{with_subject_particle(changes_label)} 없습니다",
        "changesMore": "외 {n}개 — 목록은 앞 500개만 보입니다",
        "changesHidden": "지금 보기(필터)에 없는 줄입니다 — 표 조건을 풀면 보입니다",
        "changesBlank": "빈칸",
        "changesClose": "닫기",
        "revertHint": "{where} 되돌리기",
        "fullLabel": f"{spec.title} 전체 화면",
        "fullClosed": "전체 화면 닫음",
        "errors": {
            "num": "숫자가 아닙니다",
            "finite": "유한한 숫자가 아닙니다",
            "min": f"{_bound_text(fmt.min_value, spec)} 이상으로 적습니다",
            "max": maximum,
            "int": "정수로 적습니다 — 소수는 받지 않습니다",
        },
        "pasteLimit": (
            f"한 번에 붙여넣을 수 있는 칸은 {PASTE_CELL_LIMIT:,}칸입니다"
            " — 큰 표는 「Excel 붙여넣기」 를 쓰세요"
        ),
        "pasteFiltered": (
            "필터로 좁힌 표라 여러 줄은 붙이지 않았습니다"
            " — 필터를 풀거나 「Excel 붙여넣기」 를 쓰세요"
        ),
        "clipped": "표 끝을 넘은 {n}칸은 버렸습니다",
        "copied": "{n}칸 복사함 — 붙여넣을 칸에서 Ctrl+V",
        "cleared": "{n}칸 비움",
        "pasted": "{n}칸 붙여넣음",
        "pasteSkipped": "분류 칸 {n}칸은 건너뛰었습니다",
        "lockedSkipped": LOCKED_TOAST,
        "pasteTiled": "고른 범위에 되풀이",
        "filled": "{n}칸 채움",
        "filledAll": "{n}칸에 같은 값을 넣음",
        "fillNoSource": (
            "채울 원본이 없습니다 — 두 줄(칸) 이상 고르거나, 바로 위(Ctrl+D)·왼쪽(Ctrl+R)에 값"
            " 칸이 있어야 합니다"
        ),
        "fillHandle": "끌어서 채우기 — 고른 값을 되풀이합니다 (Ctrl+D 아래 · Ctrl+R 오른쪽)",
        "locked": "분류 칸은 고칠 수 없습니다",
        "cut": "잘라내기는 없습니다 — 복사(Ctrl+C) 뒤 Delete 로 지우세요",
        "blankZero": "빈칸 = 0",
        "revert": "되돌리기",
        "empty": "이 기간에 행이 없습니다",
        "sortHint": "눌러서 정렬",
        "sortedAsc": "오름차순 정렬",
        "sortedDesc": "내림차순 정렬",
        "sortCleared": "정렬 풂",
        "undone": "되돌림",
        "redone": "다시 실행함",
        "undoEmpty": "되돌릴 편집이 없습니다",
        "redoEmpty": "다시 실행할 편집이 없습니다",
        "waiting": "표를 받는 중입니다 — 잠시 뒤 다시 고쳐 주세요",
        "outboxFull": (
            "보낼 고침이 너무 많습니다 — 잠시 뒤 다시 하거나 「Excel 붙여넣기」 를 쓰세요"
        ),
        "badHidden": "(못 읽은 값)",
        "helpTitle": "값 칸 도움말",
    }


def texts_for_empty(*, changes_label: str) -> dict[str, Any]:
    """표 없는 껍데기의 글(머리 글만 쓰인다)."""
    return {
        "changes": changes_label,
        "changesButton": CHANGES_BUTTON,
        "empty": "이 기간에 행이 없습니다",
    }
