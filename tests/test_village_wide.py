# Purpose: 텃밭마을 넓힌 밭 · 집 나누기 · 붙이기(저장 wide · 이웃 칸)와 단계마다 규칙을 본다.

"""게임 문서의 넓힌 땅 규칙(`frontend/village/rules/wide.js` — DOM · 캔버스 · 다리 0, 오늘은 인자)을
node 에서 ES 모듈로 들여 벡터(`tests/fixtures/community/village_wide.json`)와 견준다. 나누기의
기대값은 이 파일이 JS 와 따로 셈한다(단계 0 방에 서는 옛 가구 · 줄 차례 칸 번호 · 부호).

- **앞 판 사본**: `village_rules_p1.json` · `village_rules_p2.json` 은 앞 판의 저장 규칙과 그것이
  부르는 파일의 글 그대로다(저장소 밖 `freeze_rules.py` 가 커밋에서 얼린다). 임시 폴더에 풀어 함께
  들인다 — 지금 규칙으로는 「앞 판을 거쳐도 그대로」 를 볼 수 없다.
- **단계 0**: 장면 · 밭 · 방 · 문 앞 · 한도 · 놓기 판정 · 부딪힘 칸이 얼린 앞 판과 한 칸도 같다.
- **단계마다**: 놓기 판정 · 든 가구가 놓일 칸 · 문 앞 · 한도 · 부딪힘 칸이 단계의 방을 따른다.
- **나누기 ↔ 붙이기**: 밭(줄 차례) · 집(옛 벽지 · 바닥 번호 + 단계 0 방에 서는 옛 가구, 나머지).
  나눌 것이 없으면 받은 물건 그대로라 저장 글이 한 글자도 안 바뀐다.
- **앞 판 왕복**: 나눈 판을 얼린 두 사본으로 열고(`openSave`) 손대고 쓴 뒤(`saveText`) 다시 붙여
  밭 · 벽지 · 가구 · 창고가 맞는지 — 그대로 · 벽지 바꿈 · 가구 놓기 · 물 주기 · 여드레 · 그 뒤
  이레 · 시계 뒤로. 보상 · 전적 · 출석과 모르는 칸도 그대로다. 나누지 않고 그대로 늘리면 잃는다는
  것도 함께 못박는다.
- **깨진 저장**: 나누지 않고 적힌 밭 · 단계 값이 깨진 밭은 칸 수가 말하는 단계로 열려 심은 것이
  남고, 자리가 깨진 가구는 창고로 간다.
- **이웃 칸**: 보낸 `fa` · `ho` 를 얼린 앞 판의 풀이가 읽고(보이는 가구는 부분집합), `readFarm` ·
  `readHouse` 는 틀린 새 칸만 없던 것으로 친다.

저장을 다시 맞추는 자리(`rules/save.js` 의 `fixSave` 가 `fixWide` 를 부름)는 `test_village_rules.py`
가 본다.
"""

from __future__ import annotations

import json
import re
import string
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

GAME_DIR = Path(__file__).resolve().parents[1] / "frontend" / "village"
RULES = GAME_DIR / "rules"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community"
B64 = string.ascii_uppercase + string.ascii_lowercase + string.digits + "-_"
OLD_W, OLD_H = 12, 7
Row = list[Any]

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const copy = (v) => JSON.parse(JSON.stringify(v));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const load = async (urls) => Object.fromEntries(
  await Promise.all(Object.entries(urls).map(async ([k, u]) => [k, await import(u)])),
);
const items = (rows) => rows.map(([t, x, y, r]) => ({ t, x, y, r }));
const rows = (list) => list.map((it) => [it.t, it.x, it.y, it.r]);
const plain = (h) => (h === null ? null : { ...h, items: rows(h.items) });
const none = () => { throw new Error('돌려줄 가구가 없어야 함'); };
const DAY_MS = 5 * 60 * 1000, EPOCH = Date.UTC(2026, 0, 1), KEY = 'someone-1';
const clock = (day) => { Date.now = () => EPOCH + day * DAY_MS + 1000; };
async function main() {
  const now = await load(input.live), V = input.vectors;
  const olds = { p1: await load(input.p1), p2: await load(input.p2) };
  const W = now.wide, H = now.house, F = now.farm, p1 = olds.p1;
  // 하루 넘김 — 화면 쪽 checkDay 의 셈(그 판의 자라기 · 날씨로)
  const passDay = (R, save, today) => {
    const f = save.farm;
    if (today < f.day) { f.day = today; return; }
    const n = Math.min(today - f.day, 7);
    for (let k = 0; k < n; k++) R.farm.growDay(f.t, R.base.weatherOf(f.day + k) === 'rain');
    f.day = today;
  };
  // 앞 판 탭 — 저장 글을 열고, 본 날마다 하루 넘김을 돌고, 손댄 뒤 쓴다
  const tab = (old, text, days, act) => {
    const key = old.save.SAVE_PREFIX + KEY;
    clock(days[0]);
    const save = old.save.openSave((k) => (k === key ? text : null), KEY).save;
    for (const day of days) { clock(day); passDay(old, save, day); }
    act(old, save);
    return old.save.saveText(save, 9);
  };
  const acts = {
    keep: () => {},
    wall: (old, save, c) => { save.house.w = c.to; },
    floor: (old, save, c) => { save.house.f = c.to; },
    water: (old, save) => { save.farm.t = save.farm.t.map((v) => (v & 1 ? v | 2 : v)); },
    put: (old, save, c) => {
      const [it] = items([c.item]);
      if (!old.house.canPlace(save.house, it.t, it.x, it.y)) throw new Error('앞 판이 못 놓음');
      save.house.items.push(it);
      save.inv[it.t] -= 1; if (!save.inv[it.t]) delete save.inv[it.t];
    },
  };
  const grown = (t, days) => {
    const c = [...t];
    for (const d of days) p1.farm.growDay(c, p1.base.weatherOf(V.day + d) === 'rain');
    return c;
  };
  const out = {};

  out.stage0 = {
    tables: [
      same(now.stages.FARM_STAGES[0], p1.stages.FARM_STAGES[0]),
      same(now.stages.HOUSE_STAGES[0], p1.stages.HOUSE_STAGES[0]),
      same([F.FIELD, F.FW, F.FH, F.FN], [p1.farm.FIELD, p1.farm.FW, p1.farm.FH, p1.farm.FN]),
      same([H.HOUSE_MAX, H.DOOR_FRONT], [p1.house.HOUSE_MAX, p1.house.DOOR_FRONT]),
      same([F.fieldOf(0), H.houseMax(0), H.doorFront(0)], [F.FIELD, H.HOUSE_MAX, H.DOOR_FRONT]),
    ],
    // 솟는 높이(up)는 그림 몫이라 빼고 견준다
    furniture: ['FURN', 'FURN_ALL'].map((name) => {
      const bare = (f) => [
        f.id, f.n, f.w, f.h, f.price, f.layer, f.light || 0, f.seat || null, f.i,
      ];
      return same(H[name].slice(0, 12).map(bare), p1.house.FURN.map(bare));
    }),
    papers: ['WALLS', 'FLOORS'].map((name) => {
      const bare = (r) => [r.n, r.c];
      return same(H[name].map(bare), p1.house[name].map(bare))
        && same(H[name + '_ALL'].slice(0, 4).map(bare), p1.house[name].map(bare));
    }),
    place: (() => {
      const bad = [], home = { items: items([['bed', 8, 2, 0], ['rug', 4, 4, 0]]) };
      for (const f of p1.house.FURN) for (let y = -1; y < 12; y++) for (let x = -1; x < 14; x++) {
        const a = H.canPlace(home, f.id, x, y), b = p1.house.canPlace(home, f.id, x, y);
        if (a !== b) bad.push([f.id, x, y]);
      }
      return bad;
    })(),
    solid: same(
      [...H.houseSolid(H.defaultHouse())], [...p1.house.houseSolid(p1.house.defaultHouse())],
    ),
    farm: same(F.encFarm(F.defaultFarm().t), p1.farm.encFarm(p1.farm.defaultFarm().t)),
  };

  out.stages = now.stages.HOUSE_STAGES.map((st, z) => ({
    max: H.houseMax(z), door: H.doorFront(z), field: F.fieldOf(z),
    place: input.kinds.map((id) => {
      const ok = [];
      for (let y = -1; y <= st.h; y++) for (let x = -1; x <= st.w; x++) {
        if (H.canPlace({ items: [] }, id, x, y, null, null, z)) ok.push([x, y]);
      }
      return ok;
    }),
    // 왼쪽 위 칸을 쥔 채 장면의 모든 칸을 누름
    hold: input.kinds.map((id) => {
      const at = [];
      for (let y = 0; y < st.h; y++) for (let x = 0; x < st.w; x++) {
        at.push(H.holdTile(id, x * 16 + 8, y * 16 + 8, [8, 8], z));
      }
      return at;
    }),
    solid: [...H.houseSolid({ items: items(input.solid) }, z)],
    kept: H.settleItems(items(input.crowd[z]), null, z).length,
  }));
  out.tables = {
    furniture: H.FURN_ALL.map((f) => ({
      id: f.id, n: f.n, w: f.w, h: f.h, up: f.up, price: f.price, layer: f.layer, kind: f.kind,
      light: f.light || 0, seat: f.seat || null, i: f.i,
    })),
    by: H.FURN_ALL.every((f) => H.FURN_BY[f.id] === f) && Object.keys(H.FURN_BY).length,
    walls: H.WALLS_ALL.map((r) => [r.n, r.old]), floors: H.FLOORS_ALL.map((r) => [r.n, r.old]),
    colors: [...H.WALLS_ALL, ...H.FLOORS_ALL].map((r) => r.c),
    known: Object.values(now.palette.PAL),
  };

  out.new_seats = now.pose.houseSeats({
    items: items([['armchair', 2, 3, 0], ['fridge', 3, 3, 0], ['dining_chair', 4, 5, 1]]),
  }).map((s) => [s.x, s.y, s.dir]);

  // 밭 — 칸 번호를 그대로 값으로 넣어 자리를 본다
  out.field = input.grids.map((t, z) => {
    const [old, rest] = W.splitField(t, z);
    return {
      old, rest, back: same(W.joinField(old, rest, z), t),
      short: W.joinField(old, rest.slice(1), z), none: W.joinField(old, null, z),
    };
  });
  out.widen = input.widen.map(([from, to]) => W.widenField(input.grids[from], from, to));

  out.games = Object.fromEntries(Object.entries(input.games).map(([name, game]) => {
    const before = JSON.stringify(game), today = V.day;
    const split = W.splitSave(game), joined = W.joinSave(split, today);
    const [front, rest] = W.splitHouse(game.house);
    const [front2, rest2] = W.splitHouse(W.joinHouse(front, rest, game.house.z));
    const farm = W.sendFarm(game), home = W.sendHouse(game);
    return [name, {
      untouched: JSON.stringify(game) === before, same: split === game, split, joined,
      again: W.splitSave(split) === split, twice: same(W.joinSave(joined, today), joined),
      resplit: same(W.splitSave(joined), split), stable: same([front, rest], [front2, rest2]),
      fixed: split.wide === undefined
        || same(W.fixWide(split.wide, game.farm.z, today, none), split.wide),
      bytes: 2 * now.save.saveText(split, 9).length, max: now.save.SAVE_MAX,
      send: { ...farm, ...home },
      read: { farm: W.readFarm(farm), house: plain(W.readHouse(home)) },
      seen: Object.values(olds).map((old) => ({
        farm: old.farm.decFarm(farm.fa), house: plain(old.house.decHouse(home.ho)),
      })),
      // 나누지 않고 그대로 늘린 판을 앞 판이 열면
      whole: Object.values(olds).map((old) => {
        clock(today);
        const s = old.save.fixSave(copy(game));
        return { farm: s.farm, house: plain(s.house) };
      }),
    }];
  }));
  out.odd = [{ v: 2, zz: 1 }, { v: 2, farm: null, house: null }, null, 7].map((o) => [
    W.splitSave(o) === o, W.joinSave(o, 5) === o,
  ]);
  // 지금 사람의 저장(단계 0) — 열고 쓰는 길을 지나도 글이 그대로
  clock(input.save.day);
  out.bytes = input.save.cases.map((raw) => {
    const fixed = now.save.fixSave(raw);
    if (fixed.farm.z || fixed.house.z) return null;
    const text = JSON.stringify(fixed), joined = W.joinSave(fixed, input.save.day);
    return JSON.stringify(W.splitSave(joined)) === text && W.splitSave(joined) === joined;
  });

  // 앞 판 왕복 — raw 는 앞 판이 쓴 글을 바로, fixed 는 이 판의 fixSave 를 지나 붙인다
  out.rounds = {};
  const pairs = Object.entries(olds).flatMap((o) => Object.entries(input.games).map((g) => [o, g]));
  for (const [[tag, old], [name, game]] of pairs) {
    for (const c of V.rounds) {
      const text = JSON.stringify(W.splitSave(copy(game)));
      const days = c.days.map((d) => V.day + d), back = V.day + c.back;
      const wrote = JSON.parse(tab(old, text, days, (o, s) => acts[c.act](o, s, c)));
      clock(back);
      let kept = true;
      const open = (save) => {
        const before = JSON.stringify(save), s = W.joinSave(save, back);
        passDay(now, s, back);
        kept = kept && JSON.stringify(save) === before;
        return s;
      };
      const raw = open(wrote), fixed = open(now.save.fixSave(copy(wrote)));
      const [t0, t1] = W.splitField(game.farm.t, game.farm.z);
      const start = c.act === 'water' ? t0.map((v) => (v & 1 ? v | 2 : v)) : t0;
      out.rounds[[tag, name, c.why].join(' | ')] = {
        raw: { ...raw, house: plain(raw.house) }, fixed: { ...fixed, house: plain(fixed.house) },
        kept, old: grown(start, (game.farm.z ? null : c.old_0) || c.old), rest: grown(t1, c.wide),
      };
    }
  }
  const one = input.games[input.join_game], [one0, one1] = W.splitField(one.farm.t, one.farm.z);
  out.join_days = V.join_days.map((c) => {
    const save = W.splitSave(copy(one));
    save.farm.day = V.day + c.old_day; save.wide.farm.day = V.day + c.wide_day;
    const s = W.joinSave(save, V.day + c.today);
    return {
      top: s.farm.day - V.day, t: s.farm.t, old: grown(one0, c.old), rest: grown(one1, c.wide),
    };
  });

  out.fix_wide = input.fix_wide.map((c) => {
    const back = [];
    let got;
    try { got = W.fixWide(c.raw, c.z, c.today, (id) => back.push(id)); } catch (e) {
      return { got: String(e), back, again: false };
    }
    const again = got && W.fixWide(got, c.z, c.today, none);
    return { got, back, again: same(again, got) };
  });
  // 저장 글이 나눈 꼴이 아니거나 단계 · 가구 자리가 깨진 판 — 이 판의 fixSave 로 열어 붙인다
  out.saved = input.saved.map((raw) => {
    clock(V.day);
    const before = JSON.stringify(raw);
    let fixed;
    try { fixed = now.save.fixSave(raw); } catch (e) { return { threw: String(e) }; }
    const s = W.joinSave(fixed, V.day), again = now.save.fixSave(copy(fixed));
    const tidy = (o) => JSON.stringify({ ...o, inv: Object.entries(o.inv).sort() });
    return {
      n: fixed.farm.t.length, farm: s.farm, wide: s.wide, house: plain(s.house), inv: s.inv,
      again: tidy(again) === tidy(fixed), kept: JSON.stringify(raw) === before,
    };
  });
  out.cut = input.cut.map((game) => {
    const before = JSON.stringify(game), s = W.splitSave(game);
    const kept = JSON.stringify(game) === before;
    return { n: s.farm.t.length, farm: W.joinSave(s, V.day).farm, kept };
  });
  out.odd_farms = input.odd_farms.map((farm) => {
    const game = { ...copy(one), farm };
    try {
      const s = W.splitSave(game);
      return s.farm === farm ? 'same' : [s.farm.z, s.farm.t.length, s.wide.farm.t.length];
    } catch (e) { return String(e); }
  });
  out.raw_wide = input.raw_wide.map((wide) => {
    const s = W.joinSave({ ...W.splitSave(copy(one)), wide }, V.day);
    const left = s.wide === undefined ? null : s.wide;
    const split = Object.keys(W.splitSave(s).wide).sort();
    return { inv: s.inv, n: s.farm.t.length, house: plain(s.house), wide: left, split };
  });
  out.join_house = input.join_house.map((c) => {
    const dropped = [], h = (o) => o && { ...o, items: items(o.items) };
    const got = W.joinHouse(h(c.old), h(c.rest), c.z, (it) => dropped.push(it));
    return { got: plain(got), dropped: rows(dropped) };
  });
  out.full = input.full.map((game) => {
    const farm = W.sendFarm(game), home = W.sendHouse(game);
    return {
      farm, home, bytes: 2 * now.save.saveText(W.splitSave(game), 9).length,
      seen: Object.values(olds).map((old) => ({
        farm: old.farm.decFarm(farm.fa), house: plain(old.house.decHouse(home.ho)),
      })),
      read: { farm: W.readFarm(farm), house: plain(W.readHouse(home)) },
    };
  });
  out.read_house = V.read_house.map((c) => plain(W.readHouse(c.p)));
  out.read_farm = input.read_farm.map((p) => W.readFarm(p));
  out.old_code = ['EA', 'AE', 'AAMBCA'].map((s) => [p1.house.decHouse(s), plain(H.decHouse(s))]);
  return out;
}
main().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


def _read(name: str) -> dict[str, Any]:
    data = json.loads((VECTORS / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict), name
    return data


WIDE = _read("village_wide.json")
DAY: int = WIDE["day"]
FURNITURE: dict[str, Row] = {row[0]: row for row in WIDE["tables"]["furniture"]}
NUMBER = {name: i for i, name in enumerate(FURNITURE)}
WALL_OLD = [old for _, old in WIDE["tables"]["walls"]]
FLOOR_OLD = [old for _, old in WIDE["tables"]["floors"]]
STAGES = _read("village_stages.json")["table"]


# ---- JS 와 따로 셈하는 기대값 ----------------------------------------------------


def _tiles() -> list[int]:
    """밭 칸에 나올 수 있는 값 모두 — 작물마다 날 수(3 · 4 · 5)까지의 단계."""
    days = [None, 3, 4, 5]
    return [
        till | wet << 1 | crop << 2 | stage << 4
        for crop, limit in enumerate(days)
        for stage in range(8 if limit is None else limit + 1)
        for wet in (0, 1)
        for till in (0, 1)
    ]


def _field(z: int, salt: int) -> list[int]:
    """단계 z 의 밭 — 모든 칸 값이 돌아가며 나온다."""
    tiles, size = _tiles(), STAGES["FARM_STAGES"][z]["field"]
    return [tiles[(i * 37 + salt) % len(tiles)] for i in range(size["w"] * size["h"])]


def _parts(z: int) -> tuple[list[int], list[int]]:
    """단계 z 밭의 칸 번호를 (옛 12×7, 그 밖)으로 — 줄 차례."""
    size = STAGES["FARM_STAGES"][z]["field"]
    cells = [(x, y) for y in range(size["h"]) for x in range(size["w"])]
    inside = [x < OLD_W and y < OLD_H for x, y in cells]
    numbers = range(len(cells))
    return (
        [i for i in numbers if inside[i]],
        [i for i in numbers if not inside[i]],
    )


def _split(tiles: list[int], z: int) -> tuple[list[int], list[int]]:
    first, second = _parts(z)
    return [tiles[i] for i in first], [tiles[i] for i in second]


def _joined(old: list[int], rest: list[int], z: int) -> list[int]:
    first, second = _parts(z)
    out = [0] * (len(first) + len(second))
    for i, value in zip(first, old, strict=True):
        out[i] = value
    for i, value in zip(second, rest, strict=True):
        out[i] = value
    return out


def _stands(name: str, x: int, y: int, z: int) -> bool:
    """빈 집의 단계 z 방에 설 수 있는가 — 방 안(벽 물건은 벽 줄) · 문 앞."""
    w, h, layer = FURNITURE[name][1:4]
    stage = STAGES["HOUSE_STAGES"][z]
    room, door = stage["room"], stage["door"]
    if not (room["x"] <= x and x + w <= room["x"] + room["w"]):
        return False
    if layer == "wall":
        return bool(y == room["y"] - 1)
    if not (room["y"] <= y and y + h <= room["y"] + room["h"]):
        return False
    front = {(door["x"] + i, door["y"] - 1) for i in range(door["w"])}
    return layer == "floor" or not front & _covers([name, x, y, 0])


def _held(name: str, x: int, y: int, room: dict[str, int]) -> list[int]:
    """왼쪽 위 칸을 쥔 가구로 칸 (x, y) 를 눌렀을 때 놓일 칸 — 벽 물건이거나 방바닥 밖이면 그 칸."""
    w, h, layer = FURNITURE[name][1:4]
    right, below = room["x"] + room["w"], room["y"] + room["h"]
    if layer == "wall" or not (room["x"] <= x < right and room["y"] <= y < below):
        return [x, y]
    return [min(x, right - w), min(y, below - h)]


def _covers(row: Row) -> set[tuple[int, int]]:
    name, x, y, _ = row
    _, w, h = FURNITURE[name][:3]
    return {(x + i, y + j) for i in range(w) for j in range(h)}


def _settle(items: list[Row], z: int) -> tuple[list[Row], list[Row]]:
    """차례대로 세워 본 (선 것, 못 선 것)."""
    kept: list[Row] = []
    dropped: list[Row] = []
    for row in items:
        layer = FURNITURE[row[0]][3]
        free = all(FURNITURE[k[0]][3] != layer or not _covers(k) & _covers(row) for k in kept)
        fits = _stands(row[0], row[1], row[2], z) and free
        ok = fits and len(kept) < STAGES["HOUSE_STAGES"][z]["max"]
        (kept if ok else dropped).append(row)
    return kept, dropped


def _code(w: int, f: int, items: list[Row]) -> str:
    cells = "".join(B64[NUMBER[t]] + B64[x] + B64[y] + B64[r] for t, x, y, r in items)
    return B64[w] + B64[f] + cells


def _farm_code(tiles: list[int]) -> str:
    return "".join(B64[v >> 6] + B64[v & 63] for v in tiles)


def _game(name: str) -> dict[str, Any]:
    """벡터의 게임 한 판 — 넓힌 땅 밖의 칸도 채워, 왕복이 그것을 건드리지 않는지 함께 본다."""
    g = WIDE["games"][name]
    salt = list(WIDE["games"]).index(name)
    items = [{"t": t, "x": x, "y": y, "r": r} for t, x, y, r in g["items"]]
    return {
        "v": 2, "rev": 1, "look": "01234", "wear": "ABCDEFGHIJ", "own": ["hat_x"], "coins": 4321,
        "seeds": [5, 3, 2], "crops": [1, 0, 2], "inv": g["inv"], "tiles": {"stone": 3},
        "house": {"z": g["house_z"], "w": g["w"], "f": g["f"], "items": items},
        "farm": {
            "z": g["farm_z"], "day": DAY, "t": _field(g["farm_z"], salt),
            "deco": {"k": "AAB", "o": "CDEF"},
        },
        "blk": [], "off": {"dm": 1}, "win": {"d": 20700, "sum": 60, "ids": ["a1"]},
        "gs": {game: [3, 1, 2] for game in ("om", "rp", "ho", "sh")},
        "att": {"n": 7, "d": 20700, "s": 20701}, "zz": {"a": [1, "둘"]},
    }  # fmt: skip


GAMES = {name: _game(name) for name in WIDE["games"]}
# 날 셈을 볼 판 — 밭이 가장 넓은 것
JOIN_GAME = "넓힌 2단계"


def _front_and_rest(name: str) -> tuple[list[Row], list[Row]]:
    g = WIDE["games"][name]
    known = [row for row in g["items"] if NUMBER[row[0]] < 12]
    front, _ = _settle(known, 0)
    return front, [row for row in g["items"] if row not in front]


def _expand(value: Any) -> Any:
    """벡터의 밭 줄임 `{"n": 칸 수, "v": 값, "at": {자리: 값}}` 을 목록으로."""
    if isinstance(value, dict) and set(value) <= {"n", "v", "at"} and "n" in value:
        return [value.get("at", {}).get(str(i), value["v"]) for i in range(value["n"])]
    if isinstance(value, dict):
        return {key: _expand(item) for key, item in value.items()}
    return value


def _crowd(z: int) -> list[Row]:
    """단계 z 의 방을 의자로 꽉 채우고 벽에 액자를 건 줄 — 한도보다 많다."""
    stage = STAGES["HOUSE_STAGES"][z]
    cells = [(x, y) for y in range(stage["h"]) for x in range(stage["w"])]
    out: list[Row] = []
    for name in ("chair", "frame"):
        out += [[name, x, y, 0] for x, y in cells if _stands(name, x, y, z)]
    assert len(out) > stage["max"]
    return out


KINDS = ["chair", "sofa", "bed", "rug", "frame"]
SOLID: list[Row] = [["bed", 3, 4, 0], ["rug", 5, 2, 0], ["frame", 2, 1, 0], ["shelf", 8, 6, 1]]
WIDEN = [(0, 0), (0, 1), (0, 2), (1, 2)]
READ_FARM: list[dict[str, Any]] = [
    {"fa": "Aw" * 84},
    {"fa": "Aw" * 84, "fz": 1, "fx": "A1" * 28},
    {"fa": "Aw" * 84, "fz": 1, "fx": "A1" * 27},
    {"fa": "Aw" * 84, "fz": 1, "fx": "A1" * 27 + "A!"},
    {"fa": "Aw" * 84, "fz": 1},
    {"fa": "Aw" * 84, "fz": 3, "fx": "A1" * 60},
    {"fa": "Aw" * 84, "fz": "2", "fx": "A1" * 60},
    {"fa": "Aw" * 84, "fx": "A1" * 28},
    {"fa": "Aw" * 83, "fz": 1, "fx": "A1" * 28},
    {"fz": 1, "fx": "A1" * 28},
]
# 저장에 닿은 밭 [까닭, 판, 열었을 때의 (단계, 한 밭)] — 앞의 UNSPLIT 줄은 나누지 않은 판이다
Saved = list[tuple[str, dict[str, Any], tuple[int, list[int]]]]


def _widened(tiles: list[int], a: int, b: int) -> list[int]:
    """단계 a 의 밭을 단계 b 로 — 심은 것이 제 칸에."""
    small, big = (STAGES["FARM_STAGES"][z]["field"] for z in (a, b))
    out = [0] * (big["w"] * big["h"])
    for i, value in enumerate(tiles):
        out[i // small["w"] * big["w"] + i % small["w"]] = value
    return out


def _land_saves() -> Saved:
    """밭만 넓힌 판에 밭 칸(과 나머지 칸)을 갈아 끼운 이틀 전 저장 글."""
    base = GAMES["밭만 넓힘"]
    whole = [_field(z, 3) for z in range(3)]
    none = object()

    def save(z: Any, tiles: Any, rest: list[int] | None = None) -> dict[str, Any]:
        farm = {"day": DAY - 2, "t": tiles, "deco": {}} | ({} if z is none else {"z": z})
        wide = {} if rest is None else {"wide": {"farm": {"day": DAY - 2, "t": rest}, "zz": 1}}
        return base | {"farm": farm} | wide

    out: Saved = [
        ("나누지 않은 1단계 밭", save(1, whole[1]), (1, whole[1])),
        ("나누지 않은 2단계 밭", save(2, whole[2]), (2, whole[2])),
        ("단계만 올리고 안 넓힌 밭", save(2, whole[1]), (2, _widened(whole[1], 1, 2))),
        ("넓히고 단계를 안 올린 밭", save(1, whole[2]), (2, whole[2])),
        ("첫 단계로 적힌 넓힌 밭", save(0, whole[1]), (1, whole[1])),
        ("낡은 나머지가 곁에 남은 밭", save(2, whole[2], [0] * 60), (2, whole[2])),
    ]
    for z in (3, -1, "2", 1.5, None, none):
        label = "없음" if z is none else repr(z)
        out += [
            (f"단계가 깨짐 {label} · 나머지 {len(_split(whole[s], s)[1])}칸",
             save(z, *_split(whole[s], s)), (s, whole[s]))
            for s in (1, 2)
        ]  # fmt: skip
        out.append((f"단계가 깨짐 {label} · 나누지 않음", save(z, whole[2]), (2, whole[2])))
    first = whole[0]
    out += [
        ("단계가 깨지고 나머지 칸 수도 어느 단계도 아님", save(3, first, [1] * 40), (0, first)),
        ("단계가 깨지고 나머지가 없음", save(3, first), (0, first)),
        ("맞는 단계 0 은 나머지가 있어도 0", save(0, first, [1] * 28), (0, first)),
        ("맞는 단계는 칸 수가 다른 나머지만 버림", save(1, first, [1] * 60),
         (1, _joined(first, [0] * 28, 1))),
    ]  # fmt: skip
    return out


UNSPLIT = 6
RAW_WIDE: list[Any] = [5, None, [1], {"farm": 5, "house": "x"}, {"zz": 1, "house": {"w": 2}}]


def _full_game(z: int) -> dict[str, Any]:
    """밭 · 집을 한도까지 채운 단계 z 의 판 — 옛 가구와 새 가구를 번갈아, 새 벽지 · 바닥."""
    swap = {"chair": "gramophone", "frame": "mirror"}
    rows = [
        [swap[row[0]] if i % 2 else row[0], *row[1:]]
        for i, row in enumerate(reversed(_crowd(z)[: STAGES["HOUSE_STAGES"][z]["max"]]))
    ]
    game = _game(JOIN_GAME)
    house = {"z": z, "w": 7, "f": 7, "items": _dicts(rows)}
    return game | {"house": house, "farm": game["farm"] | {"z": z, "t": _field(z, 5)}}


def _join_house() -> list[dict[str, Any]]:
    """한도 — 앞 판이 옛 자리를 60개로 채우고 온 1단계 집(나머지 25개 가운데 다섯이 창고로)."""
    rest = [row for row in _crowd(1) if not _stands(row[0], row[1], row[2], 0)][:25]
    return [
        {
            "z": 1,
            "old": {"w": 0, "f": 0, "items": _crowd(0)[:60]},
            "rest": {"w": 0, "f": 0, "items": rest},
        }
    ]


JOIN_HOUSE = _join_house()
SAVED = _land_saves()
# 밭 칸이 통째로 깨지고 나머지만 남은 글
NO_FARM = [
    GAMES["밭만 넓힘"] | {"farm": bad, "wide": {"farm": {"day": DAY, "t": [1] * 60}}}
    for bad in (None, 5, {"t": "x"})
]
# 쓰려는 판의 밭이 온전하지 않을 때 [밭, 나눈 밭의 단계 · 옛 칸 · 나머지 칸 — 'same' 은 받은 그대로]
ODD_FARMS: list[tuple[dict[str, Any], str | list[int]]] = [
    ({"z": 0}, "same"),
    ({"z": 2, "t": None}, "same"),
    ({"day": DAY, "t": [0] * 84}, "same"),
    ({"day": DAY, "t": [1] * 144}, [2, 84, 60]),
    ({"z": 3, "day": DAY, "t": [1] * 112}, [1, 84, 28]),
    ({"z": "2", "day": DAY, "t": [1] * 112}, [1, 84, 28]),
    ({"z": 2, "day": DAY, "t": [1] * 90}, "same"),
]
_OK_ITEM = {"t": "table", "x": 4, "y": 5, "r": 0}
# 자리 · 방향이 깨진 가구 [까닭, 가구, 창고로 가는 것]
BAD_PLACES: list[tuple[str, list[Any], list[str]]] = [
    ("x 가 없음", [{"t": "fireplace", "y": 2, "r": 0}], ["fireplace"]),
    ("y 가 글", [{"t": "sofa", "x": 1, "y": "2", "r": 0}], ["sofa"]),
    ("방향 2", [{"t": "bed", "x": 1, "y": 2, "r": 2}] * 2, ["bed", "bed"]),
    ("모르는 가구의 깨진 자리", [{"t": "piano", "x": None}], ["piano"]),
    ("이름이 글이 아님", [{"t": {"toString": 2, "valueOf": 2}, "x": 1, "y": 2, "r": 0},
                      {"t": ["bed"], "x": 1, "y": 2, "r": 0}], []),
]  # fmt: skip


def _broken_house(items: list[Any], at: str) -> dict[str, Any]:
    """깨진 가구를 옛 자리(house)나 나머지 자리(wide)에 둔 저장 글. 창고에는 의자 하나."""
    house = {"z": 0, "w": 0, "f": 0, "items": [_OK_ITEM, *(items if at == "house" else [])]}
    wide = {} if at == "house" else {"wide": {"house": {"w": 0, "f": 0, "items": items}}}
    return GAMES["처음 크기"] | {"inv": {"chair": 1}, "house": house} | wide


BROKEN_ITEMS = [
    (f"{why} · {at}", _broken_house(items, at), {"chair": 1} | Counter(back))
    for why, items, back in BAD_PLACES
    for at in ("house", "wide")
]


def _unpack(folder: Path, name: str) -> dict[str, str]:
    """얼린 앞 판을 임시 폴더에 풀고 모듈마다 주소를 낸다."""
    files = _read(name)["files"]
    (folder / "rules").mkdir(parents=True)
    (folder / "package.json").write_text('{"type":"module"}\n', encoding="utf-8")
    for path, source in files.items():
        (folder / path).write_text(source, encoding="utf-8", newline="\n")
    names = {"base": "base.js"} | {
        key: f"rules/{key}.js" for key in ("farm", "house", "save", "stages")
    }
    return {key: (folder / path).as_uri() for key, path in names.items()}


@pytest.fixture(scope="module")
def ran(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    """node 한 번으로 모든 벡터를 지금 규칙과 얼린 앞 판에 돌린 값."""
    folder = tmp_path_factory.mktemp("village_old")
    live = {"base": GAME_DIR / "base.js", "palette": GAME_DIR / "palette.js"} | {
        name: RULES / f"{name}.js" for name in ("farm", "house", "pose", "save", "stages", "wide")
    }
    grids = [list(range(stage["cells"])) for stage in WIDE["stages"]]
    saves = _read("village_save.json")
    epoch_ms, day_ms = 1767225600000, 5 * 60 * 1000
    stdin = {
        "live": {name: path.as_uri() for name, path in live.items()},
        "p1": _unpack(folder / "p1", "village_rules_p1.json"),
        "p2": _unpack(folder / "p2", "village_rules_p2.json"),
        "vectors": WIDE,
        "games": GAMES,
        "join_game": JOIN_GAME,
        "grids": grids,
        "widen": WIDEN,
        "kinds": KINDS,
        "solid": SOLID,
        "crowd": [_crowd(z) for z in range(3)],
        "save": {
            "day": (saves["clock"] - epoch_ms) // day_ms,
            "cases": [case["raw"] for case in saves["fix_save"]],
        },
        "fix_wide": _expand_cases(WIDE["fix_wide"]),
        "raw_wide": RAW_WIDE,
        "saved": [raw for _, raw, _ in SAVED] + [raw for _, raw, _ in BROKEN_ITEMS] + NO_FARM,
        "cut": [raw for _, raw, _ in SAVED[:UNSPLIT]],
        "odd_farms": [farm for farm, _ in ODD_FARMS],
        "join_house": JOIN_HOUSE,
        "full": [_full_game(z) for z in range(3)],
        "read_farm": READ_FARM,
    }
    got = run_js_json(_RUNNER, what="village wide", stdin=json.dumps(stdin, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


def _expand_cases(cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: _expand(value) for key, value in case.items()} for case in cases]


# ---- 앞 판 사본 · 단계 0 -------------------------------------------------------


def test_the_frozen_copies_are_the_earlier_games(ran: dict[str, Any]) -> None:
    """사본은 앞 판 그대로여야 한다 — 모르는 번호를 통째로 버리고, 넓힌 밭을 그대로 늘려 주면 첫
    밭으로 되돌리며 단계 0 방 밖 가구를 창고로 보낸다(그래서 나눠 둔다)."""
    for name, extra in (
        ("village_rules_p1.json", set()),
        ("village_rules_p2.json", {"rules/dm.js", "rules/econ.js"}),
    ):
        frozen = _read(name)
        base = {"base.js", "palette.js"} | {
            f"rules/{key}.js" for key in ("farm", "house", "look", "save", "stages")
        }
        assert set(frozen["files"]) == base | extra and len(frozen["commit"]) == 40
    assert [old for old, _ in ran["old_code"]] == [None, None, None]
    assert [now for _, now in ran["old_code"]] == [{"w": 0, "f": 0, "items": []}] * 3
    for name in ("넓힌 1단계", "넓힌 2단계"):
        game, front = GAMES[name], _front_and_rest(name)[0]
        for opened in ran["games"][name]["whole"]:
            assert opened["farm"]["t"] != _split(game["farm"]["t"], game["farm"]["z"])[0]
            assert sorted(opened["house"]["items"]) == sorted(front)


def test_stage_zero_is_the_earlier_game_cell_by_cell(ran: dict[str, Any]) -> None:
    """단계 0 의 장면 · 밭 · 방 · 문 앞 · 한도 · 놓기 판정 · 부딪힘 칸과 앞 12 가구(id · 크기 ·
    값 · 층 · 빛 · 자리 · 차례) · 벽지 · 바닥 넷은 얼린 앞 판과 같다."""
    got = ran["stage0"]
    assert got["tables"] == [True] * 5
    assert got["furniture"] == [True, True] and got["papers"] == [True, True]
    assert got["place"] == [] and got["solid"] and got["farm"]


def test_each_stage_has_its_own_room(ran: dict[str, Any]) -> None:
    """단계마다 놓기 판정(방 안 · 벽 줄 · 문 앞) · 든 가구가 놓일 칸(방바닥을 누르면 몸이 방 안으로
    밀림) · 문 앞 칸 · 한도 · 부딪힘 칸 번호(장면 폭)."""
    for z, got in enumerate(ran["stages"]):
        want = WIDE["stages"][z]
        stage, field = STAGES["HOUSE_STAGES"][z], STAGES["FARM_STAGES"][z]["field"]
        assert got["max"] == want["max"] == stage["max"] == got["kept"]
        assert got["door"] == want["door_front"] and got["field"] == field
        assert field["w"] * field["h"] == want["cells"] == want["rest"] + OLD_W * OLD_H
        for name, cells in zip(KINDS, got["place"], strict=True):
            grid = [(x, y) for y in range(-1, stage["h"] + 1) for x in range(-1, stage["w"] + 1)]
            assert cells == [[x, y] for x, y in grid if _stands(name, x, y, z)], (z, name)
        for name, cells in zip(KINDS, got["hold"], strict=True):
            grid = [(x, y) for y in range(stage["h"]) for x in range(stage["w"])]
            assert cells == [_held(name, x, y, stage["room"]) for x, y in grid], (z, name)
        solid = {
            y * stage["w"] + x
            for row in SOLID
            if FURNITURE[row[0]][3] == "solid"
            for x, y in _covers(row)
        }
        assert set(got["solid"]) == solid


def test_the_tables_are_pinned(ran: dict[str, Any]) -> None:
    """가구 · 벽지 · 바닥 표 — 번호가 곧 부호다. 차례 · id · 크기 · 층 · 갈래 · 가까운 옛 번호."""
    tables = ran["tables"]
    rows = [[f["id"], f["w"], f["h"], f["layer"], f["kind"]] for f in tables["furniture"]]
    assert rows == WIDE["tables"]["furniture"]
    assert [f["i"] for f in tables["furniture"]] == list(range(len(rows)))
    assert tables["by"] == len(rows)
    assert tables["walls"] == WIDE["tables"]["walls"]
    assert tables["floors"] == WIDE["tables"]["floors"]
    assert WALL_OLD[:4] == FLOOR_OLD[:4] == [0, 1, 2, 3]
    assert set(WALL_OLD + FLOOR_OLD) <= {0, 1, 2, 3}
    assert set(tables["colors"]) <= set(tables["known"])
    assert len(tables["walls"]) == len(tables["floors"]) == 8


def test_the_new_furniture_fits_the_house(ran: dict[str, Any]) -> None:
    """새 가구 스물넷 — 갈래마다 넷씩, 단계 0 방에도 서고 벽 물건은 한 줄이다. 값은 100 ~ 1,500 이고
    벽난로 · 큰 장식장이 가장 비싸다. 스탠드와 합쳐 빛이 여덟, 앉는 것이 둘 는다. id 는 앞 판이
    창고에 지켜 주는 꼴이고, 농장 물건 · 저장 벡터가 모르는 가구로 쓰는 것과 겹치지 않는다."""
    furniture = ran["tables"]["furniture"]
    new = furniture[12:]
    assert len(new) == 24 and len(furniture) <= len(B64)
    assert Counter(f["kind"] for f in new) == dict.fromkeys(_KINDS, 4)
    assert {f["kind"] for f in furniture} == set(_KINDS)
    ids = [f["id"] for f in furniture]
    assert len(set(ids)) == len(ids) and len({f["n"] for f in furniture}) == len(ids)
    assert all(re.fullmatch(r"[a-z][a-z0-9_]{0,31}", name) for name in ids)
    assert not set(ids) & (_FARM_THINGS | _UNKNOWN_IN_SAVES)
    prices = sorted(new, key=lambda f: -f["price"])
    assert all(100 <= f["price"] <= 1500 for f in new)
    assert [f["id"] for f in prices[:2]] == ["fireplace", "cabinet"]
    assert len([f for f in furniture if f["light"]]) == 8
    for f in new:
        assert (
            f["layer"] in ("solid", "floor", "wall") and isinstance(f["up"], int) and f["up"] >= 0
        )
        assert f["h"] == 1 or f["layer"] != "wall"
        assert any(_stands(f["id"], x, y, 0) for y in range(9) for x in range(12)), f["id"]
    seats = {f["id"]: f["seat"] for f in new if f["seat"]}
    assert seats == {"armchair": [[0, 0, 0]], "dining_chair": [[0, 0, 0]]}
    assert ran["new_seats"] == [[2, 3, 0], [4, 5, 0]]


# 고르는 갈래 여섯
_KINDS = ("bed", "living", "kitchen", "wall", "floor", "light")
# 창고 한 곳을 함께 쓰는 농장 물건 · 저장 벡터가 모르는 가구로 쓰는 id
_FARM_THINGS = set(
    "scarecrow birdhouse lantern haybale planter woodpile garden_chair parasol well swing"
    " windmill signpost".split()
)
_UNKNOWN_IN_SAVES = {"piano", "fern", "vase", "desk", "stove", "oven"}


# ---- 나누기 · 붙이기 ------------------------------------------------------------


def test_the_field_splits_and_joins(ran: dict[str, Any]) -> None:
    """나머지는 줄 차례로 옛 12×7 밖의 칸이다. 나머지 칸 수가 다르면 그 몫만 빈 땅이고, 넓히면
    심은 것이 제 칸에 남는다."""
    for z, got in enumerate(ran["field"]):
        first, second = _parts(z)
        assert (got["old"], got["rest"]) == (first, second) and got["back"]
        assert got["none"] == _joined(first, [0] * len(second), z)
        if second:
            assert got["short"] == got["none"]
    for (a, b), got in zip(WIDEN, ran["widen"], strict=True):
        small, big = (STAGES["FARM_STAGES"][z]["field"] for z in (a, b))
        want = [
            y * small["w"] + x if x < small["w"] and y < small["h"] else 0
            for y in range(big["h"])
            for x in range(big["w"])
        ]
        assert got == want, (a, b)


@pytest.mark.parametrize("name", list(GAMES))
def test_a_game_splits_into_what_the_earlier_game_knows(ran: dict[str, Any], name: str) -> None:
    """나눈 판 — 옛 자리에는 밭 84칸 · 가까운 옛 벽지 · 단계 0 방에 서는 옛 가구, 나머지는 wide.
    다시 붙이면 같은 판이고(가구 차례만 옛 자리 먼저), 나눌 것이 없으면 받은 물건 그대로다."""
    g, game, got = WIDE["games"][name], GAMES[name], ran["games"][name]
    front, rest = _front_and_rest(name)
    assert front == [g["items"][i] for i in g["front"]]
    assert rest == [g["items"][i] for i in g["rest"] or []]
    old, more = _split(game["farm"]["t"], g["farm_z"])
    wide: dict[str, Any] = {}
    if g["farm_z"]:
        wide["farm"] = {"day": DAY, "t": more}
    if g["rest"] is not None:
        wide["house"] = {"w": g["w"], "f": g["f"], "items": _dicts(rest)}
    house = {"w": WALL_OLD[g["w"]], "f": FLOOR_OLD[g["f"]], "items": _dicts(front)}
    if g["rest"] is None:
        house["items"] = game["house"]["items"]
    want = game | {"farm": game["farm"] | {"t": old}, "house": game["house"] | house}
    assert got["split"] == (want | {"wide": wide} if wide else game)
    assert got["same"] is (not wide)
    assert got["untouched"] and got["again"] and got["twice"] and got["resplit"] and got["stable"]
    assert got["fixed"]
    assert got["joined"] == game | {"house": game["house"] | {"items": _dicts(front + rest)}}
    assert got["bytes"] <= got["max"]


def _dicts(items: list[Row]) -> list[dict[str, Any]]:
    return [{"t": t, "x": x, "y": y, "r": r} for t, x, y, r in items]


def test_an_unwidened_save_does_not_change_a_byte(ran: dict[str, Any]) -> None:
    """지금 사람의 저장(단계 0 · 옛 벽지 · 옛 가구)은 붙이고 나눠도 글이 한 글자도 안 바뀐다.
    밭 · 집이 없는 물건은 그대로 돌려준다."""
    assert len([ok for ok in ran["bytes"] if ok is not None]) >= 8
    assert all(ok is not False for ok in ran["bytes"])
    assert ran["odd"] == [[True, True]] * 4


def test_the_room_limit_drops_the_rest_first(ran: dict[str, Any]) -> None:
    """앞 판이 옛 자리를 채우고 와 한도를 넘으면 나머지 가구의 뒤엣것부터 창고로 간다."""
    for case, got in zip(JOIN_HOUSE, ran["join_house"], strict=True):
        kept, dropped = _settle(case["old"]["items"] + case["rest"]["items"], case["z"])
        assert got["got"]["items"] == kept and got["dropped"] == dropped
        assert len(kept) == 80 and dropped == case["rest"]["items"][20:]


# ---- 앞 판 왕복 · 날 --------------------------------------------------------------


def _bag(items: list[Row], inv: dict[str, int]) -> Counter[str]:
    return Counter(inv) + Counter(row[0] for row in items)


@pytest.mark.parametrize("tag", ["p1", "p2"])
@pytest.mark.parametrize("name", list(GAMES))
@pytest.mark.parametrize("case", WIDE["rounds"], ids=lambda c: c["why"])
def test_a_round_trip_through_the_earlier_game(
    ran: dict[str, Any], tag: str, name: str, case: dict[str, Any]
) -> None:
    """나눈 판을 얼린 앞 판이 열고 손대고 쓴 뒤 다시 붙인다 — 밭은 두 몫이 저마다 지나야 할 날만큼
    자라고, 벽지 · 바닥 · 가구 · 창고는 앞 판에서 바꾼 것만 바뀐다. 가구 수는 그대로다."""
    game, got = GAMES[name], ran["rounds"][" | ".join([tag, name, case["why"]])]
    g = WIDE["games"][name]
    front, rest = _front_and_rest(name)
    item = case.get("item")
    placed, dropped = _settle(front + ([item] if item else []) + rest, g["house_z"])
    inv = Counter(game["inv"]) - Counter([item[0]] if item else [])
    inv += Counter(row[0] for row in dropped)
    papers = {"wall": g["w"], "floor": g["f"]}
    near = {"wall": WALL_OLD[g["w"]], "floor": FLOOR_OLD[g["f"]]}
    # 앞 판에서 마침 가까운 옛 번호로 바꾼 것은 가리지 못해 새 벽지 · 바닥이 그대로 보인다(한계)
    if case["act"] in papers and case["to"] != near[case["act"]]:
        papers[case["act"]] = case["to"]
    for way in ("raw", "fixed"):
        save = got[way]
        assert save["farm"]["t"] == _joined(got["old"], got["rest"], g["farm_z"]), way
        assert save["farm"]["day"] == DAY + case["back"], way
        assert save["farm"]["z"] == g["farm_z"] and save["house"]["z"] == g["house_z"]
        assert save["house"]["items"] == placed, way
        assert (save["house"]["w"], save["house"]["f"]) == (papers["wall"], papers["floor"]), way
        kept = ("win", "gs", "att", "zz")
        assert "wide" not in save and [save[key] for key in kept] == [game[key] for key in kept]
        assert save["inv"] == dict(inv), way
        assert _bag(save["house"]["items"], save["inv"]) == _bag(g["items"], game["inv"]), way
    assert got["kept"], "받은 판을 고침"


def test_the_two_halves_catch_up_to_one_day(ran: dict[str, Any]) -> None:
    """두 몫의 날이 다르면 이른 쪽만 늦은 쪽의 날까지 자란다 — 오늘까지의 하루 넘김과 더해
    이레를 안 넘고, 앞날은 오늘로 친다."""
    z = WIDE["games"][JOIN_GAME]["farm_z"]
    bad = [
        case["why"]
        for case, got in zip(WIDE["join_days"], ran["join_days"], strict=True)
        if got["top"] != case["top"] or got["t"] != _joined(got["old"], got["rest"], z)
    ]
    assert not bad


# ---- 저장 칸 다시 맞추기 ------------------------------------------------------------


def test_fix_wide_mends_one_thing_at_a_time(ran: dict[str, Any]) -> None:
    """저장된 wide — 틀린 것은 그것만 되돌리고 wide 바로 아래의 모르는 칸은 지킨다(farm · house
    안의 모르는 칸은 남지 않는다). 두 번 맞춰도 같다."""
    bad = []
    for case, got in zip(_expand_cases(WIDE["fix_wide"]), ran["fix_wide"], strict=True):
        if got["got"] != case["want"] or got["back"] != case["back"] or not got["again"]:
            bad.append(f"{case['why']}: 기대 {case['want']!r} · 실제 {got!r}")
    assert not bad, "\n".join(bad)


def test_a_field_saved_whole_or_with_a_broken_stage_is_kept(ran: dict[str, Any]) -> None:
    """나누지 않고 적힌 넓힌 밭도 심은 것이 모두 남고, 단계 값만 깨졌으면 칸 수가 말하는 단계로
    연다. 맞는 단계는 칸 수가 달라도 그 단계다. 다시 맞춘 글의 밭은 늘 84칸이다."""
    bad = []
    for (why, raw, (z, tiles)), got in zip(SAVED, ran["saved"], strict=False):
        if (got["farm"]["z"], got["farm"]["t"], got["farm"]["day"]) != (z, tiles, DAY - 2):
            bad.append(f"{why}: 단계 {got['farm']['z']} · 칸 {len(got['farm']['t'])}")
        assert got.get("wide") == ({"zz": 1} if "wide" in raw else None), why
        assert got["n"] == OLD_W * OLD_H and got["again"] and got["kept"], why
    assert not bad, "\n".join(bad)


def test_a_lost_old_field_keeps_the_rest(ran: dict[str, Any]) -> None:
    """밭 칸이 통째로 깨지면 옛 84칸만 첫 밭이고, 넓힌 단계와 나머지 칸은 남는다."""
    cases = _read("village_save.json")["fix_save"]
    first = next(case["want"]["farm"]["t"] for case in cases if case["raw"]["farm"]["t"] == [])
    rows = ran["saved"][-len(NO_FARM) :]
    assert [got["farm"]["t"] for got in rows] == [_joined(first, [1] * 60, 2)] * len(NO_FARM)
    assert [got["farm"]["z"] for got in rows] == [2] * len(NO_FARM)


def test_a_save_never_carries_a_wide_field_in_the_old_place(ran: dict[str, Any]) -> None:
    """쓸 때도 — 단계와 칸 수가 어긋난 밭이라도 옛 자리에는 84칸만 적고 심은 것이 남는다."""
    for (why, _, (z, tiles)), got in zip(SAVED[:UNSPLIT], ran["cut"], strict=True):
        assert got["n"] == OLD_W * OLD_H and got["kept"], why
        assert (got["farm"]["z"], got["farm"]["t"]) == (z, tiles), why


def test_an_odd_field_never_stops_the_save(ran: dict[str, Any]) -> None:
    """쓰려는 판의 밭 칸이나 단계가 온전하지 않아도 나누기는 던지지 않는다 — 던지면 그 저장이
    통째로 안 써진다."""
    assert ran["odd_farms"] == [want for _, want in ODD_FARMS]


def test_furniture_with_a_broken_place_goes_back(ran: dict[str, Any]) -> None:
    """자리나 방향이 깨진 가구는 사라지지 않고 창고로 간다 — 옛 자리도 나머지 자리도. 이름이 글이
    아닌 것은 버리고, 그것 때문에 저장이 안 열리지는 않는다."""
    rows = ran["saved"][len(SAVED) : len(SAVED) + len(BROKEN_ITEMS)]
    for (why, _, inv), got in zip(BROKEN_ITEMS, rows, strict=True):
        assert "threw" not in got and got["inv"] == inv, (why, got)
        assert got["house"]["items"] == [["table", 4, 5, 0]], why
        assert got["again"] and got["kept"], why


def test_a_broken_wide_still_opens(ran: dict[str, Any]) -> None:
    """wide 가 깨진 판도 열린다 — 나머지 칸은 빈 땅, 집은 옛 자리만. 모르는 칸은 남고,
    다시 나눌 때도 함께 실린다."""
    front, _ = _front_and_rest(JOIN_GAME)
    for raw, got in zip(RAW_WIDE, ran["raw_wide"], strict=True):
        assert got["n"] == 144 and got["house"]["items"] == front, raw
        assert got["inv"] == GAMES[JOIN_GAME]["inv"]
        later = ["zz"] if isinstance(raw, dict) and "zz" in raw else []
        assert got["wide"] == ({"zz": 1} if later else None)
        assert got["split"] == ["farm", *later]


# ---- 이웃에게 보내는 칸 --------------------------------------------------------------


@pytest.mark.parametrize("name", list(GAMES))
def test_the_sent_codes_are_read_by_both_games(ran: dict[str, Any], name: str) -> None:
    """보낸 `fa` · `ho` 는 앞 판의 풀이가 읽고 가구는 부분집합으로 보인다. 이 판은 새 칸까지 붙여
    온전한 밭 · 집을 본다. 단계 0 에 나눌 것이 없으면 새 칸이 하나도 없다."""
    g, game, got = WIDE["games"][name], GAMES[name], ran["games"][name]
    front, rest = _front_and_rest(name)
    old, more = _split(game["farm"]["t"], g["farm_z"])
    w, f = WALL_OLD[g["w"]], FLOOR_OLD[g["f"]]
    want: dict[str, Any] = {"fa": _farm_code(old), "ho": _code(w, f, front)}
    if g["farm_z"]:
        want |= {"fz": g["farm_z"], "fx": _farm_code(more)}
    if g["house_z"]:
        want["hz"] = g["house_z"]
    if g["rest"] is not None:
        want["hx"] = _code(g["w"], g["f"], rest)
    assert got["send"] == want
    assert len(want["fa"]) == 168 and len(want.get("fx", "")) in (0, 56, 120)
    for seen in got["seen"]:
        assert seen["farm"] == old
        assert seen["house"] == {"w": w, "f": f, "items": front}
    assert got["read"]["farm"] == {"z": g["farm_z"], "t": game["farm"]["t"]}
    assert got["read"]["house"] == {
        "z": g["house_z"], "w": g["w"], "f": g["f"], "items": front + rest,
    }  # fmt: skip


def test_a_full_farm_and_house_fit_their_share(ran: dict[str, Any]) -> None:
    """단계마다 가장 큰 밭 · 집 — 앞 판의 풀이가 읽고, 집 몫은 460B · 밭 부호는 288자 안이며
    (이웃 칸 예산 표의 몫), 저장은 64KB 상한의 반도 안 된다."""
    for z, got in enumerate(ran["full"]):
        game = _full_game(z)
        rows = [[it["t"], it["x"], it["y"], it["r"]] for it in game["house"]["items"]]
        front, _ = _settle([row for row in rows if NUMBER[row[0]] < 12], 0)
        assert len(rows) == WIDE["stages"][z]["max"] and len(front) < len(rows)
        for seen in got["seen"]:
            assert seen["farm"] == _split(game["farm"]["t"], z)[0]
            assert seen["house"] == {"w": 3, "f": 3, "items": front}
        assert got["read"]["farm"] == {"z": z, "t": game["farm"]["t"]}
        read = got["read"]["house"]
        assert (read["z"], read["w"], read["f"]) == (z, 7, 7)
        assert sorted(read["items"]) == sorted(rows)
        assert len(got["home"]["ho"] + got["home"]["hx"]) == 4 + 4 * len(rows)
        assert len(json.dumps(got["home"], separators=(",", ":"))) - 1 <= 460
        assert len(got["farm"]["fa"] + got["farm"].get("fx", "")) <= 288
        assert got["bytes"] < 65536 / 2


def test_a_wrong_new_code_only_loses_itself(ran: dict[str, Any]) -> None:
    """받은 새 칸이 틀리면 그 칸만 없던 것으로 — 옛 칸이 틀리면 통째로 없다(지금과 같음)."""
    bad = [
        f"{case['why']}: 기대 {case['want']!r} · 실제 {got!r}"
        for case, got in zip(WIDE["read_house"], ran["read_house"], strict=True)
        if got != case["want"]
    ]
    assert not bad, "\n".join(bad)
    old, seed, none = [48] * 84, [53] * 28, [0] * 28
    plain = {"z": 0, "t": old}
    assert ran["read_farm"] == [
        plain,
        {"z": 1, "t": _joined(old, seed, 1)},
        *[{"z": 1, "t": _joined(old, none, 1)}] * 3,
        plain,
        plain,
        plain,
        None,
        None,
    ]
