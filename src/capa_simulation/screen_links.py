# Purpose: 화면 주소 낱말과 화면 사이 링크 인자 낱말을 한 표로 둔다(새 화면 라우터의 원천).

"""화면 사이 링크 주소 낱말 한 표(사전 작업 6).

**낱말은 고치지 않고 목록만 둔다.** 지금 앱이 쓰는 주소(`navigation.PageSpec.href` — 따로 적지
않으면 화면 파일 이름)와 화면 사이 딥링크 인자(`?process=…`)를 「화면 · 인자 · 뜻 · 만드는 곳 ·
읽는 곳」 으로 모은다. 새 화면(React) 라우터는 이 표를 빌드 전에 뽑은
`frontend/src/router/links.gen.ts`(`scripts/export_screen_links.py`)만 쓰므로, 사용자가 가진
즐겨찾기 · 메일 속 링크가 바꾸는 날 뒤에도 같은 주소로 산다.

- 같은 「공정」 이 공정 Capa 상세 · 제약 시뮬레이션은 `process`, Space 현황은 `proc` 다. 하나로
  합치면 지금 링크가 바뀌므로 둘 다 적고 `same_as` 로 잇는다(새 링크를 지을 때 고를 낱말은 화면이
  받는 낱말 그대로다).
- `theme` 은 저장된 테마의 사본이라 링크 인자가 아니다 — 새 화면은 읽지 않고 주소에서 지운다
  (`DROPPED_PARAMS`, 지금 규칙 `design/theme.py` 와 같은 뜻).
- 모듈 화면 주소는 실행 때 정해진다 — 꼴(`module_address`)만 둔다.

이 모듈은 Streamlit 을 들이지 않는다(새 서버 · 생성기가 읽는다). 표와 지금 코드가 갈라지면
`tests/test_screen_links.py` 가 빨강이다 — 화면 선언(`navigation.ALL_SPECS` + 새 화면 전용
`navigation.REACT_SPECS`)과 인자 이름 상수를 직접 견준다.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from capa_simulation.module_registry import MODULE_ID_PATTERN, PAGE_SLUG_PATTERN, page_url_path


@dataclass(frozen=True)
class ScreenAddress:
    """코어 화면 하나의 주소."""

    # 화면 파일 이름(`app_pages/<screen_id>.py`) — 가이드 원문 열쇠와 같다.
    screen_id: str
    # 주소 낱말(`PageSpec.href`). 기본 화면(HOME)은 주소가 뿌리(`/`)다.
    href: str
    # 사이드바 제목(`PageSpec.title` 그대로 — 새 서버는 `navigation` 을 들이지 못해 여기 둔다).
    title: str
    default: bool = False

    @property
    def path(self) -> str:
        """브라우저 주소 경로."""
        return "/" if self.default else f"/{self.href}"


@dataclass(frozen=True)
class LinkParam:
    """화면 하나가 받는 주소 인자 낱말 하나."""

    screen_id: str
    name: str
    meaning: str
    # 이름 상수 자리 — `파일:상수`(시험이 그 상수의 값이 `name` 인지 본다).
    source: str
    # 링크를 짓는 곳 · 읽는 곳 — `파일:함수`(화면 본문이면 `파일`).
    makers: tuple[str, ...]
    readers: tuple[str, ...]
    # 정해진 값만 받는 인자의 값들(그 밖은 화면이 버린다).
    values: tuple[str, ...] = ()
    # 같은 뜻의 다른 낱말(다른 화면이 쓰는 이름).
    same_as: str | None = None


SCREENS: Final[tuple[ScreenAddress, ...]] = (
    ScreenAddress("home", "home", "HOME", default=True),
    ScreenAddress("capa_chatbot", "capa_chatbot", "Capa Chatbot (구현중)"),
    ScreenAddress("scenario_management", "scenario_management", "시나리오 관리"),
    ScreenAddress("static_capa", "static_capa", "Static Capa"),
    ScreenAddress("load_conversion", "load_conversion", "생산 계획"),
    ScreenAddress("reference_data", "reference_data", "기준 정보"),
    ScreenAddress("calculation_result", "calculation_result", "산출 결과"),
    ScreenAddress("standard_target_capa", "standard_target_capa", "표준 목표"),
    ScreenAddress("execution_management", "execution_management", "실행 관리"),
    ScreenAddress("process_capa_detail", "process_capa_detail", "공정 Capa 상세"),
    ScreenAddress("required_shortening", "required_shortening", "필요 단축 일정"),
    ScreenAddress("constraint_simulation", "constraint_simulation", "제약 시뮬레이션"),
    ScreenAddress("available_equipment_status", "available_equipment_status", "가용설비 현황"),
    ScreenAddress("space_status", "space_status", "Space 현황"),
    ScreenAddress("actual_efficiency", "actual_efficiency", "효율 실적 (구현중)"),
    ScreenAddress("actual_upeh", "actual_upeh", "UPEH 실적 (구현중)"),
    ScreenAddress("yield_actual", "yield_actual", "수율 실적 (구현중)"),
    ScreenAddress("production_progress", "production_progress", "생산 진도"),
    ScreenAddress("production_sample_1", "production_sample_1", "샘플 페이지 1"),
    ScreenAddress("production_sample_2", "production_sample_2", "샘플 페이지 2"),
    ScreenAddress("production_sample_3", "production_sample_3", "샘플 페이지 3"),
    # 화면 파일 이름과 주소가 다른 하나 — `navigation.py` 의 `url_path`.
    ScreenAddress("reference_integrity", "dynamic_capa", "Dynamic Capa"),
    ScreenAddress("wip_status", "wip_status", "표준 대비 재공 현황 (구현중)"),
    ScreenAddress("internal_modules", "internal_modules", "모듈"),
    ScreenAddress("admin_area", "admin_area", "Admin Area"),
    ScreenAddress("voc", "voc", "VOC"),
    # 새 화면(React) 전용 — 화면 선언은 `navigation.REACT_SPECS`(지금 앱 메뉴 밖).
    ScreenAddress("improve_map", "improve_map", "개선 지도"),
    ScreenAddress("improve_cards", "improve_cards", "카드 목록"),
    ScreenAddress("improve_report", "improve_report", "개선 보고"),
)

_DETAIL_STATE = "src/capa_simulation/process_detail_state.py"
_DETAIL_READ = f"{_DETAIL_STATE}:take_process_detail_request"
_DETAIL_FROM_HOME = f"{_DETAIL_STATE}:request_query_params"
_DETAIL_FROM_CARD = f"{_DETAIL_STATE}:shortening_card_query_params"
_DETAIL_FROM_GAP = "src/capa_simulation/components/availability_gap_panel.py:_render_detail_link"
_SPACE_VIEW = "src/capa_simulation/components/space_shortening_view.py"
_SPACE_LINK = "src/capa_simulation/components/shortening_board.py:space_link_params"
_SPACE_READ = f"{_SPACE_VIEW}:consume_layer_link"
_SPACE_PAGE = "app_pages/space_status.py"
_CONSTRAINT_STATE = "src/capa_simulation/constraint_simulation_state.py"
_IMPROVE_NAV = "src/capa_simulation/navigation.py"
_IMPROVE_LINK = "frontend/src/improve/link.ts"

LINK_PARAMS: Final[tuple[LinkParam, ...]] = (
    LinkParam(
        "process_capa_detail",
        "process",
        "원본 공정명",
        f"{_DETAIL_STATE}:PROCESS_PARAM",
        (_DETAIL_FROM_HOME, _DETAIL_FROM_CARD, _DETAIL_FROM_GAP),
        (_DETAIL_READ,),
        same_as="proc",
    ),
    LinkParam(
        "process_capa_detail",
        "month",
        "열 달(YYYYMM)",
        f"{_DETAIL_STATE}:MONTH_PARAM",
        (_DETAIL_FROM_HOME, _DETAIL_FROM_CARD, _DETAIL_FROM_GAP),
        (_DETAIL_READ,),
    ),
    LinkParam(
        "process_capa_detail",
        "from",
        "들어온 길(HOME 칸 · Static 대비 일정 · 필요 단축 카드)",
        f"{_DETAIL_STATE}:FROM_PARAM",
        (_DETAIL_FROM_HOME, _DETAIL_FROM_CARD, _DETAIL_FROM_GAP),
        (_DETAIL_READ,),
        values=("home", "gap", "shortening"),
    ),
    LinkParam(
        "process_capa_detail",
        "target",
        "필요 단축 카드의 목표 비율(1.1)",
        f"{_DETAIL_STATE}:TARGET_PARAM",
        (_DETAIL_FROM_CARD,),
        (_DETAIL_READ,),
    ),
    LinkParam(
        "process_capa_detail",
        "period",
        "필요 단축 카드의 기간(YYYYMM-YYYYMM)",
        f"{_DETAIL_STATE}:PERIOD_PARAM",
        (_DETAIL_FROM_CARD,),
        (_DETAIL_READ,),
    ),
    LinkParam(
        "process_capa_detail",
        "shortened",
        "필요 단축 카드의 단축 대수",
        f"{_DETAIL_STATE}:SHORTENED_PARAM",
        (_DETAIL_FROM_CARD,),
        (_DETAIL_READ,),
    ),
    LinkParam(
        "process_capa_detail",
        "new",
        "필요 단축 카드의 신규 대수",
        f"{_DETAIL_STATE}:NEW_PARAM",
        (_DETAIL_FROM_CARD,),
        (_DETAIL_READ,),
    ),
    LinkParam(
        "process_capa_detail",
        "eq",
        "필요 단축 카드가 본 설비 시나리오 한 마디(표시용)",
        f"{_DETAIL_STATE}:EQUIPMENT_PARAM",
        (_DETAIL_FROM_CARD,),
        (_DETAIL_READ,),
    ),
    LinkParam(
        "constraint_simulation",
        "process",
        "원본 공정명",
        f"{_CONSTRAINT_STATE}:PROCESS_PARAM",
        (f"{_CONSTRAINT_STATE}:constraint_query_params",),
        (f"{_CONSTRAINT_STATE}:take_constraint_process_request",),
        same_as="proc",
    ),
    LinkParam(
        "space_status",
        "layer",
        "도면 색 기준(short = 필요 단축)",
        f"{_SPACE_VIEW}:LAYER_PARAM",
        (_SPACE_LINK,),
        (_SPACE_READ,),
        values=("short",),
    ),
    LinkParam(
        "space_status",
        "proc",
        "원본 공정명",
        f"{_SPACE_VIEW}:PROCESS_PARAM",
        (_SPACE_LINK,),
        (_SPACE_READ,),
        same_as="process",
    ),
    LinkParam(
        "space_status",
        "target",
        "필요 단축 목표(1.1 — 공정 Capa 상세 target 과 같은 꼴)",
        f"{_SPACE_VIEW}:TARGET_PARAM",
        (_SPACE_LINK,),
        (_SPACE_READ,),
    ),
    LinkParam(
        "space_status",
        "floor",
        "연 층(C1-1F) — 새로고침해도 그 층에 머문다",
        f"{_SPACE_PAGE}:FLOOR_PARAM",
        (_SPACE_LINK, f"{_SPACE_PAGE}:_open_floor"),
        # 화면 본문(맨 위 줄)이 읽는다 — 함수가 아니라 파일만 적는다.
        (_SPACE_READ, _SPACE_PAGE),
    ),
    # 카드 목록 줄 → 개선 지도(짓고 읽는 곳은 화면 소스 한 파일 — 함수 이름은 적지 않는다).
    LinkParam(
        "improve_map",
        "floor",
        "연 층(C1-2F) — 목록 줄의 층",
        f"{_IMPROVE_NAV}:IMPROVE_FLOOR_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_map",
        "card",
        "띄울 카드 번호",
        f"{_IMPROVE_NAV}:IMPROVE_CARD_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_map",
        "from",
        "목록이 보던 범위(YYYY-MM-DD) — 시작",
        f"{_IMPROVE_NAV}:IMPROVE_FROM_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_map",
        "to",
        "목록이 보던 범위(YYYY-MM-DD) — 끝",
        f"{_IMPROVE_NAV}:IMPROVE_TO_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_map",
        "cats",
        "목록이 고른 분류(id · none, 쉼표)",
        f"{_IMPROVE_NAV}:IMPROVE_CATS_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    # 개선 지도 가장자리(도면 밖 카드) → 카드 목록 — 그 번호로 찾은 꼴로 연다.
    LinkParam(
        "improve_cards",
        "find",
        "찾기 칸에 넣을 카드 번호",
        f"{_IMPROVE_NAV}:IMPROVE_FIND_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_cards",
        "floor",
        "고를 층(C1-2F) — 지도가 보던 층",
        f"{_IMPROVE_NAV}:IMPROVE_FLOOR_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_cards",
        "from",
        "지도가 보던 범위(YYYY-MM-DD) — 시작",
        f"{_IMPROVE_NAV}:IMPROVE_FROM_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
    LinkParam(
        "improve_cards",
        "to",
        "지도가 보던 범위(YYYY-MM-DD) — 끝",
        f"{_IMPROVE_NAV}:IMPROVE_TO_PARAM",
        (_IMPROVE_LINK,),
        (_IMPROVE_LINK,),
    ),
)

# 링크 인자가 아닌 낱말 — 새 화면은 읽지 않고 주소에서 지운다(저장된 테마가 이긴다).
DROPPED_PARAMS: Final[tuple[str, ...]] = ("theme",)
DROPPED_PARAM_SOURCES: Final[tuple[str, ...]] = (
    "src/capa_simulation/design/theme.py:THEME_QUERY_PARAM",
)

# 모듈 화면 주소 `mod-<id>-<slug>` — id · slug 에 하이픈이 없어 둘로 갈린다.
MODULE_ADDRESS: Final = re.compile(
    rf"mod-({MODULE_ID_PATTERN.pattern})-({PAGE_SLUG_PATTERN.pattern})"
)


def module_address(module_id: str, slug: str) -> str:
    """모듈 화면 주소 낱말(`module_registry.page_url_path` 그대로)."""
    return page_url_path(module_id, slug)


def screen_by_id(screen_id: str) -> ScreenAddress:
    for screen in SCREENS:
        if screen.screen_id == screen_id:
            return screen
    raise KeyError(screen_id)


def params_of(screen_id: str) -> tuple[LinkParam, ...]:
    """그 화면이 받는 인자(표 차례)."""
    return tuple(param for param in LINK_PARAMS if param.screen_id == screen_id)


def link_words() -> frozenset[str]:
    """표에 든 모든 인자 낱말(버리는 낱말 포함)."""
    return frozenset({param.name for param in LINK_PARAMS} | set(DROPPED_PARAMS))
