# Purpose: 사이드바 페이지 목록과 구역 제목을 선언형 데이터로 정의하고 st.Page 묶음을 만든다.

"""Declarative page inventory for the sidebar navigation.

페이지를 추가하거나 제목을 바꿀 때 손대는 곳을 한 군데로 모은다. `app.py`는 이 선언을
읽어 렌더링만 하고, 페이지 목록 자체는 여기서 관리한다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Final, Literal

import streamlit as st

from capa_simulation import module_failures, module_registry, settings
from capa_simulation.components.tab_state import remembered_tab_key
from capa_simulation.module_registry import ModuleScan

# 실적 DB 연결과 운영 기준 확정 전인 화면에 붙인다. 이전에는 사이드바에만
# `(구현중)`·`(구현 중)`·`(DB 셋팅중)` 세 표기가 섞여 있었고 페이지 본문 제목과도
# 달랐다. 본문이 이미 쓰고 있던 표기로 통일했다.
IMPLEMENTING_SUFFIX = "(구현중)"

# 개선 카드 「구현 중」 — 화면 선언과 창구(api/improve_gate)가 함께 읽는 한 곳. S4 에서 이 줄을
# 지운다.
IMPROVE_UNFINISHED: Final = True


def _implementing(title: str) -> str:
    return f"{title} {IMPLEMENTING_SUFFIX}"


def opening_tab(state: Mapping[Any, Any], key: str, first: str, tabs: tuple[str, ...]) -> str:
    """탭 묶음 하나가 이번 회차에 열 라벨 — 위젯 값, 없으면 기억 칸, 둘 다 없으면 첫 탭.

    `state` 는 `st.session_state` 다. 먼저 찾은 값이 라벨 목록(`tabs`, 비면 거르지 않음) 밖이면
    `stateful_tabs` 처럼 첫 탭으로 본다 — 개편 전 라벨(「RawData」 등)이 남은 세션에서 사이드바와
    본문이 한 회차 어긋나지 않게.
    """
    for value in (state.get(key), state.get(remembered_tab_key(key))):
        if isinstance(value, str):
            return value if not tabs or value in tabs else first
    return first


@dataclass(frozen=True)
class SubTabs:
    """바깥 탭 하나가 품은 안쪽 탭 묶음(가용설비 현황 「Summary」 › Main·Static 대비 일정).

    사이드바(`app.active_condition_tab`)는 바깥 탭이 `parent` 면 안쪽 탭 라벨을 본다 — 공통
    조건·조건 카드·설비 시나리오 줄은 **가장 안쪽 라벨**로 가른다.
    """

    # 안쪽 탭을 품은 바깥 탭 라벨.
    parent: str
    # 안쪽 `stateful_tabs` 의 key.
    key: str
    # 기억이 없을 때 열리는 안쪽 탭 라벨.
    first: str
    # 안쪽 탭 라벨 목록(페이지가 이 차례로 그린다). 세션·기억 값이 이 밖이면 `first` 로 본다 — 옛
    # 라벨이 남은 세션에서 `stateful_tabs` 는 첫 탭을 여는데 사이드바가 옛 글자를 그대로 보면 한
    # 회차 어긋난다.
    tabs: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConditionTabs:
    """공통 조건(시나리오·조회기간)을 **탭이나 보기 값 몇 개에서만** 읽는 화면의 선언.

    보기 값의 예: Space 현황은 색 기준 라디오가 `필요 단축` 일 때만 활성 시나리오·조회기간을 읽는다
    — `key` 가 그 라디오 칸이고 `labels` 가 그 값이다(탭 기억 칸은 없어 위젯 값 → 첫 값 차례다).

    예: 가용설비 현황은 설비 DB 만 보는데, `Summary` › `Static 대비 일정` 탭만 활성 시나리오와
    조회기간으로 확보율을 맞대어 본다. 그 탭이 열렸을 때만 조건 패널의 공통 줄을 세운다. 안쪽 탭을
    가진 바깥 탭(`sub`)은 `labels`·`card_labels` 에 안쪽 라벨로 적는다 — 사이드바가 보는 것이 가장
    안쪽 라벨 하나다.
    """

    # 그 화면 `stateful_tabs` 의 key. 열린 탭 라벨이 세션의 이 칸에 있다.
    key: str
    # 기억이 없을 때(처음 들어온 회차) 열리는 첫 탭 라벨.
    first: str
    # 공통 조건을 읽는 탭 라벨.
    labels: frozenset[str]
    # 조건 카드를 세우는 탭 라벨. 비워 두면(`None`) 카드가 있는 화면의 모든 탭이다.
    card_labels: frozenset[str] | None = None
    # 공통 조건 가운데 **조회기간만** 읽는 탭 라벨(시나리오 줄은 세우지 않는다) — 가용설비 현황
    # 「Preference」 의 입력 비가동 표는 조회기간의 달을 열로 쓰지만 시나리오를 읽지 않는다.
    period_labels: frozenset[str] = frozenset()
    # 바깥 탭 라벨 목록(페이지가 이 차례로 그린다). 세션·기억 값이 이 밖이면 `first` 로
    # 본다(`SubTabs`). 비워 두면 거르지 않는다.
    tabs: tuple[str, ...] = ()
    # 안쪽 탭을 품은 바깥 탭 하나(없으면 None).
    sub: SubTabs | None = None

    def active_label(self, state: Mapping[Any, Any]) -> str:
        """이번 회차에 열릴 **가장 안쪽** 탭 라벨(`opening_tab`). 바깥 탭이 `sub.parent` 면 안쪽
        탭을 같은 길로 정한다 — 선언(`labels`·`card_labels`)은 가장 안쪽 라벨로 적는다."""
        outer = opening_tab(state, self.key, self.first, self.tabs)
        if self.sub is not None and outer == self.sub.parent:
            return opening_tab(state, self.sub.key, self.sub.first, self.sub.tabs)
        return outer


@dataclass(frozen=True)
class PageSpec:
    """사이드바에 노출할 페이지 하나의 선언."""

    path: str
    title: str
    icon: str | None = None
    default: bool = False
    # 비워 두면 주소가 파일명에서 만들어진다. 파일명과 화면 이름이 다른 페이지에만 준다.
    url_path: str | None = None
    # 사이드바 「조회 조건」 패널의 공통 줄 가운데 **이 화면이 실제로 읽는 것**(2026-09-29 사용자
    # 결정). 읽지 않는 줄은 그 화면에서 세우지 않는다 — 계산에 걸리지 않는 조건이 사이드바에
    # 남아 있으면 그 조건을 바꿔도 화면이 그대로라 무엇이 이 화면의 조건인지 흐려진다.
    reads_scenario: bool = True
    reads_period: bool = True
    # 이 화면이 자기 조건 카드(`sidebar_status.condition_card`)를 세우는가. 공통 조건을 하나도
    # 읽지 않는 화면도 카드가 있으면 「조회 조건」 제목을 세워야 한다 — 제목은 `app.py` 가
    # 페이지보다 먼저 그리므로 페이지가 카드를 그릴지를 선언으로 미리 안다.
    has_condition_cards: bool = False
    # 공통 조건을 일부 탭에서만 읽으면 그 탭들. 비워 두면 `reads_*` 가 화면 전체에 걸린다.
    condition_tabs: ConditionTabs | None = None
    # 이 화면이 rerun 한 번에 설비 DB 를 **여러 번** 연다. 참이면 `app.py` 가 그 회차 동안
    # 설비 DB 에도 핀(`pinned_connections`)을 건다 — 연결마다 인스턴스를 다시 만들지 않게.
    # 핀은 그 파일의 첫 연결 때 잡히므로 설비 DB 를 읽지 않는 회차에는 비용이 없다. 이 선언은
    # 설비 DB 를 한 회차에 여러 번 여는 화면을 적는 자리다.
    uses_equipment_db: bool = False
    # 이 화면이 설비 시나리오를 읽는가 — "session" 은 사이드바에서 고른 설비 시나리오(가용설비 현황·
    # 필요 단축 일정·공정 Capa 상세·제약 시뮬레이션·Space 현황 — Space 는 그 시나리오의 배치를
    # 그린다). 늘 공식만 보는 화면은 지금 없다.
    # 읽는 화면에서는 조건 패널에 「설비 시나리오」 칸이 서고, **그 줄은 페이지가**
    # `resolve_equipment_session` 뒤에 그 칸에 그린다 — `app.py` 는 설비 DB 를 열지 않는다.
    equipment_scenario: Literal["session"] | None = None
    # 설비 시나리오 줄을 세우는 탭 라벨. None 이면 화면 전체다(설비 데이터를 읽지 않는 탭이 있는
    # 화면만 적는다). 탭 기억 칸은 `condition_tabs.key` 를 쓴다.
    equipment_scenario_tabs: frozenset[str] | None = None
    # 모듈 화면이면 그 모듈 id(`modules/<id>/` — 실행 때 `module_page_specs` 가 만든다). 코어
    # 화면은 None 이다.
    module: str | None = None
    # 원천(실적 DB 등)이 아직 붙지 않아 「샘플 데이터」 스위치로 합성 샘플을 미리 보는 화면이면 그
    # 원천 이름(2026-11-09 보드 T8). 화면 탭 「구현중」 표지의 풍선과 머리 띠 「합성 샘플」 표지가
    # 이 선언을 읽는다 — 라벨의 `(구현중)` 은 그대로다. 글자는 그 화면이 스위치 · 머리 배지에 주는
    # 원천 이름과 같다(그물 `tests/test_page_tabs.py`).
    pending_source: str | None = None
    # 원천도 라벨 `(구현중)` 도 없지만 아직 만드는 중인 화면 — 화면 탭 「구현중」 표지(풍선 「구현
    # 중」)만 켠다(2026-11-09 보드 T8 (가) — 생산 진도 · 그 샘플 페이지 셋, 모듈이 내용을 맡을
    # 자리). 사이드바 라벨 · 머리 띠 「합성 샘플」 표지는 바꾸지 않는다.
    in_progress: bool = False
    # 공통 조건 줄을 하나도 읽지 않아도 이 화면이 사이드바 「조회 조건」 구역에 제 조건 칸(화면 칸 —
    # `SidebarPageCondition`)을 세우는가. 참이면 껍데기가 공통 줄 0 이어도 구역 제목과 화면 칸
    # 자리를 세운다.
    has_page_conditions: bool = False

    @property
    def implementing(self) -> bool:
        """구현 중 화면인가 — 라벨에 `(구현중)` 이 붙었거나 원천이 아직 붙지 않았거나 만드는
        중이라고 선언한 화면(Dynamic Capa 는 그룹 머리라 라벨에 달지 않는다 — 2026-09-29 사용자
        결정)."""
        return (
            self.in_progress
            or self.pending_source is not None
            or self.title.endswith(f" {IMPLEMENTING_SUFFIX}")
        )

    @property
    def unfinished(self) -> bool:
        """운영 서버에서 개발자에게만 세우는 코어 화면인가 — 원천 미연결(`pending_source`)이거나
        만드는 중(`in_progress`)이라고 선언한 코어 화면(2026-11-24 정식판 마감 2-A). 라벨
        「(구현중)」 은 보지 않는다 — 모듈 화면(L0 · L1 의 꼬리)은 운영에서 쓰며 키우는 화면이라
        밖이다. 숨길지는 `sso_identity.unfinished_hidden` 이 정하고 `app.py` 가 넘긴다
        (`build_navigation_pages`)."""
        return self.module is None and (self.pending_source is not None or self.in_progress)

    def reads_common_conditions_on(self, active_tab: str | None) -> bool:
        """지금 열린 탭(`None` 은 탭을 가르지 않는 화면)에서 이 화면이 공통 조건을 읽는가."""
        if self.condition_tabs is None:
            return True
        return active_tab in self.condition_tabs.labels

    def reads_period_only_on(self, active_tab: str | None) -> bool:
        """지금 열린 탭이 공통 조건 가운데 조회기간만 읽는 탭인가(`ConditionTabs.period_labels`)."""
        if self.condition_tabs is None:
            return False
        return active_tab in self.condition_tabs.period_labels

    def reads_equipment_scenario_on(self, active_tab: str | None) -> bool:
        """지금 열린 탭에서 이 화면이 설비 시나리오 줄을 세우는가."""
        if self.equipment_scenario is None:
            return False
        if self.equipment_scenario_tabs is None:
            return True
        return active_tab in self.equipment_scenario_tabs

    def has_cards_on(self, active_tab: str | None) -> bool:
        """지금 열린 탭에서 이 화면이 조건 카드를 세우는가. 제목 줄만 남는 빈 구역을 막는다."""
        if not self.has_condition_cards:
            return False
        tabs = self.condition_tabs
        return tabs is None or tabs.card_labels is None or active_tab in tabs.card_labels

    @property
    def href(self) -> str:
        """이 화면의 주소(`st.Page.url_path` 와 같다 — 주지 않았으면 파일명). `st.navigation()`
        밖에서도 쓴다(다른 화면을 가리키는 알림의 「그 화면으로」)."""
        return self.url_path or Path(self.path).stem

    def to_page(self) -> st.Page:
        return st.Page(
            self.path,
            title=self.title,
            icon=self.icon,
            default=self.default,
            url_path=self.url_path,
        )


# HOME 은 목록의 한 항목이 아니라 **돌아오는 자리**다. 아이콘을 빼 다른 항목과
# 같은 리듬에서 끄집어낸다 — 그 자리는 버튼 서식(그라데이션 테두리)이 맡는다.
HOME = PageSpec("app_pages/home.py", "HOME", default=True)
# 공통 조건 선언(`reads_*`)은 **그 화면 코드가 실제로 읽는 것**이다(2026-09-29 전수 조사). 준비
# 중인 화면도 사이드바는 앱 전체의 규칙이라 같이 적는다 — 데모 데이터만 그리는 화면에 시나리오·
# 조회기간 줄이 서 있으면 그것을 바꿔도 아무것도 변하지 않는다.
CAPA_CHATBOT = PageSpec(
    "app_pages/capa_chatbot.py",
    _implementing("Capa Chatbot"),
    ":material/chat:",
    reads_scenario=False,
    reads_period=False,
    pending_source="LLM API · Capa 데이터",
)
# 시나리오 관리는 활성 시나리오를 불러오고 저장하며, 복제·리비전 저장이 지금 조회기간을 프리셋으로
# 함께 담는다 — 저장되는 값이 보여야 하므로 두 줄을 다 세운다. 「설비 시나리오」 탭(가용설비
# 현황의 탭이던 것, 2026-10-24)이 한 회차에 설비 시나리오 목록·리비전·공통 최신을 따로 읽어 설비 DB
# 핀을 선언한다 — 게으른 핀이라 설비 시나리오 탭이 닫힌 회차에는 설비 DB 를 열지 않는다. 사이드바
# 설비 시나리오 줄은 세우지 않는다(시나리오 표 「올라와 있음」 칸 「● rN」 — D4).
SCENARIO_MANAGEMENT = PageSpec(
    "app_pages/scenario_management.py",
    "시나리오 관리",
    ":material/database:",
    uses_equipment_db=True,
)

# 사이드바 계산 그룹은 셋이다(2026-10-17 사용자 결정 — 2026-11-02 실행 관리와 Dynamic 사이에
# 「생산 진도」 상자가 섰다, 머리와 샘플 페이지 셋 모두 모듈 화면 자리): **Static Capa** 는
# 약속(기술팀이 정한 Capa 기준정보와 생산계획으로 낸 미래 Capa), **실행 관리**는 그 약속의
# 이행(약속된 Capa 가 실제로 확보되는지 공정·기간·호기로 재고, 어긋난 곳을 유관부서에 요청하고,
# 지킬 수 없으면 Static 반영까지 추적), **Dynamic Capa** 는 실행 관리가 모은 실적으로 다시 낸
# Capa 와 그것으로 하는 단기 운영이다. 화면 파일 이름·제목·주소는 그룹을 옮겨도 그대로다 — 주소는
# 파일 이름에서 나오고 Static 하위 네 제목은 표시순서 DB 의 페이지 키다
# (`services/display_order_scopes.py`).
STATIC_CAPA = PageSpec(
    "app_pages/static_capa.py",
    "Static Capa",
    ":material/factory:",
    has_condition_cards=True,
)
LOAD_CONVERSION = PageSpec(
    "app_pages/load_conversion.py",
    "생산 계획",
    ":material/scale:",
    has_condition_cards=True,
)
REFERENCE_DATA = PageSpec(
    "app_pages/reference_data.py",
    "기준 정보",
    ":material/settings:",
    has_condition_cards=True,
)
# 재공 현황(Dynamic)이 이 화면의 일 표준을 기준선으로 쓰지만, 표준 자체는 약속(대당 Capa)을 일·주로
# 푼 값이라 Static 에 둔다(2026-10-17 사용자 결정).
STANDARD_TARGET_CAPA = PageSpec(
    "app_pages/standard_target_capa.py",
    "표준 목표",
    ":material/track_changes:",
    has_condition_cards=True,
)
# 생산 계획 · 산출 결과의 안쪽 탭 key — 그 화면과 시나리오 관리 › 목록 관리 「점검」 의
# 「그 화면으로」(도착 탭을 적는다)가 함께 쓴다. 화면 모듈은 불러올 수 없어 여기 한 곳에 둔다(세션
# 키 한 주인 — `tests/test_session_key_collisions.py`).
LOAD_CONVERSION_TAB_KEY = "load_conversion_active_tab"
CALCULATION_RESULT_TAB_KEY = "calculation_result_active_tab"
STATIC_CAPA_SUBPAGES = (
    LOAD_CONVERSION,
    REFERENCE_DATA,
    PageSpec(
        "app_pages/calculation_result.py",
        "산출 결과",
        ":material/monitoring:",
        has_condition_cards=True,
    ),
    STANDARD_TARGET_CAPA,
)

# 그룹 머리 라벨에는 `(구현중)` 을 달지 않는다(2026-09-29 사용자 결정). 하위 화면이 저마다
# `(구현중)` 을 달고 있어 머리에 또 달면 그룹 전체가 안 된 것처럼 읽힌다.
#
# 실행 관리 머리는 **데이터를 읽지 않는다** — 정의와 하위 화면 목차(링크·한 줄 설명)만 그린다.
# 그래서 공통 조건 줄도 조건 카드도 설비 DB 핀도 없다. 이행 현황판 숫자가 들어오면 이 선언부터 다시
# 본다.
EXECUTION_MANAGEMENT = PageSpec(
    "app_pages/execution_management.py",
    "실행 관리",
    ":material/task_alt:",
    reads_scenario=False,
    reads_period=False,
)
# 공정 하나의 산출 근거·부족한 달·그 달을 메우는 설비 일정을 한 화면에서 잇는다(2026-10-15 사용자
# 결정). 공식 부족을 호기·기간 수준의 대책으로 내리는 화면이라 실행 관리 그룹이다(2026-10-17 사용자
# 결정). HOME `주요공정 확보율`·`상세 B/N 공정` 칸을 누르면 그 공정·그 달로 열린다 — 여는 쪽이 이
# 경로를 쓰므로 상수로 둔다(`process_detail_state.open_process_detail`). 설비 운영 스냅샷(설비 DB)을
# 읽기만 하는데 한 회차에 여러 번 열므로 설비 DB 핀을 선언한다.
PROCESS_CAPA_DETAIL = PageSpec(
    "app_pages/process_capa_detail.py",
    "공정 Capa 상세",
    ":material/troubleshoot:",
    has_condition_cards=True,
    uses_equipment_db=True,
    # 사이드바에서 고른 설비 시나리오를 따른다. HOME 칸으로 들어온 방문은 페이지가 공식으로 잠근
    # 꼴로 그린다(E5).
    equipment_scenario="session",
)
# 설비 일정 기준 가용대수가 시나리오 소요대수 × 목표 확보율에 모자라는 달을 채울 Qual 단축
# (2026-10-07 사용자 결정). 가용설비 현황의 탭이던 것을 공정 Capa 상세 바로 아래 별도 페이지로
# 뗐다(2026-10-18 사용자 결정). 활성 시나리오·조회기간으로 소요대수를 맞대고, 설비 DB 에서
# 저장본·Cut-off·공용 조회 조건(0019)·진척 비교 기준선(0021)을 한 회차에 여러 번 읽으므로 설비 DB
# 핀을 선언한다. 공정 Capa 상세의 「필요 단축 일정에서 … 보기」 가 이 경로로 옮긴다.
REQUIRED_SHORTENING = PageSpec(
    "app_pages/required_shortening.py",
    "필요 단축 일정",
    ":material/event_upcoming:",
    has_condition_cards=True,
    uses_equipment_db=True,
    equipment_scenario="session",
)
# 공정 하나에 미래 제약(제약 제품 전용 설비)이 생기면 기존 제품 확보율이 언제부터 얼마나 줄어드는지
# 그때그때 보는 화면(2026-10-24 사용자 결정). 활성 시나리오 소요대수를 제품정보로 나누고 설비 일정
# 기준 가용(설비 DB 스냅샷·Cut-off 를 읽기만)과 맞댄다 — 공정 Capa 상세와 같은 계획 칸을 같은 키로
# 받고, 한 회차에 설비 DB 를 여러 번 열 수 있어 핀을 선언한다. 저장하지 않는다. 공정 Capa 상세 머리
# 「이 공정 제약 시뮬레이션」 이 이 경로로 연다.
CONSTRAINT_SIMULATION = PageSpec(
    "app_pages/constraint_simulation.py",
    "제약 시뮬레이션",
    ":material/call_split:",
    has_condition_cards=True,
    uses_equipment_db=True,
    # 늘 사이드바에서 고른 설비 시나리오다(HOME 칸 방문의 공식 잠금을 잇지 않는다 — D6).
    equipment_scenario="session",
)
# 가용설비 현황의 탭(2026-10-24 사용자 결정 — 두 탭 개편, 2026-10-27 셋째 탭 「Preference」). 바깥은
# ① 「설비 마스터」(설비 입력·편집·저장 이력 — 처음 여는 탭) ② 「Summary」(안쪽 탭 「Main」·「Static
# 대비 일정」 — 라벨 글자는 개편 전 그대로) ③ 「Preference」(공정 × 생산월 입력 비가동 대수 — 공용
# 설정). 공통 조건을 읽는 탭이 일부뿐이라 사이드바(`app.py`)가 열린 탭을 봐야 하고, 그래서 라벨을
# 여기 한 곳에 둔다 — 페이지도 이 이름을 읽는다. 바깥 key 는 개편 전 그대로라 옛 기억 값(「RawData」
# 등)은 라벨에 없어 `stateful_tabs` 가 무시하고 첫 탭을 연다.
EQUIPMENT_TAB_KEY = "equipment_active_tab"
EQUIPMENT_MASTER_TAB = ":material/table_rows: 설비 마스터"
EQUIPMENT_SUMMARY_TAB = ":material/insights: Summary"
EQUIPMENT_PREFERENCE_TAB = ":material/tune: Preference"
EQUIPMENT_TABS = (EQUIPMENT_MASTER_TAB, EQUIPMENT_SUMMARY_TAB, EQUIPMENT_PREFERENCE_TAB)
EQUIPMENT_SUMMARY_TAB_KEY = "equipment_summary_tab"
EQUIPMENT_MAIN_TAB = ":material/dashboard: Main"
# 기준정보(Static) 가용대수와 설비 마스터 일정으로 낸 **설비 일정 기준** 가용대수를 맞대는 탭이다.
EQUIPMENT_GAP_TAB = ":material/compare_arrows: Static 대비 일정"
EQUIPMENT_SUMMARY_TABS = (EQUIPMENT_MAIN_TAB, EQUIPMENT_GAP_TAB)
# 설비 DB 만 본다. `Summary` › `Static 대비 일정` 탭만 활성 시나리오·조회기간으로 소요대수를 맞대어
# 본다.
AVAILABLE_EQUIPMENT_STATUS = PageSpec(
    "app_pages/available_equipment_status.py",
    "가용설비 현황",
    ":material/precision_manufacturing:",
    condition_tabs=ConditionTabs(
        EQUIPMENT_TAB_KEY,
        first=EQUIPMENT_MASTER_TAB,
        labels=frozenset({EQUIPMENT_GAP_TAB}),
        # `설비 조회 조건` 카드는 Summary › Main·Static 대비 일정에만 선다.
        card_labels=frozenset({EQUIPMENT_MAIN_TAB, EQUIPMENT_GAP_TAB}),
        # Preference 의 입력 비가동 표는 조회기간의 달이 열이다(시나리오는 읽지 않는다).
        period_labels=frozenset({EQUIPMENT_PREFERENCE_TAB}),
        tabs=EQUIPMENT_TABS,
        sub=SubTabs(
            EQUIPMENT_SUMMARY_TAB,
            EQUIPMENT_SUMMARY_TAB_KEY,
            first=EQUIPMENT_MAIN_TAB,
            tabs=EQUIPMENT_SUMMARY_TABS,
        ),
    ),
    has_condition_cards=True,
    # 바뀐 것이 없는 회차는 최신 리비전 id·Cut-off 를 캐시(키 = DB·WAL stat)에서 받아 설비 DB 를
    # 읽지 않는다. 캐시가 빈 회차(첫 진입·저장 직후·DB 파일이 바뀐 뒤)는 최신 id·Cut-off·스냅샷·
    # 리비전 목록·도면·조회 조건 프로필·기준선을 따로 읽어 한 회차에 여러 번 연다 — 그 회차를
    # 위한 핀이다.
    uses_equipment_db=True,
    # 두 탭 모두 설비 시나리오를 읽는다(Qual 마감 계산기는 필요 단축 일정의 팝업으로 옮겼다).
    equipment_scenario="session",
)
# Space 현황의 「색 기준」 라디오 칸과 그 값 둘(공정구분 기본·필요 단축). 사이드바(`app.py`)가
# 페이지보다 먼저 그 칸을 읽어야 해서 여기 둔다 — 페이지가 이 이름을 쓴다. 글자는
# `space_color_basis` 의 상수와 같다(이 모듈은 서비스를 import 하지 않는다 — 시험이 두 글자를
# 묶는다).
SPACE_COLOR_BASIS_KEY = "space_color_basis"
SPACE_DEFAULT_BASIS = "공정구분"
SPACE_SHORTENING_BASIS = "필요 단축"
# 설비 DB 를 본다. 공정소분류·색 기준은 자기 조건 카드(`Space 조건`), 기준일은 층 상세 도면 위
# 페이더다. 보기는 사이드바에서 고른 설비 시나리오의 배치다(설비 시나리오 2단계 LY3 — 가정이면 그
# 시나리오의 배치 차이를 얹는다). 한 회차에 설비 시나리오 목록·공통 최신·합친 본문·도면을 따로 읽어
# 설비 DB 핀을 선언한다. 색 기준 `필요 단축` 을 켠 동안만 활성 시나리오·조회기간·필요 단축 일정
# 계획을 읽는다(AGENTS 5장 9) — 그래서 공통 줄(시나리오·조회기간)은 그 보기 값일 때만
# 선다(`ConditionTabs` 를 탭이 아니라 보기 값으로 쓴다 — 라디오 값은 `persist_state="session"` 이라
# 다른 화면을 거쳐도 남는다).
SPACE_STATUS = PageSpec(
    "app_pages/space_status.py",
    "Space 현황",
    ":material/grid_view:",
    has_condition_cards=True,
    condition_tabs=ConditionTabs(
        SPACE_COLOR_BASIS_KEY,
        first=SPACE_DEFAULT_BASIS,
        labels=frozenset({SPACE_SHORTENING_BASIS}),
    ),
    uses_equipment_db=True,
    equipment_scenario="session",
)
# 순서는 공정 하나의 대책(공정 Capa 상세) → 전체 공정의 단축 계획(필요 단축 일정) → 공정 하나의
# 미래 제약(제약 시뮬레이션) → 설비 일정(가용설비) → 현장(Space) → 성능 실적 셋이다 — 약속에 가장
# 가까운 설비 이행부터 보고, 효율·UPEH·수율 실적의 기준 대비 Gap 으로 끝난다.
EXECUTION_MANAGEMENT_SUBPAGES = (
    PROCESS_CAPA_DETAIL,
    REQUIRED_SHORTENING,
    CONSTRAINT_SIMULATION,
    AVAILABLE_EQUIPMENT_STATUS,
    SPACE_STATUS,
    *(
        PageSpec(
            path,
            _implementing(title),
            icon,
            reads_scenario=False,
            reads_period=False,
            pending_source=source,
        )
        for path, title, icon, source in (
            ("app_pages/actual_efficiency.py", "효율 실적", ":material/speed:", "생산이력 DB"),
            ("app_pages/actual_upeh.py", "UPEH 실적", ":material/timer:", "생산이력 DB"),
            ("app_pages/yield_actual.py", "수율 실적", ":material/percent:", "수율 실적 DB"),
        )
    ),
)

# 생산 진도(2026-11-02 사용자 요청)는 실행 관리와 Dynamic Capa 사이의 그룹이다.
# 보일 내용은 모듈이 맡아(2026-11-03 사용자) 머리 화면은 모듈 화면이 들어올 점선
# 자리 하나만 그리고 데이터를 읽지 않는다 — 공통 조건 줄도 조건 카드도 없다. 성숙도는 화면 탭
# 「구현중」 표지가 말한다(`in_progress` — 하위 샘플 페이지 셋도 같다).
PRODUCTION_PROGRESS = PageSpec(
    "app_pages/production_progress.py",
    "생산 진도",
    ":material/trending_up:",
    reads_scenario=False,
    reads_period=False,
    in_progress=True,
)
# 하위는 샘플 페이지 셋이다(2026-11-04 검수 의견 prog-01 · prog-02 — 「생산진도 상자 내에 샘플
# 페이지 1,2,3 넣고 펼치는 상자로 반영」 · 「샘플페이지 1,2,3 화면에 이대로 임시 반영」). 하위가
# 생겨 상자는 다른 계산 그룹처럼 펼침 상자이고 머리는 그 안 「현황 요약」 이다. 셋 모두 머리 화면과
# 이름만 다른 같은 꼴(`components/module_slot.py`)이고 데이터를 읽지 않는다 — 임시라 모듈이 그
# 자리에 그리는 길이 생기면 바꾼다(`docs/TODO.md` 2장 「생산 진도 화면 내용」).
PRODUCTION_PROGRESS_SUBPAGES: tuple[PageSpec, ...] = tuple(
    PageSpec(
        f"app_pages/production_sample_{number}.py",
        f"샘플 페이지 {number}",
        icon,
        reads_scenario=False,
        reads_period=False,
        in_progress=True,
    )
    for number, icon in (
        (1, ":material/looks_one:"),
        (2, ":material/looks_two:"),
        (3, ":material/looks_3:"),
    )
)

# 실현 Capa 손실 분해(표준 → 실적)다. 실행 관리가 모은 실적으로 Capa 를 다시 내는 자리라 Dynamic
# 머리로 둔다. 주소는 `dynamic_capa` 그대로다(북마크·사이드바 CSS 가 기댄다). 라벨에 `(구현중)` 을
# 달지 않는 대신 이 화면 자신의 성숙도는 화면 탭 「구현중」 표지(`pending_source`)가 말한다.
DYNAMIC_CAPA = PageSpec(
    "app_pages/reference_integrity.py",
    "Dynamic Capa",
    ":material/sync_alt:",
    url_path="dynamic_capa",
    reads_scenario=False,
    reads_period=False,
    pending_source="실적 DB",
)
# 활성 시나리오는 읽지만 기간은 오늘 기준 앞뒤 몇 달로 스스로 정한다.
WIP_STATUS = PageSpec(
    "app_pages/wip_status.py",
    _implementing("표준 대비 재공 현황"),
    ":material/inventory_2:",
    reads_period=False,
    pending_source="재공 실적 DB",
)
DYNAMIC_CAPA_SUBPAGES = (WIP_STATUS,)

# 모듈(모델 2 — 2026-11-01 사용자 결정) 색인 화면. 코어 화면이라 **늘 등록**하고(주소로는
# 열린다), 사이드바에는 켜진 모듈이 있을 때만 별도 상자 「모듈」 의 머리로
# 선다(`build_navigation_pages`). 상자는 `SIDEBAR_GROUPS` 밖이다 — 실행 때 `modules/*/module.json`
# 을 읽어 더하는 그룹이다.
INTERNAL_MODULES = PageSpec(
    "app_pages/internal_modules.py",
    "모듈",
    ":material/extension:",
    reads_scenario=False,
    reads_period=False,
)
# 모듈 상자의 slug — 상자 key `internal_modules_box`, CSS 는 `build_sidebar_stylesheet` 가 낸다.
MODULE_GROUP_SLUG: Final = "internal_modules"

# Admin Area 탭. 앞 다섯은 누구에게나 서고 공정 목록 · 원천 품질이 활성 시나리오를 읽는다 — 넷째
# 「부대공정」 은 BDQ 밖 공정의 판(시뮬레이션 DB 판 이력)을 보이고 쓰는 단추는 C-DEP 의 개발자에게만
# 연다(`components/extra_process_admin.py`). 다섯째 「라인 그룹」 은 HOME 공정 필터 그룹 단추가 쓰는
# 공용 대응을 활성 시나리오의 모든 공정 줄로 고치고 저장 벽은 HOME 설정과 같다
# (`components/process_group_editor.py`). 다음 「접속
# · 작업 기록」 은 통합인증이 켜진 서버의 관리자 회차에만 서고 (`sso_identity.viewer_can_audit`)
# 시나리오를 읽지 않으며 사이드바 「기록 조건」 카드를 세운다. 그 뒤 「부하 예외」 는 늘 서고 공정별
# 부하 산출 예외 선언(모든 시나리오에 거는 공용 판 이력)을 보이며, 고르는 공정 목록이 활성 리비전의
# 소요기준을 읽어 시나리오 줄을 세운다 — 저장 단추는 「부대공정」 과 같은 판정으로 C-DEP 의
# 개발자에게만 연다(`components/route_load_exception_admin.py`). 서수로 부르는 앞 여섯이 그대로이게
# `ADMIN_AREA_TABS` 밖 상수다. 맨 끝 「공지」 는 늘 서고(Admin Area 를 여는 사람 — 운영 서버는
# 관리자) 시나리오 · 조건 카드가 없다 (2026-11-17 공지 보드 답 decided 2). 사이드바(`app.py`)가 열린
# 탭을 봐야 해서 라벨을 여기 한 곳에 두고 페이지가 읽는다.
ADMIN_AREA_TAB_KEY = "admin_area_active_tab"
ADMIN_AREA_TABS = (
    ":material/label: Proc Rename",
    ":material/sort: 표시순서 관리",
    ":material/fact_check: 원천 품질",
    ":material/extension: 부대공정",
    ":material/category: 라인 그룹",
)
ADMIN_AREA_LOG_TAB = ":material/history: 접속 · 작업 기록"
ADMIN_AREA_ROUTE_EXCEPTION_TAB = ":material/rule: 부하 예외"
ADMIN_AREA_NOTICE_TAB = ":material/campaign: 공지"
# 관리 기능이라 조회 컨트롤과 떨어뜨려 사이드바 맨 아래에 자기 박스로 둔다. 조회기간은 읽지 않는다.
ADMIN_AREA = PageSpec(
    "app_pages/admin_area.py",
    "Admin Area",
    ":material/admin_panel_settings:",
    reads_period=False,
    has_condition_cards=True,
    condition_tabs=ConditionTabs(
        ADMIN_AREA_TAB_KEY,
        first=ADMIN_AREA_TABS[0],
        labels=frozenset((*ADMIN_AREA_TABS, ADMIN_AREA_ROUTE_EXCEPTION_TAB)),
        card_labels=frozenset({ADMIN_AREA_LOG_TAB}),
        tabs=(
            *ADMIN_AREA_TABS,
            ADMIN_AREA_LOG_TAB,
            ADMIN_AREA_ROUTE_EXCEPTION_TAB,
            ADMIN_AREA_NOTICE_TAB,
        ),
    ),
)
# VOC 는 계산 화면이 아니라 사람이 쓰는 자리라 계산 그룹 어디에도 속하지 않는다. 관리
# 상자에 **같은 층위로** 함께 세운다 — 쓰는 사람이 「여기가 말할 곳」을 찾을 때 맨 아래를
# 본다. 하위가 아닌 이유는 관리 화면과 게시판이 서로를 포함하지 않기 때문이다.
ADMIN_BOX_PAGES: tuple[PageSpec, ...] = (
    PageSpec(
        "app_pages/voc.py",
        "VOC",
        ":material/forum:",
        reads_scenario=False,
        reads_period=False,
        # 글 목록 필터(분류·검색·미답변만)가 자기 조건 카드다.
        has_condition_cards=True,
    ),
)


@dataclass(frozen=True)
class SidebarGroupSpec:
    """사이드바 박스 하나의 선언. `slug` 가 컨테이너 key 와 CSS 선택자의 단일 근거다."""

    slug: str
    main: PageSpec
    subpages: tuple[PageSpec, ...] = ()


# HOME(가운데·큰 글씨)과 Admin Area(조회 컨트롤 아래)는 배치가 달라 `app.py` 가 손수 그린다.
# 나머지 박스는 여기 선언에서 나온다 — 새 그룹을 더할 때 `app.py` 를 함께 고칠 필요가 없다. 계산
# 그룹의 차례는 약속(Static) → 이행(실행 관리) → 생산 진도 → 실적(Dynamic)이다.
SIDEBAR_GROUPS: tuple[SidebarGroupSpec, ...] = (
    SidebarGroupSpec("capa_chatbot", CAPA_CHATBOT),
    SidebarGroupSpec("scenario_management", SCENARIO_MANAGEMENT),
    SidebarGroupSpec("static_capa", STATIC_CAPA, STATIC_CAPA_SUBPAGES),
    SidebarGroupSpec("execution_management", EXECUTION_MANAGEMENT, EXECUTION_MANAGEMENT_SUBPAGES),
    SidebarGroupSpec("production_progress", PRODUCTION_PROGRESS, PRODUCTION_PROGRESS_SUBPAGES),
    SidebarGroupSpec("dynamic_capa", DYNAMIC_CAPA, DYNAMIC_CAPA_SUBPAGES),
)

# 목록 → 개선 지도 주소 인자(screen_links 표가 이 상수를 가리킨다 — 화면은 FE/improve/link.ts).
IMPROVE_FLOOR_PARAM: Final = "floor"
IMPROVE_CARD_PARAM: Final = "card"
IMPROVE_FROM_PARAM: Final = "from"
IMPROVE_TO_PARAM: Final = "to"
IMPROVE_CATS_PARAM: Final = "cats"


@dataclass(frozen=True)
class ReactGroupSpec:
    """새 화면(React)에만 있는 사이드바 상자 — 머리 화면(「현황 요약」) 없이 이름 줄 + 페이지들.
    지금 앱(Streamlit) 메뉴에는 서지 않는다. `after` 는 이 상자가 뒤에 설 `SIDEBAR_GROUPS` 상자
    slug."""

    slug: str
    title: str
    icon: str | None
    after: str
    pages: tuple[PageSpec, ...]


# 새 화면 전용 페이지 — path 는 화면 폴더(`frontend/src/screens/<id>`)라 `Path(path).stem` 이
# 화면 id 다. `app_pages/` 밖이라 `ALL_SPECS` · `st.navigation` 에 들지 않는다(지금 앱 메뉴 0줄 —
# `to_page()` 를 부르지 않는다).
IMPROVE_MAP = PageSpec(
    "frontend/src/screens/improve_map",
    "개선 지도",
    ":material/map:",
    reads_scenario=False,
    reads_period=False,
    has_page_conditions=True,
    in_progress=IMPROVE_UNFINISHED,
)
IMPROVE_CARDS = PageSpec(
    "frontend/src/screens/improve_cards",
    "카드 목록",
    ":material/view_list:",
    reads_scenario=False,
    reads_period=False,
    has_page_conditions=True,
    in_progress=IMPROVE_UNFINISHED,
)
# 개선 보고 — 카드 목록과 같은 선언(화면 칸 조건 · 공통 줄 없음 · 「구현 중」)이고
# 화면 폴더 · 이름 · 그림만 다르다.
IMPROVE_REPORT = replace(
    IMPROVE_CARDS,
    path="frontend/src/screens/improve_report",
    title="개선 보고",
    icon=":material/summarize:",
)
REACT_GROUPS: tuple[ReactGroupSpec, ...] = (
    ReactGroupSpec(
        "production_support",
        "생산 지원",
        ":material/handyman:",
        "production_progress",
        (IMPROVE_MAP, IMPROVE_CARDS, IMPROVE_REPORT),
    ),
)
REACT_SPECS: tuple[PageSpec, ...] = tuple(page for group in REACT_GROUPS for page in group.pages)


@dataclass(frozen=True)
class SidebarSectionSpec:
    """사이드바 구역 제목 한 줄의 선언. `slug` 가 컨테이너 key 와 CSS 선택자의 단일 근거다."""

    slug: str
    title: str
    # 제목 오른쪽의 짧은 뜻풀이. 이 구역의 상자가 **무엇에 걸리는지**를 말한다.
    hint: str = ""

    @property
    def key(self) -> str:
        return f"sidebar_section_{self.slug}"


# 위의 그룹은 **다른 화면으로 가는 목록**이고, 아래(통합 조건 패널 — 시나리오·조회기간과 HOME
# 의 공정 필터·주요공정 히트맵 — 그리고 화면마다의 조건 카드 — 생산 계획의 환산 조건 등)는
# **지금 화면이 읽는 조건**이다. 그 경계에
# 제목 한 줄을 세운다. 화면마다 카드가 달라지므로 뜻풀이는 「이 화면에 적용」이다(2026-09-28
# 사용자 결정). 맨 아래 `Support` 는 다시 목록이므로 제목 대신 앞 간격으로 이 구역과 떨어진다.
CONDITIONS_SECTION = SidebarSectionSpec("conditions", "조회 조건", "이 화면에 적용")
SIDEBAR_SECTIONS: tuple[SidebarSectionSpec, ...] = (CONDITIONS_SECTION,)

ALL_SPECS: tuple[PageSpec, ...] = (
    HOME,
    *(spec for group in SIDEBAR_GROUPS for spec in (group.main, *group.subpages)),
    INTERNAL_MODULES,
    ADMIN_AREA,
    *ADMIN_BOX_PAGES,
)
_IMPLEMENTING_TAIL: Final = f" {IMPLEMENTING_SUFFIX}"
# 모듈 화면이 쓸 수 없는 이름 — 코어 화면 이름에서 「(구현중)」 을 뗀 것.
_CORE_PAGE_TITLES: Final = tuple(spec.title.removesuffix(_IMPLEMENTING_TAIL) for spec in ALL_SPECS)


def core_page_titles() -> tuple[str, ...]:
    """코어 화면 이름(「(구현중)」 뗀 것). 모듈 화면 이름이 이것과 겹치면 그 모듈이 실패한다."""
    return _CORE_PAGE_TITLES


def module_scan() -> ModuleScan:
    """모듈 찾기 결과 — 색인·Admin·탭 줄이 모두 이것만 부른다(같은 프로세스 캐시 칸)."""
    return module_registry.discovered(reserved_titles=_CORE_PAGE_TITLES)


def _tab_path(path: Path) -> str:
    """탭 id·`st.Page` 대상 — 저장소 안이면 저장소 상대 POSIX 경로, 밖(시험 tmp 뿌리)이면 절대 경로.

    탭 줄 data(`tabs[].id`)는 브라우저로 나간다. 서버 경로(사내 Windows 는 사용자 프로필 폴더 =
    계정 이름)를 싣지 않는다. `st.Page`·`st.switch_page` 는 상대 경로를 주 스크립트 폴더 기준으로
    푼다.
    """
    try:
        return path.relative_to(settings.PROJECT_ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def _specs_for(scan: ModuleScan, excluded: frozenset[tuple[str, str]]) -> tuple[PageSpec, ...]:
    specs: list[PageSpec] = []
    for record in scan.active:
        manifest = record.manifest
        if manifest is None:
            continue
        tail = (
            _IMPLEMENTING_TAIL if manifest.maturity in module_registry.IMPLEMENTING_LEVELS else ""
        )
        specs.extend(
            PageSpec(
                path=_tab_path(record.path / page.file),
                title=page.title + tail,
                icon=page.icon,
                url_path=module_registry.page_url_path(manifest.id, page.slug),
                reads_scenario=False,
                reads_period=False,
                module=manifest.id,
            )
            for page in manifest.pages
            if (manifest.id, page.slug) not in excluded
        )
    return tuple(specs)


# (scan, 제외 집합) → 모듈 화면 선언, 그리고 그 선언 → 탭 줄 선언 전체. 회차마다 여러 번 불려도 같은
# 튜플을 돌려준다 — scan 은 프로세스 캐시라 객체가 같으면 내용도 같다(키는 객체 동일성).
_MODULE_SPECS: list[tuple[ModuleScan, frozenset[tuple[str, str]], tuple[PageSpec, ...]]] = []
_RUNTIME_SPECS: list[tuple[tuple[PageSpec, ...], tuple[PageSpec, ...]]] = []


def module_page_specs() -> tuple[PageSpec, ...]:
    """켜진 모듈의 화면 선언(재시작까지 뺀 화면 — `excluded_pages` — 은 없다)."""
    scan = module_scan()
    if not scan.active:
        return ()
    excluded = module_failures.excluded_pages()
    cached = _MODULE_SPECS[0] if _MODULE_SPECS else None
    if cached is not None and cached[0] is scan and cached[1] == excluded:
        return cached[2]
    specs = _specs_for(scan, excluded)
    _MODULE_SPECS[:] = [(scan, excluded, specs)]
    return specs


def runtime_specs() -> tuple[PageSpec, ...]:
    """코어 선언(`ALL_SPECS`)과 켜진 모듈 화면 — 탭 줄이 쓴다. 같은 모듈 선언이면 같은 튜플이다."""
    modules = module_page_specs()
    if not modules:
        return ALL_SPECS
    cached = _RUNTIME_SPECS[0] if _RUNTIME_SPECS else None
    if cached is not None and cached[0] is modules:
        return cached[1]
    specs = (*ALL_SPECS, *modules)
    _RUNTIME_SPECS[:] = [(modules, specs)]
    return specs


@dataclass(frozen=True)
class SidebarGroup:
    """`app.py` 가 사이드바 박스 하나를 그릴 때 쓰는 `st.Page` 묶음."""

    slug: str
    main: st.Page
    subpages: tuple[st.Page, ...]


@dataclass(frozen=True)
class NavigationPages:
    """`app.py`가 사이드바를 그릴 때 쓰는 `st.Page` 묶음."""

    home: st.Page
    groups: tuple[SidebarGroup, ...]
    admin_area: st.Page
    # `admin_area` 와 **같은 층위**로 한 상자에 서는 나머지 페이지들.
    admin_box_pages: tuple[st.Page, ...]
    # 페이지와 그 선언의 짝. `app.py` 가 지금 화면이 읽는 공통 조건을 여기서 찾는다.
    specs: tuple[tuple[st.Page, PageSpec], ...] = ()
    # 모듈 색인 화면. 켜진 모듈이 있으면 `groups` 끝 모듈 상자의 머리이고, 없으면 상자 없이
    # 등록만 된다(주소로는 열린다).
    internal_modules: st.Page | None = None
    # 사이드바에서 뺐지만 등록은 하는 화면 — 운영 서버의 개발자가 아닌 회차의 구현 중 화면
    # (`PageSpec.unfinished`). 주소 · 탭 · 알림으로 열면 `app.py` 가 본문 대신 멈춘다 — 등록에서
    # 빼면 Streamlit 의 「Page not found」 팝업이 뜨고 HOME 으로 떨어진다.
    unlisted: tuple[st.Page, ...] = ()

    def spec_for(self, url_path: str) -> PageSpec | None:
        """주소로 선언을 찾는다. **`st.navigation()` 이 돈 뒤에만** 부른다.

        그 전에는 페이지의 `url_path` 가 채워지지 않아 `AttributeError` 다 — 파일명에서 주소를
        만드는 일을 그 호출이 한다.
        """
        return next((spec for page, spec in self.specs if page.url_path == url_path), None)

    @property
    def ordered(self) -> list[st.Page]:
        """`st.navigation`에 넘길 전체 페이지를 사이드바 표시 순서로 돌려준다."""
        grouped = [page for group in self.groups for page in (group.main, *group.subpages)]
        # 색인 화면은 언제나 정확히 한 번 든다 — 모듈 상자의 머리이거나, 모듈이 없으면 그 자리에
        # 홀로.
        loose = (
            [self.internal_modules]
            if self.internal_modules is not None
            and not any(page is self.internal_modules for page in grouped)
            else []
        )
        return [
            self.home,
            *grouped,
            *self.unlisted,
            *loose,
            self.admin_area,
            *self.admin_box_pages,
        ]


def _module_pages() -> list[tuple[st.Page, PageSpec]]:
    """켜진 모듈 화면의 `st.Page`. 만들다 실패한 화면은 재시작까지 빼고 이번 회차에도 넣지 않는다.

    `st.Page` 는 회차마다 파일이 있는지 본다 — `git pull`·편집 중 잠깐 없을 때도 실패한다.
    결정적이지 않은 실패를 회차마다 들락거리게 두면 사이드바 요소 수가 바뀌어 흐린 사본이 생기고,
    탭은 남는데 누르면 아무 일이 없다. 뺀 화면은 `runtime_specs()` 에서도 빠져 탭 목록과 등록이 늘
    같다.
    """
    pairs: list[tuple[st.Page, PageSpec]] = []
    for spec in module_page_specs():
        try:
            pairs.append((spec.to_page(), spec))
        except Exception as error:  # 한 모듈 화면의 등록 실패가 앱을 깨지 않는다
            module_id = spec.module or ""
            slug = (spec.url_path or "").removeprefix(f"mod-{module_id}-")
            module_failures.exclude_page(module_id, slug, type(error).__name__)
            module_failures.record_failure(
                module_id, page=slug, kind=type(error).__name__, where="load"
            )
    return pairs


def build_navigation_pages(*, hide_unfinished: bool = False) -> NavigationPages:
    """선언을 실제 `st.Page` 객체로 만든다. 켜진 모듈이 있으면 모듈 상자를 끝에 더한다.

    `hide_unfinished`(`sso_identity.unfinished_hidden` — 운영 서버의 개발자가 아닌 회차)가 참이면
    구현 중 화면(`PageSpec.unfinished`)을 그릴 상자에서 뺀다 — 머리가 그런 그룹은 상자째, 아니면 그
    하위만. 뺀 화면은 `unlisted` 로 옮겨 등록은 그대로다(주소가 산다).
    """
    pages: dict[PageSpec, st.Page] = {spec: spec.to_page() for spec in ALL_SPECS}
    groups: list[SidebarGroup] = []
    unlisted: list[st.Page] = []
    for group in SIDEBAR_GROUPS:
        if hide_unfinished and group.main.unfinished:
            unlisted.extend(pages[spec] for spec in (group.main, *group.subpages))
            continue
        hidden = tuple(spec for spec in group.subpages if hide_unfinished and spec.unfinished)
        unlisted.extend(pages[spec] for spec in hidden)
        groups.append(
            SidebarGroup(
                slug=group.slug,
                main=pages[group.main],
                subpages=tuple(pages[spec] for spec in group.subpages if spec not in hidden),
            )
        )
    module_pairs = _module_pages()
    if module_pairs:
        groups.append(
            SidebarGroup(
                slug=MODULE_GROUP_SLUG,
                main=pages[INTERNAL_MODULES],
                subpages=tuple(page for page, _ in module_pairs),
            )
        )
    return NavigationPages(
        home=pages[HOME],
        groups=tuple(groups),
        admin_area=pages[ADMIN_AREA],
        admin_box_pages=tuple(pages[spec] for spec in ADMIN_BOX_PAGES),
        specs=(*((page, spec) for spec, page in pages.items()), *module_pairs),
        internal_modules=pages[INTERNAL_MODULES],
        unlisted=tuple(unlisted),
    )
