# Purpose: 설비 상태 · 효율 원천 값을 호기에 붙여 상태 묶음 · 무리 견줌 · 구간 · 대수를 정한다.

"""Space 색 기준 「설비 상태」 · 「효율 차이」 의 판정.

원천(`space_virtual_source`, 나중에는 실제 원천)이 주는 것은 설비마다의 상태 · 시작과 설비 × 날의
효율 · 기준 · 돈 시간까지다. 어느 호기에 붙이고 어떻게 읽나는 모두 여기서 정하므로 원천을 갈아
끼워도 이 파일은 그대로다. 색은 모른다(`design/tokens` · 화면 몫).

- **설비 열쇠**(`machine_keys`) — 그 설비 행들의 호기 키(`unit_key`) 가운데 글자 차례로 가장 뒤인
  것이다. 이름을 바꿔도 그대로다. 모듈 묶음은 설비 한 대라 원천 값도 견줌도 하나다.
- **상태 없음** — 반입 전 · 보관 · 정지 중 · 운영 비가동 · 셋업 진행중인 호기는 원천이 무엇을
  말하든 상태를 붙이지 않는다(앱이 돌지 않는다고 이미 아는 호기다). 까닭은 행마다 제 것이라 모듈
  하나만 멈췄으면 그 상자만 비고 나머지는 설비의 상태를 받는다. **상태 모름** 은 상태가 있어야
  하는데 원천이 말하지 않은 설비다 — 정상으로 치지 않는다.
- **효율 차이** — 설비의 최근 4주(어제까지 28일) Gap(실적 − 기준, 돈 시간으로 무게를 준 평균)에서
  같은 공정소분류 · 같은 모델 무리의 가운데 값을 뺀 것이다. 흩어짐은 1.4826 × MAD 다. 무리 5대 ·
  실적 있는 날 20일에 못 미치면 「판정 안 함」 이다. 모델 무리만 모자라면 같은 공정(모델 섞음)과
  견준 차이를 참고로 칠하되(`basis` 가 `process`) 빗금을 남기고 들여다볼 설비로 짚지 않는다. 모델
  끼리의 차이가 없는 원천(가상 값)만 `watch_mixed` 로 섞은 무리에서도 짚는다.
- 셈은 0.1% 정수다 — 풍선의 세 수(Gap · 가운데 값 · 차이)가 글자로도 맞아떨어진다.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Final

import numpy as np
import numpy.typing as npt
import pandas as pd

from capa_simulation.services.equipment_contract import (
    EQUIPMENT_ID_COLUMN,
    QUAL_DATE_COLUMN,
)
from capa_simulation.services.equipment_units import UNIT_KEY_COLUMN
from capa_simulation.services.performance_actuals import EFFICIENCY_METRIC
from capa_simulation.services.space_unit_state import (
    EXISTING_FLAG_COLUMN,
    LAYOUT_EXIT_COLUMN,
    OFFLINE_SPANS_COLUMN,
    OFFLINE_STATE,
    REAL_ALWAYS_COLUMN,
    REAL_FROM_COLUMN,
    REAL_STATE,
    STOP_ON_COLUMN,
    STOPPED_STATE,
    STORAGE_COLUMN,
    STORAGE_STATE,
    VISIBLE_STATE,
)

# 설비(줄) × 날(칸) 배열.
IntGrid = npt.NDArray[np.int64]
BoolGrid = npt.NDArray[np.bool_]

PROCESS_COLUMN: Final = "공정소분류"
MODEL_COLUMN: Final = "Model"

# ------------------------------------------------------------------ 상태 묶음
STATE_RUN: Final = "run"
STATE_IDLE: Final = "idle"
STATE_DOWN: Final = "down"
STATE_PM: Final = "pm"
STATE_UNKNOWN: Final = "unknown"
STATES: Final = (STATE_RUN, STATE_IDLE, STATE_DOWN, STATE_PM, STATE_UNKNOWN)
STATE_LABELS: Final[Mapping[str, str]] = {
    STATE_RUN: "가동",
    STATE_IDLE: "대기",
    STATE_DOWN: "고장",
    STATE_PM: "PM",
    STATE_UNKNOWN: "상태 모름",
}

# ------------------------------------------------------------------ 효율 차이(0.1% 정수)
WINDOW_DAYS: Final = 28
MIN_DAYS: Final = 20
MIN_PEERS: Final = 5
SPREAD_FACTOR: Final = 2.5
MIN_DIFF: Final = 50
# 정규 흩어짐에서 MAD 를 표준편차와 같은 잣대로 옮기는 값.
MAD_SCALE: Final = 1.4826
BANDS: Final = ("low2", "low1", "mid", "high1", "high2")
BAND_LABELS: Final[Mapping[str, str]] = {
    "low2": "−6% 아래",
    "low1": "−6 ~ −3%",
    "mid": "±3% 안",
    "high1": "+3 ~ +6%",
    "high2": "+6% 위",
}
NEAR_EDGE: Final = 30
FAR_EDGE: Final = 60
UNJUDGED: Final = "none"
BASIS_MODEL: Final = "model"
BASIS_PROCESS: Final = "process"
UNJUDGED_LABEL: Final = "판정 안 함"
WATCH_LABEL: Final = "들여다볼 설비"
MIXED_LABEL: Final = "모델 섞어 견줌"
# 칠할 것이 없는 행 — 범례의 기본 회색 칸.
ABSENT: Final = "absent"
NO_STATE_LABEL: Final = "상태 없음"
NO_EFFICIENCY_LABEL: Final = "효율 없음"

# ------------------------------------------------------------------ 상태를 붙이지 않는 까닭
WHY_PRE: Final = "반입 전"
WHY_STORAGE: Final = "보관"
WHY_STOPPED: Final = "정지 중"
WHY_OFFLINE: Final = "운영 비가동"
WHY_SETUP: Final = "셋업 진행중"
# 실물인 설비의 까닭 차례 — 앞이 이긴다.
_WHY_ORDER: Final = (WHY_STORAGE, WHY_STOPPED, WHY_OFFLINE, WHY_SETUP)

# `live_roster` 결과 칸.
MACHINE_COLUMN: Final = "설비열쇠"
WHY_COLUMN: Final = "상태없음까닭"
REAL_COLUMN: Final = "실물"


@dataclass(frozen=True)
class StateSpan:
    """설비 하나의 지금 상태(`STATES` 의 앞 넷)와 그 상태가 시작된 시각(시각대 있음)."""

    state: str
    since: datetime


@dataclass(frozen=True)
class StateReading:
    """상태 원천의 답 — 말하지 않은 설비는 `spans` 에 없다. `virtual` 이면 앱이 지은 값이다."""

    spans: Mapping[str, StateSpan]
    virtual: bool


@dataclass(frozen=True)
class EfficiencyReading:
    """효율 원천의 답 — 설비(줄) × 날(칸, `first` 부터) 정수 배열 셋.

    `actual` · `standard` 는 0.1%, `minutes` 는 돈 시간(계획시간 − 재공 없음, 분)이다. 0 분은 돌지
    않은 날이고 그날 효율은 보지 않는다. 하루에 제품이 여럿이면 원천 쪽이 돈 시간으로 무게를 줘 한
    칸으로 합쳐 준다."""

    machines: tuple[str, ...]
    first: date
    actual: IntGrid
    standard: IntGrid
    minutes: IntGrid
    virtual: bool


# ------------------------------------------------------------------ 명단
def machine_keys(status: pd.DataFrame, unit_keys: Mapping[str, str]) -> pd.Series:
    """행마다 그 설비의 열쇠. `unit_keys` 는 설비명 → 호기 키(`EquipmentSnapshot.unit_keys`)이고,
    키가 없는 이름은 설비명이 열쇠다.

    설비 마스터 **전체**를 넘긴다 — 층 · 공정으로 거른 표를 넘기면 묶음이 잘려 열쇠가 달라진다.
    가장 뒤 글자를 쓰는 까닭: 옛 키는 `n` + 16진수이고 새 키는 16진수라, 옛 묶음에 새 모듈이
    들어와도 열쇠가 그대로다."""
    names = status[EQUIPMENT_ID_COLUMN].astype("string").str.strip()
    last: dict[str, str] = {}
    groups = status[UNIT_KEY_COLUMN].tolist()
    for group, name in zip(groups, names.tolist(), strict=True):
        last[group] = max(last.get(group, ""), unit_keys.get(name, name))
    return pd.Series([last[group] for group in groups], index=status.index, dtype="string")


def live_roster(
    status: pd.DataFrame, states: pd.DataFrame, unit_keys: Mapping[str, str]
) -> pd.DataFrame:
    """행마다 설비 열쇠 · 실물로 서 있나 · 상태를 붙이지 않는 까닭(없으면 NA). 색인은 `status` 다.

    `status` 는 오늘의 설비 마스터 전체(`get_space_equipment_status`), `states` 는 그 표의 오늘 판정
    (`space_unit_state.unit_states_at`)이다. 셋업 진행중은 실물인데 가용이 아니고 다른 까닭이 없는
    호기다.

    까닭은 **행마다 제 것**이다 — 모듈 하나가 멈춰 있으면 그 행만 까닭을 갖는다(도면의 정지 빗금 ·
    비가동 표식과 같은 축)."""
    keys = machine_keys(status, unit_keys)
    real = states[VISIBLE_STATE] & states[REAL_STATE]
    rank = np.select(
        [
            states[STORAGE_STATE],
            states[STOPPED_STATE],
            states[OFFLINE_STATE],
            ~status["가용여부"].fillna(False).astype(bool),
        ],
        list(range(1, len(_WHY_ORDER) + 1)),
        default=0,
    )
    own = pd.Series(rank, index=status.index).map(dict(enumerate(_WHY_ORDER, start=1)))
    why = own.astype("string").where(real, WHY_PRE)
    return pd.DataFrame({MACHINE_COLUMN: keys, REAL_COLUMN: real, WHY_COLUMN: why})


# ------------------------------------------------------------------ 설비 상태
def state_kinds(roster: pd.DataFrame, reading: StateReading) -> pd.Series:
    """행마다 상태 묶음(`STATES`) — 상태를 붙이지 않는 행은 NA. 원천이 말하지 않았거나 다섯 밖의
    말을 하면 「상태 모름」 이다."""
    known = set(STATES)

    def kind(machine: str) -> str:
        span = reading.spans.get(machine)
        return span.state if span is not None and span.state in known else STATE_UNKNOWN

    kinds = roster[MACHINE_COLUMN].map(kind).astype("string")
    return kinds.where(roster[WHY_COLUMN].isna())


def elapsed_text(minutes: int) -> str:
    """이어진 시간 — 「35분」 · 「2시간 10분」 · 「1일 3시간」."""
    if minutes < 60:
        return f"{max(minutes, 0)}분"
    hours, rest = divmod(minutes, 60)
    if hours < 24:
        return f"{hours}시간 {rest}분" if rest else f"{hours}시간"
    days, rest = divmod(hours, 24)
    return f"{days}일 {rest}시간" if rest else f"{days}일"


def state_lines(kind: str, span: StateSpan | None, at: datetime) -> list[tuple[str, str]]:
    """풍선 줄(이름, 값). 시작 시각은 적지 않고 `at` 까지 이어진 시간만 적는다."""
    lines = [("상태", STATE_LABELS[kind])]
    if span is not None and kind != STATE_UNKNOWN:
        minutes = int((at - span.since).total_seconds()) // 60
        lines.append(("이어진 시간", elapsed_text(minutes)))
    return lines


def kind_counts(kinds: pd.Series, shares: pd.Series) -> dict[str, float]:
    """묶음마다 대수 — 설비지분 합(「배치 N대」 와 같은 축). NA 는 `ABSENT` 로 세어 합이 늘 배치
    대수다."""
    totals = shares.groupby(kinds.fillna(ABSENT)).sum()
    return {str(kind): round(float(total), 6) for kind, total in totals.items()}


# ------------------------------------------------------------------ 효율 차이
def efficiency_window(today: date) -> tuple[date, date]:
    """견주는 기간(양 끝 포함) — 어제까지 28일. 오늘은 아직 다 돌지 않은 날이라 뺀다."""
    return today - timedelta(days=WINDOW_DAYS), today - timedelta(days=1)


def usable_days(status: pd.DataFrame, boundaries: pd.DataFrame, first: date) -> BoolGrid:
    """행 × 28일 — 그날 그 호기가 가용이었나(견줌에 드는 날). 반입 · Qual 전, 정지일부터,
    도면이탈일부터(정지일이나 반출/이설일 하나만 적힌 설비), 운영 비가동 구간(양 끝 포함), 보관은
    아니다. 원천에 값이 있어도 이 날들은 세지 않는다 — 나간 설비가 무리의 가운데 값 · 대수에 들지
    않는다."""
    days = np.array([np.datetime64(first + timedelta(days=step)) for step in range(WINDOW_DAYS)])
    days = days.astype("datetime64[ns]")[None, :]

    def column(values: pd.Series) -> npt.NDArray[np.datetime64]:
        return values.to_numpy(dtype="datetime64[ns]")[:, None]

    existing = status[EXISTING_FLAG_COLUMN].eq("Y").fillna(False).to_numpy(dtype=bool)[:, None]
    always = boundaries[REAL_ALWAYS_COLUMN].to_numpy(dtype=bool)[:, None]
    usable = existing | (column(status[QUAL_DATE_COLUMN]) <= days)
    usable &= always | (column(boundaries[REAL_FROM_COLUMN]) <= days)
    usable &= ~(column(boundaries[STOP_ON_COLUMN]) <= days)
    usable &= ~(column(boundaries[LAYOUT_EXIT_COLUMN]) <= days)
    usable &= ~boundaries[STORAGE_COLUMN].to_numpy(dtype=bool)[:, None]
    for row, spans in enumerate(boundaries[OFFLINE_SPANS_COLUMN]):
        for start, end in spans:
            inside = days[0] >= np.datetime64(start)
            if end is not None:
                inside &= days[0] <= np.datetime64(end)
            usable[row] &= ~inside
    return usable


def machine_table(
    status: pd.DataFrame, roster: pd.DataFrame, usable: BoolGrid
) -> tuple[pd.DataFrame, BoolGrid]:
    """설비마다 한 줄(색인 = 설비 열쇠, 칸 공정 · 모델)과 설비 × 28일 가용 — 묶음은 모듈 하나라도
    가용이던 날이면 든다."""
    codes, machines = pd.factorize(roster[MACHINE_COLUMN])
    first_rows = pd.Series(codes).drop_duplicates().index
    table = pd.DataFrame(
        {
            PROCESS_COLUMN: status[PROCESS_COLUMN].to_numpy()[first_rows],
            MODEL_COLUMN: status[MODEL_COLUMN].to_numpy()[first_rows],
        },
        index=pd.Index(machines, name=MACHINE_COLUMN),
    )
    held = np.zeros((len(machines), usable.shape[1]), dtype=bool)
    np.logical_or.at(held, codes, usable)
    return table, held


def _group_key(values: pd.Series) -> pd.Series:
    """무리 이름 — 앞뒤 공백 · 대소문자를 가리지 않는다. 빈 칸은 NA(무리 없음)."""
    text = values.astype("string").str.strip().str.casefold()
    return text.mask(text.eq(""))


def band_of(diff: int) -> str:
    """차이(0.1%) → 구간. 딱 ±3.0% 는 `mid`, 딱 ±6.0% 는 안쪽 구간이다."""
    size = abs(diff)
    step = (size > NEAR_EDGE) + (size > FAR_EDGE)
    return BANDS[2 + (step if diff > 0 else -step)]


def judge_efficiency(
    machines: pd.DataFrame,
    held: BoolGrid,
    reading: EfficiencyReading,
    *,
    watch_mixed: bool = False,
) -> pd.DataFrame:
    """설비마다 판정 한 줄 — 색인은 `machines` 와 같다.

    `watch_mixed` 는 모델끼리의 차이가 없다고 아는 원천(가상 값)에서만 참이다 — 5대를 채운 모델이
    하나도 없는 공정에서는 모델을 섞은 무리에서도 짚는다. 실제 값에서 켜면 모델의 차이가 설비의
    차이로 읽힌다.

    칸: `days` 실적 있는 날 · `actual` · `standard` · `gap`(0.1%, 그런 날이 없으면 NaN) · `basis`
    견준 무리(`model` 같은 모델 · `process` 모델 섞음 · 못 견주면 NA) · `peers` 그 무리 대수 ·
    `median` 무리 가운데 Gap · `spread` 흩어짐 · `diff` = gap − median · `kind` 구간(`BANDS`) 또는
    `none` · `watch` 들여다볼 설비.
    """
    minutes = np.where(held, reading.minutes, 0)
    total = minutes.sum(axis=1)
    ran = total > 0

    def average(values: IntGrid) -> pd.Series:
        mean = np.rint((minutes * values).sum(axis=1) / np.where(ran, total, 1))
        return pd.Series(mean, index=machines.index).where(ran)

    actual, standard = average(reading.actual), average(reading.standard)
    out = pd.DataFrame(
        {
            "days": (minutes > 0).sum(axis=1),
            "actual": actual,
            "standard": standard,
            "gap": actual - standard,
        },
        index=machines.index,
    )
    process, model = _group_key(machines[PROCESS_COLUMN]), _group_key(machines[MODEL_COLUMN])
    ready = out["days"].ge(MIN_DAYS) & process.notna()
    same = _compare(out["gap"], ready & model.notna(), [process, model])
    wide = _compare(out["gap"], ready, [process])
    by_model = same["peers"].ge(MIN_PEERS)
    by_process = ~by_model & wide["peers"].ge(MIN_PEERS)

    out["basis"] = pd.Series(pd.NA, index=out.index, dtype="string")
    out["basis"] = out["basis"].mask(by_process, BASIS_PROCESS).mask(by_model, BASIS_MODEL)
    # 견주지 못한 설비의 `peers` 는 모자란 무리의 대수다(풍선 「견줄 같은 모델 3대」).
    out["peers"] = same["peers"].mask(by_process, wide["peers"])
    for name in ("median", "spread", "diff"):
        out[name] = same[name].where(by_model, wide[name].where(by_process))
    judged = out["basis"].notna()
    out["kind"] = [
        band_of(int(diff)) if ok else UNJUDGED for ok, diff in zip(judged, out["diff"], strict=True)
    ]
    # 같은 모델끼리 견준 설비만 짚는다 — 모델을 섞으면 모델끼리의 차이가 설비의 차이로 읽힌다.
    pointed = by_model
    if watch_mixed:
        pointed = by_model | (by_process & ~process.isin(process[by_model]))
    size = out["diff"].abs()
    out["watch"] = pointed & size.ge(MIN_DIFF) & size.ge(SPREAD_FACTOR * out["spread"])
    return out


def efficiency_kinds(roster: pd.DataFrame, judged: pd.DataFrame) -> pd.Series:
    """행마다 구간 · `none` — 실물이 없는 행(반입 전)은 NA. 정지 중 · 비가동이어도 실적 있는 날이
    모자라지 않으면 판정이 선다(지난 4주의 값이다)."""
    kinds = roster[MACHINE_COLUMN].map(judged["kind"]).astype("string")
    return kinds.where(roster[REAL_COLUMN])


def watch_rows(roster: pd.DataFrame, judged: pd.DataFrame) -> pd.Series:
    """행마다 들여다볼 설비인가 — 실물이 없는 행은 거짓. 범례 · FAB 줄이 지분 합으로 센다."""
    return roster[MACHINE_COLUMN].map(judged["watch"]).eq(True) & roster[REAL_COLUMN]


def mixed_rows(roster: pd.DataFrame, judged: pd.DataFrame) -> pd.Series:
    """행마다 모델을 섞어 견줬나 — 실물이 없는 행은 거짓. 구간 칸과 **겹쳐 세는** 범례 줄이다."""
    basis = roster[MACHINE_COLUMN].map(judged["basis"])
    return basis.eq(BASIS_PROCESS).fillna(False).astype(bool) & roster[REAL_COLUMN]


def _compare(gap: pd.Series, mask: pd.Series, keys: list[pd.Series]) -> pd.DataFrame:
    """무리마다 대수 · 가운데 값 · 흩어짐과 줄마다의 차이(자기도 무리에 든다). `mask` 밖의 줄은
    무리에 들지 않고 NaN 이다."""
    rows = gap[mask].astype("float64")
    by = [key[mask] for key in keys]
    grouped = rows.groupby(by)
    median = grouped.transform("median").round()
    diff = rows - median
    spread = diff.abs().groupby(by).transform("median") * MAD_SCALE
    found = pd.DataFrame(
        {"peers": grouped.transform("size"), "median": median, "spread": spread, "diff": diff}
    ).reindex(gap.index)
    return found.assign(peers=found["peers"].fillna(0).astype("int64"))


# ------------------------------------------------------------------ 글
def percent_text(tenths: int) -> str:
    """효율 값 글 — 「85.0%」(효율 실적 화면과 같은 자리)."""
    return EFFICIENCY_METRIC.value_text(tenths / 1000)


def diff_text(tenths: int) -> str:
    """차이 글 — 「−8.3%」 · 「+6.1%」 · 「0.0%」."""
    sign = "−" if tenths < 0 else "+" if tenths > 0 else ""
    return sign + EFFICIENCY_METRIC.gap_text(abs(tenths) / 1000)


def watch_text(tenths: int) -> str:
    """상자 안 짧은 글 — 「−8%」 · 「+6%」(0 에서 먼 쪽으로 반올림)."""
    return f"{'−' if tenths < 0 else '+'}{(abs(tenths) + 5) // 10}%"


def efficiency_name(row: Mapping[str, Any]) -> str:
    """첫 줄 글 — 구간 이름, 들여다볼 설비면 「−14% · 들여다볼 설비」. 모델을 섞어 견줬으면 그 말을
    뒤에 붙인다(같은 모델 판정과 첫 줄이 같아지지 않게)."""
    name = BAND_LABELS.get(str(row["kind"]), UNJUDGED_LABEL)
    if row["watch"]:
        name = f"{watch_text(int(row['diff']))} · {WATCH_LABEL}"
    mixed = not pd.isna(row["basis"]) and row["basis"] == BASIS_PROCESS
    return f"{name} · {MIXED_LABEL}" if mixed else name


def efficiency_lines(row: Mapping[str, Any], why: str | None) -> list[tuple[str, str]]:
    """풍선 줄(이름, 값). `row` 는 `judge_efficiency` 결과의 한 줄, `why` 는 명단의 까닭이다.

    기준과의 차이에서 무리 가운데 값을 빼면 무리와의 차이다 — 세 수가 줄 순서대로 맞아떨어진다."""
    days, peers = int(row["days"]), int(row["peers"])
    lines: list[tuple[str, str]] = []
    if row["kind"] == UNJUDGED:
        if days < MIN_DAYS:
            reason = why or f"실적 있는 날 {days}일 — {MIN_DAYS}일부터"
        elif peers:
            reason = f"견줄 같은 모델 {peers}대 — {MIN_PEERS}대부터"
        else:
            reason = "견줄 설비 없음"
        lines.append((UNJUDGED_LABEL, reason))
    if not days:
        return lines
    lines.append(("기준과의 차이", diff_text(int(row["gap"]))))
    if row["kind"] != UNJUDGED:
        group = "같은 모델" if row["basis"] == BASIS_MODEL else "모델 섞어"
        lines.append(("무리 가운데 값", f"{diff_text(int(row['median']))} · {group} {peers}대"))
        lines.append(("무리와의 차이", diff_text(int(row["diff"]))))
    actual, standard = percent_text(int(row["actual"])), percent_text(int(row["standard"]))
    lines.append(("4주 효율", f"{actual} · 기준 {standard}"))
    lines.append(("실적 있는 날", f"{days}일"))
    return lines
