# Purpose: 지문 대조 등록표(덩이 id · 지금 앱 위치 · 새 서버 자리 · 정규화)를 읽고 꼴을 본다.

"""지문 대조 등록표 — 손으로 쓰는 것은 `fp_registry.json` 하나다(설계 `fingerprint.md` 1-2).

덩이(block)마다 한 줄: 논리 id(바뀌지 않음) · 갈래 · 지금 앱에서 찾는 법(`apptest`) · 만드는 함수
(`producer` — 1단과 잇는 곳, 글) · 새 서버 응답 안 자리(`api`) · 정규화 선언(`normalize`). 덩이 id
꼴은
`<화면>[@<탭>]/<이름>` 이다 — 지문 목록에는 위젯 key 대신 이 id 를 적는다(key 에 데이터 낱말이 섞일
수 있어서 — 설계 4-2).

화면 줄은 `navigation.ALL_SPECS` 와 같아야 한다(시험이 지킨다). 이번 판(웨이브 바닥)은 Static Capa
와
바깥 틀(알림 · 조건 · 메뉴) 몫만 덩이를 채우고, 나머지 화면은 탭 목록만 두고 덩이는 비워 둔다 — 그
화면을
옮기는 웨이브가 채운다.
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

REGISTRY_PATH: Final = Path(__file__).resolve().with_name("fp_registry.json")
SCHEMA: Final = "fp-registry/1"
KINDS: Final = frozenset(
    {"table", "metrics", "text", "items", "alerts", "figure", "file", "csv", "xlsx", "zip", "value"}
)
# 지금 앱(AppTest) 쪽 찾는 법 — `tests/test_fp_screen_capture.py` 가 아는 것만.
APPTEST_SOURCES: Final = frozenset(
    {
        "title",
        "section",
        "alerts",
        "conditions",
        "card",
        "menu",
        "dataframe",
        "figure",
        "download",
        "main_texts",
        "expanders",
        "month_table",
        "heading",
        "dialog",
        "dialog_table",
        "component",
        "vega",
        "widgets",
        "texts",
    }
    # 공정 Capa 상세(구획 머리 `#` 가 없음) — 본문 마크다운 · 지표 · 펼침 안 html · 위젯 이름표.
    | {"markdown", "metrics", "html", "keys"}
    # 고르기 상자 하나의 선택지 글(위젯 key 로 찾음 — 보이는 이름표 `format_func` 를 입힌 글) ·
    # 내려받기 단추 파일 이름(그린 차례).
    | {"options", "downloads"}
    # 글 잎의 ⓘ 풍선 글(보이는 글로 찾음) · 고른 값(위젯 key 마다 이름표 · 보이는 값 · 잠김 —
    # F7) · 라디오 선택지와 곁 글.
    | {"help", "picks", "choices"}
    # Altair 그림 칸의 명세 · 자료 통째(값 덩이 — `fp_core.vega_value`).
    | {"vega_spec"}
    # key 로 찾는 팝오버(닫힌 단추 글 · 안의 표 · 캡션 — Admin 「모듈 상태」).
    | {"popover"}
    # 멈춘 자리 「데이터 Error」 마크 두 칸 글 · 빈 상태 회색 한 줄
    # (`data_error_mark.place_html` — F1).
    | {"mark"}
    # 연결 대기 자리(`sample_data.render_pending_source` — 제목 글 · 제목 풍선 · 점선 자리 글).
    | {"pending"}
)
# 팝오버 덩이가 뜨는 몫.
POPOVER_TAKES: Final = frozenset({"label", "table", "captions"})
# 새 서버 응답 덩이 안에서 React 가 그리는 자리를 지금 앱 덩이 꼴로 바꾸는 칸
# (`fp_api.shape_payload`).
API_SHAPES: Final = frozenset(
    {"view", "path", "block", "columns", "pick", "item_field", "records", "filter", "drop"}
    | {"figure_long", "join", "text", "query"}
    # 고른 칸 글 목록(`fields`) · 고른 값 줄(`picks` — F7) · 다른 덩이에서 읽는 열 글
    # (`column_texts` — React 가 그 열을 다른 덩이 글로 그리는 편집 표).
    | {"fields", "picks", "column_texts"}
    # Vega-Lite 그림 덩이(`spec` · `datasets`)를 지금 앱 그림 칸과 같은 견줄 값으로(`vega_value`).
    | {"vega_spec"}
    # 그 덩이가 없을 때 같은 자리 · 같은 꼴 표지를 싣는 다른 덩이(멈춘 회차의 화면 마크 — 지금 앱
    # 쪽은 같은 마크를 같은 찾는 법으로 뜬다).
    | {"or_block"}
    # React 가 다른 덩이의 칸이 찼을 때 이 덩이 대신 다른 꼴을 그리면 덩이 없음(`absent_when`) ·
    # 같은 자리에 이어 그리는 다른 덩이 글(`append`) — 빈 설비 DB 회차(12차 e01).
    | {"absent_when", "append"}
    # `records` 열 가운데 React 편집 표가 칸 갈래를 자료 밖 화면 코드에 박아 둔 열(열 이름 →
    # 갈래) — 빈 표에서도 값으로 짐작하지 않고 그 갈래로 머리 꼴을 짓는다(가용설비 Cut-off
    # 「Cutoff일수」 · CutoffDialog cutoffColumns 의 fixed).
    | {"record_kinds"}
)
# 컴포넌트 자료에서 뜨는 몫 — 그리드 껍데기 본문(`body`) · feed 의 편집 범위 글(`scope`).
COMPONENT_PARTS: Final = frozenset({"body", "scope"})
SECTION_PARTS: Final = frozenset({"heading", "metrics", "table", "empty"})
ALERT_SCOPES: Final = frozenset({"page", "shell"})
STATES: Final = frozenset({"first"})
# 덩이가 업무 「오늘」 에 기대나 — 새 서버 자리(`api`)가 찬 덩이는 꼭 밝힌다(`contract.today`).
TODAY_KINDS: Final = frozenset({"free", "depends"})


@dataclass(frozen=True)
class BlockSpec:
    """등록표의 덩이 한 줄."""

    id: str
    kind: str
    screen: str
    owner: str
    state: str
    apptest: Mapping[str, Any]
    producer: str
    api: Mapping[str, Any] | None
    normalize: Mapping[str, Any] = field(default_factory=dict)
    tab: str | None = None
    today: str | None = None

    @property
    def key_columns(self) -> tuple[str, ...]:
        return tuple(str(name) for name in self.normalize.get("key_columns", ()))


@dataclass(frozen=True)
class ScreenSpec:
    """화면 한 줄 — 탭 목록(`stateful_tabs` 의 키와 이름표들)과 그 화면 덩이."""

    id: str
    path: str
    title: str
    tabs: tuple[tuple[str, tuple[str, ...]], ...]
    blocks: tuple[BlockSpec, ...]
    # 지금 앱을 그리기 전에 세션에 넣을 값(예: 「샘플 데이터」 끔 — 자리 상자 화면은 끈 모습과
    # 견준다).
    session: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RoundSpec:
    """지문 회차 하나(등록표 `rounds`) — 그 회차에만 쓰는 지금 앱 세션 값(모든 화면에 — 예: 「샘플
    데이터」 끔), 두 쪽 모두 서고 비지 않아야 하는 덩이(`require` — 회차의 뜻을 세우는 덩이), 두 쪽
    모두 서지 않아야 하는 덩이(`absent` — 「서지 않음」 표기: 섰으면 실패). 지문 머리 `round` 에
    이름이 실리고 견주기가 이 둘을 본다."""

    id: str
    about: str
    session: Mapping[str, Any] = field(default_factory=dict)
    require: tuple[str, ...] = ()
    absent: tuple[str, ...] = ()


@dataclass(frozen=True)
class Registry:
    schema: str
    screens: tuple[ScreenSpec, ...]
    contract: Mapping[str, Any]
    calc: Mapping[str, Any]
    # 새 서버 응답에만 있는 자료 덩이(지금 앱 짝 없음 — 새 화면 전용) → 까닭. `fp_api` 머리
    # `unregistered` 가 이것을 「등록표 밖 자료」 와 가른다.
    new_only: Mapping[str, str] = field(default_factory=dict)
    # 지금 앱 짝은 있으나 이 덩이 통째로는 뜨지 않는 자료 덩이 → 지키는 곳(그 안 자료를 맞대는 다른
    # 등록 덩이 · 서버 시험). 머리 `unregistered` 가 「등록표 밖 자료」 와 따로 적는다.
    covered: Mapping[str, str] = field(default_factory=dict)
    # 새 서버 응답에 있으나 견줄 업무 값이 없는 화면 꼴 덩이(제목 · 탭 · 단추 글 · 틀 치수 ·
    # 고정 글) → 까닭. 머리 `unregistered` 의 「꼴」 은 이 목록에 적은 것만이고, 등록표에도 여기에도
    # 없는 덩이는 크기와 상관없이 「등록표 밖 자료」 로 센다(F1 — 크기 문턱이 작은 업무 값 덩이를
    # 꼴로 숨겼다).
    form: Mapping[str, str] = field(default_factory=dict)
    # 지문 회차(빈 설비 DB 등) — 이름 → 회차(`RoundSpec`).
    rounds: Mapping[str, RoundSpec] = field(default_factory=dict)

    def screen(self, screen_id: str) -> ScreenSpec:
        for screen in self.screens:
            if screen.id == screen_id:
                return screen
        raise KeyError(screen_id)

    def blocks(self) -> Iterator[BlockSpec]:
        for screen in self.screens:
            yield from screen.blocks

    def block(self, block_id: str) -> BlockSpec:
        for block in self.blocks():
            if block.id == block_id:
                return block
        raise KeyError(block_id)

    def api_block_ids(self) -> list[str]:
        """새 서버 자리(`api`)가 찬 덩이 — 옮긴 화면의 덩이만 견줄 때 쓴다."""
        return [block.id for block in self.blocks() if block.api]


def _block(raw: Mapping[str, Any], screen: str) -> BlockSpec:
    return BlockSpec(
        id=str(raw["id"]),
        kind=str(raw["kind"]),
        screen=screen,
        owner=str(raw.get("owner", "screen")),
        state=str(raw.get("state", "first")),
        apptest=dict(raw.get("apptest") or {}),
        producer=str(raw.get("producer", "")),
        api=dict(raw["api"]) if raw.get("api") else None,
        normalize=dict(raw.get("normalize") or {}),
        tab=str(raw["tab"]) if raw.get("tab") else None,
        today=str(raw["today"]) if raw.get("today") else None,
    )


def parse(data: Mapping[str, Any]) -> Registry:
    screens = tuple(
        ScreenSpec(
            id=str(item["id"]),
            path=str(item["path"]),
            title=str(item["title"]),
            tabs=tuple(
                (str(tab["key"]), tuple(str(label) for label in tab["labels"]))
                for tab in item.get("tabs", ())
            ),
            blocks=tuple(_block(block, str(item["id"])) for block in item.get("blocks", ())),
            session=dict(item.get("session") or {}),
        )
        for item in data["screens"]
    )
    return Registry(
        schema=str(data.get("schema")),
        screens=screens,
        contract=dict(data.get("contract") or {}),
        calc=dict(data.get("calc") or {}),
        new_only={str(key): str(value) for key, value in (data.get("new_only") or {}).items()},
        covered={str(key): str(value) for key, value in (data.get("covered") or {}).items()},
        form={str(key): str(value) for key, value in (data.get("form") or {}).items()},
        rounds={
            str(name): RoundSpec(
                id=str(name),
                about=str(item.get("about", "")),
                session=dict(item.get("session") or {}),
                require=tuple(str(block) for block in item.get("require") or ()),
                absent=tuple(str(block) for block in item.get("absent") or ()),
            )
            for name, item in (data.get("rounds") or {}).items()
        },
    )


def load(path: Path = REGISTRY_PATH) -> Registry:
    return parse(json.loads(path.read_text(encoding="utf-8")))


def problems(registry: Registry) -> list[str]:
    """등록표 꼴 어긋남 — 빈 목록이면 통과."""
    found: list[str] = []
    if registry.schema != SCHEMA:
        found.append(f"schema 다름 — 바라는 값 {SCHEMA}, 받은 값 {registry.schema}")
    seen: set[str] = set()
    screen_ids = [screen.id for screen in registry.screens]
    if len(screen_ids) != len(set(screen_ids)):
        found.append("화면 id 가 겹친다")
    for screen in registry.screens:
        labels = {label for _key, group in screen.tabs for label in group}
        for block in screen.blocks:
            where = f"{screen.id} · {block.id}"
            if block.id in seen:
                found.append(f"{where}: 덩이 id 가 겹친다")
            seen.add(block.id)
            prefix = block.id.split("/", 1)[0].split("@", 1)[0]
            if prefix != screen.id:
                found.append(f"{where}: 덩이 id 머리가 화면 id 와 다르다")
            if block.kind not in KINDS:
                found.append(f"{where}: 모르는 갈래 {block.kind}")
            if block.state not in STATES:
                found.append(f"{where}: 모르는 상태 {block.state}(이번 판은 첫 화면만)")
            if block.owner not in ("screen", "shell"):
                found.append(f"{where}: owner 는 screen · shell 가운데 하나")
            if block.tab is not None and block.tab not in labels:
                found.append(f"{where}: 탭 {block.tab} 이 그 화면 탭 목록에 없다")
            found.extend(f"{where}: {text}" for text in _apptest_problems(block))
            if block.api is not None and not (block.api.get("view") or block.api.get("path")):
                found.append(f"{where}: api 자리에 view · path 가 없다")
            if block.api is not None and set(block.api) - API_SHAPES:
                found.append(f"{where}: 모르는 api 칸 {sorted(set(block.api) - API_SHAPES)}")
            if block.api is not None and "record_kinds" in block.api:
                found.extend(f"{where}: {text}" for text in _record_kind_problems(block.api))
            if block.api is not None and block.today not in TODAY_KINDS:
                found.append(
                    f"{where}: 새 서버 자리가 찬 덩이는 today({' · '.join(sorted(TODAY_KINDS))})를"
                    " 밝힌다 — 서버가 오늘을 얼리지 않는 동안 견줄 수 있나"
                )
    found.extend(_round_problems(registry, seen))
    return found


def _record_kind_problems(api: Mapping[str, Any]) -> list[str]:
    """`record_kinds` 는 `records` 와 함께만, 그 열 이름만, 갈래는 비지 않은 글이다."""
    kinds = api.get("record_kinds")
    if not isinstance(kinds, Mapping) or not kinds:
        return ["record_kinds 는 열 이름 → 칸 갈래 객체여야 한다"]
    if "records" not in api:
        return ["record_kinds 는 records 와 함께만 쓴다"]
    out: list[str] = []
    unknown = sorted(set(kinds) - {str(name) for name in api["records"]})
    if unknown:
        out.append(f"record_kinds 에 records 밖 열 {unknown[:4]}")
    if not all(isinstance(kind, str) and kind for kind in kinds.values()):
        out.append("record_kinds 갈래는 비지 않은 글이어야 한다")
    return out


def _round_problems(registry: Registry, block_ids: set[str]) -> list[str]:
    """회차 꼴 — 세션 칸 이름은 글, `require` · `absent` 는 등록한 덩이 id 이고 서로 겹치지
    않는다."""
    found: list[str] = []
    for name, spec in registry.rounds.items():
        where = f"회차 {name}"
        if not spec.about:
            found.append(f"{where}: about(무엇을 보는 회차인가)이 없다")
        if not all(isinstance(key, str) for key in spec.session):
            found.append(f"{where}: session 은 세션 칸 이름 → 값 객체여야 한다")
        for kind, ids in (("require", spec.require), ("absent", spec.absent)):
            unknown = sorted(set(ids) - block_ids)
            if unknown:
                found.append(f"{where}: {kind} 에 등록표에 없는 덩이 {unknown[:4]}")
            if len(set(ids)) != len(ids):
                found.append(f"{where}: {kind} 에 겹친 덩이가 있다")
        both = sorted(set(spec.require) & set(spec.absent))
        if both:
            found.append(f"{where}: require · absent 에 함께 든 덩이 {both[:4]}")
    return found


def _apptest_problems(block: BlockSpec) -> list[str]:
    source = block.apptest.get("source")
    if source not in APPTEST_SOURCES:
        return [f"모르는 apptest source {source}"]
    if source == "section":
        out = []
        if block.apptest.get("part") not in SECTION_PARTS:
            out.append(f"section part 는 {sorted(SECTION_PARTS)} 가운데 하나")
        if not isinstance(block.apptest.get("index"), int) or not isinstance(
            block.apptest.get("count"), int
        ):
            out.append("section 은 index · count(그 화면 구획 수) 정수가 있어야 한다")
        return out
    if source == "alerts" and block.apptest.get("scope") not in ALERT_SCOPES:
        return ["alerts scope 는 page · shell 가운데 하나"]
    if source in ("dialog", "dialog_table") and not block.apptest.get("heading"):
        return ["팝업 덩이에 heading(구획 제목 글)이 없다"]
    if source in ("dialog", "dialog_table") and not isinstance(block.apptest.get("session"), dict):
        return ["팝업 덩이에 session(열림 칸)이 없다"]
    if source == "card" and not block.apptest.get("label"):
        return ["card 는 label(카드 이름)이 있어야 한다"]
    session = block.apptest.get("session")
    if session is not None and not (
        isinstance(session, Mapping) and all(isinstance(key, str) for key in session)
    ):
        return ["session 은 세션 칸 이름 → 값 객체여야 한다(그 값으로 화면을 다시 그려 뜬다)"]
    kept = block.apptest.get("kept")
    if kept is not None and not (
        isinstance(kept, list) and kept and all(name in (session or {}) for name in kept)
    ):
        return ["kept 는 session 칸 이름 목록이어야 한다(앱이 돈 뒤에도 그 값이어야 덩이가 선다)"]
    # component — 기준 정보는 name · part(그리드 껍데기 본문 · 편집 범위), 생산 계획은 name ·
    # key(마운트 key), 시나리오 관리는 name · columns(행 칸 이름 목록), Space 현황은 key 만.
    if source == "component" and block.apptest.get("items") and not block.apptest.get("name"):
        return ["component items(목록 칸)는 name(부품 이름)이 있어야 한다"]
    if source == "component" and not (
        block.apptest.get("key")
        or (
            block.apptest.get("name")
            and (
                block.apptest.get("part") in COMPONENT_PARTS
                or isinstance(block.apptest.get("columns"), list)
            )
        )
    ):
        return [
            "component 는 key, 또는 name 과 "
            f"part({sorted(COMPONENT_PARTS)}) · columns 가 있어야 한다"
        ]
    if source == "widgets" and not (block.apptest.get("keys") or block.apptest.get("expander")):
        return ["widgets 는 keys(위젯 key 목록) 또는 expander(카드 이름)가 있어야 한다"]
    if source == "texts" and not block.apptest.get("contains"):
        return ["texts 는 contains(찾을 글 조각)가 있어야 한다"]
    if source == "options" and not block.apptest.get("key"):
        return ["options 는 key(고르기 상자 위젯 key)가 있어야 한다"]
    if source == "help" and not block.apptest.get("of"):
        return ["help 는 of(풍선이 달린 글 잎의 보이는 글)가 있어야 한다"]
    if source == "picks" and not isinstance(block.apptest.get("keys"), list):
        return ["picks 는 keys(위젯 key 목록)가 있어야 한다"]
    if source == "choices" and not block.apptest.get("key"):
        return ["choices 는 key(라디오 위젯 key)가 있어야 한다"]
    if source == "popover" and not (
        block.apptest.get("key") and block.apptest.get("take") in POPOVER_TAKES
    ):
        return [f"popover 는 key(팝오버 key)와 take({sorted(POPOVER_TAKES)})가 있어야 한다"]
    if source == "menu" and not isinstance(block.apptest.get("skip_boxes") or [], list):
        return ["menu skip_boxes 는 상자 key 목록이어야 한다"]
    if block.api is not None and "picks" in block.api and block.kind != "items":
        return ["api picks 는 items 덩이에만 쓴다"]
    return []
