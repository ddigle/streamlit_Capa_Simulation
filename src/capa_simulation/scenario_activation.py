# Purpose: Atomically activate a persisted scenario revision in the current browser session.

"""Atomically activate a persisted scenario revision in the current browser session."""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from typing import cast

import pandas as pd
import streamlit as st

from capa_simulation.application_bootstrap import ensure_initial_scenario
from capa_simulation.auth import runtime as sso_runtime
from capa_simulation.components import write_guard
from capa_simulation.home_state import (
    HOME_SORT_MEMO_KEY,
    HOME_TOGGLE_DEFAULTS,
    LINE_CLASS_BASE_KEY,
)
from capa_simulation.io.reference_cache import (
    HOME_FIGURE_CACHE_KEY,
    activate_persisted_reference_tables,
    clear_persisted_reference_tables,
)
from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS
from capa_simulation.persistence.cache import (
    get_scenario_repository,
    load_scenario_snapshot_for_activation,
)
from capa_simulation.persistence.models import ScenarioSnapshot
from capa_simulation.plan_grid_keys import SESSION_KEYS as PLAN_GRID_SESSION_KEYS
from capa_simulation.reference_grid_keys import SESSION_KEYS as REFERENCE_GRID_SESSION_KEYS
from capa_simulation.scenario_preset_state import queue_scenario_preset
from capa_simulation.scenario_state import (
    ACTIVE_SCENARIO_KEY,
    ActiveScenario,
    activate_scenario_tables,
    clear_active_scenario,
    reset_active_scenario,
)
from capa_simulation.services.month_filter import available_month_range
from capa_simulation.shared_widget_state import shared_widget_owner_key
from capa_simulation.upeh_assumption_state import (
    UPEH_ASSUMPTION_DEFAULT_PERCENT,
    UPEH_ASSUMPTION_PERCENT_KEY,
)

ACTIVE_PERSISTED_SCENARIO_ID_KEY = "active_persisted_scenario_id"
ACTIVE_PERSISTED_REVISION_ID_KEY = "active_persisted_revision_id"
ACTIVE_PERSISTED_SESSION_REVISION_KEY = "active_persisted_session_revision"
OFFICIAL_BOOTSTRAP_ATTEMPTED_KEY = "official_scenario_bootstrap_attempted"
# 머리 띠가 「지금 이 세션에 적용 중인 시나리오」를 적을 값. 활성화할 때 한 번 스냅샷에서 떠 두고
# 회차마다는 이것만 읽는다 — HOME 의 회차가 DB 를 다시 보거나 캐시된 스냅샷(표 전체를 매번
# 깊은 복사한다)을 꺼내지 않게 한다(2026-10-03 사용자 원칙). 핫리로드 뒤에도 읽히게 클래스가
# 아니라 평범한 dict 로 둔다.
ACTIVE_SCENARIO_LABEL_KEY = "active_scenario_label"
# 올라와 있는 시나리오의 최신 리비전 — {확인 시각, 시나리오 id, 최신 rN}. 남이 그 시나리오에 새
# 리비전을 저장했는가를 사이드바 시나리오 줄 배지·머리 띠(「최신 rN 있음」 — 설비 시나리오 줄과
# 같은 말)가 이 값만 읽어 안다. `app.py` 가 `check_active_scenario_latest` 로
# `LATEST_RECHECK_SECONDS` 에 한 번 저장소를 본다(공식버전 확인 `intro_summary.RECHECK_SECONDS` 와
# 같은 주기 — AGENTS 규칙 23).
ACTIVE_SCENARIO_LATEST_KEY = "active_scenario_latest_check_v1"
LATEST_RECHECK_SECONDS = 30.0
# 불러올 때 본 그 시나리오의 최신 리비전 — (시나리오 id, 리비전 id). 신규 리비전 저장이 저장소에
# 넘겨 쓰기 잠금 안에서 지금 최신과 견준다(`save_revision(expected_active_revision_id=…)`).
# 본 값 칸이라 `write_guard` 길(`remember_seen` · `seen` · `forget_seen`)로만 적고 읽는다.
# 활성화만 적고(제 저장 뒤에는 방금 쓴 리비전) 활성화 해제가 지운다 — 위 30초 확인 값으로 고쳐
# 적지 않는다(고쳐 적으면 남의 저장 뒤 한 주기만 지나도 대조가 지나 그 저장을 모른 채 덮는다).
SEEN_LATEST_REVISION_KEY = "active_persisted_seen_latest_revision_v1"

# HOME 토글 키와 기본값은 UI 의존성이 없는 `home_state` 에서 함께 가져온다. 화면 모듈을
# 거꾸로 import 하지 않아 순환이 없고, 키를 바꾸거나 토글을 추가해도 초기화가 함께 바뀐다.
# Figure 캐시 키도 `io/reference_cache` 의 선언 한 곳을 쓴다.
#
# 시나리오를 바꿀 때 푸는 것은 두 가지다(`_STALE_UI_KEYS` 가 둘을 합친 목록이다).
#
# 1. **앞 시나리오의 값이 담긴 칸**(`_STALE_VALUE_KEYS`). 지우지 않으면 새 시나리오 화면에 옛
#    수치가 그려진다. 위젯이 아니라서 지우면 그만이다.
# 2. **HOME 의 토글 전부**(`HOME_TOGGLE_DEFAULTS`). 토글은 모두 기준정보 위에 무언가를 얹거나
#    빼는 스위치이고, 켠 사람은 **그 시나리오**를 보며 켰다. 켠 채로 시나리오를 바꾸면 얹힌 것이
#    새 계획 위에 그대로 남는데 — 확보율 보정은 확보율을 통해 B/N 순위·Top5 막대·히트맵까지
#    바꾼다 — 화면에는 토글이 켜져 있으니 사용자는 그것을 새 시나리오의 원래 값으로 읽는다.
#    새 시나리오는 있는 그대로 먼저 보이고, 얹을 것은 사용자가 다시 켠다. **토글은 지우지 않고
#    기본값을 적는다** — 까닭은 `_release_stale_ui_state` 에 있다.
#
# 토글을 푸는 것은 **보는 내용이 바뀌는 경로**뿐이다 — 불러오기·부트스트랩·활성화 해제·새
# 시나리오(복제·BigDataQuery 등록). 활성 시나리오의 새 리비전 저장(`activate_saved_revision`)은
# 방금 보던 내용을 그대로 적은 것이라 토글의 전제가 바뀌지 않으므로 토글을 건드리지 않는다. 값
# 칸은 저장에서도 버린다 — 리비전이 바뀌어 편집 화면의 원본 토큰이 달라지고(적용하지 않은 편집은
# 저장·불러오기에 사라진다는 약속), Figure 캐시 칸은 새 리비전의 내용 토큰으로 다시 채워진다.
# 토글과 같은 길에서만 지우는 값 칸도 있다(`_CONTENT_VALUE_KEYS`) — 사이드바 「라인 그룹」 기준값은
# 그 시나리오에서 누른 그룹의 앞 판정 대상이라 불러온 판정 대상이 마침 한 그룹과 같아도 남기지 않고,
# 새 리비전 저장은 보던 판정 대상을 그대로 적으니 둔다.
#
# **UPEH 가정 %**(공정 Capa 상세·필요 단축 일정이 함께 쓰는 세션 가정)도 같은 까닭으로 같은 경로에서
# 100 을 적는다 — 새 시나리오는 있는 그대로 먼저 보여야 한다. 적용 구간(시작·끝 월)은 조회 조건이라
# 둔다. 이 칸은 HOME 토글이 아니어서 `_STALE_UI_KEYS` 에 넣지 않고 `_release_stale_ui_state` 가 따로
# 적는다.
#
# 탭과 조회 조건(필터·분류 수준)은 **넣지 않는다.** 그것들은 무엇을 보고 있는지일 뿐 값에
# 닿지 않으므로, 지우면 시나리오를 바꿀 때마다 보던 자리를 다시 찾아야 한다.
#
# 「HOME 의 토글 전부」를 손으로 세지 않는다. `tests/test_scenario_activation.py` 가
# `home_preference` 의 토글 키를 훑어 빠진 것을 잡는다 — 「확보율 보정」 토글이 나중에 추가되면서
# 목록에 들어오지 않아 이 규칙이 한동안 반쪽이었던 적이 있다.
_STALE_VALUE_KEYS = (
    "load_conversion_source_token",
    "reference_data_source_token",
    "load_conversion_own_change",
    "reference_data_own_change",
    HOME_FIGURE_CACHE_KEY,
    HOME_SORT_MEMO_KEY,
    # 기준 정보 · 생산 계획 편집 그리드의 표마다 초안·이력과 반영 전 op — 앞 시나리오 양식에 붙은
    # 편집이다. 세션 칸이라 다른 화면에 있어도 변경 칩·화면 탭 점이 세므로 바꾸는 자리에서 지운다.
    *REFERENCE_GRID_SESSION_KEYS,
    *PLAN_GRID_SESSION_KEYS,
)
_STALE_UI_KEYS = (*_STALE_VALUE_KEYS, *HOME_TOGGLE_DEFAULTS)
_CONTENT_VALUE_KEYS = (LINE_CLASS_BASE_KEY,)


def _release_stale_ui_state(*, release_toggles: bool) -> None:
    """앞 시나리오의 값이 담긴 칸은 지우고, HOME 토글과 UPEH 가정 % 에는 기본값을 **적는다.**

    `release_toggles=False`(활성 시나리오의 새 리비전 저장)이면 값 칸만 지우고 토글 칸은 그대로
    둔다 — 적지도 지우지도 않으므로 브라우저가 들고 있는 값과 서버 값이 계속 같다. 토글 길에서만
    지우는 값 칸(`_CONTENT_VALUE_KEYS`)도 그때는 둔다.

    토글 칸을 지우기(`pop`)만 하면 서버는 기본값으로 그리지만 브라우저는 그 사실을 듣지 못한다.
    Streamlit 은 위젯 값이 세션 API 로 **새로 적혔을 때만** 브라우저에 새 값을 보내는데, 지운
    칸은 적힌 것이 아니라 없어진 것이다. 그래서 화면에는 토글이 켜진 채 남고, 다음 조작 하나가
    그 옛 값을 되보내 토글이 되살아났다 — 그 조작은 「다른 위젯도 바뀐」 상호작용이 되어 빈
    프래그먼트 대신 앱 전체를 다시 돌렸다(2026-10-08 안정화 점검 B1, AGENTS 9장 「pop 하지
    말고 새 값을 적는다」).

    적은 값이 브라우저에 닿으려면 **그 회차에 토글 위젯이 만들어지기 전에** 적어야 한다(만든
    뒤에는 Streamlit 이 적기를 막는다). 부르는 곳은 모두 그 조건을 지킨다 — 사이드바 시나리오
    팝업의 「불러오기」(토글을 그리지 않는 프래그먼트 실행)와 시나리오 관리 화면·BigDataQuery
    등록은 토글을 그리지 않는 자리에서 적고 곧바로 `st.rerun()` 한다(그 재실행은 세션을 다지지
    않아 적은 값이 「새 값」인 채로 다음 회차의 토글에 닿는다). HOME 주요 Case 칩
    (`home_main_case_chips`)은 같은 불러오기를 단추 **콜백**에서 부른다 — 콜백은 회차 스크립트보다
    먼저 돌아 그 회차의 토글 위젯이 서기 전에 적는다.
    새 세션의 공식버전 부트스트랩은 `navigation.run()` 앞이다. 토글이 기본값을 위젯 `value=` 로
    받지 않는 것도 이 때문이다 — `components/home_preference.render_home_view_card`.
    """
    for key in (*_STALE_VALUE_KEYS, *(_CONTENT_VALUE_KEYS if release_toggles else ())):
        st.session_state.pop(key, None)
    if not release_toggles:
        return
    for key, default in HOME_TOGGLE_DEFAULTS.items():
        st.session_state[key] = default
    # UPEH 가정 % 는 두 화면이 나눠 쓰는 위젯이다(`shared_widget_state`). 값을 적고 주인 칸을 지워,
    # 다음에 그 위젯을 그리는 화면이 이 값을 다시 적어 브라우저에 알리게 한다.
    st.session_state[UPEH_ASSUMPTION_PERCENT_KEY] = UPEH_ASSUMPTION_DEFAULT_PERCENT
    st.session_state.pop(shared_widget_owner_key(UPEH_ASSUMPTION_PERCENT_KEY), None)


@dataclass(frozen=True)
class ActiveScenarioLabel:
    """머리 띠에 적는 활성 시나리오의 이름표. 값은 활성화한 스냅샷에서 한 번 떠 둔 것이다."""

    scenario_id: str
    revision_id: str
    scenario_name: str
    simulation_code: str
    source_type: str
    # 원천 등록시점. 원천에 등록시점이 없으면(내장 시드·CSV·복제) 시나리오를 만든 시각이다.
    registered_at: datetime
    revision_no: int
    revision_name: str
    # 리비전을 저장한 시각.
    saved_at: datetime
    # 시나리오 기간 — 생산계획(`RQ_PKG_PLAN`)에 있는 첫 달·끝 달. 조회기간과 다르다.
    first_month: int | None
    last_month: int | None


def _plan_months(snapshot: ScenarioSnapshot) -> tuple[int | None, int | None]:
    plan = snapshot.tables.get("RQ_PKG_PLAN")
    if plan is None:
        return None, None
    try:
        first, last = available_month_range(plan, "RQ_PKG_PLAN")
    except (ValueError, TypeError):
        # 계획이 비었거나 월이 없는 리비전도 활성화는 된다. 머리 띠는 기간만 빼고 적는다.
        return None, None
    return first, last


def _remember_label(snapshot: ScenarioSnapshot) -> None:
    scenario = snapshot.scenario
    revision = snapshot.revision
    first, last = _plan_months(snapshot)
    st.session_state[ACTIVE_SCENARIO_LABEL_KEY] = {
        "scenario_id": scenario.scenario_id,
        "revision_id": revision.revision_id,
        "scenario_name": scenario.scenario_name,
        "simulation_code": scenario.source_simulation_code,
        "source_type": scenario.source_type,
        "registered_at": scenario.source_registered_at or scenario.created_at,
        "revision_no": revision.revision_no,
        "revision_name": revision.revision_name,
        "saved_at": revision.created_at,
        "first_month": first,
        "last_month": last,
    }


def active_scenario_label() -> ActiveScenarioLabel | None:
    """이 세션에 올라와 있는 리비전의 이름표. 아직 활성화하지 않았거나 값이 어긋나면 `None`.

    세션만 읽는다(DB·캐시를 보지 않는다). 이름표의 리비전이 지금 활성 리비전과 다르면 믿지 않는다.
    """
    held = st.session_state.get(ACTIVE_SCENARIO_LABEL_KEY)
    if not isinstance(held, dict):
        return None
    if held.get("revision_id") != active_persisted_revision_id():
        return None
    try:
        return ActiveScenarioLabel(**held)
    except TypeError:
        return None


def remember_active_scenario_latest(
    scenario_id: str, latest_revision_no: int | None, *, now: float | None = None
) -> None:
    """그 시나리오의 최신 리비전 번호를 지금 본 값으로 적는다(`ACTIVE_SCENARIO_LATEST_KEY`).
    시나리오 팝업도 목록을 읽은 회차에 부른다 — 팝업과 줄이 서로 다른 말을 오래 하지 않게."""
    st.session_state[ACTIVE_SCENARIO_LATEST_KEY] = {
        "checked_at": time.monotonic() if now is None else now,
        "scenario_id": scenario_id,
        "latest_revision_no": latest_revision_no,
    }


def check_active_scenario_latest(database_path: str, *, now: float | None = None) -> None:
    """올라와 있는 시나리오의 최신 리비전 번호를 확인해 세션에 적는다(E2E #102).

    `app.py` 가 공식버전 요약 뒤·머리 띠 앞에서 **매 회차** 부르지만, 같은 시나리오를
    `LATEST_RECHECK_SECONDS` 안에 본 적이 있으면 저장소를 보지 않는다 — 회차마다 그리는 줄·띠는 이
    값만 읽는다(규칙 23). 다른 시나리오를 불러온 회차에는 곧바로 다시 본다. 보관본도 본다 — 보관해도
    최신 번호는 그대로다(목록에 없으면 None). 읽지 못하면 들고 있던 값을 두고 다음 주기에 다시 본다.
    """
    scenario_id = active_persisted_scenario_id()
    if scenario_id is None:
        st.session_state.pop(ACTIVE_SCENARIO_LATEST_KEY, None)
        return
    moment = time.monotonic() if now is None else now
    held = st.session_state.get(ACTIVE_SCENARIO_LATEST_KEY)
    same = isinstance(held, dict) and held.get("scenario_id") == scenario_id
    if same and isinstance(held, dict):
        checked_at = held.get("checked_at")
        if isinstance(checked_at, float) and moment - checked_at < LATEST_RECHECK_SECONDS:
            return
    try:
        listed = get_scenario_repository(database_path).list_scenarios(include_archived=True)
    except BOOTSTRAP_ERRORS:
        if same and isinstance(held, dict):
            held["checked_at"] = moment
        return
    found = next((item for item in listed if item.scenario_id == scenario_id), None)
    remember_active_scenario_latest(
        scenario_id, found.active_revision_no if found is not None else None, now=moment
    )


def newer_active_revision_no() -> int | None:
    """올라와 있는 리비전보다 새 리비전이 그 시나리오에 있으면 그 최신 번호(「최신 rN 있음」),
    없거나 모르면 None. **세션만 읽는다**(`check_active_scenario_latest` 가 적은 값과 이름표). 제
    저장 뒤에는 이름표 번호가 확인 값 이상이라 서지 않는다 — 리비전은 append-only 라 확인 값은 늘
    아래 한계다."""
    label = active_scenario_label()
    held = st.session_state.get(ACTIVE_SCENARIO_LATEST_KEY)
    if label is None or not isinstance(held, dict) or held.get("scenario_id") != label.scenario_id:
        return None
    latest = held.get("latest_revision_no")
    if not isinstance(latest, int) or latest <= label.revision_no:
        return None
    return latest


def rename_active_scenario_label(scenario_id: str, scenario_name: str) -> None:
    """시나리오명을 바꿨을 때 그 시나리오가 올라와 있으면 이름표의 이름도 바꾼다."""
    held = st.session_state.get(ACTIVE_SCENARIO_LABEL_KEY)
    if isinstance(held, dict) and held.get("scenario_id") == scenario_id:
        st.session_state[ACTIVE_SCENARIO_LABEL_KEY] = {**held, "scenario_name": scenario_name}


def rename_active_revision_label(revision_id: str, revision_name: str) -> None:
    """리비전명을 바꿨을 때 그 리비전이 올라와 있으면 이름표의 리비전명만 바꾼다.

    활성화 함수는 부르지 않는다 — 내용은 그대로라 HOME 토글·미저장 편집을 풀 까닭이 없다. 다른
    세션의 이름표는 그 세션이 다시 불러올 때 바뀐다(시나리오명 변경과 같다).
    """
    held = st.session_state.get(ACTIVE_SCENARIO_LABEL_KEY)
    if isinstance(held, dict) and held.get("revision_id") == revision_id:
        st.session_state[ACTIVE_SCENARIO_LABEL_KEY] = {**held, "revision_name": revision_name}


def activate_persisted_snapshot(snapshot: ScenarioSnapshot) -> ActiveScenario:
    """보는 내용을 다른 리비전으로 바꾼다 — 불러오기·부트스트랩·새 시나리오. HOME 토글을 푼다.

    표를 올리고 프리셋을 다음 위젯 그리기 앞에 걸어 둔다. 같은 시나리오의 다른 리비전을 불러올
    때도 푼다 — 리비전마다 내용이 다르다. 스냅샷 머리의 최신 리비전(여는 길은 열 때 새로 읽는다 —
    `load_scenario_snapshot_for_activation`)을 불러올 때 본 최신으로 적는다
    (`SEEN_LATEST_REVISION_KEY`).
    """
    return _activate(
        snapshot, release_toggles=True, seen_latest=snapshot.scenario.active_revision_id
    )


def activate_saved_revision(snapshot: ScenarioSnapshot) -> ActiveScenario:
    """방금 저장한 **활성 시나리오의 새 리비전**을 올린다. HOME 토글은 건드리지 않는다.

    저장한 리비전은 세션이 보던 내용을 그대로 적은 것이라 토글을 켠 전제(그 시나리오, 그 내용)가
    바뀌지 않는다. 풀면 저장할 때마다 켜 둔 선행 B/O·확보율 보정을 다시 켜야 한다. 스냅샷이 지금
    활성인 시나리오의 것이 아니면 내용이 바뀐 것이므로 `activate_persisted_snapshot` 처럼 푼다.
    본 최신은 방금 쓴 리비전이다 — 스냅샷 머리는 쓰기 트랜잭션 뒤에 읽어 그 사이 남의 저장일 수
    있다.
    """
    same_scenario = snapshot.scenario.scenario_id == active_persisted_scenario_id()
    return _activate(
        snapshot, release_toggles=not same_scenario, seen_latest=snapshot.revision.revision_id
    )


def _activate(
    snapshot: ScenarioSnapshot, *, release_toggles: bool, seen_latest: str
) -> ActiveScenario:
    version = activate_persisted_reference_tables(
        snapshot.tables,
        snapshot.revision.revision_id,
    )
    active = activate_scenario_tables(
        snapshot.tables,
        reference_version=version,
        revision=snapshot.revision.revision_no,
    )
    st.session_state[ACTIVE_PERSISTED_SCENARIO_ID_KEY] = snapshot.scenario.scenario_id
    st.session_state[ACTIVE_PERSISTED_REVISION_ID_KEY] = snapshot.revision.revision_id
    st.session_state[ACTIVE_PERSISTED_SESSION_REVISION_KEY] = active["revision"]
    # 본 최신은 표 · 활성 키를 다 올린 뒤에 적는다 — 앞서 적으면 끊긴 활성화가 옛 편집을 든 채 새
    # 머리를 본 최신으로 들어 남의 저장을 덮는다.
    write_guard.remember_seen(
        SEEN_LATEST_REVISION_KEY, (snapshot.scenario.scenario_id, seen_latest)
    )
    _remember_label(snapshot)
    _release_stale_ui_state(release_toggles=release_toggles)
    queue_scenario_preset(snapshot.preset)
    return active


def builtin_seed_allowed() -> bool:
    """빈 저장소에 내장 합성 시드를 「공식 v1」 로 스스로 올려도 되는 서버인가 — 운영 서버
    (`SsoConfig.operational` — Admin Area 잠금 `sso_identity.admin_area_locked` 와 같은 판정)가
    아니다. 개발 `app.py` · 사내 WebIDE · 사내 PC 는 지금처럼 시드로 시작하고, 운영 서버의 빈
    저장소는 공식버전 없음으로 선다(2026-11-14 물음 보드 seed (nopub))."""
    return not sso_runtime.config().operational


def bootstrap_latest_official_scenario(database_path: str) -> bool:
    """Activate the latest official revision once for a new browser session.

    저장소가 비었으면 운영 서버가 아닐 때만 내장 시드로 첫 공식버전을
    세운다(`builtin_seed_allowed`).
    """
    if active_persisted_revision_id() is not None:
        return False
    if st.session_state.get(OFFICIAL_BOOTSTRAP_ATTEMPTED_KEY) is True:
        return False
    repository = get_scenario_repository(database_path)
    bootstrap = ensure_initial_scenario(repository, seed=builtin_seed_allowed())
    release = bootstrap.release
    if release is None:
        st.session_state[OFFICIAL_BOOTSTRAP_ATTEMPTED_KEY] = True
        return False
    snapshot = load_scenario_snapshot_for_activation(database_path, release.revision_id)
    activate_persisted_snapshot(snapshot)
    st.session_state[OFFICIAL_BOOTSTRAP_ATTEMPTED_KEY] = True
    return True


def clear_persisted_scenario_activation() -> None:
    clear_persisted_reference_tables()
    clear_active_scenario()
    for key in (
        ACTIVE_PERSISTED_SCENARIO_ID_KEY,
        ACTIVE_PERSISTED_REVISION_ID_KEY,
        ACTIVE_PERSISTED_SESSION_REVISION_KEY,
        OFFICIAL_BOOTSTRAP_ATTEMPTED_KEY,
        ACTIVE_SCENARIO_LABEL_KEY,
    ):
        st.session_state.pop(key, None)
    write_guard.forget_seen(SEEN_LATEST_REVISION_KEY)
    _release_stale_ui_state(release_toggles=True)


def active_persisted_scenario_id() -> str | None:
    value = st.session_state.get(ACTIVE_PERSISTED_SCENARIO_ID_KEY)
    return value if isinstance(value, str) else None


def active_persisted_revision_id() -> str | None:
    value = st.session_state.get(ACTIVE_PERSISTED_REVISION_ID_KEY)
    return value if isinstance(value, str) else None


def seen_latest_revision_id(scenario_id: str) -> str | None:
    """`scenario_id` 를 불러올 때 본 그 시나리오의 최신 리비전 id(`SEEN_LATEST_REVISION_KEY`). 다른
    시나리오의 값이거나 비었으면 None — 부르는 쪽은 대체하지도 「대조 안 함」 으로 넘기지도 않고
    저장하지 않는다(`write_guard.SEEN_MISSING_MESSAGE`)."""
    held = write_guard.seen(SEEN_LATEST_REVISION_KEY)
    if not isinstance(held, tuple) or len(held) != 2 or held[0] != scenario_id:
        return None
    return held[1] if isinstance(held[1], str) else None


def discard_unsaved_scenario_changes(
    reference_tables: dict[str, pd.DataFrame], reference_version: int
) -> ActiveScenario:
    """저장하지 않은 편집을 버리고 올라와 있는 리비전으로 되돌린다. 되돌린 뒤에는 미저장이 아니다.

    `reset_active_scenario` 는 표를 올라와 있는 리비전의 표로 갈아 끼우되 `revision` 을 올린다 —
    편집 UI 가 그 번호로 새로 선다. 그 번호를 **저장 표시에도 적어야** 「편집 되돌리기」를 누른 뒤
    미저장 배지·버튼·불러오기 잠금이 풀린다. 적지 않으면 내용은 저장본과 같은데 번호가 달라 계속
    미저장으로 읽힌다(2026-09-29 2차 리뷰에서 재현). 저장본이 없는 세션(내장 시드)은 표시를 만들지
    않는다 — 거기엔 되돌아갈 저장본이 없다.
    """
    active = reset_active_scenario(reference_tables, reference_version)
    if isinstance(st.session_state.get(ACTIVE_PERSISTED_SESSION_REVISION_KEY), int):
        st.session_state[ACTIVE_PERSISTED_SESSION_REVISION_KEY] = active["revision"]
    # 「편집 되돌리기」 는 **모든 화면의** 적용하지 않은 편집도 버린다. 기준 정보 그리드 초안은
    # 리비전만 바뀐 회차에 내용이 그대로인 표의 것을 남기므로(다른 화면의 적용 —
    # `reference_data.py`) 여기서 따로 지운다(불러오기·저장은 `_release_stale_ui_state` 가 지운다).
    # 생산 계획 그리드 초안도 세션 칸이라 그 화면을 다시 열기 전까지 남지 않게 함께 지운다.
    for key in (*REFERENCE_GRID_SESSION_KEYS, *PLAN_GRID_SESSION_KEYS):
        st.session_state.pop(key, None)
    return active


def has_unsaved_scenario_changes() -> bool:
    saved_revision = st.session_state.get(ACTIVE_PERSISTED_SESSION_REVISION_KEY)
    current = st.session_state.get(ACTIVE_SCENARIO_KEY)
    if not isinstance(saved_revision, int) or not isinstance(current, dict):
        return False
    scenario = cast(ActiveScenario, current)
    return scenario["revision"] != saved_revision
