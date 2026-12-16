# Purpose: 색 기준 「설비 상태」 · 「효율 차이」 의 창구 재료 — 막기 · 질의 · 셈 · 층 표지 ·
# FAB 줄 · 카드 칸을 한 곳에 둔다.

"""Space 도면의 색 기준 둘(새 화면만) — 「설비 상태」 · 「효율 차이」.

- **막기** — 구현 중 화면 등급(`screen.unfinished`)이 없는 사람에게는 선택지를 세우지 않고, 그
  기준으로 **보기**를 청하면 403 `basis_hidden` 이다. 배치 편집 · 적용 요청은 막지 않고 기본 색
  기준으로 조용히 받는다(그때는 어차피 쉬는 보기이고, 쓰기의 벽은 `write_gate` 다).
- **셈** — 판정은 `services/space_live_layer`, 값은 원천이 준다. 원천을 들이는 자리는 `load` 의 한
  줄뿐이라 실제 원천이 붙으면 그 줄을 바꾼다. 무리 가운데 값이 층 · 공정 거름에 따라 달라지지 않게
  늘 **설비 전체**로 셈하고 층은 제 호기만 고른다. 앱이 지은 값이면 표지 「가상 데이터」 가 도면 ·
  카드에 함께 선다.
- **시각** — 상태는 한국 시각의 5분 칸마다 바뀐다. 같은 칸이면 층 · FAB · 3D · 다른 사람이 같은
  그림이고, 다음 칸까지 남은 시간(`meta`)을 화면에 줘 그때 한 번 다시 묻게 한다. 효율은 어제까지
  4주라 다시 묻지 않는다.

켜지 않은 요청은 이 모듈의 값을 하나도 싣지 않는다 — 지금 앱과 나누는 도면 data 가 그대로다.
아무것도 저장하지 않는다.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import partial
from typing import TYPE_CHECKING, Any, Final

from capa_simulation.korea_time import KST, kst_clock
from capa_simulation.services.space_color_basis import (
    COLOR_BASIS_EFFICIENCY,
    COLOR_BASIS_STATE,
    LIVE_BASES,
)

if TYPE_CHECKING:
    import pandas as pd

    from capa_simulation.api.space_editor import SpaceContext
    from capa_simulation.services.floor_layout_profile import FloorKey

# 새 색 기준을 막는 동작 · 막힌 보기 요청의 거절 코드.
ACTION: Final = "screen.unfinished"
HIDDEN_CODE: Final = "basis_hidden"

# 상태가 바뀌는 칸과, 칸이 바뀐 뒤 화면이 다시 묻는 덤 · 바닥(밀리초).
SLOT: Final = timedelta(minutes=5)
REFRESH_SLACK_MS: Final = 500
REFRESH_FLOOR_MS: Final = 1_000
_DAY: Final = timedelta(days=1)
_SEED: Final = re.compile(r"[0-9]{1,4}")
_CLOCK: Final = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")

VIRTUAL_MARK: Final = "가상 데이터"
VIRTUAL_HELP: Final = (
    "상태 · 효율 값은 앱이 지어낸 것입니다. 호기 이름 · 자리 · 공정 · 모델은 저장된 그대로입니다. "
    "가용대수 · 확보율 · CSV 에 들지 않고 저장하지 않습니다."
)
BASIS_HELP: Final = (
    "「설비 상태」 는 지금 가동 · 대기 · 고장 · PM 을, 「효율 차이」 는 최근 4주 효율이 같은 공정 "
    "· 모델의 가운데 값에서 벗어난 만큼을 칠합니다."
)
REMAKE_LABEL: Final = "다시 만들기"
REMAKE_HELP: Final = "가상 값을 새로 지어 다시 칠합니다. 새로고침하면 처음 값입니다."
REMAKE_LOCK: Final = "배치 편집 중에는 쉽니다 — 편집을 끄면 다시 칠합니다."
PINNED_NOTES: Final[Mapping[str, str]] = {
    COLOR_BASIS_STATE: "설비 상태는 지금만 — 색 기준을 바꾸면 고른 날로 돌아갑니다",
    COLOR_BASIS_EFFICIENCY: "효율 차이는 어제까지 4주 — 색 기준을 바꾸면 고른 날로 돌아갑니다",
}


# --------------------------------------------------------------------------- 막기
def offered() -> bool:
    """이 사람에게 새 색 기준을 세우나(화면 꼴 고르기 — 감사 줄 없음)."""
    from capa_simulation.auth import request_context

    return request_context.screen_allowed(ACTION)


def admitted_basis(basis: str | None, *, resting: bool) -> str | None:
    """질의의 색 기준을 이 사람이 쓸 수 있는 것으로 — 보기 요청이면 막고(403 + 감사 한 줄), 쉬는
    요청(`resting` — 배치 편집 · 적용)은 기본 색 기준으로 조용히 받는다."""
    if basis not in LIVE_BASES:
        return basis
    if resting:
        return basis if offered() else None
    from capa_simulation.api import read_gate

    if read_gate.refused(ACTION):
        from capa_simulation.api.space_editor import SpaceRequestError
        from capa_simulation.auth import grades

        raise SpaceRequestError(403, HIDDEN_CODE, grades.refusal_text(ACTION))
    return basis


# --------------------------------------------------------------------------- 질의 · 시각
@dataclass(frozen=True)
class LiveAsk:
    """요청이 청한 보기 — `at` 은 5분 칸의 시작(한국 시각, 업무 오늘의 날짜)이다."""

    basis: str
    seed: int
    at: datetime


def _now() -> datetime:
    return datetime.now(KST)


def _clock(query: Mapping[str, str]) -> time:
    """지금 시각(한국) — 스위치(`space_editor.TODAY_QUERY_ENV`)가 켜진 판에서만 질의 `now=09:10` 을
    듣는다(시험 · 화면 확인이 칸을 못박는다)."""
    from capa_simulation.api.space_editor import TODAY_QUERY_ENV, SpaceRequestError

    raw = query.get("now")
    if not raw or os.environ.get(TODAY_QUERY_ENV, "").strip() != "1":
        return _now().time()
    found = _CLOCK.fullmatch(raw)
    if found is None:
        raise SpaceRequestError(422, "bad_now", "시각은 09:10 꼴입니다.")
    return time(int(found[1]), int(found[2]))


def parse(query: Mapping[str, str], *, basis: str, today: date) -> LiveAsk:
    """질의 → `LiveAsk`. 시드가 없으면 0(처음 값), 꼴 밖이면 422 다."""
    from capa_simulation.api.space_editor import SpaceRequestError

    raw = query.get("seed") or "0"
    if _SEED.fullmatch(raw) is None:
        raise SpaceRequestError(422, "bad_seed", "시드는 0 ~ 9999 의 정수입니다.")
    moment = datetime.combine(today, _clock(query), tzinfo=KST)
    midnight = datetime.combine(today, time(), tzinfo=KST)
    return LiveAsk(basis, int(raw), moment - (moment - midnight) % SLOT)


def _query(context: SpaceContext) -> Mapping[str, str]:
    return context.extras.get("query") or {}


# --------------------------------------------------------------------------- 셈
@dataclass(frozen=True)
class Live:
    """설비 전체의 판정 — 표의 색인은 모두 `context.all_status` 다.

    `kinds` 는 행마다 부호이고 판정이 없으면 NA 다. `watch` · `mixed` 는 들여다볼 설비인가 · 모델을
    섞어 견줬나(상태는 모두 거짓)다. `mark` 는 행 색인을 받아 호기 칸(`items[].live`)을 짓는다 —
    만 대 공장의 글을 매번 짓지 않게 그리는 층의 행에만 부른다."""

    ask: LiveAsk
    roster: pd.DataFrame
    kinds: pd.Series
    mark: Callable[[Any], dict[str, Any] | None]
    watch: pd.Series
    mixed: pd.Series
    virtual: bool


def load(context: SpaceContext) -> Live | None:
    """이 요청의 판정 — 새 기준을 그리지 않는 요청이면 None. 요청마다 한 번 셈한다(`extras`)."""
    if not context.live_active:
        return None
    held = context.extras.get("live")
    if held is not None:
        return held  # type: ignore[no-any-return]
    import pandas as pd

    from capa_simulation.services import space_live_layer as layer
    from capa_simulation.services import space_virtual_source as source
    from capa_simulation.services.simulation_cache import (
        get_space_efficiency,
        get_space_live_roster,
    )

    ask = parse(_query(context), basis=context.picked_basis, today=context.today)
    snapshot = context.snapshot
    roster, machines, usable = get_space_live_roster(
        snapshot.token,
        context.all_status,
        context.downtime,
        snapshot.unit_keys,
        today=context.today,
    )
    if ask.basis == COLOR_BASIS_STATE:
        asked = roster.loc[roster[layer.WHY_COLUMN].isna(), layer.MACHINE_COLUMN].unique().tolist()
        reading = source.read_states(asked, ask.at, seed=ask.seed)
        kinds = layer.state_kinds(roster, reading)
        nowhere = pd.Series(False, index=roster.index)
        mark = partial(_state_mark, roster, kinds, reading, ask.at)
        live = Live(ask, roster, kinds, mark, nowhere, nowhere, reading.virtual)
    else:
        judged, virtual = get_space_efficiency(
            snapshot.token,
            machines,
            usable,
            partial(source.read_efficiency, seed=ask.seed),
            today=context.today,
            source_key=str(ask.seed),
        )
        kinds = layer.efficiency_kinds(roster, judged)
        live = Live(
            ask,
            roster,
            kinds,
            partial(_efficiency_mark, roster, kinds, judged),
            layer.watch_rows(roster, judged),
            layer.mixed_rows(roster, judged),
            virtual,
        )
    context.extras["live"] = live
    return live


# 상자 안 짧은 글 — 가동은 글이 없다(면 색이 가장 넓은 보통 상태라 말이 군더더기다).
_STATE_TEXTS: Final[Mapping[str, str]] = {
    "idle": "대기",
    "down": "고장",
    "pm": "PM",
    "unknown": "?",
}


def _state_mark(
    roster: pd.DataFrame, kinds: pd.Series, reading: Any, at: datetime, row: Any
) -> dict[str, Any] | None:
    import pandas as pd

    from capa_simulation.services import space_live_layer as layer

    if pd.isna(kinds.at[row]):
        return None
    kind = str(kinds.at[row])
    mark: dict[str, Any] = {"code": kind, "name": layer.STATE_LABELS[kind]}
    if kind in _STATE_TEXTS:
        mark["text"] = _STATE_TEXTS[kind]
    if kind == layer.STATE_UNKNOWN:
        mark["hatch"] = True
    span = reading.spans.get(roster.at[row, layer.MACHINE_COLUMN])
    return {**mark, "lines": layer.state_lines(kind, span, at)}


def _efficiency_mark(
    roster: pd.DataFrame, kinds: pd.Series, judged: pd.DataFrame, row: Any
) -> dict[str, Any] | None:
    import pandas as pd

    from capa_simulation.services import space_live_layer as layer

    if pd.isna(kinds.at[row]):
        return None
    kind = str(kinds.at[row])
    line = judged.loc[roster.at[row, layer.MACHINE_COLUMN]]
    found = {str(name): value for name, value in line.items()}
    mark: dict[str, Any] = {"code": kind, "name": layer.efficiency_name(found)}
    mixed = bool(not pd.isna(found["basis"]) and found["basis"] == layer.BASIS_PROCESS)
    if mixed or kind == layer.UNJUDGED:
        mark["hatch"] = True
    if found["watch"]:
        mark["text"] = layer.watch_text(int(found["diff"]))
        mark["watch"] = "low" if found["diff"] < 0 else "high"
    why = roster.at[row, layer.WHY_COLUMN]
    return {**mark, "lines": layer.efficiency_lines(found, None if pd.isna(why) else str(why))}


# --------------------------------------------------------------------------- 도면 칸
@dataclass(frozen=True)
class LiveFloor:
    """층 도면 하나의 재료 — `looks` 는 설비명 → 면 · 글자색 · 호기 칸(판정 있는 호기만), `legend`
    는 범례 칸, `head` 는 도면 머리(`head`)다."""

    looks: dict[str, dict[str, Any]]
    legend: list[dict[str, Any]]
    head: dict[str, Any]


def head(live: Live) -> dict[str, Any]:
    """도면 머리 — 종류 · 표지 낱말(앱이 지은 값일 때만) · 범례와 인쇄 제목 칸의 짧은 줄."""
    state = live.ask.basis == COLOR_BASIS_STATE
    note = (
        f"{kst_clock(live.ask.at, '%H:%M')} 에 지은 값"
        if state
        else "최근 4주 · 같은 공정 · 모델 대비"
    )
    return {
        "kind": "state" if state else "efficiency",
        "mark": VIRTUAL_MARK if live.virtual else "",
        "notes": [note],
    }


def _legend_kinds(basis: str) -> list[tuple[str, str]]:
    """범례 면 칸의 차례와 이름 — 판정 부호 다음에 판정이 없는 호기."""
    from capa_simulation.services import space_live_layer as layer

    if basis == COLOR_BASIS_STATE:
        return [*layer.STATE_LABELS.items(), (layer.ABSENT, layer.NO_STATE_LABEL)]
    return [
        *((band, layer.BAND_LABELS[band]) for band in layer.BANDS),
        (layer.UNJUDGED, layer.UNJUDGED_LABEL),
        (layer.ABSENT, layer.NO_EFFICIENCY_LABEL),
    ]


def floor_parts(
    context: SpaceContext, live: Live, *, counted: pd.DataFrame, mark_counts: Mapping[str, float]
) -> LiveFloor:
    """층 도면의 호기 면 · 칸과 범례. `counted` 는 그 층에서 세는 배치 행(`rows["counted"]`)이고
    대수는 그 설비지분 합이다 — 면 칸의 합이 요약의 「배치 N대」 와 같다. `mark_counts` 는
    `space_legend_counts` 결과이고 테 · 덧표시 칸만 쓴다."""
    from capa_simulation.components.space_layout import live_legend_entries, row_unit_shares
    from capa_simulation.design import tokens
    from capa_simulation.services.equipment_contract import EQUIPMENT_ID_COLUMN
    from capa_simulation.services.space_live_layer import kind_counts

    looks: dict[str, dict[str, Any]] = {}
    for row, name in counted[EQUIPMENT_ID_COLUMN].items():
        mark = live.mark(row)
        if mark is not None:
            code = mark["code"]
            looks[str(name).strip()] = {
                "fill": tokens.SPACE_LIVE_FILLS[code],
                "ink": tokens.SPACE_LIVE_INKS[code],
                "live": mark,
            }
    shares = row_unit_shares(counted)
    totals = kind_counts(live.kinds.loc[counted.index], shares)
    legend = live_legend_entries(
        [(code, label, totals.get(code, 0.0)) for code, label in _legend_kinds(live.ask.basis)],
        mark_counts,
        watch=float(shares[live.watch.loc[counted.index]].sum()),
        mixed=float(shares[live.mixed.loc[counted.index]].sum()),
    )
    return LiveFloor(looks, legend, head(live))


def fab_lines(context: SpaceContext, live: Live) -> dict[FloorKey, str]:
    """FAB 층 블록 셋째 줄 — 「고장 4대 · PM 5대」 · 「들여다볼 설비 3대」. 판정이 붙은 호기가 없는
    층(상태 모름 · 판정 안 함뿐인 층도)에는 줄이 없다 — 「없음」 은 본 층에서만 하는 말이다."""
    from capa_simulation.components.space_layout import row_unit_shares
    from capa_simulation.services import space_live_layer as layer
    from capa_simulation.services.equipment_units import format_unit_count

    counted = context.rows["counted"]
    kinds = live.kinds.loc[counted.index]
    if live.ask.basis == COLOR_BASIS_STATE:
        nothing = "고장 · PM 없음"
        named = [
            (layer.STATE_LABELS[kind], kinds.eq(kind).fillna(False).astype(bool))
            for kind in (layer.STATE_DOWN, layer.STATE_PM)
        ]
    else:
        nothing = f"{layer.WATCH_LABEL} 없음"
        named = [(layer.WATCH_LABEL, live.watch.loc[counted.index])]
    judged = kinds.notna() & ~kinds.isin([layer.STATE_UNKNOWN, layer.UNJUDGED])
    shares = row_unit_shares(counted)
    lines: dict[FloorKey, str] = {}
    for (building, floor), rows in counted.groupby(["동", "층"]).groups.items():
        if not judged.loc[rows].any():
            continue
        totals = [(name, float(shares.loc[rows][mask.loc[rows]].sum())) for name, mask in named]
        said = [f"{name} {format_unit_count(total)}대" for name, total in totals if total > 0]
        lines[(str(building), str(floor))] = " · ".join(said) or nothing
    return lines


# --------------------------------------------------------------------------- 카드 · 답 머리
def card_parts(context: SpaceContext) -> dict[str, Any] | None:
    """「Space 조건」 카드의 새 선택지 둘과, 고른 요청의 표지 · 「다시 만들기」. 볼 수 없는 사람 ·
    호기 없는 화면이면 None 이다. 배치 편집 중에는 칠한 가상 값이 없어 표지도 없고 단추가 잠긴다."""
    if context.no_fleet or not offered():
        return None
    picked: dict[str, Any] | None = None
    if context.live_requested:
        live = load(context)
        virtual = live is not None and live.virtual
        picked = {
            "mark": (
                {"icon": "science", "text": VIRTUAL_MARK, "help": VIRTUAL_HELP} if virtual else None
            ),
            "remake": {
                "label": REMAKE_LABEL,
                "help": REMAKE_HELP,
                "lock": None if context.live_active else REMAKE_LOCK,
            },
        }
    return {"options": list(LIVE_BASES), "help": BASIS_HELP, "picked": picked}


def meta(context: SpaceContext) -> dict[str, Any] | None:
    """도면 답의 `meta.live` — 다음 칸까지 남은 밀리초(그린 요청만). 효율은 날 단위라 None 이다.

    셈하는 사이 칸이 넘어갔으면 바닥 값이다(바로 다시 묻는다). 하루 안 시각끼리 견준다 — 업무 오늘의
    날짜로 못박은 칸과 서버 날짜가 달라도 남은 시간은 같다."""
    live = load(context)
    if live is None:
        return None
    if live.ask.basis != COLOR_BASIS_STATE:
        return {"refreshMs": None}
    now = datetime.combine(live.ask.at.date(), _clock(_query(context)), tzinfo=KST)
    left = SLOT - (now - live.ask.at) % _DAY
    return {
        "refreshMs": max(REFRESH_FLOOR_MS, left // timedelta(milliseconds=1) + REFRESH_SLACK_MS)
    }
