# Purpose: 텃밭마을 순수 규칙(밭 · 집 · 자라기 · 저장 · 장면 단계 · 사람 상자)과 presence 최악 표본.

"""게임 문서의 순수 규칙(`frontend/village/rules/*.js` — DOM · 캔버스 · 다리 0)을 node 에서
ES 모듈로 들여 벡터와 견준다.

벡터는 `tests/fixtures/community/*.json` 한 곳에 둔다 — 허브(파이썬)도 같은 파일을 읽을 수 있게 꼴은
글 · 수 · 목록 · 사전뿐이다. 값은 지금 코드로 돌려 얻은 것이라 동작이 바뀌면 여기서 빨강이 된다
(고친 동작이 맞으면 벡터를 다시 짓는다). 손으로 셀 수 있는 닻 — 빈 밭 부호는 `A` 168자, 밭 부호는
84칸 × 2 = 168자, 가구 60개 집 부호는 2 + 60 × 4 = 242자 — 은 따로 본다.

- **밭**(`village_farm.json`): 칸 비트 · 밭 부호 · 받은 부호 거름 · 하루 자라기.
- **집**(`village_house.json`): 집 부호 · 받은 부호 거름(꼴이 틀리면 통째로, 규칙에 안 맞는 가구만
  뺌) · 놓기 판정 · 다시 맞추기 · 칸의 가구 · 누른 점의 가구(보이는 몸 먼저) · 든 가구가
  놓일 칸(집은 점 그대로) · 부딪힘 칸.
- **저장**(`village_save.json`): 저장 v2 한 열쇠 — 처음 열 때 고를 판(`openSave` — v2 가
  읽히면 v2 만, 없거나 못 읽으면 v1 을 읽어 옮김) · v1 합성 표본 열 개 옮김 · 옛 판 탭이 v1 에
  써도 v2 그대로 · `fixSave` 가 싣는 칸(3-6 칸 목록 — 뒤 단계 칸은 꼴이 맞으면 그대로 · 틀리면
  기본값, 막은 아이디는 하나씩 거름, v2 의 모르는 맨 위 칸은 그대로, gen 은 싣지 않음) ·
  64KB 상한(UTF-16 글자 × 2) · gen 읽기 · 다음 gen · 쓰기 · 불러오기 판정(밀린 창 ·
  다른 창이 쓴 더 새 판) · gen 없는
  판을 읽은 뒤 같은 열쇠 창 둘의 차례. 게임이 v1 열쇠를 읽기만 하는지는 글로 본다(열쇠 글 ·
  이름이 `rules/save.js` 의 `openSave` 밖에 없음). 창 둘 · storage 사건 · 다리 status 를
  실제로 도는 몫은 저장소 밖 하네스(`save_race.py` · `save_migrate.py`)다.
- **장면 단계 표**(`village_stages.json`): 마을 크기 · 놀이 마당 첫 줄과 농장 · 집 단계마다
  장면 크기 · 밭 · 방 · 문 · 가구 한도 · 출구 · 도착 칸(`rules/stages.js` — 지금은 단계 0 하나).
  표를 못박고,
  밭 · 집 규칙이 표에서 읽은 값(밭 자리 · 가구 한도 · 문 앞 칸)과 표 안 자리가 장면 안에
  맞물리는지(울타리 · 벽 · 문 · 출구 옆 도착 칸)를 본다. 표의 장면 크기는 `dims` 와 같아야
  한다 — 저장소 밖 하네스의 장면 크기 파일이 같은 꼴이고, 하네스가 그 파일과 이 표를 견준다.
- **사람 상자**(`village_person.json`): 사람 그림 칸(24×36 · 발 점 12, 34)이 옛 칸(18×29 · 발 점
  9, 27)을 왼 3 · 위 7 여백으로 품는지와 `personBox` — 머리 모양 · 자세(서기 · 바닥 앉음 · 자리
  앉음)마다 그림의 불투명 상자 · 틀린 모습은 기본 모습 상자. 그림과 상자가 실제로 맞는지는 저장소
  밖 하네스(`people_px.py` — 모든 모습 × 방향 × 걸음, `people_sit.py` — 모든 모습 × 앉은 자세 ×
  방향)가 본다. 얹을 자리(`FIT` — 머리 · 목 · 몸 상자)는 자세 · 방향마다의 칸 좌표와, 턱 줄 · 옷깃
  줄이 목으로 이어지고 오른쪽이 왼쪽을 뒤집은 자리인지를 본다.
- **presence 예산**(`presence_budget.json`): 게임 셈(`net.js` 의 `presBytes` — ASCII 밖 UTF-16
  단위를 6바이트로 침)이 허브 셈(UTF-8 바이트)보다 작지 않은지와 최악 표본 둘. `reach` 는 화면으로
  닿는 가장 큰 꼴이라 허브 한도 4096 에서 허브가 찍을 몫 · 여유를 뺀 게임 몫(`budget.game`) 안이어야
  하고, `cap` 은 게임 자체 상한(장면 열쇠 66자 · 글 다듬기 80 코드 포인트 · 안전 정수)만 남긴 꼴이라
  허브 한도 안이면 된다 — 넘으면 게임이 말을 덜어 내거나 보내지 않는다. 이름은 presence 에 없다
  (허브가 확인한 아이디를 따로 찍는다).

`presBytes` 는 통로(`net.js`)가 다리 · 그리기를 들여 node 에서 모듈째 들일 수 없으므로 함수 한 줄만
떼어 돌린다.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api.community_rules import MAX_PRESENCE_BYTES, presence_bytes

PROJECT_ROOT = Path(__file__).resolve().parents[1]
GAME_DIR = PROJECT_ROOT / "frontend" / "village"
RULES = GAME_DIR / "rules"
NET = GAME_DIR / "net.js"
VECTORS = Path(__file__).resolve().parent / "fixtures" / "community"
_PRES_BYTES = re.compile(r"^function presBytes\(p\) \{.*\}$", re.MULTILINE)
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
async function main() {
  for (const url of input.every) await import(url);
  const farm = await import(input.urls.farm);
  const house = await import(input.urls.house);
  const look = await import(input.urls.look);
  const text = await import(input.urls.text);
  const save = await import(input.urls.save);
  const stages = await import(input.urls.stages);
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
    save_text: SV.save_text.map((c) => {
      const t = save.saveText({ v: 2, zz: c.ch.repeat(c.n) }, 1);
      return t === null ? null : t.length;
    }),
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
    samples: P.samples.map((c) => {
      const p = c.presence, total = presBytes(p);
      const less = (key) => total - presBytes(omit(p, [key]));
      const say = less('sy'), farmB = less('fa'), houseB = less('ho');
      const settled = house.decHouse(p.ho);
      return {
        bytes: { total, say, farm: farmB, house: houseB, base: total - say - farmB - houseB },
        farm_code: farm.encFarm(new Array(farm.FN).fill(P.farm_fill)),
        farm_ok: farm.decFarm(p.fa) !== null,
        house_code: house.encHouse(home(P.full_house)),
        house_kept: settled === null ? -1 : settled.items.length,
        look_ok: look.validLook(p.lk),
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


def _pres_bytes_source() -> str:
    match = _PRES_BYTES.search(NET.read_text(encoding="utf-8"))
    assert match, "net.js 에 한 줄짜리 presBytes 가 없음 — 옮겼으면 이 시험이 그곳을 들이게 고친다"
    return match.group(0)


@pytest.fixture(scope="module")
def ran() -> dict[str, Any]:
    """node 한 번으로 모든 벡터를 지금 규칙에 돌린 값."""
    names = ("farm", "house", "look", "text", "save", "stages")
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
    }
    script = _RUNNER.replace("__PRES_BYTES__", _pres_bytes_source())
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
    """받은 집 부호 — 꼴이 틀리면 통째로 버리고, 꼴이 맞으면 규칙에 안 맞는 가구만 뺀다."""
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
    """장면 단계 표 — 마을과 농장 · 집 단계 0 의 장면 크기 · 밭 · 방 · 문 · 가구 한도 ·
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


@pytest.mark.parametrize("sample", BUDGET["samples"], ids=lambda sample: str(sample["name"]))
def test_the_worst_presence_fits_the_budget(ran: dict[str, Any], sample: dict[str, Any]) -> None:
    got = ran["samples"][BUDGET["samples"].index(sample)]
    presence = sample["presence"]
    budget = BUDGET["budget"]

    # 표본이 지어낸 글이 아니라 게임이 실제로 내는 꼴인지 — 밭 · 집 부호 · 모습 · 말
    assert presence["fa"] == got["farm_code"] and got["farm_ok"]
    assert presence["ho"] == got["house_code"]
    assert got["house_kept"] == HOUSE["limits"]["HOUSE_MAX"]
    assert got["look_ok"]
    assert all(say["kept"] for say in got["says"])
    if sample["name"] == "reach":
        assert all(say["units"] <= 80 for say in got["says"]), "말 칸 maxlength 80 을 넘는 말"

    assert got["bytes"] == sample["want"]
    assert presence_bytes(presence) <= got["bytes"]["total"] <= budget["limit"]
    if sample["name"] == "reach":
        assert got["bytes"]["total"] <= budget["game"] <= budget["limit"] - budget["hub"]
