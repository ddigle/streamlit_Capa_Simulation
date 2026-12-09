# Purpose: 새 서버 실행 관리 머리 화면 값(세 영역 · 목차 · 현황판 자리)을 데이터 없이 낸다.

"""실행 관리 머리(`GET /views/execution-management` — 설계 `screens-calc.md` 2장).

지금 화면(`app_pages/execution_management.py`)처럼 **데이터를 읽지 않는다** — 화면 선언(껍데기 목록
생성물 `api/gen/shell_manifest.json`)과 등급 판정 하나(`screen.unfinished` — 지금
`sso_identity.unfinished_hidden` 과 같은 동작 이름)만 본다. 운영 서버의 개발자가 아니면 목차에서
구현
중 화면 카드를 빼고 이행 현황판 점선 자리를 걷는다. 세 영역의 Dynamic Capa 는 카드 · 이름 · 풍선을
남기고 「열기」 만 뺀다(지금 화면 그대로).

세 영역 풍선 · 목차 풍선 · 점선 자리 글은 지금 화면 파일의 상수 그대로를 옮겨 둔 것이다(화면 파일은
import 하면 화면을 그린다 — 시험이 원문과 맞댄다). Streamlit 을 들이지 않는다.
"""

from __future__ import annotations

from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

VIEW: Final = "execution_management"
TITLE: Final = "실행 관리"
SCREEN: Final = "execution_management"
# (화면 id, 한 낱말, 뜻풀이 — 영역 이름 줄의 풍선). 지금 `AREAS` 그대로.
AREAS: Final = (
    (
        "static_capa",
        "약속",
        "기술팀이 정한 기준정보(셋업 시점·UPEH·효율·수율)와 생산계획으로 낸 미래 Capa 입니다. "
        "자원운영팀은 그 부족대수로 투자를 정합니다.",
    ),
    (
        "execution_management",
        "이행",
        "약속된 Capa 가 실제로 확보되는지 공정·기간·호기로 확인합니다. 어긋나면 유관부서에 "
        "이행을 요청하고, 지킬 수 없는 약속은 Static 반영까지 추적합니다.",
    ),
    (
        "reference_integrity",
        "실적",
        "실행 관리가 모은 실적으로 지금 실제로 낼 수 있는 Capa 를 다시 내고, 그 Capa 로 재공·"
        "단기 병목을 운영합니다.",
    ),
)
AREAS_HEADING: Final = {"icon": "account_tree", "text": "세 영역"}
SUBPAGES_HEADING: Final = {
    "icon": "list_alt",
    "text": "이 영역의 화면",
    "help": "사이드바 차례 그대로입니다. 약속에 가까운 설비 이행부터 성능 실적 순입니다.",
}
HERE: Final = {"icon": "my_location", "text": "지금 여기"}
OPEN_LABEL: Final = "열기"
COLUMNS_PER_ROW: Final = 3
DASHBOARD_SLOT: Final = {
    "title": "이행 현황판 자리",
    "text": "부서별 Gap · A/Item 숫자 · 다음 판",
    "min_height": "140px",
    # 인쇄 높이 — 지금 화면은 같은 140px 을 인쇄에도 준다
    # (`print_min_height=DASHBOARD_SLOT_MIN_HEIGHT`).
    "print_min_height": "140px",
}


def payload() -> dict[str, Any]:
    """화면 값 묶음 — 세 영역 · 목차 · 점선 자리와 지문 덩이."""
    from capa_simulation.api import shell_manifest
    from capa_simulation.auth import request_context

    hide_unfinished = not request_context.screen_allowed("screen.unfinished")
    by_id = shell_manifest.screens_by_id()
    group = next(g for g in shell_manifest.declarations()["groups"] if g["main"] == SCREEN)
    areas = []
    for screen_id, word, line in AREAS:
        spec = by_id[screen_id]
        here = screen_id == SCREEN
        areas.append(
            {
                "screen": screen_id,
                "title": spec["title"],
                "word": word,
                "help": line,
                "here": here,
                # 숨긴 구현 중 화면은 카드 · 이름 · 풍선만 남고 「열기」 가 없다(UI-INP-07 예외).
                "link": None
                if here or (hide_unfinished and spec["unfinished"])
                else {"label": OPEN_LABEL, "icon": spec["icon"], "href": spec["href"]},
            }
        )
    subpages = [
        {"screen": name, "label": by_id[name]["title"], "icon": by_id[name]["icon"]}
        for name in group["subpages"]
        if not (hide_unfinished and by_id[name]["unfinished"])
    ]
    slot = None if hide_unfinished else DASHBOARD_SLOT
    texts: list[str] = [AREAS_HEADING["text"]]
    for area in areas:
        texts.append(f"**{area['title']}** · {area['word']}")
        texts.append(str(area["help"]))
        texts.append(HERE["text"] if area["here"] else (OPEN_LABEL if area["link"] else ""))
    texts += [SUBPAGES_HEADING["text"], SUBPAGES_HEADING["help"]]
    texts += [item["label"] for item in subpages]
    if slot is not None:
        texts += [slot["title"], slot["text"]]
    blocks = {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/body": {"items": [text for text in texts if text]},
    }
    return {
        "title": TITLE,
        "areas_heading": AREAS_HEADING,
        "areas": areas,
        "here": HERE,
        "subpages_heading": SUBPAGES_HEADING,
        "subpages": subpages,
        "columns": COLUMNS_PER_ROW,
        "slot": slot,
        "blocks": blocks,
    }


def view_route(request: Request) -> JSONResponse:
    """GET /views/execution-management — DB 를 열지 않는다."""
    from capa_simulation.api.app import envelope, served_meta

    return envelope({**payload(), "meta": served_meta()})


ROUTES: Final = [Route("/views/execution-management", view_route, methods=["GET"])]
