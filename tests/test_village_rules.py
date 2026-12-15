# Purpose: 텃밭마을 순수 규칙(밭 · 집 · 자라기 · 저장 · 장면 단계 표)과 presence 최악 표본을 본다.

"""게임 문서의 순수 규칙(`frontend/village/rules/*.js` — DOM · 캔버스 · 다리 0)을 node 에서
ES 모듈로 들여 벡터와 견준다.

벡터는 `tests/fixtures/community/*.json` 한 곳에 둔다 — 허브(파이썬)도 같은 파일을 읽을 수 있게 꼴은
글 · 수 · 목록 · 사전뿐이다. 값은 지금 코드로 돌려 얻은 것이라 동작이 바뀌면 여기서 빨강이 된다
(고친 동작이 맞으면 벡터를 다시 짓는다). 손으로 셀 수 있는 닻 — 빈 밭 부호는 `A` 168자, 밭 부호는
84칸 × 2 = 168자, 가구 60개 집 부호는 2 + 60 × 4 = 242자 — 은 따로 본다.

- **밭**(`village_farm.json`): 칸 비트 · 밭 부호 · 받은 부호 거름 · 하루 자라기.
- **집**(`village_house.json`): 집 부호 · 받은 부호 거름(꼴이 틀리면 통째로, 규칙에 안 맞는 가구만
  뺌) · 놓기 판정 · 다시 맞추기 · 누른 칸의 가구 · 부딪힘 칸.
- **저장**(`village_save.json`): gen 읽기 · 다음 gen · 쓰기 · 불러오기 판정(밀린 창 · 다른 창이
  쓴 더 새 판) · 옛 판 탭이 gen 을 한 번 지운 뒤 같은 열쇠 창 둘의 차례 · `fixSave` 가 싣는 칸
  (gen · 모르는 칸은 싣지 않음). 창 둘 · storage 사건 · 다리 status 를 실제로 도는 몫은 저장소 밖
  하네스(`save_race.py`)다.
- **장면 단계 표**(`village_stages.json`): 마을 크기와 농장 · 집 단계마다 장면 크기 · 밭 ·
  방 · 문 · 가구 한도 · 출구 · 도착 칸(`rules/stages.js` — 지금은 단계 0 하나). 표를 못박고,
  밭 · 집 규칙이 표에서 읽은 값(밭 자리 · 가구 한도 · 문 앞 칸)과 표 안 자리가 장면 안에
  맞물리는지(울타리 · 벽 · 문 · 출구 옆 도착 칸)를 본다. 표의 장면 크기는 `dims` 와 같아야
  한다 — 저장소 밖 하네스의 장면 크기 파일이 같은 꼴이고, 하네스가 그 파일과 이 표를 견준다.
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
  const F = input.farm, H = input.house, P = input.budget, SV = input.save;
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
    solid: H.solid.map((c) => [...house.houseSolid(named(c.house))].sort((a, b) => a - b)),
    gen_of: SV.gen_of.map((c) => save.genOf(c.raw)),
    next_gen: SV.next_gen.map((c) => save.nextGen(c.gen, c.now)),
    save_step: SV.save_step.map((c) => save.saveStep(c.moved, c.stored, c.mine)),
    pull_step: SV.pull_step.map((c) => save.pullStep(c.moved, c.dirty, c.stored, c.mine)),
    order: SV.order.map((c) => save.saveStep(false, save.nextGen(0, c.now), c.stale)),
    fix_save: SV.fix_save.map((c) => save.fixSave(c.raw)),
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
    장면 안."""
    table = ran["stages"]["table"]
    village, ways = table["VILLAGE"], table["FARM_WAYS"]
    scenes = [village, *table["FARM_STAGES"], *table["HOUSE_STAGES"]]
    assert all(0 < scene["w"] <= 63 and 0 < scene["h"] <= 63 for scene in scenes)

    out = village["toFarm"]
    sx, sy, _ = village["start"]
    assert 0 < sx < village["w"] - 1 and 0 < sy < village["h"] - 1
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


def test_save_gen_is_read_strictly(ran: dict[str, Any]) -> None:
    """저장된 gen — 없거나 틀리면(음수 · 소수 · 글자 · 안전 정수 밖 · v 다름 · 물건 아님)
    0."""
    assert not _differ(SAVE["gen_of"], ran["gen_of"])


def test_save_gen_counts_up_and_restarts_from_the_clock(ran: dict[str, Any]) -> None:
    """쓸 때마다 하나 늘리고, 0(처음 · 옛 판 탭이 gen 을 지운 판을 읽음)이면 시계 ms 에서
    다시 센다."""
    assert not _differ(SAVE["next_gen"], ran["next_gen"])


def test_save_write_and_pull_decisions(ran: dict[str, Any]) -> None:
    """밀린 창은 쓰지 않고, 저장된 gen 이 쥔 것보다 크면 불러온다. 밀린 창은 손댄 채여도
    따라 읽는다."""
    assert not _differ(SAVE["save_step"], ran["save_step"])
    assert not _differ(SAVE["pull_step"], ran["pull_step"])


def test_an_old_tab_write_keeps_the_order_of_two_windows(ran: dict[str, Any]) -> None:
    """옛 판 탭이 gen 을 한 번 지운 뒤에도 — 그 판을 다시 연 창이 처음 쓴 판을, 앞 gen 을
    쥔 낡은 창이 덮지 않고 불러온다."""
    assert not _differ(SAVE["order"], ran["order"])


def test_fix_save_keeps_only_the_v1_fields(ran: dict[str, Any]) -> None:
    """fixSave 는 v1 칸 여덟만 다시 맞춘다 — gen · 모르는 맨 위 칸은 싣지 않는다(gen 은
    쓸 때 새로 붙임)."""
    for case, got in zip(SAVE["fix_save"], ran["fix_save"], strict=True):
        assert sorted(got) == SAVE["keys"], case["why"]
        assert {key: got[key] for key in case["want"]} == case["want"], case["why"]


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
