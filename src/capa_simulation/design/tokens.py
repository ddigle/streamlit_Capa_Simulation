# Purpose: 화면 색·서체·표 치수를 역할 이름으로 단일 정의하고, 테마에 맞는 값을 돌려준다.

"""Role-named design tokens shared by every page, table, and chart.

`.streamlit/config.toml`의 `[theme]`·`[theme.dark]`가 선언한 값이 이 모듈의 근거다. 파이썬
코드에 색 리터럴을 직접 쓰면 두 곳이 조용히 갈라지므로(실제로 갈라져 있었다) 화면 코드는
여기의 토큰만 참조한다.

토큰 이름은 **역할**이다. 값이 같아도 역할이 다르면 다른 이름을 쓴다. 예를 들어
`BORDER`와 `STATUS_SECURE`는 라이트에서 둘 다 zinc-300이지만, 확보 상태색을 조정할 때
표 테두리가 함께 바뀌어서는 안 된다.

테마에 따라 값이 갈린다
-----------------------
`tokens.SURFACE` 처럼 **쓰는 쪽은 한 글자도 바뀌지 않는다.** 이름이 모듈에 없으므로
파이썬이 `__getattr__` 을 부르고, 그때 지금 세션의 테마에 맞는 팔레트에서 꺼내 준다
(PEP 562). 호출부가 414 곳이라 그것을 전부 고치는 것은 답이 아니었다.

`if TYPE_CHECKING:` 블록이 이름과 타입을 알린다. 그 블록은 **실행되지 않으므로** 더미
값은 새지 않고, mypy 는 타입·오타·재대입을 그대로 잡는다(`.pyi` 스텁은 이 저장소의 mypy
`files` 설정에서 무시되어 쓸 수 없다 — 실측으로 확인했다).

테마 해석은 `design/theme.py` 가 **실행 한 번에 한 번만** 한다. 접근마다 읽으면
rerun 당 3.83ms 이고 한 번만 읽으면 0.05ms 다.

**면의 층은 다크에서 방향이 뒤집힌다.** 라이트는 안쪽·위 단계로 갈수록 어두워지고
다크는 밝아진다 — 어두운 바탕에서는 「위로 올라온 면이 빛을 더 받는다」가 깊이의 관례라,
같은 방향을 유지하면 합계 행이 배경에 가라앉는다.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.design import theme


def _with_alpha(hex_color: str, alpha: float) -> str:
    """`#RRGGBB` 토큰에서 반투명 rgba 를 만든다. 손으로 옮겨 적으면 원 토큰과 갈라진다."""
    red, green, blue = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red},{green},{blue},{alpha})"


def opaque_mix(color: str, base: str, alpha: float) -> str:
    """`color` 를 `alpha` 만큼 `base` 위에 얹은 색을 **불투명** `#RRGGBB` 로 낸다.

    반투명 면은 뒤에 있는 도면·격자가 비친다. 같은 옅기를 불투명하게 칠하려면 바탕을 미리 섞어
    둔다. CSS `color-mix()` 로 브라우저에 맡기지 않는다 — 사내 Chrome 판을 모른다.
    """
    top = [int(color[i : i + 2], 16) for i in (1, 3, 5)]
    bottom = [int(base[i : i + 2], 16) for i in (1, 3, 5)]
    mixed = [
        round(alpha * one + (1 - alpha) * other) for one, other in zip(top, bottom, strict=True)
    ]
    return "#" + "".join(f"{channel:02X}" for channel in mixed)


_RGBA_TOKEN: Final = re.compile(
    r"^rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([0-9.]+)\s*\)$", re.IGNORECASE
)
_HEX_TOKEN: Final = re.compile(r"^#[0-9A-Fa-f]{6}$")


def opaque_over(color: str, base: str) -> str | None:
    """토큰 색(`#RRGGBB` 또는 `_with_alpha` 의 rgba)을 불투명 `base`(`#RRGGBB`) 위에 얹은 불투명
    `#RRGGBB`(대문자). 알파가 없는 자리 — 엑셀 칠(`components/process_capa_workbook.py`) — 가 화면의
    반투명 면(부족 달 띠 등)을 같은 색으로 옮길 때 쓴다. 모르는 꼴(이름 · 투명 · 빈 값)이면 None."""
    if not color:
        return None
    if _HEX_TOKEN.match(color):
        return color.upper()
    matched = _RGBA_TOKEN.match(color)
    if matched is None or not _HEX_TOKEN.match(base):
        return None
    red, green, blue = (int(matched.group(index)) for index in (1, 2, 3))
    alpha = min(max(float(matched.group(4)), 0.0), 1.0)
    if alpha == 0:
        return base.upper()
    return opaque_mix(f"#{red:02X}{green:02X}{blue:02X}", base, alpha)


# 새 화면 Space 3D 보기(`frontend/src/space3d/materials.ts`)의 테마를 타지 않는 색. 두 팔레트에
# 같은 값으로 펼쳐 넣는다(이름이 두 팔레트에 꼭 같이 선다). 방향광은 흰 빛이다. 무늬(캔버스로
# 그린 텍스처)는 흰 바탕의 결이라 재료 색(테마 색)이 그 위에 곱해진다 — 밝힘(SHEEN) · 그늘
# (SHADE)은 무늬 위에 알파로 얹고, 물들임 판(TINT_MASK — 빗금 줄 · 통로 빛)은 꼭짓점 색 ·
# 강조색이 곱해 칠한다. 판넬 벽 · FFU 천장 · 콘크리트 · 셔터 살 · 문짝은 판 한 장 안의 칠
# 몇 가지이고, 설비 금지 빗금만 노랑 그대로 찍는다.
_SPACE3D_THEME_FREE: Final[dict[str, Any]] = {
    "SPACE3D_SUN": "#FFFFFF",
    "SPACE3D_SHEEN": "#FFFFFF",
    "SPACE3D_SHADE": "#000000",
    "SPACE3D_TINT_MASK": "#FFFFFF",
    "SPACE3D_KEEP_OUT_STRIPE": "#F2C200",
    "SPACE3D_WALL_PANEL": {
        "edge": "#F2F3F5",
        "face": "#FFFFFF",
        "faceEnd": "#FBFBFC",
        "edgeEnd": "#EDEFF2",
        "seam": "#AEB5BE",
    },
    "SPACE3D_CEILING_TILE": {
        "base": "#F7F8FA",
        "panel": "#EEF0F3",
        "perforation": "#78808A",
        "bar": "#B4BBC4",
    },
    # 골재 알갱이는 aggregate 에서 SHEEN 쪽으로 무늬 난수만큼 섞은 회색이다.
    "SPACE3D_CONCRETE": {"base": "#F4F4F4", "aggregate": "#C8C8C8"},
    "SPACE3D_SHUTTER_SLAT": {"face": "#E6E9EC", "highlight": "#FFFFFF", "groove": "#9EA6B0"},
    "SPACE3D_DOOR_LEAF": {
        "face": "#F4F5F7",
        "panelLine": "#B9C0C8",
        "window": "#38414C",
        "seam": "#8B939D",
        "handle": "#5C646E",
    },
}

# 라이트 팔레트. 아래 주석이 값마다의 근거다.
_LIGHT: Final[dict[str, Any]] = {
    # ---------------------------------------------------------------- 면과 텍스트
    # config.toml [theme] 와 1:1 대응한다.
    # 페이지 바탕을 살짝 눌러(`#F7F8FA`) 표와 카드의 흰 면이 떠 보이게 한다. 밀도 높은
    # 화면에서 어디까지가 한 덩어리인지 테두리에만 의존하지 않고 읽히게 하려는 것이다.
    "SURFACE": "#FFFFFF",  # 표·카드 면. secondaryBackgroundColor
    "SURFACE_PAGE": "#F7F8FA",  # backgroundColor. 카드가 뜨는 바탕
    "SURFACE_SUBTLE": "#FAFAFB",
    "SURFACE_CLASSIFICATION": "#F1F3F6",
    "SURFACE_CLASSIFICATION_GROUP": "#E5E8EC",
    "HEADER_BACKGROUND": "#E4E7EB",  # dataframeHeaderBackgroundColor
    # 화면 맨 위 띠의 면. 페이지 바탕보다 한 단계만 눌러 앱 머리와 본문을 나눈다. 표 머리글
    # (HEADER_BACKGROUND)보다는 밝아야 표의 위계를 침범하지 않는다.
    "HEADER_BAR": "#EFF1F5",
    "BORDER": "#DDE0E5",  # borderColor
    "BORDER_STRONG": "#A3A9B2",
    "TEXT": "#18181B",  # textColor
    "TEXT_MUTED": "#646973",  # grayColor
    "LINE": "#3F3F46",  # 표 격자·계열선. 강조색과 역할이 다르다
    "ACCENT": "#0F766E",  # primaryColor. 버튼·포커스 등 상호작용 표시
    # 강조색으로 칠한 면 위의 글자(primary 단추 전체 — `accent_button_style`, HOME 주요 Case 의
    # 칠한 칩). 밝은 쪽은 Streamlit primary 단추의 흰 글자 그대로다(5.5:1).
    "ACCENT_TEXT": "#FFFFFF",
    # 적용하지 않은 편집이 남은 탭 옆의 점. 사이드바 `미저장 변경` 배지(`:orange-badge[]`)와
    # 같은 뜻이라 `.streamlit/config.toml` 의 `orangeColor` 와 같은 값이다.
    "PENDING_MARK": "#B45309",
    # 알림 단계 넷의 색(알림 칸 — `components/alert_center.py`, 단계 이름은 `alerts.LEVEL_LABELS`).
    # 알림창 테두리 · 단계 이름 글자 · Alarm 안 읽음 배지 · 안 읽은 줄 띠 · 시선 끌기 테두리가 쓴다.
    # 값은 `.streamlit/config.toml` 의 `grayColor`(알림) · `orangeColor`(확인 필요 — 탭 줄 주황 점과
    # 같은 값) · `blueColor`(조치 필요) · `redColor`(오류)다 — Streamlit 알림 상자와 같은 뜻 · 같은
    # 색이다.
    "ALERT_INFO": "#646973",
    "ALERT_CHECK": "#B45309",
    "ALERT_ACTION": "#1D4ED8",
    "ALERT_ERROR": "#E11D48",
    # 메인 심볼(C 링 + 3×3 다이)의 가운데 다이. **상태색이 아니라 심볼의 고정 강조색**이고 두 테마·
    # 두 곳(입장 화면 `die-warn`, 사이드바 라벨) 모두 **같은 주황**이다(2026-10-07·08 사용자 결정 —
    # 밝은 머리 띠에서 읽히게 어둡게 내렸던 값은 갈색으로 보였다). 로고라 그림 요소 대비 기준(3:1)의
    # 예외다 — 다이는 링·다른 다이와 함께 읽히는 무늬의 한 칸이다.
    "BRAND_DIE_WARM": "#D29A3A",
    # ------------------------------------------------------------------- 부분합 면
    # 환산 결과표의 제품 Total → 양산구분 Total → 전체 합계로 갈수록 짙어진다.
    "SURFACE_PRODUCT_TOTAL": "#F0F1F2",
    "CLASSIFICATION_PRODUCT_TOTAL": "#DDE0E3",
    "SURFACE_PRODUCTION_TOTAL": "#E2E4E7",
    "CLASSIFICATION_PRODUCTION_TOTAL": "#CCD0D4",
    "SURFACE_GRAND_TOTAL": "#D2D5D9",
    "CLASSIFICATION_GRAND_TOTAL": "#B9BEC4",
    # --------------------------------------------------------------------- 상태색
    # 확보 → 경고 → 부족 순으로 **휘도가 단조 감소**해야 한다. 그래야 흑백 출력과 색각
    # 이상에서도 심각도 순서가 읽힌다. 이전 팔레트는 경고(0.793)가 확보(0.660)보다 밝아
    # 순서가 거꾸로 읽혔다. 현재 값의 휘도는 0.660 → 0.414 → 0.236이고 세 색 모두 검은
    # 글자와 4.8:1 이상의 대비를 갖는다.
    "STATUS_SECURE": "#D4D4D8",
    "STATUS_WARNING": "#FB923C",
    "STATUS_SHORTAGE": "#F43F5E",
    # ------------------------------------------------------------- 연간 Total 열 면색
    # 월 칸과 같은 표 안에 있지만 성격이 다르다는 것을 색으로만 알린다. 테두리를 더하면
    # 월 칸 격자와 경쟁해 표가 시끄러워진다. 면색 대비는 월 칸 대비 1.05:1 로 얕게 둔다 —
    # 짙게 하면 합계 열이 본문보다 먼저 읽힌다.
    "SURFACE_YEAR_TOTAL": "#EFF1F3",
    # ------------------------------------------------------------------ 과거 구간 면색
    # Past Data 로 채운 달의 열 바탕. 그 열의 값은 DB 계산 결과가 아니라 입력해 둔 지난
    # 이력이라 GAP 도 적지 않는다 — 면색이 그 경계를 말한다.
    #
    # **한 단계 눌러 만든 짝이다.** 월 칸은 줄무늬(SURFACE·SURFACE_SUBTLE)와 연간 Total 로
    # 이미 세 가지 면을 쓰므로, 과거 전용 색 하나를 덧칠하면 그 안의 위계가 사라진다. 각
    # 바탕색마다 대응하는 어두운 짝을 두어 줄무늬와 합계 칸이 과거 구간에서도 그대로 읽힌다.
    # 흰 면 대비 1.23:1 로 띠의 경계가 보이면서 본문 글자와는 12:1 이 넘어 값 가독성은 그대로다.
    "SURFACE_PAST": "#E3E8EF",
    "SURFACE_PAST_SUBTLE": "#DEE3EB",
    "SURFACE_PAST_YEAR_TOTAL": "#D3D9E2",
    # ------------------------------------------------------------ 공정 Capa 상세 묶음 면
    # 공정 Capa 상세 맨 위 요약 표의 [공급](총보유·가용)과 [수요](소요대수·제품 행) 묶음을 가르는
    # 옅은 면이다. 판정 묶음은 기존 `SURFACE`·`SURFACE_CLASSIFICATION` 을 쓴다. `*_SURFACE` 는 월
    # 칸, `*_CLASSIFICATION` 은 라벨 칸이고 라벨 칸이 한 단 짙다(분류 칸 음영과 같은 층 방향).
    # **판정·일정 색으로 읽히지 않아야 한다** — 상태색·Qual 확정색·실행 증감 면색과 정상 시야
    # ΔE 6 이상, 공급↔수요는 ΔE 3 이상 떨어진 채도 낮은 두 계열(파랑·모래)이고 그 위 `TEXT` 는
    # 14:1 이상이다(`tests/test_design_tokens.py` 가 거리와 층 방향을 고정한다).
    "SUMMARY_SUPPLY_SURFACE": "#EBF2FC",
    "SUMMARY_SUPPLY_CLASSIFICATION": "#DFEAFC",
    "SUMMARY_DEMAND_SURFACE": "#F9F0E1",
    "SUMMARY_DEMAND_CLASSIFICATION": "#F3E4C8",
    # ------------------------------------------------------------------ 증감 표기색
    # 선행 반영 전후의 차이를 값 위에 작게 적을 때 쓴다. 좋고 나쁨이 아니라 방향 표시라
    # 상태색(확보·경고·부족)을 재사용하지 않는다 — 재사용하면 계획이 늘어난 달이 그대로
    # "부족" 으로 읽힌다. 증감 글자는 12px 이라 4.5:1 이 기준이고, 흰 면뿐 아니라 가장
    # 어두운 면인 과거 연간 Total(#D3D9E2) 위에서도 넘겨야 한다 — 증가색을 #B45309 에서
    # 옮긴 것이 그래서다(그 면에서 3.54:1 이었다).
    "DELTA_INCREASE": "#A14100",
    "DELTA_DECREASE": "#1D4ED8",
    # 선행 입고 실적을 Density 칸 오른쪽 끝, 값과 같은 높이에 적는 글자색. 검정이다(2026-10-07
    # 사용자 결정). 값(`TEXT`)과는 색이 아니라 **크기(12px)·자리(오른쪽 끝)로만** 갈린다 — 값 위
    # 선행 B/O 증감과 같은 띠에 서지 않으므로 증감색과 갈릴 까닭도 없다. 12px 글자라 4.5:1 이
    # 기준이고, 글자가 서는 월 칸 면(흰 면·줄무늬·과거 구간 둘) 모두에서 넘는다(가장 어두운 과거
    # 구간 줄무늬 #DEE3EB 위 16.3:1). 연간 Total 칸에는 적지 않는다.
    "ADVANCE_SHIPMENT_TEXT": "#000000",
    # --------------------------------------------------------------- 실행 증감 면색
    # 확보율 보정으로 확보율이 줄거나 늘어난 **구간 자체**를 칠하는 면색이다. 위의
    # `DELTA_*` 는 값 위에 작게 적는 **글자색**이라 역할이 다르고, 면색으로 쓰면 막대 안에서
    # 글자보다 무거워진다. 두 이름을 나눠 두는 이유가 그것이다.
    #
    # 이 면들은 막대 트랙(BAR_TRACK) 위에 얹히므로 거기서 먼저 떨어져야 한다.
    #   감소 pink-300  : 트랙 1.43:1 · 부족막대 2.02:1 · 검은 글자 9.77:1
    #   증가 lime-500  : 트랙 1.56:1 · 확보막대 1.34:1 · 검은 글자 8.97:1
    # 더 밝은 lime-400(#A3E635)은 「밝은 연두」에 가깝지만 휘도가 `STATUS_SECURE` 와 1.02:1 로
    # 사실상 같다 — 확보 상태 막대 옆에 붙으면 흑백·색각이상에서 경계가 사라진다.
    # 상태색 3종의 휘도 단조 검사와는 무관하다(그 검사는 `STATUS_*` 셋만 본다).
    "DELTA_AREA_DECREASE": "#F9A8D4",
    "DELTA_AREA_INCREASE": "#84CC16",
    # 가로막대의 바탕 트랙. 막대 길이 눈금(80~150%)의 전체 구간을 보여준다. 표 머리글·
    # 스크롤바 트랙과 값이 비슷하지만 역할이 다르므로 별도 토큰이다.
    # 트랙이 먼저 셀 면(SURFACE)에서 분리돼야 눈금 구간이 보인다: 대비 1.27:1.
    # 그 위의 "확보" 막대(STATUS_SECURE)와는 1.17:1 뿐이라 면색만으로는 부족하고,
    # 막대 테두리(LINE, 트랙 대비 8.25:1)가 BAR_OUTLINE_WIDTH_PX 굵기로 경계를 만든다.
    "BAR_TRACK": "#E1E5EA",
    # --------------------------------------------------------- Dynamic Capa 계열색
    # 표준 → 실효 → 실적으로 갈수록 밝아지는 단계 비교용이며 상태 판정과는 무관하다.
    "SERIES_STANDARD": "#3F3F46",
    "SERIES_EFFECTIVE": "#A1A1AA",
    "SERIES_ACTUAL": "#71717A",
    # ------------------------------------------------------------------ 재공 격자색
    # 색상(계열)이 뜻을 나른다 — 무채색은 양, 파랑은 유입, 초록은 충족, 빨강은 부족,
    # 보라는 「알 수 없음」이다. 계열은 그대로 두고 **명도·채도만** 옮겼다.
    # 옛 값은 적록색약에서 `유입`(#60A5FA)과 `표준 미설정`(#A78BFA)이 ΔE 0.3 으로
    # 사실상 같은 색이었다 — 범례가 있어도 두 칸을 가를 수 없다.
    "WIP_HELD": "#A2A2A2",
    "WIP_INFLOW": "#68ABEE",
    "WIP_FLOW_MET": "#01D587",
    "WIP_FLOW_SHORT": "#F6636B",
    "WIP_FLOW_UNSET": "#9F78DD",
    # ----------------------------------------------------------- 설비 생애주기 상태
    # `EQUIPMENT_STATUSES` 9종 전부에 색을 준다. 명시 scale 없이 Altair 에 넘기면
    # config.toml 의 chartCategoricalColors 4색을 순환해 5~9번째 상태가 앞의 것과 같은
    # 색으로 그려진다. 종료된 두 상태는 무채색으로 눌러 진행 중인 상태와 구분한다.
    #
    # **계열은 뜻이고 명도·채도는 구분 수단이다.** 파랑=앞으로 올 것, 주황=하는 중,
    # 초록=쓸 수 있음, 노랑=멈출 것, 보라=자리를 비울 것, 청록=세워 둔 것, 빨강=못 씀. 옛 값은
    # 파스텔이라 적록색약에서 `입고 예정`(#93C5FD)과 `반출/이설 예정`(#C4B5FD)이 ΔE 0.5 로
    # 사실상 같은 색이었다. 파랑과 보라는 적록색약에서 같은 쪽으로 무너져 색상으로는 못
    # 가르므로 남는 지렛대는 명도뿐이다 — 계열을 지키면서 밝기를 벌렸다.
    #
    # **9종은 색만으로 완전히 가를 수 있는 수를 넘는다.** 색각이상 하한(ΔE 6)은 넘었지만
    # 정상 시야 권장선(15)에는 못 미친다. 범례와 라벨이 함께 있어야 뜻이 전해진다.
    # `tests/test_categorical_palettes.py` 가 이 거리를 고정한다.
    "EQUIPMENT_STAGE_COLORS": {
        "입고 예정": "#788EDD",
        "셋업 진행중": "#D88F4E",
        "가용": "#7BCA8A",
        "정지 예정": "#D4B122",
        "반출/이설 예정": "#C0A2F5",
        "보관 설비": "#56B1C3",
        "운영 비가동": "#CA7055",
        "정지": "#909090",
        "반출/이설 완료": "#717171",
    },
    # ---------------------------------------------------------- 제품별 비중 도넛
    # HOME `제품별 비중` 행의 제품색. **색은 제품을 따라간다** — 칸 번호는 화면 전체에서 한 번
    # 정하므로(`services/product_share.assign_product_slots`) 같은 제품은 모든 도넛에서 같은
    # 색이다. 그래서 읽는 사람은 **서로 떨어진 도넛끼리도** 색으로 제품을 맞춘다 — 한 도넛 안의
    # 이웃 조각만이 아니라 **모든 쌍**이 갈려야 한다(빠진 제품이 있으면 떨어진 칸도 맞닿는다).
    #
    # 여섯 색과 `기타` 회색은 라이트·다크 모두 전 쌍 색각이상 ΔE ≥ 8.9·정상 시야 ≥ 15.6 이다.
    # 계열(파랑·장미·초록·보라·하늘·자주)을 30° 이상 벌려 명도만 다른 같은 계열 둘이 서로 다른
    # 제품으로 읽히는 일이 없다. 이 Figure 의 판정색(`경고`·`부족`)과 실행 증감 면색
    # (`DELTA_AREA_*`)과는 정상 시야 ΔE ≥ 11 이라 제품 조각이 판정·증감으로 읽히지 않는다 —
    # 기준 팔레트의 주황·빨강·노랑이 거기서 걸려 빠졌다. `tests/test_categorical_palettes.py`
    # 가 이 거리를 고정한다. 하늘·장미는 바탕 대비 3:1 아래라 범례 글자·hover 가 함께 뜻을 나른다.
    "PRODUCT_SHARE_COLORS": (
        "#0154C6",
        "#D17698",
        "#5F8B29",
        "#9477FB",
        "#4ABCE9",
        "#812489",
    ),
    # 여섯을 넘어 접힌 제품의 `기타` 조각. 계열이 없는 회색이다. 밝은 `확보` 막대색
    # (STATUS_SECURE)과는 ΔE 36 으로 떨어져 판정색으로 읽히지 않는다.
    "PRODUCT_SHARE_OTHER": "#656565",
    # 도넛 조각 안 비중 글자(20% 넘는 조각 — `product_share.share_label`)의 색. 제품색과 같은
    # 차례이고 조각마다 흰 글자 · 검은 글자 가운데 대비가 큰 쪽이다(모두 4.5:1 이상 —
    # `tests/test_product_share.py`).
    "PRODUCT_SHARE_LABEL_INKS": (
        "#FFFFFF",
        "#111111",
        "#111111",
        "#111111",
        "#111111",
        "#FFFFFF",
    ),
    "PRODUCT_SHARE_OTHER_INK": "#FFFFFF",
    # HOME 새 화면 제품 비중 단계 색(2026-12-13 보드 답 home-share 가) — 지금 앱
    # `PRODUCT_SHARE_*` 는 그대로. 같은 차례(파랑 · 장미 · 초록 · 보라 · 하늘 · 자주)이고
    # 「기타」 는 `PRODUCT_SHARE_OTHER` 를 함께 쓴다. 모든 쌍 색각 ΔE ≥ 8 · 정상 ≥ 15 · 바탕 대비
    # 3:1 · 조각 글 4.5:1(`tests/test_categorical_palettes.py` · `tests/test_product_share.py`).
    "HOME_SHARE_COLORS": ("#0A54AF", "#D16B9D", "#2F9048", "#7B57F1", "#0996D6", "#7D2780"),
    "HOME_SHARE_LABEL_INKS": ("#FFFFFF", "#111111", "#111111", "#FFFFFF", "#111111", "#FFFFFF"),
    # Qual 일정의 진행 상태. 계획 → 확정 → 완료로 갈수록 짙어지고 지연만 경고색이다.
    "QUAL_CONFIRMATION_COLORS": {
        "계획": "#CBD5E1",
        "확정": "#93C5FD",
        "완료": "#86EFAC",
    },
    # ------------------------------------------------------------- Space 배치도 전용
    # FAB 도면은 zinc 계열이 아니라 자체 blue-grey 를 쓴다. 도면 관례에 맞춘 의도적인
    # 하위 팔레트이며 표·차트와 섞어 쓰지 않는다.
    "SPACE_CANVAS": "#F7F8FA",
    "SPACE_BORDER": "#59636E",
    "SPACE_TEXT": "#20262E",
    "SPACE_LABEL_TEXT": "#69727C",
    "SPACE_GRID": "#E5E8EB",
    # FAB 도면 층 블록의 기본 면(색 키를 고르지 않은 블록). 캔버스보다 한 단 짙다.
    "SPACE_BLOCK_FILL": "#E7EDF2",
    # 비활성 층 블록(사유는 직접 적은 글)의 면. 기본 블록 면보다 옅은 회색이고 그 위에 영역
    # 빗금 무늬(`#sle-hatch`)와 TEXT_MUTED 사유 글자가 선다(TEXT_MUTED·SPACE_TEXT 모두 4.5:1 이상).
    "SPACE_BLOCK_OFF_FILL": "#F0F1F3",
    # Space 도면 요소 이름표의 「글자 색」. 키는 영역 색 키(`floor_layout_mark.MARK_COLOR_KEYS`)와
    # 같고 계열도 같다 — 영역 면색(제품별 비중 색)은 하늘·장미·보라가 흰 면 대비 2.2~3.6:1 이라
    # 글자로는 흐려 계열은 두고 명도만 내렸다. 이름표 글자에는 SURFACE 테두리가 둘러지므로 그 면이
    # 기준이고, 캔버스·층 블록 면 위에서도 모두 4.5:1 이상이다(`tests/test_design_tokens.py`).
    "SPACE_MARK_TEXT_COLORS": {
        "blue": "#0154C6",
        "rose": "#A8385F",
        "green": "#46681E",
        "violet": "#6544D6",
        "sky": "#0A6C93",
        "gray": "#5C5C5C",
    },
    # Space 호기 상자의 면·글자(2026-10-16 사용자 결정). 상태 9색(`EQUIPMENT_STAGE_COLORS`)은 도면
    # 채우기에서 빠지고, 고른 「색 기준」 그룹의 색 → 보관 검정 → 지연 빨강이 면을 칠한다(위가
    # 진다, 지연이 이긴다). 글자는 「검정」 `#111111`·「흰색」 `#FFFFFF` 이고 모든 면·글자 짝이
    # 4.5:1 이상이다 (`tests/test_design_tokens.py`). 키는 공정구분
    # 그룹(`equipment_contract.LINE_TYPE_GROUPS`)이다. TEST 는 연한 남색에 검정 글자이고, 다른
    # 다섯 그룹·기본·보관·지연 면과 정상 시야·색각이상 모두 갈린다.
    "SPACE_LINE_TYPE_FILLS": {
        "물류": "#DCCFF7",
        "FRONT": "#F1E4C6",
        "PKG": "#CBE7F7",
        "MI": "#7B4F2C",
        "TEST": "#7F96D4",
        "FDY": "#D5F0B5",
    },
    "SPACE_LINE_TYPE_INKS": {
        "물류": "#111111",
        "FRONT": "#111111",
        "PKG": "#111111",
        "MI": "#FFFFFF",
        "TEST": "#111111",
        "FDY": "#111111",
    },
    # 그룹이 없거나 체크를 끈 호기의 기본 면(회색에 검정 글자).
    "SPACE_UNIT_DEFAULT_FILL": "#D1D5DB",
    "SPACE_UNIT_DEFAULT_INK": "#111111",
    # 보관유무 Y — 검정 면에 회색 글자. 체크와 무관하다.
    "SPACE_UNIT_STORAGE_FILL": "#161616",
    "SPACE_UNIT_STORAGE_INK": "#A3A3A3",
    # 반입·Qual 지연 구간 — 빨강 면에 흰 글자. 다른 화면의 지연색(STATUS_WARNING)과 따로다.
    "SPACE_UNIT_DELAY_FILL": "#C81E1E",
    "SPACE_UNIT_DELAY_INK": "#FFFFFF",
    # 투자Capa 그룹 — 숫자 차례로 청록 7단(작은 값 → 큰 값). 두 테마가 같은 값이다.
    "SPACE_CAPA_RAMP": (
        "#D7F2EE",
        "#A9E1D9",
        "#74C9BE",
        "#3EA99D",
        "#187A70",
        "#11665E",
        "#0A4742",
    ),
    "SPACE_CAPA_RAMP_INKS": (
        "#111111",
        "#111111",
        "#111111",
        "#111111",
        "#FFFFFF",
        "#FFFFFF",
        "#FFFFFF",
    ),
    # 상자 테. 반입 전(실물 없음)은 주황 점선, 반출/이설 예정은 노랑 실선이다. 노랑은 밝은 캔버스
    # 위에서 혼자 1.8:1 이라 짙은 테(`SPACE_RING_EXIT_OUTLINE`)를 한 겹 두른다 — 테 색은 캔버스와
    # 3:1 이상이다.
    "SPACE_RING_PRE_ARRIVAL": "#C2410C",
    "SPACE_RING_EXIT": "#EAB308",
    "SPACE_RING_EXIT_OUTLINE": "#713F12",
    # 미확인 「!」 표식(면·글자)과 정지 중 빗금.
    "SPACE_FLAG_FILL": "#B45309",
    "SPACE_FLAG_INK": "#FFFFFF",
    "SPACE_HATCH": "#4B5563",
    # 배치 편집기 정렬선(끌거나 놓는 것이 다른 호기·요소의 선에 붙을 때). 선택 테(강조색)·
    # 경고(빨강)와 갈리는 자홍이고 캔버스와 3:1 이상이다.
    "SPACE_GUIDE": "#DB2777",
    # 도형의 노란 모양 조절 손잡이(엑셀처럼, 2026-11-03). 밝은 캔버스 위 노랑은 혼자 3:1 이 안 돼
    # 테를 도면 글자색(SPACE_TEXT)으로 두른다 — 테가 캔버스와, 노랑이 테와 3:1 이상이다(대비 시험).
    "SPACE_ADJUST": "#F5B800",
    # 색 기준 「필요 단축」(2026-10-24 사용자 결정)의 단축 일수 구간 면·글자 — s(1–7일)·m(8–14일)·
    # l(15일 이상)·x(기한 지남). 시안의 따뜻한 세 단(호박 → 녹 → 짙은 갈색)이고 기한 지남은 자주다.
    # 글자 4.5:1·캔버스 대비 3:1(배지)이고, 반입 전 주황 테·반출 노랑 테·지연 빨강과 갈린다(결정 D12
    # — 켠 동안 지연·보관 면은 칠하지 않는다). 임박 테는 짙은 남색, 흐림은 단축 없는 호기의
    # 불투명도다.
    "SPACE_SHORT_FILLS": {"s": "#B7791F", "m": "#7C2D12", "l": "#3F1D0B", "x": "#7E22CE"},
    "SPACE_SHORT_INKS": {"s": "#111111", "m": "#FFFFFF", "l": "#FFFFFF", "x": "#FFFFFF"},
    "SPACE_SHORT_IMMINENT": "#0F172A",
    "SPACE_SHORT_DIM_OPACITY": "0.32",
    # 색 기준 「설비 상태」 · 「효율 차이」 의 면 · 글자색(부호 → 색). 상태 다섯과 차이 다섯은
    # 흑백에서도 밝기가 한 단씩 다르다. 상태 모름 · 판정 안 함은 빈 면에 글자색 빗금을 얹고,
    # 판정이 없는 호기(absent)는 캔버스 색이다. 들여다볼 설비의 굵은 테는 `SPACE_SHORT_IMMINENT`.
    "SPACE_LIVE_FILLS": {
        "run": "#A3C4B3",
        "idle": "#FBDC7E",
        "down": "#9C1A24",
        "pm": "#5C8FDF",
        "unknown": "#FFFFFF",
        "low2": "#74360A",
        "low1": "#C98A4E",
        "mid": "#D5D9DE",
        "high1": "#72B9F1",
        "high2": "#2468BE",
        "none": "#FFFFFF",
        "absent": "#F7F8FA",
    },
    "SPACE_LIVE_INKS": {
        "run": "#111111",
        "idle": "#111111",
        "down": "#FFFFFF",
        "pm": "#111111",
        "unknown": "#111111",
        "low2": "#FFFFFF",
        "low1": "#111111",
        "mid": "#111111",
        "high1": "#111111",
        "high2": "#FFFFFF",
        "none": "#111111",
        "absent": "#111111",
    },
    # 「호기 정보」 창 필터에 맞는 호기의 테(상자 밖, 선택 후광보다 바깥)와 맞지 않는 호기의 흐림
    # (2026-11-03 사용자 요청). 테는 남보라라 선택 후광(강조색)·반입 전 주황·반출 노랑·정렬선 자홍·
    # 겹침 빨강·필요 단축 임박 남색과 갈리고 캔버스와 3:1 이상이다(대비 시험). 흐림은 필요 단축
    # 흐림과 곱해진다.
    "SPACE_FILTER_RING": "#4F46E5",
    "SPACE_FILTER_DIM_OPACITY": "0.25",
    # ------------------------------------------------------------- Space 3D 보기 전용
    # 새 화면 「3D 보기」(`frontend/src/space3d/materials.ts`)의 클린룸 꼴 면 색 — 배경(안개도
    # 같은 색) · 에폭시 바닥과 격자 두 굵기 · 판넬 벽 · 걸레받이(벽 · 기둥 윗면도) · 천장 ·
    # 조명 띠 · 콘크리트 기둥 · 설비 받침 · 신호등 기둥과 꺼진 칸 · 문틀 · 셔터 · 문짝 · 잠긴
    # 통로 · 설비 이름판 바탕과 글자 · 색을 고르지 않은 바닥 칠 · 설비 금지 테 · 반구광 위 ·
    # 아래. 2D 도면 팔레트(SPACE_*)와 섞어 쓰지 않는다. 강조(통로 빛 · 강조 고리)와 바닥
    # 글자는 앱 토큰(ACCENT · ACCENT_TEXT · SPACE_TEXT)을 그대로 쓴다.
    "SPACE3D_BACKGROUND": "#D9DEE4",
    "SPACE3D_FLOOR": "#E6E9ED",
    "SPACE3D_FLOOR_GRID_MINOR": "#CDD3DA",
    "SPACE3D_FLOOR_GRID_MAJOR": "#AEB6C0",
    "SPACE3D_WALL": "#F1F3F5",
    "SPACE3D_SKIRTING": "#4B5159",
    "SPACE3D_CEILING": "#EEF0F3",
    "SPACE3D_LIGHT": "#FFFFFF",
    "SPACE3D_COLUMN": "#B3B6B9",
    "SPACE3D_PLINTH": "#3A3F46",
    "SPACE3D_POLE": "#5B626B",
    "SPACE3D_LAMP_OFF": "#C9CFD6",
    # 3D 신호등의 켜진 등(설비 상태 → 색). 면 색은 옅어 등으로는 꺼져 보인다.
    "SPACE3D_LAMP_ON": {
        "down": "#EF2B2B",
        "idle": "#F5B800",
        "run": "#16A34A",
        "pm": "#2F7BFF",
    },
    "SPACE3D_FRAME": "#5B6370",
    "SPACE3D_SHUTTER": "#A3ABB5",
    "SPACE3D_DOOR": "#C9CFD6",
    "SPACE3D_LOCKED": "#7D858F",
    "SPACE3D_PLATE": "#1E232A",
    "SPACE3D_PLATE_INK": "#F4F6F8",
    "SPACE3D_DECAL": "#59636E",
    "SPACE3D_KEEP_OUT_LINE": "#DC2626",
    "SPACE3D_HEMI_SKY": "#FFFFFF",
    "SPACE3D_HEMI_GROUND": "#AEB4BC",
    **_SPACE3D_THEME_FREE,
    # ------------------------------------------------------------- 설비 마스터 표
    # 가용설비 현황 설비 마스터 탭 표(Components v2)의 칸 표지. 색만으로 뜻을 싣지 않는다 — 바뀐
    # 칸은 오른쪽 위 삼각(MARK), 오류는 안쪽 테(LINE), 경고는 밑줄(WARN_LINE), 잠긴 칸은 커서·풍선이
    # 함께 간다. 면 위 본문 글자(TEXT)는 4.5:1, 표지 선은 그 면과 3:1 이상이다(대비 시험).
    "GRID_CHANGED_FILL": "#FEF3C7",
    "GRID_CHANGED_MARK": "#B45309",
    "GRID_ERROR_FILL": "#FFE4E6",
    "GRID_ERROR_LINE": "#E11D48",
    "GRID_WARN_LINE": "#B45309",
    "GRID_LOCK_FILL": "#F1F2F4",
    "GRID_SCENARIO_HEAD": "#DFF1EE",
    # 배치 칸 머리(설비 시나리오 2단계 S3 — 공식은 공식 배치, 가정은 그 시나리오에만). 시나리오
    # 머리(청록)와 갈리는 옅은 남색이고 「배치」 꼬리표 글자가 함께 간다.
    "GRID_LAYOUT_HEAD": "#EEF0FA",
    "GRID_SELECTED_FILL": "#E6F4F2",
    "GRID_NEW_FILL": "#F0FDFA",
    # 범용 편집 그리드 찾기 일치 칸 면(지금 일치는 경고 테가 함께 간다). 본문 글자·흐린 글자
    # 4.5:1 이상(대비 시험).
    "GRID_MATCH_FILL": "#FEF9C3",
    # ------------------------------------------------------------------ 스크롤바 색
    "SCROLLBAR_TRACK": "#ECEEF1",
    "SCROLLBAR_THUMB": "#8F9399",
    "SCROLLBAR_THUMB_HOVER": "#686D73",
    "SCROLLBAR_THUMB_ACTIVE": "#52565C",
}

# 다크 팔레트. 이름은 라이트와 **정확히 같아야** 한다(검사가 고정한다).
_DARK: Final[dict[str, Any]] = {
    # 면. 페이지가 가장 어둡고 카드가 그 위에 뜬다 — **라이트와 방향이 반대다.**
    "SURFACE": "#1C1C21",
    "SURFACE_PAGE": "#131316",
    "SURFACE_SUBTLE": "#212127",
    "SURFACE_CLASSIFICATION": "#26262D",
    "SURFACE_CLASSIFICATION_GROUP": "#303039",
    "HEADER_BACKGROUND": "#2B2B33",
    "HEADER_BAR": "#191920",
    "BORDER": "#35353E",
    "BORDER_STRONG": "#6B6B78",
    "TEXT": "#E9E9EC",
    "TEXT_MUTED": "#9B9BA6",
    # 격자·막대 테두리. 면에서 떨어져야 하므로 **극이 반대가 된다**(어두운 선 → 밝은 선).
    "LINE": "#C6C6CE",
    # teal-700 은 어두운 면에서 3:1 을 못 넘는다. 한 단계 올린다.
    "ACCENT": "#2DD4BF",
    # 밝게 올린 강조색 위에서 흰 글자는 1.9:1 이다. 페이지 바탕색으로 글자를 뒤집는다(10:1).
    "ACCENT_TEXT": "#131316",
    "PENDING_MARK": "#F0B37A",  # `[theme.dark]` 의 `orangeColor`
    # 알림 단계 넷 — `[theme.dark]` 의 `grayColor` · `orangeColor` · `blueColor` · `redColor`.
    "ALERT_INFO": "#9B9BA6",
    "ALERT_CHECK": "#F0B37A",
    "ALERT_ACTION": "#9DB8FF",
    "ALERT_ERROR": "#FB7185",
    # 메인 심볼 가운데 다이. 밝은 테마와 같은 입장 화면 `die-warn` 이다.
    "BRAND_DIE_WARM": "#D29A3A",
    # 합계 3단도 위로 갈수록 밝다. 같은 방향을 유지하면 합계 행이 배경에 가라앉는다.
    "SURFACE_PRODUCT_TOTAL": "#26262C",
    "CLASSIFICATION_PRODUCT_TOTAL": "#33333C",
    "SURFACE_PRODUCTION_TOTAL": "#2F2F37",
    "CLASSIFICATION_PRODUCTION_TOTAL": "#3D3D47",
    "SURFACE_GRAND_TOTAL": "#3A3A44",
    "CLASSIFICATION_GRAND_TOTAL": "#4A4A56",
    # --------------------------------------------------------------------- 상태색
    # **칸을 채우고 그 위에 `TEXT`(거의 흰색)가 얹히는 색이다.** 그래서 밝은 테마의 짝을
    # 그대로 쓸 수 없다 — 면이 밝으면 흰 숫자가 사라진다. 세 색 모두 흰 글자와 4.5:1
    # 이상이어야 하고, 그 상한이 휘도를 좁은 띠 안에 가둔다.
    #
    # 그 띠 안에서 **채도가 유일하게 남은 채널**이다. 처음에 밝은 테마 색을 캔버스 쪽으로
    # 섞어 만들었더니 휘도와 채도를 한꺼번에 눌러, 세 색이 서로 구분되지 않았다 —
    # 경고↔부족의 색각이상 OKLab ΔE 가 4.3 으로 바닥(6.0)마저 밑돌았고 세 쌍 모두
    # 정상시야 바닥(15)에 못 미쳤다. 히트맵은 이 셋을 나란히 놓고 읽는 화면이라
    # 「면 대 바탕」이 아니라 **「면 대 면」**이 맞는 잣대다.
    #
    # 지금 값은 휘도를 유지한 채 채도만 끌어올려 다시 잡은 것이다(제약 안에서 전수 탐색):
    #   색각이상 ΔE 최악 9.8 (목표 8.0) · 정상시야 ΔE 최악 15.4 (바닥 15.0)
    #   흰 글자 대비 확보 4.52 · 경고 4.63 · 부족 7.73
    # 휘도 단조 감소(확보 > 경고 > 부족)는 그대로다. 숫자는 손으로 고치지 말고
    # `tests/test_design_tokens.py` 의 분리 검사를 다시 돌려 얻는다 — 그 검사는 두 팔레트를
    # 모두 본다.
    "STATUS_SECURE": "#69696B",
    "STATUS_WARNING": "#B04700",
    "STATUS_SHORTAGE": "#8F0040",
    "SURFACE_YEAR_TOTAL": "#232329",
    "SURFACE_PAST": "#242A34",
    "SURFACE_PAST_SUBTLE": "#282E39",
    "SURFACE_PAST_YEAR_TOTAL": "#2C333F",
    # 공정 Capa 상세 요약 표의 공급·수요 묶음 면. 같은 두 계열을 어두운 띠로 옮겼고 라벨 칸이 한 단
    # **밝다**(다크의 층 방향). 그 위 `TEXT` 는 11:1 이상이다.
    "SUMMARY_SUPPLY_SURFACE": "#1C2430",
    "SUMMARY_SUPPLY_CLASSIFICATION": "#243041",
    "SUMMARY_DEMAND_SURFACE": "#29241B",
    "SUMMARY_DEMAND_CLASSIFICATION": "#352D1F",
    # 증감 글자색은 어두운 면에서 읽혀야 하므로 라이트보다 밝은 짝으로 간다.
    "DELTA_INCREASE": "#FBBF24",
    "DELTA_DECREASE": "#7DA8FF",
    # 검정은 어두운 면에서 사라지므로 본문 글자색(`TEXT`)과 같은 값을 쓴다 — 값과는 크기·자리로만
    # 갈린다. 어두운 월 칸 면 모두에서 11.2:1 이상이다(12px 기준 4.5:1).
    "ADVANCE_SHIPMENT_TEXT": "#E9E9EC",
    "DELTA_AREA_DECREASE": "#F9A8D4",
    "DELTA_AREA_INCREASE": "#84CC16",
    "BAR_TRACK": "#31313A",
    # 계열색은 라이트에서 "짙을수록 기준" 이었다. 다크에서는 밝을수록 기준이 된다.
    "SERIES_STANDARD": "#D4D4D8",
    "SERIES_EFFECTIVE": "#71717A",
    "SERIES_ACTUAL": "#A1A1AA",
    "WIP_HELD": "#8C757B",
    "WIP_INFLOW": "#0063E2",
    "WIP_FLOW_MET": "#1FB252",
    "WIP_FLOW_SHORT": "#944126",
    "WIP_FLOW_UNSET": "#694B96",
    # 설비 상태 9종. 라이트와 같은 방법으로 골랐다 — 계열(뜻)은 고정하고 명도·채도만
    # 움직여 색각이상 하한을 넘기는 값 중 가장 덜 움직인 것. 다크 밴드가 좁아 라이트보다
    # 진하다. `tests/test_categorical_palettes.py` 가 거리를 고정한다.
    "EQUIPMENT_STAGE_COLORS": {
        "입고 예정": "#0856C0",
        "셋업 진행중": "#D37E07",
        "가용": "#0FAC4C",
        "정지 예정": "#947737",
        "반출/이설 예정": "#694B96",
        "보관 설비": "#2C8B9E",
        "운영 비가동": "#894745",
        "정지": "#747474",
        "반출/이설 완료": "#959595",
    },
    # 제품색. 라이트와 같은 여섯 계열을 어두운 바탕의 밝기 띠로 옮긴 것이다 — 같은 제품이 같은
    # 계열로 남는다. 전 쌍 색각이상 ΔE ≥ 9.0·정상 ≥ 15.9, 판정·증감색과 ≥ 14.
    "PRODUCT_SHARE_COLORS": (
        "#0C5BCD",
        "#C06789",
        "#5F8B29",
        "#9577FC",
        "#1097C2",
        "#913599",
    ),
    # 다크의 `확보` 막대(STATUS_SECURE #69696B)도 회색이라 밝은 쪽으로 옮겨 ΔE 22 로 벌린다.
    "PRODUCT_SHARE_OTHER": "#ACACAC",
    # 조각 안 비중 글자색 — 라이트와 같은 규칙(대비가 큰 쪽, 모두 4.5:1 이상). `기타` 는 밝은
    # 회색이라 검은 글자다.
    "PRODUCT_SHARE_LABEL_INKS": (
        "#FFFFFF",
        "#111111",
        "#111111",
        "#111111",
        "#111111",
        "#FFFFFF",
    ),
    "PRODUCT_SHARE_OTHER_INK": "#111111",
    # HOME 새 화면 제품 비중 단계 색 — 밝음과 같은 규칙에 iX 어둠 상태색과도 ΔE ≥ 10.
    "HOME_SHARE_COLORS": ("#435EE1", "#DB5392", "#5E912F", "#9781FF", "#0C9AC3", "#973AA4"),
    "HOME_SHARE_LABEL_INKS": ("#FFFFFF", "#111111", "#111111", "#111111", "#111111", "#FFFFFF"),
    "QUAL_CONFIRMATION_COLORS": {
        "계획": "#7C8899",
        "확정": "#5C9BE8",
        "완료": "#4FB980",
    },
    # FAB 도면. blue-grey 하위 팔레트를 어두운 쪽으로 옮긴다.
    "SPACE_CANVAS": "#141A21",
    "SPACE_BORDER": "#8C98A6",
    "SPACE_TEXT": "#DCE3EB",
    "SPACE_LABEL_TEXT": "#98A3B0",
    "SPACE_GRID": "#2A323C",
    "SPACE_BLOCK_FILL": "#1E2630",
    # 비활성 층 블록 면 — 캔버스에 가까운 어두운 회색.
    "SPACE_BLOCK_OFF_FILL": "#191E24",
    # 이름표 글자 색. 같은 계열을 어두운 면 위의 밝은 띠로 옮겼다(모든 면 위 6.3:1 이상).
    "SPACE_MARK_TEXT_COLORS": {
        "blue": "#79A7F7",
        "rose": "#EC8DB2",
        "green": "#94C46A",
        "violet": "#B5A0FF",
        "sky": "#58C4EC",
        "gray": "#B0B0B0",
    },
    # 호기 상자의 면·글자. 밝은 면은 명도를 한 단 내려 어두운 캔버스 위 눈부심을 줄였다(검정 글자
    # 대비 7 이상). 보관 검정은 캔버스와 1.2:1 이라 상자 테(`SPACE_BORDER`)가 모양을 그린다.
    "SPACE_LINE_TYPE_FILLS": {
        "물류": "#B9A5EC",
        "FRONT": "#D9C79F",
        "PKG": "#9CCBE8",
        "MI": "#8E5C35",
        "TEST": "#5A7DD4",
        "FDY": "#ADDB85",
    },
    "SPACE_LINE_TYPE_INKS": {
        "물류": "#111111",
        "FRONT": "#111111",
        "PKG": "#111111",
        "MI": "#FFFFFF",
        "TEST": "#111111",
        "FDY": "#111111",
    },
    "SPACE_UNIT_DEFAULT_FILL": "#9AA1AB",
    "SPACE_UNIT_DEFAULT_INK": "#111111",
    "SPACE_UNIT_STORAGE_FILL": "#000000",
    "SPACE_UNIT_STORAGE_INK": "#A3A3A3",
    "SPACE_UNIT_DELAY_FILL": "#C93434",
    "SPACE_UNIT_DELAY_INK": "#FFFFFF",
    "SPACE_CAPA_RAMP": (
        "#D7F2EE",
        "#A9E1D9",
        "#74C9BE",
        "#3EA99D",
        "#187A70",
        "#11665E",
        "#0A4742",
    ),
    "SPACE_CAPA_RAMP_INKS": (
        "#111111",
        "#111111",
        "#111111",
        "#111111",
        "#FFFFFF",
        "#FFFFFF",
        "#FFFFFF",
    ),
    "SPACE_RING_PRE_ARRIVAL": "#FB923C",
    "SPACE_RING_EXIT": "#FACC15",
    # 어두운 캔버스 위 노랑은 혼자 11.4:1 이라 짙은 테가 필요 없다 — 없음(None)이면 캔버스색이다
    # (`_complete`).
    "SPACE_RING_EXIT_OUTLINE": None,
    "SPACE_FLAG_FILL": "#F59E0B",
    "SPACE_FLAG_INK": "#111111",
    "SPACE_HATCH": "#E5E7EB",
    "SPACE_GUIDE": "#F472B6",
    # 어두운 캔버스 위 노랑은 혼자 3:1 을 넘는다(테는 밝은 도면 글자색).
    "SPACE_ADJUST": "#FACC15",
    # 어두운 캔버스에서는 밝은 쪽이 앞으로 나온다 — 모래 → 황갈 → 녹갈, 기한 지남은 연보라.
    "SPACE_SHORT_FILLS": {"s": "#E6D4B3", "m": "#B48364", "l": "#915846", "x": "#C4A5F5"},
    "SPACE_SHORT_INKS": {"s": "#111111", "m": "#111111", "l": "#FFFFFF", "x": "#111111"},
    "SPACE_SHORT_IMMINENT": "#F8FAFC",
    "SPACE_SHORT_DIM_OPACITY": "0.3",
    "SPACE_LIVE_FILLS": {
        "run": "#2B5B44",
        "idle": "#EDE0A8",
        "down": "#EC6059",
        "pm": "#62ADEE",
        "unknown": "#1B222B",
        "low2": "#F2C7A6",
        "low1": "#A5672F",
        "mid": "#3E434A",
        "high1": "#2F74A8",
        "high2": "#7DBDF0",
        "none": "#1B222B",
        "absent": "#141A21",
    },
    "SPACE_LIVE_INKS": {
        "run": "#FFFFFF",
        "idle": "#111111",
        "down": "#111111",
        "pm": "#111111",
        "unknown": "#FFFFFF",
        "low2": "#111111",
        "low1": "#FFFFFF",
        "mid": "#FFFFFF",
        "high1": "#FFFFFF",
        "high2": "#111111",
        "none": "#FFFFFF",
        "absent": "#FFFFFF",
    },
    # 어두운 캔버스에서는 밝은 남보라가 앞으로 나온다.
    "SPACE_FILTER_RING": "#818CF8",
    "SPACE_FILTER_DIM_OPACITY": "0.25",
    # Space 3D 보기 — 어두운 클린룸(바닥 · 벽 · 천장은 낮은 밝기, 조명 띠 · 문틀 · 신호등
    # 기둥은 밝게).
    "SPACE3D_BACKGROUND": "#14171C",
    "SPACE3D_FLOOR": "#23272E",
    "SPACE3D_FLOOR_GRID_MINOR": "#2F343C",
    "SPACE3D_FLOOR_GRID_MAJOR": "#414852",
    "SPACE3D_WALL": "#3A4049",
    "SPACE3D_SKIRTING": "#191C21",
    "SPACE3D_CEILING": "#2C3139",
    "SPACE3D_LIGHT": "#F3F7FF",
    "SPACE3D_COLUMN": "#61656B",
    "SPACE3D_PLINTH": "#14171B",
    "SPACE3D_POLE": "#7A828C",
    "SPACE3D_LAMP_OFF": "#59606A",
    "SPACE3D_LAMP_ON": {
        "down": "#FF5A5A",
        "idle": "#FFD24A",
        "run": "#35D07F",
        "pm": "#6AA5FF",
    },
    "SPACE3D_FRAME": "#7A8492",
    "SPACE3D_SHUTTER": "#5A626D",
    "SPACE3D_DOOR": "#4C545F",
    "SPACE3D_LOCKED": "#5E6670",
    "SPACE3D_PLATE": "#0E1115",
    "SPACE3D_PLATE_INK": "#E8ECF1",
    "SPACE3D_DECAL": "#9AA3AE",
    "SPACE3D_KEEP_OUT_LINE": "#F87171",
    "SPACE3D_HEMI_SKY": "#DCE3EE",
    "SPACE3D_HEMI_GROUND": "#3A3F47",
    **_SPACE3D_THEME_FREE,
    # 설비 마스터 표 칸 표지 — 어두운 면 위에서 같은 뜻(면은 낮은 밝기, 표지 선은 밝게).
    "GRID_CHANGED_FILL": "#3A2F12",
    "GRID_CHANGED_MARK": "#F0B37A",
    "GRID_ERROR_FILL": "#3D1A22",
    "GRID_ERROR_LINE": "#FB7185",
    "GRID_WARN_LINE": "#FBBF24",
    "GRID_LOCK_FILL": "#26262D",
    "GRID_SCENARIO_HEAD": "#173A35",
    "GRID_LAYOUT_HEAD": "#262A3D",
    "GRID_SELECTED_FILL": "#16332F",
    "GRID_NEW_FILL": "#132B28",
    "GRID_MATCH_FILL": "#37310F",
    # 손잡이는 누를수록 또렷해진다 — 다크에서는 밝아지는 쪽이다.
    "SCROLLBAR_TRACK": "#22222A",
    "SCROLLBAR_THUMB": "#55555F",
    "SCROLLBAR_THUMB_HOVER": "#71717C",
    "SCROLLBAR_THUMB_ACTIVE": "#8C8C98",
}


def _complete(palette: dict[str, Any], *, shortage_band_alpha: float) -> dict[str, Any]:
    """별칭과 계산값을 채운다. **손으로 옮겨 적지 않는다** — 원 토큰과 갈라진다.

    `shortage_band_alpha` 는 부족 달 세로 띠(`SHORTAGE_MONTH_BAND`)의 옅기다. 테마마다 다르다 —
    어두운 테마의 부족색(`STATUS_SHORTAGE`)은 짙은 자주라 밝은 테마와 같은 옅기면 어두운 면에
    묻힌다.
    """
    filled = dict(palette)
    # 모든 Figure 는 배경이 투명한 `st.container(border=True)` 안에 놓여 페이지 바탕 위에
    # 그려진다. 흰 면(SURFACE)을 쓰면 Figure 만 흰 사각형으로 뜬다.
    filled["CHART_CANVAS"] = palette["SURFACE_PAGE"]
    # 설비 일정의 진행 상태. 재공 격자의 충족·유입색과 같은 값을 써서 시각 언어를 맞춘다.
    filled["SCHEDULE_DONE"] = palette["WIP_FLOW_MET"]
    filled["SCHEDULE_PLANNED"] = palette["WIP_INFLOW"]
    # 지연만 경고색이다. 상태색을 바꾸면 여기도 함께 움직여야 한다.
    filled["QUAL_CONFIRMATION_COLORS"] = {
        **palette["QUAL_CONFIRMATION_COLORS"],
        "지연": palette["STATUS_WARNING"],
    }
    # 사이드바 네비게이션의 "지금 여기" 표시. 이 앱에서 그림자를 쓰는 유일한 자리다 —
    # 화면 어디에도 융기가 없기 때문에 사이드바에서만 쓰면 그 자체가 신호가 된다.
    # 링은 ACCENT 라 색이고, 그림자는 TEXT 라 깊이다. 둘을 한 토큰으로 합치지 않는다.
    filled["NAV_ACTIVE_RING"] = _with_alpha(palette["ACCENT"], 0.14)
    filled["NAV_SHADOW"] = _with_alpha(palette["TEXT"], 0.10)
    # HOME 버튼 위를 한 번 지나는 광택 띠. 면색이 아니라 **빛**이라 SURFACE 를 흐린다.
    filled["NAV_HOME_SHEEN"] = _with_alpha(palette["SURFACE"], 0.85)
    # 사이드바 「조회 조건」의 옅은 면 — 통합 조건 패널(시나리오·조회기간·공정 필터·주요공정
    # 히트맵)과 그 밑의 조건 카드. 그 위의 값 칸은 흰 필드(`SURFACE`)다. 다른 화면으로 가는 목록
    # 상자와 갈려 「지금 화면의 계산 조건」이라는 것을 면으로 말한다. 0.12 는 제안서 시안의
    # 세기다(2026-09-28 사용자: 해 보고 별로면 되돌린다).
    filled["NAV_CONTROL_TINT"] = _with_alpha(palette["ACCENT"], 0.12)
    # 기준선과 실적선 사이를 칠하는 옅은 면. `DELTA_AREA_*` 는 막대 트랙 위에 얹혀 트랙과
    # 구분돼야 하지만, 이 면은 선 두 개 사이를 채우기만 하면 되므로 같은 세기로 칠하면
    # 정작 읽어야 할 선이 면에 묻힌다.
    filled["GAP_AREA_SHORTFALL"] = _with_alpha(palette["DELTA_AREA_DECREASE"], 0.35)
    filled["GAP_AREA_SURPLUS"] = _with_alpha(palette["DELTA_AREA_INCREASE"], 0.35)
    # 공정 Capa 상세 결합 캔버스에서 공식 확보기준에 못 미친 달의 열 전체를 덮는 옅은 띠. 행 면
    # 위·칸 색 아래에 깔리고 요약 표부터 설비 일정 구획 끝까지 같은 달에 이어진다. 칸을 칠하는
    # 판정색과 같은 계열이라 「이 달이 부족」이 열로 읽힌다.
    filled["SHORTAGE_MONTH_BAND"] = _with_alpha(palette["STATUS_SHORTAGE"], shortage_band_alpha)
    # 반출/이설 예정 노랑의 짙은 테. 없는 테마(어둡게)는 캔버스색이라 바깥으로는 보이지 않는다.
    filled["SPACE_RING_EXIT_OUTLINE"] = (
        palette["SPACE_RING_EXIT_OUTLINE"] or palette["SPACE_CANVAS"]
    )
    # Space 보기 화면의 선택 후광(상자 밖 2px). 상호작용 표시라 강조색이다.
    filled["SPACE_RING_HALO"] = palette["ACCENT"]
    # 3D 보기 통로 빛 판의 세로 결 — 바닥에서 위로 옅어지는 물들임 판(강조색이 곱한다)의
    # 아래 · 가운데 · 위 마디.
    filled["SPACE3D_PORTAL_GLOW_STOPS"] = tuple(
        _with_alpha(palette["SPACE3D_TINT_MASK"], alpha) for alpha in (0.95, 0.45, 0.08)
    )
    return filled


_PALETTES: Final[dict[str, dict[str, Any]]] = {
    "light": _complete(_LIGHT, shortage_band_alpha=0.12),
    "dark": _complete(_DARK, shortage_band_alpha=0.3),
}


def palette_value(mode: str, name: str) -> Any:
    """**지정한 테마**의 값. 지금 실행의 테마가 아니라 고른 테마를 본다.

    테마 전환 버튼처럼 **반대 테마의 옷을 입어야 하는 자리**가 쓴다 — 어두운 화면에서는
    흰 알약에 검은 글자, 밝은 화면에서는 검은 알약에 흰 글자여야 배경에 묻히지 않는다.
    그 대비의 근거를 손으로 적은 색이 아니라 팔레트에 두기 위한 창구다.
    """
    return _PALETTES[mode][name]


if TYPE_CHECKING:
    # **런타임에는 만들어지지 않는다.** 값은 위 팔레트가 갖고, 여기서는 이름과 타입만
    # 알린다. `Final` 은 값 없이 쓸 수 없어 더미를 주는데, 이 블록이 실행되지 않으므로
    # 그 더미는 화면에 새지 않는다. 이름이 모듈에 없어야 `__getattr__` 이 불린다.
    ACCENT: Final[str] = ""
    ACCENT_TEXT: Final[str] = ""
    ADVANCE_SHIPMENT_TEXT: Final[str] = ""
    ALERT_ACTION: Final[str] = ""
    ALERT_CHECK: Final[str] = ""
    ALERT_ERROR: Final[str] = ""
    ALERT_INFO: Final[str] = ""
    BAR_TRACK: Final[str] = ""
    BORDER: Final[str] = ""
    BORDER_STRONG: Final[str] = ""
    BRAND_DIE_WARM: Final[str] = ""
    CHART_CANVAS: Final[str] = ""
    CLASSIFICATION_GRAND_TOTAL: Final[str] = ""
    CLASSIFICATION_PRODUCTION_TOTAL: Final[str] = ""
    CLASSIFICATION_PRODUCT_TOTAL: Final[str] = ""
    DELTA_AREA_DECREASE: Final[str] = ""
    DELTA_AREA_INCREASE: Final[str] = ""
    DELTA_DECREASE: Final[str] = ""
    DELTA_INCREASE: Final[str] = ""
    EQUIPMENT_STAGE_COLORS: Final[dict[str, str]] = {}
    GAP_AREA_SHORTFALL: Final[str] = ""
    GAP_AREA_SURPLUS: Final[str] = ""
    GRID_CHANGED_FILL: Final[str] = ""
    GRID_CHANGED_MARK: Final[str] = ""
    GRID_ERROR_FILL: Final[str] = ""
    GRID_ERROR_LINE: Final[str] = ""
    GRID_LAYOUT_HEAD: Final[str] = ""
    GRID_LOCK_FILL: Final[str] = ""
    GRID_MATCH_FILL: Final[str] = ""
    GRID_NEW_FILL: Final[str] = ""
    GRID_SCENARIO_HEAD: Final[str] = ""
    GRID_SELECTED_FILL: Final[str] = ""
    GRID_WARN_LINE: Final[str] = ""
    HEADER_BACKGROUND: Final[str] = ""
    HEADER_BAR: Final[str] = ""
    HOME_SHARE_COLORS: Final[tuple[str, ...]] = ()
    HOME_SHARE_LABEL_INKS: Final[tuple[str, ...]] = ()
    LINE: Final[str] = ""
    NAV_ACTIVE_RING: Final[str] = ""
    NAV_CONTROL_TINT: Final[str] = ""
    NAV_HOME_SHEEN: Final[str] = ""
    NAV_SHADOW: Final[str] = ""
    PENDING_MARK: Final[str] = ""
    PRODUCT_SHARE_COLORS: Final[tuple[str, ...]] = ()
    PRODUCT_SHARE_OTHER: Final[str] = ""
    PRODUCT_SHARE_LABEL_INKS: Final[tuple[str, ...]] = ()
    PRODUCT_SHARE_OTHER_INK: Final[str] = ""
    QUAL_CONFIRMATION_COLORS: Final[dict[str, str]] = {}
    SCHEDULE_DONE: Final[str] = ""
    SCHEDULE_PLANNED: Final[str] = ""
    SCROLLBAR_THUMB: Final[str] = ""
    SCROLLBAR_THUMB_ACTIVE: Final[str] = ""
    SCROLLBAR_THUMB_HOVER: Final[str] = ""
    SCROLLBAR_TRACK: Final[str] = ""
    SERIES_ACTUAL: Final[str] = ""
    SERIES_EFFECTIVE: Final[str] = ""
    SERIES_STANDARD: Final[str] = ""
    SHORTAGE_MONTH_BAND: Final[str] = ""
    SPACE3D_BACKGROUND: Final[str] = ""
    SPACE3D_CEILING: Final[str] = ""
    SPACE3D_CEILING_TILE: Final[dict[str, str]] = {}
    SPACE3D_COLUMN: Final[str] = ""
    SPACE3D_CONCRETE: Final[dict[str, str]] = {}
    SPACE3D_DECAL: Final[str] = ""
    SPACE3D_DOOR: Final[str] = ""
    SPACE3D_DOOR_LEAF: Final[dict[str, str]] = {}
    SPACE3D_FLOOR: Final[str] = ""
    SPACE3D_FLOOR_GRID_MAJOR: Final[str] = ""
    SPACE3D_FLOOR_GRID_MINOR: Final[str] = ""
    SPACE3D_FRAME: Final[str] = ""
    SPACE3D_HEMI_GROUND: Final[str] = ""
    SPACE3D_HEMI_SKY: Final[str] = ""
    SPACE3D_KEEP_OUT_LINE: Final[str] = ""
    SPACE3D_KEEP_OUT_STRIPE: Final[str] = ""
    SPACE3D_LAMP_OFF: Final[str] = ""
    SPACE3D_LAMP_ON: Final[dict[str, str]] = {}
    SPACE3D_LIGHT: Final[str] = ""
    SPACE3D_LOCKED: Final[str] = ""
    SPACE3D_PLATE: Final[str] = ""
    SPACE3D_PLATE_INK: Final[str] = ""
    SPACE3D_PLINTH: Final[str] = ""
    SPACE3D_POLE: Final[str] = ""
    SPACE3D_PORTAL_GLOW_STOPS: Final[tuple[str, ...]] = ()
    SPACE3D_SHADE: Final[str] = ""
    SPACE3D_SHEEN: Final[str] = ""
    SPACE3D_SHUTTER: Final[str] = ""
    SPACE3D_SHUTTER_SLAT: Final[dict[str, str]] = {}
    SPACE3D_SKIRTING: Final[str] = ""
    SPACE3D_SUN: Final[str] = ""
    SPACE3D_TINT_MASK: Final[str] = ""
    SPACE3D_WALL: Final[str] = ""
    SPACE3D_WALL_PANEL: Final[dict[str, str]] = {}
    SPACE_ADJUST: Final[str] = ""
    SPACE_BLOCK_FILL: Final[str] = ""
    SPACE_BLOCK_OFF_FILL: Final[str] = ""
    SPACE_BORDER: Final[str] = ""
    SPACE_CANVAS: Final[str] = ""
    SPACE_CAPA_RAMP: Final[tuple[str, ...]] = ()
    SPACE_CAPA_RAMP_INKS: Final[tuple[str, ...]] = ()
    SPACE_FILTER_DIM_OPACITY: Final[str] = ""
    SPACE_FILTER_RING: Final[str] = ""
    SPACE_FLAG_FILL: Final[str] = ""
    SPACE_FLAG_INK: Final[str] = ""
    SPACE_GRID: Final[str] = ""
    SPACE_GUIDE: Final[str] = ""
    SPACE_HATCH: Final[str] = ""
    SPACE_LABEL_TEXT: Final[str] = ""
    SPACE_LINE_TYPE_FILLS: Final[dict[str, str]] = {}
    SPACE_LINE_TYPE_INKS: Final[dict[str, str]] = {}
    SPACE_MARK_TEXT_COLORS: Final[dict[str, str]] = {}
    SPACE_RING_EXIT: Final[str] = ""
    SPACE_RING_EXIT_OUTLINE: Final[str] = ""
    SPACE_RING_HALO: Final[str] = ""
    SPACE_RING_PRE_ARRIVAL: Final[str] = ""
    SPACE_SHORT_DIM_OPACITY: Final[str] = ""
    SPACE_LIVE_FILLS: Final[dict[str, str]] = {}
    SPACE_LIVE_INKS: Final[dict[str, str]] = {}
    SPACE_SHORT_FILLS: Final[dict[str, str]] = {}
    SPACE_SHORT_IMMINENT: Final[str] = ""
    SPACE_SHORT_INKS: Final[dict[str, str]] = {}
    SPACE_TEXT: Final[str] = ""
    SPACE_UNIT_DEFAULT_FILL: Final[str] = ""
    SPACE_UNIT_DEFAULT_INK: Final[str] = ""
    SPACE_UNIT_DELAY_FILL: Final[str] = ""
    SPACE_UNIT_DELAY_INK: Final[str] = ""
    SPACE_UNIT_STORAGE_FILL: Final[str] = ""
    SPACE_UNIT_STORAGE_INK: Final[str] = ""
    STATUS_SECURE: Final[str] = ""
    STATUS_SHORTAGE: Final[str] = ""
    STATUS_WARNING: Final[str] = ""
    SUMMARY_DEMAND_CLASSIFICATION: Final[str] = ""
    SUMMARY_DEMAND_SURFACE: Final[str] = ""
    SUMMARY_SUPPLY_CLASSIFICATION: Final[str] = ""
    SUMMARY_SUPPLY_SURFACE: Final[str] = ""
    SURFACE: Final[str] = ""
    SURFACE_CLASSIFICATION: Final[str] = ""
    SURFACE_CLASSIFICATION_GROUP: Final[str] = ""
    SURFACE_GRAND_TOTAL: Final[str] = ""
    SURFACE_PAGE: Final[str] = ""
    SURFACE_PAST: Final[str] = ""
    SURFACE_PAST_SUBTLE: Final[str] = ""
    SURFACE_PAST_YEAR_TOTAL: Final[str] = ""
    SURFACE_PRODUCTION_TOTAL: Final[str] = ""
    SURFACE_PRODUCT_TOTAL: Final[str] = ""
    SURFACE_SUBTLE: Final[str] = ""
    SURFACE_YEAR_TOTAL: Final[str] = ""
    TEXT: Final[str] = ""
    TEXT_MUTED: Final[str] = ""
    WIP_FLOW_MET: Final[str] = ""
    WIP_FLOW_SHORT: Final[str] = ""
    WIP_FLOW_UNSET: Final[str] = ""
    WIP_HELD: Final[str] = ""
    WIP_INFLOW: Final[str] = ""
else:

    def __getattr__(name: str) -> Any:
        """지금 세션의 테마에 맞는 값을 돌려준다(PEP 562).

        모듈에 없는 이름일 때만 불리므로, 위의 치수·서체 상수는 여기까지 오지 않는다.
        """
        try:
            return _PALETTES[theme.current_mode()][name]
        except KeyError:
            raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None


# ------------------------------------------------------------------ 기술 상수
# 색이 아니라 "보이지 않게" 하는 값이다. 여기 두면 화면 코드의 rgba 리터럴 검사에 예외를
# 둘 필요가 없고, 같은 값을 손으로 다시 적다가 갈라지는 일도 없다.
TRANSPARENT: Final = "rgba(0, 0, 0, 0)"  # 격자·테두리 선을 지울 때
# Space 도면 위에 깔아 클릭·호버 표적으로 쓰는 마커. 눈에 띄지 않을 만큼만 칠한다.
# 알파를 바꾸면 Space 화면에서 동·층 클릭과 설비 호버가 살아 있는지 확인한다.
HIT_TARGET: Final = "rgba(255,255,255,0.01)"
# --------------------------------------------------------------- 첫 접속 입장 화면
# `components/intro_overlay` 의 색. **앱 테마와 상관없이 한 벌이다** — 웨이퍼 맵 위에 밝은 글자가
# 얹히는 어두운 장면이라 밝은 짝을 두지 않는다. 첫 프레임만 앱 바탕색(브라우저가 칠한 `stApp`
# 배경)에서 출발해 이 `surface` 로 어두워진다. 웨이퍼 다이 셋은 확보·경고·부족 순이고,
# Summary 막대의 상태색도 이 셋이다.
INTRO_PALETTE: Final[Mapping[str, str]] = MappingProxyType(
    {
        "surface": "#0F1013",
        "text": "#ECECEF",
        "muted": "#9A9CA6",
        "accent": "#5FB8AC",
        "track": "rgba(236, 236, 239, 0.12)",
        "button": "#ECECEF",
        "button-text": "#0F1013",
        "button-off-line": "rgba(236, 236, 239, 0.28)",
        "wafer": "#17191E",
        "die-idle": "#24272E",
        "die-ok": "#4FA79C",
        "die-warn": "#D29A3A",
        "die-short": "#D0644F",
        # Summary 요약 화면. 축 눈금 글자·차트 판의 면과 테두리·말풍선 바탕과 그림자.
        "faint": "#5E616B",
        "panel": "rgba(236, 236, 239, 0.035)",
        "panel-line": "rgba(236, 236, 239, 0.16)",
        "tip": "#1C1D22",
        "tip-shadow": "rgb(0 0 0 / 45%)",
        # 입장 화면 `Summary`(테두리만 있는 단추)의 테두리와 눌러 볼 때의 면.
        "ghost-line": "rgba(236, 236, 239, 0.45)",
        "ghost-hover": "rgba(236, 236, 239, 0.08)",
        # Summary 머리 줄 토글(선행 B/O·선행 입고·GAP)이 켜졌을 때의 면과 테두리 — 강조색을 옅게.
        "toggle-on": "rgba(95, 184, 172, 0.16)",
        "toggle-on-line": "rgba(95, 184, 172, 0.75)",
        # 선행 B/O 가 더한 몫 — 생산계획 선 아래 띠와 바뀐 시트 값의 물듦, 토글 표식. 확보(청록)·
        # 경고·부족 막대색과 GAP 부호색·제품 비중 여섯 색 어느 것과도 OKLab ΔE 16 이상 떨어진
        # 연보라다(2026-10-08 사용자 결정 — 강조색 청록을 쓰면 「확보」 막대와 헷갈렸다).
        "advance": "#F0ABFC",
        # GAP 증감 글자의 부호색. 앱 어두운 테마의 증감색(`DELTA_INCREASE`·`DELTA_DECREASE`)과 같은
        # 값이다 — HOME GAP 과 같은 방향을 같은 색으로 읽는다.
        "gap-up": "#FBBF24",
        "gap-down": "#7DA8FF",
    }
)
# ------------------------------------------------- Streamlit 프런트가 푼 차트 견본 값(새 서버)
# Streamlit 1.63 프런트가 config.toml 두 테마로 Plotly 「streamlit」 견본의 자리표시를
# 바꾸는 값을 지금 앱 화면에서 받아 적은 것이다. 새 서버(`api/figures.py`)는 Streamlit
# 프런트 없이 그림을 실으므로 이 값으로 견본을 굽는다 — 앱 위젯 색이 아니라 지금 그림
# 모습을 따라 하는 값이라 역할 토큰과 따로 둔다. 범주 색은 config.toml
# `chartCategoricalColors`, 바탕 · 테두리 · 제목은 같은 테마 팔레트 값이다.
_STREAMLIT_SEQUENTIAL_LIGHT: Final = (
    "#e4f5ff", "#c7ebff", "#a6dcff", "#83c9ff", "#60b4ff",
    "#3d9df3", "#1c83e1", "#0068c9", "#0054a3", "#004280",
)  # fmt: skip
_STREAMLIT_DIVERGING: Final = (
    "#7d353b", "#bd4043", "#ff4b4b", "#ff8c8c", "#ffc7c7",
    "#a6dcff", "#60b4ff", "#1c83e1", "#0054a3", "#004280",
)  # fmt: skip
STREAMLIT_CHART_THEMES: Final[Mapping[str, Mapping[str, Any]]] = MappingProxyType(
    {
        "light": MappingProxyType(
            {
                "categorical": ("#3F3F46", "#71717A", "#A1A1AA", "#D4D4D8"),
                "sequential": _STREAMLIT_SEQUENTIAL_LIGHT,
                "diverging": _STREAMLIT_DIVERGING,
                "increasing": "#29b09d",
                "decreasing": "#ff2b2b",
                "total": "#0068c9",
                "grid": "#e6eaf1",
                "faded": "#808495",
                "legend": "#262730",
                "background": _LIGHT["SURFACE_PAGE"],
                "faded_05": "rgba(24, 24, 27, 0.1)",
                "background_mix": "rgba(251, 252, 253, 1)",
                "border": _LIGHT["BORDER"],
                "heading": _LIGHT["TEXT"],
                "body": _LIGHT["TEXT"],
            }
        ),
        "dark": MappingProxyType(
            {
                "categorical": ("#D4D4D8", "#A1A1AA", "#71717A", "#52525B"),
                "sequential": tuple(reversed(_STREAMLIT_SEQUENTIAL_LIGHT)),
                "diverging": _STREAMLIT_DIVERGING,
                "increasing": "#7defa1",
                "decreasing": "#ffabab",
                "total": "#83c9ff",
                "grid": "#31333F",
                "faded": "#e6eaf1",
                "legend": "#fafafa",
                "background": _DARK["SURFACE_PAGE"],
                "faded_05": "rgba(233, 233, 236, 0.1)",
                "background_mix": "rgba(24, 24, 28, 1)",
                "border": _DARK["BORDER"],
                "heading": _DARK["TEXT"],
                "body": _DARK["TEXT"],
            }
        ),
    }
)
# ----------------------------------------------------------------------- 서체
# Windows 전용 서체 하나만 지정하면 비Windows 클라이언트에서 서체와 컬럼 폭이 함께
# 깨진다. 폴백 스택을 반드시 함께 넘긴다.
FONT_FAMILY: Final = "Noto Sans KR, Malgun Gothic, 'Apple SD Gothic Neo', sans-serif"
FONT_FAMILY_NUMERIC: Final = "Calibri, " + FONT_FAMILY
# 페이지 제목·상자 제목·큰 숫자(B 균형형, 2026-10-06 사용자 결정). 영문·숫자는 앱에 넣은 Archivo
# 부분 글꼴(`components/typography.py` 가 `@font-face` 로 등록 — 인쇄 가능한 ASCII 만 든다)이고,
# 한글은 그 뒤 `FONT_FAMILY` 로 떨어진다. 이름에 따옴표를 쓰지 않아 인라인 `style="..."` 에도
# 들어간다.
FONT_FAMILY_DISPLAY: Final = "CapaDisplay, " + FONT_FAMILY
# 증감(+-) 표기는 화면 어디에서나 이 한 크기를 쓴다. 표 칸 12, 막대 13, 세부수량 10 으로
# 갈려 있던 탓에 같은 뜻의 글자가 자리마다 달라 보였다.
DELTA_FONT_SIZE_PX: Final = 12
# --------------------------------------------------------------------- 화면 틀 세로 치수(rem)
# 머리 띠 높이 — 화면 탭 줄이 붙는 sticky 자리다(`app_header.SHELL_STYLE`).
HEADER_BAND_REM: Final = 3.75
# 본문 위 여백(`sidebar_style` 의 `stMainBlockContainer`) — 겹쳐 있는 머리 띠를 피하는 자리다.
MAIN_TOP_PADDING_REM: Final = 3.0
# Streamlit 1.63 본문 세로 블록의 요소 간격. 탭 줄 앞에는 늘 높이 0 인 테마 단추 iframe 한 칸이
# 서서, 탭 줄의 제자리(스크롤 0)는 본문 위 여백 + 이 간격이다. 그 제자리가 sticky 자리보다 아래면
# 스크롤을 처음 내리는 동안 탭 줄이 그 차이만큼 따라 올라갔다 붙었다(2026-11-02 사용자 요청 —
# 스크롤을 내릴 때 틀이 살짝 움직였다). `app_header` 가 탭 줄을 그 차이만큼 끌어올려 둘을
# 맞춘다(`PAGE_TABS_LIFT_REM`).
BLOCK_GAP_REM: Final = 1.0
PAGE_TABS_LIFT_REM: Final = HEADER_BAND_REM - MAIN_TOP_PADDING_REM - BLOCK_GAP_REM


def rem(value: float) -> str:
    """CSS 길이 글자(`3.0` → `3rem`, `-0.25` → `-0.25rem`)."""
    return f"{value:g}rem"


# --------------------------------------------------------------------- 표 치수
TABLE_HEADER_HEIGHT_PX: Final = 36
TABLE_ROW_HEIGHT_PX: Final = 27
# `st.data_editor`·`st.dataframe` 이 그리는 월별 격자의 행 높이. 위의 Plotly 표 행(27)과
# 그리는 엔진이 달라 값을 합치지 않는다 — 한쪽 밀도를 건드리면 다른 쪽까지 따라 움직인다.
# 편집 그리드의 행 높이. HOME 의 Plotly 표·증감 주석·B/N 막대 행 높이는 **이 값과 별개**다
# — 같이 올리면 월 축 정렬과 글자 기준선이 한꺼번에 어긋난다.
MONTH_GRID_ROW_HEIGHT_PX: Final = 30
MONTH_COLUMN_WIDTH_PX: Final = 100
SCROLLBAR_HEIGHT_PX: Final = 10
# 구획 제목과 그 시트 사이(제목 글줄 상자 아래 끝 → 시트 위 끝)와 구획 사이(앞 시트 아래 끝 → 다음
# 제목 글줄 상자 위 끝). HOME 대시보드 네 구획(Capa LOB 현황 · 계획 세부수량 · 주요공정 · 상세 B/N
# 공정)이 이 두 값만 쓴다(2026-11-02 사용자 요청 — 제목은 제 시트에 붙고 구획 사이는 일정하게).
# 제목→시트가 구획 사이보다 훨씬 좁아야 제목이 위 시트의 꼬리가 아니라 아래 시트의 머리로 읽힌다.
# 제목→시트는 `SCROLLBAR_HEIGHT_PX` 보다 좁힐 수 없다 — `Capa LOB 현황` 은 월 칸 가로 스크롤바가 그
# 틈에 선다(`home_dimensions.DASHBOARD_PANEL_TITLE_GAP_PX`).
SECTION_TITLE_SHEET_GAP_PX: Final = 10
SECTION_GAP_PX: Final = 24
OUTER_BORDER_WIDTH_PX: Final = 1.8
# 셀 사이를 나누는 얇은 격자선. 바깥 테두리·분기 경계보다 가늘어야 위계가 읽힌다.
GRID_LINE_WIDTH_PX: Final = 0.8
# 묶음(제품 그룹·구획)을 가르는 선. 격자선보다는 굵고 바깥 테두리보다는 가늘다.
GROUP_BORDER_WIDTH_PX: Final = 1.4
# 트랙 위에 얹히는 가로막대의 테두리. 면색만으로는 "확보" 막대와 트랙의 대비가
# 1.17:1 뿐이라 막대의 끝이 어디인지 이 선이 정한다. 격자선보다 굵어야 셀 안에서
# 막대가 격자에 묻히지 않는다.
BAR_OUTLINE_WIDTH_PX: Final = 1.0
# 막대의 값 쪽 끝(세로 막대의 위, 가로 막대의 오른쪽)을 둥글리는 반경. **막대 굵기로 등급을
# 고른다** — 같은 반경도 가는 막대에서는 머리 전체가 반원이 된다. 넓음(굵기 40px 이상)은
# 앱 테마 `baseRadius` 와 같은 8px, 좁음(20px 미만)은 Altair 두 곳이 이미 쓰던 3px, 그 사이가
# 5px 다. 색이 아니라 치수라 테마를 타지 않는다. 가로 격자·base 로 띄운 막대(상세 B/N·
# 주요공정 칸)에는 쓰지 않는다 — 네 모서리가 모두 둥근 알약이 된다.
BAR_CORNER_RADIUS_WIDE_PX: Final = 8
BAR_CORNER_RADIUS_MEDIUM_PX: Final = 5
BAR_CORNER_RADIUS_NARROW_PX: Final = 3
# Space FAB 층 블록에 고른 색(영역 색)의 옅기. 블록 면은 이 옅기로 캔버스(`SPACE_CANVAS`) 위에 미리
# 섞은 **불투명** 색이다(`opaque_mix`, 2026-10-07 사용자 결정 — 뒤의 도면·격자가 비치지 않는다).
# 0.38 은 반투명으로 칠하던 때의 옅기 그대로라 빈 캔버스 위에서는 색이 전과 같다.
SPACE_BLOCK_TINT_ALPHA: Final = 0.38


def bar_corner_radius(bar_width_px: float) -> int:
    """막대 굵기에 맞는 반경 등급. 40px 이상 넓음, 20px 이상 중간, 그 아래 좁음.

    막대 폭이 조회 기간(월·주 수)으로 바뀌는 차트가 쓴다. 폭의 비율 반경(`"15%"`)은 넓은
    막대에서 8px 를 훌쩍 넘어(넉 달 118px 막대에 17.7px, 실측) 쓰지 않는다.
    """
    if bar_width_px >= 40:
        return BAR_CORNER_RADIUS_WIDE_PX
    if bar_width_px >= 20:
        return BAR_CORNER_RADIUS_MEDIUM_PX
    return BAR_CORNER_RADIUS_NARROW_PX


CLASSIFICATION_MIN_WIDTH_PX: Final = 84
CLASSIFICATION_MAX_WIDTH_PX: Final = 220
CLASSIFICATION_TEXT_UNIT_PX: Final = 15
CLASSIFICATION_HORIZONTAL_PADDING_PX: Final = 36
# BigDataQuery 시뮬레이션 코드 목록 전용 치수. 위의 월별표 치수를 재사용하지 않는다 —
# 그쪽은 Plotly 표 밀도에 묶여 있어 월별표 행 높이를 조정하면 이 목록까지 함께 움직인다.
# 고정 px 높이여야 표 '안에서' 세로 스크롤이 생긴다. 높이를 주지 않으면 행 수만큼
# 페이지가 길어져 목록이 수천 행일 때 화면을 못 쓴다.
CATALOG_LIST_ROW_HEIGHT_PX: Final = 30
CATALOG_LIST_VISIBLE_ROWS: Final = 12
# 가로 스크롤이 시작되는 월 수. 상세표와 HOME 대시보드가 서로 다른 값을 쓴다.
# 두 화면의 밀도가 달라 지금은 유지하되, 같은 개념이므로 여기서 함께 보이게 둔다.
TABLE_MONTH_SCROLL_THRESHOLD: Final = 8
DASHBOARD_MONTH_SCROLL_THRESHOLD: Final = 10
