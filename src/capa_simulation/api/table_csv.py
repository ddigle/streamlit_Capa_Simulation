# Purpose: 읽기 표 도구 막대 CSV(지금 st.dataframe 내려받기 꼴 + 글 값 수식 꼴 앞 `'`)를
# 서버가 짓는 창구 — 화면 값 창구를 다시 불러 그 표의 원본 프레임을 잡는다.

"""읽기 표 CSV 창구(`GET /tables/csv?src=<화면 값 창구 경로·질의>&ptr=<표 자리>`).

지금 앱의 표 도구 막대 내려받기는 Streamlit 프런트가 그 표에 넘긴 프레임을 그대로 쓴다(머리는
프레임 열 이름 — 칸 설정의 보일 이름이 아니다, 칸은 원래 값, 감추지 않은 색인은 앞 칸, UTF-8
BOM · 줄 끝 LF, 쉼표 · 큰따옴표 · 줄바꿈이 든 칸만 큰따옴표로 싸고 안 큰따옴표는 둘로, 파일 이름
`<UTC 시각 분까지>_export.csv`, 지금 정렬 차례). 값 글은 Streamlit 이 칸 값을 글로 바꾸는 꼴과
같다 — 빈 값 · NaN · NaT 는 빈칸, 참거짓은 `true` · `false`, 수는 JS 수 글(`1e+21` · `1e-7` ·
`-0`), 시각은 `YYYY-MM-DDTHH:mm:ss.SSS`(`DatetimeColumn` 꼴 설정과 상관없음), 날은
`YYYY-MM-DD`(견본 화면에서 받은 파일과 바이트 대조 — 7차 table-csv). 시각 칸에 `DateColumn` 을
건 표(설비 조회 `_table` 의 날짜 칸 · 전환일)는 Streamlit 이 칸 설정 갈래를 Arrow 형보다 앞세워
date 칸으로 내보내므로 `YYYY-MM-DD` 다(`offer(dates=…)` — 지금 앱에서 받은 호기 목록 · 전환 일정
목록 파일과 대조).

**한 곳만 다르다 — 글 값이 수식 꼴(`=` · `+` · `@` 나 수가 아닌 `-` 로 시작)이면 앞에 `'`
를 붙인다**(`excel_csv.guard_formula_text` — 7장 「내려받는 CSV 의 Excel 지킴」). 수 · 참거짓 ·
시각 칸의 글(`-0` · `-Infinity`)은 글 값이 아니라 그대로다. 지금 앱 막대 내려받기는 Streamlit
프런트가 지어 고칠 수 없다.

- **원본 프레임 잡기** — 화면 값 창구가 표 덩이를 지을 때 `offer` 로 그 프레임(지금 앱이
  `st.dataframe` 에 넘기는 것)을 건넨다. 덩이가 숨긴 칸(`hidden` — 지금 `column_config` 의
  `None`)은 프레임에서 뺀다 — 지금 내려받기는 보이는 칸만 낸다. 덩이에는 내려받기를
  세우나(`csv` — 참 · 거짓, 화면 등급)만 더하고(칸 · 줄 · 지문은 그대로), 이 창구가 같은
  머리(탭 표지 · 설비 쌍 · 「이 등급으로 보기」)로 화면 값 창구를 다시 부른 요청에서만 프레임을
  잡아 그 덩이에 잡은 번호(`__csv`)를 단다. 화면 창구 요청(`client.getJson`)이 `csv: true`
  덩이를 그 응답 주소 · 자리(JSON Pointer)로 바꿔 표가 막대에 내려받기를 세운다.
- **등급** — 설비 화면 표처럼 지금 앱이 등급 밖이면 막대의 내려받기를 감추는 표는
  `offer(action=…)` 로 그 동작을 적는다(`csv` 는 화면 등급 판정 `request_context.screen_allowed`).
  이 창구가 화면
  등급으로 다시 보고(`write_gate.screen_refusal`) 막히면 403 — 실제 등급으로도 막혔으면 감사 한
  줄이다(끝 검토 R6).
- **화면이 든 표 그대로**(7차 반박 D1) — 지금 내려받기는 화면이 든 프레임을 그대로 낸다. 서버는
  누른 때 다시 짓기에, 화면 값 창구 응답의 내려받기 표에 프레임 지문(`csv_sum` — 보이는 칸 · 값 ·
  날 칸 · 색인)을 싣고, 화면이 그 지문을 이 창구에 함께 보낸다(`sum`). 다시 지은 프레임의 지문이
  다르면(그 사이 남의 저장 등으로 값 · 줄이 바뀜) 409 `table_moved` 로 거절한다 — 옛 화면 정렬
  차례를 새 줄에 입히지 않는다. 화면은 알림을 띄우고 그 표를 낸 화면 값을 다시 받는다.
- **색인** — 지금 앱 표는 모두 색인을 감춘 채 서지만 막대 칸 판 「(index)」 로 켤 수
  있고, 켜면 내려받기도 색인을 앞 칸으로 낸다. 기본 0 ~ n-1 이 아닌 색인은 덩이에
  `frame_index`(줄마다 칸)로 싣고, 화면이 켠 채 부르면 `index=1` 이다.
- **정렬** — 지금 내려받기는 화면에서 정렬한 차례를 따른다. 서버는 줄마다 CSV 한 줄을 지어 원래
  차례로 내고(`rows`), 화면이 제 정렬 차례로 이어 붙인다(머리 `head` 앞에 BOM). 줄 글은 모두 서버가
  짓는다.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
from collections.abc import Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final
from urllib.parse import unquote

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route
from starlette.types import Message

from capa_simulation.services.excel_csv import guard_formula_text

if TYPE_CHECKING:
    import pandas as pd

PATH: Final = "/tables/csv"
TOKEN: Final = "__csv"
# 화면 값 응답의 내려받기 표가 싣는 프레임 지문 칸 — 화면이 이 창구에 `sum` 으로 돌려보낸다.
SUM: Final = "csv_sum"
SRC_LIMIT: Final = 4096
# 기본 0 ~ n-1 이 아닌 프레임 색인을 싣는 덩이 칸 — 덩이 몇은 이미 `index`(표 차례)를
# 쓰므로 따로 이름을 둔다.
INDEX: Final = "frame_index"
TABLE_MOVED: Final = "표가 그 사이 바뀌었습니다 — 새 값으로 다시 그린 표에서 다시 내려받으세요."
# Streamlit 칸 글의 특수 글자(쉼표 · 큰따옴표 · 줄바꿈) — 든 칸만 큰따옴표로 싼다.
_SPECIAL: Final = (",", '"', "\n")
BOM: Final = "﻿"


@dataclass(frozen=True)
class Offered:
    """잡은 표 하나 — 지금 앱이 `st.dataframe` 에 넘기는 프레임 · 색인 감춤 · 내려받기 동작."""

    frame: pd.DataFrame
    hide_index: bool
    action: str | None
    dates: tuple[str, ...] = ()


_CAPTURE: ContextVar[list[Offered] | None] = ContextVar("capa_table_csv_capture", default=None)


def offer(
    block: dict[str, Any],
    frame: pd.DataFrame,
    *,
    hide_index: bool = True,
    action: str | None = None,
    dates: Sequence[str] = (),
) -> dict[str, Any]:
    """표 덩이를 지은 자리에서 그 원본 프레임을 건넨다 — 내려받기를 세우나(`csv`, 화면 등급)를 단
    덩이 사본을 돌려준다(칸 · 줄은 그대로). 이 창구가 다시 부른 요청이면 잡은 번호도 단다.
    `dates` 는 지금 앱이 `DateColumn` 을 건 칸 이름이다(그 칸의 시각은 날만 — 모듈 설명)."""
    from capa_simulation.auth import request_context

    allowed = action is None or request_context.screen_allowed(action)
    shown = {**block, "csv": allowed}
    index = index_cells(frame)
    if index is not None:
        shown[INDEX] = index
    held = _CAPTURE.get()
    if held is None and not allowed:
        return shown
    visible = _visible(block, frame)
    named = {str(name) for name in visible.columns}
    offered = Offered(visible, hide_index, action, tuple(name for name in dates if name in named))
    if held is None:
        # 화면 값 응답 — 내려받기가 서는 표만 지문을 싣는다(누른 때 다시 지은 표와 견줌).
        return {**shown, SUM: frame_sum(offered)}
    held.append(offered)
    return {**shown, TOKEN: len(held) - 1}


def index_cells(frame: pd.DataFrame) -> list[dict[str, Any]] | None:
    """프레임 색인을 줄마다 {원래 값, 보일 글}로.

    기본 0 ~ n-1 색인(RangeIndex)이면 싣지 않는다(화면이 줄 차례로 세운다). 막대 「(index)」
    를 켜면 화면이 이 칸을 앞에 세운다(지금 앱 표는 모두 색인을 감춘 채 서고 칸 판에서 켤
    수 있다). 보일 글은 CSV 칸 글과 같은 꼴이다(여러 단 색인은 쉼표로 잇는다)."""
    import numpy as np
    import pandas as pd

    index = frame.index
    if isinstance(index, pd.RangeIndex) and index.start == 0 and index.step == 1:
        return None
    cells: list[dict[str, Any]] = []
    for key in index:
        parts = key if isinstance(key, tuple) else (key,)
        text = ",".join(value_text(part) for part in parts)
        value: Any = text
        if len(parts) == 1:
            plain = parts[0]
            if isinstance(plain, (bool, np.bool_)):
                value = text
            elif isinstance(plain, (int, np.integer)):
                value = int(plain)
            elif isinstance(plain, (float, np.floating)):
                value = None if math.isnan(plain) or math.isinf(plain) else float(plain)
        cells.append({"value": value, "text": text})
    return cells


def frame_sum(offered: Offered) -> str:
    """잡은 표의 지문 — 보이는 칸 이름 · 형 · 값(색인을 보이면 색인도) · 날 칸. 값은 pandas 칸
    해시로 잰다(5000줄 × 15칸 4ms 남짓 — CSV 글을 다 짓는 것의 3% 안팎, 샘플 관측). 해시하지 못하는
    칸이 있으면 CSV 글로 잰다."""
    import pandas as pd

    frame = offered.frame
    digest = hashlib.sha256()
    digest.update(
        json.dumps(
            [
                [str(name) for name in frame.columns],
                [str(kind) for kind in frame.dtypes],
                offered.hide_index,
                list(offered.dates),
                len(frame),
            ],
            ensure_ascii=False,
        ).encode("utf-8")
    )
    try:
        values = pd.util.hash_pandas_object(frame, index=not offered.hide_index)
        digest.update(values.to_numpy().tobytes())
    except (TypeError, ValueError):
        head, rows = csv_parts(frame, hide_index=offered.hide_index, dates=offered.dates)
        digest.update((head + "".join(rows)).encode("utf-8"))
    return digest.hexdigest()[:20]


def _visible(block: Mapping[str, Any], frame: pd.DataFrame) -> pd.DataFrame:
    """덩이가 숨긴 칸(`hidden` — 지금 `column_config` 의 `None`)을 뺀 프레임 사본 — 지금
    내려받기는 보이는 칸만 낸다(Streamlit 프런트가 숨긴 칸을 걷은 칸 목록으로 내보냄)."""
    hidden = {
        str(column.get("name"))
        for column in block.get("columns", ())
        if isinstance(column, Mapping) and column.get("hidden")
    }
    dropped = [name for name in frame.columns if str(name) in hidden]
    return (frame.drop(columns=dropped) if dropped else frame).copy()


# --------------------------------------------------------------------------- 값 글
def js_number(value: float) -> str:
    """JS `String(수)` 와 같은 글(Streamlit CSV 의 수 칸) — NaN 은 빈칸(지금 파일과 같음)."""
    if math.isnan(value):
        return ""
    if math.isinf(value):
        return "Infinity" if value > 0 else "-Infinity"
    if value == 0:
        return "-0" if math.copysign(1.0, value) < 0 else "0"
    sign = "-" if value < 0 else ""
    mantissa, _, exponent_text = repr(abs(value)).partition("e")
    whole, _, fraction = mantissa.partition(".")
    joined = whole + fraction
    stripped = joined.lstrip("0")
    exponent = int(exponent_text) if exponent_text else 0
    point = len(whole) - (len(joined) - len(stripped)) + exponent
    digits = stripped.rstrip("0") or "0"
    count = len(digits)
    if count <= point <= 21:
        return sign + digits + "0" * (point - count)
    if 0 < point <= 21:
        return sign + digits[:point] + "." + digits[point:]
    if -6 < point <= 0:
        return sign + "0." + "0" * (-point) + digits
    power = point - 1
    tail = ("+" if power >= 0 else "-") + str(abs(power))
    if count == 1:
        return f"{sign}{digits}e{tail}"
    return f"{sign}{digits[0]}.{digits[1:]}e{tail}"


def value_text(value: Any) -> str:
    """칸 값 → Streamlit CSV 칸 글(싸기 전)."""
    import numpy as np
    import pandas as pd

    if value is None or value is pd.NaT or value is pd.NA:
        return ""
    if isinstance(value, (bool, np.bool_)):
        return "true" if value else "false"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    if isinstance(value, (float, np.floating)):
        return js_number(float(value))
    if isinstance(value, (pd.Timestamp, dt.datetime)):
        if pd.isna(value):
            return ""
        return value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{value.microsecond // 1000:03d}"
    if isinstance(value, np.datetime64):
        return value_text(pd.Timestamp(value)) if not pd.isna(value) else ""
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, str):
        return value
    if isinstance(value, (list, tuple, np.ndarray)):
        return ",".join(value_text(item) for item in value)
    return str(value)


def date_text(value: Any) -> str:
    """`DateColumn` 을 건 칸 글 — 시각은 날만(`YYYY-MM-DD` — Streamlit date 칸 `toISOString`
    앞 몫), 그 밖은 `value_text`."""
    import numpy as np
    import pandas as pd

    if isinstance(value, np.datetime64):
        value = pd.Timestamp(value)
    if isinstance(value, (pd.Timestamp, dt.datetime)):
        return "" if pd.isna(value) else value.strftime("%Y-%m-%d")
    return value_text(value)


def cell_text(value: Any, *, date: bool = False) -> str:
    """칸 글 — 글 값의 수식 꼴은 앞에 `'`(`excel_csv.guard_formula_text` — 내려받는 CSV 의 Excel
    지킴, 수 · 날짜 칸 글은 그대로), 특수 글자가 들면 큰따옴표로 싼다(지금 `toCsvRow`)."""
    text = date_text(value) if date else value_text(value)
    if isinstance(value, str):
        text = str(guard_formula_text(text))
    if any(mark in text for mark in _SPECIAL):
        return '"' + text.replace('"', '""') + '"'
    return text


def line(values: Sequence[Any], dated: Sequence[bool] = ()) -> str:
    return (
        ",".join(
            cell_text(value, date=position < len(dated) and dated[position])
            for position, value in enumerate(values)
        )
        + "\n"
    )


def csv_parts(
    frame: pd.DataFrame, *, hide_index: bool = True, dates: Sequence[str] = ()
) -> tuple[str, list[str]]:
    """(머리 줄 — BOM 포함, 원래 차례의 줄 글들). 색인을 감추지 않으면 색인 칸(들)이 앞이다.
    `dates` 칸(지금 `DateColumn`)의 시각은 날만이다."""
    names: list[Any] = []
    if not hide_index:
        names.extend("" if name is None else name for name in frame.index.names)
    lead = len(names)
    names.extend(frame.columns)
    head = BOM + line([str(name) for name in names])
    marked = {str(name) for name in dates}
    dated = [False] * lead + [str(name) in marked for name in frame.columns]
    rows: list[str] = []
    index_values = list(frame.index) if not hide_index else None
    for position, record in enumerate(frame.itertuples(index=False, name=None)):
        values: list[Any] = []
        if index_values is not None:
            key = index_values[position]
            values.extend(key if isinstance(key, tuple) else (key,))
        values.extend(record)
        rows.append(line(values, dated))
    return head, rows


def export_name(now: dt.datetime | None = None) -> str:
    """Streamlit 꼴 파일 이름 — `<UTC YYYY-MM-DDTHH-MM>_export.csv`."""
    moment = now or dt.datetime.now(dt.timezone.utc)
    return f"{moment.strftime('%Y-%m-%dT%H-%M')}_export.csv"


def csv_bytes(
    frame: pd.DataFrame,
    *,
    hide_index: bool = True,
    order: Sequence[int] | None = None,
    dates: Sequence[str] = (),
) -> bytes:
    """한 파일 바이트(시험 · 대조용) — 차례를 주면 그 차례로 줄을 잇는다."""
    head, rows = csv_parts(frame, hide_index=hide_index, dates=dates)
    picked = rows if order is None else [rows[index] for index in order]
    return (head + "".join(picked)).encode("utf-8")


# --------------------------------------------------------------------------- 창구
def _pointer(data: Any, pointer: str) -> Any:
    """JSON Pointer(RFC 6901) — 없으면 KeyError."""
    if pointer == "":
        return data
    if not pointer.startswith("/"):
        raise KeyError(pointer)
    node = data
    for raw in pointer[1:].split("/"):
        part = raw.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            node = node[int(part)]
        elif isinstance(node, Mapping):
            node = node[part]
        else:
            raise KeyError(pointer)
    return node


async def _again(request: Request, src: str) -> tuple[int, bytes]:
    """같은 머리 · 같은 요청 문맥으로 화면 값 창구(GET)를 다시 부른다 — (상태, 본문)."""
    path, _, query = src.partition("?")
    root = str(request.scope.get("root_path", ""))
    scope = {
        key: value
        for key, value in request.scope.items()
        if key not in ("endpoint", "path_params", "route", "router")
    }
    decoded = unquote(path)
    scope.update(
        method="GET",
        path=root + decoded,
        raw_path=(root + path).encode("utf-8"),
        query_string=query.encode("utf-8"),
    )
    status = 500
    chunks: list[bytes] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        nonlocal status
        if message["type"] == "http.response.start":
            status = int(message["status"])
        elif message["type"] == "http.response.body":
            chunks.append(bytes(message.get("body", b"")))

    app: Callable[..., Any] = request.scope["app"]
    try:
        await app(scope, receive, send)
    except Exception:  # noqa: BLE001 — 안쪽 창구의 500 은 그 응답 그대로(이미 보냈으면) 낸다
        if not chunks:
            raise
    return status, b"".join(chunks)


async def table_csv_route(request: Request) -> Response:
    """그 화면 값 창구의 표 하나를 CSV 줄로 — `{name, head, rows}`."""
    from capa_simulation.api.app import envelope, refusal
    from capa_simulation.api.write_gate import screen_refusal

    src = request.query_params.get("src", "")
    pointer = request.query_params.get("ptr", "")
    # 창구 자신을 다시 부르지 않는다 — 퍼센트 부호로 쓴 주소(`/%74ables/csv`)도 `_again` 이 푼
    # 경로로 보므로 푼 경로로 견주고, 이미 잡는 중인 요청(겹친 다시 부름)도 거절한다.
    if (
        not src.startswith("/")
        or src.startswith("//")
        or len(src) > SRC_LIMIT
        or unquote(src.split("?", 1)[0]).startswith(PATH)
        or _CAPTURE.get() is not None
        or not pointer.startswith("/")
    ):
        return refusal(422, "bad_table", "표 자리가 아닙니다.")
    held: list[Offered] = []
    token = _CAPTURE.set(held)
    try:
        status, body = await _again(request, src)
    finally:
        _CAPTURE.reset(token)
    if status != 200:
        return Response(body, status_code=status, media_type="application/json")
    try:
        table = _pointer(json.loads(body)["data"], pointer)
    except (KeyError, IndexError, ValueError, TypeError):
        return refusal(404, "no_table", "그 표가 없습니다 — 화면을 다시 보세요.")
    number = table.get(TOKEN) if isinstance(table, Mapping) else None
    if not isinstance(number, int) or not 0 <= number < len(held):
        return refusal(409, "no_frame", "이 표는 CSV 로 내려받지 않습니다.")
    offered = held[number]
    if offered.action is not None:
        refused = screen_refusal(offered.action)
        if refused is not None:
            return refusal(403, *refused)
    # 화면이 든 표와 다시 지은 표가 다르면(그 사이 값 · 줄이 바뀜) 내려받지 않는다 — 지금 내려받기는
    # 화면이 든 프레임 그대로다. 지문 없이 부르면(시험 도구 등) 다시 지은 표를 낸다.
    wanted = request.query_params.get("sum")
    if wanted and wanted != frame_sum(offered):
        return refusal(409, "table_moved", TABLE_MOVED)
    # 막대 「칸 보이기 · 숨기기」 로 숨긴 칸(`hide` — 칸 이름 여럿)은 내려받기에도 없다
    # (지금 내려받기는 보이는 칸만 — Streamlit 이 숨긴 칸을 거른 칸 차례로 낸다).
    hide = set(request.query_params.getlist("hide"))
    frame = offered.frame
    if hide:
        frame = frame.drop(columns=[name for name in frame.columns if str(name) in hide])
    # 막대 「(index)」 를 켠 표는 색인 칸이 앞에 선다(지금 내려받기 — 머리는 색인 이름 ·
    # 없으면 빈칸).
    hide_index = offered.hide_index and request.query_params.get("index") != "1"
    head, rows = csv_parts(frame, hide_index=hide_index, dates=offered.dates)
    return envelope({"name": export_name(), "head": head, "rows": rows})


ROUTES: Final = [Route(PATH, table_csv_route, methods=["GET"])]


def frame_from_rows(columns: Sequence[str], rows: Sequence[Sequence[Any]]) -> pd.DataFrame:
    """줄 목록으로 지은 표(지금 앱도 같은 줄로 프레임을 지어 넘기는 자리) — 칸 이름 그대로."""
    import pandas as pd

    return pd.DataFrame([list(row) for row in rows], columns=list(columns))
