# Purpose: 지문 대조 바닥 — 값을 정해진 꼴로 다듬어 요약값(해시)을 짓고 두 지문 목록을 견준다.

"""지문 대조 도구(React 갈래 결정 6 · 사전 작업 4)의 바닥.

「옮긴 뒤 같은 수가 나오나」 를 기계로 본다. 뜨기(`fp_service` · `fp_screens` · `fp_api`)는 화면 ·
계산이 낸 값을 이 모듈의 규칙으로 다듬어 **값 대신 짧은 요약값(sha256 앞 16자) · 행 수 · 열 이름
해시**만 담은 지문 목록(JSON)을 낸다. 견주기(`fp_compare`)는 두 목록만 보고 어디가 다른지 말한다.
값 · 열 이름 · 시트 이름은 싣지 않는다 — 사내 실 DB 사본으로도 그대로 돈다(사내 에이전트가
사본으로).
합성 표본 판에서만 값을 함께 싣는 길(`keep_values`)이 있다.

**정규화 규칙**(설계 `react-1201/fingerprint.md` 4-2 와 같다).

- 빈 값 — `None` · `NaN` · `pd.NA` · `NaT` 를 하나(`null`)로.
- 수 — `-0.0` → `0`, 정수꼴 실수(`3.0`) → 정수(JSON · JS 는 둘을 가르지 않는다), 무한 → `"+inf"` 글.
  **엄격**(strict) = 파이썬 최단 표기 그대로, **느슨**(loose) = 유효숫자 10자리. 통과 · 실패는
  느슨으로
  가르고, 엄격만 다르면 「부동소수 끝자리만 다름」 정보 줄이다.
- 날짜 · 시각 — ISO 글. 0시 정각이면 날짜만, 시각대가 있으면 UTC 로 옮긴다. 달 칸(`202611` 정수)은
  정수 그대로다 — 새 서버가 `"2026-11"` 로 바꾸면 다름으로 잡는다(계약 위반).
- 글 — 유니코드 NFC, 줄 끝 `\\r\\n` → `\\n`. html 은 태그 · `<style>` · `<script>` 를 걷고,
  Streamlit
  마크다운 꾸밈(`:material/…:` 아이콘 · `:red-badge[…]` 색 지시문)은 안 글만 남겨 보이는 글로.
- 표 — 열 이름 + 행 값. 행 이름표(index)는 덩이 해시에서 빼고 따로 `index` 해시(계산 결과의 이름표는
  거르기 뒤 남은 흔적이다). 해시 셋(차례대로 · 차례 무시 · 엄격)과 열마다 · 행마다 짧은 해시. 화면
  표는
  보이는 머리 · 칸 글(`display`)을 따로 해시하고 다르면 실패다(한쪽이 짓지 못했으면 그 까닭으로).
- 그림 — 값(trace 자료 · 축 눈금 · 주석 글)과 꼴(색 · 글꼴 · 치수)을 따로, trace 마다 방향 없는
  점 행 요약(customdata 행 + 막대 색 + 풍선 꼴 글)도. 테마 견본은 뺀다. 값만 통과 · 실패, 꼴은 경고.
- 알림 — 두 판이 함께 가져야 할 칸(`ALERT_FIELDS`)만. 매번 다른 칸(id · 다시 보냄)과 화면 칸은
  걷는다.
- 엑셀 · CSV · zip — 통 바이트 해시(엄격) + 칸 값(값). 엑셀 작성기는 시각을 고정해 같은 입력이면
  같은
  바이트다.
"""

from __future__ import annotations

import base64
import csv
import datetime as dt
import hashlib
import html as html_lib
import io
import json
import math
import re
import unicodedata
import zipfile
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Final, Literal
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd

Json = Any
Block = dict[str, Any]
Severity = Literal["fail", "warn", "info"]

SCHEMA: Final = "fp-manifest/1"
LOOSE_DIGITS: Final = 10  # 느슨한 비교의 유효숫자 — 부동소수 계산 차례 잡음을 덮는다.
SHORT: Final = 16  # 덩이 요약값 길이(hex)
ROW_SHORT: Final = 12  # 열 · 행 요약값 길이
NAME_SHORT: Final = 8  # 열 이름 · 시트 이름 해시 길이

# 머리에서 두 판이 같아야 견주는 칸 — 입력(DB 사본 바이트) · 「오늘」 · 모듈 판(모듈 뿌리 파일 ·
# 끄는 스위치의 정체 — 모듈 켬 회차. 안 켠 판은 두 쪽 모두 없음이라 같다). 조회기간은 두 판 모두
# 적었을 때만.
# `round` — 지문 회차(등록표 `rounds` — 빈 설비 DB 등). 회차를 고른 판만 머리에 싣는다(없으면 두 쪽
# 모두 None — 보통 회차는 그대로).
HEADER_MUST_MATCH: Final = ("input", "today", "modules", "theme", "round")
HEADER_MATCH_WHEN_BOTH: Final = ("period",)

# 알림 표지 가운데 두 판(지금 앱 표지 · 새 서버 응답)이 함께 가져야 할 칸. 매번 다른 칸(`id` ·
# `again`)과 화면 칸(`page` · `href` — 덩이가 이미 화면별이다)은 걷는다. 지문 칸(`fp` · `scope`)은
# 따로 견준다 — 새 서버가 미리 지어 보내지 않을 수 있다(`api.md` 11장 권고).
ALERT_FIELDS: Final = ("code", "kind", "level", "active", "short", "full", "scope_label", "tab")
# 이름표(`scope_label`)를 견주지 않는 알림 — 입력 비가동이 설비 시나리오마다 따로인 새 앱만 그
# 시나리오와 리비전을 적는다(지금 앱은 공식 값뿐). 그 글은
# `tests/test_web_manual_downtime_sources.py` 가 본다.
ALERT_LABEL_APART: Final = frozenset({"RS-05", "EQ-23"})

# 등록표가 보이는 글을 견주라는데(`normalize.display`) 한쪽이 짓지 못한 까닭과 그 단계. 서버가
# 보일 글을 비워 내린 것(`text-null`)은 계약 위반이라 실패, 지금 앱 쪽 흉내가 모르는 칸
# 꼴(`unknown-format`)은 도구의 한계라 경고다 — 둘 다 조용히 건너뛰지 않는다.
DISPLAY_MISSING: Final[dict[str, tuple[Severity, str]]] = {
    "text-null": ("fail", "보일 글(text)이 빈 칸이 있다"),
    "unknown-format": ("warn", "칸 설정 꼴을 흉내 내지 못한다"),
}
ALERT_DIGEST_FIELDS: Final = ("fp", "scope")

_NP_DTYPES: Final[dict[str, Any]] = {
    "f8": np.float64,
    "f4": np.float32,
    "i1": np.int8,
    "u1": np.uint8,
    "i2": np.int16,
    "u2": np.uint16,
    "i4": np.int32,
    "u4": np.uint32,
    "i8": np.int64,
    "u8": np.uint64,
}


def h(data: bytes | str, n: int = SHORT) -> str:
    """sha256 앞 `n` 자."""
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()[:n]


def dumps(value: Json) -> str:
    """해시에 넣는 JSON — 키 차례 고정, 빈칸 없음, NaN 거절(정규화를 거친 값만 온다)."""
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


# --------------------------------------------------------------------------- 낱값 정규화
def _float(value: float, *, loose: bool) -> Json:
    if math.isnan(value):
        return None
    if math.isinf(value):
        return "+inf" if value > 0 else "-inf"
    if value == 0:
        return 0  # -0.0 과 0 을 하나로
    if loose:
        value = float(f"{value:.{LOOSE_DIGITS}g}")
    if value.is_integer() and abs(value) < 2**53:
        return int(value)  # 1.0 과 1 을 하나로(JSON · JS 는 둘을 가르지 않는다)
    return value


def canon(value: Any, *, loose: bool = False) -> Json:
    """JSON 수준의 정해진 꼴. 빈 값은 None 하나, 정수꼴 실수는 정수, 날짜는 ISO 글."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return _float(float(value), loose=loose)
    if isinstance(value, Decimal):
        return _float(float(value), loose=loose)
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value.replace("\r\n", "\n"))
    if isinstance(value, pd.Timestamp):
        if value.tzinfo is not None:
            value = value.tz_convert("UTC").tz_localize(None)
        if value == value.normalize():
            return str(value.date().isoformat())
        return str(value.isoformat())
    if isinstance(value, dt.datetime):
        if value.tzinfo is not None:
            value = value.astimezone(dt.timezone.utc).replace(tzinfo=None)
        if value.time() == dt.time(0):
            return value.date().isoformat()
        return value.isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, pd.Period):
        return str(value)
    if isinstance(value, (bytes, bytearray)):
        return {"bytes": h(bytes(value))}
    if isinstance(value, np.ndarray):
        return [canon(item, loose=loose) for item in value.tolist()]
    if isinstance(value, pd.DataFrame):
        columns, rows = table_rows(value, loose=loose)
        return {"columns": columns, "rows": rows}
    if isinstance(value, Mapping):
        if {"dtype", "bdata"} <= set(value):
            return canon(decode_bdata(value), loose=loose)
        return {str(key): canon(item, loose=loose) for key, item in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [canon(item, loose=loose) for item in value]
        return sorted(items, key=dumps) if isinstance(value, (set, frozenset)) else items
    try:
        if bool(pd.isna(value)):
            return None
    except (TypeError, ValueError):
        pass
    return str(value)


def decode_bdata(value: Mapping[str, Any]) -> list[Any]:
    """Plotly 6 의 꾸린 배열(`{"dtype","bdata","shape"}`)을 목록으로 푼다."""
    array = np.frombuffer(base64.b64decode(value["bdata"]), dtype=_NP_DTYPES[str(value["dtype"])])
    shape = value.get("shape")
    if shape:
        array = array.reshape([int(part) for part in str(shape).split(",")])
    listed: list[Any] = array.tolist()
    return listed


# --------------------------------------------------------------------------- 보이는 글
_TAG: Final = re.compile(r"<[^>]+>")
_STYLE: Final = re.compile(r"<(style|script)\b[^>]*>.*?</\1>", re.S | re.I)
_WS: Final = re.compile(r"\s+")
_MATERIAL_ICON: Final = re.compile(r":material/[a-z0-9_]+:")
_DIRECTIVE: Final = re.compile(r":[a-z]+(?:-[a-z]+)?\[([^\]]*)\]")
_HEADING: Final = re.compile(r"^#{1,6}\s+", re.M)


_DIRECTIVE_NAME: Final = re.compile(r":([a-z]+(?:-[a-z]+)?)\[")


def markup_style(texts: Iterable[str]) -> list[list[str]]:
    """보이는 글에서 걷는 꼴 — 아이콘 이름(`:material/…:`)과 색 지시문 이름(`:red-badge[…]`)."""
    icons: list[str] = []
    directives: list[str] = []
    for text in texts:
        icons.extend(match[len(":material/") : -1] for match in _MATERIAL_ICON.findall(str(text)))
        directives.extend(_DIRECTIVE_NAME.findall(_MATERIAL_ICON.sub(" ", str(text))))
    return [icons, directives]


def visible_text(markup: str) -> str:
    """html · Streamlit 마크다운 글에서 보이는 글만 — 태그 · 아이콘 지시문 · 머리 표지를 걷고 빈칸을
    하나로."""
    text = _STYLE.sub(" ", markup)
    text = _TAG.sub(" ", text)
    text = html_lib.unescape(text)
    text = _MATERIAL_ICON.sub(" ", text)
    text = _DIRECTIVE.sub(r"\1", text)
    text = _HEADING.sub("", text)
    return _WS.sub(" ", unicodedata.normalize("NFC", text)).strip()


_ESCAPED_OR_MARK: Final = re.compile(r"(\\.)|\*\*|__|`")


def plain_markdown(text: str) -> str:
    """Streamlit 마크다운 꾸밈을 걷은 글 — 굵게(`**` · `__`) · 코드 표지(백틱)를 걷고 사람 글
    막음(`literal_markdown` 의 역슬래시)을 푼다. 새 서버는 꾸밈 없는 글을 내리고 화면이 꼴을
    입힌다(모듈 색인 줄의 굵은 이름 · 「모듈 상태」 환경변수 줄의 코드 칸). 지금 앱 쪽 뜨기가
    등록표 `apptest.plain` 덩이에 쓴다."""
    return _ESCAPED_OR_MARK.sub(lambda match: match.group(1)[1:] if match.group(1) else "", text)


# --------------------------------------------------------------------------- 표
def _column_name(column: Any) -> Json:
    return [canon(part) for part in column] if isinstance(column, tuple) else canon(column)


def table_rows(frame: pd.DataFrame, *, loose: bool = False) -> tuple[list[Json], list[list[Json]]]:
    """열 이름과 행 값(정해진 꼴). 행 이름표(index)는 넣지 않는다 — 따로 `index_digest`."""
    columns = [_column_name(column) for column in frame.columns]
    rows = [
        [canon(value, loose=loose) for value in row]
        for row in frame.itertuples(index=False, name=None)
    ]
    return columns, rows


def index_digest(frame: pd.DataFrame) -> str | None:
    """기본 행 이름표(0..n-1)가 아니면 그 해시 — 계산 결과에서는 거르기 뒤 남은 흔적이라 덩이 해시에
    넣지 않는다."""
    index = frame.index
    if isinstance(index, pd.RangeIndex) and index.start == 0 and index.step == 1:
        return None
    return h(dumps([[canon(name) for name in index.names], [canon(v) for v in index.tolist()]]))


def frame_index_digest(cells: Sequence[Mapping[str, Any]] | None) -> str | None:
    """표 색인 칸(`api.table_csv.index_cells` 꼴 — 줄마다 {원래 값, 보일 글}, 기본 0 ~ n-1 색인이면
    None)의 해시. 화면이 감춘 색인도 막대 「(index)」 · CSV index=1 로 보이는 칸이라 등록표
    `normalize.frame_index` 덩이만 두 쪽이 따로 싣고 견준다(12차 b49 — 표 값 해시는 색인을
    걷는다)."""
    if not cells:
        return None
    return h(dumps([[canon(cell.get("value")), canon(cell.get("text"))] for cell in cells]))


# 칸 갈래(F4) — 두 판이 쓰는 이름이 다르다(지금 앱 `column_config` 의 type · 새 서버 칸의 kind).
# 보는 것은 화면이 그 칸을 무엇으로 그리나(수 · 글 · 체크) 하나다.
_NUMBER_KINDS: Final = frozenset({"number", "progress", "integer", "fixed1", "percent", "month"})


def kind_class(kind: str | None, values: Sequence[Any] = ()) -> str:
    """칸 갈래 이름 → 수(number) · 체크(checkbox) · 글(text). 날짜 칸은 두 판 모두 보이는 글로
    그려 글로 본다. 갈래가 없으면 값으로 — 빈 값 빼고 모두 참 거짓이면 체크, 모두 수면 수(Streamlit
    칸 설정 없는 칸 · React 표가 하는 그대로). 값이 하나도 없는 열은 갈래를 견주지 않는다(빈 칸은
    수 · 글이 같아 보인다 — 빈 글 "")."""
    present = [canon(value) for value in values]
    present = [value for value in present if value is not None and value != ""]
    if values is not None and len(values) and not present:
        return ""
    if kind:
        if kind in _NUMBER_KINDS:
            return "number"
        return "checkbox" if kind == "checkbox" else "text"
    if present and all(isinstance(value, bool) for value in present):
        return "checkbox"
    if present and all(
        isinstance(value, (int, float)) and not isinstance(value, bool) for value in present
    ):
        return "number"
    return "text"


def column_shape(
    label: Any, kind: str, help_text: Any = None, options: Sequence[Any] = ()
) -> list[Any]:
    """보이는 열 하나의 머리 꼴 — 이름표 · 칸 갈래 · 열 풍선 · 고름 선택지(F4 · F5)."""
    return [
        visible_text(str(label)),
        kind,
        visible_text(str(help_text or "")),
        [visible_text(str(option)) for option in options],
    ]


def table_block(
    frame: pd.DataFrame,
    *,
    key_columns: Sequence[str] = (),
    display: Sequence[Sequence[str]] | None = None,
    display_missing: str | None = None,
    header: Sequence[Sequence[Any]] | None = None,
    keep_values: bool = False,
) -> Block:
    """표 덩이. `display` 는 보이는 머리(첫 줄) + 칸 글 — 화면 표에서만 준다.

    등록표가 보이는 글을 견주라고 했는데(`normalize.display`) 뜨는 쪽이 짓지 못했으면
    `display_missing` 에 까닭(`DISPLAY_MISSING` 의 열쇠)을 적는다 — 견주기가 조용히 건너뛰지 않고
    그 까닭의 단계로 낸다."""
    columns, strict_rows = table_rows(frame)
    _, loose_rows = table_rows(frame, loose=True)
    names = [h(dumps(column), NAME_SHORT) for column in columns]
    block: Block = {
        "kind": "table",
        "n_rows": len(strict_rows),
        "n_cols": len(columns),
        "columns": h(dumps(columns)),
        "column_names": names,  # 이름 자체는 싣지 않는다(사내 판에서도 돌게)
        "strict": h(dumps([columns, strict_rows])),
        "loose": h(dumps([columns, loose_rows])),
        "unordered": h(dumps([columns, sorted(dumps(row) for row in loose_rows)])),
        "col_digests": {
            name: h(dumps([row[i] for row in loose_rows]), ROW_SHORT)
            for i, name in enumerate(names)
        },
        "row_digests": [h(dumps(row), ROW_SHORT) for row in loose_rows],
        "index": index_digest(frame),
    }
    if key_columns:
        wanted = [columns.index(canon(key)) for key in key_columns if canon(key) in columns]
        block["row_keys"] = [h(dumps([row[i] for i in wanted]), ROW_SHORT) for row in loose_rows]
        block["key_index"] = wanted  # 열쇠 열 자리 — 값을 실은 판이 열쇠 값을 보이려고
    if display is not None:
        shown = [[canon(cell) for cell in row] for row in display]
        block["display"] = h(dumps(shown))
        block["display_rows"] = [h(dumps(row), ROW_SHORT) for row in shown]
        width = max((len(row) for row in shown), default=0)
        block["display_cols"] = [
            h(dumps([row[i] if i < len(row) else None for row in shown]), ROW_SHORT)
            for i in range(width)
        ]
    elif display_missing is not None:
        if display_missing not in DISPLAY_MISSING:
            raise ValueError(f"모르는 보이는 글 빠짐 까닭 {display_missing}")
        block["display_missing"] = display_missing
    if header is not None:
        # 머리 꼴(이름표 · 칸 갈래 · 풍선 · 고름 선택지) — 보이는 글 견주기가 없는 표도 이것은 본다.
        shaped = [canon(list(column)) for column in header]
        block["header"] = h(dumps(shaped))
        block["header_cols"] = [h(dumps(column), ROW_SHORT) for column in shaped]
    if keep_values:  # 합성 표본에서만 — 실패 때 값을 보이려고
        block["values"] = {"columns": columns, "rows": loose_rows}
        if display is not None:
            block["values"]["display"] = [list(row) for row in display]
        if header is not None:
            block["values"]["header"] = [list(column) for column in header]
    return block


# --------------------------------------------------------------------------- 표 칸의 보이는
# 글(브라우저 흉내)
#
# 지금 앱의 `st.dataframe` 칸 글은 대부분 브라우저가 칸 설정(`column_config`)으로 입힌다. 새 서버는
# 보일 글을 지어 내린다(결정 4 · Q2 권장 가). 두 글을 견주려고 지금 앱 쪽 글을 칸 설정에서 흉내
# 낸다.
# 확실한 꼴만 — 글 · 고름(값 → 이름표) · printf(`%d` · `%.Nf` · 부호 깃발 `+` · 세 자리 끊음 `,` ·
# 앞뒤 글과 `%%`) · 진행 막대 percent. 모르는 꼴은 None 을 돌려 그 표의 보이는 글을 짓지 않는다(지어
# 낸 글로 거짓 통과 · 거짓 실패를 만들지 않게). Styler 표의 꼴 없는 칸은 Styler 표시 글을 쓴다
# (`browser_display` 의 `styled`).
_PRINTF: Final = re.compile(
    r"^(?P<head>(?:[^%]|%%)*)%(?P<sign>\+)?(?P<group>[,_])?(?P<prec>\.\d+)?(?P<conv>[dfis])"
    r"(?P<tail>(?:[^%]|%%)*)$"
)
# Streamlit 날짜 · 시각 칸 꼴(moment) 낱말 → strftime. 이 밖의 낱말이 든 꼴은 흉내 내지 않는다.
_MOMENT: Final = re.compile(r"YYYY|MM|DD|HH|mm|ss|[A-Za-z]")
_MOMENT_TOKENS: Final = {"YYYY": "%Y", "MM": "%m", "DD": "%d", "HH": "%H", "mm": "%M", "ss": "%S"}


def _js_fixed(value: float, digits: int) -> str:
    """JS `Number.prototype.toFixed` — 실제 이진 값에서 반은 0 에서 먼 쪽(파이썬 `%` 의 짝수
    반올림과 다름)."""
    quantum = Decimal(1).scaleb(-digits)
    fixed = Decimal(0.0 if value == 0 else value).quantize(quantum, rounding=ROUND_HALF_UP)
    return f"{fixed:f}"


def printf_cell(value: Any, pattern: str) -> str | None:
    """Streamlit 수 칸의 printf 꼴(sprintf-js) 하나. 모르는 꼴이면 None. 부호는 sprintf-js 규칙
    이다 — 값이 0 이상(−0 포함)이면 양수라 `+` 깃발에서 「+」, 음수면 늘 「-」(본 글의 부호를 떼고
    붙인다)."""
    match = _PRINTF.match(pattern)
    if match is None:
        return None
    number = canon(value)
    if number is None:
        return ""
    if not isinstance(number, (int, float)) or isinstance(number, bool):
        return None
    conv, prec = match.group("conv"), match.group("prec")
    if conv in ("d", "i"):
        body = str(int(number))  # sprintf-js 는 parseInt — 0 쪽으로 버린다
    elif conv == "f":
        body = _js_fixed(float(number), int(prec[1:]) if prec else 6)
    else:
        body = str(number)
    if conv in ("d", "i", "f"):
        positive = number >= 0
        if not positive or match.group("sign"):
            body = ("+" if positive else "-") + re.sub(r"^[+-]", "", body)
    group = match.group("group")
    if group and conv in ("d", "i", "f"):
        # Streamlit 의 sprintf-js 는 `,` · `_` 깃발로 정수 몫을 세 자리마다 끊는다(부호 ·
        # 소수 몫 뺌).
        sign = body[0] if body[:1] in "+-" and body[:1] else ""
        whole, dot, frac = body[len(sign) :].partition(".")
        whole = re.sub(r"\B(?=(\d{3})+(?!\d))", group, whole)
        body = f"{sign}{whole}{dot}{frac}"
    head = match.group("head").replace("%%", "%")
    tail = match.group("tail").replace("%%", "%")
    return f"{head}{body}{tail}"


def localized_cell(value: Any) -> str:
    """Streamlit 수 칸 꼴 `localized` — 프런트는 `Intl.NumberFormat(navigator.languages)`
    기본값(소수 0 ~ 3자리 · 반올림은 0 에서 먼 쪽 · 세 자리 끊음)이다. 한국어 · 영어 브라우저의 끊음
    글자(쉼표)로 흉내 낸다. 빈 값은 빈 글. 음의 0 은 Intl 처럼 「-0」(꼴 맞춤이 정수 0 으로
    접기 전에 본다)."""
    if isinstance(value, float) and value == 0 and math.copysign(1.0, value) < 0:
        return "-0"
    number = canon(value)
    if number is None:
        return ""
    if isinstance(number, bool) or not isinstance(number, (int, float)):
        return str(number)
    if isinstance(number, int):
        return f"{number:,}"
    rounded = Decimal(repr(abs(number))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    whole, _dot, frac = f"{rounded:f}".partition(".")
    frac = frac.rstrip("0")
    # Intl 기본 부호 표시(auto)는 0 으로 반올림된 음수에도 「-」 를 붙인다(-0.0004 → 「-0」).
    sign = "-" if number < 0 else ""
    return f"{sign}{int(whole):,}" + (f".{frac}" if frac else "")


def moment_cell(value: Any, pattern: str) -> str | None:
    """Streamlit 날짜 · 시각 칸의 moment 꼴 하나(YYYY · MM · DD · HH · mm · ss 만). 모르는 낱말이
    든 꼴이면 None. 빈 값은 빈 글이다."""
    tokens = _MOMENT.findall(pattern)
    if any(token not in _MOMENT_TOKENS for token in tokens):
        return None
    if value is None or value is pd.NaT or (isinstance(value, float) and math.isnan(value)):
        return ""
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError):
        return None
    # 빈 날짜 글(「NaT」 · 「」)이면 생성자가 NaT 를 돌려준다(스텁은 Timestamp 만 적는다).
    if pd.isna(stamp):
        return ""
    if stamp.tzinfo is not None:
        stamp = stamp.tz_convert("UTC").tz_localize(None)
    return _MOMENT.sub(lambda match: stamp.strftime(_MOMENT_TOKENS[match.group(0)]), pattern)


def default_number_text(value: float | int) -> str:
    """칸 설정 없는 수 칸 — Streamlit 프런트 `formatNumber(값)` 기본 갈래(numbro). 정수(정수 칸은
    걸음 1 → 소수 0자리)는 쉼표 없이, 실수는 소수 넷째 자리(1e-4 보다 작으면 그 지수만큼)에서
    toFixed 로 반올림하고 끝 0 을 뗀다(trimMantissa)."""
    number = float(value)
    if number.is_integer():
        return str(int(number))
    exponent = abs(int(f"{number:e}".split("e")[1]))
    body = _js_fixed(number, 4 if abs(number) >= 1e-4 else exponent)
    if "." in body:
        body = body.rstrip("0").rstrip(".")
    return "0" if body == "-0" else body


def number_cell_without_format(value: Any, step: Any) -> str | None:
    """꼴(format) 없는 수 칸(`NumberColumn(step=1)` 등 — Admin 표시순서 편집 표). Streamlit 프런트는
    걸음에서 소수 자리를 정해(걸음 1 → 0자리) 수를 보이므로 정수 걸음 · 정수 값은 쉼표 없는 정수
    글이다. 걸음이 없으면 기본 수 꼴(`default_number_text`), 정수 걸음에 정수 아닌 값 · 소수 걸음은
    흉내 내지 않는다(None)."""
    number = canon(value)
    if number is None:
        return ""
    if not isinstance(number, (int, float)) or isinstance(number, bool):
        return None
    if step is None:
        return default_number_text(number)
    step_value = canon(step)
    if isinstance(step_value, int) and not isinstance(step_value, bool) and isinstance(number, int):
        return str(number)
    return None


def shown_value(value: Any) -> str:
    """위젯 값 하나의 견줄 글(고른 값 덩이 — 지금 앱 위젯 값 · 새 서버 화면 상태 칸을 같은 꼴로).
    빈 값은 빈 글, 참 거짓은 True · False, 정수꼴 실수는 정수(120.0 ↔ 120), 날짜는 ISO 글."""
    shown = canon(value)
    if shown is None:
        return ""
    if isinstance(shown, bool):
        return "True" if shown else "False"
    if isinstance(shown, float):
        return repr(shown)
    if isinstance(shown, (list, dict)):
        return dumps(shown)
    return str(shown)


def browser_cell_text(value: Any, config: Mapping[str, Any] | None) -> str | None:
    """칸 설정 하나로 지은 보이는 글. 모르는 꼴이면 None. 칸 설정이 없는 수 값은 Streamlit 기본
    수 꼴(`default_number_text`)이다."""
    type_config = (config or {}).get("type_config") or {}
    kind = type_config.get("type")
    if kind is None:
        shown = canon(value)
        if isinstance(shown, (int, float)) and not isinstance(shown, bool):
            return default_number_text(shown)
        return "" if shown is None else str(shown)
    if kind == "text":
        shown = canon(value)
        return "" if shown is None else str(shown)
    if kind == "selectbox":
        labels = {
            canon(option.get("value")): option.get("label")
            for option in type_config.get("options") or []
            if isinstance(option, Mapping)
        }
        shown = canon(value)
        label = labels.get(shown, shown)
        return "" if label is None else str(label)
    if kind == "number":
        fmt = type_config.get("format")
        if fmt == "localized":
            return localized_cell(value)
        if isinstance(fmt, str):
            return printf_cell(value, str(fmt))
        return number_cell_without_format(value, type_config.get("step"))
    if kind in ("datetime", "date"):
        fmt = type_config.get("format")
        return moment_cell(value, str(fmt)) if isinstance(fmt, str) else None
    if kind == "progress" and type_config.get("format") == "percent":
        number = canon(value)
        if number is None:
            return ""
        if isinstance(number, (int, float)) and not isinstance(number, bool):
            # 설계 규칙 UI-DAT-12 — % 칸 글은 소수 둘째 자리 고정(`percent_progress_column` 머리).
            return f"{_js_fixed(float(number) * 100, 2)}%"
        return None
    return None


def _styled_column(config: Mapping[str, Any]) -> bool:
    """Styler 표시 글이 이 칸의 보이는 글인가 — Streamlit 프런트(`getCellFromArrow`)는 글 칸과 꼴을
    정하지 않은 수 칸에서만 Styler 글을 쓰고, 칸 설정 꼴(`format`)이 있으면 그 꼴이 이긴다."""
    type_config = config.get("type_config") or {}
    kind = type_config.get("type")
    return kind in (None, "text", "number") and not type_config.get("format")


def browser_display(
    frame: pd.DataFrame,
    column_config: Mapping[str, Any],
    styled: pd.DataFrame | None = None,
) -> list[list[str]] | None:
    """화면 표의 보이는 머리 + 칸 글(숨긴 칸 · 이름표 빼고). 한 칸이라도 모르는 꼴이면 None.

    `styled` 는 Styler 를 건 표의 표시 글(Arrow 의 `styler.display_values` — 같은 꼴 · 같은 줄
    차례)이다. 있으면 그 표시 글을 쓰는 칸(`_styled_column`)은 그 글이다."""
    shown_columns = []
    for column in frame.columns:
        config = column_config.get(str(column)) or {}
        if config.get("hidden"):
            continue
        shown_columns.append((column, config))
    header = [str(config.get("label") or column) for column, config in shown_columns]
    use_styled = {
        column
        for column, config in shown_columns
        if styled is not None and column in styled.columns and _styled_column(config)
    }
    rows: list[list[str]] = []
    for position, record in enumerate(frame.itertuples(index=False, name=None)):
        values = dict(zip(frame.columns, record, strict=True))
        row = []
        for column, config in shown_columns:
            if column in use_styled and styled is not None:
                cell = styled[column].iloc[position]
                text: str | None = "" if cell is None else str(cell)
            else:
                text = browser_cell_text(values[column], config)
            if text is None:
                return None
            row.append(text)
        rows.append(row)
    return [header, *rows]


def browser_header(
    frame: pd.DataFrame, column_config: Mapping[str, Any], *, editable: bool = False
) -> list[list[Any]]:
    """화면 표의 보이는 열마다 머리 꼴(`column_shape`) — 숨긴 칸 빼고, 칸 설정의 이름표 · type ·
    풍선 · 고름 선택지(이름표). 칸 설정이 없는 칸은 값으로 갈래를 짓는다(`kind_class`). 고름
    선택지는 고칠 수 있는 칸(편집 표 · 잠기지 않은 칸)에서만 보인다 — 읽기 표의 고름 칸은 값을
    이름표로 바꿔 보일 뿐이다."""
    out: list[list[Any]] = []
    for column in frame.columns:
        config = column_config.get(str(column)) or {}
        if config.get("hidden"):
            continue
        type_config = config.get("type_config") or {}
        options = [
            option.get("label", option.get("value")) if isinstance(option, Mapping) else option
            for option in type_config.get("options") or []
        ]
        if not editable or config.get("disabled"):
            options = []
        out.append(
            column_shape(
                config.get("label") or column,
                kind_class(type_config.get("type"), frame[column].tolist()),
                config.get("help"),
                options,
            )
        )
    return out


# --------------------------------------------------------------------------- 그림(Plotly)
DATA_FIELDS: Final = (
    "type", "name", "mode", "orientation", "x", "y", "z", "base", "text", "texttemplate",
    "hovertext", "hovertemplate", "customdata", "labels", "values", "ids", "parents",
    "cells", "header", "xaxis", "yaxis", "visible", "showlegend", "legendgroup",
)  # fmt: skip
_AXIS_KEY: Final = re.compile(r"^[xy]axis\d*$")
_AXIS_FIELDS: Final = ("tickvals", "ticktext", "categoryarray", "range", "type", "title")
# 그림 주석의 값 칸 — 글 · 자리 · 붙는 자리 · 밀림 · 화살표와 글꼴(색 · 크기 · 서체). 주석 글꼴
# 색은 자료에 따라 바뀌는 뜻 있는 색이라(가용설비 Static 대비 일정 그림) 값 해시에 든다.
_ANNOTATION_FIELDS: Final = (
    "text", "x", "y", "xref", "yref", "font", "xanchor", "yanchor", "xshift", "yshift", "showarrow",
)  # fmt: skip


def point_rows(trace: Mapping[str, Any]) -> list[str]:
    """다듬은 trace 의 점마다 방향을 뺀 값 요약 — [customdata 행, 그 점의 막대 색(`marker.color` 가
    점마다 배열이면 그 칸, 한 값이면 그 값), trace 의 `hovertemplate`(풍선이 어느 칸을 어떤 이름으로
    보이나 — 방향 없는 글)]. x · y 가 뒤바뀐 세운 막대 ↔ 눕힌 막대를 값으로 맞댄다(`fp_compare` 그림
    `moved` 좁힘). customdata 도 점마다 색도 없으면 빈 목록이다."""
    custom = trace.get("customdata")
    rows = custom if isinstance(custom, list) else []
    marker = trace.get("marker")
    color = marker.get("color") if isinstance(marker, Mapping) else None
    colors = color if isinstance(color, list) else None
    hover = trace.get("hovertemplate")
    size = max(len(rows), len(colors or ()))
    return [
        h(
            dumps(
                [
                    rows[i] if i < len(rows) else None,
                    color if colors is None else colors[i] if i < len(colors) else None,
                    hover,
                ]
            ),
            ROW_SHORT,
        )
        for i in range(size)
    ]


def figure_block(spec: str | Mapping[str, Any]) -> Block:
    """값(자료 · 축 눈금 · 범주) 해시와 꼴(색 · 글꼴 · 치수) 해시를 따로 낸다. 테마 견본은 뺀다.
    `trace_rows` 는 trace 마다 점 행 요약(`point_rows`)이다 — 앞 칸 · 해시에는 들지 않는다."""
    figure: Mapping[str, Any] = json.loads(spec) if isinstance(spec, str) else spec
    data = figure.get("data") or []
    layout = dict(figure.get("layout") or {})
    layout.pop("template", None)
    traces_data, traces_style, traces_rows = [], [], []
    for raw in data:
        trace = canon(raw, loose=True)
        traces_data.append({k: trace.get(k) for k in DATA_FIELDS if k in trace})
        traces_style.append({k: v for k, v in trace.items() if k not in DATA_FIELDS})
        traces_rows.append(point_rows(trace))
    axes = {
        key: {k: canon(value.get(k), loose=True) for k in _AXIS_FIELDS if k in value}
        for key, value in layout.items()
        if _AXIS_KEY.match(key) and isinstance(value, Mapping)
    }
    annotations = [
        canon({k: note.get(k) for k in _ANNOTATION_FIELDS}, loose=True)
        for note in layout.get("annotations") or []
        if isinstance(note, Mapping)
    ]
    style_layout = canon({k: v for k, v in layout.items() if k != "annotations"}, loose=True)
    return {
        "kind": "figure",
        "n_traces": len(data),
        "data": h(dumps([traces_data, axes, annotations])),
        "trace_digests": [h(dumps(trace), ROW_SHORT) for trace in traces_data],
        "style": h(dumps([traces_style, style_layout])),
        "trace_rows": traces_rows,
    }


# --------------------------------------------------------------------------- 글 · 지표 · 항목 ·
# 알림 · 값
def text_block(
    texts: Iterable[str], *, style: Sequence[Any] | None = None, keep_values: bool = False
) -> Block:
    """글 덩이 — 보이는 글만, 빈 글은 뺀다. 차례가 뜻이 있다.

    걷어 낸 꼴(아이콘 · 배지 색 — `markup_style`)은 `style` 해시로 따로 싣는다. 새 서버처럼 꼴을
    글 밖 칸으로 내리면 부르는 쪽이 `style` 을 같은 꼴(`[아이콘들, 지시문들]`)로 준다."""
    raw = [str(text) for text in texts]
    items = [text for text in (visible_text(text) for text in raw) if text]
    shape = canon(list(style)) if style is not None else markup_style(raw)
    block: Block = {
        "kind": "text",
        "n": len(items),
        "digest": h(dumps(items)),
        "item_digests": [h(text, ROW_SHORT) for text in items],
        "style": h(dumps(shape)),
    }
    if keep_values:
        block["values"] = items
        block["style_values"] = shape
    return block


def metrics_block(
    pairs: Iterable[Sequence[str]],
    *,
    tones: Sequence[str | None] | None = None,
    keep_values: bool = False,
) -> Block:
    """지표 덩이 — (이름, 값[, 곁 글]) 차례. 이름 · 값은 보이는 글로 다듬는다.

    카드 상태색(`status_metric` 의 tone — 없으면 평상 `neutral`)은 `style` 해시로 따로 싣는다."""
    items = [[visible_text(str(part)) for part in pair] for pair in pairs]
    given = list(tones or [])
    shape = [str(given[i]) if i < len(given) and given[i] else "neutral" for i in range(len(items))]
    block: Block = {
        "kind": "metrics",
        "n": len(items),
        "digest": h(dumps(items)),
        "item_digests": [h(dumps(item), ROW_SHORT) for item in items],
        "style": h(dumps(shape)),
    }
    if keep_values:
        block["values"] = items
        block["style_values"] = shape
    return block


def items_block(items: Iterable[Sequence[str] | str], *, keep_values: bool = False) -> Block:
    """항목 덩이 — 조건 패널 줄 · 메뉴처럼 글 묶음의 차례 목록."""
    rows = [
        visible_text(item) if isinstance(item, str) else [visible_text(str(p)) for p in item]
        for item in items
    ]
    block: Block = {
        "kind": "items",
        "n": len(rows),
        "digest": h(dumps(rows)),
        "item_digests": [h(dumps(row), ROW_SHORT) for row in rows],
    }
    if keep_values:
        block["values"] = rows
    return block


# DB 파일 자리(알림 글의 「- 파일:」 줄 등) — 두 쪽은 제 DB 폴더를 적는다(지금 앱은 체크아웃
# `data/`, 새 서버는 받은 DB 폴더 — 7차 반박 F1). 폴더는 표지로 바꾸고 파일 이름만 견준다.
_DB_PATH: Final = re.compile(
    r"(?:[A-Za-z]:)?[^\s\"'`()<>|]*[/\\](capa_simulation|equipment_availability)\.duckdb"
)
DB_FOLDER_MARK: Final = "<DB>"


def db_paths_marked(value: Any) -> Any:
    """글 안 DB 파일 자리의 폴더를 표지로(`<DB>/capa_simulation.duckdb`) — 글이 아니면 그대로."""
    if not isinstance(value, str):
        return value
    return _DB_PATH.sub(lambda match: f"{DB_FOLDER_MARK}/{match.group(1)}.duckdb", value)


def canon_alert(note: Mapping[str, Any]) -> dict[str, Json]:
    """알림 하나의 견줄 꼴 — `ALERT_FIELDS` 와 딸린 표의 칸 해시. 새 서버의 `text` 는 `short` 와
    같은 칸이다. 글의 DB 파일 폴더는 표지로 바꾼다(`db_paths_marked`)."""
    source = {name: db_paths_marked(value) for name, value in dict(note).items()}
    if "short" not in source and "text" in source:
        source["short"] = source["text"]
    record: dict[str, Json] = {
        name: canon(source.get(name)) for name in ALERT_FIELDS if source.get(name) not in (None, "")
    }
    if source.get("code") in ALERT_LABEL_APART:
        record.pop("scope_label", None)
    tables = source.get("tables") or []
    if tables and source.get("active", True):
        record["tables"] = [h(dumps(canon(table, loose=True)), ROW_SHORT) for table in tables]
    return record


def alerts_block(notes: Sequence[Mapping[str, Any]], *, keep_values: bool = False) -> Block:
    """알림 덩이 — 차례대로 견준다(같은 화면이면 내는 차례도 같아야 한다)."""
    records = [canon_alert(note) for note in notes]
    digests = [
        {name: canon(note.get(name)) for name in ALERT_DIGEST_FIELDS if note.get(name)}
        for note in notes
    ]
    block: Block = {
        "kind": "alerts",
        "n": len(records),
        "codes": sorted(Counter(str(r.get("code", "")) for r in records).items()),
        "digest": h(dumps(records)),
        "item_digests": [h(dumps(record), ROW_SHORT) for record in records],
        "fp_digest": h(dumps(digests)) if all(digests) and digests else None,
    }
    if keep_values:
        block["values"] = records
    return block


def vega_value(spec: Mapping[str, Any], datasets: Mapping[str, Any]) -> dict[str, Any]:
    """Vega-Lite 그림 덩이의 견줄 값 — 명세(자료 이름을 차례 번호 `#n` 로)와 자료 표 목록.

    자료 이름은 두 판이 다르게 짓는다(지금 앱은 Arrow 바이트 해시, 새 서버는 행 해시) — 그리는
    데 뜻이 없어 차례로 바꾼다. 자료는 지금 앱 쪽이 틀(Arrow 를 판다스로), 새 서버 쪽이 행 목록이다
    — 둘 다 표로 펴서 `canon` 이 같은 꼴(날짜는 ISO 글)로 본다. `value_block` 으로 감싼다."""
    names = [str(name) for name in datasets]
    text = json.dumps(spec, ensure_ascii=False)
    for index, name in enumerate(names):
        text = text.replace(json.dumps(name, ensure_ascii=False), json.dumps(f"#{index}"))
    frames = [
        data if isinstance(data, pd.DataFrame) else pd.DataFrame.from_records(list(data))
        for data in datasets.values()
    ]
    return {"spec": json.loads(text), "datasets": frames}


def value_block(value: Any, *, keep_values: bool = False) -> Block:
    """표가 아닌 값 덩이(사전 · 튜플 · 낱값) — 계산 결과에 붙은 `attrs` 의 사전 · 튜플 꼴."""
    if isinstance(value, pd.DataFrame):
        return table_block(value, keep_values=keep_values)
    strict, loose = canon(value), canon(value, loose=True)
    block: Block = {
        "kind": "value",
        "type": type(value).__name__,
        "n": len(value) if isinstance(value, (Mapping, list, tuple)) else 1,
        "strict": h(dumps(strict)),
        "loose": h(dumps(loose)),
    }
    if keep_values:
        block["values"] = loose
    return block


# --------------------------------------------------------------------------- 파일(엑셀 · CSV · zip)
_NS: Final = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_RID: Final = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_M: Final = "{" + _NS["m"] + "}"


def _shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(f"{_M}t")) for si in root.findall("m:si", _NS)]


def _sheet_cell(cell: ET.Element, shared: Sequence[str]) -> list[Json]:
    kind = cell.get("t")
    value_node = cell.find("m:v", _NS)
    inline = cell.find("m:is", _NS)
    value: Any
    if kind == "s" and value_node is not None and value_node.text is not None:
        value = shared[int(value_node.text)]
    elif kind == "inlineStr" and inline is not None:
        value = "".join(t.text or "" for t in inline.iter(f"{_M}t"))
    elif value_node is not None and value_node.text is not None:
        value = float(value_node.text) if kind in (None, "n") else value_node.text
    else:
        value = None
    group = "s" if kind in ("s", "inlineStr", "str") else (kind or "n")
    return [cell.get("r"), group, canon(value, loose=True)]


def xlsx_block(data: bytes) -> Block:
    """통 바이트 해시(엄격) + 시트마다 칸 값 해시(값) + 서식 · 차트 해시(꼴). 표준 라이브러리로
    연다."""
    archive = zipfile.ZipFile(io.BytesIO(data))
    names = archive.namelist()
    shared = _shared_strings(archive)
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = {rel.get("Id"): str(rel.get("Target")) for rel in rels}
    sheets: dict[str, Block] = {}
    sheet_nodes = workbook.find("m:sheets", _NS)
    for sheet in [] if sheet_nodes is None else list(sheet_nodes):
        path = "xl/" + target[sheet.get(_RID)].lstrip("/").removeprefix("xl/")
        root = ET.fromstring(archive.read(path))
        rows: list[list[list[Json]]] = []
        styles: list[list[str | None]] = []
        for row in root.iter(f"{_M}row"):
            cells = row.findall("m:c", _NS)
            rows.append([_sheet_cell(cell, shared) for cell in cells])
            styles.extend([cell.get("r"), cell.get("s")] for cell in cells)
        cols = root.find("m:cols", _NS)
        layout = ET.tostring(cols, encoding="unicode") if cols is not None else ""
        sheets[h(str(sheet.get("name")), NAME_SHORT)] = {  # 시트 이름은 해시로만
            "n_rows": len(rows),
            "cells": h(dumps(rows)),
            "row_digests": [h(dumps(row), ROW_SHORT) for row in rows],
            "style_refs": h(dumps(styles)),
            "layout": h(layout),
        }
    style_xml = archive.read("xl/styles.xml") if "xl/styles.xml" in names else b""
    charts = sorted(name for name in names if name.startswith("xl/charts/"))
    return {
        "kind": "xlsx",
        "raw": h(data),
        "parts": h(dumps(sorted(names))),
        "sheets": sheets,
        "styles": h(style_xml),
        "charts": h(b"".join(archive.read(name) for name in charts)),
        "n_charts": len(charts),
    }


def csv_block(data: bytes) -> Block:
    """CSV — 바이트가 계약이라 통 해시 + 글 그대로 읽은 칸(수로 바꾸지 않는다) + BOM 유무."""
    text = data.decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text)))
    header, body = (rows[0], rows[1:]) if rows else ([], [])
    frame = pd.DataFrame(body, columns=header) if header else pd.DataFrame()
    block = table_block(frame)
    block.update({"kind": "csv", "raw": h(data), "bom": data.startswith(b"\xef\xbb\xbf")})
    return block


def zip_block(data: bytes) -> Block:
    """엑셀이 아닌 zip — 통 바이트 해시 + 항목마다 「이름 해시 = 바이트 해시」."""
    archive = zipfile.ZipFile(io.BytesIO(data))
    members = sorted((name, h(archive.read(name), ROW_SHORT)) for name in archive.namelist())
    return {
        "kind": "zip",
        "raw": h(data),
        "n": len(members),
        "digest": h(dumps(members)),
        "item_digests": [f"{h(name, NAME_SHORT)}={digest}" for name, digest in members],
    }


def file_block(name: str | None, data: Any) -> Block:
    """내려받기 바이트 하나 — 엑셀 · zip · CSV 를 가려 그 꼴 덩이로."""
    if callable(data):
        return {"kind": "file", "deferred": True, "name_digest": h(name or "", NAME_SHORT)}
    payload = data.encode("utf-8") if isinstance(data, str) else data
    if not isinstance(payload, (bytes, bytearray)):
        return {"kind": "file", "unknown": type(data).__name__}
    raw = bytes(payload)
    block: Block
    if raw[:2] == b"PK" and "xl/workbook.xml" in zipfile.ZipFile(io.BytesIO(raw)).namelist():
        block = xlsx_block(raw)
    elif raw[:2] == b"PK":
        block = zip_block(raw)
    elif (name or "").lower().endswith(".csv"):
        block = csv_block(raw)
    else:
        block = {"kind": "file", "raw": h(raw)}
    block["name_digest"] = h(name or "", NAME_SHORT)
    block["size"] = len(raw)
    return block


# --------------------------------------------------------------------------- 지문 목록
def manifest(header: Mapping[str, Any], blocks: Mapping[str, Block]) -> dict[str, Any]:
    """지문 목록 — 머리 + 덩이 id 차례로 정렬한 덩이."""
    return {"schema": SCHEMA, "header": dict(header), "blocks": dict(sorted(blocks.items()))}


def load_manifest(text: str) -> dict[str, Any]:
    data = json.loads(text)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"지문 목록 꼴이 아니다(schema {SCHEMA} 아님)")
    return data


# --------------------------------------------------------------------------- 견줌
@dataclass(frozen=True)
class Finding:
    """견줌 한 줄. `fail` 만 실패로 센다 — `warn` · `info` 는 알리기만."""

    block: str
    severity: Severity
    code: str
    detail: str

    def line(self, tag: str | None = None) -> str:
        """사람이 읽는 줄. `tag` 를 주면 덩이 id 뒤 대괄호에 싣는다(`fp_compare --declared` 의 꼴
        이름 — 값이 아닌 정해진 낱말)."""
        mark = {"fail": "✗", "warn": "!", "info": "·"}[self.severity]
        where = self.block if tag is None else f"{self.block} [{tag}]"
        return f"{mark} {where}: {self.detail}"

    def as_json(self) -> dict[str, str]:
        return asdict(self)


def compare(
    left: Mapping[str, Any],
    right: Mapping[str, Any],
    *,
    show_values: bool = False,
    only: Iterable[str] | None = None,
) -> list[Finding]:
    """두 지문 목록의 다른 곳. 머리(입력 · 오늘 · 모듈 판)가 다르면 견주지 않고 그 줄만 낸다.

    `only` 를 주면 그 덩이 id 들만 견준다(새 서버가 아직 일부 화면만 옮겼을 때 — 등록표의
    「새 서버 경로」 가 찬 덩이). `show_values` 는 두 목록 모두 값을 실었을 때(합성 표본 판)만 값을
    보인다.
    """
    head_left, head_right = left.get("header", {}), right.get("header", {})
    refused = [
        Finding("(머리)", "fail", "header", f"머리 다름 — {key}: 입력이 다르면 견주지 않는다")
        for key in HEADER_MUST_MATCH
        if head_left.get(key) != head_right.get(key)
    ]
    refused += [
        Finding("(머리)", "fail", "header", f"머리 다름 — {key}: 두 판의 조건이 다르다")
        for key in HEADER_MATCH_WHEN_BOTH
        if key in head_left and key in head_right and head_left[key] != head_right[key]
    ]
    if refused:
        return refused
    notes = [
        Finding(
            "(머리)",
            "info",
            "today-unapplied",
            f"{side} 서버는 「오늘」 을 얼리지 않았다(서버 오늘 {head.get('today_seen')}) — 오늘에"
            " 기대는 덩이는 뜨지 않았다",
        )
        for side, head in (("왼쪽", head_left), ("오른쪽", head_right))
        if head.get("today_applied") is False
    ]
    loose = (head_right.get("unregistered") or {}).get("data") or []
    if loose:
        # 새 서버 응답에 있으나 등록표에 없는 자료 덩이 — 견주지 않았다는 것을 알린다(F3).
        notes.append(
            Finding(
                "(머리)",
                "info",
                "unregistered",
                f"등록표 밖 자료 덩이 {len(loose)}개는 견주지 않았다 — " + ", ".join(loose),
            )
        )
    blocks_left, blocks_right = left["blocks"], right["blocks"]
    ids = sorted(set(blocks_left) | set(blocks_right))
    if only is not None:
        wanted = set(only)
        ids = [bid for bid in ids if bid in wanted]
    found: list[Finding] = notes
    for bid in ids:
        x, y = blocks_left.get(bid), blocks_right.get(bid)
        if x is None or y is None:
            side = "왼쪽" if x is None else "오른쪽"
            found.append(Finding(bid, "fail", "missing", f"{side}에 없음"))
        elif x.get("kind") != y.get("kind"):
            found.append(
                Finding(bid, "fail", "kind", f"갈래 다름 {x.get('kind')} ≠ {y.get('kind')}")
            )
        else:
            found.extend(_compare_block(bid, x, y, show_values))
    return found


def block_size(block: Mapping[str, Any]) -> int:
    """덩이 크기 — 글 · 알림 · 값 덩이는 `n`, 표는 `n_rows`, 그림은 `n_traces`(없으면 0)."""
    for key in ("n", "n_rows", "n_traces"):
        value = block.get(key)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return 0


def unfilled(
    left: Mapping[str, Any], right: Mapping[str, Any], required: Iterable[str]
) -> list[Finding]:
    """두 쪽 모두 있고 비지 않아야(크기 ≥ 1) 하는 덩이 가운데 그렇지 않은 것 — 견주기는 두 쪽 모두
    없는 덩이를 건너뛰므로 변형 표본이 그 덩이를 세웠는지는 따로 본다(`fp_compare
    --require-filled`). 크기는 덩이 갈래마다 다른 칸이다 — 글 · 알림 · 값 `n`, 표 `n_rows`, 그림
    `n_traces`(`block_size`)."""
    out: list[Finding] = []
    for bid in required:
        sides = [("왼쪽", left["blocks"].get(bid)), ("오른쪽", right["blocks"].get(bid))]
        empty = [side for side, block in sides if block is None or not block_size(block)]
        if empty:
            detail = f"{' · '.join(empty)}에 없거나 빔 — 이 표본이 세워야 하는 덩이"
            out.append(Finding(bid, "fail", "unfilled", detail))
    return out


def stood(
    left: Mapping[str, Any], right: Mapping[str, Any], absent: Iterable[str]
) -> list[Finding]:
    """이 회차에 서지 않아야 하는 덩이(등록표 회차 `absent` — 「서지 않음」 표기) 가운데 두 쪽 모두
    선 것 — 실패. 두 쪽 값이 같으면 견주기는 통과시키므로, 서지 않음을 뜻으로 둔 덩이(빈 설비 DB
    회차의 호기 목록 · 그림 등 — 지금 앱 쪽 「샘플 데이터」 끔이 걸렸는지)는 이것이 따로 본다.
    한쪽에만 선 덩이는 견주기가 이미 「…에 없음」 실패로 낸다(두 번 세지 않는다)."""
    out: list[Finding] = []
    for bid in absent:
        if bid in left["blocks"] and bid in right["blocks"]:
            detail = "두 쪽 모두 섬 — 이 회차에 서지 않아야 하는 덩이(서지 않음 표기)"
            out.append(Finding(bid, "fail", "stood", detail))
    return out


def _compare_header(bid: str, x: Block, y: Block, show: bool) -> list[Finding]:
    """머리 꼴(이름표 · 칸 갈래 · 열 풍선 · 고름 선택지). 다르면 꼴 경고 — 엄격 판에서는 실패로
    센다.
    한쪽만 지었으면(앞 판 지문 · Altair 자료처럼 칸 설정이 없는 표) 견주지 않는다."""
    if "header" not in x or "header" not in y or x["header"] == y["header"]:
        return []
    cols_x, cols_y = x.get("header_cols") or [], y.get("header_cols") or []
    columns = [i for i, (p, q) in enumerate(zip(cols_x, cols_y, strict=False)) if p != q]
    if len(cols_x) != len(cols_y):
        columns += list(range(min(len(cols_x), len(cols_y)), max(len(cols_x), len(cols_y))))
    detail = (
        f"머리 꼴 다름(이름표 · 칸 갈래 · 열 풍선 · 고름 선택지) — 열 {len(cols_x)} / "
        f"{len(cols_y)}, 다른 자리 {columns[:6]}"
    )
    out = [Finding(bid, "warn", "header", detail)]
    shown_x = x.get("values", {}).get("header") if show else None
    shown_y = y.get("values", {}).get("header") if show else None
    if shown_x and shown_y and columns:
        i = columns[0]
        left = shown_x[i] if i < len(shown_x) else None
        right = shown_y[i] if i < len(shown_y) else None
        out.append(Finding(bid, "warn", "header-values", f"열 {i} — {left} → {right}"))
    return out


def _compare_table(bid: str, x: Block, y: Block, show: bool) -> list[Finding]:
    out: list[Finding] = _compare_header(bid, x, y, show)
    if "frame_index" in x and "frame_index" in y and x["frame_index"] != y["frame_index"]:
        # 등록표 `normalize.frame_index` 덩이 — 막대 「(index)」 · CSV index=1 로 보이는 표 색인.
        detail = "표 색인 다름(막대 「(index)」 · CSV index=1) — " + (
            "한쪽만 기본 색인" if None in (x["frame_index"], y["frame_index"]) else "값 다름"
        )
        out.append(Finding(bid, "fail", "frame-index", detail))
    if x["loose"] == y["loose"]:
        if x["strict"] != y["strict"]:
            out.append(Finding(bid, "info", "float-tail", "같음(부동소수 끝자리만 다름)"))
        if x.get("index") != y.get("index"):
            out.append(
                Finding(
                    bid,
                    "warn",
                    "index",
                    "값은 같고 행 이름표(index)만 다름 — 화면이 이름표를 보이면 확인",
                )
            )
        if x.get("kind") == "csv" and x.get("raw") != y.get("raw"):
            out.append(
                Finding(bid, "warn", "csv-bytes", "칸은 같고 바이트만 다름(BOM · 줄 끝 · 따옴표)")
            )
        out.extend(_compare_display(bid, x, y, show))
        return out
    if x["columns"] != y["columns"]:
        gone = [c for c in x["column_names"] if c not in y["column_names"]]
        new = [c for c in y["column_names"] if c not in x["column_names"]]
        same_set = sorted(x["column_names"]) == sorted(y["column_names"])
        what = "차례만 다름" if same_set else f"다름 — 빠짐 {len(gone)} · 새로 {len(new)}"
        out.append(Finding(bid, "fail", "columns", f"열 {what}"))
    if x["unordered"] == y["unordered"]:
        out.append(
            Finding(bid, "fail", "row-order", "행 차례만 다름(내용 같음) — 정렬 · 표시순서를 본다")
        )
        # 보이는 글은 행 차례를 빼고 견준다 — 행 차례 줄만 내고 돌아서면 칸 서식 다름이 숨는다.
        out.extend(_compare_display(bid, x, y, show, reordered=True))
        return out
    if x["n_rows"] != y["n_rows"]:
        out.append(Finding(bid, "fail", "n-rows", f"행 수 {x['n_rows']} → {y['n_rows']}"))
    keyed = _keyed_rows(x, y)
    diff_cols = [c for c, d in x["col_digests"].items() if y["col_digests"].get(c) not in (None, d)]
    if diff_cols and (keyed is None or keyed.aligned):
        # 열 요약값은 자리로 견준다 — 행이 넣기 · 빼기로 밀렸으면 모든 열이 다르다고 나오므로 열쇠
        # 집합이 같고 차례도 같을 때만 낸다(아니면 아래 열쇠 줄이 말한다).
        names = _column_labels(x, y) if show else {}
        label = [names.get(c, c) for c in diff_cols]
        out.append(Finding(bid, "fail", "column-values", f"다른 열 {len(diff_cols)}개 {label}"))
    if keyed is not None:
        out.extend(_keyed_findings(bid, x, y, keyed, show))
        return out
    count_x: Counter[str] = Counter(x["row_digests"])
    count_y: Counter[str] = Counter(y["row_digests"])
    only_x, only_y = sum((count_x - count_y).values()), sum((count_y - count_x).values())
    out.append(
        Finding(
            bid,
            "fail",
            "rows",
            f"행 — 왼쪽에만 {only_x} · 오른쪽에만 {only_y} (전체 {x['n_rows']} / {y['n_rows']})",
        )
    )
    pairs = zip(x["row_digests"], y["row_digests"], strict=False)
    positions = [i for i, (p, q) in enumerate(pairs) if p != q]
    if positions:
        out.append(Finding(bid, "fail", "first-rows", f"처음 다른 행 위치 {positions[:5]}"))
        if show and "values" in x and "values" in y:
            cols = x["values"]["columns"]
            for i in positions[:3]:
                if i < len(x["values"]["rows"]) and i < len(y["values"]["rows"]):
                    r1, r2 = x["values"]["rows"][i], y["values"]["rows"][i]
                    cells = [
                        (cols[j], r1[j], r2[j])
                        for j in range(min(len(r1), len(r2), len(cols)))
                        if r1[j] != r2[j]
                    ]
                    text = " · ".join(f"{c}: {p} → {q}" for c, p, q in cells[:4])
                    out.append(Finding(bid, "fail", "row-values", f"행 {i} — {text}"))
    return out


@dataclass(frozen=True)
class _Keyed:
    """열쇠(등록표 `key_columns`)로 맞춘 두 표 — 빠진 열쇠 · 새 열쇠 · 같은 열쇠에서 바뀐 행."""

    gone: list[str]
    new: list[str]
    changed: list[str]
    aligned: bool  # 열쇠 집합 · 차례가 같다(자리 견줌이 뜻이 있다)


def _keyed_rows(x: Block, y: Block) -> _Keyed | None:
    """두 덩이 모두 열쇠가 있고 겹치지 않으면 열쇠로 맞춘다. 아니면 None(자리 견줌으로 물러선다)."""
    keys_x, keys_y = x.get("row_keys"), y.get("row_keys")
    if not keys_x or not keys_y:
        return None
    if len(set(keys_x)) != len(keys_x) or len(set(keys_y)) != len(keys_y):
        return None
    if len(keys_x) != len(x["row_digests"]) or len(keys_y) != len(y["row_digests"]):
        return None
    row_x = dict(zip(keys_x, x["row_digests"], strict=True))
    row_y = dict(zip(keys_y, y["row_digests"], strict=True))
    gone = [key for key in keys_x if key not in row_y]
    new = [key for key in keys_y if key not in row_x]
    changed = [key for key in keys_x if key in row_y and row_x[key] != row_y[key]]
    return _Keyed(gone, new, changed, aligned=list(keys_x) == list(keys_y))


def _keyed_findings(bid: str, x: Block, y: Block, keyed: _Keyed, show: bool) -> list[Finding]:
    detail = (
        f"열쇠로 맞춤 — 빠진 열쇠 {len(keyed.gone)} · 새 열쇠 {len(keyed.new)} · "
        f"같은 열쇠에서 바뀐 행 {len(keyed.changed)}"
    )
    out = [Finding(bid, "fail", "keyed-rows", detail)]
    if not (show and "values" in x and "values" in y):
        return out
    cols = x["values"]["columns"]
    index = x.get("key_index") or []
    by_x = dict(zip(x["row_keys"], x["values"]["rows"], strict=False))
    by_y = dict(zip(y["row_keys"], y["values"]["rows"], strict=False))

    def key_text(row: Sequence[Any]) -> str:
        return " · ".join(str(row[i]) for i in index if i < len(row)) or "?"

    for key in keyed.changed[:3]:
        r1, r2 = by_x[key], by_y[key]
        cells = [
            (cols[j], r1[j], r2[j])
            for j in range(min(len(r1), len(r2), len(cols)))
            if r1[j] != r2[j]
        ]
        text = " · ".join(f"{c}: {p} → {q}" for c, p, q in cells[:4])
        out.append(Finding(bid, "fail", "keyed-values", f"[{key_text(r1)}] — {text}"))
    for label, keys, rows in (("빠짐", keyed.gone, by_x), ("새로", keyed.new, by_y)):
        if keys:
            shown = ", ".join(f"[{key_text(rows[key])}]" for key in keys[:3])
            out.append(Finding(bid, "fail", "keyed-keys", f"열쇠 {label} {len(keys)} — {shown}"))
    return out


def _column_labels(x: Block, y: Block) -> dict[str, str]:
    names: dict[str, str] = {}
    for block in (x, y):
        for column in block.get("values", {}).get("columns", []):
            names[h(dumps(column), NAME_SHORT)] = str(column)
    return names


def _compare_display(
    bid: str, x: Block, y: Block, show: bool, *, reordered: bool = False
) -> list[Finding]:
    """보이는 머리 · 칸 글. 다르면 실패다 — 화면에 보이는 것이 견줄 값이다(설계 Q2).

    한쪽만 지었거나 한쪽이 짓지 못한 까닭(`display_missing`)을 적었으면 조용히 건너뛰지 않는다 —
    서버가 보일 글을 비운 것은 실패, 흉내가 모르는 꼴 · 한쪽만 지은 것은 경고로 드러낸다.
    `reordered` 는 행 내용이 같고 차례만 다른 표 — 머리 줄과 나머지 줄 모음(차례 뺌)만 견준다."""
    has_x, has_y = "display" in x, "display" in y
    if not has_x or not has_y:
        out: list[Finding] = []
        for side, block in (("왼쪽", x), ("오른쪽", y)):
            reason = block.get("display_missing")
            if reason is not None:
                severity, text = DISPLAY_MISSING.get(str(reason), ("warn", str(reason)))
                detail = f"보이는 글 견주지 못함 — {side} 못 지음({text})"
                out.append(Finding(bid, severity, "display-missing", detail))
        if not out and has_x != has_y:
            side = "왼쪽" if not has_x else "오른쪽"
            detail = f"보이는 글 견주지 못함 — {side}에 보이는 글이 없다(한쪽만 지음)"
            out.append(Finding(bid, "warn", "display-missing", detail))
        return out
    if x["display"] == y["display"]:
        return []
    rows_x, rows_y = x["display_rows"], y["display_rows"]
    if reordered:
        count_x: Counter[str] = Counter(rows_x[1:])
        count_y: Counter[str] = Counter(rows_y[1:])
        same_head = rows_x[:1] == rows_y[:1]
        if same_head and count_x == count_y:
            return []  # 보이는 줄도 행과 함께 차례만 움직였다 — 행 차례 줄이 이미 말한다
        only_x, only_y = sum((count_x - count_y).values()), sum((count_y - count_x).values())
        detail = (
            f"보이는 글 다름(행 차례 말고도) — 줄 {len(rows_x)} / {len(rows_y)}, "
            f"머리 {'같음' if same_head else '다름'} · 왼쪽에만 {only_x} · 오른쪽에만 {only_y} 줄"
        )
        return [Finding(bid, "fail", "display", detail)]
    positions = [i for i, (p, q) in enumerate(zip(rows_x, rows_y, strict=False)) if p != q]
    cols_x, cols_y = x.get("display_cols") or [], y.get("display_cols") or []
    columns = [i for i, (p, q) in enumerate(zip(cols_x, cols_y, strict=False)) if p != q]
    if len(cols_x) != len(cols_y):
        columns += list(range(min(len(cols_x), len(cols_y)), max(len(cols_x), len(cols_y))))
    if not cols_x or not cols_y:
        columns = []  # 앞 판 지문(열 요약값 없음) — 어느 열인지 모른다
    labels: list[Any] = list(columns)
    shown_x = x.get("values", {}).get("display") or [] if show else []
    shown_y = y.get("values", {}).get("display") or [] if show else []
    if shown_x and shown_y:
        header_x, header_y = shown_x[0], shown_y[0]
        labels = [
            header_x[i] if i < len(header_x) else (header_y[i] if i < len(header_y) else i)
            for i in columns
        ]
    where = f"다른 열 {len(columns)}개 {labels}" if columns else "다른 열 모름(열 요약값 없음)"
    detail = (
        f"보이는 글 다름 — 줄 {len(rows_x)} / {len(rows_y)}, {where}, "
        f"처음 다른 줄 {positions[:5]}(0 = 머리)"
    )
    out = [Finding(bid, "fail", "display", detail)]
    if shown_x and shown_y and positions:
        i = positions[0]
        if i < len(shown_x) and i < len(shown_y):
            out.append(
                Finding(bid, "fail", "display-values", f"줄 {i} — {shown_x[i]} → {shown_y[i]}")
            )
    return out


def _compare_listlike(bid: str, x: Block, y: Block, show: bool) -> list[Finding]:
    kind = x["kind"]
    out: list[Finding] = []
    if x["digest"] != y["digest"]:
        count_x: Counter[str] = Counter(x["item_digests"])
        count_y: Counter[str] = Counter(y["item_digests"])
        only_x, only_y = sum((count_x - count_y).values()), sum((count_y - count_x).values())
        extra = ""
        if kind == "alerts" and x.get("codes") != y.get("codes"):
            extra = f" · 코드 {x.get('codes')} → {y.get('codes')}"
        order = " — 차례만 다름" if not only_x and not only_y else ""
        detail = f"{kind} 다름 — 왼쪽에만 {only_x} · 오른쪽에만 {only_y}{extra}{order}"
        out.append(Finding(bid, "fail", kind, detail))
        if show and "values" in x and "values" in y:
            pairs = zip(x["values"], y["values"], strict=False)
            for i, (p, q) in enumerate(pairs):
                if p != q:
                    out.append(Finding(bid, "fail", f"{kind}-values", f"{i} — {p} → {q}"))
                    break
    if kind == "alerts":
        fx, fy = x.get("fp_digest"), y.get("fp_digest")
        if fx and fy and fx != fy:
            out.append(Finding(bid, "warn", "alert-fp", "알림 지문(fp · scope)만 다름"))
    sx, sy = x.get("style"), y.get("style")
    if sx and sy and sx != sy:
        what = "지표 상태색(tone)" if kind == "metrics" else "꼴(아이콘 · 배지 색)"
        detail = f"{what} 다름 — 경고"
        if show and "style_values" in x and "style_values" in y:
            detail += f" — {x['style_values']} → {y['style_values']}"
        out.append(Finding(bid, "warn", f"{kind}-style", detail))
    return out


def _compare_figure(bid: str, x: Block, y: Block) -> list[Finding]:
    out: list[Finding] = []
    if x["data"] != y["data"]:
        pairs = zip(x["trace_digests"], y["trace_digests"], strict=False)
        diff = [i for i, (p, q) in enumerate(pairs) if p != q]
        detail = f"그림 값 다름 — trace {x['n_traces']}→{y['n_traces']}, 다른 trace {diff[:8]}"
        out.append(Finding(bid, "fail", "figure", detail))
    if x["style"] != y["style"]:
        out.append(Finding(bid, "warn", "figure-style", "그림 꼴(색 · 글꼴 · 치수)만 다름 — 경고"))
    return out


def _compare_xlsx(bid: str, x: Block, y: Block) -> list[Finding]:
    if x["raw"] == y["raw"]:
        return []
    out: list[Finding] = []
    for name in sorted(set(x["sheets"]) | set(y["sheets"])):
        s1, s2 = x["sheets"].get(name), y["sheets"].get(name)
        if s1 is None or s2 is None:
            out.append(Finding(bid, "fail", "sheet", f"시트 {name} 한쪽에만"))
        elif s1["cells"] != s2["cells"]:
            pairs = zip(s1["row_digests"], s2["row_digests"], strict=False)
            pos = [i for i, (p, q) in enumerate(pairs) if p != q]
            detail = (
                f"시트 {name} 칸 값 다름 — 행 {s1['n_rows']}→{s2['n_rows']}, 처음 다른 행 {pos[:5]}"
            )
            out.append(Finding(bid, "fail", "sheet-cells", detail))
        elif s1["style_refs"] != s2["style_refs"] or s1["layout"] != s2["layout"]:
            out.append(Finding(bid, "warn", "sheet-style", f"시트 {name} 꼴만 다름"))
    if x["styles"] != y["styles"]:
        out.append(Finding(bid, "warn", "styles", "서식 표 다름"))
    if x["charts"] != y["charts"]:
        out.append(Finding(bid, "fail", "charts", f"차트 다름 ({x['n_charts']}→{y['n_charts']})"))
    if not out:
        out.append(
            Finding(bid, "warn", "xlsx-bytes", "칸 · 꼴 같고 통 바이트만 다름(zip 시각 · 차례)")
        )
    return out


def _compare_value(bid: str, x: Block, y: Block, show: bool) -> list[Finding]:
    if x["loose"] == y["loose"]:
        if x["strict"] != y["strict"]:
            return [Finding(bid, "info", "float-tail", "같음(부동소수 끝자리만 다름)")]
        return []
    detail = f"값 다름 ({x.get('type')} {x.get('n')} → {y.get('type')} {y.get('n')})"
    if show and "values" in x and "values" in y:
        detail += f" — {x['values']} → {y['values']}"
    return [Finding(bid, "fail", "value", detail)]


_COMPARERS: Final[dict[str, Callable[[str, Block, Block, bool], list[Finding]]]] = {
    "table": _compare_table,
    "csv": _compare_table,
    "text": _compare_listlike,
    "metrics": _compare_listlike,
    "items": _compare_listlike,
    "alerts": _compare_listlike,
    "zip": _compare_listlike,
    "figure": lambda bid, x, y, _show: _compare_figure(bid, x, y),
    "xlsx": lambda bid, x, y, _show: _compare_xlsx(bid, x, y),
    "value": _compare_value,
}


def _compare_file_name(bid: str, x: Block, y: Block) -> list[Finding]:
    """내려받기 파일 이름 — 두 쪽 모두 이름 지문(`name_digest`)을 지었으면 견준다. 이름에는 날짜 ·
    리비전 · 주차 꼬리가 실려 사람이 보는 값이다(F2 — 꼴별 견줌이 이름을 보지 않았다)."""
    nx, ny = x.get("name_digest"), y.get("name_digest")
    if nx is None or ny is None or nx == ny:
        return []
    return [Finding(bid, "fail", "file-name", "내려받기 파일 이름 다름")]


def _compare_block(bid: str, x: Block, y: Block, show: bool) -> list[Finding]:
    named = _compare_file_name(bid, x, y)
    comparer = _COMPARERS.get(str(x["kind"]))
    if comparer is not None:
        return named + comparer(bid, x, y, show)
    if named:
        rest = {key: value for key, value in x.items() if key != "name_digest"}
        same = rest == {key: value for key, value in y.items() if key != "name_digest"}
        return named if same else [*named, Finding(bid, "fail", "other", "다름")]
    return [] if x == y else [Finding(bid, "fail", "other", "다름")]


def failed(findings: Iterable[Finding], *, strict: bool = False) -> bool:
    """실패 줄이 하나라도 있나 — 정보 · 경고 줄(끝자리만 · 이름표만 · 그림 꼴만 · 통 바이트만)은
    세지 않는다. `strict` 면 경고 줄도 센다(사람 검수 없는 웨이브 관문 — `fp_compare --strict`)."""
    counted = ("fail", "warn") if strict else ("fail",)
    return any(finding.severity in counted for finding in findings)
