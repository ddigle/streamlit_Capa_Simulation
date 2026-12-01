# Purpose: 새 서버 사이드바 시나리오 · 조회기간 팝업 창구 — 고를 목록과 달 범위를 낸다.

"""사이드바 「조회 조건」 의 시나리오 · 조회기간 팝업(껍데기 S3 · S4 — React 판 시험 빌드).

- **시나리오 팝업 「불러오기」**(`components/scenario_status.py` `_render_load`): 머리
  「올라와 있음」 줄 · 시나리오 고르기 · 리비전 고르기(캡션 — 저장일 · 공식 · 올라와 있음 ·
  메모) · 「불러오기」.
  글은 지금 함수 그대로(`_scenario_label` · `_revision_caption` · `revision_label` ·
  `scenario_status_badge`). 불러오기는 쓰기가 아니다 — 브라우저가 고른 리비전을 바꾸고, 막힘
  까닭 · 프리셋 조회기간은 `GET /scenario-mgmt/activation` 이 준다(시나리오 관리 「상세」 와
  같은 길).
- **「신규 리비전 저장」 구획**은 서버 편집본(결정 7)이 서는 웨이브 몫이다 — 지금은 저장할 편집이
  없다(가정: 구획을 세우지 않는다).
- **조회기간 팝업**: 고를 수 있는 달 = 기본 조회기간 ∪ 올라와 있는 리비전 기준정보의 달
  (`scenario_month_bounds` — 지금 `period_field.month_selection_bounds`). 「적용」 은 서버를 부르지
  않는다 — 브라우저 조회기간이 바뀌고 화면 창구들이 새 기간으로 다시 묻는다.
"""

from __future__ import annotations

from typing import Any, Final

from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Route

_NOTE_LIMIT: Final = 40


def _handled(handler: Any) -> Any:
    def run(request: Request) -> Response:
        from capa_simulation.api import app, calc_entry
        from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message

        try:
            result: Response = handler(request)
            return result
        except calc_entry.SourceError as error:
            return app.refusal(error.status, error.code, error.message)
        except BOOTSTRAP_ERRORS as error:
            return app.refusal(503, "store_unavailable", bootstrap_error_message(error))

    run.__name__ = getattr(handler, "__name__", "handler")
    return run


def _loaded(request: Request) -> Any:
    from capa_simulation.api import app, calc_entry

    ref = calc_entry.parse_source(request.query_params.get("source"))
    try:
        return calc_entry.open_source(app.database(), ref)
    except calc_entry.NoRevision:
        return None


def scenario_picker(source: Any, chosen: str | None) -> dict[str, Any]:
    """시나리오 팝업 「불러오기」 구획 값 — 지금 `_render_dialog_header` · `_render_load` 의 글."""
    from capa_simulation.api import app
    from capa_simulation.components.revision_label import revision_label
    from capa_simulation.components.scenario_status import (
        LOAD_MODE,
        NO_REVISION_HELP,
        SCENARIO_DIALOG_TITLE,
        _revision_caption,
        _scenario_label,
        scenario_status_badge,
    )
    from capa_simulation.persistence.cache import get_scenario_repository

    repository = get_scenario_repository(app.database())
    scenarios = repository.list_scenarios()
    official = repository.latest_official_release()
    head: dict[str, Any] | None = None
    if source is not None:
        badge = scenario_status_badge(
            active_revision_id=source.revision_id,
            official=None if official is None else (official.revision_id, official.release_no),
            unsaved=False,
            newer_revision_no=source.newer_revision_no,
        )
        head = {
            "text": f"올라와 있음 · {source.scenario_name} · r{source.revision_no} "
            f"{source.revision_name}",
            "badge": _badge(badge),
        }
    by_id = {item.scenario_id: item for item in scenarios}
    default = (
        source.scenario_id
        if source is not None and source.scenario_id in by_id
        else (next(iter(by_id)) if by_id else None)
    )
    picked = chosen if chosen in by_id else default
    revisions: list[dict[str, Any]] = []
    seed: str | None = None
    if picked is not None:
        listed = repository.list_revisions(picked)
        active_revision = None if source is None else source.revision_id
        revisions = [
            {
                "id": item.revision_id,
                "label": revision_label(item),
                "caption": _revision_caption(
                    item,
                    official_revision_id=None if official is None else official.revision_id,
                    official_release_no=None if official is None else official.release_no,
                    active_revision_id=active_revision,
                ).replace("\\", ""),
            }
            for item in listed
        ]
        ids = [item["id"] for item in revisions]
        if source is not None and source.scenario_id == picked and source.revision_id in ids:
            seed = source.revision_id
        elif ids:
            seed = ids[0]
    return {
        "title": SCENARIO_DIALOG_TITLE,
        "mode": LOAD_MODE,
        "head": head,
        "head_empty": "올라와 있는 리비전이 없습니다.",
        "empty": "저장된 시나리오가 없습니다." if not scenarios else None,
        "scenarios": [
            {"id": item.scenario_id, "label": _scenario_label(item)} for item in scenarios
        ],
        "picked": picked,
        "revisions": revisions,
        "seed": seed,
        "no_revisions": "선택한 시나리오에 저장된 리비전이 없습니다."
        if picked and not revisions
        else None,
        "texts": {
            "scenario": "시나리오",
            "revision": "리비전",
            "load": "불러오기",
            "no_revision_help": NO_REVISION_HELP,
            "rename": "시나리오 관리에서 이름 바꾸기",
        },
    }


def _badge(markup: str) -> dict[str, str] | None:
    from capa_simulation.api.shell_status import _badge as parse

    return parse(markup)


@_handled
def scenario_picker_route(request: Request) -> Response:
    """`GET /shell/scenario-picker?source=&scenario=` — 고른 시나리오의 리비전 목록까지."""
    from capa_simulation.api import app

    data = scenario_picker(_loaded(request), request.query_params.get("scenario") or None)
    return app.envelope(data)


def period_bounds(source: Any) -> tuple[int, int]:
    """고를 수 있는 달 — 기본 조회기간과 올라와 있는 리비전 기준정보 달의 합집합."""
    from capa_simulation.services.scenario_month_bounds import scenario_month_bounds
    from capa_simulation.settings import MONTH_SELECTION_END, MONTH_SELECTION_START

    tables = {} if source is None else dict(source.reference_tables)
    low, high = scenario_month_bounds(tables, MONTH_SELECTION_START, MONTH_SELECTION_END)
    return int(low), int(high)


@_handled
def period_bounds_route(request: Request) -> Response:
    """`GET /shell/period-bounds?source=` — 달 판의 고를 수 있는 범위 · 이번 달(빠른 선택 기준)."""
    import datetime

    from capa_simulation.api import app
    from capa_simulation.components.period_field import PERIOD_FIELD_LABEL

    low, high = period_bounds(_loaded(request))
    today = datetime.date.today()
    return app.envelope(
        {
            "title": PERIOD_FIELD_LABEL,
            "bounds": [low, high],
            "this_month": today.year * 100 + today.month,
        }
    )


def routes() -> list[Route]:
    return [
        Route("/shell/scenario-picker", scenario_picker_route, methods=["GET"]),
        Route("/shell/period-bounds", period_bounds_route, methods=["GET"]),
    ]
