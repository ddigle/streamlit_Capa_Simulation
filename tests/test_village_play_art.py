# Purpose: 텃밭마을 놀이 판 그림이 누른 칸과 맞고, 펼치기 전에 새지 않고, 멈출 때 멈추는지 본다.

"""놀이 판 그림(`frontend/village/art/play.js`)을 node 에서 점 캔버스
(`test_village_scene_table.py` 의 `CANVAS_JS`)로 그려 읽는다. 장(room)은 허브 판정
(`api/community_games.py`)으로 지은 것이라 손으로 적은 꼴과 어긋나지 않는다.

- **크기 · 누르기**: 판은 준 폭 안에 들고, 오목 칸은 짝수 px 다. 고르는 돌은 누른 그 칸 안에
  그려지고 판 밖은 칸이 아니다.
- **새지 않음**: 상대가 낸 것은 무엇이든 같은 그림이다. 흔드는 동안에는 나온 손 · 구슬 · 점수가
  무엇이든 같은 그림이다. 내가 낸 값은 내 쪽에만 보인다.
- **움직임**: 게이지 · 흔들기 · 날기 동안은 다시 그리고, 멈췄다고 하면 한참 뒤에도 같은 그림이다.
  움직임 줄임은 곧바로 다 끝난 그림이다.
- **다시 그리기**: 보이는 것이 같으면 있는 판을 붙이기만 한다. 장 · 크기가 바뀌면 새로 그린다.
- **신발**: 깃발은 거리만큼 고르게 벌어지고, 떨어진 신발은 제 깃발 자리에 선다.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json
from test_village_scene_table import CANVAS_JS

from capa_simulation.api import community_games as games

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
# 지금(ms) · 앞 장이 온 지 한참 된 때
NOW = 100_000
OLD = NOW - 60_000
LOOKS = ["10011", "02350"]
# 화면에서 판에 내줄 수 있는 폭 — 좁은 화면 · 340 · 400 폭 화면의 판 안쪽 · 넓은 화면
ROOMS = [270, 288, 332, 340, 375, 401, 900]

_RUNNER = (
    CANVAS_JS
    + r"""
const { createHash } = require('crypto');
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const P = await import(input.game + 'art/play.js');
  const out = [];
  // 그리는 부름 수 — 붙이기만 하는 장면은 0 이다
  let work = 0;
  for (const name of ['fillRect', 'drawImage', 'putImageData']) {
    const real = Ctx.prototype[name];
    Ctx.prototype[name] = function (...given) { work += 1; return real.apply(this, given); };
  }
  for (const c of input.cases) {
    const before = JSON.stringify([c.room, c.ui]);
    const size = P.playSize(c.room.g, c.width);
    const ahead = P.playMoves(c.room, c.ui, c.t);
    let seen = null;
    work = 0;
    const ctx = { imageSmoothingEnabled: true, drawImage: (src) => { seen = src; } };
    ctx.getTransform = () => ({ a: c.dpr || 1 });
    P.paintPlay(ctx, size.w, size.h, c.room, c.ui, c.t);
    const drawn = work > 0, d = seen.getContext('2d').d;
    out.push({
      size, w: seen.width, h: seen.height, drawn,
      ink: createHash('sha1').update(d).digest('hex'),
      dots: c.dots ? Buffer.from(d).toString('hex') : null,
      ahead, moves: P.playMoves(c.room, c.ui, c.t), kept: JSON.stringify([c.room, c.ui]) === before,
    });
  }
  const sizes = input.sizes.map(([g, width]) => P.playSize(g, width));
  const hits = input.hits.map((h) => P.hitPlay(...h));
  process.stdout.write(JSON.stringify({ cases: out, sizes, hits, fly: P.FLY_MS, open: P.OPEN_MS }));
}
main().catch((e) => { console.error(e); process.exit(1); });
"""
)

Move = tuple[int, dict[str, int]]
Box = tuple[int, int, int, int]


def _run(
    cases: list[dict[str, Any]] | None = None,
    sizes: list[tuple[str, int]] | None = None,
    hits: list[tuple[Any, ...]] | None = None,
) -> dict[str, Any]:
    given = {
        "game": GAME_DIR.as_uri() + "/",
        "cases": cases or [],
        "sizes": sizes or [],
        "hits": hits or [],
    }
    found: dict[str, Any] = run_js_json(
        _RUNNER, what="텃밭마을 놀이 판 그림", stdin=json.dumps(given)
    )
    return found


def _start(g: str, *below: int) -> games.Game:
    left = list(below)
    pick: Callable[[int], int] = lambda _limit: left.pop(0) if left else 0  # noqa: E731
    return games.start(g, 0.0, pick)


def _play(game: games.Game, *moves: Move) -> games.Game:
    for seat, body in moves:
        got = games.move(game, seat, game.n, body, 0.0)
        assert got.problem is None, (seat, body, got.problem)
        game = got.game
    return game


def _case(game: games.Game, me: int = 0, *, t: int = NOW, width: int = 332, **ui: Any) -> Any:
    """허브가 자리 `me` 에게 보낼 장과 화면만의 값 — 그릴 한 장면."""
    seats = [{"by": "a", "name": "가"}, {"by": "b", "name": "나"}]
    room = {"k": "room", "tb": "t1", "seats": seats, **games.view(game, me, 0.0), "away": None}
    blank = {"pick": None, "cur": None, "sent": None, "gauge": None, "shownAt": OLD}
    given = {**blank, "looks": LOOKS, "calm": False, **ui}
    return {"room": json.loads(json.dumps(room)), "ui": given, "t": t, "width": width, "dots": True}


def _changed(one: dict[str, Any], two: dict[str, Any]) -> Box:
    """두 그림이 다른 점들을 싸는 상자(왼쪽 · 위 · 오른쪽 · 아래, 도트 점)."""
    assert (one["w"], one["h"]) == (two["w"], two["h"])
    a, b = bytes.fromhex(one["dots"]), bytes.fromhex(two["dots"])
    at = [i // 4 for i in range(0, len(a), 4) if a[i : i + 4] != b[i : i + 4]]
    assert at, "두 그림이 같다"
    xs, ys = [i % one["w"] for i in at], [i // one["w"] for i in at]
    return min(xs), min(ys), max(xs), max(ys)


def _inks(cases: list[dict[str, Any]]) -> list[str]:
    return [c["ink"] for c in _run(cases)["cases"]]


@pytest.fixture(scope="module")
def won_hands() -> games.Game:
    """가위바위보 — 첫 판을 자리 0 이 보 대 바위로 이겼다."""
    return _play(_start("rp"), (0, {"h": 2}), (1, {"h": 1}))


@pytest.fixture(scope="module")
def thrown() -> games.Game:
    """신발 — 자리 0 이 45° · 80 으로 던졌다(바람 +18)."""
    return _play(_start("sh", 0, 18 + games.WIND_MAX), (0, {"a": 45, "f": 80}))


def test_the_board_fits_the_width_it_was_given() -> None:
    asked = [(g, width) for g in ("om", "rp", "ho", "sh") for width in ROOMS]
    for (g, width), size in zip(asked, _run(sizes=asked)["sizes"], strict=True):
        w, h = size["w"], size["h"]
        assert 0 < w <= width, (g, width, size)
        assert w % 2 == 0, (g, width, size)
        assert h % 2 == 0, (g, width, size)
        if g == "om":
            assert w == h, (width, size)
            assert w % (2 * games.BOARD_SIZE) == 0, (width, size)
        else:
            # 340×150 꼴 — 좁은 화면에서도 손 · 깃발이 겹치지 않을 높이는 남긴다
            assert h == 146 or abs(h - w * 150 / 340) <= 2, (g, width, size)


def test_a_picked_stone_lands_in_the_cell_that_was_pressed() -> None:
    board = _play(_start("om"), (0, {"x": 7, "y": 7}), (1, {"x": 8, "y": 8}))
    cells = [(0, 0), (14, 0), (3, 9), (14, 14), (6, 2)]
    for width in (288, 332, 400):
        shown = [_case(board, width=width), *(_case(board, width=width, pick=c) for c in cells)]
        plain, *picked = _run(shown)["cases"]
        side = plain["size"]["w"]
        hits = []
        for cell, case in zip(cells, picked, strict=True):
            x0, y0, x1, y1 = _changed(plain, case)
            step = case["w"] // games.BOARD_SIZE
            assert cell == (x0 // step, y0 // step) == (x1 // step, y1 // step), (width, cell)
            # 바뀐 상자의 네 귀(화면 px)를 누르면 그 칸이다
            for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):
                hits.append((side, side, {"g": "om"}, x * 2 + 1, y * 2 + 1))
        wanted = [list(cell) for cell in cells for _ in range(4)]
        assert _run(hits=hits)["hits"] == wanted


def test_outside_the_board_is_no_cell() -> None:
    om = {"g": "om"}
    off = [(330, 330, om, x, y) for x, y in ((-1, 5), (5, -1), (330, 5), (5, 330), (400, 400))]
    others = [(332, 146, {"g": g}, 40, 40) for g in ("rp", "ho", "sh")]
    edge = [(330, 330, om, 0, 0), (330, 330, om, 329, 329)]
    found = _run(hits=[*off, *others, (330, 330, None, 5, 5), *edge])["hits"]
    assert found == [None] * 9 + [[0, 0], [14, 14]]


def test_what_the_other_side_gave_looks_the_same_whatever_it_is() -> None:
    hands = [_case(_play(_start("rp"), (1, {"h": h}))) for h in range(3)]
    marbles = [_case(_play(_start("ho"), (0, {"c": c})), 1) for c in range(1, 11)]
    assert len(set(_inks(hands))) == 1
    assert len(set(_inks(marbles))) == 1


def test_shaking_hands_do_not_tell_before_they_open() -> None:
    spread = [(0, 1), (1, 0), (2, 2), (2, 1), (1, 1)]
    rounds = [_play(_start("rp"), (0, {"h": a}), (1, {"h": b})) for a, b in spread]
    # 구슬 — 맞히는 쪽이 고른 표는 이미 낸 것이라 같은 값끼리 본다
    hides = [_play(_start("ho"), (0, {"c": c}), (1, {"p": 1})) for c in (3, 8, 10)]
    opened = _run()["open"]
    for past in [*range(0, opened, 20), opened - 1]:
        for shown in (rounds, hides):
            inks = _inks([_case(game, shownAt=NOW - past) for game in shown])
            assert len(set(inks)) == 1, past
    for shown in (rounds, hides):
        inks = _inks([_case(game, shownAt=NOW - opened) for game in shown])
        assert len(set(inks)) == len(shown)


def test_my_own_choice_shows_only_on_my_side() -> None:
    given = [_case(_play(_start("rp"), (0, {"h": h})), sent=h) for h in range(3)]
    paper, rock, scissors = _run(given)["cases"]
    for one, two in ((paper, rock), (rock, scissors), (paper, scissors)):
        assert _changed(one, two)[2] < one["w"] // 2
    # 오른쪽 자리에 앉아도 나는 왼쪽이다
    seat = [_case(_play(_start("rp"), (1, {"h": h})), 1, sent=h) for h in (0, 2)]
    assert _changed(*_run(seat)["cases"])[2] < paper["w"] // 2
    hidden = [_case(_play(_start("ho"), (0, {"c": c})), sent=c) for c in (4, 5)]
    assert _changed(*_run(hidden)["cases"])[2] < paper["w"] // 2


def test_every_marble_count_has_its_own_picture() -> None:
    shown = [_play(_start("ho"), (0, {"c": c}), (1, {"p": c % 2})) for c in range(1, 11)]
    assert len(set(_inks([_case(game, shownAt=NOW - 900) for game in shown]))) == 10


def test_hands_wear_the_looks_of_the_two_players(won_hands: games.Game) -> None:
    half = 332 // 4
    for me in (0, 1):
        for seat in (0, 1):
            other = [*LOOKS]
            other[seat] = "33333"
            plain, swapped = _run(
                [_case(won_hands, me, shownAt=NOW - 900, looks=looks) for looks in (LOOKS, other)]
            )["cases"]
            x0, _y0, x1, _y1 = _changed(plain, swapped)
            assert (x1 < half) if seat == me else (x0 >= half), (me, seat)
    # 모르는 모습은 기본 모습이다
    odd = [["00000", "00000"], [None, "x"], None, ["999999", ""]]
    assert len(set(_inks([_case(won_hands, looks=looks) for looks in odd]))) == 1


def test_it_keeps_drawing_only_while_something_moves(
    won_hands: games.Game, thrown: games.Game
) -> None:
    aim = {"a": None, "t0": NOW - 300}
    end = _play(won_hands, (0, {"h": 2}), (1, {"h": 1}))
    tie = _start("rp")
    for _ in range(9):
        tie = _play(tie, (0, {"h": 2}), (1, {"h": 2}))
    back = _play(thrown, (1, {"a": 40, "f": 40}))
    level = _play(
        _start("sh", 0, *[games.WIND_MAX] * 3), *[(i % 2, {"a": 45, "f": 50}) for i in range(6)]
    )
    assert [game.done and game.done.win for game in (end, tie, level)] == [0, None, None]
    assert tie.done is not None
    assert level.done is not None
    cases = [
        (_case(_start("om")), False),
        (_case(_start("om"), pick=[3, 3], cur=[4, 4]), False),
        (_case(_start("rp")), False),
        (_case(back), False),
        # 게이지는 움직임 줄임에도 돈다
        (_case(back, gauge=aim), True),
        (_case(back, gauge={**aim, "a": 40}), True),
        (_case(back, gauge=aim, calm=True), True),
        # 날기 · 흔들기
        (_case(thrown, shownAt=NOW - 600), True),
        (_case(thrown, shownAt=NOW - 600, calm=True), False),
        (_case(thrown), False),
        (_case(won_hands, shownAt=NOW - 200), True),
        # 펼친 모습이 걷힐 때까지 — 걷히는 것은 움직임 줄임에도 그려야 한다
        (_case(won_hands, shownAt=NOW - 900), True),
        (_case(won_hands, shownAt=NOW - 900, calm=True), True),
        (_case(won_hands), False),
        # 끝난 판은 이긴 표지가 반짝이고, 비기거나 움직임 줄임이면 멈춘다
        (_case(end), True),
        (_case(end, calm=True), False),
        (_case(tie), False),
        (_case(level), False),
    ]
    found = _run([case for case, _moves in cases])["cases"]
    for i, ((case, moves), got) in enumerate(zip(cases, found, strict=True)):
        assert got["moves"] is moves, (i, case["room"]["g"], case["ui"])
        assert got["kept"], (i, "장이나 화면 값을 고쳤다")
    # 멈췄다고 한 장면은 한참 뒤에도 그대로다
    still = [case for case, moves in cases if not moves]
    later = [{**case, "t": case["t"] + 90_000} for case in still]
    assert _inks(still) == _inks(later)


def test_the_last_look_is_never_missed(won_hands: games.Game, thrown: games.Game) -> None:
    # 숨었다 돌아와 움직임의 끝을 건너뛰어도 마지막 모습을 한 번은 그리라고 한다
    for game, past in ((thrown, 600), (won_hands, 900)):
        early, late = _case(game, shownAt=NOW - past), _case(game, shownAt=NOW - past)
        late["t"] = NOW + 60_000
        moving, stopped = _run([early, late])["cases"]
        assert moving["moves"]
        assert stopped["ahead"]
        assert not stopped["moves"]


def test_less_motion_goes_straight_to_the_end(thrown: games.Game) -> None:
    shake = _play(_start("rp"), (0, {"h": 0}), (1, {"h": 2}))
    opened = _run()["open"]
    for game, done in ((thrown, NOW - 10_000), (shake, NOW - opened)):
        calm = [_case(game, shownAt=at, calm=True) for at in (NOW, NOW - 300)]
        end = _case(game, shownAt=done, calm=True)
        first, middle, last = _inks([*calm, end])
        assert first == middle == last
    # 날기가 끝난 그림은 움직임 줄임의 그림과 같다
    assert len(set(_inks([_case(thrown), _case(thrown, shownAt=NOW, calm=True)]))) == 1


def test_the_same_scene_is_not_drawn_again() -> None:
    board = _play(_start("om"), (0, {"x": 7, "y": 7}))
    more = _play(board, (1, {"x": 8, "y": 8}))
    seen = [
        _case(board),
        _case(board, t=NOW + 500),
        _case(board, 1),
        _case(more),
        _case(more),
        _case(more, width=288),
        _case(_start("rp")),
        _case(_start("rp"), t=NOW + 500),
        _case(_start("ho")),
        _case(_start("om")),
    ]
    drawn = [c["drawn"] for c in _run(seen)["cases"]]
    # 자리 1 에게는 이제 둘 차례라 보이는 것이 다르다(그림은 같아도 새로 그린다)
    assert drawn == [True, False, True, True, False, True, True, False, True, True]


def test_one_board_leaves_nothing_on_the_next(thrown: games.Game) -> None:
    # 셋은 크기가 같아 한 캔버스를 다시 쓴다 — 앞 판의 점이 남지 않는다
    hands, marbles, field = _case(_start("rp")), _case(_start("ho")), _case(thrown)
    order = [hands, marbles, field, hands, field, marbles, hands]
    found = _run(order)["cases"]
    inks = [c["ink"] for c in found]
    assert inks[0] == inks[3] == inks[6]
    assert inks[1] == inks[5]
    assert inks[2] == inks[4]
    for case in (*found[:3], *_run([_case(_start("om"))])["cases"]):
        assert set(bytes.fromhex(case["dots"])[3::4]) == {255}


def test_an_odd_screen_scale_keeps_its_enlarged_sheet() -> None:
    # 배율 125% · 175% 는 도트 판을 정수 배로 키워 붙인다 — 키운 판도 보이는 것이 바뀔 때만 새로
    hands, marbles = _case(_start("rp")), _case(_start("ho"))
    shown = [(hands, 1.25), (hands, 1.25), (hands, 1.75), (marbles, 1.75), (marbles, 1.0)]
    found = _run([{**case, "dpr": dpr, "dots": False} for case, dpr in shown])["cases"]
    assert [c["drawn"] for c in found] == [True, False, True, True, False]
    assert found[2]["ink"] != found[3]["ink"], "앞 놀이의 키운 판이 남았다"
    assert [c["w"] // (332 // 2) for c in found] == [3, 3, 4, 4, 1]


def test_flags_stand_as_far_as_the_shoes_flew(thrown: games.Game) -> None:
    far = [0, 100, 200, 300, 400]
    cases = [_case(thrown)]
    for metres in far:
        case = _case(thrown)
        case["room"]["st"]["far"][0] = [metres]
        cases.append(case)
    bare = _case(thrown)
    bare["room"]["st"]["far"] = [[None], []]
    empty, _own, *flags = _run([bare, *cases])["cases"]
    left = [_changed(empty, flag)[0] for flag in flags]
    gaps = [b - a for a, b in zip(left, left[1:], strict=False)]
    assert max(gaps) - min(gaps) <= 1, left
    assert min(gaps) > 20, left
    # 신발은 제 깃발 자리에 떨어진다 — 깃발을 뺀 그림에서 거리만 바꿔 신발이 옮겨 간 만큼을 본다
    shoes = []
    for metres in (100, 400):
        case = json.loads(json.dumps(bare))
        case["room"]["st"]["shown"]["d"] = metres
        shoes.append(case)
    none = json.loads(json.dumps(bare))
    none["room"]["st"]["shown"].update({"a": None, "f": None, "d": 0})
    ground, near, away = _run([none, *shoes])["cases"]
    right = [_changed(ground, shoe)[2] for shoe in (near, away)]
    assert abs((right[1] - right[0]) - (left[4] - left[1])) <= 1


def test_the_flag_moves_only_after_the_shoe_lands(thrown: games.Game) -> None:
    # 나는 동안에는 이번 거리가 깃발에 아직 없다 — 끝자리를 먼저 알려 주지 않는다
    longer = _case(thrown, shownAt=NOW - 600)
    other = json.loads(json.dumps(longer))
    other["room"]["st"]["far"][0] = [999]
    assert len(set(_inks([longer, other]))) == 1
    landed = [_case(thrown), _case(thrown)]
    landed[1]["room"]["st"]["far"][0] = [50]
    assert len(set(_inks(landed))) == 2
