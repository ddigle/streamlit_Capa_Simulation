# Purpose: 텃밭마을 농장 꾸밈 규칙(표 · 놓기 · 길막 · 부호 · 저장과 받은 꾸밈 맞추기 · 이음)을 본다.

"""게임 문서의 농장 꾸밈 규칙(`frontend/village/rules/decor.js` — DOM · 캔버스 · 다리 0)을 node 에서
그대로 들여 벡터(`tests/fixtures/community/village_decor.json`)와 견준다. 기대값은 손으로 적었고,
길이 트였는지는 이 파일의 따로 지은 걸음(`_reached`)으로 한 번 더 본다.

- **표**: 칸 꾸밈 아홉 줄 · 농장 물건 열네 줄의 차례(번호가 곧 부호) · 값 · 크기 · 단계 한도.
  끝의 둘은 처음부터 농장에 서 있던 등 · 덤불이라 값이 0 이고 가게에 안 나온다(`start`).
  물건 id 는 가구와 창고를 함께 쓰므로 가구 id 와 겹치지 않는다.
- **놓기**: 벽 · 밭 · 장면 밖 · 겹침은 못 놓고, 지키는 칸(출구 · 문 앞 · 우리 안)에는 막는 것만 못
  놓는다. 한도는 단계마다 다르고, 집은 물건은 없는 셈 친다.
- **길막**: 함정 지도 넷은 거절하고 한 칸 비키면 받는다. 목표는 목록이라 먹이통 앞을 넣으면 그
  칸도 지킨다. 0단계 실제 농장(`scenes.js` 의 `buildFarm`)과 그 위에 우리를 세운 땅에서도 본다.
  사람이 선 칸을 주면 그 사람도 가두지 않고, 빈 땅에서도 안 닿던 목표 때문에 놓인 것을 걷지 않는다.
- **끌어 칠하기**: 밟는 칸은 장면을 훑지 않고(누른 칸만 봄) 막는 칸은 한 번만 훑는다.
- **부호**: 놓은 차례가 달라도 같은 지도면 같은 글, 2단계를 가득 채우면 480자 · 160자.
- **저장**: 모르는 번호 · 모르는 칸이 남고(이웃에게는 안 나감), 못 서는 것은 하나씩 창고로
  돌아간다.
- **받은 꾸밈**: 틀린 글은 그 칸 · 그 하나만 빠지고, 길을 막는 지도는 막는 것이 모두 빠져 놀러
  온 사람이 갇히지 않는다.
- **이음**: 같은 종류 이웃 열여섯 꼴. **앉기**: 정원 의자 · 그네의 자리(`rules/pose.js`).
"""

from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community" / "village_decor.json"
V: dict[str, Any] = json.loads(VECTORS.read_text(encoding="utf-8"))

# 저장 벡터(`village_save.json`)가 「모르는 가구」 로 쓰는 id — 표에 들면 그 벡터가 바뀐다
RESERVED_IDS = {"piano", "fern", "vase", "desk", "stove", "oven"}
DIRT, FENCE, WALL = 0, 6, 7
WALK = range(6)
TILE_CHARS = {",": DIRT, "+": FENCE, "=": WALL}
SIZE = {row[0]: (row[1], row[2]) for row in V["tables"]["FDECO"]}

Land = dict[str, Any]
Tile = list[int]
Item = list[Any]

# 부르는 줄 [이름, 인자 …] 을 차례대로 돌린다. 장면이 막은 칸(solid)을 물은 횟수를 세고, 장면 밖을
# 물으면 던진다
_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
async function main() {
  const D = await import(input.urls.decor);
  let looks = 0;
  const landOf = (l) => {
    const cells = (list) => {
      const s = new Set(list.map(([x, y]) => y * l.w + x));
      return (x, y) => {
        if (!(x >= 0 && y >= 0 && x < l.w && y < l.h)) throw new Error('장면 밖 ' + x + ',' + y);
        return s.has(y * l.w + x);
      };
    };
    const solid = cells(l.solid);
    return {
      w: l.w, h: l.h, from: l.from, goals: l.goals,
      solid: (x, y) => { looks++; return solid(x, y); },
      field: cells(l.field), keep: cells(l.keep),
    };
  };
  const items = (rows) => rows.map(([t, x, y, r = 0]) => ({ t, x, y, r }));
  const rows = (list) => list.map((it) => [it.t, it.x, it.y, it.r]);
  const deco = (d) => ({ tiles: d.tiles, items: items(d.items), ...(d.more && { more: d.more }) });
  const plain = (d) => ({
    tiles: d.tiles, items: rows(d.items), ...(d.more && { more: d.more }),
  });
  const ops = {
    tables: () => ({
      PACK: D.PACK, FTILE: D.FTILE, FDECO: D.FDECO, DECO_MAX: D.DECO_MAX,
      by: [D.FTILE, D.FDECO].map((list, k) => {
        const by = [D.FTILE_BY, D.FDECO_BY][k];
        return Object.keys(by).length === list.length && list.every((f) => by[f.id] === f);
      }),
    }),
    furniture: async () => (await import(input.urls.house)).FURN_ALL.map((f) => f.id),
    encode: (d) => [D.encTiles(d.tiles), D.encItems(items(d.items))],
    read: (deco) => { const d = D.readDeco(deco); return { ...plain(d), write: D.writeDeco(d) }; },
    fit: (d, [kind, id, x, y], z, l, skip = null, pbox = null) => {
      const at = deco(d), land = landOf(l), before = JSON.stringify(at);
      const put = skip === null ? undefined : at.items[skip], who = pbox || undefined;
      const why = kind === 'tile' ? D.tileFits(at, id, x, y, z, land, who)
        : D.itemFits(at, id, x, y, z, land, put, who);
      if (JSON.stringify(at) !== before) throw new Error('받은 꾸밈을 고쳤다');
      return why;
    },
    looks: (d, put, z, l) => { looks = 0; const why = ops.fit(d, put, z, l); return [why, looks]; },
    road: (d, l) => D.roadOpen(deco(d), landOf(l)),
    settle: (d, z, l) => {
      const back = [], at = deco(d), before = JSON.stringify(at);
      const out = D.settleDeco(at, z, landOf(l), (kind, id) => back.push([kind, id]));
      if (JSON.stringify(at) !== before) throw new Error('받은 꾸밈을 고쳤다');
      return { ...plain(out), back, again: plain(D.settleDeco(out, z, landOf(l))) };
    },
    seen: (fk, fo, z, l) => plain(D.seenDeco(fk, fo, z, landOf(l))),
    mask: (tiles, x, y) => D.joinMask({ tiles, items: [] }, x, y),
    nook: (tiles, x, y) => D.nookMask({ tiles, items: [] }, x, y),
    seats: async (list) => (await import(input.urls.pose))
      .houseSeats({ items: items(list) }, D.FDECO_BY).map((s) => [s.x, s.y, s.dir]),
    solid: (d, w) => [...D.decoSolid(deco(d), w)].sort((a, b) => a - b),
    farm: async () => {
      const { ART } = await import(input.urls.state);
      ART.tree = [null, null, null]; // 그림은 쓰지 않으니 나무 그림 자리만 채운다
      const S = await import(input.urls.scenes), sc = S.buildFarm(), solid = [];
      for (let y = 0; y < sc.h; y++) for (let x = 0; x < sc.w; x++) {
        if (S.blockedIn(sc, x, y)) solid.push([x, y]);
      }
      return { w: sc.w, h: sc.h, solid, exits: sc.exits };
    },
  };
  const out = [];
  for (const [name, ...args] of input.calls) out.push(await ops[name](...args));
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


def _run(calls: list[list[Any]]) -> list[Any]:
    """node 한 번으로 부르는 줄을 차례대로 돌린다."""
    urls = {
        "decor": (GAME_DIR / "rules" / "decor.js").as_uri(),
        "house": (GAME_DIR / "rules" / "house.js").as_uri(),
        "pose": (GAME_DIR / "rules" / "pose.js").as_uri(),
        "state": (GAME_DIR / "state.js").as_uri(),
        "scenes": (GAME_DIR / "scenes.js").as_uri(),
    }
    stdin = json.dumps({"urls": urls, "calls": calls}, ensure_ascii=False)
    got = run_js_json(_RUNNER, what="village decor", stdin=stdin)
    assert isinstance(got, list) and len(got) == len(calls)
    return got


def _deco(tiles: list[Tile] | None = None, items: list[Item] | None = None) -> dict[str, Any]:
    return {"tiles": tiles or [], "items": items or []}


def _with(d: dict[str, Any], put: list[Any]) -> dict[str, Any]:
    """놓은 뒤의 꾸밈 — 놓은 것이 맨 끝."""
    kind, what, x, y = put
    if kind == "tile":
        return _deco([*d["tiles"], [what, x, y]], d["items"])
    return _deco(d["tiles"], [*d["items"], [what, x, y, 0]])


def _map(rows: list[str]) -> tuple[Land, list[Tile]]:
    """글로 그린 지도를 땅과 깔린 칸 꾸밈으로."""
    cells = [(char, x, y) for y, row in enumerate(rows) for x, char in enumerate(row)]
    at = {c: [[x, y] for char, x, y in cells if char == c] for c in "#fkSG"}
    land = {
        "w": len(rows[0]),
        "h": len(rows),
        "solid": at["#"],
        "field": at["f"],
        "keep": at["k"] + at["S"],
        "from": at["S"][0],
        "goals": at["G"],
    }
    return land, [[TILE_CHARS[char], x, y] for char, x, y in cells if char in TILE_CHARS]


def _blank(w: int, h: int) -> Land:
    """아무것도 없는 땅 — 왼쪽 가장자리에서 들어와 바로 앞 칸에 닿으면 된다."""
    land: Land = {"w": w, "h": h, "solid": [], "field": [], "keep": [], "from": [0, 10]}
    return {**land, "goals": [[1, 10]]}


def _blocks(d: dict[str, Any]) -> set[tuple[int, int]]:
    """막는 칸 꾸밈과 물건이 차지한 칸."""
    out = {(x, y) for n, x, y in d["tiles"] if n not in WALK}
    for kind, x, y, _ in d["items"]:
        w, h = SIZE[kind]
        out |= {(x + i, y + j) for i in range(w) for j in range(h)}
    return out


def _walked(land: Land, d: dict[str, Any]) -> set[tuple[int, int]]:
    """출구에서 네 방향으로 걸어 닿는 칸 — 규칙과 따로 지은 걸음."""
    shut = {(x, y) for x, y in land["solid"]} | _blocks(d)
    start = (land["from"][0], land["from"][1])
    near = set() if start in shut else {start}
    front = set(near)
    while front:
        step = {(x + a, y + b) for x, y in front for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))}
        front = {c for c in step if 0 <= c[0] < land["w"] and 0 <= c[1] < land["h"]} - shut - near
        near |= front
    return near


def _reached(land: Land, d: dict[str, Any]) -> bool:
    """목표 칸 모두에 닿나."""
    near = _walked(land, d)
    return all((x, y) in near for x, y in land["goals"])


def _kept_goals(land: Land, d: dict[str, Any]) -> bool:
    """빈 땅에서 닿던 목표 칸에 꾸밈을 놓고도 닿나."""
    goals = {(x, y) for x, y in land["goals"]}
    return goals & _walked(land, _deco()) <= _walked(land, d)


def _farm(pens: bool = False) -> Land:
    """0단계 실제 농장의 땅 — pens 면 닭장 · 외양간 우리를 세우고 먹이통 · 문 앞도 목표에 넣는다."""
    got = _run([["farm"]])[0]
    farm = V["farm"]
    solid = {(x, y) for x, y in got["solid"]}
    keep = {
        (e["x"] + i, e["y"] + j) for e in got["exits"] for i in range(e["w"]) for j in range(e["h"])
    } | {(1, 10), (5, 7)}
    goals = farm["goals"]
    if pens:
        left, top = farm["pens_at"]
        for y, row in enumerate(farm["pens"], start=top):
            for x, char in enumerate(row, start=left):
                if char == "o":
                    solid.discard((x, y))
                    keep.add((x, y))
                else:
                    solid.add((x, y))
        goals = goals + farm["pen_goals"]
    return {
        "w": got["w"],
        "h": got["h"],
        "solid": [list(c) for c in sorted(solid)],
        "field": [[x, y] for x in range(12, 24) for y in range(8, 15)],
        "keep": [list(c) for c in sorted(keep)],
        "from": farm["from"],
        "goals": goals,
    }


def _differ(cases: list[dict[str, Any]], got: list[Any], want: list[Any]) -> str:
    """기대와 다른 벡터를 `why` 와 함께 한 줄씩."""
    assert len(got) == len(cases) == len(want) > 0
    return "\n".join(
        f"{case['why']}: 기대 {w!r} · 실제 {g!r}"
        for case, g, w in zip(cases, got, want, strict=True)
        if g != w
    )


# ---- 표 -------------------------------------------------------------------


def test_the_tables_are_pinned_in_order() -> None:
    """번호가 곧 부호라 차례가 바뀌면 남의 농장이 다른 것으로 보인다. 값 · 크기 · 자리 · 한도도
    못박는다."""
    got = _run([["tables"]])[0]
    tiles = [[f["id"], f["price"], f["solid"], f["join"]] for f in got["FTILE"]]
    items = [[f["id"], f["w"], f["h"], f.get("light", 0), f.get("seat", [])] for f in got["FDECO"]]
    want = V["tables"]
    assert (got["PACK"], got["DECO_MAX"]) == (want["PACK"], want["DECO_MAX"])
    assert tiles == want["FTILE"]
    assert items == want["FDECO"]
    assert [f["i"] for f in got["FTILE"]] == list(range(9))
    assert [f["i"] for f in got["FDECO"]] == list(range(14))
    assert got["by"] == [True, True]


def test_the_items_are_like_furniture() -> None:
    """물건은 모두 막히고, 파는 것의 값은 100 ~ 1,500 이며 풍차가 가장 비싸다. 처음부터 있던 등 ·
    덤불은 끝 둘이고 값이 0 이다. 앉는 자리는 물건 칸 안이다. 이름은 저마다 다르다."""
    got = _run([["tables"]])[0]
    sold = [f for f in got["FDECO"] if not f.get("start")]
    prices = {f["id"]: f["price"] for f in sold}
    assert [(f["id"], f["price"]) for f in got["FDECO"][len(sold) :]] == [
        ("farm_lamp", 0),
        ("farm_bush", 0),
    ]
    assert [f["id"] for f in got["FDECO"] if f.get("light")] == ["lantern", "farm_lamp"]
    assert all(f["layer"] == "solid" and f["up"] >= 0 for f in got["FDECO"])
    assert min(prices.values()) >= 100 and max(prices.values()) == prices["windmill"] == 1500
    assert [k for k, p in prices.items() if p == 1500] == ["windmill"]
    for f in got["FDECO"]:
        for dx, dy, look in f.get("seat", []):
            assert 0 <= dx < f["w"] and 0 <= dy < f["h"] and look in (0, 2, 3), f["id"]
    names = [f["n"] for f in got["FTILE"] + got["FDECO"]]
    assert len(set(names)) == len(names) == 23


def test_the_item_ids_never_meet_furniture() -> None:
    """가구와 농장 물건은 창고 한 곳(`inv`)을 함께 쓴다. 저장 벡터가 「모르는 가구」 로 쓰는 id
    여섯도 피하고, 앞 판이 창고에 지켜 주는 꼴이다."""
    tables, furniture = _run([["tables"], ["furniture"]])
    ids = {f["id"] for f in tables["FDECO"]}
    assert len(ids) == 14 and len(furniture) >= 12
    assert not ids & (set(furniture) | RESERVED_IDS)
    for name in ids | {f["id"] for f in tables["FTILE"]}:
        assert re.fullmatch(r"[a-z][a-z0-9_]{0,31}", name), name


# ---- 놓기 -----------------------------------------------------------------


def test_where_a_thing_may_stand() -> None:
    """자리 — 벽 · 밭 · 장면 밖 · 겹침 · 지키는 칸. 밟는 칸은 지키는 칸에도 깔리고, 물건은 밟는 칸
    위에도 선다."""
    fits = V["fits"]
    land, tiles = _map(fits["rows"])
    d = _deco(tiles, fits["items"])
    got = _run([["fit", d, c["put"], 0, land, c.get("skip")] for c in fits["cases"]])
    assert not _differ(fits["cases"], got, [c["want"] for c in fits["cases"]])


@pytest.mark.parametrize("stage", [0, 1, 2])
def test_the_limit_follows_the_stage(stage: int) -> None:
    """한도 셋 — 마지막 하나까지 놓이고 그다음은 `max`. 집은 물건은 세지 않는다. 못 서는 자리는
    가득 차도 `spot` 이다."""
    most = V["tables"]["DECO_MAX"][stage]
    land = _blank(36, 24)
    spots = [[x, y] for y in range(12, 24) for x in range(36)]
    tiles = [[DIRT, x, y] for x, y in spots[: most["tiles"]]]
    items = [["planter", x, y, 0] for x, y in spots[: most["items"]]]
    full = _deco(tiles, items)
    got = _run(
        [
            ["fit", _deco(tiles[:-1], items[:-1]), ["tile", DIRT, 5, 0], stage, land],
            ["fit", _deco(tiles[:-1], items[:-1]), ["item", "planter", 5, 0], stage, land],
            ["fit", full, ["tile", DIRT, 5, 0], stage, land],
            ["fit", full, ["tile", FENCE, 5, 0], stage, land],
            ["fit", full, ["item", "planter", 5, 0], stage, land],
            ["fit", full, ["item", "planter", 5, 0], stage, land, 0],
            ["fit", full, ["tile", DIRT, *spots[0]], stage, land],
        ]
    )
    assert got == ["", "", "max", "max", "max", "", "spot"]
    more = _deco([*tiles, [DIRT, 5, 0]], [*items, ["well", 7, 0, 0]])
    settled = _run([["settle", more, stage, land]])[0]
    assert (settled["tiles"], settled["items"]) == (tiles, items)
    assert settled["back"] == [["tile", "dirt"], ["item", "well"]]


# ---- 길막 -----------------------------------------------------------------


@pytest.mark.parametrize("trap", V["traps"], ids=lambda t: str(t["why"]).split(" — ")[0])
def test_four_trap_maps_are_refused(trap: dict[str, Any]) -> None:
    """함정 지도 — 마지막 하나가 길을 막으면 거절하고, 한 칸 비켜 놓으면 받는다."""
    land, tiles = _map(trap["rows"])
    d = _deco(tiles, trap["items"])
    shut, aside = _with(d, trap["put"]), _with(d, trap["open"])
    assert _reached(land, d) and _reached(land, aside) and not _reached(land, shut)
    got = _run(
        [
            ["fit", d, trap["put"], 0, land],
            ["fit", d, trap["open"], 0, land],
            ["road", d, land],
            ["road", shut, land],
            ["road", aside, land],
        ]
    )
    assert got == ["road", "", True, False, True], trap["why"]


@pytest.mark.parametrize("trap", V["traps"], ids=lambda t: str(t["why"]).split(" — ")[0])
def test_a_visitor_is_never_shut_in(trap: dict[str, Any]) -> None:
    """받는 쪽 — 길을 막는 지도가 오면 막는 것이 모두 빠지고 밟는 칸만 남아 길이 열린다. 내 저장은
    길을 막는 그 하나만 창고로 돌아간다."""
    land, tiles = _map(trap["rows"])
    d = _deco(tiles, trap["items"])
    shut = _with(d, trap["put"])
    (fk, fo), settled = _run([["encode", shut], ["settle", shut, 0, land]])
    seen = _run([["seen", fk, fo, 0, land]])[0]
    walk = [t for t in tiles if t[0] in WALK]
    assert walk and seen == _deco(walk), trap["why"]
    assert _reached(land, seen)
    kind, what, _, _ = trap["put"]
    name = V["tables"]["FTILE"][what][0] if kind == "tile" else what
    assert settled["back"] == [[kind, name]], trap["why"]
    assert {k: settled[k] for k in ("tiles", "items")} == d


def test_the_goals_are_a_list() -> None:
    """먹이통 앞 — 목표에 넣으면 그 칸을 가두는 울타리를 거절하고, 안 넣으면 같은 울타리를
    받는다. 목표 하나라도 막힌 칸 · 장면 밖이면 길이 막힌 것이다."""
    case = V["goals"]
    land, tiles = _map(case["rows"])
    d = _deco(tiles)
    for put in case["also"]:
        d = _with(d, put)
    fed = {**land, "goals": [case["feeder"]]}
    got = _run(
        [
            ["fit", d, case["put"], 0, land],
            ["fit", d, case["put"], 0, fed],
            ["road", d, fed],
            ["road", d, {**land, "goals": [case["feeder"], [5, 1]]}],
            ["road", d, {**land, "goals": [[10, 1]]}],
            ["road", d, {**land, "goals": [], "from": [5, 1]}],
        ]
    )
    assert got == ["", "road", True, False, False, True]


def test_nobody_is_fenced_in_where_they_stand() -> None:
    """사람이 선 칸 — 그 칸에는 막는 것을 못 놓고, 걸어 나갈 길이 없어지는 하나는 거절한다. 이미
    갇혀 있던 사람은 그 놓기 탓이 아니다."""
    people = V["people"]
    land, _ = _map(people["rows"])
    cases = people["cases"]
    got = _run(
        [
            ["fit", _deco(c["tiles"], c["items"]), c["put"], 0, land, c.get("skip"), c["pbox"]]
            for c in cases
        ]
    )
    assert not _differ(cases, got, [c["want"] for c in cases])


@pytest.mark.parametrize("at", V["people"]["at"], ids=str)
def test_a_ring_of_fences_leaves_one_gap(at: list[int]) -> None:
    """0단계 실제 농장에서 사람 둘레를 빙 두르면 — 사람 칸을 주면 닫는 하나만 거절되어 출구까지
    걸어 나갈 수 있고, 안 주면 다 놓인다."""
    land, (x, y) = _farm(), at
    ring = [["tile", FENCE, x + dx, y + dy] for dx, dy in V["people"]["ring"]]
    for pbox in ([at], None):
        d, whys = _deco(), []
        for put in ring:
            whys += _run([["fit", d, put, 0, land, None, pbox]])
            d = _with(d, put) if not whys[-1] else d
        assert whys == [""] * 7 + ["road" if pbox else ""]
        assert ((x, y) in _walked(land, d)) is bool(pbox)


@pytest.mark.parametrize("trap", V["traps"], ids=lambda t: str(t["why"]).split(" — ")[0])
def test_a_goal_out_of_reach_costs_nobody_their_things(trap: dict[str, Any]) -> None:
    """빈 땅에서도 안 닿는 목표(장면이 막은 칸)가 섞여도 놓인 꾸밈이 창고로 가거나 이웃에게
    사라지지 않고, 닿던 목표는 그대로 지킨다. 들어서는 칸부터 막힌 땅에서는 아무것도 안 건드린다."""
    land, tiles = _map(trap["rows"])
    far = {**land, "goals": [[0, 0], *land["goals"]]}
    dark = {**land, "from": [0, 0]}
    d = _deco(tiles, trap["items"])
    shut = _with(d, trap["put"])
    (fk, fo), (sk, so) = _run([["encode", d], ["encode", shut]])
    kind, what, _, _ = trap["put"]
    lost = [kind, V["tables"]["FTILE"][what][0] if kind == "tile" else what]
    road, put, aside, mine, cut, yours, bare = _run(
        [
            ["road", d, far],
            ["fit", d, trap["put"], 0, far],
            ["fit", d, trap["open"], 0, far],
            ["settle", d, 0, far],
            ["settle", shut, 0, far],
            ["seen", fk, fo, 0, far],
            ["seen", sk, so, 0, far],
        ]
    )
    assert (road, put, aside) == (False, "road", "")
    assert mine["back"] == [] and cut["back"] == [lost]
    assert _blocks(yours) == _blocks(d) and not _blocks(bare)
    kept, seen = _run([["settle", shut, 0, dark], ["seen", sk, so, 0, dark]])
    assert kept["back"] == [] and _blocks(seen) == _blocks(shut)


def test_the_road_check_matches_another_walk() -> None:
    """아무렇게나 지은 땅 300개에서 규칙의 길 판정이 따로 지은 걸음과 같다. 다시 맞춘 저장과 받은
    꾸밈에서는 빈 땅에서 닿던 목표 칸에 늘 닿고, 장면이 막은 칸을 목표에 더해도 답이 같다."""
    rng = random.Random(20261216)
    maps: list[tuple[Land, dict[str, Any]]] = []
    for _ in range(300):
        w, h = rng.randint(6, 14), rng.randint(5, 10)
        cells = [[x, y] for y in range(h) for x in range(w)]
        picks = rng.sample(cells, rng.randint(2, 4))
        solid = [c for c in cells if c not in picks and rng.random() < 0.15]
        field = [c for c in cells if c not in solid and rng.random() < 0.05]
        keep = [c for c in cells if c not in solid and rng.random() < 0.05]
        land: Land = {"w": w, "h": h, "solid": solid, "field": field, "keep": keep}
        land.update({"from": picks[0], "goals": picks[1:]})
        tiles = [[rng.randrange(9), *c] for c in rng.sample(cells, rng.randint(0, w * h // 3))]
        kinds = list(SIZE)
        items = [[rng.choice(kinds), *rng.choice(cells), rng.randrange(2)] for _ in range(5)]
        items = [i for i in items if i[1] + SIZE[i[0]][0] <= w and i[2] + SIZE[i[0]][1] <= h]
        maps.append((land, _deco(tiles, items)))
    roads = _run([["road", d, land] for land, d in maps])
    assert roads == [_reached(land, d) for land, d in maps]
    assert 60 < sum(roads) < 240  # 한쪽만 나오는 지도로는 아무것도 못 본다

    codes = _run([["encode", d] for _, d in maps])
    settled = _run([["settle", d, 0, land] for land, d in maps])
    seen = _run([["seen", *code, 0, land] for code, (land, _) in zip(codes, maps, strict=True)])
    stripped = 0
    for (land, d), mine, yours in zip(maps, settled, seen, strict=True):
        assert _kept_goals(land, mine) and _kept_goals(land, yours)
        # 저장에서 하나도 안 사라진다 — 선 것과 창고로 간 것을 더하면 처음 수다
        count = len(mine["tiles"]) + len(mine["items"]) + len(mine["back"])
        assert count == len(d["tiles"]) + len(d["items"])
        assert mine["again"] == {k: mine[k] for k in ("tiles", "items")}
        stripped += not _blocks(yours) and bool(_blocks(mine))
    assert stripped > 20

    far = [i for i, (land, _) in enumerate(maps) if land["solid"]]
    assert len(far) > 250
    lands = [{**maps[i][0], "goals": [*maps[i][0]["goals"], maps[i][0]["solid"][0]]} for i in far]
    again = _run([["settle", maps[i][1], 0, land] for i, land in zip(far, lands, strict=True)])
    assert again == [settled[i] for i in far]
    again = _run([["seen", *codes[i], 0, land] for i, land in zip(far, lands, strict=True)])
    assert again == [seen[i] for i in far]


def test_painting_while_dragging_stays_cheap() -> None:
    """끌어 칠하기 — 밟는 칸은 2단계 농장이 커도 누른 칸 하나만 보고, 막는 칸은 장면을 한 번만
    훑는다(칸마다 많아야 한 번). 못 서는 자리 · 가득 찬 때는 훑지 않는다."""
    land = _blank(36, 24)
    tiles = [[DIRT, x, y] for y in range(14, 18) for x in range(36)]
    d = _deco(tiles)
    got = _run(
        [
            ["looks", d, ["tile", DIRT, 5, 5], 2, land],
            ["looks", d, ["tile", FENCE, 5, 5], 2, land],
            ["looks", d, ["item", "windmill", 5, 5], 2, land],
            ["looks", d, ["tile", FENCE, 5, 15], 2, land],
            ["looks", d, ["tile", FENCE, 5, 5], 0, land],
            ["looks", d, ["tile", FENCE, 1, 10], 2, land],
        ]
    )
    assert [why for why, _ in got] == ["", "", "", "spot", "max", "road"]
    walk, fence, mill, taken, full, shut = (n for _, n in got)
    assert walk == taken == full == 1
    assert fence <= 36 * 24 + 1 and mill <= 36 * 24 + 4
    assert shut <= 2 * 36 * 24 + 1  # 막힐 때만, 전부터 막혀 있었는지 한 번 더 본다


@pytest.mark.parametrize("pens", [False, True], ids=["bare", "pens"])
def test_the_real_farm_keeps_its_roads(pens: bool) -> None:
    """0단계 실제 농장 — 꾸밈이 없을 때 목표 칸 모두에 닿고(우리를 세워도), 출구 · 문 앞 · 밭 들머리
    · 출하 상자 앞을 막는 것은 거절한다. 먹이통 앞은 우리가 설 때만 지킨다."""
    land, farm = _farm(pens), V["farm"]
    assert len(land["goals"]) == (7 if pens else 4)
    assert _reached(land, _deco())
    for trap in farm["traps"]:
        d = _deco(trap["tiles"], trap["items"])
        shut = _with(d, trap["put"])
        assert _reached(land, d) and not _reached(land, shut), trap["why"]
        fk, fo = _run([["encode", shut]])[0]
        got = _run([["fit", d, trap["put"], 0, land], ["seen", fk, fo, 0, land]])
        assert got == ["road", _deco()], trap["why"]
    trough = farm["pen_trap"]
    got = _run([["fit", _deco(trough["tiles"]), trough["put"], 0, land]])
    assert got == ["road" if pens else ""]


def test_a_new_pen_sends_the_old_things_home() -> None:
    """우리가 서면 — 우리 울타리 · 집 자리의 꾸밈과 우리 안의 막는 것은 창고로, 우리 안의 밟는
    칸과 밖의 것은 그대로다."""
    inside, outside = [DIRT, 15, 2], [FENCE, 3, 13]
    d = _deco(
        [[DIRT, 11, 2], [FENCE, 14, 4], inside, outside],
        [["lantern", 20, 4, 0], ["well", 25, 16, 0]],
    )
    bare, pens = _run([["settle", d, 0, _farm()], ["settle", d, 0, _farm(pens=True)]])
    assert bare["back"] == []
    assert (pens["tiles"], pens["items"]) == ([inside, outside], [["well", 25, 16, 0]])
    assert pens["back"] == [["tile", "dirt"], ["tile", "fence"], ["item", "lantern"]]


# ---- 부호 -----------------------------------------------------------------


def test_the_codes_are_pinned() -> None:
    """칸 꾸밈 3자 · 물건 4자. (y, x) 차례로 적고 모르는 종류는 뺀다."""
    cases = V["encode"]
    got = _run([["encode", _deco(c["tiles"], c["items"])] for c in cases])
    assert not _differ(cases, got, [[c["fk"], c["fo"]] for c in cases])


def test_the_same_map_is_the_same_text() -> None:
    """놓은 차례를 아무리 섞어도 같은 글이고, 풀었다 다시 적어도 같은 글이다."""
    rng = random.Random(7)
    cells = [[x, y] for y in range(24) for x in range(36)]
    spots = rng.sample(cells, 60)
    tiles = [[rng.randrange(9), *c] for c in spots[:40]]
    items = [[rng.choice(list(SIZE)), *c, rng.randrange(2)] for c in spots[40:]]
    mixed = [_deco(rng.sample(tiles, 40), rng.sample(items, 20)) for _ in range(12)]
    codes = _run([["encode", d] for d in mixed])
    assert len({tuple(c) for c in codes}) == 1
    fk, fo = codes[0]
    back = _run([["read", {"k": fk, "o": fo}]])[0]
    assert back["write"] == {"k": fk, "o": fo}
    assert sorted(back["tiles"]) == sorted(tiles) and sorted(back["items"]) == sorted(items)


def test_the_fullest_farm_fits_the_budget() -> None:
    """2단계를 가득 채운 최악 — 칸 꾸밈 480자 · 물건 160자(한 글자 1바이트), 이웃이 풀면 그대로."""
    land = _blank(36, 24)
    tiles = [[k % 9, k % 36, 16 + k // 36] for k in range(159)] + [[8, 35, 23]]
    items = [[list(SIZE)[k % 8], k % 36, 21 + k // 36, k % 2] for k in range(40)]
    fk, fo = _run([["encode", _deco(tiles, items)]])[0]
    assert (len(fk), len(fo)) == (480, 160) and (fk + fo).isascii()
    seen = _run([["seen", fk, fo, 2, land]])[0]
    assert (len(seen["tiles"]), len(seen["items"])) == (160, 40)
    assert sorted(seen["tiles"]) == sorted(tiles) and sorted(seen["items"]) == sorted(items)


# ---- 저장 · 받은 꾸밈 -----------------------------------------------------


def test_the_saved_text_is_read_one_by_one() -> None:
    """저장 `farm.deco` — 틀린 토막은 그 하나만 빠지고, 뒤 판이 쓴 모르는 번호 · 모르는 칸은 글
    그대로 남아 다시 적힌다. 다시 읽어 적으면 더 바뀌지 않는다."""
    cases = V["read"]
    keys = ("tiles", "items", "more", "write")
    got = _run([["read", c["deco"]] for c in cases])
    assert not _differ(cases, got, [{k: c[k] for k in keys} for c in cases])
    again = _run([["read", g["write"]] for g in got])
    assert [g["write"] for g in again] == [g["write"] for g in got]


def test_unknown_kinds_stay_home() -> None:
    """모르는 번호는 다시 맞춘 뒤에도 저장에 남고(창고로도 안 감) 이웃에게는 안 나간다."""
    land, _ = _map(V["seen"]["rows"])
    read = _run([["read", {"k": "JBBACBkcc", "o": "ZAAFCECA", "tint": 1}]])[0]
    more = {"k": "JBBkcc", "o": "ZAAF", "tint": 1}
    d = {k: read[k] for k in ("tiles", "items", "more")}
    settled, codes = _run([["settle", d, 0, land], ["encode", d]])
    assert settled["more"] == read["more"] == more and settled["back"] == []
    assert codes == ["ACB", "CECA"]


def test_a_received_farm_is_filtered() -> None:
    """이웃의 `fk` · `fo` — 길이가 안 맞는 글은 그 칸째, 모르는 번호 · 못 서는 것은 그 하나만,
    길을 막는 지도는 막는 것을 모두 뺀다."""
    land, _ = _map(V["seen"]["rows"])
    cases = V["seen"]["cases"]
    got = _run([["seen", c["fk"], c["fo"], 0, land] for c in cases])
    assert not _differ(cases, got, [_deco(c["tiles"], c["items"]) for c in cases])


def test_any_text_is_survived() -> None:
    """아무 글이나 와도 던지지 않고, 나온 꾸밈은 모두 장면 안의 빈 자리 · 한도 안이며 길이 트여
    있다."""
    rng = random.Random(99)
    land, _ = _map(V["traps"][2]["rows"])
    alphabet = "ABCDEFGHIJKLMabc019-_?<한😀"
    texts = ["".join(rng.choices(alphabet, k=rng.randint(0, 400))) for _ in range(200)]
    tame = ["".join(rng.choices("ABCDEFGHIJKLM", k=360)) for _ in range(100)]
    pairs = [(t, t[::-1]) for t in texts + tame]
    got = _run([["seen", a, b, 0, land] for a, b in pairs])
    walls = {(x, y) for x, y in land["solid"]}
    for d in got:
        assert len(d["tiles"]) <= 80 and len(d["items"]) <= 20
        cells = [(x, y) for _, x, y in d["tiles"]]
        assert len(set(cells)) == len(cells)
        assert not (set(cells) | _blocks(d)) & walls
        assert _reached(land, d)
    assert sum(bool(d["tiles"]) for d in got) > 100


# ---- 이음 -----------------------------------------------------------------


def test_the_sixteen_joins() -> None:
    """같은 종류 이웃이 왼쪽 1 · 오른쪽 2 · 위 4 · 아래 8. 대각선 · 다른 종류 이웃과는 안 잇고,
    칸 꾸밈이 없는 칸은 0 이다."""
    side = {1: [4, 5], 2: [6, 5], 4: [5, 4], 8: [5, 6]}
    far = [[FENCE, 4, 4], [FENCE, 6, 4], [FENCE, 4, 6], [FENCE, 6, 6], [FENCE, 7, 5]]
    calls: list[list[Any]] = []
    for mask in range(16):
        tiles = [[FENCE, 5, 5], *far]
        tiles += [[FENCE if mask & bit else WALL, *cell] for bit, cell in side.items()]
        calls.append(["mask", tiles, 5, 5])
    assert _run(calls) == list(range(16))
    assert _run([["mask", [[FENCE, 4, 5]], 5, 5], ["mask", [], 0, 0]]) == [0, 0]


def test_the_filled_corners_of_a_thick_wall() -> None:
    """모서리를 낀 네 칸이 모두 같은 종류일 때만 — 왼위 1 · 오른위 2 · 왼아래 4 · 오른아래 8."""
    block = [[WALL, x, y] for x in (4, 5, 6) for y in (4, 5, 6)]
    corner = {1: [4, 4], 2: [6, 4], 4: [4, 6], 8: [6, 6]}
    assert _run([["nook", block, 5, 5]]) == [15]
    calls = [["nook", [t for t in block if t[1:] != cell], 5, 5] for cell in corner.values()]
    assert _run(calls) == [15 - bit for bit in corner]
    # 한 변이 비면 그 변에 닿은 두 모서리가 함께 빈다. 다른 종류는 빈 것과 같다
    sides = [([4, 5], 2 | 8), ([6, 5], 1 | 4), ([5, 4], 4 | 8), ([5, 6], 1 | 2)]
    for cell, want in sides:
        gone = [t for t in block if t[1:] != cell]
        assert _run([["nook", gone, 5, 5], ["nook", [*gone, [FENCE, *cell]], 5, 5]]) == [want, want]
    assert _run([["nook", block, 9, 9], ["nook", [], 0, 0]]) == [0, 0]


def test_the_things_to_sit_on() -> None:
    """정원 의자 · 그네에도 집 의자와 같은 규칙으로 자리가 난다 — 자리 칸은 막힌 칸이다."""
    seats = V["seats"]
    got, solid = _run([["seats", seats["items"]], ["solid", _deco(items=seats["items"]), 28]])
    assert got == seats["want"]
    assert {y * 28 + x for x, y, _ in got} <= set(solid)


def test_the_solid_cells() -> None:
    """막힌 칸 번호(y × 장면 폭 + x) — 막는 칸 꾸밈과 물건이 차지한 칸 모두, 밟는 칸은 아님."""
    d = _deco([[DIRT, 1, 1], [WALL, 2, 1]], [["well", 3, 2, 0], ["swing", 0, 4, 1]])
    assert _run([["solid", d, 10]])[0] == [12, 23, 24, 33, 34, 40, 41]
