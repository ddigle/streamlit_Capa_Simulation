# Purpose: 설비 상태 · 효율 날 값을 (설비 열쇠 · 때 · 시드)의 순수 함수로 짓는 가상 원천이다.

"""Space 「설비 상태」 · 「효율 차이」 시연용 **가상 원천**.

실제 원천이 붙기 전, 저장된 실제 배치 위에 얹을 값을 짓는다. 지어내는 것은 원천 값까지다 —
설비마다의 상태 · 시작과 설비 × 날의 효율 · 기준 · 돈 시간. 어느 호기에 붙이나 · 상태 없음 · 상태
모름 · 무리 견줌 · 들여다볼 설비 · 대수는 `space_live_layer` 가 실제 원천과 똑같이 정한다.

- 입력은 설비 열쇠(`space_live_layer.machine_keys`)와 시각/날짜, 시드뿐이다. 공정 · 모델 · 층 ·
  대수를 보지 않으므로 어떤 설비 마스터에서도 선다. 기준 효율은 그래서 모든 설비가 한 값이다.
- 값은 해시 바이트의 **정수 셈**이다 — `hash()` · 난수 모듈 · 초월함수를 쓰지 않아 서버 ·
  운영체제 · 재시작과 상관없이 같다. 어디에도 쓰지 않는다(DB · 파일 · 버킷).
- 들여다볼 설비는 설비마다 같은 몫으로 심는다(낮은 쪽 5% · 높은 쪽 2.5%). 심은 것이 곧 짚이는
  것은 아니다 — 짚는 것은 판정이다.

실제 원천이 오면 `read_states` · `read_efficiency` 자리에 같은 답(`StateReading` ·
`EfficiencyReading`)을 내는 함수를 짓고 부르는 창구 한 줄을 바꾼다(시드는 빠진다).
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from datetime import date, datetime, timezone
from typing import Any, Final

import numpy as np
import numpy.typing as npt

from capa_simulation.services.space_live_layer import (
    STATE_DOWN,
    STATE_IDLE,
    STATE_PM,
    STATE_RUN,
    EfficiencyReading,
    IntGrid,
    StateReading,
    StateSpan,
)

# ------------------------------------------------------------------ 상태(분)
# 설비마다 첫 자리가 다른 하루짜리 창. 창은 늘 가동으로 열고 「가동 → 멈춤 → 가동 …」 으로 채운다.
# 가동 한 토막이 창보다 짧아 창마다 멈춤이 꼭 하나는 있다 — 시작을 찾을 때 앞 창 하나만 보면 된다.
WINDOW: Final = 1440
RUN_SHORTEST: Final = 60
RUN_SPREAD: Final = 420
# (상태, 256 가운데 몫, 가장 짧은 분, 더 길어질 수 있는 분)
STOPS: Final = (
    (STATE_IDLE, 170, 15, 120),
    (STATE_DOWN, 48, 30, 360),
    (STATE_PM, 38, 120, 360),
)
_STOP_OF: Final = tuple(
    (state, shortest, spread) for state, share, shortest, spread in STOPS for _ in range(share)
)
# 원천이 말하지 않는 설비 — 65536 가운데 몫(6%). 판정이 「상태 모름」 으로 읽는다.
SILENT_SHARE: Final = 3932

# ------------------------------------------------------------------ 효율(0.1% 정수 · 분)
STANDARD: Final = 850
COMMON_GAP: Final = -8
DAY_SPREAD: Final = 45
OWN_SPREAD: Final = 20
LOW_SHARE, LOW_LEAST, LOW_MORE = 3277, 85, 50
HIGH_SHARE, HIGH_LEAST, HIGH_MORE = 1638, 75, 35
# 가끔만 도는 설비 3% — 쉬는 날의 몫(256 가운데)이 크다.
SELDOM_SHARE: Final = 1966
IDLE_DAY, IDLE_DAY_SELDOM = 6, 120
# 재공 없음은 하루의 0 ~ 30%.
RUNDOWN_MOST: Final = 432
# 바이트 넷의 합은 510 둘레의 종 모양이고 표준편차가 약 148 이다.
_SUM_CENTER, _SUM_SPREAD = 510, 148
_CHUNK_DAYS, _DAY_BYTES = 32, 8


def _digest(seed: int, machine: str, what: str, size: int) -> bytes:
    return hashlib.shake_128(f"{seed}\x1f{machine}\x1f{what}".encode()).digest(size)


# ------------------------------------------------------------------ 상태
def _window(seed: int, machine: str, index: int) -> list[tuple[int, int, str]]:
    """창 하나를 빈틈 · 겹침 없이 채운 (시작 분, 끝 분, 상태)."""
    data = _digest(seed, machine, f"state/{index}", 64)
    spans: list[tuple[int, int, str]] = []
    at = step = 0
    while at < WINDOW:
        end = min(at + RUN_SHORTEST + data[step] * RUN_SPREAD // 255, WINDOW)
        spans.append((at, end, STATE_RUN))
        if end == WINDOW:
            break
        state, shortest, spread = _STOP_OF[data[step + 1]]
        at = min(end + shortest + data[step + 2] * spread // 255, WINDOW)
        spans.append((end, at, state))
        step += 3
    return spans


def state_span(seed: int, machine: str, minute: int) -> tuple[str, int] | None:
    """에폭 분 `minute` 의 (상태, 시작한 에폭 분). 원천이 말하지 않는 설비면 None."""
    head = _digest(seed, machine, "state", 4)
    if int.from_bytes(head[:2], "big") < SILENT_SHARE:
        return None
    index, offset = divmod(minute + int.from_bytes(head[2:], "big") % WINDOW, WINDOW)
    start, _, state = next(span for span in _window(seed, machine, index) if offset < span[1])
    if start == 0:
        before, _, last = _window(seed, machine, index - 1)[-1]
        if last == STATE_RUN:
            start = before - WINDOW
    return state, minute - offset + start


def read_states(machines: Sequence[str], at: datetime, *, seed: int = 0) -> StateReading:
    """설비마다 시각 `at`(시각대 있음, 분으로 자름)의 상태와 시작."""
    minute = int(at.timestamp()) // 60
    spans = {}
    for machine in machines:
        found = state_span(seed, machine, minute)
        if found is not None:
            state, since = found
            spans[machine] = StateSpan(state, datetime.fromtimestamp(since * 60, timezone.utc))
    return StateReading(spans=spans, virtual=True)


# ------------------------------------------------------------------ 효율
def _bell(block: npt.NDArray[Any], spread: int) -> IntGrid:
    """마지막 축 바이트 넷 → 0 둘레 종 모양 정수(표준편차 `spread`)."""
    total: IntGrid = block.astype(np.int64).sum(axis=-1) - _SUM_CENTER
    return total * spread // _SUM_SPREAD


def read_efficiency(
    machines: Sequence[str], first: date, last: date, *, seed: int = 0
) -> EfficiencyReading:
    """설비 × 날(`first` ~ `last`, 양 끝 포함)의 실적 · 기준 효율과 돈 시간."""
    days = last.toordinal() - first.toordinal() + 1
    chunks = range(first.toordinal() // _CHUNK_DAYS, last.toordinal() // _CHUNK_DAYS + 1)
    skip = first.toordinal() - chunks[0] * _CHUNK_DAYS
    size = _CHUNK_DAYS * _DAY_BYTES
    heads = b"".join(_digest(seed, machine, "eff", 9) for machine in machines)
    bodies = b"".join(
        _digest(seed, machine, f"eff/{chunk}", size) for machine in machines for chunk in chunks
    )
    head = np.frombuffer(heads, np.uint8).reshape(len(machines), 9).astype(np.int64)
    body = np.frombuffer(bodies, np.uint8).reshape(
        len(machines), len(chunks) * _CHUNK_DAYS, _DAY_BYTES
    )[:, skip : skip + days]

    plant, depth = head[:, 0] * 256 + head[:, 1], head[:, 2]
    seldom = head[:, 3] * 256 + head[:, 4] < SELDOM_SHARE
    own = _bell(head[:, 5:9], OWN_SPREAD)
    own = np.where(plant < LOW_SHARE, -LOW_LEAST - depth * LOW_MORE // 255, own)
    high = (plant >= LOW_SHARE) & (plant < LOW_SHARE + HIGH_SHARE)
    own = np.where(high, HIGH_LEAST + depth * HIGH_MORE // 255, own)
    actual = STANDARD + COMMON_GAP + own[:, None] + _bell(body[:, :, 0:4], DAY_SPREAD)

    minutes = WINDOW - body[:, :, 4].astype(np.int64) * RUNDOWN_MOST // 255
    quiet = np.where(seldom, IDLE_DAY_SELDOM, IDLE_DAY)[:, None]
    return EfficiencyReading(
        machines=tuple(machines),
        first=first,
        actual=actual.clip(0, 1000),
        standard=np.full(actual.shape, STANDARD, dtype=np.int64),
        minutes=np.where(body[:, :, 5] < quiet, 0, minutes),
        virtual=True,
    )
