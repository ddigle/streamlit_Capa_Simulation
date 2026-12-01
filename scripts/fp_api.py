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
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Awaitable, Callable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass, field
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
def _cell(cell: Any, *, use_text: bool) -> tuple[Any, Any]:
    if isinstance(cell, Mapping):
        value = cell.get("text") if use_text else cell.get("value", cell.get("sort"))
        return value, cell.get("text")
    return cell, None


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
    values: list[list[Any]] = []
    shown: list[list[Any]] = []
    for row in rows:
        cells = [row.get(name) for name in names] if isinstance(row, Mapping) else list(row)
        if len(cells) != len(names):
            raise ContractError(f"{spec.id}: 행 칸 수 {len(cells)} ≠ 열 수 {len(names)}")
        pairs = [
            _cell(cell, use_text=name in text_columns)
            for name, cell in zip(names, cells, strict=True)
        ]
        values.append([value for value, _text in pairs])
        shown.append([text for _value, text in pairs])
    frame = pd.DataFrame(values, columns=names) if values else pd.DataFrame(columns=names)
    display = None
    missing = None
    if spec.normalize.get("display"):
        if all(text is not None for row in shown for text in row):
            display = [labels, *[[str(text) for text in row] for row in shown]]
        else:
            missing = "text-null"  # 서버가 보일 글을 비웠다 — 견주기가 실패로 낸다
    return fp_core.table_block(
        frame,
        key_columns=spec.key_columns,
        display=display,
        display_missing=missing,
        keep_values=keep,
    )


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


@dataclass
class Captured:
    """새 서버 쪽 한 판 — 덩이 · 창구마다 응답 머리(meta) · 답하지 않은 창구와 까닭."""

    blocks: dict[str, fp_core.Block] = field(default_factory=dict)
    metas: dict[str, Any] = field(default_factory=dict)
    unavailable: dict[str, str] = field(default_factory=dict)
    # 응답에 있으나 등록표에 없는 덩이 → 갈래(`data` 자료 · `meta` 화면 꼴 글 · 판 표지).
    unregistered: dict[str, str] = field(default_factory=dict)


# 자료 덩이로 보는 문턱 — 표(rows) · 그림(data 목록)이거나 JSON 이 이만큼 크면 자료다.
DATA_BYTES: Final = 1500


def payload_class(payload: Any) -> str:
    """등록표 밖 덩이의 갈래 — 표 · 그림 · 큰 자료는 `data`, 나머지(제목 · 탭 · 글 표 · 꼴)는
    `meta`."""
    if isinstance(payload, Mapping):
        if isinstance(payload.get("rows"), list) or isinstance(payload.get("data"), list):
            return "data"
    try:
        size = len(json.dumps(payload, ensure_ascii=False, default=str))
    except (TypeError, ValueError):
        return "data"
    return "data" if size > DATA_BYTES else "meta"


def unregistered_header(registry: fp_registry.Registry, done: Captured) -> dict[str, list[str]]:
    """머리 `unregistered` — 등록표 밖 자료 덩이가 조용히 빠지지 않게 갈래별로 적는다(F3).
    `new_only`(지금 앱 짝 없음으로 적은 것)는 따로 가른다."""
    data = sorted(name for name, kind in done.unregistered.items() if kind == "data")
    return {
        "data": [name for name in data if name not in registry.new_only],
        "new_only": [name for name in data if name in registry.new_only],
        "meta": sorted(name for name, kind in done.unregistered.items() if kind == "meta"),
    }


def capture(
    registry: fp_registry.Registry,
    fetch: Fetch,
    query: Mapping[str, str],
    *,
    keep: bool = False,
) -> Captured:
    """새 서버 자리가 찬 덩이. 답하지 않는 창구는 건너뛴다(그 덩이는 없음) — 받은 응답의 꼴이 틀리면
    멈춘다."""
    by_path: dict[str, list[fp_registry.BlockSpec]] = {}
    registered: set[str] = set()
    for spec in registry.blocks():
        if spec.api:
            by_path.setdefault(view_path(registry, spec), []).append(spec)
            registered.add(str(spec.api.get("block") or spec.id))
    done = Captured()
    for path, specs in sorted(by_path.items()):
        try:
            response = fetch(path, query)
        except ViewUnavailable as exc:
            done.unavailable[path] = str(exc)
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
        done.metas[path] = body.get("meta")
        for name, payload in envelope.items():
            if str(name) not in registered:
                done.unregistered[str(name)] = payload_class(payload)
        for spec in specs:
            name = str((spec.api or {}).get("block") or spec.id)
            if name in envelope:
                done.blocks[spec.id] = block_from_payload(spec, envelope[name], keep=keep)
    return done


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
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    import fp_service  # 입력 정체 · 합성 표지 — 지금 앱 쪽과 같은 함수

    args = parse_args(argv)
    registry = fp_registry.load(Path(args.registry) if args.registry else fp_registry.REGISTRY_PATH)
    restore: Callable[[], None] = lambda: None  # noqa: E731
    if args.app:
        import datetime as real_dt

        import fp_today  # 손 안 ASGI 는 이 프로세스라 서버가 얼린 날을 본다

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
        f"꼴 {len(loose['meta'])}"
    )
    print(f"새 서버 {counts} → {Path(args.out).name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
