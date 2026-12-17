# Purpose: 텃밭마을 순수 규칙(밭 · 집 · 자라기 · 저장 · 장면 단계 · 사람 상자)과 presence 최악 표본.

"""게임 문서의 순수 규칙(`frontend/village/rules/*.js` — DOM · 캔버스 · 다리 0)을 node 에서
ES 모듈로 들여 벡터와 견준다.

벡터는 `tests/fixtures/community/*.json` 한 곳에 둔다 — 허브(파이썬)도 같은 파일을 읽을 수 있게 꼴은
글 · 수 · 목록 · 사전뿐이다. 값은 지금 코드로 돌려 얻은 것이라 동작이 바뀌면 여기서 빨강이 된다
(고친 동작이 맞으면 벡터를 다시 짓는다). 손으로 셀 수 있는 닻 — 빈 밭 부호는 `A` 168자, 밭 부호는
84칸 × 2 = 168자, 가구 60개 집 부호는 2 + 60 × 4 = 242자 — 은 따로 본다.

- **밭**(`village_farm.json`): 칸 비트 · 밭 부호 · 받은 부호 거름 · 하루 자라기.
- **집**(`village_house.json`): 집 부호 · 받은 부호 거름(꼴이 틀리면 통째로, 모르는 벽지 · 바닥 ·
  가구 번호와 규칙에 안 맞는 가구는 그것만) · 놓기 판정 · 다시 맞추기 · 칸의 가구 · 누른 점의
  가구(보이는 몸 먼저) · 든 가구가 놓일 칸(집은 점 그대로) · 부딪힘 칸.
- **저장**(`village_save.json`): 저장 v2 한 열쇠 — 처음 열 때 고를 판(`openSave` — v2 가
  읽히면 v2 만, 없거나 못 읽으면 v1 을 읽어 옮김) · v1 합성 표본 열 개 옮김 · 옛 판 탭이 v1 에
  써도 v2 그대로 · `fixSave` 가 싣는 칸(3-6 칸 목록 — 뒤 단계 칸은 꼴이 맞으면 그대로 · 틀리면
  기본값, 막은 아이디는 하나씩 거름, v2 의 모르는 맨 위 칸은 그대로, gen 은 싣지 않음) ·
  64KB 상한(UTF-16 글자 × 2) · gen 읽기 · 다음 gen · 쓰기 · 불러오기 판정(밀린 창 ·
  다른 창이 쓴 더 새 판) · gen 없는
  판을 읽은 뒤 같은 열쇠 창 둘의 차례. 게임이 v1 열쇠를 읽기만 하는지는 글로 본다(열쇠 글 ·
  이름이 `rules/save.js` 의 `openSave` 밖에 없음). 창 둘 · storage 사건 · 다리 status 를
  실제로 도는 몫은 저장소 밖 하네스(`save_race.py` · `save_migrate.py`)다.
- **저장의 새 칸 셋**(`PARTS` — 넓힌 몫 `wide` · 가축 `herd` · 반려동물 `pet`): 있을 때만 싣고 제
  규칙(`rules/wide · herd · pet.js`)으로 다시 맞춘다. 꼴이 깨졌으면 그 칸만 없고, v1 에서는 읽지
  않으며, 두 번 맞춰도 같다. 새 가구는 창고에 남고, 나눈 판은 `fixSave` 를 몇 번 지나도 같은 밭 ·
  집으로 붙는다. 칸마다의 규칙 벡터는 제 시험(`test_village_wide · herd · pet.py`)에 있다.
- **장면 단계 표**(`village_stages.json`): 마을 크기 · 놀이 마당 첫 줄과 농장 · 집 단계마다
  장면 크기 · 밭 · 방 · 문 · 가구 한도 · 출구 · 도착 칸(`rules/stages.js` — 농장 · 집은 단계 0 ·
  1 · 2). 표를 못박고,
  밭 · 집 규칙이 표에서 읽은 값(밭 자리 · 가구 한도 · 문 앞 칸)과 표 안 자리가 장면 안에
  맞물리는지(울타리 · 벽 · 문 · 출구 옆 도착 칸)를 본다. 표의 장면 크기는 `dims` 와 같아야
  한다 — 저장소 밖 하네스의 장면 크기 파일이 같은 꼴이고, 하네스가 그 파일과 이 표를 견준다.
- **표끼리 맞물림**: 가축 우리와 먹이통이 농장 단계마다 장면 안 · 밭 울타리 밖에 서고 농장 꾸밈
  시험이 손으로 그린 우리 지도와 같은지, 창고(`inv`)를 함께 쓰는 가구 · 농장 물건과 산 것
  목록(`own`)을 함께 쓰는 차림 · 반려 옷의 id 가 안 겹치는지.
- **사람 상자**(`village_person.json`): 사람 그림 칸(24×36 · 발 점 12, 34)이 옛 칸(18×29 · 발 점
  9, 27)을 왼 3 · 위 7 여백으로 품는지와 `personBox` — 머리 모양 · 자세(서기 · 바닥 앉음 · 자리
  앉음)마다 그림의 불투명 상자 · 틀린 모습은 기본 모습 상자. 그림과 상자가 실제로 맞는지는 저장소
  밖 하네스(`people_px.py` — 모든 모습 × 방향 × 걸음, `people_sit.py` — 모든 모습 × 앉은 자세 ×
  방향)가 본다. 얹을 자리(`FIT` — 머리 · 목 · 몸 상자)는 자세 · 방향마다의 칸 좌표와, 턱 줄 · 옷깃
  줄이 목으로 이어지고 오른쪽이 왼쪽을 뒤집은 자리인지를 본다.
- **presence 예산**(`presence_budget.json`): 게임 셈(`net.js` 의 `presBytes` — ASCII 밖 UTF-16
  단위를 6바이트로 침)이 허브 셈(UTF-8 바이트)보다 작지 않은지와 최악 표본 둘. 둘 다 가장 넓은
  단계의 가득 찬 판(`FULL` — 밭 · 꾸밈 · 가축 · 집 · 차림 · 반려동물)을 게임의 부호 함수로 실은
  것이다. `reach` 는 화면으로 닿는 가장 큰 꼴이라 말을 하나도 덜지 않고 게임 몫(`budget.game` =
  칸 묶음마다의 몫 `SHARES` 의 합) 안이어야 한다. 게임 몫은 허브 한도 4096 에서 허브가 찍을 몫과
  여유를 뺀 것이다. `cap` 은 게임 자체 상한(장면 열쇠 66자 · 글 다듬기 80 코드 포인트 · 안전
  정수)만 남긴 꼴이라 한도를 넘고, 게임이 오래된 말부터 덜어 낸 뒤 허브 한도 안이어야 한다(꾸밈 ·
  동물은 덜지 않는다). 이름은 presence 에 없다(허브가 확인한 아이디를 따로 찍는다).
- **가장 큰 저장**: 같은 판에 창고 · 막은 사람까지 가득 채워도 게임 상한과 서버가 받는 본문 상한
  안이다.

`presBytes` 와 말을 덜어 내는 줄은 통로(`net.js`)가 다리 · 그리기를 들여 node 에서 모듈째 들일 수
없으므로 그 줄만 떼어 돌린다.
"""

from __future__ import annotations

import json
import re
import string
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api.community_rules import MAX_PRESENCE_BYTES, presence_bytes
from capa_simulation.api.community_store import MAX_SAVE_BODY

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GAME_DIR = PROJECT_ROOT / "frontend" / "village"
RULES = GAME_DIR / "rules"
NET = GAME_DIR / "net.js"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community"
# 통로에서 떼어 쓰는 두 줄 — 바이트 셈 · 한도를 넘으면 오래된 말부터 덜어 내기
_PRES_BYTES = re.compile(r"^function presBytes\(p\) \{.*\}$", re.MULTILINE)
_LESS_SAID = re.compile(r"^ *(while \(p\.sy && presBytes\(p\) > PRES_MAX\) \{.*\})$", re.MULTILINE)
# 순수 규칙이 들여도 되는 곳 — 바탕 · 팔레트 · 다른 규칙(잎끼리)뿐
_LEAF_SOURCE = re.compile(r"^(?:\.\./base\.js|\.\./palette\.js|\./[a-z]+\.js)$")
# 모듈을 들이는 자리 — `… from '<곳>'`(import · 다시 내보내기 export, 여러 줄이어도) ·
# `import '<곳>'` · 늦게 들이기 `import(`(곳과 상관없이 규칙에는 두지 않는다). 따옴표는 둘 다
_MODULE_SOURCE = re.compile(
    r"""\bfrom\s*(?P<q1>['"])(?P<a>[^'"]*)(?P=q1)"""
    r"""|\bimport\s*(?P<q2>['"])(?P<b>[^'"]*)(?P=q2)"""
    r"""|\bimport\s*\("""
)

_RUNNER = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
let PRES_MAX;
__PRES_BYTES__
function lessSaid(p) { __LESS_SAID__ return p; }
async function main() {
  for (const url of input.every) await import(url);
  const farm = await import(input.urls.farm);
  const house = await import(input.urls.house);
  const look = await import(input.urls.look);
  const text = await import(input.urls.text);
  const save = await import(input.urls.save);
  const stages = await import(input.urls.stages);
  const wide = await import(input.urls.wide);
  const decor = await import(input.urls.decor);
  const herd = await import(input.urls.herd);
  const pet = await import(input.urls.pet);
  ({ PRES_MAX } = await import(input.urls.base));
  const F = input.farm, H = input.house, P = input.budget, SV = input.save, PE = input.person;
  // 저장 벡터는 시계를 못박고 돈다 — fixSave · 기본 밭이 오늘(dayNow)을 읽는다
  const realNow = Date.now;
  Date.now = () => SV.clock;
  const opened = (store) => {
    const reads = [];
    const get = (k) => {
      reads.push(k);
      return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null;
    };
    const o = save.openSave(get, SV.key);
    return { from: o.from, gen: o.gen, save: o.save, reads };
  };
  const v2Key = save.SAVE_PREFIX + SV.key, v1Key = save.OLD_PREFIX + SV.key;
  const saved = {
    save_limits: {
      SAVE_PREFIX: save.SAVE_PREFIX, OLD_PREFIX: save.OLD_PREFIX,
      SAVE_MAX: save.SAVE_MAX, SAVE_REV: save.SAVE_REV,
    },
    gen_of: SV.gen_of.map((c) => save.genOf(c.raw)),
    next_gen: SV.next_gen.map((c) => save.nextGen(c.gen, c.now)),
    save_step: SV.save_step.map((c) => save.saveStep(c.moved, c.stored, c.mine)),
    pull_step: SV.pull_step.map((c) => save.pullStep(c.moved, c.dirty, c.stored, c.mine)),
    order: SV.order.map((c) => save.saveStep(false, save.nextGen(0, c.now), c.stale)),
    fix_save: SV.fix_save.map((c) => save.fixSave(c.raw)),
    // v1 만 있는 저장소에서 처음 열고 → 그 판을 v2 에 한 번 써서 → 다시 연다
    migrate: SV.migrate.map((c) => {
      const store = { [v1Key]: JSON.stringify(c.v1) };
      const first = opened(store);
      const text = save.saveText(first.save, save.nextGen(first.gen, SV.old_tab.now));
      store[v2Key] = text;
      const again = opened(store);
      return {
        first, written: text === null ? null : JSON.parse(text),
        again: {
          from: again.from, gen: again.gen, reads: again.reads,
          same: JSON.stringify(again.save) === JSON.stringify(first.save),
        },
        v1_kept: store[v1Key] === JSON.stringify(c.v1),
      };
    }),
    open: SV.open.map((c) => {
      const store = {};
      if (c.v2 !== null) store[v2Key] = c.v2;
      if (c.v1 !== null) store[v1Key] = c.v1;
      return opened(store);
    }),
    old_tab: (() => {
      const O = SV.old_tab, store = { [v1Key]: O.v1 };
      const first = opened(store);
      store[v2Key] = save.saveText(first.save, save.nextGen(first.gen, O.now));
      store[v1Key] = O.old;
      const again = opened(store);
      return {
        first: first.from, again: again.from, coins: again.save.coins, look: again.save.look,
        gen: again.gen, reads: again.reads,
      };
    })(),
    // 새 칸 셋 — 받은 판을 고치지 않고, 두 번 맞춰도 같다
    parts: input.parts.map((raw) => {
      const before = JSON.stringify(raw), got = save.fixSave(raw);
      const again = save.fixSave(JSON.parse(JSON.stringify(got)));
      return {
        got, kept: JSON.stringify(raw) === before,
        again: JSON.stringify(again) === JSON.stringify(got),
      };
    }),
    // 한 밭 · 한 집으로 쥔 판 → 나눠 쓴 판 → fixSave 한 번 · 두 번 → 다시 붙인 판
    joined: input.joined.map((game) => {
      const turn = (s) => save.fixSave(JSON.parse(JSON.stringify(s)));
      const split = wide.splitSave(game), one = turn(split), two = turn(one);
      return { split, one, two, back: wide.joinSave(two, input.today) };
    }),
    save_text: SV.save_text.map((c) => {
      const t = save.saveText({ v: 2, zz: c.ch.repeat(c.n) }, 1);
      return t === null ? null : t.length;
    }),
  };
  const FULL = input.full, filled = wide.splitSave(FULL);
  const fullText = save.saveText(filled, SV.clock);
  saved.full = {
    split: filled, fixed: save.fixSave(filled),
    bytes: save.saveBytes(fullText), utf8: Buffer.byteLength(fullText),
  };
  Date.now = realNow;
  const tiles = (cells) => {
    const t = new Array(farm.FN).fill(0);
    for (const [i, v] of cells) t[i] = v;
    return t;
  };
  const cells = (t) => (t === null ? null : t.flatMap((v, i) => (v ? [[i, v]] : [])));
  const items = (rows) => rows.map(([t, x, y, r]) => ({ t, x, y, r }));
  const rows = (list) => list.map((it) => [it.t, it.x, it.y, it.r]);
  const home = (h) => ({ w: h.w, f: h.f, items: items(h.items) });
  const plain = (h) => (h === null ? null : { w: h.w, f: h.f, items: rows(h.items) });
  const named = (h) => home(typeof h === 'string' ? H.houses[h] : h);
  const omit = (p, keys) =>
    Object.fromEntries(Object.entries(p).filter(([k]) => !keys.includes(k)));
  const cyclic = {};
  cyclic.self = cyclic;
  return {
    stages: {
      table: {
        VILLAGE: stages.VILLAGE, FARM_STAGES: stages.FARM_STAGES,
        FARM_WAYS: stages.FARM_WAYS, HOUSE_STAGES: stages.HOUSE_STAGES,
      },
      derived: { FIELD: farm.FIELD, HOUSE_MAX: house.HOUSE_MAX, DOOR_FRONT: house.DOOR_FRONT },
    },
    pens: stages.FARM_STAGES.map(({ w }) => {
      const P = herd.pens(w), { fence, solid } = herd.penCells(w, { hen: true, big: true });
      return {
        fence, solid: [...solid].map((i) => [i % w, Math.floor(i / w)]), trough: herd.TROUGH,
        doors: [herd.TROUGH, P.hen.gate, P.big.gate], inside: [P.hen.in, P.big.in],
      };
    }),
    caps: [stages.FARM_STAGES, stages.HOUSE_STAGES, herd.HERD_MAX, decor.DECO_MAX]
      .map((list) => list.length),
    ids: [
      [...house.FURN_ALL, ...decor.FDECO].map((f) => f.id), decor.FTILE.map((f) => f.id),
      [...Object.values(look.WEAR).flat(), ...pet.PWEAR].map((r) => r.id).filter((id) => id),
    ],
    limits: {
      FW: farm.FW, FH: farm.FH, FN: farm.FN, days: farm.CROPS.map((c) => c.days), PRES_MAX,
      HOUSE_MAX: house.HOUSE_MAX, walls: house.WALLS.length, floors: house.FLOORS.length,
      furniture: house.FURN.map((f) => [f.id, f.w, f.h, f.layer]),
    },
    tile: F.tile.map((c) => {
      const v = farm.mkTile(c.till, c.wet, c.crop, c.stage);
      return {
        v, till: farm.tTill(v), wet: farm.tWet(v), crop: farm.tCrop(v),
        stage: farm.tStage(v), ripe: farm.ripe(v),
      };
    }),
    farm_encode: F.encode.map((c) => farm.encFarm(tiles(c.cells))),
    farm_decode: F.decode.map((c) => cells(farm.decFarm(c.code))),
    grow: F.grow.map((c) => {
      const t = tiles(c.cells);
      const grown = farm.growDay(t, c.rainy);
      return { grown, cells: cells(t) };
    }),
    house_encode: H.encode.map((c) => house.encHouse(home(c.house))),
    house_decode: H.decode.map((c) => plain(house.decHouse(c.code))),
    place: H.place.map((c) => {
      const h = named(c.house);
      const skip = c.skip === null ? undefined : h.items[c.skip];
      return house.canPlace(h, c.id, c.x, c.y, skip, c.pbox === null ? undefined : c.pbox);
    }),
    settle: H.settle.map((c) => {
      const dropped = [];
      const kept = house.settleItems(items(c.items), (it) => dropped.push(it));
      return { kept: rows(kept), dropped: rows(dropped) };
    }),
    item_at: H.item_at.map((c) => {
      const h = named(c.house);
      const it = house.itemAt(h, c.x, c.y);
      return it === null ? null : h.items.indexOf(it);
    }),
    pick: H.pick.map((c) => {
      const h = { items: items(c.items) };
      const inside = (wx, wy) => ([, x, y, w, d]) => wx >= x && wx < x + w && wy >= y && wy < y + d;
      const drawn = (it, ...at) => c.ink.some((r) => h.items[r[0]] === it && inside(...at)(r));
      const it = house.pickItem(h, ...c.at, drawn, c.table);
      return it === null ? null : h.items.indexOf(it);
    }),
    hold: H.hold.map((c) => house.holdTile(c.id, ...c.at, c.grip || undefined)),
    solid: H.solid.map((c) => [...house.houseSolid(named(c.house))].sort((a, b) => a - b)),
    ...saved,
    person_cell: { ...look.PERSON },
    person_fit: PE.fit.map((c) => look.FIT[c.pose]),
    person_box: PE.box.map((c) => look.personBox(c.lk, c.lx, c.pose)),
    measure: P.measure.map((c) => presBytes(c.value)),
    unmeasurable: presBytes(cyclic),
    // 가득 찬 판에서 게임이 짓는 칸
    codes: (() => {
      const d = decor.readDeco(FULL.farm.deco);
      return {
        lk: FULL.look, ...wide.sendFarm(FULL), ...wide.sendHouse(FULL),
        fk: decor.encTiles(d.tiles), fo: decor.encItems(d.items), hd: herd.encHerd(FULL.herd),
        lx: look.fixWear(FULL.wear, FULL.own), pt: pet.encPet(FULL.pet),
      };
    })(),
    most: {
      farm: farm.fieldOf(2), house: house.houseMax(2), deco: decor.DECO_MAX[2],
      herd: herd.HERD_MAX[2],
    },
    samples: P.samples.map((c) => {
      const p = c.presence, sent = lessSaid({ ...p }), total = presBytes(sent);
      const bytes = { whole: presBytes(p), says: sent.sy ? sent.sy.length : 0, total, base: total };
      for (const [part, keys] of Object.entries(input.parts_of)) {
        bytes[part] = total - presBytes(omit(sent, keys));
        bytes.base -= bytes[part];
      }
      const deco = decor.seenDeco(p.fk, p.fo, p.fz, {
        ...input.land, solid: (x, y) => !x && y !== 10, field: () => false, keep: () => false,
      });
      return {
        bytes, sent,
        read: {
          look: look.validLook(p.lk), farm: wide.readFarm(p),
          house: wide.readHouse(p), old_farm: farm.decFarm(p.fa) !== null,
          old_house: house.decHouse(p.ho).items.length,
          deco: [decor.encTiles(deco.tiles), decor.encItems(deco.items)],
          herd: herd.decHerd(p.hd, p.fz), lx: look.writeLx(look.readLx(p.lx)),
          pet: pet.decPet(p.pt), pa: pet.decPa(p.pa),
        },
        says: p.sy.map((s) => ({
          kept: text.cleanText(s.m, 80).trim() === s.m, units: s.m.length,
        })),
      };
    }),
  };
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


FARM = _read("village_farm.json")
HOUSE = _read("village_house.json")
BUDGET = _read("presence_budget.json")
SAVE = _read("village_save.json")
STAGES = _read("village_stages.json")
PERSON = _read("village_person.json")


# ---- 저장의 새 칸 셋 ----------------------------------------------------------------
DAY_MS, EPOCH_MS = 5 * 60 * 1000, 1767225600000
TODAY = (SAVE["clock"] - EPOCH_MS) // DAY_MS
# 실제 날(한국 0시에 바뀜) — 보상 · 출석의 날
REAL_DAY = (SAVE["clock"] + 9 * 3_600_000) // 86_400_000
Parts = dict[str, Any]
# 저장에 없어야 할 칸
GONE = object()


def _save(**cells: Any) -> Parts:
    """단계 0 의 맞는 판에 칸 몇 개를 바꿔 얹은 것 — 보상 · 전적 · 출석은 이미 맞춰진 빈 판이다."""
    base, fixed = json.loads(json.dumps([SAVE["fix_save"][0][key] for key in ("raw", "want")]))
    empty = {key: fixed[key] for key in ("win", "gs", "att")}
    return {**base, **empty, "inv": {"chair": 1}, **cells}


def _land(z: int, day: int = TODAY - 3) -> Parts:
    """앞 판이 아는 84칸만 든 단계 z 의 밭."""
    return {"z": z, "day": day, "t": [1] * 84, "deco": {"k": "GAB"}}


_ARMCHAIR = {"t": "armchair", "x": 9, "y": 3, "r": 1}
_WIDE = {
    "farm": {"day": TODAY - 9, "t": [1] * 60},
    "house": {"w": 5, "f": 4, "items": [_ARMCHAIR]},
}
_HERD = {"day": TODAY - 1, "feed": 12, "list": [[0, 12, 3, 1], [7, 1, 2, 3]], "goods": [4, 0, 2]}
_CAT = {"n": "나비", "f": "BCABCED", "w": "BAA", "b": 20800, "g": 0, "m": 20803}
_PET = {"k": 1, "out": 1, "hi": 1, "a": [None, _CAT]}
# 새 칸을 실은 판 → 다시 맞춘 뒤의 칸(GONE 은 칸이 없음)
PARTS: list[tuple[str, Parts, Parts]] = [
    (
        "맞는 셋은 그대로",
        _save(farm=_land(2), wide=_WIDE, herd=_HERD, pet=_PET, own=["pet_h_ribbon"]),
        {"wide": _WIDE, "herd": _HERD, "pet": _PET, "own": ["pet_h_ribbon"]},
    ),
    ("없으면 칸도 없음", _save(), {"wide": GONE, "herd": GONE, "pet": GONE}),
    *(
        (f"꼴이 깨지면 그 칸만 없음 — {bad!r}", _save(wide=bad, herd=bad, pet=bad, zz=bad), want)
        for bad in (5, "x", None, [1], True)
        for want in [{"wide": GONE, "herd": GONE, "pet": GONE, "zz": bad, "coins": 4321}]
    ),
    ("빈 넓힌 몫은 칸째 없음", _save(wide={}), {"wide": GONE}),
    ("넓힌 몫 안의 모르는 칸은 그대로", _save(wide={"zz": [1]}), {"wide": {"zz": [1]}}),
    (
        "나머지 밭의 칸 수가 단계와 다르면 밭 몫만 없음",
        _save(farm=_land(1), wide=_WIDE),
        {"wide": {"house": _WIDE["house"]}},
    ),
    (
        "넓히지 않은 밭에는 나머지 밭이 없음",
        _save(farm=_land(0), wide={"farm": _WIDE["farm"]}),
        {"wide": GONE},
    ),
    (
        "앞날의 나머지 밭 · 가축은 오늘로",
        _save(
            farm=_land(2),
            wide={"farm": {"day": TODAY + 5, "t": [1] * 60}},
            herd={**_HERD, "day": TODAY + 5},
        ),
        {"wide": {"farm": {"day": TODAY, "t": [1] * 60}}, "herd": {**_HERD, "day": TODAY}},
    ),
    (
        "나머지 가구 가운데 모르는 것은 창고로(창고에 있던 것에 더함)",
        _save(
            inv={"piano": 1, "chair": 2},
            wide={
                "house": {
                    "w": 0,
                    "f": 0,
                    "items": [
                        {"t": "piano", "x": 1, "y": 1, "r": 0},
                        _ARMCHAIR,
                        {"t": "constructor", "x": 1, "y": 1, "r": 0},
                        {"t": "harp", "x": 3, "y": 3, "r": 0},
                    ],
                }
            },
        ),
        {
            "wide": {"house": {"w": 0, "f": 0, "items": [_ARMCHAIR]}},
            "inv": {"chair": 2, "piano": 2, "harp": 1},
        },
    ),
    (
        "새 가구는 창고에 남음(0개와 수가 아닌 것은 뺌)",
        _save(inv={"moon_lamp": 2, "chair": 1, "fridge": 0, "bunk": "3", "piano": 1}),
        {"inv": {"chair": 1, "moon_lamp": 2, "piano": 1}},
    ),
    (
        "안 가진 반려 옷은 그 자리만 벗고 가진 것은 입음",
        _save(pet={**_PET, "a": [None, {**_CAT, "w": "BBB"}]}, own=["pet_n_bell", "hat_x"]),
        {"pet": {**_PET, "a": [None, {**_CAT, "w": "ABA"}]}},
    ),
    (
        "산 것 목록이 깨졌으면 반려 옷은 모두 벗음",
        _save(pet=_PET, own="pet_h_ribbon"),
        {"pet": {**_PET, "a": [None, {**_CAT, "w": "AAA"}]}, "own": []},
    ),
    (
        "옛 판(v1)에서는 셋 다 읽지 않음",
        _save(v=1, farm=_land(2), wide=_WIDE, herd=_HERD, pet=_PET, own=["pet_h_ribbon"]),
        {"v": 2, "wide": GONE, "herd": GONE, "pet": GONE, "own": []},
    ),
]


def _row(kind: str, x: int, y: int, r: int) -> Parts:
    return {"t": kind, "x": x, "y": y, "r": r}


# 게임이 쥐는 한 밭 · 한 집 — 밭만, 집만, 둘 다 넓힌 판과 넓히지 않은 판
JOINED: list[Parts] = [
    _save(
        farm={"z": z, "day": TODAY, "t": [1, 53, 0, 3] * (cells // 4), "deco": {"k": "GAB"}},
        house={"z": room, "w": wall, "f": 2, "items": items},
        herd=_HERD,
        pet=_PET,
        own=["pet_h_ribbon"],
    )
    for z, cells, room, wall, items in [
        (0, 84, 0, 1, [_row("chair", 2, 4, 0)]),
        (2, 144, 0, 1, [_row("chair", 2, 4, 0)]),
        (0, 84, 2, 6, [_row("bed", 3, 4, 0), _row("sofa", 15, 8, 1), _row("cabinet", 9, 5, 0)]),
        (1, 112, 1, 4, [_row("rug", 2, 3, 1), _row("wall_lamp", 12, 1, 0)]),
    ]
]


# ---- 가득 찬 판 · presence 몫 --------------------------------------------------------
# 게임 몫(`budget.game`)을 나눈 칸 묶음마다의 상한 — 새 칸은 제 몫 안에서만 더한다
SHARES = {"base": 160, "say": 1600, "farm": 1050, "house": 460, "look": 60, "pet": 120}
PARTS_OF = {
    "say": ["sy"],
    "farm": ["fa", "fz", "fx", "fk", "fo", "fb", "hd"],
    "house": ["ho", "hz", "hx"],
    "look": ["lx", "po", "se", "aw"],
    "pet": ["pt", "pa"],
}
# 처음부터 농장에 있던 물건 줄(scenes/farm.js START) — 치운 번호 칸 fb 는 줄 번호를 모두 적을 때
# 가장 길다
_START = re.search(
    r"^export const START = \[(.*)\];$",
    (GAME_DIR / "scenes" / "farm.js").read_text(encoding="utf-8"),
    re.MULTILINE,
)
_B64 = string.ascii_uppercase + string.ascii_lowercase + string.digits + "-_"
_WEAR = _read("village_wear.json")
_PET_WEAR = _read("village_pet.json")["table"]["wear"]
_DECOR = _read("village_decor.json")["tables"]
_THINGS = [*_read("village_wide.json")["tables"]["furniture"], *_DECOR["FDECO"]]


def _code(*numbers: int) -> str:
    return "".join(_B64[n] for n in numbers)


def _full_game() -> Parts:
    """가장 넓은 단계의 밭 · 집 · 꾸밈 · 가축 · 차림 · 동물 둘 · 창고 · 막은 사람 · 받은 보상 번호 ·
    전적 · 출석을 한도까지 채운 판. 꾸밈은 밭 아래 빈 다섯 줄과 북쪽 두 줄에 두고, 글자마다 그
    자리의 끝 번호를 고른다."""
    farm, house = STAGES["table"]["FARM_STAGES"][2], BUDGET["full_house"]
    yard = [(x, y) for y in range(18, 23) for x in range(1, farm["w"] - 1)]
    north = [(x, y) for y in (1, 2) for x in range(2, 22)]
    bought = [slot for slot in _WEAR["slots"] if slot not in _WEAR["free"]]
    names = [f"가나다라마바사아자차{n:02d}" for n in range(50)]
    pets = [
        {"n": "가나다라마바사아", "f": "HHHDDFD", "w": "EEE", "b": 20800, "g": grown, "m": 20806}
        for grown in (1, 0)
    ]
    return _save(
        look="33574",
        wear=_code(*(len(_WEAR["table"][slot]) for slot in _WEAR["slots"])),
        own=[i for slot in bought for i in _WEAR["table"][slot]] + [row[0] for row in _PET_WEAR],
        coins=999_999,
        seeds=[9_999] * 3,
        crops=[9_999] * 3,
        inv={row[0]: 999 for row in _THINGS},
        tiles={row[0]: 9_999 for row in _DECOR["FTILE"]},
        house={**house, "items": [_row(*row) for row in house["items"]]},
        farm={
            "z": 2,
            "day": TODAY,
            "t": [BUDGET["farm_fill"]] * (farm["field"]["w"] * farm["field"]["h"]),
            "deco": {
                "k": "".join(_code(k % 6, x, y) for k, (x, y) in enumerate(yard[:160])),
                "o": "".join(_code(4, x, y, 1) for x, y in north),
            },
        },
        herd={
            "day": TODAY,
            "feed": 60,
            "list": [[0, 12, 24, 2]] * 6 + [[1, 24, 48, 1]] * 3 + [[2, 36, 24, 2]] * 2,
            "goods": [999_999] * 3,
        },
        pet={"k": 1, "out": 1, "hi": 1, "a": pets},
        blk=names,
        blkBy={"me": "f" * 16, "of": [[f"{n:016x}", names[n % 50]] for n in range(100)]},
        off={"dm": 1},
        win={"d": REAL_DAY, "sum": 200, "ids": [f"{n:040d}" for n in range(30)]},
        gs={game: [99_999] * 3 for game in ("om", "rp", "ho", "sh")},
        att={"n": 99_999, "d": REAL_DAY, "s": REAL_DAY},
    )


FULL = _full_game()
# 꾸밈을 받는 쪽의 땅 — 가장 넓은 농장에서 왼쪽 가장자리(마을 출구 한 칸만 트임)만 막힌 것
LAND = {
    "w": STAGES["table"]["FARM_STAGES"][2]["w"],
    "h": STAGES["table"]["FARM_STAGES"][2]["h"],
    "from": [0, 10],
    "goals": [[1, 10], [5, 7], [9, 7], [11, 10]],
}


def _net_line(pattern: re.Pattern[str], what: str) -> str:
    match = pattern.search(NET.read_text(encoding="utf-8"))
    assert match, f"net.js 에 한 줄짜리 {what} 없음 — 옮겼으면 이 시험이 그곳을 들이게 고친다"
    return match.group(match.lastindex or 0)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 벡터를 지금 규칙에 돌린 값."""
    names = ("farm", "house", "look", "text", "save", "stages", "wide", "decor", "herd", "pet")
    urls = {name: (RULES / f"{name}.js").as_uri() for name in names}
    urls["base"] = (GAME_DIR / "base.js").as_uri()
    stdin = {
        "urls": urls,
        "every": [path.as_uri() for path in sorted(RULES.glob("*.js"))],
        "farm": FARM,
        "house": HOUSE,
        "budget": BUDGET,
        "save": SAVE,
        "person": PERSON,
        "parts": [raw for _, raw, _ in PARTS],
        "joined": JOINED,
        "full": FULL,
        "land": LAND,
        "parts_of": PARTS_OF,
        "today": TODAY,
    }
    script = _RUNNER.replace("__PRES_BYTES__", _net_line(_PRES_BYTES, "presBytes 가"))
    script = script.replace("__LESS_SAID__", _net_line(_LESS_SAID, "말 덜어 내기가"))
    got = run_js_json(script, what="village rules", stdin=json.dumps(stdin, ensure_ascii=False))
    assert isinstance(got, dict)
    return got


def _differ(cases: list[dict[str, Any]], got: list[Any]) -> str:
    """기대와 다른 벡터를 `why` 와 함께 한 줄씩."""
    assert len(got) == len(cases)
    return "\n".join(
        f"{case['why']}: 기대 {case['want']!r} · 실제 {value!r}"
        for case, value in zip(cases, got, strict=True)
        if value != case["want"]
    )


def _foreign_imports(source: str) -> list[str]:
    """규칙 밖을 들이는 자리 — 들이는 곳(잎이 아님) 또는 늦게 들이기. 주석 줄은 뺀다."""
    code = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("//"))
    found = []
    for match in _MODULE_SOURCE.finditer(code):
        spec = match.group("a") if match.group("a") is not None else match.group("b")
        if spec is None or not _LEAF_SOURCE.match(spec):
            found.append(match.group(0) if spec is None else spec)
    return found


# 잎 그물이 잡아야 하는 글 · 지나보내야 하는 글
_FOREIGN = [
    "export { S } from '../state.js';",
    "export * from '../draw.js';",
    "const st = await import('../state.js');",
    'import { S } from "../state.js";',
    "import '../ui.js';",
    "import {\n  S,\n  NET,\n} from '../state.js';",
]
_LEAVES = [
    "import { dayNow } from '../base.js';",
    "import { PAL } from '../palette.js';",
    "import {\n  FN,\n  encFarm,\n} from './farm.js';",
    "export { FN } from './farm.js';",
    "const back = h.from === 'room';",
]


def test_the_leaf_net_sees_every_way_in() -> None:
    """잎 그물은 줄 머리 `import` 만이 아니라 다시 내보내기(`export … from`) · 늦게 들이기
    (`import(…)`) · 큰따옴표 · 여러 줄 import 도 본다."""
    assert [source for source in _FOREIGN if not _foreign_imports(source)] == []
    assert [source for source in _LEAVES if _foreign_imports(source)] == []


def test_rules_import_only_leaves() -> None:
    """규칙 모듈은 바탕 · 팔레트 · 다른 규칙만 들인다 — 상태 · 그리기 · 다리를 들이면 node 로
    못 잰다."""
    found = [
        f"{path.name}: {spec}"
        for path in sorted(RULES.glob("*.js"))
        for spec in _foreign_imports(path.read_text(encoding="utf-8"))
    ]
    assert not found, "규칙 밖을 들이는 자리:\n" + "\n".join(found)


def test_the_vectors_see_the_same_limits(ran: dict[str, Any]) -> None:
    """부호 길이가 기대는 상수 — 밭 칸 수 · 작물 날 수 · 가구 표 · 가구 상한 · presence 한도."""
    limits = ran["limits"]
    assert {key: limits[key] for key in FARM["limits"]} == FARM["limits"]
    assert {key: limits[key] for key in HOUSE["limits"]} == HOUSE["limits"]
    assert limits["PRES_MAX"] == BUDGET["budget"]["limit"] == MAX_PRESENCE_BYTES


def test_farm_tiles_pack_and_unpack(ran: dict[str, Any]) -> None:
    assert not _differ(FARM["tile"], ran["tile"])


def test_farm_code(ran: dict[str, Any]) -> None:
    assert not _differ(FARM["encode"], ran["farm_encode"])
    cells = FARM["limits"]["FN"]
    assert FARM["limits"]["FW"] * FARM["limits"]["FH"] == cells == 84
    assert FARM["encode"][0]["cells"] == [] and FARM["encode"][0]["want"] == "A" * 168
    assert all(len(case["want"]) == 2 * cells for case in FARM["encode"])


def test_farm_code_from_others_is_checked(ran: dict[str, Any]) -> None:
    """받은 밭 부호 — 길이 · B64 밖 글자 · 127 넘는 값 · 날 수를 넘는 단계는 통째로 버린다."""
    assert not _differ(FARM["decode"], ran["farm_decode"])
    assert any(case["want"] is None for case in FARM["decode"])


def test_farm_grows_one_day(ran: dict[str, Any]) -> None:
    assert not _differ(FARM["grow"], ran["grow"])


def test_house_code(ran: dict[str, Any]) -> None:
    assert not _differ(HOUSE["encode"], ran["house_encode"])
    full = HOUSE["encode"][-1]
    assert len(full["house"]["items"]) == HOUSE["limits"]["HOUSE_MAX"] == 60
    assert len(full["want"]) == 2 + 4 * 60 == 242


def test_house_code_from_others_is_checked(ran: dict[str, Any]) -> None:
    """받은 집 부호 — 꼴이 틀리면 통째로 버리고, 꼴이 맞으면 모르는 번호(그 하나만)와 규칙에 안 맞는
    가구만 뺀다."""
    assert not _differ(HOUSE["decode"], ran["house_decode"])


def test_house_placing(ran: dict[str, Any]) -> None:
    """놓기 판정 — 방 안 · 같은 층 겹침 · 문 앞 · 서 있는 사람 칸 · 자기 자신 빼기 · 모르는 id."""
    assert not _differ(HOUSE["place"], ran["place"])


def test_house_settles_in_order(ran: dict[str, Any]) -> None:
    assert not _differ(HOUSE["settle"], ran["settle"])


def test_the_pressed_furniture_is_the_one_seen(ran: dict[str, Any]) -> None:
    """누른 점의 가구 — 켜(단단한 것 · 벽 · 깔개)마다 보이는 몸이 먼저(겹치면 앞에 선 것),
    투명한 점은 지나가고, 몸이 없으면 그 칸에 놓인 것. 표가 다른 물건(농장 물건 꼴)도 같다."""
    assert not _differ(HOUSE["pick"], ran["pick"])


def test_held_furniture_lands_where_it_was_gripped(ran: dict[str, Any]) -> None:
    """든 가구가 놓일 칸 — 집은 점이 누른 점에 오게 가까운 칸으로. 바닥을 눌렀는데 몸이 벽에
    걸리면 방 안으로 민다. 집은 점이 없는 것(창고에서 꺼냄)은 누른 칸이 그대로 왼쪽 위 칸이다."""
    assert not _differ(HOUSE["hold"], ran["hold"])


def test_house_item_at_and_solid_cells(ran: dict[str, Any]) -> None:
    assert not _differ(HOUSE["item_at"], ran["item_at"])
    assert not _differ(HOUSE["solid"], ran["solid"])


def test_the_stage_table_is_pinned(ran: dict[str, Any]) -> None:
    """장면 단계 표 — 마을과 농장 · 집 단계마다 장면 크기 · 밭 · 방 · 문 · 가구 한도 ·
    출구 · 도착 칸."""
    assert ran["stages"]["table"] == STAGES["table"]


def test_the_scene_sizes_match_the_dims(ran: dict[str, Any]) -> None:
    """표의 장면 크기(마을 · 농장 단계 0 · 집 단계 0)는 `dims` 와 같다 — 하네스 장면 크기
    파일과 같은 꼴."""
    table = ran["stages"]["table"]
    scenes = {"v": table["VILLAGE"], "f": table["FARM_STAGES"][0], "h": table["HOUSE_STAGES"][0]}
    assert {key: [box["w"], box["h"]] for key, box in scenes.items()} == STAGES["dims"]


def test_the_rules_read_the_stage_table(ran: dict[str, Any]) -> None:
    """밭 · 집 규칙은 표에서 읽는다 — 밭 자리(부호 84칸 × 2 = 168자) · 가구 한도(부호 2 + 60 × 4 =
    242자) · 문 앞 칸(문 바로 위 줄)."""
    table, derived = ran["stages"]["table"], ran["stages"]["derived"]
    assert derived == STAGES["derived"]
    field, house = table["FARM_STAGES"][0]["field"], table["HOUSE_STAGES"][0]
    assert derived["FIELD"] == field and derived["HOUSE_MAX"] == house["max"]
    assert 2 * field["w"] * field["h"] == 2 * ran["limits"]["FN"] == 168
    assert 2 + 4 * derived["HOUSE_MAX"] == 242
    door = house["door"]
    assert derived["DOOR_FRONT"] == [[door["x"] + i, door["y"] - 1] for i in range(door["w"])]


def test_the_stage_places_fit_their_scene(ran: dict[str, Any]) -> None:
    """표 안 자리가 장면과 맞물린다 — 칸 수는 B64 한 글자(63 아래) · 밭과 둘레 울타리는
    테두리 나무 안 · 울타리 틈(마을 쪽 출구 줄)은 밭 줄 안 · 방 위는 벽 두 줄 · 문은 맨 아래 줄
    방 폭 안 · 출구는 장면 가장자리 · 도착 칸은 출구 바로 안쪽에서 출구를 등진다 · 첫 자리는
    놀이 마당 위(광장) 안."""
    table = ran["stages"]["table"]
    village, ways = table["VILLAGE"], table["FARM_WAYS"]
    scenes = [village, *table["FARM_STAGES"], *table["HOUSE_STAGES"]]
    assert all(0 < scene["w"] <= 63 and 0 < scene["h"] <= 63 for scene in scenes)

    out = village["toFarm"]
    sx, sy, _ = village["start"]
    assert 0 < sx < village["w"] - 1 and 0 < sy < village["yard"] < village["h"] - 1
    assert out["x"] == village["w"] - 1 and village["fromFarm"] == [out["x"] - 1, out["y"], 2]

    gate, door = ways["toVillage"], ways["toHouse"]
    assert gate["x"] == 0 and ways["fromVillage"] == [gate["x"] + 1, gate["y"], 3]
    assert ways["fromHouse"] == [door["x"], door["y"] + door["h"], 0]
    for farm in table["FARM_STAGES"]:
        f = farm["field"]
        assert f["x"] - 1 >= 1 and f["y"] - 1 >= 1
        assert f["x"] + f["w"] <= farm["w"] - 2 and f["y"] + f["h"] <= farm["h"] - 2
        assert f["y"] <= gate["y"] and gate["y"] + gate["h"] <= f["y"] + f["h"]
        assert door["x"] + door["w"] < f["x"] - 1 and door["y"] + door["h"] < farm["h"]

    for house in table["HOUSE_STAGES"]:
        room, front = house["room"], house["door"]
        assert room["x"] == 1 and room["x"] + room["w"] == house["w"] - 1 and room["y"] == 2
        assert room["y"] + room["h"] == front["y"] == house["h"] - 1
        assert room["x"] <= front["x"] and front["x"] + front["w"] <= room["x"] + room["w"]
        assert house["max"] > 0


def test_the_pens_stand_inside_every_farm(ran: dict[str, Any]) -> None:
    """가축 우리 · 먹이통은 농장 단계마다 테두리 나무 안, 밭 울타리와 한 줄 떨어진 북쪽에 선다 —
    출구 · 도착 칸을 막지 않고, 문 · 먹이통 앞은 빈칸이다. 단계 0 의 자리는 농장 꾸밈 시험이 쓰는
    우리 지도 · 목표 칸과 같다."""
    table, ways = ran["stages"]["table"], ran["stages"]["table"]["FARM_WAYS"]
    assert ran["caps"] == [len(table["FARM_STAGES"])] * 4
    for farm, pens in zip(table["FARM_STAGES"], ran["pens"], strict=True):
        field, solid = farm["field"], {(x, y) for x, y in pens["solid"]}
        assert all(1 <= x <= farm["w"] - 2 and 1 <= y < field["y"] - 2 for x, y in solid)
        assert all(q["x"] + q["w"] <= farm["w"] - 1 for q in pens["inside"])
        taken = {(e["x"], e["y"]) for e in (ways["toVillage"], ways["toHouse"])}
        taken |= {(e[0], e[1]) for e in (ways["fromVillage"], ways["fromHouse"])}
        taken |= {(door["x"], door["y"] + 1) for door in pens["doors"]}
        assert not taken & solid
    pens, drawn = ran["pens"][0], _read("village_decor.json")["farm"]
    left, top = drawn["pens_at"]
    shut = [
        [x, y]
        for y, row in enumerate(drawn["pens"], start=top)
        for x, char in enumerate(row, start=left)
        if char != "o"
    ]
    # 지도의 맨 오른쪽 울타리 줄은 장면 테두리 나무다 — 우리 셈에는 없다
    edge = table["FARM_STAGES"][0]["w"] - 1
    assert sorted(pens["solid"]) == sorted(cell for cell in shut if cell[0] != edge)
    assert [[door["x"], door["y"] + 1] for door in pens["doors"]] == drawn["pen_goals"]


def test_things_kept_together_never_share_a_name(ran: dict[str, Any]) -> None:
    """가구와 농장 물건은 창고 한 곳(`inv`)에, 차림과 반려 옷은 산 것 목록 한 곳(`own`)에 id 로
    든다 — 표마다 겹치는 id 가 없고, 앞 판이 모르는 채로 지켜 주는 꼴이다."""
    for ids in ran["ids"]:
        assert len(ids) == len(set(ids)) > 0
        assert not [i for i in ids if not re.fullmatch(r"[a-z][a-z0-9_]{0,31}", i)]


def _keys_and_fields(case: dict[str, Any], got: dict[str, Any]) -> list[str]:
    """맨 위 칸 목록이 꼭 같고(기본 3-6 칸, 모르는 칸을 싣는 경우는 `keys`) `want` 의 칸
    값이 같은지 — 다른 것만."""
    keys = case.get("keys", SAVE["keys"])
    bad = [] if sorted(got) == keys else [f"{case['why']}: 칸 {sorted(got)} ≠ {keys}"]
    bad += [
        f"{case['why']}: {key} 기대 {value!r} · 실제 {got.get(key)!r}"
        for key, value in case["want"].items()
        if got.get(key) != value
    ]
    return bad


def test_save_keys_and_limits(ran: dict[str, Any]) -> None:
    """저장 열쇠 v2 · 옮길 때만 읽는 v1 · 64KB · 이 판의 칸 차례(rev)."""
    assert ran["save_limits"] == SAVE["limits"]
    assert SAVE["limits"]["OLD_PREFIX"] == "tbm.save.v1:"


def test_save_gen_is_read_strictly(ran: dict[str, Any]) -> None:
    """저장된 gen — 없거나 틀리면(음수 · 소수 · 글자 · 안전 정수 밖 · v2 아님 · 물건 아님)
    0."""
    assert not _differ(SAVE["gen_of"], ran["gen_of"])


def test_save_gen_counts_up_and_restarts_from_the_clock(ran: dict[str, Any]) -> None:
    """쓸 때마다 하나 늘리고, 0(처음 · 옮긴 판 · gen 없는 판을 읽음)이면 시계 ms 에서
    다시 센다."""
    assert not _differ(SAVE["next_gen"], ran["next_gen"])


def test_save_write_and_pull_decisions(ran: dict[str, Any]) -> None:
    """밀린 창은 쓰지 않고, 저장된 gen 이 쥔 것보다 크면 불러온다. 밀린 창은 손댄 채여도
    따라 읽는다."""
    assert not _differ(SAVE["save_step"], ran["save_step"])
    assert not _differ(SAVE["pull_step"], ran["pull_step"])


def test_a_gen_less_save_keeps_the_order_of_two_windows(ran: dict[str, Any]) -> None:
    """gen 없는 판을 다시 연 창(0)이 처음 쓴 판을, 앞 gen 을 쥔 낡은 창이 덮지 않고
    불러온다."""
    assert not _differ(SAVE["order"], ran["order"])


def test_fix_save_keeps_the_v2_fields_and_unknown_ones(ran: dict[str, Any]) -> None:
    """fixSave 는 3-6 칸 목록으로 다시 맞춘다 — 이 판이 쓰는 칸은 하나씩 고치고, 뒤 단계 칸은
    꼴이 맞으면 그대로 · 틀리면 기본값, v2 의 모르는 맨 위 칸은 그대로(__proto__ 빼고), gen 은
    싣지 않는다. v2 의 모르는 가구는 창고에 지키고 표 밖 벽지 · 바닥은 그 칸만 0 이다(가구를 늘린
    뒤 판 탭이 꾸민 집을 이 판 탭이 지우지 않게). v1 은 v1 칸만 옮긴다."""
    bad = [
        line
        for case, got in zip(SAVE["fix_save"], ran["fix_save"], strict=True)
        for line in _keys_and_fields(case, got)
    ]
    assert not bad, "\n".join(bad)


def _cells_off(got: Parts, want: Parts) -> list[str]:
    """기대와 다른 칸 — GONE 은 칸이 아예 없어야 한다."""
    off = [key for key, value in want.items() if value is GONE and key in got]
    off += [key for key, value in want.items() if value is not GONE and got.get(key, GONE) != value]
    return [f"{key}: {got.get(key, '없음')!r}" for key in off]


@pytest.mark.parametrize("at", range(len(PARTS)), ids=[why for why, _, _ in PARTS])
def test_the_wide_farm_the_herd_and_the_pet_are_put_right(ran: dict[str, Any], at: int) -> None:
    """넓힌 몫 · 가축 · 반려동물은 있을 때만 싣고 저마다의 규칙으로 다시 맞춘다 — 꼴이 깨지면 그
    칸만 없고 다른 칸은 그대로다. 받은 판은 고치지 않고, 두 번 맞춰도 같다."""
    _, raw, want = PARTS[at]
    got = ran["parts"][at]
    assert not _cells_off(got["got"], want)
    assert got["kept"], "받은 판을 고침"
    assert got["again"], "두 번 맞추면 달라짐"
    extra = set(got["got"]) - set(SAVE["keys"])
    assert extra == {k for k in ("wide", "herd", "pet", "zz") if want.get(k, GONE) is not GONE}
    assert raw["farm"]["t"] == got["got"]["farm"]["t"]


@pytest.mark.parametrize("at", range(len(JOINED)), ids=["그대로", "밭만", "집만", "둘 다"])
def test_a_split_save_opens_as_the_same_game(ran: dict[str, Any], at: int) -> None:
    """나눠 쓴 판은 fixSave 를 몇 번 지나도 같고, 다시 붙이면 쥐고 있던 밭 · 집 · 창고 그대로다.
    앞 판이 아는 자리에는 84칸 밭과 옛 벽지 · 바닥 번호(0 ~ 3)만 있다."""
    game, got = JOINED[at], ran["joined"][at]
    one = got["one"]
    assert one == got["two"] == {**got["split"], "rev": SAVE["limits"]["SAVE_REV"]}
    assert len(one["farm"]["t"]) == 84 and 0 <= one["house"]["w"] < 4 and 0 <= one["house"]["f"] < 4
    assert ("wide" in one) == (at > 0)
    back = got["back"]
    assert "wide" not in back
    house = {**game["house"], "items": [it["t"] for it in game["house"]["items"]]}
    seen = {**back["house"], "items": [it["t"] for it in back["house"]["items"]]}
    assert {**seen, "items": sorted(seen["items"])} == {**house, "items": sorted(house["items"])}
    assert {key: back[key] for key in ("farm", "inv", "herd", "pet", "own")} == {
        key: game[key] for key in ("farm", "inv", "herd", "pet", "own")
    }


def test_ten_v1_samples_move_to_v2(ran: dict[str, Any]) -> None:
    """v1 만 있으면 처음 열 때 v1 을 읽어 v2 꼴로 옮긴다(gen 0 — 첫 쓰기에서 시계로 셈).
    옮긴 판을 v2 에 한 번 쓰면 다시 열 때는 v2 만 읽고 같은 판이 나온다. v1 글은 그대로."""
    v2_key = SAVE["limits"]["SAVE_PREFIX"] + SAVE["key"]
    v1_key = SAVE["limits"]["OLD_PREFIX"] + SAVE["key"]
    now = SAVE["old_tab"]["now"]
    assert len(SAVE["migrate"]) == 10
    bad: list[str] = []
    for case, got in zip(SAVE["migrate"], ran["migrate"], strict=True):
        first, again = got["first"], got["again"]
        if (first["from"], first["gen"], first["reads"]) != ("v1", 0, [v2_key, v1_key]):
            bad.append(
                f"{case['why']}: 처음 열기 {first['from']} · gen {first['gen']}"
                f" · 읽음 {first['reads']}"
            )
        bad += _keys_and_fields(case, first["save"])
        written = got["written"]
        if written is None or written.get("v") != 2 or written.get("gen") != now:
            bad.append(
                f"{case['why']}: 옮겨 쓴 글"
                f" {written and {k: written.get(k) for k in ('v', 'rev', 'gen')}}"
            )
        if (again["from"], again["gen"], again["same"], again["reads"]) != (
            "v2",
            now,
            True,
            [v2_key],
        ):
            bad.append(f"{case['why']}: 다시 열기 {again}")
        if not got["v1_kept"]:
            bad.append(f"{case['why']}: v1 글이 바뀜")
    assert not bad, "\n".join(bad)


def test_open_reads_v2_first_and_falls_back_to_v1_only_when_unreadable(ran: dict[str, Any]) -> None:
    """v2 가 읽히면 v2 만 읽는다(v1 은 열지 않음 · 칸만 틀린 v2 는 그 칸만 고침). v2 가 없거나
    못 읽으면(JSON 아님 · 물건 아님 · v 가 2 아님) v1 에서 다시 옮기고, 둘 다 없으면 새 사람."""
    bad: list[str] = []
    for case, got in zip(SAVE["open"], ran["open"], strict=True):
        v2_key = SAVE["limits"]["SAVE_PREFIX"] + SAVE["key"]
        if (got["from"], got["gen"], got["reads"]) != (case["from"], case["gen"], case["reads"]):
            bad.append(f"{case['why']}: {got['from']} · gen {got['gen']} · 읽음 {got['reads']}")
        bad += _keys_and_fields(case, got["save"])
        if case["from"] == "v2":
            assert got["reads"] == [v2_key], case["why"]
    assert not bad, "\n".join(bad)


def test_an_old_tab_writing_v1_leaves_v2_alone(ran: dict[str, Any]) -> None:
    """옮겨 쓴 뒤 옛 판 탭이 v1 에 써도 다시 열면 v2 그대로(옛 탭 진척은 안 보임 — 섞인 동안의
    한계)."""
    assert ran["old_tab"] == SAVE["old_tab"]["want"]


def test_save_text_stops_at_64kb(ran: dict[str, Any]) -> None:
    """쓸 글은 UTF-16 글자 × 2 가 65,536 바이트 이하일 때만 — 넘으면 null(쓰지 않고 알림)."""
    assert not _differ(SAVE["save_text"], ran["save_text"])
    assert any(case["want"] is None for case in SAVE["save_text"])
    assert max(case["want"] or 0 for case in SAVE["save_text"]) * 2 == SAVE["limits"]["SAVE_MAX"]


# v1 열쇠 글 · 이름이 나올 수 있는 곳 — rules/save.js 의 정의 한 줄과 openSave 안 get( 한 곳뿐
_OLD_KEY_TEXT = re.compile(r"tbm\.save\.v1:|\bOLD_PREFIX\b")


def test_the_game_only_reads_the_v1_key() -> None:
    """v1 열쇠는 옮길 때 읽기만 한다 — 열쇠 글은 rules/save.js 의 정의 한 곳, 이름은 openSave 의
    `get(OLD_PREFIX + key)` 한 곳에만 있다(쓰기 · 지우기 · storage 사건 열쇠로 쓰지 않음)."""
    found: list[str] = []
    for path in sorted(GAME_DIR.rglob("*.js")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("//", 1)[0] if not line.lstrip().startswith("//") else ""
            if _OLD_KEY_TEXT.search(code):
                found.append(f"{path.relative_to(GAME_DIR).as_posix()}:{number}: {code.strip()}")
    allowed = [
        "rules/save.js: export const OLD_PREFIX = 'tbm.save.v1:';",
        "rules/save.js: const r1 = parseSave(get(OLD_PREFIX + key), 1);"
        " if (r1) return { from: 'v1', save: fixSave(r1), gen: 0 };",
    ]
    assert [re.sub(r":\d+:", ":", line) for line in found] == allowed, "\n".join(found)


def test_the_person_cell_only_moves_the_old_picture(ran: dict[str, Any]) -> None:
    """사람 칸 24×36 은 옛 칸 18×29 를 양옆 3 · 위 7 여백으로 품고 발 자리는 그대로다 — 그리는 자리
    (x−12, y−34) 에 놓인 옛 그림이 옛 자리 (x−9, y−27) 와 같은 화면."""
    cell, old = PERSON["cell"], PERSON["old"]
    assert ran["person_cell"] == cell
    assert (cell["w"] - old["w"]) // 2 == 3 and cell["w"] - old["w"] == 6
    assert cell["h"] - old["h"] == 7
    assert cell["ox"] - 3 == old["ox"] and cell["oy"] - 7 == old["oy"]


def test_the_fit_boxes_follow_the_pose(ran: dict[str, Any]) -> None:
    """얹을 자리(FIT) — 머리 · 목 · 몸 상자는 앉으면 머리를 내린 만큼 내려가고, 오른쪽은 왼쪽을
    뒤집은 자리다. 턱 줄과 옷깃 줄이 목으로 이어지고 셋 다 칸 안이다."""
    assert not _differ(PERSON["fit"], ran["person_fit"])
    cell = PERSON["cell"]
    for case in PERSON["fit"]:
        for dir_, fit in enumerate(case["want"]):
            why = f"{case['why']} · 방향 {dir_}"
            head, neck, body = fit["head"], fit["neck"], fit["body"]
            assert head["y"] + head["h"] - 1 == neck["y"], why
            assert neck["y"] + neck["h"] - 1 == body["y"], why
            for box in (head, neck, body):
                assert box["x"] >= 0 and box["x"] + box["w"] <= cell["w"], why
                assert box["y"] >= 0 and box["y"] + box["h"] <= cell["h"], why
        left, right = case["want"][2], case["want"][3]
        for name, box in left.items():
            assert right[name] == {**box, "x": cell["w"] - box["x"] - box["w"]}, case["why"]


def test_person_box_by_look(ran: dict[str, Any]) -> None:
    """personBox(lk, lx, pose) — 머리 모양 · 자세마다 그림의 불투명 상자(발 점 기준). up 은 서면 0,
    앉으면 머리를 내린 만큼 음수. 틀린 모습 글자는 기본 모습 상자, 1 · 2 밖의 자세는 선 상자."""
    assert not _differ(PERSON["box"], ran["person_box"])
    cell = PERSON["cell"]
    for case in PERSON["box"]:
        box, why = case["want"], case["why"]
        assert -cell["ox"] <= box["x"] and box["x"] + box["w"] <= cell["w"] - cell["ox"], why
        assert -cell["oy"] <= box["y"] and box["y"] + box["h"] <= cell["h"] - cell["oy"], why


def test_the_game_never_counts_fewer_bytes_than_the_hub(ran: dict[str, Any]) -> None:
    """게임 셈은 허브가 재는 UTF-8 바이트보다 작지 않다 — 작으면 허브가 고침을 말없이 버린다."""
    assert not _differ(BUDGET["measure"], ran["measure"])
    for case, game in zip(BUDGET["measure"], ran["measure"], strict=True):
        assert presence_bytes(case["value"]) <= game, case["why"]
    assert ran["unmeasurable"] == MAX_PRESENCE_BYTES + 1


def test_the_budget_is_the_sum_of_its_shares() -> None:
    """게임 몫은 칸 묶음마다의 몫을 더한 수이고, 허브가 찍을 몫을 남긴다."""
    budget = BUDGET["budget"]
    assert sum(SHARES.values()) == budget["game"] <= budget["limit"] - budget["hub"]


@pytest.mark.parametrize("sample", BUDGET["samples"], ids=lambda sample: str(sample["name"]))
def test_the_worst_presence_fits_the_budget(ran: dict[str, Any], sample: dict[str, Any]) -> None:
    """가득 찬 판을 실은 presence — 화면으로 닿는 꼴은 말을 덜지 않고 게임 몫 안이고, 게임 자체
    상한만 남긴 꼴은 오래된 말부터 덜어 낸 뒤 허브 한도 안이다."""
    got = ran["samples"][BUDGET["samples"].index(sample)]
    presence, read, most = sample["presence"], got["read"], ran["most"]
    budget = BUDGET["budget"]

    # 표본이 지어낸 글이 아니라 게임이 실제로 내는 꼴인지 — 칸은 가득 찬 판을 게임의 부호로 적은
    # 것이고, 받는 쪽이 하나도 빠짐없이 읽는다
    assert {key: presence[key] for key in ran["codes"]} == ran["codes"]
    assert read["look"] and all(say["kept"] for say in got["says"])
    assert read["farm"] == {"z": 2, "t": FULL["farm"]["t"]}
    assert len(FULL["farm"]["t"]) == most["farm"]["w"] * most["farm"]["h"]
    assert {key: read["house"][key] for key in "zwf"} == {"z": 2, "w": 7, "f": 7}
    assert len(read["house"]["items"]) == len(FULL["house"]["items"]) == most["house"]
    assert read["old_farm"] and read["old_house"] == HOUSE["limits"]["HOUSE_MAX"]
    assert read["deco"] == [presence["fk"], presence["fo"]]
    assert _START and presence["fb"] == "".join(map(str, range(_START.group(1).count("["))))
    assert [len(presence["fk"]), len(presence["fo"])] == [
        3 * most["deco"]["tiles"],
        4 * most["deco"]["items"],
    ]
    assert None not in read["herd"] and len(read["herd"]) == sum(most["herd"])
    assert read["lx"] == presence["lx"] and "A" not in presence["lx"]
    assert read["pet"]["baby"] and read["pet"]["name"] == FULL["pet"]["a"][1]["n"]
    assert read["pa"] == presence["pa"]

    bytes_, sent = got["bytes"], got["sent"]
    assert bytes_ == sample["want"]
    assert presence_bytes(sent) <= bytes_["total"] <= budget["limit"]
    assert sent == {**presence, "sy": presence["sy"][-bytes_["says"] :]}
    if sample["name"] == "reach":
        assert all(say["units"] <= 80 for say in got["says"]), "말 칸 maxlength 80 을 넘는 말"
        assert bytes_["says"] == 3 and bytes_["whole"] == bytes_["total"] <= budget["game"]
        over = {part: bytes_[part] for part, share in SHARES.items() if bytes_[part] > share}
        assert not over, "제 몫을 넘은 칸 묶음"
    else:
        assert bytes_["whole"] > budget["limit"] and 1 <= bytes_["says"] < 3


def test_the_fullest_save_fits_both_stores(ran: dict[str, Any]) -> None:
    """가장 넓은 밭 · 집에 꾸밈 · 가축 · 산 것 · 창고 · 막은 사람까지 가득 채운 판도 다시 맞출 때
    하나도 안 잘리고, 게임 상한(UTF-16 글자 × 2)과 서버가 받는 본문 상한의 절반 아래다."""
    full = ran["full"]
    assert full["fixed"] == {**full["split"], "rev": SAVE["limits"]["SAVE_REV"]}
    assert full["bytes"] * 2 < SAVE["limits"]["SAVE_MAX"]
    assert full["utf8"] * 2 < MAX_SAVE_BODY
