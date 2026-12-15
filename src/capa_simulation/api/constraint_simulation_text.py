# Purpose: 제약 시뮬레이션 조건 카드의 고정 글(라벨 · 풍선 · 표지)을 새 서버 쪽 한 곳에 둔다.

"""제약 시뮬레이션 조건 카드 글 — 지금 화면 파일(`app_pages/constraint_simulation.py`)의 글 그대로.

화면 파일은 import 하면 화면을 그리므로 글을 여기에 옮겨 둔다. 두 벌이 갈리지 않게
`tests/test_web_constraint_simulation.py` 가 화면 파일의 상수 · 글과 이 모듈을 견준다(AST). 모드
전환 글(`MODE_LABELS` · 「ⓘ」 풍선)은 컴포넌트 모듈에서 그대로 받는다.
"""

from __future__ import annotations

from typing import Any, Final

CARD_LABEL: Final = "제약 시뮬레이션 조건"
NO_PRODUCT_MARK: Final = "제품 · 읽지 못함"
PERIOD_MOVED: Final = "조회기간이 바뀌어 제약 기간을 보이는 달로 옮겼습니다."
# 기본값을 떠난 칸 이름 곁 ↺ 풍선(개편 grid-31 · default-reset (가) — 「제약 영향」 조건 칸에만).
# 새 서버 전용 글(지금 화면 파일에 없는 표지)이라 화면 파일과 견주지 않는다.
RESET_HELP: Final = "기본값으로"

HELD_LABEL: Final = "보유 제약 호기"
HELD_HELP: Final = (
    "이미 제약 제품을 돌릴 수 있게 개조·Qual 된 호기를 이 공정의 세션 설비 시나리오 호기에서 "
    "고릅니다(찾기 됨 — 세션에만 두고 저장하지 않습니다). 보유 = 그 달 W/D 첫날에 있는 "
    "고른 호기의 환산 합 — 기여 시작 전 호기는 아직 없고, 정지·반출/이설되는 날부터 뺍니다"
    "(이미 쓴 몫은 풀지 않습니다). 제약 몫이 늘 때 그날 붙일 수 있는 신규 설비 다음으로 써 "
    "그만큼 개조하지 않고, 남은 보유만으로 제약 기간 끝까지 남은 증가가 덮이면 그 증가부터 "
    "신규를 붙이지 않습니다. 쓰지 "
    "않는 동안과 기간 밖에는 기존 제품에 씁니다. 고른 호기는 신규 후보에서 빠집니다(두 번 "
    "세지 않습니다). 설비 시나리오나 조회기간을 바꿔 목록에서 사라진 호기는 빼고 알립니다."
)
HELD_IDLE_PLACEHOLDER: Final = "고를 호기 없음"
HELD_IDLE_HELP: Final = "설비 일정이 서는 공정에서 고릅니다."
OWNED_LABEL: Final = "목록에 없는 보유 제약 설비 (환산 대수)"
OWNED_HELP: Final = (
    "위 「보유 제약 호기」 목록에 없는 보유(기존보유처럼 설비 마스터 호기가 아닌 대수)를 "
    "적습니다 — 환산 대수, 기간 내내 같습니다. 고른 호기에 더해 보유로 셉니다. 목록에 있는 "
    "호기는 여기 적지 말고 위에서 고르세요(신규 후보와 두 번 셉니다)."
)
NEW_UNITS_HELP: Final = (
    "기여 시작(Qual 다음 날)이 기준일 이후인 신규 호기(공정 Capa 상세 ④ 와 같은 날짜)는 셋업 때 "
    "제약 제품으로 Qual 할 수 있다고 봅니다. 기여 시작에서 개조 기간 안에 제약 몫이 늘어나는 달"
    "(그 달 W/D 첫날)이 있으면 개조 없이 그 몫에 붙이고, 그 달까지는 기존 제품이 못 쓰는 "
    "「신규 대기」 로 뺍니다(개조보다 짧습니다). 개조 기간 안에 늘어날 몫이 없으면 기존 제품에 "
    "쓰여 그 뒤로는 일반 설비와 같습니다(제약에 쓰려면 개조). 제약 기간 전에 들어온 신규도 "
    "같습니다. 묶음(모듈) 설비는 첫 모듈 날짜로 보고 모듈마다 제 날짜부터 붙입니다 — 증가 날까지 "
    "오지 않은 모듈은 그 증가에 붙지 않습니다. 남은 보유 제약 설비만으로 제약 기간 끝까지 남은 "
    "증가가 덮이면 그 증가부터 신규는 붙이지 않습니다(기존 제품 몫)."
)
NEW_SINCE_LABEL: Final = "신규 기준일"
NEW_SINCE_HELP: Final = (
    "기여 시작이 이날 이후(그날 포함)인 호기를 신규로 봅니다. 처음 값은 오늘입니다."
)
PROPORTIONAL_LABEL: Final = "비중 배분 비교"
PROPORTIONAL_HELP: Final = (
    "개조 없이 가용을 소요 비중대로 나눴을 때의 기존 제품 확보율을 함께 둡니다."
)

PRODUCT_HELP: Final = "제품정보 — 그 제품정보의 모든 양산구분(양산·ER) 소요가 듭니다."
TARGET_HELP: Final = (
    "제약 제품에 먼저 떼어 줄 몫 — 필요 대수 = 올림(제약 제품 소요 × 이 값). 정수 % 이고 "
    "소수를 치면 사사오입합니다(109.5 → 110)."
)
GENERAL_HELP: Final = (
    "기존 제품 판정 기준(정수 % — 소수를 치면 사사오입합니다, 109.5 → 110). "
    "「HOME 기준」 은 HOME 설정 → 판정 기준 탭의 공용 판정 기준(기본 + 월별 예외)을 달마다 "
    "씁니다. 판정은 확보율을 사사오입한 정수 % 로 견줍니다 — 110% 면 109.5% 도 "
    "확보입니다."
)
MODIFY_HELP: Final = (
    "켜면 제약 제품에 떼어 줄 대수만큼 그 달 W/D 첫날 앞 개조 기간 동안 비가동이 잡힙니다."
)


def new_since_help(*, modify: bool, new_units_on: bool) -> str:
    """「신규 기준일」 풍선 — 잠긴 동안은 왜 잠겼는지를 먼저 말한다(설계 규칙 UI-INP-07)."""
    if not modify:
        return f"「개조 필요」 를 켜면 씁니다. {NEW_SINCE_HELP}"
    if not new_units_on:
        return f"「신규 설비는 개조 없이」 를 켜면 씁니다. {NEW_SINCE_HELP}"
    return NEW_SINCE_HELP


def mode_field() -> dict[str, Any]:
    """모드 전환 「제약 영향 | 개조 일정」 — 글은 컴포넌트 · 상태 모듈 그대로(부를 때 들인다)."""
    from capa_simulation.components.modification_schedule_view import MODE_SWITCH_HELP
    from capa_simulation.modification_schedule_state import MODE_LABELS, MODES

    return {
        "label": "시뮬레이션 모드",
        "options": [{"value": mode, "text": MODE_LABELS[mode]} for mode in MODES],
        "help": MODE_SWITCH_HELP,
    }


PRODUCT_FIELD: Final = {"label": "제약 제품", "help": PRODUCT_HELP}
PERIOD_FIELDS: Final = {"start_label": "제약 시작", "end_label": "제약 끝"}
# 시작 · 끝 달을 한 벌로 고르는 값 칸의 이름과 고를 달이 없어 잠긴 까닭(새 화면만 — 지금 앱은 상자
# 둘이라 화면 파일과 견주지 않는다).
PERIOD_MONTHS: Final = {
    "label": "제약 기간",
    "locked_help": "조회기간에 계산할 달이 없습니다.",
}
TARGET_FIELD: Final = {
    "label": "제약 확보율",
    "input_label": "제약 확보율 직접 입력",
    "unit": "%",
    "step": 1,
    "help": TARGET_HELP,
    "tone": "warning",
    "none_label": None,
}
GENERAL_FIELD: Final = {
    "label": "기준 확보율",
    "input_label": "기준 확보율 직접 입력",
    "unit": "%",
    "step": 1,
    "help": GENERAL_HELP,
    "tone": "accent",
    "none_label": "HOME 기준",
}
MODIFY_FIELD: Final = {"label": "개조 필요", "help": MODIFY_HELP}
MOD_DAYS_FIELD: Final = {
    "label": "개조 기간",
    "input_label": "개조 기간 직접 입력",
    "unit": "일",
    "step": 1,
    "help": None,
    "tone": "accent",
    "none_label": None,
}
NEW_UNITS_FIELD: Final = {"label": "신규 설비는 개조 없이", "help": NEW_UNITS_HELP}
PROPORTIONAL_FIELD: Final = {"label": PROPORTIONAL_LABEL, "help": PROPORTIONAL_HELP}


def locked_arrival_short(label: str) -> str:
    """CS-03 짧은 글 — 지금 화면 파일(`app_pages/constraint_simulation.py` report_locked_arrival)의
    글 그대로
    (화면 파일은 import 하면 화면을 그려 글을 옮겨 적고 시험이 견준다)."""
    return f"설비는 세션의 「{label}」 기준 — 공정 Capa 상세는 공식 고정"


def locked_arrival_full(label: str) -> str:
    """CS-03 전문 — 지금 화면 파일의 글 그대로."""
    return (
        f"설비는 세션의 「{label}」 기준입니다 — 공정 Capa 상세는 HOME 칸에서 열어 설비가 "
        "공식 고정이었습니다. 이 화면은 늘 사이드바 설비 시나리오로 계산합니다."
    )
