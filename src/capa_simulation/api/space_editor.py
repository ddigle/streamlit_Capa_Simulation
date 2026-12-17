# Purpose: Space 편집기 섬(editor.js 통째로 얹기)의 창구 — 지금 앱과 같은 등록 글 · data 를 짓는다.

"""Space 편집기 섬 창구(11-19 D5 방향 「통째로 얹기」 — 시험 빌드).

새 화면은 지금 부품(`components/space_layout_editor` 의 `editor.js` · html · css)을 **다시
짓지 않고** 그대로 얹는다. 이 모듈이 내는 것은 둘이다.

- **등록 글**(`editor_assets`) — Streamlit 이 부품을 등록할 때 넘기는 html · css · js 와 같은 글
  (날짜 칸 조각 · 떠나기 신호 조각 · 레이아웃 인쇄 맞추는 셈을 잇는 차례 그대로 — 모듈이 합친 js
  상수 `_EDITOR_JS`).
- **data**(`floor_view` · `fab_view` · `floor_editor` · `fab_editor`) — 지금 화면이 회차마다 부품에
  넘기는 dict 와 같은 꼴. 재료는 화면 파일(`app_pages/space_status.py`)이 부르는 같은 함수(집계 ·
  경계 날짜 · 범례 · 요약 · 호기 정보 창 · 도면 요소)로 짓고, 마지막 dict 는 **진입 함수 자체**
  (`render_space_layout_viewer` 등)를 부품 대역으로 불러 받는다(`_captured`) — `_clean_*` ·
  팔레트 · 새 칸이 진입 함수를 따라온다. 화면 파일의 짜맞춤(층 행 가르기 · 요약 글 · epoch)만
  여기 옮겨 적었고, 같은 합성 DB · 같은 기준일로 지금 화면이 넘긴 data 와 통째로 같은지는 시험이
  견준다(`tests/test_web_space_editor.py`).

설비 시나리오는 요청이 실은 쌍(머리 `X-Capa-Eq` — 없으면 새 세션 기본값)이다. 색 기준 「필요
단축」 을 그리는 요청(배치 편집 중이 아님)은 기준일이 오늘로 고정이고, 층 표시 · 배지 · 범례 · 층
칸과 FAB 블록 셋째 줄을 `api.space_layer` 가 짓는다. 배치 편집 · 적용 요청에서는 그 보기가 쉬고
편집기는 공정구분 기본 색이다(화면 `effective_choice`). 새 화면만 세우는 「설비 상태」 · 「효율
차이」 도 같은 꼴로 오늘 고정 · 편집 중 쉼이고 재료는 `api.space_live` 가 짓는다.

**시험 빌드의 가정**(반환 assumptions 와 같음): 공정 필터 없음, 샘플 fleet 화면 없음 — 설비
저장본에 호기가 없으면 지금 화면 「샘플 데이터」 끈 모습(`api.space_no_fleet` — 빈 fleet · 층 배치
편집 잠금 · FAB 만 편집 · 저장)이다. 적용(`POST …/apply`)은 지금 검증(`parse_editor_apply` ·
`parse_fab_editor_apply`)을 돌려 서버 편집본(`api.space_draft`)에 얹고 DB 에는 「배치 저장」 만
쓴다.

**Streamlit 몫.** 재료 함수들이 `st.cache_data` · 세션 조각 때문에 Streamlit 을 import 하므로
(계산 입구 `calc_entry` 머리말과 같은 사정) 무거운 import 는 함수 안에 둔다. 부품 대역 바꿔치기는
잠금 하나 안에서만 하고 끝나면 되돌린다 — 새 서버 프로세스에는 Streamlit 회차가 없어 그 사이 진짜
부품을 부를 자리가 없다.
"""

from __future__ import annotations

import hashlib
import importlib
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final, Literal

from capa_simulation.api.page_keys import page_constant

if TYPE_CHECKING:
    import pandas as pd
    from starlette.requests import Request
    from starlette.responses import JSONResponse, Response
    from starlette.routing import Route

    from capa_simulation.api.space_draft import SpaceDraft
    from capa_simulation.components.space_layout import ColorChoice
    from capa_simulation.equipment_scenario_activation import EquipmentSession
    from capa_simulation.persistence.equipment_repository import EquipmentSnapshot
    from capa_simulation.services.floor_layout_profile import FloorKey
    from capa_simulation.services.floor_state import FloorStates

# 층 주소 낱말(`?floor=C1-2F` — 지금 화면 `floor_param` 꼴).
_FLOOR_WORD: Final = re.compile(r"^C\d-\d+F$")
_DAY: Final = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# 부품 대역 바꿔치기 잠금 — 진입 함수 넷이 모두 같은 모듈 전역 `_EDITOR` 를 부른다.
_CAPTURE_LOCK: Final = threading.Lock()
# 처리기 안에서 들이는 무거운 모듈. 갓 띄운 프로세스의 첫 요청들(화면은 등록 글 · 도면 data 를
# 한꺼번에 묻는다)이 여러 일꾼 스레드에서 같은 모듈을 처음 동시에 들이면, 스레드 사이 순환 import
# 에서 반쯤 들인 모듈(pandas · streamlit)을 받아 넘어진다(AttributeError — 재확인에서 재현).
# 처리기는 먼저 `_warm_imports` 로 한 번은 잠금 하나 안에서 모두 들인다. 시험이 이 목록이 함수 안
# import 를 다 덮는지 본다(이 파일 · 화면 창구 `space_status` · 편집본 `space_draft` · 필요 단축
# 보기 `space_layer` · 설비 상태 · 효율 차이 보기 `space_live` 다섯 모두).
_LAZY_MODULES: Final = (
    "pandas",
    "capa_simulation.alerts",
    "capa_simulation.api.alert_capture",
    "capa_simulation.api.app",
    "capa_simulation.api.available_equipment_view",
    "capa_simulation.api.calc_entry",
    "capa_simulation.api.calculation_result_view",
    "capa_simulation.api.equipment_drafts",
    "capa_simulation.api.equipment_scenario_tools",
    "capa_simulation.api.equipment_scenarios",
    "capa_simulation.api.manual_values",
    "capa_simulation.api.pair_move",
    "capa_simulation.api.pending_view",
    "capa_simulation.api.react_words",
    "capa_simulation.api.shell_status",
    "capa_simulation.api.shortening_view",
    "capa_simulation.api.space_draft",
    "capa_simulation.api.space_editor",
    "capa_simulation.api.space_layer",
    "capa_simulation.api.space_no_fleet",
    "capa_simulation.api.space_status",
    "capa_simulation.api.table_csv",
    "capa_simulation.api.write_gate",
    "capa_simulation.auth.grades",
    "capa_simulation.auth.request_context",
    "capa_simulation.components.app_header",
    "capa_simulation.components.data_error_mark",
    "capa_simulation.components.date_panel",
    "capa_simulation.components.equipment_data_workspace",
    "capa_simulation.components.equipment_scenario_management",
    "capa_simulation.components.equipment_save_fields",
    "capa_simulation.components.equipment_scenario_status",
    "capa_simulation.components.grid_shared",
    "capa_simulation.components.literal_markdown",
    "capa_simulation.components.process_field",
    "capa_simulation.components.required_shortening_panel",
    "capa_simulation.components.sample_data",
    "capa_simulation.components.saved_note",
    "capa_simulation.components.shortening_basis_switch",
    "capa_simulation.components.shortening_board",
    "capa_simulation.components.shortening_source",
    "capa_simulation.components.space_floor_layout",
    "capa_simulation.components.space_floor_list",
    "capa_simulation.components.space_layout",
    "capa_simulation.components.space_layout_editor",
    "capa_simulation.components.space_shortening_view",
    "capa_simulation.components.target_level_field",
    "capa_simulation.design.theme",
    "capa_simulation.equipment_scenario_activation",
    "capa_simulation.page_bootstrap",
    "capa_simulation.persistence._sql_helpers",
    "capa_simulation.persistence.equipment_cache",
    "capa_simulation.persistence.equipment_repository",
    "capa_simulation.services.equipment_bulk_delete",
    "capa_simulation.services.equipment_contract",
    "capa_simulation.services.equipment_grid",
    "capa_simulation.services.equipment_schedule_rebase",
    "capa_simulation.services.equipment_units",
    "capa_simulation.services.equipment_validation",
    "capa_simulation.services.fab_layout",
    "capa_simulation.services.floor_layout_mark",
    "capa_simulation.services.floor_layout_profile",
    "capa_simulation.services.floor_layout_stack",
    "capa_simulation.services.floor_state",
    "capa_simulation.services.korean_particle",
    "capa_simulation.services.layout_overlay",
    "capa_simulation.services.month_columns",
    "capa_simulation.services.required_shortening",
    "capa_simulation.services.schedule_confirmation",
    "capa_simulation.services.shortening_filter_profile",
    "capa_simulation.services.simulation_cache",
    "capa_simulation.services.space_color_basis",
    "capa_simulation.services.space_layout_edit",
    "capa_simulation.services.space_sheet_edit",
    "capa_simulation.services.space_shortening_layer",
    "capa_simulation.services.space_unit_sheet",
    "capa_simulation.services.space_unit_state",
    "capa_simulation.services.static_qual_schedule",
    "capa_simulation.settings",
    "capa_simulation.api.read_gate",
    "capa_simulation.api.space_live",
    "capa_simulation.design.tokens",
    "capa_simulation.services.space_live_layer",
    "capa_simulation.services.space_virtual_source",
)
_IMPORT_LOCK: Final = threading.Lock()
_warmed = threading.Event()


def _warm_imports() -> None:
    """처리기 안 무거운 모듈을 한 번은 잠금 안에서 모두 들인다(그 뒤에는 바로 돌아간다)."""
    if _warmed.is_set():
        return
    with _IMPORT_LOCK:
        if _warmed.is_set():
            return
        for name in _LAZY_MODULES:
            importlib.import_module(name)
        _warmed.set()


# 지금 화면의 부품 열쇠(`app_pages/space_status.py` — FAB 뷰어 · FAB 편집기 · 층 뷰어 · 층 편집기).
# 열쇠는 화면 파일이 주인이다 — 그 값을 읽는다(같은 키를 여기 다시 적지 않는다).
FAB_VIEWER_KEY: Final = page_constant("space_status.py", "FAB_VIEWER_KEY")
FAB_EDITOR_KEY: Final = page_constant("space_status.py", "FAB_EDITOR_KEY")
# 지금 화면 도면 상자의 「공식과 견주기」 · 「반입 일정」 토글 글(`app_pages/space_status.py` —
# 화면 파일은 import 하면 화면을 그려 옮겨 적는다. 시험이 화면 토글의 이름 · 풍선 · 잠김과
# 견준다).
COMPARE_LABEL: Final = "공식과 견주기"
COMPARE_HELP: Final = (
    "옮긴 호기의 공식 자리를 점선으로 그립니다 — 같은 층 안에서 옮겼으면 가는 선으로 잇고, 다른 "
    "층으로 보냈거나 다른 층에서 왔으면 꼬리표를 답니다. FAB 전체에서는 층 목록에 「공식과 다름」 "
    "칸과 층 블록 풍선 한 줄이 섭니다. 도면 요소·Main 설비명 위치 차이는 가정 배치 알림(알림창 · "
    "Alarm)의 수로만 봅니다."
)
ARRIVAL_LABEL: Final = "반입 일정"
ARRIVAL_HELP: Final = "층 도면의 반입 전 호기에 반입 일정을 씁니다."
ARRIVAL_EDIT_LOCK: Final = "배치 편집 중에는 쓰지 않습니다."
ARRIVAL_FAB_LOCK: Final = "층 도면에서 씁니다."
# 「배치 편집」 토글(층 · FAB 이 따로 — 화면 `EDIT_MODE_KEY` · `FAB_EDIT_MODE_KEY`).
EDIT_LABEL: Final = "배치 편집"
LAYER_REST_HELP: Final = (
    "색 기준이 「필요 단축」 이면 편집하는 동안 그 보기를 쉬고, 편집을 끄면 다시 보입니다."
)
FLOOR_EDIT_HELP: Final = (
    "호기·반입구·문·영역을 끌어 놓아 자리와 크기를 고칩니다. 적용한 변경은 "
    "저장하기 전까지 이 세션에만 있습니다. " + LAYER_REST_HELP
)
FAB_EDIT_HELP: Final = (
    "층 블록·영역·글자를 끌어 놓아 자리·크기를 고치고, 층 블록의 "
    "연결 층과 색을 고릅니다. 적용한 변경은 저장하기 전까지 이 세션에만 "
    "있습니다. " + LAYER_REST_HELP
)
FLOOR_JUMP_LABEL: Final = "층 바로 가기"
# React 판 주인이 섬(editor.js)에 넘기는 켬 깃발 — 섬 data `reactFlags`
# (개편 1차 views-35 · 36 · 38). 창구 `/space/editor/flags` 가 내고 React 판 섬
# 덮개(frontend/src/space/bridge.ts `loadEditorModule`)가 섬 data 에 얹는다. 지금 앱
# (Streamlit 부품)은 이 칸을 넘기지 않아 섬이 지금 꼴 그대로다. 보기 · 편집 응답의
# 부품 data(지금 앱 부품 data 와 통째로 견주는 값 · 지문 덩이 `space_status/fab.viewer`)
# 에는 싣지 않는다.
# evenGap = 끄는 호기가 이웃 둘 사이와 같은 간격에 붙음 · 간격 수치,
# selectPane = 층 배치 편집 왼쪽 칸 「선택 창」, distance = 층 보기 · 배치
# 편집에서 Alt 누른 동안 · 「↔ 거리」 단추로 두 호기 사이 거리, saveRow = 「적용」 ·
# 「처음 상태로」(이름 「편집 취소」) · 「배치 편집」 켜기를 화면 저장 줄이 쥠,
# hostLock = 「화면 고정」 이 섬 칸을 품은 스크롤 칸(React 판 화면 칸)을 굴리고
# 막음(지금 앱 본문 칸 `stMain` 대신), words = 「실행 취소」 를 「되돌리기」 로(낱말 표 N-1).
# saveRow 는 이 창구 답이 정하지 않는다 — 저장 줄이 있는 주인(Space 현황 화면)의 섬에는
# 창구 답과 상관없이(못 받았거나 saveRow 를 빼고 줘도) 섬 덮개가 얹고(bridge.ts
# `withSaveRow`), 저장 줄이 없는 주인의 섬에서는 걷는다(`withoutSaveRow`). 여기 값은 다른
# 깃발과 짝을 맞춘 기본이다.
ISLAND_FLAGS: Final = {
    "evenGap": True,
    "selectPane": True,
    "distance": True,
    "saveRow": True,
    "hostLock": True,
    "words": True,
}


class SpaceRequestError(Exception):
    """요청을 받을 수 없다 — 창구가 그대로 상태 코드 · 짧은 글로 낸다."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 등록 글
def editor_assets() -> dict[str, str]:
    """부품 등록 글(html · css · js) — `space_layout_editor` 가 부품 등록
    (`st.components.v2.component`)에 넘기는 것과 같은 차례로 잇는다. `digest` 는 세 글의 지문
    (브라우저 모듈 캐시 열쇠)."""
    from capa_simulation.components import space_layout_editor as sle
    from capa_simulation.components.date_panel import DATE_PANEL_CSS, DATE_PANEL_HTML

    folder: Path = sle._ASSETS
    html = (
        (folder / "editor.html")
        .read_text(encoding="utf-8")
        .replace(sle.DATE_PANEL_SLOT, DATE_PANEL_HTML)
    )
    css = DATE_PANEL_CSS + (folder / "editor.css").read_text(encoding="utf-8")
    # 모듈이 합친 js 상수 그대로(떠나기 조각 · 날짜 칸 · 인쇄 맞추는 셈 `print_fit.js` · 편집기).
    js = sle._EDITOR_JS
    digest = hashlib.sha256("\0".join((html, css, js)).encode("utf-8")).hexdigest()[:16]
    return {"html": html, "css": css, "js": js, "digest": digest}


def module_path(digest: str) -> str:
    """등록 js 를 내는 같은 출처 주소(`/api/v1` 아래) — 지문이 주소에 들어 판이 바뀌면 주소도
    바뀐다.

    Streamlit 은 등록 js 를 Blob 주소 모듈로 부르지만, 새 화면은 같은 출처 파일로 부른다 — 화면
    묶음 머리 권고(`Content-Security-Policy: default-src 'self'` — 창구 설계 12장)에서 `blob:` 은
    'self' 가 아니라 `import()` 가 막힌다."""
    return f"/space/editor/module/{digest}.js"


# --------------------------------------------------------------------------- 부품 대역
@dataclass(frozen=True)
class EditorCall:
    """진입 함수 한 번이 부품에 넘긴 것 — 열쇠 · data · 콜백을 단 이벤트 이름."""

    key: str
    data: dict[str, Any]
    events: tuple[str, ...]

    def payload(self) -> dict[str, Any]:
        return {"key": self.key, "data": self.data, "events": list(self.events)}


def _captured(render: Callable[..., Any], **kwargs: Any) -> EditorCall:
    """진입 함수를 부품 대역으로 불러 넘긴 key · data 를 받는다(잠금 안 — 끝나면 진짜 부품으로
    되돌린다).

    이벤트 이름은 `on_<이름>_change` 콜백에서 떼어 낸다(지금 화면이 받는 출력 — `navigate` ·
    `find` · `pick` · `apply` · `sheetCheck` · `asOf` · `focusHidden` · `printNote`)."""
    from capa_simulation.components import space_layout_editor as sle

    seen: list[EditorCall] = []

    def stand_in(**call: Any) -> None:
        events = tuple(
            sorted(
                name.removeprefix("on_").removesuffix("_change")
                for name in call
                if name.startswith("on_") and name.endswith("_change")
            )
        )
        seen.append(EditorCall(key=str(call["key"]), data=dict(call["data"]), events=events))

    with _CAPTURE_LOCK:
        module_globals = vars(sle)
        real = module_globals["_EDITOR"]
        module_globals["_EDITOR"] = stand_in
        try:
            render(**kwargs)
        finally:
            module_globals["_EDITOR"] = real
    if not seen:
        raise RuntimeError("진입 함수가 부품을 부르지 않았습니다.")
    return seen[-1]


def _ignore(*_args: object, **_kwargs: object) -> None:
    """콜백 자리 — 섬에서는 이벤트가 창구 요청으로 바뀌어 콜백을 부르지 않는다."""


# --------------------------------------------------------------------------- 입력 정리
def parse_floor(word: str | None) -> FloorKey:
    """주소 낱말 `C1-2F` → (동, 층). FAB 의 층이 아니면 거절."""
    from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_from_param

    if not isinstance(word, str) or not _FLOOR_WORD.match(word):
        raise SpaceRequestError(422, "bad_floor", "층 낱말이 아닙니다(예: C1-2F).")
    key = floor_from_param(word)
    if key is None or key not in FLOOR_KEYS:
        raise SpaceRequestError(404, "no_floor", "FAB 에 없는 층입니다.")
    return key


def parse_day(word: str | None, *, name: str) -> date | None:
    """`YYYY-MM-DD` 또는 빈 값(None)."""
    from capa_simulation.services.korean_particle import with_topic_particle

    if word is None or word == "":
        return None
    if not _DAY.match(word):
        raise SpaceRequestError(
            422, f"bad_{name}", f"{with_topic_particle(name)} YYYY-MM-DD 입니다."
        )
    try:
        return date.fromisoformat(word)
    except ValueError as error:
        raise SpaceRequestError(422, f"bad_{name}", f"없는 날입니다: {word}") from error


# --------------------------------------------------------------------------- 세션 없는 설비 세션
def open_session(database: str, *, advance: bool = True) -> EquipmentSession:
    """요청이 실은 설비 시나리오 쌍(질의 `eq` — `equipment_scenarios.EquipmentPairGate`)의 설비
    세션. 쌍이 없으면 새 세션 기본값(최신 공식 발행 → 공식으로 볼 시나리오 최신 —
    `resolve_equipment_session` 의 선택 없는 갈래와 같은 쌍)이다. 세션 칸을 읽지도 쓰지도 않는다.

    옛 배포 흔적이 공식과도 합쳐지지 않으면 공용 `equipment_scenarios.open_session` 이 공통만 읽어
    **일정 없이** 연다(`unmerged` — 배치 편집 · 견주기 잠금은 그 세션 표지가 맡는다)."""
    from capa_simulation.api import equipment_scenarios

    return equipment_scenarios.open_session(
        database, equipment_scenarios.requested_pair(), advance=advance
    )


def _official_session(database: str) -> EquipmentSession:
    """요청 쌍을 보지 않은 설비 세션 — 새 세션 기본값(최신 공식 발행 → 공식으로 볼 시나리오
    최신)."""
    from capa_simulation.api import equipment_scenarios

    return equipment_scenarios.open_session(database, None)


# --------------------------------------------------------------------------- 화면 문맥
@dataclass
class SpaceContext:
    """한 요청의 Space 화면 재료 — 지금 화면 머리(`space_status.py` 의 읽기 · 기준일 · 색 기준 ·
    층 행 가르기)와 같은 값."""

    database: str
    session: EquipmentSession
    snapshot: EquipmentSnapshot
    equipment: pd.DataFrame
    downtime: pd.DataFrame
    floor_canvases: Mapping[FloorKey, tuple[float, float]]
    floor_states: FloorStates
    today: date
    as_of: date
    as_of_bounds: tuple[date, date]
    choice: ColorChoice
    all_status: pd.DataFrame
    rows: dict[str, Any] = field(default_factory=dict)
    # 공용 공정 칸(B7) — 이 화면 선택지(원본 공정소분류)와 거는 공정(빈 튜플 = 전체).
    process_options: tuple[str, ...] = ()
    processes: tuple[str, ...] = ()
    # 고른 색 기준(카드 라디오 값) — 「필요 단축」 을 골랐지만 배치 편집으로 쉬는 요청은 `choice` 가
    # 공정구분 기본 색이다(화면 `effective_choice`).
    picked_basis: str = ""
    # 색 기준 「필요 단축」 을 골랐나 · 그 보기를 그리나(배치 편집 중이 아님 — 화면 `layer_active`).
    layer_requested: bool = False
    layer_active: bool = False
    # 요청 하나에 쥐는 덧 재료(질의 · 필요 단축 보기 재료 — `api.space_layer.load`).
    extras: dict[str, Any] = field(default_factory=dict)
    # 설비 저장본에 호기가 없다 — 지금 화면 「샘플 데이터」 끈 모습(`api.space_no_fleet`).
    no_fleet: bool = False
    # 색 기준 「설비 상태」 · 「효율 차이」 를 골랐나 · 그 보기를 그리나(`api.space_live`). 필요
    # 단축 칸에 얹지 않는다 — 그쪽은 목표 확보율 줄과 시뮬레이션 읽기를 켠다.
    live_requested: bool = False
    live_active: bool = False


def _choice(
    basis: str | None,
    all_status: pd.DataFrame,
    off: frozenset[str] = frozenset(),
    *,
    editing: bool = False,
) -> ColorChoice:
    """색 기준 하나 — 그룹은 `off` 에 든 것만 끈다(체크 처음 값은 모두 켬). `UNGROUPED_BASES` 는
    그룹이 없고, 배치 편집으로 쉬는 요청(`editing`)이면 공정구분 기본 색이다(화면
    `effective_choice`)."""
    from capa_simulation.components.space_layout import ColorChoice, default_color_choice
    from capa_simulation.services.equipment_contract import INVESTMENT_CAPA_COLUMN
    from capa_simulation.services.space_color_basis import (
        COLOR_BASES,
        COLOR_BASIS_LINE_TYPE,
        LIVE_BASES,
        UNGROUPED_BASES,
        capa_groups,
        color_basis_groups,
    )

    chosen = basis or COLOR_BASIS_LINE_TYPE
    if chosen not in (*COLOR_BASES, *LIVE_BASES):
        raise SpaceRequestError(
            422, "bad_basis", "색 기준이 아닙니다(공정구분 · 투자Capa · 필요 단축)."
        )
    capa = (
        capa_groups(all_status[INVESTMENT_CAPA_COLUMN])
        if INVESTMENT_CAPA_COLUMN in all_status.columns
        else ()
    )
    if chosen in UNGROUPED_BASES and editing:
        return default_color_choice(capa)
    groups = color_basis_groups(chosen, capa)
    return ColorChoice(chosen, capa, frozenset(group for group in groups if group not in off))


def open_context(
    database: str,
    *,
    today: date | None,
    as_of: date | None,
    basis: str | None,
    off_groups: frozenset[str] = frozenset(),
    shared: tuple[str, ...] = (),
    editing: bool = False,
    official: bool = False,
) -> SpaceContext:
    """요청 하나의 재료 — 세션 · 저장본 · 기준일 · 색 기준 · 층 행 가르기(`_space_rows` 와 같은
    규칙). `shared` 는 공용 공정 값(질의 `process`) — 이 화면 선택지에 있는 것만 건다(지금
    `shared_process.applied` — 하나도 없으면 전체). 색 기준 「필요 단축」 · 「설비 상태」 · 「효율
    차이」 를 그리는 요청(배치 편집 중이 아님)은 기준일이 오늘로 고정이다(결정 D2 — 계획이 오늘
    기준이고, 상태 · 효율은 지난 날 · 앞날의 값이 없다). 호기가 없으면 빈 fleet 이고
    색 기준 · 끈 그룹 · 공용 공정을 받지 않는다(지금 `no_fleet` — 조건 위젯을 세우지 않음).

    `official` 이면 요청이 실은 설비 시나리오 쌍(머리 `X-Capa-Eq`)을 보지 않고 새 세션 기본값(최신
    공식 발행)으로 연다 — 개선 카드의 공식 도면(`api/improve_plan`)."""
    from capa_simulation.api.space_no_fleet import fleet_of
    from capa_simulation.persistence.equipment_cache import (
        load_floor_layout_canvases,
        load_floor_states,
    )
    from capa_simulation.services.simulation_cache import get_space_equipment_status
    from capa_simulation.services.space_color_basis import (
        COLOR_BASIS_LINE_TYPE,
        COLOR_BASIS_SHORTENING,
        LIVE_BASES,
    )
    from capa_simulation.services.space_unit_state import as_of_range, clamp_as_of

    session = _official_session(database) if official else open_session(database)
    snapshot, equipment, downtime, empty = fleet_of(session)
    if empty:
        basis, off_groups, shared = None, frozenset(), ()
    day = today or _business_today()
    bounds = as_of_range(day)
    requested = basis == COLOR_BASIS_SHORTENING
    active = requested and not editing
    live_requested = basis in LIVE_BASES
    live_active = live_requested and not editing
    chosen_day = day if active or live_active else clamp_as_of(as_of, day)
    all_status = get_space_equipment_status(equipment, downtime, as_of=chosen_day)
    context = SpaceContext(
        database=database,
        session=session,
        snapshot=snapshot,
        equipment=equipment,
        downtime=downtime,
        floor_canvases=load_floor_layout_canvases(database),
        floor_states=load_floor_states(database),
        today=day,
        as_of=chosen_day,
        as_of_bounds=bounds,
        choice=_choice(basis, all_status, off_groups, editing=editing),
        all_status=all_status,
        picked_basis=basis or COLOR_BASIS_LINE_TYPE,
        layer_requested=requested,
        layer_active=active,
        no_fleet=empty,
        live_requested=live_requested,
        live_active=live_active,
    )
    options = tuple(
        dict.fromkeys(str(value) for value in all_status["공정소분류"].dropna().drop_duplicates())
    )
    held = set(shared)
    context.process_options = options
    context.processes = tuple(value for value in options if value in held)
    context.rows = _space_rows(all_status, context.processes)
    return context


def _space_rows(status: pd.DataFrame, processes: tuple[str, ...] = ()) -> dict[str, Any]:
    """기준일 상태 표를 공용 공정 필터로 거르고 도면 자리로 가른다 — 화면 `_space_rows` 와 같은
    규칙(`processes` 가 비면 전체)."""
    import pandas as pd

    from capa_simulation.services.equipment_contract import (
        LAYOUT_EXITED_COLUMN,
        LAYOUT_REFLECTED_COLUMN,
    )
    from capa_simulation.services.equipment_units import placed_unit_rows
    from capa_simulation.services.fab_layout import FLOOR_KEYS

    valid = set(FLOOR_KEYS)
    space = status.copy()
    if processes:
        space = space.loc[space["공정소분류"].isin(processes)]
    supported = pd.Series(
        [
            (building, floor) in valid
            for building, floor in zip(space["동"], space["층"], strict=False)
        ],
        index=space.index,
    )
    located = space.loc[
        space[LAYOUT_REFLECTED_COLUMN].fillna(False)
        & space["동"].notna()
        & space["층"].notna()
        & space[["X좌표", "Y좌표", "Xsize", "Ysize"]].notna().all(axis=1)
        & supported
    ].copy()
    counted = placed_unit_rows(space, located)
    exited = space[LAYOUT_EXITED_COLUMN].fillna(False).astype(bool)
    not_placed = space.loc[~space.index.isin(counted.index) & ~exited]
    wants_layout = not_placed["레이아웃표시"].eq("Y").fillna(False)
    return {
        "space": space,
        "located": located,
        "counted": counted,
        "exited": exited,
        "not_placed": not_placed,
        "unplaced": not_placed.loc[wants_layout],
        "excluded": not_placed.loc[~wants_layout],
    }


def unit_find(context: SpaceContext) -> tuple[date, Mapping[str, Any]]:
    """「설비 찾기」 후보(지금 화면 `_search_targets` 와 같은 표) — (후보의 자리 · 알림 날, 설비명 →
    `UnitSearchTarget`). 날은 연 층이 그릴 날이다 — 연 층은 늘 보기라 오늘로 고정하는 색 기준(필요
    단축 · 설비 상태 · 효율 차이)이면 오늘이고, 이 요청과 날이 다른 것은 FAB 배치 편집 중(그 보기가
    쉬어 세션 기준일)뿐이라 그때만 그날 표를 한 번 더 낸다(지금 화면 `search_as_of`). 요청 하나에
    한 번 짓는다(`extras`)."""
    held = context.extras.get("unit_find")
    if held is not None:
        return held  # type: ignore[no-any-return]
    import pandas as pd

    from capa_simulation.components.space_layout import unit_search_targets
    from capa_simulation.services.simulation_cache import get_space_equipment_status

    pinned = context.layer_requested or context.live_requested
    search_day = context.today if pinned else context.as_of
    rows = (
        context.rows
        if search_day == context.as_of
        else _space_rows(
            get_space_equipment_status(context.equipment, context.downtime, as_of=search_day),
            context.processes,
        )
    )
    counted, located, exited = rows["counted"], rows["located"], rows["exited"]
    hidden_modules = counted.loc[~counted.index.isin(located.index) & ~exited.loc[counted.index]]
    hidden_wanted = hidden_modules["레이아웃표시"].eq("Y").fillna(False).astype(bool)
    found = unit_search_targets(
        placed=located,
        unplaced=pd.concat([rows["unplaced"], hidden_modules.loc[hidden_wanted]]),
        excluded=pd.concat([rows["excluded"], hidden_modules.loc[~hidden_wanted]]),
        exited=rows["space"].loc[exited],
    )
    context.extras["unit_find"] = (search_day, found)
    return search_day, found


def find_floors(context: SpaceContext) -> dict[str, FloorKey]:
    """FAB 도면(보기 · 편집) 도구 줄 「설비 찾기」 칸의 후보(부품 data `find` — 지금 화면
    `find_units`) — 설비명 → 층(받은 차례 그대로 — 자연 정렬)."""
    return {name: target.floor for name, target in unit_find(context)[1].items()}


def _units(value: float) -> str:
    from capa_simulation.services.equipment_units import format_unit_count

    return f"{format_unit_count(value)}대"


def _on_floor(frame: pd.DataFrame, key: FloorKey) -> pd.Series:
    return frame["동"].eq(key[0]).fillna(False).astype(bool) & frame["층"].eq(key[1]).fillna(
        False
    ).astype(bool)


# --------------------------------------------------------------------------- 층 보기
def _floor_viewer_inputs(
    context: SpaceContext,
    key: FloorKey,
    floor_status: pd.DataFrame,
    boundaries: pd.DataFrame,
    layer_looks: dict[str, dict[str, Any]] | None = None,
    live_looks: dict[str, dict[str, Any]] | None = None,
) -> tuple[tuple[Any, ...], dict[str, str], list[dict[str, Any]], str, Any]:
    """화면 `_floor_viewer_inputs` 와 같은 규칙 — 요소 · 이름표 위치 · 호기 · 지문 · 겹친 순서.
    `layer_looks` 는 색 기준 「필요 단축」 을 그린 요청의 구간 · 흐림(`apply_layer_looks`),
    `live_looks` 는 「설비 상태」 · 「효율 차이」 를 그린 요청의 판정이다(`apply_live_looks` —
    판정이 하나도 없는 층도 빈 표로 불러 모든 호기를 빈 면으로 둔다)."""
    from capa_simulation.components.space_floor_layout import (
        effective_floor_layout,
        floor_stack_by_name,
        official_floor_stack,
    )
    from capa_simulation.components.space_layout import (
        apply_layer_looks,
        apply_live_looks,
        row_unit_shares,
        unit_appearance,
    )
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.floor_layout_stack import ordered_items
    from capa_simulation.services.space_layout_edit import viewer_items
    from capa_simulation.services.space_unit_state import drawn_in_range

    marks, labels = effective_floor_layout(context.database, key, context.session)
    stack = floor_stack_by_name(official_floor_stack(context.database, key), context.session)
    roster_rows = floor_status.loc[
        drawn_in_range(floor_status, boundaries, start=context.as_of_bounds[0])
    ]
    looks = unit_appearance(roster_rows, boundaries, choice=context.choice)
    if layer_looks is not None:
        looks = apply_layer_looks(looks, layer_looks)
    if live_looks is not None:
        looks = apply_live_looks(looks, live_looks)
    items = ordered_items(viewer_items(roster_rows, looks=looks), stack)
    shares = dict(
        zip(
            floor_status[EQUIPMENT_ID_COLUMN].astype("string").str.strip(),
            row_unit_shares(floor_status),
            strict=True,
        )
    )
    for item in items:
        item["share"] = float(shares.get(str(item["id"]), 1.0))
    roster = hashlib.sha256("|".join(str(item["id"]) for item in items).encode()).hexdigest()[:16]
    return tuple(marks), labels, items, roster, stack


def filter_mark(context: SpaceContext, *, emptied: bool = False) -> str:
    """도구 줄 요약 맨 앞 표지 — 공정 필터가 걸렸다는 것과, 그 때문에 층이 비었으면 그 말(화면
    `_filter_mark` 와 같은 글). 필터가 없으면 빈 글이다."""
    if not context.processes:
        return ""
    return f"공정 필터 {len(context.processes)}개 · " + ("필터로 0대 · " if emptied else "")


# 공용 공정 값의 출처 이름(지금 화면 `SHARED_PROCESS_SCREEN`) — 다른 화면의 「Space 에서」.
SHARED_PROCESS_SCREEN: Final = "Space"


def process_condition(
    context: SpaceContext, *, shared: tuple[str, ...] = (), origin: str | None = None
) -> dict[str, Any] | None:
    """조회 조건 패널의 공용 공정 줄(B7 — 지금 `render_process_filter(…, screen="Space")` 의 이름 ·
    값 「전체 n공정」 · 「Mold 외 2개」 · 출처 「… 에서」 · 아이콘 · 풍선). 글자는 원본
    공정소분류다(표시명 없음 — 2026-10-24 D10 · D11). 호기 없는 화면은 줄을 세우지 않는다(None —
    지금 `no_fleet` 은 공정 칸을 부르지 않음)."""
    if context.no_fleet:
        return None
    from capa_simulation.components.process_field import (
        FIELD_LABEL,
        filter_value,
        first_and_rest,
        origin_status,
    )

    options = context.process_options
    hits = list(context.processes)
    held = set(options)
    gone = [value for value in shared if value not in held]
    source = origin if hits and origin and origin != SHARED_PROCESS_SCREEN else None
    status = origin_status(source)
    return {
        "slug": "process",
        "name": FIELD_LABEL,
        "screen": SHARED_PROCESS_SCREEN,
        "status": None if status is None else {"text": status},
        "value": first_and_rest(hits) if hits else filter_value(hits, options, str),
        "icon": "filter_alt_off" if gone and not hits else "filter_alt",
        "pending": False,
        "disabled": not options,
        "accent": bool(hits),
        "help": " · ".join(hits) if len(hits) >= 2 else None,
        "options": list(options),
        "texts": list(options),
        "selected": hits,
        "missing": gone,
    }


def _floor_units_before_filter(context: SpaceContext, key: FloorKey) -> bool:
    """공정 필터를 걸기 전 그 층에 배치 · 미배치로 셀 호기가 있는가(화면
    `_floor_units_before_filter` 와 같은 규칙) — 요약의 0대가 필터 때문인지 가른다."""
    status = context.all_status
    on_floor = status["동"].eq(key[0]).fillna(False).astype(bool) & status["층"].eq(key[1]).fillna(
        False
    ).astype(bool)
    wanted = status["레이아웃표시"].eq("Y").fillna(False).astype(bool)
    return bool((on_floor & wanted & ~_exited_mask(status)).any())


def _floor_summary(context: SpaceContext, key: FloorKey, floor_equipment: pd.DataFrame) -> str:
    """도구 줄 한 줄 요약(배치 · 미배치 · 점유율 · 층 미정 미배치) — 화면 층 요약과 같은 글."""
    from capa_simulation.components.space_layout import equipment_unit_total, occupancy_ratio
    from capa_simulation.services.korean_particle import with_topic_particle

    counted = context.rows["counted"]
    unplaced = context.rows["unplaced"]
    width, height = _floor_canvas(context, key)
    floor_counted = counted.loc[counted["동"].eq(key[0]) & counted["층"].eq(key[1])]
    floor_unplaced = unplaced.loc[unplaced["동"].eq(key[0]) & unplaced["층"].eq(key[1])]
    occupancy = occupancy_ratio(floor_equipment, width, height)
    unknown_here = unplaced["동"].isna() | (
        unplaced["동"].eq(key[0]).fillna(False) & unplaced["층"].isna()
    )
    summary = (
        f"배치 {_units(equipment_unit_total(floor_counted))} · "
        f"미배치 {_units(equipment_unit_total(floor_unplaced))} · 점유율 {occupancy:.1%}"
    )
    if unknown_here.any():
        summary += (
            f" · 층 미정 미배치 "
            f"{with_topic_particle(_units(equipment_unit_total(unplaced.loc[unknown_here])))}"
            " 배치 편집 미배치 칸에"
        )
    if context.processes:
        emptied = (
            floor_counted.empty
            and floor_unplaced.empty
            and _floor_units_before_filter(context, key)
        )
        summary = filter_mark(context, emptied=emptied) + summary
    return summary


def _floor_canvas(context: SpaceContext, key: FloorKey) -> tuple[float, float]:
    """층 상세 캔버스 — 저장된 층 프로필(없으면 기본값). 화면 층 회차와 같은 자리."""
    from capa_simulation.persistence.equipment_cache import load_floor_layout_profile
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )

    profile = load_floor_layout_profile(context.database, key[0], key[1])
    if profile is None:
        return (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT)
    width, height = profile.canvas_size
    return (width, height)


def floor_view(
    context: SpaceContext,
    key: FloorKey,
    *,
    compare: bool = False,
    arrival: bool = False,
    pending_save: bool = False,
    focus: Mapping[str, str] | None = None,
) -> EditorCall:
    """층 상세 **뷰어** data(진입 **V**) — 화면 층 보기 회차와 같은 재료로
    `render_space_layout_viewer` 를 부른다."""
    from capa_simulation.api import space_live
    from capa_simulation.components.equipment_data_workspace import revision_token
    from capa_simulation.components.space_floor_layout import compare_payload
    from capa_simulation.components.space_layout import (
        legend_as_of,
        space_legend_counts,
        space_legend_entries,
    )
    from capa_simulation.components.space_layout_editor import render_space_layout_viewer
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.floor_layout_mark import floor_layout_fingerprint
    from capa_simulation.services.floor_layout_stack import raised_ids
    from capa_simulation.services.simulation_cache import get_space_unit_boundaries
    from capa_simulation.services.space_unit_sheet import PLACE_PLACED, floor_csv, unit_sheet

    building, floor = key
    space = context.rows["space"]
    located = context.rows["located"]
    counted = context.rows["counted"]
    floor_equipment = located.loc[located["동"].eq(building) & located["층"].eq(floor)].copy()
    floor_equipment = floor_equipment.reset_index(drop=True)
    sheet_csv = floor_csv(floor_equipment, building=building, floor=floor)
    width, height = _floor_canvas(context, key)
    summary = _floor_summary(context, key, floor_equipment)
    floor_status = space.loc[_on_floor(space, key)]
    boundaries = get_space_unit_boundaries(floor_status, context.downtime, today=context.today)
    # 색 기준 「필요 단축」 을 그리는 요청 — 이 층 표시 · 배지 · 범례 · 칸(`api.space_layer`).
    layer = _floor_layer(context, key, floor_status, boundaries)
    shown = layer.shown if layer is not None else None
    floor_counted = counted.loc[counted["동"].eq(building) & counted["층"].eq(floor)]
    # 「설비 상태」 · 「효율 차이」 를 그리는 요청 — 이 층 호기의 판정과 범례(`api.space_live`).
    judged = space_live.load(context)
    live: space_live.LiveFloor | None = None
    if layer is not None:
        entries = layer.legend
    else:
        counts = space_legend_counts(
            floor_counted, boundaries, choice=context.choice, as_of=context.as_of
        )
        if judged is not None:
            live = space_live.floor_parts(
                context, judged, counted=floor_counted, mark_counts=counts
            )
            entries = live.legend
        else:
            entries = space_legend_entries(counts, choice=context.choice, fills=True)
    marks, labels, items, roster, stack = _floor_viewer_inputs(
        context,
        key,
        floor_status,
        boundaries,
        shown.looks if shown is not None else None,
        live.looks if live is not None else None,
    )
    legend = {"entries": entries, "asOf": legend_as_of(context.as_of)}
    placed = {str(name).strip() for name in floor_equipment[EQUIPMENT_ID_COLUMN].dropna()}
    sheet = unit_sheet(
        floor_status.loc[~_exited_mask(floor_status)],
        columns=_floor_table_columns(),
        place_of=dict.fromkeys(placed, PLACE_PLACED),
    )
    epoch = "|".join(
        (
            "view",
            building,
            floor,
            # 호기 없는 화면은 지금 샘플 갈래 낱말(`"sample"` — 끈 모습도 그 갈래)이다.
            "sample" if context.no_fleet else revision_token(context.snapshot),
            f"{width:g}x{height:g}",
            floor_layout_fingerprint(marks, labels, stack),
            roster,
        )
    )
    return _captured(
        render_space_layout_viewer,
        key=f"space_layout_viewer_{building}_{floor}",
        epoch=epoch,
        items=items,
        raised=raised_ids(stack, marks),
        canvas=(width, height),
        floor=key,
        marks=marks,
        group_labels=labels,
        summary=summary,
        as_of=context.as_of,
        today=context.today,
        as_of_range=context.as_of_bounds,
        on_as_of=_ignore,
        picked=layer.picked if layer is not None else None,
        on_pick=_ignore,
        compare=(
            compare_payload(
                context.session,
                key,
                shown=set(space[EQUIPMENT_ID_COLUMN].dropna().astype(str)),
                inactive=frozenset(context.floor_states.inactive),
            )
            if compare and compare_lock(context, editing=False) is None
            else None
        ),
        # 필요 단축 보기 — 배지와 기준일 고정 줄(켠 동안만 — 계획을 못 읽은 요청도 고정 줄이다).
        badges=shown.badges if shown is not None else None,
        as_of_pinned=_pinned_note(context),
        live=live.head if live is not None else None,
        legend=legend,
        pending_save=pending_save,
        sheet={**sheet, "csv": dict(sheet_csv)},
        # 호기 누르기는 필요 단축 칸이 선 동안만 보낸다(화면 `pick_to_server=shown_layer is not
        # None`). 「설비 찾기」 맞춤(`focus`)은 그 층을 연 첫 보기에 한 번 간다({id, token}).
        pick_to_server=shown is not None,
        arrival_dates=arrival,
        focus=dict(focus) if focus else None,
        on_focus_hidden=_ignore,
        **_print_arguments(context),
    )


def _pinned_note(context: SpaceContext) -> str | None:
    """기준일을 오늘로 못박는 색 기준을 그린 요청의 까닭 글 — 아니면 None."""
    if context.live_active:
        from capa_simulation.api.space_live import PINNED_NOTES

        return PINNED_NOTES[context.picked_basis]
    if not context.layer_active:
        return None
    from capa_simulation.components.space_shortening_view import PINNED_NOTE

    return PINNED_NOTE


def _floor_layer(
    context: SpaceContext, key: FloorKey, floor_status: pd.DataFrame, boundaries: pd.DataFrame
) -> Any:
    """층 상세의 필요 단축 재료(`space_layer.floor_parts`) — 보기를 그리지 않는 요청이면 None. 같은
    요청의 창구가 칸(`meta.layer`)을 실으려 문맥에 쥔다."""
    from capa_simulation.api import space_layer

    loaded = space_layer.load(context)
    if loaded is None:
        return None
    parts = space_layer.floor_parts(
        context, key, loaded, floor_status=floor_status, boundaries=boundaries
    )
    context.extras["floor_layer"] = parts
    return parts


def _print_arguments(context: SpaceContext) -> dict[str, Any]:
    """「레이아웃 인쇄」 인자 — 지금 화면과 같은 값(제목 칸 설비 시나리오 글 — 머리 띠 꼬리와 같은
    글 · 가정 배치 표지). 빠진 설비명 · 실패 알림(`printNote`)은 섬이 창구
    `POST …/print-note`(`print_note`)로 보낸다."""
    from capa_simulation.components.app_header import equipment_header_suffix

    return {
        "print_scenario": equipment_header_suffix(context.session.label()),
        "print_assumption": context.session.is_assumption,
        "on_print_note": _ignore,
    }


def _floor_table_columns() -> Any:
    from capa_simulation.components.space_layout import FLOOR_TABLE_COLUMNS

    return FLOOR_TABLE_COLUMNS


def _exited_mask(rows: pd.DataFrame) -> pd.Series:
    import pandas as pd

    from capa_simulation.services.equipment_contract import LAYOUT_EXITED_COLUMN

    if LAYOUT_EXITED_COLUMN not in rows.columns:
        return pd.Series(False, index=rows.index, dtype=bool)
    return rows[LAYOUT_EXITED_COLUMN].fillna(False).astype(bool)


# --------------------------------------------------------------------------- FAB 보기
def _fab_parts(
    context: SpaceContext, *, compare: bool, short_lines: Mapping[FloorKey, str] | None = None
) -> dict[str, Any]:
    """FAB 뷰어 · 편집기가 함께 쓰는 재료 — 층 블록 대수 · 요약 · 도면 · epoch."""
    import pandas as pd

    from capa_simulation.components.space_floor_layout import (
        floor_moved_overlaps,
        floor_unit_differences,
    )
    from capa_simulation.components.space_layout import (
        equipment_unit_total,
        floor_block_stats,
        floor_placements,
    )
    from capa_simulation.persistence.equipment_cache import load_fab_layout
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.fab_layout import (
        FLOOR_KEYS,
        effective_fab_layout,
        fab_layout_fingerprint,
    )
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )
    from capa_simulation.services.floor_state import floor_states_fingerprint, inactive_label

    valid = set(FLOOR_KEYS)
    rows = context.rows
    unplaced = rows["unplaced"]
    inactive_floors = context.floor_states.inactive

    def canvas_of(key: FloorKey) -> tuple[float, float]:
        return context.floor_canvases.get(key, (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT))

    placements = floor_placements(rows["counted"], unplaced, rows["located"], canvas_of)
    location_unknown = pd.Series(
        [
            (building, floor) not in valid
            for building, floor in zip(unplaced["동"], unplaced["층"], strict=False)
        ],
        index=unplaced.index,
        dtype=bool,
    )
    summary = (
        f"배치 {_units(equipment_unit_total(rows['counted']))} · "
        f"미배치 {_units(equipment_unit_total(unplaced))} · "
        f"레이아웃 제외 {_units(equipment_unit_total(rows['excluded']))}"
    )
    if location_unknown.any():
        summary += (
            " · 미배치 중 동·층 미정 "
            f"{_units(equipment_unit_total(unplaced.loc[location_unknown]))}"
        )
    inactive_units = sum(
        placement.placed + placement.unplaced
        for placement in placements
        if placement.key in inactive_floors
    )
    if inactive_units > 0:
        summary += f" · 비활성 층 {_units(inactive_units)}"
    summary = filter_mark(context) + summary
    fab_profile, fab_stored = load_fab_layout(context.database)
    fab_canvas, fab_marks = effective_fab_layout(fab_profile, fab_stored)
    shown = set(rows["space"][EQUIPMENT_ID_COLUMN].dropna().astype(str))
    stats = floor_block_stats(
        placements,
        inactive={key: inactive_label(reason) for key, reason in inactive_floors.items()},
        layout_differences=(
            floor_unit_differences(context.session, shown=shown) if compare else {}
        ),
        layout_overlaps=(floor_moved_overlaps(context.session, rows["space"]) if compare else {}),
        short_lines=short_lines,
    )
    return {
        "summary": summary,
        "canvas": fab_canvas,
        "marks": fab_marks,
        "stats": stats,
        "epoch_parts": (
            fab_layout_fingerprint(fab_canvas, fab_marks),
            floor_states_fingerprint(context.floor_states),
        ),
    }


def _unconfirmed(context: SpaceContext) -> int:
    """FAB 도구 줄 「미확인 N대」 — 오늘 기준 미확인 설비 수(공용 공정 필터를 따른다). 가정 설비
    시나리오면 공식 시나리오 일정 기준이다(화면 `_unconfirmed_count` — 가용설비 현황 Main 과 같은
    규칙)."""
    from capa_simulation.components.equipment_data_workspace import official_confirmation_master
    from capa_simulation.equipment_scenario_activation import official_snapshot_for
    from capa_simulation.services.schedule_confirmation import UNCONFIRMED, confirmation_counts
    from capa_simulation.services.simulation_cache import get_schedule_confirmation_issues

    if context.no_fleet:
        return 0
    master = context.equipment
    if context.session.is_assumption:
        official = official_snapshot_for(context.database, context.session)
        if official is not None:
            master = official_confirmation_master(master, official)
    issues = get_schedule_confirmation_issues(master, today=context.today)
    return int(confirmation_counts(issues, processes=context.processes or None)[UNCONFIRMED])


def fab_view(
    context: SpaceContext,
    *,
    compare: bool = False,
    pending_save: bool = False,
) -> EditorCall:
    """FAB 전체 **뷰어** data(진입 **FV**). 보기는 저장본이다(저장 안 한 FAB 편집은 편집기와 저장
    안 한 배치 상자가 말한다). 「설비 찾기」 후보는 data `find`(`find_floors`)이고, 고르면 섬이
    `find` 를 보낸다 — 화면이 받아 그 층을 연다. 층 사용 편집 초안이 있을 때 열기 전에 묻는 것은
    화면의 앱 안 확인창 몫이라 섬 확인 글(`open_confirm`)은 싣지 않는다."""
    from capa_simulation.api import space_layer, space_live
    from capa_simulation.components.space_layout_editor import render_fab_layout_viewer

    # 색 기준 「필요 단축」 · 「설비 상태」 · 「효율 차이」 를 그리는 요청 — 층 블록 셋째 줄(비활성
    # 층은 싣지 않는다).
    loaded = space_layer.load(context)
    layer = space_layer.fab_parts(context, loaded) if loaded is not None else None
    live = space_live.load(context)
    short_lines = layer["shortLines"] if layer is not None else None
    if live is not None:
        short_lines = space_live.fab_lines(context, live)
    parts = _fab_parts(
        context,
        compare=compare and compare_lock(context, editing=False) is None,
        short_lines=short_lines,
    )
    return _captured(
        render_fab_layout_viewer,
        key=FAB_VIEWER_KEY,
        epoch="|".join(("fab", *parts["epoch_parts"])),
        canvas=parts["canvas"],
        marks=parts["marks"],
        link_stats=parts["stats"],
        summary=parts["summary"],
        on_open=_ignore,
        as_of=context.as_of,
        today=context.today,
        as_of_range=context.as_of_bounds,
        unconfirmed=_unconfirmed(context),
        on_as_of=_ignore,
        pending_save=pending_save,
        find=find_floors(context),
        on_find=_ignore,
        live=space_live.head(live) if live is not None else None,
    )


def _fab_drawing(
    context: SpaceContext, draft: SpaceDraft | None
) -> tuple[tuple[float, float], tuple[Any, ...], tuple[float, float], tuple[Any, ...], Any]:
    """FAB 편집기가 그리는 (캔버스, 요소) — 대기분, 없으면 저장본(요소가 없으면 기본 배치) — 과 그
    저장본, 저장 때 대조할 본 값(실제 저장 행 — 캔버스 행이 없으면 None, 요소 지문)."""
    from capa_simulation.persistence.equipment_cache import load_fab_layout
    from capa_simulation.services.fab_layout import effective_fab_layout, fab_marks_fingerprint

    profile, stored = load_fab_layout(context.database)
    stored_canvas, stored_marks = effective_fab_layout(profile, stored)
    pending = draft.fab if draft is not None else None
    canvas = pending.canvas if pending is not None and pending.canvas else stored_canvas
    marks = pending.marks if pending is not None and pending.marks is not None else stored_marks
    base = (profile.canvas_size if profile is not None else None, fab_marks_fingerprint(stored))
    return canvas, tuple(marks), stored_canvas, tuple(stored_marks), base


def _fab_edit_epoch(canvas: Any, marks: Any, stored_canvas: Any, stored_marks: Any) -> str:
    from capa_simulation.services.fab_layout import fab_layout_fingerprint

    return "|".join(
        (
            "fab-edit",
            fab_layout_fingerprint(canvas, marks),
            fab_layout_fingerprint(stored_canvas, stored_marks),
        )
    )


def fab_editor(context: SpaceContext, draft: SpaceDraft | None = None) -> EditorCall:
    """FAB 전체 **편집기** data(진입 **FE**) — 공식 설비 시나리오에서만 연다(G5). 서버 편집본의
    FAB 대기분이 있으면 그것을 그린다. 도구 줄 「설비 찾기」 후보(`find`)는 보기와 같다 — 적용하지
    않은 편집이 있는 동안의 잠금은 섬 몫이다."""
    from capa_simulation.components.space_layout_editor import render_fab_layout_editor

    edit_mode = _edit_mode(context, draft)
    if not edit_mode.fab:
        raise SpaceRequestError(409, "fab_locked", "FAB 배치는 공식 설비 시나리오에서만 고칩니다.")
    parts = _fab_parts(context, compare=False)
    canvas, marks, stored_canvas, stored_marks, _base = _fab_drawing(context, draft)
    return _captured(
        render_fab_layout_editor,
        key=FAB_EDITOR_KEY,
        epoch=_fab_edit_epoch(canvas, marks, stored_canvas, stored_marks),
        canvas=canvas,
        marks=marks,
        link_stats=parts["stats"],
        on_open=_ignore,
        pending_save=draft is not None and draft.has_changes(),
        find=find_floors(context),
        on_find=_ignore,
    )


# --------------------------------------------------------------------------- 층 배치 편집
def _can_edit_layout() -> bool:
    """설비 · Space 저장 등급(`equipment.save`)인가 — 서버의 화면 판정(지금
    `viewer_can("equipment.save")` — 「이 등급으로 보기」 를 따른다). 아니면 「배치 편집」 을 세우지
    않는다(화면 `can_edit_layout` — 잠김 표지 없이 숨김)."""
    from capa_simulation.auth import request_context

    return request_context.screen_allowed("equipment.save")


def _edit_mode(context: SpaceContext, draft: SpaceDraft | None = None) -> Any:
    """편집 잠금(`space_edit_mode`) — 지금 화면은 한 회차에 한 판정(`space_edit_mode(session,
    stamped_role=live_layout_role())`)을 도면 상자 토글 · 세션 줄 · 저장 상자가 함께 쓴다. 찍힌
    역할은 그 탭 설비 편집본(설비 마스터와 한 벌)의 살아 있는 찍힘(`space_draft.live_role`)이고,
    편집본을 받지 않은 자리(토글 · 세션 줄)는 이 요청이 이미 연 그 탭 편집본을 본다(같은
    저장본에서 선 것만). 등급은 서버 판정(`equipment.save`).

    이 판정은 같은 탭 쓰기(저장 · 적용 · 설비 마스터 op)가 든 탭 잠금을 기다리지 않는다 — 잡지
    못하면 찍힘을 걷지도 메모를 쓰지도 않고 걷을 찍힘이면 걷은 것으로 읽는다
    (`space_draft.peek_role` — 잡았을 때의 판정과 같은 값). 기다리지 않는 것은 이 판정 한 자리다 —
    읽기 창구는 판정 앞에서 그 탭 편집본을 열 때(`space_draft.open_draft`) 이미 같은 잠금을
    기다린다(같은 탭 쓰기 뒤에 답할 뿐이다 — 적용 뒤 겹침 알림 `EQ-17` 은 읽기 답이 아니라 적용
    답이 싣는다, `_apply_notes`)."""
    from capa_simulation.api import space_draft
    from capa_simulation.api.space_no_fleet import locked_mode
    from capa_simulation.components.equipment_data_workspace import revision_token
    from capa_simulation.equipment_scenario_activation import space_edit_mode

    user, tab = space_draft.who()
    lock = space_draft.STORE.tab_lock(user, tab)
    # 찍힘을 걷는 판정은 그 탭 편집본을 고쳐 쓴다 — 설비 마스터 op 와 같은 탭 잠금 안에서(다시
    # 들어가도 됨 — 잠금을 든 쓰기 안의 부름은 늘 얻는다).
    owned = lock.acquire(blocking=False)
    try:
        if draft is None:
            held = space_draft.peek(user, tab)
            if held is not None and held.token == revision_token(context.snapshot):
                draft = held
        stamped = space_draft.live_role(draft) if owned else space_draft.peek_role(draft)
    finally:
        if owned:
            lock.release()
    mode = space_edit_mode(context.session, stamped_role=stamped, can_edit=_can_edit_layout())
    # 호기 없는 화면은 층 배치 편집만 잠근다(편집본이 서지 않는 지금 화면 — `space_no_fleet`).
    return locked_mode(context, mode)


@dataclass(frozen=True)
class FloorEditInputs:
    """층 편집기 한 회차의 재료 — 적용 검증 · 반영이 같은 값을 다시 쓴다."""

    key: FloorKey
    frames: tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]
    canvas: tuple[float, float]
    canvases: Mapping[FloorKey, tuple[float, float]]
    marks: tuple[Any, ...]
    group_labels: dict[str, str]
    stack: Any
    inputs: Any
    options: dict[str, Any]
    sheet: dict[str, Any]
    edit_mode: Any
    epoch: str
    # 반영(서버 편집본) 재료 — 저장값 · 받은 차례(겹친 순서로 줄 세우기 전).
    received: Any = None
    stored_canvas: tuple[float, float] | None = None
    stored_marks: tuple[Any, ...] = ()
    stored_labels: dict[str, str] = field(default_factory=dict)
    stored_stack: Any = None
    stored_stack_keys: Any = None


def floor_edit_inputs(
    context: SpaceContext, key: FloorKey, draft: SpaceDraft | None = None
) -> FloorEditInputs:
    """층 편집기 재료 — 화면 `_render_layout_editor` 와 같은 값. 서버 편집본이 있으면 그 세 표 ·
    층 대기분 · 이름 바꿈 위에서 짓는다(없으면 편집본 = 저장본)."""
    from dataclasses import replace

    from capa_simulation.components.equipment_data_workspace import revision_token
    from capa_simulation.components.space_floor_layout import (
        effective_floor_layout,
        floor_stack_by_name,
        official_floor_stack,
    )
    from capa_simulation.components.space_layout import FLOOR_TABLE_COLUMNS, unit_appearance
    from capa_simulation.services.floor_layout_mark import floor_layout_fingerprint
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )
    from capa_simulation.services.floor_layout_stack import ordered_items
    from capa_simulation.services.simulation_cache import get_space_equipment_status
    from capa_simulation.services.space_layout_edit import (
        editor_inputs,
        new_unit_options,
        unsaved_unit_ids,
    )
    from capa_simulation.services.space_unit_sheet import (
        PLACE_PLACED,
        PLACE_UNPLACED,
        floor_csv,
        unit_sheet,
    )
    from capa_simulation.services.space_unit_state import unit_boundaries

    edit_mode = _edit_mode(context, draft)
    if not edit_mode.layout_editable:
        raise SpaceRequestError(
            409, "layout_locked", edit_mode.master_tab_lock_reason or "배치를 고칠 수 없습니다."
        )
    snapshot = context.snapshot
    saved_frames = (snapshot.baseline, snapshot.equipment, snapshot.downtime)
    frames = draft.frames if draft is not None else saved_frames
    renames = draft.pending_renames() if draft is not None else None
    canvases = {**context.floor_canvases, **(draft.canvases if draft is not None else {})}
    canvas = canvases.get(key, (DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT))
    stored_marks, stored_labels = effective_floor_layout(context.database, key, context.session)
    marks = draft.marks.get(key, stored_marks) if draft is not None else stored_marks
    labels = draft.labels.get(key, stored_labels) if draft is not None else stored_labels
    stored_stack_keys = official_floor_stack(context.database, key)
    stored_stack = floor_stack_by_name(
        stored_stack_keys, context.session, renames.units if renames is not None else {}
    )
    stack = draft.stacks.get(key, stored_stack) if draft is not None else stored_stack
    status = get_space_equipment_status(frames[1], frames[2], as_of=context.as_of)
    new_ids, arrived_ids = (
        unsaved_unit_ids(snapshot.equipment, frames[1], key, renames)
        if draft is not None and draft.frames_changed()
        else (set(), set())
    )
    received = editor_inputs(
        status,
        floor=key,
        new_ids=new_ids,
        arrived_ids=arrived_ids,
        appearance=lambda rows: unit_appearance(
            rows, unit_boundaries(rows, frames[2], today=context.today), choice=context.choice
        ),
    )
    inputs = replace(received, items=tuple(ordered_items(received.items, stack)))
    options: dict[str, Any] = dict(new_unit_options(frames[1]))
    if not edit_mode.new_units:
        options = {**options, "disabled": edit_mode.new_unit_reason or "새 호기를 넣지 않습니다."}
    roster = hashlib.sha256(
        "|".join(
            [f"{item['id']}:{int(bool(item['placed']))}" for item in inputs.items]
            + [f"ghost:{ghost['id']}" for ghost in inputs.ghosts]
        ).encode()
    ).hexdigest()[:16]
    building, floor = key
    epoch = "|".join(
        (
            building,
            floor,
            revision_token(snapshot),
            # 편집본 세대 — 새 편집본은 1 이다(적용마다 오름 — 지금 화면 세대와 같은 뜻).
            str(draft.generation if draft is not None else 1),
            f"{canvas[0]:g}x{canvas[1]:g}",
            floor_layout_fingerprint(marks, labels, stack),
            roster,
            "sheet0",
        )
    )
    located = context.rows["located"]
    floor_equipment = located.loc[located["동"].eq(building) & located["층"].eq(floor)].copy()
    sheet_csv = floor_csv(floor_equipment.reset_index(drop=True), building=building, floor=floor)
    ids = {str(item["id"]) for item in inputs.items}
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN

    names = status[EQUIPMENT_ID_COLUMN].astype("string").str.strip()
    rows = status.loc[
        (_on_floor(status, key) & ~_exited_mask(status)) | names.isin(ids).fillna(False)
    ]
    sheet = unit_sheet(
        rows,
        columns=FLOOR_TABLE_COLUMNS,
        place_of={
            str(item["id"]): PLACE_PLACED if item.get("placed") else PLACE_UNPLACED
            for item in inputs.items
        },
    )
    return FloorEditInputs(
        key=key,
        frames=frames,
        canvas=canvas,
        canvases=canvases,
        marks=tuple(marks),
        group_labels=dict(labels),
        stack=stack,
        inputs=inputs,
        options=options,
        sheet={**sheet, "csv": dict(sheet_csv)},
        edit_mode=edit_mode,
        epoch=epoch,
        received=received,
        stored_canvas=context.floor_canvases.get(key),
        stored_marks=tuple(stored_marks),
        stored_labels=dict(stored_labels),
        stored_stack=stored_stack,
        stored_stack_keys=stored_stack_keys,
    )


def floor_editor_key(key: FloorKey) -> str:
    """층 배치 편집기 부품 열쇠(지금 화면 `space_layout_editor_{동}_{층}`)."""
    return f"space_layout_editor_{key[0]}_{key[1]}"


def floor_editor(
    context: SpaceContext, key: FloorKey, draft: SpaceDraft | None = None
) -> EditorCall:
    """층 배치 **편집기** data(진입 **E**) — 서버 편집본 위의 재료. 「호기 정보」 창 칸 고치기
    재료(`sheetEdit` — 설비 마스터 표와 같은 칸 · 같은 잠금)와 그 탭의 이 편집기 · 이 epoch 판정
    (`sheetVerdict` 칸 확인 · `sheetRefused` 막힌 칸으로 거부한 적용)을 싣는다(지금 화면
    `_render_layout_editor` 와 같은 값)."""
    from capa_simulation.api import space_draft
    from capa_simulation.components.space_layout import space_legend_entries
    from capa_simulation.components.space_layout_editor import render_space_layout_editor
    from capa_simulation.equipment_scenario_activation import CANVAS_LOCK_REASON, ORDER_LOCK_REASON
    from capa_simulation.persistence.equipment_cache import load_layout_overlay_extent
    from capa_simulation.services.floor_layout_stack import raised_ids
    from capa_simulation.services.floor_state import selectable_floor_keys
    from capa_simulation.services.space_sheet_edit import sheet_edit_data

    made = floor_edit_inputs(context, key, draft)
    mode = made.edit_mode
    editor_key = floor_editor_key(key)
    grid = sheet_grid_context(context, made)
    user, tab = space_draft.who()
    with space_draft.STORE.tab_lock(user, tab):
        # 읽기만 한다 — 판정 메모는 칸 확인 · 막힌 적용이 세운다(편집기를 열기만 한 탭에 남기지
        # 않음).
        memo = space_draft.STORE.peek_sheet((user, tab))
        refused = _sheet_refused(memo, editor_key, made.epoch)
        verdict = _sheet_verdict(memo, editor_key, made.epoch)
    return _captured(
        render_space_layout_editor,
        key=editor_key,
        epoch=made.epoch,
        title=f"{key[0]} {key[1]}",
        inputs=made.inputs,
        canvas=made.canvas,
        floor=key,
        floors=selectable_floor_keys(context.floor_states, keep=key),
        marks=made.marks,
        group_labels=made.group_labels,
        new_unit=made.options,
        as_of=context.as_of,
        canvas_editable=mode.canvas,
        canvas_lock=None if mode.canvas else CANVAS_LOCK_REASON,
        overlay_extents=(
            load_layout_overlay_extent(context.database, *key).scenario_extents()
            if mode.canvas
            else ()
        ),
        order_editable=mode.order,
        order_lock=None if mode.order else ORDER_LOCK_REASON,
        raised=raised_ids(made.stack, made.marks),
        legend={"entries": space_legend_entries(None, choice=context.choice), "asOf": ""},
        pending_save=draft is not None and draft.has_changes(),
        sheet=made.sheet,
        sheet_edit=sheet_edit_data(
            made.sheet, made.frames[1], context=grid, locks=sheet_locks(context, made, grid, draft)
        ),
        sheet_refused=refused,
        sheet_verdict=verdict,
        on_sheet_check=_ignore,
        focus=None,
    )


# --------------------------------------------------------------------------- 「호기 정보」 창 칸
def sheet_grid_context(context: SpaceContext, made: FloorEditInputs) -> Any:
    """「호기 정보」 창 칸 고치기의 표 조건 — 지금 화면이 층 편집기 회차에 짓는
    `grid_context(session, session.save_basis(), edit_mode, latest_snapshot=…, floor_states=…,
    master=편집본, floor_canvases=편집본 캔버스, today=…)` 의 칸(잠금 글은 세션에서 — 낡음 · 일정
    없이 엶 · 배치 잠금, 동 · 층 고를 값, 캔버스 · 오늘). 창이 읽지 않는 칸(공식 자리 · 공식 일곱
    칸 · 출납 출발점)은 비워 둔다 — 칸 꼴 · 잠금 · 판정(`space_sheet_edit`)은 그 칸을 보지
    않는다."""
    from capa_simulation.components.equipment_data_workspace import (
        _stale_lock_message,
        stale_delete_lock,
    )
    from capa_simulation.equipment_scenario_activation import UNMERGED_LOCK_REASON
    from capa_simulation.services.equipment_grid import GridContext
    from capa_simulation.services.floor_state import floors_by_building, master_location_options

    session = context.session
    basis = session.save_basis()
    stale = basis is not None and basis.stale
    stale_lock: str | None = None
    if stale and basis is not None:
        stale_lock = _stale_lock_message(basis)
    elif session.unmerged:
        stale_lock = session.notice or UNMERGED_LOCK_REASON
    mode = made.edit_mode
    location = master_location_options(context.floor_states, made.frames[1])
    return GridContext(
        base=f"{context.snapshot.token}#1",
        scenario_name=basis.scenario_name if basis is not None else None,
        official=basis is None or basis.official_scenario,
        stale_lock=stale_lock,
        delete_lock=stale_delete_lock(basis) if stale and basis is not None else None,
        layout_lock=mode.master_tab_lock_reason if mode.layout == "locked" else None,
        new_rows_locked=stale or session.unmerged,
        location_options=(tuple(location[0]), tuple(location[1])) if location else None,
        floors_by_building=floors_by_building(context.floor_states),
        floor_canvases=dict(made.canvases),
        today=context.today,
    )


def sheet_locks(
    context: SpaceContext, made: FloorEditInputs, grid: Any, draft: SpaceDraft | None
) -> dict[str, tuple[str, ...]]:
    """창 줄 id(설비명) → 잠금 갈래 — 표와 같은 판정(`unit_lock_kinds` — 편집본 · 저장본 · 저장
    안 한 이름 바꿈, 지금 화면과 같은 인자)."""
    from capa_simulation.services.space_layout_edit import PendingRenames
    from capa_simulation.services.space_sheet_edit import unit_lock_kinds

    saved = draft.saved[1] if draft is not None else context.snapshot.equipment
    renames = draft.pending_renames() if draft is not None else PendingRenames()
    return unit_lock_kinds(grid, made.frames[1], saved, renames)


def _sheet_verdict(memo: Mapping[str, Any], editor_key: str, epoch: str) -> dict[str, Any] | None:
    """이 편집기 · 이 epoch 의 창 칸 「확인만」 판정(편집기 data `sheetVerdict`), 없으면 None —
    다른 epoch 의 판정은 버린다(지금 화면 `_sheet_verdict`). 그 탭 잠금 안에서 부른다."""
    value = memo.get("verdict")
    if not isinstance(value, Mapping):
        return None
    if value.get("editor") != editor_key or value.get("epoch") != epoch:
        if isinstance(memo, dict):
            memo.pop("verdict", None)
        return None
    return {
        "epoch": epoch,
        "mount": str(value.get("mount") or ""),
        "seq": int(value.get("seq") or 0),
        "blocked": list(value.get("blocked") or ()),
        "follow": list(value.get("follow") or ()),
    }


def _sheet_refused(memo: Mapping[str, Any], editor_key: str, epoch: str) -> dict[str, Any] | None:
    """이 편집기 · 이 epoch 의 막힌 창 칸 판정(편집기 data `sheetRefused`), 없으면 None — 다른
    epoch 의 판정은 버린다(새 도면에서는 고친 칸이 비었다 — 지금 화면 `_sheet_refused`)."""
    value = memo.get("refused")
    if not isinstance(value, Mapping):
        return None
    if value.get("editor") != editor_key or value.get("epoch") != epoch:
        if isinstance(memo, dict):
            memo.pop("refused", None)
        return None
    return {
        "epoch": epoch,
        "nonce": str(value.get("nonce")),
        "blocked": list(value.get("blocked") or ()),
        "follow": list(value.get("follow") or ()),
    }


def _sheet_check_is_new(
    memo: dict[str, Any], editor_key: str, epoch: str, mount: str, seq: int
) -> bool:
    """이 「확인만」 요청이 같은 편집기 · epoch · 마운트에서 처음 받는 뒤 seq 인가 — 참이면 그
    자리를 적는다(지금 `_sheet_check_is_new`). 마운트가 다르면 seq 가 처음부터 다시 오르므로
    견주지 않는다. 같은 seq 는 판정이 오지 않아 브라우저가 다시 보낸 요청이다(앞 판정이 메모에
    남아 있다)."""
    seen = memo.get("seen")
    if (
        isinstance(seen, Mapping)
        and seen.get("editor") == editor_key
        and seen.get("epoch") == epoch
        and seen.get("mount") == mount
    ):
        last = seen.get("seq")
        if isinstance(last, int) and not isinstance(last, bool) and seq <= last:
            return False
    memo["seen"] = {"editor": editor_key, "epoch": epoch, "mount": mount, "seq": seq}
    return True


def sheet_alerts(blocked: Sequence[Any], *, cause: str) -> list[dict[str, Any]]:
    """막힌 창 칸의 알림창 · Alarm 사건 `EQ-25` 표지 — 무엇을 · 어디서(「{설비명} {칸} {글} —
    {까닭}」, 지금 화면 `_alert_blocked_cells` 와 같은 글 · 계기 · 원본). 막힌 칸이 없으면 빈
    목록이다."""
    from capa_simulation import alerts
    from capa_simulation.api import alert_capture
    from capa_simulation.api.space_status import SCREEN, TITLE
    from capa_simulation.services.space_sheet_edit import blocked_line

    lines = [blocked_line(verdict) for verdict in blocked]
    if not lines:
        return []
    short = lines[0] if len(lines) == 1 else f"{lines[0]} 외 {len(lines) - 1}칸"
    with alert_capture.captured(TITLE, SCREEN):
        note = alerts.event_note(
            "EQ-25",
            text=short,
            full="「호기 정보」 창에서 고친 칸을 막았습니다.\n" + "\n".join(lines),
            cause=cause,
            detail=", ".join(sorted({verdict.rule for verdict in blocked})),
        )
    return [dict(note)]


def check_sheet_request(
    context: SpaceContext,
    key: FloorKey,
    payload: Mapping[str, Any],
    draft: SpaceDraft | None = None,
) -> dict[str, Any]:
    """창 칸 「확인만」 요청(편집기 트리거 `sheetCheck` — ``{"mount", "epoch", "seq", "base",
    "cells"}``)을 판정한다 — 지금 화면 `_dispatch_sheet_check` → `_check_sheet_request` 와 같은
    규칙.

    편집본은 고치지 않는다. 판정(`check_sheet_cells`, 표와 같은 인자)을 그 탭 메모에 두어 답
    (`verdict` — 편집기 data `sheetVerdict` 꼴)과 다음 편집기 data 에 싣고, **새로** 막힌 칸(같은
    편집기 · epoch · 마운트의 앞 판정에 없던 칸 · 글 · 규칙 — 앞 판정은 요청의 `base` 보다 뒤 seq 일
    때만 쓴다)만 `EQ-25` 표지(`alerts`)로 낸다. 그린 epoch 와 다른 요청(그 사이 편집본이 바뀜 —
    편집기가 새 epoch 로 다시 선다) · seq 가 정수가 아닌 요청은 버린다(판정 None). 같은 마운트에서
    이미 받은 seq 이하(판정이 오지 않아 다시 보낸 요청)는 다시 판정 · 알리지 않고 메모의 판정을
    돌려준다. 칸 꼴이 어긋난 요청도 조용히 버린다 — 「적용」 이 같은 판정을 한 번 더 한다."""
    from capa_simulation.api import space_draft
    from capa_simulation.components.space_layout import FLOOR_TABLE_COLUMNS
    from capa_simulation.services.space_sheet_edit import (
        blocked_keys,
        check_sheet_cells,
        parse_sheet_cells,
        sheet_ids_of,
        verdict_payload,
    )

    made = floor_edit_inputs(context, key, draft)
    editor_key = floor_editor_key(key)
    epoch = made.epoch
    seq = payload.get("seq")
    if payload.get("epoch") != epoch or not isinstance(seq, int) or isinstance(seq, bool):
        return {"verdict": None, "alerts": []}
    mount = payload.get("mount")
    mount_id = mount if isinstance(mount, str) else ""
    memo = space_draft.STORE.sheet_memo(space_draft.who())
    if not _sheet_check_is_new(memo, editor_key, epoch, mount_id, seq):
        return {"verdict": _sheet_verdict(memo, editor_key, epoch), "alerts": []}
    grid = sheet_grid_context(context, made)
    try:
        cells = parse_sheet_cells(payload.get("cells"), sheet_ids=sheet_ids_of(made.sheet))
        check = check_sheet_cells(
            made.frames[1],
            cells,
            columns=FLOOR_TABLE_COLUMNS,
            context=grid,
            locks=sheet_locks(context, made, grid, draft),
            floor_canvases=made.canvases,
            today=context.today,
        )
    except (ValueError, TypeError, KeyError):
        return {"verdict": _sheet_verdict(memo, editor_key, epoch), "alerts": []}
    previous = memo.get("verdict")
    base = payload.get("base", 0)
    since = base if isinstance(base, int) and not isinstance(base, bool) else 0
    seen = (
        blocked_keys(previous)
        if isinstance(previous, Mapping)
        and previous.get("editor") == editor_key
        and previous.get("epoch") == epoch
        and previous.get("mount", "") == mount_id
        and int(previous.get("seq") or 0) > since
        else frozenset()
    ) | _refused_keys(memo, editor_key, epoch, mount_id, since)
    fresh = [
        verdict
        for verdict in check.blocked
        if (verdict.cell.unit, verdict.cell.column, verdict.cell.text, verdict.rule) not in seen
    ]
    memo["verdict"] = {
        "editor": editor_key,
        "epoch": epoch,
        "mount": mount_id,
        "seq": seq,
        **verdict_payload(check),
        # 이 확인이 처음 알린 칸 — 화면이 이 확인 답을 기다리는 동안 「적용」 을 받아 알림을
        # 붙들었으면(`held`) 적용 거부가 이 칸을 「「적용」 누름」 으로
        # 알린다(`refuse_sheet_cells`).
        "fresh": [
            [verdict.cell.unit, verdict.cell.column, verdict.cell.text, verdict.rule]
            for verdict in fresh
        ],
    }
    return {
        "verdict": _sheet_verdict(memo, editor_key, epoch),
        "alerts": sheet_alerts(fresh, cause="「호기 정보」 칸 확정"),
    }


def _refused_keys(
    memo: Mapping[str, Any], editor_key: str, epoch: str, mount: str, since: int
) -> frozenset[tuple[str, str, str, str]]:
    """같은 편집기 · epoch 의 막힌 칸 적용 거부가 이미 알린 칸 — 그 거부 뒤에 닿은 앞 seq 확인(거부
    앞에 보냈으나 늦게 온 요청)이 같은 칸을 다시 알리지 않게 「이미 알린 칸」 에 더한다. 지금 화면은
    브라우저가 「적용」 때의 seq 까지 확인 기다림을 걷어 그 확인을 다시 보내지 않는다 — 서버만
    보아도 같게 지킨다. 거부가 기억한 seq(그때까지 받은 마지막 확인)가 요청의 `base`(칸이 0개가 된
    자리)보다 앞이면 그 사이에 칸을 비웠다 — 다시 친 같은 막힌 값은 다시 알린다. 다시 선 편집기(다른
    마운트)는 견주지 않는다(거부 앞에 받은 확인이 없었으면 마운트를 모른다 — 그때는 epoch 만 본다).
    """
    from capa_simulation.services.space_sheet_edit import blocked_keys

    refused = memo.get("refused")
    if (
        not isinstance(refused, Mapping)
        or refused.get("editor") != editor_key
        or refused.get("epoch") != epoch
        or str(refused.get("mount") or "") not in ("", mount)
        or int(refused.get("seq") or 0) < since
    ):
        return frozenset()
    return blocked_keys(refused)


def refuse_sheet_cells(
    key: FloorKey, epoch: str, check: Any, held: tuple[str, int] | None = None
) -> dict[str, Any]:
    """막힌 창 칸으로 적용을 거부한다(지금 화면 `_refuse_sheet_cells`) — 판정을 그 탭 메모에 두어
    같은 epoch 의 편집기가 막힌 칸을 빨갛게 짚고(고친 칸은 그대로), 칸 「확인만」 이 같은 칸 · 같은
    글로 이미 알린 칸은 빼고 `EQ-25` 를 낸다. 편집기 아래 글 없이 알림창 · Alarm 으로만 알린다
    (적용 거부 `FL-04` 를 내지 않는다). 그 탭 잠금 안에서 부른다.

    `held`(마운트, seq)는 화면이 그 확인 답을 기다리는 동안 「적용」 을 받아 확인의 알림을 붙든
    확인이다 — 그 확인이 처음 알린 칸은 「이미 알린 칸」 에서 빼 이 거부가 「「적용」 누름」 으로
    알린다. 지금 화면은 판정이 닿기 전에 누른 「적용」 이 확인과 한 회차에 합쳐 확인 트리거가
    사라지고 적용 거부가 알린다(두 앱 장면 w11-sp3 after-refused — 같은 글 한 줄, 계기 「「적용」
    누름」). 거부는 그때까지 받은 마지막 확인 seq · 마운트를 기억한다(`_refused_keys` — 늦게 온 앞
    seq 확인)."""
    import uuid

    from capa_simulation.api import space_draft
    from capa_simulation.services.space_sheet_edit import blocked_keys, verdict_payload

    editor_key = floor_editor_key(key)
    memo = space_draft.STORE.sheet_memo(space_draft.who())
    last = memo.get("seen")
    last_seen = (
        last
        if isinstance(last, Mapping)
        and last.get("editor") == editor_key
        and last.get("epoch") == epoch
        else {}
    )
    memo["refused"] = {
        "editor": editor_key,
        "epoch": epoch,
        "nonce": uuid.uuid4().hex[:12],
        "mount": str(last_seen.get("mount") or ""),
        "seq": int(last_seen.get("seq") or 0),
        **verdict_payload(check),
    }
    seen = blocked_keys(_sheet_verdict(memo, editor_key, epoch))
    verdict = memo.get("verdict")
    if (
        held is not None
        and isinstance(verdict, Mapping)
        and str(verdict.get("mount") or "") == held[0]
        and int(verdict.get("seq") or 0) == held[1]
    ):
        seen = seen - {
            (str(item[0]), str(item[1]), str(item[2]), str(item[3]))
            for item in verdict.get("fresh") or ()
            if isinstance(item, (list, tuple)) and len(item) == 4
        }
    fresh = [
        verdict
        for verdict in check.blocked
        if (verdict.cell.unit, verdict.cell.column, verdict.cell.text, verdict.rule) not in seen
    ]
    return {
        "accepted": False,
        "message": "",
        "draft": None,
        "sheetRefused": _sheet_refused(memo, editor_key, epoch),
        "alerts": sheet_alerts(fresh, cause="「적용」 누름"),
    }


class _SheetCellsRefused(Exception):
    """「호기 정보」 창에서 고친 칸이 막혀 적용 전체를 받지 않는다(`check_sheet_cells`) — 적용값
    검증의 `ValueError` 와 길을 나눈다(막힌 칸은 편집기에 빨간 칸으로 돌려준다)."""

    def __init__(self, check: Any) -> None:
        super().__init__("호기 정보 칸이 막혔습니다")
        self.check = check


def check_floor_apply(
    context: SpaceContext,
    key: FloorKey,
    payload: Mapping[str, Any],
    draft: SpaceDraft | None = None,
    held: tuple[str, int] | None = None,
) -> dict[str, Any]:
    """층 적용값을 지금 검증(`parse_editor_apply` → 잠금 → `apply_layout_edits` → 「호기 정보」
    창 칸 → 이름 바꿈 → 설비 마스터 준비 → 캔버스 안)으로 돌리고, 서버 편집본(`draft`)이 있으면
    지금 화면 적용 뒤의 반영과 같은 규칙으로 얹는다(없으면 검증만 — 어디에도 쓰지 않는다). 옛
    epoch 는 거절한다(화면의 「다시 서는 사이에 누른 적용」 과 같은 판정). 창 칸이 막히면 적용
    전체를 받지 않고 막힌 칸 판정(`sheetRefused`)과 `EQ-25` 를 돌려준다(`refuse_sheet_cells` —
    `held` 는 화면이 알림을 붙든 칸 확인)."""
    from capa_simulation.components.space_layout import FLOOR_TABLE_COLUMNS
    from capa_simulation.equipment_scenario_activation import CANVAS_LOCK_REASON, ORDER_LOCK_REASON
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.persistence.equipment_cache import load_layout_overlay_extent
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.equipment_validation import (
        prepare_downtime_for_prepared_equipment,
        prepare_equipment_master,
        require_floor_inside_canvas,
    )
    from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_label
    from capa_simulation.services.floor_layout_profile import (
        DEFAULT_CANVAS_HEIGHT,
        DEFAULT_CANVAS_WIDTH,
    )
    from capa_simulation.services.space_layout_edit import (
        apply_layout_edits,
        apply_name_changes,
        module_group_sizes,
        next_group_labels,
        parse_editor_apply,
        reserved_names,
    )
    from capa_simulation.services.space_sheet_edit import check_sheet_cells, sheet_ids_of

    made = floor_edit_inputs(context, key, draft)
    if payload.get("epoch") != made.epoch:
        return _refused("편집기가 새 값으로 다시 서는 사이에 누른 적용이라 반영하지 않았습니다.")
    mode = made.edit_mode
    master_frame = made.frames[1]
    try:
        applied = parse_editor_apply(
            payload,
            editor_ids={str(item["id"]) for item in made.inputs.items},
            master_ids=set(master_frame[EQUIPMENT_ID_COLUMN].dropna().astype(str).str.strip()),
            floor=key,
            floors=FLOOR_KEYS,
            canvas=made.canvas,
            unit_options=made.options,
            editor_groups={str(item["group"]) for item in made.inputs.items if item.get("group")},
            editor_items=made.inputs.items,
            editor_ghosts=made.inputs.ghosts,
            reserved=reserved_names(
                context.snapshot.equipment,
                master_frame,
                made.frames[2],
                draft.pending_renames() if draft is not None else None,
            ),
            sheet_ids=sheet_ids_of(made.sheet),
            current_marks=made.marks,
        )
        if applied.stack is not None and not mode.order:
            raise ValueError(ORDER_LOCK_REASON)
        if applied.created and not mode.new_units:
            raise ValueError(mode.new_unit_reason or "새 호기를 넣지 않습니다.")
        if applied.canvas is not None and not mode.canvas:
            raise ValueError(CANVAS_LOCK_REASON)
        if applied.canvas is not None:
            behind = load_layout_overlay_extent(context.database, *key).scenarios_outside(
                applied.canvas
            )
            if behind:
                raise ValueError(overlay_canvas_message(applied.canvas, behind))
        next_canvases = {**made.canvases, **({key: applied.canvas} if applied.canvas else {})}
        master = apply_layout_edits(
            master_frame,
            applied,
            floor=key,
            canvases=next_canvases,
            default_canvas=(DEFAULT_CANVAS_WIDTH, DEFAULT_CANVAS_HEIGHT),
        )
        # 「호기 정보」 창에서 고친 칸 — 설비 마스터 표와 같은 다듬기 · 잠금 · 묶음 같이 쓰기 · 규칙
        # (표와 같은 인자 — 캔버스 · 오늘). 칸은 옛 이름(편집기에 실린 이름)으로 오므로 이름
        # 바꿈보다 앞이다. 막힌 칸이 있으면 적용 전체를 받지 않는다(지금 화면과 같은 자리).
        sheet_check = None
        if applied.cells:
            grid = sheet_grid_context(context, made)
            sheet_check = check_sheet_cells(
                master,
                applied.cells,
                columns=FLOOR_TABLE_COLUMNS,
                context=grid,
                locks=sheet_locks(context, made, grid, draft),
                floor_canvases=next_canvases,
                today=context.today,
            )
            if not sheet_check.ok:
                raise _SheetCellsRefused(sheet_check)
            master = sheet_check.master
        master, downtime = apply_name_changes(master, made.frames[2], applied.renames)
        prepared = prepare_equipment_master(master)
        require_floor_inside_canvas(prepared, key, next_canvases)
        if applied.renames:
            prepare_downtime_for_prepared_equipment(downtime, prepared)
        sizes = module_group_sizes(made.inputs.items, made.inputs.ghosts)
        next_labels = next_group_labels(made.group_labels, applied, sizes)
    except _SheetCellsRefused as refused:
        return refuse_sheet_cells(key, made.epoch, refused.check, held)
    except ValueError as error:
        return _refused(f"적용하지 못했습니다: {bootstrap_error_message(error)}")
    shape = {
        "floor": floor_label(key),
        "changes": len(applied.changes),
        "hiddenMoves": len(applied.hidden_moves),
        "created": [unit.unit_id for unit in applied.created],
        "renames": len(applied.renames),
        "movedTo": sorted(
            {floor_label(c.move_to) for c in applied.changes if c.move_to is not None}
        ),
        "canvas": list(applied.canvas) if applied.canvas is not None else None,
        "marks": len(applied.marks) if applied.marks is not None else None,
        "groupLabels": next_labels if next_labels != made.group_labels else None,
        "stack": applied.stack is not None,
    }
    if draft is None:
        return {
            "accepted": True,
            "message": (
                f"{floor_label(key)} 배치를 편집본 꼴로 받았습니다 — 시험 빌드라 저장하지 않습니다."
            ),
            "draft": shape,
        }
    from capa_simulation.api.space_draft import stage_floor_apply

    message = stage_floor_apply(
        context,
        draft,
        made,
        applied,
        master=master,
        downtime=downtime,
        next_labels=next_labels,
        sizes=sizes,
        sheet_check=sheet_check,
    )
    return {
        "accepted": True,
        "message": message,
        "draft": shape,
        "draftId": draft.draft_id,
        "generation": draft.generation,
    }


def check_fab_apply(
    context: SpaceContext, payload: Mapping[str, Any], draft: SpaceDraft | None = None
) -> dict[str, Any]:
    """FAB 적용값을 지금 검증(`parse_fab_editor_apply` → 요소 · 캔버스 맞춤)으로 돌리고, 서버
    편집본이 있으면 FAB 대기분에 얹는다(없으면 검증만)."""
    from capa_simulation.page_bootstrap import bootstrap_error_message
    from capa_simulation.services.fab_layout import (
        parse_fab_editor_apply,
        prepare_fab_layout_marks,
        require_fab_layout_fits,
    )

    if not _edit_mode(context, draft).fab:
        return _refused("FAB 배치는 공식 설비 시나리오에서만 고칩니다.")
    canvas, marks, stored_canvas, stored_marks, base = _fab_drawing(context, draft)
    if payload.get("epoch") != _fab_edit_epoch(canvas, marks, stored_canvas, stored_marks):
        return _refused(
            "그 사이 FAB 도면이 바뀌어(예: 다른 화면에서 저장) 편집기를 새 값으로 다시 "
            "불러왔습니다. 방금 누른 적용은 반영하지 않았으니 다시 고친 뒤 적용하세요."
        )
    try:
        applied = parse_fab_editor_apply(payload, canvas)
        next_canvas = applied.canvas or canvas
        next_marks = applied.marks if applied.marks is not None else marks
        if applied.marks is None:
            prepare_fab_layout_marks([mark.editor_payload() for mark in next_marks], next_canvas)
        require_fab_layout_fits(next_canvas, next_marks)
    except ValueError as error:
        return _refused(f"적용하지 못했습니다: {bootstrap_error_message(error)}")
    shape = {
        "floor": "FAB",
        "canvas": list(applied.canvas) if applied.canvas is not None else None,
        "marks": len(applied.marks) if applied.marks is not None else None,
    }
    if draft is None:
        return {
            "accepted": True,
            "message": "FAB 배치를 편집본 꼴로 받았습니다 — 시험 빌드라 저장하지 않습니다.",
            "draft": shape,
        }
    from capa_simulation.api.space_draft import stage_fab_apply

    message = stage_fab_apply(
        draft,
        next_canvas=(float(next_canvas[0]), float(next_canvas[1])),
        next_marks=tuple(next_marks),
        stored_canvas=(float(stored_canvas[0]), float(stored_canvas[1])),
        stored_marks=stored_marks,
        base=base,
    )
    return {
        "accepted": True,
        "message": message,
        "draft": shape,
        "draftId": draft.draft_id,
        "generation": draft.generation,
    }


def _refused(message: str) -> dict[str, Any]:
    """적용 거절 답 — 글은 맨 글로(지금 화면은 마크다운으로 그려 막은 역빗금 「10\\~400」 이 보이지
    않는다 — 새 알림 칸은 마크다운을 안 그린다)."""
    from capa_simulation.api.space_draft import plain_text

    return {"accepted": False, "message": plain_text(message), "draft": None}


def overlay_canvas_message(canvas: tuple[float, float], names: Sequence[str]) -> str:
    """적용이 보낸 캔버스가 다른 가정 설비 시나리오의 이 층 배치 차이보다 작을 때의 거부 글 — 지금
    화면 `_overlay_canvas_message` 와 같은 글(이름은 맨 글 「…」 — 새 알림 칸은 마크다운을 안
    그린다)."""
    shown = " · ".join(f"「{name}」" for name in names)
    return (
        f"캔버스 {canvas[0]:g} × {canvas[1]:g} 밖에 가정 설비 시나리오 {shown} 배치가 남습니다 — "
        "그 배치보다 작게 줄이지 않습니다."
    )


# --------------------------------------------------------------------------- 창구
def equipment_database() -> str:
    """이 요청이 여는 설비 DB — 부를 때의 `settings.EQUIPMENT_DUCKDB_PATH`(`host.use_data_dir`).

    기동 때 DB 폴더를 받지 않았으면 다른 창구처럼 503 으로 거절한다(`app.database()` — 지금 앱의
    `data/` 로 떨어지지 않는다, 결정 1)."""
    from capa_simulation import settings
    from capa_simulation.api import calc_entry
    from capa_simulation.api.app import database

    try:
        database()
    except calc_entry.SourceError as error:
        raise SpaceRequestError(error.status, error.code, error.message) from error
    return str(settings.EQUIPMENT_DUCKDB_PATH.resolve())


# 질의 `today` 로 업무 「오늘」 을 바꾸는 스위치 — 지문 대조(같은 날로 두 판을 견줌) · 시험 판에서만
# 켠다. 꺼져 있으면(운영) 질의 `today` 는 버리고 서버 오늘을 쓴다 — 지금 앱에는 「오늘」 을 바꾸는
# 길이 없다.
TODAY_QUERY_ENV: Final = "CAPA_WEB_TODAY_QUERY"


def _business_today() -> date:
    """요청의 업무 오늘(`app.business_today` — 응답 머리와 같은 값)."""
    from capa_simulation.api.app import business_today

    return business_today()


def _requested_today(raw: str | None) -> date | None:
    """질의 `today` — 스위치(`CAPA_WEB_TODAY_QUERY=1`)가 켜졌을 때만 받는다."""
    import os

    if os.environ.get(TODAY_QUERY_ENV, "").strip() != "1":
        return None
    return parse_day(raw, name="today")


def _context_from(request: Request, *, editing: bool = False) -> SpaceContext:
    """요청의 문맥 — `editing` 은 배치 편집기 · 적용 요청이다(그룹 없는 색 기준이 쉰다). 구현 중
    화면 등급이 없는 사람이 새 색 기준으로 보기를 청하면 여기서 막는다
    (`space_live.admitted_basis`)."""
    from capa_simulation.api import space_live

    query = request.query_params
    resting = editing or query.get("editing") == "1"
    basis = space_live.admitted_basis(query.get("basis") or None, resting=resting)
    context = open_context(
        equipment_database(),
        today=_requested_today(query.get("today")),
        as_of=parse_day(query.get("asOf"), name="asOf"),
        basis=basis,
        off_groups=frozenset(word for word in query.getlist("off") if word),
        shared=tuple(word for word in query.getlist("process") if word),
        editing=resting,
    )
    context.extras["query"] = {name: query.get(name) for name in query}
    return context


def _floors_meta(context: SpaceContext, *, keep: FloorKey | None) -> list[dict[str, Any]]:
    """층 재료 — FAB 의 층 30개 차례 · 비활성 여부 · 「층 바로 가기」 에 서는가(`selectable` — 사용
    층과 지금 연 층, 화면 `selectable_floor_keys(keep=연 층)` 과 같다)."""
    from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_label, floor_param
    from capa_simulation.services.floor_state import selectable_floor_keys

    inactive = context.floor_states.inactive
    selectable = set(selectable_floor_keys(context.floor_states, keep=keep))
    return [
        {
            "label": floor_label(key),
            "param": floor_param(key),
            "inactive": key in inactive,
            "selectable": key in selectable,
        }
        for key in FLOOR_KEYS
    ]


def _edit_toggle(context: SpaceContext, *, scope: str) -> dict[str, Any]:
    """「배치 편집」 토글 — 층 · FAB 이 따로다. 저장 등급이 아니면 세우지 않고(`visible` 거짓),
    잠기면 끈 채 꺼진 칸이고 풍선이 까닭이다(까닭이 없으면 빈 글 — 화면도 풍선 없이 꺼진다)."""
    from capa_simulation.equipment_scenario_activation import FAB_LOCK_REASON

    mode = _edit_mode(context)
    if scope == "fab":
        return {
            "label": EDIT_LABEL,
            "help": FAB_EDIT_HELP,
            "lock": None if mode.fab else FAB_LOCK_REASON,
            "visible": _can_edit_layout(),
        }
    return {
        "label": EDIT_LABEL,
        "help": FLOOR_EDIT_HELP,
        "lock": None if mode.layout_editable else (mode.lock_reason or ""),
        "visible": _can_edit_layout(),
    }


def compare_lock(context: SpaceContext, *, editing: bool) -> str | None:
    """「공식과 견주기」 를 켤 수 없는 까닭(켤 수 있으면 None) — 화면 `_compare_lock_reason` 과 같은
    차례 — 호기 없는 화면은 지금 화면처럼 샘플 갈래 글이다(스위치를 끈 모습도 그 갈래)."""
    from capa_simulation.api.space_no_fleet import SAMPLE_COMPARE_LOCK

    if context.no_fleet:
        return SAMPLE_COMPARE_LOCK
    session = context.session
    if session.unmerged or session.snapshot is None:
        return "일정 없이 연 세션이라 공식과 견줄 배치가 없습니다."
    if not session.snapshot.layout_official_places:
        if session.is_assumption:
            return "이 설비 시나리오의 호기 배치는 공식과 같습니다."
        return "공식 배치를 보는 중입니다 — 가정 설비 시나리오를 고르면 공식과 견줍니다."
    if editing:
        return "배치 편집 중에는 견주지 않습니다 — 편집을 끄면 다시 켤 수 있습니다."
    return None


def _toggles(context: SpaceContext, *, scope: str, editing: bool) -> dict[str, Any]:
    """도면 상자 토글 둘의 이름 · 풍선 · 잠김 까닭 — 잠긴 토글은 끈 채 꺼진 칸으로 서고 풍선이
    까닭이다(화면과 같음). 층 배치 편집 중이면 견주기 · 반입 일정 모두 잠근다."""
    arrival_lock = ARRIVAL_FAB_LOCK if scope == "fab" else ARRIVAL_EDIT_LOCK if editing else None
    return {
        "edit": _edit_toggle(context, scope=scope),
        "compare": {
            "label": COMPARE_LABEL,
            "help": COMPARE_HELP,
            "lock": compare_lock(context, editing=scope == "floor" and editing),
        },
        "arrival": {"label": ARRIVAL_LABEL, "help": ARRIVAL_HELP, "lock": arrival_lock},
    }


# 지금 화면 글(`app_pages/space_status.py` `LAYOUT_LOCK_MARK` · `FAST_FORWARD_MARK` ·
# `_render_switch_to_official` · `_render_edit_lock_line`).
LOCK_MARK: Final = ("lock", "배치 잠김")
FAST_FORWARD_MARK: Final = ("fast_forward", "최신 일정에 저장")
SWITCH_OFFICIAL_LABEL: Final = "공식으로 바꾸기"
SWITCH_OFFICIAL_HELP: Final = (
    "세션의 설비 시나리오를 공식으로 옮깁니다 — 가용설비 현황·필요 단축 일정도 공식을 봅니다. "
    "저장하지 않은 S.PKG FAB 전체 배치는 남습니다."
)
SWITCH_OFFICIAL_DONE: Final = "공식 설비 시나리오를 불러왔습니다."
DISCARD_LABEL: Final = "변경을 버리고 불러오기"
DISCARD_CHECK_HELP: Final = "「변경을 버리고 불러오기」 를 체크하면 풀립니다."


def session_line(context: SpaceContext, *, scope: str) -> dict[str, Any]:
    """「Space 도면」 상자 `배치 편집` 밑의 세션 줄 — 층 배치 편집이 잠긴 회차의 표지 한 마디(+
    「최신 rM 불러오기」), 또는 배치 빨리 감기 표지(화면 `_render_edit_lock_line` — 저장 등급만),
    그리고 가정 설비 시나리오 FAB 의 「공식으로 바꾸기」(화면 `_render_switch_to_official` — 모두).
    옮길 쌍(`target`)은 브라우저가 고른 쌍으로 싣고(결정 7) 모든 창구가 따른다."""
    from capa_simulation.components.equipment_scenario_status import equipment_value_label
    from capa_simulation.services.korean_particle import object_particle, with_direction_particle

    session = context.session
    line: dict[str, Any] = {
        "mark": None,
        "action": None,
        "official": None,
        "discard": {"label": DISCARD_LABEL, "help": DISCARD_CHECK_HELP},
    }
    mode = _edit_mode(context)
    # 호기 없는 화면은 잠금 줄을 세우지 않는다(지금 `buffer_frames is not None and …`).
    if _can_edit_layout() and not context.no_fleet:
        if not mode.layout_editable and mode.lock_reason:
            line["mark"] = {"icon": LOCK_MARK[0], "text": LOCK_MARK[1], "help": mode.lock_reason}
            if mode.lock_action == "latest" and session.scenario is not None:
                latest = session.latest_revision_no
                place = f"「{equipment_value_label(session)}」"
                line["action"] = {
                    "label": f"최신 r{latest} 불러오기",
                    "help": (
                        f"세션을 {place} 에서 그 시나리오의 최신 "
                        f"{with_direction_particle(f'r{latest}')} 옮깁니다."
                    ),
                    "target": {
                        "scenario": session.scenario.equipment_scenario_id,
                        "revision": session.scenario.latest_schedule_revision_id,
                    },
                    "done": (
                        f"최신 r{latest}{object_particle(f'r{latest}')} 불러왔습니다 — 배치 "
                        "편집을 할 수 있습니다."
                    ),
                }
        elif mode.notice:
            line["mark"] = {
                "icon": FAST_FORWARD_MARK[0],
                "text": FAST_FORWARD_MARK[1],
                "help": mode.notice,
            }
    if scope == "fab" and session.is_assumption and not session.unmerged:
        release = session.catalog.latest_release
        official = session.catalog.scenario(session.official_scenario_id)
        target = (
            (release.equipment_scenario_id, release.schedule_revision_id)
            if release is not None
            else (official.equipment_scenario_id, official.latest_schedule_revision_id)
            if official is not None
            else ("", None)
        )
        line["official"] = {
            "label": SWITCH_OFFICIAL_LABEL,
            "help": SWITCH_OFFICIAL_HELP if target[0] else "옮겨 갈 설비 시나리오가 없습니다.",
            "target": {"scenario": target[0], "revision": target[1]} if target[0] else None,
            "done": SWITCH_OFFICIAL_DONE,
        }
    return line


def session_stamp(session: EquipmentSession) -> str:
    """설비 세션 표지(짧은 해시) — 그 쌍의 저장본 토큰 · 최신 공식 발행 · 시나리오마다 최신
    일정 리비전 · 배치 지문. 남이 저장 · 발행하면 바뀐다(지금 화면은 회차마다 목록을 다시 읽어
    다음 누름에 「배치 잠김」 · 세션 줄이 선다 — `load_equipment_scenario_catalog` 의 DB stat
    확인). 화면이 누름 · 키 입력 때 이 표지만 물어 바뀌었으면 Space 를 다시 받는다."""
    from capa_simulation.components.equipment_data_workspace import revision_token

    catalog = session.catalog
    release = catalog.latest_release
    parts: list[str] = [
        str(session.scenario_id),
        str(session.schedule_revision_id),
        revision_token(session.snapshot) if session.snapshot is not None else "",
        f"{release.schedule_revision_id}:{release.release_no}" if release is not None else "",
    ]
    parts.extend(
        f"{item.equipment_scenario_id}:{item.latest_schedule_revision_id}:{item.latest_layout_hash}"
        for item in catalog.scenarios
    )
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def _meta(
    context: SpaceContext, *, scope: str, editing: bool, floor: FloorKey | None = None
) -> dict[str, Any]:
    return {
        "stamp": session_stamp(context.session),
        "today": context.today.isoformat(),
        "asOf": context.as_of.isoformat(),
        "asOfRange": [day.isoformat() for day in context.as_of_bounds],
        "basis": context.choice.basis,
        "scenario": context.session.label(),
        "floors": _floors_meta(context, keep=floor),
        "floorJump": FLOOR_JUMP_LABEL,
        "toggles": _toggles(context, scope=scope, editing=editing),
        "session": session_line(context, scope=scope),
    }


def _answer(handler: Callable[[Request], dict[str, Any]], request: Request) -> JSONResponse:
    """창구 공통 — 질의 `theme=light|dark` 로 이 스레드의 테마를 못박고(편집기 팔레트 · 범례 색은
    서버가 굽는다 — 그림 창구와 같은 `pinned_mode`) 거절은 상태 코드 · 짧은 글로 낸다."""
    _warm_imports()
    from capa_simulation.api.app import envelope, refusal
    from capa_simulation.design.theme import pinned_mode

    mode: Literal["light", "dark"] = (
        "dark" if request.query_params.get("theme") == "dark" else "light"
    )
    try:
        with pinned_mode(mode):
            return envelope(handler(request))
    except SpaceRequestError as error:
        return refusal(error.status, error.code, error.message)


def stamp_route(request: Request) -> JSONResponse:
    """설비 세션 표지만 — 화면이 누름 · 키 입력 때 물어 남의 저장 · 발행을 다음 누름에 알아챈다
    (도면 묶음보다 가볍다 — 저장본 · 목록 읽기는 캐시가 DB stat 으로 지킨다)."""

    def handle(_request: Request) -> dict[str, Any]:
        return {"stamp": session_stamp(open_session(equipment_database()))}

    return _answer(handle, request)


def assets_route(request: Request) -> JSONResponse:
    """부품 등록 글 — html · css · 지문 · 모듈 주소(js 글은 그 주소가 낸다)."""

    def handle(_request: Request) -> dict[str, Any]:
        assets = editor_assets()
        return {
            "html": assets["html"],
            "css": assets["css"],
            "digest": assets["digest"],
            "module": module_path(assets["digest"]),
        }

    return _answer(handle, request)


def flags_route(request: Request) -> JSONResponse:
    """React 판 섬 켬 깃발(`ISLAND_FLAGS`) — 섬 덮개가 모듈을 부를 때 한 번 받아 섬 data 에
    얹는다(DB 를 열지 않는다)."""

    def handle(_request: Request) -> dict[str, Any]:
        return dict(ISLAND_FLAGS)

    return _answer(handle, request)


# 지문 붙은 주소의 글은 바뀌지 않는다 — 브라우저가 오래 쥔다(창구 기본 `no-store` 대신).
MODULE_CACHE_CONTROL: Final = "public, max-age=31536000, immutable"


def module_route(request: Request) -> Response:
    """등록 js(모듈 글) — 같은 출처 `text/javascript`. 지금 지문이 아니면 404(옛 주소)."""
    _warm_imports()
    from starlette.responses import Response

    from capa_simulation.api.app import refusal

    assets = editor_assets()
    if str(request.path_params["digest"]) != assets["digest"]:
        return refusal(
            404, "stale_module", "지금 판의 편집기 모듈이 아닙니다 — 화면을 새로 엽니다."
        )
    return Response(
        assets["js"],
        media_type="text/javascript; charset=utf-8",
        headers={"Cache-Control": MODULE_CACHE_CONTROL},
    )


def _opened(context: SpaceContext, *, create: bool) -> tuple[SpaceDraft | None, str | None]:
    """이 요청의 서버 편집본과, 남의 저장으로 버린 편집이 있었으면 그 알림 글(지금 버림 알림
    `discarded_notice` 와 같은 글 — 가정 배치 다시 얹기 수 · 빠진 호기 · 버린 이름 바꿈). 이 탭이
    다른 쌍에 저장 안 한 설비 편집을 쥐고 있으면 쓰는 요청(`create`)은 409(지금
    `select_equipment_scenario` 의 거절 글), 읽는 요청은 편집본 없이 그린다."""
    from capa_simulation.api.space_draft import UNSAVED_SWITCH_REFUSAL, open_draft
    from capa_simulation.api.space_no_fleet import fab_only

    opened = open_draft(context, create=create)
    if opened.blocked and create:
        raise SpaceRequestError(409, "unsaved_elsewhere", UNSAVED_SWITCH_REFUSAL)
    # 읽는 요청은 호기 없는 화면이면 FAB 대기분만 본다(저장 안 한 배치 표지 · 편집기 시작점).
    draft = opened.draft if create else fab_only(context, opened.draft)
    return draft, (opened.note if opened.rebuilt else None)


def _rebuilt_short(draft: SpaceDraft | None, rebuilt: str | None) -> str | None:
    """버림 알림의 알림창 짧은 글(지금 `EQ-05` text) — 알림이 있을 때만."""
    return draft.rebuilt_short if draft is not None and rebuilt is not None else None


def _draft_meta(draft: SpaceDraft | None, rebuilt: str | None) -> dict[str, Any]:
    return {
        "pending": draft is not None and draft.has_changes(),
        "draftId": draft.draft_id if draft is not None else None,
        "generation": draft.generation if draft is not None else 0,
        "rebuilt": rebuilt,
        "rebuiltShort": _rebuilt_short(draft, rebuilt),
    }


# 지금 화면 글(`app_pages/space_status.py` `INACTIVE_FLOOR_HELP` · `_search_hidden`).
INACTIVE_FLOOR_HELP: Final = (
    "FAB 도면·층 바로 가기·「다른 층으로 보내기」에서 빠집니다. 호기는 그대로이고 FAB 전체 층 목록 "
    "표의 「사용 편집」에서 다시 켭니다."
)


def _floor_notes(context: SpaceContext, key: FloorKey) -> dict[str, Any]:
    """층 상세 머리 재료 — 비활성 층 배너(표지 · 사유 · 풍선)와 「설비 찾기」 맞춤이 숨은 날의 안내
    낱말(`_search_hidden` — 알림창 한 마디)."""
    from capa_simulation.services.fab_layout import floor_label
    from capa_simulation.services.floor_state import inactive_label

    reason = context.floor_states.reason_of(key)
    return {
        "inactive": (
            {"mark": "비활성 층", "reason": inactive_label(reason), "help": INACTIVE_FLOOR_HELP}
            if reason is not None
            else None
        ),
        "focusHidden": {
            "where": f"{floor_label(key)} · {context.as_of.isoformat()}에",
            "covered": "겹쳐 숨긴 반입 예정",
            "hidden": "도면에 보이지 않음",
        },
    }


def _focus(request: Request) -> dict[str, str] | None:
    """질의 `focus` · `focusToken` — 「설비 찾기」 로 연 층의 맞춤 대상(한 번)."""
    unit = request.query_params.get("focus")
    token = request.query_params.get("focusToken")
    if not unit or not token or len(unit) > 200 or len(token) > 64:
        return None
    return {"id": unit, "token": token}


def floor_view_route(request: Request) -> JSONResponse:
    """층 상세 보기 data — 질의 `asOf` · `basis` · `off`(끈 그룹) · `compare=1` · `arrival=1` ·
    `focus` · `focusToken` · `seed`(가상 값)(스위치 판은 `today` · `now` 도)."""

    def handle(request: Request) -> dict[str, Any]:
        from capa_simulation.api import space_live

        key = parse_floor(str(request.path_params["floor"]))
        context = _context_from(request)
        draft, rebuilt = _opened(context, create=False)
        query = request.query_params
        call = floor_view(
            context,
            key,
            compare=query.get("compare") == "1",
            arrival=query.get("arrival") == "1",
            pending_save=draft is not None and draft.has_changes(),
            focus=_focus(request),
        )
        meta = _meta(context, scope="floor", editing=False, floor=key)
        return {
            "editor": call.payload(),
            "meta": {
                **meta,
                **_draft_meta(draft, rebuilt),
                **_floor_notes(context, key),
                "layer": _floor_layer_meta(context),
                "live": space_live.meta(context),
            },
        }

    return _answer(handle, request)


def _floor_layer_meta(context: SpaceContext) -> dict[str, Any] | None:
    """층 보기 응답의 필요 단축 칸 — 층 칸 · 칩을 풀었나 · 못 칠한 자리(켠 요청만)."""
    from capa_simulation.api import space_layer

    loaded = space_layer.load(context)
    if loaded is None:
        return None
    parts = context.extras.get("floor_layer")
    return {
        "panel": parts.panel if parts is not None else None,
        "released": bool(parts.released) if parts is not None else False,
        "picked": parts.picked if parts is not None else None,
        "stop": space_layer.stop_view(loaded),
    }


def fab_view_route(request: Request) -> JSONResponse:
    """FAB 전체 보기 data — 질의 `asOf` · `basis` · `compare=1` · `seed`(· 스위치 판 `today` ·
    `now`)."""

    def handle(request: Request) -> dict[str, Any]:
        from capa_simulation.api import space_live

        context = _context_from(request)
        draft, rebuilt = _opened(context, create=False)
        call = fab_view(
            context,
            compare=request.query_params.get("compare") == "1",
            pending_save=draft is not None and draft.has_changes(),
        )
        meta = _meta(context, scope="fab", editing=False)
        return {
            "editor": call.payload(),
            "meta": {
                **meta,
                **_draft_meta(draft, rebuilt),
                "live": space_live.meta(context),
            },
        }

    return _answer(handle, request)


def floor_editor_route(request: Request) -> JSONResponse:
    """층 배치 편집기 data — 서버 편집본 위(질의 `asOf` · `basis` · `off` · 스위치 판 `today`)."""

    def handle(request: Request) -> dict[str, Any]:
        key = parse_floor(str(request.path_params["floor"]))
        context = _context_from(request, editing=True)
        draft, rebuilt = _opened(context, create=False)
        mode = _edit_mode(context, draft)
        if not mode.layout_editable:
            # 편집을 켠 채 둔 살려 둔 탭이 그 사이 잠긴 쌍(남이 그 시나리오에 다른 배치를
            # 저장)을 묻는다 — 거절(409) 대신 편집기 없이 잠김 까닭을 실어 화면이 편집을 끄고
            # 보기로 다시 받게 한다(지금 화면은 잠기면 「배치 편집」 을 끈 채 꺼진 칸으로 세운다).
            meta = _meta(context, scope="floor", editing=False, floor=key)
            return {
                "editor": None,
                "meta": {
                    **meta,
                    **_draft_meta(draft, rebuilt),
                    **_floor_notes(context, key),
                    "editLocked": mode.lock_reason or "배치를 고칠 수 없습니다.",
                },
            }
        call = floor_editor(context, key, draft)
        meta = _meta(context, scope="floor", editing=True, floor=key)
        # 낡은 세션(공식 시나리오 · 배치 빨리 감기)은 새 호기 폼만 끈다 — 편집기 위 한 줄(지금 화면
        # `:material/lock_clock:` 캡션 — 이름은 맨 글)이 그 까닭이다.
        new_unit_lock = None if mode.new_units else mode.new_unit_reason
        return {
            "editor": call.payload(),
            "meta": {
                **meta,
                **_draft_meta(draft, rebuilt),
                **_floor_notes(context, key),
                "newUnitLock": new_unit_lock or None,
            },
        }

    return _answer(handle, request)


def fab_editor_route(request: Request) -> JSONResponse:
    """FAB 전체 편집기 data — 서버 편집본의 FAB 대기분 위."""

    def handle(request: Request) -> dict[str, Any]:
        context = _context_from(request, editing=True)
        draft, rebuilt = _opened(context, create=False)
        call = fab_editor(context, draft)
        meta = _meta(context, scope="fab", editing=True)
        return {"editor": call.payload(), "meta": {**meta, **_draft_meta(draft, rebuilt)}}

    return _answer(handle, request)


async def _payload(
    request: Request,
    *,
    not_json: str = "적용값이 JSON 이 아닙니다.",
    not_object: tuple[str, str] = ("bad_apply", "적용값은 객체입니다."),
) -> Mapping[str, Any]:
    import json

    try:
        body = json.loads(await request.body() or b"null")
    except ValueError as error:
        raise SpaceRequestError(422, "bad_json", not_json) from error
    if not isinstance(body, Mapping):
        raise SpaceRequestError(422, *not_object)
    return body


def print_note(key: FloorKey, payload: Mapping[str, Any]) -> dict[str, Any]:
    """「레이아웃 인쇄」 알림 — 편집기가 보낸 `printNote`(``{"epoch", "hidden", "minPt"}`` ·
    ``{"epoch", "failed"}``)를 지금 화면 콜백(`_print_note`)과 같은 글(`print_note_text`) · 종류
    (인쇄 문서를 짓지 못했으면 오류, 그 밖은 안내) · 알림 코드(`queue_flash` 의 종류별 기본
    `alerts.FLASH_CODES`)로 낸다. 알릴 것이 없는 값은 글 · 코드가 None 이다. 옛 epoch 값 버리기
    (`_dispatch_print_note`)는 그린 epoch 를 쥔 브라우저가 맡는다."""
    from capa_simulation import alerts
    from capa_simulation.components.space_layout_editor import print_note_text

    text = print_note_text(key, payload)
    kind: Literal["error", "info"] = "error" if payload.get("failed") is True else "info"
    return {
        "text": text,
        "kind": kind,
        "code": alerts.FLASH_CODES[kind] if text else None,
    }


def _floor_print_note(request: Request, payload: Mapping[str, Any]) -> dict[str, Any]:
    _warm_imports()
    return print_note(parse_floor(str(request.path_params["floor"])), payload)


async def floor_print_note_route(request: Request) -> JSONResponse:
    """층 보기 「레이아웃 인쇄」 알림 글 — 쓰기 없음(지금 화면도 알림창 · Alarm 한 마디뿐이다)."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope, refusal

    try:
        payload = await _payload(
            request,
            not_json="인쇄 알림값이 JSON 이 아닙니다.",
            not_object=("bad_print_note", "인쇄 알림값은 객체입니다."),
        )
        answer = await run_in_threadpool(_floor_print_note, request, payload)
    except SpaceRequestError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(answer)


def _apply_notes(
    context: SpaceContext, draft: SpaceDraft | None, answer: Mapping[str, Any]
) -> dict[str, Any]:
    """받은 적용 답에 싣는 상태 알림(`alerts` — 얹은 편집본의 겹침 `EQ-17` 표지,
    `space_status.draft_notes`). 지금 화면은 적용 회차가 그 표지를 남긴다 — 화면이 적용 답에서
    받아 바로 뒤 저장 · 버리기가 화면 묶음 다시 받기를 앞질러도 Alarm 줄이 선다. 거절한 적용은
    편집본이 그대로라 싣지 않는다(앞 묶음 답의 표지가 그대로다). 탭 잠금 안에서 부른다(얹은 그
    편집본을 잰다)."""
    if draft is None or answer.get("accepted") is not True:
        return {}
    from capa_simulation.api.space_status import draft_notes

    return {"alerts": draft_notes(context, draft)}


def _held_check(request: Request) -> tuple[str, int] | None:
    """적용 요청의 `heldSeq` · `heldMount` — 화면이 답을 기다리며 알림을 붙든 칸 확인(그 확인 답
    뒤에 적용을 보낸다). 없거나 seq 가 정수가 아니면 None."""
    raw = request.query_params.get("heldSeq")
    if raw is None or not raw.isdigit():
        return None
    return (request.query_params.get("heldMount") or "", int(raw))


def _checked_floor_apply(request: Request, payload: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.space_draft import STORE, who

    _warm_imports()
    key = parse_floor(str(request.path_params["floor"]))
    context = _context_from(request, editing=True)
    # 편집본을 읽어 검증하고 얹는 동안 같은 탭 설비 마스터 op 가 끼지 않게(편집본 하나 — 탭 잠금).
    with STORE.tab_lock(*who()):
        draft, rebuilt = _opened(context, create=True)
        short = _rebuilt_short(draft, rebuilt)
        answer = check_floor_apply(context, key, payload, draft, _held_check(request))
        return {
            **answer,
            "rebuilt": rebuilt,
            "rebuiltShort": short,
            **_apply_notes(context, draft, answer),
        }


def _checked_fab_apply(request: Request, payload: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.space_draft import STORE, who

    _warm_imports()
    context = _context_from(request, editing=True)
    with STORE.tab_lock(*who()):
        draft, rebuilt = _opened(context, create=True)
        short = _rebuilt_short(draft, rebuilt)
        answer = check_fab_apply(context, payload, draft)
        return {
            **answer,
            "rebuilt": rebuilt,
            "rebuiltShort": short,
            **_apply_notes(context, draft, answer),
        }


def _checked_sheet_request(request: Request, payload: Mapping[str, Any]) -> dict[str, Any]:
    from capa_simulation.api.space_draft import STORE, who

    _warm_imports()
    key = parse_floor(str(request.path_params["floor"]))
    context = _context_from(request, editing=True)
    # 판정 메모(그 탭 — 앞 판정 · 받은 seq)를 읽고 쓰는 동안 같은 탭 적용 · 확인이 끼지 않게.
    with STORE.tab_lock(*who()):
        draft, _ = _opened(context, create=False)
        return check_sheet_request(context, key, payload, draft)


async def floor_sheet_check_route(request: Request) -> JSONResponse:
    """층 배치 편집기 「호기 정보」 창 칸 「확인만」 — 판정 · 새로 막힌 칸 알림만(편집본 · DB 는
    그대로, 지금 화면 콜백 `on_sheetCheck_change`)."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope, refusal

    try:
        payload = await _payload(
            request,
            not_json="칸 확인값이 JSON 이 아닙니다.",
            not_object=("bad_sheet_check", "칸 확인값은 객체입니다."),
        )
        answer = await run_in_threadpool(_checked_sheet_request, request, payload)
    except SpaceRequestError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(answer)


async def floor_apply_route(request: Request) -> JSONResponse:
    """층 적용 — 지금 검증을 돌려 서버 편집본에 얹는다(DB 에는 쓰지 않음 — 저장은 「배치 저장」)."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope, refusal

    try:
        payload = await _payload(request)
        answer = await run_in_threadpool(_checked_floor_apply, request, payload)
    except SpaceRequestError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(answer)


async def fab_apply_route(request: Request) -> JSONResponse:
    """FAB 적용 — 지금 검증을 돌려 서버 편집본의 FAB 대기분에 얹는다(DB 에는 쓰지 않음)."""
    from starlette.concurrency import run_in_threadpool

    from capa_simulation.api.app import envelope, refusal

    try:
        payload = await _payload(request)
        answer = await run_in_threadpool(_checked_fab_apply, request, payload)
    except SpaceRequestError as error:
        return refusal(error.status, error.code, error.message)
    return envelope(answer)


def routes() -> list[Route]:
    """`/api/v1` 묶음에 꽂을 경로(통합 단계가 `api_app()` 의 `/{rest:path}` 앞에 붙인다)."""
    from starlette.routing import Route

    return [
        Route("/space/editor/assets", assets_route, methods=["GET"]),
        Route("/space/editor/flags", flags_route, methods=["GET"]),
        Route("/space/stamp", stamp_route, methods=["GET"]),
        Route("/space/editor/module/{digest}.js", module_route, methods=["GET"]),
        Route("/space/fab/view", fab_view_route, methods=["GET"]),
        Route("/space/floors/{floor}/view", floor_view_route, methods=["GET"]),
        Route("/space/fab/editor", fab_editor_route, methods=["GET"]),
        Route("/space/floors/{floor}/editor", floor_editor_route, methods=["GET"]),
        Route("/space/fab/apply", fab_apply_route, methods=["POST"]),
        Route("/space/floors/{floor}/apply", floor_apply_route, methods=["POST"]),
        Route("/space/floors/{floor}/print-note", floor_print_note_route, methods=["POST"]),
        Route("/space/floors/{floor}/sheet-check", floor_sheet_check_route, methods=["POST"]),
    ]


__all__ = [
    "FAB_EDITOR_KEY",
    "FAB_VIEWER_KEY",
    "EditorCall",
    "SpaceContext",
    "TODAY_QUERY_ENV",
    "SpaceRequestError",
    "check_fab_apply",
    "check_floor_apply",
    "check_sheet_request",
    "compare_lock",
    "editor_assets",
    "fab_editor",
    "fab_view",
    "floor_edit_inputs",
    "floor_editor",
    "floor_editor_key",
    "floor_view",
    "module_path",
    "open_context",
    "open_session",
    "parse_day",
    "parse_floor",
    "print_note",
    "refuse_sheet_cells",
    "routes",
    "sheet_alerts",
    "sheet_grid_context",
    "sheet_locks",
]
