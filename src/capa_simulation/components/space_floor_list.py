# Purpose: Space FAB 층 목록 표(사용 칸·비활성 층 접힘)와 층 사용 편집·끄기 확인·저장을 그린다.

"""Space FAB 전체 아래 층 목록과 층 사용 편집(2026-10-24 사용자 결정 S1~S6).

- **보기**(`사용 편집` 꺼짐): 사용 층 표(행을 고르면 그 층을 연다)와, 비활성 층이 있으면 그 아래
  접힌 「비활성 층 n개」 — 거기서도 행을 골라 연다(호기가 남은 층 대비, S3).
- **편집**(`사용 편집` 켜짐): 위에서 아래로 저장 줄 · 끄기 확인 · 알림 · 동 머리 줄 · 30줄 편집표.
  초안은 세션(층 이름 → 사유, 비활성 층만)이고 편집을 시작할 때 본 저장본 `(version, rows)` 를
  함께 둔다 — 저장은 그 version 으로 대조한다(`ProfileVersionConflict`). 편집표의 칸 편집은
  회차마다(그리고 단추 콜백 첫머리에서) 초안에 **접는다** — 편집표는 늘 접은 초안을 그린다.
- 칸 편집은 위젯에 남은 채(같은 위젯 — 보던 스크롤·초점이 남는다) 접은 초안 위에 다시 얹혀
  보인다. 새 위젯으로 세우는 것은 그렇게 보일 값이 접은 값과 다를 때뿐이다(비활성 층의 사유를
  지움 등). `사유` 칸은 `string` 으로 고정한다 — 모두 비어도 Arrow 타입이 같아야 첫 끄기에 위젯
  서명(Streamlit 1.63 은 칸 타입을 넣는다)이 바뀌지 않는다.
- `사유` 는 직접 적는 글 칸이다(2026-10-26 결정 — 20자까지, 앞뒤 공백을 뗌). 비우고 끄면 「사용 안
  함」, 옛 코드는 그 글로 보이고 그 글이나 코드 글자를 그대로 적으면 그 코드다
  (`floor_state.floor_reason_code` — 브라우저가 20자에서 자른 이모지 반쪽도 여기서 뗀다). 받을 수
  없는 글(길이·제어 문자)은 `저장` 이 알림 칸에서 거절한다. 편집표 칸은 저장할 글을 제어 문자까지
  그대로 그린다(`reason_cell_text` — 거절한 글을 칸에서 보고 고친다). 사유 글은 표·편집표에는
  그대로, 마크다운 자리(성공 알림)에는 `literal_markdown` 으로 막아 싣는다.
- 동 머리(`st.segmented_control`)는 key 위젯이라 처음 만든 뒤 `default=` 를 보지 않는다(정체가
  key + `click_mode` 뿐). 그래서 그리기 전에 **회차마다** 초안의 그 동 상태를 세션에 적는다 —
  세대를 올리지 않는 칸 편집 뒤에도 머리가 맞는다.
- 호기가 남은 층을 새로 끄면 막지 않고 확인한다(S4). 호기 수는 편집 모드 본문이 센 값을 콜백
  인자로 받는다 — 콜백은 본문보다 먼저 돌아 그 회차 상태 프레임이 아직 없다. 공식 배치에는
  호기가 없어도 가정 설비 시나리오의 배치가 그 층에 호기를 두었으면 확인한다(그 셈은 저장소
  캐시 `load_layout_overlay_floor_counts`).
- 성공 문구는 flash(`st.success`), 충돌·검증 오류·「바뀐 층이 없습니다」 는 같은 상자 안 알림
  칸이다.
- **편집 중인가 · 초안 · 출발 저장본은 위젯 밖 세션 칸이다**(`FLOOR_EDITING` · `FLOOR_DRAFT` ·
  `BASE_KEY` — 2026-11-19 아침 확인 보드 m19-e2e-space-leave (나)). `사용 편집` 토글은 화면을 떠나면
  위젯 상태가 걷히므로 그리기 전에 회차마다 칸 값으로 다시 세운다 — 화면 탭 · 사이드바 링크 · 뒤로 ·
  앞으로가기 어느 길로 떠났다 와도 켜진 채 초안 그대로 선다. 편집표 칸 편집은 `on_change` 에서도
  초안에 접는다(고친 칸을 누르자마자 화면 탭 · 사이드바 링크로 떠나도 남게 — 브라우저 뒤로가기 바로
  앞에 고친 칸은 Navigation API 가 없는 브라우저에서 그 편집 회차가 서버에 닿지 않아 남지 않을 수
  있다 — Chrome · Edge 는 탭 줄 뒤로 지킴이가 칸을 확정해 그 회차를 먼저 돌린 뒤 옮긴다). 고친 직후
  화면 탭을 누르면
  브라우저가 옛 Space 위젯 값을 실은 메시지를 한 번 더 보낼 수 있어 토글 · 동 머리 콜백은 실제로
  바뀐 값만 받는다. 초안이 있는 동안 화면 탭 점 · 머리 변경 칩(「저장 안 함」 묶음 「층 사용 편집
  저장 안 함」)은 어느 화면에서나 서고, 탭 줄 떠나기 확인에는 들지 않는다(떠나도 잃지 않는다 — 설계
  규칙 UI-STA-02). 머리 글은 층 수를 싣지 않고 있나 없나만 말한다(`floor_state_draft_pending` —
  2026-11-20 사용자 결정, 입력 비가동과 한 꼴) — 머리가 바뀌는 것은 첫 층을 바꾼 회차와 마지막 층을
  되돌린 회차뿐이다. 바뀐 층 수는 저장 줄 「바뀐 층 n개」 가 말한다.
  새로고침 · 탭 닫기 · 테마 전환은 묻는다(세션이 바뀐다). 같은 화면 안에서 다른
  층을 열 때의 「버릴까요?」 확인은 그대로다(`floor_open_allowed`).
- **되살아난 초안의 거름**(`settle_floor_state_draft` — FAB 회차마다 토글을 그리기 전): 등급 · 설비
  시나리오(`space_edit_mode`) · 샘플 화면 때문에 더는 고칠 수 없으면 초안을 버리고, 다른 화면에서
  돌아온 회차(토글 위젯 상태가 없음)에 그 사이 남의 저장이 보이면 초안을 최신 저장본으로 다시 세운다
  — 둘 다 바뀐 층이 있었으면 Space 가 회차 끝에 그 수를 알림창 · Alarm 으로만 알리고 앱 전체를 한 번
  다시 돈다(머리 점 · 칩은 페이지보다 먼저 섰다). 화면에 머문 채 남이 저장하면 전처럼 「저장」 이
  거부하며 다시 세운다. 공식 설비 시나리오 안의 리비전만 바뀐 것은 거르지 않는다 — 층 사용은
  리비전과 무관하다(S6).
- 설비 시나리오·설비 리비전과 무관한 공용 현행값이다(S6). 그래서 **공식 설비 시나리오에서만**
  고친다(설비 시나리오 2단계 Q3 — FAB 전체와 같은 까닭, 건물·층은 가정 시나리오가 없다). 가정 세션과
  샘플 fleet 화면에서는 잠근다(값도 끈다 — 까닭은 풍선). 끄기 확인은 공식 배치의 호기 수에 더해
  가정 설비 시나리오의 배치에서 그 층에 놓인 호기 수를 덧줄로 적는다(설계 13-2).

Streamlit 캐시는 두지 않는다 — DB 는 `equipment_cache.load_floor_states`·`get_equipment_repository`
로만 연다.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

import pandas as pd
import streamlit as st

from capa_simulation.components import grade_ui, sso_identity
from capa_simulation.components.editor_state import discard_editor, editor_widget_key
from capa_simulation.components.flash import (
    BESIDE_KINDS,
    FlashKind,
    pending_flash,
    queue_flash,
    render_flash,
)
from capa_simulation.components.literal_markdown import (
    literal_markdown,
    markdown_safe_tildes,
    quoted,
)
from capa_simulation.components.percent_cells import percent_column, percent_table
from capa_simulation.components.space_layout import FloorPlacement
from capa_simulation.components.table_toolbar import toolbar_clearance
from capa_simulation.components.write_guard import (
    forget_seen,
    held_profile_conflict,
    is_own_save,
    note_profile_conflict,
    own_save_marks,
    profile_conflict_marks,
    remember_own_save,
    remember_seen,
    seen,
)
from capa_simulation.design import tokens
from capa_simulation.navigation import SPACE_STATUS
from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
from capa_simulation.persistence._sql_helpers import ProfileVersionConflict
from capa_simulation.persistence.equipment_cache import (
    clear_floor_state_cache,
    get_equipment_repository,
    load_floor_states,
    load_layout_overlay_floor_counts,
)
from capa_simulation.services.equipment_contract import VALID_BUILDINGS
from capa_simulation.services.fab_layout import FLOOR_KEYS, floor_from_label, floor_label
from capa_simulation.services.floor_layout_profile import FloorKey
from capa_simulation.services.floor_state import (
    ACTIVE_STATE,
    DEFAULT_FLOOR_REASON,
    FLOOR_REASON_EXAMPLES,
    FLOOR_REASON_LABELS,
    FLOOR_REASON_MAX_CHARS,
    FloorStates,
    building_active_count,
    building_state,
    floor_reason_code,
    inactive_label,
    newly_inactive,
    prepare_floor_states,
    reason_cell_text,
)
from capa_simulation.session_slot import SessionSlot
from capa_simulation.settings import EQUIPMENT_DUCKDB_PATH

__all__ = [
    "EDITING_KEY",
    "EDIT_TOGGLE_KEY",
    "FLOOR_DROPPED_LOCKED",
    "FLOOR_DROPPED_SAVED",
    "FLOOR_OPEN_CONFIRM",
    "FLOOR_OPEN_DISCARD_LABEL",
    "FLOOR_STATE_LEAVE_LABEL",
    "FLOOR_TABLE_KEY",
    "INACTIVE_TABLE_KEY",
    "FloorListColumn",
    "discard_floor_state_draft",
    "floor_open_allowed",
    "floor_open_confirm",
    "floor_state_draft_count",
    "floor_state_draft_pending",
    "layer_columns",
    "queue_floor_state_notice",
    "render_space_floor_list",
    "settle_floor_state_draft",
]

# 사용 층 표·비활성 층 표의 위젯 key. 층을 열면 FAB 화면은 그려지지 않아 표 선택은 그 회차에
# 버려진다(그리지 않은 위젯 상태는 버려진다).
FLOOR_TABLE_KEY = "space_status_floor_table"
INACTIVE_TABLE_KEY = "space_status_floor_table_inactive"
INACTIVE_EXPANDER_KEY = "space_floor_inactive_expander"
# 표 머리 `사용 편집` 토글. `value=` 를 주지 않는다 — 그리기 전에 회차마다 `FLOOR_EDITING` 값을
# 적는다(화면을 떠나 위젯 상태가 걷혀도 돌아오면 켜진 채 선다).
EDIT_TOGGLE_KEY = "space_floor_state_edit"
EDIT_TOGGLE = SessionSlot(EDIT_TOGGLE_KEY, bool)
# 층 사용 편집 중인가 — 위젯 밖 칸이라 화면을 떠나도 남는다(2026-11-19 보드 m19-e2e-space-leave
# (나)). 켜고 끄는 자리는 토글 콜백 · 저장 뒷정리 · 버리기(`discard_floor_state_draft`) · 잠금이다.
EDITING_KEY = "space_floor_state_editing_v1"
FLOOR_EDITING = SessionSlot(EDITING_KEY, bool)
# 초안(「C1 3F」 → 사유 — 옛 코드 또는 적은 글, 비활성 층만)과 편집을 시작할 때 본 저장본
# (version, rows). base 는 초안을 세우는 자리에서만 적는다(`write_guard.remember_seen`).
DRAFT_KEY = "space_floor_state_draft_v1"
FLOOR_DRAFT = SessionSlot(DRAFT_KEY, dict)
BASE_KEY = "space_floor_state_base_v1"
# 동 머리 · 편집표 위젯이 지난번 그린 초안(초안과 같은 꼴). 칸 편집은 이 값 위에 접는다 — 편집표
# `on_change` 가 접어 세션 초안이 바뀐 회차에 본문이 같은 편집을 다시 접어도 같은 값이 된다. 동 머리
# 콜백은 그린 머리 값과 같은 값(늦게 온 옛 값)을 받지 않는다. 새 위젯을 세우면(`_remount`) · 편집을
# 끄면 걷는다.
DRAWN_KEY = "space_floor_state_drawn_v1"
FLOOR_DRAWN = SessionSlot(DRAWN_KEY, dict)
# 이 세션이 한 층 사용 저장의 제 저장 표지 이름(`write_guard.own_save_marks`).
FLOOR_STATE_SAVE_NAME = "space_floor_states"
# 동 머리·확인·저장 단추 콜백이 받는 세대. 편집표 위젯 key 세대(`editor_widget_key`)와 늘 함께
# 오른다.
GENERATION_KEY = "space_floor_state_gen_v1"
# 끄기 확인 대기 (세대, ((「C1 3F」, 호기 수), …)).
CONFIRM_KEY = "space_floor_state_confirm_v1"
# 성공 flash 칸과 그 밖의 알림 칸 (종류, 글) — 같은 상자 안에 그린다.
FLASH_KEY = "space_floor_state_flash"
NOTICE_KEY = "space_floor_state_notice_v1"
EDITOR_KEY = "space_floor_state_editor"
_BULK_PREFIX = "space_floor_state_bulk_"
SAVE_BUTTON_KEY = "space_floor_state_save"
REVERT_BUTTON_KEY = "space_floor_state_revert"
CONFIRM_BUTTON_KEY = "space_floor_state_confirm_save"
CANCEL_BUTTON_KEY = "space_floor_state_confirm_cancel"
SOURCE = "space_status"
# 틈 없는 머리 칸(`gap=None`)에서 알림 칸에 경고가 설 때 머리 줄과 두는 틈 — 본문 세로 블록 간격
# (`tokens.BLOCK_GAP_REM` 1rem, `baseFontSize` 14)과 같은 값이다.
_NOTICE_LEAD_PX = 14

_USE_COLUMN = "사용"
_REASON_COLUMN = "사유"
_UNITS_COLUMN = "호기"
_BULK_LABELS = {ACTIVE_STATE: "사용", **FLOOR_REASON_LABELS}
# 성공 알림에 사유마다 이름을 적는 가짓수(나머지는 「외 n가지」).
_SAVED_REASON_LIMIT = 5

SAMPLE_LOCKED = "샘플 데이터를 보는 중에는 층 사용 설정을 바꾸지 않습니다."
# 층 사용 편집 초안의 이름 — 화면 탭 줄 떠나기 확인(`page_tabs.leave_notice`)과 아래 층 열기 확인이
# 같은 「제목 · 이름」 을 쓴다.
FLOOR_STATE_LEAVE_LABEL = f"{SPACE_STATUS.title} · 층 사용 편집"
# 층 사용 편집 중 FAB 블록 · 선택 칸 [열기] 로 다른 층을 열 때의 브라우저 확인 창 글(2026-11-19
# 사용자 요청 — 탭 줄 떠나기 확인 `page_tabs.TEXT["leave"]` 와 같은 꼴). `{target}` 은 편집기 JS 가
# 「C1 3F」 로 채운다.
FLOOR_OPEN_CONFIRM = (
    f"적용하지 않은 편집이 사라집니다 — {FLOOR_STATE_LEAVE_LABEL}\n「{{target}}」 층을 열까요?"
)
# 사이드바 `층 바로 가기` 를 여는 팝오버 안 확인 체크 — 「변경을 버리고 불러오기」 와 같은 꼴.
FLOOR_OPEN_DISCARD_LABEL = "변경을 버리고 열기"
# 되살아난 초안을 거른 회차의 알림(`settle_floor_state_draft` — 설계 규칙 UI-STA-05 「버리는 것도
# 말없이 하지 않는다」, 입력 비가동 `MANUAL_DROPPED_MESSAGE` 와 같은 꼴). `{count}` 는 바뀐 층 수다.
FLOOR_DROPPED_SAVED = (
    "다른 사용자가 층 사용 설정을 저장해 저장하지 않은 층 {count}개의 편집을 버렸습니다 — "
    "편집표를 최신 저장본으로 다시 세웠습니다."
)
FLOOR_DROPPED_LOCKED = "층 사용을 고칠 수 없게 되어 저장하지 않은 층 {count}개의 편집을 버렸습니다."
# 층 목록 머리의 이름 풍선 — 하는 법은 자리 글이 아니라 여기다(설계 규칙 UI-TXT-01 · UI-TXT-04).
_LIST_HELP = "행을 고르면 그 층이 열립니다(키보드는 행에 초점을 두고 Shift+Space)."
# 같은 풍선에 잇는 글 — 비활성 층의 FAB 도면 모습과 여는 곳(Guide 「비활성 층」). 펼침 머리 「비활성
# 층 n개」 곁에 같은 이름의 표지를 또 세우지 않는다(설계 규칙 UI-TXT-07).
_INACTIVE_HELP = (
    "비활성 층은 FAB 도면에서 회색 빗금으로 흐리고 눌러도 열리지 않습니다. 호기는 그대로이고 표 "
    "아래 펼침에서 행을 고르면 열어 볼 수 있습니다."
)
# 사용 편집 `저장` 의 풍선 — 저장 범위와 저장 없이 떠날 때 잃는 것(설계 규칙 UI-NTF-09). 자리에는
# 바뀐 층 수만 둔다.
_SAVE_HELP = (
    "저장하면 모두의 Space 화면에 반영됩니다(설비 리비전은 만들지 않습니다). 도면은 저장하면 "
    "바뀝니다. 저장 전에는 이 창(세션)에만 남아 다른 화면에 다녀와도 그대로이고, 새로고침 · 테마 "
    "전환에는 사라집니다. 다녀온 사이 다른 사람이 저장했으면 고친 것은 버려지고 최신 저장본이 "
    "섭니다. 저장하지 않고 다른 층을 열면 버릴지 먼저 묻습니다."
)
_TOGGLE_HELP = (
    "층마다 사용·비활성과 그 사유(직접 적는 글)를 고칩니다. 모두에게 같은 공용 설정이고 설비 "
    "시나리오와 상관없습니다. 끈 층은 FAB 도면에서 회색 빗금으로 흐려지고 층 목록 맨 아래 「비활성 "
    "층」 으로 내려갑니다. 저장하지 않고 스위치를 끄면 고친 것은 버립니다."
)
# 칸 풍선은 마크다운이다 — 예시 글의 괄호도 `quoted` 로 막는다.
_REASON_HELP = (
    f"비활성 층의 사유를 {FLOOR_REASON_MAX_CHARS}자까지 직접 적습니다 — 예: "
    + " · ".join(quoted(example) for example in FLOOR_REASON_EXAMPLES)
    + f". 비운 채 끄면 {quoted(FLOOR_REASON_LABELS[DEFAULT_FLOOR_REASON])} 이고, 사용 층에 "
    "사유를 적으면 그 사유로 끕니다. 적은 글 그대로 보입니다(FAB 도면 블록에서는 길면 줄이고 "
    "풍선에 다 보입니다)."
)
# `끄고 저장` 의 풍선 — 끄는 일의 뜻과 그대로인 것, 값 줄에 적지 않은 층. 확인 칸 자리에는 값 줄만
# 둔다(설계 규칙 UI-NTF-09).
_CONFIRM_HELP = (
    "호기는 그대로 남고 목록·도면에서만 숨습니다. 가정 설비 시나리오의 배치에 놓인 호기도 그 "
    "시나리오 목록·도면에서 숨습니다. 설비 마스터의 동·층 값은 바뀌지 않고 다시 켜면 그대로 "
    "보입니다. 호기가 없어 적지 않은 층도 함께 꺼집니다."
)
_PLACED_HELP = "도면에 그린 설비입니다. Main 설비로 묶은 모듈 행은 합쳐 1대입니다."
_UNPLACED_HELP = "레이아웃표시 Y 인데 좌표가 없어 도면에 그리지 못한 설비입니다."
_OCCUPANCY_HELP = (
    "도면에 그린 호기 사각형 면적 합 ÷ 캔버스 면적. 캔버스 단위의 상대값이며 "
    "겹친 자리는 두 번 셉니다."
)
_USE_HELP = "끈 층(비활성)은 FAB 도면에서 흐려지고 층 고르기에서 빠집니다. 호기는 그대로입니다."
_UNITS_HELP = (
    "이 층에 동·층이 적힌 설비 수(오늘 기준·공정 필터 무관·레이아웃 N 포함). 배치대수와 다를 수 "
    "있습니다."
)
# 층 목록 표의 대수·비율 칸. 대수는 설비지분 합이라 모듈 설비가 있으면 소수가 나온다.
_TABLE_COLUMNS = {
    _USE_COLUMN: st.column_config.CheckboxColumn(help=_USE_HELP),
    "배치대수": st.column_config.NumberColumn(format="localized", help=_PLACED_HELP),
    "미배치대수": st.column_config.NumberColumn(format="localized", help=_UNPLACED_HELP),
    # 표 그리기는 `percent_table` 을 거친다 — % 칸은 소수 둘째 자리 고정 글(설계 규칙 UI-DAT-12).
    "점유율": percent_column(help=_OCCUPANCY_HELP),
}

# 색 기준 「필요 단축」 을 켠 동안만 사용 층 표에 붙는 칸 넷(설비 대수 — 모듈 묶음 한 대). 비활성 층
# 표에는 붙이지 않는다(층 대수를 싣지 않는다 — 층 사용 0029 규칙).
_LAYER_COLUMNS = {
    "단축 호기": st.column_config.NumberColumn(
        format="localized",
        help="고른 목표에서 Qual 을 당겨야 하는 호기(필요 단축 일정과 같은 계획).",
    ),
    "최대 단축(일)": st.column_config.NumberColumn(
        format="localized", help="이 층 단축 호기 가운데 가장 많이 당기는 일수."
    ),
    "기한 지남": st.column_config.NumberColumn(
        format="localized", help="목표 Qual 이 오늘 앞인 단축 호기."
    ),
    "추가 호기": st.column_config.NumberColumn(
        format="localized",
        help="기존 호기를 다 당겨도 모자라 새로 들여야 하는 대수(그 공정 호기가 그려진 층마다).",
    ),
}

Draft = dict[FloorKey, str]
Base = tuple[int, tuple[tuple[str, str, str], ...]]


@dataclass(frozen=True)
class FloorListColumn:
    """층 목록 표(보기)에 덧붙이는 칸 하나 — 칸 이름, 층마다 값(없는 층은 빈칸), 칸 설정(풍선 등).

    「공식과 견주기」 의 「공식과 다름」(설비 시나리오 2단계 S4)과 Space 필요 단축 레이어의 칸이
    같은 인자를 나눠 쓴다 — 함께 켜지면 넘긴 차례대로 기본 칸 뒤에 선다. 기본 칸
    설정(`_TABLE_COLUMNS`)은 그대로다."""

    name: str
    values: Mapping[FloorKey, object]
    config: Any = None
    # 참이면 사용 층 표에만 선다 — 필요 단축 칸 넷은 비활성 층 표에 싣지 않는다(층 대수를 보이지
    # 않는다 — 층 사용 0029 규칙). 「공식과 다름」 은 두 표에 다 선다.
    active_only: bool = False


def layer_columns(cells: Mapping[FloorKey, Mapping[str, object]]) -> tuple[FloorListColumn, ...]:
    """색 기준 「필요 단축」 을 켠 동안의 층 → 칸 → 값
    (`space_shortening_view.layer_table_columns`)을 사용 층 표에만 서는 덧붙임 칸
    넷(`_LAYER_COLUMNS` 차례·설정)으로 바꾼다."""
    return tuple(
        FloorListColumn(
            name,
            {key: row.get(name) for key, row in cells.items()},
            config,
            active_only=True,
        )
        for name, config in _LAYER_COLUMNS.items()
    )


# ---------------------------------------------------------------- 세션 초안


def _draft_of(held: Mapping[object, object] | None) -> Draft | None:
    """세션 칸 꼴(「C1 3F」 → 사유)을 초안으로. 칸이 비었으면 None."""
    if held is None:
        return None
    draft: Draft = {}
    for label, reason in held.items():
        key = floor_from_label(label) if isinstance(label, str) else None
        if key is not None and isinstance(reason, str) and reason:
            draft[key] = reason
    return draft


def _labelled(draft: Mapping[FloorKey, str]) -> dict[str, str]:
    return {floor_label(key): draft[key] for key in FLOOR_KEYS if key in draft}


def _stored_draft() -> Draft | None:
    return _draft_of(FLOOR_DRAFT.peek())


def _store_draft(draft: Mapping[FloorKey, str]) -> None:
    FLOOR_DRAFT.set(_labelled(draft))


def _fold_base() -> Draft:
    """칸 편집을 접을 바탕 — 편집표 위젯이 지난번 그린 초안(`FLOOR_DRAWN`, 없으면 세션 초안).

    칸 편집은 다시 세우기 전까지 위젯에 남아 회차마다 다시 접힌다. 접는 규칙(`_folded_row`)은 그린
    값과 견주므로 바탕은 늘 그 위젯이 그린 값이어야 한다 — 같은 회차에 편집표 `on_change` 가 먼저
    접어 세션 초안이 바뀌었어도 본문 · 단추 콜백 · 머리 수가 같은 바탕 위에 접어 같은 값을
    얻는다."""
    drawn = _draft_of(FLOOR_DRAWN.peek())
    if drawn is not None:
        return drawn
    return _stored_draft() or {}


def _stored_base() -> Base | None:
    held = seen(BASE_KEY)
    if (
        isinstance(held, tuple)
        and len(held) == 2
        and isinstance(held[0], int)
        and isinstance(held[1], tuple)
    ):
        rows = tuple(
            (str(row[0]), str(row[1]), str(row[2]))
            for row in held[1]
            if isinstance(row, tuple) and len(row) == 3
        )
        return held[0], rows
    return None


def _base_of(states: FloorStates) -> Base:
    return states.version, tuple(states.rows)


def _base_draft(base: Base) -> Draft:
    return {(building, floor): reason for building, floor, reason in base[1]}


def _generation() -> int:
    return int(st.session_state.get(GENERATION_KEY, 0))


def _remount() -> None:
    """편집표를 새 위젯으로 세우고 단추 세대를 올린다(초안을 먼저 적고 부른다). 새 위젯은 아직 그린
    것이 없어 지난 그린 초안도 걷는다."""
    discard_editor(EDITOR_KEY)
    FLOOR_DRAWN.clear()
    st.session_state[GENERATION_KEY] = _generation() + 1


def _start(states: FloorStates) -> None:
    """초안 = 저장본, base = 저장본 (version, rows). 확인 대기는 버린다."""
    _store_draft(states.inactive)
    remember_seen(BASE_KEY, _base_of(states))
    st.session_state.pop(CONFIRM_KEY, None)
    _remount()


def _forget() -> None:
    """초안·base·확인을 지운다(편집을 끈 회차 — 저장하지 않은 변경은 버린다)."""
    FLOOR_DRAFT.clear()
    FLOOR_DRAWN.clear()
    st.session_state.pop(CONFIRM_KEY, None)
    forget_seen(BASE_KEY)


def _editing() -> bool:
    """층 사용 편집 중인가 — 위젯 밖 칸(`FLOOR_EDITING`)이라 화면을 떠났다 와도 남는다."""
    return FLOOR_EDITING.peek() is True


def _stop_editing() -> None:
    """편집을 끄고(칸 · 토글 값) 초안·base·확인을 지운다. 토글 위젯을 그리기 전에만 부른다."""
    FLOOR_EDITING.clear()
    EDIT_TOGGLE.set(False)
    _forget()


def discard_floor_state_draft() -> None:
    """`사용 편집` 을 끄고 초안·base·확인을 버린다 — 사이드바 팝업이 가정 설비 시나리오를 불러온
    회차(층 사용은 공식에서만 고친다 — Q3)와 Space 가 층을 여는 콜백(「버릴까요?」 에 답한 열기).
    Space 가 잠그며 버리기(`settle_floor_state_draft`)를 기다리면 그 앞에 `app.py` 가 세는 탭
    점·변경 칩(`floor_state_draft_pending`)이 버린 초안을 한 회차 더 센다.
    토글 위젯을 그리기 전(팝업 회차·콜백·다음 회차 첫머리)에만 부른다."""
    _stop_editing()


def _changed_count() -> int:
    """초안이 편집을 시작할 때 본 저장본과 다른 층 수 — 세션만 읽는다. 이 회차 편집표 위젯 상태의
    칸 편집까지 (적지 않고) 접어 본다. 편집 중인지 · 등급은 보지 않는다."""
    draft, base = _stored_draft(), _stored_base()
    if draft is None or base is None:
        return 0
    edits = _widget_edits()
    folded = _folded(_fold_base(), edits)[0] if edits else draft
    saved = _base_draft(base)
    return sum(1 for key in FLOOR_KEYS if folded.get(key) != saved.get(key))


def floor_state_draft_count() -> int:
    """저장하지 않은 층 사용 편집의 바뀐 층 수 — 편집 중이 아니거나 층 사용을 고칠 수 없는 화면
    등급(관리자 아래 · 「이 등급으로 보기」 포함)이면 0. 세션만 읽는다(화면 탭 점 · 머리 변경 칩 ·
    테마 · 새로고침 표지, AGENTS 5장 23).

    `app.py` 는 페이지보다 먼저 돌아 이 회차의 칸 편집이 아직 초안에 접히지 않았을 수 있다 — 위젯
    상태의 칸 편집까지 (적지 않고) 접어 본다. 끈 칸을 다시 켜 저장본과 같아졌으면 남은 편집이 있어도
    0 이다. 다른 화면에서도 같은 수다(초안이 위젯 밖 칸이라 떠나도 남는다)."""
    if not _editing() or not sso_identity.viewer_can("equipment.save"):
        return 0
    return _changed_count()


def floor_state_draft_pending() -> bool:
    """저장하지 않은 층 사용 편집이 있는가(`floor_state_draft_count` 가 0 이 아닌가) — 화면 탭 점 ·
    머리 변경 칩 · 층 열기 확인이 본다(머리 글은 층 수를 싣지 않는다 — 모듈 docstring)."""
    return floor_state_draft_count() > 0


def settle_floor_state_draft(states: FloorStates, *, editable: bool) -> str | None:
    """FAB 회차마다 층 목록을 그리기 전에 되살아난 초안을 거른다(Space 가 부른다 — 토글보다 먼저).

    - 더는 고칠 수 없으면(`editable` 거짓 — 가정 설비 시나리오 · 샘플 화면, 또는 층 사용을 고칠 수
      없는 화면 등급) 편집을 끄고 초안을 버린다.
    - 다른 화면에서 돌아온 회차(편집 중인데 토글 위젯 상태가 켜져 있지 않다 — 그리지 않은 회차에
      걷혔다)에 초안이 출발한 version 이 `states`(이 회차에 읽은 저장본)와 다르면, 제 저장이 끊긴
      것(`is_own_save`)은 저장 뒷정리를 마치고, 남의 저장이면 초안을 최신 저장본으로 다시
      세운다(편집은 켜진 채) — 남의 저장 위에 옛 초안이 되살아나지 않게.
    - 화면에 머문 회차(토글이 켜진 채)는 거르지 않는다 — 남의 저장은 「저장」 이 거부하며 알린다.

    바뀐 층이 있던 초안을 버렸으면 알릴 글(바뀐 층 수 — 설계 규칙 UI-STA-05, 제 저장의 뒷정리는 성공
    알림을 이미 담아 빈 글)을 돌려준다. 화면 탭 점 · 머리 변경 칩 · 테마 표지는 페이지보다 먼저 옛
    초안으로 섰으므로 부르는 쪽은 회차 끝(위젯을 모두 그린 뒤)에 그 글을 `queue_floor_state_notice`
    로 담고 앱 전체를 한 번 다시 돈다(입력 비가동 `_settle_draft` 와 같은 까닭) — 글은 다시 돈
    회차의 알림창 · Alarm 에 한 번 선다. 다시 돈 회차는 거를 것이 없어 되풀이되지 않는다.
    버린 것이 없으면 None 이다.

    글을 돌려주는 것은 바뀐 층이 있던 초안을 통째로 버리거나 저장으로 걷은 회차뿐이라, 다시 도는
    회차는 머리 표지가 「있음」 에서 「없음」 으로 바뀌는 회차와 같다(머리는 층 수를 싣지 않는다 —
    층 수만 바뀌는 회차는 여기서 생기지 않는다). 층 사용을 고칠 수 없는 등급이 된 세션만은 머리가
    이미 「없음」 이라 버림 알림을 세우려고 돈다."""
    if not _editing():
        return None
    changed = _changed_count()
    if not editable or not sso_identity.viewer_can("equipment.save"):
        _stop_editing()
        return FLOOR_DROPPED_LOCKED.format(count=changed) if changed else None
    if EDIT_TOGGLE.peek() is True:
        return None
    base = _stored_base()
    if base is None or base[0] == states.version:
        return None
    if is_own_save(FLOOR_STATE_SAVE_NAME, base[0], states.version):
        _saved(_stored_draft() or {})
        return "" if changed else None
    _start(states)
    return FLOOR_DROPPED_SAVED.format(count=changed) if changed else None


def queue_floor_state_notice(text: str) -> None:
    """`settle_floor_state_draft` 가 돌려준 글을 층 목록 알림 칸에 담는다(빈 글은 담지 않는다) —
    다음 회차에 알림창 · Alarm 으로만 한 번 낸다. 그 자리에 고칠 입력이 없는 상태 글이라 층 목록
    곁에는 그리지 않는다(설계 규칙 UI-NTF-03)."""
    if text:
        _notice("warning", text, popup_only=True)


def floor_open_confirm() -> str:
    """층을 열기 전 브라우저 확인 창 글 — 버려질 층 사용 편집이 있을 때만 `FLOOR_OPEN_CONFIRM`,
    없으면 빈 글자(묻지 않는다 — 설계 규칙 UI-STA-02). FAB 뷰어 · 편집기가 data 로 받는다."""
    return FLOOR_OPEN_CONFIRM if floor_state_draft_pending() else ""


def floor_open_allowed(target: FloorKey, *, discard: bool) -> bool:
    """층을 여는 콜백의 거름 — 버려질 층 사용 편집이 없거나 버리겠다고 답한 열기(`discard` — 블록
    누름의 확인 창 · 바로 가기의 확인 체크)만 지난다. 묻지 않고 온 열기(확인 창 글이 data 에 닿기
    전 누른 블록 · 체크 전 바꾼 고르기)는 초안을 두고 열지 않으며 층 목록 알림 칸에 한 줄 알린다 —
    말없이 버리지 않는다."""
    if discard or not floor_state_draft_pending():
        return True
    _notice(
        "warning",
        f"저장하지 않은 층 사용 편집이 있어 {quoted(floor_label(target))} 층을 열지 않았습니다.",
    )
    return False


# ---------------------------------------------------------------- 편집표 접기


def _widget_edits() -> dict[int, Mapping[str, object]]:
    state = st.session_state.get(editor_widget_key(EDITOR_KEY))
    rows = state.get("edited_rows") if isinstance(state, Mapping) else None
    if not isinstance(rows, Mapping):
        return {}
    return {
        int(position): change for position, change in rows.items() if isinstance(change, Mapping)
    }


def _folded_row(base: str | None, change: Mapping[str, object]) -> str | None:
    """편집표 한 줄의 칸 편집을 접은 사유(None = 사용). `base` 는 지난 회차 위젯이 그린 값(접은
    초안)이다 — 칸 편집은 다시 세우기 전까지 위젯에 남아 회차마다 다시 접히므로, 그린 값과 같은 칸은
    바뀌지 않은 것으로 본다.

    - `사용` 을 켰으면 사용(사유 없음).
    - 사용 층에 `사유` 를 적었으면 그 사유로 끈다 — 사유를 적은 뜻이 끄기다.
    - `사용` 을 껐는데 사유가 비었으면 「사용 안 함」(비활성에는 늘 사유가 있다 — S1).
    사유 칸 글은 `floor_reason_code` 로 읽는다(앞뒤 공백을 떼고, 옛 코드의 글은 그 코드) — 그린 글을
    그대로 다시 적으면 바뀌지 않은 것이다. 두 칸이 그린 값과 함께 달라졌으면 켜기가 먼저다."""
    use_value = change.get(_USE_COLUMN)
    use_changed = _USE_COLUMN in change and bool(use_value) != (base is None)
    reason = floor_reason_code(change[_REASON_COLUMN]) if _REASON_COLUMN in change else base
    reason_changed = _REASON_COLUMN in change and reason != base
    if use_changed and bool(use_value):
        return None
    if reason_changed and reason is not None:
        return reason
    if use_changed:
        return reason or base or DEFAULT_FLOOR_REASON
    if reason_changed:
        # 비활성 층의 사유를 지웠다 — 사유는 늘 있다.
        return DEFAULT_FLOOR_REASON if base is not None else None
    return base


def _drawn(after: str | None) -> tuple[bool, str | None]:
    """접은 값 `after` 를 새로 그리면 보일 (사용, 사유 칸 글)."""
    return after is None, None if after is None else reason_cell_text(after)


def _typed_text(value: object) -> str | None:
    """칸에 남은 사유 편집이 보이는 글(앞뒤 공백만 뗀다 — 보이는 글로 견준다). 비면 None."""
    if value is None or (isinstance(value, float) and pd.isna(value)) or value is pd.NA:
        return None
    return str(value).strip() or None


def _shown_after_fold(after: str | None, change: Mapping[str, object]) -> tuple[bool, str | None]:
    """다음 회차 위젯이 보일 (사용, 사유 칸 글) — 접은 값 `after` 를 그린 위에 남은 칸 편집을
    얹은 것. 다시 세우지 않으면 칸 편집은 위젯에 그대로 남아 접은 초안을 그린 데이터 위에 얹혀
    보인다. 사유는 적은 글 그대로라 「UNUSED」 처럼 그린 글(「사용 안 함」)과 다르게 접히는 글,
    브라우저가 자른 이모지 반쪽이 남은 글은 그린 값과 달라 새로 세운다."""
    use = bool(change[_USE_COLUMN]) if _USE_COLUMN in change else after is None
    if _REASON_COLUMN in change:
        return use, _typed_text(change[_REASON_COLUMN])
    return use, _drawn(after)[1]


def _folded(draft: Draft, edits: Mapping[int, Mapping[str, object]]) -> tuple[Draft, bool]:
    """초안에 칸 편집을 접은 값과, 새 위젯으로 세워야 하는가 — 세션을 고치지 않는다.

    다시 세우는 것은 다음 회차에 보일 값(접은 값 + 남은 편집)이 접은 값과 다를 때뿐이다 — 비활성
    층의 사유를 지움(보이는 빈 사유 ≠ 「사용 안 함」), 사유를 적은 줄을 다시 켬 등. 끄기(빈 사유는
    그린 데이터가 채운다)·켜기·사용 층의 사유 적기는 같은 위젯이라 보던 스크롤·초점이 남는다.
    다시 세우지 않는 편집은 접은 값 위에 다시 접어도 같다(남은 편집은 회차마다 다시 접힌다). 다시
    세울 편집(사유를 친 채 켬 등)은 접은 값 위에 다시 접으면 뒤집히므로 `draft` 는 늘 그 위젯이 그린
    초안(`_fold_base`)을 넘긴다."""
    folded = dict(draft)
    remount = False
    for position, change in edits.items():
        if not 0 <= position < len(FLOOR_KEYS):
            continue
        key = FLOOR_KEYS[position]
        after = _folded_row(draft.get(key), change)
        if after is None:
            folded.pop(key, None)
        else:
            folded[key] = after
        if _shown_after_fold(after, change) != _drawn(after):
            remount = True
    return folded, remount


def _fold() -> Draft:
    """편집표의 칸 편집을 초안에 접어 적고, 보일 값이 접은 값과 다르면 새 위젯으로 세운다."""
    draft = _stored_draft() or {}
    edits = _widget_edits()
    if not edits:
        return draft
    folded, remount = _folded(_fold_base(), edits)
    _store_draft(folded)
    if remount:
        _remount()
    return folded


# ---------------------------------------------------------------- 콜백


def _toggle_changed(database_path: str) -> None:
    """`사용 편집` 토글. 켜면 편집 중(`FLOOR_EDITING`) · 초안 = 저장본, 끄면 편집을 끄고
    초안·base·확인을 버린다.

    위젯 밖 칸(`FLOOR_EDITING`)과 견줘 실제로 바뀐 때만 움직인다 — 켜짐인데 이미 편집 중이거나
    값이 꺼짐(False)이 아니면(빈 값) 아무것도 하지 않는다. 칸을 고친 직후 화면 탭을 누르면
    브라우저가 옛 Space 위젯 값(켜짐)을 실은 메시지를 다른 화면을 돈 뒤 한 번 더 보내고, 그 사이
    토글 위젯 상태가 걷혀 Streamlit 이 바뀐 것으로 보고 이 콜백을 부른다 — 그때 초안을 저장본으로
    다시 세우면 말없이 버려진다."""
    value = EDIT_TOGGLE.peek()
    if value is True and not _editing():
        FLOOR_EDITING.set(True)
        _start(load_floor_states(database_path))
    elif value is False and _editing():
        FLOOR_EDITING.clear()
        _forget()


def _fold_from_editor() -> None:
    """편집표 `on_change` — 칸 편집을 바로 초안에 접는다. 콜백은 본문보다 먼저 돌아, 칸을 고친 직후
    화면 탭 · 사이드바 링크로 떠나 본문이 편집표까지 가지 않는 회차에도 고친 칸이 초안에 남는다
    (입력 비가동 `_fold_edits` 와 같은 까닭). 브라우저 뒤로가기 바로 앞에 고친 칸은 Navigation
    API 가 없는 브라우저에서 그 편집 회차가 서버에 닿지 않아 이 콜백도 돌지 않는다(Chrome · Edge
    는 탭 줄 뒤로 지킴이가 그 회차를 먼저 돌린다). 콜백과 본문의 `_fold` 는 같은 바탕(그 위젯이 그린
    초안 — `_fold_base`) 위에 접어 같은 회차에 두 번 접어도 같은 값이다.

    초안만 적고 새 위젯 세우기(`_remount` — 단추 세대를 올린다)는 본문의 `_fold` 에 둔다 — 같은
    회차에 온 「저장」 · 동 머리 · 「되돌리기」 누름이 이 콜백 뒤에 돌면 올라간 세대에 걸려 말없이
    버려진다."""
    if not _editing():
        return
    edits = _widget_edits()
    if edits:
        folded, _ = _folded(_fold_base(), edits)
        _store_draft(folded)


def _refused_just_now() -> str | None:
    """남의 저장에 거부된 층 사용 저장이 `TRAILING_PRESS_SECONDS` 안에 있었으면 그 거부 알림 글."""
    return held_profile_conflict(profile_conflict_marks(), FLOOR_STATE_SAVE_NAME)


def _bulk_changed(building: str, generation: int) -> None:
    """동 머리 콜백 — 그 동 6개 층을 한꺼번에. 받은 값이 None(같은 칸을 다시 눌러 풀림)이면 아무것도
    바꾸지 않는다(다음 회차의 세션 적기가 원래 값으로 되세운다).

    남의 저장에 거부된 직후(`write_guard` 창 안)의 동 머리 값은 받지 않는다. 거부 회차가 초안을
    최신으로 다시 세우고 동 머리를 최신 값으로 적었는데, 그 회차가 브라우저에 닿기 전에 누른 둘째
    누름이 옛 화면의 동 머리 값(내 옛 변경)을 다시 실어 온다 — 세대는 거부 회차가 올린 새 세대라
    그대로 받으면 최신 위에 옛 변경이 얹혀 다음 저장이 남의 저장을 말없이 덮었다(2026-10-26 E2E
    5회차).

    머리가 그린 값(그린 초안의 그 동 상태)과 같은 값도 받지 않는다 — 누른 값은 늘 그린 값과 다르다
    (고른 칸을 다시 누르면 None). 칸을 고친 직후 화면 탭을 누르면 브라우저가 옛 Space 위젯 값을 실은
    메시지를 다른 화면을 돈 뒤 한 번 더 보내고, 그 사이 위젯 상태가 걷혀 Streamlit 이 이 콜백을
    부른다 — 그 값을 받으면 같은 메시지에 실린 그 동의 칸 편집을 옛 머리 값이 덮는다(토글 콜백과
    같은 까닭)."""
    if generation != _generation():
        return
    if _refused_just_now() is not None:
        return
    value = st.session_state.get(f"{_BULK_PREFIX}{building}")
    drawn = _draft_of(FLOOR_DRAWN.peek())
    if drawn is not None and value == building_state(drawn, building):
        return
    draft = _fold()
    if value not in _BULK_LABELS:
        return
    others = {key: reason for key, reason in draft.items() if key[0] != building}
    if value != ACTIVE_STATE:
        others.update({key: str(value) for key in FLOOR_KEYS if key[0] == building})
    _store_draft(others)
    _remount()


def _revert(generation: int) -> None:
    """`되돌리기` — 초안 = 편집을 시작할 때 본 저장본."""
    if generation != _generation():
        return
    base = _stored_base()
    if base is None:
        return
    _store_draft(_base_draft(base))
    st.session_state.pop(CONFIRM_KEY, None)
    _remount()


def _overlay_units_on(database_path: str, key: FloorKey) -> int:
    """가정 설비 시나리오들의 배치에서 그 층에 놓인 호기 행 수의 합(덧줄 재료와 같은 셈). 못 읽으면
    0 이다 — 확인을 막지 않는다(덧줄도 같은 까닭으로 빠진다)."""
    try:
        return sum(count for _, count in load_layout_overlay_floor_counts(database_path, *key))
    except BOOTSTRAP_ERRORS:
        return 0


def _risky(
    draft: Draft, base: Base, counts: Mapping[str, int], database_path: str
) -> tuple[tuple[str, int], ...]:
    """새로 끄는 층 가운데 호기가 남은 층 — (「C1 3F」, 공식 배치의 호기 수).

    공식 배치에는 호기가 없어도 가정 설비 시나리오의 배치가 그 층에 호기를 두었으면 든다(수 0 —
    확인 상자의 덧줄이 그 시나리오와 대수를 적는다). 층 사용은 공통이라 그 호기도 그 시나리오의
    목록·도면에서 숨는다 — 배치안이 빈 층을 쓰는 것이 바로 그 경우다(설계 13-2·Q3)."""
    before = FloorStates(rows=base[1], version=base[0])
    risky: list[tuple[str, int]] = []
    for key in newly_inactive(before, draft):
        official = int(counts.get(floor_label(key), 0))
        if official > 0 or _overlay_units_on(database_path, key) > 0:
            risky.append((floor_label(key), official))
    return tuple(risky)


def _notice(kind: FlashKind, text: str, *, popup_only: bool = False) -> None:
    """성공 밖의 알림(충돌·저장 오류·바뀐 층 없음)을 담는다 — 다음 회차 알림 칸이 한 번 그린다.
    `popup_only` 면 곁에 그리지 않고 알림창 · Alarm 에만 낸다."""
    queue_flash(
        NOTICE_KEY,
        markdown_safe_tildes(text),
        kind=kind,
        icon=":material/sync_problem:" if kind == "warning" else None,
        popup_only=popup_only,
    )


def _saved_message(draft: Mapping[FloorKey, str]) -> str:
    """성공 알림(마크다운 자리) — 사유 글마다 층 수(`FLOOR_KEYS` 에 처음 나온 차례). 사유는 사람이
    적은 글이라 `literal_markdown` 으로 막고, `_SAVED_REASON_LIMIT` 가지 넘게는 「외 n가지」 로
    줄인다."""
    if not draft:
        return "층 사용 설정을 저장했습니다 — 모든 층 사용."
    counts: dict[str, int] = {}
    for key in FLOOR_KEYS:
        if key in draft:
            label = inactive_label(draft[key])
            counts[label] = counts.get(label, 0) + 1
    by_reason = [
        f"{literal_markdown(label)} {count}"
        for label, count in list(counts.items())[:_SAVED_REASON_LIMIT]
    ]
    if len(counts) > _SAVED_REASON_LIMIT:
        by_reason.append(f"외 {len(counts) - _SAVED_REASON_LIMIT}가지")
    return f"층 사용 설정을 저장했습니다 — 비활성 {len(draft)}개({' · '.join(by_reason)})."


def _write(database_path: str, draft: Draft, base: Base) -> None:
    """저장소에 쓴다 — 성공이면 캐시를 비우고 flash·토글 끄기, 충돌이면 초안을 최신으로 다시
    세운다.

    충돌은 거부 표지(`write_guard.note_profile_conflict`)를 초안을 다시 세우기 **전에** 적는다. 그
    창 안의 다음 저장은 거부된 누름의 둘째 누름이다 — 거부 회차가 다시 세운 출발점(최신 version)
    으로는 옛 화면의 입력이 대조를 지나므로 쓰지 않고, 초안을 최신으로 다시 세운 채 그 거부를 다시
    알린다."""
    repository = get_equipment_repository(database_path)
    # 표지 dict 는 쓰기 전에 받아 둔다 — 쓴 뒤 세션 칸 접근은 둘째 누름의 회차에 끊길 수 있다.
    save_marks = own_save_marks()
    conflict_marks = profile_conflict_marks()
    held = held_profile_conflict(conflict_marks, FLOOR_STATE_SAVE_NAME)
    if held is not None:
        _start(load_floor_states(database_path))
        _notice("warning", held)
        return
    try:
        stored = repository.save_floor_states(draft, expected_version=base[0], source=SOURCE)
    except ProfileVersionConflict as exc:
        clear_floor_state_cache()
        if is_own_save(FLOOR_STATE_SAVE_NAME, exc.expected, exc.stored, save_marks):
            # 같은 단추의 빠른 두 번 누름이다 — 첫 누름이 이미 저장했다(write_guard). 첫 누름의
            # 뒷정리(알림·토글 끄기)가 끊겼을 수 있어 여기서 다시 한다.
            _saved(draft)
            return
        message = (
            f"{bootstrap_error_message(exc)} 편집표를 최신 저장본으로 다시 세웠습니다 — 다시 고친 "
            "뒤 저장하세요."
        )
        # dict 칸 쓰기라 끊기지 않는다 — 아래 세션 칸 쓰기가 둘째 누름의 회차에 끊겨도 표지는
        # 남는다.
        note_profile_conflict(conflict_marks, FLOOR_STATE_SAVE_NAME, message)
        _start(load_floor_states(database_path))
        _notice("warning", message)
        return
    except BOOTSTRAP_ERRORS as exc:
        _notice(
            "error",
            "층 사용 설정을 저장하지 못했습니다: "
            + bootstrap_error_message(exc, database_paths=(EQUIPMENT_DUCKDB_PATH,)),
        )
        return
    if stored is None:
        st.session_state.pop(CONFIRM_KEY, None)
        _notice("info", "바뀐 층이 없습니다.")
        return
    # 저장된 version 은 쓰기의 결과다 — 쓴 뒤 다시 읽으면 그 사이 남의 저장이 짝에 들어간다.
    remember_own_save(FLOOR_STATE_SAVE_NAME, base[0], stored, save_marks)
    clear_floor_state_cache()
    _saved(draft)


def _saved(draft: Draft) -> None:
    """저장 뒤 이 세션의 뒷정리 — 성공 flash 를 담고 토글을 끄고 초안을 버린다."""
    queue_flash(FLASH_KEY, _saved_message(draft))
    # 콜백은 본문보다 먼저 돈다 — 토글을 그리기 전이라 값을 적을 수 있다.
    _stop_editing()


def _stored_version(database_path: str) -> int | None:
    """저장소의 지금 층 사용 version(캐시를 거치지 않는다 — 다른 PC 의 저장도 본다). 못 읽으면
    None."""
    try:
        return get_equipment_repository(database_path).load_floor_states().version
    except BOOTSTRAP_ERRORS:
        return None


@grade_ui.on_press
def _save(database_path: str, generation: int, counts: Mapping[str, int]) -> None:
    """`저장` 콜백. 받을 수 없는 사유 글(길이·제어 문자)이면 알림 칸에서 거절하고, 호기가 남은 층을
    새로 끄면 확인을 띄우고 끝낸다(S4).

    확인을 띄우기 전에 저장본 version 을 본다 — 남이 먼저 저장했으면 「끄고 저장」 을 눌러도
    반영되지 않으므로 헛된 확인을 건너뛰고 곧장 쓰기에 보내 저장소의 대조가 거부(또는 겹쳐 온 제
    저장)를 알리게 한다(E2E r3). 못 읽으면 전처럼 확인한다."""
    if generation != _generation():
        return
    draft = _fold()
    base = _stored_base()
    if base is None:
        return
    try:
        prepare_floor_states(draft)
    except ValueError as exc:
        st.session_state.pop(CONFIRM_KEY, None)
        _notice("error", f"층 사용 설정을 저장하지 못했습니다: {bootstrap_error_message(exc)}")
        return
    risky = _risky(draft, base, counts, database_path)
    if risky:
        stored = _stored_version(database_path)
        if stored is not None and stored != base[0]:
            st.session_state.pop(CONFIRM_KEY, None)
            _write(database_path, draft, base)
            return
        st.session_state[CONFIRM_KEY] = (_generation(), risky)
        return
    st.session_state.pop(CONFIRM_KEY, None)
    _write(database_path, draft, base)


@grade_ui.on_press
def _confirm_save(
    database_path: str,
    generation: int,
    shown: tuple[tuple[str, int], ...],
    counts: Mapping[str, int],
) -> None:
    """`끄고 저장` — 다시 접어 확인한 목록과 같을 때만 쓴다(그 사이 초안이 바뀌었으면 확인을
    새로)."""
    if generation != _generation():
        return
    draft = _fold()
    base = _stored_base()
    if base is None:
        return
    risky = _risky(draft, base, counts, database_path)
    if risky and risky != shown:
        st.session_state[CONFIRM_KEY] = (_generation(), risky)
        return
    st.session_state.pop(CONFIRM_KEY, None)
    _write(database_path, draft, base)


def _cancel_confirm() -> None:
    st.session_state.pop(CONFIRM_KEY, None)


def _open_from_table(
    table_key: str, keys: tuple[FloorKey, ...], on_open: Callable[[FloorKey], None]
) -> None:
    """층 목록 표의 행 고르기 콜백. 키보드로 층을 여는 길이기도 하다(행에 초점을 두고
    Shift+Space)."""
    state = st.session_state.get(table_key)
    if state is None:
        return
    try:
        rows = list(state["selection"]["rows"])
    except (KeyError, TypeError):
        return
    if rows and 0 <= int(rows[0]) < len(keys):
        on_open(keys[int(rows[0])])


# ---------------------------------------------------------------- 그리기


def _table_rows(
    placements: Sequence[FloorPlacement],
    canvas_text: Callable[[FloorKey], str],
    states: FloorStates,
    *,
    inactive: bool,
    extra_columns: Sequence[FloorListColumn] = (),
) -> pd.DataFrame:
    rows = []
    for placement in placements:
        reason = states.reason_of(placement.key)
        if (reason is not None) != inactive:
            continue
        row: dict[str, object] = {
            "동": placement.key[0],
            "층": placement.key[1],
            _USE_COLUMN: reason is None,
        }
        if inactive:
            row[_REASON_COLUMN] = inactive_label(str(reason))
        row.update(
            {
                "배치대수": placement.placed,
                "미배치대수": placement.unplaced,
                "점유율": placement.occupancy,
                "캔버스": canvas_text(placement.key),
            }
        )
        for column in extra_columns:
            if inactive and column.active_only:
                continue
            row[column.name] = column.values.get(placement.key)
        rows.append(row)
    return pd.DataFrame(rows)


def _column_config(extra_columns: Sequence[FloorListColumn], *, inactive: bool) -> dict[str, Any]:
    """기본 칸 설정에 그 표에 서는 덧붙인 칸 설정을 더한 것(모듈 상수는 그대로)."""
    return {
        **_TABLE_COLUMNS,
        **{
            column.name: column.config
            for column in extra_columns
            if column.config is not None and not (inactive and column.active_only)
        },
    }


def _render_tables(
    placements: Sequence[FloorPlacement],
    canvas_text: Callable[[FloorKey], str],
    states: FloorStates,
    on_open: Callable[[FloorKey], None],
    extra_columns: Sequence[FloorListColumn] = (),
) -> None:
    """보기 — 사용 층 표와 접힌 「비활성 층 n개」(늘 서는 자리 칸 안). `extra_columns` 가운데
    `active_only` 칸은 사용 층 표에만 붙는다."""
    active = [placement for placement in placements if states.is_active(placement.key)]
    active_keys = tuple(placement.key for placement in active)
    shown, columns = percent_table(
        _table_rows(
            placements,
            canvas_text,
            states,
            inactive=False,
            extra_columns=extra_columns,
        ),
        _column_config(extra_columns, inactive=False),
    )
    st.dataframe(
        shown,
        hide_index=True,
        width="stretch",
        # 단축 호기가 없는 층의 「최대 단축(일)」 은 비어 있다 — 리터럴 "None" 대신 빈칸.
        placeholder="",
        column_config=columns,
        key=FLOOR_TABLE_KEY,
        on_select=partial(_open_from_table, FLOOR_TABLE_KEY, active_keys, on_open),
        selection_mode="single-row",
    )
    # 자리 칸은 늘 선다 — 비활성 층이 생기고 사라질 때 뒤 key 묶음이 밀리지 않게.
    with st.container(key="space_floor_inactive_slot"):
        inactive = [placement for placement in placements if not states.is_active(placement.key)]
        if not inactive:
            return
        with st.expander(f"비활성 층 {len(inactive)}개", expanded=False, key=INACTIVE_EXPANDER_KEY):
            # 표 도구 막대가 바로 위 펼침 머리의 오른쪽 끝(접는 자리)을 덮지 않게(AGENTS 9장).
            toolbar_clearance()
            shown, columns = percent_table(
                _table_rows(
                    placements,
                    canvas_text,
                    states,
                    inactive=True,
                    extra_columns=extra_columns,
                ),
                _column_config(extra_columns, inactive=True),
            )
            st.dataframe(
                shown,
                hide_index=True,
                width="stretch",
                column_config=columns,
                key=INACTIVE_TABLE_KEY,
                on_select=partial(
                    _open_from_table,
                    INACTIVE_TABLE_KEY,
                    tuple(placement.key for placement in inactive),
                    on_open,
                ),
                selection_mode="single-row",
            )


def _render_notices(*, lead_px: int = 0) -> None:
    """성공 flash 와 그 밖의 알림(충돌·검증 오류·바뀐 층 없음). 그린 뒤 지운다.

    담아 둔 알림이 없고 남의 저장에 거부된 지 `write_guard` 창 안이면 그 거부를 다시 그린다 — 거부
    회차가 꺼내 그린 알림을 빠른 둘째 누름의 회차(쓰지 않고 끝난다)가 화면을 다시 그리며 지웠다
    (2026-10-26 E2E 5회차).

    `lead_px` 는 칸에 글이 서는 회차에만 그 앞에 두는 띄움이다 — 틈 없는 칸에서 경고가 위 줄에
    붙지 않게 하고, 글이 없는 칸은 높이 없이 둔다(성공 · 안내 · 버린 초안은 알림창으로만 가 칸에
    서지 않는다)."""
    queued = pending_flash(NOTICE_KEY)
    held = None if queued is not None else _refused_just_now()
    beside = queued is not None and queued.kind in BESIDE_KINDS and not queued.popup_only
    if lead_px and (held is not None or beside):
        st.space(lead_px)
    slot = render_flash(FLASH_KEY, NOTICE_KEY)
    if held is not None:
        slot.warning(markdown_safe_tildes(held), icon=":material/sync_problem:")


def _render_confirm(database_path: str, counts: Mapping[str, int]) -> None:
    held = st.session_state.get(CONFIRM_KEY)
    if not (isinstance(held, tuple) and len(held) == 2 and held[0] == _generation()):
        if held is not None:
            st.session_state.pop(CONFIRM_KEY, None)
        return
    shown: tuple[tuple[str, int], ...] = tuple((str(a), int(b)) for a, b in held[1])
    with st.container(border=True):
        st.caption(_risky_line(shown))
        for line in _overlay_lines(database_path, shown):
            # 줄은 설비 시나리오 이름을 싣는다 — 물결표를 막는다(지움선 짝이 되지 않게).
            st.caption(f":material/layers: {markdown_safe_tildes(line)}")
        with st.container(horizontal=True, gap="small"):
            st.button(
                "끄고 저장",
                type="primary",
                key=CONFIRM_BUTTON_KEY,
                on_click=_confirm_save,
                args=(database_path, _generation(), shown, dict(counts)),
                help=_CONFIRM_HELP,
            )
            st.button("취소", key=CANCEL_BUTTON_KEY, on_click=_cancel_confirm)


def _units_value(floors: Sequence[tuple[str, int]], *, noun: str = "호기") -> str:
    """값 줄의 층과 호기 수 — 한 층이면 「C3 1F · 호기 83대」, 여러 층이면 합과 층마다의 수
    「호기 138대 · C3 1F 83 · C3 2F 55」. `noun` 은 그 수의 이름이다."""
    if len(floors) == 1:
        label, count = floors[0]
        return f"{label} · {noun} {count}대"
    by_floor = " · ".join(f"{label} {count}" for label, count in floors)
    return f"{noun} {sum(count for _, count in floors)}대 · {by_floor}"


def _risky_line(shown: Sequence[tuple[str, int]]) -> str:
    """확인 칸 첫 값 줄 — 끄는 층 전부가 아니라 호기가 남아 묻는 층만 적고(호기 없는 층은 묻지 않고
    함께 꺼진다 — `_CONFIRM_HELP`), 수는 공식 배치 기준이다. 수가 0 인 층은 가정 배치 덧줄이 까닭을
    적는다(`_risky`)."""
    value = _units_value(shown, noun="공식 배치 호기")
    return f"호기 남은 층 {value}" if len(shown) == 1 else f"호기 남은 층 {len(shown)}개 · {value}"


def _overlay_lines(database_path: str, shown: Sequence[tuple[str, int]]) -> list[str]:
    """끄기 확인의 덧줄 — 가정 설비 시나리오마다 값 줄 하나(그 시나리오 배치에서 끄는 층에 놓인
    호기, 층 사용은 공통이라 그 시나리오 목록·도면에서도 숨는다). 못 읽으면 덧줄 없이 둔다(확인을
    막지 않는다)."""
    by_scenario: dict[str, list[tuple[str, int]]] = {}
    for label, _ in shown:
        key = floor_from_label(label)
        if key is None:
            continue
        try:
            counts = load_layout_overlay_floor_counts(database_path, *key)
        except BOOTSTRAP_ERRORS:
            continue
        for name, count in counts:
            by_scenario.setdefault(name, []).append((label, count))
    return [
        f"가정 배치 {quoted(name)} · {_units_value(rows)}" for name, rows in by_scenario.items()
    ]


def _render_buildings(draft: Draft) -> None:
    """동 머리 줄 — 동마다 「사용 · 사용 안 함 · 생산라인 아님」(옛 코드 둘로 한꺼번에 끈다). 값은
    회차마다 초안에서 세션에 적는다(`default=` 없음, key 에 세대 없음). 섞인 동과 직접 적은 사유로
    끈 동은 고른 것 없음 + 「사용 4/6」(`building_state`)."""
    generation = _generation()
    with st.container(
        horizontal=True,
        gap="medium",
        vertical_alignment="bottom",
        key="space_floor_state_buildings",
    ):
        for building in VALID_BUILDINGS:
            key = f"{_BULK_PREFIX}{building}"
            state = building_state(draft, building)
            st.session_state[key] = state
            if state is None:
                active, total = building_active_count(draft, building)
                label = f"{building} · 사용 {active}/{total}"
            else:
                label = building
            st.segmented_control(
                label,
                options=list(_BULK_LABELS),
                format_func=_BULK_LABELS.__getitem__,
                key=key,
                on_change=_bulk_changed,
                args=(building, generation),
            )


def _render_editor(
    draft: Draft,
    counts: Mapping[FloorKey, int],
    placements: Mapping[FloorKey, FloorPlacement],
) -> None:
    """30줄 편집표. 줄 차례는 `FLOOR_KEYS` 고정이고 늘 접은 초안을 그린다. `사유` 칸은 직접 적는
    글 칸(`FLOOR_REASON_MAX_CHARS` 자)이고 비활성 층은 저장할 글(`reason_cell_text` — 옛 코드는 그
    글, 적은 글은 제어 문자까지 그대로)을 그린다 — 도면·배너처럼 빈칸으로 바꿔 그리면 `저장` 이
    거절한 까닭이 칸에 보이지 않는다. `string` 으로 고정한다 — 모든 층이 사용이면 None 뿐이라 Arrow
    `null` 이 되고, 첫 끄기에 `string` 으로 바뀌면 위젯 서명이 달라져 새 위젯이 선다(보던 스크롤·
    초점이 사라진다)."""
    frame = pd.DataFrame(
        [
            {
                "동": key[0],
                "층": key[1],
                _USE_COLUMN: key not in draft,
                _REASON_COLUMN: reason_cell_text(draft[key]) if key in draft else None,
                _UNITS_COLUMN: int(counts.get(key, 0)),
                "배치대수": placements[key].placed if key in placements else 0.0,
                "미배치대수": placements[key].unplaced if key in placements else 0.0,
            }
            for key in FLOOR_KEYS
        ]
    ).astype({_REASON_COLUMN: "string"})
    st.data_editor(
        frame,
        key=editor_widget_key(EDITOR_KEY),
        on_change=_fold_from_editor,
        hide_index=True,
        width="stretch",
        num_rows="fixed",
        placeholder="",
        disabled=["동", "층", _UNITS_COLUMN, "배치대수", "미배치대수"],
        column_config={
            _USE_COLUMN: st.column_config.CheckboxColumn(help=_USE_HELP),
            _REASON_COLUMN: st.column_config.TextColumn(
                max_chars=FLOOR_REASON_MAX_CHARS, help=_REASON_HELP
            ),
            _UNITS_COLUMN: st.column_config.NumberColumn(format="%d", help=_UNITS_HELP),
            "배치대수": st.column_config.NumberColumn(format="localized", help=_PLACED_HELP),
            "미배치대수": st.column_config.NumberColumn(format="localized", help=_UNPLACED_HELP),
        },
    )


def _render_edit(
    database_path: str,
    placements: Sequence[FloorPlacement],
    unit_counts: Callable[[], Mapping[FloorKey, int]],
) -> None:
    """편집 — 저장 줄 · 확인 칸 · 알림 · 동 머리 · 편집표(적용·저장 단추는 편집표 위)."""
    if _stored_base() is None or _stored_draft() is None:
        # 토글을 거치지 않고 켜진 세션(시험·옛 세션) — 지금 저장본으로 시작한다.
        _start(load_floor_states(database_path))
    draft = _fold()
    base = _stored_base()
    assert base is not None
    counts = dict(unit_counts())
    count_labels = {floor_label(key): count for key, count in counts.items()}
    saved = _base_draft(base)
    changed = sum(1 for key in FLOOR_KEYS if draft.get(key) != saved.get(key))
    with st.container(
        horizontal=True, gap="small", vertical_alignment="center", key="space_floor_state_save_row"
    ):
        # 잠가 그리지 않는다 — 칸을 고친 회차와 누른 회차가 같으면 잠긴 단추의 누름을 버린다(9장).
        st.button(
            "저장",
            type="primary",
            icon=":material/save:",
            key=SAVE_BUTTON_KEY,
            on_click=_save,
            args=(database_path, _generation(), count_labels),
            help=_SAVE_HELP,
        )
        st.button(
            "되돌리기",
            icon=":material/undo:",
            key=REVERT_BUTTON_KEY,
            on_click=_revert,
            args=(_generation(),),
        )
        st.caption(f"바뀐 층 {changed}개", width="content")
    with st.container(key="space_floor_state_confirm_slot"):
        _render_confirm(database_path, count_labels)
    # 알림 칸은 늘 선다(성공·충돌·오류가 생기고 사라질 때 아래 묶음이 밀리지 않게).
    with st.container(key="space_floor_state_notices"):
        _render_notices()
    # 동 머리 · 편집표가 그리는 초안 — 남은 칸 편집을 다음 회차에 접을 바탕(`_fold_base`)이고, 늦게
    # 온 옛 동 머리 값을 가르는 기준(`_bulk_changed`)이다.
    FLOOR_DRAWN.set(_labelled(draft))
    _render_buildings(draft)
    _render_editor(draft, counts, {placement.key: placement for placement in placements})


def render_space_floor_list(
    *,
    database_path: str,
    placements: Sequence[FloorPlacement],
    canvas_text: Callable[[FloorKey], str],
    states: FloorStates,
    unit_counts: Callable[[], Mapping[FloorKey, int]],
    editable: bool,
    on_open: Callable[[FloorKey], None],
    locked_reason: str | None = None,
    extra_columns: Sequence[FloorListColumn] = (),
) -> None:
    """FAB 전체 아래 층 목록. `states` 는 이 회차에 읽은 층 사용 상태(보기 표·도면과 같은 값)이고,
    `unit_counts` 는 편집 모드 본문에서만 부른다(층별 설비 대수 — 공식 배치 기준, 끄기 확인의 n).
    `editable` 이 거짓이면(샘플 fleet·가정 설비 시나리오) `사용 편집` 을 잠그고 값도 끈다 —
    `locked_reason` 이 풍선이다(없으면 샘플 문구). `extra_columns` 는 보기 표(사용 층·비활성 층)에
    덧붙이는 칸이다(`FloorListColumn` — 편집 모드 표에는 붙이지 않는다). 「공식과 견주기」 의
    「공식과 다름」 은 두 표에, 색 기준 「필요 단축」 을 켠 동안의 칸 넷(`layer_columns`)은 사용 층
    표에만 선다."""
    # 제목이 위 줄의 꼬리가 아니라 아래 표의 머리로 읽히게 한다(설계 규칙 UI-CON-05) — 위 구획과는
    # 구획 사이만큼 띄우고, 머리 줄 · 알림 칸 · 띄움은 한 칸(`gap=None`)이라 빈 알림 칸이 표 앞에
    # 틈을 더하지 않는다. 경고가 서는 회차의 틈은 알림 칸이 든다(`_render_notices`).
    st.space(tokens.SECTION_GAP_PX)
    with st.container(key="space_floor_list_lead", gap=None):
        with st.container(
            horizontal=True, gap="small", vertical_alignment="center", key="space_floor_list_head"
        ):
            st.caption("층 목록", width="content", help=f"{_LIST_HELP} {_INACTIVE_HELP}")
            st.space("stretch")
            # 층 사용은 설비 · Space 저장(관리자부터 — 2026-11-18 접속 등급)이다. 그 아래 등급에는
            # 토글을 세우지 않는다(잠김 풍선 없이 숨김 — 설계 규칙 UI-INP-07 예외).
            granted = sso_identity.viewer_can("equipment.save")
            if not editable or not granted:
                # 켜진 채 잠그면 스위치와 화면이 서로 다른 말을 한다(FAB `배치 편집` 과 같은 까닭).
                # 버린 초안의 수는 Space 가 이 앞에서 알렸다(`settle_floor_state_draft`).
                _stop_editing()
            # 토글 값은 위젯 밖 칸이 정한다 — 다른 화면에 다녀와 위젯 상태가 걷혔어도 켜진 채
            # 선다(그리기 전에만 적을 수 있다).
            EDIT_TOGGLE.set(_editing())
            editing = (
                st.toggle(
                    "사용 편집",
                    key=EDIT_TOGGLE_KEY,
                    disabled=not editable,
                    on_change=_toggle_changed,
                    args=(database_path,),
                    help=(locked_reason or SAMPLE_LOCKED) if not editable else _TOGGLE_HELP,
                )
                and editable
                if granted
                else False
            )
        if not editing:
            # 편집을 끈 세션에 남은 초안 조각(옛 판 세션 · 시험이 바로 적은 칸)을 지운다 — 「저장
            # 안 한 편집」 표지가 거짓을 말하지 않게.
            _forget()
            # 알림 칸은 늘 선다(저장 flash 가 생기고 사라질 때 아래 표가 밀리지 않게).
            with st.container(key="space_floor_state_notices", gap=None):
                _render_notices(lead_px=_NOTICE_LEAD_PX)
            # 표 도구 막대가 바로 위 머리 줄 오른쪽 끝 `사용 편집` 토글을 덮어 표에서 옮긴 누름을
            # 가로채지 않게 띄운다(AGENTS 9장 「표 도구 막대」).
            toolbar_clearance()
    if editing:
        _render_edit(database_path, placements, unit_counts)
        return
    _render_tables(placements, canvas_text, states, on_open, extra_columns)
