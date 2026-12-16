# Purpose: 커뮤니티 놀이 넷의 판정(한 수 · 시간 넘김 · 끝남 · 숨긴 값 · 보상 줄 판)을 본다.

"""오목 판정 · 신발 거리 · 남은 초는 게임 쪽 규칙과 함께 읽는 벡터
(`tests/fixtures/community/village_play.json`)로 견준다. 벡터의 거리는 여기서 다른 꼴의 식으로 한 번
더 셈하고, 남은 초 글은 게임만 짓는 글이라 허브가 보내는 ms 와 맞물리는지를 본다."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from capa_simulation.api import community_games as games

VECTORS = json.loads(
    (Path(__file__).resolve().parent / "fixtures" / "community" / "village_play.json").read_text(
        encoding="utf-8"
    )
)
SIZE = games.BOARD_SIZE
NOW = 1000.0
# 숨긴 칸에 심는 값 — 다른 칸에는 나올 수 없어 글에서 찾을 수 있다
MARK = 987654321


def picks(*values: int) -> Callable[[int], int]:
    """차례대로 내주는 난수 — 다 쓰면 0. `k` 미만이 아니면 실패."""
    left = list(values)

    def below(limit: int) -> int:
        value = left.pop(0) if left else 0
        assert 0 <= value < limit
        return value

    return below


def wind(tenth: int) -> int:
    """그 바람이 나오게 하는 난수 값."""
    return tenth + games.WIND_MAX


def sent(
    game: games.Game, seat: int, body: object, *, now: float = NOW, n: object = None
) -> games.Moved:
    return games.move(game, seat, game.n if n is None else n, body, now)


def moved(game: games.Game, seat: int, body: object, *, now: float = NOW) -> games.Game:
    """받아들여져야 하는 한 수."""
    result = sent(game, seat, body, now=now)
    assert result.problem is None
    return result.game


def late(game: games.Game) -> float:
    """이 차례가 여유까지 지나는 때."""
    return game.due + games.GRACE_SECONDS


def missed(game: games.Game) -> games.Game:
    after = games.expire(game, late(game))
    assert after is not game
    return after


def state(game: games.Game) -> Any:
    return games.view(game, 0, NOW)["st"]


def text(game: games.Game) -> str:
    """두 자리에 가는 말 전부를 글로."""
    views = [games.view(game, seat, NOW) for seat in (0, 1)]
    return json.dumps(views, ensure_ascii=False, allow_nan=False)


def rock_round(game: games.Game, zero: int, one: int, *, now: float = NOW) -> games.Game:
    return moved(moved(game, 0, {"h": zero}, now=now), 1, {"h": one}, now=now)


def marble_round(game: games.Game, count: int, guess: int) -> games.Game:
    (hider,) = game.waiting
    return moved(moved(game, hider, {"c": count}), 1 - hider, {"p": guess})


def stones(game: games.Game, black: Iterable[Any], white: Iterable[Any]) -> games.Game:
    """흑 · 백을 번갈아 둔다. 흑이 먼저다."""
    (seat,) = game.waiting
    queue = [list(black), list(white)]
    turn = 0
    while queue[turn]:
        x, y = queue[turn].pop(0)
        game = moved(game, seat, {"x": x, "y": y})
        turn, seat = 1 - turn, 1 - seat
    assert not queue[1 - turn] or game.done is not None
    return game


# ── 벡터 ──


def test_the_shared_limits_match_the_rules() -> None:
    assert VECTORS["limits"] == {
        "size": SIZE,
        "five": games.LINE_LENGTH,
        "shown": dict(games.SHOWN_SECONDS),
        "angle": list(games.ANGLE_RANGE),
        "power": list(games.POWER_RANGE),
        "slip": games.SLIP_POWER,
        "wind": games.WIND_MAX,
        "throws": games.THROWS_EACH,
    }


@pytest.mark.parametrize("case", VECTORS["line"], ids=lambda case: case["why"])
def test_a_line_is_judged_like_the_shared_vectors(case: dict[str, Any]) -> None:
    cells = ["0"] * (SIZE * SIZE)
    for stone, name in (("1", "black"), ("2", "white")):
        for x, y in case[name]:
            assert cells[y * SIZE + x] == "0"
            cells[y * SIZE + x] = stone
    line = games.five_line("".join(cells), *case["at"])
    assert [list(cell) for cell in line] == case["want"]


def test_the_line_vectors_cover_every_direction_both_ways() -> None:
    steps = {
        (line[1][0] - line[0][0], line[1][1] - line[0][1])
        for case in VECTORS["line"]
        if len(line := case["want"]) >= games.LINE_LENGTH
    }
    assert steps == {(1, 0), (0, 1), (1, 1), (1, -1)}
    assert any(len(case["want"]) == 6 for case in VECTORS["line"])


@pytest.mark.parametrize("case", VECTORS["throw"], ids=lambda case: case["why"])
def test_a_throw_goes_as_far_as_the_shared_vectors(case: dict[str, Any]) -> None:
    angle, power, breeze, distance = (case[key] for key in ("a", "f", "w", "d"))
    assert games.throw_distance(angle, power, breeze) == distance
    speed = 5 + 0.13 * power
    flight = 2 * speed * math.sin(math.radians(angle)) / 9.8
    meters = speed**2 * math.sin(math.radians(2 * angle)) / 9.8 + breeze / 20 * flight**2
    tenths = max(0.0, meters) * (5 if power >= 97 else 10)
    # 반올림 경계에서 먼 값만 벡터로 둔다 — 두 언어의 소수 끝자리에 걸리지 않게
    assert abs(tenths % 1 - 0.5) > 0.01
    assert distance == round(tenths)


@pytest.mark.parametrize(
    ("angle", "breeze", "distance"), [(45, 0, 307), (36, -30, 227), (54, 30, 415)]
)
def test_the_three_fixed_throws_are_the_best_angles(angle: int, breeze: int, distance: int) -> None:
    far = {a: games.throw_distance(a, 95, breeze) for a in range(10, 81)}
    assert far[angle] == distance == max(far.values())


def test_a_slip_halves_the_distance_from_the_ninety_seventh_power() -> None:
    assert games.throw_distance(45, 96, 0) == 312
    assert games.throw_distance(45, 97, 0) == 158


def test_the_farthest_possible_throw_stays_small() -> None:
    far = max(
        games.throw_distance(angle, power, games.WIND_MAX)
        for angle in range(10, 81)
        for power in range(0, 101)
    )
    assert 0 < far < 1000


@pytest.mark.parametrize("case", VECTORS["left"], ids=lambda case: str(case["ms"]))
def test_the_left_time_is_sent_as_the_shared_milliseconds(case: dict[str, Any]) -> None:
    game = games.start(games.OMOK, NOW, picks())
    now = game.due - case["ms"] / 1000
    assert games.view(game, 0, now)["ms"] == case["ms"]
    assert case["text"] == f"{math.ceil(case['ms'] / 1000)}초"


# ── 시작 · 시계 · 판 번호 ──


@pytest.mark.parametrize("g", games.GAMES)
@pytest.mark.parametrize("first", [0, 1])
def test_a_game_starts_with_the_drawn_side(g: str, first: int) -> None:
    game = games.start(g, NOW, picks(first))
    assert game.first == first
    assert game.waiting == ((0, 1) if g == games.HANDS else (first,))
    for seat in (0, 1):
        seen = games.view(game, seat, NOW)
        assert set(seen) == {"g", "n", "me", "turn", "ms", "st", "done"}
        assert (seen["g"], seen["n"], seen["me"], seen["done"]) == (g, 1, seat, None)
        assert seen["turn"] is (seat in game.waiting)
        assert seen["ms"] == games.SHOWN_SECONDS[g] * 1000
    assert not games.pays(game)


def test_an_unknown_game_is_refused() -> None:
    with pytest.raises(ValueError, match="모르는 놀이"):
        games.start("xx", NOW, picks())


@pytest.mark.parametrize("g", games.GAMES)
def test_a_rematch_swaps_the_first_side_and_keeps_counting(g: str) -> None:
    game = games.resign(games.start(g, NOW, picks(1)), 0)
    again = games.rematch(game, NOW + 5, picks())
    assert (again.g, again.first, again.n, again.since) == (g, 0, game.n + 1, game.n + 1)
    assert again.done is None and again.due == NOW + 5 + games.SHOWN_SECONDS[g]
    assert sent(again, 0, {}, n=game.n).problem == games.LATE


@pytest.mark.parametrize("g", games.GAMES)
def test_nothing_expires_until_the_grace_is_over(g: str) -> None:
    game = games.start(g, NOW, picks())
    for now in (NOW, game.due, late(game) - 0.001):
        assert games.expire(game, now) is game
    assert games.view(game, 0, game.due + 1)["ms"] == 0
    assert games.expire(game, late(game)).n == game.n + 1


def test_a_move_within_the_grace_is_taken_and_after_it_is_late() -> None:
    game = games.start(games.OMOK, NOW, picks())
    assert sent(game, 0, {"x": 7, "y": 7}, now=late(game) - 0.001).problem is None
    refused = sent(game, 0, {"x": 7, "y": 7}, now=late(game))
    assert refused.problem == games.LATE and refused.game is game


def test_every_accepted_change_raises_the_number_by_one() -> None:
    game = games.start(games.HANDS, NOW, picks())
    half = moved(game, 0, {"h": 1})
    whole = moved(half, 1, {"h": 2})
    assert [game.n, half.n, whole.n, missed(whole).n] == [1, 2, 3, 4]
    assert games.resign(whole, 0).n == 4


def test_the_input_game_is_never_changed() -> None:
    game = games.start(games.OMOK, NOW, picks())
    before = text(game)
    after = moved(game, 0, {"x": 1, "y": 1})
    assert text(game) == before != text(after)


def test_a_side_that_had_not_seen_the_other_pick_is_still_heard() -> None:
    game = games.start(games.HANDS, NOW, picks())
    half = moved(game, 1, {"h": 0})
    assert half.due == game.due
    both = sent(half, 0, {"h": 1}, n=game.n)
    assert both.problem is None and both.game.waiting == (0, 1)


def test_a_repeated_move_never_lands_in_the_next_round() -> None:
    game = games.start(games.HANDS, NOW, picks())
    half = moved(game, 0, {"h": 1})
    assert sent(half, 0, {"h": 1}, n=game.n).problem == games.TURN
    whole = moved(half, 1, {"h": 1})
    for n in (game.n, half.n):
        assert sent(whole, 0, {"h": 1}, n=n).problem == games.LATE
    board = games.start(games.OMOK, NOW, picks())
    after = moved(moved(board, 0, {"x": 0, "y": 0}), 1, {"x": 1, "y": 0})
    assert sent(after, 0, {"x": 2, "y": 0}, n=board.n).problem == games.LATE


@pytest.mark.parametrize("n", [0, -1, 2, 10**400])
def test_a_number_that_is_not_the_seen_one_is_late(n: int) -> None:
    game = games.start(games.OMOK, NOW, picks())
    assert sent(game, 0, {"x": 0, "y": 0}, n=n).problem == games.LATE


@pytest.mark.parametrize("n", [True, 1.0, math.nan, math.inf, "1", [1]])
def test_a_number_out_of_shape_is_bad(n: object) -> None:
    game = games.start(games.OMOK, NOW, picks())
    assert sent(game, 0, {"x": 0, "y": 0}, n=n).problem == games.BAD


def test_moves_after_the_end_are_late_and_the_end_stays() -> None:
    game = games.resign(games.start(games.OMOK, NOW, picks()), 1)
    assert sent(game, 0, {"x": 0, "y": 0}).problem == games.LATE
    assert games.expire(game, NOW + 9999) is game
    assert games.resign(game, 0) is game
    assert games.pause(game, NOW) is game and games.resume(game, NOW) is game
    assert [games.view(game, seat, NOW)["turn"] for seat in (0, 1)] == [False, False]
    assert games.view(game, 0, NOW)["ms"] == 0


# ── 멈춘 시계 ──


def test_a_paused_clock_waits_and_goes_on_with_what_was_left() -> None:
    game = games.start(games.OMOK, NOW, picks())
    held = games.pause(game, NOW + 12)
    assert held.n == game.n + 1
    assert games.pause(held, NOW + 20) is held
    assert games.expire(held, NOW + 500) is held
    assert games.view(held, 0, NOW + 500)["ms"] == 18_000
    back = games.resume(held, NOW + 40)
    assert (back.held, back.due, back.n) == (None, NOW + 58, held.n + 1)
    assert games.resume(back, NOW + 41) is back
    assert games.expire(back, late(back)).done == games.Done(1, games.TIME)


def test_a_move_seen_before_the_pause_is_taken_and_the_next_clock_stays_held() -> None:
    game = games.start(games.OMOK, NOW, picks())
    held = games.pause(game, NOW + 12)
    after = sent(held, 0, {"x": 7, "y": 7}, n=game.n, now=NOW + 400)
    assert after.problem is None
    assert games.view(after.game, 1, NOW + 400)["ms"] == 30_000
    assert games.expire(after.game, NOW + 9000) is after.game
    assert games.resume(after.game, NOW + 500).due == NOW + 530


def test_a_touch_redraws_without_dropping_a_move_on_the_way() -> None:
    game = games.start(games.SHOES, NOW, picks())
    touched = games.touch(game)
    assert (touched.n, touched.due) == (game.n + 1, game.due)
    assert sent(touched, 0, {"a": 45, "f": 50}, n=game.n).problem is None


# ── 손님 값 ──

NOT_WHOLE = [
    True,
    False,
    3.0,
    2.5,
    math.nan,
    math.inf,
    "3",
    None,
    [3],
    {"v": 3},
    10**400,
    -(10**400),
]


@pytest.mark.parametrize("value", NOT_WHOLE, ids=lambda value: repr(value)[:12])
def test_values_that_are_not_whole_numbers_in_range_are_refused(value: object) -> None:
    board = games.start(games.OMOK, NOW, picks())
    hands = games.start(games.HANDS, NOW, picks())
    marbles = games.start(games.MARBLES, NOW, picks())
    hidden = moved(marbles, 0, {"c": 3})
    shoes = games.start(games.SHOES, NOW, picks())
    cases: list[tuple[games.Game, int, dict[str, object]]] = [
        (board, 0, {"x": value, "y": 1}),
        (board, 0, {"x": 1, "y": value}),
        (hands, 1, {"h": value}),
        (marbles, 0, {"c": value}),
        (hidden, 1, {"p": value}),
        (shoes, 0, {"a": value, "f": 50}),
        (shoes, 0, {"a": 45, "f": value}),
    ]
    for game, seat, body in cases:
        refused = sent(game, seat, body)
        assert refused.problem == games.BAD, (game.g, body)
        assert refused.game is game


@pytest.mark.parametrize(
    ("g", "low", "high"),
    [
        (games.OMOK, {"x": 0, "y": 0}, {"x": 14, "y": 14}),
        (games.HANDS, {"h": 0}, {"h": 2}),
        (games.MARBLES, {"c": 1}, {"c": 10}),
        (games.SHOES, {"a": 10, "f": 0}, {"a": 80, "f": 100}),
    ],
)
def test_the_ends_of_each_range_are_taken_and_one_beyond_is_bad(
    g: str, low: dict[str, int], high: dict[str, int]
) -> None:
    game = games.start(g, NOW, picks())
    assert sent(game, 0, low).problem is None
    assert sent(game, 0, high).problem is None
    for key in low:
        assert sent(game, 0, {**low, key: low[key] - 1}).problem == games.BAD
        assert sent(game, 0, {**high, key: high[key] + 1}).problem == games.BAD


@pytest.mark.parametrize("g", games.GAMES)
@pytest.mark.parametrize("body", [None, [], "x", 3, {}, {"z": 1}], ids=repr)
def test_a_body_without_the_value_is_bad(g: str, body: object) -> None:
    assert sent(games.start(g, NOW, picks()), 0, body).problem == games.BAD


def test_a_guess_must_be_even_or_odd() -> None:
    hidden = moved(games.start(games.MARBLES, NOW, picks()), 0, {"c": 3})
    for guess in (-1, 2, 3):
        assert sent(hidden, 1, {"p": guess}).problem == games.BAD


@pytest.mark.parametrize("g", [games.OMOK, games.MARBLES, games.SHOES])
def test_the_side_that_is_not_up_gets_turn(g: str) -> None:
    game = games.start(g, NOW, picks(1))
    body = {"x": 1, "y": 1, "c": 3, "p": 1, "a": 45, "f": 50}
    assert sent(game, 0, body).problem == games.TURN
    after = moved(game, 1, body)
    assert sent(after, 1, body).problem == games.TURN


# ── 오목 ──


def test_black_is_the_first_side_and_colors_follow() -> None:
    game = games.start(games.OMOK, NOW, picks(1))
    game = moved(moved(game, 1, {"x": 2, "y": 1}), 0, {"x": 0, "y": 0})
    board = state(game)["bd"]
    assert state(game)["bk"] == 1 and state(game)["last"] == [0, 0]
    assert (board[SIZE + 2], board[0], len(board), board.count("0")) == ("1", "2", 225, 223)


def test_a_taken_cell_is_bad() -> None:
    game = moved(games.start(games.OMOK, NOW, picks()), 0, {"x": 7, "y": 7})
    assert sent(game, 1, {"x": 7, "y": 7}).problem == games.BAD


WINNING = [case for case in VECTORS["line"] if case["want"]]


@pytest.mark.parametrize("case", WINNING, ids=lambda case: case["why"])
def test_a_game_ends_on_the_stone_that_makes_the_line(case: dict[str, Any]) -> None:
    last = case["at"]
    mine = "black" if last in case["black"] else "white"
    sides = {name: [cell for cell in case[name] if cell != last] for name in ("black", "white")}
    sides[mine].append(last)
    game = games.start(games.OMOK, NOW, picks())
    game = stones(game, sides["black"], sides["white"])
    assert game.done == games.Done(0 if mine == "black" else 1, games.END)
    assert state(game)["line"] == case["want"]
    assert game.waiting == ()


def test_six_in_a_row_wins_too() -> None:
    black = [(3, 7), (4, 7), (5, 7), (7, 7), (8, 7), (6, 7)]
    white = [(3, 9), (4, 9), (5, 9), (7, 9), (8, 9)]
    game = stones(games.start(games.OMOK, NOW, picks()), black, white)
    assert game.done == games.Done(0, games.END)
    assert len(state(game)["line"]) == 6


def test_a_full_board_is_a_draw_without_a_reward() -> None:
    # 어느 쪽으로도 둘까지만 이어지는 무늬 — 흑 113 · 백 112
    black = [(x, y) for y in range(SIZE) for x in range(SIZE) if (x + 2 * y) % 4 < 2]
    white = [(x, y) for y in range(SIZE) for x in range(SIZE) if (x + 2 * y) % 4 >= 2]
    game = stones(games.start(games.OMOK, NOW, picks()), black[:-1], white)
    assert game.done is None and game.waiting == (0,)
    x, y = black[-1]
    game = moved(game, 0, {"x": x, "y": y})
    assert game.done == games.Done(None, games.END)
    assert "0" not in state(game)["bd"]
    assert not games.pays(game)


def test_running_out_of_time_loses_the_omok_game_at_once() -> None:
    game = moved(games.start(games.OMOK, NOW, picks()), 0, {"x": 7, "y": 7})
    after = missed(game)
    assert after.done == games.Done(0, games.TIME)
    assert not games.pays(after)


def test_omok_pays_from_the_tenth_stone() -> None:
    nine = stones(
        games.start(games.OMOK, NOW, picks()),
        [(x, 7) for x in range(5)],
        [(x, 8) for x in range(4)],
    )
    ten = stones(
        games.start(games.OMOK, NOW, picks()),
        [(0, 0), (2, 0), (4, 0), (6, 0), (8, 0)],
        [(x, 8) for x in range(5)],
    )
    assert nine.done == games.Done(0, games.END) and not games.pays(nine)
    assert ten.done == games.Done(1, games.END) and games.pays(ten)


# ── 가위바위보 ──


@pytest.mark.parametrize(
    ("zero", "one", "win"),
    [
        (0, 0, None),
        (0, 1, 1),
        (0, 2, 0),
        (1, 0, 0),
        (1, 1, None),
        (1, 2, 1),
        (2, 0, 1),
        (2, 1, 0),
        (2, 2, None),
    ],
)
@pytest.mark.parametrize("order", [(0, 1), (1, 0)])
def test_every_pair_of_hands(zero: int, one: int, win: int | None, order: tuple[int, int]) -> None:
    hands = (zero, one)
    game = games.start(games.HANDS, NOW, picks())
    for seat in order:
        game = moved(game, seat, {"h": hands[seat]})
    assert games.hands_winner(zero, one) == win
    assert state(game) == {
        "past": 1,
        "wins": [int(win == 0), int(win == 1)],
        "did": [False, False],
        "shown": {"h": [zero, one], "win": win},
    }
    assert game.done is None


def test_two_wins_end_the_hands_game_and_draws_do_not_count() -> None:
    game = games.start(games.HANDS, NOW, picks())
    for zero, one in ((1, 1), (1, 0), (0, 0), (0, 1), (2, 2)):
        game = rock_round(game, zero, one)
        assert game.done is None
    game = rock_round(game, 2, 1)
    assert game.done == games.Done(0, games.END)
    assert state(game)["wins"] == [2, 1] and state(game)["past"] == 6
    assert games.pays(game)


def test_nine_rounds_without_two_wins_are_a_draw() -> None:
    game = rock_round(games.start(games.HANDS, NOW, picks()), 1, 0)
    for _ in range(8):
        assert game.done is None
        game = rock_round(game, 2, 2)
    assert game.done == games.Done(None, games.END)
    assert state(game)["past"] == 9 and not games.pays(game)


def test_the_ninth_round_can_still_be_won() -> None:
    game = rock_round(games.start(games.HANDS, NOW, picks()), 1, 0)
    for _ in range(7):
        game = rock_round(game, 0, 0)
    assert rock_round(game, 1, 0).done == games.Done(0, games.END)


def test_a_hand_not_shown_in_time_loses_the_round() -> None:
    game = missed(moved(games.start(games.HANDS, NOW, picks()), 1, {"h": 2}))
    assert game.done is None and game.waiting == (0, 1)
    assert state(game)["shown"] == {"h": [None, 2], "win": 1}
    assert state(game)["wins"] == [0, 1]


def test_neither_hand_in_time_is_a_drawn_round_and_twice_ends_in_a_draw() -> None:
    once = missed(games.start(games.HANDS, NOW, picks()))
    assert once.done is None
    assert state(once)["shown"] == {"h": [None, None], "win": None}
    assert state(once)["wins"] == [0, 0]
    twice = missed(once)
    assert twice.done == games.Done(None, games.TIME) and not games.pays(twice)


def test_missing_twice_in_a_row_loses_but_playing_in_between_does_not() -> None:
    both = missed(games.start(games.HANDS, NOW, picks()))
    zero_out = missed(moved(both, 1, {"h": 0}))
    assert zero_out.done == games.Done(1, games.TIME)
    assert state(zero_out)["wins"] == [0, 1]
    between = rock_round(both, 1, 1)
    again = missed(moved(between, 1, {"h": 0}))
    assert again.done is None


def test_a_hands_win_helped_by_a_missed_round_does_not_pay() -> None:
    start = games.start(games.HANDS, NOW, picks())
    helped = rock_round(missed(moved(start, 0, {"h": 1})), 1, 0)
    assert helped.done == games.Done(0, games.END) and not games.pays(helped)
    last = missed(moved(rock_round(start, 1, 0), 0, {"h": 1}))
    assert last.done == games.Done(0, games.TIME) and not games.pays(last)
    # 이긴 쪽 점수에 보탬이 없던 넘김(둘 다 안 냄 · 이긴 쪽이 넘김)은 막지 않는다
    drawn = rock_round(rock_round(missed(start), 1, 0), 1, 0)
    assert drawn.done == games.Done(0, games.END) and games.pays(drawn)
    own = rock_round(rock_round(missed(moved(start, 1, {"h": 1})), 1, 0), 1, 0)
    assert own.done == games.Done(0, games.END) and games.pays(own)


# ── 홀짝 ──


@pytest.mark.parametrize("count", range(1, 11))
@pytest.mark.parametrize("guess", [0, 1])
def test_a_guess_scores_for_the_right_side(count: int, guess: int) -> None:
    game = marble_round(games.start(games.MARBLES, NOW, picks()), count, guess)
    win = 1 if count % 2 == guess else 0
    assert state(game) == {
        "past": 1,
        "pts": [int(win == 0), int(win == 1)],
        "hide": 1,
        "did": False,
        "shown": {"hide": 0, "c": count, "p": guess, "win": win},
    }
    assert game.waiting == (1,)


def test_the_guesser_waits_until_the_marbles_are_hidden() -> None:
    game = games.start(games.MARBLES, NOW, picks())
    assert sent(game, 1, {"p": 1}).problem == games.TURN
    hidden = moved(game, 0, {"c": 4}, now=NOW + 8)
    assert hidden.waiting == (1,) and hidden.due == NOW + 18
    assert sent(hidden, 0, {"p": 1}).problem == games.TURN


def test_roles_swap_each_round_and_three_points_end_the_game() -> None:
    game = games.start(games.MARBLES, NOW, picks(1))
    hiders = []
    # 0번이 맞히거나 숨겨 얻는 판 셋, 1번이 얻는 판 둘
    for count, guess in ((3, 1), (3, 1), (3, 1), (3, 1), (3, 1)):
        assert game.done is None
        hiders.append(state(game)["hide"])
        game = marble_round(game, count, guess)
    assert hiders == [1, 0, 1, 0, 1]
    assert state(game)["pts"] == [3, 2]
    assert game.done == games.Done(0, games.END) and games.pays(game)


def test_the_side_out_of_time_gives_its_point_away() -> None:
    start = games.start(games.MARBLES, NOW, picks())
    unhidden = missed(start)
    assert state(unhidden)["pts"] == [0, 1]
    assert state(unhidden)["shown"] == {"hide": 0, "c": None, "p": None, "win": 1}
    assert unhidden.waiting == (1,)
    unguessed = missed(moved(start, 0, {"c": 6}))
    assert state(unguessed)["pts"] == [1, 0]
    assert state(unguessed)["shown"] == {"hide": 0, "c": 6, "p": None, "win": 0}
    # 이어서 숨길 차례도 넘기면 두 번 연달아다
    out = missed(unguessed)
    assert out.done == games.Done(0, games.TIME) and not games.pays(out)


def test_a_marble_win_helped_by_a_missed_turn_does_not_pay() -> None:
    game = missed(moved(games.start(games.MARBLES, NOW, picks()), 0, {"c": 6}))
    for count, guess in ((3, 1), (3, 0)):
        game = marble_round(game, count, guess)
    assert game.done == games.Done(0, games.END)
    assert not games.pays(game)


def test_the_third_point_from_a_missed_turn_is_a_win_on_time() -> None:
    game = games.start(games.MARBLES, NOW, picks())
    game = marble_round(marble_round(game, 3, 0), 3, 1)
    assert state(game)["pts"] == [2, 0]
    game = missed(moved(game, 0, {"c": 2}))
    assert game.done == games.Done(0, games.TIME) and not games.pays(game)


# ── 신발 ──


def shoes(*winds: int, first: int = 0) -> games.Game:
    return games.start(games.SHOES, NOW, picks(first, *(wind(value) for value in winds)))


def throw_all(game: games.Game, throws: Iterable[tuple[int, int]]) -> games.Game:
    for angle, power in throws:
        (seat,) = game.waiting
        game = moved(game, seat, {"a": angle, "f": power})
    return game


def test_both_sides_throw_three_times_in_turn_with_one_wind_each_pair() -> None:
    game = shoes(0, -30, 30, first=1)
    seen = []
    for _ in range(6):
        assert game.done is None
        seen.append((game.waiting[0], state(game)["w"]))
        game = throw_all(game, [(45, 95)])
    assert seen == [(1, 0), (0, 0), (1, -30), (0, -30), (1, 30), (0, 30)]
    assert game.waiting == () and state(game)["w"] is None
    assert [len(side) for side in state(game)["far"]] == [3, 3]


def test_the_single_farthest_throw_wins() -> None:
    game = throw_all(shoes(0, 0, 0), [(45, 95), (45, 90), (45, 0), (45, 90), (45, 0), (45, 90)])
    assert state(game)["far"] == [[307, 26, 26], [285, 285, 285]]
    assert state(game)["shown"] == {"seat": 1, "a": 45, "f": 90, "w": 0, "d": 285, "slip": False}
    assert game.done == games.Done(0, games.END) and games.pays(game)
    other = throw_all(shoes(0, 0, 0), [(45, 0), (45, 90)] * 3)
    assert other.done == games.Done(1, games.END) and games.pays(other)


def test_equal_best_throws_are_a_draw() -> None:
    game = throw_all(shoes(0, 0, 0), [(45, 95), (45, 0), (45, 0), (45, 95), (45, 0), (45, 0)])
    assert game.done == games.Done(None, games.END) and not games.pays(game)


def test_a_slip_is_marked() -> None:
    assert state(throw_all(shoes(0), [(45, 97)]))["shown"]["slip"] is True


def test_a_missed_throw_is_zero_and_the_win_does_not_pay() -> None:
    game = missed(shoes(12, 0, 0))
    assert state(game)["far"] == [[None], []]
    assert state(game)["shown"] == {
        "seat": 0,
        "a": None,
        "f": None,
        "w": 12,
        "d": 0,
        "slip": False,
    }
    game = throw_all(game, [(45, 95), (45, 50), (45, 10), (45, 10), (45, 10)])
    assert game.done == games.Done(1, games.END)
    assert not games.pays(game)


def test_two_missed_throws_in_a_row_lose_the_shoe_game() -> None:
    game = throw_all(missed(shoes(0, 0, 0)), [(45, 1)])
    assert missed(game).done == games.Done(1, games.TIME)
    recovered = throw_all(game, [(45, 95), (45, 1)])
    assert missed(recovered).done is None


def test_the_wind_is_drawn_over_the_whole_range() -> None:
    limits: list[int] = []

    def below(limit: int) -> int:
        limits.append(limit)
        return limit - 1

    game = games.start(games.SHOES, NOW, below)
    assert limits == [2, 61, 61, 61]
    assert state(game)["w"] == 30 and state(shoes(-30))["w"] == -30


# ── 기권 · 보상 ──


@pytest.mark.parametrize("g", games.GAMES)
@pytest.mark.parametrize("seat", [0, 1])
def test_leaving_gives_the_win_without_a_reward(g: str, seat: int) -> None:
    game = games.resign(games.pause(games.start(g, NOW, picks()), NOW + 1), seat)
    assert game.done == games.Done(1 - seat, games.QUIT)
    assert game.waiting == () and game.held is None
    assert not games.pays(game)
    for me in (0, 1):
        assert games.view(game, me, NOW)["done"] == {"win": 1 - seat, "why": "quit"}


def test_leaving_a_long_omok_game_does_not_pay() -> None:
    black = [(x, y) for y in (0, 2) for x in (0, 2, 4, 6, 8, 10)]
    white = [(x, y) for y in (4, 6) for x in (0, 2, 4, 6, 8, 10)]
    game = games.start(games.OMOK, NOW, picks())
    game = games.resign(stones(game, black, white), 0)
    assert state(game)["bd"].count("0") == 225 - 24
    assert game.done == games.Done(1, games.QUIT) and not games.pays(game)


# ── 숨긴 값 ──


def around(game: games.Game) -> list[games.Game]:
    """숨긴 값이 든 채로 방이 낼 수 있는 판들 — 거절 · 멈춤 · 다시 그림 · 기권 뒤까지."""
    (other,) = game.waiting
    return [
        game,
        sent(game, 1 - other, {"h": 0, "c": 1, "p": 0}).game,
        sent(game, other, {"h": 9, "p": 9}).game,
        games.expire(game, game.due),
        games.pause(game, NOW + 1),
        games.resume(games.pause(game, NOW + 1), NOW + 2),
        games.touch(game),
        games.resign(game, 0),
        games.resign(game, 1),
    ]


@pytest.mark.parametrize("seat", [0, 1])
@pytest.mark.parametrize("rounds", [0, 1])
def test_what_is_sent_is_the_same_whatever_hand_is_hidden(seat: int, rounds: int) -> None:
    start = games.start(games.HANDS, NOW, picks())
    for _ in range(rounds):
        start = rock_round(start, 1, 0)
    texts = [[text(each) for each in around(moved(start, seat, {"h": h}))] for h in range(3)]
    assert texts[0] == texts[1] == texts[2]
    assert state(moved(start, seat, {"h": 0}))["did"] == [seat == 0, seat == 1]


@pytest.mark.parametrize("rounds", [0, 1])
def test_what_is_sent_is_the_same_whatever_count_is_hidden(rounds: int) -> None:
    start = games.start(games.MARBLES, NOW, picks())
    for _ in range(rounds):
        start = marble_round(start, 5, 1)
    (hider,) = start.waiting
    texts = [[text(each) for each in around(moved(start, hider, {"c": c}))] for c in range(1, 11)]
    assert all(each == texts[0] for each in texts)
    assert state(moved(start, hider, {"c": 1}))["did"] is True


def marked(game: games.Game, **hidden: Any) -> games.Game:
    """숨긴 칸에 찾을 수 있는 값을 심은 판 — 칸 이름이 바뀌면 여기서 멈춘다."""
    table: Any = game.table
    return replace(game, table=replace(table, **hidden))


def test_a_marked_hidden_value_is_in_no_text_of_the_game() -> None:
    hands = moved(games.start(games.HANDS, NOW, picks()), 0, {"h": 1})
    marbles = moved(games.start(games.MARBLES, NOW, picks()), 0, {"c": 1})
    hidden = [marked(hands, picks=(MARK, None)), marked(marbles, count=MARK)]
    for game in hidden:
        for each in around(game):
            assert str(MARK) not in text(each)
            assert str(MARK) not in repr(each)
        assert str(MARK) not in repr(games.Moved(game))
    # 펼친 뒤에는 보인다 — 심은 값이 정말 그 칸의 것이다
    assert str(MARK) in text(missed(hidden[0]))
    assert str(MARK) in text(missed(hidden[1]))


def test_the_winds_still_to_come_are_in_no_text_of_the_game() -> None:
    game = marked(shoes(0), winds=(1, MARK, MARK))
    for each in (game, throw_all(game, [(45, 50)]), games.pause(game, NOW), games.resign(game, 0)):
        assert str(MARK) not in text(each)
        assert str(MARK) not in repr(each)
    assert str(MARK) in text(throw_all(game, [(45, 50), (45, 50)]))


# ── 크기 ──


def test_the_largest_state_stays_small() -> None:
    """방이 더할 칸(이름 둘 등)을 빼고 잰다 — 판 한 장 0.7KB 안."""
    row = [(x, 14) for x in range(10, 15)]
    far = [(x, y) for y in (0, 12) for x in (10, 12, 14)]
    omok = stones(games.start(games.OMOK, NOW, picks()), row, far[:4])
    assert len(state(omok)["line"]) == 5
    wide = throw_all(shoes(-30, -30, 30), [(54, 95)] * 6)
    for game in (omok, wide):
        seen = replace(game, n=99_999)
        size = len(json.dumps(games.view(seen, 1, NOW), separators=(",", ":")).encode())
        assert size <= 450
