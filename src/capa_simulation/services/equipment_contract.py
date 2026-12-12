# Purpose: 설비 운영 입력 세 종류의 컬럼 계약과 허용값 목록을 정의한다.

"""설비 운영 입력 세 종류의 컬럼 계약과 허용값 목록을 정의한다."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

import pandas as pd

BASELINE_COLUMNS = ("공정", "분류", "기존보유대수", "비고")

# 기존 보유대수의 자연키. 집계는 `공정` 하나로 합산하지만 한 공정에 분류가 여럿일 수 있어
# 중복 판정과 Import 병합은 두 컬럼 조합으로 한다.
BASELINE_KEY_COLUMNS = ("공정", "분류")

EQUIPMENT_COLUMNS = (
    "Area Code",
    "공정대분류",
    "공정소분류",
    "Maker",
    "Model",
    "설비명",
    "공정구분",
    "투자Capa",
    "투자구분",
    "사용기준",
    "동",
    "층",
    "담당자",
    "X좌표",
    "Y좌표",
    "Xsize",
    "Ysize",
    "제진대일정",
    "물류일정",
    "반입일정",
    "반입실적",
    "반입상태",
    "Qual일정",
    "Qual실적",
    "Qual상태",
    "정지일정",
    "반출/이설일정",
    "시나리오 메모",
    "반입/Qual 이력",
    "호기이력",
    "설비이력",
    "보관유무",
    "기존설비여부",
    "레이아웃표시",
    "환산비",
    "Main 설비",
    "메모1",
    "메모2",
    "메모3",
)

# 설비 한 대(모듈 행이면 모듈 하나)를 가리키는 식별 컬럼. 설비 마스터의 자연키이고 비가동
# 일정이 같은 이름으로 설비를 가리킨다.
EQUIPMENT_ID_COLUMN = "설비명"

EQUIPMENT_KEY_COLUMNS = (EQUIPMENT_ID_COLUMN,)

DOWNTIME_COLUMNS = (EQUIPMENT_ID_COLUMN, "비가동유형", "시작일", "종료일", "상세사유", "비고")

DOWNTIME_KEY_COLUMNS = (EQUIPMENT_ID_COLUMN, "비가동유형", "시작일")

# 반입일정이 설비가 들어오는 날이다. 단계 이름(「입고 예정」·SCHEDULE_STAGES 의 「입고」)은
# 컬럼 이름과 따로 움직이며 바꾸지 않는다.
ARRIVAL_DATE_COLUMN = "반입일정"

QUAL_DATE_COLUMN = "Qual일정"

# Main·MI·부대 가운데 하나를 적는 글자 칸(옛 이름 「구분」·「분류1」). 계산에 쓰지 않는다 —
# 시뮬레이션의 `Area_Name`(Main·MI)과 같은 어휘이지만 「부대」가 더 있어 `normalize_area_name`
# 에 넣지 않는다. 세 값은 대소문자·앞뒤 공백을 맞춰 저장하고(`normalize_area_code`), 그 밖의
# 값은 막지 않고 경고만 한다 — 설비 마스터 표의 칸 경고 표지(`equipment_validation` 규칙 표의
# `area_code_unknown`, 막지 않음).
AREA_CODE_COLUMN = "Area Code"

AREA_CODES = ("Main", "MI", "부대")

# 설비가 멈추는 날(옛 이름 「반출일정」). 이날부터 보유·가용에서 빠진다 — 집계 이탈일은
# min(정지일정, 반출/이설일정)이다. 반출/이설일정이 없으면 이날 도면에서도 빠지고, 있으면 도면에는
# 반출/이설일정 전날까지 남는다(`equipment_availability` 의 `레이아웃반영여부`).
STOP_DATE_COLUMN = "정지일정"

# 자리를 비우는 날(옛 이름 「이설일정」). 도면 이탈일이다. 반출과 이설을 한 컬럼으로 묶어 상태
# 이름도 「반출/이설 예정」·「반출/이설 완료」다(2026-10-16 사용자 결정).
RELOCATION_DATE_COLUMN = "반출/이설일정"

# 설비가 나가는 날 둘. 하나라도 있으면 나갈 호기다(필요 단축 일정 후보 제외·일정 미정 알림 제외 …).
EXIT_SCHEDULE_COLUMNS = (STOP_DATE_COLUMN, RELOCATION_DATE_COLUMN)

# 설비 시나리오마다 따로 두는 메모 한 칸(2026-10-24 사용자 결정 F1). 일정 여섯과 함께 시나리오 쪽에
# 저장되고, 공통 호기 대장의 메모1~3 과 다르다. 선택 칸이다(`OPTIONAL_EQUIPMENT_COLUMNS`).
SCENARIO_MEMO_COLUMN = "시나리오 메모"

# 단계마다 실제로 끝난 날과 그 단계의 상태. 실적은 **Space 실물 판정과 알림에만** 쓴다 —
# 설비 일정 기준 가용·필요 단축 일정·공정 Capa 상세 집계는 일정 기준 그대로다(2026-10-16 사용자
# 결정).
ARRIVAL_ACTUAL_COLUMN = "반입실적"
ARRIVAL_STATUS_COLUMN = "반입상태"
QUAL_ACTUAL_COLUMN = "Qual실적"
# Qual 단계의 상태(옛 이름 「확정상태」). 값·필수 규칙은 그대로다.
QUAL_STATUS_COLUMN = "Qual상태"

DATE_COLUMNS = (
    "제진대일정",
    "물류일정",
    ARRIVAL_DATE_COLUMN,
    ARRIVAL_ACTUAL_COLUMN,
    QUAL_DATE_COLUMN,
    QUAL_ACTUAL_COLUMN,
    STOP_DATE_COLUMN,
    RELOCATION_DATE_COLUMN,
)

# ------------------------------------------------------------------ 설비 시나리오
# 설비 마스터 39칸은 **공통 호기 대장**(모든 설비 시나리오가 같은 값)과 **설비 시나리오
# 일정**(시나리오마다 다른 값)으로 나뉜다(2026-10-24 사용자 결정). 시나리오 쪽은 날짜 여섯과
# 시나리오 메모 하나다 — 실적·상태(반입실적·Qual실적·반입상태·Qual상태)는 시나리오가 나뉘어도
# 같은 사실이라 공통이다. 비가동 일정 표는 통째로 시나리오 쪽, 기존 보유대수 표는 통째로 공통이다.
# 나누기·합치기는 `services/equipment_scenario.py`.
SCENARIO_SCHEDULE_DATE_COLUMNS = (
    "제진대일정",
    "물류일정",
    ARRIVAL_DATE_COLUMN,
    QUAL_DATE_COLUMN,
    STOP_DATE_COLUMN,
    RELOCATION_DATE_COLUMN,
)
SCENARIO_SCHEDULE_COLUMNS = (*SCENARIO_SCHEDULE_DATE_COLUMNS, SCENARIO_MEMO_COLUMN)
COMMON_MASTER_COLUMNS = tuple(
    column for column in EQUIPMENT_COLUMNS if column not in SCENARIO_SCHEDULE_COLUMNS
)
# Space 배치 일곱 칸. 공통 칸 그대로다 — 공통 대장이 **공식 배치**를 들고, 가정 설비 시나리오는 그
# 위의 「공식과 다른 것만」 을 일정 리비전의 배치 차이로 든다(설비 `0031`, 2026-10-24 사용자 결정
# LY1·LY2 — 나누기·얹기는 `services/layout_overlay.py`). 39칸·CSV·붙여넣기 양식은 그대로다.
SCENARIO_LAYOUT_COLUMNS = ("동", "층", "X좌표", "Y좌표", "Xsize", "Ysize", "레이아웃표시")

# 단계 전환의 단계 이름. 정지·반출/이설은 컬럼 이름을 따른다(그날 그 이름의 상태가 된다). 실적은
# 넣지 않는다 — 넣으면 단계 전환 이벤트가 늘어난다.
SCHEDULE_STAGES = (
    ("제진대일정", "제진대"),
    ("물류일정", "물류"),
    (ARRIVAL_DATE_COLUMN, "입고"),
    (QUAL_DATE_COLUMN, "Qual"),
    (STOP_DATE_COLUMN, "정지"),
    (RELOCATION_DATE_COLUMN, "반출/이설"),
)

QUAL_CONFIRMATION_STATUSES = ("계획", "확정", "완료", "지연")

# 반입상태도 Qual상태와 같은 어휘다. 비워도 저장된다(선택 컬럼).
ARRIVAL_STATUSES = QUAL_CONFIRMATION_STATUSES

# 아직 끝나지 않은 단계의 상태와 끝난 단계의 상태. 실적과 맞대는 알림(`schedule_confirmation`)이
# 쓴다.
OPEN_STAGE_STATUSES = ("계획", "확정")
DONE_STAGE_STATUS = "완료"
DELAYED_STAGE_STATUS = "지연"


@dataclass(frozen=True)
class ActualStage:
    """일정·실적·상태 세 칸이 짝을 이루는 단계 하나(반입·Qual)."""

    label: str
    schedule: str
    actual: str
    status: str


ACTUAL_STAGES = (
    ActualStage("반입", ARRIVAL_DATE_COLUMN, ARRIVAL_ACTUAL_COLUMN, ARRIVAL_STATUS_COLUMN),
    ActualStage("Qual", QUAL_DATE_COLUMN, QUAL_ACTUAL_COLUMN, QUAL_STATUS_COLUMN),
)

MILESTONES = SCHEDULE_STAGES

# 정지·반출/이설 상태 이름 넷. 다른 다섯(입고 예정·셋업 진행중·가용·보관 설비·운영 비가동)은
# 이름을 따로 두지 않는다.
STATUS_STOP_PLANNED = "정지 예정"
STATUS_EXIT_PLANNED = "반출/이설 예정"
STATUS_STOPPED = "정지"
STATUS_EXITED = "반출/이설 완료"

EQUIPMENT_STATUSES = (
    "입고 예정",
    "셋업 진행중",
    "가용",
    STATUS_STOP_PLANNED,
    STATUS_EXIT_PLANNED,
    "보관 설비",
    "운영 비가동",
    STATUS_STOPPED,
    STATUS_EXITED,
)

# 상태 판정(`equipment_availability`)이 상태 이름 옆에 붙이는 집계 컬럼 둘.
#
# - `집계분류` — 대수를 셀 때 쓰는 분류. **가용 판정이 먼저다**: 가용이면 「가용」, 아니면 상태 이름
#   그대로다. 상태 이름은 사다리 아래쪽이 위쪽을 덮어, 정지·반출/이설일정이 적힌 호기는 가용인
#   날에도 「정지 예정」·「반출/이설 예정」이다. 그 이름으로 세면 실행일 전까지 멀쩡히 쓰는 호기가
#   가용대수에서 통째로 빠진다. 그래서 세는 자리(주차·월별 대수)는 이 컬럼을 보고, 이름을 보여 주는
#   자리(상태 분포·호기 목록·생애주기 Gantt·Space)는 `상태` 를 본다. 이 컬럼의 「정지 예정」·
#   「반출/이설 예정」은 가용이 아닌(셋업 중·보관·입고 전) 예정 호기만 남는다.
# - `가용대수반영` — 그 행을 대수에 세는가(`counts_for_capacity`, 사용기준 HBM·EDP).
COUNT_CATEGORY_COLUMN = "집계분류"
COUNTED_COLUMN = "가용대수반영"

# 상태 판정이 붙이는 도면 칸 둘. 도면 이탈일은 반출/이설일정, 없으면 정지일정이다(집계 이탈일
# min(정지, 반출/이설)과 다르다 — 정지한 호기는 자리를 비우기 전까지 도면에 남는다).
#
# - `도면이탈여부` — 그 시점이 도면 이탈일 이후인가. 참이면 공간에 없다 — Space 가 배치·미배치·
#   제외 어디에도 세지 않는다.
# - `레이아웃반영여부` — 레이아웃표시 Y 이고 도면 이탈 전인가. Space 가 그리는 호기다.
LAYOUT_EXITED_COLUMN = "도면이탈여부"
LAYOUT_REFLECTED_COLUMN = "레이아웃반영여부"

# 세는 생애주기 구간(`build_equipment_lifecycle_spans(with_unit_share=True)`)이 붙이는 경계 표시 둘.
# 월별 기여는 상태가 바뀐 **다음 날**부터지만, 정지·반출/이설로 가용을 잃는 것은 **그날부터**다
# (`monthly_equipment_availability`, 2026-10-08 사용자 결정). 그래서 구간마다 양 끝이 그 설비키
# (모듈이면 형제 행 전체)의 정지일정·반출/이설일정에 닿는지를 적어 둔다.
#
# - `반출이설시작` — 구간 시작일이 정지일정·반출/이설일정이다.
# - `반출이설직전` — 구간 종료일 다음 날이 정지일정·반출/이설일정이다(뒤 구간의 `반출이설시작` 과
#   짝이다).
EXIT_STARTS_COLUMN = "반출이설시작"
EXIT_FOLLOWS_COLUMN = "반출이설직전"

# 주차별 집계의 분류 대수 컬럼. **키는 `집계분류` 값이다** — 「가용호기대수」는 가용 판정을 받은
# 호기 전체(정지·반출/이설 예정이어도 실행일 전이면 든다)라 `가용대수 = 기존보유대수 + 가용호기대수`
# 이고, 「정지예정대수」·「반출이설예정대수」는 가용이 아닌 예정 호기다.
STATUS_COUNT_COLUMNS = {
    "입고 예정": "입고예정대수",
    "셋업 진행중": "셋업중대수",
    "가용": "가용호기대수",
    STATUS_STOP_PLANNED: "정지예정대수",
    STATUS_EXIT_PLANNED: "반출이설예정대수",
    "보관 설비": "보관설비대수",
    "운영 비가동": "운영비가동대수",
    STATUS_STOPPED: "정지대수",
    STATUS_EXITED: "반출이설완료대수",
}

TRANSITION_EVENT_COLUMNS = (
    EQUIPMENT_ID_COLUMN,
    "공정대분류",
    "공정소분류",
    "동",
    "층",
    "이전단계",
    "전환단계",
    "전환일",
    QUAL_STATUS_COLUMN,
    "일정상태",
    "기준일대비",
    # 모듈 행 넷이 같은 날 같은 단계로 넘어가면 설비 한 대의 전환 한 건이다. 건수·대상 대수는
    # 이 키로 센다.
    "설비키",
)

DOWNTIME_TYPES = ("개발대여", "공사", "고장", "이설", "기타")

WEEKLY_COLUMNS = (
    "Weeknum",
    "주차시작일",
    "주차종료일",
    "공정소분류",
    "기존보유대수",
    "추가설비대수",
    "총대수",
    "가용대수",
    "비가동대수",
    *STATUS_COUNT_COLUMNS.values(),
)

# 빈 칸을 허용하는 글자 컬럼. 앞뒤 공백을 떼고 빈 글자는 빈 칸으로 맞춘다.
REFERENCE_TEXT_COLUMNS = (
    AREA_CODE_COLUMN,
    "공정대분류",
    "Maker",
    "Model",
    "공정구분",
    "투자Capa",
    "투자구분",
    "사용기준",
    "담당자",
    "반입/Qual 이력",
    "호기이력",
    "설비이력",
    "메모1",
    "메모2",
    "메모3",
    SCENARIO_MEMO_COLUMN,
)

COORDINATE_COLUMNS = ("X좌표", "Y좌표", "Xsize", "Ysize")

# ------------------------------------------------------------------------ 환산비
# 같은 공정에 생산성이 다른 설비 모델이 섞일 때 **한 대가 몇 대 몫을 하는지**다. 기준
# 모델이 1.0 이고 더 빠른 모델은 1 보다 크다.
#
#     환산비 1.5 모델 2대 + 환산비 1.0 모델 2대
#       → 설비대수 4대, 가용대수 5대
#
# **능력 축의 값이다.** 「몇 대 몫을 하나」에 답하는 `환산대수` 와 확보율 교차검증이 이
# 값을 곱한다(`services/monthly_equipment_availability.py`). 「몇 대인가」에 답하는 대수 축은
# 곱하지 않는다 — 환산비를 곱하면 열 대가 열다섯 대가 된다. 대수 축은 대신 `설비지분` 을
# 곱한다(`services/equipment_units.py`).
#
# 모듈 행(아래 `Main 설비`)에는 「그 행이 설비 한 대의 몇 몫인가」를 적어 묶음 합이 1 이 되게
# 한다 — 4모듈 설비의 모듈 행은 1 ÷ 4 = 0.25 다. 합이 1 이 아닌 묶음은 설비 마스터 탭이 점검
# 알림으로 알리고(`equipment_units.module_ratio_sum_groups`) 계산은 적힌 값 그대로다.
#
# 빈 칸은 1.0 이다. 대부분의 공정은 모델이 하나뿐이라 적을 것이 없고, 그때 빈 칸을 0 으로
# 읽으면 그 설비가 통째로 사라진다.
CONVERSION_RATIO_COLUMN = "환산비"

DEFAULT_CONVERSION_RATIO = 1.0

NUMERIC_COLUMNS = (*COORDINATE_COLUMNS, CONVERSION_RATIO_COLUMN)

# --------------------------------------------------------------------- Main 설비
# 모듈로 관리하는 공정(CoW Bonder 등)은 설비 한 대를 모듈마다 한 행으로 적고, 같은
# 설비의 행에 설비 ID 를 똑같이 적어 묶는다(APW01A~D → Main 설비 APW01). 비모듈 공정은
# 비워 둔다 — 행 하나가 설비 한 대다. 대수 축은 이 묶음을 한 대로 센다
# (`services/equipment_units.py`).
PARENT_EQUIPMENT_COLUMN = "Main 설비"

# 투자 당시의 설비 능력 표기(예 "322K"). 계산에 쓰지 않는 글자 값이다. 옛 계약의 `투자기준` 과는
# 다른 컬럼이다 — 그 값은 이어받지 않는다(아래 `OBSOLETE_EQUIPMENT_COLUMNS`).
INVESTMENT_CAPA_COLUMN = "투자Capa"

MEMO_COLUMNS = ("메모1", "메모2", "메모3")

# **선택 컬럼이다.** 이 컬럼들이 없던 파일·리비전·편집본은 모두 빈 칸으로 읽는다
# (`with_optional_equipment_columns`). 파일 입구는 컬럼 이름으로 고르므로 계약 중간에 있어도
# 열이 밀리지 않는다.
OPTIONAL_EQUIPMENT_COLUMNS = (
    INVESTMENT_CAPA_COLUMN,
    ARRIVAL_ACTUAL_COLUMN,
    ARRIVAL_STATUS_COLUMN,
    QUAL_ACTUAL_COLUMN,
    "반입/Qual 이력",
    PARENT_EQUIPMENT_COLUMN,
    *MEMO_COLUMNS,
    SCENARIO_MEMO_COLUMN,
)

# 한 설비의 모듈 행끼리 같아야 하는 컬럼. 화면 필터가 이 값들로 행을 거르므로, 다르면
# 필터가 설비 하나를 쪼개 지분 합이 1 이 아니게 된다. 저장 때만 막는 칸·같이 바뀌는 칸은 아래
# 「모듈 묶음 칸」 이다.
UNIT_CONSISTENT_COLUMNS = ("공정소분류", "공정대분류", "공정구분", "투자구분", "동", "층")


def with_optional_equipment_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """선택 컬럼이 없는 설비 마스터에 빈 칸으로 채워 넣는다. 원본은 건드리지 않는다."""
    missing = [column for column in OPTIONAL_EQUIPMENT_COLUMNS if column not in frame.columns]
    if not missing:
        return frame
    filled = frame.copy()
    for column in missing:
        filled[column] = pd.Series(pd.NA, index=frame.index, dtype="string")
    return filled


# ------------------------------------------------------------------ 옛 머리 이름
# 사내에는 옛 이름으로 적은 엑셀·CSV 가 이미 있다. 설비 표를 받는 모든 입구(CSV 올리기·붙여넣기)가
# 이 표 하나로 옛 이름을 새 이름으로 바꿔 읽는다. **표마다 따로다** — `비고` 는 설비 마스터에서만
# `설비이력` 이 되고, 비가동 일정·기존 보유대수의 `비고` 는 그대로다.
#
# 두 세대가 있다 — 개편 전 32열(분류1·이설일·확정상태 …)과 2026-10-06 개편 36열(구분·반출일정·
# 이설일정·확정상태). 같은 목적지를 가리키는 옛 이름이 둘인 컬럼(Area Code ← 분류1·구분,
# 반출/이설일정 ← 이설일·이설일정)이 있지만 한 파일에는 한 세대만 있다.
LEGACY_EQUIPMENT_HEADER_ALIASES: Mapping[str, str] = MappingProxyType(
    {
        "호기": EQUIPMENT_ID_COLUMN,
        "라인구분": "공정구분",
        "활용구분": "투자구분",
        "분류1": AREA_CODE_COLUMN,
        "구분": AREA_CODE_COLUMN,
        "분류2": "사용기준",
        "모델": "Model",
        "입고일정": ARRIVAL_DATE_COLUMN,
        "반출일정": STOP_DATE_COLUMN,
        "이설일": RELOCATION_DATE_COLUMN,
        "이설일정": RELOCATION_DATE_COLUMN,
        "확정상태": QUAL_STATUS_COLUMN,
        "비고": "설비이력",
        "장기보관여부": "보관유무",
        "모체호기": PARENT_EQUIPMENT_COLUMN,
    }
)

LEGACY_DOWNTIME_HEADER_ALIASES: Mapping[str, str] = MappingProxyType({"호기": EQUIPMENT_ID_COLUMN})

# 계약에서 빠진 옛 컬럼. 이 열이 오면 읽지 않고 알림 한 줄을 남긴다. 저장소의 옛 값
# (`investment_basis`·`classification_3`)은 지우지 않고 읽지만 않는다 — 되살릴 수 있게.
# `분류3` 은 `설비가동현황` 의 개편 전 이름이다(2026-10-16 사용자 결정으로 함께 빠졌다).
OBSOLETE_EQUIPMENT_COLUMNS = ("투자기준", "설비가동현황", "분류3")


def compact_header(header: object) -> str:
    """머리 이름 비교용. 공백을 모두 빼고 대소문자를 가리지 않는다.

    「Main설비」·「모체 호기」·「MAIN 설비」·「투자CAPA」도 같은 이름으로 본다. 영문이 든 선택
    컬럼이 대소문자만 달라 모르는 열로 버려지면 빈 칸으로 조용히 읽히기 때문이다.
    """
    return "".join(str(header).split()).casefold()


def rename_legacy_headers(
    frame: pd.DataFrame,
    columns: tuple[str, ...],
    aliases: Mapping[str, str],
    label: str,
    *,
    obsolete: tuple[str, ...] = (),
) -> tuple[pd.DataFrame, tuple[str, ...]]:
    """옛 머리 이름을 새 이름으로 바꾸고, 빠진 옛 컬럼은 떼어 낸 뒤 알림 문구와 함께 돌려준다.

    공백·대소문자만 다른 이름(「Main설비」·「MAIN 설비」)도 계약 이름으로 맞춘다. 옛 이름과
    새 이름이 함께 오면 어느 쪽이 맞는지 알 수 없으므로 막는다. 원본은 건드리지 않는다.
    """
    targets = {compact_header(column): column for column in columns}
    for old, new in aliases.items():
        targets.setdefault(compact_header(old), new)
    dropped = {compact_header(column): column for column in obsolete}
    renames: dict[object, str] = {}
    removed: list[object] = []
    for header in frame.columns:
        key = compact_header(header)
        if key in dropped:
            removed.append(header)
        elif key in targets and targets[key] != header:
            renames[header] = targets[key]
    if not renames and not removed:
        return frame, ()
    result = frame.drop(columns=removed).rename(columns=renames)
    names = [str(column) for column in result.columns]
    duplicated = sorted({name for name in names if names.count(name) > 1})
    if duplicated:
        sources = {
            name: [
                str(header)
                for header in frame.columns
                if targets.get(compact_header(header)) == name
            ]
            for name in duplicated
        }
        detail = ", ".join(f"{name} ← {' · '.join(found)}" for name, found in sources.items())
        raise ValueError(
            f"{label}에 같은 컬럼을 가리키는 옛 이름과 새 이름이 함께 있습니다({detail}). "
            "하나만 남기세요."
        )
    notices = tuple(_obsolete_notice(label, dropped[compact_header(header)]) for header in removed)
    return result, notices


def _obsolete_notice(label: str, column: str) -> str:
    """빠진 옛 컬럼 하나를 떼어 냈다는 알림 한 줄."""
    head = f"{label}의 「{column}」 열은 빠진 컬럼이라 읽지 않았습니다"
    if column == "투자기준":
        return f"{head}(새 컬럼 「{INVESTMENT_CAPA_COLUMN}」 는 별개의 컬럼입니다)."
    if column in ("설비가동현황", "분류3"):
        return f"{head}(남길 내용은 {'·'.join(MEMO_COLUMNS)} 열로 옮기세요)."
    return f"{head}."


def normalize_area_code(values: pd.Series) -> pd.Series:
    """Area Code 를 저장할 글자로 맞춘다. 결측·빈 글자는 결측이다.

    `AREA_CODES`(Main·MI·부대)와 대소문자·앞뒤 공백만 다른 값은 그 표기로 바꾼다(「 main 」 →
    「Main」). 그 밖의 값은 앞뒤 공백만 떼고 그대로 둔다 — 막지 않는다.
    """
    text = values.astype("string").str.strip()
    text = text.mask(text.eq(""))
    canonical = {code.casefold(): code for code in AREA_CODES}
    folded = text.str.casefold()
    return text.mask(folded.isin(canonical), folded.map(canonical)).astype("string")


def unknown_area_codes(values: pd.Series) -> pd.Series:
    """행마다 Area Code 가 Main·MI·부대 밖의 값인가(빈 칸은 거짓). 검증 전 편집본도 받는다."""
    known = {code.casefold() for code in AREA_CODES}
    text = values.astype("string").str.strip()
    filled = text.notna() & text.ne("")
    return (filled & ~text.str.casefold().isin(known)).fillna(False).astype("bool")


STORAGE_FLAG_COLUMN = "보관유무"

FLAG_COLUMNS = (STORAGE_FLAG_COLUMN, "기존설비여부", "레이아웃표시")

# --------------------------------------------------------------- 모듈 묶음 칸
# 모듈 묶음(Main 설비가 같은 행)이 같은 값을 갖는 칸은 세 겹으로 가른다.
#
# - `UNIT_CONSISTENT_COLUMNS`(위) — 읽기·계산·저장 모두 막는다. 리비전을 다시 읽을 때도 도는
#   규칙이라 이 튜플은 조이지 않는다(넣으면 그 칸이 갈린 옛 리비전이 열리지 않는다).
# - `UNIT_SAVE_CONSISTENT_COLUMNS` — **저장할 때만** 막는다(검증의 `today` 를 줄 때 —
#   `equipment_validation` 의 `unit_group_mixed_saved`). 사내 저장본에 이 칸이 갈린 묶음이 있어도
#   리비전 열기·계산·발행·복제·되돌리기는 그대로 돌고, 다음 저장이 그 묶음을 맞추게 한다. 사용기준은
#   모듈마다 다를 수 있어 넣지 않는다(2026-11-12 사용자 답 3-3 「사용기준만 제외」).
# - `UNIT_SHARED_COLUMNS` — 묶음 한 줄을 고치면 형제 줄이 **같이 바뀌는** 칸(`equipment_units.
#   plan_group_writes`). 위 둘에 레이아웃표시를 더한 것이다(답 3-1). 레이아웃표시는 같이 바꾸되 막지
#   않는다 — 모듈 하나만 끈(N) 묶음은 지금처럼 열리고 저장된다.
UNIT_SAVE_CONSISTENT_COLUMNS = (
    AREA_CODE_COLUMN,
    "Maker",
    "Model",
    INVESTMENT_CAPA_COLUMN,
    "담당자",
    STORAGE_FLAG_COLUMN,
    "기존설비여부",
)

UNIT_SHARED_COLUMNS = (*UNIT_CONSISTENT_COLUMNS, *UNIT_SAVE_CONSISTENT_COLUMNS, "레이아웃표시")

# ------------------------------------------------------------------- 사용기준
# **설비 일정 기준 가용대수에 세는 호기는 사용기준이 이 값들 가운데 하나인 행뿐이다**
# (2026-10-08 사용자 결정 「HBM이랑 EDP만 센다」). 두 값은 한 가용대수로 함께 센다 — 사용기준별로
# 나눠 집계하는 것은 아니다. 배치(Space)·호기 목록·상태 분포·설비 마스터 탭 편집과 검증은 이 규칙을
# 보지 않는다 — 세지 않을 뿐 호기는 그대로 있다.
#
# 대조는 **앞뒤 공백을 떼고 대소문자를 가리지 않는 완전 일치**다. 「 hbm 」·「edp」는 세고
# 「HBM3E」·「HBM 양산」·「EDP-TSV」처럼 다른 글자가 붙은 값과 빈 칸은 세지 않는다. 기존 보유대수
# 표에는 사용기준이 없으므로 그 대수는 지금처럼 `기존보유` 로 센다.
#
# 행(모듈 행이면 모듈 하나)마다 본다. 대수 축은 행의 설비지분에 이 판정을 곱하므로 모듈 넷 중 둘만
# 세는 값인 설비는 0.5대다. 분류별 집계로 넓힐 때는 이 판정 대신 `usage_basis_key` 로 묶으면 된다.
USAGE_BASIS_COLUMN = "사용기준"

COUNTED_USAGE_BASIS: tuple[str, ...] = ("HBM", "EDP")


def usage_basis_key(values: pd.Series) -> pd.Series:
    """사용기준 대조용 글자. 앞뒤 공백을 떼고 대소문자를 접는다. 빈 칸은 결측이다."""
    text = values.astype("string").str.strip().str.casefold()
    return text.mask(text.eq(""))


def counts_for_capacity(frame: pd.DataFrame) -> pd.Series:
    """행마다 설비 일정 기준 가용대수(Capa)에 세는가. 사용기준이 `COUNTED_USAGE_BASIS` 와 같으면
    참이다.

    검증 전 편집본도 받는다(대조가 공백·대소문자를 스스로 정리한다). 사용기준 컬럼이 없는 표는
    모든 행이 빈 칸과 같다 — 세지 않는다.
    """
    if USAGE_BASIS_COLUMN not in frame.columns:
        return pd.Series(False, index=frame.index, dtype="bool")
    wanted = {value.strip().casefold() for value in COUNTED_USAGE_BASIS}
    keys = usage_basis_key(frame[USAGE_BASIS_COLUMN])
    return keys.isin(wanted).fillna(False).astype("bool")


# ------------------------------------------------------------------- 공정구분 그룹
# Space 도면 색을 나누는 공정구분 여섯(2026-10-16 사용자 결정). 공정구분 값 자체에는 허용값 목록이
# 없다 — 이 여섯과 **앞뒤 공백을 떼고 대소문자를 가리지 않는 완전 일치**인 값만 그 그룹이고
# (`counts_for_capacity` 와 같은 대조), 목록 밖·빈 칸은 그룹이 없다. 「MI」는 Area Code 에도 있지만
# 이 그룹은 공정구분만 본다.
LINE_TYPE_COLUMN = "공정구분"

LINE_TYPE_GROUPS: tuple[str, ...] = ("물류", "FRONT", "PKG", "MI", "TEST", "FDY")


def line_type_group(values: pd.Series) -> pd.Series:
    """행마다 공정구분 그룹(`LINE_TYPE_GROUPS` 의 표기). 목록 밖·빈 칸은 결측이다."""
    canonical = {group.casefold(): group for group in LINE_TYPE_GROUPS}
    folded = values.astype("string").str.strip().str.casefold()
    return folded.map(canonical).astype("string")


VALID_BUILDINGS = tuple(f"C{index}" for index in range(1, 6))

VALID_FLOORS = tuple(f"{index}F" for index in range(1, 7))


def empty_equipment_baseline() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "공정": pd.Series(dtype="string"),
            "분류": pd.Series(dtype="string"),
            "기존보유대수": pd.Series(dtype="float64"),
            "비고": pd.Series(dtype="string"),
        }
    )


def empty_equipment_master() -> pd.DataFrame:
    return pd.DataFrame(
        {
            column: pd.Series(
                dtype=(
                    "datetime64[ns]"
                    if column in DATE_COLUMNS
                    else "float64"
                    if column in NUMERIC_COLUMNS
                    else "string"
                )
            )
            for column in EQUIPMENT_COLUMNS
        }
    )


def empty_downtime_schedule() -> pd.DataFrame:
    return pd.DataFrame(
        {
            column: pd.Series(
                dtype="datetime64[ns]" if column in {"시작일", "종료일"} else "string"
            )
            for column in DOWNTIME_COLUMNS
        }
    )
