# Purpose: 새 거동과 반대로 읽히던 옮긴 글 두 갈래가 새 글인지 지킨다(stale-texts).

"""stale-texts (가) — 둘 다 새 글.

① 작은 편집표 「편집본에 적용」 풍선 — 지금 `SMALL_EDITOR_NOTE` 의 「탭이나 화면을 옮기면
사라집니다」 는 새 앱(옮겨도 남음 — R8)과 반대라 「새로고침하면 사라집니다」 로, 뒤 저장 자리
글은 그대로. ② 「샘플 데이터」 스위치를 가리키는 글 — 새 앱에는 스위치가 없어(12-05 SAMPLE
(나)) 가용설비 Summary 카드 · Static 대비 일정 표지 · Space 카드 풍선 · Space 「공식과
견주기」 잠김 글에서 스위치 구절을 뺀다. 지금 앱 파일 글은 그대로다(지금 앱 시험이 지킨다).
"""

from __future__ import annotations

from typing import Any

from test_web_equipment_scenes import (
    _call,
    _open,
    world,  # noqa: F401 — 픽스처를 이 모듈에 들인다(합성 설비 DB · 창구 전부)
)

from capa_simulation.api import space_no_fleet
from capa_simulation.api.equipment_tables import SMALL_EDITOR_APPLY_NOTE
from capa_simulation.components import equipment_data_workspace, sample_data

STALE_WORDS = ("샘플 데이터", "스위치")


def test_the_new_no_units_texts_drop_the_switch_and_the_page_texts_stay() -> None:
    for text in (
        space_no_fleet.NO_UNITS_HELP,
        space_no_fleet.space_no_units_help(),
        space_no_fleet.SAMPLE_COMPARE_LOCK,
    ):
        assert not any(word in text for word in STALE_WORDS), text
    assert space_no_fleet.NO_UNITS_HELP == (
        "가용설비 현황 「설비 마스터」 탭에서 호기를 입력하면 화면을 살펴볼 수 있습니다."
    )
    assert space_no_fleet.space_no_units_help().endswith(space_no_fleet.SPACE_NO_UNITS_TAIL)
    assert space_no_fleet.SAMPLE_COMPARE_LOCK == "설비 저장본이 없어 공식과 견줄 배치가 없습니다."
    # 지금 앱 글은 그대로(스위치를 가리킨다).
    assert "「샘플 데이터」 스위치" in sample_data.NO_UNITS_HELP


def test_the_apply_tip_says_refresh_not_moving_and_keeps_the_save_place() -> None:
    assert "탭이나 화면을 옮기면" not in SMALL_EDITOR_APPLY_NOTE
    assert "새로고침" in SMALL_EDITOR_APPLY_NOTE
    assert SMALL_EDITOR_APPLY_NOTE.endswith("저장은 오른쪽 「저장 전 변경」 한 곳입니다.")
    # 지금 앱 글은 그대로.
    assert "탭이나 화면을 옮기면" in equipment_data_workspace.SMALL_EDITOR_NOTE


def test_both_small_editors_carry_the_new_apply_tip(world: Any) -> None:  # noqa: F811
    app, _repository = world
    draft_id = _open(app, None)["draft_id"]
    status, downtime, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/downtime")
    assert status == 200, downtime
    status, baseline, _ = _call(app, "GET", f"/equipment/drafts/{draft_id}/tables/baseline")
    assert status == 200, baseline
    for target, help_text in (
        ("비가동 일정", downtime["data"]["table"]["texts"]["applyHelp"]),
        ("기존 보유대수", baseline["data"]["applyHelp"]),
    ):
        assert help_text.endswith(SMALL_EDITOR_APPLY_NOTE), help_text
        assert "탭이나 화면을 옮기면" not in help_text
        # 필수 칸 글은 앞에 그대로(지금 small_editor_required_note).
        assert help_text.startswith(equipment_data_workspace.small_editor_required_note(target))
