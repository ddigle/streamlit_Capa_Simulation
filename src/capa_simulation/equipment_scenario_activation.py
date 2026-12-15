# Purpose: 세션의 설비 시나리오(시나리오·일정 리비전)를 세우고 옮기며 판정 셋·낡음·라벨을 낸다.

"""설비 시나리오 세션 — 시뮬레이션 `scenario_activation.py` 의 짝(설계 4-2).

- **세션은 (시나리오, 일정 리비전) 하나를 고정해 든다.** 새 세션은 최신 공식 발행으로 연다(E5). 공통
  대장은 시나리오와 무관하게 늘 최신이다(E2) — 세션이 보는 한 벌은 (공통 최신, 고른 일정 리비전)
  쌍을 합친 스냅샷이다.
- **페이지 진입 = `resolve_equipment_session`.** 설비 화면이 각자 `BOOTSTRAP_ERRORS` 처리 아래에서
  부른다 — 마이그레이션·DB 오류는 그 화면의 「준비하지 못했습니다」 로 선다. `app.py` 는 설비 DB 를
  열지 않고, 사이드바 설비 시나리오 줄도 페이지가 이 함수 뒤에 그린다(같은 회차 목록으로 맞다).
- **판정 셋**(검토 2-4 — 「공식」 하나로 셋을 가르지 않는다): 공식 시나리오(설정 팝업 Cut-off
  편집·미확인은 자기 일정·Space 공식 배치 편집), 공식 발행 쌍(기준선 저장), 가정 시나리오(공식
  시나리오가 아님 — Space 는 그 시나리오의 배치 차이를 고친다). 따로 **낡음** 둘 — 세션 리비전 뒤에
  일정이 바뀜(`stale` — 일정 칸·행 추가 잠금)과 입력 비가동이 바뀜(`manual_stale`). Preference 표는
  최신이 아니면(`behind`) 잠근다. 적던 중에는 한쪽 저장이 다른 쪽 편집을 잠그지 않는다.
- **Space 편집 권한은 `space_edit_mode` 한 곳**(설비 시나리오 2단계 S3 — 설계 8-4)이다. Space 는
  세션 설비 시나리오의 배치를 그리고(LY3), 공식 배치는 공식 시나리오에서만·가정 배치는 그
  시나리오에서만 고친다(LY4). FAB 전체·층 캔버스·층 사용(0029)은 공식 시나리오에서만이다
  (G5·Q3). Space 편집기·설비 마스터 탭 배치 칸·붙여넣기 배치 칸이 같은 판정의 `layout` 을 쓴다.
- 세션 칸에는 기본형만 둔다(AGENTS 5장 21).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import streamlit as st

from capa_simulation.components.equipment_data_workspace import (
    discard_drafts_for_session_move,
    has_unsaved_equipment_edits,
    pop_saved_schedule,
    reset_equipment_drafts,
)
from capa_simulation.components.equipment_save_fields import EquipmentSaveBasis
from capa_simulation.page_bootstrap import bootstrap_error_message
from capa_simulation.persistence.equipment_cache import (
    latest_equipment_revision_id,
    load_equipment_scenario_catalog,
    load_merged_equipment_snapshot,
    load_official_equipment_snapshot,
)
from capa_simulation.persistence.equipment_repository import (
    EquipmentScenarioCatalog,
    EquipmentScenarioIncompatible,
    EquipmentScenarioSummary,
    EquipmentScheduleRevisionSummary,
    EquipmentSnapshot,
)
from capa_simulation.services.korean_particle import (
    object_particle,
    subject_particle,
    with_direction_particle,
)
from capa_simulation.services.layout_overlay import (
    EMPTY_LAYOUT_DIGEST,
    LayoutRole,
    layout_counts_words,
)

# {"scenario_id": str, "schedule_revision_id": str | None} — 세션이 고정해 든 쌍의 일정 쪽.
SELECTION_KEY = "equipment_scenario_selection_v1"
# 머리 띠·사이드바 줄 글자 재료(시나리오명·rN·공식 vN·최신 rM·판정 셋). 페이지가 그 회차 목록을 읽은
# 뒤 적는다 — 머리 띠는 세션만 읽는다.
LABEL_KEY = "equipment_scenario_label_v1"


@dataclass(frozen=True)
class EquipmentSession:
    """이번 회차의 설비 시나리오 세션 — 고른 쌍의 합친 스냅샷과 그 회차 목록."""

    catalog: EquipmentScenarioCatalog
    scenario: EquipmentScenarioSummary | None = None
    schedule_revision_id: str | None = None
    # (공통 최신, 고른 일정 리비전) 합친 스냅샷. 공통 리비전이 없으면 None.
    snapshot: EquipmentSnapshot | None = None
    # 이번 회차에 「합칠 수 없음」 으로 다른 리비전으로 옮겼으면 그 알림.
    notice: str | None = None
    # 그 이동이 앱 머리(변경 칩 · 화면 탭 점)가 센 편집을 버렸는가 — 머리는 페이지보다 먼저 그
    # 편집을 센 채 그렸다. 편집본을 세우는 화면이 `ensure_equipment_drafts` 에 넘겨 그 회차에 한 번
    # 다시 돈다.
    head_dropped: bool = False
    # 옛 배포 흔적(경계 뒤 계약 v3 공통)이 어느 일정과도 합쳐지지 않아 공통만 읽은 회차 — 일정 없이
    # 연 것이다(`snapshot.schedule` 이 None, 모든 호기가 일정 없음). 공식 발행 쌍이 아니고 저장도
    # 막혀 있다(흔적). 빠져나갈 길은 백업 복원뿐이다(이어 쓰기는 같은 까닭으로 거절된다).
    unmerged: bool = False

    @property
    def scenario_id(self) -> str | None:
        return self.scenario.equipment_scenario_id if self.scenario is not None else None

    @property
    def scenario_name(self) -> str | None:
        return self.scenario.scenario_name if self.scenario is not None else None

    @property
    def revision_no(self) -> int | None:
        """세션이 든 일정 리비전 번호(그 시나리오 안의 rN). 리비전이 없거나 일정 없이 열었으면
        None."""
        if self.unmerged:
            return None
        if self.snapshot is not None and self.snapshot.schedule is not None:
            return self.snapshot.schedule.revision_no
        if self.scenario is not None and self.schedule_revision_id is not None:
            if self.schedule_revision_id == self.scenario.latest_schedule_revision_id:
                return self.scenario.latest_revision_no
        return None

    @property
    def latest_revision_no(self) -> int | None:
        return self.scenario.latest_revision_no if self.scenario is not None else None

    @property
    def release_no(self) -> int | None:
        """최신 공식 번호(「공식 vN」). 발행이 없으면 None."""
        return self.catalog.release_no

    @property
    def official_scenario_id(self) -> str | None:
        """공식 설비 시나리오 — 최신 발행의 시나리오. 발행이 없으면 「운영 일정」(있으면), 그것도
        없으면 목록 첫 시나리오(`EquipmentScenarioCatalog.effective_official_scenario_id` — 저장소의
        역할 판정과 같은 규칙. 목록 차례를 바꾼 빈 발행 DB 에서 화면과 저장이 갈리지 않는다)."""
        return self.catalog.effective_official_scenario_id

    @property
    def is_official_scenario(self) -> bool:
        """세션 시나리오 = 공식 시나리오(E3 설정 팝업 Cut-off 편집, 미확인은 세션 자기 일정)."""
        return self.scenario_id is not None and self.scenario_id == self.official_scenario_id

    @property
    def is_official_pair(self) -> bool:
        """세션 (시나리오, 리비전) = 최신 공식 발행(E5 기준선 저장).

        발행이 하나도 없으면(빈 저장소) 공식 시나리오의 최신을 공식 자리로 본다. 일정 없이 연 회차
        (`unmerged`)는 그 쌍을 읽지 못한 것이라 아니다.
        """
        if self.unmerged:
            return False
        release = self.catalog.latest_release
        if release is None:
            return self.is_official_scenario and not self.stale
        return (
            self.scenario_id == release.equipment_scenario_id
            and self.schedule_revision_id == release.schedule_revision_id
        )

    @property
    def is_assumption(self) -> bool:
        """가정 시나리오 — 공식 시나리오가 아님(설정 팝업 Cut-off 읽기 전용, 미확인은 공식 기준)."""
        return self.scenario is not None and not self.is_official_scenario

    @property
    def behind(self) -> bool:
        """세션 리비전 뒤에 그 시나리오의 더 새 리비전이 있다(무엇이 바뀌었든)."""
        if self.scenario is None or self.scenario.latest_schedule_revision_id is None:
            return False
        return self.schedule_revision_id != self.scenario.latest_schedule_revision_id

    def _held_schedule(self) -> EquipmentScheduleRevisionSummary | None:
        """세션이 든 일정 리비전 줄 — 합친 스냅샷이 그 리비전의 것일 때만."""
        schedule = self.snapshot.schedule if self.snapshot is not None else None
        if schedule is None or schedule.schedule_revision_id != self.schedule_revision_id:
            return None
        return schedule

    @property
    def stale(self) -> bool:
        """세션 리비전 뒤에 그 시나리오의 **일정**이 바뀌었음 — 일정 칸·행 추가를 잠근다. 그 사이
        남이 입력 비가동만 저장했으면 낡은 것이 아니다(편집본이 그대로 최신 위의 고침이다 — 저장소의
        대조와 같은 규칙)."""
        if not self.behind:
            return False
        schedule = self._held_schedule()
        assert self.scenario is not None
        return schedule is None or schedule.content_id != self.scenario.latest_content_id

    @property
    def manual_stale(self) -> bool:
        """세션 리비전 뒤에 그 시나리오의 **입력 비가동**이 바뀌었음 — 적던 칸도 저장하지 못한다.
        남이 일정만 저장했으면 아니다(`stale` 의 짝)."""
        if not self.behind:
            return False
        schedule = self._held_schedule()
        assert self.scenario is not None
        return schedule is None or schedule.manual_hash != self.scenario.latest_manual_hash

    @property
    def newer(self) -> bool:
        """그 시나리오에 이 리비전과 값이 다른 더 새 리비전이 있다 — 배지 「최신 rM 있음」."""
        return self.stale or self.manual_stale

    @property
    def legacy_trace_count(self) -> int:
        return self.catalog.legacy_trace_count

    @property
    def layout_role(self) -> LayoutRole:
        """이 세션의 배치 편집이 들어갈 자리 — 공식 시나리오(또는 시나리오 없음)면 "official"(공식
        배치 — 공통 대장·층 현행값), 가정 시나리오면 "overlay"(그 시나리오의 배치 차이). 저장소의
        역할 판정(`save_equipment`)과 같은 규칙이다."""
        return "overlay" if self.is_assumption else "official"

    @property
    def layout_digest(self) -> str:
        """세션이 든 일정 리비전의 배치 차이 지문(차이가 없거나 이관·옛 코드 리비전이면 빈 지문)."""
        schedule = self.snapshot.schedule if self.snapshot is not None else None
        return schedule.layout_digest if schedule is not None else EMPTY_LAYOUT_DIGEST

    @property
    def stored_layout_rows(self) -> tuple[int, int, int]:
        """세션이 든 일정 리비전에 **저장된** 배치 차이 행 수(호기, 도면 요소, Main 설비명
        위치)."""
        schedule = self.snapshot.schedule if self.snapshot is not None else None
        if schedule is None:
            return 0, 0, 0
        return (
            schedule.layout_unit_count,
            schedule.layout_mark_count,
            schedule.layout_label_count,
        )

    @property
    def live_layout_rows(self) -> tuple[int, int, int]:
        """`stored_layout_rows` 에서 공통 대장에서 지운 호기의 행(`layout_orphans` — 합칠 때 버린
        행)을 뺀 수. 그 행은 「공식과 같아진」 차이도 「공식과 다른」 차이도 아니라 버린 것이다 —
        배치 알림(`space_floor_layout.space_layout_notices`)과 잠금 줄(`space_edit_mode`)이 같은
        셈으로 말한다(E2E r3·r6)."""
        units, marks, labels = self.stored_layout_rows
        orphans = self.snapshot.layout_orphans if self.snapshot is not None else 0
        return max(units - orphans, 0), marks, labels

    @property
    def layout_differs(self) -> bool:
        """그리는 한 벌의 배치가 공식과 다른가 — 호기는 실효(공식과 실제로 다른 호기), 도면 요소·
        Main 설비명 위치는 저장된 행(실효는 층 현행값과 견줘야 알아 Space 가 따로 센다). 사이드바
        「가정 배치」 배지 재료다(그리는 동안 저장소를 부르지 않는다)."""
        if self.unmerged or self.snapshot is None:
            return False
        _, marks, labels = self.stored_layout_rows
        return bool(self.snapshot.layout_overridden_keys or marks or labels)

    @property
    def latest_layout_digest(self) -> str:
        """그 시나리오 최신의 배치 차이 지문(목록 — 배치 빨리 감기 화면 판정)."""
        if self.scenario is None:
            return EMPTY_LAYOUT_DIGEST
        return self.scenario.latest_layout_hash or EMPTY_LAYOUT_DIGEST

    def save_basis(self) -> EquipmentSaveBasis | None:
        """저장 요청의 출발점(저장할 시나리오·화면이 본 공식 번호·낡음). 시나리오가 없으면 None."""
        if self.scenario is None:
            return None
        return EquipmentSaveBasis(
            equipment_scenario_id=self.scenario.equipment_scenario_id,
            scenario_name=self.scenario.scenario_name,
            release_no=self.release_no or 0,
            stale=self.stale,
            revision_no=self.revision_no,
            latest_revision_no=self.latest_revision_no,
            official_scenario=self.is_official_scenario,
        )

    def label(self) -> dict[str, Any]:
        """머리 띠·사이드바 줄 재료(기본형만)."""
        return {
            "scenario_name": self.scenario_name,
            "revision_no": self.revision_no,
            "latest_revision_no": self.latest_revision_no,
            "release_no": self.release_no,
            "official_scenario": self.is_official_scenario,
            "official_pair": self.is_official_pair,
            "stale": self.newer,
            "unmerged": self.unmerged,
            "layout_differs": self.layout_differs,
        }


# Space 편집 권한(설계 8-4)의 잠금 글. 단추(「최신 rM 불러오기」·「공식 설비 시나리오로 바꾸기」·
# 「배치 변경만 버리기」)는 화면이 글 옆에 세운다.
FAB_LOCK_REASON = (
    "FAB 전체 배치는 공식 설비 시나리오에서만 고칩니다 — 건물은 가정 설비 시나리오가 없습니다."
)
CANVAS_LOCK_REASON = (
    "층 캔버스는 공식 설비 시나리오에서 고칩니다 — 모든 설비 시나리오에 같은 공용 값입니다."
)
FLOOR_STATE_LOCK_REASON = (
    "층 사용은 공식 설비 시나리오에서 고칩니다 — 건물·층은 가정 설비 시나리오가 없습니다."
)
ORDER_LOCK_REASON = (
    "겹친 순서는 공식 설비 시나리오에서 바꿉니다 — 가정 설비 시나리오는 공식 순서를 따릅니다."
)
UNMERGED_LOCK_REASON = (
    "옛 배포로 저장한 공통 대장이 설비 시나리오 일정과 합쳐지지 않아 일정 없이 연 상태라 배치 "
    "편집을 잠갔습니다 — 백업을 복원하세요."
)
SpaceLockAction = Literal["latest", "discard_layout"]


@dataclass(frozen=True)
class SpaceEditMode:
    """Space 편집 권한 한 벌(설계 8-4) — `space_edit_mode` 가 낸다.

    - `layout` — 층 배치(호기·도면 요소·Main 설비명 위치, 설비 마스터 탭 배치 일곱 칸도)를 어디에
      고치나. "official" 은 공식 배치, "overlay" 는 그 시나리오의 배치 차이, "locked" 는 잠금
      (`lock_reason` 이 까닭, `lock_action` 이 빠져나갈 단추 — 「최신 rM 불러오기」 또는 「배치
      변경만 버리기」).
    - `new_units` — 새 호기 폼(`new_unit_reason` 이 꺼진 까닭). `canvas`·`fab`·`floor_state` — 층
      캔버스, FAB 전체, 층 사용(0029) 편집(공식 시나리오에서만 — G5·Q3).
    - `order` — 층 도면 요소의 겹친 순서 편집(공식 배치를 고칠 때만 — 2026-11-12 Space 요청
      보드 7-4).
    - `fast_forward_from` — 가정·낡음이지만 그 시나리오 최신의 배치 지문이 이 리비전과 같아 배치
      저장을 최신 rM 의 일정 위에 받는다(설계 6-1 배치 빨리 감기). 그 rM 번호.
    - `notice` — 잠금은 아니지만 편집 자리에 둘 한 줄(빨리 감기 캡션).
    - `master_lock_reason` — 설비 마스터 탭이 쓸 잠금 글(Space 현황에만 있는 단추를 가리키는 글이
      다를 때만 — 없으면 `lock_reason`). `master_tab_lock_reason` 이 고른다.
    """

    layout: Literal["official", "overlay", "locked"]
    lock_reason: str | None = None
    lock_action: SpaceLockAction | None = None
    new_units: bool = False
    new_unit_reason: str | None = None
    canvas: bool = False
    fab: bool = False
    floor_state: bool = False
    fast_forward_from: int | None = None
    notice: str | None = None
    master_lock_reason: str | None = None

    @property
    def layout_editable(self) -> bool:
        return self.layout != "locked"

    @property
    def order(self) -> bool:
        """층 도면 요소의 겹친 순서를 바꾸나 — 공식 배치를 고치는 동안만이다. 가정 배치 차이는 요소
        차례를 담지 않아(`layout_overlay.mark_changes`) 가정 시나리오에서 바꾼 차례는 저장되지 않고
        사라진다 — 편집기가 단추를 잠그고 `ORDER_LOCK_REASON` 을 풍선으로 단다."""
        return self.layout == "official"

    @property
    def master_tab_lock_reason(self) -> str | None:
        """설비 마스터 탭의 배치 칸 잠금 글 — 그 탭에 없는 단추를 가리키지 않는다."""
        return self.master_lock_reason or self.lock_reason


def _quoted(name: str | None) -> str:
    """잠금·빨리 감기·세션 알림 글에 끼우는 날 이름 — 그 글은 설비 마스터 표(JS)·배치 편집기의 평문
    자리에도 가서 짓는 곳에서 막지 않는다. 마크다운 자리는 그리는 자리에서 글 통째로
    `literal_markdown`(앱 꾸밈이 없는 글이다 — 물결표만 막으면 이름의 `*` 가 기울임이 된다)."""
    return f"「{name}」" if name else "이 설비 시나리오"


def _scenario_subject(name: str | None) -> str:
    """「「가정 P」 시나리오가」 — 이름 바로 뒤에 조사를 붙이지 않고 고정 낱말 「시나리오」 뒤에
    붙인다(라틴 글자로 끝나는 이름은 끝소리를 몰라 「이(가)」 가 된다). 이름이 없으면 「이 설비
    시나리오가」."""
    return f"{_quoted(name)} 시나리오가" if name else "이 설비 시나리오가"


def stale_new_unit_reason(session: EquipmentSession) -> str:
    """낡은 세션(그 시나리오에 더 새 리비전)에서 새 호기 폼을 끈 까닭."""
    latest = f"r{session.latest_revision_no}" if session.latest_revision_no is not None else "최신"
    return (
        f"{_quoted(session.scenario_name)} {latest}{subject_particle(latest)} 이 리비전보다 더 "
        "새로워 새 호기를 넣지 않습니다 — 사이드바 설비 시나리오에서 최신을 불러온 뒤 넣으세요. "
        "자리·크기·이름 편집은 그대로 됩니다."
    )


# 찍힌 역할이 바뀐 잠금에서 빠져나갈 단추의 자리 — Space 현황은 저장 안 한 배치 변경 상자에 그
# 단추가 서고, 설비 마스터 탭에는 없어 그 자리를 이름으로 가리킨다.
_DISCARD_HERE = "「배치 변경만 버리기」 로"
_DISCARD_IN_SPACE = "Space 현황 「저장 안 한 배치 변경」 상자의 「배치 변경만 버리기」 로"


def role_changed_reason(session: EquipmentSession, stamped: str, *, in_space: bool = True) -> str:
    """찍힌 역할 ≠ 지금 역할(그 사이 남의 발행) — 쌓인 배치 변경을 저장할 수 없는 까닭(설계 6-2).
    `in_space` 가 거짓이면(설비 마스터 탭) 「배치 변경만 버리기」 단추가 Space 현황에 있다고
    가리킨다 — 그 탭에는 그 단추가 없다."""
    official = session.catalog.scenario(session.official_scenario_id)
    official_name = official.scenario_name if official is not None else None
    if stamped == "official":
        was = "공식 배치에 들어갈 편집이었음"
    else:
        was = f"{_quoted(session.scenario_name)} 의 가정 배치에 들어갈 편집이었음"
    # 이름 바로 뒤에 조사를 붙이지 않는다 — 라틴 글자로 끝나는 이름(「가정 P」)은 「(으)로」 가
    # 된다.
    moved = (
        f"공식 설비 시나리오가 바뀌어(지금 공식 {_quoted(official_name)})"
        if official_name
        else "공식 설비 시나리오가 바뀌어"
    )
    where = _DISCARD_HERE if in_space else _DISCARD_IN_SPACE
    return (
        f"그 사이 {moved} 이 배치 변경({was})을 저장할 수 없습니다 — {where} 버린 뒤 다시 "
        "고치세요. 설비 마스터의 다른 편집은 남습니다."
    )


def space_edit_mode(
    session: EquipmentSession, *, stamped_role: str | None, can_edit: bool = True
) -> SpaceEditMode:
    """Space·설비 마스터 탭 배치 칸·붙여넣기가 함께 쓰는 편집 권한(설계 8-4 표).

    `stamped_role` 은 이 세션 편집본에 쌓인 배치 편집을 적용할 때 찍은 역할이다(없으면 None —
    `equipment_data_workspace.stamped_layout_role`). 샘플 fleet 은 화면이 따로 잠근다.

    `can_edit` 이 거짓이면(화면 등급으로 설비 · Space 를 저장할 수 없음 — 2026-11-18 접속 등급)
    층 배치 · 새 호기 · 층 캔버스 · FAB · 층 사용을 모두 끈 꼴이다. 잠김 까닭 글은 없다 — 지금만 못
    하는 상태가 아니라 등급 밖 기능이라 화면이 숨긴다(설계 규칙 UI-INP-07 예외).
    """
    if not can_edit:
        return SpaceEditMode(layout="locked")
    role = session.layout_role
    official = role == "official"
    if session.unmerged:
        return SpaceEditMode(
            layout="locked",
            lock_reason=UNMERGED_LOCK_REASON,
            fab=official,
            floor_state=official,
        )
    if stamped_role is not None and stamped_role != role:
        return SpaceEditMode(
            layout="locked",
            lock_reason=role_changed_reason(session, stamped_role),
            master_lock_reason=role_changed_reason(session, stamped_role, in_space=False),
            lock_action="discard_layout",
            new_units=official and not session.stale,
            new_unit_reason=stale_new_unit_reason(session) if session.stale else None,
            canvas=official,
            fab=official,
            floor_state=official,
        )
    if official:
        if session.layout_digest != EMPTY_LAYOUT_DIGEST:
            # 그 시나리오가 가정이던 때의 리비전 — 합친 본문 캐시는 역할을 키에 못 담아 그 차이가
            # 그대로 그려진다. 공식 배치를 고치면 손대지 않은 가정 자리가 공식으로 새므로 잠근다
            # (저장소도 그 리비전의 차이 행으로 공식 배치 고침을 거부한다). 수는 지운 호기의 행을
            # 빼고 센다 — 그 행은 머리 줄이 「버렸습니다」 로 따로 말하고 그려지지도 않는다(E2E r6
            # — 「배치는 공식과 같습니다」 옆에 「배치 차이(호기 1대)가 있어 잠갔습니다」 가 섰다).
            counts = layout_counts_words(*session.live_layout_rows)
            latest = (
                f"최신 r{session.latest_revision_no}"
                if session.latest_revision_no is not None
                else "최신"
            )
            owner = _scenario_subject(session.scenario_name)
            reason = (
                f"이 리비전에는 {owner} 가정이던 때의 배치 차이({counts})가 있어 배치 편집을 "
                "잠갔습니다"
                if counts
                else f"이 리비전은 {owner} 가정이던 때 저장한 리비전이라 배치 편집을 잠갔습니다"
            )
            return SpaceEditMode(
                layout="locked",
                lock_reason=(
                    f"{reason} — {latest}{object_particle(latest)} 불러오면 공식 배치를 고칠 수 "
                    "있습니다."
                ),
                lock_action="latest" if session.stale else None,
                canvas=True,
                fab=True,
                floor_state=True,
            )
        return SpaceEditMode(
            layout="official",
            new_units=not session.stale,
            new_unit_reason=stale_new_unit_reason(session) if session.stale else None,
            canvas=True,
            fab=True,
            floor_state=True,
        )
    if not session.stale:
        return SpaceEditMode(layout="overlay", new_units=True)
    latest_no = session.latest_revision_no
    name = _quoted(session.scenario_name)
    if session.latest_layout_digest == session.layout_digest:
        return SpaceEditMode(
            layout="overlay",
            new_unit_reason=stale_new_unit_reason(session),
            fast_forward_from=latest_no,
            notice=(
                f"{name} r{latest_no}{subject_particle(f'r{latest_no}')} 더 새롭지만 배치는 "
                f"같습니다 — 배치는 r{latest_no}의 일정 위 새 리비전으로 저장됩니다(일정 칸은 "
                "그대로 잠금)."
            ),
        )
    return SpaceEditMode(
        layout="locked",
        lock_reason=(
            f"{name} r{latest_no}에 다른 배치가 저장됐습니다 — 배치를 고치려면 최신 "
            f"r{latest_no}{object_particle(f'r{latest_no}')} 불러오세요."
        ),
        lock_action="latest",
        new_unit_reason=stale_new_unit_reason(session),
    )


def official_snapshot_for(
    database_path: str, session: EquipmentSession
) -> EquipmentSnapshot | None:
    """화면이 「공식」 으로 그릴 스냅샷 — 공통 최신 + 최신 공식 발행(공식 스냅샷 캐시).

    일정 없이 연 회차(`unmerged` — 옛 배포 흔적이 공식과도 합쳐지지 않음)는 공식을 읽으면 같은
    까닭으로 멈추므로 세션이 읽은 공통만의 한 벌을 그대로 쓴다(알림은 세션이 낸다).
    """
    if session.unmerged:
        return session.snapshot
    return load_official_equipment_snapshot(database_path)


def official_session(
    session: EquipmentSession, official_snapshot: EquipmentSnapshot | None
) -> EquipmentSession:
    """같은 회차 목록으로 본 **공식** 쪽 — 공정 Capa 상세 HOME 방문의 잠근 줄처럼 세션과 무관하게
    공식을 보일 때(Space 는 설비 시나리오 2단계 S3 부터 세션 시나리오를 그려 쓰지 않는다).

    `official_snapshot` 은 공식 스냅샷(`load_official_equipment_snapshot`)이다. 세션이 이미 공식
    발행 쌍이면 그대로 돌려준다. 세션 칸은 건드리지 않는다.
    """
    if session.is_official_pair or session.unmerged:
        return session
    selection = _default_selection(session.catalog)
    if selection is None:
        return EquipmentSession(catalog=session.catalog)
    return EquipmentSession(
        catalog=session.catalog,
        scenario=session.catalog.scenario(selection[0]),
        schedule_revision_id=selection[1],
        snapshot=official_snapshot,
    )


def remembered_equipment_label() -> dict[str, Any] | None:
    """세션이 든 설비 시나리오의 라벨(`LABEL_KEY` — 설비 화면이 마지막으로 세운 값). 없으면 None.

    `app.py` 가 띠의 「새로 읽으면 공식으로 돌아감」 표지를 정할 때 읽는다(설비 DB 를 열지
    않는다)."""
    value = st.session_state.get(LABEL_KEY)
    return value if isinstance(value, dict) else None


def current_selection() -> tuple[str, str | None] | None:
    """세션 칸의 (시나리오 id, 일정 리비전 id). 없거나 꼴이 어긋나면 None."""
    value = st.session_state.get(SELECTION_KEY)
    if not isinstance(value, dict):
        return None
    scenario = value.get("scenario_id")
    schedule = value.get("schedule_revision_id")
    if not isinstance(scenario, str):
        return None
    return scenario, schedule if isinstance(schedule, str) else None


def _write_selection(scenario_id: str, schedule_revision_id: str | None) -> None:
    st.session_state[SELECTION_KEY] = {
        "scenario_id": scenario_id,
        "schedule_revision_id": schedule_revision_id,
    }


def _default_selection(catalog: EquipmentScenarioCatalog) -> tuple[str, str | None] | None:
    """새 세션 = 최신 공식 발행 → 없으면 공식으로 볼 시나리오(「운영 일정」, 없으면 목록 첫
    시나리오 — `effective_official_scenario_id`)의 최신 → 시나리오가 없으면 None."""
    release = catalog.latest_release
    if release is not None and catalog.scenario(release.equipment_scenario_id) is not None:
        return release.equipment_scenario_id, release.schedule_revision_id
    official = catalog.scenario(catalog.effective_official_scenario_id)
    if official is None:
        if not catalog.scenarios:
            return None
        official = catalog.scenarios[0]
    return official.equipment_scenario_id, official.latest_schedule_revision_id


def _settled_selection(catalog: EquipmentScenarioCatalog) -> tuple[str, str | None] | None:
    """이번 회차의 선택 — 세션 칸이 목록에 맞으면 그대로, 아니면 공식으로.

    - 자기 저장이 이 시나리오에 새 일정 리비전을 만들었으면 그 리비전으로 옮긴다(공통만 쓴 저장은
      그대로). 입력 비가동 저장이 낸 공식 발행은 `_official_after_manual` 이 따라간다.
    - 고른 시나리오에 리비전이 없던 선택(None)은 그 사이 생긴 최신을 받는다 — 고정할 것이 없었다.
    """
    saved = pop_saved_schedule()
    selection = current_selection()
    if saved is not None and (selection is None or selection[0] == saved[0]):
        selection = saved
    if selection is not None:
        scenario = catalog.scenario(selection[0])
        if scenario is not None:
            if selection[1] is None:
                return scenario.equipment_scenario_id, scenario.latest_schedule_revision_id
            return selection
    return _default_selection(catalog)


def resolve_equipment_session(database_path: str) -> EquipmentSession:
    """설비 화면 진입 — 세션 선택을 세우고(없으면 공식) 그 쌍의 합친 스냅샷을 돌려준다.

    목록·공통 최신 id·합친 본문은 모두 캐시에서 받는다 — 바뀐 것이 없는 회차는 DB 를 열지 않는다.
    고정한 쌍을 지금 공통 대장과 합칠 수 없으면(`EquipmentScenarioIncompatible` — 남이 공통을 고쳐
    옛 리비전과 부딪침) 그 시나리오 최신으로, 그것도 안 되면 공식으로 옮기고 편집본을 다시 세운 뒤
    한 번 알린다(검토 2-12). 각 시나리오 최신과 최신 공식 발행은 저장 때의 교차 검증이 늘 합쳐지게
    지키므로 공식에서도 막히면 그 예외를 그대로 낸다(화면의 「준비하지 못했습니다」).

    예외 하나 — **옛 배포 흔적**(경계 뒤 계약 v3 공통)은 교차 검증 없이 공통 최신이 된다. 그것이
    공식과도 합쳐지지 않으면 공통만 읽어 **일정 없이** 연다(`unmerged`, 선택 칸은 그대로). 멈추면
    설비 화면 어디에서도 흔적 경고와 시나리오 관리 「설비 시나리오」 탭(백업 복원 안내)에 닿을 수
    없다.
    """
    catalog = load_equipment_scenario_catalog(database_path)
    selection = _settled_selection(catalog)
    if selection is None:
        st.session_state.pop(SELECTION_KEY, None)
        session = EquipmentSession(catalog=catalog)
        st.session_state[LABEL_KEY] = session.label()
        return session
    scenario = catalog.scenario(selection[0])
    schedule_id = selection[1]
    common_id = latest_equipment_revision_id(database_path)
    snapshot: EquipmentSnapshot | None = None
    notice: str | None = None
    head_dropped = False
    unmerged = False
    if common_id is not None:
        try:
            snapshot = load_merged_equipment_snapshot(database_path, common_id, schedule_id)
        except (EquipmentScenarioIncompatible, KeyError) as error:
            try:
                scenario, schedule_id, snapshot, notice, head_dropped = _move_after_incompatible(
                    database_path, catalog, common_id, scenario, schedule_id, error
                )
            except EquipmentScenarioIncompatible as last:
                if not catalog.legacy_trace_count:
                    raise
                snapshot = load_merged_equipment_snapshot(database_path, common_id, None)
                notice = unmerged_trace_notice(last)
                unmerged = True
    assert scenario is not None
    followed = _official_after_manual(catalog, scenario, snapshot) if not unmerged else None
    if followed is not None and common_id is not None:
        schedule_id = followed
        snapshot = load_merged_equipment_snapshot(database_path, common_id, schedule_id)
    if not unmerged:
        _write_selection(scenario.equipment_scenario_id, schedule_id)
    session = EquipmentSession(
        catalog=catalog,
        scenario=scenario,
        schedule_revision_id=schedule_id,
        snapshot=snapshot,
        notice=notice,
        head_dropped=head_dropped,
        unmerged=unmerged,
    )
    st.session_state[LABEL_KEY] = session.label()
    return session


def _official_after_manual(
    catalog: EquipmentScenarioCatalog,
    scenario: EquipmentScenarioSummary,
    snapshot: EquipmentSnapshot | None,
) -> str | None:
    """세션이 든 리비전 뒤의 공식 발행이 **입력 비가동만** 바꾼 것이면 그 발행 리비전 id. 아니면
    None.

    지금 앱은 입력 비가동을 늘 공식 값으로 셈하므로 두 리비전의 수가 같다. 옮기지 않으면 공식을 보던
    세션이 입력 비가동 저장 한 번에 「공식 발행 쌍이 아님」 이 되어 기준선 저장이 막힌다. 일정 쪽
    내용이 같아 편집본은 그대로 산다(쌍 토큰이 같다)."""
    release = catalog.latest_release
    schedule = snapshot.schedule if snapshot is not None else None
    if (
        release is None
        or schedule is None
        or release.equipment_scenario_id != scenario.equipment_scenario_id
        or release.schedule_revision_id == schedule.schedule_revision_id
        or release.content_id != schedule.content_id
        or (release.revision_no or 0) < schedule.revision_no
    ):
        return None
    return release.schedule_revision_id


def unmerged_trace_notice(error: EquipmentScenarioIncompatible) -> str:
    """옛 배포 흔적이 공식과도 합쳐지지 않아 일정 없이 연 회차의 알림."""
    return (
        "옛 배포로 저장한 공통 대장이 설비 시나리오 일정과 합쳐지지 않아 일정 없이 열었습니다(모든 "
        f"호기가 일정 없음) — 「{error.scenario_name}」 r{error.revision_no} 일정과 합치면 "
        f"{error.reason} 설비 저장은 막혀 있고 「이대로 이어 쓰기」 도 같은 까닭으로 되지 "
        "않습니다. 런북 4-2 대로 백업을 복원하세요."
    )


def _move_after_incompatible(
    database_path: str,
    catalog: EquipmentScenarioCatalog,
    common_id: str,
    scenario: EquipmentScenarioSummary | None,
    schedule_id: str | None,
    error: Exception,
) -> tuple[EquipmentScenarioSummary, str | None, EquipmentSnapshot, str, bool]:
    """고정 쌍이 막혔을 때 옮길 곳 — 그 시나리오 최신 → 공식. 공식도 막히면 예외를 낸다. 끝 값은
    옮기며 버린 편집이 앱 머리가 센 표시를 바꿨는가다(`EquipmentSession.head_dropped`)."""
    candidates: list[tuple[str, str | None]] = []
    if scenario is not None and scenario.latest_schedule_revision_id not in (None, schedule_id):
        candidates.append((scenario.equipment_scenario_id, scenario.latest_schedule_revision_id))
    official = _default_selection(catalog)
    if official is not None and official not in candidates and official[1] != schedule_id:
        candidates.append(official)
    last: Exception = error
    for candidate_scenario, candidate_schedule in candidates:
        target = catalog.scenario(candidate_scenario)
        if target is None:
            continue
        try:
            snapshot = load_merged_equipment_snapshot(database_path, common_id, candidate_schedule)
        except (EquipmentScenarioIncompatible, KeyError) as next_error:
            last = next_error
            continue
        discarded, head_dropped = discard_drafts_for_session_move()
        if isinstance(error, EquipmentScenarioIncompatible):
            before = f"「{error.scenario_name}」 r{error.revision_no}"
            reason = error.reason
        else:
            before = "고른 설비 시나리오 리비전"
            reason = "그 리비전을 찾을 수 없습니다"
        after = (
            f"「{target.scenario_name}」 r{snapshot.schedule.revision_no}"
            if snapshot.schedule is not None
            else f"「{target.scenario_name}」"
        )
        message = (
            f"{before}{object_particle(before)} 지금 공통 대장과 합칠 수 없어 "
            f"{with_direction_particle(after)} 열었습니다 — {reason}"
        )
        if discarded:
            message += " 저장하지 않은 설비 편집은 버렸습니다."
        return target, candidate_schedule, snapshot, message, head_dropped
    raise last


def select_equipment_scenario(
    database_path: str,
    scenario_id: str,
    schedule_revision_id: str | None,
    *,
    discard: bool,
) -> str | None:
    """팝업 「불러오기」 — 세션을 그 시나리오·리비전으로 옮긴다. 못 옮겼으면 까닭 한 줄을 돌려준다.

    저장 안 한 설비 편집이 있으면 「변경을 버리고 불러오기」(`discard`)를 체크해야 한다(결정).
    먼저 합친 스냅샷을 읽어 검증하고, 통과해야 편집본을 비우고 선택을 적는다 — 비운 뒤라 다음
    `ensure_equipment_drafts` 는 「처음 세움」 이고 「다른 사용자가 저장」 알림이 뜨지 않는다.
    미저장 FAB 전체 배치는 시나리오와 무관해 남긴다.

    라벨(`LABEL_KEY`)도 옮긴 쌍으로 바로 적는다 — `app.py` 가 페이지(`resolve_equipment_session`)
    보다 먼저 그리는 변경 칩 「설비 가정」(`change_summary.session_changes`)이 옮긴 회차에 맞는다
    (한 회차 늦지 않게). 페이지가 그 회차에 다시 적는다.
    """
    if has_unsaved_equipment_edits() and not discard:
        return (
            "저장하지 않은 설비 편집이 있습니다 — 「변경을 버리고 불러오기」 를 체크한 뒤 "
            "불러오세요."
        )
    catalog = load_equipment_scenario_catalog(database_path)
    target = catalog.scenario(scenario_id)
    if target is None:
        return "그 설비 시나리오를 찾을 수 없습니다 — 목록을 다시 보세요."
    common_id = latest_equipment_revision_id(database_path)
    snapshot: EquipmentSnapshot | None = None
    if common_id is not None:
        try:
            snapshot = load_merged_equipment_snapshot(
                database_path, common_id, schedule_revision_id
            )
        except EquipmentScenarioIncompatible as error:
            return bootstrap_error_message(error)
        except KeyError:
            return "그 리비전을 찾을 수 없습니다 — 목록을 다시 보세요."
    reset_equipment_drafts(keep_fab=True)
    _write_selection(scenario_id, schedule_revision_id)
    st.session_state[LABEL_KEY] = EquipmentSession(
        catalog=catalog,
        scenario=target,
        schedule_revision_id=schedule_revision_id,
        snapshot=snapshot,
    ).label()
    return None
