# Purpose: 지문 대조 새 서버 쪽 — 창구 응답을 등록표 덩이 id 로 찾아 같은 규칙으로 지문을 뜬다.

"""지문 대조 — 새 서버(React 판 파이썬 서버) 창구 응답 뜨기.

    # 손 안 ASGI(포트 없음 — CI · 사내 관문에서도 돈다)
    PYTHONPATH=src python scripts/fp_api.py --app <모듈>:<앱 이름> \\
        --sim <사본 DB> --eq <사본 설비 DB> --out <지문.json> \\
        [--today 2026-11-02] [--from 202601 --to 202812]
    # 띄운 서버(새 서버 포트 8765–8769)
    python scripts/fp_api.py --base-url http://127.0.0.1:8765 --sim … --eq … --out …
    # 저장해 둔 응답(<폴더>/<경로 전체 — api__v1__views__static-capa>.json, 없으면 <끝 마디>.json)
    python scripts/fp_api.py --responses <폴더> --sim … --eq … --out …

등록표(`scripts/fp_registry.json`)에서 새 서버 자리(`api`)가 찬 덩이마다 그 `view` 창구를 한 번
부르고,
응답 봉투 `blocks` 의 그 덩이 id 자료를 갈래별로 다듬어 `fp_core` 의 같은 규칙으로 지문을 짓는다.
응답 꼴은
등록표 `contract` 칸이다(가정 — 설계 `fingerprint.md` 5-3 · Q2 가 · Q4 가). 덩이가 응답에 없으면 그
조건에
서지 않는 덩이로 본다(빈 결과 상자의 표 등).

머리의 입력 정체 · 「오늘」 은 **서버가 응답 `meta` 에 적은 값**에서 적는다(설계 3장 — 두 판이 같은
원본 · 같은 날이어야 견준다).

- `meta.input` — 서버가 기동 때 잰 두 DB 바이트 정체(`--input-identity` · `--app` 판). 없거나
  `--sim` · `--eq` 원본 정체(지금 앱 쪽 `fp_screens.py` 와 같은 셈)와 다르면 **멈춘다**.
- `meta.modules` — 서버가 읽은 모듈 판의 정체(모듈 창구 셋만 싣는다 — `internal_modules_view
  .root_identity`). 머리 `modules` 로 옮겨 지금 앱 쪽(`fp_screens.py --modules`)과 견준다. 창구마다
  다르면 멈춘다. 모듈 켬 회차는 `--modules <뿌리>`(손 안 ASGI 판만 — 이 프로세스 환경변수로 켠다).
- `--theme dark` — 어둡게 회차. 모든 창구에 `theme=dark` 를 싣고 머리 `theme` 에 적는다(지금 앱 쪽
  `fp_screens.py --theme dark` 와 짝 — 다르면 머리 다름으로 멈춘다).
- `meta.today` — 서버가 본 업무 오늘. 서버는 아직 질의 `today` 를 쓰지 않는다(R3 ㄷ 전). `--app`
  판은 이 프로세스에서 `fp_today.freeze` 로 얼려 서버가 그 날을 보게 한다. 띄운 서버(`--base-url`)
  는 벽시계라, 서버 오늘이 `--today` 와 다르면 등록표 `today: depends` 덩이를 뜨지 않고(머리
  `unavailable`) 머리에 `today_seen` · `today_applied: false` 를 남긴다 — 오늘에 기대지 않는 덩이만
  견준다.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import importlib
import inspect
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Awaitable, Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Final, cast

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

import fp_core  # noqa: E402
import fp_registry  # noqa: E402

Message = MutableMapping[str, Any]
Asgi = Callable[
    [
        MutableMapping[str, Any],
        Callable[[], Awaitable[Message]],
        Callable[[Message], Awaitable[None]],
    ],
    Awaitable[None],
]
Fetch = Callable[[str, Mapping[str, str]], Mapping[str, Any]]


class ContractError(ValueError):
    """응답이 약속한 꼴이 아니다 — 어느 덩이 · 무엇이 어긋났나. 받은 200 응답의 꼴이 틀리면
    멈춘다."""


class ViewUnavailable(ContractError):
    """창구가 아직 없거나 답하지 않는다(200 아님 · 연결 안 됨 · 저장 응답 없음) — 멈추지 않고 그
    창구의 덩이만 비운다. 새 서버가 화면을 하나씩 옮기는 동안 견주기가 「오른쪽에 없음」 으로
    알린다."""


# --------------------------------------------------------------------------- 부르기
def asgi_get(app: Asgi, path: str, query: Mapping[str, str]) -> tuple[int, bytes]:
    """손 안 ASGI 로 GET 하나(httpx 없이 — `tests/asgi_driver.py` 와 같은 꼴의 작은 판)."""

    async def call() -> tuple[int, bytes]:
        scope: MutableMapping[str, Any] = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": urllib.parse.urlencode(query).encode("ascii"),
            "root_path": "",
            "headers": [(b"accept", b"application/json")],
            "client": ("127.0.0.1", 50000),
            "server": ("127.0.0.1", 8765),
        }
        sent: list[Message] = []
        requested = False

        async def receive() -> Message:
            nonlocal requested
            if not requested:
                requested = True
                return {"type": "http.request", "body": b"", "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message: Message) -> None:
            sent.append(message)

        await app(scope, receive, send)
        status = next(int(m["status"]) for m in sent if m["type"] == "http.response.start")
        body = b"".join(
            bytes(m.get("body", b"")) for m in sent if m["type"] == "http.response.body"
        )
        return status, body

    return asyncio.run(call())


def asgi_fetcher(app: Asgi) -> Fetch:
    def fetch(path: str, query: Mapping[str, str]) -> Mapping[str, Any]:
        status, body = asgi_get(app, path, query)
        return _json_body(path, status, body)

    return fetch


def http_fetcher(base_url: str) -> Fetch:
    """띄운 서버 — 루프백이라 창의 프록시를 따르지 않는 요청기로(맨 urlopen 금지 그물)."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def fetch(path: str, query: Mapping[str, str]) -> Mapping[str, Any]:
        url = f"{base_url.rstrip('/')}{path}?{urllib.parse.urlencode(query)}"
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        try:
            with opener.open(request, timeout=600) as response:
                return _json_body(path, int(response.status), response.read())
        except urllib.error.HTTPError as exc:
            raise ViewUnavailable(f"{path}: HTTP {exc.code}") from exc
        except OSError as exc:  # 연결 거절 · 시간 넘김(URLError 는 OSError 의 하위)
            raise ViewUnavailable(f"{path}: {type(exc).__name__}") from exc

    return fetch


def saved_name(path: str) -> str:
    """저장 응답 파일 이름 — 경로 전체(`/api/v1/views/load-conversion/files` →
    `api__v1__views__load-conversion__files.json`). 끝 마디만 쓰면 `…/load-conversion/files` 와
    `…/required-shortening/files` 가 같은 파일을 읽는다."""
    return path.strip("/").replace("/", "__") + ".json"


def file_fetcher(folder: Path) -> Fetch:
    """저장해 둔 응답 폴더 — 경로 전체 이름(`saved_name`)을 먼저 찾고, 없으면 옛 꼴(끝 마디
    `<view>.json`)으로 물러선다."""

    def fetch(path: str, query: Mapping[str, str]) -> Mapping[str, Any]:
        saved = folder / saved_name(path)
        if not saved.is_file():
            saved = folder / f"{path.rstrip('/').rsplit('/', 1)[-1]}.json"
        if not saved.is_file():
            raise ViewUnavailable(f"{saved_name(path)} 없음")
        data = json.loads(saved.read_text(encoding="utf-8"))
        if not isinstance(data, Mapping):
            raise ContractError(f"{saved.name} 이 JSON 객체가 아니다")
        return data

    return fetch


def _json_body(path: str, status: int, body: bytes) -> Mapping[str, Any]:
    if status != 200:
        raise ViewUnavailable(f"{path}: HTTP {status}")
    data = json.loads(
        body.decode("utf-8")
    )  # 표준 JSON — NaN 토큰이면 여기서 멈추지 않으므로 아래에서 본다
    if not isinstance(data, Mapping):
        raise ContractError(f"{path}: 응답이 JSON 객체가 아니다")
    if b"NaN" in body or b"Infinity" in body:
        _refuse_nan(path, data)
    return data


def _refuse_nan(path: str, value: Any) -> None:
    """표준 JSON(RFC 8259)에 없는 NaN · Infinity 토큰 — 브라우저 `JSON.parse` 가 거절한다(설계
    4-1)."""
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        raise ContractError(f"{path}: 응답에 NaN · Infinity 토큰 — 빈 값은 null 로 내려야 한다")
    if isinstance(value, Mapping):
        for item in value.values():
            _refuse_nan(path, item)
    elif isinstance(value, list):
        for item in value:
            _refuse_nan(path, item)


def load_app(target: str) -> Asgi:
    """`<모듈>:<이름>` — 이름이 앱을 짓는 보통 함수(`api_app()` 꼴)면 불러 앱을 받는다."""
    module_name, _, attr = target.partition(":")
    value = getattr(importlib.import_module(module_name), attr or "app")
    if inspect.isfunction(value) and not inspect.iscoroutinefunction(value):
        value = value()
    return cast(Asgi, value)


# --------------------------------------------------------------------------- 덩이 자료 → 지문
def js_string(value: Any) -> str:
    """React 표가 글 없는 칸을 보일 때의 글 — JS `String(값)`(빈 값은 빈 글, 정수꼴 실수는 정수,
    참 거짓은 true · false). Admin 표 바꿈(`admin_area/tabs.tsx toTable`)이 이 꼴이다."""
    shown = fp_core.canon(value)
    if shown is None:
        return ""
    if isinstance(shown, bool):
        return "true" if shown else "false"
    if isinstance(shown, float):
        return repr(shown)
    return str(shown)


def _cell(cell: Any, *, use_text: bool, raw_text: bool = False) -> tuple[Any, Any]:
    if isinstance(cell, Mapping):
        value = cell.get("text") if use_text else cell.get("value", cell.get("sort"))
        return value, cell.get("text")
    return cell, js_string(cell) if raw_text else None


def table_payload(
    spec: fp_registry.BlockSpec, payload: Mapping[str, Any], keep: bool
) -> fp_core.Block:
    """표 자료 `{columns: [{name, label}], rows: [[칸…]] | [{name: 칸}]}` → 표 덩이(+ 보이는 글)."""
    columns = payload.get("columns")
    rows = payload.get("rows")
    if not isinstance(columns, list) or not isinstance(rows, list):
        raise ContractError(f"{spec.id}: 표 자료에 columns · rows 목록이 없다")
    names = [str(c["name"]) if isinstance(c, Mapping) else str(c) for c in columns]
    labels = [
        str(c.get("label") or c["name"]) if isinstance(c, Mapping) else str(c) for c in columns
    ]
    text_columns = {
        name for name, field in ((spec.api or {}).get("columns") or {}).items() if field == "text"
    }
    # `api.text: "js_string"` — 서버가 글 없이 내린 칸을 React 가 `String(값)` 으로 보이는 표.
    raw_text = (spec.api or {}).get("text") == "js_string"
    values: list[list[Any]] = []
    shown: list[list[Any]] = []
    for row in rows:
        cells = [row.get(name) for name in names] if isinstance(row, Mapping) else list(row)
        if len(cells) != len(names):
            raise ContractError(f"{spec.id}: 행 칸 수 {len(cells)} ≠ 열 수 {len(names)}")
        pairs = [
            _cell(cell, use_text=name in text_columns, raw_text=raw_text)
            for name, cell in zip(names, cells, strict=True)
        ]
        values.append([value for value, _text in pairs])
        shown.append([text for _value, text in pairs])
    frame = pd.DataFrame(values, columns=names) if values else pd.DataFrame(columns=names)
    # 머리 꼴(F4 · F5) — 이름표 · 칸 갈래(kind, 없으면 값으로) · 열 풍선 · 고름 선택지(글). 표
    # 자료가 열 밖에 둔 고름 선택지(`choices` — 열 이름 → 선택지)도 그 열의 선택지로 읽는다.
    raw_choices = payload.get("choices")
    choices = raw_choices if isinstance(raw_choices, Mapping) else {}
    columns = [
        {**column, "options": choices[column["name"]]}
        if isinstance(column, Mapping)
        and not column.get("options")
        and isinstance(choices.get(column.get("name")), list)
        else column
        for column in columns
    ]
    header = [
        fp_core.column_shape(
            label,
            fp_core.kind_class(
                str(column["kind"]) if isinstance(column, Mapping) and column.get("kind") else None,
                [row[index] for row in values],
            ),
            column.get("help") if isinstance(column, Mapping) else None,
            [
                option.get("text", option.get("label", option.get("value")))
                if isinstance(option, Mapping)
                else option
                for option in (column.get("options") or [] if isinstance(column, Mapping) else [])
            ],
        )
        for index, (column, label) in enumerate(zip(columns, labels, strict=True))
        if not (isinstance(column, Mapping) and column.get("hidden"))
    ]
    display = None
    missing = None
    if spec.normalize.get("display"):
        # 보이는 글은 숨긴 칸(`hidden` — 지금 `column_config` None) 빼고다 — 지금 앱 쪽
        # (`browser_display`)도 숨긴 칸을 걷는다. 자료(값)에는 두 쪽 모두 남는다.
        visible = [
            index
            for index, column in enumerate(columns)
            if not (isinstance(column, Mapping) and column.get("hidden"))
        ]
        if all(row[index] is not None for row in shown for index in visible):
            display = [
                [labels[index] for index in visible],
                *[[str(row[index]) for index in visible] for row in shown],
            ]
        else:
            missing = "text-null"  # 서버가 보일 글을 비웠다 — 견주기가 실패로 낸다
    block = fp_core.table_block(
        frame,
        key_columns=spec.key_columns,
        display=display,
        display_missing=missing,
        header=header,
        keep_values=keep,
    )
    if spec.normalize.get("frame_index"):
        # 표 색인 칸(`frame_index` — 기본 색인이면 없음)은 표 값 밖이라 따로 싣는다(12차 b49).
        index = payload.get("frame_index")
        block["frame_index"] = fp_core.frame_index_digest(
            index if isinstance(index, list) else None
        )
    return block


def _items(spec: fp_registry.BlockSpec, payload: Any) -> list[Any]:
    items = payload.get("items") if isinstance(payload, Mapping) else payload
    if isinstance(items, str):
        return [items]
    if not isinstance(items, list):
        raise ContractError(f"{spec.id}: items 목록이 없다")
    return items


def _text_style(payload: Any) -> list[list[str]] | None:
    """글 덩이가 꼴을 글 밖 칸(`icon` · `badge.color`)으로 내렸으면 지금 앱 마크다운에서 걷는
    꼴(`fp_core.markup_style` — `[아이콘들, 지시문들]`)과 같은 모양으로. 칸이 없으면 None(글에서
    걷음)."""
    if not isinstance(payload, Mapping) or not ({"icon", "badge"} & set(payload)):
        return None
    badge = payload.get("badge")
    color = badge.get("color") if isinstance(badge, Mapping) else None
    icons = [str(payload["icon"])] if payload.get("icon") else []
    return [icons, [f"{color}-badge"] if color else []]


def file_payload(spec: fp_registry.BlockSpec, payload: Any) -> fp_core.Block:
    """파일 덩이 — 내려받기 바이트를 지금 앱 `download` 와 같은 규칙으로. 갈래마다 꼴이 셋이다:
    `{file_name, base64}` · `{name, base64}`(바이트 그대로) · `{name, text}`(글을 받은 그대로 UTF-8
    바이트로 — BOM 은 글 안에 있다)."""
    if not isinstance(payload, Mapping):
        raise ContractError(f"{spec.id}: 파일 자료가 객체가 아니다")
    name = str(payload.get("file_name") or payload.get("name") or "")
    if isinstance(payload.get("base64"), str):
        return fp_core.file_block(name, base64.b64decode(payload["base64"]))
    if isinstance(payload.get("text"), str):
        return fp_core.file_block(name, str(payload["text"]).encode())
    raise ContractError(f"{spec.id}: 파일 자료에 base64 · text 가 없다")


# --------------------------------------------------------------------------- 응답 자리 → 덩이 꼴
# React 가 그리는 자료는 화면 상태 덩이(여러 칸이 든 사전) 안에 있기도 하다. 등록표 `api` 칸으로 그
# 자리를 지금 앱 덩이와 같은 꼴로 바꾼다 — 지문에만 쓰는 덩이를 따로 짓지 않고 화면이 읽는 자료를
# 그대로 맞대려고(F1 · F3). 차례: pick → fields · picks · column_texts → item_field → records →
# filter · drop → figure_long → join.
_ABSENT: Final = object()
# 봉투 `blocks` 밖 멈춘 자리 마크(`data.error` — VOC 는 글을 못 읽으면 덩이 대신 이 칸만
# 싣는다)를 등록표가 읽는 덩이 이름. 등록 덩이만 이 이름으로 받고, 등록표 밖 자료
# 셈(unregistered)에는 넣지 않는다.
ENVELOPE_ERROR: Final = "@error"
# 봉투 `data.screen`(화면 재료 — 덩이가 아닌 화면 꼴 · 상태 글)을 읽는 덩이 이름. 지문 덩이로 따로
# 싣지 않은 화면 고유 글(호기 없는 Space 「조회할 호기 없음」 · 「연결 대기」 — 12차 e02)을 등록표가
# 그 안 자리(`pick` · `fields`)로 뜬다. 서버 응답은 그대로다.
ENVELOPE_SCREEN: Final = "@screen"


def _step(value: Any, step: Any) -> Any:
    """한 걸음 — 사전이면 열쇠(`#n` 은 n 번째 열쇠), 목록이면 차례(정수 · `#n`). 없으면
    `_ABSENT`."""
    text = str(step)
    if isinstance(value, Mapping):
        if text.startswith("#") and text[1:].isdigit():
            keys = list(value)
            index = int(text[1:])
            return value[keys[index]] if index < len(keys) else _ABSENT
        return value.get(text, _ABSENT)
    if isinstance(value, list):
        index = int(text[1:]) if text.startswith("#") else int(text)
        return value[index] if 0 <= index < len(value) else _ABSENT
    return _ABSENT


def _cell_value(cell: Any) -> Any:
    return cell.get("value") if isinstance(cell, Mapping) else cell


def _flat_texts(value: Any, skip: frozenset[str] = frozenset(), empty: str = "") -> list[str]:
    """글 · 수 · 목록 · 사전(값 차례)을 글 목록으로 편다 — 빈 값과 `skip` 열쇠(꼴 표지 — 상태 색
    이름 등 화면에 글로 서지 않는 칸)는 뺀다. `empty` 는 목록 안 빈 칸(None)에 React 가 세우는 글
    (계획 · LOB 요약의 「—」 — 비면 뺀다)."""
    if value is None or isinstance(value, bool):
        return []
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, (int, float)):
        return [str(value)]
    if isinstance(value, Mapping):
        return [
            text
            for key, item in value.items()
            if str(key) not in skip
            for text in _flat_texts(item, skip, empty)
        ]
    if isinstance(value, list):
        return [
            text
            for item in value
            for text in ([empty] if item is None and empty else _flat_texts(item, skip, empty))
        ]
    return [str(value)]


def _at(item: Any, path: str) -> Any:
    value = item
    for step in path.split("."):
        value = _step(value, step)
        if value is _ABSENT:
            break
    return value


def _joined(
    item: Any, fields: Sequence[Any], skip: frozenset[str] = frozenset(), empty: str = ""
) -> str:
    """고른 칸을 차례대로 편 글. `=글` 은 그 글 그대로(React 가 박아 둔 머리 글 등), 사전
    `{each: 자리, fields?: […], sep?: 글}` 은 그 목록의 항목마다 편 글을 `sep`(React 가 항목 사이에
    두는 글 — 없으면 빈칸)으로 잇는다."""
    parts: list[str] = []
    for field_path in fields:
        if isinstance(field_path, Mapping):
            listed = _at(item, str(field_path["each"]))
            if listed is _ABSENT or not isinstance(listed, list):
                continue
            inner = field_path.get("fields")
            texts = [
                _joined(element, list(inner), skip, empty)
                if inner
                else " ".join(_flat_texts(element, skip, empty))
                for element in listed
            ]
            parts.append(f" {field_path.get('sep', '')} ".join(texts))
            continue
        text = str(field_path)
        if text.startswith("="):
            parts.append(text[1:])
            continue
        value = _at(item, text)
        if value is not _ABSENT:
            parts.extend(_flat_texts(value, skip, empty))
    return " ".join(part for part in parts if part)


def _filtered(spec: fp_registry.BlockSpec, payload: Any, api: Mapping[str, Any]) -> Any:
    if not isinstance(payload, Mapping) or not isinstance(payload.get("columns"), list):
        raise ContractError(f"{spec.id}: filter · drop 은 표 자료(columns · rows)에만 쓴다")
    columns = list(payload["columns"])
    names = [str(c["name"]) if isinstance(c, Mapping) else str(c) for c in columns]
    rows = list(payload.get("rows") or [])
    wanted = {str(name): value for name, value in (api.get("filter") or {}).items()}
    for name in wanted:
        if name not in names:
            raise ContractError(f"{spec.id}: filter 열 {name} 이 표에 없다")
    if wanted:
        rows = [
            row
            for row in rows
            if all(
                _cell_value(row.get(name) if isinstance(row, Mapping) else row[names.index(name)])
                == value
                for name, value in wanted.items()
            )
        ]
    dropped = {str(name) for name in api.get("drop") or ()}
    keep = [i for i, name in enumerate(names) if name not in dropped]
    return {
        **payload,
        "columns": [columns[i] for i in keep],
        "rows": [row if isinstance(row, Mapping) else [row[i] for i in keep] for row in rows],
    }


def _figure_long(spec: fp_registry.BlockSpec, payload: Any, shape: Mapping[str, Any]) -> Any:
    """그림 trace 마다 (x, 계열 이름, y) 줄 — 지금 앱 Altair 자료(긴 꼴)와 맞댄다."""
    if not isinstance(payload, Mapping) or not isinstance(payload.get("data"), list):
        raise ContractError(f"{spec.id}: figure_long 은 그림 자료(data 목록)에만 쓴다")
    rows: list[list[Any]] = []
    for trace in payload["data"]:
        if not isinstance(trace, Mapping):
            continue
        xs, ys = trace.get("x") or [], trace.get("y") or []
        xs = fp_core.decode_bdata(xs) if isinstance(xs, Mapping) else list(xs)
        ys = fp_core.decode_bdata(ys) if isinstance(ys, Mapping) else list(ys)
        rows.extend([x, trace.get("name"), y] for x, y in zip(xs, ys, strict=True))
    names = [str(shape["x"]), str(shape["series"]), str(shape["y"])]
    return {"columns": [{"name": name, "label": name} for name in names], "rows": rows}


def _vega_spec(spec: fp_registry.BlockSpec, payload: Any) -> Any:
    """Altair 그림 덩이(`api.vega_charts.altair_payload` — 명세 · 자료 이름 → 행)를
    지금 앱 그림 칸과 같은 견줄 값으로. 테마 설정 · 부름 꼴 · 표지는 지금 앱 그림 칸 명세에 없어
    (브라우저가 깐다) 여기서 견주지 않는다 — `tests/test_web_vega_charts.py` 가 지금 앱
    브라우저에서 받아 적은 고정 사본(`fixtures/web_figures/streamlit_vega_embed.json`)과 두
    테마로 견준다."""
    if not isinstance(payload, Mapping) or not isinstance(payload.get("spec"), Mapping):
        raise ContractError(f"{spec.id}: vega_spec 은 그림 덩이(spec · datasets)에만 쓴다")
    return fp_core.vega_value(payload["spec"], payload.get("datasets") or {})


def condition_items(payload: Any) -> Any:
    """조회 조건 덩이는 React 가 그리는 `rows`(이름 · 상태 글 · 값)에서 보이는 글 차례를 다시 짓는다
    — 서버가 같은 함수에서 따로 실은 `items` 를 믿지 않는다(F5 — rows 만 갈라지면 짚지 못했다).
    값 칸 key 가 있는 줄은 `_field` 로 끝날 때만 값을 싣는다(지금 앱 지문 뜨기 `condition_items`
    가 그 단추만 읽는다 — HOME 공정 필터 값 칸 key 는 `…_dialog_open`)."""
    if not isinstance(payload, Mapping) or not isinstance(payload.get("rows"), list):
        return payload
    items: list[Any] = []
    for row in payload["rows"]:
        if not isinstance(row, Mapping):
            raise ContractError("조회 조건 rows 에 사전이 아닌 줄이 있다")
        items.append(row.get("name"))
        status = row.get("status")
        if isinstance(status, Mapping) and status.get("text"):
            items.append(status["text"])
        key = row.get("key")
        if "markdown" in row:
            # 산출 결과 멈춤 판 공정 줄 — 값 대신 마크다운 글 한 줄을 그린다.
            items.append(row["markdown"])
        elif key is None or str(key).endswith("_field"):
            items.append(row.get("value"))
    return {**payload, "items": items}


def _option_text(value: Any, options: Any, entry: Mapping[str, Any]) -> str:
    """고른 값 하나의 보이는 이름표 — 선택지(사전이면 `match` 칸(기본 value)이 같은 것의 `text`
    칸(기본 text), 글이면 그 글)에서 찾고, 없으면 값 글(`fp_core.shown_value`)."""
    match = str(entry.get("match", "value"))
    field = str(entry.get("text", "text"))
    for option in options if isinstance(options, list) else []:
        if isinstance(option, list) and len(option) == 2:
            # [값, 이름표] 짝(UPEH 적용 달 선택지).
            if fp_core.canon(option[0]) == fp_core.canon(value):
                return str(option[1])
        elif isinstance(option, Mapping):
            if fp_core.canon(option.get(match)) == fp_core.canon(value):
                return str(option.get(field, ""))
        elif fp_core.canon(option) == fp_core.canon(value):
            return str(option)
    return fp_core.shown_value(value)


def _picks(spec: fp_registry.BlockSpec, payload: Any, entries: Any) -> dict[str, Any]:
    """고른 값 줄(F7 — 지금 앱 `picks` 의 짝) — 칸마다 [이름표, 보이는 값, 잠김]. 칸 `label`(자리,
    `=글` 은 그 글 그대로 — React 가 숨긴 이름표 등) · `value`(자리 — 비면 `fallback` 자리) ·
    `options`(선택지 자리 — 있으면 값을 그 이름표로, 목록 값은 「 | 」 로 이음) · `disabled`(자리 ·
    `=True` · `{at, equals}`). 이름표 자리가 없으면 그 줄은 없다(지금 앱 쪽 없는 key 를 건너뜀과
    같음) — 이름표가 박은 글(`=글`)이면 `when`(자리)이 없을 때 그 줄이 없다(멈춘 회차의 카드)."""
    if not isinstance(entries, list):
        raise ContractError(f"{spec.id}: api picks 는 칸 목록이어야 한다")
    rows: list[list[str]] = []
    for entry in entries:
        label_path = str(entry["label"])
        label = label_path[1:] if label_path.startswith("=") else _at(payload, label_path)
        if label is _ABSENT or label is None:
            continue
        if entry.get("when") and _at(payload, str(entry["when"])) is _ABSENT:
            continue
        value = _at(payload, str(entry["value"])) if entry.get("value") else None
        value = None if value is _ABSENT else value
        if value is None and entry.get("fallback"):
            # React 수 칸이 빈 값일 때 보이는 값(`value ?? fallback` — 제약 시뮬레이션 기준 확보율).
            spare = _at(payload, str(entry["fallback"]))
            value = None if spare is _ABSENT else spare
        if entry.get("preset"):
            # 버튼 + 직접 입력 칸의 버튼 줄(React PresetField) — 켜진 버튼 글: 값이 프리셋에 있으면
            # `${프리셋}${unit}`(None 은 none_label), 맞춤 값이면 켜진 버튼 없음(빈 글).
            field = _at(payload, str(entry["preset"]))
            field = field if isinstance(field, Mapping) else {}
            picked = field.get("value")
            hits = [
                p for p in field.get("presets") or [] if fp_core.canon(p) == fp_core.canon(picked)
            ]
            if not hits:
                shown = ""
            elif hits[0] is None:
                shown = str(field.get("none_label") or "")
            else:
                shown = f"{js_string(hits[0])}{field.get('unit') or ''}"
        elif entry.get("options"):
            options = _at(payload, str(entry["options"]))
            if isinstance(value, list):
                shown = " | ".join(_option_text(item, options, entry) for item in value)
            else:
                shown = "" if value is None else _option_text(value, options, entry)
        else:
            shown = fp_core.shown_value(value)
        locked_spec = entry.get("disabled", "=False")
        if isinstance(locked_spec, Mapping):
            # React 가 다른 칸 값으로 잠그는 칸(UPEH 적용 달 — `percent === 100`).
            seen = _at(payload, str(locked_spec["at"]))
            locked = seen is not _ABSENT and fp_core.canon(seen) == fp_core.canon(
                locked_spec.get("equals")
            )
        elif str(locked_spec).startswith("="):
            locked = str(locked_spec)[1:] == "True"
        else:
            locked = bool(_at(payload, str(locked_spec)) not in (_ABSENT, None, False))
        rows.append([str(label), shown, str(locked)])
    return {"items": rows}


def _column_texts(
    spec: fp_registry.BlockSpec, payload: Any, wanted: Any, envelope: Mapping[str, Any] | None
) -> Any:
    """React 가 그 열을 다른 덩이의 글 목록(줄 차례)으로 그리는 편집 표(Admin 라인 그룹 「공정」 ←
    process_group.heading `texts`) — 그 열 칸을 {value: 원래 값, text: 그 글} 로 바꾼다."""
    if not isinstance(payload, Mapping) or not isinstance(payload.get("columns"), list):
        raise ContractError(f"{spec.id}: column_texts 는 표 자료(columns · rows)에만 쓴다")
    names = [str(c["name"]) if isinstance(c, Mapping) else str(c) for c in payload["columns"]]
    rows = [list(row) for row in payload.get("rows") or []]
    for column, where in (wanted or {}).items():
        if column not in names:
            raise ContractError(f"{spec.id}: column_texts 열 {column} 이 표에 없다")
        texts: Any = (envelope or {}).get(str(where["block"]), _ABSENT)
        for step in where.get("pick") or ():
            texts = _step(texts, step) if texts is not _ABSENT else _ABSENT
        if not isinstance(texts, list):
            continue  # 그 덩이가 없으면 React 도 칸 값 글로 그린다(`column.texts?.[r] ?? text`)
        at = names.index(column)
        for index, row in enumerate(rows):
            if index < len(texts) and texts[index] is not None:
                row[at] = {"value": _cell_value(row[at]), "text": str(texts[index])}
    return {**payload, "rows": rows}


def shape_payload(
    spec: fp_registry.BlockSpec, payload: Any, envelope: Mapping[str, Any] | None = None
) -> Any:
    """등록표 `api` 칸대로 응답 덩이 자료를 덩이 꼴로 — `pick` 자리가 없으면 None(그 조건에 서지
    않는 덩이). 조회 조건 덩이(지금 앱 쪽 `conditions`)는 보이는 글을 rows 에서 다시 짓는다.
    `envelope` 는 같은 응답의 덩이 전부(`column_texts` 가 다른 덩이 글을 읽을 때)."""
    api = spec.api or {}
    if (spec.apptest or {}).get("source") == "conditions":
        payload = condition_items(payload)
    for step in api.get("pick") or ():
        payload = _step(payload, step)
        if payload is _ABSENT:
            return None
    if "fields" in api:
        # 고른 칸(자리)마다 편 글 — 칸이 없거나 비면 뺀다(지금 앱 쪽 그 글 잎이 서지 않음과 같음).
        texts: list[str] = []
        for path in api["fields"]:
            value = _at(payload, str(path))
            if value is not _ABSENT:
                texts.extend(_flat_texts(value))
        payload = {"items": texts}
    if "picks" in api:
        payload = _picks(spec, payload, api["picks"])
        if not payload["items"]:
            # 고른 값 칸이 하나도 서지 않음(멈춘 회차의 조건 카드) — 지금 앱 쪽 `picks` 의 None 짝.
            return None
    if "column_texts" in api:
        payload = _column_texts(spec, payload, api["column_texts"], envelope)
    if "item_field" in api:
        payload = {"items": [_joined(item, [api["item_field"]]) for item in _items(spec, payload)]}
    if "records" in api:
        names = [str(name) for name in api["records"]]
        rows = payload.get("rows") if isinstance(payload, Mapping) else None
        if not isinstance(rows, list):
            raise ContractError(f"{spec.id}: records 는 rows(사전 목록)가 있어야 한다")
        # 열 풍선은 자료의 `column_help`(열 이름 → 글)에서 — React 편집 표 머리가 쓰는 자리.
        helps = payload.get("column_help")
        helps = helps if isinstance(helps, Mapping) else {}
        # 칸 갈래는 React 가 화면 코드에 박아 둔 열만 등록표 `record_kinds` 에서 — 나머지는 값으로
        # 짐작한다(`fp_core.kind_class`). 빈 표는 값이 없어 짐작하면 늘 글이 된다.
        kinds = api.get("record_kinds") or {}
        payload = {
            "columns": [
                {
                    "name": name,
                    "label": name,
                    **({"help": helps[name]} if helps.get(name) else {}),
                    **({"kind": str(kinds[name])} if kinds.get(name) else {}),
                }
                for name in names
            ],
            "rows": rows,
        }
    if "filter" in api or "drop" in api:
        payload = _filtered(spec, payload, api)
    if "figure_long" in api:
        payload = _figure_long(spec, payload, api["figure_long"])
    if api.get("vega_spec"):
        payload = _vega_spec(spec, payload)
    if "append" in api:
        # 같은 자리에 이어 그리는 다른 덩이 글({block, at} 목록 — 찼을 때만) — 입력 비가동 머리
        # 값 뒤 「넣을 칸이 없습니다.」(React 는 downtime.meta.no_cells 를 같은 구획에 그린다 —
        # 12차 e01).
        texts = [str(item) for item in _items(spec, payload)]
        for where in api["append"]:
            spot = _other_spot(envelope or {}, where)
            if spot is not _ABSENT and spot:
                texts.extend(_flat_texts(spot))
        payload = {**payload, "items": texts} if isinstance(payload, Mapping) else {"items": texts}
    if "join" in api:
        join = api["join"]
        listed = _step(payload, join["list"]) if join.get("list") else payload
        if listed is _ABSENT:
            return None
        listed = listed if isinstance(listed, list) else [listed]
        fields = list(join["fields"])
        skip = frozenset(str(key) for key in join.get("skip") or ())
        texts = [_joined(item, fields, skip, str(join.get("empty") or "")) for item in listed]
        payload = {"items": texts if join.get("each") else [" ".join(texts)]}
    return payload


def block_from_payload(spec: fp_registry.BlockSpec, payload: Any, *, keep: bool) -> fp_core.Block:
    if spec.kind in ("csv", "xlsx", "zip", "file"):
        return file_payload(spec, payload)
    if spec.kind == "table":
        if not isinstance(payload, Mapping):
            raise ContractError(f"{spec.id}: 표 자료가 객체가 아니다")
        return table_payload(spec, payload, keep)
    if spec.kind == "figure":
        return fp_core.figure_block(payload)
    if spec.kind == "value":
        return fp_core.value_block(payload, keep_values=keep)
    items = _items(spec, payload)
    if spec.kind == "text":
        return fp_core.text_block(
            [str(item) for item in items], style=_text_style(payload), keep_values=keep
        )
    if spec.kind == "items":
        return fp_core.items_block(items, keep_values=keep)
    if spec.kind == "metrics":
        pairs = [
            [
                str(item.get("label", "")),
                str(item.get("value", "")),
                *([str(item["note"])] if item.get("note") else []),
            ]
            if isinstance(item, Mapping)
            else item
            for item in items
        ]
        tones = [item.get("tone") if isinstance(item, Mapping) else None for item in items]
        return fp_core.metrics_block(pairs, tones=tones, keep_values=keep)
    if spec.kind == "alerts":
        return fp_core.alerts_block(
            [item for item in items if isinstance(item, Mapping)], keep_values=keep
        )
    raise ContractError(f"{spec.id}: 이 도구가 아직 모르는 갈래 {spec.kind}")


def view_path(registry: fp_registry.Registry, spec: fp_registry.BlockSpec) -> str:
    """덩이를 내리는 창구 경로 — 등록표 `api.path` 가 있으면 그것, 없으면 약속의 `view_path` 꼴."""
    api = spec.api or {}
    if api.get("path"):
        return str(api["path"])
    path_form = str(registry.contract.get("view_path", "/api/v1/views/{view}"))
    return path_form.format(view=api["view"])


def view_query(spec: fp_registry.BlockSpec) -> dict[str, str]:
    """덩이가 더 싣는 질의(등록표 `api.query` — AppTest 쪽 `apptest.session` 과 짝인 화면 값)."""
    extra = (spec.api or {}).get("query") or {}
    return {str(name): str(value) for name, value in extra.items()}


def asked_path(base: str, extra: Mapping[str, str]) -> str:
    """머리 · 거절 자리의 창구 이름 — 질의를 더 싣는 덩이(화면 값 판)는 「경로?질의」 로 가른다."""
    return f"{base}?{urllib.parse.urlencode(extra)}" if extra else base


def spec_path(registry: fp_registry.Registry, spec: fp_registry.BlockSpec) -> str:
    """덩이 하나의 창구 이름(`asked_path`)."""
    return asked_path(view_path(registry, spec), view_query(spec))


@dataclass
class Captured:
    """새 서버 쪽 한 판 — 덩이 · 창구마다 응답 머리(meta) · 답하지 않은 창구와 까닭."""

    blocks: dict[str, fp_core.Block] = field(default_factory=dict)
    metas: dict[str, Any] = field(default_factory=dict)
    unavailable: dict[str, str] = field(default_factory=dict)
    # 응답에 있으나 등록표에 없는 덩이 → 갈래(`data` 자료 · `meta` 화면 꼴 글 · 판 표지).
    unregistered: dict[str, str] = field(default_factory=dict)


def payload_class(registry: fp_registry.Registry, name: str, payload: Any) -> str:
    """등록표 밖 덩이의 갈래 — 등록표 `form`(화면 꼴 덩이 — 까닭과 함께 손으로 적음)에 적은
    것만 `meta`, 나머지는 크기와 상관없이 `data` 다. 표(rows) · 그림(data 목록)은 꼴 목록에
    있어도 자료다. 크기 문턱은 화면에 보이는 업무 값을 실은 작은 덩이(KPI 줄 · 기준 글)를 꼴로
    숨겼다(F1)."""
    if isinstance(payload, Mapping):
        if isinstance(payload.get("rows"), list) or isinstance(payload.get("data"), list):
            return "data"
    return "meta" if name in registry.form else "data"


def unregistered_header(registry: fp_registry.Registry, done: Captured) -> dict[str, list[str]]:
    """머리 `unregistered` — 등록표 밖 자료 덩이가 조용히 빠지지 않게 갈래별로 적는다(F3).
    `new_only`(지금 앱 짝 없음으로 적은 것) · `covered`(안의 자료를 다른 덩이 · 시험이 지키는 것)는
    따로 가른다."""
    data = sorted(name for name, kind in done.unregistered.items() if kind == "data")
    accounted = set(registry.new_only) | set(registry.covered)
    return {
        "data": [name for name in data if name not in accounted],
        "new_only": [name for name in data if name in registry.new_only],
        "covered": [name for name in data if name in registry.covered],
        "meta": sorted(name for name, kind in done.unregistered.items() if kind == "meta"),
    }


# 화면이 보는 탭 몫만 묻는 창구(가용설비 — 11차 AE15 `?tab=`). 지문은 탭 없는 묶음(세 탭
# 모두)을 견주므로 그 묶음을 받을 때 같은 질의에 탭마다 다시 묻고, 탭 몫이 묶음을 그 탭으로
# 자른 것과 같은지 본다 — 다르면 멈춘다(탭 몫 길에만 생긴 회귀를 지문 회차가 짚게 — 11차 반박
# F1). 저장 응답처럼 탭 몫을 답하지 않는 판은 맞대지 않는다.
TAB_PARTS: Final[dict[str, tuple[str, ...]]] = {
    "/api/v1/views/available-equipment": ("master", "summary", "gap", "preference"),
}


def _blocks_of(response: Mapping[str, Any]) -> Mapping[str, Any]:
    data = response.get("data")
    body = data if "blocks" not in response and isinstance(data, Mapping) else response
    blocks = body.get("blocks")
    return blocks if isinstance(blocks, Mapping) else {}


def tab_part_problems(
    whole: Mapping[str, Any], parts: Mapping[str, Mapping[str, Any]]
) -> list[str]:
    """탭 몫(`parts` — 탭 → 덩이)이 묶음(`whole`)을 그 탭으로 자른 것과 다른 곳 — 묶음에 없는
    덩이 · 값이 다른 덩이 · 묶음과 다른 차례 · 어느 탭 몫에도 없는 묶음 덩이."""

    def dump(value: Any) -> str:
        return json.dumps(value, sort_keys=True, ensure_ascii=False)

    problems: list[str] = []
    order = list(whole)
    for tab, blocks in parts.items():
        names = list(blocks)
        for name in names:
            if name not in whole:
                problems.append(f"{tab}: 묶음에 없는 덩이 {name}")
            elif dump(blocks[name]) != dump(whole[name]):
                problems.append(f"{tab}: 묶음과 값이 다른 덩이 {name}")
        if [name for name in order if name in blocks] != [name for name in names if name in whole]:
            problems.append(f"{tab}: 덩이 차례가 묶음과 다르다")
    missing = [name for name in order if not any(name in blocks for blocks in parts.values())]
    if missing:
        problems.append(f"어느 탭 몫에도 없는 묶음 덩이 {missing}")
    return problems


def check_tab_parts(
    fetch: Fetch, base: str, query: Mapping[str, str], whole: Mapping[str, Any]
) -> list[str]:
    """`base` 가 탭 몫 창구면 탭마다 다시 묻고 `tab_part_problems` 를 돌려준다(탭 몫을 답하지
    않으면 빈 목록)."""
    tabs = TAB_PARTS.get(base)
    if not tabs or "tab" in query:
        return []
    parts: dict[str, Mapping[str, Any]] = {}
    for tab in tabs:
        try:
            parts[tab] = _blocks_of(fetch(base, {**query, "tab": tab}))
        except ViewUnavailable:
            return []
    return tab_part_problems(whole, parts)


def capture(
    registry: fp_registry.Registry,
    fetch: Fetch,
    query: Mapping[str, str],
    *,
    keep: bool = False,
) -> Captured:
    """새 서버 자리가 찬 덩이. 답하지 않는 창구는 건너뛴다(그 덩이는 없음) — 받은 응답의 꼴이 틀리면
    멈춘다."""
    # 창구 · 덧 질의(등록표 `api.query` — 그 덩이가 서는 조건, 지금 앱 쪽 `apptest.session` 의 짝)
    # 마다 한 번 부른다. 머리 · 거절 자리는 「경로?질의」 로 가른다(`asked_path`).
    by_path: dict[tuple[str, str], list[fp_registry.BlockSpec]] = {}
    registered: set[str] = set()
    for spec in registry.blocks():
        if spec.api:
            asked = json.dumps(view_query(spec), ensure_ascii=False, sort_keys=True)
            by_path.setdefault((view_path(registry, spec), asked), []).append(spec)
            registered.add(str(spec.api.get("block") or spec.id))
    done = Captured()

    # 같은 창구는 덧 질의 없는 판을 먼저 부른다(창구 · 덧 질의 차례 — 판마다 같다).
    def call_order(item: tuple[tuple[str, str], Any]) -> tuple[str, bool, str]:
        (base, asked), _specs = item
        return base, asked != "{}", asked

    for (base, asked), specs in sorted(by_path.items(), key=call_order):
        extra = json.loads(asked)
        path = asked_path(base, extra)
        try:
            response = fetch(base, {**query, **extra})
        except ViewUnavailable as exc:
            done.unavailable[path] = f"{exc}" if not extra else f"{exc}(질의 {dict(extra)})"
            continue
        # 새 서버 봉투는 `{data: {blocks, meta}, alerts, versions}` 다(`api/app.py`). 맨 위에
        # `blocks` 를 둔 꼴(앞 판 약속 · 저장 응답)도 그대로 읽는다.
        body = response
        data = response.get("data")
        if "blocks" not in response and isinstance(data, Mapping) and "blocks" in data:
            body = data
        envelope = body.get("blocks")
        if not isinstance(envelope, Mapping):
            raise ContractError(f"{path}: 응답 봉투에 blocks 객체가 없다")
        parted = check_tab_parts(fetch, base, {**query, **extra}, envelope)
        if parted:
            raise ContractError(
                f"{path}: 탭 몫이 묶음을 그 탭으로 자른 것과 다르다 — " + "; ".join(parted[:6])
            )
        done.metas[path] = body.get("meta")
        for name, payload in envelope.items():
            if str(name) not in registered:
                done.unregistered[str(name)] = payload_class(registry, str(name), payload)
        if isinstance(body.get("error"), Mapping) and ENVELOPE_ERROR not in envelope:
            envelope = {**envelope, ENVELOPE_ERROR: body["error"]}
        if isinstance(body.get("screen"), Mapping) and ENVELOPE_SCREEN not in envelope:
            envelope = {**envelope, ENVELOPE_SCREEN: body["screen"]}
        for spec in specs:
            name = str((spec.api or {}).get("block") or spec.id)
            shaping = spec
            spare = (spec.api or {}).get("or_block")
            if name not in envelope and spare:
                # 그 덩이가 서지 않은 회차에 같은 자리 · 같은 글을 싣는 덩이(등록표 or_block — 글
                # 하나면 같은 꼴, {block, pick} 이면 그 덩이 안 자리, `when` 이면 그 칸이 찬
                # 회차에만 — 멈춘 회차가 마크 대신 빈 상태 회색 줄이면 마크 덩이는 서지 않는다).
                other = str(spare["block"]) if isinstance(spare, Mapping) else str(spare)
                when = str(spare.get("when") or "") if isinstance(spare, Mapping) else ""
                if other in envelope and when:
                    stand = _at(envelope[other], when)
                    if stand is _ABSENT or not stand:
                        other = ""
                if other in envelope:
                    name = other
                    if isinstance(spare, Mapping) and "pick" in spare:
                        picked = list(spare["pick"])
                        shaping = replace(spec, api={**(spec.api or {}), "pick": picked})
            if name in envelope and not drawn_instead(spec, envelope):
                shaped = shape_payload(shaping, envelope[name], envelope)
                if shaped is not None:
                    done.blocks[spec.id] = block_from_payload(spec, shaped, keep=keep)
    return done


def _other_spot(envelope: Mapping[str, Any], where: Mapping[str, Any]) -> Any:
    """같은 응답의 다른 덩이(`block`) 안 자리(`at` — 점으로 이은 걸음). 없으면 `_ABSENT`."""
    other = envelope.get(str(where["block"]), _ABSENT)
    return _ABSENT if other is _ABSENT else _at(other, str(where["at"]))


def drawn_instead(spec: fp_registry.BlockSpec, envelope: Mapping[str, Any]) -> bool:
    """등록표 `absent_when`({block, at} 또는 그 목록) — 그 자리가 차면 React 가 이 덩이 대신 다른
    꼴을 그린다(입력 비가동 「넣을 칸이 없습니다.」 갈래의 표 · 이력, 호기 없는 Space 카드 — 12차
    e01). `empty` 를 달면 거꾸로 그 자리가 있고 비었을 때다(빈 이력 표 대신 화면 글 「아직 저장한
    적이 없습니다.」 · 프리셋이 없어 서지 않는 주요공정 팝업 라디오). 그 회차는 덩이 없음이다(지금
    앱 쪽도 그 자리를 그리지 않는다)."""
    wanted = (spec.api or {}).get("absent_when")
    if not wanted:
        return False
    for where in wanted if isinstance(wanted, list) else [wanted]:
        spot = _other_spot(envelope, where)
        if spot is _ABSENT:
            continue
        if (not spot) if where.get("empty") else bool(spot):
            return True
    return False


def served_header(
    registry: fp_registry.Registry, done: Captured, *, expected_input: str, today: str
) -> dict[str, Any]:
    """응답 `meta` 의 입력 정체 · 서버 오늘로 머리 칸을 짓는다. 입력이 없거나 다르면 멈추고,
    서버 오늘이 견줄 날과 다르면 오늘에 기대는 덩이(`today != free`)를 뜬 것에서 뺀다."""
    metas = [meta if isinstance(meta, Mapping) else {} for meta in done.metas.values()]
    inputs = {meta.get("input") for meta in metas}
    if not metas:
        return {"input": expected_input, "today": today}
    if None in inputs or len(inputs) != 1:
        raise ContractError(
            "응답 meta.input 이 없거나 창구마다 다르다 — 서버가 연 DB 를 알 수 없다"
            "(run_web_server --input-identity · --app 판으로 띄운다)"
        )
    served_input = str(next(iter(inputs)))
    if served_input != expected_input:
        raise ContractError(
            "서버가 연 DB 와 --sim · --eq 원본이 다르다 — 다른 DB 를 견주지 않는다(서버 정체"
            f" {served_input} · 원본 정체 {expected_input})"
        )
    # 모듈 판 정체 — 모듈 창구가 실은 값(없으면 모듈 창구를 부르지 않은 판 · 뿌리 없음 = None).
    modules = {meta.get("modules") for meta in metas if "modules" in meta}
    if len(modules) > 1:
        raise ContractError(
            "응답 meta.modules 가 창구마다 다르다 — 서버가 읽은 모듈 판을 알 수 없다"
        )
    served_modules = next(iter(modules), None)
    seen = {meta.get("today") for meta in metas}
    if None in seen or len(seen) != 1:
        raise ContractError("응답 meta.today 가 없거나 창구마다 다르다 — 서버 오늘을 알 수 없다")
    served_today = str(next(iter(seen)))
    applied = served_today == today
    if not applied:
        for spec in registry.blocks():
            if spec.id in done.blocks and spec.today != "free":
                del done.blocks[spec.id]
                done.unavailable[spec.id] = f"서버 오늘 {served_today} ≠ 견줄 날 {today}"
    return {
        "input": served_input,
        "today": today,
        "today_seen": served_today,
        "today_applied": applied,
        "modules": served_modules,
    }


def parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="지문 대조 — 새 서버 창구 응답의 지문")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--app", help="손 안 ASGI 앱 <모듈>:<이름>(이름이 앱을 짓는 함수면 부른다)")
    where.add_argument("--base-url", help="띄운 새 서버 주소(루프백)")
    where.add_argument(
        "--responses",
        type=Path,
        help="저장해 둔 응답 폴더(<경로 전체 — / 를 __ 로>.json, 없으면 <끝 마디>.json)",
    )
    parser.add_argument(
        "--sim", type=Path, required=True, help="서버가 연 시뮬레이션 DB 의 원본(입력 정체)"
    )
    parser.add_argument(
        "--eq", type=Path, required=True, help="서버가 연 설비 DB 의 원본(입력 정체)"
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--today", default="2026-11-02")
    parser.add_argument("--source", default="", help="revision:<id> — 비우면 최신 공식버전")
    parser.add_argument("--from", dest="start", default="", help="YYYYMM")
    parser.add_argument("--to", dest="end", default="", help="YYYYMM")
    parser.add_argument("--keep-values", action="store_true", help="합성 표본일 때만 값도 싣는다")
    parser.add_argument("--registry", type=Path)
    parser.add_argument(
        "--modules",
        type=Path,
        help="모듈 켬 회차 — 이 모듈 뿌리를 켠다(손 안 ASGI 판만, 모듈 데이터 뿌리는 임시 폴더)",
    )
    parser.add_argument(
        "--modules-disabled", default=None, help="모듈 켬 회차의 끄는 스위치 값(모두 끔 *)"
    )
    parser.add_argument(
        "--theme",
        choices=("", "dark"),
        default="",
        help="어둡게 회차 — 모든 창구에 theme=dark 를 싣는다(지금 앱 쪽 fp_screens --theme 과 짝)",
    )
    parser.add_argument(
        "--round",
        default="",
        help="지문 회차(등록표 rounds — 빈 설비 DB 등). 머리 round 에 싣는다(지금 앱 쪽과 짝)",
    )
    return parser.parse_args(argv)


def use_modules(root: Path, disabled: str | None = None) -> None:
    """손 안 ASGI 판의 모듈 뿌리를 켠다 — 지금 앱 쪽(`fp_screens.py --modules`)과 같은 환경변수.
    끄는 스위치는 `disabled` 를 주면 그 값, 아니면 이 프로세스가 받은 값 그대로(일부러 어긋내 볼 때
    바깥에서 준다). 모듈 데이터 뿌리는 임시 폴더(화면이 쓰는 자리 — 손으로 넣지 않는다)."""
    import tempfile

    from capa_simulation import module_registry

    os.environ[module_registry.ROOT_ENV_VAR] = str(Path(root).resolve())
    os.environ[module_registry.DATA_ROOT_ENV_VAR] = tempfile.mkdtemp(prefix="fp-module-data-")
    if disabled is not None:
        os.environ[module_registry.DISABLED_ENV_VAR] = disabled
    module_registry.clear_discovery_cache()


# 지금 앱 쪽(`fp_screens` — pytest `conftest._with_demo_custom_table`)이 두는 합성 CUSTOM 원천 표
# 이름과 같은 값.
DEMO_CUSTOM_TABLE: Final = "demo_schema.demo_custom"


def _demo_custom_table() -> None:
    """손 안 ASGI 판에 지금 앱 쪽과 같은 CUSTOM 원천 표 환경을 둔다 — 없으면 DB 등록 탭 상태
    알림(`AD-04`)이 「변수 없음」 줄로 갈려 지문이 환경 차이로 다르다(끄개는 지운다 — conftest 와
    같다)."""
    from capa_simulation.io import company_bigdataquery_adapter as adapter

    os.environ[adapter.BDQ_CUSTOM_TABLE_ENV] = DEMO_CUSTOM_TABLE
    os.environ.pop(adapter.BDQ_CUSTOM_SOURCE_ENV, None)


# 공식버전 자동 갱신 예약의 실행 줄 허락(`capa_simulation.auto_update_scheduler.ENV_VAR` — 그 모듈은
# Streamlit 캐시 모듈을 들여 여기서 읽지 않고 이름만 둔다. 시험이 맞댄다).
AUTO_UPDATE_ENV_VAR: Final = "CAPA_AUTO_OFFICIAL_UPDATE"


def without_auto_update() -> None:
    """손 안 ASGI 판(`--app`)에서 공식버전 자동 갱신 예약의 실행 줄 허락
    (`auto_update_scheduler.ENV_VAR`)을 이 프로세스 환경에서 뺀다. 새 서버는 첫 계산 요청에서 예약을
    세우므로, 사용자 앱을 띄운 창(그 칸이 남은 창)에서 지문을 떠도 사본 위에 예약 스레드가 서서 뜨는
    도중에 공식버전을 지정하지 않게(`check_deploy_screens.app_environment` · `benchmark_home` 과
    같다). 띄운 서버(`--base-url`)의 환경은 이 도구가 고르지 못한다 — 그 서버는 허락 칸이 없는
    창에서 띄운다."""
    os.environ.pop(AUTO_UPDATE_ENV_VAR, None)


def early_data_dir() -> None:
    """손 안 ASGI 판(`--app`)의 DB 폴더(`CAPA_WEB_DATA_DIR`)를 화면 쪽 모듈을 들이기 **전에**
    적용한다 — 운영 입구(`run_web_server` → `create_host`)와 같은 차례. `page_bootstrap` 처럼
    import 때 `settings.DUCKDB_PATH` 를 붙드는 모듈(`bootstrap_error_message` 의 기본 DB 자리)이
    먼저 들어오면 서버 DB 오류 글의 「- 파일:」 줄이 서버가 연 폴더 대신 체크아웃 `data/` 를
    적는다(7차 반박 F1). 폴더가 없으면 아무것도 하지 않는다(`create_host_from_env` 가 멈춘다)."""
    folder = os.environ.get("CAPA_WEB_DATA_DIR", "").strip()
    if not folder:
        return
    from capa_simulation.api.host import HostStartError, use_data_dir

    try:
        use_data_dir(Path(folder))
    except HostStartError:
        return


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    if args.app:
        early_data_dir()
    import fp_service  # 입력 정체 · 합성 표지 — 지금 앱 쪽과 같은 함수

    registry = fp_registry.load(Path(args.registry) if args.registry else fp_registry.REGISTRY_PATH)
    if args.round and args.round not in registry.rounds:
        print(f"멈춤 — 등록표에 없는 회차 {args.round}", file=sys.stderr)
        return 2
    restore: Callable[[], None] = lambda: None  # noqa: E731
    if args.modules and not args.app:
        print("멈춤 — --modules 는 손 안 ASGI 판(--app)만 켠다", file=sys.stderr)
        return 2
    if args.app:
        import datetime as real_dt

        import fp_today  # 손 안 ASGI 는 이 프로세스라 서버가 얼린 날을 본다

        without_auto_update()
        _demo_custom_table()
        if args.modules:
            use_modules(Path(args.modules), args.modules_disabled)
        restore = fp_today.freeze(real_dt.date.fromisoformat(str(args.today)))
        fetch = asgi_fetcher(load_app(str(args.app)))
    elif args.base_url:
        fetch = http_fetcher(str(args.base_url))
    else:
        fetch = file_fetcher(Path(args.responses))
    keep = bool(args.keep_values) and fp_service.synthetic_input(Path(args.sim))
    query = {
        key: value
        for key, value in (
            ("source", args.source),
            ("from", args.start),
            ("to", args.end),
            ("today", args.today),
            ("theme", args.theme),
        )
        if value
    }
    try:
        done = capture(registry, fetch, query, keep=keep)
        served = served_header(
            registry,
            done,
            expected_input=fp_service.input_identity(Path(args.sim), Path(args.eq)),
            today=str(args.today),
        )
    except ContractError as exc:
        print(f"멈춤 — 응답이 약속한 꼴이 아니다: {exc}", file=sys.stderr)
        return 1
    finally:
        restore()
    for reason in sorted(done.unavailable.values()):
        print(f"창구 답 없음 — {reason}(그 덩이는 「오른쪽에 없음」 으로 나온다)", file=sys.stderr)
    period = next(
        (
            meta["period"]
            for meta in done.metas.values()
            if isinstance(meta, Mapping) and meta.get("period")
        ),
        None,
    )
    header = {
        "route": "api",
        # 입력 · 오늘은 서버가 응답 meta 에 적은 값으로 확인했다(`served_header`).
        **served,
        **({"period": [int(part) for part in period]} if period else {}),
        "registry": registry.schema,
        "keep_values": keep,
        **({"theme": str(args.theme)} if args.theme else {}),
        # 회차를 고른 판만(보통 회차의 머리는 그대로).
        **({"round": str(args.round)} if args.round else {}),
        "views": sorted(done.metas),
        "unavailable": done.unavailable,
        "unregistered": unregistered_header(registry, done),
    }
    Path(args.out).write_text(
        json.dumps(fp_core.manifest(header, done.blocks), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    loose = header["unregistered"]
    counts = (
        f"덩이 {len(done.blocks)} · 창구 {len(done.metas)} · 답 없음 {len(done.unavailable)} · "
        f"등록표 밖 자료 {len(loose['data'])} · 새 화면 전용 {len(loose['new_only'])} · "
        f"다른 곳이 지킴 {len(loose['covered'])} · 꼴 {len(loose['meta'])}"
    )
    print(f"새 서버 {counts} → {Path(args.out).name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
