# Purpose: 가상 원천의 상태 구간이 어느 시각에서나 이어지고 효율 날 값이 서버마다 같은지 본다.

from __future__ import annotations

import os
import subprocess
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from capa_simulation.services.space_live_layer import STATE_RUN, STATES
from capa_simulation.services.space_virtual_source import (
    _STOP_OF,
    read_efficiency,
    read_states,
    state_span,
)

SOURCE = Path(__file__).resolve().parents[1] / "src"
NOON = datetime(2026, 12, 16, 3, 0, tzinfo=timezone.utc)
MINUTE = int(NOON.timestamp()) // 60
MACHINES = [f"unit-{number}" for number in range(400)]
FIRST, LAST = date(2026, 11, 18), date(2026, 12, 15)


def test_every_minute_belongs_to_one_span_without_gaps() -> None:
    """이틀을 1분씩 훑어도 구간이 이어진다 — 새 구간은 바로 그 분에 시작한다."""
    for machine in MACHINES[:60]:
        if state_span(0, machine, MINUTE) is None:
            continue
        before = state_span(0, machine, MINUTE)
        assert before is not None
        for minute in range(MINUTE + 1, MINUTE + 2 * 1440):
            now = state_span(0, machine, minute)
            assert now is not None
            if now != before:
                assert now[1] == minute, "바뀐 구간은 바뀐 그 분에 시작한다"
                assert now[0] != before[0], "같은 상태가 잇대어 끊기지 않는다"
            before = now


def test_the_start_answers_itself() -> None:
    for machine in MACHINES:
        found = state_span(0, machine, MINUTE)
        if found is None:
            continue
        state, since = found
        assert since <= MINUTE
        assert state_span(0, machine, since) == (state, since)
        earlier = state_span(0, machine, since - 1)
        assert earlier is not None and earlier[0] != state


def test_the_shares_hold_over_many_machines() -> None:
    """넷이 모두 서고 가동이 가장 많다. 말하지 않는 설비는 시각이 바뀌어도 그대로다."""
    tally: Counter[str] = Counter()
    silent = {machine for machine in MACHINES if state_span(0, machine, MINUTE) is None}
    for hours in range(0, 72, 3):
        spans = read_states(MACHINES, NOON + timedelta(hours=hours)).spans
        assert set(MACHINES) - set(spans) == silent
        tally.update(span.state for span in spans.values())
    total = sum(tally.values())
    assert set(tally) == set(STATES[:4])
    assert 0.65 < tally[STATE_RUN] / total < 0.76
    assert all(0.05 < tally[state] / total < 0.16 for state in STATES[1:4])
    assert 0.02 < len(silent) / len(MACHINES) < 0.11


def test_seconds_do_not_matter_and_the_answer_is_marked_virtual() -> None:
    first, again = read_states(MACHINES, NOON), read_states(MACHINES, NOON + timedelta(seconds=59))
    assert first == again
    assert first.virtual is True
    assert read_states(MACHINES, NOON, seed=7) != first


def test_a_day_keeps_its_value_when_the_window_moves() -> None:
    """창이 하루 밀려도 같은 날의 값은 같다(32일 토막의 경계를 넘는 날도)."""
    wide = read_efficiency(MACHINES, date(2026, 9, 1), LAST)
    for first in (date(2026, 9, 1), date(2026, 10, 9), FIRST):
        part = read_efficiency(MACHINES, first, first + timedelta(days=27))
        skip = (first - wide.first).days
        for name in ("actual", "standard", "minutes"):
            assert np.array_equal(getattr(part, name), getattr(wide, name)[:, skip : skip + 28])


def test_the_machine_does_not_depend_on_its_neighbours() -> None:
    whole = read_efficiency(MACHINES, FIRST, LAST)
    alone = read_efficiency(MACHINES[7:8], FIRST, LAST)
    assert np.array_equal(whole.actual[7], alone.actual[0])
    assert read_states(MACHINES, NOON).spans.get(MACHINES[7]) == read_states(
        MACHINES[7:8], NOON
    ).spans.get(MACHINES[7])


def test_the_day_values_stay_in_range() -> None:
    reading = read_efficiency(MACHINES, FIRST, LAST)
    assert reading.actual.shape == (len(MACHINES), 28)
    assert 0 <= reading.actual.min() and reading.actual.max() <= 1000
    assert set(np.unique(reading.standard)) == {850}
    run = reading.minutes[reading.minutes > 0]
    assert 1440 * 0.7 <= run.min() and run.max() <= 1440
    assert 0.02 < (reading.minutes == 0).mean() < 0.06


def test_the_stop_shares_fill_one_byte() -> None:
    assert len(_STOP_OF) == 256


def test_no_machines() -> None:
    assert read_states([], NOON).spans == {}
    assert read_efficiency([], FIRST, LAST).actual.shape == (0, 28)


_CHILD = """
import hashlib
from datetime import date, datetime, timezone
from capa_simulation.services.space_virtual_source import read_efficiency, read_states
machines = [f"unit-{number}" for number in range(400)]
spans = read_states(machines, datetime(2026, 12, 16, 3, tzinfo=timezone.utc)).spans
days = read_efficiency(machines, date(2026, 11, 18), date(2026, 12, 15))
text = repr([(key, span.state, span.since.isoformat()) for key, span in spans.items()])
print(hashlib.sha256(text.encode() + days.actual.tobytes() + days.minutes.tobytes()).hexdigest())
"""


def test_two_processes_agree() -> None:
    """해시 씨앗이 다른 두 프로세스가 같은 값을 낸다."""
    words = {
        subprocess.run(
            [sys.executable, "-c", _CHILD],
            env={**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(SOURCE)},
            capture_output=True,
            encoding="utf-8",
            check=True,
        ).stdout.strip()
        for seed in ("1", "2")
    }
    assert len(words) == 1


def test_pinned_values() -> None:
    """지은 값이 조용히 바뀌지 않게 몇을 못박는다 — 셈을 고치면 시연 화면이 통째로 바뀐다."""
    assert MINUTE == 29956500
    found = [state_span(0, machine, MINUTE) for machine in MACHINES[2:5]]
    assert found == [("run", 29956364), ("pm", 29956400), ("idle", 29956459)]
    reading = read_efficiency(MACHINES[:2], FIRST, LAST)
    assert reading.actual[:, :5].tolist() == [[842, 802, 836, 813, 795], [846, 762, 838, 833, 774]]
    assert reading.minutes[0, :5].tolist() == [1295, 1124, 1117, 1114, 1251]
