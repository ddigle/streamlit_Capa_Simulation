# Purpose: 내려받는 CSV 칸 글의 Excel 지킴(식별 칸 `="…"` 감쌈 · 수식 꼴 글 `'` 접두)과
# 되올릴 때 한 겹 벗기기의 한 곳이다.

"""내려받는 CSV 의 Excel 지킴과 되올릴 때 벗기기(7장 「내려받는 CSV 의 Excel 지킴」).

Excel 은 CSV 를 열 때 칸 글을 **글자로 읽지 않고 해석한다.** 해석이 두 갈래라 지킴도 두 꼴이다.

- **식별 칸**(행을 가르는 칸 — 부르는 쪽이 `key_columns` 로 준다): Excel 이 값을 바꿔 놓을 글
  (`4.00E+02` → 400, `007` → 7, 날짜 꼴, 수식 꼴 …)을 `="…"` 로 감싼다. Excel 은 이것을 「글을
  돌려주는 수식」 으로 읽어 값을 그대로 보이고, 그 칸을 복사하면 안의 글만 따라온다. 감쌀 수 없는
  글(큰따옴표가 들었거나 Excel 수식 글 상수 상한 255자를 넘음)은 아래 `'` 접두로 넘어간다.
- **그 밖의 글 칸**(메모 · 비고 · 이름 · 머리 …): `=` · `+` · `@` 나 수가 아닌 `-` 로 시작하는
  글(수식 꼴)만 앞에 `'` 를 붙인다 — Excel 이 수식으로 돌리지 않는다. 사내 Excel 에서 `'` 가 보일
  수 있다.

**되돌릴 수 있게 붙인다.** `'` 접두는 「`'` 가 0개 이상 이어진 뒤 수식 꼴」 인 글에 붙이고,
벗기기는 「`'` 가 1개 이상 이어진 뒤 수식 꼴」 인 글에서 `'` 하나만 뗀다 — 원래 `'=x` 였던 글은
`''=x` 로 나가 `'=x` 로 돌아온다. `="…"` 껍데기는 `=` 로 시작하는 글 통째라, 원래 그 꼴이던 글은
`'` 를 달고 나가 껍데기로 읽히지 않는다. 그래서 벗기기(`strip_excel_text_guard`)는 어느 꼴이든
**한 겹만** 벗기고, 되올리는 입구마다 **한 번만** 부른다 — 두 번 벗기면 `''=x` 가 `=x` 로 바뀐다.

- 붙여넣기 칸 — `clipboard_table.parse_clipboard_table` 한 곳.
- 파일 — 그 입구(설비 CSV `_read_csv_frame` · 표시순서 CSV · 부대공정 판 `_clean`).
- 새 화면 표에 바로 붙이기 — 화면의 쌍둥이가 여러 칸은 `stripPasted`, 열린 칸 편집 입력의 한 칸은
  글 전체를 갈아 끼울 때 `pasteWholeCell` 로(편집 표 · 설비 마스터 표).
- 그 뒤의 받는 쪽(설비 `_select_columns` · 기준정보 분류 칸 …)은 다시 벗기지 않는다. 지금 앱 표에
  바로 붙이기는 벗기지 않는다.
- 아는 한계 — 새 화면 표 안에서 복사한 글은 지킴 없이 실리는데 붙일 때는 똑같이 한 겹 벗긴다.
  원래 글이 지킴 꼴(`'-메모` · `="x"`)인 칸을 다른 칸에 붙이면 `-메모` · `x` 가 된다.

내려받는 바이트는 `excel_csv_bytes` 한 곳이 짓는다(`tests/test_excel_csv.py` 의 AST 그물이 그
밖의 `.to_csv(` · `csv.writer(` 자리와 부품 JS 가 CSV 를 짓는 자리를 막는다 — 지금 앱 Streamlit
화면의 자리와 부대공정 판 제 쓰개만 목록). 표 도구 막대 CSV(`api/table_csv.cell_text` — 글 값만,
수 칸은 그대로), 새 화면이 짓는 CSV(`frontend/src/text/excelCsv.ts` — 편집 표 · 알림 표 · 읽기 표
색인 칸), Space 「호기 정보」 창의 「보이는 줄」(`editor.js` 의 `sheetGuardText`)은 같은 규칙의
쌍둥이다(사례 `tests/fixtures/excel_csv_cases.json`, 새 화면의 자리 그물은 `excelCsv.test.ts`).
지금 앱은 알림 표 CSV(`alert_center.js`)가 지킴 없이 나가고, Streamlit 표 도구 막대 「Download as
CSV」 도 앱이 고칠 수 없어 지킴 없이 나간다(열람에게만 감춤). 글 함수는 pandas 없이 돈다 — 표
도구 막대 창구가 칸마다 부른다(pandas 는 표 함수 안에서만 들인다).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pandas as pd

# 식별 칸을 감쌀 글 — **되돌아온 글이 달라지는 것만** 감싼다. `579` 처럼 수로 읽혀도 다시 `579`
# 가 되는 값까지 감싸면 사람이 글 편집기로 열었을 때 온통 수식뿐인 파일이 된다.
_EXCEL_SCIENTIFIC = re.compile(r"^[+-]?\d+(?:\.\d+)?[eE][-+]?\d+$")
_EXCEL_LEADING_ZERO = re.compile(r"^[+-]?0\d")
_EXCEL_DATE_LIKE = re.compile(r"^\d{1,4}[-/.]\d{1,2}(?:[-/.]\d{1,4})?$")
_EXCEL_LONG_DIGITS = re.compile(r"^\d{12,}$")
# `1.10` 은 1.1 로, `3.0` 은 3 으로 줄어든다. 소수점이 있고 끝이 0 인 것만 해당한다.
_EXCEL_TRAILING_ZERO = re.compile(r"^[+-]?\d+\.\d*0$")
# `-.5` 는 -0.5 로 바뀐다(수라서 수식 꼴에는 들지 않는다).
_EXCEL_NEGATIVE_POINT = re.compile(r"^-\.\d")
_EXCEL_BOOLEAN = re.compile(r"^(?:TRUE|FALSE)$", re.IGNORECASE)
# `-` 뒤가 그냥 수(`-5` · `-.5` · `-1e3` · 천 단위 쉼표 `-1,234` · 퍼센트 `-3.2%`)면 Excel 이 수로
# 읽어 수식이 아니다 — 접두를 붙이면 수가 글이 된다. `-1+2` 처럼 수 뒤에 글이 더 있으면 수식이다.
_PLAIN_NEGATIVE = re.compile(
    r"-(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?%?"
)
# `-` 만으로 된 글(빈 값 표지 `CUSTOM_BLANK` 「-」 · 구분 줄)은 수식이 되지 않는다 — 접두를
# 붙이면 표마다 「'-」 가 깔린다. 식별 칸은 옛 꼴대로 `="-"` 로 감싼다.
_DASHES = re.compile(r"^-+$")
_FORMULA_START = ("=", "+", "@")
# Excel 이 수식 안 글 상수로 받는 상한 — 넘는 글은 `="…"` 로 감쌀 수 없다.
_FORMULA_TEXT_LIMIT = 255
# 내보낼 때 씌우고 읽을 때 벗기는 껍데기.
_TEXT_GUARD = re.compile(r'="(.*)"', re.DOTALL)
# 글 칸이 지킴을 볼 첫 글자 — 이 밖으로 시작하면 수식 꼴도 접두 꼴도 아니다.
_GUARD_LEADS = ("=", "+", "@", "-", "'")


def formula_like(text: str) -> bool:
    """Excel 이 수식으로 읽을 글인가 — `=` · `+` · `@` 나 수가 아닌 `-` 로 시작(`-` 만으로 된
    글은 뺀다)."""
    if text.startswith(_FORMULA_START):
        return True
    return (
        text.startswith("-")
        and _PLAIN_NEGATIVE.fullmatch(text) is None
        and _DASHES.fullmatch(text) is None
    )


def _needs_prefix(text: str) -> bool:
    """`'` 가 0개 이상 이어진 뒤 수식 꼴인가 — 접두를 붙일 글."""
    return formula_like(text.lstrip("'"))


def guard_formula_text(value: object) -> object:
    """글 칸 — 수식 꼴 글(앞에 `'` 가 이어져도)만 앞에 `'` 하나를 붙인다. 글이 아니면 그대로."""
    if isinstance(value, str) and _needs_prefix(value):
        return "'" + value
    return value


def excel_text_guard_needed(value: str) -> bool:
    """Excel 이 이 값을 열었다 복사하면 글자가 달라지는가(식별 칸을 `="…"` 로 감쌀 글)."""
    if not value:
        return False
    if formula_like(value):
        return True
    return any(
        pattern.search(value)
        for pattern in (
            _EXCEL_SCIENTIFIC,
            _EXCEL_LEADING_ZERO,
            _EXCEL_DATE_LIKE,
            _EXCEL_LONG_DIGITS,
            _EXCEL_TRAILING_ZERO,
            _EXCEL_NEGATIVE_POINT,
            _EXCEL_BOOLEAN,
            _DASHES,
        )
    )


def guard_excel_text(value: object) -> object:
    """식별 칸 — Excel 이 바꿔 놓을 글은 `="..."` 로 감싸고, 감쌀 수 없는 글(큰따옴표 · 255자
    넘음)과 그 밖의 글은 글 칸처럼(`guard_formula_text`) 다룬다. 글이 아니면 그대로."""
    if not isinstance(value, str):
        return value
    if excel_text_guard_needed(value) and '"' not in value and len(value) <= _FORMULA_TEXT_LIMIT:
        return f'="{value}"'
    return guard_formula_text(value)


def strip_excel_text_guard(value: object) -> object:
    """한 겹만 벗긴다 — `'` 접두를 먼저 보고, 아니면 `="..."` 껍데기. 씌우지 않은 값은 그대로다.

    껍데기는 글 통째로만 맞춘다 — 앞뒤 빈칸을 떼고 맞추면 빈칸 뒤 `="x"` 인 원래 글(Excel 은 글로
    읽어 지킴 없이 나간다)이 `x` 로 바뀐다."""
    if not isinstance(value, str):
        return value
    if value.startswith("'") and formula_like(value.lstrip("'")):
        return value[1:]
    matched = _TEXT_GUARD.fullmatch(value)
    return matched.group(1) if matched else value


def _mapped(series: pd.Series, marked: pd.Series, change: Any) -> list[Any] | None:
    """`marked` 자리 값에만 `change` 를 부른 칸 값들 — 고칠 값이 없으면 None(칸을 그대로 둔다)."""
    if not marked.any():
        return None
    return [
        change(value) if hit else value
        for value, hit in zip(series.astype("object").tolist(), marked.tolist(), strict=True)
    ]


def _guard_series(series: pd.Series, *, key: bool) -> list[Any] | None:
    """글 칸 하나에 지킴을 씌운 값들(바뀐 값이 없으면 None). 식별 칸은 글마다(수 꼴 · 날짜 꼴도
    감싼다), 그 밖의 칸은 첫 글자가 지킴 자리인 글에만 부른다(큰 표에서 칸마다 정규식을 돌리지
    않게)."""
    values = series.astype("object")
    if key:
        return _mapped(series, values.map(lambda value: isinstance(value, str)), guard_excel_text)
    marked = values.map(lambda value: isinstance(value, str) and value[:1] in _GUARD_LEADS)
    return _mapped(series, marked, guard_formula_text)


def _is_text_column(series: pd.Series) -> bool:
    import pandas as pd

    return bool(
        pd.api.types.is_object_dtype(series.dtype)
        or pd.api.types.is_string_dtype(series.dtype)
        or isinstance(series.dtype, pd.CategoricalDtype)
    )


def excel_csv_frame(frame: pd.DataFrame, *, key_columns: Iterable[str] = ()) -> pd.DataFrame:
    """내보낼 표 — 머리와 글 칸에 지킴을 씌운 사본(수 · 날짜 칸은 그대로). `key_columns` 칸은
    식별 칸 꼴(`guard_excel_text`), 나머지 글 칸은 수식 꼴만(`guard_formula_text`)."""
    import pandas as pd

    keys = {str(column) for column in key_columns}
    guarded = frame.copy()
    for position, column in enumerate(frame.columns):
        series = frame.iloc[:, position]
        if not _is_text_column(series):
            continue
        values = _guard_series(series, key=str(column) in keys)
        if values is not None:
            guarded.isetitem(position, values)
    names = [guard_formula_text(column) for column in frame.columns]
    if names != list(frame.columns):
        guarded.columns = pd.Index(names, dtype="object")
    return guarded


def excel_csv_text(frame: pd.DataFrame, *, key_columns: Iterable[str] = (), **options: Any) -> str:
    """지킴을 씌운 CSV 글(BOM 없음 — 브라우저가 내려받을 때 붙이는 길). `options` 는 `to_csv` 의
    서식(`float_format` · `date_format`)이다. 색인은 쓰지 않는다."""
    text: str = excel_csv_frame(frame, key_columns=key_columns).to_csv(index=False, **options)
    return text


def excel_csv_bytes(
    frame: pd.DataFrame, *, key_columns: Iterable[str] = (), **options: Any
) -> bytes:
    """내려받는 CSV 바이트(UTF-8 BOM — Excel 이 한글을 깨뜨리지 않게)의 한 곳."""
    return excel_csv_text(frame, key_columns=key_columns, **options).encode("utf-8-sig")


def restore_csv_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """되올린 표의 머리와 글 칸에서 지킴을 한 겹 벗긴다 — 되올리는 입구마다 한 번만 부른다."""
    import pandas as pd

    restored = frame.copy()
    for position in range(frame.shape[1]):
        series = frame.iloc[:, position]
        if not _is_text_column(series):
            continue
        marked = series.astype("object").map(
            lambda value: isinstance(value, str) and value[:1] in ("'", "=")
        )
        values = _mapped(series, marked, strip_excel_text_guard)
        if values is not None:
            restored.isetitem(position, values)
    names = [strip_excel_text_guard(column) for column in frame.columns]
    if names != list(frame.columns):
        restored.columns = pd.Index(names, dtype="object")
    return restored
