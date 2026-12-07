# Purpose: 호기 없는 Space 현황을 지금 화면 「샘플 데이터」 끈 모습으로 짓는 재료를 낸다.

"""호기 없는 Space 현황(11차 SAMPLE (나) — 12-05 아침 답 「끈 모습만 마저」).

지금 화면(`app_pages/space_status.py`)은 설비 저장본이 없거나 그 설비 마스터가 비면 합성 데모
fleet 을 덮고(`using_sample_equipment`), 「샘플 데이터」 스위치를 끈 세션이면 빈 fleet 으로 선다
(`no_fleet`). 새 앱에는 스위치가 없어(끝 검토 R12 · 가정 AE11 그대로) 늘 그 끈 모습이다.

- **재료** — 세 표는 빈 설비 마스터 · 빈 비가동 일정(지금 `empty_equipment_master` ·
  `empty_downtime_schedule`)이고, 편집본은 설비 마스터 탭과 같은 저장본(`equipment_drafts.
  session_snapshot` — 저장본이 없으면 빈 세 표 · `EMPTY_REVISION_TOKEN`)에서 선다. 같은 (사람, 탭)
  편집본 · 같은 토큰이라 Space 를 열어도 설비 마스터의 첫 데이터 편집을 다시 세우지 않는다.
- **조건** — 색 기준 라디오 · 그룹 체크 · 공용 공정 줄을 세우지 않고 「Space 조건」 카드에 값 한
  마디(`NO_UNITS_MARK`)와 풍선(`SPACE_NO_UNITS_HELP`)만 둔다. 색 기준은 공정구분 기본 색이고 남은
  「필요 단축」 은 쉰다(화면이 값을 기본으로 되돌린다 — 지금 `sidebar_rows_stale`).
- **본문 머리** — 제목(아이콘 `pending` · 풍선) + 점선 자리 「설비 운영 DB 연결 대기」(지금
  `render_pending_source` — 자리 상자 화면과 같은 짜임 `pending_view.pending_tooltip`).
- **편집** — 층 배치 편집은 잠근다(편집본이 서지 않는 화면 — 지금 꺼진 토글 `NO_FLEET_LAYOUT_LOCK`).
  FAB 전체 배치는 설비 리비전과 무관한 현행값이라 고치고 저장한다(2026-10-03 결정 2). 저장 안 한
  배치 상자 · 「배치 저장」 · 「모두 버리기」 는 FAB 대기분만 본다(지금 `frames=None` 갈래 — 설비
  마스터 탭의 저장 안 한 편집은 그대로 둔다). 「공식과 견주기」 는 지금 화면처럼 샘플 갈래 글로
  잠근다.

글은 지금 화면 파일 글자 그대로를 옮겨 둔 것이다(화면 파일은 import 하면 화면을 그린다) — 시험
(`tests/test_web_space_no_fleet.py`)이 AppTest 화면의 위젯 글 · 풍선과 맞댄다.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.space_draft import SpaceDraft
    from capa_simulation.api.space_editor import SpaceContext
    from capa_simulation.equipment_scenario_activation import EquipmentSession, SpaceEditMode
    from capa_simulation.persistence.equipment_repository import EquipmentSnapshot

# 「조회할 호기 없음」 풍선 — 새 앱 글(stale-texts (가) — 지금 `sample_data.NO_UNITS_HELP` 는 「샘플
# 데이터」 스위치를 가리키는데 새 앱에는 스위치가 없어 그 구절을 뺀다, 지금 앱 글은 그대로).
# 가용설비 Summary 카드 · Static 대비 일정 표지 · Space 카드 풍선(뒤에 `SPACE_NO_UNITS_TAIL`)과 필요
# 단축 일정 카드 표지가 함께 쓴다.
NO_UNITS_HELP: Final = (
    "가용설비 현황 「설비 마스터」 탭에서 호기를 입력하면 화면을 살펴볼 수 있습니다."
)
# 지금 화면 글(`app_pages/space_status.py`).
SPACE_NO_UNITS_TAIL: Final = (
    " 호기가 없어도 본문의 S.PKG FAB 전체 배치(층 블록·영역·글자)는 고치고 저장할 수 있습니다."
)
NO_FLEET_LAYOUT_LOCK: Final = "설비 마스터를 저장한 뒤 배치를 편집합니다."
# 호기 없는 화면의 「공식과 견주기」 잠김 글 — 새 앱 글(stale-texts (가) — 지금 「샘플 데이터에는
# …」 은 없는 스위치를 가리킨다). 이름의 'sample' 은 보이지 않는 열쇠 낱말이라 그대로.
SAMPLE_COMPARE_LOCK: Final = "설비 저장본이 없어 공식과 견줄 배치가 없습니다."
FAB_DISCARD_ALL_HELP: Final = (
    "저장 안 한 S.PKG FAB 전체 배치를 버리고 저장본(없으면 기본 배치)으로 돌아갑니다."
)
NOTHING_TO_SAVE: Final = "저장할 배치 변경이 없습니다."
PENDING_SUBJECT: Final = "Space 현황"
PENDING_SOURCE: Final = "설비 운영 DB"
PENDING_EXPECTS: Final = (
    "호기별 **동 · 층 · X좌표 · Y좌표 · Xsize · Ysize** — 배치도의 사각형 하나가 이 여섯 값입니다",
    "**레이아웃표시** 플래그 — 도면에 올릴 호기를 가릅니다",
    "동·층별 캔버스 치수",
    "생애주기 상태를 만드는 일정 여섯 개와 비가동 일정",
)


def fleet_of(
    session: EquipmentSession,
) -> tuple[EquipmentSnapshot, pd.DataFrame, pd.DataFrame, bool]:
    """세션의 (저장본, 그릴 설비 마스터, 비가동 일정, 호기 없음). 호기가 없으면(저장본이 없거나 설비
    마스터가 빔 — 지금 `latest_snapshot is None or latest_snapshot.equipment.empty`) 빈 두 표와 설비
    마스터 탭이 편집본을 세우는 저장본(`session_snapshot`)이다. 있으면 그 쌍의 계산 프레임(일정 없는
    호기 뺌 — 지금 G2)."""
    from capa_simulation.api.equipment_drafts import session_snapshot
    from capa_simulation.services.equipment_contract import (
        empty_downtime_schedule,
        empty_equipment_master,
    )

    snapshot = session.snapshot
    if snapshot is not None and not snapshot.equipment.empty:
        _, equipment, downtime = snapshot.calculation_frames()
        return snapshot, equipment, downtime, False
    return session_snapshot(session), empty_equipment_master(), empty_downtime_schedule(), True


def no_fleet(context: SpaceContext) -> bool:
    return bool(getattr(context, "no_fleet", False))


def space_no_units_help() -> str:
    """「조회할 호기 없음」 풍선 — 새 앱 공용 글(`NO_UNITS_HELP` — 스위치 구절 없음) 뒤에 이 화면 한
    마디(지금 `SPACE_NO_UNITS_HELP` 꼬리 그대로)."""
    return NO_UNITS_HELP + SPACE_NO_UNITS_TAIL


def card() -> dict[str, Any]:
    """호기 없는 「Space 조건」 카드 — 값 한 마디 + 풍선만(라디오 · 그룹 체크 없음)."""
    from capa_simulation.components.sample_data import NO_UNITS_MARK
    from capa_simulation.services.space_color_basis import COLOR_BASIS_LINE_TYPE

    return {
        "label": "",
        "help": "",
        "options": [],
        "locked": {},
        "value": COLOR_BASIS_LINE_TYPE,
        "groups": [],
        "capaEmpty": None,
        "noUnits": {"text": NO_UNITS_MARK, "help": space_no_units_help()},
    }


def pending_source() -> dict[str, Any]:
    """본문 머리 「연결 대기」 — 제목(아이콘 · 풍선) + 점선 자리(지금 `render_pending_source`)."""
    from capa_simulation.api.pending_view import (
        PENDING_ICON,
        PENDING_SLOT_MIN_HEIGHT,
        pending_tooltip,
    )

    return {
        "heading": {
            "icon": PENDING_ICON,
            "text": PENDING_SUBJECT,
            "help": pending_tooltip(PENDING_SOURCE, PENDING_EXPECTS, ""),
        },
        "slot": {
            "title": f"{PENDING_SOURCE} 연결 대기",
            "text": "",
            "min_height": PENDING_SLOT_MIN_HEIGHT,
            "print_min_height": PENDING_SLOT_MIN_HEIGHT,
        },
    }


def locked_mode(context: SpaceContext, mode: SpaceEditMode) -> SpaceEditMode:
    """호기 없는 화면의 편집 판정 — 층 배치 편집만 잠근다(편집본이 서지 않는다 — 지금 `editable =
    buffer_frames is not None and …`). FAB · 층 사용 · 캔버스 판정은 그대로다."""
    if not no_fleet(context):
        return mode
    return replace(mode, layout="locked", lock_reason=NO_FLEET_LAYOUT_LOCK, lock_action=None)


def fab_only(context: SpaceContext, draft: SpaceDraft | None) -> SpaceDraft | None:
    """읽기 자리가 보는 편집본 — 호기 없는 화면이면 FAB 대기분만 든 겉본(세 표 · 층 값 · 이름 바꿈은
    저장본 그대로)이다. 지금 화면은 그 화면에서 편집본을 읽지 않고(`buffer_frames` None) FAB
    대기분만 상자 · 도면 표지에 싣는다. 쓰는 자리(적용 · 저장 · 버리기)는 진짜 편집본을 쓴다."""
    if draft is None or not no_fleet(context):
        return draft
    return replace(
        draft,
        frames=draft.saved,
        canvases={},
        marks={},
        labels={},
        stacks={},
        bases={},
        renames=None,
        module_layouts={},
        role=None,
        overlay={},
        undo=(),
        master_count=None,
        layout_memo=None,
    )


def summary(made: dict[str, Any]) -> dict[str, Any]:
    """저장 안 한 배치 상자 — FAB 대기분 갈래의 「모두 버리기」 풍선, 「FAB 배치만 버리기」
    없음(지금 `frames is None`)."""
    if not made.get("pending"):
        return made
    return {**made, "discardAllHelp": FAB_DISCARD_ALL_HELP, "discardFab": False}


def save(context: SpaceContext, draft: SpaceDraft | None) -> dict[str, Any] | None:
    """「배치 저장」 — FAB 대기분만 쓴다(설비 리비전 없음 — 지금 `save_equipment_buffer` 의
    `frames=None` 갈래). 대기분이 없으면 None(부른 쪽이 「저장할 배치 변경이 없습니다」 로 답한다).
    쓰기 실패는 지금 화면 저장 오류 글 꼴로 돌려준다."""
    from capa_simulation.api.space_draft import plain_text, save_fab_only
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

    if draft is None or draft.fab is None:
        return None
    try:
        message = save_fab_only(context, draft)
    except BOOTSTRAP_ERRORS as error:
        return {
            "saved": False,
            "message": plain_text(f"저장하지 못했습니다: {bootstrap_error_message(error)}"),
        }
    return {"saved": True, "message": plain_text(message), "follow": None}


__all__ = [
    "FAB_DISCARD_ALL_HELP",
    "NOTHING_TO_SAVE",
    "NO_FLEET_LAYOUT_LOCK",
    "NO_UNITS_HELP",
    "SAMPLE_COMPARE_LOCK",
    "card",
    "fab_only",
    "fleet_of",
    "locked_mode",
    "no_fleet",
    "pending_source",
    "save",
    "space_no_units_help",
    "summary",
]
