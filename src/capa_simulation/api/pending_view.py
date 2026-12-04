# Purpose: 새 서버 자리 상자 화면 값을 「연결 대기」 꼴로 내고 숨긴 구현 중 화면을 막는다.

"""자리 상자 화면(계획 D7 — 「자리만 · 원천이 붙을 때 처음 짓기」, 지우지 않음).

- **원천 미연결 화면**(Capa Chatbot · 효율 · UPEH · 수율 실적 · Dynamic Capa · 표준 대비 재공
  현황)은
  지금 화면의 「샘플 데이터」 를 끈 모습 — 제목(아이콘 `pending` · 풍선: 무엇이 붙으면 어떤 값이
  들어오는가) + 점선 자리 「<원천> 연결 대기」 — 을 낸다(`sample_data.render_pending_source` 와 같은
  글 · 같은 풍선 짜임). 합성 샘플 보기(스위치를 켠 모습)는 이번 판에 옮기지 않는다(가정 — D7).
- **모듈 화면 자리**(생산 진도 · 샘플 페이지 1 ~ 3)는 지금 화면 그대로다 — 점선 「모듈 화면 자리 ·
  모듈 연결 대기」 하나(`module_slot.render_module_slot_page`).
- **숨김 규칙은 서버도 막는다.** 운영 서버의 개발자가 아니면(`screen.unfinished` 를 못 하면) 구현 중
  화면(`PageSpec.unfinished` — 위 열 화면 모두)의 값을 내지 않고 403 과 멈춤 글(「개발자만 여는
  화면입니다」 + 「HOME 으로」 — 지금 `grade_ui.stop_unless`)을 낸다. 사이드바에서 빼는 것만으로는
  주소 · 탭 · 알림으로 연 길을 막지 못한다. 막힌 읽기는 감사 한 줄이다(`read_gate`).

글은 지금 화면 파일 · 부품의 글자 그대로를 옮겨 둔 것이다 — 화면 파일(`app_pages/…`)은 import 하면
화면을 그리므로 글을 옮겼고, 시험(`tests/test_web_wave_a.py`)이 원문과 맞댄다. 실적 셋은 지금
부품과 같은 지표 선언(`services.performance_actuals`)에서 짓는다.
"""

from __future__ import annotations

from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

PENDING_ICON: Final = "pending"
PENDING_SLOT_MIN_HEIGHT: Final = "72px"
MODULE_SLOT: Final = {
    "title": "모듈 화면 자리",
    "text": "모듈 연결 대기",
    "min_height": "max(360px, calc(100vh - 270px))",
    # 인쇄 높이 — 지금 `module_slot_html` 은 `slot_html` 의 처음 값(240px)을 쓴다.
    "print_min_height": "240px",
}
HOME_LINK_LABEL: Final = "HOME 으로"

# 원천 미연결 화면 — (제목, 원천, 들어올 값, 덧붙일 풍선). 지금 화면 파일 글자 그대로.
_PAGE_SOURCES: Final[dict[str, tuple[str, str, tuple[str, ...], str]]] = {
    "capa_chatbot": (
        "Capa Chatbot",
        "LLM API · Capa 데이터",
        (
            "**승인된 조회 도구** — 모델에 데이터를 재학습시키지 않고, 활성 시나리오와 "
            "계산 결과를 도구 호출로 읽게 합니다",
            "질문 → 도구 → 근거 표로 이어지는 **감사 가능한 경로**",
            "권한 범위 정의 — 사용자가 볼 수 없는 시나리오는 도구가 거부해야 합니다",
            "대화 저장 범위와 민감정보 마스킹 정책",
        ),
        "",
    ),
    "reference_integrity": (
        "표준 대비 실적 Capa",
        "실적 DB",
        (
            "일자 · 공정 · 제품 · Stack · WF 속성별 **실적 효율**과 **실적 UPEH**",
            "같은 분류의 **생산실적 수량**",
            "**계획시간 · 실가동시간 · Rundown 시간 · 설비 Down 시간** 분류 규칙 — "
            "이 분류가 곧 손실의 이름이 되므로 컬럼 매핑을 먼저 확정해야 합니다",
            "표준 Capa 는 지금처럼 활성 시나리오·리비전 스냅샷에서 옵니다",
        ),
        "그 값으로 표준 Capa 부터 실제 실적까지를 손실 한 칸씩 이어 붙이고, "
        "각 칸의 크기로 어느 하위 화면부터 봐야 하는지를 정합니다. "
        "공정 간 단위(WF 매 · CHIP/PKG Kea)가 달라 수량은 합산하지 않고 비율로 비교합니다.",
    ),
    "wip_status": (
        "표준 대비 재공 현황",
        "재공 실적 DB",
        (
            "**일자 · 공정 · STEP_SEQ · 제품정보** 단위의 보유 재공",
            "같은 단위의 **유입량**과 **Flow량** — 막대 세 개가 이 세 값입니다",
            "집계 시점(일 마감 기준)과 STEP 코드 매핑 규칙",
            "표준 가능량 기준선은 활성 시나리오와 설비 DB에서 이미 나옵니다 — "
            "재공 실적만 붙이면 됩니다",
        ),
        "",
    ),
}
# 실적 셋 — 화면 id → 지표 선언 이름(`services.performance_actuals`).
_METRIC_SCREENS: Final = {
    "actual_efficiency": "EFFICIENCY_METRIC",
    "actual_upeh": "UPEH_METRIC",
    "yield_actual": "YIELD_METRIC",
}
MODULE_SLOT_SCREENS: Final = (
    "production_progress",
    "production_sample_1",
    "production_sample_2",
    "production_sample_3",
)
PENDING_SCREENS: Final = (*_PAGE_SOURCES, *_METRIC_SCREENS)


def _metric_source(screen: str) -> tuple[str, str, tuple[str, ...], str]:
    """실적 셋 — 지금 `performance_actual_screen._render_pending_screen` 과 같은 글."""
    from capa_simulation.services import performance_actuals

    metric = getattr(performance_actuals, _METRIC_SCREENS[screen])
    return (
        f"{metric.name} 실적",
        metric.source,
        (
            f"생산계획년월 · 공정 · 양산구분 · 제품 · Stack 별 **{metric.actual_column}**",
            f"같은 분류의 **{metric.standard_column}** (Capa 기준정보에서 옴)",
            "우선순위 가중치로 쓸 **공통 환산 생산수량** — 단위가 다른 공정을 "
            "한 줄에 세우려면 반드시 필요합니다",
            "집계 구간(월 마감 시점)과 공정 코드 매핑 규칙",
        ),
        (
            "연결되면 계산할 것\n\n"
            f"- **Gap** = `{metric.gap_formula}` ({metric.gap_unit})\n"
            "- **상태** = 마지막 달 기준 연속 미달 개월. 0 정상 · 1~2 관찰 · 3 이상 개선 필요\n"
            "- **우선순위 점수** = `미달폭 × 영향 비중 × 연속 미달 가중`\n"
            "- **비율 집계** = 월별 비율의 평균이 아니라 생산수량 가중으로 다시 계산"
        ),
    )


def pending_tooltip(source: str, expects: tuple[str, ...], more_help: str) -> str:
    """제목 풍선 — 지금 `render_pending_source` 와 같은 짜임(붙으면 · 들어올 값 · 덧붙임)."""
    from capa_simulation.services.korean_particle import with_subject_particle

    arrives = f"{with_subject_particle(source)} 붙으면 아래 값이 이 자리에 들어옵니다."
    values = "\n".join(f"- {item}" for item in expects)
    return "\n\n".join(part for part in (arrives, values, more_help) if part)


def hidden(screen: str) -> bool:
    """이 요청에 숨긴 구현 중 화면인가 — 지금 `app.py` 의 `locked` 와 같은 판정. 숨겼으면 막힌 읽기
    감사 한 줄을 남긴다(`read_gate` — 끝 검토 R6)."""
    from capa_simulation.api import read_gate, shell_manifest

    spec = shell_manifest.screens_by_id().get(screen)
    return bool(spec and spec["unfinished"]) and read_gate.refused("screen.unfinished")


def stop_payload(screen: str) -> dict[str, Any]:
    """숨긴 화면의 멈춤 — 경고 한 줄 + 「HOME 으로」(지금 `grade_ui.stop_unless`)."""
    from capa_simulation.auth import grades

    return {
        "screen": screen,
        "stop": {
            "text": grades.stop_text("screen.unfinished", place="page"),
            "home": HOME_LINK_LABEL,
        },
    }


def payload(screen: str) -> dict[str, Any]:
    """자리 상자 화면 값 — 제목 · 자리 꼴 · 지문 덩이."""
    from capa_simulation.api import shell_manifest

    spec = shell_manifest.screens_by_id()[screen]
    # 화면 큰 제목은 「 (구현중)」 을 뗀 글이다(지금 `page_header` 가 꼬리를 배지로 뗀다 — 배지는
    # 그리지 않음).
    title = spec["tab_label"]
    if screen in MODULE_SLOT_SCREENS:
        texts = [MODULE_SLOT["title"], MODULE_SLOT["text"]]
        return {
            "screen": screen,
            "title": title,
            "kind": "module_slot",
            "slot": MODULE_SLOT,
            "blocks": {f"{screen}/title": {"items": [title]}, f"{screen}/body": {"items": texts}},
        }
    subject, source, expects, more_help = (
        _PAGE_SOURCES[screen] if screen in _PAGE_SOURCES else _metric_source(screen)
    )
    tooltip = pending_tooltip(source, expects, more_help)
    slot = {
        "title": f"{source} 연결 대기",
        "text": "",
        "min_height": PENDING_SLOT_MIN_HEIGHT,
        "print_min_height": PENDING_SLOT_MIN_HEIGHT,
    }
    return {
        "screen": screen,
        "title": title,
        "kind": "pending_source",
        "heading": {"icon": PENDING_ICON, "text": subject, "help": tooltip},
        "slot": slot,
        "blocks": {
            f"{screen}/title": {"items": [title]},
            f"{screen}/body": {"items": [subject, tooltip, slot["title"]]},
        },
    }


def view_route(request: Request) -> JSONResponse:
    """GET /views/pending/{screen} — 자리 상자 화면이 아니면 404, 숨긴 화면이면 403 + 멈춤 글."""
    from capa_simulation.api.app import envelope, served_meta
    from capa_simulation.api.write_gate import answer

    screen = str(request.path_params["screen"])
    if screen not in PENDING_SCREENS and screen not in MODULE_SLOT_SCREENS:
        return answer(404, None, error="not_pending", message="자리 상자 화면이 아닙니다.")
    if hidden(screen):
        stopped = stop_payload(screen)
        return answer(403, stopped, error="unfinished_hidden", message=stopped["stop"]["text"])
    return envelope({**payload(screen), "meta": served_meta()})


ROUTES: Final = [Route("/views/pending/{screen}", view_route, methods=["GET"])]
