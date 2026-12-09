# Purpose: HOME 주요 Case 칩을 누르는 순간 그린 짝을 지금 짝과 다시 견주고 불러오기 확인까지 한다.

"""HOME 주요 Case 칩 누름 확인(`GET /api/v1/views/home/chip-check` — 쓰기 없음).

지금 앱 칩 콜백(`home_main_case_chips._open_slot`)과 같은 차례다 — Streamlit 이 콜백 인자를 그린
회차 값으로 넘기듯 브라우저도 그린 응답의 짝을 들고 있으므로, 누르는 순간 같은 재료로 슬롯을 다시
풀어 견준다.

1. 주요 Case · 공식버전을 다시 읽는다 — 못 읽으면 「주요 Case 를 읽지 못했습니다: …」.
2. 다시 푼 칩이 잠겼거나 짝이 그린 것과 다르면 그 칩 지정이 바뀌었다는 알림(그사이 다른 세션이
   Case 를 다시 지정 · 가리키던 시나리오 보관).
3. 공식 칩은 저장소의 지금 공식버전과 한 번 더 대조한다(`_official_still_current`) — 낡았으면 30초
   확인 칸을 비워 다음 응답이 새 공식버전으로 칩 · 머리 띠를 다시 그리게 한다.
4. 미지정 칩이면 「HOME 설정」 팝업 `비교 · 주요 Case` 탭으로(화면이 연다).
5. 올릴 리비전이면 사이드바 불러오기와 같은 확인(`scenario_mgmt.activation_payload` — 목록 ·
   소속 · 옛 리비전 호환 막힘)을 거쳐 성공 글(`FL-01` 「… 불러왔습니다」)과 프리셋 조회기간을
   돌려준다. 막히면 그 까닭을 알림으로 돌려주고 화면은 앞 시나리오에 남는다.

거절 알림은 모두 확인 필요(`FL-03`)다 — 칩 줄 밑 자리에 그리지 않고 알림창 · Alarm 으로만 간다
(설계 규칙 AMB-05 (나)). 저장하지 않은 편집이 있을 때 사이드바 팝업으로 돌리는 갈래는 화면이 편집본
상태(`/scenario-edits/state`)로 가른다 — 그 탭은 리비전을 바꾸지 않으므로 이 확인은 그때
「불러오기」 가 아니다(같은 판정 `scenario_save.tab_has_work` 면 그 탭의 불러올 때 본 최신을 적지
않는다 — 버리지 않은 편집이 남의 저장 뒤 최신을 본 것처럼 되지 않게).
"""

from __future__ import annotations

from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

CHECK_PATH: Final = "/views/home/chip-check"


def _warning(text: str) -> dict[str, Any]:
    return {"kind": "warning", "text": text}


def check(database: str, index: int, drawn: tuple[str | None, str | None]) -> dict[str, Any]:
    """칩 하나 누름 — `action` 은 load · settings · none(알림만)."""
    from capa_simulation.api import calc_entry, home_view, scenario_save
    from capa_simulation.api.scenario_mgmt import Refused, activation_payload
    from capa_simulation.components.home_main_case_chips import changed_slot_notice, slot_chips
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.persistence.cache import (
        get_scenario_repository,
        load_main_case_targets,
    )
    from capa_simulation.services.main_cases import MAIN_CASE_NUMBERS, main_case_slots

    try:
        targets = load_main_case_targets(database)
        official = home_view._official_identity(database)
    except BOOTSTRAP_ERRORS as exc:
        return {
            "action": "none",
            "notices": [_warning(f"주요 Case 를 읽지 못했습니다: {bootstrap_error_message(exc)}")],
        }
    slots = main_case_slots(
        official=official,
        cases=[targets.profile.case(case_no) for case_no in MAIN_CASE_NUMBERS],
        scenarios=targets.scenarios,
        revisions=targets.revisions,
    )
    chips = slot_chips(
        slots,
        official_release_no=None if official is None else official.release_no,
        active=(None, None),
    )
    chip = chips[index]
    if chip.disabled or chip.target != drawn:
        if index == 0:
            # 공식 칩이 낡았다 — 30초 확인 칸을 비워 다음 응답이 새 공식버전으로 칩 · 머리 띠를
            # 그린다.
            calc_entry.forget_official_recheck()
        return {"action": "none", "notices": [_warning(changed_slot_notice(index))]}
    scenario_id, revision_id = chip.target
    if index == 0:
        try:
            release = get_scenario_repository(database).latest_official_release()
        except BOOTSTRAP_ERRORS as exc:
            return {
                "action": "none",
                "notices": [
                    _warning(f"공식버전을 읽지 못했습니다: {bootstrap_error_message(exc)}")
                ],
            }
        if release is None or (release.scenario_id, release.revision_id) != chip.target:
            calc_entry.forget_official_recheck()
            return {"action": "none", "notices": [_warning(changed_slot_notice(0))]}
    if scenario_id is None or revision_id is None:
        return {"action": "settings", "case": MAIN_CASE_NUMBERS[index - 1]}
    try:
        done = activation_payload(scenario_id, revision_id, note=not scenario_save.tab_has_work())
    except Refused as refused:
        return {"action": "none", "notices": [_warning(refused.message)]}
    return {"action": "load", **done}


def check_route(request: Request) -> JSONResponse:
    """질의 `index`(0 공식 · 1 Case1 · 2 Case2) · `scenario` · `revision`(그린 짝 — 미지정이면 빈
    값)."""
    from capa_simulation.api.app import database, envelope, refusal
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    query = request.query_params
    raw = query.get("index") or ""
    if raw not in ("0", "1", "2"):
        return refusal(422, "bad_index", "칩 차례는 0 · 1 · 2 입니다.")
    drawn = (query.get("scenario") or None, query.get("revision") or None)
    try:
        return envelope(check(database(), int(raw), drawn))
    except BOOTSTRAP_ERRORS as exc:
        return envelope({"action": "none", "notices": [_warning(bootstrap_error_message(exc))]})


ROUTES: Final[tuple[Route, ...]] = (Route(CHECK_PATH, check_route, methods=["GET"]),)
