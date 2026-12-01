# Purpose: 새 서버 모듈 창구 — 색인 화면 · 사이드바 모듈 상자 · Admin 모듈 상태를 찾기 결과로 낸다.

"""모듈(모델 2) 창구 셋.

- `GET /views/internal-modules` — 모듈 색인(지금 `app_pages/internal_modules.py`): 켜진 모듈마다
  이름 · 성숙도 · 담당 · 설명 · 화면 링크, 꺼짐 · 실패 수와 그 풍선. DB 를 열지 않는다.
- `GET /shell/modules` — 사이드바 「모듈」 상자(지금 `navigation.build_navigation_pages` 의 모듈
  그룹): 켜진 모듈이 있을 때만 상자 하나(머리 「현황 요약」 = 색인 + 모듈 화면들). 구현 중 화면 숨김
  판정 밖이다(지금과 같다 — 모듈 화면은 운영에서 쓰며 키우는 화면).
- `GET /admin/modules`(J21) — Admin Area 「모듈 상태」 팝오버(지금 `components/module_status.py`)의
  단추 글 · 표 · 환경변수 줄 · 복사 글 · MO-01. Admin Area 와 같은 벽(`admin.area`)이다.

모듈 화면 자체는 이번 판에 새 앱 안 창(R1)의 자리 상자다 — 이 창구들은 목록만 낸다. 찾기 결과는 지금
앱과 같은 함수(`navigation.module_scan` · `module_page_specs`)이고 같은 프로세스 캐시를 쓴다.
"""

from __future__ import annotations

from typing import Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

VIEW: Final = "internal_modules"
TITLE: Final = "모듈"
EMPTY_TEXT: Final = "켜진 모듈이 없습니다."
# 지금 화면 파일 상수 그대로(시험이 원문과 맞댄다).
OFF_FAILED_HELP: Final = (
    "꺼지거나 실패한 모듈의 까닭은 개발자가 Admin Area 「모듈 상태」 에서 봅니다."
)


def _icon(raw: str | None) -> str | None:
    if not raw:
        return None
    text = raw.strip()
    if text.startswith(":material/") and text.endswith(":"):
        return text[len(":material/") : -1]
    return text


def module_pages() -> list[dict[str, Any]]:
    """켜진 모듈 화면 — (모듈 id, 주소, 이름, 아이콘). 지금 `module_page_specs` 그대로."""
    from capa_simulation.navigation import module_page_specs

    return [
        {
            "module": spec.module or "",
            "href": spec.href,
            "title": spec.title,
            "icon": _icon(spec.icon),
            "implementing": spec.implementing,
        }
        for spec in module_page_specs()
    ]


def payload() -> dict[str, Any]:
    """모듈 색인 화면 값 — 모듈 상자 · 꺼짐 · 실패 수 · 지문 덩이."""
    from capa_simulation.module_registry import MATURITY_LABELS
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    pages = module_pages()
    modules = []
    texts: list[str] = []
    for record in scan.active:
        manifest = record.manifest
        if manifest is None:
            continue
        # 지금 화면은 「**이름** · 성숙도 · 담당 사람」 한 줄이다 — 이름만 굵게 그리게 꼬리를 따로
        # 싣는다.
        tail = f" · {MATURITY_LABELS[manifest.maturity]} · 담당 {manifest.owner}"
        line = f"{manifest.name}{tail}"
        own = [page for page in pages if page["module"] == manifest.id]
        modules.append(
            {
                "id": manifest.id,
                "line": line,
                "tail": tail,
                "name": manifest.name,
                "maturity": MATURITY_LABELS[manifest.maturity],
                "owner": manifest.owner,
                "description": manifest.description or None,
                "pages": own,
            }
        )
        texts.append(line)
        if manifest.description:
            texts.append(manifest.description)
        texts.extend(page["title"] for page in own)
    off = sum(1 for record in scan.records if record.state == "off")
    failed = sum(1 for record in scan.records if record.state == "failed")
    counts = None
    if off or failed:
        counts = {"text": f"꺼짐 {off} · 실패 {failed}", "help": OFF_FAILED_HELP}
    if not scan.active:
        texts.insert(0, EMPTY_TEXT)
    if counts is not None:
        texts += [counts["text"], counts["help"]]
    return {
        "title": TITLE,
        "modules": modules,
        "empty": EMPTY_TEXT if not scan.active else None,
        "counts": counts,
        "blocks": {f"{VIEW}/title": {"items": [TITLE]}, f"{VIEW}/body": {"items": texts}},
    }


def shell_box() -> dict[str, Any]:
    """사이드바 「모듈」 상자 — 켜진 모듈이 없으면 None(상자 없음, 색인은 주소로만)."""
    from capa_simulation.api import shell_manifest
    from capa_simulation.api.pending_view import MODULE_SLOT
    from capa_simulation.navigation import MODULE_GROUP_SLUG

    pages = module_pages()
    if not pages:
        return {"box": None, "window": MODULE_SLOT}
    index = shell_manifest.screens_by_id()[VIEW]
    return {
        # 모듈 화면 창(R1 — 새 앱 안 창)은 이번 판에 자리 상자다 — 생산 진도 자리와 같은 글.
        "window": MODULE_SLOT,
        "box": {
            "slug": MODULE_GROUP_SLUG,
            "main": VIEW,
            "title": index["title"],
            "icon": index["icon"],
            "label": shell_manifest.declarations()["group_main_label"],
            "pages": pages,
        },
    }


def admin_status() -> dict[str, Any]:
    """Admin 「모듈 상태」 — 지금 팝오버와 같은 함수로 짓는다(뿌리 오류는 MO-01 상태 알림)."""
    from capa_simulation import alerts
    from capa_simulation.components.module_status import (
        RESTART_NOTICE,
        build_status_table,
        environment_caption,
        status_text,
        status_title,
    )
    from capa_simulation.navigation import module_scan

    scan = module_scan()
    note = alerts.state_note(
        "MO-01",
        scope=None,
        content=scan.root_error or None,
        active=bool(scan.root_error),
        text="모듈 전체 폴더를 읽지 못해 모듈 화면이 서지 않습니다 — Admin 「모듈 상태」 확인",
        full=scan.root_error or None,
        pageless=True,
    )
    shown = bool(scan.records or scan.root_error)
    title = status_title(scan)
    table = build_status_table(scan) if scan.records else None
    rows: list[list[Any]] = []
    if table is not None:
        for row in table.itertuples(index=False, name=None):
            rows.append([None if _missing(value) else _plain(value) for value in row])
    return {
        "shown": shown,
        "title": title if shown else None,
        "root_error": scan.root_error or None,
        "columns": [] if table is None else [str(column) for column in table.columns],
        "rows": rows,
        "environment": environment_caption(scan),
        "restart_notice": RESTART_NOTICE,
        "copy": status_text(title, scan, table) if shown else None,
        "alerts": [dict(note)] if isinstance(note, dict) else [],
    }


def _missing(value: Any) -> bool:
    import pandas as pd

    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _plain(value: Any) -> Any:
    if isinstance(value, bool | str | int | float):
        return value
    try:
        return int(value)
    except (TypeError, ValueError):
        return str(value)


def view_route(request: Request) -> JSONResponse:
    from capa_simulation.api.app import envelope, served_meta

    return envelope({**payload(), "meta": served_meta()})


def shell_modules_route(request: Request) -> JSONResponse:
    from capa_simulation.api.app import envelope

    return envelope(shell_box())


def admin_modules_route(request: Request) -> JSONResponse:
    """J21 — Admin Area 벽(`admin.area`)을 지나야 낸다."""
    from capa_simulation.api.app import envelope, refusal
    from capa_simulation.auth import grades

    if not grades.allowed("admin.area"):
        return refusal(403, "admin_locked", grades.stop_text("admin.area", place="page"))
    return envelope(admin_status())


ROUTES: Final = [
    Route("/views/internal-modules", view_route, methods=["GET"]),
    Route("/shell/modules", shell_modules_route, methods=["GET"]),
    Route("/admin/modules", admin_modules_route, methods=["GET"]),
]
