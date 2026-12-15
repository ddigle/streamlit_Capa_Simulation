# Purpose: 필요 단축 일정 진척 비교의 기준선 고르기·저장·지우기와 요약·호기 두 줄 카드를 그린다.

"""필요 단축 일정 화면의 진척 비교(2026-10-08 사용자 요청, 시안 B 「호기마다 과거·현재 두 줄」).

`required_shortening_panel` 이 부른다. 이 모듈은 고르고 그리기만 한다 — 짝짓기·요약은
`services/shortening_progress.py`, 기준선 모델은 `services/shortening_baseline.py`, 저장은 설비 DB
0021 이다.

- **진척 비교**(본문 머리, 목표 확보율 옆)는 세션 값이다. `비교 안 함` 이 기본이고 그때는 이 모듈의
  요약·카드를 하나도 그리지 않는다 — 기존 화면 그대로다. 기준선 목록만 캐시에서 읽는다. 보던
  기준선이 다른 곳(다른 사용자 · 다른 탭)에서 지워지면 그 회차에 `비교 안 함` 으로 돌리고 사건 알림
  `RS-06` 을 한 번 낸다 — 화면 자리에는 글을 달지 않는다(남은 물음 보드 D4 (나)).
- **기준선 저장**은 CSV 단추 줄의 팝오버다. 지금 화면이 보던 계획(목표 다섯)을 그대로 얼려 공용
  목록에 남긴다. 샘플 fleet·미저장 시나리오 편집에서는 저장하지 않는다 — 고칠 수 없는 공용 기록이
  합성값이나 남이 볼 수 없는 편집본에서 나오면 안 된다. 미저장 설비 편집은 막지 않는다(계산은 설비
  저장본만 읽는다).
- **기준선 지우기**는 고른 기준선이 있을 때만 서고, 그 기준선마다 다른 확인 칸을 체크해야 지운다.
- 비교 화면은 요약(단축 필요일수 합계 과거 → 현재, 호기 변동, 신규 투자) → CSV 줄 → 범위가 다르면
  한 줄 → 공정 카드다. 카드는 호기마다 **과거**(회색: ◀ 필요 시점 ── ○ 확보 시점)와 **현재**(진하게:
  ◀ ━━ ●) 두 줄이 같은 달 축 위에 선다. 늘어난 호기·새로 필요한 호기의 현재 줄은 증가색이다.
  확보 시점이 없는 줄은 ◌ 하나다 — 추가N 은 「신규」, Static 기준의 남는 호기는 「남는 호기」(본문
  호기 줄과 같은 이름 — 설계 규칙 UI-CON-02). 합계 칸에는 무엇의 합인지 적는 설명 줄이, 카드에는
  호기 줄 위 범례 글이 없다 — 그 뜻은 Guide 「진척 비교」 의 요약 · 카드 줄이다(2026-11-20 사용자
  요청을 같은 꼴 전체로 — 설계 규칙 UI-TXT-01 · PRC-01). 합계에서 뺀 몫 줄과 기준선 칸 출처 줄은
  값이라 그대로다. 카드 머리 「과거 n일 → 현재 n일」 · 증감도 요약과 같은 셈이라 필요 시점 지남 ·
  기준 바뀜 호기를 빼고, 그 공정의 몫은 화면 글을 늘리지 않고 증감 풍선에 합계 칸 몫 줄과 같은 글로
  적는다(2026-11-21 확인 보드 q-blank-head b). 고른 목표 확보율은 합계 칸 라벨 「단축 필요일수
  합계 (목표 n%)」 에 값으로 선다 — 두 줄 카드에 표가 없어 그 라벨이 본문의 목표 % 자리다
  (2026-11-20 사용자 답 「나」). 합계 칸이 좁으면 괄호 「(목표 n%)」 만 이름 아래 줄로 내려 막대
  길이를 지킨다(2026-11-21 갈래 판정).
- 카드의 달 축은 지금 조회 달을 **보이는 카드의 두 시점 날짜가 모두 들도록 앞뒤로 넓힌** 것이다
  (2026-10-08 사용자 결정 「넓히기」). `progress_view` 가 화면마다 한 번 정하고 모든 카드가 같은
  축을 쓴다 — 카드끼리 같은 날이 같은 자리에 선다. 범위 차이 알림·CSV 는 지금 조회 달 그대로다.

색은 모두 `design/tokens` 에서 실행마다 읽는다(밝은·어두운 테마). 줄임·해소는 `ACCENT`, 늘어남·신규
필요는 `DELTA_INCREASE`(증감 글자색), 변동 없음·신규 유지·범위 밖·필요 시점 지남·기준 바뀜은
`TEXT_MUTED` 다. 기준 바뀜(한 시점만 Static 기준의 남는 호기 — 진척이 아니라 범위 바뀜)의 현재 줄은
좋고 나쁨을 말하지 않는 `TEXT` 다. 호기·공정 이름은 사용자가 적은 글이라 모두 이스케이프한다. 공정
이름은 화면만 공정 표시명이고 짝짓기·CSV 는 원본이다.
"""

from __future__ import annotations

import html
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

import pandas as pd
import streamlit as st

import capa_simulation.services.simulation_cache as simulation_cache
from capa_simulation import alerts
from capa_simulation.components.data_error_mark import render_data_error
from capa_simulation.components.edit_file_tail import edited_file_name
from capa_simulation.components.flash import FlashKind, pending_flash, queue_flash, render_flash
from capa_simulation.components.grade_hooks import on_press, viewer_can
from capa_simulation.components.literal_markdown import literal_markdown, quoted
from capa_simulation.components.process_labels import ProcessLabels
from capa_simulation.components.shortening_timeline import (
    month_day,
    timeline_axis,
    timeline_grid_lines,
    timeline_months_covering,
    timeline_position,
    unit_name,
)
from capa_simulation.components.table_toolbar import CsvFile
from capa_simulation.components.widget_generation import (
    bump,
    generation,
    widget_key,
    write_once_value,
)
from capa_simulation.design import tokens
from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
from capa_simulation.persistence.equipment_cache import (
    clear_shortening_baseline_cache,
    get_equipment_repository,
    load_shortening_baseline,
    load_shortening_baselines,
)
from capa_simulation.services.korean_particle import subject_particle
from capa_simulation.services.month_columns import month_label
from capa_simulation.services.required_shortening import (
    KIND_NEW,
    ShorteningPlan,
    level_percent,
)
from capa_simulation.services.shortening_baseline import (
    BASELINE_NAME_MAX_LENGTH,
    BASELINE_SAVED_BY_MAX_LENGTH,
    BaselineNameInvalidError,
    BaselineNameTakenError,
    BaselineProvenance,
    ShorteningBaseline,
    ShorteningBaselineSummary,
    baseline_label,
    baseline_name_taken_message,
    default_baseline_name,
    freeze_plan,
    normalize_saved_by,
)
from capa_simulation.services.shortening_progress import (
    PROGRESS_IMPROVED,
    PROGRESS_KEPT_NEW,
    PROGRESS_LAPSED,
    PROGRESS_NEW,
    PROGRESS_OUT_OF_SCOPE,
    PROGRESS_REBASED,
    PROGRESS_RESOLVED,
    PROGRESS_UNCHANGED,
    PROGRESS_WORSENED,
    ProgressSummary,
    ScopeDifference,
    rename_suspects,
    scope_difference,
    summarize_progress,
)

__all__ = [
    "BASELINE_GONE_ALERT",
    "BASELINE_SAVE_HELP",
    "NO_COMPARISON",
    "SCOPE_NOTE_TITLE",
    "SHORTENING_COMPARE_KEY",
    "UNITS_CONTAINER",
    "BaselineSaveContext",
    "ProgressView",
    "ScopeNote",
    "consume_baseline_write",
    "gone_baseline_text",
    "load_baseline_options",
    "load_selected_baseline",
    "progress_card_markup",
    "progress_style",
    "progress_summary_markup",
    "progress_view",
    "read_baseline_options",
    "render_baseline_controls",
    "render_baseline_notice",
    "render_compare_select",
    "progress_csv_file",
    "scope_note",
]

SHORTENING_COMPARE_KEY = "equipment_shortening_compare_v1"
NO_COMPARISON = "-"
"""「비교 안 함」. 기준선 id 는 uuid hex 라 이 글자와 겹치지 않는다."""
SCOPE_NOTE_TITLE = "기준선과 견줌"
"""기준선과 견줌 주의(`ScopeNote`)의 머리 — 화면 캡션 앞 낱말 · 「진척 보고」 머리 줄 이름."""
BASELINE_GONE_ALERT = "RS-06"
"""보던 기준선이 지워져 진척 비교를 끈 회차의 사건 알림(`render_compare_select`)."""
# 「진척 비교」 상자에 세운 기준선의 (이름, 라벨) — id 로 찾는다. 고른 기준선이 목록에서 사라진
# 회차에는 목록에 그 이름이 없으므로 앞 앱 전체 회차가 적어 둔 이것으로 알림 글을 짓는다.
_COMPARE_NAMES_KEY = "equipment_shortening_compare_names_v1"

_BASELINE_FORM_KEY = "equipment_shortening_baseline_form"
_BASELINE_POPOVER_KEY = "equipment_shortening_baseline_popover"
_BASELINE_NAME_KEY = "equipment_shortening_baseline_name"
_BASELINE_SAVED_BY_KEY = "equipment_shortening_baseline_saved_by"
_BASELINE_FORM_GENERATION_KEY = "equipment_shortening_baseline_form_generation"
_BASELINE_DELETE_CONFIRM_KEY = "equipment_shortening_baseline_delete_confirm"
_BASELINE_DELETE_KEY = "equipment_shortening_baseline_delete"
# 「기준선 지우기」 팝오버. 위 알림이 생기고 사라져도 같은 팝오버로 남게 고정한다(AGENTS 9장).
_BASELINE_DELETE_POPOVER_KEY = "equipment_shortening_baseline_delete_popover"
BASELINE_SAVE_HELP = (
    "지금 계획의 다섯 목표 결과(호기별 필요 · 확보 시점과 단축일수)를 그대로 얼려 모든 사용자의 "
    "「진척 비교」 목록에 남깁니다. 저장한 기준선은 고칠 수 없습니다."
)
_NOTICE_KEYS = tuple(f"equipment_shortening_baseline_flash_{index}" for index in range(3))
"""기준선 저장 · 지우기 결과 알림 칸(`flash.queue_flash`). 그리기 전에 콜백이 여럿 돌아도 앞 알림을
덮지 않게 빈 칸부터 차례로 담는다 — 셋이 다 차면 마지막 칸을 바꾼다. `render_flash` 는 칸 수와
상관없이 이벤트 칸에 한 자리만 쓴다."""
# 「기준선 저장」 의 이름 거절(같은 이름 · 빈 이름) 칸 — 고칠 입력(「기준선 이름」)이 든 팝오버 폼
# 위에 그리고 알림창 · Alarm 에도 낸다(설계 규칙 UI-NTF-03 — 그 자리에서 고칠 입력이 있는 거부는
# 곁).
_NAME_REFUSAL_KEY = "equipment_shortening_baseline_name_refusal"
_BASELINE_SAVE_BLOCKED_KEY = "equipment_shortening_baseline_save_blocked"
_BASELINE_DELETE_HANDLED_KEY = "equipment_shortening_baseline_delete_handled"
_BASELINE_WRITTEN_KEY = "equipment_shortening_baseline_written"
_PROGRESS_CSV_KEY = "equipment_shortening_progress_csv"

# 호기 줄: 이름·배지 · 「과거/현재」 · 두 줄 타임라인 · 줄마다 「기존 → 필요 −N일」.
_NAME_PX = 230
_TAG_PX = 34
_RESULT_PX = 196
_TRACK_MIN_PX = 420
_LANE_PX = 18
_LANE_CENTER_PX = _LANE_PX / 2
_LANE_GAP_PX = 4
# 호기 줄 묶음(`.shk-units`)의 컨테이너 이름 — 선언은 `required_shortening_panel._style` 이고 두
# 화면 조각의 붙박인 이름 칸이 이 이름으로 묶음 폭을 묻는다.
UNITS_CONTAINER = "shk-units"
# 묶음 폭이 이보다 좁으면 붙박인 이름 칸이 끝까지 굴린 결과 칸을 덮는다(이름 칸 + 칸 사이 10 + 결과
# 칸 + 줄 안쪽 여백 10 · 테 1) — 그때는 이름 칸을 붙박지 않고 줄 전체가 같이 구른다.
_STICKY_MIN_PX = _NAME_PX + 10 + _RESULT_PX + 10 + 1
# 요약 합계 칸(`.shk-prog-total`)의 컨테이너 이름. 칸 안쪽 폭이 `_TOTAL_TARGET_WRAP_PX` 보다 좁으면
# 라벨 괄호 「(목표 n%)」 를 이름 아래 줄로 내린다 — 한 줄 라벨(약 160px)은 줄어들지 않는 이름 칸을
# 넓혀 과거 · 현재 막대를 그만큼 짧게 하고, 증감 글이 길면 칸 밖으로 밀어낸다. 내리면 이름 칸은
# 이름 「단축 필요일수 합계」 폭이 된다. 이 폭은 1600 창(칸 약 610px)은 한 줄, 1366 · 1280 창(칸 약
# 500 · 450px)은 두 줄이 되는 값이다(검수용 합성 샘플 관측). 세 칸이 한 줄에 서면 칸 높이는 옆 칸이
# 정해 두 줄이어도 그대로다.
_TOTAL_CONTAINER = "shk-prog-total"
_TOTAL_TARGET_WRAP_PX = 480
_MAX_AXIS_LABELS = 12
# 두 줄 타임라인에 서는 날짜 칸. 카드의 달 축은 이 날짜가 모두 들도록 넓힌다.
_LANE_DATE_COLUMNS = ("과거 필요 시점", "과거 확보 시점", "현재 필요 시점", "현재 확보 시점")
# 이행 지연 표지(기준선 목표 Qual 이 지났는데 마스터 Qual 미완료).
_DELAYED = "지연"
# Static 기준의 남는 호기(확보 시점 없이 당긴 「단축」 줄) — 본문 호기 줄 · Guide 와 같은 이름(설계
# 규칙 UI-CON-02). 「신규」 는 추가N 에만 쓴다.
_SPARE = "남는 호기"


@dataclass(frozen=True)
class BaselineSaveContext:
    """「기준선 저장」 이 얼릴 계획과 머리에 남길 출처. `refusal` 이 있으면 저장하지 않는다."""

    database_path: str
    plan: ShorteningPlan
    today: date
    provenance: BaselineProvenance
    refusal: str | None = None


@dataclass(frozen=True)
class ProgressView:
    """비교 화면에 세울 카드. 지금 범위의 공정(화면 차례)과 기준선에만 있던 공정.

    `axis_months` 는 모든 카드가 함께 쓰는 달 축이다 — 지금 조회 달을 카드 두 시점의 날짜가 모두
    들도록 앞뒤로 넓힌 것(`timeline_months_covering`). `renamed` 는 지금 범위에서 같은 호기인지
    모르는 `해소`·`신규 필요` 가 한 공정에 함께 있는 공정이다(이름을 바꾼 호기일 수 있다 —
    `rename_suspects`).
    """

    rows: pd.DataFrame
    cards: tuple[str, ...]
    outside: tuple[str, ...]
    summary: ProgressSummary
    axis_months: tuple[int, ...]
    renamed: tuple[str, ...] = ()

    @property
    def csv_processes(self) -> tuple[str, ...]:
        return (*self.cards, *self.outside)


# ------------------------------------------------------------------ 고르기·저장·지우기


def read_baseline_options(
    database_path: str | None,
) -> tuple[tuple[ShorteningBaselineSummary, ...], bool] | None:
    """「진척 비교」 선택지와 그 목록을 읽었는지. 설비 DB 경로가 없는 자리(컴포넌트만 띄운 곳)면
    None — 상자를 세우지 않는다. 못 읽으면 (빈 목록, False) 다 — 화면은 떠야 하고, 고른 기준선이
    지워졌다고 알리지 않는다(`render_compare_select` 의 `listed`)."""
    if database_path is None:
        return None
    try:
        return load_shortening_baselines(database_path), True
    except BOOTSTRAP_ERRORS:
        return (), False


def load_baseline_options(
    database_path: str | None,
) -> tuple[ShorteningBaselineSummary, ...] | None:
    """「진척 비교」 선택지(`read_baseline_options` 의 목록). 못 읽으면 빈 목록이다."""
    read = read_baseline_options(database_path)
    return None if read is None else read[0]


def render_compare_select(
    baselines: Sequence[ShorteningBaselineSummary],
    *,
    listed: bool = True,
    on_change: Callable[[str], None] | None = None,
    args: tuple[str] | None = None,
) -> str:
    """「진척 비교」 상자. 고른 기준선 id, 고르지 않았으면 `NO_COMPARISON`.

    세션에 값이 없거나 고른 기준선이 목록에서 사라졌으면(누가 지웠으면) `비교 안 함` 을 **적는다**
    (pop 하면 브라우저가 옛 선택을 계속 보인다 — AGENTS 9장). 보던 기준선이 사라진 것이면 그
    회차에 사건 알림 `RS-06` 을 한 번 낸다(`_report_gone_baseline` — 남은 물음 보드 D4 (나),
    그리지 않고 담기만 한다). `listed` 가 거짓(목록을 읽지 못한 회차)이면 비교는 끄되 지워졌다고
    알리지 않는다(지워졌는지 모른다). 라벨은 「기준 · 저장일 · 이름」(`baseline_label`)이라 회차마다
    바뀌지 않는다(기준선은 고칠 수 없다). 상자는 조건 카드(앱 전체 회차)에 서고, `on_change` 가 본문
    프래그먼트만 다시 돌린다(`required_shortening_panel._rerun_view`).
    """
    options = [NO_COMPARISON, *(summary.baseline_id for summary in baselines)]
    previous = st.session_state.get(SHORTENING_COMPARE_KEY)
    if previous not in options:
        st.session_state[SHORTENING_COMPARE_KEY] = NO_COMPARISON
        if listed:
            _report_gone_baseline(previous)
    if listed:
        st.session_state[_COMPARE_NAMES_KEY] = {
            summary.baseline_id: (summary.name, baseline_label(summary)) for summary in baselines
        }
    labels = {summary.baseline_id: baseline_label(summary) for summary in baselines}
    value = st.selectbox(
        "진척 비교",
        options=options,
        format_func=lambda option: labels.get(option, "비교 안 함"),
        key=SHORTENING_COMPARE_KEY,
        persist_state="session",
        on_change=on_change,
        args=args,
        help=(
            "저장해 둔 기준선(과거 시점의 계획 결과)을 고르면 지금 결과와 호기마다 두 줄로 "
            "견줍니다."
        ),
    )
    return str(value)


def gone_baseline_text(name: str) -> str:
    """`RS-06` 알림창 짧은 글 — 「보던 기준선 「이름」이 지워져 진척 비교를 껐습니다」. 긴 이름은
    이름만 줄여 짧은 글 상한(`alerts.SHORT_LIMIT`) 안에 들인다 — 끝의 「껐습니다」 가 잘리지 않게.
    알림창은 글을 그대로 그린다(마크다운이 아니다)."""
    head = "보던 기준선 「"
    tail = f"」{subject_particle(f'「{name}」')} 지워져 진척 비교를 껐습니다"
    room = alerts.SHORT_LIMIT - len(head) - len(tail)
    shown = name if len(name) <= room else name[: room - 1].rstrip() + "…"
    return f"{head}{shown}{tail}"


def _report_gone_baseline(previous: object) -> None:
    """비교 칸의 앞 값 `previous` 가 목록에서 사라졌을 때 — 보던 기준선이 지워진 것이면 사건 알림
    `RS-06`(알림 단계 — Alarm 에 남는다)을 담는다. 같은 회차의 다음 표지
    자리(`render_baseline_notice` · 상태 알림)가 보낸다.

    앞 앱 전체 회차가 이 상자에 세운 기준선(`_COMPARE_NAMES_KEY` — 이름 · 라벨도 여기서 찾는다)일
    때만이다. 처음 연 회차(값 없음) · 「비교 안 함」 은 그 목록에 없다. 이 세션이 지운 기준선은
    지우기 콜백이 먼저 「비교 안 함」 으로 적고, 옛 화면의 두 번째 누름(빠른 두 번 누름 —
    `_delete_baseline`)이 비교 칸 값을 되돌려 보내도 거른다 — 그 값은 지운 뒤 회차가 다시 적은
    목록에 없고(옛 화면은 라벨 글로 보내 id 와도 다르다), id 로 오면 지우기를 끝낸
    표지(`_BASELINE_DELETE_HANDLED_KEY`)와 같다."""
    names = st.session_state.get(_COMPARE_NAMES_KEY)
    if not isinstance(previous, str) or not isinstance(names, dict):
        return
    known = names.get(previous)
    if not (isinstance(known, tuple | list) and len(known) == 2):
        return
    if previous == st.session_state.get(_BASELINE_DELETE_HANDLED_KEY):
        return
    name, label = str(known[0]), f"「{known[1]}」"
    alerts.event(
        BASELINE_GONE_ALERT,
        text=gone_baseline_text(name),
        full=(
            f"「진척 비교」 에서 보던 기준선 {label}{subject_particle(label)} 목록에서 사라져(다른 "
            "사용자나 다른 탭에서 지움) 진척 비교를 「비교 안 함」 으로 돌렸습니다. 다른 기준선을 "
            "고르면 다시 견줍니다."
        ),
        cause="보던 기준선이 목록에서 사라짐",
    )


def load_selected_baseline(
    database_path: str | None, baseline_id: str
) -> ShorteningBaseline | None:
    """고른 기준선 한 벌(캐시). 비교 안 함이거나 못 읽으면 None — 못 읽으면 까닭을 한 줄 적는다."""
    if database_path is None or baseline_id == NO_COMPARISON:
        return None
    try:
        return load_shortening_baseline(database_path, baseline_id)
    except BOOTSTRAP_ERRORS as exc:
        render_data_error(
            f"기준선을 읽지 못해 진척 비교를 하지 않았습니다 — {bootstrap_error_message(exc)}",
            code="RS-01",
            text="기준선을 읽지 못해 진척 비교를 하지 않았습니다",
        )
        return None


def render_baseline_notice() -> None:
    """저장·지우기 콜백이 남긴 결과 알림을 알림창 · Alarm 으로 보낸다(`flash.render_flash`).

    늘 서 있는 한 칸을 세우고 이벤트 칸에는 부를 때마다 정확히 한 자리를 쓴다 — 머리 · 본문
    프래그먼트가 갈래(일반 보기 · 진척 비교 · 알림 있음/없음)와 상관없이 같은 자리 수를 쓴다. 고칠
    입력이 없는 거절 · 실패(가정 켜짐 · 확인 체크 · 저장소 오류)도 알림창으로만 낸다(`popup_only`) —
    이 칸은 머리 밑이라 단추가 든 팝오버 곁이 아니다. 이름이 까닭인 거절은 팝오버 폼 위 칸
    (`_NAME_REFUSAL_KEY`)이 그린다.
    """
    render_flash(*_NOTICE_KEYS)


def render_baseline_controls(
    save: BaselineSaveContext | None, selected: ShorteningBaselineSummary | None
) -> None:
    """CSV 단추 줄의 「기준선 저장」 팝오버와, 고른 기준선이 있으면 「기준선 지우기」 팝오버.
    기준선을 남기거나 지울 수 없는 등급(열람)에게는 둘 다 서지 않는다(접속 등급 — 설계 규칙
    UI-INP-07 예외)."""
    if save is None or not viewer_can("shortening.baseline"):
        return
    # 팝오버 key 에 폼 세대를 붙인다 — 저장에 성공하면 새 블록으로 서서 닫힌 채 그려진다(열린 채
    # 기본 이름으로 다시 서면 확인 삼아 한 번 더 누른 것이 기본 이름 기준선을 하나 더 남긴다).
    with st.popover("기준선 저장", icon=":material/bookmark_add:", key=_popover_key()):
        _render_save_form(save)
    if selected is not None:
        with st.popover(
            "기준선 지우기", icon=":material/bookmark_remove:", key=_BASELINE_DELETE_POPOVER_KEY
        ):
            _render_delete(save.database_path, selected)


def _render_save_form(save: BaselineSaveContext) -> None:
    # 이름 거절 칸 — 갈래(거절할 계획 · 폼)와 상관없이 늘 같은 자리에서 부른다(이벤트 칸 한 자리 —
    # 프래그먼트 본문의 자리 수 규칙, AGENTS 9장). 거절은 이름 칸 바로 위에 서고 알림창에도 뜬다.
    render_flash(_NAME_REFUSAL_KEY)
    # 무엇을 남기고 고칠 수 없다는 말은 팝오버 머리 글이 아니라 저장 단추 풍선이다(누르기 전에
    # 보인다).
    if save.refusal is not None:
        # 자리에는 표지 한 마디, 까닭은 꺼진 단추 풍선이다(검수표 11/02 equip-44 와 같은 꼴).
        st.caption(":material/block: 기준선 저장 막힘")
        st.button(
            "기준선 저장",
            icon=":material/bookmark_add:",
            key=_BASELINE_SAVE_BLOCKED_KEY,
            disabled=True,
            width="stretch",
            help=save.refusal,
        )
        return
    # 이름 칸은 저장에 성공할 때마다 key 세대를 올려 새 칸으로 세운다. 닫힌 팝오버 안의 칸은 세션에
    # 적은 값을 받지 못해 방금 저장한 이름을 들고 있다가 되보낸다(사이드바 저장 폼과 같은 까닭).
    generation = _generation()
    name_key = _name_key()
    # 폼 key 에도 세대를 붙인다 — 옛 화면에 남은 제출 단추는 제 세대를 콜백 인자로 든 채
    # 남아(Streamlit 은 지나간 위젯의 콜백 정보를 지우지 않는다) `_save_baseline` 이 거른다.
    # key 가 같으면 새 폼의 인자로 덮여, 옛 화면의 누름이 새 칸의 기본 이름을 저장한다.
    with st.form(_form_key(), border=False):
        st.text_input(
            "기준선 이름",
            value=default_baseline_name(save.today),
            key=name_key,
            max_chars=BASELINE_NAME_MAX_LENGTH,
            help="목록에서 이 이름으로 고릅니다. 비우거나 이미 있는 이름이면 저장하지 않습니다.",
        )
        st.text_input(
            "저장한 사람 (선택)",
            key=_BASELINE_SAVED_BY_KEY,
            persist_state="session",
            max_chars=BASELINE_SAVED_BY_MAX_LENGTH,
            placeholder="예: 홍길동 / 제조기술",
        )
        # 단추는 잠그지 않는다 — 누른 회차에 콜백이 판정해 알린다(AGENTS 9장).
        st.form_submit_button(
            "기준선 저장",
            help=BASELINE_SAVE_HELP,
            icon=":material/bookmark_add:",
            width="stretch",
            on_click=_save_baseline,
            args=(save, name_key, generation),
        )


def _render_delete(database_path: str, selected: ShorteningBaselineSummary) -> None:
    # 기준선 이름은 사람이 적은 글이다 — 캡션·결과 알림 원문은 마크다운이라 글자 그대로 막는다.
    st.caption(
        f"{quoted(selected.name)} 기준선을 지웁니다. 모든 사용자의 목록에서 사라지고 되돌릴 수 "
        "없습니다."
    )
    # 확인 칸은 기준선마다 다르다 — 한 기준선에서 체크해 둔 채 다른 기준선을 고르면 한 번에 지워지지
    # 않게. `persist_state` 를 주지 않는다(AGENTS 9장 — 확인용 체크박스).
    confirm_key = _confirm_key(selected.baseline_id)
    st.checkbox("정말 지웁니다", key=confirm_key)
    st.button(
        "기준선 지우기",
        icon=":material/delete:",
        key=_BASELINE_DELETE_KEY,
        on_click=_delete_baseline,
        args=(database_path, selected.baseline_id, selected.name),
    )


def _generation() -> int:
    return generation(_BASELINE_FORM_GENERATION_KEY)


def _name_key() -> str:
    return widget_key(_BASELINE_NAME_KEY, _BASELINE_FORM_GENERATION_KEY)


def _form_key() -> str:
    return widget_key(_BASELINE_FORM_KEY, _BASELINE_FORM_GENERATION_KEY)


def _popover_key() -> str:
    """팝오버 key — 첫 세대도 꼬리를 단다(`…_popover__g0`)."""
    return widget_key(_BASELINE_POPOVER_KEY, _BASELINE_FORM_GENERATION_KEY, bare_zero=False)


def _confirm_key(baseline_id: str) -> str:
    return f"{_BASELINE_DELETE_CONFIRM_KEY}__{baseline_id}"


def _notice(kind: FlashKind, message: str) -> None:
    """결과 알림을 담는다 — 아직 그리지 않은 알림을 덮지 않게 빈 칸부터 쓴다(셋이 다 차면 마지막
    칸을 바꾼다). 거절 · 실패는 알림창 · Alarm 으로만 낸다(`render_baseline_notice`)."""
    key = next((key for key in _NOTICE_KEYS if pending_flash(key) is None), _NOTICE_KEYS[-1])
    queue_flash(key, message, kind=kind, popup_only=kind != "success")


def consume_baseline_write() -> bool:
    """저장·지우기 콜백이 남긴 「기준선을 썼다」 표지를 거둔다. 있었으면 True.

    단추는 필요 단축 일정 머리·본문 프래그먼트 안에 있어 누르면 그 프래그먼트만 다시 돈다. 쓰기
    뒤에는 앱 전체를 다시 돌린다 — 콜백은 표지만 남기고, 프래그먼트가 표지를 보면
    `st.rerun(scope="app")` 을 부른다. 앱 전체 회차는 탭 함수가 먼저 거둬 다시 돌지 않는다.
    """
    return bool(st.session_state.pop(_BASELINE_WRITTEN_KEY, False))


@on_press
def _save_baseline(save: BaselineSaveContext, name_key: str, generation: int) -> None:
    """「기준선 저장」 콜백. 위젯보다 먼저 돌아 새 기준선이 그 회차의 「진척 비교」 목록에 바로
    선다.

    얼리는 계획은 단추를 그린 회차의 것 — 사용자가 보던 화면이다. 이름이 비었거나 겹치면 쓰지 않고
    알린다(이름 칸은 그대로 남아 고쳐 다시 누른다).

    `generation` 은 단추를 그린 회차의 폼 세대다. 지금 세대와 다르면 이미 저장에 쓰인 폼의
    제출이 한 번 더 들어온 것(빠른 두 번 누름)이라 쓰지도 알리지도 않는다 — 알리면 앞 저장의
    성공 알림을 「같은 이름」 거절로 덮는다. 그 거름과 겹쳐 온 같은 세대·같은 입력의 두 누름은
    `write_once_value` 가 한다(얼리기·이름 검사도 그 안이라 지나간 누름은 거절도 알리지 않는다).
    """
    if save.refusal is not None:
        # 거절할 계획이면 폼을 그리지 않는다 — 이 누름은 늘 지금 세대의 것이다.
        _notice("warning", save.refusal)
        return
    name = st.session_state.get(name_key)
    provenance = replace(
        save.provenance, saved_by=normalize_saved_by(st.session_state.get(_BASELINE_SAVED_BY_KEY))
    )
    # 같은 이름·출처·계획의 누름만 한 저장이다 — 끊긴 쓰기 뒤 이름이나 계획을 바꿔 누른 저장은 새로
    # 쓴다(`write_once_value`).
    fingerprint = (
        name,
        provenance,
        save.plan.months,
        save.plan.today,
        save.plan.processes,
        tuple(sorted(save.plan.cutoff_days.items())),
    )
    try:
        repository = get_equipment_repository(save.database_path)
        written = write_once_value(
            _BASELINE_FORM_GENERATION_KEY,
            generation,
            lambda: repository.save_shortening_baseline(
                freeze_plan(save.plan, name=name, provenance=provenance)
            ),
            fingerprint=fingerprint,
        )
    except BOOTSTRAP_ERRORS as exc:
        message = f"기준선을 저장하지 않았습니다 — {_save_error_message(exc)}"
        if isinstance(exc, BaselineNameTakenError | BaselineNameInvalidError):
            # 이름 칸이 까닭이다 — 그 칸이 든 팝오버 폼 위에 그리고 알림창 · Alarm 에도 낸다.
            queue_flash(_NAME_REFUSAL_KEY, message, kind="error")
        else:
            _notice("warning", message)
        return
    if written is None:
        return
    clear_shortening_baseline_cache()
    st.session_state[_BASELINE_WRITTEN_KEY] = True
    summary = written.value
    _notice(
        "success",
        (
            "기준선을 저장했습니다."
            if summary is None
            else f"기준선을 저장했습니다 — {quoted(summary.name)}."
        )
        + " 「진척 비교」에서 고르면 지금 결과와 견줍니다.",
    )
    bump(_BASELINE_FORM_GENERATION_KEY)
    written.release()


def _save_error_message(exc: BaseException) -> str:
    """「기준선 저장」 거절 글. 같은 이름 거절(`BaselineNameTakenError`)은 적은 이름을 싣는데,
    결과 알림 원문은 마크다운이라 그 이름을 `literal_markdown` 으로 막아 같은 문장을 다시 짓는다 —
    `bootstrap_error_message` 는 물결표만 막아 「R6B *중요* 안」 의 별표가 기울임,
    `[안내](http://…)` 가 링크가 됐다(2026-10-27 E2E). 나머지는 `bootstrap_error_message` 다."""
    if isinstance(exc, BaselineNameTakenError):
        return baseline_name_taken_message(literal_markdown(exc.name))
    return bootstrap_error_message(exc)


@on_press
def _delete_baseline(database_path: str, baseline_id: str, name: str) -> None:
    """「기준선 지우기」 콜백. 확인 칸을 체크하지 않았으면 지우지 않는다. 지우면 비교를 끈다.

    이 세션이 이미 지우기를 끝낸 기준선의 누름이 한 번 더 들어오면(빠른 두 번 누름 — 옛 화면의
    단추도 콜백에 닿는다) 쓰지도 알리지도 않는다. 알리면 앞 지우기의 성공 알림에 「이미 지워진
    기준선」이 섞인다. 끝낸 기준선 id 는 위젯이 아닌 세션 값에 적는다 — 옛 화면이 함께 보내는
    위젯 값(비교 칸·확인 칸)과 섞이지 않는다.
    """
    if st.session_state.get(_BASELINE_DELETE_HANDLED_KEY) == baseline_id:
        return
    if not st.session_state.get(_confirm_key(baseline_id)):
        _notice("warning", "「정말 지웁니다」를 체크한 뒤 지우세요.")
        return
    try:
        deleted = get_equipment_repository(database_path).delete_shortening_baseline(baseline_id)
    except BOOTSTRAP_ERRORS as exc:
        _notice("warning", f"기준선을 지우지 못했습니다 — {bootstrap_error_message(exc)}")
        return
    # 이미 지워졌으면(다른 세션이 먼저 지웠다) 이 세션은 쓰지 않았다 — 목록 캐시만 비우고 비교를
    # 끈다. 「진척 비교」 상자는 조건 카드(앱 전체 회차)라 그 목록을 다시 세우도록 어느 갈래든 앱
    # 전체 회차 표지를 남긴다.
    st.session_state[_BASELINE_DELETE_HANDLED_KEY] = baseline_id
    clear_shortening_baseline_cache()
    st.session_state[SHORTENING_COMPARE_KEY] = NO_COMPARISON
    st.session_state[_BASELINE_WRITTEN_KEY] = True
    if not deleted:
        _notice("warning", f"이미 지워진 기준선입니다 — {quoted(name)}. 목록을 다시 읽었습니다.")
        return
    _notice("success", f"기준선을 지웠습니다 — {quoted(name)}.")


# ------------------------------------------------------------------ 데이터 고르기


def progress_view(
    rows: pd.DataFrame,
    *,
    ordered: Sequence[str],
    scope: Sequence[str],
    selected: bool,
    months: Sequence[int],
) -> ProgressView:
    """비교 화면의 카드 목록·요약과 카드가 함께 쓸 달 축.

    공정을 고르면 그 공정을 모두 카드로 세운다(두 시점 모두 단축할 호기가 없어도). 고르지 않으면
    지금 맞댄 공정 가운데 **어느 한 시점이라도** 단축할 호기가 있는 공정, 그 뒤에 기준선에만 있던
    공정(「지금 범위 밖」, 접어 둔다)이다. 요약은 지금 범위(`scope`)만 센다 — 범위 밖 공정은 견줄
    짝이 없다. 달 축은 지금 조회 달(`months`)을 세울 카드의 두 시점 날짜가 모두 들도록 넓힌다 —
    세우지 않는 공정의 날짜로는 넓히지 않는다.
    """
    present = set(rows.loc[rows["상태"].ne(PROGRESS_OUT_OF_SCOPE), "공정"])
    cards = (
        tuple(scope) if selected else tuple(process for process in ordered if process in present)
    )
    outside = (
        ()
        if selected
        else tuple(dict.fromkeys(rows.loc[rows["상태"].eq(PROGRESS_OUT_OF_SCOPE), "공정"]))
    )
    shown = rows.loc[rows["공정"].isin([*cards, *outside]), list(_LANE_DATE_COLUMNS)]
    return ProgressView(
        rows=rows,
        cards=cards,
        outside=tuple(str(process) for process in outside),
        summary=summarize_progress(rows, scope),
        axis_months=timeline_months_covering(
            months, (_day(value) for value in shown.to_numpy().ravel())
        ),
        renamed=rename_suspects(rows, scope),
    )


def progress_csv_file(
    key: simulation_cache.RequiredShorteningCacheKey,
    baseline: ShorteningBaseline,
    view: ProgressView,
    level: float,
    today: date,
) -> CsvFile:
    """「진척 비교 CSV」 — 고른 목표, 화면의 카드 차례(범위 밖 공정은 뒤). 파일 이름의 둘째 날짜는
    계획의 오늘(`today`)이다. 단추는 CSV 줄의 「내려받기 ▾」 메뉴가 그린다(호기별 CSV 셋 뒤)."""
    data = simulation_cache.get_shortening_progress_csv(
        key,
        baseline.summary.baseline_id,
        float(level),
        view.csv_processes,
        _rows=view.rows,
    )
    return CsvFile(
        data=data,
        file_name=edited_file_name(
            f"required_shortening_progress_{level_percent(level)}pct_"
            f"{baseline.summary.saved_at:%Y%m%d}_vs_{today:%Y%m%d}.csv"
        ),
        key=_PROGRESS_CSV_KEY,
        label="진척 비교 CSV",
    )


@dataclass(frozen=True)
class ScopeNote:
    """기준선과 견줌 주의(`scope_note`) — 표지 낱말들(「조회 달 다름」 · 「공정 n개 다름」 ·
    「필요 시점 지난 n대 뺌」 · 「이름 바꿈 의심 공정 n개」)과 그 풍선 글 조각들. 화면 캡션과
    「진척 보고」 진척 비교 · 이행 지연 머리 한 줄이 같은 글을 쓴다."""

    marks: tuple[str, ...]
    parts: tuple[str, ...]

    @property
    def caption(self) -> str:
        """화면 자리 — 표지만(이름 · 까닭은 풍선 `detail`)."""
        return f":material/info: {SCOPE_NOTE_TITLE} · " + " · ".join(self.marks)

    @property
    def detail(self) -> str:
        """화면 풍선 — 조각마다 한 줄(마크다운 줄바꿈)."""
        return "  \n".join(self.parts)

    @property
    def line(self) -> str:
        """엑셀 머리 한 칸 — 표지와 풍선 글을 한 줄로(아이콘 · 마크다운 없이)."""
        return " · ".join(self.marks) + " — " + " ".join(self.parts)


def scope_note(
    baseline: ShorteningBaseline,
    plan: ShorteningPlan,
    months: Sequence[int],
    labels: ProcessLabels,
    *,
    lapsed: int = 0,
    renamed: Sequence[str] = (),
) -> ScopeNote | None:
    """기준선과 지금의 조회 달·맞댄 공정이 다르거나, 필요 시점이 지난 호기(`lapsed` 대)가 있거나,
    `해소`·`신규 필요` 가 한 공정에 함께 있으면(`renamed` — 이름을 바꾼 호기일 수 있다) 그 표지와
    풍선 글. 셋 다 없으면 None.

    자리에는 표지(「조회 달 다름 · 필요 시점 지난 3대 뺌」 — 낱말과 수)만 두고, 이름 · 까닭은 그
    줄의 풍선이다(설계 규칙 UI-TXT-01 · UI-TXT-04)."""
    difference = scope_difference(
        baseline_months=(baseline.summary.start_month, baseline.summary.end_month),
        baseline_processes=baseline.processes,
        months=months,
        processes=plan.processes,
    )
    marks: list[str] = []
    parts = []
    if difference.differs:
        if difference.months_differ:
            marks.append("조회 달 다름")
        changed = len(difference.added) + len(difference.removed)
        if changed:
            marks.append(f"공정 {changed}개 다름")
        parts.append(_scope_text(difference, labels))
    if lapsed:
        marks.append(f"필요 시점 지난 {lapsed}대 뺌")
        parts.append(
            f"기준선의 그날 오늘({baseline.summary.plan_today:%Y-%m-%d}) 뒤로 오늘"
            f"({plan.today:%Y-%m-%d})이 지나, 필요 시점이 이미 지난 호기 {lapsed}대는 견주지 "
            "않습니다(지금 계획은 오늘보다 앞으로 당길 수 없어 줄어든 날수가 진척이 아닙니다)."
        )
    if renamed:
        marks.append(f"이름 바꿈 의심 공정 {len(renamed)}개")
        parts.append(
            f"「해소」와 「신규 필요」 호기가 함께 있는 공정 {_names(list(renamed), labels)} — "
            "기준선을 저장한 뒤 엑셀 · CSV 로 호기 이름을 바꿨다면 같은 설비가 옛 이름 「해소」·새 "
            "이름 「신규 필요」 두 줄로 갈려 보입니다(새 호기로 들어가 이을 근거가 없습니다 — "
            "Space · 설비 마스터에서 바꾼 이름은 한 줄로 잇습니다)."
        )
    if not parts:
        return None
    return ScopeNote(marks=tuple(marks), parts=tuple(parts))


def _scope_text(difference: ScopeDifference, labels: ProcessLabels) -> str:
    parts: list[str] = []
    if difference.months_differ:
        parts.append(
            f"조회 달이 기준선 {_span(difference.baseline_months)}, 지금 "
            f"{_span(difference.current_months)} 입니다"
        )
    if difference.added:
        parts.append("지금만 맞댄 공정 " + _names(difference.added, labels))
    if difference.removed:
        parts.append("기준선에만 있던 공정 " + _names(difference.removed, labels))
    return (
        " · ".join(parts)
        + " — 범위 차이로 생긴 변동이 섞여 있을 수 있습니다(끝 달의 부족이 새로 들거나 "
        "빠진다)."
    )


def _span(months: tuple[int, int]) -> str:
    return f"{month_label(months[0])}–{month_label(months[1])}"


def _names(processes: Sequence[str], labels: ProcessLabels, limit: int = 4) -> str:
    shown = ", ".join(labels.label(process) for process in processes[:limit])
    rest = len(processes) - limit
    return f"{len(processes)}개({shown}{f' 외 {rest}개' if rest > 0 else ''})"


# ------------------------------------------------------------------ 글자 모양


def _escape(text: object) -> str:
    return html.escape(str(text))


def _whole(value: object) -> int | None:
    number = pd.to_numeric(pd.Series([value], dtype="object"), errors="coerce").iloc[0]
    return None if pd.isna(number) else int(number)


def _day(value: object) -> date | None:
    return value if isinstance(value, date) else None


def _signed_days(days: int) -> str:
    return f"+{days}일" if days > 0 else f"−{abs(days)}일"


def _change_text(change: int) -> tuple[str, str]:
    """(글, 색) — 줄임은 `ACCENT`, 늘어남은 `DELTA_INCREASE`, 같으면 `TEXT_MUTED`."""
    if change < 0:
        return f"{-change}일 줄임", tokens.ACCENT
    if change > 0:
        return f"{change}일 늘어남", tokens.DELTA_INCREASE
    return "변동 없음", tokens.TEXT_MUTED


def progress_style() -> str:
    """진척 비교의 서식. `required_shortening_panel._style` 의 `shk-*` 위에 얹는다(실행마다
    만든다)."""
    display = tokens.FONT_FAMILY_DISPLAY
    return f"""
<style>
.shk-prog-summary {{display:flex;flex-wrap:wrap;gap:12px}}
.shk-prog-summary > .shk-kpi {{flex:1 1 220px;min-width:0}}
.shk-prog-summary > .shk-prog-total {{flex:2 1 400px;flex-direction:row;align-items:center;
  gap:18px;container:{_TOTAL_CONTAINER} / inline-size}}
.shk-prog-total-figure {{display:flex;flex-direction:column;gap:2px;flex:none}}
@container {_TOTAL_CONTAINER} (width < {_TOTAL_TARGET_WRAP_PX}px) {{
  .shk-prog-target {{display:block}}}}
.shk-prog-bars {{flex:1 1 140px;display:flex;flex-direction:column;gap:6px;min-width:120px}}
.shk-prog-bar-row {{display:flex;align-items:center;gap:8px;font-size:12px;
  color:{tokens.TEXT_MUTED};font-variant-numeric:tabular-nums}}
.shk-prog-bar-row.now {{color:{tokens.TEXT};font-weight:700}}
.shk-prog-bar-tag {{width:30px;flex:none}}
.shk-prog-bar-track {{flex:1;height:10px;position:relative}}
.shk-prog-bar {{position:absolute;left:0;top:0;bottom:0;border-radius:5px}}
.shk-prog-bar-value {{flex:none;min-width:48px;text-align:right}}
.shk-prog-change {{font-family:{display};font-weight:800;font-size:18px;white-space:nowrap}}
.shk-prog-line {{font-size:13px;color:{tokens.TEXT};line-height:1.6}}
.shk-prog-line b {{font-family:{display};font-weight:800;white-space:nowrap}}
.shk-prog-head-sum {{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;font-size:13px;
  color:{tokens.TEXT_MUTED};font-variant-numeric:tabular-nums}}
.shk-prog-head-sum b {{color:{tokens.TEXT};font-family:{display};font-weight:800}}
.shk-prog-delta {{font-weight:700}}
.shk-prog-unit {{display:grid;grid-template-columns:{_NAME_PX}px {_TAG_PX}px
  minmax({_TRACK_MIN_PX}px,1fr) {_RESULT_PX}px;align-items:center;column-gap:10px;
  background:{tokens.SURFACE_SUBTLE};border:1px solid {tokens.BORDER};border-radius:8px;
  padding:4px 10px}}
.shk-prog-unit.shk-unit-axis {{background:none;border:none;padding:0 10px}}
.shk-prog-label {{display:flex;flex-direction:column;gap:3px;min-width:0;position:sticky;left:0;
  z-index:1;background:{tokens.SURFACE_SUBTLE}}}
@container {UNITS_CONTAINER} (width < {_STICKY_MIN_PX}px) {{.shk-prog-label {{position:static}}}}
.shk-prog-meta {{display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:11px;
  color:{tokens.TEXT_MUTED};white-space:nowrap}}
.shk-prog-badge {{font-size:11px;font-weight:700;padding:0 7px;border-radius:999px;
  border:1px solid;line-height:16px;white-space:nowrap}}
.shk-prog-tags {{display:flex;flex-direction:column;gap:{_LANE_GAP_PX}px;font-size:11px;
  color:{tokens.TEXT_MUTED};text-align:right;line-height:{_LANE_PX}px}}
.shk-prog-tags .now {{color:{tokens.TEXT};font-weight:700}}
.shk-prog-tracks {{position:relative;display:flex;flex-direction:column;gap:{_LANE_GAP_PX}px}}
.shk-prog-lane {{position:relative;height:{_LANE_PX}px}}
.shk-prog-results {{display:flex;flex-direction:column;gap:{_LANE_GAP_PX}px;align-items:flex-end;
  font-size:12px;white-space:nowrap;font-variant-numeric:tabular-nums;line-height:{_LANE_PX}px}}
.shk-prog-results .past {{color:{tokens.TEXT_MUTED}}}
.shk-prog-results .now {{color:{tokens.TEXT}}}
.shk-prog-results b {{font-family:{display};font-weight:800}}
.shk-prog-out {{background:{tokens.SURFACE};border:1px dashed {tokens.BORDER_STRONG};
  border-radius:12px;color:{tokens.TEXT}}}
.shk-prog-out > summary {{cursor:pointer;padding:10px 18px;display:flex;align-items:baseline;
  gap:10px;flex-wrap:wrap;font-size:13px;color:{tokens.TEXT_MUTED}}}
.shk-prog-out > summary .shk-card-name {{font-size:16px;color:{tokens.TEXT}}}
</style>
"""


# ------------------------------------------------------------------ 요약


def progress_summary_markup(
    view: ProgressView,
    baseline: ShorteningBaseline,
    *,
    level: float,
    current_basis: str | None = None,
) -> str:
    """요약 세 칸 — 단축 필요일수 합계(과거 → 현재 막대 두 줄), 호기 변동, 기준선.

    합계 칸은 라벨 · 값 · 막대와 합계에서 뺀 몫 줄(필요 시점 지남 · 기준 바뀜 — 있을 때만)이다.
    라벨은 「단축 필요일수 합계 (목표 n%)」 — 고른 목표 확보율(`level`)을 값으로 싣는다. 두 줄
    카드에는 표가 없어 이 라벨이 진척 비교 본문의 목표 % 자리다(비교 안 함 화면 카드 표 머리
    「과부족 (목표 n%)」 와 같은 꼴 — 2026-11-20 사용자 답 「나」, 설계 규칙 UI-TXT-04). 괄호는
    `.shk-prog-target` 한 덩이라 칸이 좁으면 이름 아래 줄로 내려간다(`_TOTAL_CONTAINER`). 무엇의
    합인지(공정 범위 · 당긴 호기)는 칸에 적지 않고 Guide 「진척 비교」 의 요약 줄이 말한다(설계
    규칙 UI-TXT-01 · UI-TXT-02 — 비교 안 함 화면의 요약 카드와 같은 꼴).

    기준선 칸에 그 기준선의 현재 일정 기준을 적는다 — 진척 비교는 늘 그 기준의 지금 계획과
    견준다(2026-11-20 보드 답 Q14 (가)). 조건 카드 전환(`current_basis`)과 다르면 「이 기준으로
    견줌」 을 덧붙인다(설계 규칙 UI-DAT-11 — 전환과 견준 기준이 어긋나 보이지 않게)."""
    summary = view.summary
    top = max(summary.past_days, summary.current_days, 1)
    change, color = _change_text(summary.change)
    bars = "".join(
        f'<div class="shk-prog-bar-row{css}"><span class="shk-prog-bar-tag">{tag}</span>'
        '<span class="shk-prog-bar-track"><span class="shk-prog-bar" '
        f'style="width:{days / top * 100:.1f}%;background:{fill}"></span></span>'
        f'<span class="shk-prog-bar-value">{days:,}일</span></div>'
        for tag, css, days, fill in (
            ("과거", "", summary.past_days, tokens.TEXT_MUTED),
            ("현재", " now", summary.current_days, tokens.TEXT),
        )
    )
    # 필요 시점 지남 · 기준 바뀜 호기는 두 합계에서 뺀다 — 비교 안 함 화면의 합계와 맞춰 볼 수 있게
    # 그 몫을 적는다(설계 규칙 UI-DAT-07).
    notes = "".join(
        f'<span class="shk-kpi-note">{_escape(share)} {_WITHHELD_TAIL}</span>'
        for share in _withheld_shares(summary)
    )
    total = (
        '<div class="shk-kpi shk-prog-total">'
        '<div class="shk-prog-total-figure"><span class="shk-kpi-label">단축 필요일수 합계 '
        f'<span class="shk-prog-target">(목표 {level_percent(level)}%)</span></span>'
        f'<span class="shk-kpi-value">{summary.current_days:,}일</span>'
        f"{notes}</div>"
        f'<div class="shk-prog-bars">{bars}</div>'
        f'<span class="shk-prog-change" style="color:{color}">{_escape(change)}</span></div>'
    )
    counts = [
        _count("개선", summary.improved, tokens.ACCENT),
        _count("악화", summary.worsened, tokens.DELTA_INCREASE),
        _count("변동 없음", summary.unchanged, tokens.TEXT_MUTED),
        _count("신규", summary.new, tokens.DELTA_INCREASE),
        _count("해소", summary.resolved, tokens.ACCENT),
    ]
    if summary.kept_new:
        counts.append(_count("신규 유지", summary.kept_new, tokens.TEXT_MUTED))
    if summary.lapsed:
        counts.append(_count("필요 시점 지남", summary.lapsed, tokens.TEXT_MUTED))
    if summary.rebased:
        counts.append(_count("기준 바뀜", summary.rebased, tokens.TEXT_MUTED))
    units = (
        '<div class="shk-kpi"><span class="shk-kpi-label">호기 변동</span>'
        f'<span class="shk-prog-line">{" · ".join(counts)}</span>'
        '<span class="shk-kpi-label">신규 투자(추가N)</span>'
        f'<span class="shk-prog-line"><b>{summary.past_virtual}</b>대 → '
        f"<b>{summary.current_virtual}</b>대</span></div>"
    )
    head = baseline.summary
    source = [
        f"저장 {head.saved_at:%Y-%m-%d %H:%M}" + (f" · {head.saved_by}" if head.saved_by else "")
    ]
    source.append(
        f"그날 오늘 {head.plan_today:%Y-%m-%d} · 조회 {_span((head.start_month, head.end_month))}"
    )
    origin = []
    # 설비 쪽은 공통 대장 rN 과(0027 뒤 저장이면) 그때 공식 설비 시나리오 rN · 공식 vN 이다.
    scheduled = head.equipment_schedule_revision_no is not None
    if head.equipment_revision_no is not None:
        origin.append(f"설비 {'공통 ' if scheduled else ''}r{head.equipment_revision_no}")
    if scheduled:
        scenario = head.equipment_scenario_name or "설비 시나리오"
        release = (
            f" · 공식 v{head.equipment_release_no}" if head.equipment_release_no is not None else ""
        )
        origin.append(f"{scenario} r{head.equipment_schedule_revision_no}{release}")
    if head.scenario_name:
        revision = f" r{head.scenario_revision_no}" if head.scenario_revision_no is not None else ""
        origin.append(f"시나리오 {head.scenario_name}{revision}")
    if origin:
        source.append(" · ".join(origin))
    basis = head.schedule_basis
    source.append(
        f"현재 일정 기준 {basis}"
        + (
            f" — 이 기준으로 견줌(전환은 {current_basis})"
            if current_basis is not None and current_basis != basis
            else ""
        )
    )
    detail = "".join(f'<span class="shk-kpi-note">{_escape(line)}</span>' for line in source)
    reference = (
        '<div class="shk-kpi"><span class="shk-kpi-label">기준선</span>'
        f'<span class="shk-prog-line"><b>{_escape(head.name)}</b></span>{detail}</div>'
    )
    return (
        '<div class="shk-prog-summary" role="group" aria-label="진척 비교 요약">'
        f"{total}{units}{reference}</div>"
    )


def _count(label: str, value: int, color: str) -> str:
    style = f' style="color:{color}"' if value else ""
    return f"<b{style}>{_escape(label)} {value}</b>"


_WITHHELD_TAIL = "빼고 견줌"


def _withheld_shares(summary: ProgressSummary) -> list[str]:
    """합계에서 뺀 몫 — 「필요 시점 지난 n대(현재 n일)」 · 「기준 바뀜 n대(현재 n일)」(있는 것만, 이
    차례). 요약 합계 칸의 몫 줄과 공정 카드 머리 증감 풍선이 같은 글을 쓴다 — 같은 몫이 두 자리에서
    같은 말로 읽히게(설계 규칙 UI-CON-02 · UI-CON-03)."""
    shares = []
    if summary.lapsed:
        shares.append(f"필요 시점 지난 {summary.lapsed}대(현재 {summary.lapsed_current_days:,}일)")
    if summary.rebased:
        shares.append(f"기준 바뀜 {summary.rebased}대(현재 {summary.rebased_current_days:,}일)")
    return shares


def _withheld_help(summary: ProgressSummary) -> str | None:
    """공정 카드 머리 증감 풍선 — 그 공정 합계에서 뺀 몫을 한 줄로(「필요 시점 지난 1대(현재 5일) ·
    기준 바뀜 2대(현재 9일) 빼고 견줌」). 뺀 호기가 없으면 None — 풍선을 달지 않는다."""
    shares = _withheld_shares(summary)
    return f"{' · '.join(shares)} {_WITHHELD_TAIL}" if shares else None


# ------------------------------------------------------------------ 공정 카드


def progress_card_markup(
    process: str,
    display_name: str,
    cutoff_days: int | None,
    view: ProgressView,
    *,
    today: date,
    outside: bool = False,
    delayed: Collection[str] = (),
    managers: Mapping[str, str] | None = None,
    highlight: str | None = None,
) -> str:
    """공정 카드 하나 — 머리에 공정 합계 과거 → 현재와 증감, 호기마다 두 줄.

    머리 합계는 요약과 같은 셈이라 필요 시점 지남 · 기준 바뀜 호기를 뺀다 — 그런 호기가 있으면 증감
    글(「n일 줄임」 · 「변동 없음」 …)의 풍선이 그 공정의 몫을 요약 합계 칸 몫 줄과 같은 글로 말한다
    (「기준 바뀜 1대(현재 9일) 빼고 견줌」 — 없으면 풍선 없음).

    `outside` 면 기준선에만 있던 공정이다 — 「지금 범위 밖」 으로 접어 둔다(`<details>`). 제목은
    공정 표시명이고 다르면 풍선에 원본을 남긴다. 달 축은 화면의 모든 카드가 함께 쓰는
    `view.axis_months` 다.

    `delayed` 는 이행 지연 호기(기준선 목표 Qual 이 지났는데 마스터 Qual 미완료 —
    `shortening_watch.delayed_units`)다 — 그 호기 줄과 카드 머리에 「지연」 표지를 단다. `managers`
    는 호기 → 담당자(줄 옆 글과 풍선), `highlight` 는 강조 공정 배지 글(테두리를 강조색으로)이다.
    """
    rows = view.rows.loc[view.rows["공정"].eq(process)]
    summary = summarize_progress(rows)
    name = _escape(display_name)
    original = f' title="원본 공정명 {_escape(process)}"' if display_name != process else ""
    cutoff = (
        f'<span class="shk-card-cutoff">Cut-off {cutoff_days}일</span>'
        if cutoff_days is not None
        else ""
    )
    late = frozenset(str(unit) for unit in delayed)
    body = _units_markup(rows, view.axis_months, today=today, delayed=late, managers=managers)
    if outside:
        return (
            f'<details class="shk-prog-out" aria-label="진척 {name}"><summary>'
            f'<span class="shk-card-name"{original}>{name}</span>{cutoff}'
            f"<span>지금 범위 밖 · 기준선 단축 {summary.past_days:,}일 · 호기 {len(rows)}대 — "
            "지금 계획이 맞대지 않는 공정이라 견줄 짝이 없습니다</span></summary>"
            f"{body}</details>"
        )
    change, color = _change_text(summary.change)
    marks = ""
    if highlight is not None:
        marks += (
            f'<span class="shk-badge" style="background:{tokens.SURFACE_SUBTLE}">'
            f"{_escape(highlight)}</span>"
        )
    shown_late = late & {str(unit) for unit in rows["호기"]}
    if shown_late:
        marks += (
            f'<span class="shk-prog-badge" style="color:{tokens.DELTA_INCREASE};'
            f'border-color:{tokens.DELTA_INCREASE}">{_DELAYED} {len(shown_late)}대</span>'
        )
    # 머리 합계는 요약과 같은 셈이라 필요 시점 지남 · 기준 바뀜 호기를 뺀다 — 그 몫은 화면 글을
    # 늘리지 않고 증감 풍선에 적는다(2026-11-21 확인 보드 q-blank-head b — 그런 호기만 있는 공정의
    # 「변동 없음」 도 같은 풍선, 설계 규칙 UI-DAT-07 · UI-CON-03).
    withheld = _withheld_help(summary)
    delta_help = f' title="{_escape(withheld)}"' if withheld is not None else ""
    head_sum = (
        f'<span class="shk-prog-head-sum">{marks}과거 {summary.past_days:,}일 → '
        f"<b>현재 {summary.current_days:,}일</b>"
        f'<span class="shk-prog-delta" style="color:{color}"{delta_help}>{_escape(change)}</span>'
        "</span>"
    )
    focus = (
        f' data-highlight="{_escape(highlight)}" style="border:2px solid {tokens.ACCENT}"'
        if highlight is not None
        else ""
    )
    return (
        f'<section class="shk-card shk-prog" aria-label="진척 {name}"{focus}>'
        '<div class="shk-card-head"><div>'
        f'<span class="shk-card-name"{original}>{name}</span>{cutoff}</div>{head_sum}</div>'
        f"{body}</section>"
    )


def _units_markup(
    rows: pd.DataFrame,
    months: Sequence[int],
    *,
    today: date,
    delayed: frozenset[str] = frozenset(),
    managers: Mapping[str, str] | None = None,
) -> str:
    # 두 줄 표지(◀ ── ○ · ◀ ━━ ● · ◌)의 뜻은 줄 위 범례 글로 두지 않고 Guide 「진척 비교」 의 카드
    # 줄이 말한다(설계 규칙 UI-TXT-01 · UI-TXT-02 — 비교 안 함 화면의 공정 카드와 같은 꼴). 날짜는
    # 줄 풍선이다.
    if rows.empty or not months:
        return (
            '<div class="shk-units"><div class="shk-empty">'
            "두 시점 모두 이 목표에서 단축할 호기가 없습니다.</div></div>"
        )
    axis = timeline_axis(months)
    lines = timeline_grid_lines(months, axis)
    today_mark = (
        f'<span class="shk-today" title="오늘" '
        f'style="left:{timeline_position(today, axis):.3f}%"></span>'
        if axis[0] <= today < axis[1]
        else ""
    )
    step = max(1, -(-len(months) // _MAX_AXIS_LABELS))
    labels = "".join(
        f'<span style="position:absolute;left:'
        f'{timeline_position(date(m // 100, m % 100, 1), axis):.3f}%;padding-left:3px">'
        f"{month_label(m)}</span>"
        for m in months[::step]
    )
    head = (
        '<div class="shk-prog-unit shk-unit-axis" aria-hidden="true"><span></span><span></span>'
        f'<div class="shk-axis">{labels}</div><span></span></div>'
    )
    units = "".join(
        _unit_markup(
            {str(key): value for key, value in record.items()},
            axis,
            lines + today_mark,
            today,
            late=str(record["호기"]) in delayed,
            manager=(managers or {}).get(str(record["호기"])),
        )
        for record in rows.to_dict("records")
    )
    width = _NAME_PX + _TAG_PX + _TRACK_MIN_PX + _RESULT_PX + 70
    return (
        f'<div class="shk-units"><div class="shk-scroll"><div style="min-width:{width}px;'
        f'display:flex;flex-direction:column;gap:4px">{head}{units}</div></div></div>'
    )


def _badge(row: dict[str, object], virtual: bool) -> tuple[str, str]:
    """(배지 글, 색)."""
    status = row["상태"]
    delta = _whole(row["단축일수 증감"]) or 0
    if status == PROGRESS_IMPROVED:
        return f"{abs(delta)}일 줄임", tokens.ACCENT
    if status == PROGRESS_WORSENED:
        return f"{delta}일 늘어남", tokens.DELTA_INCREASE
    if status == PROGRESS_NEW:
        return "신규 필요", tokens.DELTA_INCREASE
    if status == PROGRESS_RESOLVED:
        return ("해소 · 신규 불필요" if virtual else "해소"), tokens.ACCENT
    if status == PROGRESS_KEPT_NEW:
        return "신규 유지", tokens.TEXT_MUTED
    if status == PROGRESS_OUT_OF_SCOPE:
        return "지금 범위 밖", tokens.TEXT_MUTED
    if status == PROGRESS_LAPSED:
        return "필요 시점 지남", tokens.TEXT_MUTED
    if status == PROGRESS_REBASED:
        return "기준 바뀜", tokens.TEXT_MUTED
    assert status == PROGRESS_UNCHANGED, status
    return "변동 없음", tokens.TEXT_MUTED


def _movement(row: dict[str, object]) -> str:
    """「필요 +18일 · 확보 −13일」 — 움직인 시점만. 둘 다 그대로면 빈 글."""
    parts = []
    for label, column in (("필요", "필요 시점 이동(일)"), ("확보", "확보 시점 이동(일)")):
        days = _whole(row[column])
        if days:
            parts.append(f"{label} {_signed_days(days)}")
    return " · ".join(parts)


def _unit_markup(
    row: dict[str, object],
    axis: tuple[date, date],
    lines: str,
    today: date,
    *,
    late: bool = False,
    manager: str | None = None,
) -> str:
    """호기 하나의 두 줄. `late` 면 「지연」 표지(이행 지연), `manager` 는 설비 마스터 담당자다."""
    virtual = row["구분"] == KIND_NEW
    status = row["상태"]
    badge, badge_color = _badge(row, virtual)
    movement = _movement(row)
    modules = _whole(row["모듈 수"]) or 1
    past_need, past_secure = _day(row["과거 필요 시점"]), _day(row["과거 확보 시점"])
    now_need, now_secure = _day(row["현재 필요 시점"]), _day(row["현재 확보 시점"])
    past_days, now_days = _whole(row["과거 단축일수"]), _whole(row["현재 단축일수"])
    now_color = (
        tokens.DELTA_INCREASE
        if status in (PROGRESS_WORSENED, PROGRESS_NEW)
        else tokens.TEXT
        if status == PROGRESS_REBASED
        else tokens.ACCENT
    )
    past_lane = _lane(past_need, past_secure, axis, virtual=virtual, past=True, color="")
    now_lane = _lane(now_need, now_secure, axis, virtual=virtual, past=False, color=now_color)
    if now_need is None:
        gone = (
            "범위 밖"
            if status == PROGRESS_OUT_OF_SCOPE
            else "신규 불필요"
            if virtual
            else "단축 불필요"
        )
        now_text = f'<span style="color:{badge_color}">{gone}</span>'
    else:
        now_text = _lane_text(now_need, now_secure, now_days, virtual=virtual, today=today)
    past_text = (
        "—"
        if past_need is None
        else _lane_text(past_need, past_secure, past_days, virtual=virtual, today=today)
    )
    name = str(row["호기"])
    details = [name, f"상태 {badge}"]
    for tag, need, secure, days in (
        ("과거", past_need, past_secure, past_days),
        ("현재", now_need, now_secure, now_days),
    ):
        details.append(f"{tag} " + _detail(need, secure, days, virtual=virtual))
    if movement:
        details.append(movement)
    if modules > 1:
        details.append(f"모듈 {modules}")
    if late:
        details.append(
            f"{_DELAYED} — 기준선 목표 Qual 이 지났는데 설비 마스터 Qual실적이 비었거나 "
            "Qual상태가 완료가 아님"
        )
    if manager:
        details.append(f"담당자 {manager}")
    meta = (
        f'<span class="shk-prog-badge" style="color:{badge_color};border-color:{badge_color}">'
        f"{_escape(badge)}</span>"
        + (
            f'<span class="shk-prog-badge" style="color:{tokens.DELTA_INCREASE};'
            f'border-color:{tokens.DELTA_INCREASE}">{_DELAYED}</span>'
            if late
            else ""
        )
        + (f"<span>{_escape(movement)}</span>" if movement else "")
        + (f"<span>담당 {_escape(manager)}</span>" if manager else "")
    )
    return (
        f'<div class="shk-prog-unit" title="{_escape(" · ".join(details))}">'
        f'<div class="shk-prog-label">{unit_name(_escape(name))}'
        f'<span class="shk-prog-meta">{meta}</span></div>'
        '<div class="shk-prog-tags"><span>과거</span><span class="now">현재</span></div>'
        f'<div class="shk-prog-tracks">{lines}'
        f'<div class="shk-prog-lane">{past_lane}</div>'
        f'<div class="shk-prog-lane">{now_lane}</div></div>'
        f'<div class="shk-prog-results"><span class="past">{past_text}</span>'
        f'<span class="now">{now_text}</span></div></div>'
    )


def _detail(need: date | None, secure: date | None, days: int | None, *, virtual: bool) -> str:
    if need is None:
        return "없음"
    if virtual:
        return f"신규 필요 Qual {need:%Y-%m-%d}"
    if secure is None:
        return f"{_SPARE} — 현재 일정 없음 · 필요 Qual {need:%Y-%m-%d}"
    return f"기존 Qual {secure:%Y-%m-%d} → 목표 Qual {need:%Y-%m-%d} · −{days or 0}일"


def _lane_text(
    need: date, secure: date | None, days: int | None, *, virtual: bool, today: date
) -> str:
    """줄 오른쪽 글 — 「기존 MM.DD → 필요 MM.DD −N일」, 가상 호기는 「필요 MM.DD 신규」, Static
    기준의 남는 호기(확보 시점 없이 당긴 호기)는 「필요 MM.DD 남는 호기」."""
    if virtual:
        return f"필요 {month_day(need, today=today)} <b>신규</b>"
    if secure is None:
        return f"필요 {month_day(need, today=today)} <b>{_SPARE}</b>"
    return (
        f"{month_day(secure, today=today)} → {month_day(need, today=today)} <b>−{days or 0}일</b>"
    )


def _lane(
    need: date | None,
    secure: date | None,
    axis: tuple[date, date],
    *,
    virtual: bool,
    past: bool,
    color: str,
) -> str:
    """한 줄의 표지. 과거는 회색 가는 선·빈 원, 현재는 굵은 선·찬 원이다. 가상 호기는 ◌ 하나."""
    if need is None:
        return ""
    center = _LANE_CENTER_PX
    left = timeline_position(need, axis)
    muted = tokens.TEXT_MUTED
    if virtual or secure is None:
        border, fill = (muted, tokens.SURFACE) if past else (tokens.TEXT, tokens.STATUS_SHORTAGE)
        return (
            f'<span style="position:absolute;top:{center - 7:g}px;left:calc({left:.3f}% - 7px);'
            f"width:14px;height:14px;border-radius:50%;border:2px dashed {border};"
            f'background:{fill};box-sizing:border-box"></span>'
        )
    right = timeline_position(secure, axis)
    stroke = muted if past else color
    thickness = 2 if past else 3
    dot = (
        f"width:10px;height:10px;top:{center - 5:g}px;left:calc({right:.3f}% - 5px);"
        f"border:2px solid {muted};background:{tokens.SURFACE_SUBTLE}"
        if past
        else f"width:12px;height:12px;top:{center - 6:g}px;left:calc({right:.3f}% - 6px);"
        f"border:2px solid {tokens.SURFACE_SUBTLE};background:{stroke}"
    )
    return (
        f'<span style="position:absolute;top:{center - thickness / 2:g}px;height:{thickness}px;'
        f"border-radius:2px;background:{stroke};left:{left:.3f}%;"
        f'width:{max(right - left, 0):.3f}%"></span>'
        f'<span style="position:absolute;top:{center - 5:g}px;left:calc({left:.3f}% - 2px);'
        "width:0;height:0;border-top:5px solid transparent;border-bottom:5px solid transparent;"
        f'border-right:8px solid {stroke}"></span>'
        f'<span style="position:absolute;border-radius:50%;box-sizing:border-box;{dot}"></span>'
    )
