# Purpose: 새 서버 제약 시뮬레이션 화면 값 — 브라우저 조건으로 지금 화면의 계산·글·그림을 짓는다.

"""제약 시뮬레이션 화면 값 묶음(`GET /api/v1/views/constraint-simulation`).

지금 화면(`app_pages/constraint_simulation.py` — import 하면 화면을 그림)의 「제약 영향」 모드를
세션 없이 다시 짠다. **저장하지 않는다** — 조건은 브라우저가 들고(결정 7 · 「이 세션만」) 요청마다
질의로 보낸다. 서버는 빠진 칸을 지금 화면의 기본값 규칙으로 채우고(`meta.resolved` — 화면이
그대로 되받는다), 계산 · 글 · 그림은 지금 화면이 부르는 같은 서비스 · 그림 함수로 짓는다(결정 4).

- **질의**: `source` · `from` · `to`(화면 값 묶음 공통) · `theme`(light | dark — 그림 색이 구워짐) ·
  `process` · `product` · `start` · `end`(사용자가 고친 제약 기간 — 비우면 기본값을 따라감) ·
  `target` · `general`(`home` 이거나 %) · `modify` · `mod_days` · `held`(여러 번 — 그 공정의 보유
  제약 호기) · `owned` · `new_units` · `new_since`(YYYY-MM-DD) · `proportional` · `month`(누른 달) ·
  `upeh`(앱 전체 UPEH 가정 % — 상태 알림 `CS-06` 만 쓴다). 꼴 밖이면 422.
- **입력 묶기**: 공통 진입(`page_bootstrap.process_page_inputs` 와 같은 차례 — 판정 기준 → 유효 기간
  `RQ_REQB` → 시나리오 키 → 확보율 → 달 · 공정 선택지)은 `CalcSource` 로 다시 짓고, 설비는 화면이
  고른 쌍(머리 `X-Capa-Eq` — 없으면 새 세션 기본값 · `space_editor.open_session`), 계획 · 설비 일정
  ·
  보유 호기 선택지는
  두 모드가 함께 쓰는 `constraint_equipment_plan._load_plan`(같은 캐시 키)이다.
- **멈추는 갈래**는 지금 화면과 같은 차례 · 같은 글이다 — 공통 진입(카드 표지 · 잠긴 공정 줄 ·
  `CS-01`), 설비 DB 오류 · 설비 일정이 서지 않음(머리 배지 · 마크 또는 회색 한 줄), 제품별 소요,
  계획 계산 오류 · 계획에 공정 없음, 계산 오류.
- **알림**은 지금 화면이 내는 차례 그대로 싣는다(조건이 없어 `active=false` 인 상태 알림도) —
  `SB-19` · `SB-20` · `CS-03` · `CS-06` · `CS-05` · `CS-04`. 범위 이름표는 세션 대신 `CalcSource`
  로 짓는다(`static_capa_view.period_scope` 와 같은 길).
- **요약 넷**은 지금 컴포넌트(`constraint_simulation_view.render_constraint_kpis`)를 그대로 부르고,
  그 안의 카드 그리기만 이 스레드에서 받아 적는다(`_kpi_items`) — 글 갈래를 두 벌 두지 않는다.
- **「개조 일정」 모드**(질의 `mode=schedule`)는 모드 분기 앞 알림까지 같이 지은 뒤
  `constraint_schedule_view.schedule_branch` 가 카드 나머지 · 계획 · 계산 · 본문을 짓는다.

계산 · 그림 함수 import 는 함수 안에 둔다(`calc_entry` 머리말 — 그 모듈들이 Streamlit 을 끌어온다).
"""

from __future__ import annotations

import math
import re
import threading
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any, Final

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from capa_simulation.api import calc_entry
from capa_simulation.api.constraint_simulation_text import (
    RESET_HELP,
    locked_arrival_full,
    locked_arrival_short,
)

if TYPE_CHECKING:
    from capa_simulation.api.calc_entry import CalcSource
    from capa_simulation.api.figures import Mode
    from capa_simulation.services.securement_threshold import SecurementThresholds

VIEW: Final = "constraint_simulation"
PATH: Final = "/views/constraint-simulation"
TITLE: Final = "제약 시뮬레이션"
CODE: Final = "CS-01"
_MONTH: Final = re.compile(r"^\d{6}$")
_DAY: Final = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FLAG: Final = {"1": True, "true": True, "on": True, "0": False, "false": False, "off": False}


class RequestError(Exception):
    """질의 꼴이 틀림 — 창구가 422 로 낸다."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# --------------------------------------------------------------------------- 질의
@dataclass(frozen=True)
class Asked:
    """브라우저가 보낸 조건 — None 은 「보내지 않음(기본값을 따라감)」 이다."""

    process: str | None = None
    product: str | None = None
    start: int | None = None
    end: int | None = None
    target: float | None = None
    general: float | None = None
    general_home: bool = False
    modify: bool | None = None
    mod_days: float | None = None
    held: tuple[str, ...] | None = None
    owned: int | None = None
    new_units: bool | None = None
    new_since: date | None = None
    proportional: bool | None = None
    month: int | None = None
    upeh: int | None = None
    mode: str = "constraint"
    schedule: Any = None
    # 주소로 넘겨받은 공정의 방문 표지(공정 Capa 상세 머리 링크 `?process=` — 그 방문 동안 같은 값).
    # 넘겨받은
    # 공정이 선택지에 없으면 이 표지로 사건 알림(CS-02)을 한 번 낸다(알림 id 가 표지에서 나와 다시
    # 받아도 한 번).
    handed: str | None = None
    # HOME 칸으로 연 공정 Capa 상세(설비 「공식 고정」)의 머리 링크로 넘어온 그 공정 · 그
    # 방문(CS-03).
    locked: bool = False


def _text(query: Mapping[str, str], name: str) -> str | None:
    value = (query.get(name) or "").strip()
    return value or None


def _month(query: Mapping[str, str], name: str) -> int | None:
    value = _text(query, name)
    if value is None:
        return None
    value = value.replace("-", "")
    if not _MONTH.match(value) or not 1 <= int(value[4:]) <= 12:
        raise RequestError(f"bad_{name}", f"{name} 칸은 YYYYMM 입니다.")
    return int(value)


def _number(query: Mapping[str, str], name: str) -> float | None:
    value = _text(query, name)
    if value is None:
        return None
    try:
        number = float(value)
    except ValueError as error:
        raise RequestError(f"bad_{name}", f"{name} 칸은 수입니다.") from error
    if not math.isfinite(number):
        raise RequestError(f"bad_{name}", f"{name} 칸은 수입니다.")
    return number


def _flag(query: Mapping[str, str], name: str) -> bool | None:
    value = _text(query, name)
    if value is None:
        return None
    if value.lower() not in _FLAG:
        raise RequestError(f"bad_{name}", f"{name} 칸은 1 · 0 입니다.")
    return _FLAG[value.lower()]


def parse(query: Any) -> Asked:
    """질의를 읽는다. 꼴 밖이면 `RequestError`."""
    general_raw = _text(query, "general")
    general_home = general_raw is not None and general_raw.lower() == "home"
    held_raw = query.getlist("held") if hasattr(query, "getlist") else []
    held = (
        None
        if not held_raw and query.get("held_sent") is None
        else tuple(dict.fromkeys(str(item).strip() for item in held_raw if str(item).strip()))
    )
    since_raw = _text(query, "new_since")
    new_since = None
    if since_raw is not None:
        if not _DAY.match(since_raw):
            raise RequestError("bad_new_since", "new_since 는 YYYY-MM-DD 입니다.")
        try:
            new_since = date.fromisoformat(since_raw)
        except ValueError as error:
            raise RequestError("bad_new_since", f"없는 날입니다: {since_raw}") from error
    owned = _number(query, "owned")
    upeh = _number(query, "upeh")
    mode = _text(query, "mode") or "constraint"
    if mode not in ("constraint", "schedule"):
        raise RequestError("bad_mode", "mode 는 constraint · schedule 입니다.")
    from capa_simulation.api.constraint_schedule_view import ScheduleRequestError, parse_schedule

    try:
        schedule = parse_schedule(query)
    except ScheduleRequestError as error:
        raise RequestError(error.code, error.message) from error
    return Asked(
        mode=mode,
        schedule=schedule,
        handed=_text(query, "handed"),
        locked=_flag(query, "locked") is True,
        process=_text(query, "process"),
        product=_text(query, "product"),
        start=_month(query, "start"),
        end=_month(query, "end"),
        target=_number(query, "target"),
        general=None if general_home else _number(query, "general"),
        general_home=general_home,
        modify=_flag(query, "modify"),
        mod_days=_number(query, "mod_days"),
        held=held,
        owned=None if owned is None else int(owned),
        new_units=_flag(query, "new_units"),
        new_since=new_since,
        proportional=_flag(query, "proportional"),
        month=_month(query, "month"),
        upeh=None if upeh is None else int(upeh),
    )


def half_up(value: float) -> int:
    """반 올림(108.5 → 109) — 지금 숫자 칸(`preset_number_field._number`)과 같은 접기."""
    return int(math.floor(float(value) + 0.5))


def _in_range(name: str, value: float, bounds: tuple[float, float]) -> float:
    if not bounds[0] <= value <= bounds[1]:
        raise RequestError(f"bad_{name}", f"{name} 칸은 {bounds[0]:g} ~ {bounds[1]:g} 사이입니다.")
    return value


# --------------------------------------------------------------------------- 요약 넷 받아 적기
_KPI_LOCAL = threading.local()
_KPI_LOCK = threading.Lock()


def _install_kpi_recorder(view: Any) -> None:
    """요약 넷 컴포넌트 모듈(`view`)의 카드 그리기를 스레드 칸으로 갈라 받는다 — 받아 적는 스레드가
    아니면 원래 함수 그대로다(지금 화면 · 시험의 AppTest 회차는 그대로 그린다). 누가 그 이름을 다시
    바꿔 끼웠으면(시험의 monkeypatch 되돌림) 다시 건다."""
    with _KPI_LOCK:
        if getattr(view.render_status_metric, "_capa_recorder", False):
            return
        original_metric = view.render_status_metric
        original_row = view.metric_row

        def metric(label: str, value: str, **kwargs: Any) -> None:
            sink = getattr(_KPI_LOCAL, "sink", None)
            if sink is None:
                original_metric(label, value, **kwargs)
                return
            sink.append(
                {
                    "label": str(label),
                    "value": str(value),
                    "note": kwargs.get("caption") or None,
                    "tone": str(kwargs.get("tone") or "neutral"),
                    "help": kwargs.get("help") or None,
                    "key": kwargs.get("key"),
                }
            )

        @contextmanager
        def row(**kwargs: Any) -> Iterator[None]:
            if getattr(_KPI_LOCAL, "sink", None) is None:
                with original_row(**kwargs):
                    yield
                return
            yield

        metric._capa_recorder = True  # type: ignore[attr-defined]
        view.render_status_metric = metric
        view.metric_row = row


def kpi_items(view: Any, render: str, *args: Any) -> list[dict[str, Any]]:
    """`view.<render>(*args)` 가 그리는 요약 카드를 받아 적는다(이름 · 값 · 회색 줄 · 상태색)."""
    _install_kpi_recorder(view)
    sink: list[dict[str, Any]] = []
    _KPI_LOCAL.sink = sink
    try:
        getattr(view, render)(*args)
    finally:
        _KPI_LOCAL.sink = None
    return sink


# 「기존 제품 최저 확보율」 칸을 받아 적은 KPI 목록에서 찾는 표 — 지금 컴포넌트
# (render_constraint_kpis)가 그 칸에 단 위젯 key 를 받아 적은 값과 맞댄다. api 는 이 key 로
# 세션 값을 만들지 않고 읽어 맞대기만 하므로 세션 키 상수(`*_KEY` — 세션 키를 만드는 자리의
# 꼴, tests/test_session_key_collisions.py)로 두지 않는다.
LOWEST_KPI_ITEM: Final = "constraint_sim_kpi_lowest"


def _kpi_items(result: Any, labels: Any, thresholds: Any = None) -> list[dict[str, Any]]:
    """요약 넷(지금 컴포넌트를 받아 적음).

    「기존 제품 최저 확보율」 칸에는 개편 판정 글자 · 비교(확보 기준 · 경고 기준 대비)를 새
    열쇠로 더 싣는다(views-19 ① ② — 이름 · 값 · 회색 줄 · tone 은 받아 적은 그대로).
    `thresholds` 는 기준이 HOME 일 때만 준다(경고 기준이 있는 세 단계 판정 — 직접 넣은 기준은
    확보 · 부족 둘)."""
    from capa_simulation.components import constraint_simulation_view as view

    items = kpi_items(view, "render_constraint_kpis", result, labels)
    extras = _lowest_kpi_extras(result, labels, thresholds)
    if extras:
        for item in items:
            if item.get("key") == LOWEST_KPI_ITEM:
                item.update(extras)
    return items


def _lowest_kpi_extras(result: Any, labels: Any, thresholds: Any) -> dict[str, Any]:
    """기존 제품 최저 확보율 — 판정(계산표 · 그래프 점과 같은 `general_status`) 글자와 기준
    대비 차이."""
    from capa_simulation.api.process_detail_view import kpi_compare, kpi_verdict
    from capa_simulation.components.constraint_simulation_figures import general_status

    kpis = result.kpis
    month = kpis.lowest_existing_month
    rate = kpis.lowest_existing_rate
    if month is None or rate is None:
        return {}
    row = result.month(month)
    compare = [kpi_compare("확보 기준 대비", float(rate) - float(row.general_target))]
    if thresholds is not None:
        compare.append(kpi_compare("경고 기준 대비", float(rate) - thresholds.warning_for(month)))
    return {
        "verdict": kpi_verdict(general_status(rate, row, dict(labels.warning_targets))),
        "compare": compare,
    }


# --------------------------------------------------------------------------- 입력 묶기
@dataclass
class Built:
    """한 요청의 결과 — 덩이 · 되받을 조건 · 알림."""

    blocks: dict[str, Any] = field(default_factory=dict)
    resolved: dict[str, Any] = field(default_factory=dict)
    alerts: list[dict[str, Any]] = field(default_factory=list)
    main_notes: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class _EntryStage:
    """공통 진입이 멈춘 자리 — 조회기간 표지 갈래(`static_capa_view.compute` 의 `stage` 와 같은
    가름).

    `stage` 는 판정 기준 앞(`threshold`) · 데이터 없음(`unavailable`) · 계산 멈춤(`stopped`) · 유효
    기간을 정한 뒤 오류(`applied`)이고, 비면 「계산 멈춤」 이다. `effective` 는 유효 기간을 정한 뒤
    멈췄을 때 그 기간. 요청 한 회차의 기록이라 캐시가 같은 오류 객체를 다시 던져도 판정이 섞이지
    않는다."""

    stage: str | None = None
    effective: tuple[int, int] | None = None


def _handover_note(asked: Asked, opened: str | None, labels: Any) -> dict[str, Any]:
    """CS-02 사건 알림 — `alerts.event_note` 와 같은 칸을 세션 없이(화면 · 주소는 이 화면). 알림 id
    는 방문
    표지 · 넘겨받은 공정에서 나와 같은 방문에서 다시 받아도 알림창에 한 번만 선다."""
    from capa_simulation import alerts
    from capa_simulation.components.state_alerts import missing_handover_text

    label_of = labels.label if labels else str
    missing = label_of(str(asked.process))
    text = missing_handover_text(
        missing, None if opened is None else label_of(opened), fallback="공정 없이"
    )
    entry = alerts.spec("CS-02")
    plain = alerts.plain_text(text)
    return _page_note(
        {
            "code": "CS-02",
            "kind": entry.kind,
            "level": entry.level,
            "short": alerts.short_text(plain),
            "full": plain,
            "id": "cs02-" + alerts.fingerprint("CS-02", None, f"{asked.handed}|{asked.process}"),
        }
    )


def _locked_arrival_label(asked: Asked, session: Any) -> str | None:
    """HOME 칸으로 연 상세(설비 공식 고정)에서 넘어온 그 공정 · 그 방문이고 세션이 공식 발행 쌍이
    아니면
    세션 설비 시나리오 이름표 — 이 화면의 설비는 두 모드 모두 세션 설비 시나리오다(D6)."""
    from capa_simulation.components.equipment_scenario_status import equipment_basis_label

    if not asked.locked or session is None or session.is_official_pair:
        return None
    return str(equipment_basis_label(session))


def _page_note(note: Mapping[str, Any], *, page: tuple[str, str] | None = None) -> dict[str, Any]:
    """세션 없이 지은 알림에 화면 · 주소를 단다(「그 화면으로」 가 고칠 화면이면 그 값)."""
    out = dict(note)
    if page is not None:
        out["page"], out["href"] = page
    else:
        out.setdefault("page", TITLE)
        out.setdefault("href", VIEW)
    return out


def _sim_scope(source: CalcSource, period: tuple[int, int] | None) -> tuple[dict[str, Any], str]:
    """`state_alerts.simulation_scope` 와 같은 꼴 — 이름표는 세션 대신 입구 값."""
    from capa_simulation.components.state_alerts import FULL_PERIOD_LABEL, UNSAVED_LABEL
    from capa_simulation.scenario_state import is_pristine_content_token
    from capa_simulation.services.month_columns import month_label

    token = source.content_token
    scope: dict[str, Any] = {"token": token}
    parts = [f"{source.scenario_name} · r{source.revision_no}"]
    if not is_pristine_content_token(token):
        parts.append(UNSAVED_LABEL)
    if period is not None:
        scope["period"] = [int(period[0]), int(period[1])]
        parts.append(f"{month_label(period[0])}–{month_label(period[1])}")
    else:
        parts.append(FULL_PERIOD_LABEL)
    return scope, " · ".join(parts)


def _conditions(
    source: CalcSource,
    selected: tuple[int, int],
    *,
    period: tuple[str, int, int],
    session: Any,
    process_value: str | None,
    process_disabled: bool,
) -> dict[str, Any]:
    """조회 조건 패널 — 시나리오 · 조회기간(껍데기 줄) + 설비 시나리오 · 공정(이 화면 줄)."""
    from capa_simulation.api.shell_status import _badge, _icon_text, conditions
    from capa_simulation.components.equipment_scenario_status import (
        EQUIPMENT_SCENARIO_FIELD_ICON,
        EQUIPMENT_SCENARIO_FIELD_LABEL,
        equipment_field_label,
        equipment_status_badge,
    )
    from capa_simulation.components.process_field import FIELD_ICON, FIELD_LABEL

    shell = conditions(source, selected, period=period)  # type: ignore[arg-type]
    rows = list(shell["rows"])
    if session is not None:
        rows.append(
            {
                "slug": "equipment_scenario",
                "name": EQUIPMENT_SCENARIO_FIELD_LABEL,
                "status": _badge(equipment_status_badge(session, unsaved=False)),
                "value": equipment_field_label(session),
                "icon": _icon_text(EQUIPMENT_SCENARIO_FIELD_ICON + " ").get("icon"),
                "pending": False,
            }
        )
    if process_value is not None:
        rows.append(
            {
                "slug": "process",
                "name": FIELD_LABEL,
                "status": None,
                "value": process_value,
                "icon": _icon_text(FIELD_ICON + " ").get("icon"),
                "pending": False,
                "disabled": process_disabled,
            }
        )
    items: list[str] = []
    for row in rows:
        items.append(row["name"])
        if row["status"]:
            items.append(row["status"]["text"])
        items.append(row["value"])
    # 값 칸 글은 지금 앱처럼 마크다운으로 막은 글(`literal_markdown`)이다 — `items` 는 그대로(지문),
    # 껍데기 줄(`rows` — 평문으로 그림)에는 막음을 푼 글을 싣는다.
    plain_rows = [{**row, "value": plain_text(row["value"])} for row in rows]
    return {"items": items, "rows": plain_rows, "selected": list(selected)}


_ESCAPED: Final = re.compile(r"\\([!-/:-@\[-`{-~])")


def plain_text(markdown: str) -> str:
    """`literal_markdown` 으로 막은 ASCII 구두점의 역슬래시를 걷는다(평문으로 그리는 자리)."""
    return _ESCAPED.sub(r"\1", markdown)


def _error_block(message: str, *, code: str = CODE) -> dict[str, Any]:
    """자리에는 「데이터 Error」 마크(빈 상태 글이면 회색 한 줄)만 — 글은 알림으로만 간다."""
    from capa_simulation.components.data_error_mark import MARK_LABEL, MARK_NEXT
    from capa_simulation.page_bootstrap import empty_state

    state = empty_state(message)
    return {
        "code": code,
        "message": message,
        "mark": None if state is not None else MARK_LABEL,
        "next": None if state is not None else MARK_NEXT,
        "line": None if state is None else state.line,
    }


def _error_note(
    message: str, *, text: str | None = None, goto: tuple[str, str] | None = None
) -> dict[str, Any]:
    from capa_simulation.components.data_error_mark import data_error_note

    note = dict(data_error_note(message, code=CODE, text=text, goto=goto))
    if not note.get("page"):
        note["page"], note["href"] = TITLE, VIEW
    return note


def _month_options(months: Sequence[int]) -> list[dict[str, Any]]:
    from capa_simulation.services.month_columns import month_label

    return [{"value": int(month), "text": month_label(int(month))} for month in months]


def _nearest(month: int, months: Sequence[int]) -> int:
    def ordinal(value: int) -> int:
        year, number = divmod(int(value), 100)
        return year * 12 + number

    return min(months, key=lambda candidate: (abs(ordinal(candidate) - ordinal(month)), candidate))


def settle_period(
    months: Sequence[int], *, default_start: int, start: int | None, end: int | None
) -> tuple[int, int, bool, bool]:
    """`constraint_simulation_state.settle_period` 의 세션 없는 짝 — (시작, 끝, 옮김, 고침).

    브라우저가 기간을 보내지 않으면(고치기 전) 기본값(그 제품의 첫 소요 달 ~ 보이는 마지막 달),
    보내면 그 값이고 보이는 달 밖이면 가장 가까운 보이는 달이다. 시작이 끝보다 뒤면 끝을
    시작으로."""
    visible = [int(month) for month in months]
    allowed = set(visible)
    seed_start = int(default_start) if int(default_start) in allowed else visible[0]
    edited = start is not None or end is not None
    moved = False

    def settle(held: int | None, fallback: int) -> int:
        nonlocal moved
        if held is not None and held not in allowed:
            moved = True
        if held is None or not edited:
            return fallback
        if held in allowed:
            return held
        return _nearest(held, visible)

    chosen_start = settle(start, seed_start)
    chosen_end = settle(end, visible[-1])
    if chosen_start > chosen_end:
        chosen_end = chosen_start
    return chosen_start, chosen_end, moved, edited


def compute(
    source: CalcSource, selected: tuple[int, int], asked: Asked, *, mode: str, theme: Mode
) -> Built:
    """지금 화면과 같은 차례로 짓는다."""
    import pandas as pd

    from capa_simulation import settings
    from capa_simulation.api.manual_values import manual_downtime_of
    from capa_simulation.api.space_editor import open_session
    from capa_simulation.api.static_capa_view import process_labels as load_process_labels
    from capa_simulation.components.constraint_equipment_plan import EquipmentPlanSource
    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        bootstrap_error_message,
        stopped_field_value,
    )
    from capa_simulation.persistence.equipment_cache import (
        get_equipment_repository,
        load_process_cutoff,
    )
    from capa_simulation.persistence.equipment_repository import legacy_trace_message
    from capa_simulation.services.manual_downtime import ManualDowntime
    from capa_simulation.sidebar_status import NO_PROCESS_MARK

    database = source.database
    built = Built()
    out = built.blocks
    out[f"{VIEW}/title"] = {"items": [TITLE]}
    labels = load_process_labels(database)
    from capa_simulation.api.app import business_today

    today = business_today()
    built.resolved["today"] = today.isoformat()

    # ---- 공통 진입(`process_page_inputs` 와 같은 차례)
    entry = _EntryStage()
    try:
        page_inputs, effective = _page_inputs(source, selected, database, entry)
    except BOOTSTRAP_ERRORS as exc:
        message = bootstrap_error_message(exc, labels=labels)
        stage = entry.stage or "stopped"
        # 조회기간 표지 — 판정 기준 앞에서 멈추면 고른 값, 유효 기간 뒤 오류면 「✓ 적용 · 유효
        # 기간」, 데이터 없음 · 계산 멈춤은 그 표지(`static_capa_view.blocks` 와 같은 가름).
        if stage == "threshold":
            period: tuple[str, int, int] = ("selected", *selected)
        elif stage == "applied":
            period = ("applied", *(entry.effective or selected))
        else:
            period = (stage, *selected)
        session = _try_session(open_session)
        out[f"{VIEW}/conditions"] = _conditions(
            source,
            selected,
            period=period,
            session=session,
            process_value=stopped_field_value(message),
            process_disabled=True,
        )
        out[f"{VIEW}/card"] = {
            "items": [CARD_LABEL, NO_PROCESS_MARK],
            "label": CARD_LABEL,
            "icon": CARD_ICON,
            "stopped": NO_PROCESS_MARK,
        }
        out[f"{VIEW}/error"] = _error_block(message)
        built.main_notes.append(_error_note(message, text="제약 시뮬레이션을 준비하지 못했습니다"))
        if session is not None:
            # 멈춘 회차는 설비 줄만 선다(옛 배포 흔적 경고 `SB-19` 는 설비를 여는 뒤 갈래 몫).
            built.alerts.append(_equipment_notes(session, legacy_trace_message)[1])
        return _finish(built)

    thresholds = page_inputs.thresholds
    months = list(page_inputs.months)
    process_options = list(page_inputs.process_options)

    # ---- 설비 — 고른 쌍(머리 X-Capa-Eq · 없으면 새 세션 기본값). 못 읽으면 까닭을 들고 카드는
    # 그대로.
    equipment_path = str(settings.EQUIPMENT_DUCKDB_PATH.resolve())
    session = None
    snapshot = None
    cutoff = pd.DataFrame()
    manual_downtime = ManualDowntime()
    equipment_error = ""
    try:
        session = open_session(equipment_path)
        snapshot = session.snapshot
        cutoff = load_process_cutoff(equipment_path)
        manual_downtime = manual_downtime_of(equipment_path, session)
        get_equipment_repository(equipment_path)
    except BOOTSTRAP_ERRORS as exc:
        session = None
        snapshot = None
        cutoff = pd.DataFrame()
        manual_downtime = ManualDowntime()
        equipment_error = bootstrap_error_message(
            exc, database_paths=(settings.EQUIPMENT_DUCKDB_PATH,)
        )
    if session is not None:
        built.alerts.extend(_equipment_notes(session, legacy_trace_message))
    plan_source = EquipmentPlanSource(
        page_inputs=page_inputs,
        snapshot=snapshot,
        cutoff=cutoff,
        equipment_error=equipment_error,
        today=today,
        manual_downtime=manual_downtime,
    )
    return _after_entry(
        built,
        source=source,
        selected=selected,
        asked=asked,
        mode=mode,
        labels=labels,
        today=today,
        page_inputs=page_inputs,
        effective=effective,
        thresholds=thresholds,
        months=months,
        process_options=process_options,
        session=session,
        cutoff=cutoff,
        plan_source=plan_source,
        mode_theme=theme,
    )


CARD_LABEL: Final = "제약 시뮬레이션 조건"
CARD_ICON: Final = "call_split"


def _try_session(open_session: Any) -> Any:
    from capa_simulation import settings
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS

    try:
        return open_session(str(settings.EQUIPMENT_DUCKDB_PATH.resolve()))
    except BOOTSTRAP_ERRORS:
        return None


def _equipment_notes(session: Any, legacy_trace_message: Any) -> list[dict[str, Any]]:
    """설비 줄이 내는 상태 알림 둘(`SB-19` 옛 배포 흔적 · `SB-20` 일정 없이 엶) — 지금 화면 차례."""
    from capa_simulation import alerts
    from capa_simulation.components.equipment_scenario_management import LEGACY_TRACE_GOTO
    from capa_simulation.components.scenario_management_tabs import EQUIPMENT_SCENARIO_TAB_NAME

    count = session.legacy_trace_count
    trace = alerts.state_note(
        "SB-19",
        scope=None,
        content=count,
        active=bool(count),
        text=f"옛 배포 설비 리비전 {count}개 — 설비 저장이 막힘. 시나리오 관리 › 설비 시나리오",
        full=legacy_trace_message(count) if count else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
        pageless=True,
    )
    unmerged = alerts.state_note(
        "SB-20",
        scope=session.scenario_id or "",
        content=session.notice if session.unmerged else None,
        active=session.unmerged and bool(session.notice),
        text="옛 배포 공통 대장이 일정과 합쳐지지 않아 일정 없이 열었습니다 — 백업 복원 필요",
        full=session.notice if session.unmerged else None,
        tab=EQUIPMENT_SCENARIO_TAB_NAME,
        goto=LEGACY_TRACE_GOTO,
        pageless=True,
    )
    return [_page_note(trace, page=LEGACY_TRACE_GOTO), _page_note(unmerged, page=LEGACY_TRACE_GOTO)]


def _page_inputs(
    source: CalcSource, selected: tuple[int, int], database: str, entry: _EntryStage
) -> tuple[Any, tuple[int, int]]:
    """`page_bootstrap.process_page_inputs` 의 세션 없는 짝 — 같은 함수 · 같은 키 · 같은 차례.

    멈추면 오류는 그대로 던지고, 멈춘 자리(조회기간 표지 갈래)는 `entry` 에 적는다."""

    from capa_simulation.page_bootstrap import (
        BOOTSTRAP_ERRORS,
        NO_DEMAND_MESSAGE,
        PageContext,
    )
    from capa_simulation.persistence.cache import (
        load_global_route_load_exceptions,
        load_global_securement_threshold,
    )
    from capa_simulation.services import simulation_cache
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.month_filter import available_month_range

    try:
        thresholds = load_global_securement_threshold(database).thresholds
    except BOOTSTRAP_ERRORS:
        entry.stage = "threshold"
        raise
    references = dict(source.reference_tables)
    context = PageContext(
        reference_version=source.reference_version,
        reference_tables=references,
        display_order=simulation_cache.get_prepared_display_order(references["RQ_DISPLAY_ORDER"]),
        active_scenario=source.active,  # type: ignore[arg-type]
        selected_start_month=int(selected[0]),
        selected_end_month=int(selected[1]),
        route_exceptions=load_global_route_load_exceptions(database),
    )
    active = context.active_scenario
    try:
        first, last = available_month_range(active["tables"]["RQ_REQB"], "RQ_REQB")
    except BOOTSTRAP_ERRORS:
        entry.stage = "unavailable"
        raise
    start, end = max(context.selected_start_month, first), min(context.selected_end_month, last)
    if start > end:
        error = ValueError(
            f"{NO_DEMAND_MESSAGE} (데이터 범위 {month_label(first)}–{month_label(last)})"
        )
        entry.stage = "unavailable"
        raise error
    try:
        return _page_inputs_after_period(
            source, context, thresholds, references, (start, end), simulation_cache, entry
        )
    except BOOTSTRAP_ERRORS:
        # 유효 기간을 정한 뒤의 오류 — 조회기간 표지는 「✓ 적용 · 유효 기간」 이 남는다(계산이 멈춘
        # 것이면 「계산 멈춤」).
        if entry.stage is None:
            entry.stage = "applied"
        entry.effective = (start, end)
        raise


def _page_inputs_after_period(
    source: CalcSource,
    context: Any,
    thresholds: Any,
    references: dict[str, Any],
    effective: tuple[int, int],
    simulation_cache: Any,
    entry: _EntryStage,
) -> tuple[Any, tuple[int, int]]:
    """유효 기간 뒤 — 시나리오 키 → 확보율 → 달 · 공정 선택지(`process_page_inputs` 뒷부분)."""
    import pandas as pd

    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, ProcessPageInputs
    from capa_simulation.scenario_state import scenario_month_table
    from capa_simulation.services.display_order_scopes import PAGE_CALCULATION, TAB_SECUREMENT

    start, end = effective
    active = context.active_scenario
    capacity_cache_key = simulation_cache.scenario_cache_key(
        context.reference_version,
        active,
        start,
        end,
        route_exceptions=context.route_exceptions.declaration,
    )
    try:
        securement_rate = simulation_cache.get_scenario_securement_rate(
            capacity_cache_key,
            _scenario_tables=active["tables"],
            _reference_tables=references,
            _available_equipment=scenario_month_table(active, "RQ_EQP_AVBL", start, end),
        )
    except BOOTSTRAP_ERRORS:
        # 대당 Capa · 소요대수 계산이 멈춘 것이면 그 오류를 「계산 멈춤」 과 함께 먼저 낸다(지금
        # `stop_calculation_on_error` — 글은 바꾸지 않고 표지만 「계산 멈춤」). 계산은 섰는데
        # 확보율에서 난 오류면 그 오류 그대로다.
        try:
            simulation_cache.check_scenario_capacity(
                capacity_cache_key,
                _scenario_tables=active["tables"],
                _reference_tables=references,
            )
        except ValueError:
            entry.stage = "stopped"
            raise
        raise
    months = tuple(
        sorted(
            {int(month) for month in securement_rate["생산계획년월"] if start <= int(month) <= end}
        )
    )
    order_key = simulation_cache.display_order_digest(references["RQ_DISPLAY_ORDER"])
    process_column = securement_rate["공정"].astype("string").str.strip()
    process_options = simulation_cache.get_display_ordered_values(
        pd.DataFrame({"공정": sorted(process_column.dropna().unique().tolist())}),
        order_key,
        PAGE_CALCULATION,
        TAB_SECUREMENT,
        _display_order=context.display_order,
    )
    inputs = ProcessPageInputs(
        thresholds=thresholds,
        context=context,
        effective_start=start,
        effective_end=end,
        capacity_cache_key=capacity_cache_key,
        securement_rate=securement_rate,
        months=months,
        order_key=order_key,
        process_options=list(process_options),
    )
    return inputs, (start, end)


def _after_entry(built: Built, **kw: Any) -> Built:  # noqa: C901, PLR0912, PLR0915 — 화면 차례 그대로
    import pandas as pd

    from capa_simulation import alerts, settings
    from capa_simulation.components.constraint_equipment_plan import (
        _NO_SCHEDULE_BADGE,
        CUTOFF_SOURCE_HELP,
        EQUIPMENT_SCREEN,
        SAME_AS_DETAIL,
        SESSION_ONLY_CAPTION,
        SESSION_ONLY_HELP,
        UPEH_SCREEN,
        _load_plan,
        absent_note,
        equipment_readiness,
        first_ready_process,
        manual_downtime_note,
    )
    from capa_simulation.components.constraint_equipment_plan import (
        _UPEH_MEANING as UPEH_MEANING,
    )
    from capa_simulation.components.constraint_simulation_figures import (
        WAIT_LATE_TEXT,
        WINDOW_LATE_TEXT,
        ConstraintLabels,
        late_waits,
        late_windows,
        units_text,
        waiting_line,
        window_line,
    )
    from capa_simulation.components.state_alerts import equipment_scope, tab_name
    from capa_simulation.constraint_simulation_state import (
        CONSTRAINT_PRODUCT_LIMIT,
        DEFAULT_MOD_DAYS,
        DEFAULT_MODIFY,
        DEFAULT_NEW_UNITS,
        DEFAULT_OWNED_UNITS,
        DEFAULT_PROPORTIONAL,
        DEFAULT_TARGET_PERCENT,
        GENERAL_PRESETS,
        MOD_DAY_PRESETS,
        TARGET_PRESETS,
    )
    from capa_simulation.navigation import EQUIPMENT_PREFERENCE_TAB
    from capa_simulation.page_bootstrap import BOOTSTRAP_ERRORS, bootstrap_error_message
    from capa_simulation.services.constraint_simulation import (
        GENERAL_INPUT_RANGE,
        MODIFICATION_DAYS_RANGE,
        OWNED_UNITS_RANGE,
        TARGET_RANGE,
        ConstraintConditions,
        ConstraintProduct,
        HeldUnit,
        NewUnit,
        UnitModule,
        constraint_month_inputs,
        constraint_product_choices,
        constraint_product_rows,
        simulate_constraint,
    )
    from capa_simulation.services.korean_particle import topic_particle
    from capa_simulation.services.month_columns import month_label
    from capa_simulation.services.process_capa_detail import month_column
    from capa_simulation.services.process_cutoff import cutoff_days_words, cutoff_setting
    from capa_simulation.services.process_equipment_timeline import (
        NO_COUNTED_UNITS,
        NO_SNAPSHOT,
        new_unit_availability,
    )
    from capa_simulation.services.securement_threshold import (
        judgment_boundary,
        securement_threshold_caption,
    )
    from capa_simulation.services.simulation_cache import get_process_product_demand
    from capa_simulation.services.threshold_label import threshold_percent
    from capa_simulation.upeh_assumption_state import UPEH_ASSUMPTION_DEFAULT_PERCENT

    source: CalcSource = kw["source"]
    selected: tuple[int, int] = kw["selected"]
    asked: Asked = kw["asked"]
    labels = kw["labels"]
    today: date = kw["today"]
    page_inputs = kw["page_inputs"]
    effective: tuple[int, int] = kw["effective"]
    thresholds: SecurementThresholds = kw["thresholds"]
    months: list[int] = kw["months"]
    process_options: list[str] = kw["process_options"]
    session = kw["session"]
    cutoff = kw["cutoff"]
    plan_source = kw["plan_source"]
    mode = kw["mode"]
    out = built.blocks
    context = page_inputs.context
    active_scenario = context.active_scenario

    # ---- 공정 — 보낸 공정이 선택지에 있으면 그것, 아니면 설비 일정이 서는 첫 공정
    # (`first_ready_process`).
    process: str | None
    if asked.process is not None and asked.process in process_options:
        process = asked.process
    else:
        process = first_ready_process(plan_source, process_options) if process_options else None
    text_of = labels.unique_format_func(process_options) if labels else str
    # ---- CS-02(넘겨받은 공정이 선택지에 없음) — 처음 열 때와 같은 기본 공정을 열고 이 방문 한 번의
    # 사건 알림
    # (지금 화면 `missing_handover_text(…, fallback="공정 없이")` — 알림창 · 패널은 평문).
    if (
        asked.handed is not None
        and asked.process is not None
        and asked.process not in process_options
    ):
        built.alerts.append(_handover_note(asked, process, labels))
    from capa_simulation.components.literal_markdown import literal_markdown
    from capa_simulation.components.process_field import NO_PROCESS_VALUE

    process_value = literal_markdown(text_of(process)) if process is not None else NO_PROCESS_VALUE
    built.resolved.update(
        {
            "process": process,
            "processes": [{"value": option, "text": text_of(option)} for option in process_options],
        }
    )
    out[f"{VIEW}/conditions"] = _conditions(
        source,
        selected,
        period=("applied", *effective),
        session=session,
        process_value=process_value,
        process_disabled=not process_options,
    )
    eq_scope = equipment_scope(session) if session is not None else None

    # ---- CS-03(공식 고정 상세에서 온 방문) — 그 공정 · 그 방문(브라우저가 `locked` 로 알림)이고
    # 세션 설비
    # 시나리오가 공식 발행 쌍이 아니면 참이다(지금 locked_arrival_label · report_locked_arrival).
    locked_label = _locked_arrival_label(asked, session)
    built.alerts.append(
        _page_note(
            alerts.state_note(
                "CS-03",
                scope=None if eq_scope is None else {**eq_scope.scope, "process": process},
                scope_label="" if eq_scope is None else eq_scope.label,
                content=None if locked_label is None else [process, asked.handed or ""],
                active=locked_label is not None,
                text=None if locked_label is None else locked_arrival_short(locked_label),
                full=None if locked_label is None else locked_arrival_full(locked_label),
                pageless=True,
            )
        )
    )
    # ---- CS-06(UPEH 가정 미적용) — 앱 전체 UPEH 가정 % 를 브라우저가 보낸다.
    upeh = asked.upeh
    upeh_on = upeh is not None and upeh != UPEH_ASSUMPTION_DEFAULT_PERCENT
    sim_scope, sim_label = _sim_scope(source, None)
    band = f"UPEH 가정 {upeh}% 미적용(공식 소요)" if upeh_on else ""
    built.alerts.append(
        _page_note(
            alerts.state_note(
                "CS-06",
                scope=sim_scope,
                content=[upeh] if upeh_on else None,
                active=upeh_on,
                text=f"{band} — {UPEH_SCREEN[0]}" if upeh_on else None,
                full=f"{TITLE} — {band} — {UPEH_MEANING}" if upeh_on else None,
                scope_label=sim_label,
                goto=UPEH_SCREEN,
                pageless=True,
            ),
            page=UPEH_SCREEN,
        )
    )

    def manual_note(plan: Any, process_now: str | None, process_label: str) -> dict[str, Any]:
        scope, label = _sim_scope(source, (months[0], months[-1]) if months else None)
        note = (
            None
            if plan is None or process_now is None
            else manual_downtime_note(
                plan.manual_downtime, process=process_now, process_label=process_label
            )
        )
        made = alerts.state_note(
            "CS-05",
            scope={
                **scope,
                **(eq_scope.scope if eq_scope is not None else {"equipment": None}),
                "process": process_now,
            },
            content=None if note is None else note.content,
            active=note is not None,
            text=None if note is None else note.text,
            full=None if note is None else note.full,
            scope_label=" · ".join(
                part
                for part in (label, eq_scope.label if eq_scope is not None else "", process_label)
                if part
            ),
            tab=tab_name(EQUIPMENT_PREFERENCE_TAB),
            goto=EQUIPMENT_SCREEN,
            pageless=True,
        )
        return _page_note(made, page=EQUIPMENT_SCREEN)

    # ---- 「개조 일정」 모드 — 카드 나머지 · 계획 · 계산 · 본문을 그 모듈이 짓는다(제약 영향 갈래는
    # 서지 않는다 — 지금 화면도 모드 분기 뒤 멈춘다).
    if asked.mode == "schedule":
        from capa_simulation.api.constraint_schedule_view import schedule_branch
        from capa_simulation.api.constraint_simulation_text import mode_field as schedule_mode
        from capa_simulation.services.constraint_simulation import GENERAL_INPUT_RANGE as RANGE

        shared_general: float | None = None
        if not asked.general_home and asked.general is not None:
            bounds = (round(RANGE[0] * 100), round(RANGE[1] * 100))
            shared_general = float(half_up(_in_range("general", float(asked.general), bounds)))
        built.resolved["mode"] = "schedule"
        return schedule_branch(
            built,
            asked=asked.schedule,
            general_value=shared_general,
            card={
                "label": CARD_LABEL,
                "icon": CARD_ICON,
                "mode": {**schedule_mode(), "value": "schedule"},
            },
            captions=[],
            page_inputs=page_inputs,
            plan_source=plan_source,
            process=process,
            process_label="" if process is None else labels.label(process),
            months=months,
            thresholds=thresholds,
            today=today,
            cutoff=cutoff,
            manual_note=manual_note,
            finish=_finish,
            view_name=VIEW,
            theme=kw["mode_theme"],
        )

    # ---- 카드 — 대상
    card: dict[str, Any] = {"label": CARD_LABEL, "icon": CARD_ICON}
    captions: list[str] = ["**대상**"]
    product_table = pd.DataFrame()
    product_choice_map: dict[str, Any] = {}
    product_error = ""
    if process is not None and months:
        try:
            product_table = get_process_product_demand(
                page_inputs.capacity_cache_key,
                page_inputs.order_key,
                str(process),
                "제품정보",
                tuple(months),
                _scenario_tables=active_scenario["tables"],
                _reference_tables=context.reference_tables,
                _display_order=context.display_order,
                limit=CONSTRAINT_PRODUCT_LIMIT,
            )
        except BOOTSTRAP_ERRORS as exc:
            product_table, product_error = pd.DataFrame(), bootstrap_error_message(exc)
        product_choice_map = constraint_product_choices(product_table)
    product_options = list(product_choice_map)
    if asked.product is not None and asked.product in product_options:
        product: str | None = asked.product
    else:
        product = product_options[0] if product_options else None
    from capa_simulation.api.constraint_simulation_text import (
        GENERAL_FIELD,
        HELD_HELP,
        HELD_IDLE_HELP,
        HELD_IDLE_PLACEHOLDER,
        HELD_LABEL,
        MOD_DAYS_FIELD,
        MODIFY_FIELD,
        NEW_SINCE_LABEL,
        NEW_UNITS_FIELD,
        NO_PRODUCT_MARK,
        OWNED_HELP,
        OWNED_LABEL,
        PERIOD_FIELDS,
        PERIOD_MONTHS,
        PERIOD_MOVED,
        PRODUCT_FIELD,
        PROPORTIONAL_FIELD,
        TARGET_FIELD,
        mode_field,
        new_since_help,
    )

    card["mode"] = {**mode_field(), "value": mode}
    card["product"] = {
        **PRODUCT_FIELD,
        "options": product_options,
        "value": product,
        "disabled": not product_options,
    }
    if product_error:
        captions.append(NO_PRODUCT_MARK)
        card["product_mark"] = NO_PRODUCT_MARK

    def first_demand_month(choice: Any) -> int:
        if choice is None or product_table.empty or "제품정보" not in product_table.columns:
            return months[0]
        rows = product_table.loc[
            constraint_product_rows(product_table, choice.product, choice.part).to_numpy()
        ]
        for month in months:
            column = month_column(month)
            if (
                column in rows.columns
                and float(pd.to_numeric(rows[column], errors="coerce").sum()) > 0
            ):
                return month
        return months[0]

    period: tuple[int, int] | None = None
    moved = edited = False
    default_period: tuple[int, int] | None = None
    if months:
        default_start = first_demand_month(
            None if product is None else product_choice_map.get(str(product))
        )
        start, end, moved, edited = settle_period(
            months, default_start=default_start, start=asked.start, end=asked.end
        )
        period = (start, end)
        default_period = (default_start if default_start in months else months[0], months[-1])
    card["period"] = {
        **PERIOD_FIELDS,
        **PERIOD_MONTHS,
        "options": _month_options(months),
        "start": None if period is None else period[0],
        "end": None if period is None else period[1],
        "edited": edited,
        "disabled": not months,
    }
    if period is not None and default_period is not None:
        # 기본값을 떠난 칸 표지(개편 grid-31 — 점 · ↺): 시작은 그 제품 첫 소요 달, 끝은 보이는
        # 마지막 달을 따라감 — 보낸 칸이 그 값과 다를 때만.
        card["period"]["reset"] = {
            "start": asked.start is not None and period[0] != default_period[0],
            "end": asked.end is not None and period[1] != default_period[1],
            "help": RESET_HELP,
        }
    if period is not None and moved:
        captions.append(PERIOD_MOVED)
        card["period"]["moved"] = PERIOD_MOVED
    captions.append(SESSION_ONLY_CAPTION)
    card["session"] = {"text": SESSION_ONLY_CAPTION, "help": SESSION_ONLY_HELP}

    # ---- 확보율
    captions.append("**확보율**")
    target_raw = DEFAULT_TARGET_PERCENT if asked.target is None else asked.target
    target_value = half_up(
        _in_range("target", float(target_raw), (TARGET_RANGE[0] * 100, TARGET_RANGE[1] * 100))
    )
    card["target"] = {
        **TARGET_FIELD,
        "presets": list(TARGET_PRESETS),
        "value": target_value,
        "fallback": DEFAULT_TARGET_PERCENT,
        "min": TARGET_RANGE[0] * 100,
        "max": TARGET_RANGE[1] * 100,
    }
    if target_value != DEFAULT_TARGET_PERCENT:
        card["target"]["reset"] = {"help": RESET_HELP}
    captions.append("% 직접 입력")
    home_percent = threshold_percent(thresholds.default_secure)
    general_value: float | None
    if asked.general_home or asked.general is None:
        general_value = None
    else:
        general_value = float(
            half_up(
                _in_range(
                    "general",
                    float(asked.general),
                    (round(GENERAL_INPUT_RANGE[0] * 100), round(GENERAL_INPUT_RANGE[1] * 100)),
                )
            )
        )
    card["general"] = {
        **GENERAL_FIELD,
        "presets": list(GENERAL_PRESETS),
        "value": general_value,
        "fallback": home_percent,
        "min": round(GENERAL_INPUT_RANGE[0] * 100),
        "max": round(GENERAL_INPUT_RANGE[1] * 100),
    }
    if general_value is not None:
        # 기본값은 HOME 판정 기준(달마다) — 직접 넣은 값이면 표지.
        card["general"]["reset"] = {"help": RESET_HELP}
    captions.append("% 직접 입력")
    home_caption = "HOME · " + securement_threshold_caption(
        thresholds, start_month=page_inputs.effective_start, end_month=page_inputs.effective_end
    )
    captions.append(home_caption)
    card["home_caption"] = home_caption

    # ---- 개조
    captions.append("**개조**")
    modify = DEFAULT_MODIFY if asked.modify is None else bool(asked.modify)
    card["modify"] = {**MODIFY_FIELD, "value": modify}
    mod_raw = DEFAULT_MOD_DAYS if asked.mod_days is None else asked.mod_days
    modification_days = half_up(
        _in_range("mod_days", float(mod_raw), tuple(map(float, MODIFICATION_DAYS_RANGE)))  # type: ignore[arg-type]
    )
    card["mod_days"] = {
        **MOD_DAYS_FIELD,
        "presets": list(MOD_DAY_PRESETS),
        "value": modification_days,
        "fallback": DEFAULT_MOD_DAYS,
        "min": MODIFICATION_DAYS_RANGE[0],
        "max": MODIFICATION_DAYS_RANGE[1],
        "disabled": not modify,
    }
    if modification_days != DEFAULT_MOD_DAYS:
        card["mod_days"]["reset"] = {"help": RESET_HELP}
    captions.append("일 직접 입력")
    held_index = len(captions)
    owned_units = DEFAULT_OWNED_UNITS if asked.owned is None else int(asked.owned)
    _in_range("owned", float(owned_units), tuple(map(float, OWNED_UNITS_RANGE)))  # type: ignore[arg-type]
    card["owned"] = {
        "label": OWNED_LABEL,
        "help": OWNED_HELP,
        "value": owned_units,
        "min": OWNED_UNITS_RANGE[0],
        "max": OWNED_UNITS_RANGE[1],
        "disabled": not modify,
    }
    new_units_on = DEFAULT_NEW_UNITS if asked.new_units is None else bool(asked.new_units)
    card["new_units"] = {**NEW_UNITS_FIELD, "value": new_units_on, "disabled": not modify}
    new_since = asked.new_since or today
    card["new_since"] = {
        "label": NEW_SINCE_LABEL,
        "value": new_since.isoformat(),
        "disabled": not (modify and new_units_on),
        "help": new_since_help(modify=modify, new_units_on=new_units_on),
    }
    owned_value = owned_units if modify else 0
    new_unit_since = new_since if modify and new_units_on else None
    tail: list[str] = []  # 신규 한 줄 · Cut-off 줄(카드 자리 차례 — 보유 고르기 뒤)
    captions_after: list[str] = ["**견주기**"]
    proportional = DEFAULT_PROPORTIONAL if asked.proportional is None else bool(asked.proportional)
    card["proportional"] = {**PROPORTIONAL_FIELD, "value": proportional}
    built.resolved.update(
        {
            "mode": "constraint",
            "product": product,
            "start": None if period is None else period[0],
            "end": None if period is None else period[1],
            "proportional": proportional,
        }
    )

    def idle_held() -> None:
        card["held"] = {
            "label": HELD_LABEL,
            "options": [],
            "value": [],
            "disabled": True,
            "placeholder": HELD_IDLE_PLACEHOLDER,
            "help": f"{HELD_IDLE_HELP} {HELD_HELP}",
            "idle": True,
        }

    def finish_card(held_lines: Sequence[str] = ()) -> None:
        items = [
            *captions[:held_index],
            *held_lines,
            *captions[held_index:],
            *tail,
            *captions_after,
        ]
        card["items"] = [CARD_LABEL, *items]
        out[f"{VIEW}/card"] = card

    cutoff_line = "Cut-off 미기재"
    if process is None or not months or period is None:
        idle_held()
        tail.append(cutoff_line)
        card["cutoff"] = {"text": cutoff_line, "help": CUTOFF_SOURCE_HELP}
        finish_card()
        out[f"{VIEW}/empty"] = {"items": ["조회기간에 확보율을 낼 공정이 없습니다."]}
        built.alerts.append(manual_note(None, process, ""))
        return _finish(built)

    process_label = labels.label(process)
    readiness = equipment_readiness(plan_source, process)
    if readiness is not None and readiness.cutoff_days is not None:
        setting = cutoff_setting(cutoff, process)
        days = setting if setting is not None else readiness.cutoff_days
        cutoff_line = f"Cut-off {cutoff_days_words(days)}"
    card["cutoff"] = {"text": cutoff_line, "help": CUTOFF_SOURCE_HELP}

    def header(line_badge: str | None) -> None:
        # 머리 줄 글은 지금 render_header 처럼 이름을 `literal_markdown` 으로 막은 마크다운이다 —
        # React(InlineMarkdown)가 막음을 풀어 그린다. `process` 칸은 맨 이름.
        out[f"{VIEW}/header"] = {
            "items": [
                f"**{literal_markdown(process_label)}**"
                + (f" :blue-badge[{line_badge}]" if line_badge else "")
            ],
            "process": process_label,
            "badge": None if line_badge is None else {"text": line_badge, "color": "blue"},
        }

    def stop(held_lines: Sequence[str] = ()) -> Built:
        idle_held()
        new_tail = list(tail)
        tail.clear()
        tail.extend([*new_tail, cutoff_line])
        finish_card(held_lines)
        return _finish(built)

    # 설비 일정 확인(`render_equipment_plan` 의 갈래 차례 그대로)
    subject = TITLE
    if readiness is None:
        header("설비 일정 없음: 설비 DB 오류")
        message = plan_source.equipment_error or "설비 DB 를 열지 못했습니다."
        out[f"{VIEW}/error"] = _error_block(message)
        built.main_notes.append(
            _error_note(message, text="설비 일정 없음: 설비 DB 를 읽지 못했습니다")
        )
        built.alerts.append(manual_note(None, process, process_label))
        return stop()
    snapshot = plan_source.snapshot
    if not readiness.ready or readiness.cutoff_days is None or snapshot is None:
        empty = readiness.status == NO_COUNTED_UNITS
        header(_NO_SCHEDULE_BADGE if empty else readiness.badge)
        rule = (
            f"{subject}{topic_particle(subject)} 설비 일정 기준 가용({SAME_AS_DETAIL})으로 "
            "계산하므로"
        )
        if empty:
            out[f"{VIEW}/empty"] = {
                "items": [readiness.detail],
                "help": f"{rule} 사용기준 HBM·EDP 호기나 기존보유가 있는 공정에만 섭니다.",
            }
        else:
            note = absent_note(
                readiness.badge,
                f"{readiness.detail} {rule} 설비 DB 에 저장본이 있고 이름이 같으며 Cut-off 가 "
                "적힌 공정에만 섭니다.",
                screen=subject,
                process_label=None if readiness.status == NO_SNAPSHOT else process_label,
            )
            out[f"{VIEW}/error"] = _error_block(note.message)
            built.main_notes.append(
                _error_note(note.message, text=note.text, goto=EQUIPMENT_SCREEN)
            )
        built.alerts.append(manual_note(None, process, process_label))
        return stop()
    # 제품 갈래(`product_ready`)
    if product_error:
        header(None)
        message = f"제품별 소요를 읽지 못했습니다 — {product_error}"
        out[f"{VIEW}/error"] = _error_block(message)
        built.main_notes.append(_error_note(message, text="제품별 소요를 읽지 못했습니다"))
        built.alerts.append(manual_note(None, process, process_label))
        return stop()
    if product is None:
        header(None)
        out[f"{VIEW}/empty"] = {
            "items": ["이 공정은 조회기간에 소요가 있는 제품이 없어 제약 제품을 고를 수 없습니다."]
        }
        built.alerts.append(manual_note(None, process, process_label))
        return stop()
    try:
        plan, target_level, timeline, held_choices = _load_plan(
            plan_source,
            snapshot,
            process=process,
            cutoff_days=int(readiness.cutoff_days),
            with_timeline=new_unit_since is not None,
            with_held_units=True,
        )
    except BOOTSTRAP_ERRORS as exc:
        header("설비 일정 없음: 계산 오류")
        message = "설비 일정을 계산하지 못했습니다 — " + bootstrap_error_message(
            exc, database_paths=(settings.DUCKDB_PATH, settings.EQUIPMENT_DUCKDB_PATH)
        )
        out[f"{VIEW}/error"] = _error_block(message)
        built.main_notes.append(_error_note(message, text="설비 일정을 계산하지 못했습니다"))
        built.alerts.append(manual_note(None, process, process_label))
        return stop()
    if process not in plan.processes:
        missing_cutoff = process in plan.missing_cutoff
        badge = (
            "설비 일정 없음: Cut-off 미기재"
            if missing_cutoff
            else "설비 일정 없음: 계획에 공정 없음"
        )
        header(badge)
        note = absent_note(
            badge,
            (
                "가용설비 현황의 공정별 Cut-off 에 이 공정이 없습니다."
                if missing_cutoff
                else "설비 일정 기준 가용에 이 공정이 없습니다. 설비 마스터 "
                "공정소분류·기존보유 공정 이름이 시나리오 공정과 완전히 같아야 맞댑니다."
            ),
            screen=subject,
            process_label=process_label,
        )
        out[f"{VIEW}/error"] = _error_block(note.message)
        built.main_notes.append(_error_note(note.message, text=note.text, goto=EQUIPMENT_SCREEN))
        built.alerts.append(manual_note(None, process, process_label))
        return stop()
    built.alerts.append(manual_note(plan, process, process_label))

    # ---- 보유 「호기 고르기」 — 보낸 고름에서 선택지에 없는 호기는 빼고 알린다(결정 B3-2).
    choice_units = [choice.unit for choice in held_choices]
    sent = list(asked.held or ())
    picked = [unit for unit in sent if unit in set(choice_units)]
    dropped = [unit for unit in sent if unit not in set(choice_units)]
    held_options = [
        {"value": choice.unit, "text": _held_choice_label(choice, units_text)}
        for choice in held_choices
    ]
    held_lines: list[str] = []
    held_block: dict[str, Any] = {
        "label": HELD_LABEL,
        "options": held_options,
        "value": picked,
        "disabled": not modify,
        "placeholder": "호기 고르기" if held_choices else "이 공정에 고를 호기가 없습니다",
        "help": HELD_HELP,
    }
    if picked:
        weights = {choice.unit: choice.units for choice in held_choices}
        total = sum(weights.get(name, 0.0) for name in picked)
        line = f"고른 호기 {len(picked)}대 · 환산 합 {units_text(total)}대"
        held_lines.append(line)
        held_block["caption"] = line
    if dropped:
        from capa_simulation.components.literal_markdown import literal_markdown

        names = ", ".join(literal_markdown(name) for name in dropped[:4])
        more = f" 외 {len(dropped) - 4}대" if len(dropped) > 4 else ""
        line = (
            f":material/playlist_remove: 고른 보유 제약 호기 가운데 지금 설비 시나리오 · "
            f"조회기간의 이 공정 목록에 없는 {len(dropped)}대({names}{more})를 뺐습니다."
        )
        held_lines.append(line)
        held_block["dropped"] = line
        held_block["dropped_units"] = dropped
    card["held"] = held_block
    picked_set = set(picked)
    held_units = (
        tuple(
            HeldUnit(
                name=choice.unit,
                units=choice.units,
                start=choice.start,
                until=choice.until,
                modules=tuple(
                    UnitModule(module.name, module.start, module.units) for module in choice.modules
                ),
            )
            for choice in held_choices
            if choice.unit in picked_set
        )
        if modify
        else ()
    )
    new_shares = (
        new_unit_availability(
            timeline, since=new_unit_since, excluded=[unit.name for unit in held_units]
        )
        if timeline is not None and new_unit_since is not None
        else None
    )
    if new_shares is not None:
        tail.append(_new_units_caption(new_shares))
        card["new_units"]["caption"] = tail[-1]
    tail.append(cutoff_line)
    finish_card(held_lines)
    built.resolved["held"] = picked

    def general_target(month: int) -> float:
        if general_value is None:
            return thresholds.boundary_for(month)[0]
        return judgment_boundary(float(general_value) / 100)

    target_percent = int(round(target_value))
    conditions = ConstraintConditions(
        period_start=period[0],
        period_end=period[1],
        constraint_target=target_percent / 100,
        modification_days=int(round(modification_days)) if modify else None,
        cutoff_days=int(readiness.cutoff_days),
        owned_units=owned_value,
        held_units=held_units,
        new_unit_since=new_unit_since,
    )
    chosen = product_choice_map.get(product, ConstraintProduct(product))
    try:
        month_inputs = constraint_month_inputs(
            plan.at(target_level).process_months,
            product_table,
            process=process,
            product=chosen.product,
            part=chosen.part,
            months=months,
            general_target=general_target,
        )
        new_units = (
            tuple(
                NewUnit(
                    name=entry.unit,
                    start=entry.start,
                    units=entry.units,
                    until=entry.until,
                    modules=tuple(
                        UnitModule(module.name, module.start, module.units)
                        for module in entry.modules
                    ),
                )
                for entry in new_shares.starts
            )
            if new_shares is not None
            else ()
        )
        result = simulate_constraint(month_inputs, conditions, new_units)
    except (KeyError, ValueError) as exc:
        from capa_simulation.components.literal_markdown import markdown_safe_tildes

        message = (
            markdown_safe_tildes(exc.args[0])
            if isinstance(exc, KeyError) and exc.args
            else bootstrap_error_message(exc)
        )
        out[f"{VIEW}/header"] = {
            "items": [f"**{literal_markdown(process_label)}** · {literal_markdown(product)}"],
            "process": process_label,
            "product": product,
            "badge": None,
        }
        failure = f"제약 시뮬레이션을 계산하지 못했습니다 — {message}"
        out[f"{VIEW}/error"] = _error_block(failure)
        built.main_notes.append(_error_note(failure, text="제약 시뮬레이션을 계산하지 못했습니다"))
        return _finish(built)

    labels_ = ConstraintLabels(
        process=process,
        process_label=process_label,
        product=product,
        target_percent=target_percent,
        general_percent=None if general_value is None else float(general_value),
        warning_targets=(
            tuple((month, thresholds.boundary_for(month)[1]) for month in months)
            if general_value is None
            else ()
        ),
        today=today,
        part=chosen.part or "",
        part_siblings=tuple(
            sorted(
                {
                    choice.part
                    for choice in product_choice_map.values()
                    if choice.product == chosen.product
                    and choice.part is not None
                    and choice.part != chosen.part
                }
            )
        ),
    )
    period_text = (
        month_label(period[0])
        if period[0] == period[1]
        else f"{month_label(period[0])}–{month_label(period[1])}"
    )
    if result.kpis.constrained_months == 0:
        out[f"{VIEW}/note"] = {
            "items": [f"제약 기간({period_text})에 {product} 소요가 없어 떼어 줄 대수가 없습니다."]
        }

    # ---- CS-04 — 첫날이 지난 개조 창 · 신규 대기
    windows = late_windows(result, today)
    waits = late_waits(result, today)
    parts = [f"개조 창 {len(windows)}개"] if windows else []
    if waits:
        parts.append(f"신규 대기 {len(waits)}개")
    lines = [f"{window_line(window)} — {WINDOW_LATE_TEXT}" for window in windows] + [
        f"{waiting_line(item)} — {WAIT_LATE_TEXT}" for item in waits
    ]
    built.alerts.append(
        _page_note(
            alerts.state_note(
                "CS-04",
                scope={**(eq_scope.scope if eq_scope is not None else {}), "process": process},
                content=[
                    ["window", w.month, w.start.isoformat(), w.end.isoformat(), w.units]
                    for w in windows
                ]
                + [
                    ["wait", item.month, item.unit, item.module, item.start.isoformat(), item.units]
                    for item in waits
                ]
                or None,
                active=bool(lines),
                text=f"첫날이 지난 {' · '.join(parts)} — 제때 시작했다면의 확보율"
                if lines
                else None,
                full=(
                    "\n".join(
                        [
                            f"{process_label} — 그래프 · 계산표의 그 달 감소는 "
                            "「지금 시작하면」 이 아니라 「제때 시작했다면」 의 모습입니다.",
                            *lines,
                        ]
                    )
                    if lines
                    else None
                ),
                scope_label=" · ".join(
                    part
                    for part in ((eq_scope.label if eq_scope is not None else ""), process_label)
                    if part
                ),
                pageless=True,
            )
        )
    )

    # ---- 요약 넷 · 고른 달 · 그림
    out[f"{VIEW}/kpis"] = {
        "items": _kpi_items(result, labels_, thresholds if general_value is None else None)
    }
    _figures(built, result, labels_, asked=asked, proportional=proportional, theme=kw["mode_theme"])
    return _finish(built)


def _held_choice_label(choice: Any, units_text: Any) -> str:
    """선택지 글 — 「HB-07 · 환산 0.5 · 2027-03-01 반출/이설」(축 안에서 뜻 있는 날만)."""
    text = f"{choice.unit} · 환산 {units_text(choice.units)}"
    if choice.start is not None:
        text += f" · {choice.start.isoformat()} 기여 시작"
    if choice.until is not None:
        text += f" · {choice.until.isoformat()} {choice.until_kind or '반출'}"
    return text


def _new_units_caption(shares: Any) -> str:
    from capa_simulation.components.literal_markdown import literal_markdown

    if not shares.units:
        return "기준일 이후 기여를 시작하는 신규 설비가 없습니다."
    names = ", ".join(literal_markdown(name) for name in shares.units[:4])
    more = f" 외 {len(shares.units) - 4}대" if len(shares.units) > 4 else ""
    return (
        f"기준일 이후 기여 시작 신규 설비 {len(shares.units)}대(조회기간에 가용 "
        f"{shares.in_axis}대) · {names}{more}"
    )


def _figures(
    built: Built, result: Any, labels: Any, *, asked: Asked, proportional: bool, theme: Mode
) -> None:
    """그래프 · 계산표(라벨 · 달) — 지금 본문 프래그먼트와 같은 함수 · 같은 인자(세대 0)."""
    from capa_simulation.api.figures import build_in_mode, figure_payload
    from capa_simulation.components.constraint_simulation_figures import (
        build_sheet_canvas,
        chart_min_width_px,
        rate_axis,
        rate_figure,
    )
    from capa_simulation.components.constraint_simulation_view import (
        SHORT_REASON_TEXT,
        chart_help,
        default_month,
        overdrawn_lines,
        sheet_help,
        short_lines,
        short_month_lines,
    )
    from capa_simulation.components.home_dimensions import (
        DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        NARROW_LABEL_COLUMN_WIDTH_PX,
        NARROW_VIEWPORT_MAX_PX,
    )
    from capa_simulation.components.plotly_layout import hover_chart_config, static_chart_config
    from capa_simulation.design import tokens

    out = built.blocks
    months = [row.month for row in result.months]
    month = (
        asked.month if asked.month is not None and asked.month in months else default_month(result)
    )
    built.resolved["month"] = month
    built.resolved["month_picked"] = asked.month is not None and asked.month in months

    def build() -> tuple[Any, Any, list[int]]:
        chart = rate_figure(
            result, labels, selected_month=month, show_proportional=proportional, generation=0
        )
        sheet = build_sheet_canvas(
            result, labels, selected_month=month, show_proportional=proportional, generation=0
        )
        above = rate_axis(result, labels, show_proportional=proportional).above_months
        return chart, sheet, list(above)

    chart, sheet, above = build_in_mode(theme, build)
    out[f"{VIEW}/chart"] = figure_payload(chart, mode=theme, config=hover_chart_config())
    out[f"{VIEW}/sheet.labels"] = figure_payload(
        sheet.labels,
        mode=theme,
        config=static_chart_config(),
    )
    out[f"{VIEW}/sheet.months"] = figure_payload(
        sheet.months,
        mode=theme,
        config=hover_chart_config(),
    )
    out[f"{VIEW}/chart.frame"] = {
        "title": "월별 확보율",
        "help": chart_help(above=bool(above)),
        "min_width": chart_min_width_px(len(months)),
    }
    count = len(months)
    out[f"{VIEW}/sheet.frame"] = {
        "title": "월별 계산표",
        "help": sheet_help(result, labels.today),
        "label_width": DASHBOARD_LABEL_COLUMN_WIDTH_PX,
        "narrow_label_width": NARROW_LABEL_COLUMN_WIDTH_PX,
        "narrow_max": NARROW_VIEWPORT_MAX_PX,
        "month_width": tokens.MONTH_COLUMN_WIDTH_PX,
        "visible_months": min(max(count, 1), tokens.DASHBOARD_MONTH_SCROLL_THRESHOLD),
        "months": months,
        "height": int(sheet.height),
    }
    shortage = short_lines(result)
    overdrawn = overdrawn_lines(result)
    if shortage or overdrawn:
        out[f"{VIEW}/short"] = {
            "title": "가용이 모자란 달",
            "help": SHORT_REASON_TEXT,
            "line": shortage or None,
            "months": short_month_lines(result),
            "overdrawn": overdrawn,
        }


def _finish(built: Built) -> Built:
    built.blocks[f"{VIEW}/alerts"] = {"items": [*built.main_notes, *built.alerts]}
    return built


# --------------------------------------------------------------------------- 창구
def view_route(request: Request) -> JSONResponse:
    """제약 시뮬레이션 화면 값 묶음. 공식버전이 없으면 거절이 아니라 그 장면(빈 상태 회색 줄)."""
    from capa_simulation.api.app import _meta, _versions, database, envelope, refusal
    from capa_simulation.api.figures import FigureError, parse_mode

    query = request.query_params
    mode = parse_mode(query.get("theme"))
    if mode is None:
        return refusal(422, "bad_theme", "테마 값이 아닙니다(light · dark).")
    try:
        asked = parse(query)
    except RequestError as error:
        return refusal(422, error.code, error.message)
    try:
        ref = calc_entry.parse_source(query.get("source"))
        try:
            source = calc_entry.open_source(database(), ref)
        except calc_entry.NoRevision:
            selected = calc_entry.default_period(query.get("from"), query.get("to"))
            data = {
                "blocks": no_revision_blocks(database(), selected),
                "meta": _meta(request, selected, None),
            }
            return envelope(data)
        selected = calc_entry.selected_period(source, query.get("from"), query.get("to"))
    except calc_entry.SourceError as error:
        return refusal(error.status, error.code, error.message)
    try:
        built = compute_view(source, selected, asked, theme=mode)
    except RequestError as error:
        return refusal(422, error.code, error.message)
    except FigureError as error:
        return refusal(500, "figure_refused", f"그림을 브라우저 꼴로 싣지 못했습니다 — {error}")
    meta = {**_meta(request, selected, source), "resolved": built.resolved, "theme": mode}
    return envelope({"blocks": built.blocks, "meta": meta}, versions=_versions(source))


def compute_view(
    source: CalcSource, selected: tuple[int, int], asked: Asked, *, theme: Mode
) -> Built:
    """창구 · 시험이 함께 부르는 입구 — 모드(제약 영향 · 개조 일정)는 질의 `mode`."""
    built = compute(source, selected, asked, mode=asked.mode, theme=theme)
    return built


def no_revision_blocks(database: str, selected: tuple[int, int]) -> dict[str, Any]:
    """공식버전이 없는 장면 — 공통 진입이 멈춘 갈래(카드 표지 · 잠긴 공정 줄 · 빈 상태 회색 줄).

    지금 화면은 멈춘 회차에도 설비 줄을 연다 — 조회 조건 패널에 「설비 시나리오」 칸이 서고 설비
    줄의 `SB-20` 상태 알림이 실린다(`compute` 의 멈춤 갈래와 같은 꼴 — 반박 F1 (4))."""
    from capa_simulation.api.space_editor import open_session
    from capa_simulation.api.static_capa_view import process_labels
    from capa_simulation.io.reference_cache import NO_OFFICIAL_MESSAGE, NoActiveRevision
    from capa_simulation.page_bootstrap import bootstrap_error_message, stopped_field_value
    from capa_simulation.persistence.equipment_repository import legacy_trace_message
    from capa_simulation.sidebar_status import NO_PROCESS_MARK

    labels = process_labels(database)
    message = bootstrap_error_message(NoActiveRevision(NO_OFFICIAL_MESSAGE), labels=labels)
    session = _try_session(open_session)
    notes = [_error_note(message, text="제약 시뮬레이션을 준비하지 못했습니다")]
    if session is not None:
        notes.append(_equipment_notes(session, legacy_trace_message)[1])
    return {
        f"{VIEW}/title": {"items": [TITLE]},
        f"{VIEW}/conditions": _conditions(
            None,  # type: ignore[arg-type]
            selected,
            period=("selected", *selected),
            session=session,
            process_value=stopped_field_value(message),
            process_disabled=True,
        ),
        f"{VIEW}/card": {
            "items": [CARD_LABEL, NO_PROCESS_MARK],
            "label": CARD_LABEL,
            "icon": CARD_ICON,
            "stopped": NO_PROCESS_MARK,
        },
        f"{VIEW}/error": _error_block(message),
        f"{VIEW}/alerts": {"items": notes},
    }


def schedule_view_route(request: Request) -> JSONResponse:
    """지문 판 — 「개조 일정」 모드 묶음(질의 `mode=schedule` 과 같은 창구). 지문 등록표가 덩이를
    경로로 가르므로
    (`api.path`) 모드를 경로로 든 자리 하나를 둔다 — 화면은 쓰지 않는다."""
    from urllib.parse import urlencode

    params = [(key, value) for key, value in request.query_params.multi_items() if key != "mode"]
    scope = dict(request.scope)
    scope["query_string"] = urlencode([*params, ("mode", "schedule")]).encode("ascii")
    return view_route(Request(scope, request.receive))


ROUTES: Final[tuple[Route, ...]] = (
    Route(PATH, view_route, methods=["GET"]),
    Route(f"{PATH}/schedule", schedule_view_route, methods=["GET"]),
)
